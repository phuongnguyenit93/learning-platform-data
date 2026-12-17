# Chất lượng dữ liệu theo đầy đủ, hợp lệ, duy nhất và nhất quán

## 1. Vì sao chất lượng dữ liệu quyết định thành công của ERP?

ERP liên kết mua hàng, bán hàng, kho, sản xuất, tài chính, tài sản và báo cáo qua cùng các đối tượng dữ liệu. Một mã nhà cung cấp có thể được dùng để tạo đơn mua, nhận hóa đơn, thanh toán và đối chiếu công nợ; một mã vật tư có thể đi qua yêu cầu mua, nhập kho, lệnh sản xuất, xuất bán và định giá tồn. Nếu dữ liệu thiếu, sai định dạng, trùng hoặc mâu thuẫn giữa các phân hệ, quy trình có thể dừng, hạch toán sai, tồn kho lệch hoặc báo cáo không đáng tin.

**Chất lượng dữ liệu (data quality)** là mức độ dữ liệu phù hợp với mục đích sử dụng và các quy tắc đã được thống nhất. Bài này tập trung vào bốn chiều cơ bản:

- **Đầy đủ (completeness):** các trường hoặc bản ghi cần thiết có giá trị theo điều kiện áp dụng.
- **Hợp lệ (validity):** giá trị tuân thủ định dạng, miền giá trị, danh mục tham chiếu và quy tắc nghiệp vụ.
- **Duy nhất (uniqueness):** một đối tượng hoặc sự kiện chỉ được đại diện theo khóa/định danh đã quy định, không có bản ghi trùng ngoài trường hợp được phép.
- **Nhất quán (consistency):** các giá trị và quan hệ dữ liệu không mâu thuẫn với nhau giữa trường, bản ghi, quy trình, hệ thống và thời điểm.

Bốn chiều này liên quan nhưng không thay thế nhau. Một hồ sơ nhà cung cấp có đủ trường, đúng định dạng, không trùng mã nhưng vẫn có thể chứa tài khoản ngân hàng sai; đó là vấn đề độ chính xác (accuracy), một chiều chất lượng khác. Ngược lại, một địa chỉ có thật nhưng bị bỏ trống trong trường bắt buộc là vấn đề completeness. Cần phân biệt chiều đo để chọn đúng cách xử lý.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — chất lượng dữ liệu phải được quản lý từ khảo sát hiện trạng, thiết kế master data, làm sạch và migration đến SIT/UAT, cutover và vận hành.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích và phân biệt bốn chiều chất lượng dữ liệu.
2. Chuyển yêu cầu nghiệp vụ thành quy tắc đo được cho master data và transaction data.
3. Xây dựng chỉ số, mẫu số, ngưỡng và báo cáo chất lượng có thể kiểm tra.
4. Phân tích lỗi dữ liệu theo nguyên nhân, mức độ ảnh hưởng và owner.
5. Thiết kế quy trình phát hiện, phân loại, sửa, phê duyệt và ngăn lỗi tái diễn.
6. Áp dụng các quy tắc trong profiling, cleansing, migration, integration và vận hành ERP.

## 2. Xác định mục đích sử dụng và phạm vi dữ liệu

Không có một điểm chất lượng chung có ý nghĩa cho mọi dữ liệu. Một trường có thể bắt buộc trong quy trình thanh toán nhưng không bắt buộc khi mới tạo yêu cầu báo giá. Một địa chỉ giao hàng có thể cần ở cấp đơn bán, trong khi địa chỉ pháp lý của khách hàng được quản lý ở hồ sơ master. Trước khi đo, phải xác định dữ liệu được dùng ở đâu và quyết định nào phụ thuộc vào nó.

### 2.1. Các miền dữ liệu thường gặp trong ERP

| Miền dữ liệu | Đối tượng ví dụ | Quy trình sử dụng |
|---|---|---|
| Customer | Hồ sơ khách hàng, địa chỉ giao hàng, điều khoản thanh toán | O2C, AR, tín dụng, hóa đơn |
| Supplier | Hồ sơ nhà cung cấp, điều khoản mua, thông tin thanh toán | P2P, AP, thanh toán |
| Material/item | Mã vật tư, mô tả, đơn vị tính, nhóm định giá | Mua, kho, sản xuất, bán |
| Chart of accounts | Tài khoản, nhóm tài khoản, trạng thái hiệu lực | GL, AP, AR, báo cáo |
| Organization | Pháp nhân, plant, kho, cost center, profit center | Phân quyền, định tuyến, hạch toán |
| Employee/user | Nhân viên, người dùng, vai trò và quan hệ tổ chức | HR, workflow, security |
| Pricing/condition | Bảng giá, chiết khấu, điều kiện theo chính sách | Bán hàng, mua hàng, billing |
| Transaction | PO, SO, receipt, shipment, invoice, journal | Giao dịch đầu-cuối |
| Reference data | Currency, UoM, country, payment terms, reason code | Kiểm tra hợp lệ và chuẩn hóa |

### 2.2. Phân biệt master data và transaction data

**Master data** mô tả đối tượng tương đối ổn định được nhiều giao dịch tham chiếu, như khách hàng, nhà cung cấp, vật tư, tài khoản và đơn vị tổ chức. **Transaction data** ghi lại sự kiện cụ thể, như một đơn mua, lần nhận hàng, hóa đơn hoặc bút toán.

Quy tắc chất lượng khác nhau theo lớp:

- Master data cần định danh ổn định, owner, trạng thái, ngày hiệu lực, quy tắc tạo/sửa và kiểm soát trùng.
- Transaction data cần liên kết tới master hợp lệ, trạng thái đúng, khóa giao dịch, số lượng/giá trị hợp lý và quan hệ chứng từ.
- Reference data cần nguồn chuẩn, mã dùng thống nhất, hiệu lực và mapping giữa hệ thống.

### 2.3. Xác định phạm vi đo

Mỗi quy tắc phải ghi:

1. Miền dữ liệu, đối tượng và hệ thống nguồn.
2. Pháp nhân, plant, kho, kênh hoặc quy trình áp dụng.
3. Trường hoặc quan hệ cần kiểm tra.
4. Thời điểm chụp dữ liệu và trạng thái bản ghi được tính.
5. Trường hợp ngoại lệ hợp lệ và điều kiện loại trừ.
6. Người sở hữu quy tắc và người xử lý lỗi.

Không so sánh hai báo cáo chất lượng nếu một báo cáo tính cả hồ sơ inactive, còn báo cáo kia chỉ tính hồ sơ active; hoặc một báo cáo chỉ tính VN01 còn báo cáo kia gộp nhiều pháp nhân.

## 3. Chiều 1 — Đầy đủ (Completeness)

Completeness đo xem dữ liệu cần thiết có hiện diện hay không. Một trường được xem là đầy đủ khi có giá trị đáp ứng điều kiện bắt buộc tại đúng bước quy trình.

### 3.1. Các kiểu thiếu dữ liệu

- **Thiếu trường bắt buộc:** nhà cung cấp active nhưng không có mã số/định danh theo yêu cầu nội bộ.
- **Thiếu bản ghi:** một nhà cung cấp đang có giao dịch nhưng chưa được tạo trong ERP đích.
- **Thiếu quan hệ:** đơn mua có mã nhà cung cấp nhưng thiếu plant nhận hàng hoặc pháp nhân chịu chi phí.
- **Thiếu thành phần:** hồ sơ địa chỉ có số nhà và đường nhưng thiếu quốc gia hoặc tỉnh/thành theo chuẩn.
- **Thiếu lịch sử:** giao dịch đã chuyển nhưng thiếu liên kết tới chứng từ nguồn hoặc tài liệu cần tra cứu.
- **Thiếu theo điều kiện:** trường chỉ bắt buộc khi một điều kiện đúng, ví dụ số tài khoản ngân hàng bắt buộc với phương thức thanh toán chuyển khoản.

### 3.2. Quy tắc completeness phải có điều kiện

Không nên áp dụng “mọi trường phải có giá trị” cho tất cả bản ghi. Ví dụ:

| Đối tượng | Trường | Điều kiện bắt buộc |
|---|---|---|
| Supplier | Legal name | Hồ sơ supplier được tạo |
| Supplier | Tax identifier | Pháp nhân/loại supplier thuộc phạm vi yêu cầu |
| Supplier | Bank account | Supplier được phép nhận thanh toán qua ngân hàng |
| Customer | Delivery address | Đơn bán yêu cầu giao hàng |
| Material | Base UoM | Mọi vật tư có giao dịch tồn kho |
| Material | Shelf-life data | Nhóm vật tư được quản lý hạn sử dụng |
| Purchase order | Receiving plant | PO có giao hàng vật lý |
| Journal | Posting date, entity, account | Mọi journal được phép post |

Giá trị N/A chỉ được chấp nhận nếu có định nghĩa, lý do, người duyệt và quy tắc báo cáo. Không dùng chuỗi N/A, dấu gạch, unknown hoặc 0 để che trường bị thiếu nếu các giá trị đó không có ý nghĩa nghiệp vụ hợp lệ.

### 3.3. Công thức đo

**Completeness rate** = (Số bản ghi thỏa điều kiện có giá trị hợp lệ ở trường / Tổng số bản ghi thỏa điều kiện) × 100%.

Ví dụ: trong 500 supplier active thuộc VN01 cần thanh toán qua ngân hàng, có 475 hồ sơ có thông tin tài khoản theo chuẩn đã duyệt. Completeness của trường này là 475/500 = 95%. Mẫu số không bao gồm supplier inactive hoặc supplier không dùng phương thức thanh toán ngân hàng nếu chính sách đã xác định các trường hợp đó không áp dụng.

Đo ở cấp bản ghi và cấp trường có thể cho kết quả khác nhau. Nếu một supplier có 10 trường bắt buộc và thiếu 1 trường, tỷ lệ completeness theo trường có thể là 90%, nhưng tỷ lệ hồ sơ đạt toàn bộ điều kiện là 0% cho hồ sơ đó. Báo cáo cần nêu rõ cách tính.

## 4. Chiều 2 — Hợp lệ (Validity)

Validity đo giá trị có tuân thủ quy tắc được định nghĩa hay không. Một giá trị có thể không rỗng nhưng vẫn không hợp lệ: ngày 31/02, mã tiền tệ không có trong danh mục, trạng thái không được phép hoặc số lượng âm trong giao dịch không cho phép âm.

### 4.1. Các lớp kiểm tra validity

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Data type | Đúng kiểu dữ liệu? | Ngày phải là date, số lượng phải là numeric |
| Format/pattern | Đúng định dạng? | Mã vật tư theo pattern đã quy định |
| Domain/reference | Giá trị có thuộc danh mục hợp lệ? | Currency, country, UoM, payment term |
| Range | Nằm trong khoảng cho phép? | Discount rate trong ngưỡng được duyệt |
| Business rule | Phù hợp quy tắc nghiệp vụ? | Ngày giao không trước ngày đặt nếu quy trình cấm |
| Cross-field rule | Các trường liên quan có hợp lệ cùng nhau? | Payment method chuyển khoản cần bank detail |
| Temporal validity | Giá trị có hiệu lực tại thời điểm giao dịch? | Cost center còn hiệu lực ở posting date |
| Authorization context | Người dùng có được phép dùng giá trị này? | Plant thuộc phạm vi người tạo PO |

### 4.2. Ví dụ quy tắc

- Currency code phải tồn tại trong reference data và được phép cho pháp nhân.
- Unit of measure phải có mapping hợp lệ khi chuyển đổi giữa đơn vị mua và đơn vị tồn kho.
- Posting date phải thuộc kỳ được phép ghi sổ.
- Supplier status phải cho phép tạo PO tại thời điểm giao dịch.
- Tax code phải phù hợp pháp nhân, loại giao dịch và ngày hiệu lực theo chính sách được duyệt.
- Quantity phải tuân thủ quy tắc dấu và đơn vị; hàng trả có thể là giao dịch âm hoặc loại chứng từ riêng tùy thiết kế.
- Account phải tồn tại, còn hiệu lực và cho phép post theo loại tài khoản.

Validity không tự chứng minh giá trị là đúng ngoài đời. Một mã số thuế có đúng định dạng vẫn có thể thuộc một doanh nghiệp khác; một tài khoản ngân hàng có đủ số ký tự vẫn có thể sai chủ tài khoản. Những trường hợp đó cần xác minh nguồn và accuracy.

### 4.3. Công thức đo

**Validity rate** = (Số giá trị áp dụng vượt qua quy tắc hợp lệ / Tổng số giá trị áp dụng được kiểm tra) × 100%.

Mẫu số phải loại các trường hợp không áp dụng theo quy tắc. Nếu một quy tắc kiểm tra payment term chỉ áp dụng supplier active, không được đưa supplier inactive vào mẫu số rồi tính là lỗi.

## 5. Chiều 3 — Duy nhất (Uniqueness)

Uniqueness bảo đảm một đối tượng hoặc sự kiện không bị biểu diễn nhiều lần ngoài trường hợp được phép. Trùng lặp có thể làm phát sinh nhiều hồ sơ nhà cung cấp, đơn bán, thanh toán hoặc bản ghi vật tư cho cùng một đối tượng.

### 5.1. Không phải mọi giá trị giống nhau đều là trùng

Hai nhà cung cấp có thể cùng tên thương mại nhưng là hai pháp nhân khác nhau. Hai khách hàng có thể dùng chung địa chỉ trụ sở. Hai dòng PO có thể cùng mã vật tư nhưng khác đơn vị giao, lịch giao hoặc giá. Do đó, phải định nghĩa **khóa duy nhất theo nghiệp vụ**.

| Đối tượng | Khóa/logic duy nhất tham khảo | Lưu ý |
|---|---|---|
| Supplier | Legal entity identifier + country/issuer hoặc khóa đã được chủ dữ liệu duyệt | Cùng tên chưa đủ để kết luận trùng |
| Customer | Mã định danh pháp lý/thuế theo quốc gia và phạm vi áp dụng | Khách hàng cá nhân/doanh nghiệp có quy tắc khác |
| Material | Enterprise material ID hoặc tổ hợp mã/loại/đơn vị theo chuẩn | Cùng mô tả không có nghĩa cùng vật tư |
| Employee | Mã nhân sự trong tổ chức có thẩm quyền | Một người có thể có nhiều quan hệ công việc nhưng một định danh cá nhân |
| Purchase order | Entity + document type + PO number trong hệ thống phát hành | PO number có thể trùng giữa các pháp nhân |
| Invoice | Supplier + entity + invoice number + fiscal context theo chính sách | Cần xử lý hóa đơn điều chỉnh/thay thế hợp lệ |
| Integration message | Source system + message/event ID hoặc idempotency key | Retry không được tạo giao dịch thứ hai |

### 5.2. Các dạng trùng

- **Exact duplicate:** cùng khóa và cùng dữ liệu.
- **Near duplicate:** khác viết hoa, dấu, khoảng trắng, viết tắt hoặc địa chỉ nhưng có thể cùng đối tượng.
- **Cross-system duplicate:** cùng đối tượng được tạo độc lập trong CRM, ERP và nền tảng cũ.
- **Transaction duplicate:** cùng một sự kiện được gửi lại do timeout/retry hoặc nhập lặp.
- **Historical duplicate:** nhiều bản ghi cũ cùng tồn tại sau merge hoặc migration.

### 5.3. Đo uniqueness

**Duplicate record rate** = (Số bản ghi thuộc nhóm trùng theo khóa đã duyệt / Tổng số bản ghi trong phạm vi) × 100%.

Có thể đo theo số nhóm trùng, số bản ghi dư hoặc tỷ lệ bản ghi không bị xác định là trùng. Phải nêu cách định nghĩa. Một cách đo khác là số bản ghi dư sau khi giữ một bản ghi chuẩn trong mỗi nhóm. Hai cách có mẫu số/tử số khác nhau; không so sánh tỷ lệ nếu không dùng cùng định nghĩa.

### 5.4. Xử lý trùng an toàn

1. Dùng exact key để tìm trùng chắc chắn trước.
2. Dùng fuzzy matching để tạo danh sách nghi vấn, không tự động merge chỉ dựa trên điểm tương đồng.
3. Đối chiếu định danh pháp lý, địa chỉ, người liên hệ, giao dịch, số dư và lịch sử.
4. Chỉ định data steward hoặc owner có thẩm quyền xác nhận bản ghi chuẩn.
5. Giữ mapping old ID → golden ID và lịch sử tham chiếu.
6. Chuyển giao dịch, quan hệ, tài liệu và quyền theo kế hoạch đã kiểm thử.
7. Chặn tạo trùng mới bằng validation, workflow và idempotency.

Không xóa một supplier trùng nếu còn PO, invoice, payment hoặc audit record tham chiếu. Có thể đánh dấu inactive/merged và chuyển hướng tham chiếu theo cơ chế được ERP hỗ trợ.

## 6. Chiều 4 — Nhất quán (Consistency)

Consistency đo dữ liệu có mâu thuẫn giữa các trường, bản ghi, phân hệ, hệ thống hoặc thời điểm hay không. Một giá trị có thể đầy đủ và hợp lệ riêng lẻ nhưng không nhất quán với phần còn lại.

### 6.1. Các cấp nhất quán

| Cấp | Ví dụ mâu thuẫn |
|---|---|
| Trong một bản ghi | Country = VN nhưng currency mặc định hoặc format địa chỉ không phù hợp với quy tắc đã duyệt |
| Giữa các trường | Supplier payment method = bank transfer nhưng không có bank detail hợp lệ |
| Giữa các bản ghi | PO nhận 100 đơn vị nhưng tổng receipt hợp lệ là 120 mà không có điều chỉnh |
| Giữa phân hệ | Inventory subledger khác tài khoản kiểm soát tồn kho trên GL |
| Giữa hệ thống | CRM báo đơn đã hủy nhưng ERP vẫn cho xuất hàng |
| Theo thời gian | Cost center đã hết hiệu lực nhưng được dùng cho posting date sau ngày hết hiệu lực |
| Giữa hai đầu intercompany | VN01 ghi phải thu 100 triệu nhưng VN02 ghi phải trả 90 triệu mà không có chênh lệch được giải thích |

### 6.2. Ví dụ quy tắc consistency

- Đơn bán đã hủy không được tiếp tục giao hàng nếu không có quy trình khôi phục được phê duyệt.
- Tổng số lượng receipt không vượt số lượng PO còn mở, trừ dung sai hoặc ngoại lệ được duyệt.
- Tổng phân bổ chi phí phải bằng số tiền nguồn trong phạm vi quy tắc làm tròn đã xác định.
- Subledger AP/AR/Inventory phải đối chiếu với tài khoản kiểm soát GL theo cùng pháp nhân, kỳ, đồng tiền và phạm vi.
- Giao dịch intercompany phải có đối tác nội bộ và tham chiếu hai đầu để đối chiếu.
- Trạng thái giao dịch giữa ERP và hệ thống nguồn phải được đồng bộ hoặc có quy trình giải quyết sai lệch.
- Ngày hiệu lực của master data phải bao phủ thời điểm giao dịch sử dụng nó.

### 6.3. Công thức đo

**Consistency pass rate** = (Số quan hệ/bộ dữ liệu vượt qua quy tắc nhất quán / Tổng số quan hệ/bộ dữ liệu áp dụng) × 100%.

Với một quy tắc so sánh hai hệ thống, đơn vị đo có thể là số giao dịch được đối chiếu; với quy tắc subledger–GL, đơn vị có thể là số cặp tài khoản/pháp nhân/kỳ có số dư khớp trong ngưỡng. Nêu rõ tolerance, quy tắc làm tròn, đồng tiền và thời điểm snapshot.

## 7. Bốn chiều chất lượng trong cùng một ví dụ

Xét hồ sơ supplier **SUP-00045**:

| Trường | Giá trị giả định | Đánh giá |
|---|---|---|
| Legal name | Công ty Minh An | Có giá trị |
| Country | VN | Có trong danh mục |
| Tax identifier | 0312345678 | Đúng pattern giả định; chưa xác minh chủ thể |
| Currency | VND | Có trong danh mục và được phép theo cấu hình ví dụ |
| Payment method | Bank transfer | Có trong danh mục |
| Bank account | Trống | Thiếu nếu supplier được thanh toán qua ngân hàng |
| Supplier ID | SUP-00045 | Có ID |
| Legal identifier khác | Đã tồn tại ở SUP-00112 | Có thể là trùng, cần xác minh |
| Company scope | VN01 | Có giá trị |
| Payment terms | NET30 | Có trong danh mục |

Đánh giá theo bốn chiều:

- **Completeness:** không đạt nếu bank account là trường bắt buộc cho supplier chuyển khoản.
- **Validity:** tax identifier có thể đúng định dạng, nhưng cần xác minh nó thuộc đúng supplier; payment terms và currency phải còn hiệu lực.
- **Uniqueness:** có nghi vấn trùng vì một legal identifier đã xuất hiện ở SUP-00112; cần kiểm tra trước khi merge.
- **Consistency:** payment method là bank transfer nhưng bank account trống; quan hệ giữa hai trường mâu thuẫn với quy tắc.

Một hồ sơ có thể đồng thời vi phạm nhiều chiều. Không nên chỉ gán một nhãn “data error” rồi bỏ qua các quy tắc cụ thể.

## 8. Thiết kế data quality rule

Một quy tắc chất lượng phải rõ, đo được, có phạm vi và có người chịu trách nhiệm. Tránh câu chung như “dữ liệu nhà cung cấp phải tốt”.

### 8.1. Mẫu mô tả quy tắc

| Thuộc tính | Nội dung |
|---|---|
| Rule ID | Mã duy nhất, ví dụ DQ-SUP-001 |
| Rule name | Tên ngắn thể hiện điều kiện |
| Dimension | Completeness, validity, uniqueness hoặc consistency |
| Data domain/entity | Supplier, material, PO, invoice… |
| Field/relationship | Trường hoặc quan hệ cần kiểm tra |
| Business definition | Ý nghĩa nghiệp vụ |
| Rule logic | Điều kiện pass/fail có thể thực thi |
| Applicability | Phạm vi, trạng thái, pháp nhân và điều kiện áp dụng |
| Severity/criticality | Tác động khi vi phạm |
| Threshold | Ngưỡng chấp nhận và điều kiện cảnh báo |
| Data owner/steward | Người chịu trách nhiệm |
| Detection method | SQL, validation, report, reconciliation, API check… |
| Remediation | Hành động sửa và người duyệt |
| Evidence | Kết quả kiểm tra, mẫu lỗi và lịch sử xử lý |
| Effective/version | Phiên bản quy tắc và ngày hiệu lực |

### 8.2. Ví dụ rule catalog

| Rule ID | Chiều | Đối tượng | Logic ví dụ | Owner |
|---|---|---|---|---|
| DQ-SUP-001 | Completeness | Supplier | Active + bank transfer ⇒ bank account không rỗng | Supplier data owner |
| DQ-SUP-002 | Validity | Supplier | Country và payment terms phải thuộc reference list còn hiệu lực | Procurement master data steward |
| DQ-SUP-003 | Uniqueness | Supplier | Không có hai hồ sơ active cùng legal identifier trong cùng phạm vi pháp lý | Supplier data owner |
| DQ-SUP-004 | Consistency | Supplier | Bank transfer ⇒ bank details đã được xác minh và gắn đúng supplier/entity | AP + supplier owner |
| DQ-MAT-001 | Completeness | Material | Vật tư có quản lý tồn kho phải có base UoM và valuation data | Material data owner |
| DQ-MAT-002 | Validity | Material | UoM phải thuộc danh mục và có conversion hợp lệ nếu mua/stock khác đơn vị | Material steward |
| DQ-PO-001 | Consistency | PO/Receipt | Tổng receipt không vượt quantity còn mở ngoài tolerance được duyệt | P2P process owner |
| DQ-GL-001 | Consistency | Subledger/GL | Số dư control account khớp subledger theo entity/period/currency | Controller |
| DQ-INT-001 | Uniqueness | Integration event | Cùng source + idempotency key không tạo hai ERP documents | Integration owner |
| DQ-CUST-001 | Completeness | Customer | Customer active để bán chịu phải có credit terms và credit scope | O2C data owner |

Các logic là ví dụ. Chủ dữ liệu và chủ quy trình phải xác nhận điều kiện, ngoại lệ, mức độ và cách xử lý trước khi đưa vào baseline.

### 8.3. Viết logic đủ chính xác

Một rule nên có dạng:

> Với **[đối tượng trong phạm vi]**, khi **[điều kiện áp dụng]**, trường/quan hệ **[tên]** phải **[điều kiện pass]** tại **[thời điểm]**; trường hợp ngoại lệ **[điều kiện]** phải có **[lý do/phê duyệt]**.

Ví dụ:

> Với supplier đang Active và được phép thanh toán bằng bank transfer tại VN01, hồ sơ phải có bank account đã được xác minh, currency hợp lệ và chủ tài khoản khớp hồ sơ supplier theo quy trình kiểm soát. Supplier chỉ dùng thanh toán bù trừ không thuộc mẫu số của quy tắc bank account, nhưng phải có payment method hợp lệ.

## 9. Xác định ngưỡng, trọng số và mức độ nghiêm trọng

Không phải mọi lỗi đều có tác động như nhau. Thiếu mô tả phụ có thể ảnh hưởng tìm kiếm; thiếu mã pháp nhân hoặc tài khoản kiểm soát có thể làm dừng giao dịch hoặc sai báo cáo.

### 9.1. Phân loại severity

| Mức | Mô tả | Ví dụ |
|---|---|---|
| Critical | Gây sai hạch toán trọng yếu, vi phạm kiểm soát, lộ dữ liệu hoặc chặn giao dịch cốt lõi | Giao dịch post sai pháp nhân; supplier trùng dẫn đến thanh toán hai lần |
| High | Ảnh hưởng lớn tới quy trình/đơn vị, cần xử lý trước cutover hoặc close | Material thiếu valuation data; intercompany mismatch chưa xử lý |
| Medium | Có workaround, ảnh hưởng một phần hoặc báo cáo phụ | Thiếu thuộc tính tìm kiếm không chặn giao dịch |
| Low | Ảnh hưởng nhỏ, không làm thay đổi kết quả nghiệp vụ trọng yếu | Mô tả phụ chưa theo chuẩn viết hoa |

Severity cần căn cứ impact, likelihood, detectability và khả năng phục hồi; owner nghiệp vụ và kiểm soát xác nhận. Không tự động coi mọi trường bắt buộc là critical.

### 9.2. Ngưỡng chất lượng

Ngưỡng có thể khác theo dimension và giai đoạn:

- Trường khóa pháp lý hoặc dữ liệu phục vụ hạch toán có thể yêu cầu 100% bản ghi trong phạm vi.
- Một số thuộc tính mô tả có thể chấp nhận ngưỡng thấp hơn nếu không ảnh hưởng giao dịch và có kế hoạch làm sạch.
- Near-duplicate cần ngưỡng cảnh báo để steward xem xét, không phải ngưỡng tự động merge.
- Consistency của đối soát tài chính có thể yêu cầu khớp tuyệt đối hoặc tolerance đã được phê duyệt về làm tròn/đồng tiền.

Không đặt một ngưỡng 95% cho tất cả quy tắc. Điểm tổng cao không bù cho một vi phạm critical; phải có **hard gate** cho các trường và quan hệ trọng yếu.

### 9.3. Điểm chất lượng tổng hợp

Có thể tính điểm tổng hợp theo trọng số để theo dõi xu hướng:

**DQ Score** = tổng của (trọng số từng quy tắc × điểm pass của quy tắc đó), với tổng trọng số bằng 1.

Trong đó điểm pass là tỷ lệ đạt của quy tắc/chiều và trọng số được phê duyệt. Phải công bố danh sách quy tắc, trọng số, mẫu số, phạm vi và cách xử lý ngoại lệ. Điểm tổng hợp chỉ phục vụ xu hướng; không thay thế việc rà từng lỗi critical/high.

## 10. Profiling: khám phá chất lượng dữ liệu hiện trạng

**Data profiling** là hoạt động phân tích dữ liệu nguồn để hiểu cấu trúc, phân bố, mức thiếu, miền giá trị, trùng lặp và quan hệ trước khi làm sạch hoặc migration.

### 10.1. Các phép profiling cơ bản

- **Completeness profile:** tỷ lệ NULL/blank và trường thiếu theo điều kiện.
- **Validity profile:** giá trị ngoài danh mục, sai pattern, sai kiểu hoặc ngoài khoảng.
- **Uniqueness profile:** số khóa trùng, nhóm gần trùng và phân bố bản ghi.
- **Consistency profile:** mâu thuẫn giữa trường, bảng, hệ thống, sổ phụ và GL.
- **Distribution profile:** min/max, tần suất, độ dài, cardinality, giá trị bất thường.
- **Referential profile:** khóa ngoại không có bản ghi cha hoặc tham chiếu tới đối tượng inactive.
- **Temporal profile:** bản ghi hết hiệu lực nhưng vẫn được dùng; ngày tạo/sửa bất thường.

### 10.2. Ví dụ câu hỏi profiling

| Miền | Câu hỏi |
|---|---|
| Supplier | Bao nhiêu hồ sơ active thiếu tax ID, payment term hoặc bank detail theo điều kiện? |
| Customer | Có bao nhiêu legal identifier trùng giữa các pháp nhân? |
| Material | Bao nhiêu mã có base UoM không hợp lệ hoặc thiếu conversion? |
| Inventory | Có tồn âm, lot hết hạn vẫn khả dụng hoặc kho không có owner? |
| GL | Có account mapping thiếu, inactive hoặc không được phép post? |
| Transaction | Có invoice trùng số theo supplier/entity; PO có receipt vượt lượng còn mở? |
| Integration | Có message retry tạo chứng từ trùng hoặc event không được đối soát? |

### 10.3. Mẫu truy vấn SQL minh họa

Các truy vấn dưới đây dùng tên bảng/cột giả định để giải thích logic. Cần chuyển sang schema thực tế và tuân thủ quyền truy cập trước khi chạy.

**Đếm hồ sơ thiếu trường bắt buộc:**

~~~sql
SELECT
    company_code,
    COUNT(*) AS applicable_suppliers,
    SUM(CASE WHEN bank_account IS NULL
              OR TRIM(bank_account) = '' THEN 1 ELSE 0 END) AS missing_bank_account
FROM supplier
WHERE status = 'ACTIVE'
  AND payment_method = 'BANK_TRANSFER'
GROUP BY company_code;
~~~

**Tìm khóa định danh nhà cung cấp trùng:**

~~~sql
SELECT country_code, legal_identifier, COUNT(*) AS record_count
FROM supplier
WHERE status = 'ACTIVE'
  AND legal_identifier IS NOT NULL
GROUP BY country_code, legal_identifier
HAVING COUNT(*) > 1;
~~~

**Tìm đơn mua có tổng nhận vượt số lượng đặt:**

~~~sql
SELECT po_id, po_line_id,
       ordered_qty,
       SUM(received_qty) AS total_received
FROM po_receipt_line
GROUP BY po_id, po_line_id, ordered_qty
HAVING SUM(received_qty) > ordered_qty;
~~~

Truy vấn thực tế phải xử lý đơn vị tính, receipt reversal, return, tolerance, trạng thái hủy và ngày hiệu lực. Không coi kết quả SQL minh họa là bằng chứng cuối cùng nếu chưa xác nhận logic nghiệp vụ.

## 11. Làm sạch dữ liệu và xử lý lỗi

Profiling cho biết vấn đề ở đâu; cleansing xác định cách sửa an toàn. Không nên chạy update hàng loạt trước khi biết bản ghi chuẩn, owner và tác động tới giao dịch.

### 11.1. Quy trình remediation

1. **Detect:** chạy rule, phát hiện vi phạm và tạo exception record.
2. **Classify:** xác định dimension, severity, miền dữ liệu, pháp nhân và quy trình.
3. **Assign:** gán data steward/owner, hạn xử lý và nhóm hỗ trợ.
4. **Investigate:** kiểm tra nguồn, lịch sử, giao dịch tham chiếu và các bản ghi liên quan.
5. **Decide:** chọn sửa, merge, bổ sung, đánh dấu inactive, ngoại lệ có thời hạn hoặc giữ lại để điều tra.
6. **Approve:** chủ dữ liệu/kiểm soát phê duyệt theo mức độ và loại thay đổi.
7. **Correct:** sửa ở hệ thống nguồn có thẩm quyền hoặc qua quy trình migration/change được duyệt.
8. **Validate:** chạy lại rule và kiểm tra các quy trình bị ảnh hưởng.
9. **Close:** lưu bằng chứng, người duyệt, ngày sửa và nguyên nhân.
10. **Prevent:** cập nhật validation, workflow, training hoặc interface để ngăn lỗi lặp.

### 11.2. Phân biệt cách sửa theo dimension

| Dimension | Cách xử lý thường gặp | Kiểm soát cần có |
|---|---|---|
| Completeness | Bổ sung trường từ nguồn có thẩm quyền; xác định N/A hợp lệ | Không tự điền giá trị suy đoán; xác nhận owner |
| Validity | Chuẩn hóa format, thay mã ngoài danh mục bằng mã hợp lệ sau xác minh | Giữ mapping nguồn–đích, kiểm tra ngày hiệu lực |
| Uniqueness | Merge/mark duplicate, giữ golden ID và tham chiếu cũ | Kiểm tra giao dịch, số dư, quyền và lịch sử |
| Consistency | Đối soát nguồn, chọn source of truth, sửa quan hệ và chạy lại đối soát | Không sửa một phía khi phía kia còn trạng thái chưa rõ |

### 11.3. Exception management

Không phải lỗi nào cũng sửa ngay được. Exception record cần có:

- Rule ID và bản ghi bị ảnh hưởng.
- Lý do chưa xử lý, mức độ và rủi ro.
- Biện pháp kiểm soát bù.
- Người phê duyệt và người chịu trách nhiệm.
- Ngày hết hạn hoặc mốc đánh giá lại.
- Điều kiện đóng exception.

Không dùng exception vô thời hạn để biến dữ liệu kém chất lượng thành trạng thái bình thường.

## 12. Source of truth, golden record và quản trị dữ liệu chủ

Trong môi trường có ERP, CRM, WMS, MES và hệ thống cũ, cùng một đối tượng có thể xuất hiện ở nhiều nơi. Cần xác định hệ thống hoặc miền dữ liệu nào có quyền tạo/sửa từng thuộc tính.

### 12.1. Source of truth

Source of truth là nguồn có thẩm quyền cho một loại dữ liệu hoặc thuộc tính cụ thể. Không nhất thiết một hệ thống là nguồn chuẩn cho mọi trường.

Ví dụ:

| Thuộc tính | Nguồn có thẩm quyền giả định | Hệ thống nhận |
|---|---|---|
| Customer legal identity | Quy trình quản trị customer master được phê duyệt | ERP, CRM |
| Customer sales contact | CRM | ERP nếu cần cho giao dịch |
| Material technical specification | PLM/Engineering | ERP, MES |
| Inventory on-hand | ERP/WMS theo kiến trúc đã duyệt | BI, planning |
| Supplier payment account | Quy trình xác minh supplier master/finance | ERP, payment platform |
| Employee identity | HR authoritative system | ERP, IAM |

Nguồn có thẩm quyền cần được chốt theo từng thuộc tính và quy trình. Nếu CRM và ERP cùng cho sửa địa chỉ giao hàng, phải có quy tắc ưu tiên, đồng bộ và xử lý xung đột.

### 12.2. Golden record

Golden record là bản ghi chuẩn được chọn hoặc hợp nhất từ nhiều bản ghi nguồn. Nó cần:

- Golden ID ổn định.
- Danh sách source IDs và cross-reference.
- Quy tắc survivorship: thuộc tính nào lấy từ nguồn nào, thời điểm nào.
- Lịch sử merge/split và người phê duyệt.
- Trạng thái, hiệu lực và audit.
- Cơ chế phân phối thay đổi đến hệ thống tiêu thụ.

Không coi bản ghi có nhiều trường nhất là bản ghi chuẩn. Chất lượng, nguồn, hiệu lực và thẩm quyền của từng thuộc tính mới quyết định giá trị được chọn.

## 13. Chất lượng dữ liệu trong migration ERP

Migration là thời điểm rủi ro chất lượng tăng cao vì dữ liệu được trích xuất, chuyển đổi, hợp nhất và nạp vào mô hình mới.

### 13.1. Trước migration

- Xác định data owner, source of truth và phạm vi bản ghi.
- Chốt data dictionary, mapping, code list và quy tắc biến đổi.
- Profiling bốn chiều và lập baseline chất lượng nguồn.
- Phân loại lỗi: sửa ở nguồn, sửa trong staging, mapping, loại khỏi phạm vi hoặc exception.
- Xác định dữ liệu active, inactive, lịch sử và dữ liệu cần giữ để audit.
- Xác định tiêu chí pass/fail theo miền và pháp nhân.

### 13.2. Trong migration

1. Trích xuất có kiểm soát, lưu thời điểm và tổng số bản ghi.
2. Làm sạch và chuẩn hóa trong staging; giữ source ID.
3. Áp dụng mapping, chuyển mã, đơn vị tính, currency và quan hệ.
4. Chạy validation trước load và lưu danh sách reject.
5. Nạp dữ liệu theo thứ tự phụ thuộc master → transaction/open items hoặc trình tự đã thiết kế.
6. Đối soát số lượng, giá trị, khóa, quan hệ và trạng thái sau load.
7. Sửa lỗi theo vòng lặp, không ghi đè mất lịch sử batch.

### 13.3. Sau migration

- So sánh tổng số bản ghi nguồn/đích theo từng nhóm và trạng thái.
- Đối chiếu giá trị tài chính, tồn kho, công nợ và giao dịch mở.
- Chạy lại bốn chiều trên dữ liệu ERP đích.
- Xác nhận lỗi bị loại có exception approval và người nhận.
- Chủ dữ liệu ký kết quả theo từng miền; controller ký số liệu tài chính.
- Khóa baseline migration và giữ mapping/source reference để truy vết.

### 13.4. Ma trận tiêu chí migration mẫu

| Miền | Completeness | Validity | Uniqueness | Consistency |
|---|---|---|---|---|
| Supplier | Trường bắt buộc theo payment method | Country, currency, term thuộc danh mục | Legal ID duy nhất theo phạm vi | Payment method phù hợp bank detail |
| Material | UoM, type, valuation data đủ theo nhóm | UoM/class/status hợp lệ | Mã vật tư theo quy tắc | Plant view, valuation và warehouse phù hợp |
| Customer | Legal identity, billing/shipping theo điều kiện | Currency, payment term, tax code hợp lệ | Legal identifier và cross-system mapping | Credit scope, company và billing rules khớp |
| Open AR/AP | Document reference và due date cần thiết | Posting period/status hợp lệ | Invoice key không trùng | Tổng chi tiết khớp số dư control account |
| Inventory | Material, plant, storage location, UoM đầy đủ | Lot/status/location hợp lệ | Lot/serial theo quy tắc | Quantity/value khớp subledger và GL |

Không sử dụng một tỷ lệ tổng để thay cho tiêu chí theo miền. Một miền đạt 99% vẫn có thể có một lỗi critical làm dừng go-live.

## 14. Chất lượng dữ liệu trong tích hợp và vận hành

Sau go-live, dữ liệu tiếp tục thay đổi qua UI, API, batch, mobile và hệ thống vệ tinh. Kiểm soát phải đặt tại nhiều điểm:

- **At source:** validation trước khi người dùng lưu hoặc hệ thống phát thông điệp.
- **At interface:** schema, reference, idempotency, mapping, authorization và error handling.
- **At target:** business validation, duplicate check và kiểm soát posting.
- **After processing:** reconciliation, exception report, monitoring và data quality dashboard.

### Kiểm soát theo luồng

| Điểm | Kiểm tra | Khi fail |
|---|---|---|
| Nguồn | Required fields, format, domain, status | Không cho gửi hoặc trả hướng dẫn sửa |
| Gateway/API | Schema, auth, source ID, message key | Từ chối có mã lỗi, log correlation ID |
| Mapping layer | Code mapping, UoM, currency, entity | Queue exception, gán owner |
| ERP target | Master active, company scope, period, business rule | Không post; giữ lỗi có thể xử lý |
| Reconciliation | Count, amount, status, source-target reference | Báo mismatch và mở ticket |
| Dashboard | Trend, severity, aging, owner, threshold | Alert theo rule và escalation |

### Chống ghi trùng trong retry

Khi hệ thống nguồn gửi lại thông điệp sau timeout, ERP cần một khóa idempotency ổn định. Khóa thường dựa trên source system, event/message ID và phạm vi giao dịch; không dùng timestamp đơn lẻ hoặc khóa có thể thay đổi khi retry. Trước khi tạo chứng từ mới, extension phải kiểm tra trạng thái xử lý trước đó và xử lý trường hợp ERP đã commit nhưng phản hồi bị mất.

### Đối soát nhất quán

Với mỗi interface quan trọng, xác định:

- Tổng số bản ghi/sự kiện gửi, nhận, xử lý thành công, lỗi và pending.
- Tổng giá trị/số lượng theo cùng currency, UoM và khoảng thời gian.
- Khóa liên kết nguồn–đích và trạng thái cuối.
- Tolerance, quy tắc làm tròn và thời điểm chụp.
- Owner xử lý mismatch và thời hạn.

## 15. Đo lường, dashboard và báo cáo chất lượng

Một dashboard hữu ích phải giúp quyết định ưu tiên xử lý, không chỉ hiển thị một điểm số màu xanh.

### 15.1. Chỉ số cơ bản

| Chỉ số | Cách tính tham khảo | Diễn giải |
|---|---|---|
| Completeness rate | Giá trị bắt buộc có mặt / giá trị bắt buộc áp dụng | Mức đầy đủ theo trường |
| Record completeness | Bản ghi đạt toàn bộ trường bắt buộc / bản ghi áp dụng | Tỷ lệ hồ sơ hoàn chỉnh |
| Validity pass rate | Giá trị vượt rule / giá trị được kiểm tra | Mức tuân thủ miền/logic |
| Duplicate record rate | Bản ghi thuộc nhóm trùng / bản ghi trong phạm vi | Mức trùng theo khóa đã định nghĩa |
| Consistency pass rate | Quan hệ/bộ dữ liệu khớp / quan hệ/bộ dữ liệu áp dụng | Mức nhất quán |
| Critical defect count | Số lỗi critical còn mở | Rủi ro cần xử lý trước gate |
| Remediation aging | Số ngày từ lúc phát hiện tới lúc đóng | Hiệu quả xử lý |
| Recurrence rate | Lỗi tái xuất hiện / lỗi đã xử lý trong kỳ theo định nghĩa | Hiệu quả ngăn tái diễn |

### 15.2. Ví dụ dashboard

Giả sử profiling 1.000 supplier active trong phạm vi đã xác định:

| Dimension/rule | Kết quả | Tỷ lệ pass |
|---|---:|---:|
| Completeness: trường bắt buộc theo điều kiện | 940/1.000 | 94,0% |
| Validity: country, currency, payment term | 970/1.000 | 97,0% |
| Uniqueness: hồ sơ không thuộc nhóm trùng | 985/1.000 | 98,5% |
| Consistency: payment method phù hợp bank detail | 920/1.000 | 92,0% |

Các con số là giả định minh họa; một hồ sơ có thể vi phạm nhiều quy tắc nên không cộng số lỗi giữa các chiều để ra tổng lỗi duy nhất. Dashboard cần drill-down theo pháp nhân, supplier group, rule, owner, severity và tuổi lỗi.

### 15.3. Cách tránh báo cáo gây hiểu nhầm

- Ghi rõ snapshot date/time, timezone, source và phiên bản rule.
- Ghi mẫu số, điều kiện áp dụng, bản ghi loại trừ và lý do.
- Tách lỗi confirmed, suspected duplicate và exception được duyệt.
- Báo riêng lỗi critical/high, không chỉ điểm trung bình.
- So sánh cùng scope và cùng logic qua các kỳ.
- Không thay đổi rule để làm tăng tỷ lệ pass mà không có approval/version.
- Theo dõi số lượng bản ghi mới, bản ghi sửa và lỗi tái diễn.

## 16. Vai trò và mô hình quản trị chất lượng dữ liệu

Chất lượng dữ liệu không phải trách nhiệm riêng của IT. Nghiệp vụ định nghĩa ý nghĩa và điều kiện sử dụng; data steward quản lý quy tắc và lỗi; IT cung cấp công cụ và tích hợp.

| Vai trò | Trách nhiệm |
|---|---|
| Executive data sponsor | Bảo trợ, giải quyết xung đột ưu tiên và cấp nguồn lực |
| Data owner | Chịu trách nhiệm định nghĩa, chất lượng, quyền và quyết định dữ liệu trong miền |
| Data steward | Duy trì rule, profiling, exception queue, chuẩn hóa và báo cáo |
| Process owner | Định nghĩa dữ liệu cần cho quy trình và tiêu chí chấp nhận |
| Data architect | Thiết kế model, domain, lineage, master/reference data và integration |
| ERP/application owner | Triển khai validation, workflow, quyền và kiểm soát trên ứng dụng |
| Integration owner | Đảm bảo schema, mapping, retry, idempotency và reconciliation |
| Data migration lead | Điều phối extract, transform, load, profiling và đối soát |
| Security/privacy | Kiểm soát quyền truy cập, dữ liệu nhạy cảm và audit |
| End user/key user | Nhập đúng, báo lỗi và tuân thủ quy trình tạo/sửa dữ liệu |

### RACI minh họa

Ký hiệu: **R** = thực hiện; **A** = chịu trách nhiệm cuối cùng; **C** = tham vấn; **I** = được thông báo.

| Hoạt động | Data owner | Data steward | Process owner | IT/Data team | Security |
|---|:---:|:---:|:---:|:---:|:---:|
| Định nghĩa data quality rule | A | R | C | C | C |
| Phê duyệt source of truth | A | R | C | C | C |
| Profiling và báo cáo | I | A/R | C | R | I |
| Xử lý bản ghi trùng | A | R | C | C | I |
| Sửa validation trên ERP | C | C | A | R | C |
| Phê duyệt exception critical | A | R | C | C | C |
| Đối soát migration | A | R | C | R | I |
| Rà quyền dữ liệu | C | I | C | R | A |
| Review KPI định kỳ | A | R | C | C | I |

Mỗi miền dữ liệu phải có một owner rõ ràng. Nếu dữ liệu liên phòng ban, chỉ định owner cấp miền hoặc quy trình và các steward tham gia; tránh tình trạng nhiều nhóm cùng nghĩ nhóm khác chịu trách nhiệm.

## 17. Quy trình quản trị vòng đời dữ liệu

Một quy trình quản trị nên bao phủ từ tạo mới tới thay đổi, lưu trữ và ngừng sử dụng:

1. **Request:** người dùng đề nghị tạo/sửa dữ liệu với mục đích và phạm vi.
2. **Validate:** hệ thống kiểm tra required fields, format, reference, duplicate và quan hệ.
3. **Approve:** owner/steward phê duyệt các trường nhạy cảm hoặc thay đổi quan trọng.
4. **Create/update:** ghi dữ liệu với ID, ngày hiệu lực, nguồn và audit.
5. **Distribute:** đồng bộ sang ERP, CRM, WMS, MES và báo cáo theo source-of-truth rules.
6. **Monitor:** chạy rule, profiling, reconciliation và cảnh báo.
7. **Remediate:** xử lý lỗi, exception và root cause.
8. **Review:** rà dữ liệu inactive, hết hiệu lực, trùng và quyền truy cập.
9. **Archive/retire:** lưu hoặc ngừng sử dụng theo chính sách và nghĩa vụ áp dụng.

### Phân loại thay đổi dữ liệu

- Tạo mới đối tượng.
- Sửa thuộc tính thông thường.
- Sửa thuộc tính nhạy cảm như tài khoản ngân hàng, định danh pháp lý hoặc tài khoản kế toán.
- Merge/split bản ghi.
- Đổi trạng thái active/inactive hoặc ngày hiệu lực.
- Chuyển quyền sở hữu hoặc thay source of truth.
- Thay đổi reference data ảnh hưởng nhiều giao dịch.

Mức phê duyệt phải tỷ lệ với rủi ro. Ví dụ, sửa mô tả tìm kiếm có thể theo workflow đơn giản; sửa bank account cần xác minh độc lập, audit và phân tách người yêu cầu/người duyệt/người thực hiện.

## 18. Data quality trong SIT, UAT và go-live readiness

Chất lượng dữ liệu cần được kiểm thử cùng quy trình, không chỉ chạy báo cáo profiling một lần.

### SIT

- Kiểm tra schema, mapping, reference data và validation qua interface.
- Gửi dữ liệu thiếu/sai định dạng/ngoài domain và xác nhận lỗi được trả rõ.
- Gửi duplicate message và xác nhận không tạo giao dịch trùng.
- Kiểm tra quan hệ giữa master và transaction.
- Đối soát count/value giữa nguồn, middleware và ERP.

### UAT

- Key user tạo/sửa master theo workflow thực tế.
- Xác nhận rule phản ánh đúng chính sách và ngoại lệ.
- Kiểm tra báo cáo chất lượng có thể drill-down tới bản ghi và owner.
- Thử quy trình sửa lỗi, merge, exception và phê duyệt.
- Xác nhận dữ liệu đủ dùng cho P2P, O2C, Inventory, R2R và báo cáo.

### Go-live readiness gate

| Điều kiện | Bằng chứng |
|---|---|
| Rule critical có owner và được phê duyệt | Rule catalog, sign-off |
| Dữ liệu master cần thiết đã đạt ngưỡng | Profiling report theo pháp nhân/miền |
| Duplicate critical đã xử lý hoặc có quyết định rõ | Duplicate resolution log |
| Reference/mapping đầy đủ và hiệu lực | Mapping register, version |
| Open items và số dư khớp | Reconciliation report, controller sign-off |
| Lỗi còn lại có exception hợp lệ | Exception register, compensating control |
| Validation/monitoring đã hoạt động | SIT/UAT evidence, alert test |
| Người vận hành có owner và runbook | RACI, support handover |

Không chỉ nhìn tỷ lệ pass tổng. Nếu một supplier có tài khoản ngân hàng sai hoặc một vật tư có valuation class sai, lỗi đó có thể nghiêm trọng hơn hàng trăm trường mô tả chưa chuẩn.

## 19. Tình huống thực hành: chất lượng dữ liệu supplier trước go-live

**Bối cảnh giả định:** Công ty An Phú chuẩn bị chuyển 1.000 hồ sơ supplier active từ hệ thống cũ sang ERP. Supplier được chia theo VN01 và VN02. Một số supplier chỉ dùng thanh toán bù trừ; phần còn lại dùng chuyển khoản. Data owner đã duyệt các rule DQ-SUP-001 đến DQ-SUP-004 trong bài.

Kết quả profiling của một đợt thử:

| Nhóm kiểm tra | Kết quả |
|---|---:|
| Tổng supplier active trong phạm vi | 1.000 |
| Hồ sơ thỏa completeness của trường bắt buộc theo điều kiện | 940 |
| Hồ sơ vượt validity rule về country/currency/payment term | 970 |
| Hồ sơ không thuộc nhóm duplicate theo legal identifier | 985 |
| Hồ sơ vượt consistency rule payment method–bank detail | 920 |
| Supplier chuyển khoản nhưng thiếu bank account đã xác minh | 55 |
| Nhóm nghi vấn duplicate theo legal identifier | 15 nhóm |
| Hồ sơ có currency không được phép theo pháp nhân | 12 |
| Hồ sơ payment method không khớp bank detail | 80 |

Các nhóm lỗi có thể giao nhau. Ví dụ, một supplier vừa thiếu bank account vừa vi phạm consistency; không cộng 55 + 80 để khẳng định có 135 hồ sơ lỗi khác nhau. Trong bài tập, giả định số liệu profiling được tính trên cùng snapshot và phạm vi; chưa có kết luận merge cho 15 nhóm nghi vấn.

### Câu hỏi thực hành

1. Tính tỷ lệ completeness, validity, uniqueness và consistency từ số liệu đã cho.
2. Vì sao không thể lấy 55 + 15 + 12 + 80 làm tổng số supplier bị lỗi?
3. Những lỗi nào phải xử lý trước khi cho phép thanh toán hoặc cutover?
4. Cần thêm dữ liệu nào để quyết định 15 nhóm duplicate có thực sự là cùng supplier?
5. Thiết kế remediation cho supplier chuyển khoản thiếu bank account và hồ sơ currency không hợp lệ.
6. Đề xuất điều kiện go/no-go cho miền supplier; có thể dùng một điểm DQ trung bình không?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Completeness = 940/1.000 = **94,0%**; validity = 970/1.000 = **97,0%**; uniqueness = 985/1.000 = **98,5%**; consistency = 920/1.000 = **92,0%**. Các tỷ lệ dùng mẫu số 1.000 theo giả định bài tập; trong dự án thật cần loại các trường hợp không áp dụng theo từng rule.
2. Một hồ sơ có thể vi phạm nhiều rule; 15 là số nhóm nghi vấn, không nhất thiết là số bản ghi trùng; các nhóm lỗi có giao nhau. Cần distinct supplier ID và exception detail để tính tổng bản ghi duy nhất bị ảnh hưởng.
3. Bank account thiếu hoặc chưa xác minh phải chặn thanh toán chuyển khoản; currency không hợp lệ phải được xử lý trước giao dịch liên quan; duplicate nghi vấn cần ngăn tạo thanh toán trùng và xác minh owner. Không phải mọi lỗi mô tả đều là blocker go-live.
4. Legal identifier, quốc gia/cơ quan cấp, tên pháp lý, địa chỉ, hồ sơ đăng ký, tài khoản ngân hàng, lịch sử PO/invoice/payment, pháp nhân và owner xác nhận. Tên giống nhau đơn thuần không đủ để merge.
5. Supplier chuyển khoản: xác minh từ nguồn có thẩm quyền, bổ sung bank detail, kiểm tra chủ tài khoản, phê duyệt độc lập và chạy lại completeness/consistency. Currency: xác định pháp nhân, currency được phép, giao dịch mở và hợp đồng; sửa master/mapping theo owner, không đổi currency của giao dịch lịch sử tùy tiện.
6. Go-live gate phải có zero critical unresolved trong phạm vi thanh toán, duplicate payment và currency/posting; lỗi khác có thể có exception được phê duyệt, owner, hạn và kiểm soát bù. Điểm DQ trung bình chỉ theo dõi xu hướng, không thay hard gate cho lỗi critical.

</details>

## 20. Những sai lầm phổ biến khi quản trị chất lượng dữ liệu

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Định nghĩa “đầy đủ” là không NULL cho mọi trường | Tạo false positive, thúc đẩy điền dữ liệu giả | Quy định applicability và conditional requiredness |
| Đồng nhất validity với accuracy | Giá trị đúng format nhưng sai thực tế vẫn lọt | Xác minh nguồn có thẩm quyền và đối chiếu thực tế |
| Merge chỉ theo tên gần giống | Gộp nhầm hai pháp nhân/đối tượng | Dùng khóa pháp lý, steward review và giữ lineage |
| Dùng một khóa duy nhất cho mọi miền | Bỏ sót trùng theo nghiệp vụ hoặc gộp nhầm | Định nghĩa business key theo entity và scope |
| Đo consistency chỉ trong một hệ thống | Không thấy mâu thuẫn ERP–CRM–WMS hoặc subledger–GL | Đối soát xuyên hệ thống và theo thời điểm |
| Không ghi mẫu số và ngoại lệ | KPI không so sánh được | Version rule, scope, snapshot và denominator |
| Sửa trực tiếp dữ liệu PROD không audit | Mất lineage và khó giải trình | Workflow, approval, audit và change control |
| Chỉ làm sạch một lần trước migration | Lỗi tái xuất hiện sau go-live | Validation tại nguồn/target và monitoring liên tục |
| Dùng điểm tổng để che lỗi critical | Go-live với rủi ro trọng yếu | Hard gate và báo cáo severity riêng |
| Không có data owner | Lỗi bị chuyển qua lại giữa IT và nghiệp vụ | Chỉ định owner/steward theo miền |

## 21. Checklist nghiệm thu quản trị chất lượng dữ liệu

1. **Phạm vi rõ:** miền dữ liệu, entity, pháp nhân, quy trình, trạng thái và snapshot time.
2. **Bốn chiều được định nghĩa:** completeness, validity, uniqueness, consistency có ví dụ và rule riêng.
3. **Quy tắc có owner:** data owner/steward, process owner, severity, threshold và effective version.
4. **Mẫu số minh bạch:** điều kiện áp dụng, N/A, inactive, ngoại lệ và cách tính được ghi rõ.
5. **Profiling có bằng chứng:** phân bố, thiếu, sai domain, duplicate, mismatch và referential integrity.
6. **Cleansing có phê duyệt:** nguồn chuẩn, người sửa, người duyệt, old/new value và audit.
7. **Duplicate resolution an toàn:** golden ID, cross-reference, giao dịch và lịch sử được giữ.
8. **Consistency có đối soát:** liên kết master–transaction, subledger–GL và source–target.
9. **Migration có tiêu chí:** count/value, mapping, open items, lỗi bị loại và sign-off theo miền.
10. **Integration có validation:** schema, reference, idempotency, retry, queue và reconciliation.
11. **Dashboard hữu dụng:** drill-down theo rule, owner, pháp nhân, severity và tuổi lỗi.
12. **Exception có thời hạn:** lý do, risk, compensating control, approver và exit criteria.
13. **SIT/UAT bao phủ negative cases:** dữ liệu thiếu, sai, trùng, mâu thuẫn và quyền trái phép.
14. **Go-live gate không che lỗi trọng yếu:** critical unresolved được xử lý hoặc có quyết định chính thức về phạm vi.
15. **Vận hành liên tục:** monitoring, incident, remediation, review rule và đào tạo người dùng.

Chất lượng dữ liệu ERP được kiểm soát hiệu quả khi bốn câu hỏi được trả lời cho từng miền: **dữ liệu cần có gì, giá trị nào được phép, đối tượng nào phải duy nhất và các hệ thống/quy trình phải khớp với nhau ra sao**. Khi rule có owner, cách đo, mẫu số và quy trình sửa rõ ràng, dự án có thể phát hiện lỗi trước khi chúng biến thành sai lệch giao dịch, hạch toán hoặc báo cáo.
