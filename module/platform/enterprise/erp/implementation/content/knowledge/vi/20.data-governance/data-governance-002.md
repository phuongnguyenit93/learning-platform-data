# Phân loại dữ liệu chủ, tham chiếu, giao dịch và lịch sử

## 1. Mục tiêu và vai trò trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, dữ liệu đi qua gần như mọi hoạt động: lựa chọn giải pháp, khảo sát hiện trạng và fit-gap, thiết kế quy trình, cấu hình, tích hợp, phân quyền, di chuyển và đối soát, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Nếu doanh nghiệp không phân biệt được dữ liệu chủ, dữ liệu tham chiếu, dữ liệu giao dịch và dữ liệu lịch sử, dự án dễ chọn sai thứ tự migration, cấp quyền không phù hợp, tạo mã trùng hoặc làm mất dấu vết của nghiệp vụ đã phát sinh.

Bốn nhóm dữ liệu trả lời những câu hỏi khác nhau:

- **Dữ liệu chủ (master data):** doanh nghiệp đang làm việc với những đối tượng cốt lõi nào?
- **Dữ liệu tham chiếu (reference data):** các mã, danh mục và giá trị chuẩn nào được dùng để phân loại hoặc kiểm tra dữ liệu?
- **Dữ liệu giao dịch (transaction data):** sự kiện nghiệp vụ nào đã hoặc đang xảy ra?
- **Dữ liệu lịch sử (historical data):** trạng thái, phiên bản và bằng chứng của dữ liệu/giao dịch trong quá khứ được lưu và truy xuất ra sao?

Phân loại đúng giúp:

1. Xác định chủ sở hữu, người tạo/sửa, người phê duyệt và nguồn dữ liệu chuẩn.
2. Thiết kế quy tắc kiểm soát chất lượng, mã định danh, phiên bản và ngày hiệu lực.
3. Xác định thứ tự nạp dữ liệu và phụ thuộc khi migration.
4. Đối soát số lượng, số dư, giao dịch mở và dữ liệu lưu trữ.
5. Xây dựng phân quyền, bảo mật, lưu giữ và truy xuất phù hợp.

**Lưu ý quan trọng:** ba nhóm master, reference và transaction phân loại dữ liệu theo vai trò nghiệp vụ; “historical” chủ yếu mô tả chiều thời gian/lưu trữ. Một giao dịch đã đóng kỳ vẫn là dữ liệu giao dịch và đồng thời là dữ liệu lịch sử. Một phiên bản cũ của nhà cung cấp là lịch sử thay đổi của dữ liệu chủ. Không ép bốn nhóm thành bốn tập hoàn toàn tách biệt.

## 2. Tổng quan bốn nhóm dữ liệu

| Nhóm | Mục đích | Ví dụ ERP | Cách quản lý điển hình |
|---|---|---|---|
| **Master data** | Mô tả đối tượng nghiệp vụ được dùng lặp lại trong nhiều quy trình. | Khách hàng, nhà cung cấp, hàng hóa, nhân viên, pháp nhân, kho, tài khoản kế toán, cost center. | Có owner, mã định danh, quy trình tạo/sửa, kiểm tra trùng, ngày hiệu lực và phân phối tới hệ thống sử dụng. |
| **Reference data** | Chuẩn hóa các mã và giá trị được dùng để phân loại, diễn giải hoặc kiểm tra dữ liệu khác. | Tiền tệ, đơn vị tính, quốc gia, điều khoản thanh toán, mã thuế, loại chứng từ, trạng thái, lý do điều chỉnh. | Có danh mục chuẩn, nguồn quản lý, phiên bản, hiệu lực và mapping giữa hệ thống. |
| **Transaction data** | Ghi nhận sự kiện hoặc hoạt động nghiệp vụ tại một thời điểm. | PO, SO, phiếu nhập/xuất, hóa đơn, thanh toán, bút toán, phê duyệt, kiểm kê. | Gắn ID, thời gian, chủ thể, trạng thái, tham chiếu master/reference; kiểm soát ghi nhận, sửa, đảo và đối soát. |
| **Historical data** | Giữ lại dữ liệu cũ, snapshot, phiên bản và dấu vết để tra cứu, báo cáo, kiểm toán hoặc đáp ứng chính sách lưu giữ. | Hóa đơn đã đóng kỳ, PO đã hoàn tất, lịch sử giá, phiên bản địa chỉ nhà cung cấp, audit log, snapshot số dư. | Có nguồn gốc, thời điểm, chính sách retention, quyền truy cập, khả năng truy xuất và điều kiện archive/xóa. |

### 2.1. Dữ liệu không chỉ có một nhãn

Một bản ghi có thể mang nhiều thuộc tính phân loại:

- **Loại nghiệp vụ:** master/reference/transaction.
- **Vòng đời:** nháp, đang hiệu lực, đã đóng, đã hủy, lưu trữ.
- **Thời gian:** ngày tạo, ngày hiệu lực, ngày ghi nhận, ngày đóng.
- **Độ nhạy cảm:** công khai, nội bộ, mật hoặc mức phân loại do doanh nghiệp quy định.
- **Nguồn gốc:** ERP, hệ thống cũ, ứng dụng tích hợp, người dùng hoặc nguồn bên ngoài.

Các chiều này không thay thế nhau. Ví dụ, hồ sơ nhân viên là master data, có thể chứa thông tin nhạy cảm và có phiên bản lịch sử; hóa đơn đã ghi sổ là transaction data, có thể được lưu trong kho historical archive và vẫn phải kiểm soát truy cập.

## 3. Dữ liệu chủ (Master Data)

### 3.1. Đặc điểm

Master data mô tả các đối tượng nghiệp vụ có vòng đời tương đối dài và được nhiều giao dịch tham chiếu. Một đối tượng thường có mã định danh, tên, thuộc tính, quan hệ với đối tượng khác và trạng thái hiệu lực.

Ví dụ:

| Miền dữ liệu chủ | Đối tượng | Thuộc tính thường gặp |
|---|---|---|
| Khách hàng | Customer | Mã khách hàng, tên pháp lý, địa chỉ, điều khoản thanh toán, nhóm khách hàng, trạng thái. |
| Nhà cung cấp | Supplier/Vendor | Mã NCC, tên pháp lý, thông tin liên hệ, điều khoản, tài khoản nhận tiền, trạng thái xác minh. |
| Sản phẩm | Item/Product | Mã hàng, mô tả, nhóm hàng, base UoM, barcode, tracking lô/serial, trạng thái. |
| Tổ chức | Legal entity/Business unit | Mã pháp nhân, đơn vị, quan hệ tổ chức, ngày hiệu lực. |
| Kho | Warehouse/Location | Mã kho, vị trí, pháp nhân, loại kho và trạng thái. |
| Tài chính | Chart of accounts/Cost center | Mã tài khoản, mã chi phí, cấu trúc phân cấp, phạm vi sử dụng. |
| Nhân sự | Employee/User reference | Mã nhân viên, đơn vị, vai trò tổ chức và trạng thái làm việc. |

Master data không phải lúc nào cũng “ít thay đổi”. Địa chỉ, điều khoản thanh toán, người liên hệ hoặc trạng thái nhà cung cấp có thể thay đổi thường xuyên. Điều quan trọng là thay đổi phải có owner, lý do, ngày hiệu lực, lịch sử và kiểm soát phê duyệt.

### 3.2. Quản trị vòng đời dữ liệu chủ

Một quy trình tạo/sửa master data nên gồm:

1. Người có thẩm quyền gửi yêu cầu tạo mới hoặc thay đổi.
2. Kiểm tra trường bắt buộc, định dạng, mã số, quan hệ và khả năng trùng.
3. Data steward kiểm tra tính đầy đủ và chuẩn hóa.
4. Owner nghiệp vụ phê duyệt thuộc tính quan trọng hoặc thay đổi nhạy cảm.
5. Hệ thống tạo ID, trạng thái, ngày hiệu lực và audit.
6. Dữ liệu được phân phối tới các hệ thống sử dụng theo cơ chế tích hợp đã duyệt.
7. Theo dõi lỗi đồng bộ, thay đổi, ngừng hiệu lực và lưu trữ.

Không nên cho mọi người dùng tự tạo khách hàng, nhà cung cấp hoặc mã hàng nếu dữ liệu đó ảnh hưởng kế toán, mua sắm, thanh toán hoặc báo cáo hợp nhất. Có thể cho phép tạo bản nháp nhưng phải qua kiểm tra/duyệt trước khi giao dịch được sử dụng.

### 3.3. Mã định danh và bản ghi chuẩn

Các hệ thống có thể dùng mã khác nhau cho cùng một đối tượng. Cần xác định:

- **Business/natural key:** mã có ý nghĩa nghiệp vụ, ví dụ mã số nhà cung cấp hoặc mã hàng.
- **Technical/surrogate key:** ID kỹ thuật duy nhất trong ERP hoặc nền tảng dữ liệu.
- **Cross-reference:** bảng ánh xạ ID hệ thống nguồn, ID ERP và ID hệ thống tích hợp.
- **Golden record:** bản ghi chuẩn được chọn sau khi xử lý trùng và xung đột thuộc tính.

Không dùng tên hiển thị làm khóa duy nhất nếu tên có thể trùng hoặc thay đổi. Nếu một nhà cung cấp xuất hiện ở nhiều hệ thống, cần quy tắc nhận diện và hợp nhất; không gộp hai pháp nhân khác nhau chỉ vì tên gần giống.

### 3.4. Dữ liệu chủ dùng chung và dữ liệu theo pháp nhân

Trong ERP nhiều pháp nhân, một số thuộc tính có thể dùng chung (ví dụ danh mục hàng), nhưng trạng thái, tài khoản, điều khoản, thuế, kho hoặc quyền sử dụng có thể khác theo pháp nhân. Thiết kế phải xác định:

- Thuộc tính nào thuộc cấp tập đoàn?
- Thuộc tính nào thuộc cấp pháp nhân/đơn vị?
- Có kế thừa từ cấp trên không?
- Ai được thay đổi và phê duyệt ở từng cấp?
- Nếu hai đơn vị có thông tin khác nhau, đâu là nguồn có thẩm quyền?

Không nhân bản toàn bộ master data cho mỗi pháp nhân nếu có thể dùng chung một ID và cấu hình phạm vi. Ngược lại, cũng không ép dùng chung một thuộc tính nếu có căn cứ địa phương hợp lệ.

## 4. Dữ liệu tham chiếu (Reference Data)

### 4.1. Vai trò

Reference data cung cấp danh sách mã/giá trị được kiểm soát để dữ liệu khác sử dụng nhất quán. Nó thường ít thay đổi hơn transaction data, nhưng một số danh mục có thể thay đổi theo thời gian, phiên bản sản phẩm hoặc chính sách.

Ví dụ:

- Tiền tệ và mã tiền tệ.
- Đơn vị tính, nhóm UoM và quy tắc quy đổi.
- Quốc gia, tỉnh/thành, vùng hoặc khu vực giao hàng.
- Điều khoản thanh toán, phương thức thanh toán và điều kiện giao hàng.
- Mã thuế, nhóm thuế hoặc lý do miễn/giảm theo cấu hình đã được xác minh.
- Loại chứng từ, trạng thái, lý do hủy, lý do điều chỉnh và mã lỗi.
- Nhóm sản phẩm, loại khách hàng, nhóm nhà cung cấp và mã ngành.

Một số tổ chức xếp chart of accounts, cost center hoặc UoM vào master data thay vì reference data. Cách phân loại có thể khác theo mô hình quản trị. Điều cần thống nhất là **ai sở hữu, nguồn nào chuẩn, ai phê duyệt thay đổi, hệ thống nào sử dụng và cách quản lý hiệu lực**.

### 4.2. Quy tắc quản lý danh mục tham chiếu

| Quy tắc | Ý nghĩa |
|---|---|
| Mã duy nhất | Mỗi giá trị có code ổn định trong phạm vi danh mục. |
| Mô tả đa ngôn ngữ | Nhãn hiển thị có thể khác nhưng không làm thay đổi ý nghĩa mã. |
| Ngày hiệu lực | Biết giá trị áp dụng từ khi nào và hết hiệu lực khi nào. |
| Trạng thái | Active, inactive, deprecated hoặc trạng thái được định nghĩa. |
| Quan hệ | Một giá trị có thể thuộc nhóm, cấp cha hoặc phạm vi pháp nhân. |
| Version | Biết phiên bản danh mục đã được dùng trong giao dịch hoặc tích hợp. |
| Mapping | Ánh xạ mã giữa hệ thống cũ, ERP và đối tác. |
| Owner | Xác định đơn vị chịu trách nhiệm định nghĩa và phê duyệt. |

Không xóa một mã tham chiếu đã được giao dịch sử dụng. Khi mã không còn dùng, thường cần ngừng hiệu lực hoặc đánh dấu deprecated, giữ khả năng tra cứu giao dịch lịch sử.

### 4.3. Thay đổi reference data có thể ảnh hưởng lịch sử

Ví dụ, điều khoản thanh toán NET30 được đổi tên hoặc không còn được dùng cho khách hàng mới. Giao dịch cũ cần tiếp tục thể hiện điều khoản đã áp dụng tại thời điểm phát sinh. Tùy thiết kế, hệ thống có thể lưu mã và snapshot mô tả/điều kiện tại thời điểm giao dịch. Không sửa định nghĩa cũ theo cách làm thay đổi nghĩa của chứng từ đã ghi nhận.

## 5. Dữ liệu giao dịch (Transaction Data)

### 5.1. Đặc điểm

Transaction data ghi nhận sự kiện hoặc hoạt động cụ thể, thường có ngày giờ, chủ thể, trạng thái, số lượng/giá trị và tham chiếu tới master/reference data.

Ví dụ:

| Quy trình | Dữ liệu giao dịch |
|---|---|
| Procure-to-Pay | Purchase requisition, PO, receipt, supplier invoice, payment. |
| Order-to-Cash | Sales order, delivery, customer invoice, receipt/payment. |
| Inventory | Goods receipt, goods issue, transfer, adjustment, stock count. |
| Finance | Journal entry, accrual, reconciliation, settlement. |
| Production | Production order, material issue, output confirmation, scrap. |
| Workflow | Submission, approval decision, rejection, delegation action. |

Một giao dịch có thể có header và nhiều line; mỗi dòng có thể tham chiếu item, UoM, warehouse, cost center, tax code hoặc account. Các tham chiếu này cần ổn định để báo cáo và kiểm toán không bị thay đổi khi master data cập nhật.

### 5.2. Trạng thái và tính bất biến

Giao dịch thường có vòng đời như Draft → Submitted → Approved → Posted/Released → Closed hoặc Rejected/Cancelled. Quy trình thực tế phụ thuộc loại chứng từ và cấu hình ERP.

Nguyên tắc kiểm soát:

- Khi còn nháp, có thể cho sửa theo quyền.
- Khi đã gửi duyệt, thay đổi trường trọng yếu có thể yêu cầu thu hồi hoặc duyệt lại.
- Khi đã ghi sổ/phát hành, không tùy tiện ghi đè nội dung đã được ghi nhận.
- Sai sót sau ghi sổ thường cần chứng từ đảo/điều chỉnh theo quy trình có audit.
- Mọi giao dịch cần giữ liên kết tới nguồn, người tạo, người duyệt, thời điểm và phiên bản.

Không phải tất cả transaction đều bất biến tuyệt đối; một số trạng thái cho phép sửa hoặc hủy. Tuy nhiên, mọi thay đổi phải tuân theo chính sách nghiệp vụ và giữ được dấu vết cần thiết.

### 5.3. Quan hệ giữa transaction và master/reference

Một PO có thể tham chiếu:

- Supplier ID từ master data.
- Item ID từ master data.
- Currency, UoM và payment terms từ reference data.
- Legal entity, warehouse và cost center từ dữ liệu tổ chức/master.
- Người tạo và người duyệt từ danh tính/role.

Nếu nhà cung cấp đổi địa chỉ sau khi PO đã phát hành, PO lịch sử có thể cần giữ địa chỉ giao dịch tại thời điểm phát hành. Vì vậy, hệ thống cần xác định trường nào tham chiếu động tới master hiện tại và trường nào phải lưu snapshot trên chứng từ.

## 6. Dữ liệu lịch sử (Historical Data)

### 6.1. Những loại lịch sử thường gặp

- Giao dịch đã hoàn tất hoặc đã đóng kỳ.
- Phiên bản cũ của master/reference data.
- Snapshot số dư, tồn kho, công nợ hoặc trạng thái tại một thời điểm.
- Audit log về ai tạo, sửa, duyệt, hủy hoặc truy cập.
- Lịch sử thay đổi cấu hình, quyền, workflow và tích hợp.
- Tệp đính kèm, biên bản, chứng từ nguồn và bằng chứng nghiệm thu.

**Historical data không đồng nghĩa với dữ liệu cũ có thể xóa.** Một hóa đơn đã đóng kỳ có thể cần giữ để tra cứu, kiểm toán hoặc đáp ứng chính sách lưu giữ. Một bản ghi master đã hết hiệu lực có thể vẫn được giao dịch cũ tham chiếu.

### 6.2. Phân biệt lịch sử nghiệp vụ và audit trail

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Business history | Cho biết điều gì đã xảy ra trong quy trình. | PO được gửi, nhận hàng, lập hóa đơn, thanh toán và đóng. |
| Master change history | Cho biết thuộc tính đối tượng thay đổi thế nào. | Địa chỉ NCC đổi từ A sang B, ai duyệt và ngày hiệu lực. |
| Audit trail | Cho biết ai thực hiện hành động nào trên hệ thống. | User X sửa cost center, thời điểm, nguồn gọi và kết quả. |
| Snapshot/archive | Giữ trạng thái dữ liệu tại một thời điểm hoặc lưu trữ theo chính sách. | Tồn kho cuối kỳ hoặc bản sao chứng từ đã đóng. |

Audit trail không thay thế chứng từ nghiệp vụ; snapshot không thay thế sổ giao dịch chi tiết. Cần xác định nguồn nào được dùng cho từng mục đích tra cứu và đối soát.

### 6.3. Chính sách lưu giữ và truy xuất

Chính sách historical data cần xác định:

- Loại dữ liệu và mục đích giữ.
- Thời hạn lưu theo quy định áp dụng, hợp đồng và chính sách doanh nghiệp.
- Chủ sở hữu, người được phép truy cập và quy trình cấp quyền.
- Cách lưu trữ, mã hóa, backup, archive và kiểm tra khả năng đọc lại.
- Điều kiện legal hold hoặc tạm dừng xóa khi có tranh chấp/kiểm toán.
- Cách xóa, ẩn danh hoặc tiêu hủy khi hết thời hạn và không còn nghĩa vụ giữ.
- Khả năng truy xuất từ ERP hoặc kho lưu trữ mà không làm sai báo cáo hiện hành.

Không tự đặt một thời hạn lưu chung cho mọi loại dữ liệu. Pháp chế, tài chính, bảo mật và data owner cần xác nhận thời hạn theo loại hồ sơ và phạm vi pháp nhân.

## 7. Cách phân loại một bộ dữ liệu

Khi nhận một bảng/file từ hệ thống cũ, không nên phân loại chỉ theo tên file. Hãy đặt các câu hỏi:

1. Bản ghi mô tả đối tượng dùng lại nhiều lần, một danh sách mã chuẩn hay một sự kiện phát sinh?
2. Nó được tham chiếu bởi những quy trình và hệ thống nào?
3. Có trạng thái, ngày hiệu lực, ngày ghi nhận hoặc lịch sử phiên bản không?
4. Ai tạo/sửa và ai có quyền phê duyệt?
5. Nguồn nào là system of record?
6. Bản ghi có cần chuyển sang ERP hoạt động, chỉ lưu trữ hay cả hai?
7. Có dữ liệu nhạy cảm, thời hạn lưu hoặc yêu cầu legal hold không?

### 7.1. Ma trận phân loại minh họa

| Dataset/bản ghi | Nhóm nghiệp vụ chính | Chiều lịch sử | Chủ sở hữu gợi ý |
|---|---|---|---|
| Danh mục nhà cung cấp | Master | Phiên bản thông tin, trạng thái cũ | Mua hàng/AP |
| Mã tiền tệ, UoM, điều khoản thanh toán | Reference | Phiên bản và ngày hiệu lực | Tài chính/data steward |
| PO đang mở | Transaction | Có lịch sử thay đổi và phê duyệt | Mua hàng |
| Phiếu nhập đã ghi nhận | Transaction | Lịch sử nghiệp vụ | Kho |
| Hóa đơn đã đóng kỳ | Transaction + historical archive | Lịch sử tài chính/chứng từ | Kế toán |
| Snapshot tồn kho cuối kỳ | Historical snapshot | Trạng thái tại ngày chốt | Kho/kế toán |
| Audit log thay đổi quyền | Audit/history | Dấu vết hành động | IT/security |
| Mã lý do hủy chứng từ | Reference | Phiên bản danh mục | Chủ quy trình |

### 7.2. Phân loại theo độ nhạy cảm là chiều riêng

Sau khi xác định loại nghiệp vụ, cần gắn nhãn bảo mật theo chính sách tổ chức, ví dụ:

- Public: có thể công bố.
- Internal: dùng nội bộ.
- Confidential: chỉ nhóm có nhu cầu nghiệp vụ được truy cập.
- Restricted: dữ liệu rất nhạy cảm, yêu cầu kiểm soát chặt hơn.

Tên mức phân loại chỉ là ví dụ; tổ chức cần dùng taxonomy thực tế của mình. Một master record nhà cung cấp có thể chứa trường công khai và trường tài khoản ngân hàng hạn chế. Không nhất thiết toàn bộ bản ghi có cùng mức nhạy cảm; có thể cần phân loại theo trường hoặc tệp đính kèm.

## 8. Data governance: owner, steward và custodian

### 8.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Chịu trách nhiệm nghiệp vụ về định nghĩa, chất lượng, quyền sử dụng và quyết định thay đổi dữ liệu thuộc miền mình. |
| **Data steward** | Duy trì quy tắc, kiểm tra chất lượng, chuẩn hóa, xử lý trùng và điều phối yêu cầu thay đổi. |
| **Data custodian** | Quản lý kỹ thuật: lưu trữ, backup, truy cập, tích hợp, bảo mật và khả năng phục hồi. |
| **System owner** | Chịu trách nhiệm hệ thống lưu/ xử lý dữ liệu và vận hành theo kiến trúc. |
| **Data consumer** | Sử dụng dữ liệu theo mục đích và quyền đã được cấp; báo lỗi hoặc nhu cầu chất lượng. |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm và xung đột cần được ghi rõ. Đối tác triển khai có thể hỗ trợ cấu hình/migration nhưng không tự trở thành owner nghiệp vụ của dữ liệu doanh nghiệp.

### 8.2. RACI ví dụ

| Hoạt động | Data owner | Data steward | IT/custodian | Người dùng |
|---|---|---|---|---|
| Định nghĩa dữ liệu và chuẩn mã | A | R | C | C |
| Tạo/sửa bản ghi thường ngày | A | R/C | I | R theo quyền |
| Phê duyệt thay đổi nhạy cảm | A/R | C | C | I |
| Backup, phân quyền kỹ thuật | C | I | A/R | I |
| Làm sạch và deduplicate | A | R | C | C |
| Đối soát migration | A | R | R/C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Ma trận cần điều chỉnh theo governance thực tế và loại dữ liệu.

### 8.3. Data dictionary và metadata

Mỗi trường quan trọng nên có:

- Tên kỹ thuật và tên nghiệp vụ.
- Định nghĩa, kiểu dữ liệu, độ dài/precision và đơn vị.
- Bắt buộc/tùy chọn, domain, validation và giá trị mặc định.
- Nguồn chuẩn, owner, steward và hệ thống tiêu thụ.
- Mức nhạy cảm, mục đích sử dụng, retention và quyền truy cập.
- Quy tắc mapping, chuyển đổi, ngày hiệu lực và lịch sử thay đổi.

Data dictionary giúp đội nghiệp vụ, tích hợp, migration, QA và báo cáo dùng cùng một định nghĩa.

## 9. Chất lượng dữ liệu và kiểm soát

Chất lượng dữ liệu cần đo theo từng miền, không chỉ dùng một chỉ số “data quality 95%” chung.

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Completeness | Đủ trường bắt buộc. | Supplier có tên pháp lý và trạng thái. |
| Accuracy | Phản ánh đúng thực tế. | Địa chỉ, số lượng, tài khoản được xác minh. |
| Validity | Đúng định dạng/domain/rule. | UoM thuộc nhóm hợp lệ, ngày đúng định dạng. |
| Consistency | Không mâu thuẫn giữa hệ thống/bản ghi. | Một mã NCC có cùng định danh giữa ERP và hệ thống mua sắm. |
| Uniqueness | Không tạo bản ghi trùng theo tiêu chí nhận diện. | Không có hai supplier cùng khóa định danh trong phạm vi cần duy nhất. |
| Timeliness | Cập nhật đúng thời điểm cần dùng. | Trạng thái nhà cung cấp bị khóa được đồng bộ kịp thời. |
| Referential integrity | Quan hệ tham chiếu tồn tại và hợp lệ. | PO line tham chiếu item, UoM và cost center có hiệu lực. |

### 9.1. Quy tắc kiểm soát theo nhóm

- **Master:** kiểm tra trùng, trường bắt buộc, owner, trạng thái, quan hệ tổ chức và phê duyệt.
- **Reference:** kiểm tra code duy nhất, ngày hiệu lực, mapping, version và tác động khi ngừng hiệu lực.
- **Transaction:** kiểm tra khóa, trạng thái, số lượng/giá trị, người thực hiện, liên kết chứng từ và chống ghi trùng.
- **Historical:** kiểm tra tính toàn vẹn, khả năng đọc lại, nguồn gốc, retention, audit và quyền truy xuất.

### 9.2. Xử lý lỗi dữ liệu

Không sửa hàng loạt chỉ để làm cho báo cáo chất lượng đạt ngưỡng. Mỗi lỗi cần có:

1. Mã lỗi và loại dữ liệu.
2. Bản ghi bị ảnh hưởng và nguồn.
3. Mức độ/tác động nghiệp vụ.
4. Người chịu trách nhiệm và thời hạn.
5. Phương án sửa, loại bỏ, giữ lại hoặc xin ngoại lệ.
6. Bằng chứng sau xử lý và kết quả kiểm tra lại.

Nếu không xác định được giá trị đúng, đưa vào exception queue để data owner quyết định; không tự suy đoán giá trị thay thế.

## 10. Tích hợp và system of record

Trong môi trường nhiều hệ thống, một dữ liệu có thể xuất hiện ở ERP, CRM, HR, WMS, e-commerce hoặc hệ thống đối tác. Phải xác định nơi nào có thẩm quyền tạo và thay đổi.

### 10.1. Quy tắc nguồn chuẩn

| Miền | Ví dụ system of record có thể chọn | Điểm cần thống nhất |
|---|---|---|
| Khách hàng/nhà cung cấp | ERP hoặc MDM tùy kiến trúc | Ai tạo mã, kiểm tra trùng và phê duyệt? |
| Nhân viên/người dùng | HR/IAM | Khi nghỉ việc/chuyển đơn vị, quyền và dữ liệu ERP cập nhật thế nào? |
| Hàng hóa/UoM | ERP/PLM/MDM tùy tổ chức | Ai quản lý mã, thuộc tính kỹ thuật và quy cách? |
| Tiền tệ/điều khoản/mã tham chiếu | Nguồn danh mục tập trung hoặc ERP | Ai phê duyệt phiên bản và ngày hiệu lực? |
| PO/receipt/invoice/journal | ERP theo quy trình được chọn | Hệ thống nào phát sinh và ghi nhận giao dịch chính thức? |
| Log tích hợp | Nền tảng integration/observability | Lưu ID, thời điểm, payload đã che và kết quả ra sao? |

Không giả định ERP luôn là nguồn chuẩn cho mọi dữ liệu. Quyết định phụ thuộc kiến trúc doanh nghiệp, giải pháp được chọn và trách nhiệm nghiệp vụ.

### 10.2. Kiểm soát đồng bộ

Interface contract phải mô tả:

- Nguồn/đích, chiều đồng bộ và sự kiện kích hoạt.
- Khóa định danh, cross-reference và schema version.
- Trường nào được phép cập nhật từ nguồn nào.
- Cách xử lý xung đột, dữ liệu đến muộn, retry và thông điệp trùng.
- Tần suất, timeout, SLA và giám sát.
- Log, correlation ID, đối soát và người xử lý lỗi.

Nếu hai hệ thống đều cho sửa cùng một thuộc tính mà không có quy tắc ưu tiên, dữ liệu có thể ghi đè qua lại. Cần một nguồn có thẩm quyền hoặc quy trình giải quyết xung đột có owner.

## 11. Di chuyển dữ liệu khi triển khai ERP

Migration cần được lập kế hoạch theo nhóm dữ liệu và phụ thuộc, không phải một lần import tất cả file vào ERP.

### 11.1. Thứ tự nạp tham khảo

Một thứ tự thường gặp:

1. **Reference data:** tiền tệ, UoM, loại chứng từ, điều khoản, mã thuế và danh mục chuẩn.
2. **Organization/master prerequisites:** pháp nhân, đơn vị, kho, tài khoản, cost center và cấu trúc tổ chức.
3. **Core master data:** item, supplier, customer, employee hoặc các đối tượng cần thiết.
4. **Relationships/configuration:** quan hệ, bảng giá, quy cách, điều kiện và phân quyền liên quan.
5. **Opening balances/open positions:** tồn đầu kỳ, công nợ, số dư tài khoản và các vị thế mở theo thiết kế cutover.
6. **Open transactions:** PO/SO, receipt chưa đối chiếu, hóa đơn chưa thanh toán và giao dịch còn xử lý.
7. **Historical archive:** dữ liệu cũ được chọn để chuyển vào ERP hoặc kho lưu trữ tra cứu theo quyết định.

Thứ tự thực tế phụ thuộc quan hệ khóa và kiến trúc. Ví dụ, chart of accounts và pháp nhân có thể cần trước một số cấu hình; user/role có thể nạp gần thời điểm kiểm thử hoặc go-live. Không có một trình tự cứng cho mọi dự án.

### 11.2. Phân biệt chuyển dữ liệu hoạt động và lưu trữ lịch sử

Không phải toàn bộ lịch sử nhiều năm phải nạp thành giao dịch đang hoạt động trong ERP mới. Cần quyết định theo từng loại:

- Dữ liệu chủ đang hiệu lực: thường cần nạp để tạo giao dịch mới.
- Giao dịch đang mở: thường cần chuyển để tiếp tục xử lý, kèm trạng thái và số dư còn lại.
- Giao dịch đã đóng: có thể nạp chọn lọc, lưu trong kho lịch sử hoặc cung cấp truy cập hệ thống cũ theo chính sách.
- Audit/log: có thể giữ trong kho lưu trữ riêng, miễn bảo đảm khả năng truy xuất và retention.
- Snapshot/số dư đầu kỳ: nạp theo cutover plan và đối soát với hệ thống nguồn.

Không vừa nạp toàn bộ giao dịch lịch sử đã hoàn tất vừa nạp số dư đầu kỳ được tạo từ chính các giao dịch đó mà không có thiết kế loại trừ; điều này có thể gây ghi nhận trùng.

### 11.3. Các bước migration

1. Inventory: xác định file/bảng, owner, nguồn, số lượng, quan hệ và phạm vi.
2. Profiling: đo thiếu, trùng, sai định dạng, mã không hợp lệ và tham chiếu đứt.
3. Mapping: ánh xạ trường/mã nguồn sang đích, ghi rõ quy tắc chuyển đổi.
4. Cleansing: xử lý trùng, chuẩn hóa, xác nhận ngoại lệ với owner.
5. Trial load: nạp thử trên môi trường không production và lưu log.
6. Reconciliation: đối chiếu số lượng, giá trị, khóa, quan hệ và trạng thái.
7. Sign-off: data owner/kế toán/kho xác nhận theo miền.
8. Final migration: snapshot cuối, nạp chính thức, đối soát và ghi nhận quyết định cutover.

## 12. Đối soát và bằng chứng migration

### 12.1. Đối soát theo nhóm dữ liệu

| Nhóm | Chỉ tiêu cần đối chiếu |
|---|---|
| Reference | Số mã, code, mô tả, trạng thái, ngày hiệu lực và mapping. |
| Master | Số bản ghi nguồn/đích, số trùng xử lý, bản ghi loại trừ, quan hệ và thuộc tính trọng yếu. |
| Transaction | Số chứng từ/dòng, trạng thái, tổng số lượng, tổng giá trị, liên kết header-line và giao dịch mở. |
| Historical | Số bản ghi/tệp, kỳ, phạm vi lưu, khả năng truy xuất, checksum hoặc kiểm tra toàn vẹn phù hợp. |

### 12.2. Đối soát số lượng và giá trị

Với dữ liệu tài chính/kho, cần đối chiếu tổng kiểm soát theo pháp nhân, kỳ, tiền tệ, tài khoản, kho và loại giao dịch. Nếu có chênh lệch, phải phân tích nguyên nhân như tỷ giá, UoM, làm tròn, thời điểm snapshot, giao dịch đang xử lý hoặc quy tắc loại trừ.

Một công thức kiểm tra cơ bản:

\[
\text{Số bản ghi nguồn trong phạm vi}
=\text{Số bản ghi nạp thành công}
+\text{Số bản ghi loại trừ được duyệt}
+\text{Số bản ghi lỗi đang xử lý}
\]

Đến thời điểm sign-off, số bản ghi lỗi chưa xử lý phải đạt ngưỡng được phê duyệt; với dữ liệu tài chính trọng yếu, không tự chấp nhận sai lệch chỉ vì tỷ lệ tổng thể cao.

### 12.3. Hồ sơ bằng chứng

- Source snapshot ID, thời điểm trích xuất và bộ lọc.
- Mapping version, cleansing rule và danh sách ngoại lệ.
- Load job ID, log, reject report và checksum nếu áp dụng.
- Reconciliation report theo từng miền.
- Danh sách chênh lệch, owner, quyết định và bằng chứng đóng.
- Chữ ký data owner, kế toán, kho hoặc chủ quy trình.

## 13. Ví dụ thực hành: phân loại dữ liệu cho doanh nghiệp phân phối

**Bối cảnh giả định:** Công ty An Phát triển khai ERP mới cho một pháp nhân phân phối. Phạm vi gồm mua hàng, kho, bán hàng và kế toán phải trả. Dữ liệu được lấy từ hệ thống cũ và một số file danh mục đang được các phòng ban quản lý.

### 13.1. Phân loại bộ dữ liệu

| Dữ liệu | Phân loại | Quyết định quản trị |
|---|---|---|
| Danh mục nhà cung cấp | Master | Mua hàng/AP làm owner; kiểm tra trùng và xác minh trạng thái trước khi dùng. |
| Danh mục mặt hàng | Master | Chủ sản phẩm/kho xác nhận mã, nhóm, base UoM và tracking. |
| Danh mục kho/vị trí | Master | Kho xác nhận cấu trúc và phạm vi pháp nhân. |
| Tiền tệ, UoM, điều khoản thanh toán | Reference | Tài chính/data steward duyệt danh mục và mapping. |
| Mã lý do điều chỉnh tồn | Reference | Chủ kho và kiểm soát nội bộ xác nhận tập giá trị. |
| PO đang mở | Transaction | Chuyển phần nghĩa vụ còn mở và trạng thái hiện tại. |
| Phiếu nhận đã ghi sổ | Transaction + historical | Giữ liên kết chứng từ và bằng chứng nhận; không tạo lại như giao dịch mới nếu đã được phản ánh trong số dư. |
| Hóa đơn đã đóng kỳ | Transaction + historical archive | Quyết định nạp tra cứu hay giữ ở kho lưu trữ theo chính sách. |
| Snapshot tồn kho cuối kỳ | Historical snapshot/opening position | Nạp theo cutover và đối soát với sổ kho/kế toán. |
| Log thay đổi tài khoản NCC | Audit/history | Lưu theo chính sách; hạn chế truy cập vì có thể chứa thông tin nhạy cảm. |

### 13.2. Xử lý một PO đang mở

Giả sử hệ thống cũ có PO-1001 mua **15 BOX**, mỗi BOX gồm **24 EA**. Đã nhận và ghi nhận **8 BOX**, còn lại **7 BOX** chưa nhận. Khi cutover:

\[
Q_{\text{đặt}}=15\times24=360\ EA
\]

\[
Q_{\text{đã nhận}}=8\times24=192\ EA
\]

\[
Q_{\text{còn mở}}=(15-8)\times24=168\ EA=7\ BOX
\]

ERP mới cần nhận được trạng thái nghĩa vụ còn mở **7 BOX/168 EA**, cùng tham chiếu PO nguồn và thông tin đã nhận. Phần 8 BOX đã nhận là lịch sử giao dịch; không tạo thêm một lần nhận mới chỉ để tái hiện lịch sử nếu lượng đó đã nằm trong tồn đầu kỳ. Cách chuyển chi tiết receipt hoặc archive phải theo thiết kế cutover và đối soát.

### 13.3. Checklist sign-off ví dụ

- Owner xác nhận supplier/item/warehouse master đã chuẩn hóa và không còn duplicate chưa xử lý.
- Reference data như UoM, tiền tệ và payment terms có mapping được duyệt.
- PO-1001 còn mở 7 BOX; receipt 8 BOX có thể truy xuất theo chứng từ nguồn.
- Tồn đầu kỳ phản ánh đúng lượng đã nhận, không cộng trùng receipt lịch sử.
- Hóa đơn đóng kỳ có phương án lưu trữ và tra cứu.
- Audit thay đổi nhà cung cấp được bảo vệ và cấp quyền đúng.
- Báo cáo nguồn–đích và biên bản xác nhận được lưu theo phiên bản migration.

## 14. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi master và reference là một loại không cần phân biệt. | Không rõ ai sở hữu đối tượng và ai quản lý danh mục mã. | Quy định taxonomy và owner cho từng miền. |
| Coi historical là một loại hoàn toàn tách biệt. | Một giao dịch đã đóng có thể bị bỏ khỏi phân loại nghiệp vụ hoặc lưu sai chính sách. | Gắn loại nghiệp vụ và chiều thời gian/lưu trữ riêng. |
| Dùng tên làm khóa định danh. | Trùng hoặc đổi tên làm đứt liên kết. | Dùng ID ổn định và cross-reference. |
| Cho sửa master data không có phê duyệt. | Sai đối tác, tài khoản, mã hàng hoặc dữ liệu báo cáo. | Owner, steward, validation, SoD và audit. |
| Xóa reference code đã dùng. | Giao dịch lịch sử không thể diễn giải. | Ngừng hiệu lực, giữ mapping và version. |
| Nạp tất cả lịch sử vào ERP mới. | Tốn chi phí, tăng rủi ro và có thể ghi trùng. | Phân loại open, closed, archive và retention. |
| Chuyển số dư mà không xét giao dịch mở. | Số dư hoặc nghĩa vụ bị thiếu/trùng. | Đối soát opening balance với open transactions. |
| Chỉ kiểm tra số lượng bản ghi. | Giá trị, quan hệ và trạng thái có thể sai. | Đối soát số lượng, giá trị, khóa, quan hệ và nghiệp vụ. |
| Không xác định system of record. | Hệ thống ghi đè dữ liệu lẫn nhau. | Quy định nguồn chuẩn, chiều đồng bộ và owner. |
| Không lưu mapping/exception log. | Không giải thích được dữ liệu đã chuyển đổi ra sao. | Version hóa mapping và lưu bằng chứng migration. |

## 15. Checklist quản trị và nghiệm thu dữ liệu ERP

### Phân loại và sở hữu

- [ ] Mỗi miền dữ liệu được phân loại master, reference, transaction hoặc lịch sử phù hợp.
- [ ] Nếu dữ liệu vừa là transaction vừa được lưu historical, hai chiều được ghi riêng.
- [ ] Có data owner, steward, custodian và system owner.
- [ ] Có system of record và quy tắc đồng bộ cho từng miền/thuộc tính.
- [ ] Data dictionary, mã định danh và cross-reference được quản lý.

### Chất lượng và kiểm soát

- [ ] Có quy tắc completeness, accuracy, validity, consistency, uniqueness, timeliness và referential integrity.
- [ ] Tạo/sửa master và reference có quyền, phê duyệt, ngày hiệu lực và audit.
- [ ] Transaction có trạng thái, tham chiếu, chống trùng và quy tắc sửa/đảo.
- [ ] Historical có retention, archive, quyền truy cập, legal hold và khả năng truy xuất.
- [ ] Phân loại độ nhạy cảm là chiều riêng, không thay thế loại dữ liệu nghiệp vụ.

### Migration và đối soát

- [ ] Inventory, profiling, mapping, cleansing và owner xử lý ngoại lệ đã hoàn tất.
- [ ] Thứ tự nạp theo phụ thuộc reference/master/transaction được xác định.
- [ ] Open transactions, opening balances và historical archive được phân biệt.
- [ ] Có snapshot, load log, reject report, reconciliation và sign-off theo miền.
- [ ] Số lượng, giá trị, khóa, quan hệ và trạng thái được đối chiếu; sai lệch có quyết định.
- [ ] Không nạp trùng lịch sử đã phản ánh trong số dư hoặc giao dịch mở.

**Kết quả cần đạt:** dữ liệu ERP được quản trị theo đúng vai trò nghiệp vụ và vòng đời. Master data có owner và định danh ổn định; reference data có mã chuẩn và hiệu lực; transaction data có trạng thái và dấu vết; historical data có nguồn gốc, retention và khả năng truy xuất. Khi bốn nhóm được phân loại đúng và liên kết bằng metadata, doanh nghiệp có thể migration, đối soát, phân quyền và vận hành ERP với dữ liệu nhất quán, có thể giải thích và kiểm soát được.
