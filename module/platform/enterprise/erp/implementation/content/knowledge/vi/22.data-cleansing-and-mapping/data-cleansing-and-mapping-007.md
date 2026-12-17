# Giữ bảng đối chiếu mã cũ với mã mới phục vụ tra cứu

## 1. Vì sao phải giữ bảng đối chiếu mã cũ–mới?

Khi triển khai ERP mới, mã khách hàng, nhà cung cấp, vật tư, tài khoản kế toán, kho, pháp nhân, nhân viên và chứng từ có thể thay đổi. Hệ thống cũ có thể dùng C00125, trong khi ERP mới dùng CUS-000845; một mã cũ có thể được gộp vào mã mới, hoặc một mã cũ phải tách thành nhiều mã đích. Nếu không lưu quan hệ giữa các định danh, người dùng khó tra cứu hồ sơ lịch sử, hệ thống tích hợp không biết mã nào cần gửi, báo cáo không thể nối số liệu và đội hỗ trợ không thể lần theo lỗi từ ID nguồn tới ID đích.

Trong module **ERP_IMPLEMENTATION**, bảng đối chiếu mã (crosswalk/reference mapping) là một phần quan trọng của làm sạch dữ liệu, migration, tích hợp, đối soát, kiểm thử và vận hành sau cutover. Bảng này ghi nhận **một định danh ở hệ thống nguồn liên hệ với định danh nào ở hệ thống đích, theo quy tắc nào, trong phạm vi và thời gian nào, ai đã xác nhận và có thể tra cứu ngược ra sao**.

Sau bài học, người học có thể:

1. Phân biệt source ID, target ID, business key, technical key và external reference.
2. Thiết kế bảng crosswalk cho quan hệ một-một, nhiều-một, một-nhiều và các trường hợp không có mã đích.
3. Lưu source system, object type, legal entity, mapping type, trạng thái, ngày hiệu lực, phiên bản và bằng chứng.
4. Quản lý mapping thay đổi theo thời gian mà vẫn giữ được lịch sử và khả năng truy vết.
5. Dùng crosswalk cho migration, tra cứu chứng từ, tích hợp, báo cáo và hỗ trợ người dùng.
6. Thiết kế quy trình duyệt ngoại lệ, đối soát, kiểm thử và kiểm soát truy cập.

**Đầu ra cần có** là data dictionary cho crosswalk, bảng mapping có version/effective date, quy tắc unique và cardinality, quy trình steward/approval, API hoặc giao diện tra cứu, báo cáo mapping chưa giải quyết và bộ SIT/UAT.

> Các mã, tên doanh nghiệp và dữ liệu ví dụ trong bài là giả định học tập. Mỗi ERP có mô hình ID và cách quản lý external reference khác nhau; cần xác nhận khả năng sản phẩm, yêu cầu pháp lý và chuẩn dữ liệu của tổ chức trước khi triển khai.

## 2. Crosswalk là gì và dùng trong trường hợp nào?

Crosswalk là tập hợp các quan hệ có kiểm soát giữa định danh của hai hay nhiều hệ thống. Trong dự án ERP, trường hợp phổ biến nhất là ánh xạ mã nguồn cũ sang mã ERP mới, nhưng bảng có thể mở rộng để liên kết WMS, POS, CRM, HR, hệ thống hóa đơn, ngân hàng và kho archive.

### 2.1. Ví dụ đơn giản

| Source system | Source object | Source ID | Target system | Target object | Target ID |
|---|---|---|---|---|---|
| LEGACY_ERP | CUSTOMER | C00125 | ERP_NEW | CUSTOMER | CUS-000845 |
| LEGACY_ERP | ITEM | RM-004 | ERP_NEW | MATERIAL | MAT-001720 |
| OLD_WMS | WAREHOUSE | WH-A | ERP_NEW | WAREHOUSE | VN-W01 |
| LEGACY_ERP | VENDOR | V0009 | ERP_NEW | SUPPLIER | SUP-000091 |

Ví dụ cho thấy mã đích không nhất thiết giống mã nguồn. Crosswalk giúp hệ thống và người dùng tìm được đối tượng tương ứng mà không phải đoán dựa trên tên hiển thị.

### 2.2. Những mục đích chính

- **Migration:** nạp record nguồn vào đúng record đích và giữ ID nguồn để truy vết.
- **Lookup:** người dùng nhập mã cũ từ hóa đơn, email hoặc hồ sơ và tìm được mã mới.
- **Integration:** chuyển mã từ WMS/POS/CRM sang ERP hoặc ngược lại.
- **Reconciliation:** nối số liệu nguồn–đích để kiểm tra record, số dư và giao dịch.
- **Archive:** từ hồ sơ lịch sử truy ngược sang ID nguồn, archive ID hoặc ERP ID mới.
- **Support:** xử lý ticket có chứa mã cũ sau khi legacy đã ngừng hoạt động.
- **Reporting:** kết hợp dữ liệu lịch sử và dữ liệu hiện tại theo cùng đối tượng.

### 2.3. Crosswalk không phải danh sách đổi tên

Đổi tên hiển thị không nhất thiết làm thay đổi ID. Ngược lại, đổi ID có thể kéo theo nhiều hệ quả: khóa ngoại, API, chứng từ, quyền, báo cáo, label in, mã vạch và tài liệu đã phát hành. Crosswalk phải mô tả quan hệ định danh, không chỉ ghi “mã cũ tương đương mã mới”.

### 2.4. Crosswalk không thay thế master data

ERP mới vẫn cần master data có thẩm quyền. Crosswalk là lớp liên kết giữa định danh, không nên trở thành nơi lưu toàn bộ thuộc tính nghiệp vụ của khách hàng/vật tư. Nếu một record đích đổi địa chỉ hoặc trạng thái, cập nhật master data theo quy trình của nó; crosswalk chỉ thay đổi khi quan hệ định danh thay đổi.

## 3. Phân biệt các loại định danh

### 3.1. Source ID

ID do hệ thống nguồn cấp. Thường cần giữ nguyên để:

- Tìm lại record và chứng từ lịch sử.
- Đối soát file extract và log tích hợp.
- Xử lý giao dịch đến muộn từ nguồn cũ.
- Điều tra lỗi và trả lời kiểm toán.

Không tái sử dụng source ID cho một đối tượng khác trong cùng phạm vi định danh. Nếu hệ thống nguồn tái sử dụng mã, phải đưa thêm namespace, tenant, legal entity hoặc thời gian để phân biệt.

### 3.2. Target ID

ID do ERP mới hoặc hệ thống đích cấp. Đây là mã dùng trong giao dịch mới theo quy tắc đích. Không giả định target ID sẽ ổn định vĩnh viễn nếu sản phẩm có cơ chế đổi mã; nếu ID đích có thể thay, cần lưu lịch sử và quan hệ versioned.

### 3.3. Business key

Business key là tập thuộc tính dùng để nhận diện một đối tượng theo nghiệp vụ, ví dụ mã số thuế + quốc gia, số hóa đơn + pháp nhân + năm, hoặc SKU + biến thể. Business key có thể thay đổi, có thể trùng hoặc không đủ duy nhất; không tự động dùng nó làm ID crosswalk nếu chưa có rule.

### 3.4. Technical key và external reference

- **Technical key:** khóa nội bộ database hoặc UUID, có thể không hiển thị cho người dùng.
- **External reference:** trường giữ mã từ hệ thống khác trên record đích, nếu ERP hỗ trợ.
- **Crosswalk ID:** ID riêng của bản ghi quan hệ ánh xạ.

Một ERP có thể hỗ trợ nhiều external ID cho cùng một master record. Nếu có nhiều nguồn, không nên nhồi mọi mã vào một trường text không có namespace; cần bảng quan hệ có source system và source object rõ ràng.

### 3.5. Namespace là bắt buộc khi mã không duy nhất toàn cục

Cùng chuỗi 00125 có thể là mã khách hàng trong LEGACY_ERP, mã vật tư trong OLD_WMS hoặc mã nhân viên trong HR_OLD. Vì vậy, khóa nguồn thường cần kết hợp:

**Source system + source object/type + source tenant/namespace + source ID (+ legal entity nếu cần).**

Không dùng riêng source ID làm khóa nếu cùng chuỗi có thể xuất hiện ở nhiều hệ thống hoặc domain.

## 4. Mô hình dữ liệu của bảng crosswalk

### 4.1. Các trường cốt lõi

| Trường | Mục đích |
|---|---|
| crosswalk_id | ID duy nhất của quan hệ mapping |
| source_system | Namespace của hệ thống nguồn |
| source_tenant | Tenant/instance/mandant nếu có |
| source_object_type | CUSTOMER, ITEM, VENDOR, GL_ACCOUNT… |
| source_legal_entity | Phạm vi pháp nhân nguồn nếu ID không duy nhất toàn hệ thống |
| source_id | ID nguồn nguyên gốc |
| target_system | Hệ thống đích |
| target_object_type | Loại đối tượng đích |
| target_id | ID đích tương ứng; có thể null với mapping chưa giải quyết/retired |
| mapping_type | EXACT, MERGED, SPLIT, TRANSFORMED, UNMAPPED, RETIRED… |
| mapping_status | DRAFT, PENDING, APPROVED, ACTIVE, BLOCKED, SUPERSEDED… |
| valid_from, valid_to | Khoảng thời gian quan hệ có hiệu lực |
| mapping_version | Phiên bản hoặc số lần thay đổi |
| rule_id | Quy tắc chuyển đổi/ghép tương ứng |
| confidence | Mức tin cậy nếu mapping dựa trên matching gợi ý |
| reason | Lý do và bối cảnh |
| owner/steward | Người chịu trách nhiệm |
| approved_by, approved_at | Bằng chứng phê duyệt |
| created_at, updated_at | Thời điểm ghi nhận |
| source_batch_id | Batch extract/migration tạo ra quan hệ |
| evidence_ref | Tham chiếu file, ticket hoặc biên bản |

Các trường cần thiết tùy domain và nền tảng. Không phải mọi mapping đều cần confidence; nếu mapping được xác định chắc chắn bằng quy tắc chính thức, ghi rule/evidence phù hợp.

### 4.2. Ví dụ bảng SQL minh họa

~~~sql
CREATE TABLE entity_crosswalk (
    crosswalk_id          VARCHAR(64) PRIMARY KEY,
    source_system         VARCHAR(40) NOT NULL,
    source_tenant         VARCHAR(80) NOT NULL DEFAULT '',
    source_object_type    VARCHAR(40) NOT NULL,
    source_legal_entity   VARCHAR(40) NOT NULL DEFAULT '',
    source_id             VARCHAR(120) NOT NULL,
    target_system         VARCHAR(40) NOT NULL,
    target_object_type    VARCHAR(40) NOT NULL,
    target_id             VARCHAR(120),
    mapping_type          VARCHAR(24) NOT NULL,
    mapping_status        VARCHAR(24) NOT NULL,
    valid_from            DATE NOT NULL,
    valid_to              DATE,
    mapping_version       INTEGER NOT NULL,
    rule_id               VARCHAR(80),
    reason                VARCHAR(500),
    owner_id              VARCHAR(80),
    approved_by           VARCHAR(80),
    approved_at           TIMESTAMP,
    source_batch_id       VARCHAR(80),
    created_at            TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL
);
~~~

Đây là ví dụ logic, chưa phải schema triển khai trực tiếp. Cần bổ sung unique constraint/index theo quy tắc cardinality, kiểu dữ liệu/độ dài theo ID thật, audit history, foreign key và cơ chế xử lý khoảng hiệu lực không chồng lấn.

### 4.3. Lưu quan hệ, không chỉ lưu hai cột mã

Bảng chỉ có old_code, new_code sẽ thiếu thông tin để phân biệt:

- Mã từ hệ thống nào và domain nào.
- Mapping áp dụng cho pháp nhân/tenant nào.
- Quan hệ có hiệu lực khi nào.
- Vì sao gộp/tách hoặc không có mã đích.
- Ai xác nhận và phiên bản nào được dùng khi migrate.
- Mapping đã bị thay thế hay bị chặn chưa.

Đối với dữ liệu quan trọng, cần audit history bất biến hoặc bảng version riêng để biết quan hệ tại thời điểm migration/transaction.

## 5. Các dạng quan hệ mapping (cardinality)

### 5.1. Một-một (1:1)

Một ID nguồn tương ứng đúng một ID đích trong phạm vi và thời gian xác định.

| Source ID | Target ID | Ghi chú |
|---|---|---|
| C-100 | CUS-900 | Khách hàng được chuyển nguyên một đối tượng |
| V-020 | SUP-120 | Nhà cung cấp giữ quan hệ 1:1 |

Đây là dạng đơn giản nhất, nhưng vẫn cần namespace, effective date và bằng chứng. Không mặc định tên giống nhau có nghĩa là cùng một đối tượng.

### 5.2. Nhiều-một (N:1) – gộp

Nhiều ID nguồn được hợp nhất thành một ID đích. Ví dụ ba mã khách hàng trùng thực thể pháp lý được gộp thành một customer record.

| Source ID | Target ID | Mapping type |
|---|---|---|
| C-101 | CUS-900 | MERGED |
| C-102 | CUS-900 | MERGED |
| C-103 | CUS-900 | MERGED |

Phải lưu lý do gộp, owner phê duyệt, mã nguồn được chọn làm primary nếu có và cách xử lý giao dịch/địa chỉ/điều khoản khác nhau. Không gộp chỉ vì tên gần giống; cần business key và xác nhận chủ dữ liệu.

### 5.3. Một-nhiều (1:N) – tách

Một ID nguồn được tách thành nhiều ID đích. Ví dụ một mã vật tư tổng hợp trong hệ cũ được tách thành ba SKU theo kích thước/biến thể.

| Source ID | Target ID | Mapping type | Điều kiện |
|---|---|---|---|
| ITEM-OLD-9 | MAT-100 | SPLIT | Biến thể nhỏ |
| ITEM-OLD-9 | MAT-101 | SPLIT | Biến thể vừa |
| ITEM-OLD-9 | MAT-102 | SPLIT | Biến thể lớn |

Mapping 1:N không thể luôn tra cứu bằng source ID đơn lẻ. Cần thêm điều kiện như variant, UoM, batch, ngày, plant, thuộc tính sản phẩm hoặc transaction context để xác định đúng target. Nếu thiếu điều kiện, trả về nhiều kết quả và yêu cầu người dùng chọn/điều tra; không tự chọn một mã.

### 5.4. Nhiều-nhiều (N:M)

Quan hệ nhiều-nhiều có thể xuất hiện khi nhiều mã nguồn được tái cấu trúc thành nhiều mã đích hoặc mapping theo tổ hợp thuộc tính. Không nên lưu một dòng chung chung cho cả nhóm; biểu diễn thành quan hệ chi tiết có rule/condition, phân bổ hoặc bridge table.

Ví dụ hai hệ thống bán hàng dùng mã sản phẩm theo channel, còn ERP mới quản lý một product master và các variant. Cần mapping theo source system + channel + source ID + variant, thay vì chỉ source ID.

### 5.5. Không có mã đích hoặc mã đã nghỉ

Một source record có thể:

- Không chuyển vì dữ liệu thử/trùng/không còn hợp lệ.
- Được archive, không có target ID.
- Bị retire và không cho giao dịch mới.
- Chờ xử lý vì thiếu dữ liệu hoặc owner chưa xác nhận.

Không để target ID null mà không có mapping status/reason. Tra cứu phải giải thích “đã archive”, “không migrate”, “đang chờ xử lý” hoặc “mã không hợp lệ”, không trả về kết quả rỗng gây hiểu nhầm.

## 6. Quy tắc lựa chọn mapping và xác định đối tượng

### 6.1. Ưu tiên định danh đáng tin cậy

Quy trình matching nên ưu tiên:

1. Mã nguồn + namespace đã được xác nhận.
2. External ID hoặc mã tham chiếu chính thức.
3. Business key duy nhất đã được owner xác nhận.
4. Tổ hợp thuộc tính có quy tắc rõ (ví dụ mã số thuế + quốc gia + legal entity).
5. Matching gần đúng chỉ để tạo candidate cho con người rà soát.

Tên, địa chỉ hoặc email đơn lẻ thường không đủ để tự động gộp vì có thể đổi, viết tắt, trùng hoặc thiếu.

### 6.2. Matching tự động và confidence

Có thể dùng các rule:

- Exact match trên external ID.
- Normalize chữ hoa/thường, khoảng trắng, dấu câu theo quy tắc.
- Chuẩn hóa số điện thoại, mã số thuế, quốc gia, UoM.
- So khớp tổ hợp thuộc tính và trọng số.
- Fuzzy match để đề xuất ứng viên.

Nếu dùng confidence score, cần quy định:

- Điểm được tính từ thuộc tính nào.
- Ngưỡng auto-match, review và reject.
- Những trường nào là bắt buộc/không được fuzzy.
- Cách xử lý nhiều candidate có điểm gần nhau.
- Ai được chấp thuận auto-match và cách theo dõi sai lệch.

Không biến một điểm similarity cao thành bằng chứng pháp lý. Các đối tượng nhạy cảm như tài khoản ngân hàng, pháp nhân, mã số thuế và hồ sơ nhân viên cần xác nhận theo chính sách.

## 7. Mapping theo từng domain ERP

### 7.1. Khách hàng và nhà cung cấp

Đối với customer/vendor, mã cũ có thể được gộp do trùng thực thể, tách do khác pháp nhân, hoặc chuyển thành business partner chung nhưng vẫn giữ vai trò customer và supplier. Cần xác định:

- Mã cũ thuộc hệ thống nào, công ty nào và vai trò nào.
- Mã số thuế, quốc gia, địa chỉ đăng ký và business key đã được xác minh chưa.
- Hai record có cùng thực thể pháp lý hay chỉ cùng tên thương mại?
- Có công nợ, hợp đồng, hạn mức tín dụng, đơn mở hoặc tranh chấp không?
- Mã đích có một partner với nhiều role hay nhiều record theo legal entity?

Không tự động gộp customer và vendor chỉ vì cùng mã số thuế nếu ERP và chính sách quản trị phân biệt vai trò, điều khoản hoặc phạm vi pháp nhân. Lưu mapping theo object type/role để truy vấn chính xác.

### 7.2. Vật tư/SKU và đơn vị tính

Mapping vật tư thường phức tạp khi hệ cũ gộp nhiều biến thể, thay đổi quy cách hoặc chuẩn hóa UoM. Cần giữ:

- Source item ID và target material/SKU ID.
- Variant, size, color, grade, packaging hoặc revision.
- Base UoM và alternate UoM, conversion factor.
- Plant/site, valuation class hoặc stock owner nếu ảnh hưởng đối tượng.
- Lot/serial, barcode/GTIN và mã của WMS/POS.
- Trạng thái active/blocked/obsolete và ngày hiệu lực.

Nếu một mã cũ tách thành nhiều SKU, mapping cần điều kiện phân biệt. Nếu nhiều mã cũ được gộp thành một SKU, cần kiểm tra chúng thực sự tương đương về kỹ thuật, chất lượng, thuế, costing và truy xuất; không chỉ cùng mô tả.

### 7.3. Tài khoản kế toán và financial dimensions

Mapping COA cũ–mới có thể là:

- 1:1 khi tài khoản giữ cùng ý nghĩa.
- N:1 khi nhiều tài khoản cũ được gộp vào một tài khoản mới.
- 1:N khi một tài khoản tổng hợp được tách theo BU, cost center, segment hoặc loại giao dịch.

Khi 1:N, target account có thể phụ thuộc transaction type, profit center, tax code, legal entity hoặc reporting dimension. Không tự chọn target account theo mô tả gần giống. Finance phải duyệt mapping và kiểm tra ảnh hưởng trial balance, báo cáo pháp định, thuế và hợp nhất.

### 7.4. Tổ chức, kho và pháp nhân

Mapping mã tổ chức phải giữ rõ loại đối tượng: legal entity, company code, BU, cost center, plant, warehouse, sales organization hoặc purchasing organization. Cùng một mã cũ có thể được tái sử dụng ở nhiều pháp nhân; do đó cần namespace và effective date.

Nếu một kho cũ được tách thành hai kho mới, điều kiện mapping có thể dựa trên khu vực vật lý, stock owner, loại hàng hoặc ngày cutover. Nếu một kho cũ được gộp, cần giữ nguồn gốc của từng stock balance/lot để không làm mất quyền sở hữu.

### 7.5. Chứng từ và dòng giao dịch

Không chỉ crosswalk master data. Cần đối chiếu:

- Header ID và line ID của PO/SO/invoice/delivery.
- Source document number, target document number và fiscal year.
- Transaction ID, external reference, archive ID.
- Parent/child relation và chứng từ đảo/điều chỉnh.
- Source event ID và target ERP object ID cho tích hợp.

Số chứng từ có thể lặp theo năm hoặc pháp nhân. Khóa lookup cần đủ thành phần, ví dụ legal entity + document type + fiscal year + source number.

## 8. Hiệu lực theo thời gian và quản lý phiên bản

### 8.1. Vì sao mapping cần effective date?

Quan hệ mã có thể thay đổi khi:

- Pháp nhân sáp nhập hoặc tách.
- Customer/vendor được gộp hoặc tách.
- SKU thay thế, đổi revision hoặc ngừng sử dụng.
- Kho chuyển địa điểm hoặc thay đổi phạm vi pháp nhân.
- ERP mới nâng cấp hoặc chuyển sang target system khác.
- Một mapping tạm thời được thay bằng mapping chính thức.

Nếu chỉ ghi mapping hiện tại, tra cứu một chứng từ năm trước có thể trả về mã mới không đúng với thời điểm giao dịch. Vì vậy cần valid_from/valid_to và quy tắc tra cứu “as of date”.

### 8.2. Phân biệt thời gian hiệu lực và thời gian ghi nhận

- **Valid time:** khoảng thời gian quan hệ mapping có hiệu lực trong nghiệp vụ.
- **Transaction time:** thời điểm bản ghi mapping được tạo/sửa trong kho crosswalk.

Ví dụ mapping có hiệu lực từ 01/07 nhưng được steward nhập ngày 05/07. Hệ thống cần lưu cả hai thời điểm để biết quan hệ được áp dụng cho giao dịch nào và khi nào tổ chức biết/thay đổi thông tin đó.

### 8.3. Không ghi đè mapping cũ

Khi target ID thay đổi, tạo version mới hoặc bản ghi mới có effective date. Đánh dấu bản cũ là superseded/expired và giữ lịch sử. Không cập nhật target ID cũ tại chỗ nếu việc đó làm mất khả năng truy vết giao dịch đã migrate.

### 8.4. Tra cứu theo ngày

Một yêu cầu lookup nên có thể truyền ngày giao dịch hoặc ngày cần xác định mapping. Ví dụ:

| Source ID | Target ID | Valid from | Valid to |
|---|---|---|---|
| ITEM-009 | MAT-100 | 01/01/2026 | 30/06/2027 |
| ITEM-009 | MAT-220 | 01/07/2027 | (trống) |

Tra cứu giao dịch ngày 15/06/2027 trả MAT-100; giao dịch ngày 15/07/2027 trả MAT-220. Nếu không truyền ngày, API phải định nghĩa rõ là trả mapping hiện hành hay yêu cầu caller cung cấp as-of date.

### 8.5. Xử lý mapping bị sửa hồi tố

Nếu phát hiện mapping trước đây sai, không xóa lịch sử. Ghi nhận:

- Mapping sai và khoảng thời gian bị ảnh hưởng.
- Mapping đúng và effective date theo quyết định.
- Ngày phát hiện, người báo, owner xác nhận.
- Giao dịch/report đã bị tác động.
- Cần sửa dữ liệu đích, tạo journal/điều chỉnh hay chỉ sửa tra cứu?
- Quyết định hồi tố và người phê duyệt.

Một sửa đổi mapping không tự động đồng nghĩa phải sửa lại mọi chứng từ cũ. Phải phân biệt lỗi hiển thị, lỗi tham chiếu và lỗi ghi nhận nghiệp vụ.

## 9. Tra cứu một chiều, tra cứu ngược và nhiều kết quả

### 9.1. Source-to-target lookup

Tra cứu từ ID cũ sang ID mới thường dùng khi:

- Import dữ liệu legacy.
- Nhận event từ hệ thống cũ hoặc hệ thống ngoài.
- Người dùng tìm chứng từ bằng mã cũ.
- Xử lý ticket và báo cáo lịch sử.

Khóa tra cứu nên gồm source system, source object type, source tenant/namespace, source ID và ngày hiệu lực nếu có.

### 9.2. Target-to-source reverse lookup

Tra cứu ngược từ mã ERP mới về mã cũ hữu ích khi:

- Hỗ trợ người dùng có tài liệu cũ.
- Đối soát báo cáo nguồn–đích.
- Gửi phản hồi tới hệ thống tích hợp vẫn dùng mã legacy.
- Truy xuất lịch sử và archive.

Một target ID có thể có nhiều source ID do gộp. Reverse lookup phải trả danh sách kèm source system, trạng thái, mapping type và effective period; không chọn tùy tiện một source ID làm “mã cũ”.

### 9.3. Lookup một-nhiều

Nếu source ID ánh xạ tới nhiều target ID, API cần trả nhiều candidate và điều kiện. Ví dụ:

~~~json
{
  "source_system": "LEGACY_ERP",
  "source_object_type": "ITEM",
  "source_id": "ITEM-OLD-9",
  "mapping_status": "ACTIVE",
  "results": [
    {"target_id": "MAT-100", "condition": "variant=SMALL"},
    {"target_id": "MAT-101", "condition": "variant=MEDIUM"},
    {"target_id": "MAT-102", "condition": "variant=LARGE"}
  ]
}
~~~

Đây là payload minh họa. Nếu caller không cung cấp variant hoặc transaction context, kết quả phải báo ambiguous/multiple matches thay vì trả về phần tử đầu tiên.

### 9.4. Lookup không tìm thấy

Phân biệt:

- Không có mapping record.
- Có mapping nhưng đang pending approval.
- Mapping bị blocked do dữ liệu sai.
- Mapping đã retired/archived.
- Mapping chưa có hiệu lực hoặc đã hết hiệu lực.
- Có nhiều mapping nhưng thiếu điều kiện phân biệt.

Mỗi trạng thái cần mã lỗi/response rõ để hệ thống gọi quyết định retry, hold, route exception hoặc báo người dùng.

### 9.5. Cache và hiệu lực

Cache lookup giúp giảm tải nhưng có nguy cơ trả mapping cũ sau khi đổi mã. Cần:

- Cache key bao gồm namespace, object type, ID và as-of date nếu cần.
- TTL phù hợp mức độ thay đổi.
- Invalidate khi mapping được approve/activate/supersede.
- Không cache kết quả pending/blocked như mapping hợp lệ.
- Ghi mapping version vào response/log để điều tra.

## 10. Thiết kế API và giao diện tra cứu

### 10.1. API lookup tham chiếu

Một API có thể nhận:

~~~http
GET /crosswalk/v1/lookup
  ?sourceSystem=LEGACY_ERP
  &sourceObjectType=CUSTOMER
  &sourceId=C00125
  &legalEntity=VN01
  &asOfDate=2027-06-30
~~~

Response nên chứa:

- Source namespace và source ID đã nhận.
- Target system/object/ID hoặc danh sách candidate.
- Mapping type, status, effective date và version.
- Rule ID hoặc lý do kết quả.
- Correlation ID để truy log.
- Trạng thái rõ nếu không có mapping/ambiguous/blocked.

### 10.2. Nguyên tắc API

- Xác thực caller và giới hạn quyền theo source/target system.
- Validate object type, namespace và ngày.
- Không tiết lộ dữ liệu nhạy cảm trong lỗi.
- Có pagination cho reverse lookup nhiều kết quả.
- Có rate limit, timeout và monitoring.
- Idempotent với request tra cứu; không tạo mapping mới từ lookup.
- Version API và quản lý breaking change.
- Ghi log có correlation ID nhưng không log toàn bộ PII không cần thiết.

### 10.3. Giao diện tra cứu cho người dùng

Một màn hình crosswalk có thể cho phép tìm theo:

- Mã cũ, mã mới hoặc mã từ hệ thống cụ thể.
- Loại đối tượng, pháp nhân, source system.
- Ngày giao dịch/as-of date.
- Trạng thái mapping và loại quan hệ.

Kết quả nên hiển thị source ID, target ID, mô tả, hệ thống, hiệu lực, mapping type, owner và trạng thái. Với mapping 1:N hoặc N:M, hiển thị điều kiện để người dùng hiểu vì sao có nhiều kết quả.

### 10.4. Phân biệt lookup và maintenance

Người dùng tra cứu thường không nên có quyền sửa mapping. Quyền tạo/sửa/duyệt/activate mapping phải được tách theo stewardship. Màn hình lookup có thể cho phép gửi yêu cầu sửa nhưng phải tạo ticket/change request, không cập nhật trực tiếp dữ liệu có thẩm quyền.

## 11. Quản trị mapping: owner, steward và phê duyệt

### 11.1. Ai sở hữu mapping?

Crosswalk liên quan nhiều domain nên không thể để riêng đội kỹ thuật tự quyết toàn bộ. Vai trò mẫu:

| Vai trò | Trách nhiệm |
|---|---|
| Business data owner | Xác nhận hai record có cùng ý nghĩa nghiệp vụ hay không |
| Data steward | Chuẩn hóa, tạo mapping, xử lý candidate và duy trì chất lượng |
| Functional lead | Kiểm tra tác động quy trình, thuế, kế toán, tồn kho hoặc bán/mua |
| Migration lead | Quản lý batch, transformation, cutover và đối soát |
| Integration owner | Xác nhận namespace, API, chiều truyền và consumer |
| Security/privacy owner | Xác nhận quyền truy cập và trường nhạy cảm |
| ERP master data admin | Cập nhật record/mapping theo quyền được cấp |
| Internal audit/compliance | Rà soát bằng chứng và kiểm soát theo phạm vi |

Owner thực tế tùy tổ chức. Cần ghi tên vai trò, không chỉ ghi “IT” hoặc “business” chung chung.

### 11.2. Vòng đời một mapping

~~~mermaid
flowchart TD
    A["Phát hiện source ID"] --> B["Tìm candidate / áp rule"]
    B --> C{"Mapping rõ và đủ bằng chứng?"}
    C -->|Có| D["Tạo mapping draft"]
    C -->|Không| E["Exception queue / data steward"]
    E --> F["Làm rõ, bổ sung bằng chứng"]
    F --> D
    D --> G["Owner/functional review"]
    G --> H{"Được duyệt?"}
    H -->|Không| I["Reject / trả bổ sung"]
    H -->|Có| J["Activate theo effective date"]
    J --> K["Lookup / migration / integration"]
    K --> L["Monitor và reconcile"]
    L --> M["Supersede/retire khi có thay đổi"]
~~~

### 11.3. Các trạng thái mapping

| Trạng thái | Ý nghĩa | Được dùng cho giao dịch? |
|---|---|---|
| DRAFT | Đang soạn, chưa review | Không |
| PENDING_REVIEW | Chờ owner/steward xác nhận | Không |
| APPROVED | Được duyệt nhưng chưa đến ngày hiệu lực | Chưa, trừ khi policy cho phép |
| ACTIVE | Có hiệu lực và đủ điều kiện tra cứu | Có |
| BLOCKED | Tạm ngăn sử dụng do sai lệch/rủi ro | Không |
| SUPERSEDED | Được thay bởi mapping version mới | Chỉ phục vụ lịch sử/as-of |
| EXPIRED | Hết hiệu lực | Chỉ tra cứu lịch sử |
| RETIRED | Đối tượng nguồn/đích đã nghỉ, không dùng mới | Theo policy |
| UNMAPPED | Đã xác nhận không có target phù hợp | Không |

Trạng thái phải được định nghĩa rõ và nhất quán giữa database, API, giao diện và báo cáo. Không dùng một trường boolean active để biểu diễn tất cả trường hợp.

### 11.4. Quy trình tạo và thay đổi

1. Người yêu cầu gửi source ID, source system, object type, lý do và ví dụ giao dịch.
2. Steward kiểm tra namespace, dữ liệu trùng và mapping hiện có.
3. Owner xác nhận business identity và cardinality.
4. Functional lead kiểm tra tác động tới giao dịch mở, sổ, tồn, quyền và báo cáo.
5. Steward tạo draft, rule, effective date và evidence reference.
6. Người duyệt độc lập phê duyệt theo DoA dữ liệu.
7. Hệ thống activate theo ngày hiệu lực, tạo version và audit event.
8. Tích hợp/cache được cập nhật; báo cáo exception được đóng.

Không cho người tạo tự duyệt mapping rủi ro cao hoặc tự sửa target ID đang được dùng trong production mà không có review.

## 12. Kiểm soát chất lượng và tính toàn vẹn crosswalk

### 12.1. Các rule kiểm tra

- Source namespace + object type + source ID phải xác định được phạm vi duy nhất.
- Mapping ACTIVE phải có target ID hợp lệ, trừ loại mapping được định nghĩa khác.
- Valid_from phải nhỏ hơn hoặc bằng valid_to.
- Không có hai mapping ACTIVE chồng thời gian cho cùng khóa nguồn nếu policy yêu cầu 1:1 tại thời điểm.
- Mapping SPLIT phải có điều kiện phân biệt hoặc trả về nhiều kết quả rõ.
- Mapping MERGED phải giữ được mọi source ID và evidence.
- Target ID phải tồn tại trong hệ thống đích hoặc catalog được xác nhận.
- Mapping không được trỏ tới target bị blocked/retired nếu không có ngoại lệ.
- Không có vòng lặp khi mapping xuyên nhiều hệ thống.
- Mọi thay đổi có owner, version, reason và audit.

### 12.2. Unique constraint và cardinality

Không áp một unique constraint chung lên target ID vì N:1 cho phép nhiều source ID trỏ tới cùng target. Ngược lại, nếu domain yêu cầu 1:1, có thể cần unique constraint theo target namespace + object type + target ID trong khoảng hiệu lực.

Với 1:N, khóa nguồn có thể có nhiều dòng, nhưng điều kiện mapping phải khác nhau và không chồng lấn. Với N:M, cần bridge relation hoặc rule cụ thể. Các constraint phải phản ánh policy nghiệp vụ, không chỉ tiện cho database.

### 12.3. Phát hiện orphan và mapping sai

Định kỳ kiểm tra:

- Source ID không tồn tại trong snapshot nguồn.
- Target ID không tồn tại hoặc đã bị retire.
- Mapping ACTIVE nhưng thiếu owner/evidence.
- Giao dịch mới gửi source ID không có mapping.
- Nhiều mapping cùng khớp một request.
- Một source ID đổi target mà không có effective date/version.
- Mapping được dùng bởi giao dịch ngoài khoảng hiệu lực.
- Target record bị gộp/tách nhưng crosswalk chưa cập nhật.

### 12.4. Đối soát số lượng và tác động

Đối soát theo:

- Count source IDs được chọn, mapped, unmapped, rejected và archived.
- Count target IDs được tạo, dùng chung hoặc nhận nhiều source IDs.
- Tổng số giao dịch/line được liên kết bằng mapping.
- Giá trị tài chính/số lượng tồn theo nhóm mapping.
- Số giao dịch không tìm được mapping hoặc dùng mapping sai thời điểm.
- Số lượng mapping 1:N/N:M cần điều kiện bổ sung.

Không chỉ kiểm tra số dòng bảng crosswalk. Một mapping có thể đúng về mặt record nhưng sai tác động nghiệp vụ nếu gộp nhầm hai khách hàng hoặc trỏ sai pháp nhân.

## 13. Sử dụng crosswalk trong migration và tích hợp

### 13.1. Migration batch

Trong mỗi batch:

1. Trích xuất source record và source ID nguyên gốc.
2. Xác định namespace, object type, pháp nhân và ngày áp dụng.
3. Tra crosswalk theo mapping version/effective date được duyệt.
4. Chuyển target ID vào target payload, đồng thời giữ source ID/reference.
5. Ghi batch ID, mapping version và transformation rule.
6. Nạp target record và lưu target ID thực tế.
7. Đối soát source-to-target, lỗi, duplicate và record không mapping.
8. Đóng batch chỉ khi owner xác nhận.

Không tra mapping hiện hành khi replay một batch lịch sử nếu mapping đã thay đổi; phải dùng version hoặc as-of date đúng với lần migration đó.

### 13.2. Giao dịch đến sau cutover

Một số hệ thống ngoài có thể gửi mã cũ trong thời gian chuyển tiếp. Cần xác định:

- Nguồn nào còn được phép gửi legacy ID và đến ngày nào.
- Mapping có thể tra cứu theo source system/tenant nào.
- Nếu không có mapping thì hold, reject hay đưa exception queue?
- Ai xử lý và thời gian SLA?
- Có chặn source ID đã retired hoặc bị blocked không?
- Khi chuyển hẳn sang mã mới, cách thu hồi legacy ID ở caller ra sao?

Không để API tự fallback sang tìm theo tên nếu lookup ID thất bại; điều đó có thể liên kết sai khách hàng/vật tư.

### 13.3. Tích hợp hai chiều

Nếu ERP gửi target ID tới WMS nhưng WMS cần mã riêng, cần mapping theo chiều target-to-WMS. Crosswalk nên mô hình hóa rõ cặp source/target cho từng integration context, hoặc dùng canonical ID ở giữa cùng các external reference.

Không giả định một mapping ERP↔WMS có thể dùng cho mọi đối tác. Một mã ERP có thể tương ứng các mã khác nhau ở từng warehouse, tenant hoặc channel.

### 13.4. Idempotency và replay

Mapping lookup phải ổn định trong một giao dịch. Nếu event được retry sau timeout, cần biết mapping version nào đã được dùng lần đầu. Lưu target ID và mapping version cùng transaction/event ID để lần replay không tự chuyển sang một target khác do crosswalk vừa thay đổi.

### 13.5. Crosswalk và archive

Khi archive chứng từ cũ, giữ source ID, target ID nếu đã migrate, archive ID và quan hệ chứng từ. Người dùng có thể bắt đầu từ mã cũ, tìm target record hiện tại hoặc mở hồ sơ archive. Nếu source ID không còn được phép dùng trong giao dịch mới, lookup vẫn có thể hoạt động ở chế độ tra cứu lịch sử.

## 14. Tích hợp crosswalk với data warehouse và báo cáo

### 14.1. Báo cáo lịch sử cần nối mã

Khi ERP mới dùng mã mới nhưng BI vẫn phân tích nhiều năm dữ liệu legacy, crosswalk giúp:

- Nối số liệu lịch sử với mã hiện tại.
- Nhóm nhiều source ID đã gộp thành một target ID.
- Hiển thị lịch sử thay đổi và ngày hiệu lực.
- Giải thích vì sao một mã nguồn không có mã đích.
- Drill-down từ dashboard tới chứng từ nguồn hoặc archive.

### 14.2. Tránh thay đổi lịch sử báo cáo ngoài ý muốn

Nếu mapping được cập nhật hôm nay, báo cáo quá khứ có thể thay đổi khi dùng mapping hiện hành. Cần chọn một trong hai cách:

- **As-was:** dùng mapping có hiệu lực tại thời điểm giao dịch hoặc tại thời điểm báo cáo đã phát hành.
- **As-is/restated:** dùng mapping hiện hành để tái phân loại lịch sử theo cấu trúc mới.

Hai cách trả lời câu hỏi khác nhau. Báo cáo pháp định/đã phát hành thường cần bảo toàn phiên bản đã chốt; báo cáo quản trị có thể cho phép restate nhưng phải gắn version và ghi rõ.

### 14.3. Dimension bridge

Với mapping phức tạp, data warehouse có thể dùng bridge table để nối fact với một hoặc nhiều dimension đích, kèm effective date và allocation weight nếu có. Không nhân bản fact thành nhiều dòng mà không có quy tắc phân bổ; tổng tiền có thể bị đếm nhiều lần.

### 14.4. Báo cáo chất lượng mapping

Dashboard quản trị có thể hiển thị:

- Tỷ lệ source ID đã được map và được owner duyệt.
- Mapping pending/blocked/unmapped theo domain và pháp nhân.
- Mapping sắp hết hiệu lực hoặc thiếu target.
- Mapping 1:N/N:M chưa có điều kiện phân biệt.
- Giao dịch tích hợp bị reject do mapping.
- Số lượng mapping thay đổi sau go-live.
- Tỷ lệ lookup không tìm thấy hoặc trả nhiều kết quả.

## 15. Bảo mật và kiểm soát truy cập crosswalk

Crosswalk có thể tiết lộ quan hệ giữa customer, vendor, nhân viên, tài khoản, pháp nhân hoặc mã nội bộ. Không mặc định bảng mapping là dữ liệu công khai chỉ vì nó chứa ID.

### 15.1. Quyền theo vai trò

| Vai trò | Quyền có thể cấp | Kiểm soát |
|---|---|---|
| End user | Lookup trong phạm vi được phép | Không xem mapping của domain/pháp nhân ngoài quyền |
| Data steward | Tạo draft, đề xuất sửa, xử lý exception | Không tự duyệt mapping nhạy cảm |
| Business owner | Xác nhận identity/cardinality và approve theo thẩm quyền | Ghi audit và phạm vi duyệt |
| Integration service | Lookup namespace/object được cấu hình | Service identity, rate limit, không truy cập toàn bộ catalog |
| Migration team | Đọc mapping theo batch và ghi kết quả load | Quyền tạm thời, batch-scoped, log |
| Crosswalk administrator | Quản trị schema/index/availability | Không mặc nhiên được xem PII hoặc tự phê duyệt |
| Audit/compliance | Đọc lịch sử và bằng chứng theo nhiệm vụ | Export có kiểm soát |

### 15.2. Bảo vệ dữ liệu nhạy cảm

- Không đưa tên, địa chỉ, mã số thuế hoặc tài khoản ngân hàng vào log nếu chỉ cần ID.
- Mã hóa dữ liệu nhạy cảm khi truyền và lưu.
- Hạn chế export hàng loạt; ghi người xuất, mục đích và phạm vi.
- Dùng masked/synthetic data ở môi trường DEV/TEST.
- Quản lý service token trong vault, không lưu trong file mapping.
- Rà soát quyền và thu hồi tài khoản hết nhiệm vụ.

### 15.3. Audit trail

Lưu ai tạo/sửa/duyệt/activate/blocked/supersede mapping, trước–sau thay đổi, thời gian, lý do, version, source batch, evidence và các giao dịch đã dùng mapping. Không cho admin xóa lịch sử để che sai sót; việc sửa dữ liệu cần tạo phiên bản mới.

## 16. Lưu trữ, hiệu năng và vận hành dịch vụ lookup

### 16.1. Chọn nơi lưu crosswalk

Tùy quy mô và kiến trúc, crosswalk có thể được lưu trong:

- Bảng master/reference trong ERP nếu chỉ phục vụ một sản phẩm và có cơ chế phù hợp.
- Cơ sở dữ liệu MDM/reference data dùng chung.
- Integration platform/iPaaS khi mapping chủ yếu phục vụ các luồng tích hợp.
- Dịch vụ crosswalk độc lập khi nhiều hệ thống cần tra cứu hai chiều và quản lý phiên bản.

Quyết định dựa trên số hệ thống, lưu lượng, ownership, yêu cầu availability, quyền truy cập, khả năng versioning và cách tránh tạo nhiều bản mapping mâu thuẫn. Không tạo một service mới nếu ERP/MDM hiện có đã đáp ứng đầy đủ và có owner rõ.

### 16.2. Index và khóa tra cứu

Các index thường cần:

- Source namespace + object type + source ID + valid date.
- Target namespace + object type + target ID.
- Mapping status + effective date + domain.
- Source batch ID hoặc rule ID cho đối soát.

Với mapping 1:N, có thể cần index theo source ID và các điều kiện variant/plant/channel. Với reverse lookup, index target ID để tìm tất cả source IDs. Tránh index quá nhiều trường không có truy vấn thực tế vì làm tăng chi phí cập nhật.

### 16.3. Tránh trả mapping không xác định

Một lookup chỉ được trả về một target ID khi:

- Namespace/object type khớp.
- Mapping có hiệu lực tại ngày yêu cầu.
- Trạng thái cho phép sử dụng.
- Điều kiện bổ sung đã được cung cấp và chỉ ra một kết quả.
- Không có xung đột mapping hoặc version.

Nếu không thỏa, trả trạng thái NOT_FOUND, PENDING, BLOCKED, EXPIRED hoặc AMBIGUOUS tùy trường hợp. Không chọn kết quả đầu tiên theo thứ tự database.

### 16.4. Ví dụ truy vấn as-of

~~~sql
SELECT target_system,
       target_object_type,
       target_id,
       mapping_type,
       mapping_version
FROM entity_crosswalk
WHERE source_system = :source_system
  AND source_object_type = :source_object_type
  AND source_tenant = :source_tenant
  AND source_id = :source_id
  AND mapping_status = 'ACTIVE'
  AND valid_from <= :as_of_date
  AND (valid_to IS NULL OR valid_to >= :as_of_date);
~~~

Truy vấn là ví dụ logic. Hệ thống thực tế phải bổ sung legal entity, condition key, target scope và xử lý nhiều kết quả. Nếu trả về hơn một dòng trong trường hợp policy yêu cầu 1:1, đó là lỗi dữ liệu hoặc thiếu điều kiện; không tự lấy một dòng.

### 16.5. Availability và xử lý khi dịch vụ mapping lỗi

Nếu crosswalk là dependency của giao dịch ERP, cần xác định:

- Có được phép dùng cache đã xác thực khi service tạm ngừng không?
- Cache version nào được xem là an toàn và trong bao lâu?
- Giao dịch mới không có mapping sẽ hold hay reject?
- Có hàng đợi retry và dead-letter queue không?
- Ai trực xử lý lỗi mapping và SLA?
- Làm sao tránh dùng mapping cũ sau khi bị block?

Không nên fallback bằng cách đoán target ID hoặc fuzzy match trực tiếp trong luồng ghi sổ/tồn kho. Khi mapping không xác định, giữ giao dịch ở trạng thái an toàn và chuyển exception.

## 17. Quản lý thay đổi crosswalk sau cutover

### 17.1. Các nguyên nhân thay đổi

- Phát hiện trùng lặp hoặc gộp nhầm.
- Pháp nhân, tổ chức hoặc kho thay đổi.
- Mã vật tư được thay thế hoặc tách variant.
- Hệ thống ngoài đổi namespace/API.
- ERP mới tạo mã đích khác với dự kiến.
- Mapping tạm thời cần thay bằng mapping chính thức.
- Sửa lỗi dữ liệu đã ảnh hưởng giao dịch hoặc báo cáo.

### 17.2. Change request cho mapping

Một yêu cầu thay đổi nên ghi:

1. Source namespace, object type, source ID và target hiện tại.
2. Mapping mới đề xuất, cardinality và effective date.
3. Lý do, dữ liệu bằng chứng và owner.
4. Các giao dịch, batch, interface, report và archive bị ảnh hưởng.
5. Quyết định giữ lịch sử, sửa hồi tố hay chỉ áp dụng tương lai.
6. Test cần chạy, approver và change window.
7. Kế hoạch cập nhật cache/consumer và thông báo.
8. Cách quay lui hoặc tạo mapping bù nếu thay đổi sai.

### 17.3. Không sửa mapping đang dùng mà không phân tích tác động

Trước khi đổi target ID, tìm các transaction/event đã dùng mapping đó. Nếu giao dịch đã post, crosswalk mới không tự động thay đổi chứng từ cũ. Có thể cần:

- Giữ mapping cũ để tra cứu as-was.
- Tạo mapping mới với valid_from mới.
- Chặn source ID cũ cho giao dịch mới.
- Tạo correction/reversal trong ERP theo quy trình nghiệp vụ nếu đã ghi nhận sai.
- Cập nhật consumer và báo cáo có phê duyệt.

### 17.4. Giám sát drift giữa hệ thống

Định kỳ so sánh crosswalk với master data thực tế:

- Target ID đã bị đổi/xóa/blocked.
- External reference trong ERP khác crosswalk.
- Source system vẫn gửi mã retired.
- Một source ID xuất hiện trong nhiều namespace chưa khai báo.
- Mapping ACTIVE nhưng không có giao dịch sử dụng trong thời gian dài.
- Mapping được dùng ngoài effective period.

Drift report cần phân biệt mapping lỗi với thay đổi hợp lệ chưa được đồng bộ.

## 18. Kiểm thử SIT/UAT cho bảng đối chiếu

### 18.1. Ma trận test mẫu

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| XW-01 | Lookup 1:1 bằng source namespace và ID hợp lệ | Trả đúng target ID và mapping version |
| XW-02 | Hai hệ thống có cùng source ID nhưng object type khác | Không trả nhầm record |
| XW-03 | Nhiều source ID cùng target ID (merge) | Reverse lookup trả đầy đủ các source IDs |
| XW-04 | Một source ID có nhiều target IDs (split) | Trả nhiều candidate/condition; không chọn tùy tiện |
| XW-05 | Lookup as-of trước/sau ngày đổi mapping | Trả đúng target theo effective date |
| XW-06 | Mapping pending hoặc blocked | Không được dùng cho giao dịch mới |
| XW-07 | Không có mapping | Trả NOT_FOUND và tạo exception theo policy |
| XW-08 | Mapping 1:1 bị trùng/chồng thời gian | Validation chặn hoặc cảnh báo theo rule |
| XW-09 | Target ID đã retired | Không trả như mapping ACTIVE |
| XW-10 | Mapping được sửa sau khi event đã xử lý | Replay dùng đúng mapping version đã lưu |
| XW-11 | Cache chưa được invalidate sau change | Hệ thống phát hiện/không dùng mapping stale ngoài TTL |
| XW-12 | User không có quyền tra cứu domain nhạy cảm | Truy cập bị từ chối và audit log được ghi |
| XW-13 | Reverse lookup target có nhiều source IDs | Trả danh sách và namespace, không giả định một-một |
| XW-14 | Migration batch dùng crosswalk version đã chốt | Source-to-target count và lineage đối soát được |
| XW-15 | Import/API gửi mã cũ không hợp lệ | Hold/reject đúng; không fuzzy fallback |
| XW-16 | Mapping thay đổi hồi tố | Lịch sử được giữ và tác động được đánh giá |
| XW-17 | Dịch vụ crosswalk timeout | Retry/hold an toàn, không tạo giao dịch sai |
| XW-18 | Mapping 1:N thiếu condition key | Trả AMBIGUOUS và chuyển xử lý |

### 18.2. Test data cần chuẩn bị

- Mã nguồn trùng giữa hai hệ thống nhưng khác namespace.
- Mã 1:1, N:1, 1:N và N:M.
- Mã không có target, mã retired và mapping blocked.
- Mapping có hai khoảng hiệu lực liên tiếp.
- Mapping có khoảng hiệu lực chồng lấn để kiểm tra validation.
- Target ID không tồn tại hoặc bị retire.
- Source ID có khoảng trắng, ký tự đặc biệt hoặc khác chữ hoa/thường.
- Giao dịch đã xử lý trước khi mapping thay đổi và event replay sau thay đổi.

### 18.3. Tiêu chí nghiệm thu

1. Mỗi mapping có namespace, object type, source ID, target scope, status và owner.
2. Cardinality được mô hình hóa đúng; trường hợp split/multiple match không trả kết quả tùy tiện.
3. Lookup as-of date trả đúng mapping version; lịch sử cũ không bị ghi đè.
4. Mapping ACTIVE có target hợp lệ và đủ phê duyệt/evidence theo policy.
5. Reverse lookup trả đủ quan hệ N:1 và thông tin nguồn.
6. Giao dịch migration/integration lưu được source ID, target ID và mapping version.
7. Exception không mapping/ambiguous/blocked có owner, SLA và báo cáo.
8. Quyền lookup/maintenance/export được kiểm thử theo role và legal entity.
9. Cache, timeout, retry và replay không gây sai target hoặc giao dịch trùng.
10. Đối soát mapping và giao dịch trọng yếu đạt ngưỡng đã phê duyệt.

## 19. Tình huống tổng hợp: hợp nhất khách hàng và tách mã vật tư

### 19.1. Bối cảnh giả định

Doanh nghiệp An Phú thay ERP cũ bằng ERP_NEW. Hai hệ thống bán hàng cũ LEGACY_VN và LEGACY_SG có các mã khách hàng:

| Hệ thống nguồn | Source ID | Tên hiển thị | Mã số thuế/quốc gia |
|---|---|---|---|
| LEGACY_VN | C-100 | Công ty Sao Mai | VN / TAX-7788 |
| LEGACY_VN | C-101 | Sao Mai Co. | VN / TAX-7788 |
| LEGACY_SG | C-100 | Sao Mai Trading | SG / TAX-9912 |

Sau rà soát, C-100 và C-101 trong LEGACY_VN là hai record trùng cùng một thực thể và được gộp thành customer CUS-900 tại VN01. C-100 trong LEGACY_SG là pháp nhân khác, được tạo thành customer CUS-910 tại SG01.

Một mã vật tư OLD-AX9 trước đây dùng chung cho ba kích thước; ERP mới tách thành MAT-AX9-S, MAT-AX9-M và MAT-AX9-L.

### 19.2. Crosswalk khách hàng

| Source system | Source ID | Legal entity | Target ID | Mapping type |
|---|---|---|---|---|
| LEGACY_VN | C-100 | VN01 | CUS-900 | MERGED |
| LEGACY_VN | C-101 | VN01 | CUS-900 | MERGED |
| LEGACY_SG | C-100 | SG01 | CUS-910 | EXACT/TRANSFORMED |

Ví dụ cho thấy cùng source ID C-100 không thể lookup nếu bỏ qua source system và legal entity. Hai record VN được gộp, nhưng record SG không liên quan dù mã trùng.

### 19.3. Crosswalk vật tư

| Source system | Source ID | Điều kiện | Target ID |
|---|---|---|---|
| LEGACY_ERP | OLD-AX9 | Variant = S | MAT-AX9-S |
| LEGACY_ERP | OLD-AX9 | Variant = M | MAT-AX9-M |
| LEGACY_ERP | OLD-AX9 | Variant = L | MAT-AX9-L |

Khi một giao dịch cũ chỉ có OLD-AX9 mà không có variant, lookup phải trả AMBIGUOUS. Người dùng cần kiểm tra line description, serial/lot, packing specification hoặc hồ sơ nguồn để xác định target. Không tự gán về MAT-AX9-M chỉ vì đó là kích thước bán nhiều nhất.

### 19.4. Những kiểm tra trước khi activate

- Business owner xác nhận C-100 và C-101 tại LEGACY_VN là cùng thực thể.
- Finance xác nhận công nợ, payment, credit limit và chứng từ mở được xử lý đúng khi gộp.
- Legal/tax xác nhận C-100 tại LEGACY_SG là pháp nhân riêng.
- Master data owner xác nhận thuộc tính và role customer ở ERP_NEW.
- Product owner xác nhận điều kiện variant và UoM cho OLD-AX9.
- Mapping có effective date, source batch, evidence, owner và approver.
- Test reverse lookup, lookup theo pháp nhân và trường hợp thiếu variant.

### 19.5. Đối soát sau migration

Đối với khách hàng, so sánh số record nguồn được phân loại, số target tạo mới, số source IDs gộp, số record bị archive và số exception. Đối với vật tư, đối chiếu số lượng tồn theo từng variant/lot/serial; không chỉ so tổng số lượng OLD-AX9 với tổng ba mã mới nếu conversion factor hoặc UoM khác nhau.

## 20. Kế hoạch triển khai crosswalk trong dự án ERP

### 20.1. Các giai đoạn

| Giai đoạn | Công việc | Đầu ra |
|---|---|---|
| Discovery | Inventory hệ thống, namespace, domain, ID và consumer | Source system catalog, data inventory |
| Profiling | Phát hiện trùng, thiếu, sai định dạng và quan hệ bất thường | Data quality report |
| Design | Xác định cardinality, key, effective date, schema và lookup | Crosswalk data model, mapping rules |
| Mapping preparation | Tạo candidate, normalize, matching và xử lý exception | Draft crosswalk, exception queue |
| Business validation | Owner xác nhận identity, gộp/tách và hiệu lực | Approved mapping set |
| Build/configure | Tạo table/API/index, access, audit và cache | Crosswalk service/table baseline |
| Rehearsal | Chạy mapping trên batch thử, đo lỗi và đối soát | Reconciliation report, defect list |
| Cutover | Chốt version, load mapping và kiểm tra giao dịch đầu tiên | Cutover manifest, sign-off |
| Hypercare | Theo dõi lookup miss, ambiguous, drift và ticket | Dashboard, issue log, handover |

### 20.2. Quản lý version mapping theo batch

Mỗi migration batch nên lưu:

- Batch ID và extract cutoff.
- Source system/tenant/object type.
- Crosswalk version hoặc snapshot ID.
- Transformation rule version.
- Record count và exception count.
- Người chạy, thời điểm, target environment.
- Reconciliation status và owner sign-off.

Không để batch đầu dùng mapping version 1 và batch delta dùng version 3 mà không ghi rõ. Nếu mapping thay đổi giữa hai batch, phải phân tích record đã nạp và cách xử lý nhất quán.

### 20.3. Cutover checklist cho crosswalk

1. Freeze mapping set hoặc chốt version được phê duyệt.
2. Export snapshot và checksum/manifest.
3. Kiểm tra uniqueness, cardinality, effective date và target existence.
4. Nạp mapping vào production/reference service.
5. Warm cache hoặc invalidate cache cũ.
6. Kiểm thử lookup hai chiều, 1:N, N:1 và not-found.
7. Chạy smoke test tích hợp với source ID cũ.
8. Xác minh giao dịch lưu source ID, target ID và mapping version.
9. Theo dõi exception queue và lookup failure.
10. Owner ký xác nhận và mở luồng giao dịch theo kế hoạch.

### 20.4. Rollback và xử lý mapping lỗi

Nếu phát hiện mapping sai sau cutover:

- Block mapping sai để ngăn giao dịch mới dùng tiếp.
- Xác định tất cả transaction/event đã dùng mapping version đó.
- Phân biệt lỗi lookup, lỗi tham chiếu và lỗi đã ghi nhận nghiệp vụ.
- Tạo mapping version sửa với effective date phù hợp.
- Sửa/đảo giao dịch theo quy trình ERP nếu cần.
- Replay các event bị hold sau khi mapping đã được duyệt.
- Đối soát lại số lượng, giá trị và quan hệ.
- Ghi incident/change ID và cập nhật test để ngăn tái diễn.

Không chỉ thay target ID trong bảng rồi coi dữ liệu production đã được sửa. Giao dịch đã post hoặc phát hành có thể cần xử lý riêng.

## 21. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long triển khai ERP mới cho hai pháp nhân ML-VN và ML-SG. Ba hệ thống nguồn có danh mục như sau:

| Source system | Object type | Source ID | Mô tả |
|---|---|---|---|
| LEGACY_VN | CUSTOMER | C-001 | Minh Long Việt Nam |
| LEGACY_VN | CUSTOMER | C-002 | Minh Long VN |
| LEGACY_SG | CUSTOMER | C-001 | Minh Long Trading SG |
| OLD_WMS | ITEM | AX-09 | Vật tư trục AX, chưa có variant |
| OLD_WMS | ITEM | AX-09-S | Vật tư trục AX cỡ nhỏ |
| OLD_WMS | ITEM | AX-09-L | Vật tư trục AX cỡ lớn |
| LEGACY_ERP | GL_ACCOUNT | 5110 | Doanh thu hàng hóa |
| LEGACY_ERP | GL_ACCOUNT | 5111 | Doanh thu dịch vụ |
| LEGACY_ERP | GL_ACCOUNT | 5119 | Doanh thu khác |

Sau khi xác minh, C-001 và C-002 trong LEGACY_VN là cùng một khách hàng và được gộp thành CUS-100 tại ML-VN. C-001 trong LEGACY_SG là một thực thể khác, được map thành CUS-220 tại ML-SG. Vật tư AX-09 trong OLD_WMS cần tách thành MAT-AX-S và MAT-AX-L theo variant; các mã AX-09-S và AX-09-L có thể được map tương ứng. Finance đang xem xét gộp 5110 và 5119 vào tài khoản mới REV-GOODS, còn 5111 vào REV-SERVICE. Một số giao dịch cũ có ngày chứng từ trước cutover nhưng được gửi đến sau cutover.

**Yêu cầu:**

1. Thiết kế khóa namespace cho từng loại source ID để tránh C-001 của hai hệ thống bị nhầm.
2. Lập các dòng crosswalk cho customer, item và GL account; ghi mapping type, status, effective date và evidence cần có.
3. Xác định cách tra cứu AX-09 khi thiếu variant và cách xử lý giao dịch đến muộn.
4. Nêu trường hợp reverse lookup CUS-100 và giải thích vì sao phải trả hai source IDs.
5. Xác định rule/condition cho mapping tài khoản 5110, 5111 và 5119; ai phải phê duyệt?
6. Thiết kế tối thiểu sáu test case gồm namespace, merge, split, effective date, blocked mapping và replay event.
7. Đề xuất báo cáo đối soát mapping và giao dịch đã dùng mapping.
8. Nêu cách xử lý nếu sau go-live phát hiện C-002 thực ra là một pháp nhân khác và không nên gộp.

### 21.1. Gợi ý tự đối chiếu

- C-001 phải phân biệt bằng source system và legal entity/tenant; không dùng source ID đơn lẻ.
- Hai record LEGACY_VN C-001/C-002 có quan hệ N:1 tới CUS-100; reverse lookup CUS-100 trả cả hai source records cùng namespace.
- LEGACY_SG C-001 có mapping độc lập tới CUS-220.
- AX-09 là 1:N; thiếu variant thì trả AMBIGUOUS và chuyển steward, không tự chọn target. AX-09-S và AX-09-L có thể map 1:1 nếu owner xác nhận đúng quy cách.
- GL mapping cần Finance xác nhận ý nghĩa tài khoản, báo cáo, thuế, COA group và điều kiện theo transaction type/dimension; không gộp chỉ vì tên gần giống.
- Giao dịch đến muộn dùng mapping as-of ngày nghiệp vụ hoặc version đã lưu khi tạo event, theo policy. Lưu source ID, target ID, mapping version và transaction ID.
- Nếu phát hiện C-002 khác pháp nhân, block mapping gộp cho giao dịch mới, giữ audit history, tạo mapping riêng và đánh giá các giao dịch đã migrate; không xóa dòng cũ.

## 22. Checklist nghiệm thu bảng đối chiếu mã cũ–mới

### Thiết kế và định danh

- [ ] Đã inventory tất cả source systems, tenant/namespace và object types.
- [ ] Source ID, target ID, business key, technical key và external reference được phân biệt.
- [ ] Khóa nguồn bao gồm namespace/object type và legal entity khi cần.
- [ ] Mapping type/cardinality 1:1, N:1, 1:N, N:M, unmapped và retired được định nghĩa.
- [ ] Mapping split có condition key; trường hợp ambiguous không tự chọn.
- [ ] Target ID được xác minh tồn tại và đúng phạm vi.

### Vòng đời và quản trị

- [ ] Có valid_from/valid_to, mapping version và audit history.
- [ ] Mapping không bị ghi đè làm mất quan hệ lịch sử.
- [ ] Có status, owner/steward, evidence và approval.
- [ ] Quy trình tạo/sửa/blocked/supersede/retire được phê duyệt.
- [ ] Mapping nhạy cảm có review độc lập và kiểm soát SoD.
- [ ] Có xử lý legal entity, tenant và dữ liệu nhạy cảm trong quyền lookup.

### Tra cứu và tích hợp

- [ ] Có source-to-target và target-to-source lookup.
- [ ] Lookup hỗ trợ as-of date và trả mapping version.
- [ ] Không tìm thấy, pending, blocked, expired và ambiguous có response riêng.
- [ ] Cache được invalidate/expire khi mapping thay đổi.
- [ ] API có authentication, authorization, rate limit và correlation ID.
- [ ] Giao dịch replay giữ mapping version đã sử dụng.
- [ ] Không fallback fuzzy match cho giao dịch ghi sổ/tồn kho.

### Migration, kiểm thử và đối soát

- [ ] Batch lưu mapping snapshot/version và transformation rule.
- [ ] Có test cho namespace, merge, split, reverse lookup, effective date và not-found.
- [ ] Có test quyền, cache, timeout, retry và late-arriving event.
- [ ] Count source/target, exception, duplicate và orphan được đối soát.
- [ ] Mapping tác động GL, AR/AP, inventory và master data có owner xác nhận.
- [ ] Mapping sai có quy trình block, correction, replay và reconciliation.
- [ ] Dashboard theo dõi pending, unmapped, ambiguous, stale và drift.
- [ ] Cutover manifest, sign-off và runbook đã sẵn sàng.

**Kết quả cần đạt** là mọi mã cũ có thể được tra cứu trong đúng namespace và phạm vi; quan hệ gộp/tách được mô hình hóa minh bạch; lịch sử mapping không bị mất khi thay đổi; các giao dịch migration/tích hợp lưu được ID nguồn, ID đích và version đã dùng; và người dùng có thể giải thích được một mã được chuyển sang mã mới nào, theo điều kiện và quyết định của ai.
