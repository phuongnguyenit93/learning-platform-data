# Xử lý request lỗi theo phạm vi được phép khôi phục

> **Trọng tâm bài học:** Chọn phạm vi retry, correction hoặc đánh giá rollback bằng trạng thái đã ghi, nguồn gốc dòng lỗi và phụ thuộc có bằng chứng. **Nguyên tắc cốt lõi:** Quyền thao tác và tính đúng dữ liệu là hai cổng độc lập; không dùng màu request, tổng tiền khớp hoặc một token giả lập để thay thế đối chiếu từng khóa và phê duyệt thực.

## Mục tiêu học tập

- Phân biệt retry, correction và rollback theo đầu vào, tác động và bằng chứng còn thiếu.
- Lập hồ sơ request/run/package, phạm vi đã ghi và chuỗi phụ thuộc trước khi đề xuất khôi phục.
- Tính các mốc C0, PART, C1 và C2 theo số khóa cùng từng tiền tệ, không cộng trộn đơn vị.
- Kiểm chứng correction bằng raw, artifact nguồn độc lập, phạm vi được duyệt trong lab và tính bất biến khi batch lỗi.
- Phát hiện replay, xung đột, mất dòng zero và sai bù trừ bằng tập khóa cùng payload, không chỉ bằng count hoặc SUM.
- Bàn giao quyết định có điều kiện, tách PASS logic fixture khỏi quyền, khả năng phục hồi và runtime SAP chưa xác minh.

## 1. Khôi phục đúng không có nghĩa là làm request chuyển sang xanh

Một request tải vào aDSO bị lỗi sau khi một phần dữ liệu đã được xử lý. Nhóm vận hành có ba đề nghị: chạy lại toàn bộ, sửa các dòng lỗi, hoặc xóa request rồi nạp lại. Ba đề nghị này không tương đương. Mỗi đề nghị tác động đến một tập bản ghi, một chuỗi phụ thuộc và một phạm vi quyền khác nhau.

Trong SAP Data Analytics, kết quả cần bảo vệ là số liệu báo cáo có thể đối chiếu về chứng từ nguồn. Vì vậy, câu hỏi trước khi chọn cách khôi phục là: **trạng thái nào đã có bằng chứng, phần nào chưa rõ kết quả, và hành động dự kiến được phép ảnh hưởng đến đâu?** Một dấu xanh mới chỉ là một loại bằng chứng kỹ thuật, không tự chứng minh đủ chứng từ, đúng tiền hoặc đúng quyền công bố.

Bài này thuộc chương lưu dữ liệu bằng aDSO, tập trung vào hồ sơ quyết định khôi phục request. Nội dung không phải hướng dẫn thực hiện trên hệ thống thật. Tất cả mã nguồn, client, chứng từ, request, lỗi, giấy duyệt và người chịu trách nhiệm trong ví dụ đều hư cấu. Mã JavaScript chỉ thao tác trên object, array và Map trong bộ nhớ; không gọi SAP, không đọc tenant, không mở kết nối, không thực hiện DTP, activation, repair, rollback, xóa hay thay đổi cấu hình.

Tên như `R1`, `RUN1`, `LAB-ALLOW-01` chỉ là nhãn của fixture. Chúng không phải TSN, mã lỗi SAP hoặc sự chấp thuận có hiệu lực. Một kết quả `CANDIDATE_REVIEW` ở cuối bài chỉ nói hồ sơ giả lập đủ điều kiện để người học xem xét, không cho phép bất kỳ thao tác thật nào.

### 1.1. Bốn câu hỏi phải có câu trả lời riêng

| Câu hỏi | Bằng chứng cần | Kết luận không được suy ra |
|---|---|---|
| Request dừng ở đâu? | Danh tính request/run/package, bước lỗi, trạng thái trước/sau | Có lỗi là chưa có dòng nào được ghi |
| Dữ liệu nào đã có ở đích? | Tập khóa, payload, điểm cắt, phạm vi đọc được phép | Đếm tổng dòng là đủ biết mọi chứng từ |
| Cách khôi phục nào phù hợp? | Hợp đồng nguồn, cấu hình aDSO, trạng thái activation, phụ thuộc đích | Thấy nút Repair hoặc Delete là có thể dùng |
| Ai được quyết định và làm gì? | Phê duyệt đúng đối tượng, request, phạm vi, thời hạn và người thực hiện | Có quyền đọc log đồng nghĩa có quyền sửa dữ liệu |

Tách bốn câu hỏi giúp tránh một lỗi phổ biến: lấy khả năng kỹ thuật của hệ thống thay cho quyết định nghiệp vụ và quyền thao tác. Một đề xuất có thể hợp lý về số học nhưng vẫn phải dừng vì thiếu quyền, mất bằng chứng hoặc chưa biết đích nào đã tiêu thụ dữ liệu.

## 2. Phân loại lỗi trước khi chọn retry, correction hay rollback

### 2.1. Retry không phải một giao dịch nghiệp vụ mới

Retry là thử lại một bước đã thất bại theo cơ chế được hỗ trợ. Nếu nguyên nhân là tạm thời và đã được xử lý, retry có thể là ứng viên. Nhưng trước đó vẫn phải biết lần trước đã ghi tới đâu, việc phát lại có được nhận diện và dữ liệu nguồn còn có thể được lấy lại nhất quán hay không.

Tài liệu DTP Monitor của SAP nêu rằng repair request tạo một run ID mới và thử lại data package bị lỗi. Vì vậy cần giữ quan hệ giữa request ban đầu, run mới và bước được lặp; run mới không chứng minh có thêm chứng từ nghiệp vụ. Trang cũng phân biệt technical status với overall status. [SAP Help: Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html)

Ví dụ một request có ba package, trong đó một package lỗi, không được tự chuyển thành đề nghị phát lại mọi package mà không đánh giá phạm vi. Ngược lại, cũng không được hứa chắc repair chỉ tác động một dòng lỗi. Phạm vi cụ thể phải đọc từ đúng cơ chế, cấu hình và bằng chứng của request thật.

### 2.2. Correction phải giữ được nguồn gốc của điều đã sửa

Correction xử lý dữ liệu lỗi theo căn cứ có thẩm quyền. Đây không phải sửa số ở đích cho khớp tổng mong muốn. Một correction tốt trả lời được:

- Dòng nguồn nào bị lỗi; request/run nào đã nhận nó?
- Nội dung nguyên gốc là gì, lỗi thuộc kiểu, khóa, tham chiếu hay quy tắc nghiệp vụ?
- Ai xác nhận biểu diễn đúng và bằng chứng đó có cùng snapshot/phạm vi không?
- Trường nào được phép đổi, trường nào bắt buộc giữ nguyên?
- Correction đã được áp dụng hay đang chờ, và nhận lại correction xử lý thế nào?

Trong fixture, một amount bị biểu diễn thành chuỗi và một delete thiếu thành phần khóa. Việc sửa được phép chỉ dựa trên hai artifact nguồn độc lập đã kê đầy đủ. Không lấy kết quả cuối của hàm tính làm căn cứ tự điền dữ liệu bị thiếu.

### 2.3. Rollback là thay đổi trạng thái, không phải dọn thông báo lỗi

Rollback nhằm trở về trạng thái trước một lần xử lý theo cơ chế hỗ trợ. Khi các request sau đã dùng kết quả của request trước, phạm vi có thể rộng hơn một hàng trong danh sách request. Bởi vậy hồ sơ cần cả thứ tự request, bằng chứng trước/sau và trạng thái các đích liên quan.

SAP Learning mô tả đối với Standard aDSO có cấu hình thích hợp, việc xóa một request cũ có thể kéo theo rollback các request activation mới hơn để giữ tính nhất quán. Tài liệu cũng phân biệt load request với activation request và hành vi Data Mart sau compression. Đây là lý do phải xác minh phạm vi thực, không phải chỉ thị xóa request trong bài. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

### 2.4. Ma trận lựa chọn có điều kiện

| Tình huống quan sát | Ứng viên để đánh giá | Điều kiện phải có | Khi chưa đủ |
|---|---|---|---|
| Bước kỹ thuật lỗi, chưa thấy lỗi nội dung | Retry đúng cơ chế/phạm vi | Nguyên nhân đã rõ, trạng thái ghi đã rõ, nguồn và chuỗi phụ thuộc có bằng chứng | HOLD_EVIDENCE hoặc HOLD_DEPENDENCY |
| Có dòng không hợp lệ, phần hợp lệ đã được xử lý theo cấu hình | Correction trên tập lỗi có provenance | Artifact sửa đúng nguồn, đúng khóa, đúng quyền và thứ tự | Giữ lỗi chưa giải quyết, không tự bỏ dòng |
| Một lần activation đã làm sai trạng thái và cần quay lại | Kế hoạch rollback có phụ thuộc | Kiểu aDSO hỗ trợ, log cần thiết còn đủ, request mới hơn/đích đã đánh giá | Không dựng lệnh xóa thay thế |
| Chỉ thấy màu trạng thái, không có tập khóa hoặc cut | Chưa có ứng viên đáng tin | Bổ sung hồ sơ quan sát được phép | HOLD_EVIDENCE |
| Dữ liệu đúng nhưng người xử lý không có quyền sửa | Không được tiến hành thay đổi | Phê duyệt đúng phạm vi từ người có thẩm quyền | HOLD_AUTHORIZATION |

Các mã HOLD trong bảng do bài định nghĩa, không phải mã thông báo chuẩn của SAP. Chúng giữ riêng lý do chưa thể kết luận thay vì biến mọi việc chưa biết thành lỗi dữ liệu.

## 3. Cấu hình và bằng chứng quyết định phạm vi phục hồi

### 3.1. Standard có Write Change Log khác Standard không có log

Tài liệu Standard DataStore Object của SAP gắn khả năng rollback request đã activation với việc có change log để phục hồi trạng thái trước activation. Không suy rằng mọi aDSO mang tên Standard đều đang lưu đủ log hoặc mọi lịch sử còn tồn tại. [SAP Help: Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

Hồ sơ cần ghi riêng **cấu hình**, **log còn được giữ**, **phạm vi log**, và **quan hệ request**. Dấu tích cấu hình hôm nay không chứng minh log cần cho request cũ vẫn còn. Một bản chụp số dư trước/sau tự lập cũng không thay thế log được cơ chế SAP yêu cầu.

Đối với phạm vi rollback từng request được SAP Learning mô tả, còn phải đối chiếu lựa chọn **Activate Request by Request** và quan hệ load–activation thực tế. Không suy chỉ cần Write Change Log là đủ để xóa riêng bất kỳ load request nào. Đây là điều kiện đánh giá hồ sơ, không phải hướng dẫn bật lựa chọn. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

### 3.2. Data Mart đã compression không được hứa phục hồi theo request như Standard

SAP phân biệt Data Mart với Standard: Data Mart tổng hợp key figure, không dùng change log theo cách của Standard; request-based deletion bị giới hạn trước activation/compression theo tài liệu. Không đề xuất “xóa riêng R1 sau compression” như một thao tác tương đương. [SAP Learning: Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803)

Nếu hệ thống thật cần khôi phục trong tình huống đó, phải có thiết kế và phê duyệt riêng dựa trên cấu hình, release và bằng chứng thực. Bài không thay thế bằng selective deletion, sửa bảng vật lý hoặc nạp bù âm. Những cách này có thể làm tổng nhìn đúng nhưng đánh mất danh tính, lịch sử hoặc quan hệ delta.

### 3.3. DTIS không phải kho audit vô thời hạn

SAP mô tả DTIS là vùng lưu phục vụ error handling của DTP. Sự hiện diện và vòng đời của dữ liệu trong đó có ngữ cảnh xử lý. Không coi “đã từng có error stack” là cam kết còn giữ được mọi dòng gốc, mọi bước trung gian và mọi payload đã thành công. [SAP Help: Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html)

Trong hồ sơ khôi phục, cần chỉ rõ bằng chứng nào lấy từ màn hình/biên bản được phép, bằng chứng nào chưa có và thời hạn giữ do chính sách quy định. Không tự sao lưu toàn bộ dữ liệu nhạy cảm vì muốn dễ điều tra; cũng không tự dọn log đang là điều kiện cho khôi phục đã được xem xét.

### 3.4. Không nhầm ba nghĩa của repair

| Đối tượng được nhắc đến | Câu hỏi phải làm rõ | Điều không được đánh đồng |
|---|---|---|
| DTP request có lỗi | Bước/package nào lặp, run nào mới, trạng thái đích nào đã biết? | Tạo lại cấu trúc aDSO |
| Process chain run | Process nào lỗi, successor nào đã/chưa chạy, có reschedule không? | Tự cho rằng chỉ một DTP bị ảnh hưởng |
| Bất nhất metadata/đối tượng | Kiểm tra nào kết luận bất nhất và công cụ hỗ trợ nào đúng? | Chữa dữ liệu sai chỉ bằng retry request |

Tài liệu Repair Run của SAP cho process chain nêu việc lặp process lỗi hoặc reschedule chain tùy loại lỗi. Vì thế một phiếu chỉ ghi “repair” chưa xác định đủ hành động. [SAP Help: Repair Run](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/753fc4942b0e4bd4b7cd8c778669b3a8-900.html)

## 4. Hồ sơ trước khôi phục: giữ nguyên điều chưa biết

Một mẫu hồ sơ tối thiểu có thể chia thành sáu phần. Đây là artifact phân tích do bài thiết kế, không phải bộ trường bắt buộc của SAP.

| Phần | Nội dung cần giữ | Ví dụ trong lab |
|---|---|---|
| Danh tính | Source/client/đích/đối tượng/release, request/run, scope | LAB_S4A/client100, LAB_ADSO_STD, R1/RUN1 |
| Hợp đồng | Grain, K, mode, dấu, sequence, cut và completeness | Current line; AFTER/DELETE; cut100→cut105 |
| Quan sát | Dòng đã chấp nhận, bị lỗi, nhận lại; khóa và payload | 7 receipts, 3 applied, 2 replay, 2 lỗi |
| Bằng chứng sửa | Source-line ID, raw fingerprint, payload đúng, artifact độc lập | L103/L104 gắn SRC-CUT105-v1 |
| Tác động | Request mới hơn, đích, báo cáo và cut đã tiêu thụ | R2; báo cáo giả lập còn ở trạng thái part |
| Quyền và kết luận | Phạm vi được duyệt, người chịu trách nhiệm, hold/pass, giới hạn | LAB-ALLOW-01 chỉ là giấy duyệt hư cấu |

Không ghi hostname, mật khẩu, cookie, connection string hoặc toàn bộ chứng từ thật vào biên bản học tập. Danh tính cần đủ để phân biệt đối tượng mà không mở rộng quyền xem dữ liệu.

### 4.1. Màu xanh có thể đi cùng dòng bị loại

Tài liệu SAP về error handling liệt kê các cách xử lý khác nhau, trong đó có lựa chọn cập nhật phần hợp lệ, ghi error stack và trạng thái thành công. Bởi vậy cần xem cả cấu hình, tập dòng lỗi và khả năng báo cáo, không chỉ màu request. Tên tùy chọn và giới hạn phụ thuộc release/runtime; trang được dẫn là tài liệu BW/4HANA 2021. [SAP Help: Options for Error Handling](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00)

Trong lab, phần hợp lệ đã được đưa vào object current để dễ quan sát tác động. Đây là giả định fixture, không phải kết luận rằng mọi DTP hoặc mọi cấu hình aDSO đều để phần hợp lệ sẵn sàng cho reporting theo đúng cách đó. Trạng thái SAP thật còn phải được xác minh độc lập.

### 4.2. Kết quả không rõ khác với lỗi đã biết

Nếu lần trước mất phản hồi sau bước có thể đã ghi, không được dùng “chưa thấy thành công” làm bằng chứng chưa ghi. Hồ sơ cần xác định trạng thái đã ghi hoặc điểm chặn an toàn theo cơ chế được hỗ trợ. Trong lúc chưa rõ, kết luận là HOLD_EVIDENCE, không phải tự chọn retry hay rollback để xem chuyện gì xảy ra.

Cũng phải phân biệt “nguồn không còn phát lại được” với “nguồn chưa được kiểm tra khả năng phát lại”. Trạng thái đầu là hạn chế đã có bằng chứng; trạng thái sau là thiếu bằng chứng. Không gom cả hai thành một nhãn `false` rồi quyết định khôi phục từ dữ liệu khác kỳ.

### 4.3. Luồng rà soát hồ sơ, không phải luồng thực thi SAP

```mermaid
flowchart TD
  A["Hồ sơ request, scope và cut"] --> B{"Có phê duyệt đúng phạm vi?"}
  B -->|Chưa| H["HOLD_AUTHORIZATION"]
  B -->|Có trong lab| C{"Đã biết phần ghi và phụ thuộc?"}
  C -->|Chưa| I["HOLD_EVIDENCE hoặc HOLD_DEPENDENCY"]
  C -->|Đã có bằng chứng| D{"Nhánh đang đánh giá?"}
  D -->|Retry| E["Kiểm nguyên nhân và hợp đồng phát lại"]
  D -->|Correction| F["Ràng buộc raw, artifact, trường được sửa"]
  D -->|Rollback| G["Kiểm loại aDSO, log và thứ tự request"]
  E --> J{"Đủ điều kiện của nhánh?"}
  F --> J
  G --> J
  J -->|Không| K["Giữ HOLD hoặc ngoài khả năng kế hoạch"]
  J -->|Có| L["CANDIDATE_REVIEW, không thực thi"]
  L --> M["Đối chiếu lab theo K, payload, nhóm và cut"]
  M --> N["Bàn giao kết quả và phần SAP chưa xác minh"]
```

Nhánh rollback không đi qua `repairBatch`: hàm đó chỉ xử lý correction trên object. Luồng kết thúc ở hồ sơ và phép tính ngoại tuyến; một quyết định có điều kiện không tự mở quyền thực hiện trên hệ thống thật. Phạm vi kỹ thuật request-by-request còn phụ thuộc lựa chọn activation được tài liệu mô tả, không chỉ nhãn Standard.

## 5. Fixture RECOVERY-009: chứng minh điều gì được phép sửa

### 5.1. Grain, khóa và quy ước đơn vị

Một dòng current là trạng thái hiện hành của một item chứng từ trong đúng nguồn, client, công ty, năm tài chính và ledger. Khóa đầy đủ:

`K = [source, client, company, fiscalYear, document, item, ledger]`.

Mã luôn là primitive string, giữ số không đầu. `dept`, `currency`, `amount` và `version` không thuộc K. Version dùng cho thứ tự ảnh của fixture, không phải định nghĩa version SAP. Amount là số nguyên an toàn, có dấu: VND dùng đồng trong lab, USD dùng cent. Không cộng hai currency, không quy đổi hoặc áp thang USD lên VND.

### 5.2. Danh mục K bất biến

| Ref | source | client | company | fiscalYear | document | item | ledger |
|---|---|---|---|---|---|---|---|
| A | S4A | 100 | 1000 | 2026 | 510001 | 001 | 0L |
| B | S4A | 100 | 1000 | 2026 | 510001 | 002 | 0L |
| C | S4A | 100 | 1000 | 2026 | 510002 | 001 | 0L |
| D | S4A | 100 | 2000 | 2026 | 510001 | 001 | 0L |
| E | S4A | 100 | 1000 | 2026 | 510003 | 001 | 0L |
| F | S4A | 200 | 1000 | 2026 | 510001 | 001 | 0L |
| G | S4B | 100 | 1000 | 2026 | 510001 | 001 | 0L |
| H | S4A | 100 | 1000 | 2026 | 510004 | 001 | 0L |
| I | S4A | 100 | 1000 | 2026 | 510005 | 001 | 0L |

A, D, F và G có document/item giống nhau nhưng thuộc namespace khác. Correction thiếu source/client/company không được phép mượn K của một dòng cùng tên document.

### 5.3. Current C0 đã được xác nhận trong fixture

| Ref | version | dept | currency | amount |
|---|---:|---|---|---:|
| A | 1 | SALES | VND | 100000 |
| B | 1 | FIN | VND | -20000 |
| C | 1 | SALES | USD | 10000 |
| D | 1 | SALES | VND | 30000 |
| E | 1 | SALES | VND | 0 |
| F | 1 | SALES | VND | 5000 |
| G | 1 | SALES | VND | 7000 |
| H | 1 | OPS | VND | 8000 |

C0 có tám K, VND 130000 và USD 10000 cent. E có tiền bằng không nhưng vẫn là dòng hợp lệ. Không được bỏ E để làm gọn bộ đối chiếu.

### 5.4. Những gì đã được giao trong R1/RUN1

`AFTER` thay toàn payload hiện hành; `DELETE` chỉ chứa đủ K và version cao hơn. Raw không được sửa đè; correction có bản ghi riêng.

| Receipt | sourceLine | eventId | Ref | mode | version | dept | currency | raw amount | Quan sát |
|---|---|---|---|---|---:|---|---|---|---|
| 1 | L101 | E101 | A | AFTER | 2 | SALES | VND | 120000 số | APPLIED |
| 2 | L102 | E102 | B | AFTER | 2 | FIN | VND | -15000 số | APPLIED |
| 3 | L103 | E103 | I | AFTER | 1 | OPS | VND | "25000" chuỗi | AMOUNT |
| 4 | L104 | E104 | H | DELETE | 2 | — | — | không có | KEY: chỉ có 5 thành phần K |
| 5 | L105 | E105 | C | AFTER | 2 | SALES | USD | 11000 số | APPLIED |
| 6 | L101 | E101 | A | AFTER | 2 | SALES | VND | 120000 số | DUPLICATE |
| 7 | L105 | E105 | C | AFTER | 2 | SALES | USD | 11000 số | DUPLICATE |

Phân hoạch lần nhận: `7 = 3 APPLIED + 2 DUPLICATE + 2 ERROR`. Năm sourceLine duy nhất gồm ba dòng đã xử lý và hai dòng lỗi. Hai duplicate không phải hai chứng từ mới, không giải quyết L103/L104 và không được dùng để bù số lượng dòng lỗi.

### 5.5. Artifact correction độc lập

Artifact `SRC-CUT105-v1` xác nhận từ nguồn tổng hợp rằng hai bản ghi đúng là:

| correctionId | sourceLine | eventId | Ref | mode | version | dept | currency | amount đúng | Phạm vi sửa |
|---|---|---|---|---|---:|---|---|---:|---|
| C103 | L103 | E103 | I | AFTER | 1 | OPS | VND | 25000 | Chuỗi thành số theo đúng giá trị được nguồn xác nhận |
| C104 | L104 | E104 | H | DELETE | 2 | — | — | không có | Bổ sung item/ledger vào K theo danh mục nguồn |

Raw fingerprint là chuỗi JSON chính xác của object raw trong mã; đây chỉ là cơ chế ràng buộc nội dung lab, **không phải chữ ký mật mã**. Correction giữ nguyên `sourceLine` và `eventId`, tham chiếu raw fingerprint cũ, có correctionId riêng và bằng chứng đúng cut. Nếu một trường khác bị thay không có trong artifact, từ chối thay vì chọn giá trị làm tổng đẹp hơn.

`LAB-ALLOW-01` trong mã chỉ cho phép hai sourceLine `L103`, `L104` trên `R1`, với artifact `SRC-CUT105-v1`. Token hư cấu này không cấp quyền thực cho người học hoặc chương trình. Không dùng token này làm mẫu để vượt quy trình phê duyệt thật.

## 6. Tính trạng thái đúng trước khi chạy mã

### 6.1. Phần đã áp dụng chưa phải R1 đầy đủ

Sau ba event hợp lệ của R1, A tăng 20000 VND, B từ −20000 lên −15000 nên tăng 5000 VND, C tăng 1000 USD-cent. H vẫn còn và I chưa tồn tại. Current `PART` có tám K, VND 155000 và USD 11000 cent, còn hai lỗi.

Sau correction, I thêm 25000 VND và H bị xóa 8000 VND. Vì vậy current `C1` vẫn có tám dòng nhưng VND thành 172000. Count không đổi che giấu việc một K mới thay một K cũ; phải xem tập K và payload.

| Mốc | Current K | VND | USD-cent | Lỗi chưa xử lý |
|---|---:|---:|---:|---:|
| C0 trước R1 | 8 | 130000 | 10000 | 0 |
| PART sau phần hợp lệ R1 | 8 | 155000 | 11000 | 2 |
| C1 sau hai correction đúng | 8 | 172000 | 11000 | 0 |
| C1 sau phát lại hai correction | 8 | 172000 | 11000 | 0 |
| C2 sau R2 hợp lệ | 8 | 182000 | 11000 | 0 |

Không gán nhãn C1 cho PART chỉ vì cả hai cùng tám dòng. Cut105 là phạm vi kỳ vọng, nhưng PART chưa chứng minh đủ năm event của cut đó. Trong hồ sơ, ghi `cut105 incomplete`, không nâng watermark hoàn thành.

### 6.2. Snapshot C1 kỳ vọng độc lập

| Ref | version | dept | currency | amount |
|---|---:|---|---|---:|
| A | 2 | SALES | VND | 120000 |
| B | 2 | FIN | VND | -15000 |
| C | 2 | SALES | USD | 11000 |
| D | 1 | SALES | VND | 30000 |
| E | 1 | SALES | VND | 0 |
| F | 1 | SALES | VND | 5000 |
| G | 1 | SALES | VND | 7000 |
| I | 1 | OPS | VND | 25000 |

H không còn dòng current, nhưng version cuối của H được giữ trong cấu trúc versions của lab để ngăn ảnh cũ làm H sống lại. Đây là thiết kế oracle, không phải yêu cầu tạo bảng tombstone trong SAP.

### 6.3. Các bucket để không che sai phạm vi

| source | client | company | currency | C1 count | C1 amount |
|---|---|---|---|---:|---:|
| S4A | 100 | 1000 | VND | 4 | 130000 |
| S4A | 100 | 1000 | USD | 1 | 11000 |
| S4A | 100 | 2000 | VND | 1 | 30000 |
| S4A | 200 | 1000 | VND | 1 | 5000 |
| S4B | 100 | 1000 | VND | 1 | 7000 |

Bucket đầu gồm A=120000, B=−15000, E=0 và I=25000, tổng 130000 VND. Việc giảm A đi 1000 và tăng I thêm 1000 giữ cả tổng VND lẫn tổng bucket đầu. Do đó ngay cả đối chiếu bucket đúng vẫn chưa thay được so payload theo K.

### 6.4. Request mới hơn và đích đọc là những bằng chứng khác nhau

R2 trong lab có E106 cập nhật A thành 125000/version 3 và E107 cập nhật D thành 35000/version 2. C2 bằng C1 cộng 10000 VND, thành 182000. Nếu đang xem xét rollback R1 đã activation sau khi R2 tồn tại, không được lập kế hoạch chỉ cho R1 rồi giả định R2 vẫn có nghĩa độc lập.

Trong nhánh thiết kế rollback của bài, hồ sơ Standard+Write Change Log đã giữ đủ bằng chứng và xác nhận thứ tự `[R1,R2]`. Phạm vi cần trình xét là cả R1 và R2; trạng thái khôi phục tham chiếu là C0, không phải C1. Mã chỉ tạo một mảng phạm vi để phân tích, **không thực hiện rollback**.

Một đích báo cáo còn giữ PART có VND 155000/USD 11000-cent sẽ không tự thành C1 khi current đã sửa. Chênh lệch C1−PART là 17000 VND. Cần ghi rõ cut/bản kết quả đích và so từng khóa; không sửa tổng của đích để khớp mà bỏ qua việc H vẫn còn/I còn thiếu.

## 7. Oracle JavaScript: xử lý object giả lập, không xử lý SAP

Đoạn mã sau tự chứa, chỉ cần JavaScript hỗ trợ `structuredClone`, `Map` và `Set` như Node.js 24. Không có thao tác file, mạng, shell, database, tài khoản hoặc SAP SDK. Tên hàm `repairBatch` chỉ áp dụng hai correction cho object lab; `reviewPlan` chỉ tạo kết luận hồ sơ. Không thể dùng đoạn mã để điều khiển hệ thống thật.

Expected C1 là literal độc lập; không lấy output của `applyOne` để tạo expected. Raw, correction, snapshot và plan đều được giữ tách biệt. Các assertion phía cuối gồm ca đúng và ca cố ý sai để kiểm tra bản thân tiêu chuẩn đối chiếu.

```javascript
"use strict";
let checks=0;
const ok=(p,m)=>{checks++;if(!p)throw Error("ASSERT "+m);};
const j=x=>JSON.stringify(x);
const eq=(a,b)=>j(a)===j(b);
const cp=x=>structuredClone(x);
const fail=c=>{throw Error(c);};
const own=(x,k)=>Object.prototype.hasOwnProperty.call(x,k);
const keys={
 A:["S4A","100","1000","2026","510001","001","0L"],
 B:["S4A","100","1000","2026","510001","002","0L"],
 C:["S4A","100","1000","2026","510002","001","0L"],
 D:["S4A","100","2000","2026","510001","001","0L"],
 E:["S4A","100","1000","2026","510003","001","0L"],
 F:["S4A","200","1000","2026","510001","001","0L"],
 G:["S4B","100","1000","2026","510001","001","0L"],
 H:["S4A","100","1000","2026","510004","001","0L"],
 I:["S4A","100","1000","2026","510005","001","0L"]
};
function key(k){
 if(!Array.isArray(k)||k.length!==7||
    ![0,1,2,3,4,5,6].every(i=>own(k,i)&&typeof k[i]==="string"))fail("KEY");
 if(!/^(S4A|S4B)$/.test(k[0])||!/^\d{3}$/.test(k[1])||
    !/^\d{4}$/.test(k[2])||k[3]!=="2026"||!/^\d{6}$/.test(k[4])||
    !/^\d{3}$/.test(k[5])||k[6]!=="0L")fail("KEY");
 return j(k);
}
function validate(e){
 if(!e||typeof e!=="object"||Array.isArray(e))fail("EVENT");
 if(typeof e.id!=="string"||!/^E\d{3}$/.test(e.id)||
    typeof e.line!=="string"||!/^L\d{3}$/.test(e.line))fail("IDENTITY");
 key(e.k);
 if(!Number.isSafeInteger(e.v)||e.v<1)fail("VERSION");
 if(e.mode!=="AFTER"&&e.mode!=="DELETE")fail("MODE");
 const fields=e.mode==="AFTER"?["id","line","k","v","mode","dept","currency","amount"]:
    ["id","line","k","v","mode"];
 if(Object.keys(e).length!==fields.length||!fields.every(f=>own(e,f)))fail("SHAPE");
 if(e.mode==="AFTER"){
  if(typeof e.dept!=="string"||!["SALES","FIN","OPS"].includes(e.dept))fail("DEPT");
  if(typeof e.currency!=="string"||!["VND","USD"].includes(e.currency))fail("CURRENCY");
  if(!Number.isSafeInteger(e.amount))fail("AMOUNT");
 }
}
const base=[
 ["A",1,"SALES","VND",100000],["B",1,"FIN","VND",-20000],
 ["C",1,"SALES","USD",10000],["D",1,"SALES","VND",30000],
 ["E",1,"SALES","VND",0],["F",1,"SALES","VND",5000],
 ["G",1,"SALES","VND",7000],["H",1,"OPS","VND",8000]
];
const expectedC1=[
 ["A",2,"SALES","VND",120000],["B",2,"FIN","VND",-15000],
 ["C",2,"SALES","USD",11000],["D",1,"SALES","VND",30000],
 ["E",1,"SALES","VND",0],["F",1,"SALES","VND",5000],
 ["G",1,"SALES","VND",7000],["I",1,"OPS","VND",25000]
];
const rowsFrom=arr=>arr.map(([r,v,dept,currency,amount])=>
 ({k:cp(keys[r]),v,dept,currency,amount}));
function start(){
 const rows=new Map(),versions=new Map();
 for(const r of rowsFrom(base)){
  const k=key(r.k);if(rows.has(k))fail("DUPLICATE_BASELINE");
  rows.set(k,r);versions.set(k,r.v);
 }
 return {rows,versions,seen:new Map(),pending:new Map(),resolved:new Map(),audit:[]};
}
const event=(id,line,ref,v,mode,dept,currency,amount)=>mode==="AFTER"?
 {id,line,k:cp(keys[ref]),v,mode,dept,currency,amount}:
 {id,line,k:cp(keys[ref]),v,mode};
const e101=event("E101","L101","A",2,"AFTER","SALES","VND",120000);
const e102=event("E102","L102","B",2,"AFTER","FIN","VND",-15000);
const raw103=event("E103","L103","I",1,"AFTER","OPS","VND","25000");
const raw104=event("E104","L104","H",2,"DELETE");raw104.k=raw104.k.slice(0,5);
const e105=event("E105","L105","C",2,"AFTER","SALES","USD",11000);
const deliveries=[e101,e102,raw103,raw104,e105,cp(e101),cp(e105)];
const canonical103=event("E103","L103","I",1,"AFTER","OPS","VND",25000);
const canonical104=event("E104","L104","H",2,"DELETE");
const corrections=[
 {cid:"C103",line:"L103",evidence:"SRC-CUT105-v1",raw:j(raw103),value:canonical103},
 {cid:"C104",line:"L104",evidence:"SRC-CUT105-v1",raw:j(raw104),value:canonical104}
];
const token={id:"LAB-ALLOW-01",request:"R1",action:"CORRECT_FIXTURE",
 evidence:"SRC-CUT105-v1",lines:["L103","L104"]};
function applyOne(s,e){
 validate(e);
 const k=key(e.k),sig=j(e),old=s.seen.get(e.id);
 if(old!==undefined){if(old!==sig)fail("EVENT_ID_CONFLICT");return "DUPLICATE";}
 if(e.v<=(s.versions.get(k)||0))fail("STALE_VERSION");
 if(e.mode==="DELETE"&&!s.rows.has(k))fail("DELETE_ABSENT");
 if(e.mode==="DELETE")s.rows.delete(k);
 else s.rows.set(k,{k:cp(e.k),v:e.v,dept:e.dept,currency:e.currency,amount:e.amount});
 s.versions.set(k,e.v);s.seen.set(e.id,sig);return "APPLIED";
}
function receive(input,list){
 const s=cp(input),receipt=[];
 for(const e of list){
  try{receipt.push(applyOne(s,e));}
  catch(err){
   if(!["AMOUNT","KEY"].includes(err.message))throw err;
   if(s.pending.has(e.line))fail("REPEATED_RAW_ERROR");
   s.pending.set(e.line,{raw:j(e),eventId:e.id,reason:err.message});
   receipt.push("ERROR:"+err.message);
  }
 }
 return {state:s,receipt};
}
function repairBatch(input,list,allow){
 if(!eq(allow,token))fail("AUTHORIZATION");
 const s=cp(input),result=[];
 for(const c of list){
  const expected=corrections.find(x=>x.cid===c.cid);
  if(!expected||!eq(c,expected))fail("CORRECTION_EVIDENCE");
  if(!allow.lines.includes(c.line)||c.value.line!==c.line)fail("CORRECTION_SCOPE");
  if(s.resolved.has(c.line)){
   if(s.resolved.get(c.line)!==j(c))fail("CORRECTION_CONFLICT");
   result.push("DUPLICATE");continue;
  }
  const p=s.pending.get(c.line);
  if(!p||p.raw!==c.raw||p.eventId!==c.value.id)fail("PROVENANCE");
  const r=applyOne(s,c.value);
  if(r!=="APPLIED")fail("CORRECTION_NOT_NEW");
  s.pending.delete(c.line);s.resolved.set(c.line,j(c));
  s.audit.push({cid:c.cid,line:c.line,raw:c.raw,corrected:j(c.value),evidence:c.evidence});
  result.push(r);
 }
 return {state:s,result};
}
function totals(rows){
 const r={VND:0,USD:0};for(const x of rows)r[x.currency]+=x.amount;return r;
}
function buckets(rows){
 const m=new Map();for(const r of rows){
  const k=j([r.k[0],r.k[1],r.k[2],r.currency]);
  const a=m.get(k)||[0,0];a[0]++;a[1]+=r.amount;m.set(k,a);
 }return [...m].sort((a,b)=>a[0].localeCompare(b[0]));
}
function diff(actual,expected){
 const make=rs=>{const m=new Map();for(const r of rs){const k=key(r.k);
   if(m.has(k))fail("DUPLICATE_SNAPSHOT");m.set(k,j(r));}return m;};
 const a=make(actual),b=make(expected);
 return {missing:[...b.keys()].filter(k=>!a.has(k)),extra:[...a.keys()].filter(k=>!b.has(k)),
   changed:[...b.keys()].filter(k=>a.has(k)&&a.get(k)!==b.get(k))};
}
const clean=d=>!d.missing.length&&!d.extra.length&&!d.changed.length;
const data=s=>[...s.rows.values()];
const fingerprint=s=>j({rows:[...s.rows].sort(),versions:[...s.versions].sort(),
 seen:[...s.seen].sort(),pending:[...s.pending].sort(),resolved:[...s.resolved].sort(),audit:s.audit});
function reject(fn,code,s){
 const before=fingerprint(s);let got="NO_ERROR";try{fn();}catch(e){got=e.message;}
 ok(got===code,"expected "+code+" got "+got);
 ok(fingerprint(s)===before,"input immutable after "+code);
}
// These are offline dossier gates, not permissions or SAP operations.
function reviewPlan(p){
 if(p.authorized!==true)return {status:"HOLD_AUTHORIZATION"};
 if(p.evidenceComplete!==true||p.writesKnown!==true)return {status:"HOLD_EVIDENCE"};
 if(p.dependenciesKnown!==true)return {status:"HOLD_DEPENDENCY"};
 if(p.action==="RETRY")return p.causeResolved===true&&p.hasDataErrors===false?
   {status:"CANDIDATE_REVIEW",scope:[p.request]}:{status:"HOLD_CAUSE"};
 if(p.action==="CORRECT")return p.correctionEvidence===true?
   {status:"CANDIDATE_REVIEW",scope:[p.request]}:{status:"HOLD_CORRECTION"};
 if(p.action!=="ROLLBACK")return {status:"UNKNOWN_ACTION"};
 if(p.type!=="STANDARD"||p.writeChangeLog!==true)return {status:"OUTSIDE_PLAN_CAPABILITY"};
 if(p.logRetained!==true)return {status:"HOLD_LOG_EVIDENCE"};
 const i=p.orderedRequests.indexOf(p.request);
 if(i<0||new Set(p.orderedRequests).size!==p.orderedRequests.length)return {status:"HOLD_ORDER"};
 return {status:"CANDIDATE_REVIEW",scope:p.orderedRequests.slice(i),
   downstream:"RECONCILIATION_REQUIRED",execute:false};
}
const s0=start(),f0=fingerprint(s0);
ok(eq(totals(data(s0)),{VND:130000,USD:10000}),"baseline totals");
const first=receive(s0,deliveries),part=first.state,fp=fingerprint(part);
ok(fingerprint(s0)===f0,"receive preserved baseline");
ok(eq(first.receipt,["APPLIED","APPLIED","ERROR:AMOUNT","ERROR:KEY","APPLIED","DUPLICATE","DUPLICATE"]),"receipt partition");
ok(part.pending.size===2&&part.seen.size===3,"pending/accepted ids");
ok(data(part).length===8&&eq(totals(data(part)),{VND:155000,USD:11000}),"partial controls");
ok(!clean(diff(data(part),rowsFrom(expectedC1))),"green cannot prove completeness");
const fixed=repairBatch(part,corrections,token),s1=fixed.state;
ok(fingerprint(part)===fp,"repair preserved input");
ok(eq(fixed.result,["APPLIED","APPLIED"]),"two repairs applied");
ok(s1.pending.size===0&&s1.resolved.size===2&&s1.audit.length===2,"errors really resolved");
ok(s1.seen.size===5&&data(s1).length===8,"five events eight current keys");
ok(clean(diff(data(s1),rowsFrom(expectedC1))),"literal full-row C1");
ok(eq(totals(data(s1)),{VND:172000,USD:11000}),"C1 currency controls");
const expectedBuckets=[
 [j(["S4A","100","1000","VND"]),[4,130000]],
 [j(["S4A","100","1000","USD"]),[1,11000]],
 [j(["S4A","100","2000","VND"]),[1,30000]],
 [j(["S4A","200","1000","VND"]),[1,5000]],
 [j(["S4B","100","1000","VND"]),[1,7000]]
].sort((a,b)=>a[0].localeCompare(b[0]));
ok(eq(buckets(data(s1)),expectedBuckets),"independent buckets");
const replay=repairBatch(s1,cp(corrections),cp(token));
ok(eq(replay.result,["DUPLICATE","DUPLICATE"]),"repair replay");
ok(fingerprint(replay.state)===fingerprint(s1),"replay no audit or state duplication");
const later=[event("E106","L106","A",3,"AFTER","SALES","VND",125000),
 event("E107","L107","D",2,"AFTER","SALES","VND",35000)];
const s2=receive(s1,later).state;
ok(eq(totals(data(s2)),{VND:182000,USD:11000})&&data(s2).length===8,"R2 controls");
const offsets=data(cp(s1));offsets.find(r=>eq(r.k,keys.A)).amount-=1000;
offsets.find(r=>eq(r.k,keys.I)).amount+=1000;
ok(eq(totals(offsets),totals(data(s1)))&&eq(buckets(offsets),buckets(data(s1))),"offsets fool totals and buckets");
ok(diff(offsets,rowsFrom(expectedC1)).changed.length===2,"offsets caught by payload");
const noZero=data(s1).filter(r=>!eq(r.k,keys.E));
ok(eq(totals(noZero),totals(data(s1)))&&diff(noZero,rowsFrom(expectedC1)).missing.length===1,"missing zero caught");
const replaced=data(cp(s1));replaced.find(r=>eq(r.k,keys.I)).k[4]="599999";
const rd=diff(replaced,rowsFrom(expectedC1));
ok(rd.missing.length===1&&rd.extra.length===1&&eq(totals(replaced),totals(data(s1))),"replacement key caught");
reject(()=>repairBatch(part,corrections,{...token,lines:["L103"]}),"AUTHORIZATION",part);
const badEvidence=cp(corrections);badEvidence[0].value.amount=26000;
reject(()=>repairBatch(part,badEvidence,token),"CORRECTION_EVIDENCE",part);
const badRaw=cp(part);badRaw.pending.get("L103").raw="not-original";
reject(()=>repairBatch(badRaw,corrections,token),"PROVENANCE",badRaw);
const secondBad=cp(corrections);secondBad[1].evidence="OTHER-CUT";
reject(()=>repairBatch(part,secondBad,token),"CORRECTION_EVIDENCE",part);
const conflict=cp(e101);conflict.amount=120001;
reject(()=>receive(s1,[conflict]),"EVENT_ID_CONFLICT",s1);
const stale=event("E109","L109","H",1,"AFTER","OPS","VND",8000);
reject(()=>receive(s1,[stale]),"STALE_VERSION",s1);
const absent=event("E110","L110","H",3,"DELETE");
reject(()=>receive(s1,[absent]),"DELETE_ABSENT",s1);
const wrongCurrency=cp(e101);wrongCurrency.id="E111";wrongCurrency.line="L111";
wrongCurrency.v=3;wrongCurrency.currency=["VND"];
reject(()=>receive(s1,[wrongCurrency]),"CURRENCY",s1);
const badDelete=event("E112","L112","A",3,"DELETE");badDelete.amount=0;
reject(()=>receive(s1,[badDelete]),"SHAPE",s1);
reject(()=>diff([...data(s1),data(s1)[0]],rowsFrom(expectedC1)),"DUPLICATE_SNAPSHOT",s1);
const plan={action:"ROLLBACK",request:"R1",authorized:true,evidenceComplete:true,
 writesKnown:true,dependenciesKnown:true,type:"STANDARD",writeChangeLog:true,
 logRetained:true,orderedRequests:["R1","R2"]};
const r=reviewPlan(plan);
ok(r.status==="CANDIDATE_REVIEW"&&eq(r.scope,["R1","R2"])&&r.execute===false,"rollback scope only no execution");
ok(reviewPlan({...plan,type:"DATA_MART"}).status==="OUTSIDE_PLAN_CAPABILITY","no Data Mart promise");
ok(reviewPlan({...plan,writeChangeLog:false}).status==="OUTSIDE_PLAN_CAPABILITY","requires configured log");
ok(reviewPlan({...plan,logRetained:false}).status==="HOLD_LOG_EVIDENCE","configuration not retention");
ok(reviewPlan({...plan,authorized:false}).status==="HOLD_AUTHORIZATION","scope approval required");
ok(reviewPlan({...plan,writesKnown:false}).status==="HOLD_EVIDENCE","unknown prior write");
ok(reviewPlan({...plan,dependenciesKnown:false}).status==="HOLD_DEPENDENCY","unknown target");
ok(reviewPlan({...plan,orderedRequests:["R2"]}).status==="HOLD_ORDER","missing request order");
ok(reviewPlan({...plan,action:"RETRY",causeResolved:true,hasDataErrors:false}).status==="CANDIDATE_REVIEW","technical retry candidate");
ok(reviewPlan({...plan,action:"RETRY",causeResolved:true,hasDataErrors:true}).status==="HOLD_CAUSE","retry not data correction");
ok(reviewPlan({...plan,action:"CORRECT",correctionEvidence:false}).status==="HOLD_CORRECTION","correction evidence missing");
ok(fingerprint(s0)===f0&&fingerprint(part)===fp,"original fixtures still intact");
console.log(JSON.stringify({checks,receipts:first.receipt.length,pending:part.pending.size,
 current:data(s1).length,totals:totals(data(s1)),rollbackScope:r.scope,execute:r.execute}));
```

### 7.1. Những gì oracle kiểm tra và không kiểm tra

`receive` lưu phần lỗi vào pending và trả bản sao trạng thái. `repairBatch` chỉ chấp nhận correction khớp artifact nguyên vẹn, provenance gốc và token hư cấu đúng phạm vi. Nếu correction thứ hai sai, bản sao trung gian bị loại khi hàm throw; input PART không bị thay thành trạng thái sửa nửa chừng. Đây là tính chất của hàm thuần object trong bài, không phải bảo đảm transaction của SAP.

`resolved` dùng sourceLine để nhận lại cùng correction mà không áp lần hai. `seen` dùng eventId kèm toàn payload để phân biệt replay với xung đột. `versions` chặn ảnh cũ của H sau delete. Ba cấu trúc trả lời ba câu hỏi khác nhau; không thay chúng bằng một cột request ID hoặc bằng kiểm tra amount có đổi hay không.

Oracle không mô phỏng package boundary, thứ tự lỗi theo semantic key của DTP, thời điểm activation, change log vật lý, ACK nguồn, retention, khóa đồng thời, crash recovery hoặc authorization SAP. Trường `orderedRequests` trong plan là bằng chứng nhập vào đã xác nhận của lab, không phải đồ thị được mã tự khám phá từ hệ thống. Chỉ khi biết phạm vi đó mới có thể trình xét, chưa phải được thực hiện.

### 7.2. Các phản chứng cần đọc được bằng lời

| Ca âm | Điều vẫn nhìn đúng | Điều sai phải phát hiện |
|---|---|---|
| A giảm 1000, I tăng 1000 | Currency totals, namespace bucket, số dòng | Hai payload theo K |
| Bỏ E=0 | Tổng tiền | Thiếu một K hợp lệ |
| Đổi document của I sang 599999 | Tổng tiền, số dòng | Một missing, một extra |
| Correction amount thành 26000 | Có đúng sourceLine | Không khớp artifact nguồn độc lập |
| Giữ correction nhưng thay raw fingerprint | Payload cuối có thể đúng | Mất ràng buộc provenance |
| Correction thứ hai sai cut | Correction thứ nhất hợp lệ | Cả batch không được làm input sửa nửa chừng |
| E101 cùng ID nhưng amount khác | Tên event quen thuộc | Xung đột danh tính |
| H ảnh version 1 đến lại sau delete version 2 | Khóa từng tồn tại | Ảnh cũ không được phục sinh current |
| Currency là array chứa VND | Khi in ra có thể giống chữ VND | Sai kiểu, không được ép ngầm |
| Snapshot chứa trùng một K | Tổng có thể bị điều chỉnh cho khớp | Snapshot không có grain duy nhất |

## 8. Sản phẩm mẫu: hồ sơ quyết định RECOVERY-009

### 8.1. Bối cảnh, đầu vào và quyết định đầu-cuối

Người rà soát dữ liệu nhận hồ sơ R1/RUN1 của `LAB_ADSO_STD`. Đầu vào gồm C0 tám K, bảy receipt của năm sourceLine, hai raw lỗi, artifact `SRC-CUT105-v1`, token hư cấu `LAB-ALLOW-01` và snapshot C1 độc lập. Theo dữ kiện lab, phần hợp lệ đã có trong PART nhưng L103/L104 chưa được giải quyết. Đích báo cáo còn giữ PART; không có bằng chứng runtime hoặc phê duyệt SAP thật.

Quyết định **chỉ trong fixture** là hoàn tất hai correction theo artifact, không retry toàn bộ để đoán trạng thái đã ghi và không trộn nhánh rollback vào kết quả correction. Các bước object và kết quả đã được oracle kiểm ở mục 7. Sản phẩm bàn giao gồm biên bản dưới đây cùng bảng đối chiếu, đủ để người khác kiểm lại phạm vi thay vì chỉ đọc chữ PASS.

### 8.2. Biên bản correction mẫu

```text
Hồ sơ: RECOVERY-009 / C1, dữ liệu hư cấu.
Đối tượng lab: LAB_ADSO_STD; request R1; quan sát RUN1.
Raw scope: 5 sourceLine duy nhất, 7 receipts; cut100→cut105 dự kiến.
PART: 3 applied, 2 replay, 2 lỗi; current8/VND155000/USD11000-cent.
Correction: C103 cho L103, C104 cho L104; artifact SRC-CUT105-v1.
Phê duyệt: LAB-ALLOW-01 là fixture, không có giá trị trên SAP thật.
C1: current8/VND172000/USD11000-cent; H vắng, I có, E=0 còn.
Full-row diff với snapshot độc lập: missing0/extra0/changed0.
Correction replay: 2 duplicate, không tăng tiền, dòng hoặc audit correction.
Đích báo cáo cũ ở PART: chưa được coi khớp C1, chênh17000VND.
Kết luận: PASS logic fixture; quyền/runtime/hiệu năng SAP NOT_EXECUTED.
Không có thao tác hệ thống, load, activation, rollback hoặc publish thật.
```

Một biên bản tốt không chỉ ghi “đã sửa hai lỗi”. Nó giữ cả tổng trước/sau, tập K thay đổi, provenance và điều còn chưa được xác nhận. Hai lỗi có thể bù trừ tiền hoặc không đổi row count; kết luận cần mạnh hơn một con số.

| Thành phần bàn giao | Kết quả đã xác định trong lab | Điều chưa được kết luận |
|---|---|---|
| Phân hoạch R1 | 7 receipt = 3 APPLIED + 2 DUPLICATE + 2 ERROR; 5 sourceLine duy nhất | Không suy technical/overall status SAP thật |
| Tác động C103 | Thêm I25000 VND theo artifact; không sửa A/B/D/F/G để bù | Không chấp nhận giá trị26000 hoặc nguồn khác cut |
| Tác động C104 | Xóa H8000 VND bằng K đầy đủ đã xác nhận | Không xóa khóa cùng document ở namespace khác |
| C1 và provenance | 8 current, 5 event R1 đã áp, pending0, resolved2, audit2; missing0/extra0/changed0 | Không coi pending0 đơn độc là đủ nghiệm thu |
| Tiền và nhóm | 172000 VND/11000 USD-cent; năm bucket đúng mục6.3 cả count và amount | Không tạo một tổng tiền hỗn hợp |
| Nhận lại correction | Hai DUPLICATE; rows/versions/seen/resolved/audit không đổi trong oracle | Không hứa hệ thống thật không ghi receipt log |
| Đích báo cáo | Còn PART, chênh17000 VND; H thừa/I thiếu so C1 | Chưa cho kết luận đích đã đồng bộ hoặc được phát hành |
| R2 là mốc khác | C2 thêm10000 VND so C1, thành182000 VND/11000 USD-cent | Không dùng C2 thay baseline C1 để che sai cut |

**Năm lựa chọn thiết kế và lý do:**

1. **Giữ raw và correction riêng.** Raw cho biết đã nhận gì; correction chỉ được chấp nhận khi khớp artifact và raw reference. Nếu ghi đè raw, người rà soát không thể chứng minh phần đã sửa nằm trong phạm vi được phép.
2. **Tách receipt, event và K.** Hai replay không tạo thêm chứng từ; C103 thêm I và C104 bỏ H làm count cuối vẫn tám. Chỉ so count sẽ bỏ qua thay đổi danh tính quan trọng nhất của lần sửa.
3. **Kiểm quyền trước kết luận kỹ thuật.** Nội dung đúng nhưng thiếu phạm vi L104 vẫn bị từ chối. Token là dữ liệu bài tập để kiểm cổng, không phải cơ chế xác thực hoặc mẫu giấy phép dùng trên SAP.
4. **Dùng bản sao và expected độc lập.** Correction thứ hai sai phải loại kết quả nửa batch, không sửa input PART. So từng payload với literal C1 bắt lỗi A/I bù trừ ngay cả khi năm bucket vẫn khớp.
5. **Bàn giao riêng trạng thái đích và nhánh phục hồi.** Current C1 đúng không làm đích PART tự cập nhật. Rollback `[R1,R2]` là nhánh đánh giá độc lập có C0 làm tham chiếu, không phải một bước đã thực hiện sau correction.

### 8.3. Tiêu chí nghiệm thu và nhánh ngoại lệ

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | C0 và bảy receipt R1 theo đúng fixture | Phân loại và so PART với C1 | 3 applied/2 replay/2 lỗi; current8/VND155000/USD11000-cent; H extra, I missing, còn HOLD về tính đầy đủ |
| AC2 | PART, hai correction đúng artifact/raw và token hư cấu đúng batch | Chạy hàm object rồi so C1 độc lập | pending0, resolved2, audit2; tám K đúng payload, năm bucket đúng, VND172000/USD11000-cent |
| AC3 | C1 đã đạt và hai correction nguyên vẹn nhận lại | Kiểm tính lặp trong bộ nhớ | Hai DUPLICATE; fingerprint toàn trạng thái và audit correction không đổi |
| AC4 | PART, C103 đúng nhưng C104 sai cut; hoặc token chỉ nêu L103 | Xem xét batch sửa | Từ chối theo CORRECTION_EVIDENCE hoặc AUTHORIZATION; input PART giữ nguyên, không hợp thức hóa token/raw |
| AC5 | Số tiền/namespace bucket vẫn khớp nhưng A−1000/I+1000, hoặc thiếu E0 | Kiểm tập K và từng payload | Ca đầu changed2; ca sau missing1 và count giảm; cả hai không nghiệm thu |
| AC6 | Current C1 đúng, đích còn PART; nhánh rollback có thêm R2 | Lập hai phần bàn giao riêng | Đích chưa khớp với chênh17000 VND và H/I; rollback chỉ candidate `[R1,R2]`, execute=false, C0 là tham chiếu |

Ba nhánh dừng cần giữ rõ: **thiếu căn cứ correction** thì không tự điền raw hoặc số tiền; **thiếu log/phụ thuộc** thì giữ HOLD riêng, không sáng tạo lệnh xóa; **Data Mart đã compression** thì ngoài khả năng rollback request của kế hoạch này. Các kết quả `CANDIDATE_REVIEW`, `PASS` và `execute=false` ở đây chỉ mô tả hồ sơ giả lập, không phải quyết định vận hành thật.

### 8.4. Biên bản đánh giá rollback khác biên bản correction

Trong nhánh rollback, ghi rõ R1 đã activation, R2 là request mới hơn trong phạm vi được xác nhận, Standard có Write Change Log và log liên quan còn đủ bằng chứng. Candidate scope là `[R1,R2]`, trạng thái tham chiếu trước R1 là C0. Các đích đã tiêu thụ R1/R2 phải nằm trong hồ sơ tác động và được đối chiếu theo kế hoạch có thẩm quyền.

Không kết hợp kết quả rollback và correction như thể chúng cùng một lần chạy. Nếu chọn trở về C0, không báo tiền172000 của C1 là “sau rollback”. Nếu chọn hoàn tất correction, không tự nói R2 đã được rollback. Mỗi nhánh có đầu vào, quyết định, điểm cắt và kết quả riêng.

Hồ sơ trong bài dừng ở đánh giá. Không có phép xóa, không tính script đảo dấu và không tạo bộ dữ liệu bù để nạp vào Data Mart. Khi khả năng cơ chế không phù hợp, kết luận đúng là ngoài phạm vi kế hoạch hoặc cần thiết kế khác đã được phê duyệt, không sáng tạo một thao tác thay thế tại chỗ.

### 8.5. Nếu nguồn chỉ gửi FULL

Ví dụ độc lập: active có A100/B50 VND, request mới chỉ có A120. Nếu FULL hoàn chỉnh cùng phạm vi đã được xác minh và mô hình hỗ trợ snapshot thích hợp, sự vắng của B mới có thể được đánh giá là biến mất. Nếu partition của B chưa tới, tập chỉ có A120 chưa chứng minh B bị xóa; khi nhận đủ B50, trạng thái đúng là 170 VND chứ không phải120.

Không cộng ví dụ FULL này vào số RECOVERY-009. Fixture chính dùng DELETE tường minh, không thực hiện Snapshot Support. Bài chỉ dùng ví dụ để nhắc rằng completeness là điều kiện của bằng chứng; “thiếu dòng trong tập tôi đang nhìn” không tự là sự kiện xóa nghiệp vụ.

## Lỗi thường gặp và cách sửa

### Chạy lại toàn bộ vì chỉ một phần báo lỗi

Lỗi nằm ở phạm vi nào chưa rõ mà đã mở rộng retry sẽ làm khó phân biệt phát lại hợp lệ, event mới và dữ liệu đã được xử lý. Trước tiên cần hồ sơ request/run/package, trạng thái đích và hợp đồng phát lại. Không dùng thao tác lặp như cách dò xem trước đó đã ghi chưa.

### Đổi overall status để kết thúc sự cố

Overall status không tạo ra L103/L104 còn thiếu. Trong lab, một nhãn xanh vẫn đi cùng PART=155000 VND thay vì C1=172000 VND. Cách sửa tư duy là đặt tiêu chí dữ liệu riêng: hết lỗi có căn cứ, đúng tập K, payload và cut, rồi mới kết luận trạng thái công việc.

### Correction theo tổng tiền

Nếu biết C1 phải có172000 VND, người học có thể tăng A17000 rồi giữ H và không thêm I. Tổng đúng nhưng chứng từ sai. Chỉ dùng correction có nguồn gốc, so toàn dòng với expected độc lập; không đặt mục tiêu “làm tổng khớp bằng mọi cách”.

### Xóa raw sau khi sửa

Raw và corrected trả lời hai câu hỏi khác nhau: đã nhận gì, và căn cứ nào cho phép thay biểu diễn đó? Xóa raw làm mất bằng chứng sửa đúng phạm vi. Ngoài lab, thời hạn giữ phải theo chính sách và quyền được duyệt, không tự giữ vô hạn; provenance tối thiểu cần thiết vẫn phải được thiết kế trước thao tác.

### Lấy Standard có log làm cam kết khôi phục mọi thứ

Cấu hình không chứng minh log còn đủ, order đúng hoặc đích đã được đánh giá. Kế hoạch thiếu log phải dừng ở HOLD_LOG_EVIDENCE. Kế hoạch thiếu phụ thuộc phải dừng ở HOLD_DEPENDENCY. Không giải quyết bằng suy đoán hay copy các bước từ release khác.

### Hứa xóa riêng request đã compression của Data Mart

Đó không phải khả năng tương đương Standard Write Change Log được tài liệu mô tả. Cần giữ ranh giới kiểu đối tượng và trạng thái activation/compression. Không chuyển sang sửa/xóa dòng vật lý hoặc nạp bù âm như một đường tắt.

### Bỏ các dòng zero hoặc gộp namespace

E=0 vẫn là một K cần chứng minh. A/D/F/G phân biệt bằng source/client/company. Một correction có cùng document nhưng khác client không giải quyết đúng lỗi, dù tổng company 1000 tình cờ bằng nhau. Đối chiếu khóa đầy đủ trước khi xem tiền.

### Tuyên bố PASS runtime từ một oracle nhỏ

Oracle chỉ chứng minh một hợp đồng object lab. Nó không đo được quyền SAP, độ bền, retry thật, error stack thật hoặc giới hạn release. Biên bản phải giữ các mục NOT_EXECUTED và chuyển đúng phần thiếu tới người có thẩm quyền, không tự đánh PASS vì mã đã chạy.

## Bài thực hành

### Bài 1. Phân hoạch bằng chứng trước khi sửa

Đầu vào: bảy receipt R1 trong mục 5.4 và C0. Hãy ghi số receipt, sourceLine duy nhất, APPLIED, DUPLICATE và ERROR. Tính current PART theo VND/USD và chỉ rõ hai K nào khác C1 kỳ vọng.

Đầu ra: một bảng đếm, một bảng tiền theo currency và kết luận không quá bốn câu. Không được dùng nhãn request xanh làm bằng chứng đầy đủ.

### Bài 2. Ràng buộc correction với nguồn gốc

Đầu vào: artifact SRC-CUT105-v1, raw L103/L104 và token hư cấu. Xét ba đề nghị: C103 sửa amount thành 26000; C104 giữ đúng artifact nhưng raw fingerprint trong pending đã khác bản lỗi gốc; C103/C104 đúng artifact nhưng token chỉ nêu L103. Mỗi đề nghị thiếu điều kiện nào?

Đầu ra: ba quyết định từ chối/hold, căn cứ và phần cần bổ sung. Không tự sửa token hoặc raw để chương trình cho qua.

### Bài 3. Tính sau correction và sau replay

Đầu vào: PART, hai correction đúng và expected C1. Tính tác động của từng correction tới count, VND và USD; giải thích vì sao count cuối vẫn bằng tám. Sau đó cho hai correction nhận lại lần hai.

Đầu ra: bốn bước, mỗi bước có tiền, row count và số lỗi còn lại. Nêu rõ correction replay có tạo thêm event đã áp dụng hoặc thêm audit correction không theo oracle.

### Bài 4. Phản bác một tổng hoàn toàn khớp

Đầu vào: C1 chuẩn. Ứng viên X giảm A1000 và tăng I1000. Ứng viên Y bỏ E0. Ứng viên Z giữ payload của I nhưng đổi document sang 599999. Hãy dự đoán total, bucket, count và full-row diff.

Đầu ra: ba dòng đánh giá với missing/extra/changed, phép kiểm nào bị qua mặt và phép kiểm nào bắt lỗi. Không cần chạy SAP hoặc sửa snapshot kỳ vọng.

### Bài 5. Chọn nhánh khôi phục có điều kiện

Đầu vào: bốn hồ sơ độc lập. T1 muốn retry, nguyên nhân tạm thời đã hết, không lỗi dữ liệu, trạng thái ghi/phụ thuộc đủ bằng chứng và được duyệt trong lab. T2 giống T1 nhưng không biết lần trước đã ghi chưa. T3 có hai dòng lỗi dữ liệu nhưng muốn retry thay correction. T4 có correction evidence đúng nhưng không có phê duyệt phạm vi.

Đầu ra: một decision table, ghi lý do ngắn và điều kiện còn thiếu. Các trạng thái trong bài chỉ là kết luận hồ sơ, không cấp quyền thực.

### Bài 6. Đánh giá rollback request cũ

Đầu vào: C0→R1→C1→R2→C2. Hồ sơ S có Standard+Write Change Log, đủ log/order/phụ thuộc/phê duyệt hư cấu. Hồ sơ M là Data Mart đã compression. Hồ sơ L giống S nhưng không còn bằng chứng log; hồ sơ D giống S nhưng chưa biết đích đã nhận những gì.

Đầu ra: bốn kết luận, candidate scope nếu có và trạng thái tham chiếu của nhánh rollback S. Giải thích vì sao không giữ R2 ngoài phạm vi chỉ vì người báo sự cố nhắc R1.

### Bài 7. FULL thiếu partition

Đầu vào: ví dụ độc lập A100/B50, tập mới A120; partition chứa B chưa được xác nhận hoàn tất. Người gửi đề nghị coi B đã xóa và kết luận tổng 120. Sau đó artifact đầy đủ xác nhận B50 vẫn có.

Đầu ra: quyết định trước và sau artifact, tổng đúng theo từng thời điểm đủ bằng chứng, và một tiêu chí nghiệm thu để không dùng absence sai. Không cộng số của bài này vào fixture RECOVERY-009.

### Bài 8. Viết biên bản bàn giao ngắn

Đầu vào: toàn bộ kết quả correction lab, đích báo cáo còn ở PART, không có runtime SAP hoặc chữ ký thật. Viết biên bản tối đa 12 dòng nêu đủ danh tính, phạm vi, provenance, số kiểm soát, full-row diff, replay, phần chưa xác minh và việc đích chưa khớp.

Đầu ra phải cho người khác phân biệt PASS logic fixture với chấp thuận vận hành. Không viết đã repair, rollback, phát hành báo cáo hay được cấp quyền trên SAP thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho tám bài thực hành</summary>

### Đáp án 1

Bảy receipt tương ứng năm sourceLine duy nhất. Có ba APPLIED, hai DUPLICATE, hai ERROR; ba event hợp lệ được giữ trong seen, hai dòng lỗi trong pending. PART có tám K, VND 155000 và USD 11000 cent. So C1: H là extra, I là missing; trên giao tập còn lại các payload đã đúng. Không có changed trên giao tập K này, nhưng trạng thái rõ ràng chưa đầy đủ.

VND PART=130000+20000+5000=155000; USD 10000+1000=11000 cent. Không lấy `3+2=5 lần thành công` làm năm event riêng; hai lần nhận lại không giải quyết hai sourceLine lỗi.

### Đáp án 2

C103=26000 không khớp artifact nguồn xác nhận25000, bị CORRECTION_EVIDENCE. C104 với raw fingerprint khác mất provenance ràng buộc bản nhận gốc, bị PROVENANCE khi pending không khớp. Token chỉ L103 không phải đúng phạm vi mẫu đã kê cho batch; oracle từ chối AUTHORIZATION và giữ input PART nguyên trạng.

Phần cần có là correction đúng artifact, raw reference đúng bản lỗi và phê duyệt đúng phạm vi. Không “bổ sung” bằng việc sửa artifact/token trong chương trình để hợp thức hóa. Trong công việc thật, mọi thay đổi căn cứ hoặc phạm vi phải qua đúng người có thẩm quyền.

### Đáp án 3

Trước sửa: tám dòng/VND 155000/USD 11000 cent/hai lỗi. C103 thêm I=25000 nên chín dòng/VND 180000/USD 11000 cent/một lỗi. C104 xóa H=8000 nên tám dòng/VND 172000/USD 11000 cent/không lỗi. Bước trung gian dùng để giải thích số học; hàm batch chỉ trả trạng thái cuối khi toàn batch hợp lệ.

Khi phát lại cả batch, hai kết quả DUPLICATE, tám dòng/VND 172000/USD 11000/không lỗi, seen vẫn năm event R1, resolved và audit vẫn hai. Theo thiết kế lab, replay không thêm audit correction; một hệ thống thật có thể có receipt log riêng ghi việc nhận lại, không được nhầm nó với hai correction mới.

### Đáp án 4

X: tám dòng, VND 172000, USD 11000 và mọi namespace bucket vẫn khớp; changed=2, missing=extra=0. Y: bảy dòng, tổng và bucket sum vẫn khớp nhưng count bucket VND S4A/100/1000 giảm; missing=1, extra=changed=0. Z: tám dòng, tiền/bucket vẫn khớp; missing=1, extra=1, changed=0 trên giao tập.

So payload bắt X, so tập K bắt Y/Z; kiểm tính duy nhất còn bắt duplicate snapshot. Không đổi expected để chứa thiếu sót của ứng viên.

### Đáp án 5

T1 là CANDIDATE_REVIEW cho retry đúng phạm vi, chưa phải thực hiện. T2 HOLD_EVIDENCE vì writesKnown chưa true. T3 HOLD_CAUSE trong bộ phân loại lab: còn lỗi nội dung, nguyên nhân tạm thời hết không sửa được dữ liệu; cần correction evidence hoặc phương án hợp lệ riêng. T4 HOLD_AUTHORIZATION dù nội dung sửa có vẻ đúng. Quyền và kỹ thuật là hai cổng độc lập.

### Đáp án 6

S: CANDIDATE_REVIEW scope `[R1,R2]`, downstream reconciliation required, execute=false; trạng thái tham chiếu trước R1 là C0/tám dòng/VND 130000/USD 10000 cent. M: OUTSIDE_PLAN_CAPABILITY, không hứa xóa riêng request sau compression. L: HOLD_LOG_EVIDENCE, cấu hình không thay bằng chứng log còn giữ. D: HOLD_DEPENDENCY, chưa rõ tác động đích.

R2 làm A125000/D35000 và tổng C2=182000 VND; nó dựa trên chuỗi sau R1. Trong nhánh đã kê, rollback request cũ phải đánh giá cả request mới hơn, không giữ R2 bằng giả định chỉ vì R1 là tên xuất hiện trong ticket.

### Đáp án 7

Trước khi biết partition B hoàn tất, chưa đủ bằng chứng dùng absence để suy delete hoặc công bố120 như current đầy đủ. Sau artifact xác nhận B50, tổng đúng là 170 VND với hai K. Tiêu chí mẫu: chỉ đánh giá khóa vắng như biến mất khi FULL đã được xác nhận hoàn chỉnh theo cùng scope/filter/cut và cấu hình hỗ trợ đã có bằng chứng. Ví dụ độc lập này không đổi172000 của C1.

### Đáp án 8

Một biên bản đủ 12 dòng có thể viết như sau; mọi nhãn dưới đây đều thuộc dữ liệu giả lập:

```text
Hồ sơ RECOVERY-009/C1; object LAB_ADSO_STD; R1/RUN1.
Scope: K bảy chiều và danh mục A–I ở mục5; cut100→cut105.
Input: C0 current8, VND130000/USD10000-cent; raw R1 còn nguyên.
R1: 7 receipts, 5 sourceLine; 3 applied, 2 replay, 2 lỗi.
PART: current8, VND155000/USD11000-cent; lỗi L103/L104.
Căn cứ: SRC-CUT105-v1; C103/C104 gắn raw fingerprint tương ứng.
LAB-ALLOW-01 chỉ là token hư cấu đúng phạm vi, không cấp quyền thật.
C1: current8, VND172000/USD11000-cent; H vắng, I có, E0 còn.
So literal C1: missing0/extra0/changed0; năm namespace bucket khớp.
Replay correction: 2 duplicate, tiền/dòng/audit correction không đổi.
Đích còn PART: H thừa/I thiếu, lệch17000VND; chưa khớp C1.
PASS logic fixture; SAP/quyền/hiệu năng chưa kiểm; không repair/rollback/publish thật.
```

Chênh C1−PART không có phần USD; H/I giải thích row count vẫn tám nhưng danh tính chưa đúng ở đích. Giữ cả provenance và cut giúp người nhận không hiểu nhầm số đúng ở current là số đúng của mọi lớp báo cáo.

Một đáp án viết “đã khôi phục SAP thành công, cho chạy báo cáo” không đạt vì không có bằng chứng runtime hoặc phê duyệt thật. Kết luận đúng chỉ là PASS logic giả lập; chưa thực hiện hệ thống, quyền/phụ thuộc đích còn phải được xác minh trong quy trình thật.

</details>

## Câu hỏi tự kiểm tra

1. Technical status và overall status trả lời cùng một câu hỏi không? Vì sao thay trạng thái không thể thay cho kiểm chứng dữ liệu?
2. Vì sao một ticket chỉ ghi “repair” chưa đủ xác định tác động khi nó có thể nói về DTP request, process chain hoặc metadata?
3. Raw fingerprint bằng JSON trong oracle có phải chữ ký mật mã hoặc bằng chứng nguồn có thẩm quyền không?
4. `resolved`, `seen` và `versions` bảo vệ ba quan hệ nào? Vì sao không thay cả ba bằng request ID?
5. Chọn Write Change Log hôm nay có chứng minh request cũ còn phục hồi được không? Cần phân biệt thêm những bằng chứng gì?
6. Vì sao không thể lấy DTIS làm nơi lưu audit vô thời hạn hoặc coi quyền đọc màn hình là quyền sửa raw?
7. Một hồ sơ trả `CANDIDATE_REVIEW` có nghĩa đã thực hiện khôi phục hay được phép chạy trên SAP chưa? Mã không chứng minh những lớp điều kiện nào?

<details>
<summary>Mở đáp án và giải thích cho bảy câu tự kiểm tra</summary>

1. Không. Hai trạng thái là những góc nhìn kỹ thuật/quản lý được tài liệu phân biệt; đổi overall status không tạo dòng còn thiếu hoặc sửa payload. Trong lab phải kiểm pending, K, payload và cut riêng, không suy từ màu.
2. Ba đối tượng có cơ chế và phạm vi khác nhau: DTP liên quan request/run/package, process chain liên quan process và successor, metadata là cấu trúc đối tượng. Thiếu danh tính/phạm vi thì chưa có đề xuất đủ căn cứ, càng không thể đoán một thao tác chung.
3. Không. Chuỗi JSON chỉ ràng buộc nội dung raw đúng biểu diễn của fixture; nó không chống giả mạo, xác thực người gửi hoặc chứng minh tính đầy đủ nguồn. Artifact và phạm vi duyệt cũng là dữ kiện lab, không được nâng thành xác thực thật.
4. `resolved` nhận diện correction đã xử lý theo sourceLine; `seen` giữ eventId cùng payload để phân biệt replay/xung đột; `versions` chặn ảnh cũ của từng K, kể cả K đã xóa. Request là lớp gom xử lý khác, nên thay thế sẽ mất ít nhất một quan hệ này.
5. Không. Cần tách cấu hình hiện tại, log thực sự còn giữ cho request, phạm vi/thứ tự activation và phụ thuộc đích. Tùy chọn request-by-request cũng cần bằng chứng áp dụng; không lấy một dấu tích hiện tại thay lịch sử đã mất.
6. DTIS có mục đích và vòng đời theo xử lý request, không phải kho audit do bài bảo đảm. Quyền đọc, quyền maintain và chính sách lưu là các điều kiện khác nhau; tự sao lưu hoặc sửa vì đọc được sẽ vượt phạm vi được duyệt.
7. Chưa. Đó chỉ là kết quả kiểm hồ sơ giả lập, không cấp quyền và không thực thi. Mã không xác minh metadata/release thực, log/order do hệ thống chứng thực, phân quyền, phụ thuộc ngoài hồ sơ, transaction, độ bền hoặc runtime SAP.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng object/source/client, scope/cut, request/run/package và câu hỏi đang xét; trạng thái ghi chưa rõ được giữ HOLD_EVIDENCE.
- [ ] Retry, correction và rollback là ba nhánh riêng, có nguyên nhân, điều kiện và đầu ra; không thử lại để dò xem đã ghi chưa.
- [ ] Quyền và bằng chứng được kiểm độc lập; token LAB-ALLOW-01 chỉ là fixture, không biến thành phê duyệt thật.
- [ ] Bảy receipt R1 được phân hoạch đúng3 APPLIED/2 DUPLICATE/2 ERROR và năm sourceLine; duplicate không giải quyết L103/L104.
- [ ] PART đúng8K/VND155000/USD11000-cent nhưng chưa đủ C1; H extra/I missing và hai pending vẫn được công khai.
- [ ] C103/C104 khớp artifact/raw/sourceLine/eventId/phạm vi trường được sửa; batch sai không đổi input PART trong oracle.
- [ ] C1 đủ8K theo literal, H vắng/I có/E0 còn; missing/extra/changed đều0, năm bucket đúng count/amount.
- [ ] Tiền C0/PART/C1/C2 là VND130000/155000/172000/182000, USD10000/11000/11000/11000-cent, không cộng chéo currency.
- [ ] Replay correction trả hai DUPLICATE không tăng resolved/audit correction; conflict, ảnh H cũ, duplicate snapshot, mất zero và bù trừ đều bị bắt.
- [ ] Nhánh rollback chỉ xét Standard có Write Change Log, log/order và phụ thuộc đủ bằng chứng; candidate `[R1,R2]` tham chiếu C0, không hứa Data Mart sau compression tương đương.
- [ ] Đích còn PART được ghi chưa khớp C1 với chênh17000VND và H/I; FULL thiếu partition không bị dùng suy delete.
- [ ] Bàn giao tách PASS logic fixture khỏi SAP/quyền/hiệu năng chưa xác minh; không truy cập bảng vật lý, thay retention, repair, rollback, load hay publish thật.

## 9. Giới hạn áp dụng

Sản phẩm của bài là một quyết định có căn cứ cùng bộ đối chiếu, không phải runbook thao tác SAP. Việc phân loại lỗi, giữ provenance, chốt cut và kiểm toàn dòng có thể dùng làm câu hỏi rà soát. Nhưng tên nút, khả năng repair/error handling, giới hạn HANA execution, log retention và hành vi từng kiểu aDSO phải đối chiếu đúng sản phẩm/release/cấu hình thật.

Không trực tiếp đọc hoặc sửa ba bảng vật lý được sinh của aDSO như một giao diện tích hợp. SAP phân biệt các vùng lưu và giao diện hỗ trợ; quyền đọc một màn hình cũng không tự mở quyền lập trình truy cập dữ liệu. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Các trang SAP Learning được mở để kiểm khái niệm. Các trang Help phụ thuộc trình đọc; phần mô tả cần thiết được đối chiếu với nội dung chính thức được lập chỉ mục. Link Help 2021 hoặc Repair Run 2023 được ghi rõ phạm vi, không dùng để chứng nhận tenant hoặc release chưa cung cấp. Số liệu, token, mã lỗi lab và thuật toán oracle là thiết kế riêng, không trích từ hệ thống SAP.

## Tài liệu tham khảo

1. [SAP Help — Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): request/run, repair data package, technical và overall status.
2. [SAP Learning — Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): load/activation request, phụ thuộc rollback Standard và Data Mart compression.
3. [SAP Help — Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): vai trò change log với rollback trạng thái trước activation.
4. [SAP Learning — Use Different Types of DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/use-different-types-of-datastore-objects-advanced_b1e85c00-78c4-482a-b199-d8a5fd350803): khác biệt Standard/Data Mart và Snapshot Support.
5. [SAP Help — Data Transfer Intermediate Storage](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/42fa1acfcf2c1aa2e10000000a422035.html): vùng lưu cho error handling, không phải kho audit tự thiết kế.
6. [SAP Help — Options for Error Handling, BW/4HANA 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00): phân biệt status, phần hợp lệ và error stack theo lựa chọn được tài liệu mô tả.
7. [SAP Help — Repair Run, BW/4HANA 2023 SPS08](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/753fc4942b0e4bd4b7cd8c778669b3a8-900.html): phạm vi process chain, không đồng nhất với mọi DTP repair.
8. [SAP Learning — Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): vùng lưu theo cấu hình, giao diện được hỗ trợ và ranh giới truy cập bảng vật lý.
