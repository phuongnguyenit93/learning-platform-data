# Giữ khóa nguồn và dấu vết lượt nạp trong kết quả biến đổi

> **Trọng tâm bài học:** Truy vết kết quả biến đổi cần giữ được danh tính nguồn, ảnh dữ liệu và quy tắc đã tạo nên từng dòng hoặc nhóm; thêm một mã run không khôi phục được khóa đã mất. **Nguyên tắc cốt lõi:** Chứng nhận riêng tính đúng của dữ liệu và metadata tại cùng cut, tách batch khỏi attempt, và chỉ cho drill-back qua quan hệ đóng góp đúng grain.

## Mục tiêu học tập

- Thiết kế khóa nguồn đầy đủ và khóa đầu ra phù hợp với phép biến đổi một-một hoặc tổng hợp.
- Phân biệt source revision, snapshot, batch logic, attempt và publication bằng bằng chứng cụ thể.
- Tính và đối chiếu số quan sát, bản ghi lịch sử, khóa current và tổng theo từng currency.
- Kiểm chứng mapping khóa/audit, tính đầy đủ của bridge và đường drill-back không nhân số đo.
- Phát hiện mất dòng 0, sai chiều, sai cut và xung đột cùng batch dù một số tổng vẫn khớp.
- Viết biên bản có cổng HOLD và giới hạn rõ với dữ liệu đến sai thứ tự, quyền và runtime chưa kiểm.

Một dòng tổng doanh thu có thể đúng tiền nhưng không còn trả lời được câu hỏi: số này đến từ chứng từ nào, phiên bản nào và lần xử lý nào? Ngược lại, thêm một cột `RUN_ID` vào mọi dòng chưa tạo ra khả năng truy vết nếu khóa nguồn đã bị cắt, một lượt chạy lại bị tính thành giao dịch mới hoặc bản tổng hợp chỉ giữ một chứng từ đại diện.

Bài này thuộc chương **Biến đổi Datasphere** của module **SAP_DATA_ANALYTICS**. Mục đích là đi từ chứng từ SAP đến kết quả biến đổi có thể kiểm chứng, giữ đủ danh tính nguồn, ngữ nghĩa phiên bản và bằng chứng của lượt xử lý. Đây là một phần của việc xây dựng báo cáo, kế hoạch và sản phẩm dữ liệu trên SAP Datasphere, BW/4HANA, SAP Business Data Cloud và SAP Analytics Cloud; không phải bài hướng dẫn triển khai một kho kiểm toán chung cho mọi hệ thống.

**Ranh giới thực hành:** Mọi object, chứng từ, lần nạp và mốc thời gian dưới đây đều là tổng hợp. JavaScript chỉ làm việc với mảng và Map trong bộ nhớ. SQL là bản thiết kế phép đọc trên các bảng giả định, chưa chạy trên SAP. Không kết nối tenant, không chạy flow, không xóa bảng, không thay watermark, không thu log thật, không dùng mật khẩu hoặc dữ liệu cá nhân.

## 1. Tách ba câu hỏi thường bị trộn lẫn

### 1.1 Dòng nào trong nghiệp vụ?

Khóa nguồn trả lời **đây là đối tượng nghiệp vụ nào**, không phải nó đến máy đích lúc nào. Với journal item, số chứng từ và số dòng thường chưa đủ khi dữ liệu đến từ nhiều hệ thống, client, company, ledger hoặc năm tài chính. Bài dùng một hợp đồng khóa tổng hợp, không khẳng định đây là khóa chuẩn của mọi CDS.

Một khóa bị thu gọn có thể làm hai dòng hợp lệ ghi đè nhau. Nếu sau đó chỉ thêm mã lượt nạp, ta có hai phiên bản của một danh tính sai chứ chưa khôi phục được hai chứng từ bị nhập làm một.

### 1.2 Ảnh dữ liệu nào?

Cùng một khóa có thể có amount hoặc chiều phân tích khác nhau ở hai mốc. Cần phân biệt:

- **Danh tính:** khóa nguồn đầy đủ, ổn định theo hợp đồng.
- **Phiên bản nguồn:** revision hoặc mốc thay đổi có ý nghĩa do nguồn cung cấp và đã xác minh.
- **Snapshot/cut:** phạm vi ảnh dữ liệu được dùng làm đầu vào đối chiếu.
- **Phiên bản quy tắc:** logic chuẩn hóa, bộ lọc và danh mục nào đã biến đổi ảnh nguồn đó.

Thời điểm cập nhật nguồn không mặc nhiên tạo thứ tự toàn phần giữa mọi hệ thống. Hai dòng có cùng timestamp vẫn có thể khác phiên bản; một nguồn không có revision cũng không được tự gán timestamp nhận làm revision có thẩm quyền.

### 1.3 Lần thực thi nào đã quan sát và công bố ảnh đó?

Một **batch logic** có thể được thử nhiều lần. Một **attempt** là một lần thực thi cụ thể. Một **bản công bố** là tập kết quả đã vượt qua cổng kiểm soát để consumer được phép đọc. Ba thứ này có thể khác nhau:

| Khái niệm trong bài | Ví dụ | Ý nghĩa | Không được suy ra |
|---|---|---|---|
| Batch logic | B0 hoặc B1 | Cùng phạm vi nguồn/cut và hợp đồng xử lý | Mỗi batch chỉ có một lần thực thi |
| Attempt | A10, A11, A20, A21 | Một lần quan sát/xử lý được nhận diện riêng | Một attempt hoàn tất đồng nghĩa dữ liệu đúng |
| Snapshot chi tiết đã chứng nhận | D0, D1 | Kết quả đủ khóa/payload tại cut đã kiểm | Một bộ dữ liệu cũ vẫn đủ mới cho mọi báo cáo |
| Publication | PUB_D1 | Bản được phép dùng sau các cổng quy định | Tên publication là một native SAP run ID |

B0/B1 và A10–A21 là nhãn học tập. Không có biến hệ thống SAP giả định nào tự động cấp các nhãn này vào từng dòng.

## 2. Đặt mô hình truy vết đúng với grain đầu ra

### 2.1 Bảo toàn chi tiết một-một

Giả sử phép biến đổi chỉ chuẩn hóa tên cột và gắn chiều mà vẫn giữ một dòng đầu ra cho mỗi dòng nguồn. Khóa đầu ra có thể giữ nguyên khóa nguồn nếu hợp đồng thực sự bảo toàn grain đó. Cần kiểm tra cả trước lẫn sau join, vì một danh mục trùng khóa có thể biến một-một thành một-nhiều.

Hợp đồng của bài gồm tám trường, đều giữ dạng chuỗi:

```text
source_system + source_object + client + ledger + company
+ fiscal_year + document + item
```

`document="0000000100"` không được biến thành số 100. `client="100"` và `client="200"` không được gộp. `source_system` là định danh logic được quản lý trong hợp đồng, không phải địa chỉ máy hoặc chuỗi kết nối bí mật. `source_object="SYN_JI"` là object tổng hợp, không phải tên một bảng chuẩn SAP.

Không ghép chuỗi bằng một dấu phân cách mà không có quy tắc escape. Hai bộ giá trị có thể tạo cùng chuỗi nếu dữ liệu chứa dấu đó. Trong oracle, khóa là JSON của mảng giá trị theo thứ tự cố định; trong thiết kế bảng thật, ưu tiên các cột khóa riêng và ràng buộc thích hợp. Một hash có thể giúp tra cứu nhưng không thay việc giữ các thành phần khóa, xử lý va chạm và kiểm tra dữ liệu đầu vào.

### 2.2 Một-nhiều, union và kết quả tổng hợp

| Kiểu biến đổi | Grain đầu ra cần công bố | Bằng chứng nguồn cần giữ |
|---|---|---|
| Chuẩn hóa một-một | Một dòng/một khóa chứng từ nguồn | Đủ tám trường khóa và quy tắc biến đổi |
| Ghép danh mục duy nhất | Một dòng/một khóa nguồn | Khóa nguồn, phiên bản danh mục và trạng thái không ghép được |
| Phân bổ một dòng cho nhiều cost center | Một dòng/khóa nguồn/đích phân bổ | Khóa nguồn, allocation rule, trọng số, phần dư và chính sách làm tròn |
| Union nhiều nguồn | Một dòng/khóa thống nhất có namespace | Nguồn/object và toàn bộ khóa của từng nhánh |
| Tổng theo company/currency/center | Một dòng/nhóm tại snapshot và rule version | Bảng chi tiết hoặc bridge đóng góp riêng; không chọn một document đại diện |

Khi tổng hợp, thêm `document` vào `GROUP BY` để “giữ lineage” sẽ đổi grain của báo cáo. Ngược lại, dùng `MIN(document)` để biểu diễn một nhóm làm người đọc tưởng một chứng từ đã tạo toàn bộ số tiền. Cách phù hợp trong tình huống này là giữ kết quả tổng hợp đúng grain và một bảng đóng góp có thể nối lại với snapshot chi tiết đã chứng nhận.

### 2.3 Ba lớp bằng chứng bổ trợ nhau

SAP cung cấp **Impact and Lineage Analysis** để xem quan hệ object/cột và các đối tượng chịu ảnh hưởng khi mô hình đổi. Sơ đồ hữu ích để tìm đường mô hình hóa, nhưng việc nhìn thấy một cạnh nối không tự chứng minh phiên bản chứng từ nào đã xuất hiện trong một lần đọc cụ thể. Đó là giới hạn suy luận từ metadata, không phải một cam kết rằng mọi loại object đều có cùng độ chi tiết lineage. [SAP: Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md)

Phân biệt rõ:

1. **Lineage thiết kế:** object/cột nào tạo nên object/cột nào, logic được duyệt là gì.
2. **Bằng chứng thực thi:** lần chạy nào, cấu hình có hiệu lực nào, thời gian và trạng thái nào đã được quan sát.
3. **Provenance dữ liệu:** dòng/nhóm đầu ra liên kết với khóa, ảnh nguồn và quy tắc nào, có đối chiếu được không.

Thiếu một lớp thì ghi phần chưa chứng minh. Không bù lỗ hổng lineage dòng bằng ảnh chụp sơ đồ object; không bù thiếu run evidence bằng một trường `loaded_at` tự điền.

### 2.4 Luồng kiểm chứng từ nguồn đến consumer

```mermaid
flowchart TD
    A["Chốt scope, cut và grain nguồn"] --> B["Giữ tám thành phần khóa cùng rule và mapping"]
    B --> C["Tách batch logic khỏi attempt quan sát"]
    C --> D{"Manifest và readback đủ, đúng cùng ảnh?"}
    D -- Chưa --> H["HOLD: giữ publication đã chứng nhận"]
    D -- Có --> E["Kiểm business payload và audit riêng"]
    E --> F{"Cả hai cổng đều đạt?"}
    F -- Không --> H
    F -- Có --> G["Lập snapshot chi tiết được chứng nhận"]
    G --> I["Tạo số đo đúng grain và bridge đóng góp"]
    I --> J{"Đủ khóa, số dòng và tổng từng nhóm?"}
    J -- Không --> H
    J -- Có --> K["Ghi PASS chỉ cho phạm vi fixture đã kiểm"]
    K --> L["Bàn giao giới hạn và bằng chứng runtime còn thiếu"]
    H --> M["Lưu attempt lỗi và điều kiện kiểm lại"]
```

Các nhánh mô tả cổng của thiết kế học tập, không phải engine giao dịch của SAP. Cổng publication thật còn phải xử lý thứ tự batch, tính nhất quán khi crash và quyền; sơ đồ không bổ sung các cơ chế mà oracle chưa chứng minh.

## 3. Hợp đồng dữ liệu và ma trận mapping

### 3.1 Các cột do bài thiết kế

Các tên dưới đây là **cột nghiệp vụ/quản trị do tình huống thiết kế**, không phải metadata tự động của SAP Datasphere.

| Nhóm | Cột minh họa | Quy tắc và mục đích |
|---|---|---|
| Khóa nguồn | Tám cột ở mục 2.1 | NOT NULL, giữ chuỗi và số 0 đầu; duy nhất trong một snapshot |
| Giá trị nguồn | `currency`, `signed_minor`, `center` | Currency riêng, tiền có dấu và số nguyên theo minor units; không lấy NULL làm 0 |
| Phiên bản nguồn | `source_revision`, `src_modified_at` | Do fixture cung cấp; timestamp có UTC rõ và không muộn hơn source cut |
| Ảnh nguồn | `source_batch_id`, `source_cut` | Liên kết manifest đúng phạm vi, không đổi chỉ vì retry |
| Quy tắc | `rule_version`, `mapping_version` | Trong bài là NORM_1 và MAP_7; phải xác định được nội dung quy tắc |
| Lần quan sát | `attempt_id`, `observed_at` | Chỉ thuộc bằng chứng thực thi; không đưa vào khóa nghiệp vụ |
| Công bố | `publication_id`, `certified_at` | Chỉ có khi đủ bằng chứng; không dùng ngày công bố làm ngày thay đổi nguồn |

`src_modified_at` trong bài là trường nguồn tổng hợp thông thường, **không** phải cột Delta Capture `Change Date` đổi tên. Không dựng trường này từ object nội bộ hoặc bằng cách sao chép cột hệ thống trái giới hạn mapping.

### 3.2 Một manifest không được tự chứng nhận chính nó

Một manifest B1 của tình huống cần có:

- Tập nguồn và phạm vi company/client/ledger/năm được xác định.
- Kiểu tập: `FULL_CURRENT_SNAPSHOT`, không phải một gói delta rời rạc.
- Source cut B1: `2026-11-15T02:10:00Z` theo quy ước fixture.
- Phiên bản quy tắc NORM_1, mapping MAP_7 và schema LAB_V1.
- Count dự kiến, tập khóa chuẩn và payload chuẩn lấy từ đầu vào độc lập.
- Tổng kiểm soát theo currency và số dòng bằng 0.
- Trạng thái completeness do người/hệ thống có thẩm quyền xác nhận.
- Các attempt tham gia, kết luận cuối và vị trí bằng chứng được phép chia sẻ.

Manifest là nơi liên kết bằng chứng, không phải phép thuật làm dữ liệu đáng tin. Nếu cùng tiến trình tạo dữ liệu sai rồi tự tính count/tổng từ dữ liệu đó để điền expected, hai bảng khớp nhau nhưng chưa có chuẩn độc lập.

Với nhiều hệ thống nguồn thật, một cut duy nhất không tự tạo snapshot giao dịch xuyên hệ thống. Cần hợp đồng mốc và độ nhất quán riêng theo nguồn, cùng quy tắc ghép được chủ dữ liệu xác nhận. Bài dùng một ảnh tổng hợp thống nhất để có thể tính tay, không mặc định SAP bảo đảm cut toàn cục đó.

### 3.3 Thiết kế mapping trong transformation flow

Trong SAP, transformation flow dùng view transform rồi ghi vào local target; các điều kiện nguồn, load type và quyền phải được kiểm đúng loại space và phiên bản. Bài chỉ thiết kế với **standard space/HANA** và nguồn local được phép, không suy sang file/Spark hoặc mọi remote table. Không truy cập các SQL object nội bộ của flow để lấy thêm metadata. [SAP: Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md)

Lập bảng review mapping trước khi coi preview là đúng:

| Đầu vào của lab | Đầu ra chi tiết | Kiểm tra bắt buộc |
|---|---|---|
| `source_system`, `source_object` | Cùng tên, không suy từ tên target | Namespace được manifest chấp nhận |
| `client`, `ledger`, `company`, `fiscal_year` | Giữ nguyên kiểu chuỗi và phạm vi | Không bỏ trường “có vẻ hằng” nếu sau này có nhiều nguồn |
| `document`, `item` | Chuỗi đủ độ dài | `0000000100`, `001` đọc lại nguyên vẹn |
| `currency`, `signed_minor` | Cùng đơn vị, dấu và độ chính xác | VND và USD kiểm riêng; không nhân dấu lần hai |
| `source_revision`, `src_modified_at` | Cột nguồn tùy chỉnh cùng nghĩa | Không thay bằng giờ chạy hoặc giờ preview |
| Manifest đã duyệt | Batch/cut/rule/mapping liên kết | Không phát minh mã run từ timestamp hiện tại |
| Metadata runtime được phép quan sát | Bảng evidence theo attempt | Chưa quan sát thì UNKNOWN, không sinh ID giống thật |

SAP có automapping dựa vào tên và kiểu tương thích; đó không phải kiểm tra ngữ nghĩa. Target có primary key ảnh hưởng đến hành vi cập nhật khi không xóa trước khi nạp. Vì thế phải review key, mapping và chế độ nạp cùng nhau, không chỉ đánh dấu “mọi cột đã nối”. [SAP: Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md)

Trong thiết kế thực tế, nếu muốn truyền mã batch do bên điều phối quản lý, trước hết xác nhận cơ chế input parameter/mapping được hỗ trợ trên phiên bản và nguồn cụ thể. Không giả định tồn tại một hàm `CURRENT_RUN_ID()` dùng được ở mọi SQL view. Trong bài, batch và attempt là đối số tường minh của oracle; việc đó không chứng nhận một cơ chế bind parameter trên SAP.

## 4. Fixture: hai snapshot và bốn lần thử

### 4.1 Khóa đầy đủ và tám dòng ban đầu

Mọi dòng có `source_object=SYN_JI`, `ledger=0L`, `fiscal_year=2026`; không được bỏ các cột đó khỏi hợp đồng khóa chỉ vì bảng nhỏ đang có cùng giá trị. `signed_minor` là số nguyên theo **minor units của từng currency**, không cộng VND với USD. `center` là mã chiều phân tích A hoặc B của lab.

| Nhãn | System | Client | Company | Document | Item | Currency | Signed minor B0 | Center B0 |
|---|---|---|---|---|---|---|---:|---|
| R1 | S4A | 100 | 1000 | 0000000100 | 001 | VND | 1200000 | A |
| R2 | S4A | 100 | 1000 | 0000000100 | 002 | VND | -200000 | B |
| R3 | S4A | 100 | 1000 | 0000000101 | 001 | USD | 12345 | A |
| R4 | S4A | 100 | 1000 | 0000000102 | 001 | USD | -345 | B |
| R5 | S4A | 100 | 1000 | 0000000103 | 001 | VND | 0 | A |
| R6 | S4A | 100 | 2000 | 0000000100 | 001 | VND | 300000 | A |
| R7 | S4B | 100 | 1000 | 0000000100 | 001 | VND | 500000 | A |
| R8 | S4A | 200 | 1000 | 0000000100 | 001 | USD | 1000 | A |

B0 có cut `2026-11-15T02:05:00Z`. Tất cả dòng B0 có `source_revision=r1` và `src_modified_at=2026-11-15T02:00:00Z`. Đây là quy ước bộ dữ liệu nhỏ, không phải quy tắc rằng mọi dòng nguồn luôn cùng giờ thay đổi.

Các cặp cần nhìn rõ:

- R1/R6 khác company, R1/R7 khác system, R1/R8 khác client. Chúng là các dòng hợp lệ riêng, không phải gửi lại.
- R1/R2 cùng chứng từ nhưng khác item. Gộp theo document làm mất grain dòng chứng từ.
- R5 là dòng 0. Không đóng góp tổng tiền nhưng phải có mặt trong tập khóa và provenance.
- R4 âm 345 minor USD. Khi nó vắng ở B1, tổng USD tăng 345 nếu các yếu tố khác giữ nguyên.

### 4.2 Snapshot B1 độc lập

B1 cùng scope và schema với B0, là ảnh current đầy đủ ở cut `2026-11-15T02:10:00Z`. Tám dòng được mong đợi:

| Nhãn | Khác biệt so với B0 | Signed minor B1 | Center B1 | Revision | Source modified at |
|---|---|---:|---|---|---|
| R1 | Điều chỉnh giá trị | 1250000 VND | A | r2 | 2026-11-15T02:07:00Z |
| R2 | Chỉ đổi chiều, tiền không đổi | -200000 VND | A | r2 | 2026-11-15T02:08:00Z |
| R3 | Không đổi | 12345 USD | A | r1 | 2026-11-15T02:00:00Z |
| R5 | Không đổi, vẫn là dòng 0 | 0 VND | A | r1 | 2026-11-15T02:00:00Z |
| R6 | Không đổi | 300000 VND | A | r1 | 2026-11-15T02:00:00Z |
| R7 | Không đổi | 500000 VND | A | r1 | 2026-11-15T02:00:00Z |
| R8 | Không đổi | 1000 USD | A | r1 | 2026-11-15T02:00:00Z |
| R9 | Dòng mới: S4A/100/1000/0000000104/001 | 500 USD | B | r1 | 2026-11-15T02:09:00Z |

R4 không có trong B1. Vì B1 được định nghĩa là **ảnh đầy đủ cùng phạm vi**, có thể nói R4 vắng trong ảnh current B1 và cần được phản ánh trong kết quả current. Chỉ từ đó chưa biết nguồn đã xóa vật lý, lưu trữ, đổi phạm vi hay do nghiệp vụ nào; không gắn nhãn “đã xóa kỹ thuật trên ERP” khi chưa có chứng cứ nguồn. Nếu B1 chỉ là delta package thì sự vắng mặt này hoàn toàn không đủ để loại R4.

### 4.3 Bốn attempt, không phải bốn nghiệp vụ mới

| Attempt | Batch logic | Mốc quan sát tổng hợp | Số dòng đã quan sát | Tình trạng | Được công bố? |
|---|---|---|---:|---|---|
| A10 | B0 | 02:06:00Z | 8 | Đủ B0, đối chiếu đạt | D0 được chấp nhận trong mô phỏng |
| A11 | B0 | 02:07:00Z | 8 | Gửi lại chính B0, cùng payload | Không tạo thêm 8 chứng từ |
| A20 | B1 | 02:11:00Z | 5 | Chỉ R1,R2,R3,R5,R6; lỗi trước khi đủ | HOLD, không nâng current |
| A21 | B1 | 02:12:00Z | 8 | Đủ B1, đối chiếu đạt | D1 được chấp nhận trong mô phỏng |

Tổng dòng quan sát qua bốn attempt là `8+8+5+8=29`. Không được gọi 29 là số journal item hiện hành. Lịch sử snapshot được chấp nhận có `8+8=16` bản ghi theo `(batch, khóa nguồn)`. Bản current cuối có 8 khóa. Ba con số đều có ý nghĩa nhưng đo ba tập khác nhau.

Lỗi A20 không chứng minh tenant thực có transaction rollback hay commit một phần theo cách nào. Bài chỉ mô hình hóa nguyên tắc công bố: **bằng chứng chưa đủ thì giữ bản đã chứng nhận trước đó**. Việc bảo đảm target và evidence nhất quán khi crash cần cơ chế runtime được xác nhận riêng.

## 5. Tự tính kiểm soát trước khi xem oracle

### 5.1 Count và tổng kiểm soát

| Chỉ tiêu | B0 | B1 |
|---|---:|---:|
| Số dòng current | 8 | 8 |
| Số khóa đầy đủ phân biệt | 8 | 8 |
| Số dòng bằng 0 | 1 | 1 |
| Tổng VND minor | 1800000 | 1850000 |
| Tổng USD minor | 13000 | 13845 |
| Khóa mới so với B0 | Không áp dụng | R9 |
| Khóa vắng so với B0 | Không áp dụng | R4 |
| Khóa giữ nguyên nhưng payload thay đổi | Không áp dụng | R1, R2 |

VND B0: `1200000-200000+0+300000+500000=1800000`.

VND B1: `1250000-200000+0+300000+500000=1850000`.

USD B0: `12345-345+1000=13000`.

USD B1: `12345+1000+500=13845`; bridge là `13000+345+500=13845`.

Count 8 ở cả hai mốc không phát hiện R4 bị thay bằng R9. Tổng VND không phát hiện R2 còn sai center B nếu người làm quên cập nhật chiều. Cần cả khóa, payload và nhóm chiều, không chỉ tổng toàn bộ.

### 5.2 Tổng hợp nhưng vẫn drill-back được

Đầu ra báo cáo của lab được nhóm theo `(company,currency,center)` trên từng snapshot. Trong phạm vi bài, client/system được gộp có chủ đích trong báo cáo, nhưng vẫn giữ ở bảng đóng góp; không được gộp như thế nếu hợp đồng sản phẩm yêu cầu phân tích riêng chúng.

| Snapshot | Company | Currency | Center | Số dòng đóng góp | Tổng minor | Nhãn đóng góp để tự kiểm |
|---|---|---|---|---:|---:|---|
| B0 | 1000 | VND | A | 3 | 1700000 | R1,R5,R7 |
| B0 | 1000 | VND | B | 1 | -200000 | R2 |
| B0 | 1000 | USD | A | 2 | 13345 | R3,R8 |
| B0 | 1000 | USD | B | 1 | -345 | R4 |
| B0 | 2000 | VND | A | 1 | 300000 | R6 |
| B1 | 1000 | VND | A | 4 | 1550000 | R1,R2,R5,R7 |
| B1 | 1000 | USD | A | 2 | 13345 | R3,R8 |
| B1 | 1000 | USD | B | 1 | 500 | R9 |
| B1 | 2000 | VND | A | 1 | 300000 | R6 |

Nhãn R1–R9 chỉ giúp học và kiểm tay, không phải khóa sản phẩm. Bridge thực tế của lab phải chứa các thành phần khóa đầy đủ hoặc một mã nội bộ có bảng ánh xạ lossless, cùng snapshot, group key và rule version. Mỗi dòng chi tiết trong phép tổng một-một này đóng góp đúng một nhóm. Tổng `contribution_minor` theo group phải bằng số đo nhóm; số dòng bridge phải bằng số dòng chi tiết, kể cả R5 đóng góp 0.

Nếu phân bổ nhiều-nhiều thì invariant “một dòng đúng một nhóm” không còn phù hợp. Phải đổi hợp đồng bridge theo allocation grain và kiểm tổng trọng số/phần dư; không áp nguyên quy tắc này cho mọi tổng hợp.

## 6. Oracle tự chứa trong bộ nhớ

### 6.1 Hợp đồng của mã

Mã sau không đọc/ghi file, không dùng mạng và không thực thi SQL. Mỗi `accept` tạo một state mới sau khi kiểm tra toàn bộ đầu vào; state cũ không bị thay đổi. Đó là tính chất của hàm JavaScript trong lab, không phải mô phỏng commit/checkpoint nội bộ SAP.

`history` dùng khóa `(batchId, fullSourceKey)`. `current` giữ một snapshot được chấp nhận. Trong chuỗi B0→B1 đang xét, `seen_batch` cho biết dòng được quan sát ở ảnh nào; `changed_batch` chỉ thay khi payload nguồn thay đổi; `created_batch` là batch đầu dòng xuất hiện trong chuỗi này, không phải ngày tạo gốc trong ERP. Ca một khóa biến mất rồi tái xuất hiện chưa được mô hình hóa. Các trường audit không tham gia business payload.

`expected0/expected1` là bảng chuẩn độc lập viết tường minh theo dữ kiện, không lấy chính kết quả `accept` làm expected. Hàm `compare` kiểm khóa, thuộc tính và phiên bản nguồn, không chỉ tiền; metadata batch/cut/rule của kết quả có cổng `auditCheck` riêng. Các lỗi bị chặn không được ghi thành trạng thái chấp nhận.

```javascript
"use strict";
const assert = (ok, code) => { if (!ok) throw new Error(code); };
const copy = x => JSON.parse(JSON.stringify(x));
const K = ["system","object","client","ledger","company","year","document","item"];
const P = ["currency","minor","center","revision","modified"];
const key = r => JSON.stringify(K.map(k => r[k]));
const payload = r => JSON.stringify(P.map(k => r[k]));
const groupKey = r => JSON.stringify([r.company,r.currency,r.center]);
const mk = (id,system,client,company,document,item,currency,minor,center) => ({
  id,system,object:"SYN_JI",client,ledger:"0L",company,year:"2026",document,item,
  currency,minor,center,revision:"r1",modified:"2026-11-15T02:00:00Z"
});
const b0 = [
  mk("R1","S4A","100","1000","0000000100","001","VND",1200000,"A"),
  mk("R2","S4A","100","1000","0000000100","002","VND",-200000,"B"),
  mk("R3","S4A","100","1000","0000000101","001","USD",12345,"A"),
  mk("R4","S4A","100","1000","0000000102","001","USD",-345,"B"),
  mk("R5","S4A","100","1000","0000000103","001","VND",0,"A"),
  mk("R6","S4A","100","2000","0000000100","001","VND",300000,"A"),
  mk("R7","S4B","100","1000","0000000100","001","VND",500000,"A"),
  mk("R8","S4A","200","1000","0000000100","001","USD",1000,"A")
];
const b1 = b0.filter(r => r.id !== "R4").map(copy);
Object.assign(b1.find(r=>r.id==="R1"),
  {minor:1250000,revision:"r2",modified:"2026-11-15T02:07:00Z"});
Object.assign(b1.find(r=>r.id==="R2"),
  {center:"A",revision:"r2",modified:"2026-11-15T02:08:00Z"});
b1.push({...mk("R9","S4A","100","1000","0000000104","001","USD",500,"B"),
  modified:"2026-11-15T02:09:00Z"});
const manifests = {
  B0:{batch:"B0",cut:"2026-11-15T02:05:00Z",kind:"FULL_CURRENT_SNAPSHOT",
      rule:"NORM_1",mapping:"MAP_7",schema:"LAB_V1",complete:true},
  B1:{batch:"B1",cut:"2026-11-15T02:10:00Z",kind:"FULL_CURRENT_SNAPSHOT",
      rule:"NORM_1",mapping:"MAP_7",schema:"LAB_V1",complete:true}
};
const rowCheck = (r,m) => {
  for (const k of K) assert(typeof r[k]==="string" && r[k].length>0,"INVALID_KEY");
  assert(["S4A","S4B"].includes(r.system) && r.object==="SYN_JI" &&
    ["100","200"].includes(r.client) && r.ledger==="0L" &&
    ["1000","2000"].includes(r.company) && r.year==="2026","OUT_OF_SCOPE");
  assert(/^\d{10}$/.test(r.document) && /^\d{3}$/.test(r.item),"KEY_FORMAT");
  assert(["VND","USD"].includes(r.currency),"CURRENCY");
  assert(Number.isSafeInteger(r.minor),"MINOR_UNIT");
  assert(["A","B"].includes(r.center) && ["r1","r2"].includes(r.revision),"ATTRIBUTE");
  assert(typeof r.modified==="string" && r.modified.endsWith("Z") &&
    Number.isFinite(Date.parse(r.modified)) &&
    Date.parse(r.modified)<=Date.parse(m.cut),"SOURCE_TIME");
};
const checkedMap = (rows,m) => {
  const map = new Map();
  for (const r of rows) {
    rowCheck(r,m); const k=key(r);
    assert(!map.has(k),"DUPLICATE_KEY"); map.set(k,copy(r));
  }
  return map;
};
const totals = rows => [...rows].reduce((a,r)=>{
  a[r.currency]=(a[r.currency]??0)+r.minor;
  assert(Number.isSafeInteger(a[r.currency]),"SUM_OVERFLOW"); return a;
},{VND:0,USD:0});
const compare = (rows,expected,m) => {
  const actual=checkedMap(rows,m), exp=checkedMap(expected,m);
  const missing=[],extra=[],changed=[];
  for (const [k,r] of exp) {
    if (!actual.has(k)) missing.push(r.id);
    else if (payload(actual.get(k))!==payload(r)) changed.push(r.id);
  }
  for (const [k,r] of actual) if (!exp.has(k)) extra.push(r.id);
  return {missing,extra,changed};
};
const same = c => c.missing.length+c.extra.length+c.changed.length===0;
const empty = () => ({current:[],history:new Map(),batches:new Map(),published:null});
const signature = (rows,m) => JSON.stringify([
  m.cut,m.kind,m.rule,m.mapping,m.schema,
  rows.map(r=>[key(r),payload(r)]).sort((a,b)=>a[0].localeCompare(b[0]))
]);
const accept = (state,rows,m,attempt,expected) => {
  assert(m.complete===true && m.kind==="FULL_CURRENT_SNAPSHOT","INCOMPLETE");
  assert(m.rule==="NORM_1" && m.mapping==="MAP_7" && m.schema==="LAB_V1","RULE");
  assert(typeof attempt==="string" && attempt.length>0,"ATTEMPT");
  checkedMap(rows,m); assert(same(compare(rows,expected,m)),"READBACK_MISMATCH");
  const sig=signature(rows,m);
  assert(!state.batches.has(m.batch) || state.batches.get(m.batch)===sig,"BATCH_CONFLICT");
  const history=new Map(state.history), batches=new Map(state.batches);
  const previous=new Map(state.current.map(r=>[key(r),r]));
  const current=rows.map(r=>{
    const k=key(r), before=previous.get(k);
    const historyKey=JSON.stringify([m.batch,k]);
    assert(!history.has(historyKey) || payload(history.get(historyKey))===payload(r),
      "HISTORY_CONFLICT");
    const record={...copy(r),source_batch:m.batch,source_cut:m.cut,
      rule:m.rule,mapping:m.mapping,seen_batch:m.batch,
      created_batch:before?.created_batch??m.batch,
      changed_batch:before && payload(before)===payload(r)?before.changed_batch:m.batch,
      last_observed_attempt:attempt};
    if (!history.has(historyKey)) history.set(historyKey,copy(record));
    return record;
  });
  batches.set(m.batch,sig);
  return {current,history,batches,published:m.batch};
};
// Expected rows are explicitly entered from the two source snapshots.
const expected0 = [
  mk("R1","S4A","100","1000","0000000100","001","VND",1200000,"A"),
  mk("R2","S4A","100","1000","0000000100","002","VND",-200000,"B"),
  mk("R3","S4A","100","1000","0000000101","001","USD",12345,"A"),
  mk("R4","S4A","100","1000","0000000102","001","USD",-345,"B"),
  mk("R5","S4A","100","1000","0000000103","001","VND",0,"A"),
  mk("R6","S4A","100","2000","0000000100","001","VND",300000,"A"),
  mk("R7","S4B","100","1000","0000000100","001","VND",500000,"A"),
  mk("R8","S4A","200","1000","0000000100","001","USD",1000,"A")
];
const expected1 = [
  {...mk("R1","S4A","100","1000","0000000100","001","VND",1250000,"A"),
    revision:"r2",modified:"2026-11-15T02:07:00Z"},
  {...mk("R2","S4A","100","1000","0000000100","002","VND",-200000,"A"),
    revision:"r2",modified:"2026-11-15T02:08:00Z"},
  mk("R3","S4A","100","1000","0000000101","001","USD",12345,"A"),
  mk("R5","S4A","100","1000","0000000103","001","VND",0,"A"),
  mk("R6","S4A","100","2000","0000000100","001","VND",300000,"A"),
  mk("R7","S4B","100","1000","0000000100","001","VND",500000,"A"),
  mk("R8","S4A","200","1000","0000000100","001","USD",1000,"A"),
  {...mk("R9","S4A","100","1000","0000000104","001","USD",500,"B"),
    modified:"2026-11-15T02:09:00Z"}
];
const throws = (fn,code) => {
  let observed=null; try {fn();} catch(e) {observed=e.message;}
  assert(observed===code,"EXPECTED_"+code+"_GOT_"+observed);
};
const s0=accept(empty(),b0,manifests.B0,"A10",expected0);
const s0retry=accept(s0,b0,manifests.B0,"A11",expected0);
assert(s0.current.length===8 && s0.history.size===8,"B0_SIZE");
assert(s0retry.current.length===8 && s0retry.history.size===8,"REPLAY_SIZE");
assert(JSON.stringify(totals(s0.current))==='{"VND":1800000,"USD":13000}',"B0_TOTAL");
const partial=b1.filter(r=>["R1","R2","R3","R5","R6"].includes(r.id));
throws(()=>accept(s0retry,partial,{...manifests.B1,complete:false},"A20",expected1),
  "INCOMPLETE");
assert(s0retry.published==="B0" && s0retry.history.size===8,"NO_PARTIAL_PROMOTION");
const s1=accept(s0retry,b1,manifests.B1,"A21",expected1);
assert(s1.current.length===8 && s1.history.size===16,"B1_SIZE");
assert(JSON.stringify(totals(s1.current))==='{"VND":1850000,"USD":13845}',"B1_TOTAL");
assert(s1.current.filter(r=>r.minor===0).length===1,"ZERO_PRESENT");
assert(s1.current.every(r=>r.seen_batch==="B1"),"SEEN_BATCH");
assert(s1.current.filter(r=>r.changed_batch==="B1").map(r=>r.id).sort().join()==="R1,R2,R9",
  "CHANGED_BATCH");
assert(s1.current.find(r=>r.id==="R3").created_batch==="B0","FIRST_SEEN");
assert(!s1.current.some(r=>r.id==="R4"),"ABSENT_IN_COMPLETE_B1");
assert(s1.history.has(JSON.stringify(["B0",key(b0.find(r=>r.id==="R4"))])),"R4_HISTORY");
const observations=[{attempt:"A10",count:8},{attempt:"A11",count:8},
  {attempt:"A20",count:5},{attempt:"A21",count:8}];
assert(observations.reduce((n,r)=>n+r.count,0)===29,"OBSERVATIONS");
const aggregate = rows => {
  const groups=new Map(), bridge=[];
  for (const r of rows) {
    const g=groupKey(r), x=groups.get(g)??{count:0,minor:0};
    x.count++; x.minor+=r.minor; groups.set(g,x);
    bridge.push({batch:r.source_batch,rule:r.rule,group:g,source_key:key(r),minor:r.minor});
  }
  return {groups,bridge};
};
const a0=aggregate(s0.current),a1=aggregate(s1.current);
assert(a0.groups.size===5 && a1.groups.size===4,"GROUP_COUNT");
assert(a1.bridge.length===8 && new Set(a1.bridge.map(r=>r.source_key)).size===8,"BRIDGE");
assert(a1.groups.get('["1000","VND","A"]').minor===1550000,"GROUP_VND");
assert(a1.groups.get('["1000","USD","A"]').minor===13345,"GROUP_USD");
for (const [g,v] of a1.groups) {
  const parts=a1.bridge.filter(r=>r.group===g);
  assert(parts.length===v.count && parts.reduce((n,r)=>n+r.minor,0)===v.minor,"BRIDGE_SUM");
}
const noSystem = r => JSON.stringify(K.filter(k=>k!=="system").map(k=>r[k]));
const noClient = r => JSON.stringify(K.filter(k=>k!=="client").map(k=>r[k]));
assert(new Set(b0.map(noSystem)).size===7 && new Set(b0.map(noClient)).size===7,
  "REDUCED_KEY_COLLISION");
const noZero=b1.filter(r=>r.id!=="R5");
assert(JSON.stringify(totals(noZero))===JSON.stringify(totals(b1)),"ZERO_TOTAL_UNCHANGED");
assert(compare(noZero,expected1,manifests.B1).missing.join()==="R5","ZERO_KEY_FAILURE");
const staleCenter=copy(b1);staleCenter.find(r=>r.id==="R2").center="B";
assert(JSON.stringify(totals(staleCenter))===JSON.stringify(totals(b1)),"CENTER_TOTAL");
assert(compare(staleCenter,expected1,manifests.B1).changed.join()==="R2","CENTER_FAILURE");
throws(()=>checkedMap([...b1,copy(b1[0])],manifests.B1),"DUPLICATE_KEY");
throws(()=>checkedMap([{...b1[0],item:null}],manifests.B1),"INVALID_KEY");
throws(()=>checkedMap([{...b1[0],document:"100"}],manifests.B1),"KEY_FORMAT");
throws(()=>checkedMap([{...b1[0],currency:null}],manifests.B1),"CURRENCY");
throws(()=>checkedMap([{...b1[0],minor:1.5}],manifests.B1),"MINOR_UNIT");
throws(()=>checkedMap([{...b1[0],modified:"2026-11-15T03:00:00Z"}],manifests.B1),"SOURCE_TIME");
throws(()=>accept(s0retry,partial,manifests.B1,"A20_BAD",expected1),"READBACK_MISMATCH");
throws(()=>accept(s1,b1,{...manifests.B1,mapping:"MAP_BAD"},"AX",expected1),"RULE");
const conflict=copy(b1);conflict[0].minor++;
throws(()=>accept(s1,conflict,manifests.B1,"AX",expected1),"READBACK_MISMATCH");
throws(()=>accept(s1,conflict,manifests.B1,"AX",conflict),"BATCH_CONFLICT");
const badAudit=copy(s1.current);badAudit[0].source_cut="WRONG";
assert(same(compare(badAudit,expected1,manifests.B1)),"BUSINESS_COMPARISON_LIMIT");
const auditCheck = (rows,m) => rows.every(r=>r.source_batch===m.batch &&
  r.source_cut===m.cut && r.rule===m.rule && r.mapping===m.mapping &&
  typeof r.last_observed_attempt==="string" && r.last_observed_attempt.length>0);
assert(auditCheck(s1.current,manifests.B1) && !auditCheck(badAudit,manifests.B1),"AUDIT_GATE");
assert(s0.current.find(r=>r.id==="R1").minor===1200000,"OLD_STATE_UNCHANGED");
console.log("B0",s0.current.length,totals(s0.current));
console.log("B1",s1.current.length,totals(s1.current));
console.log("evidence",29,"history",s1.history.size,"current",s1.current.length);
console.log("groups",a0.groups.size,a1.groups.size,"bridge",a1.bridge.length);
console.log("ALL_SYNTHETIC_LINEAGE_ASSERTIONS_PASSED");
```

### 6.2 Cách đọc đầu ra

Kết quả kỳ vọng là B0 có 8 dòng, VND 1800000 và USD 13000; B1 có 8 dòng, VND 1850000 và USD 13845. Evidence ghi 29 quan sát, history có 16 bản ghi và current có 8. Tổng hợp B0/B1 lần lượt có 5/4 nhóm; bridge B1 có 8 dòng.

Hai phép thử quan trọng hơn một dòng PASS tổng quát:

- `BUSINESS_COMPARISON_LIMIT` cho thấy so business payload có thể đạt dù metadata source cut bị thay sai. Cần cổng audit riêng, và ngược lại audit đủ không thay được đối chiếu payload.
- `BATCH_CONFLICT` vẫn chặn việc cùng batch B1 mang payload khác ngay cả khi một expected giả bị thay theo nó. Trong hệ thật còn cần quản trị manifest, chứng cứ nguồn và quyền sửa; một Map trong bộ nhớ không chống người có quyền sửa toàn bộ chương trình.

Phép retry của B0 không thêm lịch sử snapshot thứ hai cho cùng batch/khóa; attempt A11 vẫn được giữ trong lớp quan sát. Cột `last_observed_attempt` của current có thể đổi mà business payload và số chứng từ không đổi. History trong mã giữ bản ghi đầu tiên được chấp nhận cho batch/khóa; không dùng nó để thay toàn bộ bảng lịch sử attempt.

Oracle chưa có cổng ngăn hạ phiên bản publication khi một batch cũ đến sau batch mới. Nếu gọi `accept` với B0 sau B1, hàm vẫn có thể trả current B0; vì vậy không được dùng kết quả đó làm ảnh mới nhất. Tình huống này nằm ngoài chuỗi được chứng minh. Muốn nhận batch không theo thứ tự, phải thiết kế thêm cổng thứ tự/phiên bản publication có bằng chứng từ nguồn và quy trình. Bài chỉ kiểm chuỗi B0, retry B0, rồi B1; không suy từ đó ra exactly-once hoặc tính đúng cho mọi thứ tự giao.

### 6.3 Những gì mã chưa chứng minh

Không có kiểm tra quyền thật, độ bền khi crash, atomicity giữa nhiều bảng, retention nguồn, khả năng truy vấn lại cut cũ, đồng hồ tenant, tải cao hoặc semantics xóa của một connector thật. Chữ `published` là trạng thái mô phỏng, không phải một API công bố sản phẩm dữ liệu.

Mã dùng số nguyên JavaScript có kiểm tra safe integer cho dòng và tổng currency. Nó không thay chính sách decimal/làm tròn của một nguồn thật. Khi mở rộng kích thước hoặc phép phân bổ, phải dùng biểu diễn phù hợp và kiểm cả trung gian; không bỏ kiểm chỉ vì fixture nhỏ luôn chạy.

## 7. Thiết kế phép đọc để kiểm chi tiết và tổng hợp

SQL dưới đây mô tả phép đọc trên các **bảng giả định của lab**, chưa thực thi trên SAP. `LAB_DETAIL_CERTIFIED` và `LAB_CONTRIBUTION` không phải object hệ thống. Các cột batch/rule được cấp bởi thiết kế dữ liệu hợp lệ của tổ chức, không phải trích lén từ object nội bộ flow. Tên/kiểu cột phải được xác nhận khi triển khai trong môi trường được phép.

```sql
-- Kiểm tính duy nhất ở grain snapshot + khóa nguồn.
SELECT "SOURCE_BATCH_ID", "SOURCE_SYSTEM", "SOURCE_OBJECT", "CLIENT",
       "LEDGER", "COMPANY", "FISCAL_YEAR", "DOCUMENT", "ITEM",
       COUNT(*) AS "N"
FROM "LAB_DETAIL_CERTIFIED"
WHERE "SOURCE_BATCH_ID" = 'B1'
GROUP BY "SOURCE_BATCH_ID", "SOURCE_SYSTEM", "SOURCE_OBJECT", "CLIENT",
         "LEDGER", "COMPANY", "FISCAL_YEAR", "DOCUMENT", "ITEM"
HAVING COUNT(*) <> 1;

-- Tổng phải đi cùng số dòng; R5=0 vẫn nằm trong COUNT(*).
SELECT "SOURCE_BATCH_ID", "RULE_VERSION", "COMPANY", "CURRENCY", "CENTER",
       COUNT(*) AS "CONTRIBUTING_ROWS",
       SUM("SIGNED_MINOR") AS "TOTAL_MINOR"
FROM "LAB_DETAIL_CERTIFIED"
WHERE "SOURCE_BATCH_ID" = 'B1' AND "RULE_VERSION" = 'NORM_1'
GROUP BY "SOURCE_BATCH_ID", "RULE_VERSION", "COMPANY", "CURRENCY", "CENTER";
```

Trước truy vấn duy nhất cần kiểm NULL từng thành phần khóa. `COUNT(*)=1` theo một nhóm chứa NULL không làm NULL thành khóa hợp lệ. Sau đó so hai phía với expected cùng cut để tìm khóa thiếu/thừa và payload sai; chỉ không có nhóm trùng chưa đủ chứng minh đầy đủ.

Bridge lab có grain `(batch,rule,group key,full source key)`. Với phép tổng đơn giản này, mỗi nguồn chỉ xuất hiện một lần trong đúng group. Kiểm ba hướng:

1. Từ chi tiết sang bridge: không thiếu R5 hoặc một khóa không đóng góp tiền.
2. Từ bridge về chi tiết: không có khóa mồ côi hoặc nhầm snapshot.
3. Từ bridge lên số đo: tổng tiền và số dòng khớp từng group, không join trực tiếp bridge với nhóm rồi cộng lại số đo nhóm theo mỗi dòng nguồn.

Nếu nối bảng tổng với bridge và cộng `TOTAL_MINOR` sau join, nhóm B1/1000/VND/A có 4 dòng bridge sẽ bị cộng `1550000` bốn lần thành `6200000`. Để drill-back, đọc các đóng góp chi tiết; để đọc số đo nhóm, giữ một dòng nhóm. Không dùng DISTINCT để giấu lỗi vì các giá trị bằng nhau có thể là đóng góp hợp lệ riêng.

SAP SQL view transform có điều kiện riêng về input parameters và mapping cột Delta Capture. Bài không sao chép `Change Date`/`Change Type` sang cột audit tùy ý. Cần tuân thủ hạn chế này khi chuyển thiết kế vào editor, kể cả khi một biểu thức SQL thông thường trông có vẻ hợp lệ. [SAP: Create an SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md)

## 8. Không nhầm dấu vết nguồn với cột hệ thống và monitor

### 8.1 Change Date không phải lịch sử provenance toàn diện

Tài liệu local table Delta Capture giải thích các cột Change Date/Change Type và lớp active records; các loại thay đổi phụ thuộc ứng dụng và nguồn. Không tự đọc hoặc sửa object delta nội bộ để dựng audit ngoài phạm vi hỗ trợ. [SAP: Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md)

Riêng target transformation flow có Delta Capture, SAP nêu Change Date ở target là thời điểm flow chạy, kể cả khi có incoming mapping vào cột đó. Vì vậy, không lấy cột này làm bằng chứng rằng nguồn ERP thay đổi đúng tại thời điểm ấy. Trường nguồn tùy chỉnh `src_modified_at` của lab có hợp đồng khác và không được tạo bằng cách remap trái quy định cột Delta Capture. [SAP: Target Table, Change Date](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md)

Nếu thực sự cần lịch sử thay đổi nghiệp vụ, phải xác định nguồn lịch sử được hỗ trợ, quyền, thời gian lưu và semantics. Một bản current có “last changed” không tái tạo được tất cả ảnh trước đó; một bảng history do lab giữ không chứng nhận retention hay tính bất biến của SAP.

### 8.2 Metric là bằng chứng vận hành, không phải bản đồ từng dòng

Tài liệu metrics của transformation flow mô tả các bộ đếm và thông tin run, ví dụ số active records trước/sau hoặc số records ghi. Chúng hữu ích để nối với phiếu kiểm soát, nhưng không chứa bằng chứng rằng R1 và R7 đã được giữ như hai khóa khác nhau chỉ vì count cuối là 8. [SAP: Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md)

Khi xem Flows monitor, chọn đúng flow và đúng run. Tài liệu nêu metric có thể xuất hiện chậm, một số cách tối ưu không có record count và không truy hồi được metric của historical runs trong ngữ cảnh được mô tả. Vì thế cần kế hoạch lưu bằng chứng được phép đúng thời điểm, không hứa sau này luôn mở lại toàn bộ bằng chứng từ monitor. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

Một phiếu evidence tối thiểu của tổ chức nên phân biệt trường đã quan sát và trường chưa quan sát:

| Trường | Ví dụ của lab | Khi chưa có bằng chứng thật |
|---|---|---|
| Flow và bản cấu hình có hiệu lực | LAB_FLOW_06 / DESIGN_V1 | UNVERIFIED; không lấy draft làm deployed version |
| Native run reference | NOT_OBSERVED | Không đặt A21 vào ô này rồi nói là native run ID |
| Batch logic | B1 | Chỉ có giá trị khi nối được manifest nguồn |
| Attempt do lab quản lý | A21 | Giữ namespace riêng với native run reference |
| Cut nguồn | 02:10:00Z theo fixture | UNKNOWN nếu không xác minh được cut |
| Đối chiếu | 8 khóa, không thiếu/thừa/sai | Ghi chưa thực hiện, không điền các số 0 |
| Cổng công bố | PASS_FIXTURE_ONLY | HOLD vận hành khi chưa kiểm tenant |

Chỉ lưu dữ liệu cần thiết cho kiểm chứng, giới hạn audience và thời gian lưu theo quy định tổ chức. Tên chứng từ và khóa nguồn thật có thể nhạy cảm ngay cả khi không chứa tên người. Khi chỉ cần một vị trí evidence đã được phân quyền, chia sẻ vị trí phù hợp thay vì sao chép toàn bộ log hoặc dữ liệu chi tiết ra chat.

## 9. Sản phẩm mẫu: từ khi nhận B1 đến kết luận có giới hạn

### 9.1 Đầu vào, cổng kiểm và đầu ra

Nhóm báo cáo cần tổng current tại cut B1, cho phép drill-back đến từng dòng nguồn. Họ đã có D0/B0 và lịch sử A10/A11. A20 trả về năm dòng rồi lỗi. Một đề xuất vội là ghi đè target và đổi `RUN_ID=A20` trên cả bảng để báo cáo biết có lần chạy mới.

Đề xuất đó bị bác vì năm dòng không chứng minh đủ B1. Sản phẩm đầu-cuối của bài gồm:

1. Hợp đồng khóa/grain và scope ở mục 3–4.
2. Phiếu A20 với completeness chưa đạt và danh sách khóa còn thiếu.
3. D0 tiếp tục là bản đã chứng nhận trong mô phỏng; không đổi nhãn B0 thành B1.
4. Khi A21 cung cấp B1 đầy đủ, kiểm khóa, payload, audit và các tổng độc lập.
5. D1 chứa tám khóa; snapshot history có 16 dòng, evidence có 29 quan sát.
6. Báo cáo nhóm B1 có bốn nhóm và bridge tám dòng, kiểm drill-back theo đúng batch/rule.
7. Biên bản chỉ nhận PASS fixture; runtime và cơ chế công bố thật còn chưa được xác minh.

Các lựa chọn thiết kế và lý do:

| Lựa chọn | Vì sao cần | Lỗi cụ thể được tránh |
|---|---|---|
| Giữ tám thành phần khóa | Có nhiều system/client/company và nhiều item | R1/R6/R7/R8 hoặc R1/R2 ghi đè nhau |
| Batch logic khác attempt | Retry không phải nghiệp vụ mới | A11 làm B0 tăng thành 16 dòng current |
| History snapshot riêng current | Cần truy hồi B0 nhưng báo cáo cần B1 | Gộp hai snapshot rồi cộng tiền như cùng thời điểm |
| Bridge chi tiết riêng số đo nhóm | Giữ grain nhóm và drill-back đủ | MIN(document) giả lineage hoặc nhân số đo khi join |
| Chứng nhận dữ liệu và metadata riêng | Hai lớp có thể sai độc lập | Tiền đúng nhưng cut/rule ghi nhầm; audit đẹp nhưng thiếu R5 |

### 9.2 Nhánh ngoại lệ

- Nếu manifest B1 không chứng minh đây là full snapshot cùng scope, không suy sự vắng R4 thành loại khỏi current. Giữ HOLD phần phạm vi chưa chứng minh và yêu cầu nguồn xác nhận kiểu tập.
- Nếu cùng B1 có hai payload khác nhau, giữ bằng chứng xung đột; không “sửa” bằng cách đổi attempt thành batch mới. Cần nguồn xác nhận một ảnh mới hoặc sửa lỗi với lịch sử liên kết rõ.
- Nếu source key hoặc currency thiếu, quarantine có lý do và owner; không gán company 1000 hay VND mặc định. Bản đầy đủ chưa đạt khi vẫn thiếu các dòng bắt buộc.
- Nếu không có quyền xem một object lineage, ghi giới hạn quyền và nhờ người có thẩm quyền xác nhận phần cần thiết; không bỏ DAC hoặc tìm object nội bộ để vượt giới hạn.
- Nếu process đã ghi dữ liệu nhưng chưa ghi evidence khi crash, kết quả là trạng thái chưa rõ. Readback đúng phạm vi, đối chiếu và xác minh runtime trước khi quyết định retry; bài không cung cấp lệnh can thiệp thật.

### 9.3 Biên bản mẫu

```text
Artifact: LAB_LINEAGE_06 / SYNTHETIC_IN_MEMORY
Requested product: current detail and grouped totals at B1
Source scope: SYN_JI; S4A/S4B; clients 100/200; ledger 0L;
              companies 1000/2000; fiscal year 2026
Key: system+object+client+ledger+company+year+document+item
Batch: B1 / FULL_CURRENT_SNAPSHOT / cut 2026-11-15T02:10:00Z
Rule / mapping / schema: NORM_1 / MAP_7 / LAB_V1
Attempts: A20 incomplete -> HOLD; A21 complete -> compared
Native SAP run reference: NOT_OBSERVED
Current detail: 8 rows / 8 keys / 1 zero-valued row
Missing / extra / changed versus B1 independent expected: 0 / 0 / 0
Totals, minor units: VND=1850000; USD=13845
Snapshot history: 16 records across B0 and B1
Observed attempt rows: 29; not a business current-row count
Grouped B1 output: 4 groups; contribution bridge: 8 rows
Replay B0 A11: no extra current or snapshot-history records
Source key R4: present in B0 history, absent in full B1 current
Decision: PASS_FIXTURE_ONLY
SAP runtime, durable commit, actual run binding and publication: NOT_EXECUTED
Operational downstream: HOLD until authorized real evidence is available
```

Không ghi đè phiếu A20 thành PASS của A21. Hai phiếu phải nối với cùng batch và hai attempt riêng, để người khác hiểu vì sao bản trước bị giữ lại và bằng chứng nào đã thay đổi kết luận.

### 9.4 Tiêu chí nghiệm thu có thể tự đối chiếu

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| B0 đã được chấp nhận qua A10, A11 mang lại cùng B0 | So chữ ký batch, đủ khóa/payload và audit | Current vẫn 8, snapshot history vẫn 8; evidence ghi attempt riêng, không tạo nghiệp vụ mới |
| A20 chỉ có R1,R2,R3,R5,R6 của B1 | Kiểm completeness và readback với expected1 | HOLD B1; thiếu R7,R8,R9; D0/B0 vẫn là bản đã chứng nhận trong mô phỏng |
| A21 có full B1 cùng scope, rule và mapping | So đủ khóa/payload, audit, dòng 0 và tổng currency | Current 8, history 16, evidence 29; VND1850000/USD13845 minor; PASS fixture, chưa PASS tenant |
| D1 có bốn nhóm và bridge tám dòng | Nối theo batch/rule/group/source key và cộng contribution | Mỗi chi tiết đóng góp đúng một nhóm; nhóm 1000/VND/A là 1550000, không phải 6200000 |
| Một batch cũ B0 tới sau B1, hoặc khóa đã biến mất rồi tái xuất hiện | Xét giới hạn của oracle trước khi dùng kết quả current | Chưa có chứng minh cho chuỗi mở rộng; giữ HOLD quyết định newest/provenance, thiết kế thêm cổng thay vì tuyên bố exactly-once |
| Chưa nối được native run với manifest, hoặc không đủ quyền xem evidence | Kiểm danh sách bằng chứng vận hành bắt buộc | Ghi UNKNOWN phần chưa quan sát và HOLD vận hành; không bịa run ID hay tìm cách vượt quyền |

Cổng dữ liệu của A21 không sửa lại lịch sử A20. Muốn chuyển từ kết quả mô phỏng sang nghiệm thu thật, phải có người chịu trách nhiệm xác minh manifest nguồn, cấu hình có hiệu lực, native run và readback được phép; bảng tiêu chí này không tự cấp quyền chạy hay công bố dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Hệ quả | Cách kiểm và sửa ở mức thiết kế |
|---|---|---|
| Chỉ giữ document/item | Nhập nhiều nguồn/company/client thành một | Kiểm số khóa đầy đủ và khóa rút gọn; giữ namespace và scope thật |
| Ép document/item thành số | Mất số 0 và có thể lệch mapping | Giữ chuỗi có độ dài theo metadata; đọc lại khóa nguyên vẹn |
| Dùng attempt trong primary key current | Retry tạo nhiều bản của một nghiệp vụ | Tách attempt evidence; khóa current theo grain nghiệp vụ |
| Dùng chỉ source key cho snapshot history | B1 ghi đè B0 | History có snapshot/batch dimension phù hợp, không đổi khóa current theo nó |
| Gắn giờ chạy vào source-modified field | Báo cáo tưởng dữ liệu nguồn mới | Tách source time, observed time và certified time theo hợp đồng |
| Dùng MAX(run_id) để chọn bản mới nhất | Thứ tự chuỗi không phải thứ tự công bố có thẩm quyền | Dùng quan hệ publication/cut được quản lý và cổng thứ tự xác minh |
| Chỉ count và sum | R2 sai center, R5 mất vẫn bị bỏ lọt | So khóa/payload, nhóm chiều và zero-row presence |
| Giữ một document đại diện cho nhóm | Lineage gây hiểu nhầm | Bridge đóng góp hoặc chi tiết cùng snapshot/rule |
| Join bridge rồi cộng lại số đo nhóm | Nhân tổng theo số dòng đóng góp | Chọn đúng grain khi đọc, cộng contribution thay vì repeated group measure |
| Tin sơ đồ lineage là lịch sử từng dòng | Không tái lập được ảnh nguồn đã dùng | Nối metadata với manifest, run evidence và readback |
| Tin metric luôn lưu mãi | Mất cơ hội lưu bằng chứng cần thiết | Lập quy trình lưu có phép, theo giới hạn monitor và retention thật |
| Bỏ qua cột audit khi payload đúng | Dữ liệu gắn sai cut/rule dù tiền khớp | Cổng kiểm metadata và cổng business độc lập |
| Xóa R4 vì không có trong một delta package | Loại nhầm dòng không thay đổi | Chỉ áp quy tắc vắng mặt khi full snapshot cùng scope được chứng minh |
| Tự thay batch ID để vượt xung đột | Mất tính nhất quán lịch sử | Giữ HOLD, nối issue/correction với bằng chứng nguồn được duyệt |

## Bài thực hành

Chỉ dùng fixture và phép tính trong bộ nhớ hoặc trên giấy. Các ca dưới đây độc lập, không cộng dồn thay đổi giữa các bài.

### Bài 1. Khóa đúng và khóa có vẻ đủ

**Đầu vào:** B0 đầy đủ. Xét ba phương án: tám cột khóa; bỏ `system`; bỏ `client`.

**Đầu ra:** Số khóa phân biệt của mỗi phương án; cặp nào va chạm; một câu giải thích vì sao hai dòng có cùng document/item không tự là replay. Nêu điều gì còn chưa được kiểm nếu chỉ quan sát fixture này mà tuyên bố bỏ `ledger` là an toàn vĩnh viễn.

### Bài 2. Đọc đúng 29, 16 và 8

**Đầu vào:** Lịch attempt A10/A11/A20/A21 như mục 4.3, B0/B1 đều được chấp nhận theo quy tắc của oracle khi đủ điều kiện.

**Đầu ra:** Ba số đo evidence observations, accepted snapshot records và current records. Tính tiền nếu ai đó cộng cả hai snapshot history như current; giải thích vì sao số đó không có nghĩa là số dư mới nhất. Xác định bản nào còn được dùng trong mô phỏng ngay sau A20 và trước A21.

### Bài 3. Tổng tiền đúng nhưng provenance chưa đạt

**Đầu vào:** B1 có đủ tám dòng. Biến thể X đổi `center` của R2 về B. Biến thể Y giữ business payload đúng nhưng đổi `source_cut` riêng R1 thành một chuỗi sai. Biến thể Z chỉ bỏ R5.

**Đầu ra:** Với từng biến thể, chỉ ra cổng nào phát hiện, số dòng và tổng VND/USD, quyết định bàn giao. Không ghép X/Y/Z thành một tập lỗi duy nhất. Giải thích vì sao kiểm audit không thay kiểm business và ngược lại.

### Bài 4. Drill-back không nhân số đo

**Đầu vào:** Nhóm B1/company1000/VND/A có tổng 1550000 và bốn dòng bridge R1,R2,R5,R7. Một truy vấn nối nhóm với bridge rồi SUM lại `TOTAL_MINOR`.

**Đầu ra:** Số sai truy vấn trả về; tổng đúng từ bốn contribution; khóa cần dùng để drill-back đúng snapshot; vì sao R5 vẫn phải ở bridge. Không dùng `SUM(DISTINCT amount)` làm lời giải vì hai đóng góp hợp lệ có thể bằng tiền nhau.

### Bài 5. Cùng batch, payload khác

**Đầu vào:** Sau khi B1 đã được chấp nhận, attempt AX mang cùng B1/cut/rule nhưng R1 có minor=1250001. Một người đề nghị thay expected bằng AX rồi tiếp tục vì “chỉ lệch một đơn vị”.

**Đầu ra:** Cổng đọc lại độc lập sẽ phát hiện gì nếu expected không đổi; cổng nào còn chặn nếu expected bị thay theo dữ liệu mới trong oracle; cách ghi hồ sơ và nguồn quyết định cần có trước một correction hợp lệ. Không tự tạo mã batch mới như thủ thuật làm bài PASS.

### Bài 6. Giới hạn runtime và dữ liệu vắng

**Đầu vào:** Có kết quả oracle PASS, sơ đồ object lineage và monitor hiển thị Completed cho một flow. Chưa nối được native run reference với manifest B1; chưa biết tập đầu vào thật là full snapshot hay delta; metric historical không còn đọc được.

**Đầu ra:** Một biên bản ngắn nêu rõ phần đã chứng minh, phần chưa chứng minh và HOLD vận hành. Nêu tối thiểu ba nhóm evidence cần bổ sung trong phạm vi quyền. Có được kết luận R4 đã bị xóa kỹ thuật ở ERP hoặc dùng Change Date target làm giờ thay đổi nguồn không?

<details>
<summary>Gợi ý tự đối chiếu sáu bài thực hành</summary>

**Bài 1.** Tám trường: 8 khóa. Bỏ system: 7 vì R1/R7 va chạm. Bỏ client: 7 vì R1/R8 va chạm. Khác namespace hoặc thành phần khóa là hai dòng khác nhau dù cùng số chứng từ. Ledger đang hằng chỉ là quan sát của fixture; cần metadata/hợp đồng và phạm vi mở rộng mới biết có thể loại khỏi grain hay không, không suy từ mẫu nhỏ.

**Bài 2.** Evidence 29; history snapshot 16; current cuối 8. Cộng B0+B1 cho ra VND 3650000 và USD 26845 minor, là tổng của hai ảnh cùng có nhiều chứng từ lặp qua thời điểm, không phải current. Ngay sau A20, B0/D0 vẫn là bản đã chứng nhận trong mô phỏng; A20 có năm dòng chưa đủ B1 và không được nâng nhãn publication.

**Bài 3.** X: 8 dòng, VND1850000/USD13845, sai payload R2 và nhóm chiều; HOLD. Y: 8 dòng, tiền không đổi, compare business có thể đạt nhưng auditCheck phải không đạt; HOLD. Z: 7 dòng, tiền vẫn VND1850000/USD13845, thiếu khóa R5 và thiếu một contribution; HOLD. Audit đúng không bổ sung dòng mất, business đúng không xác nhận metadata sai.

**Bài 4.** Sai là 6200000. Đúng là `1250000-200000+0+500000=1550000`. Dùng batch B1, NORM_1, group key và đầy đủ source key, không join chỉ company hay document. R5 không thay tiền nhưng là thành viên bắt buộc của nhóm và là một dòng có provenance riêng.

**Bài 5.** Expected B1 cũ phát hiện sai payload R1 và READBACK_MISMATCH. Nếu expected bị đổi theo AX, BATCH_CONFLICT vẫn chặn reuse B1 với signature khác; đây chỉ là cổng trong lab, không bảo vệ được một hệ mà mọi evidence cũng bị sửa tùy ý. Giữ bằng chứng hai payload, issue và owner; nguồn có thẩm quyền phải xác nhận ảnh/correction và quan hệ với B1 trước khi lập phiên bản mới hợp lệ. Không coi sai một đơn vị là chênh lệch có thể bỏ qua khi hợp đồng yêu cầu khớp tuyệt đối.

**Bài 6.** PASS chỉ cho quy tắc/fixture trong bộ nhớ. Runtime binding, completeness nguồn và bằng chứng lịch sử thật chưa đủ nên HOLD vận hành. Cần cấu hình deployed/run/reference đúng; manifest nguồn/scope/cut và kiểu full/delta; phép readback khóa/payload/audit và nguồn evidence được lưu theo quyền/retention. Sơ đồ metadata và Completed không thay các cổng đó. Không kết luận xóa ERP từ vắng mặt chưa rõ kiểu tập. Không đổi nghĩa Change Date target thành source modified time.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời bằng một hoặc hai câu trước khi mở đáp án. Các câu này kiểm tra cách diễn giải thiết kế, không yêu cầu chạy lại bài tập.

1. Vì sao một cạnh object/cột trong Impact and Lineage Analysis không đủ chứng minh một journal item đã được dùng trong publication cụ thể?
2. Nếu payload một dòng không đổi nhưng attempt quan sát đổi, những khái niệm nào có thể đổi và những khái niệm nào không nên tự đổi theo?
3. Vì sao signature của batch không nên phụ thuộc thứ tự dòng được trả về, nhưng lại cần chứa cut và phiên bản mapping?
4. Hash nguồn có thể thay toàn bộ tám cột khóa mà không cần quy tắc nào khác không? Nêu điều kiện cần xem xét.
5. Oracle cho current B0 nếu nhận lại B0 sau B1 có chứng minh B0 là bản mới nhất không? Vì sao cần tách thử replay khỏi thử đến sai thứ tự?
6. Trường hợp một khóa biến mất ở B1 rồi xuất hiện lại ở batch sau đặt ra câu hỏi gì đối với created_batch và lịch sử nghiệp vụ?
7. Khi amount của hai dòng đóng góp bằng nhau, vì sao SUM(DISTINCT amount) không phải phương án bảo vệ drill-back?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Cạnh metadata mô tả quan hệ thiết kế giữa object/cột, chưa nối với ảnh nguồn, phiên bản quy tắc, lần thực thi và tập khóa thực sự đọc được. Cần manifest, native run evidence và readback phù hợp để chứng minh publication cụ thể; sơ đồ vẫn hữu ích để tìm đường cần kiểm.

**Câu 2.** last_observed_attempt và observed_at có thể phản ánh lần quan sát mới; lớp evidence giữ thêm attempt. Khóa nghiệp vụ, source revision, source cut và changed_batch không tự trở thành mới chỉ vì retry; trong oracle, snapshot history cùng batch/khóa không tăng thêm bản ghi cho cùng payload. Quy tắc thật vẫn cần hợp đồng nguồn.

**Câu 3.** Hai lần trả cùng tập dòng theo thứ tự khác nhau vẫn có thể là cùng ảnh; signature đã chuẩn hóa theo khóa giúp không báo xung đột giả do thứ tự đọc. Ngược lại cut và mapping quyết định ảnh/quy tắc nào được chứng nhận, nên cùng dữ liệu nhìn thấy không cho phép âm thầm đổi những thành phần đó.

**Câu 4.** Không. Phải có mã hóa ổn định, xử lý va chạm, kiểm tra thiếu khóa và đường ánh xạ lossless tới thành phần nguồn; một hash chỉ giúp tra cứu. Giữ cột khóa riêng còn cho phép phân biệt system/client/company và kiểm lỗi mapping, điều một chuỗi hash đơn độc không giải thích được.

**Câu 5.** Không. Hàm chỉ được chứng minh cho B0, retry B0 rồi B1; nó chưa chặn hạ publication khi batch cũ tới muộn. Replay cùng batch trong chuỗi đã giả định và thứ tự giữa các batch là hai thuộc tính khác nhau; cần cổng thứ tự có thẩm quyền và thử riêng trước khi tuyên bố newest.

**Câu 6.** Cần chốt đang nói lần đầu trong lịch sử quan sát, lần đầu của một vòng đời hay ngày tạo gốc ở ERP, và có phải cùng danh tính nghiệp vụ không. Oracle chỉ nhìn current trước đó để gán created_batch nên chưa giải quyết biến mất/tái xuất hiện; không dùng trường đó để khẳng định lịch sử đầy đủ hoặc tự đoán quy tắc.

**Câu 7.** DISTINCT theo amount loại hai đóng góp hợp lệ chỉ vì bằng tiền, không dựa trên danh tính. Cần đọc đúng grain và kiểm duy nhất theo khóa đóng góp; số đo nhóm không được cộng lại theo mỗi cạnh bridge, còn contribution phải giữ cả các khóa bằng tiền và dòng 0.

</details>

## Checklist nghiệm thu

- [ ] Scope nguồn, kiểu full snapshot, cut, schema, rule và mapping được liên kết cùng manifest; phần chưa biết ghi UNKNOWN.
- [ ] Tám thành phần khóa giữ chuỗi và số 0 đầu; kiểm NULL, trùng, va chạm khi rút gọn và phạm vi namespace.
- [ ] Khóa output phản ánh grain chi tiết hoặc tổng hợp; attempt không bị dùng làm danh tính nghiệp vụ current.
- [ ] B0/B1 đối chiếu hai phía đủ khóa/payload và một dòng 0; VND/USD được kiểm riêng ở cùng minor units.
- [ ] A11 không thêm current/history nghiệp vụ; A20 không nâng publication và không đổi nhãn D0 thành B1.
- [ ] Metadata batch/cut/rule/mapping và evidence attempt có cổng riêng, không chỉ kiểm amount hoặc sơ đồ object.
- [ ] History snapshot, current và observations được báo riêng: 16, 8 và 29; không cộng hai ảnh như số dư mới nhất.
- [ ] Bridge B1 đủ tám khóa, đúng batch/rule/group và hồi tổng từng nhóm; không nhân số đo nhóm khi drill-back.
- [ ] Giữ giới hạn stale-batch ordering và khóa biến mất/tái xuất hiện; chưa có cổng thì không nhận là mới nhất hoặc exactly-once.
- [ ] Source modified time không bị lấy từ Change Date target hay giờ chạy; không remap trái quy định hoặc dùng object delta nội bộ.
- [ ] Biên bản A20/A21 được giữ riêng; cấu hình có hiệu lực, native run và readback thật chưa có thì HOLD vận hành.
- [ ] Chỉ dùng bằng chứng trong phạm vi quyền, audience và retention được phép; không có bí mật, dữ liệu thật hay tuyên bố đã chạy SAP.

## 10. Kết luận áp dụng

Một kết quả biến đổi có thể truy vết cần giữ đúng **danh tính**, **ảnh nguồn**, **quy tắc** và **bằng chứng lần xử lý** mà không làm chúng trở thành cùng một khóa. Ở grain chi tiết, khóa nguồn phải sống qua projection/join. Ở grain tổng hợp, cần đường drill-back rõ ràng chứ không cắm một chứng từ đại diện vào nhóm. Ở lần chạy lại, evidence có thể tăng trong khi số nghiệp vụ current không tăng.

Trước khi ký một biên bản thật, người nhận cần tái lập được: ảnh nào đã dùng, khóa nào đóng góp, batch nào đã đủ, attempt nào chỉ quan sát dở, quy tắc nào đang có hiệu lực và phần nào còn UNKNOWN. Kết quả đúng của fixture không bỏ qua quyền, semantics nguồn, giới hạn runtime hoặc cổng nghiệm thu dữ liệu thật.

## Tài liệu tham khảo

Tài liệu SAP chính thức được mở và đối chiếu ngày **17/12/2026**. Các nhãn batch/attempt/publication, schema lab, fixture và invariant là thiết kế của bài, không phải tên metadata hệ thống SAP. Khi áp dụng, chọn đúng release, storage, source/target và quyền thực tế; không coi bài viết là cho phép chạy hoặc sửa môi trường thật.

1. [Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md): quan hệ object/cột và tác động trong mô hình.
2. [Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md): cấu trúc flow, điều kiện nguồn, quyền và object nội bộ.
3. [Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md): key, target mapping, load behavior và nghĩa Change Date target.
4. [Create an SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md): input parameters và giới hạn mapping Delta Capture.
5. [Capturing Delta Changes in Your Local Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/capturing-delta-changes-in-your-local-table-154bdff.md): cột thay đổi, active records và ranh giới object nội bộ.
6. [Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md): phạm vi metric vận hành của flow.
7. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): lựa chọn run, giới hạn khả dụng metric và bằng chứng quan sát.
