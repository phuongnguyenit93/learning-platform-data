# Chọn lớp lưu dữ liệu theo nhu cầu lịch sử và đối soát

> **Trọng tâm bài học:** Chọn lớp lưu theo câu hỏi cần kiểm chứng: đã nhận gì, current đang đúng ở cut nào và bản báo cáo cũ đã dùng những dòng nào. **Nguyên tắc cốt lõi:** Lịch sử nhận, lịch sử trạng thái, ngữ cảnh công bố và hot/warm/cold là các trục khác nhau; chỉ giảm persistence khi vẫn chứng minh được đầy đủ khóa, payload, quy tắc và quyền tái xem.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt receipt, ảnh được chấp nhận, current và publication với cách phân tầng hot/warm/cold.
- Xác định khóa nguồn bảy trường và grain riêng cho lớp nhận, lịch sử theo cut và current.
- Tính đúng số dòng, tổng từng currency và bridge C0→C1 mà không cộng chồng các snapshot.
- Kiểm chứng trường hợp thiếu dòng 0, sai center, tiền bù trừ, attempt thiếu và replay bằng key/payload thay vì chỉ total.
- Chọn phương án giữ dữ liệu đáp ứng cả current và bản original, đồng thời nêu điều kiện tái dùng persistence và giới hạn lịch sử chưa quan sát.
- Lập hồ sơ bàn giao nêu rõ cut, rule/map, quyền hiện tại, retention và phần bằng chứng runtime còn thiếu.

Một báo cáo tháng 11 đã được ký ngày 30/11. Hai ngày sau, nguồn có điều chỉnh, một dòng bị xóa theo hợp đồng kỹ thuật và một chứng từ đảo mới xuất hiện. Báo cáo mới vẫn có thể đúng, nhưng nó không còn trả lời câu hỏi “người ký đã nhìn thấy những gì ngày 30/11?”. Nếu kho chỉ giữ trạng thái mới nhất, nhóm phân tích có thể giải thích tổng hiện tại mà không tái lập được kết quả đã công bố.

Trong chương **Kiến trúc BW/4HANA** của **SAP_DATA_ANALYTICS**, bài này chọn nơi lưu dựa trên bằng chứng cần giữ: dữ liệu nhận từ nguồn, trạng thái nghiệp vụ đã hợp nhất, ảnh lịch sử và sản phẩm phục vụ báo cáo. Mục tiêu là theo vết được số liệu từ chứng từ tổng hợp đến từng kết luận đối soát, không phải thêm thật nhiều aDSO hoặc gọi mọi bảng cũ là “history”. Các lựa chọn còn phải phù hợp đường trích xuất CDS, BW/4HANA, SAP Datasphere, SAP Business Data Cloud và SAP Analytics Cloud của hệ thống được giao; tên nền tảng không tự chứng minh dữ liệu đã được lưu ở mốc nào.

**Ranh giới thực hành:** Tất cả object, mã request, người nhận, thời điểm, khóa và số tiền của tình huống bên dưới đều là dữ liệu tổng hợp. JavaScript chỉ xử lý mảng trong bộ nhớ, không đọc SAP, không kết nối cơ sở dữ liệu, không cấu hình aDSO, không chạy DTP, không kích hoạt request và không thực hiện xóa hay khôi phục trên hệ thống thật. Các bước quan sát được mô tả là bản thiết kế bàn giao; không phải bằng chứng đã thực hiện SAP runtime.

## 1. Viết câu hỏi lịch sử trước khi chọn object

### 1.1 Bốn câu hỏi khác nhau

| Câu hỏi của người dùng | Phải giữ được gì? | Chỉ giữ current có đủ không? |
|---|---|---|
| Hiện nay, dữ liệu tháng 11 sau các sửa lỗi là bao nhiêu? | Ảnh nguồn hiện tại đã được chấp nhận, quy tắc và phạm vi hiệu lực | Có thể đủ cho câu hỏi này, nếu current thật sự đủ và đúng |
| Báo cáo đã ký ngày 30/11 có những dòng nào? | Ảnh đã dùng khi ký, định nghĩa, bộ lọc, phiên bản tham chiếu và audience tương ứng | Không, nếu current đã bị cập nhật |
| Tại sao báo cáo tháng 11 thay đổi khi xem lại ngày 02/12? | Hai ảnh có thể đối chiếu theo khóa và payload, cùng quy tắc hoặc bridge đổi quy tắc riêng | Không, một tổng mới không chỉ ra các nguyên nhân |
| Có thể dựng lại trạng thái nguồn lúc 17:35 ngày 30/11 không? | Lịch sử nguồn hoặc ảnh đúng mốc, phạm vi bao phủ và semantics thứ tự phù hợp | Không suy ra được chỉ từ hai ảnh cuối ngày |

“Lịch sử” phải đi kèm **lịch sử của cái gì**. Có thể là lịch sử nhận dữ liệu, lịch sử trạng thái nghiệp vụ, lịch sử thay đổi đã kích hoạt, hoặc lịch sử báo cáo được công bố. Chúng có grain, khóa và vòng đời khác nhau.

Ví dụ, việc một request được tải vào lúc 02:10Z không có nghĩa tất cả dòng trong đó phát sinh lúc 02:10Z. Một dòng có posting date tháng 11 nhưng chỉ được biết ngày 02/12 vẫn thuộc kỳ nghiệp vụ tháng 11 trong một báo cáo restatement. Nó không được âm thầm bổ sung vào ảnh “những gì đã biết ngày 30/11” mà vẫn giữ tên ảnh cũ.

### 1.2 Hợp đồng lịch sử tối thiểu

Trước khi vẽ lớp lưu, hoàn thành các ô sau bằng dữ kiện được chủ sản phẩm xác nhận:

| Nội dung | Ví dụ yêu cầu của tình huống |
|---|---|
| Sản phẩm | Số liệu dòng báo cáo tháng 11 của hai công ty A/B |
| Grain đối soát | Một dòng nguồn trong một ảnh hoàn chỉnh đã được chấp nhận |
| Định danh nguồn | System, client, ledger, company, fiscal year, document, item |
| Trục thời gian nghiệp vụ | Posting period = 2026-11 |
| Trục ảnh dữ liệu | C0 hoặc C1 với manifest riêng |
| Trục nhận/xử lý | Attempt A00, A10, A11, A12; không dùng attempt như giao dịch mới |
| Chế độ lịch sử | ORIGINAL_C0 hoặc RESTATED_C1, không ghép hai ảnh |
| Tiền và dấu | Signed minor units theo từng currency; dấu âm đã có trong nguồn |
| Phiên bản logic | RULE_V1, MAP_V1; đổi logic phải có hồ sơ mới |
| Phạm vi người xem | Hợp đồng audience tại lần công bố; tái xem vẫn cần quyền hiện tại hợp lệ |
| Giới hạn | Không có bằng chứng nguồn cho mọi trạng thái giữa C0 và C1 |

Một nhãn `AS_OF_DATE` duy nhất không chứa được tất cả thông tin này. Nếu hai nhóm dùng nhãn đó lần lượt cho posting date và ngày snapshot, họ có thể tính hai kết quả khác nhau nhưng cùng cho rằng mình đã tuân thủ yêu cầu.

## 2. Đặt đúng vai trò cho các lớp BW/4HANA

### 2.1 Tách vai trò kiến trúc khỏi loại object

LSA++ là cách phân vai cho luồng kho dữ liệu, không phải yêu cầu mỗi dự án phải nhân bản đầy đủ mọi lớp. SAP mô tả Corporate Memory để giữ lịch sử chi tiết của dữ liệu đã tải; lớp propagation phục vụ tái sử dụng dữ liệu đã chuẩn hóa; lớp ảo hóa có thể cung cấp báo cáo trên nhiều lớp thích hợp. Quyết định bỏ hay giữ một persistence phải dựa trên yêu cầu tái lập, hợp nhất và phục vụ cụ thể. [SAP Learning: Introducing the Enhanced Layered Scalable Architecture](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/introducing-the-enhanced-layered-scalable-architecture-lsa-_b2b6a2df-262c-459e-af01-a2b5d2238f51)

Trong bản thiết kế của bài, dùng năm vai trò logic sau. Đây là **tên vai trò của lab**, không phải năm loại aDSO mới của SAP:

| Vai trò | Câu hỏi chính | Grain của lab | Không nên dùng thay cho |
|---|---|---|---|
| LAND_RECEIPT | Mỗi lần nhận đã mang về những dòng nào? | Attempt + receipt row | Số liệu current để cộng trực tiếp |
| CM_ACCEPTED | Những ảnh nguồn nào đã được nhận đủ và chấp nhận? | Source cut + full source key | Tất cả sự kiện thực tế chưa từng được nguồn gửi |
| CORE_CURRENT | Trạng thái đã chuẩn hóa đang được phép phục vụ là gì? | Full source key, trong đúng một current cut | Ảnh báo cáo cũ sau khi current đã đổi |
| HIST_CUT | Tập dòng của từng cut được chứng nhận là gì? | Cut + full source key | Bảng change log nội bộ bị truy vấn tùy tiện |
| REPORT_PUBLICATION | Bản công bố dùng cut, rule và ngữ cảnh nào? | Publication ID + chỉ dẫn tới artifact/bộ dữ liệu | Mật khẩu, session hay quyền truy cập tự động |

Hai vai trò có thể dùng chung một persistence nếu **mọi hợp đồng đều được chứng minh**. Chẳng hạn CM_ACCEPTED đã giữ nguyên vẹn từng full snapshot, đủ metadata và còn trong retention có thể cung cấp đầu vào dựng HIST_CUT theo RULE_V1. Không vì vậy mà bỏ luôn kiểm thử dựng lại hoặc gọi current là lịch sử. Cũng không cần lưu hai bản vật lý giống hệt chỉ để làm đầy sơ đồ.

### Sơ đồ các vai trò và cổng bằng chứng

```mermaid
flowchart LR
    SRC["Ảnh nguồn C0 và C1"] --> REC["LAND_RECEIPT: giữ từng attempt"]
    REC --> GATE{"Đủ manifest và đúng key/payload?"}
    GATE -->|Không| HOLD["HOLD: giữ bằng chứng, không đổi current"]
    GATE -->|Có| ACC["CM_ACCEPTED: chấp nhận một cut"]
    ACC --> HIST["HIST_CUT: cut và full source key"]
    ACC --> CUR["CORE_CURRENT: chỉ cut mới nhất được phép"]
    CUR --> NOW["Kết quả current C1"]
    HIST --> REG["Registry: original C0 hoặc restated C1, rule/map"]
    REG --> AUTH{"Quyền hiện tại hợp lệ?"}
    AUTH -->|Có| OLD["Đọc lại đúng publication được phép"]
    AUTH -->|Không| DENY["Từ chối đọc lại, không mượn quyền cũ"]
    HIST -.-> TIER["Đánh giá tier: capability và đường đọc giữ nguyên bằng chứng"]
```

Sơ đồ biểu diễn hợp đồng logic của fixture, không phải data flow đã triển khai. CM_ACCEPTED và HIST_CUT có thể dùng chung persistence nếu đáp ứng mục 2.1; mũi tên tới registry biểu diễn quan hệ tham chiếu, không phải cộng lại measure. Nhánh tier là bước đánh giá độc lập, không có lệnh chuyển dữ liệu hay cam kết mọi loại aDSO đều hỗ trợ cùng một tier.

### 2.2 Staging và Corporate Memory giữ phiên bản đã nhận, không tự biến thành báo cáo

Trong một Staging DataStore Object cấu hình **Inbound Queue Only**, dữ liệu được nhận theo request và có thể lưu nhiều phiên bản cùng một dòng nhờ định danh kỹ thuật. SAP đưa đây là một lựa chọn cho Corporate Memory và làm nguồn cho lớp tiếp theo. [SAP Learning: Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df)

Hệ quả thiết kế của bài:

- LAND_RECEIPT cần giữ một dòng đã nhận ngay cả khi khóa nghiệp vụ bị lỗi, thay vì ghi đè trước khi điều tra.
- Nhiều lần nhận cùng cut có thể là replay kỹ thuật, không phải doanh thu mới.
- Một request tải lỗi sau sáu dòng không trở thành ảnh C1 hoàn chỉnh chỉ vì sáu dòng đó đọc được.
- Raw lưu được “đã nhận gì”, nhưng muốn nói “nguồn đầy đủ tại cut nào” còn cần manifest, phạm vi và kiểm tính đầy đủ từ nguồn.
- Giữ raw không cho phép chia sẻ raw cho mọi người xem báo cáo. Quyền và mục đích dùng phải xét riêng.

Không dùng câu “Corporate Memory có lịch sử đầy đủ” để suy rằng kho biết cả những sửa đổi nguồn xảy ra rồi bị ghi đè trước lần trích xuất tiếp theo. Phạm vi có thể chứng minh ở đây là **lịch sử các ảnh đã được cung cấp và giữ lại**.

### 2.3 Standard aDSO phù hợp current đã hợp nhất, nhưng key và update behavior quyết định ý nghĩa

Standard DataStore Object giữ dữ liệu ở cấp chi tiết với semantic key; đối với data field và key figure, lựa chọn cập nhật có ảnh hưởng trực tiếp đến kết quả. Trong trường hợp Standard có activation, dữ liệu phục vụ báo cáo nằm ở active data; dữ liệu mới tải vào inbound chưa đồng nghĩa đã nhìn thấy tại lớp báo cáo. [SAP Learning: Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1)

Vì thế, bản thiết kế CORE_CURRENT phải ghi:

1. Các trường key đầy đủ, không chỉ document/item.
2. Các trường là ảnh sau cập nhật hay số gia; không chọn Add chỉ vì chúng là số.
3. Cách xác định một full snapshot hoàn chỉnh và phạm vi thay thế được phép.
4. Hành vi với khóa vắng khỏi snapshot mới, dựa đúng capability nguồn và thiết kế đã duyệt.
5. Cut cuối đã được kiểm tại đầu ra consumer, không chỉ cut đang có trong inbound.

**Snapshot Support** của Standard aDSO là tính năng có điều kiện cho nguồn giao bộ dữ liệu hiện tại dạng FULL. Không đồng nhất nó với việc thêm cột “snapshot date” rồi tự có một kho ảnh lịch sử cho người dùng. Tài liệu mô tả nhận diện khóa bị xóa khi activation trong tình huống tương ứng; phải kiểm phạm vi và điều kiện của phiên bản thực tế trước áp dụng. [SAP Help: Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html)

Trong fixture, việc bỏ K07 khỏi C1 đã được hợp đồng xác nhận là xóa kỹ thuật trên ảnh đầy đủ của phạm vi. Hàm JavaScript thay toàn ảnh chỉ là mô hình đặc tả. Nó không triển khai Snapshot Support, không mô phỏng RECORDMODE và không xác nhận DTP thật sẽ tự thực hiện giống hàm.

### 2.4 Change log, history nghiệp vụ và bản báo cáo cũ không đồng nhất

Ở Standard aDSO có **Write Change Log**, change log hỗ trợ giữ thay đổi phục vụ delta và điều kiện rollback request. Kiểu aDSO và modeling properties cũng quyết định bảng nào được dùng; không nên suy hành vi chỉ từ việc một bảng kỹ thuật tồn tại. SAP đồng thời hướng dẫn không tự truy cập trực tiếp các bảng lõi để thay cho giao diện được hỗ trợ. [SAP Learning: Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb)

Đối với yêu cầu “tái lập báo cáo đã ký”, chỉ nói “có change log” còn thiếu:

- Lịch sử có còn trong retention tại ngày cần tái lập không?
- Cần khôi phục ở mức request hay cần một phép đọc lịch sử không sửa current?
- Load request và activation request nào thuộc lần ký?
- Định nghĩa transformation, mapping, master data, biến Query và chính sách tiền tệ nào được dùng?
- Ai được xem lại dữ liệu ở thời điểm hiện tại? Người từng xem được không tự động còn quyền vĩnh viễn.
- Cần giữ hình thức của artifact đã ký hay cần khả năng tính lại đến từng dòng?

Tái lập dữ liệu ở một mốc và hoàn tác trạng thái kho là hai việc khác nhau. Không chọn rollback production như cách thông thường để trả lời một câu hỏi lịch sử. Đầu tiên tìm ảnh hoặc lịch sử đủ điều kiện trong không gian kiểm chứng được cấp quyền; phương án phục hồi thật là công việc riêng của chủ vận hành.

## 3. Fixture độc lập: cùng tháng nghiệp vụ, hai ảnh hiểu biết

### 3.1 Phạm vi và quy ước

Bộ dữ liệu `SYN_STORAGE_03` là bảng dòng báo cáo **tổng hợp có thể nhận sửa lỗi nguồn**. Nó không là bảng chuẩn ACDOCA/BSEG và không mô tả quyền sửa trực tiếp chứng từ đã ghi sổ trong SAP. Thay đổi K01/K04/K06 là after-image đã được chủ nguồn giả định xác nhận, không phải bút toán mới; K10 là dòng đảo riêng. Chỉ tiêu là tổng `signedMinor` của các dòng hiện diện trong một ảnh, phân tách currency.

Mọi dòng dùng `system=S4_LAB`, `client=100`, `ledger=0L`, `fiscalYear=2026`, `period=2026-11`, `item=001`. Khóa đủ bảy trường:

`system + client + ledger + company + fiscalYear + document + item`.

Company, document và item luôn là chuỗi. Mã K01–K10 chỉ là nhãn đọc bảng; không thay thế khóa nguồn. Amount là số nguyên minor units: VND có scale 0 trong lab, USD có scale 2. Không cộng VND với USD.

| Cut | Thời điểm nguồn đã chốt | Lúc kho nhận đủ trong lab | Rule/map | Ý nghĩa |
|---|---|---|---|---|
| C0 | 30/11/2026 18:00 +07 | 30/11/2026 11:10Z | RULE_V1 / MAP_V1 | Ảnh dùng cho ORIGINAL_C0 |
| C1 | 02/12/2026 10:00 +07 | 02/12/2026 03:12Z | RULE_V1 / MAP_V1 | Ảnh mới cho RESTATED_C1 |

Hai thời điểm nguồn tương ứng 11:00Z và 03:00Z. Chênh lệch nhận đủ là thông tin của hai ảnh, không phải phép đo độ trễ mọi sự kiện. Không có lịch sử nguồn liên tục giữa hai cut.

### 3.2 Ảnh C0: người ký đã biết những dòng nào?

| Nhãn | Company | Document | Currency | SignedMinor | Center | Tham chiếu |
|---|---|---|---|---:|---|---|
| K01 | A | 000001 | VND | 1200000 | NORTH | INV-A |
| K02 | A | 000002 | VND | -200000 | NORTH | CREDIT-A |
| K03 | A | 000003 | VND | 0 | UNASSIGNED | ZERO-A |
| K04 | A | 000004 | USD | 12345 | SALES | INV-USD-A |
| K05 | B | 000005 | USD | -345 | SALES | CREDIT-USD-B |
| K06 | B | 000006 | VND | 500000 | SOUTH | ALLOC-B |
| K07 | B | 000007 | VND | 100000 | SOUTH | LINE-B |
| K08 | B | 000008 | USD | 100 | OPS | INV-USD-B |

C0 có tám dòng/tám khóa. A/VND = 1200000 − 200000 + 0 = 1000000. B/VND = 500000 + 100000 = 600000. A/USD = 12345 và B/USD = −345 + 100 = −245. Toàn ảnh: **VND 1600000; USD 12100 minor**.

K03 không đóng góp tiền nhưng là một dòng nguồn bắt buộc. K02 không bị loại chỉ vì âm. Dữ kiện này cho phép tạo các ca sai mà total không phát hiện.

### 3.3 Ảnh C1: nguồn sửa quá khứ, không sửa lịch sử công bố

| Nhãn | Company | Document | Currency | SignedMinor | Center | Tham chiếu |
|---|---|---|---|---:|---|---|
| K01 | A | 000001 | VND | 1100000 | NORTH | INV-A |
| K02 | A | 000002 | VND | -200000 | NORTH | CREDIT-A |
| K03 | A | 000003 | VND | 0 | UNASSIGNED | ZERO-A |
| K04 | A | 000004 | USD | 12500 | SALES | INV-USD-A |
| K05 | B | 000005 | USD | -345 | SALES | CREDIT-USD-B |
| K06 | B | 000006 | VND | 500000 | NORTH | ALLOC-B |
| K08 | B | 000008 | USD | 100 | OPS | INV-USD-B |
| K09 | B | 000009 | VND | 250000 | SOUTH | NEW-B |
| K10 | B | 000010 | USD | -100 | OPS | REV-000008 |

So với C0:

- K01 đổi amount −100000 VND; K04 đổi amount +155 minor USD.
- K06 đổi SOUTH → NORTH, không đổi tiền; đây là thay đổi payload phải kiểm.
- K07 vắng khỏi full snapshot C1, theo hợp đồng đã xác nhận là loại khỏi current.
- K09 mới +250000 VND.
- K10 mới −100 minor USD, tham chiếu K08. Giữ cả K08 và K10; không xóa K08 rồi lại cộng K10.

C1 có chín dòng/chín khóa. A/VND = 900000; B/VND = 750000; A/USD = 12500; B/USD = −345. Toàn ảnh: **VND 1650000; USD 12155 minor**.

### 3.4 Bridge giúp giải thích, không phải phép cộng hai snapshot

| Nguyên nhân C0 → C1 | VND minor | USD minor | Điều phải kiểm |
|---|---:|---:|---|
| K01 đổi ảnh | -100000 | 0 | Không cộng ảnh 1100000 lên ảnh 1200000 |
| K04 đổi ảnh | 0 | +155 | Khóa giữ nguyên, payload khác |
| K06 đổi center | 0 | 0 | SOUTH giảm 500000; NORTH tăng 500000 |
| K07 vắng theo hợp đồng | -100000 | 0 | Chỉ áp dụng với full snapshot đủ phạm vi |
| K09 mới | +250000 | 0 | Một khóa mới hợp lệ |
| K10 đảo riêng | 0 | -100 | K08 vẫn hiện diện |
| Tổng thay đổi | +50000 | +55 | C1 trừ C0, không phải tổng doanh thu hai ngày |

Ở company B, SOUTH/VND từ 600000 còn 250000, chênh −350000; NORTH/VND từ không có nhóm thành 500000. Tổng B/VND chỉ tăng 150000. Một phép kiểm chỉ nhìn tổng company sẽ không giải thích được việc chuyển center của K06.

Hai ảnh có **bảy khóa chung**, ba khóa chung sai khác payload K01/K04/K06, một khóa chỉ ở C0 và hai khóa chỉ ở C1. Không gọi ba payload đổi là ba giao dịch mới. Cũng không lấy số dòng change log để suy ra trực tiếp sáu nguyên nhân trên; semantics ảnh kỹ thuật phải được giải mã đúng nếu dùng.

## 4. Từ request nhận đến ảnh đủ điều kiện phục vụ

### 4.1 Bốn attempt không tạo bốn bộ giao dịch

| Attempt | Cut yêu cầu | Receipt rows | Kết quả nhận của lab | Được chứng nhận thành ảnh? |
|---|---|---:|---|---|
| A00 | C0 | 8 | Hoàn tất, kiểm đủ C0 | Có |
| A10 | C1 | 6 | Lỗi sau K01–K06 | Không |
| A11 | C1 | 9 | Nhận lại đầy đủ, khớp C1 | Có |
| A12 | C1 | 9 | Replay giống A11 | Không tạo ảnh nghiệp vụ thứ hai |

LAND_RECEIPT có **32 quan sát**: 8 + 6 + 9 + 9. CM_ACCEPTED/HIST_CUT có **17 phiên bản cut–key**: 8 của C0 + 9 của C1. CORE_CURRENT ở C1 có **9 khóa**. Các con số 32, 17 và 9 đều đúng nhưng trả lời ba câu hỏi khác nhau.

A10 có sáu khóa, VND 1400000 và USD 12155 minor. Tổng USD vô tình bằng C1 vì thiếu K08 +100 và K10 −100 bù nhau; VND thiếu K09 +250000. Những dòng nhận được không đủ chứng minh toàn C1. Không công bố A10 vì USD đã khớp.

Trong SAP, load request và activation request mang vai trò khác nhau; cách gom activation còn ảnh hưởng khả năng theo request. Tài liệu quản trị nhấn mạnh việc dọn change log có ảnh hưởng đến nạp lại và rollback; xóa request cũ cũng có thể tác động request về sau và target phụ thuộc. Bài này chỉ yêu cầu giữ các định danh và tác động trong hồ sơ, **không** yêu cầu thực hiện thao tác đó. [SAP Learning: Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f)

### 4.2 Các bất biến khi chấp nhận một cut

- Request hoặc một tập request hợp lệ phải phủ **đúng manifest**. Một nguồn chia thành nhiều request cần hợp đồng bao phủ, không giả định một request luôn bằng một cut.
- Tập key và payload candidate phải bằng expected độc lập của cut đó. Không dùng chính candidate làm expected.
- Phần thiếu, trùng, extra, NULL key/currency/amount và lỗi scope được kiểm trước tổng.
- Chỉ chuyển current khi cut mới được chấp nhận đầy đủ. Attempt lỗi vẫn ở bằng chứng, không sửa lịch sử thành “chưa từng có lỗi”.
- Replay cùng cut, cùng payload không thêm dòng nghiệp vụ. Cùng cut nhưng khác payload là xung đột manifest, không “bản nhận sau thắng”.
- Một cut cũ đến lại sau cut mới không được hạ current. Thứ tự cut phải do hợp đồng nguồn/điều phối xác nhận, không chỉ nhìn thời gian đến.
- Dòng bị loại khỏi current vẫn có thể hiện diện ở HIST_CUT C0 và raw đã nhận theo retention hợp lệ. Đó không phải lỗi xóa chưa hết.

Hàm mẫu bên dưới không cho snapshot cũ hạ current; một cut cũ đã được chấp nhận và nhận lại nguyên vẹn chỉ được ghi nhận là replay. Kiểm thứ tự dùng ordinal C0=0/C1=1 của lab. Nó không triển khai thứ tự giữa nhiều nguồn hoặc nhiều partition. Với production, chưa chứng minh được thứ tự và consistency thì ghi UNKNOWN/HOLD.

## 5. Oracle trong bộ nhớ: tự dựng ba lớp khác grain

Trước khi chạy, tự tính C0/C1, các nhóm theo company/currency, số khóa thiếu của A10 và kết quả nếu cộng cả hai ảnh. Mã không ghi file, không gọi network và không thực hiện API SAP. Các tên `certify`, `history`, `current` là đặc tả kiểm chứng của lab, không phải giao diện BW/4HANA.

```javascript
'use strict';
const assert = (v, m) => { if (!v) throw new Error(m); };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const base = {system:'S4_LAB',client:'100',ledger:'0L',fiscalYear:'2026',
              period:'2026-11',item:'001'};
const line = (id,company,document,currency,signedMinor,center,reference) =>
  ({...base,id,company,document,currency,signedMinor,center,reference});
const C0 = [
 line('K01','A','000001','VND',1200000,'NORTH','INV-A'),
 line('K02','A','000002','VND',-200000,'NORTH','CREDIT-A'),
 line('K03','A','000003','VND',0,'UNASSIGNED','ZERO-A'),
 line('K04','A','000004','USD',12345,'SALES','INV-USD-A'),
 line('K05','B','000005','USD',-345,'SALES','CREDIT-USD-B'),
 line('K06','B','000006','VND',500000,'SOUTH','ALLOC-B'),
 line('K07','B','000007','VND',100000,'SOUTH','LINE-B'),
 line('K08','B','000008','USD',100,'OPS','INV-USD-B')
];
const C1 = [
 line('K01','A','000001','VND',1100000,'NORTH','INV-A'),
 line('K02','A','000002','VND',-200000,'NORTH','CREDIT-A'),
 line('K03','A','000003','VND',0,'UNASSIGNED','ZERO-A'),
 line('K04','A','000004','USD',12500,'SALES','INV-USD-A'),
 line('K05','B','000005','USD',-345,'SALES','CREDIT-USD-B'),
 line('K06','B','000006','VND',500000,'NORTH','ALLOC-B'),
 line('K08','B','000008','USD',100,'OPS','INV-USD-B'),
 line('K09','B','000009','VND',250000,'SOUTH','NEW-B'),
 line('K10','B','000010','USD',-100,'OPS','REV-000008')
];
const keyFields=['system','client','ledger','company','fiscalYear','document','item'];
const payloadFields=['period','currency','signedMinor','center','reference'];
const key = r => JSON.stringify(keyFields.map(k=>r[k]));
const payload = r => JSON.stringify(payloadFields.map(k=>r[k]));
const inScope = r => r.system==='S4_LAB'&&r.client==='100'&&r.ledger==='0L'&&
 r.fiscalYear==='2026'&&r.period==='2026-11'&&['A','B'].includes(r.company);
function validate(rows) {
 const seen=new Set();
 for(const r of rows) {
  assert(keyFields.every(k=>typeof r[k]==='string'&&r[k].length>0),'KEY');
  assert(inScope(r),'SCOPE');
  assert(['VND','USD'].includes(r.currency),'CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'AMOUNT');
  assert(['center','reference'].every(k=>typeof r[k]==='string'&&r[k].length>0),'PAYLOAD');
  assert(!seen.has(key(r)),'DUPLICATE_KEY'); seen.add(key(r));
 }
}
function totals(rows) {
 const o={USD:0,VND:0};
 for(const r of rows) {
  assert(['USD','VND'].includes(r.currency),'TOTAL_CURRENCY');
  assert(Number.isSafeInteger(r.signedMinor),'TOTAL_AMOUNT');
  o[r.currency]+=r.signedMinor;
  assert(Number.isSafeInteger(o[r.currency]),'TOTAL_OVERFLOW');
 }
 return o;
}
function compare(expected,actual) {
 validate(expected); validate(actual);
 const e=new Map(expected.map(r=>[key(r),r]));
 const a=new Map(actual.map(r=>[key(r),r]));
 return {
  missing:[...e.keys()].filter(k=>!a.has(k)).length,
  extra:[...a.keys()].filter(k=>!e.has(k)).length,
  changed:[...e.keys()].filter(k=>a.has(k)&&payload(e.get(k))!==payload(a.get(k))).length
 };
}
const equal = (e,a) => same(compare(e,a),{missing:0,extra:0,changed:0});
function groups(rows) {
 const m=new Map();
 for(const r of rows) {
  const k=JSON.stringify([r.company,r.currency,r.center]);
  if(!m.has(k))m.set(k,{company:r.company,currency:r.currency,center:r.center,amount:0,rows:0});
  const g=m.get(k);g.amount+=r.signedMinor;g.rows++;
 }
 return [...m.values()].sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
}
function mustThrow(fn,label) {let hit=false;try{fn();}catch{hit=true;}assert(hit,label);}
const manifest = {
 C0:{ordinal:0,expected:C0,rule:'RULE_V1',map:'MAP_V1'},
 C1:{ordinal:1,expected:C1,rule:'RULE_V1',map:'MAP_V1'}
};
const attempts=[
 {id:'A00',cut:'C0',complete:true,rows:clone(C0)},
 {id:'A10',cut:'C1',complete:false,rows:clone(C1.slice(0,6))},
 {id:'A11',cut:'C1',complete:true,rows:clone(C1)},
 {id:'A12',cut:'C1',complete:true,rows:clone(C1)}
];
const receipts=attempts.flatMap(a=>a.rows.map((r,i)=>({attempt:a.id,cut:a.cut,receipt:i+1,row:r})));
const accepted=new Map();
let currentCut=null;
let current=[];
function certify(a) {
 const m=manifest[a.cut]; assert(m,'UNKNOWN_CUT');
 assert(a.complete,'INCOMPLETE_ATTEMPT');
 assert(equal(m.expected,a.rows),'DATA_NOT_EQUAL');
 if(accepted.has(a.cut)) {
  assert(equal(accepted.get(a.cut),a.rows),'CUT_CONFLICT');
  // Replay of an old cut is retained as evidence, not a new current.
  return 'REPLAY_NO_NEW_BUSINESS_STATE';
 }
 if(currentCut!==null)assert(m.ordinal>manifest[currentCut].ordinal,'STALE_CUT');
 accepted.set(a.cut,clone(a.rows));currentCut=a.cut;current=clone(a.rows);
 return 'ACCEPTED';
}
validate(C0);validate(C1);
assert(same(totals(C0),{USD:12100,VND:1600000}),'C0_TOTALS');
assert(same(totals(C1),{USD:12155,VND:1650000}),'C1_TOTALS');
assert(same(compare(C0,C1),{missing:1,extra:2,changed:3}),'BRIDGE_KEYS');
assert(groups(C0).length===6&&groups(C1).length===7,'GROUP_GRAIN');
assert(certify(attempts[0])==='ACCEPTED','ACCEPT_C0');
mustThrow(()=>certify(attempts[1]),'PARTIAL_REJECTED');
assert(currentCut==='C0'&&equal(current,C0),'PARTIAL_NO_PUBLISH');
assert(certify(attempts[2])==='ACCEPTED','ACCEPT_C1');
assert(certify(attempts[3])==='REPLAY_NO_NEW_BUSINESS_STATE','REPLAY');
assert(receipts.length===32,'RECEIPT_COUNT');
const history=[...accepted].flatMap(([cut,rows])=>rows.map(row=>({cut,row})));
assert(history.length===17&&current.length===9,'HISTORY_CURRENT');
assert(new Set(history.map(x=>JSON.stringify([x.cut,key(x.row)]))).size===17,'HISTORY_KEY');
assert(equal(accepted.get('C0'),C0)&&equal(accepted.get('C1'),C1),'CUTS_RETAINED');
assert(certify(attempts[0])==='REPLAY_NO_NEW_BUSINESS_STATE'&&currentCut==='C1','OLD_REPLAY_NO_DOWNGRADE');
assert(same(totals(attempts[1].rows),{USD:12155,VND:1400000}),'PARTIAL_TOTALS');
assert(same(totals(history.map(x=>x.row)),{USD:24255,VND:3250000}),'SUM_SNAPSHOTS_IS_DIFFERENT_MEASURE');
// Independent expected company totals, not generated from current.
const expectedCompany={
 C0:{A:{USD:12345,VND:1000000},B:{USD:-245,VND:600000}},
 C1:{A:{USD:12500,VND:900000},B:{USD:-345,VND:750000}}
};
for(const c of ['C0','C1'])for(const co of ['A','B'])
 assert(same(totals(accepted.get(c).filter(r=>r.company===co)),expectedCompany[c][co]),'COMPANY_TOTAL');
const zeroLost=C1.filter(r=>r.id!=='K03');
assert(same(totals(zeroLost),totals(C1))&&!equal(C1,zeroLost),'ZERO_LOSS');
const compensated=clone(C1);
compensated.find(r=>r.id==='K01').signedMinor+=10000;
compensated.find(r=>r.id==='K09').signedMinor-=10000;
assert(same(totals(compensated),totals(C1))&&compare(C1,compensated).changed===2,'COMPENSATED');
const oldCenter=clone(C1);oldCenter.find(r=>r.id==='K06').center='SOUTH';
assert(same(totals(oldCenter),totals(C1))&&compare(C1,oldCenter).changed===1,'OLD_CENTER');
const upsertLike=new Map(C0.map(r=>[key(r),clone(r)]));
for(const r of C1)upsertLike.set(key(r),clone(r));
const staleKey=[...upsertLike.values()];
assert(staleKey.length===10&&compare(C1,staleKey).extra===1,'UPSERT_KEEPS_K07');
assert(same(totals(staleKey),{USD:12155,VND:1750000}),'UPSERT_WRONG_TOTAL');
const noOriginal=C1.filter(r=>r.id!=='K08');
assert(same(totals(noOriginal),{USD:12055,VND:1650000}),'REVERSAL_IS_NOT_DELETE');
const wrongKey=clone(C1);wrongKey.find(r=>r.id==='K03').document='999999';
assert(same(totals(wrongKey),totals(C1))&&compare(C1,wrongKey).missing===1&&compare(C1,wrongKey).extra===1,'WRONG_ZERO_KEY');
mustThrow(()=>validate([...C1,clone(C1[0])]),'DUPLICATE_REJECTED');
const nullAmount=clone(C1);nullAmount[0].signedMinor=null;
mustThrow(()=>validate(nullAmount),'NULL_AMOUNT');
const nullKey=clone(C1);nullKey[0].company=null;
mustThrow(()=>validate(nullKey),'NULL_KEY');
const badCurrency=clone(C1);badCurrency[0].currency='';
mustThrow(()=>validate(badCurrency),'BAD_CURRENCY');
const crossScope=clone(C1);crossScope[0].client='200';
mustThrow(()=>validate(crossScope),'WRONG_SCOPE');
const cutConflict=clone(attempts[2]);cutConflict.rows[0].signedMinor++;
mustThrow(()=>certify(cutConflict),'SAME_CUT_CONFLICT');
assert(equal(current,C1),'CONFLICT_NO_CHANGE');
const published={id:'PUB_NOV_ORIGINAL',cut:'C0',rule:'RULE_V1',map:'MAP_V1',audience:'AUDIT_ALLOWED'};
function publicationRows(p,authorized) {
 assert(authorized===true,'NO_CURRENT_AUTHORIZATION');
 assert(p.rule==='RULE_V1'&&p.map==='MAP_V1','UNAVAILABLE_RULE_OR_MAP');
 assert(accepted.has(p.cut),'MISSING_CUT');
 return clone(accepted.get(p.cut));
}
assert(equal(publicationRows(published,true),C0),'ORIGINAL_RECONSTRUCTED');
assert(!equal(publicationRows({...published,cut:'C1'},true),C0),'CURRENT_NOT_ORIGINAL');
mustThrow(()=>publicationRows(published,false),'HISTORY_NOT_PERMISSION_BYPASS');
mustThrow(()=>publicationRows({...published,rule:'RULE_V2'},true),'UNKNOWN_RULE');
assert(equal(C1,[...C1].reverse()),'ORDER_INVARIANCE');
console.log('C0: rows8 VND1600000 USD12100; C1: rows9 VND1650000 USD12155 minor');
console.log('receipts32 history17 current9; partial6 VND1400000 USD12155');
console.log('ALL_SYNTHETIC_STORAGE_ASSERTIONS_PASSED');
```

### 5.1 Cách đọc kết quả

Các assertions xác nhận những điều hữu hạn sau:

| Ca | Dữ kiện | Kết luận trong lab |
|---|---|---|
| A | A00 đúng C0 | Chứng nhận ảnh C0; chưa nói về C1 |
| B | A10 chỉ sáu dòng | Từ chối nâng current; current vẫn C0 |
| C | A11 đủ chín dòng | Chứng nhận C1; C0 vẫn đọc lại được |
| D | A12 lặp toàn C1 | Tăng quan sát nhận nhưng không tăng current/history nghiệp vụ |
| E | Cộng C0 và C1 | 17 phiên bản, VND3250000/USD24255; không phải current |
| F | Mất K03 hoặc đổi key dòng 0 | Tổng khớp nhưng thiếu/extra key; HOLD |
| G | Hai payload tiền bù nhau | Tổng khớp nhưng changed=2; HOLD |
| H | Giữ K06 ở SOUTH | Tổng currency khớp nhưng payload/nhóm sai; HOLD |
| I | Chỉ upsert C1 lên C0 | Còn K07; 10 khóa và VND1750000; HOLD |
| J | Loại K08 vì có K10 | Thiếu khóa gốc; USD12055 thay vì12155; HOLD |
| K | Cùng cut, payload khác | Xung đột, không thay current đã chứng nhận |
| L | Tái lập PUB_NOV_ORIGINAL | Chỉ thành công với C0/RULE_V1/MAP_V1 và quyền hiện tại hợp lệ |

Khóa receipt giữ mọi lần nhận. Khóa HIST_CUT phân biệt hai phiên bản của cùng dòng nguồn. Khóa CORE_CURRENT giữ một bản của mỗi dòng trong ảnh hiện hành. Nếu dùng một loại khóa cho cả ba, ít nhất một câu hỏi sẽ sai: mất bằng chứng replay, nhân giao dịch hoặc ghi đè lịch sử.

### 5.2 Điều oracle không chứng minh

Oracle biết expected vì bài cung cấp hai ảnh độc lập. Nó không chứng minh nguồn thật giao đủ, cũng không xác thực nhãn `complete=true`, timestamp, chữ ký hay người phê duyệt. Một producer gắn sai manifest vẫn cần bị bắt bằng bằng chứng nguồn riêng; hàm chỉ so với chuẩn đã nhập.

Hàm `certify` không mô phỏng transaction, crash giữa hai phép ghi, delta queue, DTP request management hoặc phục hồi bền vững. Nó không tạo thêm tính năng “certified snapshot” trong aDSO. Mọi ảnh và trạng thái chỉ tồn tại trong bộ nhớ của lần chạy mã.

Mã giữ toàn snapshot nên đủ cho C0/C1 của lab. Nó không dựng được trạng thái 17:35 nếu nguồn chưa bao giờ gửi ảnh hay sự kiện đó. Nó không lưu RULE_V2, MAP_V2, master text cũ hoặc artifact có chữ ký. Muốn tái lập những thứ này phải mở rộng hợp đồng lưu và kiểm thử trước khi nhận yêu cầu.

## 6. Chọn phương án lưu cho tình huống

### 6.1 Loại phương án theo câu hỏi bắt buộc

| Phương án | Current C1 | Tái lập C0 | Giải thích C0→C1 | Điểm chưa đủ |
|---|---|---|---|---|
| P1: Chỉ current chi tiết | Có thể | Không sau ghi đè | Không đủ | Không có before-image hoặc ảnh C0 |
| P2: Chỉ các receipt raw | Cần dựng/kiểm | Có thể nếu giữ đủ | Có thể | Request lỗi/replay cần được phân loại; không trực tiếp SUM raw |
| P3: Current + cơ chế delta/change log phù hợp | Có thể | Không tự bảo đảm theo hợp đồng báo cáo | Có thể hỗ trợ điều tra thay đổi | Phụ thuộc retention, request, rule và giao diện được hỗ trợ |
| P4: Ảnh nguồn được chấp nhận + current + registry công bố | Có | Có cho các cut đã giữ và logic còn sẵn | Có theo khóa/payload | Cần kiểm chi phí, retention và quyền tái xem |
| P5: Chỉ aggregate báo cáo theo cut | Có tổng | Có một số ô | Có bridge ở grain tổng | Không chứng minh danh tính từng dòng hoặc thiếu dòng 0 |

**Lựa chọn của lab là P4**, với khả năng tái dùng CM_ACCEPTED làm nguồn lịch sử nếu thử dựng lại đạt. Không mặc định thêm một bản HIST_CUT vật lý độc lập khi nó chỉ nhân đôi dữ liệu giống nhau. Dù lưu lịch sử ở đâu, consumer current không được UNION tất cả cut mà quên bộ lọc.

Lý do chọn:

1. Yêu cầu kiểm lại từng chứng từ buộc giữ chi tiết và full key, không chỉ total.
2. C0 và C1 đều là full snapshot được chấp nhận; giữ cả hai trả lời được original/restated và bridge.
3. Current phục vụ nhanh hơn về mặt thiết kế nhưng có quyền thay đổi, nên không là nơi duy nhất giữ căn cứ của bản ký.
4. Registry tách dữ liệu khỏi ngữ cảnh tính: cut giống nhau chưa đủ nếu rule/map/query thay đổi.
5. Attempt lỗi/replay có giá trị vận hành nhưng không được cộng vào chỉ tiêu nghiệp vụ.

### 6.2 Khóa lịch sử và khóa báo cáo

Với chi tiết lịch sử của lab, một khóa hợp lệ là `cut + full source key`. Nếu raw ảnh được giữ theo attempt thì khóa raw là `attempt + receipt row`, kèm source cut và source key nếu có. Không dùng `receivedAt` đơn lẻ như khóa vì hai dòng có thể cùng timestamp.

Ở aggregate, khóa phải đổi theo grain, ví dụ `publication + company + currency + center`. Giữ một document đại diện trong nhóm không tạo lineage đủ. Nếu cần drill-back, lưu hoặc tái lập quan hệ contribution từ group key đến toàn bộ source key **cùng cut/rule**, rồi kiểm hồi tổng. Khi join group measure với nhiều contribution, không SUM lại measure nhóm đã bị lặp.

Một snapshot có currency role bổ sung thành dòng phải thêm role vào grain và key. Trong fixture không có conversion, không có role thứ hai; không tự cộng DOC và LOCAL chỉ vì cùng mã VND.

### 6.3 Original và restatement phải cùng tồn tại trong hồ sơ

`PUB_NOV_ORIGINAL` tham chiếu C0; `PUB_NOV_RESTATED` tham chiếu C1. Hai bản đều có period 2026-11 nhưng không thay thế danh tính cho nhau. Tên file hoặc tên Query “tháng 11” không đủ để phân biệt.

Đối với C0→C1 của lab, RULE_V1/MAP_V1 giữ nguyên nên bridge số tiền có thể quy cho thay đổi ảnh nguồn đã nêu. Nếu cùng lúc MAP_V2 chuyển nhiều cost center, cần tách ít nhất hai phép so:

- C0/RULE_V1/MAP_V1 → C1/RULE_V1/MAP_V1: tác động dữ liệu nguồn.
- C1/RULE_V1/MAP_V1 → C1/RULE_V1/MAP_V2: tác động mapping.

Không gọi toàn bộ chênh lệch là “nguồn điều chỉnh” khi vừa thay cả quy tắc. Cũng không ghi lại C0 dưới MAP_V2 rồi gọi đó là bản original cũ.

### 6.4 Không đồng nhất logic layer với hot/warm/cold

DTO phân loại dữ liệu theo nhu cầu truy cập và vùng lưu phù hợp; đây là trục khác với raw/current/history. Một phần lịch sử có thể cần đọc thường xuyên; một phần current cũ theo năm có thể ít được truy cập. Phương tiện cold và khả năng hỗ trợ phụ thuộc release cùng cấu hình, nên phải kiểm tài liệu phiên bản thay vì áp một danh sách cố định cho mọi landscape. [SAP Help: Data Tiering](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a2e3fa51c450451e10000000a421937.html)

Trong đánh giá của lab, chuyển một ảnh ra lớp đọc ít thường xuyên chỉ được coi là đạt khi đường đọc được hỗ trợ vẫn tái lập đủ key/payload và tổng ở thời gian chấp nhận được. Có dữ liệu trong cold không tự chứng minh Query đã bao gồm phần đó. Có backup không tự chứng minh một analyst có thể truy vấn lịch sử theo quyền.

SAP Learning nêu riêng các hạn chế đọc/ghi và điều kiện loại aDSO đối với cold trong bài vòng đời dữ liệu. Vì vậy **không mặc định Inbound Queue Only của Corporate Memory luôn đưa được sang cold bằng cùng một cấu hình**. Đây là mục phải xác minh, không phải lý do tự đổi modeling properties hoặc xóa raw. [SAP Learning: Managing the Data Lifecycle](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/managing-the-data-lifecycle_a47f114c-aa34-4c3d-8877-61e440aab7ec)

## 7. Sản phẩm mẫu: hồ sơ lựa chọn lưu trữ có thể kiểm lại

**Bối cảnh đầu-cuối:** Chủ báo cáo cần đồng thời trả lời current tháng 11, tái lập bản đã ký và giải thích restatement. Đầu vào là hai bảng C0/C1 ở mục 3, bốn attempt ở mục 4 và hợp đồng RULE_V1/MAP_V1; không có nguồn sự kiện liên tục khác. Đầu ra bàn giao là phiếu quyết định 7.1 cùng tiêu chí 7.4. Mã mục 5 thực hiện phần tính trên fixture, còn review 7.2–7.3 chỉ rõ bằng chứng phải có trước khi áp dụng thực tế.

Ba quyết định thiết kế cần bảo vệ khi review:

1. **Giữ chi tiết được chấp nhận, không chỉ PDF/aggregate:** cần chứng minh từng source key, kể cả K03 bằng 0; tổng đúng không đủ xác nhận tập chứng từ.
2. **Tách current khỏi danh tính publication:** C1 được phép thay current nhưng không đổi tham chiếu C0 của original; nhờ đó sửa nguồn không sửa âm thầm hồ sơ đã ký.
3. **Phân loại attempt trước khi phục vụ:** A10 thiếu và A12 replay vẫn có receipt, nhưng không nhân history nghiệp vụ; giảm trùng persistence chỉ sau khi kiểm khả năng dựng lại.

### 7.1 Phiếu quyết định lưu trữ

```text
Artifact: SYN_STORAGE_03 / DESIGN_AND_IN_MEMORY_ONLY
Product period: 2026-11
Source scope: S4_LAB / 100 / 0L / companies A,B / fiscalYear 2026
Original publication: PUB_NOV_ORIGINAL -> C0 / RULE_V1 / MAP_V1
Restated publication: PUB_NOV_RESTATED -> C1 / RULE_V1 / MAP_V1

LAND_RECEIPT: 32 observations across A00,A10,A11,A12
Accepted cut-key history: 17 records, C0=8 and C1=9
Current: C1, 9 source keys
C0 totals: VND1600000 / USD12100 minor
C1 totals: VND1650000 / USD12155 minor
Bridge: VND+50000 / USD+55 minor
Common keys: 7; removed: 1; added: 2; changed common payloads: 3

Data gates: PASS fixture C0 and C1
A10: HOLD incomplete; never certified as C1
Replay A12: no new business state
Historical read: requires retained cut, exact rule/map and current authorization
Unobserved interval: no claim of complete source event history
SAP runtime, source completeness and persistent crash recovery: NOT_EXECUTED
Release / retention changes / deletion / tier movement: NOT_AUTHORIZED_BY_THIS_ARTIFACT
```

Phiếu không chứa request ID thật, token hay đường truy cập nội bộ. Trong thực tế, vị trí evidence phải do owner cho phép và audience của gói bàn giao không rộng hơn dữ liệu nó chứa. Có thể chỉ dẫn người kiểm đến hồ sơ được cấp quyền, không sao toàn bộ raw vào biên bản gửi rộng.

### 7.2 Quy trình review bản thiết kế, không chạy hệ thống

1. **Chốt yêu cầu tái lập.** Có cần các cut được chứng nhận hay mọi thời điểm nguồn? Cần dữ liệu hay cả artifact đã ký? Nếu yêu cầu là mọi thời điểm nhưng nguồn chỉ gửi full cuối ngày, ghi khoảng thiếu ngay.
2. **Xác nhận semantics nguồn.** Đối tượng nào, grain nào, FULL/delta nào, xóa được nhận diện thế nào, ai chứng nhận completeness? Không chọn công thức từ tên cột giống nhau.
3. **Đọc thiết kế object bằng công cụ và quyền được cấp.** Ghi loại aDSO, modeling properties, key, update behavior, reporting/extraction path và version. Không suy từ tên `/BIC/` rồi tự query bảng lõi.
4. **Liên kết load–activation–downstream.** Ghi đúng mapping định danh và status ở từng lớp, đặc biệt thời điểm activation so với lần đọc báo cáo. Nhãn request xanh không thay kiểm tập dữ liệu.
5. **Thử dựng lại trên fixture.** Từ raw/ảnh giữ được và RULE_V1, dựng C0/C1 rồi so key/payload và nhóm. Thử cả mất dòng 0, xung đột cùng cut và replay.
6. **Đánh giá quyền.** Ai xem raw, ai vận hành, ai chỉ xem report? Quyền tái xem hôm nay không tự được cấp từ audience lịch sử. Không dùng admin output để nghiệm thu quyền người xem.
7. **Đánh giá vòng đời.** Giữ gì để phục hồi, giữ bao lâu theo chính sách được duyệt, khi nào có thể dọn dữ liệu kỹ thuật, tier nào còn đáp ứng truy vấn? Không tự đặt số năm retention như yêu cầu pháp lý.
8. **Ghi phần chưa chứng minh.** Không có runtime, source snapshot, rule cũ, quyền hoặc đường đọc lịch sử thì kết luận tương ứng UNKNOWN/HOLD, không tự điền giá trị mặc định.

### 7.3 Điều kiện nghiệm thu cho mỗi loại bằng chứng

| Lớp kiểm | Điều kiện chấp nhận trong thiết kế | Khi chưa đạt |
|---|---|---|
| Nguồn | Cùng phạm vi/cut và bằng chứng completeness phù hợp | Chưa chứng nhận ảnh đầy đủ |
| Tiếp nhận | Receipt và attempt đối chiếu được, lỗi không bị xóa khỏi lịch sử | Giữ HOLD vận hành, không sửa số row giả |
| Ảnh được chấp nhận | Exact key/payload đúng expected, không trùng, scope hợp lệ | Không nâng current/publication |
| Current | Đúng cut mới nhất được phép, không giữ khóa vắng trái hợp đồng | Điều tra load strategy/coverage |
| Lịch sử | C0 đọc lại nguyên vẹn với RULE_V1/MAP_V1 | Không nhận đã tái lập bản original |
| Báo cáo | Đúng publication, nhóm/currency và contribution | Không dựa riêng grand total |
| Quyền | Đúng audience hiện tại trên đúng đường đọc | Không mở thêm scope để cho test xanh |
| Vòng đời | Đường đọc/khôi phục được kiểm trước thay retention/tier | Chưa đề nghị dọn hay chuyển lớp |

### 7.4 Tiêu chí chấp nhận của sản phẩm mẫu

Bảng này là đặc tả Given–When–Then dùng để kiểm phiếu 7.1 với fixture, không là xác nhận đã công bố báo cáo hoặc kiểm quyền trong SAP:

| Ca | Given: điều kiện đầu vào | When: hành vi cần kiểm | Then: kết quả phải quan sát trong mô hình |
|---|---|---|---|
| GWT-1: original | A00 đủ C0 và đúng expected độc lập | Chấp nhận C0, lập tham chiếu PUB_NOV_ORIGINAL | History có 8 cut–key C0; current C0 có VND1600000/USD12100 minor; original giữ C0/RULE_V1/MAP_V1 |
| GWT-2: thiếu nhưng USD khớp | Current đang C0; A10 chỉ K01–K06, complete=false | Kiểm candidate C1 | HOLD; giữ current C0; ghi thiếu K08/K09/K10 dù USD12155 bằng expected |
| GWT-3: restated và replay | A11 đủ C1; A12 là bản lặp nguyên vẹn C1 | Chấp nhận A11 rồi kiểm A12 | Current C1 có 9 khóa, VND1650000/USD12155 minor; history vẫn 17; receipt là 32; restated tham chiếu C1, original vẫn C0 |
| GWT-4: yêu cầu đọc lịch sử | Registry original trỏ C0/RULE_V1/MAP_V1, ảnh và logic còn sẵn | Đọc lại bằng quyền hiện tại hợp lệ hoặc không hợp lệ | Hợp lệ: trả đúng 8 khóa C0; không hợp lệ: từ chối; không dùng quyền của người ký để bỏ qua kiểm hôm nay |
| GWT-5: xung đột/đổi ngữ cảnh | C1 đã được chấp nhận; cùng cut có payload khác hoặc yêu cầu RULE_V2 chưa giữ | Kiểm lại cut hoặc tái lập publication | Từ chối xung đột, current không đổi; từ chối tái lập với rule chưa có, không âm thầm thay bằng RULE_V1 |

**Ngoại lệ không thể bổ sung bằng cách chọn thêm object:** Yêu cầu trạng thái nguồn 17:35 không có ảnh/sự kiện đúng mốc phải ghi UNKNOWN/HOLD. Giữ C0/C1 hoặc chuyển chúng sang tier khác không tạo ra trạng thái chưa từng được quan sát. Tương tự, đề nghị dọn/chuyển lớp chưa có kiểm capability và đường đọc vẫn chỉ là đề nghị, không thuộc kết quả PASS fixture.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao không đủ | Cách sửa ở mức thiết kế |
|---|---|---|
| Có cột posting date nên gọi bảng current là history | Cùng kỳ có thể bị sửa sau đó | Giữ cut/version cùng ngữ cảnh tái lập |
| Có change log nên chắc chắn tính lại mọi báo cáo cũ | Chưa biết retention, rule/map và đường đọc | Liệt kê điều kiện tái lập và kiểm một publication cụ thể |
| Cộng tất cả request của Corporate Memory | Receipt/replay/after-image không phải giao dịch độc lập | Phân loại attempt/cut và chỉ tổng trên ảnh hoặc semantics delta đã giải mã |
| Lưu 17 dòng C0+C1 rồi bỏ cut khi Query | Trộn hai thời điểm, VND3250000 không phải current1650000 | Cut là điều kiện bắt buộc hoặc grain hiển thị rõ |
| Chỉ upsert full C1 | K07 cũ còn lại dù vắng trong ảnh đầy đủ | Xác minh hợp đồng snapshot/xóa và phạm vi tác động trước chọn chiến lược |
| Thấy K10 đảo nên xóa K08 | Tính hai lần tác động, mất khóa nguồn | Giữ gốc/đảo riêng theo đúng chỉ tiêu |
| Giữ count/tổng nhưng bỏ payload center | K06 chuyển nhóm không bị phát hiện | So đầy đủ cột có nghĩa, nhóm và bridge |
| Dùng receivedAt làm source revision | Thứ tự vận chuyển không bảo đảm thứ tự nghiệp vụ | Chốt thứ tự theo hợp đồng nguồn/điều phối |
| Dọn raw/change log trước thử dựng lại | Có thể mất đầu vào phục hồi hoặc delta phụ thuộc | Review dependency/retention và bằng chứng phục hồi trước hành động riêng được duyệt |
| Có cold store nên xem như backup và history đầy đủ | Vị trí lưu không định nghĩa semantics hay quyền đọc | Kiểm capability, coverage và điều kiện truy vấn cụ thể |
| Tái mở báo cáo cũ bằng quyền người ký trước đây | Quyền có thể đã bị thu hồi | Kiểm quyền hiện tại hợp lệ và audience được phê duyệt |
| Hàm trong bộ nhớ PASS nên ký SAP đã phục hồi | Không kiểm durability, DTP hoặc activation thật | Ghi PASS_FIXTURE và các cổng runtime còn thiếu |

## Bài thực hành

Các bài độc lập. Chỉ tính trên giấy hoặc chạy JavaScript trong bộ nhớ. Không sửa một tenant để tạo bằng chứng và không tải raw thật để hoàn thành bài tập.

### Bài 1. Chọn nơi lưu cho hai yêu cầu

**Đầu vào:** Nhóm báo cáo cần số hiện tại và cần tái lập đúng bản ký C0 trong thời hạn được tổ chức duyệt. Nguồn chỉ cung cấp hai full snapshot C0/C1 của bài. Đang có P1 chỉ current, P2 chỉ receipts và P4 như mục 6.

**Đầu ra:** Chọn phương án, nêu điều kiện tái dùng persistence để không nhân bản vô ích, khóa của ba grain raw/history/current, và một câu không được hứa về 17:35 ngày 30/11.

### Bài 2. Kiểm request lỗi nhưng một currency đã khớp

**Đầu vào:** A10 chỉ có K01–K06 của C1, `complete=false`. Người vận hành thấy tổng USD12155 khớp C1 nên muốn nâng current.

**Đầu ra:** Số receipt A10, total VND/USD, các khóa C1 thiếu, lý do USD khớp và kết luận current sau A10 nếu trước đó C0 đã được chứng nhận.

### Bài 3. Giải thích 32, 17 và 9

**Đầu vào:** Bốn attempt A00/A10/A11/A12, trong đó A12 giống toàn bộ A11. Một báo cáo SUM trên lịch sử bỏ cột cut.

**Đầu ra:** Giải thích ba count và đúng grain của từng count; tính tổng của 17 phiên bản, nêu vì sao không phải total current. Cho biết cut dùng cho original và restated.

### Bài 4. Ba ca lỗi độc lập không thể chỉ so total

**Đầu vào:** Từ C1 chuẩn, X bỏ K03; Y đổi center K06 về SOUTH; Z tăng K01 thêm10000 và giảm K09 bớt10000 VND. Không cộng dồn X/Y/Z.

**Đầu ra:** Với mỗi ca, count, số key thiếu/thừa, số changed trên khóa chung và total; xác định phép kiểm nào giữ HOLD dù total vẫn đúng. Tính NORTH/SOUTH của company B ở ca Y so với C1 chuẩn.

### Bài 5. Chọn semantics ghi và giữ lịch sử gốc–đảo

**Đầu vào:** V1 chỉ upsert chín dòng C1 lên C0; V2 dựng C1 đúng nhưng loại K08 vì đã có K10. Cả hai là mô hình trong bộ nhớ, không là lệnh sửa SAP.

**Đầu ra:** Count, khóa sai và total của V1/V2; nêu điều kiện trước khi chọn Snapshot Support ở thiết kế SAP. Giải thích vì sao current xóa K07 không đồng nghĩa phải xóa K07 khỏi C0 đã giữ.

### Bài 6. Viết quyết định khi muốn giảm lớp lưu

**Đầu vào:** Oracle PASS. Có đề nghị “bỏ ảnh C0, dọn change log, chuyển Corporate Memory sang cold vì current C1 và bản PDF tháng11 vẫn còn”. Chưa có bằng chứng capability cold của loại aDSO, chưa thử dựng lại chi tiết từ PDF, chưa xác nhận retention và downstream delta.

**Đầu ra:** Một phiếu tối đa tám dòng phân biệt điều đã đạt, những gì chưa chứng minh, quyết định thiết kế hiện tại, owner cần xác nhận và phép kiểm cần làm trước thay đổi. Không viết hướng dẫn bấm xóa hay gọi API.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Chọn P4 theo hợp đồng. CM_ACCEPTED có thể kiêm nguồn HIST_CUT nếu giữ đủ ảnh, ngữ cảnh và thử tái lập đạt; không cần sao thêm vật lý chỉ để có hai tên lớp. Raw: attempt+receipt row; history: cut+full source key; current: full source key của cut hiện hành. Không đủ bằng chứng dựng trạng thái nguồn 17:35 nếu không có ảnh/sự kiện đúng mốc, dù có C0/C1.

**Bài 2.** Sáu receipt, VND1400000/USD12155. Thiếu K08/K09/K10; USD K08+100 và K10−100 bù nhau nên mất cả hai không đổi total. Chưa đủ key, chưa complete; giữ HOLD C1 và current vẫn là C0. Không đổi expected C1 thành sáu dòng để hợp thức hóa.

**Bài 3.** 32 là quan sát nhận;17 là phiên bản cut–key được chấp nhận;9 là current key. Hai ảnh cộng thành VND3250000/USD24255, không phải current C1 VND1650000/USD12155. Original dùng C0/RULE_V1/MAP_V1; restated dùng C1 cùng rule/map. A12 không sinh thêm snapshot nghiệp vụ.

**Bài 4.** X có8 dòng, thiếu1/thừa0/changed0 trên phần chung; Y có9 dòng, thiếu0/thừa0/changed1; Z có9 dòng, thiếu0/thừa0/changed2. Mọi ca đều VND1650000/USD12155. X bị bắt bằng key coverage, Y/Z bằng payload. Company B chuẩn NORTH500000/SOUTH250000; Y không có nhóm NORTH và SOUTH750000, sai −500000/+500000 so với chuẩn.

**Bài 5.** V1 có10 dòng, extra K07, VND1750000/USD12155; V2 có8 dòng, thiếu K08, VND1650000/USD12055. Snapshot Support phải đúng nguồn FULL, phạm vi, cấu hình/type/release, khóa và semantics được nguồn hỗ trợ; không phải nút tạo lịch sử mọi cut. K07 vắng ở current C1 nhưng từng có trong C0; lịch sử C0 chỉ thay theo chính sách/vòng đời được duyệt, không bị sửa để giống current.

**Bài 6.** Có thể ghi: “PASS fixture C0/C1 và bridge; SAP runtime chưa kiểm. Giữ thiết kế giữ C0 và chưa chấp nhận đề nghị dọn/chuyển lớp. Current/PDF chưa chứng minh tái lập full key/payload C0. Owner dữ liệu xác nhận retention và mục đích original; owner BW xác minh dependency/delta và modeling properties; owner quyền xác nhận audience. Thử dựng lại original và đọc phần lịch sử qua đường được hỗ trợ, gồm dòng0/currency và rule/map cũ. Khi mọi điều kiện đạt mới lập thay đổi riêng có phê duyệt; không thực hiện trong bài.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng có cùng posting period chưa chắc cùng thuộc bản “đã biết tại C0”?
2. Nếu bỏ ledger khỏi full source key vì fixture chỉ có 0L, điều gì có thể sai khi tái dùng thiết kế cho phạm vi khác?
3. Nhãn complete=true và phép so với expected khác nhau ở điểm nào? Cả hai còn thiếu bằng chứng gì về nguồn thật?
4. Cùng một cut C1 nhưng mapping đổi từ MAP_V1 sang MAP_V2: vì sao không thể gán toàn bộ chênh lệch báo cáo cho sửa dữ liệu nguồn?
5. Tái lập báo cáo cũ khác rollback kho đang phục vụ ở đâu, và vì sao câu hỏi lịch sử không tự cho phép rollback?
6. Vì sao receivedAt muộn hơn không đủ kết luận đó là revision nghiệp vụ mới hơn?
7. Nếu một bộ dữ liệu được lưu lâu và đọc được bởi quản trị viên, đã đủ xác nhận người xem báo cáo đọc lại được publication lịch sử chưa?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Posting period mô tả kỳ nghiệp vụ, không phải mốc kho biết dữ liệu. Dòng được biết ở C1 vẫn có thể thuộc kỳ 2026-11 nhưng không được thêm vào C0 dưới tên original; cần cut và danh tính publication để phân biệt.

**Câu 2.** Khi thêm ledger khác, hai dòng khác nguồn có thể va cùng key và ghi đè hoặc bị ghép sai. Khóa phải phản ánh hợp đồng nguồn đầy đủ; dữ liệu mẫu chỉ có một giá trị không chứng minh trường đó luôn thừa.

**Câu 3.** complete=true là lời khai trạng thái; so key/payload kiểm candidate có đúng chuẩn đã nhập hay không. Cả hai không tự xác nhận producer đã đưa đủ dữ liệu nguồn hoặc expected không bị dựng sai; cần manifest/phạm vi và bằng chứng completeness độc lập được owner xác nhận.

**Câu 4.** Mapping là một đầu vào tính toán khác với ảnh nguồn. Giữ rule/map cố định để đo tác động C0→C1, rồi giữ C1 cố định để đo MAP_V1→MAP_V2; nếu thay đồng thời thì bridge trộn hai nguyên nhân và bản original không còn được nhận diện chính xác.

**Câu 5.** Tái lập là đọc/tính theo ảnh và ngữ cảnh cũ; rollback thay trạng thái kho và có thể ảnh hưởng consumer, request hoặc downstream. Hợp đồng xem lịch sử không cấp phép thay current; nếu thiếu ảnh để tái lập thì ghi phần chưa chứng minh thay vì tự hoàn tác production.

**Câu 6.** Vận chuyển có thể trễ hoặc gửi lại cut cũ sau cut mới. Thứ tự nghiệp vụ phải do hợp đồng nguồn/điều phối xác nhận; lab dùng ordinal C0/C1 và không nâng replay cũ thành current mới.

**Câu 7.** Chưa đủ: lưu còn dữ liệu, khả năng đọc kỹ thuật và quyền của audience trên đúng đường đọc là ba bằng chứng riêng. Phải xác nhận cut/rule/map và đường đọc được hỗ trợ, phạm vi/currency đầu ra, quyền hiện tại của người xem; quyền admin hoặc audience ở lần ký không thay cho các kiểm đó.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ câu hỏi current, original, restated và mốc không có dữ liệu; không hứa lịch sử nguồn liên tục từ hai snapshot.
- [ ] Chốt scope và đủ bảy trường source key; tách grain receipt, cut–key và current, không dùng nhãn K01 thay khóa.
- [ ] Đối chiếu C0 tám khóa và C1 chín khóa với expected độc lập; phân biệt posting period, cut, attempt và publication.
- [ ] Tính lại VND1600000/USD12100 của C0, VND1650000/USD12155 của C1 và bridge +50000/+55 theo currency.
- [ ] Kiểm dòng 0, số âm, payload center và hai sai tiền bù nhau; total đúng nhưng sai key/payload vẫn HOLD.
- [ ] Kiểm A10 thiếu, A12 replay, cut cũ đến lại và cùng cut khác payload; không đổi current bằng attempt lỗi hoặc nhân state vì replay.
- [ ] Giữ đúng semantics K07 vắng ở current C1 nhưng còn trong C0; giữ K08 và K10 riêng theo hợp đồng nguồn.
- [ ] Liên kết original/restated tới đúng cut, RULE_V1/MAP_V1 và artifact cần giữ; không dùng tên tháng để thay publication ID.
- [ ] Xác định audience hiện tại trên đúng đường đọc; chưa kiểm quyền thì ghi HOLD/UNKNOWN, không lấy output admin làm nghiệm thu người xem.
- [ ] Ghi owner và bằng chứng retention, dependency/delta, khả năng dựng lại trước khi đề nghị giảm persistence hoặc dọn dữ liệu.
- [ ] Tách quyết định tier khỏi vai trò logic; chỉ kết luận đáp ứng lịch sử khi capability theo release và đường đọc bao phủ dữ liệu đã được kiểm phù hợp.
- [ ] Bàn giao rõ PASS fixture và phần SAP runtime chưa thực hiện; không coi phiếu là lệnh kết nối, cấu hình, xóa, chuyển tier hay công bố.

## Ghi nhớ khi bàn giao lựa chọn lưu trữ

Một lớp lưu tốt phải trả lời rõ **giữ dữ liệu gì, ở grain nào, tại cut nào, theo quy tắc nào, cho ai và đến khi nào theo chính sách đã duyệt**. Raw nhiều dòng chưa chắc báo cáo đủ; current đúng chưa chắc tái lập được original; change log chưa tự là lịch sử báo cáo; tier rẻ hơn chưa tự bảo toàn khả năng đối soát.

Với SYN_STORAGE_03, lựa chọn được chứng minh trong bộ nhớ là giữ hai ảnh được chấp nhận, current C1 và registry công bố. Kết quả không cấp quyền kết nối, thay modeling properties, rollback, xóa dữ liệu, dọn change log, chuyển tier hoặc công bố lại báo cáo. Những việc đó cần phạm vi và bằng chứng runtime riêng của tổ chức.

## Tài liệu tham khảo

Nguồn SAP chính thức được mở hoặc đối chiếu trong tìm kiếm SAP ngày **17/12/2026**. Một số trang Help dùng nội dung động; các chi tiết làm việc đã được đối chiếu thêm với bài SAP Learning tương ứng. Khi áp dụng, dùng tài liệu đúng release và modeling properties. Fixture, tên lớp lab, cut, attempt, registry và toàn bộ số liệu là thiết kế học tập của bài.

1. [Introducing the Enhanced Layered Scalable Architecture (LSA++)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/introducing-the-enhanced-layered-scalable-architecture-lsa-_b2b6a2df-262c-459e-af01-a2b5d2238f51): vai trò các lớp và lịch sử dữ liệu đã tải, không quy định một số lớp vật lý cố định.
2. [Using the Staging DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-staging-datastore-object_a30e2276-93ca-4082-9650-28b11d3140df): Inbound Queue Only, request và phiên bản dòng nhận.
3. [Using the Standard DataStore Object](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/using-the-standard-datastore-object_bfe43684-098b-40fb-ac6f-f9c537d337b1): semantic key, update behavior và active data phục vụ báo cáo.
4. [Standard DataStore Object](https://help.sap.com/docs/SAP_BW/107a6e8a38b74ede94c833ca3b7b6f51/871ca871e84a44cf82e48f2099208574.html): Write Change Log, activation và điều kiện Snapshot Support cho FULL.
5. [Working with the DataStore Object (advanced)](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/working-with-the-datastore-object-advanced-_b1fbbc9a-e6ad-44bf-bfce-d5b2defa3ccb): modeling properties, các vai trò bảng và giới hạn giao diện truy cập được hỗ trợ.
6. [Administrating DataStore Objects (advanced)](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/administrating-datastore-objects-advanced-_c7b8c197-57da-4554-99c5-8e6b29554b0f): load/activation request, dependency và tác động dọn change log.
7. [Data Tiering](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a2e3fa51c450451e10000000a421937.html): phân biệt tầng lưu trữ với vai trò lịch sử nghiệp vụ.
8. [Managing the Data Lifecycle](https://learning.sap.com/courses/upgrading-your-sap-bw-skills-to-sap-bw-4hana/managing-the-data-lifecycle_a47f114c-aa34-4c3d-8877-61e440aab7ec): DTO, điều kiện đọc phần cold và giới hạn theo loại aDSO.
