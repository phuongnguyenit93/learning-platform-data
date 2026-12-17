# Mapping nguồn đích cùng phiên bản được phê duyệt

## 1. Vai trò của mapping trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, di chuyển dữ liệu là một luồng công việc quan trọng từ khảo sát hệ thống cũ, fit-gap, thiết kế dữ liệu, tích hợp, kiểm thử đến cutover và nghiệm thu. Trước khi nạp dữ liệu vào ERP mới, dự án phải xác định dữ liệu ở hệ thống nguồn có ý nghĩa gì, sẽ được lưu ở đối tượng/trường nào trong hệ thống đích, cần chuyển đổi ra sao và ai có quyền xác nhận kết quả.

**Mapping nguồn–đích (source-to-target mapping)** là đặc tả liên kết dữ liệu nguồn với cấu trúc và ý nghĩa dữ liệu đích. Mapping không chỉ là ghép tên cột. Nó phải làm rõ:

- Bản ghi và trường nguồn lấy từ đâu, thuộc phạm vi nào, có ý nghĩa gì.
- Trường/đối tượng đích nào sẽ nhận dữ liệu và quy tắc nghiệp vụ của nó.
- Chuyển đổi, chuẩn hóa, ghép/tách, tra cứu mã và tính toán nào được áp dụng.
- Xử lý ra sao khi dữ liệu thiếu, trùng, sai định dạng hoặc không có mã tương ứng.
- Phiên bản mapping nào đã được kiểm tra và ai đã phê duyệt để dùng cho từng đợt nạp.

Nếu mapping không rõ hoặc dùng sai phiên bản, dữ liệu có thể nạp thành công về mặt kỹ thuật nhưng sai nghĩa nghiệp vụ: nhà cung cấp bị gán nhầm điều khoản thanh toán, hàng hóa có sai đơn vị tính, PO mở bị ghi nhận như giao dịch mới hoặc số dư bị quy đổi sai.

**Mục tiêu:** mỗi lần migration phải sử dụng đúng mapping đã được phê duyệt cho đúng phạm vi, môi trường, dataset và phiên bản ERP; kết quả phải truy vết được từ dữ liệu nguồn tới dữ liệu đích và bằng chứng đối soát.

## 2. Phân biệt mapping, transformation và crosswalk

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Source-to-target mapping** | Quy định trường/đối tượng nguồn tương ứng với trường/đối tượng đích và cách chuyển. | OLD_VENDOR.VENDOR_NO → Supplier.supplier_code. |
| **Transformation rule** | Quy tắc biến đổi giá trị hoặc cấu trúc trong quá trình chuyển. | Chuẩn hóa khoảng trắng, đổi định dạng ngày, tính số dư còn mở. |
| **Code/value crosswalk** | Bảng ánh xạ mã/giá trị giữa hai hệ thống hoặc hai danh mục. | Mã điều khoản P030 của hệ thống cũ → NET30 của ERP. |
| **Data lineage** | Dấu vết nguồn gốc và các bước dữ liệu đã đi qua. | File nguồn → staging → transformation → ERP import → reconciliation. |
| **Migration specification** | Bộ tài liệu tổng thể gồm phạm vi, mapping, quy tắc chạy, kiểm thử và đối soát. | Mapping version 1.3 áp dụng cho supplier wave 1. |

Một mapping có thể có nhiều transformation và nhiều crosswalk. Không nên đặt toàn bộ logic vào một câu mô tả tự do vì khó kiểm thử và khó xác định thay đổi nào đã được duyệt.

## 3. Nguyên tắc thiết kế mapping nguồn–đích

1. **Bảo toàn ý nghĩa nghiệp vụ:** trường đích phải biểu diễn đúng ý nghĩa của dữ liệu nguồn, không chỉ có kiểu dữ liệu tương thích.
2. **Có nguồn và owner:** mỗi trường nguồn có hệ thống nguồn, chủ dữ liệu và điều kiện trích xuất.
3. **Có đích và owner:** mỗi trường đích có định nghĩa, kiểu, bắt buộc/tùy chọn, domain và người xác nhận.
4. **Minh bạch transformation:** công thức, thứ tự, điều kiện, làm tròn, timezone và cách xử lý lỗi phải xác định được.
5. **Không tự suy đoán:** dữ liệu thiếu căn cứ phải vào exception log để owner quyết định.
6. **Có thể tái lập:** cùng dataset, mapping version và tham số phải cho kết quả nhất quán, trong phạm vi các nguồn biến động được kiểm soát.
7. **Có thể đối soát:** mỗi bản ghi nguồn phải được giải thích là nạp thành công, loại trừ được duyệt hoặc còn lỗi.
8. **Quản lý phiên bản:** chỉ mapping ở trạng thái được phê duyệt mới được dùng cho lần chạy chính thức.
9. **Tách dữ liệu và cấu hình:** mapping không được chứa secret hoặc thông tin xác thực của môi trường.
10. **Có khả năng kiểm toán:** giữ liên kết source key, target key, batch ID, mapping version, rule version và kết quả.

## 4. Inventory và định nghĩa cấu trúc nguồn

Trước khi lập mapping, cần hiểu dữ liệu nguồn thay vì chỉ nhận một file export rồi đoán ý nghĩa cột.

### 4.1. Source inventory

Với mỗi bảng/file/API nguồn, ghi:

- Source system, database/schema, bảng/file/endpoint và owner.
- Pháp nhân, đơn vị, phân hệ, kỳ dữ liệu và bộ lọc.
- Thời điểm snapshot, timezone và trạng thái dữ liệu được lấy.
- Khóa chính, khóa nghiệp vụ, khóa ngoại và quan hệ header–line.
- Số lượng bản ghi, dung lượng, tần suất cập nhật và định dạng.
- Các trường nhạy cảm, giới hạn truy cập và phương thức truyền.
- Chất lượng sơ bộ: null, duplicate, invalid, orphan và giá trị bất thường.

### 4.2. Source field definition

| Thuộc tính | Ví dụ |
|---|---|
| Source object/field | OLD_VENDOR.PAY_TERM |
| Business meaning | Mã điều khoản thanh toán theo danh mục cũ. |
| Data type/length | VARCHAR(10). |
| Key/nullable | Không phải khóa; có thể null trong một số hồ sơ cũ. |
| Domain | P000, P030, P045, COD. |
| Sample values | P030, COD. |
| Source owner | Mua hàng/AP. |
| Extraction condition | Nhà cung cấp thuộc pháp nhân AP-VN, trạng thái còn dùng. |

Tên cột như TYPE, STATUS, DATE1 hoặc AMOUNT không đủ để suy ra nghĩa. Cần hỏi data owner, xem dữ liệu mẫu và đối chiếu quy trình sử dụng.

## 5. Định nghĩa cấu trúc và quy tắc dữ liệu đích

Trước khi quyết định ánh xạ, phải có target data definition được xác nhận từ thiết kế ERP:

- Đối tượng và trường đích, tên kỹ thuật và ý nghĩa nghiệp vụ.
- Kiểu dữ liệu, độ dài, precision/scale, đơn vị và định dạng.
- Required/optional, nullable, default và validation.
- Domain/reference list, khóa chính/ngoại và quy tắc uniqueness.
- Pháp nhân/phạm vi tổ chức và quyền truy cập.
- System of record và data owner.
- Ngày hiệu lực, trạng thái, retention và audit.

### 5.1. Không map chỉ dựa trên tên trường

Ví dụ, trường nguồn VENDOR_STATUS có giá trị 1 có thể mang nghĩa “đang hoạt động”, nhưng trường đích Supplier.status có thể dùng ACTIVE, BLOCKED, PENDING_REVIEW và INACTIVE. Mapping phải có crosswalk được owner xác nhận, không mặc định 1 thành ACTIVE khi chưa biết quy tắc khóa thanh toán hoặc trạng thái duyệt.

### 5.2. Mapping một-một, nhiều-một và một-nhiều

| Kiểu | Mô tả | Lưu ý |
|---|---|---|
| 1:1 | Một trường nguồn đi vào một trường đích. | Vẫn cần kiểm tra ý nghĩa, kiểu và domain. |
| N:1 | Nhiều trường nguồn hợp thành một trường đích. | Phải xác định thứ tự ưu tiên, ghép chuỗi và xử lý thiếu. |
| 1:N | Một trường nguồn được tách ra nhiều trường đích. | Cần quy tắc parse, delimiter, format và trường hợp không tách được. |
| Derived | Trường đích được tính từ nhiều trường nguồn hoặc dữ liệu khác. | Ghi công thức, độ chính xác, ngày hiệu lực và nguồn tham chiếu. |
| Lookup | Giá trị nguồn tra qua crosswalk/danh mục. | Giá trị không tìm thấy phải vào exception, không tự chọn giá trị gần giống. |
| Constant/default | Giá trị cố định hoặc mặc định được điền. | Nêu căn cứ, phạm vi và phê duyệt; không dùng để che dữ liệu thiếu. |
| Excluded | Trường nguồn không chuyển. | Ghi lý do, nơi lưu thay thế và tác động báo cáo/kiểm toán. |

## 6. Nội dung bắt buộc trong một dòng mapping

Một dòng mapping nên đủ thông tin để người khác có thể triển khai và kiểm thử mà không phải hỏi lại người viết.

| Trường trong mapping register | Nội dung |
|---|---|
| Mapping ID | Mã duy nhất, ví dụ MAP-SUP-001. |
| Source system/object/field | Nguồn và trường cụ thể. |
| Source meaning/type/domain | Ý nghĩa, kiểu, độ dài, nullable và giá trị hợp lệ. |
| Target object/field | Đối tượng/trường đích. |
| Target meaning/type/domain | Định nghĩa và ràng buộc đích. |
| Mapping type | Direct, lookup, transform, derived, default, split/merge hoặc exclude. |
| Transformation | Công thức/điều kiện, thứ tự xử lý, precision và timezone. |
| Crosswalk reference | ID và phiên bản bảng mã tham chiếu. |
| Null/invalid handling | Reject, quarantine, default được duyệt hoặc xử lý thủ công. |
| Validation rule | Kiểm tra trước/sau khi nạp. |
| Owner/approver | Chủ nguồn, chủ đích và người phê duyệt. |
| Test reference | Test case và bằng chứng. |
| Version/status | Phiên bản mapping và trạng thái phê duyệt. |

Nếu một trường có nhiều quy tắc theo pháp nhân hoặc ngày hiệu lực, tách thành các dòng/điều kiện rõ ràng. Không nhét logic phức tạp vào ghi chú không thể thực thi.

## 7. Thiết kế transformation và chuẩn hóa dữ liệu

Transformation phải xác định đầu vào, đầu ra, thứ tự, điều kiện và hành vi khi dữ liệu không hợp lệ.

### 7.1. Các dạng transformation thường gặp

- **Normalize:** bỏ khoảng trắng thừa, chuẩn hóa chữ hoa/thường theo quy tắc, chuẩn hóa Unicode.
- **Format conversion:** đổi định dạng ngày, số thập phân, mã điện thoại hoặc địa chỉ.
- **Lookup/crosswalk:** đổi mã nguồn sang mã đích theo bảng đã duyệt.
- **Split/merge:** tách/ghép trường có quy tắc và delimiter rõ.
- **Derivation:** tính giá trị đích từ dữ liệu nguồn.
- **Enrichment:** bổ sung thuộc tính từ master/reference data có nguồn chuẩn.
- **Filter/exclusion:** loại bản ghi ngoài phạm vi theo điều kiện được duyệt.
- **Aggregation:** tổng hợp dữ liệu khi đích yêu cầu mức chi tiết khác, phải giữ lineage và khả năng đối soát.

### 7.2. Ví dụ quy tắc chuyển đổi

| Source | Target | Transformation | Xử lý lỗi |
|---|---|---|---|
| VENDOR_NAME | Supplier.legalName | Trim; chuẩn hóa Unicode; giữ nguyên nội dung pháp lý. | Không tự viết tắt; đưa bản ghi thiếu tên vào exception. |
| PAY_TERM | Supplier.paymentTermCode | Lookup theo crosswalk phiên bản đã duyệt. | Mã không có mapping thì reject/quarantine. |
| CREATED_DATE | Supplier.sourceCreatedDate | Parse theo format nguồn và timezone đã xác nhận. | Ngày không hợp lệ vào reject report. |
| IS_ACTIVE | Supplier.status | Y → ACTIVE; N → INACTIVE theo quyết định owner. | Giá trị khác domain bị reject. |
| COUNTRY_TEXT | Supplier.countryCode | Chuẩn hóa và lookup theo mã quốc gia đích. | Tên mơ hồ cần owner xác nhận, không fuzzy-match tự động. |

### 7.3. Null, empty, zero và default

Các giá trị này không đồng nghĩa:

- NULL: không có/không biết giá trị.
- Chuỗi rỗng: có trường nhưng không có ký tự.
- 0: giá trị số bằng không, có thể là giá trị nghiệp vụ hợp lệ.
- UNKNOWN: giá trị chưa xác định, nếu domain có định nghĩa.
- Default: giá trị được hệ thống điền theo chính sách.

Mapping phải ghi riêng từng trường hợp. Không đổi mọi NULL thành 0 hoặc N/A để vượt kiểm tra bắt buộc. Default chỉ được dùng khi có ý nghĩa, owner và căn cứ phê duyệt.

### 7.4. Ngày, giờ và múi giờ

Ghi rõ format nguồn, timezone nguồn, timezone đích và ý nghĩa của trường: ngày lịch, thời điểm sự kiện hay ngày hiệu lực. Một ngày 2026-07-01 không nhất thiết là timestamp nửa đêm UTC. Nếu chuyển sai timezone, giao dịch có thể rơi vào ngày hoặc kỳ khác.

### 7.5. Số, tiền tệ và đơn vị tính

- Xác định dấu thập phân và dấu phân tách hàng nghìn trong file nguồn.
- Ghi precision/scale nguồn và đích, phương pháp làm tròn và điểm làm tròn.
- Xác định currency code, ngày tỷ giá và chiều quy đổi nếu có chuyển tiền tệ.
- Với UoM, ghi rõ base UoM, transaction UoM, hệ số và chiều quy đổi theo mặt hàng.
- Không làm tròn trung gian nhiều lần hoặc dùng một hệ số chung cho các mặt hàng có quy cách khác nhau.

## 8. Crosswalk và mapping danh mục

Crosswalk là dữ liệu tham chiếu của chính quá trình migration. Nó cần owner, phiên bản, ngày hiệu lực và quy trình phê duyệt tương tự mapping.

### 8.1. Ví dụ crosswalk điều khoản thanh toán

| Source code | Source meaning | Target code | Target meaning | Quyết định |
|---|---|---|---|---|
| P000 | Thanh toán ngay | COD | Thanh toán ngay theo cấu hình đích | Đã xác nhận |
| P030 | 30 ngày | NET30 | Thanh toán trong 30 ngày | Đã xác nhận |
| P045 | 45 ngày | NET45 | Thanh toán trong 45 ngày | Đã xác nhận |
| X999 | Mã cũ không còn định nghĩa | — | Chưa có mã đích tương ứng | Exception, chờ AP owner |

Không tự map X999 vào NET30 chỉ vì đó là lựa chọn gần nhất. Owner phải xác minh bản chất, phạm vi và tác động đến các giao dịch đang mở.

### 8.2. Crosswalk theo pháp nhân hoặc thời gian

Nếu một mã nguồn có ý nghĩa khác nhau theo pháp nhân, đơn vị hoặc ngày hiệu lực, crosswalk phải có điều kiện rõ:

- Source code và source system.
- Legal entity/business unit.
- Effective from/to.
- Target code và trạng thái.
- Owner, approval reference và version.

Một mã WH01 ở hai hệ thống có thể chỉ hai kho khác nhau. Không dùng mã đơn lẻ làm khóa crosswalk nếu thiếu namespace nguồn hoặc phạm vi tổ chức.

## 9. Mapping khóa và quan hệ dữ liệu

Mapping phải bảo đảm dữ liệu đích giữ được quan hệ giữa header, line, master và transaction.

### 9.1. Khóa nguồn và khóa đích

- Lưu source primary key và source business key nếu có.
- Xác định target technical key được ERP sinh hay được giữ từ nguồn.
- Có bảng cross-reference để tra source key ↔ target key.
- Xác định quy tắc xử lý bản ghi trùng và hợp nhất.
- Với dữ liệu con, giữ khóa cha và thứ tự nạp.

Không dùng số dòng trong file CSV làm khóa bền vững vì thứ tự file có thể thay đổi giữa các lần trích xuất. Cần ID ổn định từ nguồn hoặc composite key được định nghĩa rõ.

### 9.2. Thứ tự phụ thuộc

Một thứ tự phổ biến là:

1. Reference data và danh mục dùng chung.
2. Cấu trúc tổ chức, pháp nhân, đơn vị và kho.
3. Master data như supplier, customer, item và chart of accounts theo phụ thuộc.
4. Quan hệ và cấu hình phụ thuộc master.
5. Opening balances, tồn đầu kỳ và vị thế mở.
6. Open transactions theo thiết kế cutover.
7. Historical/archive data theo phạm vi được duyệt.

Thứ tự chính xác cần dựa trên khóa ngoại và kiến trúc đích. Nếu hệ thống yêu cầu supplier tồn tại trước PO, phải nạp và xác minh supplier trước khi nạp PO.

## 10. Quản lý phiên bản mapping và trạng thái phê duyệt

Đây là phần kiểm soát trung tâm của bài. Mapping có thể thay đổi khi phát hiện dữ liệu nguồn mới, yêu cầu nghiệp vụ được làm rõ, target schema thay đổi hoặc kết quả rehearsal bộc lộ lỗi. Nếu không quản lý phiên bản, các nhóm có thể chạy cùng một dataset nhưng ra kết quả khác nhau mà không biết vì sao.

### 10.1. Quy tắc phiên bản

Mỗi bộ mapping cần có:

- Mapping set ID và version, ví dụ MAPSET-SUPPLIER-1.2.
- Phạm vi: pháp nhân, đối tượng, wave, kỳ snapshot và source system.
- Target ERP/module/schema version tương thích.
- Crosswalk/rule version phụ thuộc.
- Người soạn, reviewer, approver và ngày phê duyệt.
- Lịch sử thay đổi, lý do, mapping ID bị ảnh hưởng và test evidence.
- Trạng thái và ngày hiệu lực.

Có thể dùng quy ước major/minor/patch theo governance:

- **Major:** thay đổi cấu trúc, ý nghĩa hoặc logic có thể làm thay đổi kết quả đáng kể.
- **Minor:** bổ sung mapping/điều kiện tương thích mà không thay đổi nghĩa của các dòng hiện có.
- **Patch:** sửa lỗi mô tả hoặc lỗi nhỏ không làm thay đổi kết quả dữ liệu; vẫn phải review theo quy định.

Đây là quy ước gợi ý; doanh nghiệp cần thống nhất cách tăng version. Không sửa nội dung của một phiên bản đã phê duyệt rồi giữ nguyên version.

### 10.2. Trạng thái mapping

| Trạng thái | Ý nghĩa | Được dùng để chạy migration? |
|---|---|---|
| Draft | Đang soạn, chưa đủ review. | Không. |
| In Review | Đang được nghiệp vụ/IT/data owner xem xét. | Không. |
| Approved | Đã được đúng vai trò phê duyệt cho phạm vi/version cụ thể. | Có, theo điều kiện phê duyệt. |
| Rejected | Không được chấp thuận. | Không. |
| Superseded | Có phiên bản mới thay thế. | Không dùng cho lần chạy mới; giữ để truy vết run cũ. |
| Retired | Không còn áp dụng. | Không. |

**Approved không có nghĩa được dùng cho mọi lần nạp.** Phải kiểm tra đúng source snapshot, target version, legal entity, wave, mapping set và các điều kiện ghi trong biên bản phê duyệt.

### 10.3. Quy trình phê duyệt

1. Data migration lead lập mapping từ source inventory và target data definition.
2. Data steward kiểm tra domain, format, duplicate, null và chất lượng.
3. Data owner nghiệp vụ xác nhận ý nghĩa, crosswalk và cách xử lý ngoại lệ.
4. Solution/integration architect kiểm tra cấu trúc, phụ thuộc và khả năng triển khai.
5. IT/QA kiểm tra script, test case, khả năng tái lập và đối soát.
6. Chủ quy trình/tài chính/kho xác nhận phần dữ liệu thuộc trách nhiệm.
7. Người có thẩm quyền ký phê duyệt version, phạm vi và điều kiện sử dụng.
8. Migration lead khóa bản approved, tạo checksum/ID hoặc dấu nhận diện và tham chiếu trong từng migration run.

Không để người viết mapping tự phê duyệt tất cả nội dung nhạy cảm nếu governance yêu cầu phân tách nhiệm vụ. Đối tác triển khai có thể đề xuất và thực hiện nhưng data owner phía doanh nghiệp chịu trách nhiệm xác nhận ý nghĩa dữ liệu.

## 11. Quản lý thay đổi sau khi mapping đã được duyệt

Khi phát hiện lỗi sau approval, không sửa trực tiếp file approved rồi chạy lại. Cần tạo change record:

1. Ghi mapping ID/version hiện tại và dòng bị ảnh hưởng.
2. Mô tả dữ liệu sai, tác động tới bản ghi đã nạp, test run và đối soát.
3. Xác định nguyên nhân: source data, rule, crosswalk, target definition hay script.
4. Đề xuất thay đổi, tạo version mới và chỉ rõ tương thích.
5. Đánh giá dữ liệu đã nạp có cần rollback, sửa bù hoặc reload không.
6. Chạy lại unit test, trial load và reconciliation cho phạm vi ảnh hưởng.
7. Xin phê duyệt version mới và cập nhật kế hoạch.
8. Đánh dấu version cũ Superseded, nhưng giữ nguyên tài liệu và kết quả của các run đã dùng nó.

Nếu thay đổi chỉ sửa lỗi chính tả trong mô tả mà không ảnh hưởng kết quả, có thể dùng patch theo quy định. Tuy nhiên, mọi sửa đổi vẫn phải có audit; không âm thầm thay file.

## 12. Tổ chức migration run theo đúng mapping version

Mỗi lần chạy migration phải có một **run manifest** liên kết đầy đủ dữ liệu, mapping, script và môi trường.

### 12.1. Thông tin migration run

| Thuộc tính | Ví dụ |
|---|---|
| Run ID | MIG-SUP-W1-003 |
| Source snapshot | SRC-SUP-2026-06-30T2300 |
| Source scope | AP-VN, supplier đang hiệu lực |
| Mapping set/version | MAPSET-SUPPLIER-1.2 |
| Crosswalk version | XW-PAYTERM-1.1 |
| Target ERP/schema | ERP release 2026.07, supplier schema v3 |
| Transformation package | transform-supplier build 2.4.1 |
| Environment | TEST-MIG-02 |
| Start/end time | Thời gian và timezone |
| Operator/reviewer | Người chạy và người kiểm tra |
| Result | Loaded, rejected, excluded, reconciled |

Một run phải lưu đúng phiên bản đã dùng. Nếu mapping được nâng từ 1.2 lên 1.3 sau run thử, run cũ vẫn phải ghi 1.2; không cập nhật manifest lịch sử thành 1.3.

### 12.2. Các bước thực hiện

1. Kiểm tra trạng thái Approved và phạm vi sử dụng của mapping set.
2. Khóa source snapshot hoặc ghi rõ quy tắc delta.
3. Kiểm tra version crosswalk, transformation package và target schema.
4. Chạy pre-validation: schema, null, duplicate, domain và reference integrity.
5. Nạp staging, áp dụng transformation có log và lưu source key.
6. Nạp target theo thứ tự phụ thuộc, ghi target key và load status.
7. Xuất reject/exception report, không bỏ qua bản ghi lỗi.
8. Đối soát số lượng, giá trị, khóa, quan hệ và trạng thái.
9. Data owner ký xác nhận kết quả theo miền.
10. Đóng run, lưu manifest, checksum/log và quyết định ngoại lệ.

## 13. Kiểm thử mapping và tiêu chí đối soát

### 13.1. Nhóm kiểm thử

- **Schema test:** kiểu, độ dài, precision, required và domain phù hợp target.
- **Transformation test:** công thức, lookup, parse, split/merge, null và boundary.
- **Crosswalk test:** mã có mapping, mã hết hiệu lực, mã trùng và mã không tồn tại.
- **Key/relationship test:** khóa duy nhất, foreign key và quan hệ header-line.
- **Negative test:** dữ liệu sai phải bị reject/quarantine đúng cách.
- **Repeatability/idempotency test:** chạy lại không tạo bản ghi hoặc tác động trùng ngoài thiết kế.
- **Volume/performance test:** thời gian xử lý và batch size trong giới hạn.
- **Reconciliation test:** số lượng, giá trị, tổng kiểm soát và trạng thái nguồn–đích.

### 13.2. Công thức đối soát bản ghi

Với một phạm vi snapshot đã khóa:

\[
\text{Source in-scope}
=\text{Loaded successfully}
+\text{Approved exclusions}
+\text{Rejected/pending exceptions}
\]

Các nhóm phải loại trừ lẫn nhau và cùng dùng một định nghĩa phạm vi. Đến cổng nghiệm thu, số bản ghi reject/pending phải được xử lý hoặc chấp nhận theo ngưỡng có thẩm quyền; không cộng bản ghi lỗi vào loaded để làm đẹp tỷ lệ.

### 13.3. Đối soát giá trị và số dư

Với dữ liệu giao dịch/tài chính, đối chiếu theo pháp nhân, tiền tệ, kỳ, tài khoản, kho, loại chứng từ và trạng thái. Nếu khác biệt, phân tích:

- Giao dịch phát sinh giữa thời điểm snapshot và cutover.
- Khác biệt tỷ giá, UoM, precision hoặc rounding.
- Mapping tài khoản/đối tượng chưa chính xác.
- Giao dịch mở, đã hủy, đã đảo hoặc loại trừ.
- Trùng khóa, thiếu quan hệ hoặc lỗi nạp từng phần.

Không dùng một tỷ lệ pass tổng thể để thay thế đối soát giá trị trọng yếu. Số dư tiền, công nợ và tồn kho cần tiêu chí riêng được chủ tài chính/kho phê duyệt.

### 13.4. Bằng chứng cần lưu

- Mapping set/version và phê duyệt.
- Source snapshot ID, filter và checksum nếu áp dụng.
- Crosswalk/rule version, transformation build và target schema.
- Test case, test run ID, actual/expected result.
- Load log, reject report, source-target cross-reference.
- Reconciliation report và biên bản owner sign-off.
- Exception approval, change record và quyết định xử lý.

## 14. Ví dụ thực hành: mapping nhà cung cấp từ hệ thống cũ sang ERP

**Bối cảnh giả định:** Doanh nghiệp chuyển dữ liệu nhà cung cấp của pháp nhân AP-VN từ hệ thống cũ sang ERP mới. Source table OLD_VENDOR có mã nhà cung cấp, tên, mã điều khoản thanh toán, trạng thái và ngày tạo. ERP đích có đối tượng Supplier với mã, tên pháp lý, payment term code, status và created date.

### 14.1. Định nghĩa nguồn và đích

| Source field | Ý nghĩa nguồn | Target field | Ý nghĩa đích |
|---|---|---|---|
| VENDOR_NO | Mã NCC cũ | Supplier.legacyReference | Mã tham chiếu nguồn để tra cứu. |
| VENDOR_NAME | Tên nhà cung cấp | Supplier.legalName | Tên pháp lý đã được xác nhận. |
| PAY_TERM | Mã điều khoản cũ | Supplier.paymentTermCode | Mã điều khoản chuẩn trong ERP. |
| IS_ACTIVE | Trạng thái cũ Y/N | Supplier.status | Trạng thái sử dụng trong ERP. |
| CREATED_DATE | Ngày tạo theo nguồn | Supplier.sourceCreatedDate | Ngày tạo nguồn được giữ để truy vết. |

### 14.2. Mapping register minh họa

| Mapping ID | Source → Target | Type/rule | Null/invalid handling | Test |
|---|---|---|---|---|
| MAP-SUP-001 | VENDOR_NO → legacyReference | Direct; giữ nguyên mã nguồn trong namespace OLD_VENDOR. | Null/duplicate: reject và owner xử lý. | SUP-T-01 |
| MAP-SUP-002 | VENDOR_NAME → legalName | Trim, chuẩn hóa Unicode; không tự viết tắt. | Null: reject; tên đáng ngờ: review. | SUP-T-02 |
| MAP-SUP-003 | PAY_TERM → paymentTermCode | Lookup XW-PAYTERM-1.1. | Không tìm thấy: quarantine. | SUP-T-03 |
| MAP-SUP-004 | IS_ACTIVE → status | Y→ACTIVE; N→INACTIVE theo owner approval. | Giá trị khác Y/N: reject. | SUP-T-04 |
| MAP-SUP-005 | CREATED_DATE → sourceCreatedDate | Parse DD/MM/YYYY; giữ là ngày nguồn, không tự coi là timestamp UTC. | Ngày sai: reject. | SUP-T-05 |

### 14.3. Crosswalk điều khoản

| Mã nguồn | Mã đích | Trạng thái |
|---|---|---|
| P000 | COD | Approved |
| P030 | NET30 | Approved |
| P045 | NET45 | Approved |
| X999 | Chưa ánh xạ | Exception, chờ AP owner |

Crosswalk có ID XW-PAYTERM-1.1, phạm vi AP-VN và người phê duyệt được ghi trong metadata. Bản mapping set MAPSET-SUPPLIER-1.2 tham chiếu đúng crosswalk version này.

### 14.4. Một migration run giả định

Giả sử source snapshot có **1.000** nhà cung cấp trong phạm vi:

- 970 bản ghi nạp thành công.
- 20 bản ghi bị loại trừ theo danh sách inactive/duplicate đã được owner phê duyệt.
- 10 bản ghi vào exception queue: 6 mã X999 chưa có crosswalk và 4 bản ghi thiếu tên.

Kiểm tra:

\[
1.000=970+20+10
\]

Tỷ lệ nạp thành công là:

\[
\frac{970}{1.000}\times100\%=97\%
\]

Tỷ lệ 97% không tự động đồng nghĩa migration đạt. 10 exception phải được xử lý hoặc có quyết định có thẩm quyền trước cổng nghiệm thu; 20 exclusion phải có danh sách và lý do truy vết được.

### 14.5. Tiêu chí nghiệm thu

- Mapping set MAPSET-SUPPLIER-1.2 và crosswalk XW-PAYTERM-1.1 được phê duyệt đúng phạm vi AP-VN.
- 970 supplier nạp thành công có target ID và source cross-reference.
- 20 bản ghi loại trừ có lý do, owner và quyết định.
- 10 exception có kết quả xử lý; không tự map mã X999.
- Tên, trạng thái, payment term và ngày nguồn được kiểm tra bằng test.
- Không có supplier trùng theo khóa nhận diện đã duyệt.
- Báo cáo nguồn–đích và biên bản data owner/AP sign-off được lưu cùng run ID.

## 15. Sai lầm thường gặp khi quản lý mapping

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Map theo tên cột mà không xác minh ý nghĩa. | Dữ liệu đúng kiểu nhưng sai nghiệp vụ. | Có source/target definition và owner xác nhận. |
| Chỉ ghi công thức, không ghi null/error handling. | Bản ghi lỗi bị bỏ qua hoặc điền sai mặc định. | Định nghĩa đầy đủ mọi trường hợp đầu vào. |
| Dùng crosswalk chưa được duyệt. | Mã nghiệp vụ bị chuyển sai. | Version hóa và yêu cầu approval. |
| Sửa mapping approved tại chỗ. | Không tái lập được kết quả migration cũ. | Tạo version mới, giữ nguyên version cũ. |
| Dùng mapping version khác với target schema. | Lỗi import hoặc dữ liệu sai cấu trúc. | Khóa cặp mapping/schema version trong run manifest. |
| Không lưu source key và target key. | Không truy vết được bản ghi sau nạp. | Tạo cross-reference và giữ lineage. |
| Chạy lại job không có idempotency. | Tạo bản ghi trùng hoặc ghi đè sai. | Có run ID, key chống trùng và quy tắc rerun. |
| Chỉ kiểm tra số dòng nạp thành công. | Không phát hiện sai giá trị, quan hệ và trạng thái. | Reconciliation đa chiều và owner sign-off. |
| Chấp nhận exception không có owner. | Dữ liệu chưa rõ trở thành dữ liệu chính thức. | Exception queue có owner, hạn và quyết định. |

## 16. Checklist phê duyệt mapping trước migration

### Cấu trúc và ý nghĩa

- [ ] Source inventory có nguồn, owner, phạm vi, snapshot và khóa.
- [ ] Source field và target field có định nghĩa, kiểu, domain, nullable và validation.
- [ ] Mapping type, transformation, lookup, default, split/merge và exclusion được ghi rõ.
- [ ] Có xử lý riêng cho null, empty, zero, invalid, ngày/giờ, tiền tệ và UoM.
- [ ] Khóa, quan hệ, cross-reference và thứ tự nạp được xác định.

### Phiên bản và phê duyệt

- [ ] Mapping set có ID/version, phạm vi pháp nhân/wave và target schema compatibility.
- [ ] Crosswalk và transformation package có version riêng, liên kết rõ.
- [ ] Trạng thái Approved có người duyệt, ngày, phạm vi và điều kiện sử dụng.
- [ ] Version đã duyệt không bị sửa tại chỗ; thay đổi tạo version mới và change record.
- [ ] Migration run manifest ghi đúng snapshot, mapping, crosswalk, script, môi trường và operator.

### Kiểm thử và đối soát

- [ ] Có schema, transformation, crosswalk, key, negative, rerun và performance test theo rủi ro.
- [ ] Mọi bản ghi nguồn được phân loại loaded, approved exclusion hoặc exception.
- [ ] Có source-target key cross-reference và lineage.
- [ ] Có đối soát số lượng, giá trị, trạng thái và quan hệ.
- [ ] Exception có owner, hạn và quyết định; dữ liệu trọng yếu có sign-off.
- [ ] Bằng chứng test, load log, reject report và reconciliation được lưu theo run ID.

**Kết quả cần đạt:** mapping nguồn–đích là một đặc tả có phiên bản, có owner, có transformation và crosswalk được duyệt, có kiểm thử và có thể truy vết. Mỗi migration run phải chứng minh mình đã dùng đúng mapping version cho đúng snapshot, schema và phạm vi; khi mapping thay đổi, phiên bản mới phải được review, test và phê duyệt trước khi áp dụng. Nhờ đó, dữ liệu ERP được chuyển đúng ý nghĩa và kết quả có thể giải thích, tái lập và nghiệm thu.
