# Đánh giá tác động khi nguồn đổi trường hoặc kiểu dữ liệu

> **Trọng tâm bài học:** Lần theo một thay đổi trường hoặc kiểu dữ liệu từ nguồn đến mapping, khóa chứng từ, measure, phân quyền và consumer để lập hồ sơ tác động có bằng chứng. **Nguyên tắc cốt lõi:** Chỉ chấp nhận thay đổi khi hợp đồng cấu trúc, giá trị và ngữ cảnh vận hành đều được kiểm đúng phạm vi; Validate hoặc tổng tiền khớp không thay thế được các cửa còn thiếu.

## Mục tiêu học tập

- Phân loại add/drop/rename, đổi precision/scale, khóa và nullable theo rủi ro đối với DOC_VALUE_V1.
- Phân biệt source schema, định nghĩa lưu, runtime và snapshot dữ liệu để chọn bằng chứng đúng cửa.
- Lập ma trận tác động theo cột, data lineage, dependency, DAC và consumer; ghi UNKNOWN khi thiếu quyền quan sát.
- Tính số dòng, chứng từ, tiền theo currency và delta từng khóa cho hai persona trên S1/S2 bằng fixture chính xác ba số lẻ.
- Kiểm chứng các ca mất dòng 0, làm tròn, COST NULL, mã có số 0 đầu và khóa va chạm mà grand total có thể che giấu.
- Viết quyết định go/no-go và kế hoạch khôi phục từng thành phần, tách PASS tính toán giả lập khỏi runtime SAP chưa chạy.

Một remote table vẫn có thể mở được sau khi nguồn đổi cấu trúc, trong khi một báo cáo đã mất ba chữ số lẻ, gộp hai mã khách hàng hoặc bỏ thông tin tiền tệ. Ngược lại, một cảnh báo kiểu dữ liệu không có nghĩa mọi sản phẩm phải ngừng vĩnh viễn: cần biết cột đổi ở đâu, ai dùng nó, hợp đồng nào bị ảnh hưởng và bằng chứng nào cho phép tiếp tục.

Bài thuộc **Kết nối Datasphere** trong SAP Data Analytics. Mục tiêu là lập hồ sơ tác động từ nguồn tới sản phẩm dữ liệu và báo cáo, sử dụng khóa chứng từ, metadata và phép đối chiếu số. Sau bài, người học cần giải thích được vì sao một thay đổi tương thích về hình thức vẫn có thể không tương thích về ý nghĩa; đồng thời phân biệt phần đã chứng minh bằng fixture với phần còn chờ xác minh trên sandbox được phép.

> **Phạm vi học tập:** Mọi space, connection, đối tượng, tài khoản, chứng từ và thời điểm dưới đây đều là giả lập. Oracle chỉ tính trên hằng số trong bộ nhớ, không mở kết nối, đọc bí mật, tạo bảng hoặc thay đổi hệ thống SAP. Những bước sản phẩm được nhắc tới là nội dung cần đưa vào kế hoạch được duyệt, không phải yêu cầu tự triển khai, refresh cấu trúc hay xóa dữ liệu thật.

## 1. Đánh giá thay đổi là đánh giá một chuỗi hợp đồng

### 1.1. Đừng gộp bốn trạng thái thành “schema mới nhất”

Cùng tên `RT_DOC_ITEM` có thể liên quan tới bốn trạng thái khác nhau:

| Trạng thái | Câu hỏi cần trả lời | Bằng chứng trong hồ sơ |
|---|---|---|
| Nguồn ứng dụng hoặc giao diện | Đối tượng nguồn hiện có những trường nào, kiểu gì, ý nghĩa gì? | Source object/version và bản metadata do chủ nguồn cung cấp |
| Định nghĩa Datasphere | Trình mô hình đang lưu cấu trúc nào? Có thay đổi chưa triển khai không? | Design version, source updates và validation |
| Đối tượng runtime | Đường đọc đang chạy dùng định nghĩa nào? | Runtime version, trạng thái từng object và thời điểm xác nhận |
| Dữ liệu quan sát | Dòng đang xem thuộc snapshot/checkpoint nào, được đọc bằng ai? | Mốc nguồn, RUN_ID, danh tính hiệu lực và số đối chiếu |

Một lần mở editor không chứng minh runtime đã đổi. Một lần chạy nạp thành công không chứng minh các consumer đã hiểu trường mới. Một báo cáo vẫn hiện số có thể đang dùng bản lưu trước thay đổi. Khi kết luận, luôn gắn số liệu với cả định nghĩa và mốc dữ liệu, thay vì ghi chung “đã refresh”.

### 1.2. Ba cửa chấp nhận độc lập

1. **Cửa cấu trúc:** đường kết nối, kiểu đối tượng và phiên bản đang dùng có xử lý được thay đổi theo cơ chế hỗ trợ không?
2. **Cửa hợp đồng dữ liệu:** khóa, grain, đơn vị, ý nghĩa measure, độ chính xác và chính sách giá trị thiếu có còn đúng không?
3. **Cửa vận hành và tiêu thụ:** mô hình phụ thuộc, bản lưu, quyền và báo cáo thực tế có bằng chứng cùng phiên bản không?

Cả ba phải được đánh giá. Trạng thái kỹ thuật không tự thay quyết định nghiệp vụ. Nếu mới tính được fixture, kết luận đúng là “phần tính toán đã kiểm; runtime chưa xác minh”, không phải “schema đã nâng cấp an toàn”.

## 2. Dùng đúng cơ chế xử lý thay đổi của SAP

### 2.1. Remote table: phát hiện không đồng nghĩa đã áp dụng

[SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f) mô tả `Validate Remote Tables` để nhận diện cập nhật cấu trúc nguồn và ảnh hưởng tới các đối tượng phụ thuộc. Đó là phép kiểm metadata, không phải bộ nghiệm thu số tiền. Hồ sơ cần ghi tên connection, tập remote table đã kiểm, thời điểm và kết quả; không suy rằng một lần Validate bảo đảm cấu trúc không đổi tiếp sau đó.

Theo [Process Source Changes in the Table Editor](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/process-source-changes-in-the-table-editor-622328b.md), việc lấy cập nhật cấu trúc có bước Refresh/nhập thay đổi và triển khai riêng. Với remote table đã replication, xử lý lại định nghĩa có thể liên quan tới dữ liệu bản sao và điều kiện redeploy. Không biến điều này thành thao tác “xóa replica rồi thử lại”: cần kế hoạch, quyền, khả năng nạp lại và kiểm dữ liệu được duyệt trước. Cơ chế cụ thể phải theo loại connection/adapter và trạng thái hiện tại.

### 2.2. Đối tượng phụ thuộc: cột mới không tự đi vào báo cáo

[Modifying Objects That Have Dependent Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/modifying-objects-that-have-dependent-objects-f315863.md) phân biệt thêm cột, đổi kiểu, xóa cột và đổi tham số. Xóa cột đang được dùng có thể phá consumer; đổi kiểu tạo cảnh báo cần rà. Tài liệu cũng nêu giới hạn đổi kiểu cột đang được DAC sử dụng. Vì vậy, không tự sửa kiểu cột công ty để hết lỗi rồi coi chính sách dòng vẫn như cũ. Chủ quản trị truy cập phải xác nhận phương án đúng cơ chế hỗ trợ.

Trong [Process Source Changes in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/process-source-changes-in-a-graphical-view-702350c.md), cột nguồn thêm mới bị loại khỏi output dependent view theo mặc định. Người rà phải đọc projection, mapping, filter, calculated column và output; việc “nguồn đã có CHANNEL” không chứng minh analytic model đã cung cấp CHANNEL. Các thay đổi được lưu với thay đổi được triển khai có ảnh hưởng trạng thái khác nhau, nên ghi riêng design-time và runtime.

[Process Source Changes in an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/process-source-changes-in-an-sql-view-f7e43ce.md) là hướng dẫn riêng cho SQL view. Không áp các thao tác node đồ họa nguyên xi cho SQL. Trong hồ sơ học tập, người viết đánh dấu nơi tham chiếu tên cũ và hợp đồng output cần giữ; không dùng `SELECT *` hay thay tên hàng loạt để tránh phải đánh giá consumer.

### 2.3. Replication flow không phải một tên khác của remote-table replication

[Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html) mô tả khả năng phát hiện schema change có điều kiện theo nguồn và đích. Phát hiện thay đổi không đồng nghĩa tự áp dụng schema: người phụ trách phải rà và chọn thay đổi được hỗ trợ theo đúng tổ hợp nguồn/đích. Cơ chế này không áp cho mọi connector; thay đổi như drop, rename hoặc đổi kiểu không được mặc định đi theo cùng cách với thêm cột nullable không khóa. Khi có replication flow, phải rà tài liệu đúng source/target/load mode của flow, bên cạnh hợp đồng consumer. Một remote table Validate thành công không nghiệm thu thay flow đó.

Với transformation flow, [Processing Changes to Sources and Target Tables](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/705292c01e5b41468d8d73b473599beb.html?locale=en-US&state=PRODUCTION&version=cloud) có quy trình xử lý thay đổi nguồn/đích riêng. Danh sách tác động phải bao gồm mapping cột, phép tính và schema bảng nhận, không chỉ những view dùng cột tiền.

## 3. Phân loại thay đổi theo tổn thất có thể xảy ra

Bảng dưới đây là khung đánh giá của bài, không phải ma trận tương thích tự động do SAP chứng nhận. “Có thể chấp nhận” luôn đi với điều kiện và bằng chứng.

| Thay đổi đề nghị | Rủi ro nghiệp vụ cần xét | Quyết định kiểm trước khi cho đi tiếp |
|---|---|---|
| Thêm cột nullable, không khóa | Cột chưa vào consumer hoặc đi vào bản xuất ngoài ý định | Kiểm schema output tường minh, mục đích, audience và giá trị mặc định |
| Xóa cột không còn hiển thị | Cột có thể còn dùng để join, filter, quyền hoặc drill | Rà dependency cấp cột và xác nhận chủ consumer |
| Đổi tên kỹ thuật | Mapping tên cũ hỏng; tên mới có thể khác nghĩa | Cần mapping đã được xác nhận, không đoán theo vị trí cột |
| Chỉ đổi tên nghiệp vụ | Người xem hiểu nhầm measure, tài liệu không còn thống nhất | Giữ locator và version, xác nhận label không che đổi nghĩa |
| Tăng độ dài chuỗi | Adapter, output hoặc file đích còn giới hạn cũ | Thử giá trị biên và kiểm từng lớp thực sự nhận được |
| Giảm độ dài chuỗi | Cắt mã, trùng khóa, mất dấu cách có nghĩa | Không cắt để vừa kiểu; giữ lỗi và thiết kế hợp đồng mới nếu cần |
| Tăng precision giữ scale | Miền phần nguyên lớn hơn nhưng downstream có thể không theo | Kiểm metadata toàn đường và giá trị lớn hợp lệ, không chỉ mẫu nhỏ |
| Tăng scale giữ precision | Thêm số lẻ nhưng giảm số chữ số phần nguyên | Tính cả `p-s`, kiểm biên cũ và mới |
| Giảm scale | Mất số lẻ hoặc phát sinh làm tròn khác cấp | Chốt chính sách mới; không áp ngầm vào contract cần giữ nguyên |
| Decimal thành chuỗi hoặc số gần đúng | Lỗi parse, locale, mất chính xác và đổi aggregate | Kiểm nguyên chuỗi/giá trị, miền số và trạng thái lỗi |
| Cột nullable thành bắt buộc hoặc ngược lại | Bản cũ không thỏa; SUM bỏ phần thiếu | Kiểm dữ liệu hiện tại, dữ liệu tương lai và cổng công bố |
| Đổi khóa hoặc grain | Hai giao dịch bị gộp, nạp sai/upsert đè dữ liệu | Xác nhận đầy đủ khóa mới, bridge tập khóa và logic vòng đời |
| Bỏ mã tiền/đơn vị | Một tổng không còn nghĩa; không thể so đúng | Chặn nhận hợp đồng tiền nếu không có bằng chứng thay thế được duyệt |
| Giữ nguyên schema nhưng đổi nghĩa NET | Cả pipeline chạy mà chỉ tiêu sai câu hỏi | Version contract và nghiệm thu lại, không chỉ so metadata |

### 3.1. Kiểu chứa được dữ liệu không chứng minh dữ liệu giữ nguyên

[Column Data Types](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/column-data-types-7b1dc6e.md) định nghĩa Decimal theo tổng chữ số `p` và số chữ số lẻ `s`, đồng thời nêu điều kiện thay kiểu của bảng đã có dữ liệu. Trong bài:

- `Decimal(15,3)` có tối đa 12 chữ số phần nguyên.
- `Decimal(17,3)` có tối đa 14 chữ số phần nguyên: mở rộng miền theo cách tính này.
- `Decimal(15,5)` chỉ còn tối đa 10 chữ số phần nguyên: không thể gọi chung là “rộng hơn vì scale tăng”.

Số `999999999999.999` thuộc miền minh họa `(15,3)` nhưng không thuộc `(15,5)`. Fixture nhỏ bên dưới vẫn vừa cả hai kiểu, vì vậy chỉ chạy fixture không thay được phép kiểm miền nghiệp vụ. Khả năng chuyển kiểu thật còn phải tra đúng đối tượng và đường kết nối.

### 3.2. Chuỗi mã là định danh, không phải số để cộng

`CUSTOMER='0010'` và `CUSTOMER='10'` là hai mã khác nhau trong hợp đồng giả lập. Chuyển cả hai thành số 10 có thể làm mất quan hệ với master data mà tổng tiền vẫn giữ nguyên. Định dạng lại thành bốn chữ số không tái tạo được mã ban đầu: không còn biết giá trị 10 xuất phát từ chuỗi nào. Giữ mã gốc khi thiết kế mapping; quyết định chuẩn hóa cần chủ dữ liệu, không được suy từ dáng vẻ toàn chữ số.

### 3.3. NULL là thay đổi hợp đồng công bố, không chỉ thay kiểu

Nếu COST của một dòng từ bắt buộc thành thiếu, báo cáo vẫn có thể hiện NET và tổng phần COST đã biết. Nhưng biên lợi nhuận đầy đủ chưa xác định. Cần giữ số dòng, số có giá trị, số thiếu và trạng thái đủ dữ liệu. Không bù `NULL` bằng 0 để làm cho schema mới “chạy giống trước”.

## 4. Tình huống DRIFT-08: nguồn đổi nhưng báo cáo cần giữ hợp đồng

### 4.1. Phạm vi và danh tính đã chốt

Nhóm tài chính cần kiểm NET/COST từ chứng từ trước khi chuyển một thay đổi cấu trúc sang chuỗi phân tích. Đầu ra kế hoạch là báo cáo SAC và đối tượng đối soát được duyệt; chưa có hệ thống nào được triển khai trong bài.

| Thành phần | Giá trị của case |
|---|---|
| Môi trường | LAB_DSP_QA, toàn bộ dữ liệu tổng hợp |
| Nguồn ứng dụng | Alias `ERP_SYN`, giao diện `SRC_DOC_V1`; không phải tên bảng/CDS SAP chuẩn |
| Connection | `CN_DOC_QA`, hồ sơ C1; loại cụ thể phải được chủ kết nối xác nhận khi có sandbox |
| Dữ liệu tham chiếu | Snapshot S1, source-as-of `2026-11-30T09:00:00+07:00` |
| Phiên bản schema và nghĩa | SOURCE_SCHEMA_V1 và DOC_VALUE_V1 |
| Lát nghiệp vụ | SOURCE ERP_SYN, CLIENT 100, LEDGER 0L, FY 2026, PERIOD 011, POSTED |
| U_A | Persona được phép A100 |
| U_AB | Persona được phép A100 và B200 |
| Bên ngoài cả hai | C300, cùng các dòng ngoài năm/kỳ/trạng thái đã chốt |
| Money | NET và COST có dấu, ba chữ số lẻ; không chuyển đổi tiền |
| Dung sai | 0 tại giá trị nền ba chữ số lẻ theo từng khóa/currency trong lượt giữ contract V1 |
| Hiển thị hai chữ số | Chỉ định dạng tại nơi được chốt; không thay giá trị nền để làm phép so |

Khóa dòng gồm `(SOURCE, CLIENT, LEDGER, COMPANY, FY, DOC, ITEM)`. Khóa chứng từ bỏ `ITEM`. `LINE_ID` là nhãn theo dõi fixture, không phải khóa tự suy dùng cho nguồn thật. PERIOD, STATE, CURRENCY, CUSTOMER và ngày là thuộc tính cần so, không được thêm vào khóa sau khi thấy lỗi để biến một dòng bị đổi phân loại thành “giao dịch khác”. Nguồn thật có grain khác phải có hợp đồng riêng.

### 4.2. Schema V1 cần lưu trong hồ sơ

Các tên sau là tên cột giả lập. Trường chuỗi luôn giữ nguyên ký tự, kể cả số 0 đầu.

| Cột hoặc nhóm cột | Kiểu hợp đồng V1 | Vai trò và điều kiện |
|---|---|---|
| SOURCE / CLIENT / LEDGER | String(12) / String(3) / String(2) | Phạm vi hệ nguồn; bắt buộc |
| COMPANY / FY | String(4) / Integer | Thành phần khóa, phạm vi chính sách người dùng |
| DOC / ITEM | String(10) / String(6) | Thành phần khóa; không chuyển sang số |
| PERIOD / STATE | String(3) / String(8) | Chọn kỳ/trạng thái; vẫn được đối chiếu như thuộc tính |
| CURRENCY | String(3) | Đơn vị áp dụng đồng thời NET/COST trong fixture |
| CUSTOMER | String(6) | Mã nghiệp vụ; `0010` khác `10` |
| NET_AMT / COST_AMT | Decimal(15,3) | Có dấu, bắt buộc; chưa làm tròn thành hai chữ số |
| POST_DATE | Date | Ngày chứng từ theo hợp đồng; không thay FY/PERIOD bằng suy tháng |

Nguồn đổi tên NET không cho phép tự suy đổi nghĩa. Nếu chủ nguồn xác nhận `NET_VALUE` là cùng NET của DOC_VALUE_V1, có thể đề nghị mapping tên mới về output ổn định; còn runtime, quyền và precision vẫn là các cửa riêng cần bằng chứng.

### 4.3. Fixture S1 hoàn chỉnh

Mọi dòng có SOURCE=`ERP_SYN`, CLIENT=`100`, LEDGER=`0L`. Trừ các dòng được ghi khác, FY=2026, PERIOD=`011`, STATE=`POSTED`, POST_DATE=`2026-11-30`. Các số tiền trong bảng dùng dấu chấm thập phân, không có dấu phân nhóm.

| LINE_ID | COMPANY | DOC | ITEM | CUSTOMER | CURRENCY | NET_AMT | COST_AMT | Ngoại lệ phạm vi |
|---|---|---|---|---|---|---:|---:|---|
| L01 | A100 | 0000001001 | 000010 | 0010 | USD | 100.005 | 60.003 | Không |
| L02 | A100 | 0000001001 | 000020 | 0010 | USD | 49.995 | 29.997 | Không |
| L03 | A100 | 0000001002 | 000010 | 10 | USD | -20.000 | -12.000 | Không |
| L04 | A100 | 0000001003 | 000010 | 0010 | USD | 0.000 | 0.000 | Dòng 0 hợp lệ |
| L05 | A100 | 0000001004 | 000010 | A00001 | EUR | 200.125 | 120.075 | Không |
| L06 | A100 | 0000001005 | 000010 | 000020 | USD | 10.005 | 6.003 | Không |
| L07 | B200 | 0000001001 | 000010 | 0010 | USD | 300.000 | 180.000 | DOC/ITEM trùng L01 nhưng khác COMPANY |
| L08 | B200 | 0000001006 | 000010 | 10 | USD | -50.000 | -30.000 | Không |
| L09 | B200 | 0000001007 | 000010 | A00001 | EUR | 100.875 | 60.525 | Không |
| L10 | B200 | 0000001008 | 000010 | 000020 | USD | 50.000 | 30.000 | Không |
| L11 | C300 | 0000001009 | 000010 | 0010 | USD | 999.000 | 599.400 | Công ty ngoài quyền cả hai persona |
| L12 | A100 | 0000001010 | 000010 | 0010 | USD | 700.000 | 420.000 | FY=2025 |
| L13 | A100 | 0000001011 | 000010 | 0010 | USD | 800.000 | 480.000 | PERIOD=012 |
| L14 | A100 | 0000001012 | 000010 | 0010 | USD | 900.000 | 540.000 | STATE=DRAFT |

U_A phải giữ L01–L06: 6 dòng, 5 chứng từ. U_AB phải giữ L01–L10: 10 dòng, 9 chứng từ. Hai dòng L01/L07 không phải bản sao; bỏ COMPANY khỏi khóa sẽ làm chúng va chạm. L04 phải còn dù loại nó không làm đổi tổng tiền.

### 4.4. Số kiểm soát chuẩn

| Persona / nhóm | Dòng | Chứng từ | NET | COST | MARGIN=NET−COST |
|---|---:|---:|---:|---:|---:|
| U_A / USD | 5 | 4 | 140.005 | 84.003 | 56.002 |
| U_A / EUR | 1 | 1 | 200.125 | 120.075 | 80.050 |
| U_AB / USD | 8 | 7 | 440.005 | 264.003 | 176.002 |
| U_AB / EUR | 2 | 2 | 301.000 | 180.600 | 120.400 |

Các chứng từ thuộc hai currency khác nhau trong fixture nên số chứng từ nhóm cộng lại được ở bộ số này; không suy điều đó cho mọi nguồn. Đếm chứng từ tổng phải theo khóa đầy đủ, không cộng tùy ý các distinct của nhóm.

Tính U_A/USD: `100.005 + 49.995 - 20.000 + 0.000 + 10.005 = 140.005`. COST tương ứng là `84.003`. Tại nhóm, margin được tính từ các thành phần cùng currency. Không cộng USD với EUR thành một dòng “tổng tiền”.

## 5. Lập bản đồ tác động theo cột và theo consumer

### 5.1. Graph của case, không phải ảnh runtime

```mermaid
flowchart TD
    S["SRC_DOC_V1: nguồn S1 và schema V1"] --> R["INBOUND: RT_DOC_ITEM"]
    R --> N["FIN_CORE: V_DOC_NORM mapping tường minh"]
    N --> F["FIN_CORE: F_DOC_VALUE giữ grain dòng"]
    P["Policy P1 và persona được duyệt"] --> D["DAC_COMPANY: ranh giới được xác nhận"]
    D --> F
    F --> A["AM_DOC_VALUE: số đo và currency"]
    F --> V["V_DOC_AUDIT: khóa và giá trị nền"]
    A --> C["SAC hoặc workbook theo hợp đồng"]
    V --> E["Bằng chứng đối chiếu riêng từng persona"]
    M["Metadata source mới và phiếu change"] --> I["Impact matrix và cửa quyết định"]
    R --> I
    C --> I
    E --> I
```

Sơ đồ là mô hình học tập, chưa chứng minh đối tượng đã được tạo, share hay bảo vệ. DAC và các quyền được chốt trong thiết kế phòng thủ; bài không hướng dẫn lách DAC, tự cấp quyền hoặc lấy dữ liệu ngoài kế hoạch thử.

[Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md) phân biệt Data Analysis với Dependency Analysis có thêm association/DAC, đồng thời có giới hạn phân tích cột và quyền quan sát. Khi có nút Unauthorized hoặc đường phân tích dừng, ghi “chưa biết phần này” cùng đầu mối xác nhận, không ghi “không có consumer”. Không thử đường truy cập khác để mở phần bị hạn chế.

### 5.2. Ma trận tác động cần có người chịu trách nhiệm

| Cột đổi | Điểm dùng trong case | Kiểm chức năng/ngữ nghĩa | Chủ xác nhận |
|---|---|---|---|
| NET_AMT / COST_AMT | Mapping, calculated margin, measure và đối soát | Giá trị nền, p/s, NULL, dấu, tổng theo currency | Chủ chỉ tiêu + modeler |
| CURRENCY | Nhóm tiền, liên kết semantic, bản xuất | Không mất mã, không đổi nhãn thay chuyển đổi | Chủ chỉ tiêu + consumer |
| COMPANY | Khóa, policy P1, filter và subtotal | Cùng identity, đúng expected scope; không dùng filter client thay bảo vệ | Chủ truy cập + chủ nguồn |
| DOC / ITEM | Uniqueness, merge, trace và drill | Giữ chuỗi, đủ khóa, số chứng từ và số lần xuất hiện | Chủ nguồn + ingestion owner |
| CUSTOMER | Association tới dimension và caption | 0010 khác 10, text theo đúng phạm vi | Chủ master data |
| PERIOD / POST_DATE | Filter, mốc so và báo cáo kỳ | Không đổi fiscal period thành tháng tự suy | Chủ nghiệp vụ |
| CHANNEL mới | Projection tương lai, schema xuất | Không tự thêm vào output; duyệt audience và nghĩa trước | Chủ sản phẩm dữ liệu |

Mỗi hàng cần một cột “bằng chứng đang có / còn thiếu” khi dùng thật. Người chịu trách nhiệm model không thay chủ nguồn xác nhận ý nghĩa NET. Chủ nguồn nói kiểu mới hợp lệ cũng không thay consumer xác nhận workbook giữ đúng total, nhãn và đơn vị.

### 5.3. Không dừng ở consumer hiện trên graph

Trong case, bảng đối soát và workbook là hai hợp đồng khác nhau. Workbook có thể lưu số cũ; bản xuất có thể đã được gửi; một công việc nạp có thể dùng tên cột theo mapping cũ. Danh mục consumer bổ sung được lấy từ sổ sản phẩm đã duyệt và chủ sở hữu, không phải từ dò quét tài nguyên. Một trường không xuất hiện trên chart vẫn có thể được dùng làm khóa, filter, quan hệ hoặc chính sách dòng.

## 6. Đọc các biến thể nguồn mà không cộng dồn chúng

Mỗi ca dưới đây bắt đầu lại từ S1, trừ ca ghi rõ S2. Chúng là dữ liệu/định nghĩa sai hoặc mới dựng sẵn để học đánh giá, không phải yêu cầu làm thay đổi nguồn thật.

### 6.1. Thêm CHANNEL nullable: tương thích với output cũ theo điều kiện

Nguồn đề nghị thêm `CHANNEL:String(8)` không khóa, nullable. DOC_VALUE_V1 chưa yêu cầu CHANNEL. Một phương án là giữ output cũ bằng projection tường minh; kết quả normalized phải còn đúng tập cột hợp đồng, khóa và money. Không tự dùng cột mới để filter các dòng NULL, vì như vậy đã đổi tập chứng từ.

Ở cửa cấu trúc, phải xác nhận feature thật hỗ trợ cập nhật này. Ở cửa nội dung, chưa công bố CHANNEL cho consumer nếu chưa có nghĩa, độ phủ, chủ sở hữu và audience. Việc có thể giữ output V1 không đồng nghĩa đã nghiệm thu yêu cầu phân tích theo kênh mới.

### 6.2. Đổi NET_AMT thành NET_VALUE: mapping tường minh, không đoán nghĩa

Giả sử chủ nguồn xác nhận rename thuần túy, vẫn ba chữ số lẻ, cùng dấu và nghĩa NET. Phiếu mapping đề nghị là `NET_VALUE → NET_AMT` tại ranh giới chuẩn hóa. Đầu ra V1 được so từng khóa với S1; tên mới không được rơi khỏi phép so hoặc biến thành NULL rồi được tổng bỏ qua.

Nếu `NET_VALUE` thực ra là tiền trước chiết khấu, không được dùng alias để gọi nó là NET cũ. Phải sửa contract, đưa ra phiên bản sản phẩm thích hợp và nghiệm thu theo kỳ vọng mới. Metadata so tên hoặc sample tổng không tự xác nhận ngữ nghĩa.

### 6.3. Giảm scale: ba phép toán không được gọi chung là CAST

Với hợp đồng V1 cần giữ ba chữ số, chuyển sang hai chữ số đã có khả năng mất dữ liệu. Để minh họa, ca `ROUND2_EACH_LINE` **tự định nghĩa** half-away-from-zero ở hai chữ số cho từng dòng rồi biểu diễn lại ba chữ số. Đây không phải dự đoán hành vi CAST của adapter/SAP.

- U_A/USD bị đổi từ `140.005` thành `140.020`, lệch `+0.015`.
- U_A/EUR từ `200.125` thành `200.130`, lệch `+0.005`.
- U_AB/EUR từ `301.000` thành `301.010`, lệch `+0.010`.

Nếu chỉ làm tròn tổng U_A/USD tới hai chữ số theo cùng quy tắc, nó là `140.01`, khác tổng các dòng đã làm tròn `140.02`. Không chỉnh một hệ số hoặc nới dung sai sau khi thấy chênh. Nếu nghiệp vụ thật muốn đổi chính sách, cần một contract mới ghi cấp làm tròn, chế độ, thời điểm hiệu lực và cách so số lịch sử. Các ca âm điểm giữa như `-1.005 → -1.01` phải được kiểm riêng.

### 6.4. COST nullable: NET khớp nhưng margin chưa được duyệt

Ca riêng thay COST L02 thành NULL. U_A vẫn có sáu dòng/năm chứng từ; NET USD vẫn `140.005`. COST USD phần đã biết chỉ còn `84.003 - 29.997 = 54.006`. Không dùng `140.005 - 54.006` làm biên lợi nhuận đầy đủ. Ghi một giá trị COST thiếu, giữ `approvedCost/approvedMargin` chưa xác định và chuyển ngoại lệ cho chủ dữ liệu.

### 6.5. Mất mã hoặc thành phần khóa: tổng không cứu được định danh

- Nếu observed bỏ L04, NET/COST không đổi nhưng chỉ còn năm dòng/bốn chứng từ cho U_A: không đạt độ phủ.
- Nếu CUSTOMER của L01 chuyển từ chuỗi 0010 thành chuỗi 10, khóa vẫn còn và tiền có thể khớp; thuộc tính định danh khách đã sai.
- Nếu bỏ COMPANY khỏi định nghĩa khóa U_AB, L01 và L07 va chạm. Không tự chọn dòng có timestamp lớn nhất khi case không có quy tắc đó.
- Nếu CURRENCY bị bỏ, không đủ điều kiện so delta tiền. Không “phục hồi” USD bằng mặc định vì nhóm nhỏ hiện thường là USD.

### 6.6. Lệch bù nhau: schema và net đều giữ nguyên

Ca riêng tăng NET L01 thêm `0.010 USD` và giảm NET L03 `0.010 USD`. Tổng USD không đổi, số dòng/khóa cũng không đổi. Hai khóa sai và tổng trị tuyệt đối chênh lệch bằng `0.020 USD`. Với ca khác giảm L01 `1.000 USD`, tăng L05 `1.000 EUR`, không được gộp hai delta thành 0: chúng khác đơn vị.

### 6.7. S2 hợp lệ không phải bằng chứng schema mới làm sai

S2 là snapshot khác của cùng hợp đồng, có đúng ba thay đổi nghiệp vụ:

1. NET/COST L02 thành `59.995 / 35.997 USD`.
2. L06 không còn trong snapshot hiện hành.
3. Thêm L15/A100/DOC `0000001013`/ITEM `000010`/CUSTOMER `000020`, POSTED, kỳ 011, `20.000 / 12.000 USD`; các thuộc tính mặc định giống S1.

U_A/S2 vẫn sáu dòng/năm chứng từ nhưng USD=`160.000/96.000/64.000`, EUR giữ `200.125/120.075/80.050`. U_AB/S2 có USD=`460.000/276.000/184.000`, EUR không đổi. Nếu một bên S1, một bên S2, trước tiên đó là khác mốc dữ liệu. Chạy cùng S1 nếu được giữ và được phép, hoặc tính kỳ vọng S2 rồi chạy cả hai phía cùng S2. Không trộn snapshot, cũng không dùng khác snapshot để bỏ qua lỗi giá trị trên cùng S1.

## 7. Oracle tự chứa: kiểm cấu trúc và giá trị của các ca học tập

Chương trình sau không gọi SAP, không dùng filesystem/network và không thực thi DDL/DML. Nó dùng số nguyên `BigInt` theo một phần nghìn đơn vị của **từng currency**; vì thế `100.005` là `100005`, không phải phép tính tiền bằng floating-point. Oracle chỉ bao phủ hợp đồng/fixture được viết ra, không thay kiểm adapter hoặc metadata runtime.

Observed không được lọc lại theo expected trước khi so, vì việc đó có thể xóa chính dòng ngoài phạm vi cần phát hiện. Khi khóa trùng hoặc NULL, phép so từng cặp bị chặn. Khi currency khác hoặc amount thiếu, không trừ chéo đơn vị hoặc thay bằng 0. Các cổng manifest/identity phải được kiểm riêng trước khi dùng kết quả so.

```javascript
// DRIFT-08. Synthetic data only. No SAP, file, or network operations.
const raw = [
  ["L01","A100","0000001001","000010","0010","USD","100.005","60.003"],
  ["L02","A100","0000001001","000020","0010","USD","49.995","29.997"],
  ["L03","A100","0000001002","000010","10","USD","-20.000","-12.000"],
  ["L04","A100","0000001003","000010","0010","USD","0.000","0.000"],
  ["L05","A100","0000001004","000010","A00001","EUR","200.125","120.075"],
  ["L06","A100","0000001005","000010","000020","USD","10.005","6.003"],
  ["L07","B200","0000001001","000010","0010","USD","300.000","180.000"],
  ["L08","B200","0000001006","000010","10","USD","-50.000","-30.000"],
  ["L09","B200","0000001007","000010","A00001","EUR","100.875","60.525"],
  ["L10","B200","0000001008","000010","000020","USD","50.000","30.000"],
  ["L11","C300","0000001009","000010","0010","USD","999.000","599.400"],
  ["L12","A100","0000001010","000010","0010","USD","700.000","420.000"],
  ["L13","A100","0000001011","000010","0010","USD","800.000","480.000"],
  ["L14","A100","0000001012","000010","0010","USD","900.000","540.000"]
];
const S1 = raw.map(([id,company,doc,item,customer,currency,net,cost]) => ({
  id,source:"ERP_SYN",client:"100",ledger:"0L",company,
  year:id==="L12" ? 2025 : 2026,
  period:id==="L13" ? "012" : "011",
  state:id==="L14" ? "DRAFT" : "POSTED",
  doc,item,customer,currency,net,cost,date:"2026-11-30"
}));
const clone = rows => rows.map(x => ({...x}));
const assert = (ok,label) => { if (!ok) throw new Error(label); };
const eq = (a,b,label) => assert(JSON.stringify(a)===JSON.stringify(b),label);
const abs = n => n<0n ? -n : n;
function milli(s) {
  if (typeof s!=="string" || !/^-?\d+\.\d{3}$/.test(s)) return null;
  const negative=s.startsWith("-");
  const [whole,fraction]=(negative?s.slice(1):s).split(".");
  const n=BigInt(whole)*1000n+BigInt(fraction);
  return negative ? -n : n;
}
function fmt(n) {
  const a=abs(n);
  return (n<0n?"-":"")+(a/1000n)+"."+String(a%1000n).padStart(3,"0");
}
const keyFields=["source","client","ledger","company","year","doc","item"];
const attrs=["period","state","currency","customer","date"];
const key = (r,fields=keyFields) => JSON.stringify(fields.map(f=>r[f]));
function indexed(rows,fields=keyFields) {
  const map=new Map(),duplicates=[],invalid=[];
  for (const r of rows) {
    if (fields.some(f=>r[f]===null || r[f]===undefined || r[f]==="")) {
      invalid.push(r.id); continue;
    }
    const k=key(r,fields);
    if (map.has(k)) duplicates.push(k); else map.set(k,r);
  }
  return {map,duplicates,invalid};
}
function scope(rows,persona) {
  const allowed=persona==="U_A"?["A100"]:["A100","B200"];
  return rows.filter(r=>r.source==="ERP_SYN" && r.client==="100"
    && r.ledger==="0L" && r.year===2026 && r.period==="011"
    && r.state==="POSTED" && allowed.includes(r.company));
}
function totals(rows) {
  const groups=new Map();
  for (const r of rows) {
    assert(typeof r.currency==="string" && r.currency.length===3,"currency required");
    const g=groups.get(r.currency) ?? {
      currency:r.currency,rows:0,docs:new Set(),net:0n,cost:0n,
      missingNet:0,missingCost:0
    };
    g.rows++; g.docs.add(key(r,keyFields.slice(0,-1)));
    const n=milli(r.net), c=milli(r.cost);
    if(n===null) g.missingNet++; else g.net+=n;
    if(c===null) g.missingCost++; else g.cost+=c;
    groups.set(r.currency,g);
  }
  return [...groups.values()].sort((a,b)=>a.currency.localeCompare(b.currency))
    .map(g=>({currency:g.currency,rows:g.rows,docs:g.docs.size,
      knownNet:fmt(g.net),knownCost:fmt(g.cost),
      missingNet:g.missingNet,missingCost:g.missingCost,
      approvedNet:g.missingNet?null:fmt(g.net),
      approvedCost:g.missingCost?null:fmt(g.cost),
      approvedMargin:(g.missingNet||g.missingCost)?null:fmt(g.net-g.cost)}));
}
function compare(expected,observed) {
  const e=indexed(expected),o=indexed(observed);
  if(e.invalid.length||o.invalid.length||e.duplicates.length||o.duplicates.length)
    return {pass:false,blocked:"INVALID_OR_DUPLICATE_KEY",deltaByCurrency:null};
  const missing=[],unexpected=[],changed=[],deltaByCurrency={};
  for(const [k,x] of e.map) {
    const y=o.map.get(k);
    if(!y) { missing.push(x.id); continue; }
    const differences=attrs.filter(f=>x[f]!==y[f]);
    if(x.currency!==y.currency) {
      changed.push({id:x.id,fields:differences,reason:"CURRENCY_MISMATCH"});
      continue;
    }
    const validCurrency=typeof x.currency==="string" && x.currency.length===3;
    if(!validCurrency) { changed.push({id:x.id,reason:"INVALID_CURRENCY"}); continue; }
    for(const field of ["net","cost"]) {
      const a=milli(x[field]),b=milli(y[field]);
      if(a===null||b===null) { differences.push(field+":MISSING_OR_FORMAT"); continue; }
      const d=b-a;
      const g=deltaByCurrency[x.currency] ??= {
        net:{signed:0n,absolute:0n},cost:{signed:0n,absolute:0n}
      };
      g[field].signed+=d;g[field].absolute+=abs(d);
      if(d!==0n) differences.push(field);
    }
    if(differences.length) changed.push({id:x.id,fields:differences});
  }
  for(const [k,y] of o.map) if(!e.map.has(k)) unexpected.push(y.id);
  return {pass:!missing.length&&!unexpected.length&&!changed.length,
    missing,unexpected,changed,deltaByCurrency};
}
function numberSummary(rows) {
  const ix=indexed(rows); assert(!ix.invalid.length&&!ix.duplicates.length,"unique");
  return [rows.length,new Set(rows.map(r=>key(r,keyFields.slice(0,-1)))).size,
    totals(rows).map(g=>[g.currency,g.knownNet,g.knownCost,g.approvedMargin])];
}
const A=scope(S1,"U_A"),AB=scope(S1,"U_AB");
eq(numberSummary(A),[6,5,[["EUR","200.125","120.075","80.050"],
  ["USD","140.005","84.003","56.002"]]],"A baseline");
eq(numberSummary(AB),[10,9,[["EUR","301.000","180.600","120.400"],
  ["USD","440.005","264.003","176.002"]]],"AB baseline");
assert(compare(A,clone(A)).pass,"same S1");
const projectedAdd=clone(A).map(r=>({...r,channel:null}))
  .map(({channel,...oldContract})=>oldContract);
assert(compare(A,projectedAdd).pass,"new column excluded from old output");
const renamed=clone(A).map(({net,...r})=>({...r,netValue:net}));
assert(!compare(A,renamed).pass,"unmapped rename fails");
const mapped=renamed.map(({netValue,...r})=>({...r,net:netValue}));
assert(compare(A,mapped).pass,"explicit rename mapping same values");
const missingZero=A.filter(r=>r.id!=="L04");
assert(!compare(A,missingZero).pass,"missing zero fails");
eq(totals(missingZero).map(g=>g.knownNet),totals(A).map(g=>g.knownNet),"net cannot prove rows");
const offset=clone(A);
offset.find(r=>r.id==="L01").net="100.015";
offset.find(r=>r.id==="L03").net="-20.010";
const offsetCheck=compare(A,offset);
assert(!offsetCheck.pass&&offsetCheck.deltaByCurrency.USD.net.signed===0n
  &&offsetCheck.deltaByCurrency.USD.net.absolute===20n,"offset 0.020 USD");
const cross=clone(A);
cross.find(r=>r.id==="L01").net="99.005";
cross.find(r=>r.id==="L05").net="201.125";
const crossCheck=compare(A,cross);
assert(!crossCheck.pass&&crossCheck.deltaByCurrency.USD.net.signed===-1000n
  &&crossCheck.deltaByCurrency.EUR.net.signed===1000n,"no cross currency cancellation");
const withNull=clone(A);withNull.find(r=>r.id==="L02").cost=null;
const usdNull=totals(withNull).find(g=>g.currency==="USD");
assert(!compare(A,withNull).pass&&usdNull.knownCost==="54.006"
  &&usdNull.missingCost===1&&usdNull.approvedMargin===null,"NULL blocks approval");
const badCustomer=clone(A);badCustomer[0].customer="10";
assert(!compare(A,badCustomer).pass,"leading zero lost");
const shortKey=keyFields.filter(f=>f!=="company");
assert(indexed(AB,shortKey).duplicates.length===1,"COMPANY removed collides");
assert(!compare(A,[...clone(A),{...A[0]}]).pass,"replay duplicate");
assert(!compare(A,[...clone(A),{...S1[10]}]).pass,"unexpected scope not filtered");
const withoutCurrency=clone(A).map(({currency,...r})=>r);
assert(!compare(A,withoutCurrency).pass,"missing currency");
function round2Milli(n) {
  const a=abs(n), rounded=((a+5n)/10n)*10n;
  return n<0n?-rounded:rounded;
}
const roundEach=clone(A).map(r=>({...r,net:fmt(round2Milli(milli(r.net))),
  cost:fmt(round2Milli(milli(r.cost)))}));
assert(!compare(A,roundEach).pass,"changed scale changes values");
assert(totals(roundEach).find(g=>g.currency==="USD").knownNet==="140.020","line rounding");
assert(fmt(round2Milli(140005n))==="140.010","total rounding");
assert(fmt(round2Milli(-1005n))==="-1.010","negative midpoint");
function fitsDecimal(s,p,scale) {
  if(typeof s!=="string"||!/^[-]?\d+(\.\d+)?$/.test(s)) return false;
  const [w,f=""]=s.replace(/^-/u,"").split(".");
  const significantWhole=w.replace(/^0+/u,"");
  return f.length<=scale&&significantWhole.length<=p-scale;
}
assert(fitsDecimal("999999999999.999",15,3),"old bound fits");
assert(!fitsDecimal("999999999999.999",15,5),"more scale less integer range");
assert(fitsDecimal("999999999999.999",17,3),"wider precision");
const S2=clone(S1).filter(r=>r.id!=="L06");
Object.assign(S2.find(r=>r.id==="L02"),{net:"59.995",cost:"35.997"});
S2.push({...S1[5],id:"L15",doc:"0000001013",net:"20.000",cost:"12.000"});
const A2=scope(S2,"U_A"),AB2=scope(S2,"U_AB");
eq(numberSummary(A2),[6,5,[["EUR","200.125","120.075","80.050"],
  ["USD","160.000","96.000","64.000"]]],"S2 A");
eq(numberSummary(AB2),[10,9,[["EUR","301.000","180.600","120.400"],
  ["USD","460.000","276.000","184.000"]]],"S2 AB");
assert(!compare(A,A2).pass,"same counts different snapshot");
assert(compare(A2,clone(A2)).pass,"compare same S2");
console.log("DRIFT-08: all fixture assertions PASS; SAP runtime NOT_EXECUTED");
console.log(JSON.stringify({A:numberSummary(A),AB:numberSummary(AB),A2:numberSummary(A2)},null,2));
```

Các phép kiểm `fitsDecimal` chỉ đánh giá miền chuỗi số theo quy ước minh họa, không mô phỏng validator SAP. `compare` chỉ so contract đang liệt kê; nó không phát hiện cột cấm được thêm vào bản xuất nếu bên gọi bỏ kiểm schema. Vì vậy ca thêm cột vẫn phải kiểm tập cột cho phép riêng, còn ca rename vẫn phải kiểm metadata/mapping và ý nghĩa do chủ nguồn xác nhận. Kết quả PASS của chương trình là bằng chứng tính toán fixture, không phải log HANA.

## 8. Quy trình đánh giá tác động có cổng dừng

### 8.1. Chốt hồ sơ thay đổi trước khi thử

Phiếu DRIFT-08 cần ghi rõ cột cũ/mới, kiểu cũ/mới, ý nghĩa cũ/mới, ngày hiệu lực và người xác nhận. Nếu mô tả chỉ là “cập nhật schema theo hệ nguồn”, chưa đủ để quyết định. Yêu cầu làm rõ qua chủ thay đổi đã được chỉ định; không tự khám phá thêm nguồn bằng quyền rộng hơn.

Tách ba tập:

- **Đối tượng thay đổi:** trong case là cấu trúc nguồn và mapping tên/kiểu được đề nghị.
- **Prerequisite cần rà:** connection type/adapter, metadata remote table, policy và khả năng nạp lại nếu có bản sao.
- **Consumer cần hồi quy:** fact, analytic model, view audit, workbook/bản xuất trong phạm vi sổ sản phẩm được duyệt.

Consumer cần được kiểm không có nghĩa được phép sửa nó. Nếu phát hiện một thay đổi ngoài phạm vi đang nằm trong prerequisite, dừng và phối hợp đúng chủ thay vì triển khai chung cho tiện.

### 8.2. Thu snapshot metadata và dữ liệu cùng nhau

Gói trước thay đổi gồm schema V1, contract V1, graph/dependency được phép quan sát, danh sách output cột tường minh, mốc S1 và bộ số theo hai persona. Gói đề nghị có schema V2 và danh sách mapping/cột bị ảnh hưởng. Chỉ giữ metadata và số giả lập/tối thiểu cần thiết; không đưa password, token, endpoint bí mật hoặc dữ liệu ngoài người nhận được phép vào hồ sơ.

Một snapshot metadata lúc 09:00 không tự mô tả dữ liệu đọc lúc 11:00 nếu nguồn đã đổi lần nữa. Lưu thời điểm kiểm và source version; nếu không có cơ chế chốt S1 được phép, giảm mức kết luận và đánh dấu cửa chưa xác minh.

### 8.3. Rà tác động trong từng lớp

1. Đọc diff cột và kiểu, không chỉ tên object.
2. Rà mapping/projection, điều kiện join/union/filter và công thức dùng cột đó.
3. Rà khóa ingestion/merge, giá trị rỗng và dấu tiền.
4. Rà semantic currency/UOM, measure aggregation, hierarchy và tham số liên quan.
5. Rà DAC, role và danh tính hiệu lực theo thiết kế đã duyệt; không đổi bảo vệ để hết lỗi.
6. Rà bản lưu/replica, flow và lịch nếu chúng nằm trong phạm vi; ghi rõ checkpoint nào còn hợp lệ.
7. Rà consumer/bản xuất theo grain và schema thực bàn giao, không chỉ preview nguồn.

Khi chưa đọc được một phần do giới hạn quyền, lập mục còn thiếu với người có thẩm quyền xác nhận. Điều này khác với kết luận phần đó không có tác động.

### 8.4. Thử đúng điều kiện rồi mới đề nghị go/no-go

Phép thử nhỏ trên sandbox, nếu sau này được cho phép, phải có expected trước observed. Chạy ca cơ sở và các biến thể được duyệt, tách riêng từng ca. Không sử dụng tài khoản rộng hơn chỉ vì báo cáo hẹp có ít dòng hơn oracle toàn nguồn.

Kết luận mỗi cửa có thể là ĐẠT, KHÔNG ĐẠT hoặc CHƯA XÁC MINH. Trong bài chưa có tenant nên các cửa runtime đều chưa xác minh, dù oracle tính đúng. Một quyết định go cho chuẩn bị PoC không phải go cho production.

## 9. Sản phẩm mẫu: hồ sơ quyết định DRIFT-08 đã điền

### 9.1. Bộ đầu ra có thể bàn giao

| Hiện vật | Nội dung đã có trong bài | Giới hạn hiện tại |
|---|---|---|
| Change register | Phân loại add/rename/type/key/NULL và nghĩa | Chưa phải yêu cầu thay đổi nguồn thật đã phê duyệt |
| Hợp đồng | DOC_VALUE_V1, khóa bảy thành phần, ba số lẻ, S1/P1 | Cần xác nhận object thực và identity khi có sandbox |
| Ma trận tác động | Source→remote→normalize→fact→AM/audit→consumer | Graph là thiết kế giả lập, chưa có metadata runtime |
| Bộ expected | Hai persona, dòng/chứng từ và money theo currency | Không suy SLA hoặc độ phủ dữ liệu sản xuất từ 14 dòng |
| Oracle | Phát hiện mất dòng 0, đổi mã, NULL, bù trừ, trùng, S1/S2 | Không kiểm adapter, quyền thật hay kiểu metadata thực tế |
| Kế hoạch khôi phục | Các thành phần cần quay về trạng thái chấp nhận | Không có thao tác rollback nào đã thực hiện |

### 9.2. Quyết định ba hướng và lý do thiết kế

**Hướng A:** thêm CHANNEL nullable nhưng giữ output V1 bằng projection tường minh, không dùng CHANNEL trong filter. Có thể đưa vào PoC cấu trúc theo đúng feature, với điều kiện mọi cửa dữ liệu/quyền/consumer còn đúng. CHANNEL chưa được phát hành như chiều báo cáo mới.

**Hướng B:** rename thuần NET_AMT→NET_VALUE đã được chủ nguồn chứng thực. Đề nghị mapping tường minh tại V_DOC_NORM và giữ output V1; kiểm lại metadata, từng khóa và từng measure. Nếu rename kèm đổi nghĩa, hướng B không còn hợp lệ.

**Hướng C:** giảm scale xuống hai chữ số hoặc bỏ COMPANY/CURRENCY. Không nhận dưới DOC_VALUE_V1: có mất giá trị/định danh/đơn vị. Nếu có yêu cầu nghiệp vụ mới, lập hợp đồng và kế hoạch chuyển đổi riêng thay vì gọi đó là sửa lỗi kỹ thuật nhỏ.

Ba quyết định thiết kế cần bảo vệ:

1. **Giữ hợp đồng output ổn định nhưng không che nghĩa mới:** alias chỉ xử lý tên đã được xác nhận, không biến gross thành net.
2. **Giữ khóa và giá trị nền sâu hơn số hiển thị:** L04 và ca offset chứng minh một grand total hoặc hai chữ số trên màn hình không đủ bảo đảm.
3. **Tách cấu trúc, dữ liệu và quyền:** chương trình không nhận biết effective identity, nên hồ sơ không dùng oracle PASS để thay cửa phân quyền hoặc runtime.

### 9.3. Phiếu kết luận mẫu

```text
CASE_ID: DRIFT-08
SCOPE: LAB_DSP_QA / CN_DOC_QA / RT_DOC_ITEM -> DOC_VALUE_V1 consumers
BASELINE: SOURCE_SCHEMA_V1 / DOC_VALUE_V1 / S1 / policy P1
KEY: SOURCE, CLIENT, LEDGER, COMPANY, FY, DOC, ITEM
EXPECTED_U_A: L01-L06; 6 rows / 5 documents
EXPECTED_U_A_USD: NET 140.005; COST 84.003; MARGIN 56.002
EXPECTED_U_A_EUR: NET 200.125; COST 120.075; MARGIN 80.050
DIRECTION_A: add nullable CHANNEL; keep old output; PoC conditional
DIRECTION_B: rename NET_VALUE with confirmed unchanged meaning; explicit mapping
DIRECTION_C: reduce scale/drop key or currency; NO-GO under DOC_VALUE_V1
FIXTURE_CALCULATION: assertions supplied; independent readback required
RUNTIME_AND_IDENTITY: NOT_EXECUTED / NOT_VERIFIED
DECISION: design assessment only; not a production acceptance
OPEN_ITEMS: actual source metadata, feature constraints, approved identity,
            consumer runtime, replica/flow recovery if applicable
```

Nếu cửa cấu trúc không hỗ trợ hướng A/B, không đổi type hoặc tắt kiểm soát để giữ kết luận ban đầu. Đổi phương án có người phê duyệt, cập nhật phạm vi và thử lại đúng hợp đồng. Nếu chủ nghiệp vụ yêu cầu đủ CHANNEL cho mọi dòng, ca nullable của hướng A chưa đáp ứng yêu cầu mới dù output V1 vẫn đúng.

### 9.4. Tiêu chí chấp nhận của sản phẩm mẫu

Bảng Given–When–Then chốt đầu vào, phép kiểm và kết luận để người rà có thể kiểm lại hồ sơ mà không suy diễn từ nhãn Deploy. Mỗi dòng là một ca độc lập, không cộng dồn biến thể.

| Given: dữ kiện đã chốt | When: phép kiểm trong hồ sơ | Then: đầu ra và quyết định |
|---|---|---|
| S1, U_A, NET_AMT đổi tên thành NET_VALUE và chủ nguồn xác nhận nghĩa không đổi | Ánh xạ tường minh về NET_AMT; kiểm allowlist output, bảy thành phần khóa, attributes và từng giá trị | Kỳ vọng 6 dòng/5 chứng từ; USD NET/COST/MARGIN = 140.005/84.003/56.002, EUR = 200.125/120.075/80.050. Chỉ chấp nhận phần hợp đồng đã có bằng chứng; runtime/quyền/consumer vẫn cần cửa riêng |
| S1, U_A, NET bị làm tròn từng dòng tới hai số lẻ theo quy tắc của fixture | So với DOC_VALUE_V1 ba số lẻ theo cùng khóa/currency | USD 140.020 lệch +0.015 so với 140.005: KHÔNG ĐẠT V1, không nới dung sai hoặc dùng số hiển thị thay giá trị nền |
| S1, U_A, riêng COST L02=NULL | Đếm amount thiếu trước tính margin; giữ NET và phần COST biết được riêng | Vẫn 6/5 và NET USD 140.005; một COST thiếu, known COST USD 54.006. Không phê duyệt margin đầy đủ, không bù 0 |
| Mapping và oracle đúng nhưng consumer Unauthorized, identity/checkpoint chưa xác minh | Kiểm độ phủ bằng chứng và phương án trở lại cho nguồn, định nghĩa, dữ liệu, quyền, consumer | Ghi CHƯA XÁC MINH vận hành; chuyển chủ có quyền xác nhận. Chưa thực hiện khôi phục, chưa nghiệm thu production và không mở rộng quyền để ép PASS |

## 10. Ma trận nghiệm thu cho từng ca độc lập

| Mã | Ca dựng sẵn | Bằng chứng bắt buộc và quyết định |
|---|---|---|
| SC-01 | S1 không đổi | U_A 6/5; U_AB 10/9; giá trị từng khóa và bảng tiền chuẩn |
| SC-02 | Thêm CHANNEL nullable | Output V1 giữ cột cho phép, không thêm filter; không nhận chiều CHANNEL mới khi chưa có hợp đồng |
| SC-03 | Rename chưa mapping | Không có NET theo contract; không dùng SUM bỏ NULL để nhận tổng |
| SC-04 | Rename mapping đã chứng thực | Tập khóa, attributes, NET/COST giữ nguyên; metadata/runtime còn cửa riêng |
| SC-05 | Round2 từng dòng | U_A USD 140.020 khác 140.005; từ chối giữ V1 |
| SC-06 | Tăng precision 15→17 giữ scale 3 | Kiểm miền và toàn đường; mẫu vừa chưa thay xác minh consumer |
| SC-07 | Tăng scale 3→5 giữ p=15 | Giá trị biên 12 chữ số phần nguyên không vừa; không coi là chỉ mở rộng |
| SC-08 | COST L02 NULL | NET khớp, COST phần biết 54.006 USD; margin đầy đủ chưa xác định |
| SC-09 | CUSTOMER 0010→10 | Money có thể khớp nhưng thuộc tính định danh sai; không đạt |
| SC-10 | Khóa bỏ COMPANY | L01/L07 va chạm; dừng so delta theo cặp |
| SC-11 | Mất L04 bằng 0 | U_A còn 5 dòng/4 chứng từ; tổng tiền không đủ bằng chứng |
| SC-12 | NET L01+0.010, L03−0.010 USD | Signed delta 0 nhưng abs delta 0.020 USD; không đạt từng dòng |
| SC-13 | −1 USD / +1 EUR | Hai nhóm delta riêng; cấm bù chéo currency |
| SC-14 | Thêm lại L01 | Khóa lặp; không tự lấy DISTINCT hoặc sum trước để tiếp tục |
| SC-15 | Thêm L11/C300 | Sai scope; không lọc observed về expected để che dòng thừa |
| SC-16 | Bỏ CURRENCY | Không đủ hợp đồng tiền; không gán USD mặc định |
| SC-17 | S2 hợp lệ | Giữ 6/5 và 10/9 nhưng USD mới 160/96 và 460/276; so cùng checkpoint |
| SC-18 | Chỉ có ảnh tổng/identity thiếu | Chưa đủ bằng chứng; không đánh dấu runtime PASS |

Đầu ra thực tế cần đối chiếu thêm kiểu metadata, status và manifest. Một ca đạt tính toán không làm các ca còn lại tự đạt. Không ghép SC-05 với SC-08 thành một biến thể rồi dùng số kỳ vọng của một ca đơn.

## 11. Điều kiện dừng và phương án trở lại trạng thái được chấp nhận

### 11.1. Dừng ở đúng cửa, không “sửa số để chạy tiếp”

Dừng nhận gói nếu không xác nhận được schema/mốc nguồn, thiếu owner của cột đổi nghĩa, có duplicate/NULL khóa, mất currency, khác scope, thiếu amount bắt buộc hoặc consumer bị ảnh hưởng chưa được rà. Với dữ liệu thật, nếu xuất hiện dòng ngoài phạm vi, ngừng đọc thêm, giữ bằng chứng tối thiểu và chuyển đầu mối bảo mật/chủ dữ liệu. Không mở quyền hoặc lấy thêm raw data để tự hoàn tất điều tra.

Từ chối gói không có nghĩa phải xóa mọi thứ hoặc quay toàn bộ tenant về trước. Nó nghĩa là chưa cho phép dùng kết quả mới cho hợp đồng đang xét; hành động tiếp theo cần được chủ thay đổi xác nhận ở đúng thành phần có vấn đề.

### 11.2. Rollback phải nói rõ sẽ khôi phục cái gì

[Reviewing and Restoring Object Versions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reviewing-and-restoring-object-versions-4f717cc.md) có bảng hỗ trợ theo loại object: không được giả định remote table hoặc replication flow có cùng khả năng restore như graphical/SQL view. Khôi phục định nghĩa cũng không tự khôi phục dữ liệu nguồn, replica, checkpoint, danh tính hoặc bản xuất đã lưu. Kế hoạch cần đọc đúng loại và giới hạn trước khi được phê duyệt.

Trong case, kế hoạch trên giấy gồm:

| Thành phần | Cần có trước thay đổi | Kiểm sau phương án khôi phục được duyệt |
|---|---|---|
| Nguồn | Chủ nguồn xác nhận schema và khả năng tiếp tục đọc V1 hoặc giao diện kế nhiệm | Không trỏ định nghĩa V1 vào nguồn chỉ còn V2 không tương thích |
| Mapping/view/AM | Version đã chấp nhận và dependency liên quan | Validate, output contract và cùng ngữ cảnh chạy |
| Replica/bản lưu nếu có | Checkpoint, quyền giữ/nạp lại và cửa dữ liệu | Không đánh nhãn số cũ là mới; kiểm khóa/update/delete và tuổi nguồn |
| Quyền | Policy/version và người xác nhận | Cùng persona cho đúng output; không mở rộng để làm tiền khớp |
| Consumer | Owner, version, cache/bản xuất nằm trong phạm vi | Đúng output và trạng thái còn cũ/chưa xác minh được giữ rõ |

Không có bước nào trong bảng đã được chạy trên SAP. Nếu nguồn không còn cung cấp dữ liệu đủ ba chữ số hoặc đã mất mã gốc, khôi phục một view không tái tạo được thông tin đã mất. Cần bản nguồn được giữ hợp lệ hoặc thay đổi hợp đồng có phê duyệt, không suy ngược từ tổng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao không đủ hoặc làm sai | Cách xử lý theo case |
|---|---|---|
| Validate xanh rồi kết luận báo cáo đúng | Chỉ mới có một phần kiểm cấu trúc, chưa so dữ liệu/ngữ nghĩa | Chạy các cửa contract, identity và consumer riêng |
| Cột thêm mới nên tự cho xuất | Thay đổi schema bản giao và có thể thay audience dữ liệu | Giữ allowlist output; duyệt cột mới riêng |
| Rename bằng thay chữ trên mọi object | Không biết tên mới có cùng nghĩa, bỏ sót mapping/consumer | Map tường minh tại ranh giới, giữ contract và test |
| Tăng scale nên chắc chắn rộng hơn | `p-s` có thể giảm; fixture nhỏ không chạm biên | Thử miền 12 chữ số và review type toàn đường |
| Giảm scale nhưng tăng dung sai cho vừa | Đổi contract sau quan sát, che mất số lẻ | Giữ V1 hoặc lập V2 có chính sách và hiệu lực mới |
| Chuyển mã thành số rồi format lại | 0010 và 10 bị mất phân biệt, không thể khôi phục chắc chắn | Giữ chuỗi và kiểm từng thuộc tính/khóa |
| Bỏ COMPANY khỏi key cho ngắn | Hai công ty dùng cùng DOC/ITEM bị va chạm | Giữ đủ phạm vi hoặc chứng minh khóa nguồn khác |
| Bù COST NULL thành 0 | Một phần chưa biết thành khoản chi phí biết bằng 0 | Giữ missing count, chặn margin đầy đủ |
| So chỉ tổng net | L04 mất hoặc hai delta bù nhau vẫn lọt | So missing/extra/duplicate, từng giá trị và abs delta |
| Gộp delta USD/EUR | Đơn vị khác nhau bị triệt tiêu giả | Tách deltaByCurrency, không trừ khi currency khác |
| Bỏ dòng thừa khỏi observed trước compare | Chính vi phạm scope bị che | Giữ observed nguyên phạm vi ca được duyệt, báo unexpected |
| Rollback view là xong mọi lớp | Nguồn/copy/checkpoint/consumer có vòng đời khác | Kế hoạch từng thành phần và kiểm lại sau khôi phục |
| Coi Unauthorized là không có consumer | Giới hạn quyền thành kết luận thiếu căn cứ | Ghi UNKNOWN, chuyển chủ có quyền xác nhận |
| Đổi snapshot rồi quy mọi lệch cho schema | Hai tập nghiệp vụ khác mốc nên không phải cùng phép so | Chốt S1 hoặc tính lại oracle S2 rồi so cùng mốc |

## Bài thực hành

Các đề độc lập, chỉ dùng fixture và thông tin trong bài. Không cần tài khoản SAP thật.

### Bài 1. Phân loại bốn yêu cầu thay đổi

Nguồn đưa bốn yêu cầu: thêm CHANNEL nullable không khóa; rename NET_AMT thành NET_VALUE; đổi Decimal(15,3) thành (15,5); bỏ CURRENCY vì “báo cáo chủ yếu USD”. Với từng yêu cầu, nêu một rủi ro không thể loại trừ chỉ bằng trạng thái Deploy và bằng chứng cần có trước quyết định. Không coi bốn yêu cầu đã được phê duyệt cùng một gói.

### Bài 2. Chứng minh mẫu nhỏ chưa bao phủ miền kiểu

Tính số chữ số phần nguyên của (15,3), (17,3), (15,5). Kiểm `999999999999.999`. Nếu toàn bộ S1 đều vừa (15,5), có được kết luận đây là thay đổi tương thích không? Nêu thêm một kiểm consumer ngoài fixture.

### Bài 3. Giảm scale và khác cấp làm tròn

Tính NET U_A/USD nếu làm tròn từng dòng thành hai chữ số theo half-away-from-zero. So với làm tròn tổng `140.005` tới hai chữ số. Viết quyết định cho contract V1 ba chữ số, không tự chọn dung sai. Giải thích vì sao ví dụ này không xác nhận hành vi CAST của connection thật.

### Bài 4. NET khớp nhưng COST chưa đủ

Đặt riêng COST L02=NULL. Ghi số dòng/chứng từ U_A, NET USD, số COST thiếu, COST phần đã biết và trạng thái margin. Có thể điền 0 vào COST rồi nhận báo cáo không? Nếu ngoài đời thiếu do mapping rename, bằng chứng nào phân biệt được với nguồn thực sự thiếu?

### Bài 5. Tìm lỗi bị net che

Ca A bỏ L04. Ca B tăng L01 thêm 0.010 và giảm L03 0.010 USD. Ca C đổi CUSTOMER L01 từ 0010 thành 10. Với mỗi ca, cho biết phép kiểm nào thất bại dù net có thể khớp. Với ca B, tính signed và abs delta USD; không cộng dồn ba ca.

### Bài 6. Hai snapshot không cùng phép thử

S2 có ba thay đổi ở mục 6.7. Tính USD NET/COST của U_A và U_AB, số dòng/chứng từ tương ứng. Nếu báo cáo S2 và audit S1 khác nhau, đề nghị hai cách tổ chức lại phép so hợp lệ; không dùng append S1+S2 hoặc nới dung sai.

### Bài 7. Viết go/no-go và kế hoạch khôi phục

Hướng rename đã có mapping đúng và oracle khớp, nhưng chưa có identity runtime, chưa rõ replica đang dùng checkpoint nào và một consumer bị Unauthorized trên graph. Viết kết luận ngắn phân biệt phần đạt với phần chưa xác minh. Nêu ba điều phải chốt trước khôi phục, không đề nghị xóa replica hay mở rộng quyền để thử cho nhanh.

### Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1.** CHANNEL có thể chưa đi vào consumer, hoặc đi vào bản xuất ngoài ý định; cần kiểm schema output, ý nghĩa và audience. Rename cần xác nhận nghĩa, mapping, output và runtime; tên tương tự không đủ. Tăng scale giữ p giảm miền phần nguyên, cần kiểm biên/cận nghiệp vụ và downstream. Bỏ currency làm mất đơn vị của L05/L09 EUR dù USD chiếm nhiều dòng; dưới V1 là không đạt. Deploy chỉ nói một phần trạng thái kỹ thuật, không chứng minh mọi cửa.

**Bài 2.** Phần nguyên lần lượt là 12, 14 và 10 chữ số. Số đã cho vừa (15,3) và (17,3), không vừa (15,5). S1 nhỏ không chứng minh toàn miền. Cần kiểm metadata output và giá trị biên hợp lệ tại consumer/định dạng hoặc bản xuất, theo phiên bản/connector. Giới hạn chưa xác minh phải được giữ mở, không được đổi thành kết luận tương thích.

**Bài 3.** Các NET USD sau làm tròn là 100.01, 50.00, −20.00, 0.00 và 10.01; cộng thành 140.02. Làm tròn tổng 140.005 được 140.01. Giá trị nền của contract V1 là 140.005; sửa từng dòng đã làm tăng 0.015 USD nên không đạt V1. Quy tắc half-away của minh họa được lập trình rõ; adapter có thể có hành vi chuyển đổi khác và chưa được thử.

**Bài 4.** U_A vẫn có 6 dòng/5 chứng từ. NET USD là 140.005; một COST thiếu; phần COST đã biết là 54.006 USD. Margin đầy đủ chưa xác định. Không bù 0. Cần metadata/mapping được duyệt, expected/observed cùng khóa/S1 và bằng chứng nguồn được phép: thiếu ở nguồn hay xuất hiện NULL sau một mapping là hai nguyên nhân khác nhau, không suy từ SUM.

**Bài 5.** A thất bại độ phủ, còn 5 dòng/4 chứng từ; net khớp không cứu L04. B thất bại giá trị hai khóa, signed delta USD là 0.000 và abs delta USD là 0.020. C thất bại thuộc tính CUSTOMER dù khóa chứng từ và money còn nguyên; association với master data có thể sai. Cần kiểm thuộc tính, không chỉ money/khóa.

**Bài 6.** U_A/S2 có USD 160.000/96.000; U_AB/S2 có USD 460.000/276.000; số dòng/chứng từ vẫn là 6/5 và 10/9. L06 bị xóa, L15 được thêm và L02 đổi giá trị. Có thể so cả hai phía trên S1 nếu bản S1 được giữ hợp lệ và được phép; hoặc tính oracle S2 rồi cho cả hai phía đọc S2. Không giả định row count giống nghĩa là dữ liệu không đổi.

**Bài 7.** “Mapping rename và phép tính fixture phù hợp DOC_VALUE_V1; chưa xác minh identity, runtime, checkpoint replica và consumer bị giới hạn quan sát, nên chưa nghiệm thu đường vận hành hoặc production.” Trước phương án trở lại, chốt nguồn còn đọc được schema/contract nào; định nghĩa và dependency được hỗ trợ khôi phục thế nào; dữ liệu/checkpoint/quyền/consumer sẽ được đối chiếu lại ra sao. Chủ có thẩm quyền cung cấp bằng chứng thiếu; không mở quyền tùy tiện hoặc xóa dữ liệu để né vấn đề.

</details>

## Câu hỏi tự kiểm tra

1. Một cột không còn hiển thị trên report có thể vẫn gây tác động ở những đâu?
2. Validate, Refresh cấu trúc, Save, Deploy và refresh dữ liệu khác nhau thế nào trong hồ sơ?
3. Vì sao cột thêm nullable có thể phù hợp output V1 nhưng chưa đáp ứng yêu cầu phân tích mới?
4. Vì sao phải kiểm khóa trùng/NULL trước khi dùng join so chênh lệch tiền theo khóa?
5. Nếu delta −1 USD và +1 EUR, vì sao không được nói tổng delta bằng 0?
6. Vì sao khôi phục một view không chứng minh replica và workbook đã trở lại trạng thái được chấp nhận?
7. Oracle PASS cần thêm những cửa bằng chứng nào trước khi kết luận đường SAP thật đạt?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Join, filter, calculated column, khóa/merge, association, hierarchy, policy và consumer/bản xuất khác. Rà cấp cột lẫn sổ sản phẩm được phép, không chỉ chart.
2. Chúng thuộc các bước/đối tượng bằng chứng khác nhau: phát hiện metadata, nhập cập nhật cấu trúc, lưu định nghĩa, đưa bản định nghĩa sang runtime và đọc lại dữ liệu. Ghi trạng thái/thời điểm/version thay vì một nhãn “mới nhất”.
3. Output cũ có thể giữ projection tường minh và không dùng cột mới. Yêu cầu mới cần tên, nghĩa, độ phủ, quyền và kiểm thử riêng; nullable không tự đáp ứng tính đầy đủ dữ liệu.
4. Khóa trùng có thể tạo join nhiều-nhiều và delta không còn là một cặp; NULL key không có định danh chắc chắn. Dừng ở cổng đó tốt hơn sum/gộp để che vấn đề.
5. Hai đơn vị khác nhau; không có quy đổi được duyệt. Giữ deltaByCurrency và không trừ khi currency khác ngay trên từng khóa.
6. Bản định nghĩa, nguồn, dữ liệu lưu, checkpoint, identity và consumer có vòng đời/khả năng restore khác nhau. Cần kế hoạch từng thành phần và phép kiểm sau khôi phục.
7. Object/source/version/feature, metadata hiệu lực, identity/phạm vi quyền, snapshot/runtime, consumer/replica/flow và kết quả thực trên sandbox được phép. Chưa chạy thì không ghi SAP runtime PASS.

</details>

## Checklist nghiệm thu hồ sơ tác động

- [ ] Có phiếu thay đổi nêu trường, kiểu, nghĩa cũ/mới và chủ xác nhận.
- [ ] Source schema, định nghĩa lưu, runtime và checkpoint dữ liệu được ghi riêng.
- [ ] Đường connection/adapter/feature và cơ chế xử lý thay đổi được tra đúng tài liệu.
- [ ] Rà mapping/projection, filter/join, khóa, measure, association và policy, không chỉ output.
- [ ] Phần Unauthorized hoặc giới hạn lineage giữ UNKNOWN và đầu mối xác nhận.
- [ ] DOC_VALUE_V1 giữ bảy thành phần khóa, ba số lẻ, currency và quy tắc NULL.
- [ ] U_A 6/5 và U_AB 10/9 được tính trước mọi observed, không lọc observed để che thừa phạm vi.
- [ ] Dòng 0 L04, mã 0010/10, scope C300 và ca biên kiểu được kiểm riêng.
- [ ] Delta tiền chỉ tính trên cặp khóa hợp lệ, cùng currency và đủ amount; có abs delta.
- [ ] Gói làm tròn/đổi scale phân biệt giá trị nền với hiển thị, không nới dung sai vì thấy lệch.
- [ ] Kế hoạch trở lại tách nguồn, định nghĩa, dữ liệu/quyền và consumer; không coi Restore view là Restore mọi thứ.
- [ ] Có kết luận ĐẠT/KHÔNG ĐẠT/CHƯA XÁC MINH đúng cửa; chưa runtime thì không ghi đạt production.

## Tổng kết

Đánh giá schema drift tốt kết nối được một thay đổi cột với khóa chứng từ, phép tính, quyền và người dùng bị tác động. Trong DRIFT-08, một dòng 0 bị mất, hai mã bị gộp hoặc hai delta bù nhau đều có thể qua được phép nhìn tổng. Người học cần giữ hợp đồng rõ, chốt snapshot, so đúng cấp và chỉ ra phần chưa có bằng chứng trước khi đề nghị tiếp tục hoặc trở lại phương án cũ.

## Tài liệu tham khảo

Nguồn dưới đây là tài liệu SAP chính thức. Fixture, alias, DOC_VALUE_V1, các mã SC, oracle, dung sai và quy trình quyết định trong bài là thiết kế học tập, không phải chứng nhận SAP đã chạy. SAP Learning/SAP-docs được đọc trực tiếp; một số trang Help chỉ hiện nội dung qua lập chỉ mục chính thức. Luôn chọn đúng loại đối tượng, connector và phiên bản triển khai.

1. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): federation/replication và validation remote table.
2. [SAP-docs — Process Source Changes in the Table Editor](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/process-source-changes-in-the-table-editor-622328b.md): nhận và xử lý thay đổi cấu trúc nguồn theo trường hợp.
3. [SAP-docs — Modifying Objects That Have Dependent Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/modifying-objects-that-have-dependent-objects-f315863.md): thông điệp và giới hạn thay đổi với dependent objects.
4. [SAP-docs — Process Source Changes in a Graphical View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/process-source-changes-in-a-graphical-view-702350c.md): projection cột mới và tác động trong node/output.
5. [SAP-docs — Process Source Changes in an SQL View](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/process-source-changes-in-an-sql-view-f7e43ce.md): quy trình riêng cho SQL view.
6. [SAP Help — Modify Replication Flow Object Schemas and Settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a24c71f3ba7548909534d4cb52cefbfc.html): schema change detection và điều kiện nguồn/đích, không áp cho mọi connection.
7. [SAP Help — Processing Changes to Sources and Target Tables](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/705292c01e5b41468d8d73b473599beb.html?locale=en-US&state=PRODUCTION&version=cloud): xử lý thay đổi nguồn/đích transformation flow.
8. [SAP-docs — Column Data Types](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/column-data-types-7b1dc6e.md): precision, scale, miền kiểu và điều kiện chuyển đổi.
9. [SAP-docs — Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md): data/dependency/column analysis và giới hạn quyền.
10. [SAP-docs — Reviewing and Restoring Object Versions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reviewing-and-restoring-object-versions-4f717cc.md): khả năng version/restore theo loại object và giới hạn áp dụng.
