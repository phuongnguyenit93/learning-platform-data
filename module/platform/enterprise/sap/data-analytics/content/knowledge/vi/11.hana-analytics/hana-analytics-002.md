# Khảo sát bảng hoặc view được phép dùng cho phân tích

> **Trọng tâm:** Chọn nguồn phân tích bằng bằng chứng về phạm vi được phép đọc, mức hạt, ý nghĩa nghiệp vụ và khả năng đối chiếu. **Nguyên tắc cốt lõi:** một đối tượng xuất hiện trong catalog, hoặc trả về được vài dòng, chưa đủ để kết luận rằng nó phù hợp cho báo cáo.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng hệ thống, schema, tên đối tượng, loại đối tượng và đường tiêu thụ được chấp nhận.
2. Đọc metadata có chọn lọc để lập từ điển cột, khóa dự kiến và mức hạt của nguồn.
3. Kiểm tra một lát cắt dữ liệu được phê duyệt mà không mở rộng quyền hay phạm vi khảo sát.
4. Phát hiện rủi ro cộng sai tiền tệ, bỏ khóa, nhân dòng khi nối và nhầm ngày nghiệp vụ.
5. Bàn giao hồ sơ nguồn cùng kết quả đối chiếu, giới hạn và điều kiện sử dụng tiếp theo.

## 1. Bối cảnh và giới hạn của buổi khảo sát

Trong chương **HANA cho phân tích** của module **SAP_DATA_ANALYTICS**, bài này xử lý công việc nằm giữa bước nhận quyền truy cập và bước xây dựng truy vấn phân tích: lập hồ sơ cho bảng hoặc view đã được chủ dữ liệu cho phép khảo sát, rồi đưa ra quyết định dùng, dùng có điều kiện hoặc chưa dùng.

**Đầu ra không phải một dashboard.** Đầu ra là một hồ sơ nguồn đủ rõ để người làm CDS, SAP Datasphere, BW/4HANA hoặc SAP Analytics Cloud hiểu nguồn đó biểu diễn điều gì, được dùng trong phạm vi nào và phải kiểm tra lại những gì. Không cần triển khai kết nối, tạo bảng, tạo view hay thay đổi phân quyền để hoàn thành bài này.

### Ranh giới thực hành

Toàn bộ tên schema, đối tượng, người dùng, mã chứng từ và số liệu trong ví dụ là **tổng hợp**, không phải bảng chuẩn SAP hoặc dữ liệu của doanh nghiệp. Các câu SQL chỉ là mẫu `SELECT` trên sandbox đào tạo đã được cấp phép rõ ràng. Bài không yêu cầu kết nối hay thực hiện thao tác trên SAP thật. Các số đếm và tổng tiền dưới đây là kết quả kỳ vọng suy từ fixture được công bố; chúng chưa phải bằng chứng đã thực thi SQL hoặc kiểm thử quyền trên một hệ thống HANA.

Nếu một đối tượng, cột hay kỳ dữ liệu chưa có trong phạm vi cho phép, dừng ở việc ghi nhận thiếu bằng chứng và đề nghị người chịu trách nhiệm cung cấp đúng phần được duyệt. Không thử tài khoản khác, đối tượng nền, schema khác hoặc đường truy cập khác để vượt giới hạn.

## 2. Đọc được, được phép dùng và dùng đúng là ba câu hỏi khác nhau

### 2.1. Ba lớp quyết định

| Câu hỏi | Bằng chứng cần có | Điều không thể suy ra chỉ từ bằng chứng đó |
|---|---|---|
| Danh tính hiện tại có đọc được không? | Kết quả đọc trong sandbox đúng vai trò và lát cắt được phép | Không chứng minh dữ liệu đầy đủ cho tất cả công ty hoặc người dùng |
| Có được phép sử dụng nguồn cho mục đích này không? | Phạm vi phê duyệt, chủ dữ liệu, phân loại dữ liệu, đường tiêu thụ | Không chứng minh công thức và mức hạt đã phù hợp |
| Nguồn có biểu diễn đúng chỉ tiêu cần phân tích không? | Hợp đồng dữ liệu, định nghĩa nghiệp vụ, kiểm tra khóa và đối chiếu | Không tự cấp quyền xuất hoặc chia sẻ dữ liệu |

Ví dụ: người khảo sát đọc được một bảng chi tiết nhưng chưa có xác nhận về dấu của chứng từ giảm trừ. Có thể ghi nhận cấu trúc kỹ thuật, nhưng chưa thể gọi tổng một cột là doanh thu thuần. Ngược lại, một view tổng hợp có tổng đúng vẫn có thể không đáp ứng yêu cầu truy ngược tới từng dòng chứng từ.

### 2.2. Phải xác định sản phẩm và đường tiêu thụ trước khi đọc catalog

Một hệ thống SAP S/4HANA chạy trên HANA không đồng nghĩa mọi công cụ phân tích đều nên đọc trực tiếp mọi bảng cơ sở. SAP mô tả Virtual Data Model của S/4HANA bằng CDS views, làm nền tảng cho những cách truy cập như ứng dụng phân tích và API. Vì vậy, khảo sát nguồn phải bao gồm lớp nghiệp vụ được công bố, không chỉ tên vật lý trong cơ sở dữ liệu. Xem [Virtual Data Model and CDS Views in SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6ce8ccef7f49438a9466ec729e2b2612.html).

Ghi rõ ngay đầu hồ sơ:

- Đây là SAP HANA Platform, SAP HANA Cloud hay lớp truy cập được hỗ trợ của SAP S/4HANA?
- Với S/4HANA, edition và release cụ thể là gì? Đối tượng được phát hành cho cách sử dụng nào?
- Đối tượng khảo sát là bảng, SQL view, calculation view, CDS entity hay một sản phẩm dữ liệu đã được cung cấp?
- Công cụ đích sẽ dùng SQL, dịch vụ, kết nối phân tích hay một cơ chế khác đã được chấp nhận?
- Việc trích xuất, mô hình hóa hoặc sao chép xuống nền tảng khác có nằm trong phạm vi đã phê duyệt không?

Đối với S/4HANA Cloud Public Edition, sử dụng các ứng dụng và giao diện mà hệ thống cung cấp cho mục đích tương ứng; không áp dụng bài SQL catalog dưới đây như hướng dẫn truy cập trực tiếp cơ sở dữ liệu của dịch vụ. Tài liệu [View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html) mô tả khả năng tìm CDS views và thông tin liên quan. Việc nhìn thấy một view trong công cụ duyệt không thay thế kiểm tra trạng thái phát hành, khả năng được hỗ trợ và quyền sử dụng cụ thể của view đó.

### 2.3. Bảng và view đều phải chứng minh ý nghĩa

| Đặc điểm | Bảng | View |
|---|---|---|
| Cấu trúc | Lưu dữ liệu hoặc biểu diễn kiểu bảng được hệ thống hỗ trợ | Biểu diễn dữ liệu qua định nghĩa truy vấn hoặc mô hình |
| Điểm phải hỏi | Dữ liệu gốc, bản sao hay ảnh chụp? Ai duy trì? | Có lọc, nối, tính toán hoặc tổng hợp trước không? |
| Rủi ro phân tích | Thiếu quy tắc nghiệp vụ của lớp ứng dụng | Không thấy dòng bị loại, logic phức tạp hoặc khác mức hạt mong đợi |
| Bằng chứng chung | Khóa, ngày, tiền tệ, đơn vị, dấu, phạm vi và thời điểm dữ liệu | Khóa, ngày, tiền tệ, đơn vị, dấu, phạm vi và thời điểm dữ liệu |

Không chọn view chỉ vì tên có chữ `ANALYTICS`, cũng không chọn bảng vì cho rằng dữ liệu vật lý luôn đầy đủ hơn. Lựa chọn đúng phải phù hợp câu hỏi nghiệp vụ và hợp đồng sử dụng nguồn.

## 3. Quy trình khảo sát có điểm dừng

```mermaid
flowchart TD
    A[Nhận câu hỏi phân tích và phạm vi được duyệt] --> B[Xác nhận hệ thống và danh tính đọc]
    B --> C[Đối chiếu danh sách đối tượng được phép]
    C --> D[Đọc metadata đúng đối tượng]
    D --> E[Xác lập mức hạt và ý nghĩa cột]
    E --> F[Đọc lát cắt tổng hợp đã giới hạn]
    F --> G[Kiểm tra khóa tiền tệ ngày và phép nối]
    G --> H{Đủ bằng chứng để dùng?}
    H -->|Có| I[Ghi hồ sơ nguồn và điều kiện sử dụng]
    H -->|Chưa| J[Ghi điểm thiếu và người xác nhận]
    J --> K[Dừng phần chưa được phê duyệt]
```

### Bước 1: Viết câu hỏi nghiệp vụ trước tên đối tượng

Một câu hỏi đủ cụ thể có thể là:

> Trong tháng 11/2026, công ty tổng hợp 1000 có bao nhiêu dòng chứng từ ghi nhận, tổng giá trị có dấu theo từng tiền tệ là bao nhiêu và có truy ngược được về từng dòng hay không?

Câu hỏi này cho biết phải giữ chi tiết dòng, biết ngày ghi nhận, giữ dấu và không gộp tiền tệ. Nếu chỉ hỏi “bảng doanh thu ở đâu?”, rất dễ chọn nguồn đã tổng hợp sai chiều thời gian hoặc không chứa chứng từ giảm trừ.

### Bước 2: Chốt phạm vi trước khi mở dữ liệu

Phiếu cho phép tối thiểu ghi hệ thống, danh tính thực thi, đối tượng, cột, hàng, kỳ, mục đích, nơi lưu bằng chứng và người chịu trách nhiệm. Quyền được xem kết quả trong sandbox không tự cho phép xuất toàn bộ dữ liệu ra tệp hay chia sẻ cho người khác.

Với calculation views có cấu hình kiểm tra tương ứng, analytic privileges có thể giới hạn dữ liệu theo hàng bên cạnh quyền truy cập đối tượng. Do đó, kết quả đọc được gắn với danh tính và cấu hình quyền cụ thể, không phải “toàn bộ sự thật của cơ sở dữ liệu”. Xem [Setting Up the Analytic Model](https://help.sap.com/docs/SAP_HANA_PLATFORM/4505d0bdaf4948449b7f7379d24d0f0d/81b89eaa8f834f999ddfe7131392b394.html). Không suy rằng mọi SQL view hay mọi bảng đều tự có cơ chế lọc hàng này.

### Bước 3: Kiểm tra đúng tên, không dò toàn bộ hệ thống

Dùng danh sách được chủ dữ liệu cung cấp. Tên đầy đủ gồm schema và đối tượng; cần ghi thêm hệ thống vì cùng tên có thể xuất hiện ở nhiều môi trường. Không dùng tìm kiếm không giới hạn để lập danh mục những dữ liệu không thuộc yêu cầu.

Catalog có thể bị lọc theo quyền của người đọc. Một kết quả trống chưa đủ để kết luận đối tượng không tồn tại. Tài liệu [System Privileges (Reference)](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/system-privileges-reference) giải thích `CATALOG READ` cho phép nhìn không bị lọc trong các system views mà người dùng đã có `SELECT`; nó không tự cấp `SELECT` trên mọi system view hay dữ liệu nghiệp vụ. Bài này không yêu cầu xin hoặc cấp quyền đó. Khi metadata không đủ, ghi nhận và nhờ người quản lý cung cấp bản mô tả được phép.

### Bước 4: Lập từ điển cột và phát biểu mức hạt

Phát biểu mức hạt bằng một câu: **“Một dòng biểu diễn…”**. Sau đó liệt kê bộ cột nhận diện duy nhất trong phạm vi và trong lịch sử cần dùng. Một khóa duy nhất trên sáu dòng mẫu không chứng minh khóa đó luôn duy nhất; phải có cả hợp đồng nguồn và kiểm tra trên phạm vi đủ cho mục đích.

Từ điển cần tách **kiểu kỹ thuật** khỏi **ngữ nghĩa nghiệp vụ**. `DECIMAL(15,2)` không tự cho biết đồng tiền; `DATE` không cho biết đó là ngày chứng từ, ngày ghi nhận hay ngày sao chép. Cột tên `AMOUNT` cũng chưa cho biết số âm đã bao gồm giảm trừ hay phải áp dụng quy tắc dấu khác.

### Bước 5: Đọc lát cắt nhỏ và đo bằng kiểm soát

Chọn lát cắt vừa được duyệt vừa đủ chứa tình huống đáng kiểm tra: chứng từ nhiều dòng, giảm trừ, nhiều tiền tệ và một ngoại lệ được công bố. Mẫu có thứ tự giúp đối chiếu, nhưng không phải bằng chứng thống kê cho toàn bộ nguồn.

Trong HANA, `LIMIT` giới hạn số dòng trả về; để kết quả giới hạn có thứ tự có thể dự đoán, dùng `ORDER BY`. Đây là hành vi được mô tả tại [SELECT Statement](https://help.sap.com/docs/SAP_HANA_PLATFORM/42668af650f84f9384a3337bcd373692/20fcf24075191014a89e9dc7b8408b26.html?locale=en-US&state=PRODUCTION&version=2.0.07). Về thực hành vận hành, đừng coi giới hạn dòng trả về là giới hạn thời gian hoặc tài nguyên: nhóm, sắp xếp hay tính view vẫn có thể tốn công trước khi trả kết quả. Trên môi trường thật phải tuân thủ giới hạn do đội vận hành xác định, không tự chạy `COUNT(*)` toàn nguồn chỉ vì đây là truy vấn đọc.

### Bước 6: Kết luận theo bằng chứng

- **Dùng trong phạm vi đã xác nhận:** đủ quyền, ngữ nghĩa và kiểm soát cho đúng mục đích.
- **Dùng có điều kiện:** đã hiểu nguồn nhưng chỉ đáp ứng một phần, phải nêu rõ giới hạn, người chấp nhận và việc còn thiếu.
- **Chưa dùng:** có sai lệch trọng yếu, thiếu điều kiện sử dụng hoặc chưa chứng minh được ý nghĩa của chỉ tiêu.

“Chưa dùng” không có nghĩa nguồn hỏng. Có thể nguồn hoàn toàn đúng cho tổng tháng nhưng không phù hợp yêu cầu truy ngược dòng chứng từ.

## 4. Bộ dữ liệu tổng hợp và hợp đồng khảo sát

### 4.1. Phạm vi được cấp rõ ràng

Giảng viên cung cấp sandbox độc lập, dùng tài khoản tổng hợp `LEARN_ANALYST_1000`. Chỉ được đọc metadata về bốn đối tượng dưới đây và `SELECT` các cột được nêu trong bài. Phạm vi hàng được duyệt là công ty `1000`, năm tài chính `2026`, năm lịch `2026`; nhiệm vụ phân tích thu hẹp vào tháng 11. Không có dữ liệu thật hoặc thông tin nhận dạng cá nhân.

| Đối tượng tổng hợp trong schema `TRAIN_ANALYTICS` | Nội dung được cung cấp | Vai trò khảo sát |
|---|---|---|
| `V_ITEM_APPROVED` | View chi tiết dòng chứng từ, tiền có dấu | Ứng viên chính |
| `T_ITEM_SNAPSHOT_APPROVED` | Bảng ảnh chụp đã chuẩn bị cho cùng dữ liệu | Ứng viên thay thế nếu được xác nhận đầy đủ quy tắc |
| `V_MONTH_APPROVED` | View tổng hợp theo công ty, tháng, tiền tệ | Đối chiếu tổng, không thay thế chi tiết dòng |
| `V_DOC_TEXT_APPROVED` | Text chứng từ theo ngôn ngữ | Khảo sát phép nối bổ sung diễn giải |

Quyền metadata của sandbox chỉ bao gồm các dòng liên quan bốn đối tượng này trong `SYS.TABLES`, `SYS.VIEWS`, `SYS.TABLE_COLUMNS`, `SYS.VIEW_COLUMNS`. Câu SQL catalog bên dưới được đối chiếu với cấu trúc SAP HANA Platform 2.0 SPS 08; trước khi áp dụng vào môi trường được phép khác phải kiểm tra đúng tài liệu phiên bản. Các view có tham số cần hợp đồng tham số và cú pháp riêng; ví dụ này cố ý dùng view không có input parameter.

Không suy ra tên đối tượng chuẩn SAP từ các tên tổng hợp này. Không tạo hay nạp chúng bằng các lệnh trong bài. Nếu sandbox không có đúng đối tượng, quay lại giảng viên thay vì thử bảng tương tự.

### 4.2. Hợp đồng cột của view chi tiết

| Cột | Kiểu trong fixture | Ý nghĩa bắt buộc xác nhận |
|---|---|---|
| `COMPANY_CODE` | `NVARCHAR(4)` | Công ty; giữ dạng chuỗi và số 0 đầu nếu có |
| `FISCAL_YEAR` | `NVARCHAR(4)` | Năm tài chính thuộc bộ nhận diện chứng từ |
| `DOC_ID` | `NVARCHAR(10)` | Số chứng từ, không tự duy nhất xuyên công ty hoặc năm |
| `ITEM_ID` | `NVARCHAR(3)` | Dòng trong chứng từ |
| `POSTING_DATE` | `DATE` | Ngày ghi nhận dùng để chọn tháng trong bài |
| `DOC_TYPE` | `NVARCHAR(6)` | `INV` là ghi nhận dương; `CREDIT` là giảm trừ |
| `AMOUNT_SIGNED` | `DECIMAL(15,2)` | Giá trị tiền đã có dấu, đã được chuẩn hóa theo hợp đồng fixture |
| `CURRENCY` | `NVARCHAR(3)` | Tiền tệ của chính `AMOUNT_SIGNED`; không được thiếu khi tính tổng tiền |

**Mức hạt:** một dòng chứng từ của một công ty trong một năm tài chính. **Khóa nghiệp vụ dự kiến:** `(COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID)`. Fixture chỉ có một nguồn và một cách ghi nhận; không chứa nhiều ledger, phiên bản hoặc hệ thống nguồn. Nếu nguồn thật có các chiều đó, phải xem lại mức hạt và khóa, không sao chép nguyên khóa mẫu.

Số tiền của fixture được ghi đúng đơn vị tiền hiển thị, có hai chữ số thập phân trong kiểu dữ liệu. Không áp dụng giả định này cho cột tiền SAP khác nếu chưa xác nhận quy tắc biểu diễn, currency semantics và logic chuyển đổi tương ứng. `CREDIT` trong fixture là giảm trừ một phần, không phải chứng từ đảo toàn bộ một chứng từ gốc.

### 4.3. Tám dòng đầu vào của view chi tiết

Các mã ngày trong bảng là ngày lịch ISO. `NULL` là giá trị thiếu, không phải chuỗi ký tự `'NULL'`.

| Công ty | Năm TC | Chứng từ | Dòng | Ngày ghi nhận | Loại | Tiền có dấu | Tiền tệ |
|---|---|---|---|---|---|---:|---|
| 1000 | 2026 | 899999 | 001 | 2026-10-31 | INV | 400.00 | VND |
| 1000 | 2026 | 900001 | 001 | 2026-11-03 | INV | 1000.00 | VND |
| 1000 | 2026 | 900001 | 002 | 2026-11-03 | INV | 500.00 | VND |
| 1000 | 2026 | 900002 | 001 | 2026-11-06 | INV | 200.00 | USD |
| 1000 | 2026 | 900003 | 001 | 2026-11-09 | CREDIT | -300.00 | VND |
| 1000 | 2026 | 900004 | 001 | 2026-11-11 | INV | 700.00 | VND |
| 1000 | 2026 | 900005 | 001 | 2026-11-12 | INV | 50.00 | NULL |
| 1000 | 2026 | 900006 | 001 | 2026-12-01 | INV | 900.00 | VND |

Giảng viên cung cấp một báo cáo kiểm soát độc lập từ bộ chứng từ tổng hợp: tháng 11 có **6 dòng, 5 chứng từ**, VND **1900.00**, USD **250.00**. Báo cáo đã được duyệt có kèm xác nhận rằng dòng 900005/001 thuộc USD. Đây là bằng chứng của chủ dữ liệu trong tình huống, không phải lý do để người học tự thay `NULL` bằng USD trong truy vấn.

## 5. Thực hành đọc metadata đúng đối tượng

### 5.1. Xác định table hay view

Trong SAP HANA Platform, `SYS.TABLES` cung cấp thông tin bảng; `SYS.VIEWS` liệt kê views và các thuộc tính tương ứng. Hai catalog này là nguồn metadata kỹ thuật, không phải danh sách nguồn đã được chủ dữ liệu chấp thuận. Xem [TABLES System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/6b94445c94ae495c83a19646e7c3fd56/210197377519101481cfb213f0b84848.html?locale=en-us) và [VIEWS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/2102bf28751910149d0a817a65699956.html).

Mẫu đọc dưới đây chỉ nhắm vào các tên được cấp phép trong sandbox:

```sql
SELECT SCHEMA_NAME, TABLE_NAME, TABLE_TYPE, COMMENTS
FROM SYS.TABLES
WHERE SCHEMA_NAME = 'TRAIN_ANALYTICS'
  AND TABLE_NAME = 'T_ITEM_SNAPSHOT_APPROVED';

SELECT SCHEMA_NAME, VIEW_NAME, VIEW_TYPE, IS_VALID, COMMENTS
FROM SYS.VIEWS
WHERE SCHEMA_NAME = 'TRAIN_ANALYTICS'
  AND VIEW_NAME IN (
    'V_ITEM_APPROVED',
    'V_MONTH_APPROVED',
    'V_DOC_TEXT_APPROVED'
  )
ORDER BY VIEW_NAME;
```

Kết quả kỳ vọng theo cấu hình fixture là một bảng và ba views. Nếu thiếu dòng, có thể sai môi trường, sai tên hoặc metadata không hiển thị với quyền hiện tại. Ghi “chưa xác minh được”, không ghi “đối tượng không tồn tại” khi chưa có xác nhận phù hợp.

Thuộc tính `IS_VALID` giúp nhận diện tính hợp lệ kỹ thuật của view trong catalog; nó không phải chứng nhận công thức kinh doanh đúng, tổng tiền khớp hoặc dữ liệu đã cập nhật. Bài tập không đọc toàn bộ định nghĩa view. Nếu cần hiểu logic phía trong mà chưa được cấp phạm vi, yêu cầu bản mô tả hoặc kết quả xác minh của chủ nguồn.

### 5.2. Đọc danh sách cột

`TABLE_COLUMNS` mô tả cột của bảng, còn `VIEW_COLUMNS` mô tả cột của view. Các thuộc tính như thứ tự, kiểu, độ dài, scale và khả năng nhận `NULL` giúp đối chiếu cấu trúc với hợp đồng. Đọc đúng catalog theo loại đối tượng, không kết luận view thiếu cột chỉ vì tìm trong catalog của bảng. Xem [TABLE_COLUMNS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/2100d33a75191014868bbcd89274199c.html) và [VIEW_COLUMNS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/21028f17751910149faef9996f9e43ea.html).

```sql
SELECT COLUMN_NAME, POSITION, DATA_TYPE_NAME,
       LENGTH, SCALE, IS_NULLABLE, COMMENTS
FROM SYS.VIEW_COLUMNS
WHERE SCHEMA_NAME = 'TRAIN_ANALYTICS'
  AND VIEW_NAME = 'V_ITEM_APPROVED'
ORDER BY POSITION;

SELECT COLUMN_NAME, POSITION, DATA_TYPE_NAME,
       LENGTH, SCALE, IS_NULLABLE, COMMENTS
FROM SYS.TABLE_COLUMNS
WHERE SCHEMA_NAME = 'TRAIN_ANALYTICS'
  AND TABLE_NAME = 'T_ITEM_SNAPSHOT_APPROVED'
ORDER BY POSITION;
```

Câu trả lời cần đi xa hơn việc chép danh sách cột:

- `DOC_ID` và `ITEM_ID` giữ chuỗi; chuyển sang số có thể làm mất định dạng nhận diện.
- `IS_NULLABLE` cho biết khả năng nhận giá trị thiếu ở mức khai báo, không thay thế kiểm tra thực tế và quy tắc nghiệp vụ.
- `AMOUNT_SIGNED` phải đi cùng `CURRENCY` trong mô hình tiêu thụ, bộ kiểm soát và kết quả tổng hợp.
- View có đủ tên cột chưa chứng minh rằng đã giữ đúng chi tiết; phải kiểm tra mức hạt và phép tính phía sau bằng tài liệu được duyệt.
- Nếu ngày thực tế là timestamp thay vì `DATE`, phải xác nhận múi giờ và ranh giới kỳ trước khi lọc. Không ép về ngày theo một múi giờ tự chọn.

Không cần đọc password, định nghĩa che dữ liệu hoặc bảng phân quyền của người khác để hoàn thành hồ sơ cột. Thiếu mô tả nghiệp vụ là một câu hỏi cho chủ dữ liệu, không phải một lý do mở rộng truy cập.

## 6. Ví dụ hoàn chỉnh: kiểm tra lát cắt tháng 11 từ đầu đến cuối

Ví dụ dùng hợp đồng và tám dòng tổng hợp ở mục 4 để chọn nguồn chi tiết, kiểm tra khóa, đối chiếu tiền tệ, dừng khi gặp ngoại lệ rồi kiểm tra lại sau khi chủ fixture sửa dữ liệu. Mục 7 bổ sung kiểm soát phép nối; hồ sơ đã điền ở mục 8 là sản phẩm bàn giao cuối cùng của cùng tình huống, không phải một bộ dữ liệu khác.

### 6.1. Đọc mẫu có thứ tự và giữ bộ lọc đầy đủ

```sql
SELECT COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID,
       POSTING_DATE, DOC_TYPE, AMOUNT_SIGNED, CURRENCY
FROM "TRAIN_ANALYTICS"."V_ITEM_APPROVED"
WHERE COMPANY_CODE = '1000'
  AND FISCAL_YEAR = '2026'
  AND POSTING_DATE >= DATE '2026-11-01'
  AND POSTING_DATE <  DATE '2026-12-01'
ORDER BY COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID
LIMIT 20;
```

Fixture trả về sáu dòng tháng 11 trong bảng đầu vào. Không có dòng 31/10 hoặc 01/12. Khoảng nửa mở `[đầu tháng, đầu tháng sau)` thể hiện rõ ranh giới; trong ví dụ cột là `DATE`, không có giờ. Giữ cả năm tài chính theo phạm vi bài; không suy rằng mọi năm tài chính luôn trùng năm lịch.

**Quyết định thiết kế 1:** chọn `POSTING_DATE` vì câu hỏi hỏi tháng ghi nhận, không chọn ngày tải dữ liệu vì nó sẵn có hơn. Nếu báo cáo kiểm soát dùng ngày chứng từ khác, phải thống nhất lại trước khi so tổng.

**Quyết định thiết kế 2:** giữ `AMOUNT_SIGNED`, không lấy trị tuyệt đối. Dòng `CREDIT -300.00` giảm tổng VND. Nếu bỏ dấu âm, tổng sẽ thành 2500.00 VND thay vì 1900.00 VND; sai lệch là 600.00 VND.

### 6.2. Kiểm tra số dòng, giá trị thiếu và khóa đầy đủ

```sql
SELECT COUNT(*) AS ROW_COUNT,
       SUM(CASE WHEN COMPANY_CODE IS NULL
                     OR FISCAL_YEAR IS NULL
                     OR DOC_ID IS NULL
                     OR ITEM_ID IS NULL
                THEN 1 ELSE 0 END) AS NULL_KEY_ROWS,
       SUM(CASE WHEN AMOUNT_SIGNED IS NULL
                THEN 1 ELSE 0 END) AS NULL_AMOUNT_ROWS,
       SUM(CASE WHEN CURRENCY IS NULL OR TRIM(CURRENCY) = ''
                THEN 1 ELSE 0 END) AS MISSING_CURRENCY_ROWS
FROM "TRAIN_ANALYTICS"."V_ITEM_APPROVED"
WHERE COMPANY_CODE = '1000'
  AND FISCAL_YEAR = '2026'
  AND POSTING_DATE >= DATE '2026-11-01'
  AND POSTING_DATE <  DATE '2026-12-01';

SELECT COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID,
       COUNT(*) AS OCCURRENCES
FROM "TRAIN_ANALYTICS"."V_ITEM_APPROVED"
WHERE COMPANY_CODE = '1000'
  AND FISCAL_YEAR = '2026'
  AND POSTING_DATE >= DATE '2026-11-01'
  AND POSTING_DATE <  DATE '2026-12-01'
GROUP BY COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID
HAVING COUNT(*) > 1;
```

Kết quả kỳ vọng ban đầu: `ROW_COUNT=6`, `NULL_KEY_ROWS=0`, `NULL_AMOUNT_ROWS=0`, `MISSING_CURRENCY_ROWS=1`; truy vấn trùng bộ khóa trả về **0 dòng**. Trong một lát cắt rỗng, các tổng `SUM` có thể là `NULL`, vì vậy phải đọc `ROW_COUNT` trước, không diễn giải kết quả rỗng như đã vượt qua mọi kiểm tra.

Số chứng từ được đếm theo bộ `(COMPANY_CODE, FISCAL_YEAR, DOC_ID)`, không đếm số dòng. Có thể nhóm theo ba cột đó và đếm số nhóm; kết quả ở đây là **5**. Chứng từ 900001 có hai dòng là hợp lệ. Nếu dùng riêng `DOC_ID` làm khóa của view chi tiết, người khảo sát sẽ nhầm một quan hệ bình thường thành trùng dữ liệu hoặc làm mất một dòng khi khử trùng.

Kiểm tra tính duy nhất bằng `GROUP BY` theo từng cột rõ ràng tốt hơn ghép khóa tùy tiện thành chuỗi: phép ghép có thể gây va chạm, mất thông tin `NULL` hoặc làm sai định dạng. Nhưng ngay cả kiểm tra đúng cũng chỉ chứng minh trên lát cắt đã đọc, không tạo ra ràng buộc khóa mới cho nguồn.

### 6.3. Đối chiếu theo tiền tệ, không tạo một tổng vô nghĩa

```sql
SELECT CURRENCY, COUNT(*) AS ROW_COUNT,
       SUM(AMOUNT_SIGNED) AS AMOUNT_TOTAL
FROM "TRAIN_ANALYTICS"."V_ITEM_APPROVED"
WHERE COMPANY_CODE = '1000'
  AND FISCAL_YEAR = '2026'
  AND POSTING_DATE >= DATE '2026-11-01'
  AND POSTING_DATE <  DATE '2026-12-01'
GROUP BY CURRENCY
ORDER BY CURRENCY;
```

| Nhóm tiền tệ trước xử lý ngoại lệ | Số dòng | Tổng tiền có dấu | Cách diễn giải |
|---|---:|---:|---|
| VND | 4 | 1900.00 | Khớp kiểm soát VND |
| USD | 1 | 200.00 | Thiếu 50.00 so với kiểm soát USD |
| NULL | 1 | 50.00 | Khoản tiền chưa đủ thông tin để tổng hợp theo tiền tệ |

Không cộng 1900.00 VND, 200.00 USD và 50.00 chưa rõ tiền tệ thành một “tổng doanh thu”. Bài không cung cấp tỷ giá, ngày quy đổi hay loại tỷ giá, nên cũng không có cơ sở trình bày một tổng quy đổi.

**Quyết định thiết kế 3:** không dùng `COALESCE(CURRENCY, 'VND')`, không bỏ dòng thiếu tiền tệ và không thay bằng USD trong lớp báo cáo. Những cách này làm biến mất tín hiệu lỗi hoặc biến giả định thành dữ liệu. Ghi hồ sơ ngoại lệ: khóa dòng, trường thiếu, ảnh hưởng tới chỉ tiêu, bằng chứng và người chịu trách nhiệm xử lý.

### 6.4. Ngoại lệ có chủ sở hữu và kết quả xác minh

Trạng thái ban đầu là **chưa dùng để công bố tổng tháng đầy đủ theo tiền tệ**, dù phần VND đã khớp. Sáu dòng vẫn được ghi nhận trong kiểm soát; không loại dòng lỗi để tạo cảm giác báo cáo đã đủ.

Trong diễn biến tổng hợp của bài, giảng viên đóng vai chủ dữ liệu xác nhận lỗi ánh xạ `CURRENCY` ở dòng 900005/001 và cung cấp bản fixture đã sửa tại nguồn: USD. Người học chỉ chạy lại các truy vấn đọc được duyệt; không thực hiện lệnh cập nhật. Kết quả mới phải là:

- Sáu dòng, năm chứng từ; bộ khóa đầy đủ vẫn không trùng.
- Không còn dòng thiếu số tiền hoặc tiền tệ.
- VND: bốn dòng, tổng `1000 + 500 - 300 + 700 = 1900.00`.
- USD: hai dòng, tổng `200 + 50 = 250.00`.
- Chênh lệch với báo cáo kiểm soát: `0.00` cho từng tiền tệ.

Đây là hai trạng thái liên tiếp của cùng tình huống, **không phải hai bộ dữ liệu để cộng dồn**. Không gọi bài kiểm tra thành công nếu chỉ thấy tổng USD khớp mà số dòng giảm từ sáu còn năm.

### 6.5. Khảo sát view tổng hợp trước khi quyết định dùng

Hợp đồng `V_MONTH_APPROVED` có mức hạt công ty, tháng ghi nhận và tiền tệ. Sau khi fixture được sửa, hai dòng tháng 11 là VND 1900.00 và USD 250.00. View này phù hợp để đối chiếu tổng cùng phạm vi, nhưng không có `DOC_ID` và `ITEM_ID`, nên không đáp ứng yêu cầu truy ngược từng dòng chứng từ.

**Quyết định thiết kế 4:** chọn `V_ITEM_APPROVED` cho bước mô hình hóa chi tiết; dùng view tháng như một kiểm soát bổ sung. Hai view cùng nguồn logic không tự tạo thành hai bằng chứng độc lập. Báo cáo kiểm soát từ bộ chứng từ tổng hợp ở mục 4 mới là đối chứng độc lập đã cung cấp trong tình huống.

Không suy rằng tổng của view tháng luôn bằng tổng nguồn chi tiết ngoài tháng 11: phạm vi chứng minh của bài chỉ là công ty 1000, năm tài chính 2026 và tháng ghi nhận 11/2026 dưới danh tính được cấp.

## 7. Khảo sát quan hệ nối trước khi bổ sung text

Một nguồn chi tiết đúng vẫn có thể tạo báo cáo sai sau khi nối với bảng hoặc view diễn giải. Cần kiểm tra **mức hạt của cả hai phía**, không chỉ tên cột giống nhau.

### 7.1. Dữ liệu text tổng hợp

`V_DOC_TEXT_APPROVED` được duyệt đọc các cột `COMPANY_CODE`, `FISCAL_YEAR`, `DOC_ID`, `LANGUAGE`, `DOC_TEXT`. Trong tháng khảo sát, fixture có sáu dòng text:

| Công ty | Năm TC | Chứng từ | Ngôn ngữ | Diễn giải tổng hợp |
|---|---|---|---|---|
| 1000 | 2026 | 900001 | vi | Bán hàng A |
| 1000 | 2026 | 900001 | en | Sale A |
| 1000 | 2026 | 900002 | vi | Bán hàng B |
| 1000 | 2026 | 900003 | vi | Giảm trừ A |
| 1000 | 2026 | 900004 | vi | Bán hàng C |
| 1000 | 2026 | 900005 | vi | Bán hàng D |

Khóa được chủ fixture xác nhận là `(COMPANY_CODE, FISCAL_YEAR, DOC_ID, LANGUAGE)`. Sau khi chọn `LANGUAGE='vi'`, quan hệ mong đợi từ dòng chứng từ sang text là **nhiều-một**, tối đa một text cho mỗi dòng. Phải kiểm tra tính duy nhất phía text, không chỉ ghi cardinality mong muốn trên sơ đồ.

```sql
SELECT COMPANY_CODE, FISCAL_YEAR, DOC_ID, LANGUAGE,
       COUNT(*) AS OCCURRENCES
FROM "TRAIN_ANALYTICS"."V_DOC_TEXT_APPROVED"
WHERE COMPANY_CODE = '1000'
  AND FISCAL_YEAR = '2026'
  AND LANGUAGE = 'vi'
  AND DOC_ID IN ('900001', '900002', '900003', '900004', '900005')
GROUP BY COMPANY_CODE, FISCAL_YEAR, DOC_ID, LANGUAGE
HAVING COUNT(*) > 1;
```

Fixture kỳ vọng không có nhóm trùng. Danh sách chứng từ là danh sách tổng hợp đã được cho phép, không được thay bằng một phạm vi đọc mới ngoài hợp đồng.

### 7.2. Phép nối đọc được duyệt

```sql
SELECT i.COMPANY_CODE, i.FISCAL_YEAR, i.DOC_ID, i.ITEM_ID,
       i.POSTING_DATE, i.AMOUNT_SIGNED, i.CURRENCY, t.DOC_TEXT
FROM "TRAIN_ANALYTICS"."V_ITEM_APPROVED" i
LEFT JOIN "TRAIN_ANALYTICS"."V_DOC_TEXT_APPROVED" t
  ON t.COMPANY_CODE = i.COMPANY_CODE
 AND t.FISCAL_YEAR = i.FISCAL_YEAR
 AND t.DOC_ID = i.DOC_ID
 AND t.LANGUAGE = 'vi'
WHERE i.COMPANY_CODE = '1000'
  AND i.FISCAL_YEAR = '2026'
  AND i.POSTING_DATE >= DATE '2026-11-01'
  AND i.POSTING_DATE <  DATE '2026-12-01'
ORDER BY i.COMPANY_CODE, i.FISCAL_YEAR, i.DOC_ID, i.ITEM_ID
LIMIT 20;
```

`LEFT JOIN` được chọn vì text chỉ bổ sung diễn giải, không quyết định một giao dịch có tồn tại hay không. Điều kiện ngôn ngữ ở `ON` giữ lại dòng giao dịch nếu thiếu text. Nếu chuyển điều kiện đó sang `WHERE`, các dòng không khớp text có thể bị loại, làm thay đổi tập giao dịch cần kiểm soát.

Trong fixture đã sửa, phép nối đúng vẫn có **6 dòng**, VND **1900.00**, USD **250.00**. Cần so cả số dòng, bộ khóa và tổng theo tiền tệ trước/sau nối. Số dòng giữ nguyên một mình chưa đủ vì phép nối sai có thể vừa làm mất một số dòng vừa nhân những dòng khác.

**Nếu bỏ điều kiện ngôn ngữ:** hai dòng của chứng từ 900001 đều khớp hai text, tạo bốn dòng thay vì hai. Toàn bộ kết quả thành **8 dòng**; VND tăng thêm `1000 + 500 = 1500.00`, thành **3400.00**; USD vẫn **250.00**. Tổng USD không đổi không chứng minh phép nối đúng.

Không sửa hậu quả bằng `DISTINCT` trên kết quả cuối. Cách đó có thể xóa hai giao dịch hợp lệ có cùng giá trị hoặc che một lỗi mức hạt. Phải sửa điều kiện nối, bổ sung chiều ngôn ngữ hoặc dùng quy tắc chọn bản ghi đã được chủ dữ liệu xác nhận. Nếu text có hiệu lực theo thời gian, cần thêm hợp đồng hiệu lực và kiểm tra khoảng chồng lấn; fixture này không có dữ liệu hiệu lực theo thời gian.

## 8. Hồ sơ nguồn và quyết định bàn giao

Một hồ sơ tốt đủ ngắn để đọc lại, nhưng đủ cụ thể để tái lập. Không lưu bí mật đăng nhập hay toàn bộ dữ liệu ngoài phạm vi. Bằng chứng có thể là kết quả kiểm soát tổng hợp và các khóa tổng hợp của fixture, không cần xuất bản sao đầy đủ nguồn thật.

### 8.1. Mẫu hồ sơ đã điền cho tình huống

| Trường hồ sơ | Giá trị của tình huống tổng hợp |
|---|---|
| Mục đích | Tổng tháng theo tiền tệ và truy ngược dòng chứng từ |
| Môi trường | Sandbox đào tạo HANA; không phải SAP vận hành |
| Đối tượng chính | `TRAIN_ANALYTICS.V_ITEM_APPROVED`, view không tham số |
| Danh tính khảo sát | `LEARN_ANALYST_1000`, quyền đọc fixture đã nêu |
| Phạm vi chứng minh | Công ty 1000; năm TC 2026; ngày ghi nhận từ 01/11 tới trước 01/12/2026 |
| Mức hạt | Một dòng chứng từ trong công ty và năm tài chính |
| Khóa được xác nhận | Công ty, năm TC, chứng từ, dòng |
| Chỉ tiêu | `AMOUNT_SIGNED` theo `CURRENCY`; giữ dấu nguồn đã chuẩn hóa |
| Ngoại lệ ban đầu | Một dòng thiếu tiền tệ; chưa đủ điều kiện công bố tổng tháng |
| Xử lý trong fixture | Chủ dữ liệu sửa ánh xạ tại nguồn và cung cấp lại fixture; không sửa bằng truy vấn báo cáo |
| Kiểm soát sau sửa | 6 dòng; 5 chứng từ; 0 trùng khóa; 0 thiếu tiền/tiền tệ; VND 1900.00; USD 250.00 |
| Nối text | `LEFT JOIN` đủ khóa chứng từ, ngôn ngữ vi; không đổi dòng và tổng |
| Độ mới | Ảnh chụp đào tạo cố định do giảng viên cung cấp; không chứng minh cập nhật thời gian thực |
| Nguồn đối chiếu | Báo cáo kiểm soát độc lập từ chứng từ tổng hợp cùng phạm vi |
| Quyết định | Dùng cho bài mô hình hóa tiếp theo trong đúng sandbox và phạm vi đã kiểm chứng |
| Giới hạn | Chưa chứng minh kỳ khác, công ty khác, đường trích xuất hay quyền người dùng ở công cụ đích |

Không ghi một mốc tải hoặc một phiên bản nguồn nếu chưa được cung cấp. Trong môi trường công việc, phải bổ sung thời điểm chụp, thời điểm kiểm tra, phiên bản định nghĩa và chủ sở hữu thực tế trước khi dùng hồ sơ như bằng chứng vận hành. Không dùng ngày tạo view làm đại diện cho thời điểm dữ liệu được cập nhật.

### 8.2. Những việc cần xác nhận khi chuyển nền tảng

Hồ sơ nguồn hỗ trợ chứ không thay thế thiết kế tích hợp:

- Với CDS hoặc một giao diện S/4HANA được phát hành, đối chiếu ý nghĩa và khả năng sử dụng được hỗ trợ của chính đối tượng dự định tiêu thụ.
- Với SAP Datasphere hoặc BW/4HANA, xác nhận đường lấy dữ liệu, cột được đưa sang, quy tắc làm mới và cách giữ đầy đủ khóa.
- Với SAP Business Data Cloud, xác nhận hợp đồng sản phẩm dữ liệu thực tế được cung cấp; không giả định một view HANA bất kỳ tự trở thành sản phẩm dữ liệu được quản trị.
- Với SAP Analytics Cloud, xác nhận đường kết nối và danh tính hiệu lực ở nguồn. Mẫu đọc đúng bằng người khảo sát không chứng minh mọi người xem báo cáo đều được thấy cùng phạm vi.

Đó là các điểm bàn giao phải kiểm chứng trong dự án cụ thể, không phải cam kết rằng bốn nền tảng đều hỗ trợ trực tiếp cùng một đối tượng. Không thiết lập kết nối hoặc sao chép dữ liệu chỉ để hoàn thành bài khảo sát.

## 9. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả đối với bài toán | Cách xử lý đúng |
|---|---|---|
| Có `SELECT` nên coi như được phép xuất toàn nguồn | Vượt mục đích, hàng hoặc nơi lưu được duyệt | Đọc lại phạm vi phê duyệt; chỉ giữ bằng chứng cần thiết |
| Catalog trống nên tuyên bố không tồn tại | Loại nhầm nguồn do quyền hiển thị hoặc sai môi trường | Ghi chưa xác minh; xác nhận tên và metadata với chủ nguồn |
| View có `IS_VALID` nên kết luận nghiệp vụ đúng | Bỏ qua tổng sai, thiếu kỳ hoặc thiếu tiền tệ | Tách kiểm tra kỹ thuật khỏi kiểm soát nghiệp vụ |
| Dùng `DOC_ID` làm khóa chi tiết | Đếm sai, khử nhầm dòng hoặc nối sai | Giữ đủ công ty, năm và dòng cùng các chiều nguồn yêu cầu |
| Đếm `DOC_ID` rồi gọi đó là số chứng từ | Đếm chứng từ nhiều dòng nhiều lần | Đếm nhóm bộ khóa chứng từ, tách khỏi số dòng |
| Cộng tất cả tiền tệ hoặc tự mặc định tiền tệ thiếu | Tạo chỉ tiêu không có nghĩa hoặc che lỗi nguồn | Nhóm tiền tệ; xử lý ngoại lệ có xác nhận |
| Lấy trị tuyệt đối để số tiền “đẹp” | Dòng giảm trừ làm tăng tổng | Theo hợp đồng dấu; kiểm soát riêng loại chứng từ |
| Dùng ngày tải thay ngày ghi nhận | Báo cáo lệch kỳ dù tổng toàn năm có vẻ đúng | Chọn cột ngày theo câu hỏi; thống nhất ranh giới kỳ |
| Bỏ ngôn ngữ khi nối text | Nhân dòng và nhân giá trị giao dịch | Kiểm tra khóa phía text, lọc ngôn ngữ và so trước/sau nối |
| Thêm `DISTINCT` để chữa nhân dòng | Che logic nối sai, có thể xóa giao dịch hợp lệ | Sửa mức hạt và điều kiện nối gốc |
| Thấy sáu dòng mẫu đúng nên tuyên bố nguồn luôn đúng | Mở rộng kết luận ngoài phạm vi kiểm tra | Ghi rõ lát cắt, giới hạn và điều kiện phải kiểm tra lại |
| Đối chiếu hai view cùng logic như hai nguồn độc lập | Có thể cùng bỏ sót một chứng từ | Bổ sung kiểm soát độc lập cùng kỳ và cùng định nghĩa |

## 10. Bài thực hành

Chỉ sử dụng dữ kiện tổng hợp của bài. Không cần quyền hệ thống thật. Hãy viết câu trả lời trước khi mở phần đáp án.

### Bài 1: Chọn nguồn và phát biểu mức hạt

Một nhóm muốn tổng tháng theo tiền tệ và truy ngược từng dòng. Có `V_ITEM_APPROVED`, `V_MONTH_APPROVED` và bảng ảnh chụp đã được duyệt. Chọn nguồn chính, nêu mức hạt, khóa và hai bằng chứng còn phải có trước khi dùng một bảng ảnh chụp thay view.

### Bài 2: Tính kiểm soát và xử lý ngoại lệ

Dùng trạng thái ban đầu của bảng tám dòng. Xác định số dòng tháng 11, số chứng từ, tổng theo từng nhóm tiền tệ và vấn đề khiến chưa thể công bố tổng tháng đầy đủ. Có được gán USD cho dòng thiếu chỉ vì báo cáo kiểm soát chênh 50.00 USD không? Giải thích.

### Bài 3: Phát hiện lỗi dấu và lỗi kỳ

Sau khi chủ fixture đã sửa tiền tệ, một người lấy trị tuyệt đối tất cả số tiền. Người khác bỏ điều kiện ngày nhưng vẫn giữ công ty và năm TC. Tính tổng VND của từng cách sai, so với 1900.00 đúng của tháng 11. Không gộp hai cách sai thành một kết quả.

### Bài 4: Kiểm chứng phép nối text

Sau khi fixture đã sửa, nối sáu dòng tháng 11 với bảng text nhưng không lọc ngôn ngữ. Tính số dòng, tổng VND và USD. Nêu điều kiện sửa và ba kiểm soát phải giữ sau khi sửa. Nếu một chứng từ chưa có text tiếng Việt, có nên bỏ dòng giao dịch đó không?

### Bài 5: Viết kết luận có giới hạn

Giả sử metadata đúng, kiểm soát tháng 11 sau sửa đều khớp, nhưng chưa có thông tin làm mới hoặc quyền của danh tính công cụ đích. Viết kết luận 3–5 câu, không nói nguồn “sẵn sàng cho mọi báo cáo”. Nêu rõ việc nào được làm tiếp và việc nào còn phải xác nhận.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** Chọn `V_ITEM_APPROVED` cho nguồn chính vì cần truy về dòng. Mức hạt là một dòng chứng từ trong công ty và năm TC; khóa dự kiến gồm công ty, năm TC, chứng từ, dòng. `V_MONTH_APPROVED` không có chi tiết để truy ngược. Trước khi thay bằng bảng ảnh chụp, tối thiểu cần hợp đồng về dấu/tiền tệ/phạm vi lọc tương đương và bằng chứng về thời điểm, độ đầy đủ của ảnh chụp. Quyền đọc bảng không thay những xác nhận này. Các điều kiện khác của đường tiêu thụ vẫn phải được đáp ứng.

**Bài 2.** Sáu dòng, năm chứng từ. VND có bốn dòng, 1900.00; USD có một dòng, 200.00; tiền tệ thiếu có một dòng, 50.00. Ngoại lệ thiếu tiền tệ làm tổng USD chưa đủ và khoản 50.00 chưa có nhóm tiền tệ hợp lệ. Chênh lệch với kiểm soát là tín hiệu cần kiểm tra, không phải bằng chứng duy nhất để tự sửa. Trong tình huống, chỉ sau xác nhận của chủ dữ liệu và fixture sửa tại nguồn mới kiểm tra lại thành USD 250.00, không thiếu dòng hay nhân dòng.

**Bài 3.** Lấy trị tuyệt đối: VND `1000 + 500 + 300 + 700 = 2500.00`, cao hơn 600.00. Bỏ điều kiện ngày nhưng giữ dấu đúng: thêm 400.00 của 31/10 và 900.00 của 01/12, VND `1900 + 400 + 900 = 3200.00`, cao hơn 1300.00. Đây là hai cách sai độc lập. USD sau sửa vẫn 250.00 trong cả hai cách vì hai dòng USD đều dương và thuộc tháng 11; USD khớp không chứng minh toàn báo cáo đúng.

**Bài 4.** Kết quả sai có tám dòng: hai dòng của 900001 mỗi dòng xuất hiện hai lần, bốn dòng còn lại xuất hiện một lần. VND 3400.00 và USD 250.00. Sửa bằng đủ khóa chứng từ và `t.LANGUAGE='vi'` trong `ON` của `LEFT JOIN`, sau khi xác nhận text duy nhất theo bộ khóa có ngôn ngữ. Sau sửa cần sáu dòng, bộ khóa dòng không trùng và tổng từng tiền tệ giữ nguyên 1900.00/250.00. Có thể kiểm soát thêm số text không khớp. Thiếu text không phải lý do bỏ giao dịch; giữ giao dịch với diễn giải thiếu và ghi ngoại lệ phù hợp.

**Bài 5.** Một kết luận đạt yêu cầu: “View phù hợp cho bài mô hình hóa chi tiết trong sandbox với công ty 1000, năm TC 2026 và tháng ghi nhận 11/2026 sau khi chủ dữ liệu sửa ngoại lệ tiền tệ. Kiểm soát sáu dòng, năm chứng từ và tổng theo tiền tệ khớp báo cáo độc lập; phép nối text không đổi khóa hoặc tổng. Chưa có cơ sở mở rộng kết luận sang kỳ khác hoặc công cụ đích. Trước sử dụng vận hành, cần xác nhận độ mới, đường tiêu thụ và phạm vi quyền của danh tính chạy thực tế.” Không tự thiết lập kết nối để khắc phục phần thiếu.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao nhìn thấy một view trong catalog không chứng minh đó là nguồn đã được chấp thuận cho phân tích?
2. Kết quả catalog trống cho phép kết luận những gì và chưa cho phép kết luận gì?
3. Khác biệt giữa mức hạt của `V_ITEM_APPROVED` và `V_MONTH_APPROVED` là gì?
4. Vì sao `DOC_ID=900001` xuất hiện hai lần không phải lỗi trùng khóa trong fixture?
5. `LIMIT 20` có chứng minh truy vấn chỉ đọc hoặc xử lý đúng 20 dòng bên trong không?
6. Vì sao tổng theo tiền tệ khớp mà vẫn phải kiểm tra số dòng và bộ khóa?
7. Nếu đổi tài khoản thực thi, có thể dùng nguyên kết quả xác nhận phạm vi dữ liệu trước đó không?
8. Điều gì khiến view tháng không phải là đối chứng độc lập chỉ vì nó là một đối tượng khác?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Catalog là metadata kỹ thuật trong phạm vi nhìn thấy. Cần thêm phê duyệt mục đích, hợp đồng sử dụng được hỗ trợ, ngữ nghĩa và đối chiếu.
2. Có thể nói danh tính hiện tại chưa nhìn thấy dòng metadata theo điều kiện đã dùng. Chưa thể khẳng định đối tượng không tồn tại; cần loại trừ sai tên, sai môi trường và giới hạn quyền bằng con đường xác nhận hợp lệ.
3. View chi tiết có một dòng cho mỗi dòng chứng từ. View tháng có một dòng cho công ty, tháng và tiền tệ, không giữ dòng chứng từ.
4. Hai bản ghi có `ITEM_ID` khác nhau, 001 và 002. Khóa đầy đủ của nguồn chi tiết chứa cột dòng cùng công ty, năm và chứng từ.
5. Không. Giới hạn áp dụng số dòng trả về; không phải cam kết tài nguyên hay lượng dữ liệu được xử lý bên trong. Phải tuân thủ phạm vi và ngân sách truy vấn được duyệt.
6. Lỗi có thể bù trừ giữa dòng thiếu và dòng thừa; tổng khớp có thể che cả lỗi khóa và sai thành phần. Trong ví dụ bỏ ngôn ngữ, riêng tổng USD vẫn khớp dù phép nối sai.
7. Không tự suy ra được. Phạm vi hiệu lực có thể khác; cần xác nhận bằng danh tính và đường tiêu thụ tương ứng theo phê duyệt.
8. Hai đối tượng có thể chia sẻ cùng dữ liệu nền và quy tắc sai. Cần biết dòng dõi dữ liệu và có kiểm soát độc lập, không đếm số tên view như số bằng chứng độc lập.

</details>

## 12. Checklist nghiệm thu hồ sơ nguồn

- [ ] Câu hỏi phân tích, kỳ, công ty và khả năng truy ngược đã được viết rõ.
- [ ] Hệ thống, sản phẩm, edition/release và đường tiêu thụ dự kiến được xác nhận trong phạm vi nhiệm vụ.
- [ ] Chỉ đọc các đối tượng, cột và hàng đã được cho phép; không mở rộng truy cập khi thiếu metadata.
- [ ] Ghi đúng schema, tên và loại đối tượng; không lẫn tên logic với giả định về bảng vật lý.
- [ ] Có từ điển cột tách kiểu dữ liệu khỏi ý nghĩa nghiệp vụ.
- [ ] Có phát biểu mức hạt và bộ khóa; kiểm tra thiếu/trùng khóa trên lát cắt phù hợp.
- [ ] Tiền đi cùng tiền tệ, lượng đi cùng đơn vị nếu có; không tự quy đổi hoặc gán mặc định.
- [ ] Đã xác nhận quy tắc dấu và cột ngày dùng để chọn kỳ.
- [ ] Bộ lọc, danh tính thực thi và trạng thái dữ liệu của kết quả kiểm tra được ghi rõ.
- [ ] Ngoại lệ có ảnh hưởng, chủ sở hữu, bằng chứng xử lý và kết quả chạy lại.
- [ ] Các phép nối có kiểm tra khóa phía tra cứu, số dòng và tổng theo tiền tệ trước/sau.
- [ ] Đối chiếu cùng định nghĩa, cùng kỳ và cùng phạm vi; phân biệt kiểm soát cùng nguồn với đối chứng độc lập.
- [ ] Kết luận nêu được dùng cho việc gì, trong giới hạn nào và điều gì chưa chứng minh.
- [ ] Không đưa dữ liệu hoặc thông tin đăng nhập ra ngoài nơi lưu được cho phép.

**Kết luận:** Khảo sát nguồn không kết thúc ở “chạy được SELECT”. Nó kết thúc khi có thể giải thích một dòng là gì, tổng nào có nghĩa, giới hạn nào phải giữ và bằng chứng nào cho phép đưa nguồn vào bước phân tích tiếp theo.

## 13. Tài liệu tham khảo

Các liên kết dưới đây hỗ trợ kiểm tra khái niệm và cấu trúc catalog, không chứng nhận quyền truy cập vào một hệ thống cụ thể. Với tài liệu sản phẩm có bộ chọn phiên bản, chọn đúng phiên bản của môi trường được phép khảo sát; không coi bản mới nhất là hợp đồng của mọi hệ thống cũ.

1. [SAP HANA Platform: TABLES System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/6b94445c94ae495c83a19646e7c3fd56/210197377519101481cfb213f0b84848.html?locale=en-us) — đối chiếu metadata cấp bảng.
2. [SAP HANA Platform: VIEWS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/2102bf28751910149d0a817a65699956.html) — đối chiếu metadata cấp view.
3. [SAP HANA Platform: TABLE_COLUMNS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/2100d33a75191014868bbcd89274199c.html) — tra cấu trúc cột bảng.
4. [SAP HANA Platform: VIEW_COLUMNS System View](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/21028f17751910149faef9996f9e43ea.html) — tra cấu trúc cột view.
5. [SAP HANA Cloud: System Privileges (Reference)](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-security-guide/system-privileges-reference) — phân biệt quyền xem metadata với quyền đọc dữ liệu.
6. [SAP HANA Platform: Setting Up the Analytic Model](https://help.sap.com/docs/SAP_HANA_PLATFORM/4505d0bdaf4948449b7f7379d24d0f0d/81b89eaa8f834f999ddfe7131392b394.html) — bối cảnh calculation views và phân quyền phân tích theo hàng.
7. [SAP HANA Platform: SELECT Statement](https://help.sap.com/docs/SAP_HANA_PLATFORM/42668af650f84f9384a3337bcd373692/20fcf24075191014a89e9dc7b8408b26.html?locale=en-US&state=PRODUCTION&version=2.0.07) — tra `ORDER BY`, `LIMIT` và cú pháp truy vấn theo phiên bản.
8. [SAP S/4HANA: Virtual Data Model and CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6ce8ccef7f49438a9466ec729e2b2612.html) — hiểu lớp truy cập có ngữ nghĩa nghiệp vụ.
9. [SAP S/4HANA Cloud Public Edition: View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html) — tra CDS views trong phạm vi ứng dụng và phiên bản tương ứng.
