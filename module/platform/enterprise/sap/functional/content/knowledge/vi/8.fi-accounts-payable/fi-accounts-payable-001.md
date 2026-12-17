# Dữ liệu nhà cung cấp hoặc Business Partner theo vai trò và company code

## Mục tiêu bài học

Trong SAP S/4HANA, nhà cung cấp được quản lý thông qua Business Partner và dữ liệu supplier liên quan. Việc tìm thấy một BP chưa đủ chứng minh có thể hạch toán công nợ ở một company code hoặc đặt mua hàng trong một purchasing organization.

Người làm SAP Functional cần biết dữ liệu nào dùng chung, dữ liệu nào thuộc vai trò và phạm vi tổ chức, rồi đối chiếu chúng với chứng từ thực tế.

Sau bài học này, bạn có thể:

- Phân biệt BP category, grouping, BP role và business role của người dùng.
- Xác định dữ liệu chung, dữ liệu kế toán theo company code và dữ liệu mua hàng.
- Mở rộng nhà cung cấp sang công ty khác mà không tạo trùng đối tác.
- Kiểm tra reconciliation account, điều khoản và phương thức thanh toán cùng các trạng thái kiểm soát.
- Truy từ sai lệch hóa đơn/công nợ về đúng lớp dữ liệu chủ.
- Giải thích vì sao sửa dữ liệu chủ chưa tự sửa mọi chứng từ cũ.

Các tình huống sử dụng dữ liệu học tập độc lập; mã và tài khoản chỉ là quy ước. Bài không báo cáo đã tạo BP hoặc hạch toán trên một hệ thống SAP thực tế. Các trường và chức năng cụ thể cần đối chiếu với edition, release và quy trình của môi trường được cấp.

## 1. Một đối tác, nhiều ngữ cảnh sử dụng

Một đơn vị bên ngoài có thể bán hàng cho nhiều công ty trong tập đoàn. Tên và địa chỉ của đối tác có thể dùng chung, trong khi mỗi công ty có:

- Tài khoản đối chiếu công nợ riêng.
- Điều khoản thanh toán được thỏa thuận riêng.
- Phương thức và hạn chế thanh toán riêng.
- Thông tin thuế hoặc thư từ theo phạm vi áp dụng.
- Trạng thái chặn nghiệp vụ khác nhau.

Nếu người học chỉ kiểm tra tab General Data rồi kết luận “nhà cung cấp đã đủ”, họ bỏ qua phần quyết định công nợ sẽ được ghi nhận và xử lý ở công ty nào.

SAP chia dữ liệu supplier thành general data, accounting data theo company code và purchasing data theo purchasing organization. Vai trò Supplier (Fin.Accounting) FLVN00 và Supplier FLVN01 tương ứng các ngữ cảnh kế toán và mua hàng. [SAP Learning – Maintaining Business Partner Master Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-business-partner-master-data_b4f2836d-945e-4ee9-a1b4-312f32d42c6f).

### 1.1. Bản đồ cần dùng khi kiểm tra

**BP/đối tác chung → vai trò liên quan → phạm vi tổ chức → trường dữ liệu → chứng từ sử dụng.**

Ví dụ:

- BP có tên và thông tin nhận diện.
- FLVN00 cung cấp ngữ cảnh kế toán nhà cung cấp.
- Company code C100 có tài khoản đối chiếu và payment terms.
- Hóa đơn ở C100 dùng dữ liệu và quy tắc liên quan.
- Open item và payment được đối chiếu theo công ty và chứng từ ấy.

Mỗi bước cần bằng chứng riêng. Có FLVN00 chưa đủ nếu company code cần dùng chưa được mở rộng.

## 2. Những khái niệm thường bị nhầm

| Khái niệm | Chức năng | Ví dụ |
|---|---|---|
| BP category | Phân loại đối tác như tổ chức, cá nhân hoặc nhóm theo khả năng ứng dụng | Organization cho một doanh nghiệp cung ứng |
| BP grouping | Quản lý nguyên tắc đánh số BP theo cấu hình | Cấp số nội bộ hoặc số ngoài |
| BP role | Ngữ cảnh nghiệp vụ của chính đối tác | FLVN00 – Supplier (Fin.Accounting) |
| Supplier account group | Tham số quản lý phần dữ liệu supplier theo cấu hình/edition | Ảnh hưởng kiểm soát và tạo dữ liệu supplier |
| Company code | Phạm vi kế toán độc lập cần mở dữ liệu nhà cung cấp | C100 |
| Purchasing organization | Phạm vi hoạt động mua hàng | P100 |
| Business role của user | Quyền của người đang đăng nhập | Vai trò duy trì dữ liệu chủ hoặc kế toán AP |

BP role là vai trò **của đối tác**. Business role là vai trò **cấp quyền cho người dùng**. Gán FLVN00 cho BP không cấp quyền cho user hạch toán hóa đơn; cấp role kế toán cho user cũng không tự mở rộng BP sang company code.

### 2.1. Category và grouping là quyết định đầu vào

Category quyết định bộ trường phù hợp, chẳng hạn dữ liệu của cá nhân khác dữ liệu tổ chức. Grouping quyết định cách cấp số BP theo thiết lập.

SAP hướng dẫn chọn category/grouping khi tạo và lưu ý chúng không phải những trường có thể tùy ý đổi sau khi BP đã được tạo. Vì vậy cần xác định đúng đối tượng trước khi tạo, không chọn loại dễ lưu rồi dự định sửa sau. [SAP Learning – Creating Supplier Master Data](https://learning.sap.com/courses/explaining-payables-management-master-data/creating-supplier-master-data_f224a457-9335-4783-abe8-884588022d56).

Không đoán grouping từ độ dài mã. Dùng grouping được dự án quy định và đọc cơ chế cấp số thực tế. Một dãy mã dành cho dữ liệu mẫu không tự phù hợp với nhà cung cấp triển khai.

### 2.2. Mã BP và mã supplier

Trong nhiều bộ nội dung chuẩn, hệ thống được cấu hình dùng cùng số cho BP và supplier. Nhưng khi làm việc với dữ liệu chuyển đổi hoặc thiết kế khác, cần xác minh định danh được ứng dụng/API yêu cầu.

Một số migration object có yêu cầu cụ thể về same ID. Không mở rộng yêu cầu ấy thành quy tắc rằng mọi hệ thống S/4HANA, mọi công cụ và mọi dữ liệu cũ đều có số giống nhau. [SAP Help – Supplier migration object](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/16b8c81e2269493a8b8b44b3407de195.html?locale=en-US&state=PRODUCTION&version=2602.00).

Khi bàn giao, nên ghi cả BP ID, supplier ID nếu khác và công ty đang sử dụng. Không tìm không thấy một ID trong một trường khác loại rồi tạo trùng đối tác.

## 3. Ba lớp dữ liệu của nhà cung cấp

### 3.1. Dữ liệu chung

Thường gồm các thông tin nhận diện và liên hệ dùng chung trong phạm vi client/hệ thống liên quan:

- Tên đối tác và dữ liệu nhận diện.
- Địa chỉ, ngôn ngữ liên hệ.
- Thông tin liên hệ.
- Dữ liệu ngân hàng của đối tác.
- Các số định danh hoặc số thuế theo trường và phạm vi được hỗ trợ.
- Một số trạng thái và kiểm soát chung.

“Dùng chung” không có nghĩa mọi người đều được sửa hoặc mọi địa chỉ đều dùng cho mọi chứng từ. Cần xem loại địa chỉ, hiệu lực và cách ứng dụng sử dụng.

Thay đổi địa chỉ hoặc ngân hàng chung có thể ảnh hưởng nhiều công ty và vai trò. Nếu mục tiêu chỉ đổi một điều khoản cho C100, không sửa dữ liệu chung để tác động riêng C100.

### 3.2. Dữ liệu kế toán theo company code

Các nhóm thường cần kiểm tra trong AP:

| Nhóm | Nội dung tiêu biểu |
|---|---|
| Liên kết sổ cái | Reconciliation account |
| Payment | Payment terms, phương thức, payment block, dữ liệu bổ sung phù hợp |
| Kế toán và thư từ | Accounting clerk, thông tin thư từ hoặc số tài khoản của công ty tại nhà cung cấp |
| Thuế | Withholding tax và dữ liệu liên quan nếu quy trình/địa phương áp dụng |
| Kiểm soát | Duplicate invoice check theo thiết kế, posting block, dấu xóa hoặc trạng thái liên quan |
| Nhận tiền thay | Alternative payee và các quy định được phép nếu có |

Không coi tất cả trường trong bảng đều bắt buộc với mọi supplier. Mức bắt buộc phụ thuộc cấu hình, account group, quốc gia và quy trình.

### 3.3. Dữ liệu mua hàng theo purchasing organization

Thường gồm:

- Order currency.
- Incoterms và các điều kiện giao hàng liên quan.
- Điều khoản hoặc kiểm soát mua hàng.
- Partner function như ordering address, goods supplier, invoicing party theo thiết kế.
- Trạng thái chặn mua và dữ liệu riêng của phạm vi mua hàng.

FLVN01 phục vụ ngữ cảnh mua hàng. Nó không thay FLVN00 và company code data cho AP.

Một nhà cung cấp chỉ dùng cho hóa đơn FI không qua PO có thể không cần cùng tập dữ liệu mua hàng như một nhà cung cấp vật tư dùng đầy đủ procure-to-pay. Phạm vi vai trò nên đi theo nhu cầu, không gán mọi vai trò chỉ để “cho chắc”.

### 3.4. Cùng mã tổ chức không có nghĩa cùng loại phạm vi

Company code C100 và purchasing organization P100 có thể có mã giống hoặc gần nhau trong một dự án nhưng vẫn là hai đối tượng khác nhau.

Tồn tại purchasing data ở P100 không tự chứng minh đã có accounting data tại C100. Quan hệ tổ chức của quy trình cần được xác minh riêng.

## 4. Vai trò supplier theo nhu cầu nghiệp vụ

| Nhu cầu | Dữ liệu cần kiểm tra |
|---|---|
| Chỉ nhận diện đối tác | General data phù hợp |
| Hạch toán AP tại C100 | Ngữ cảnh FLVN00 và company code C100, cùng điều kiện chứng từ |
| Đặt PO tại P100 | Ngữ cảnh FLVN01 và purchasing organization P100, cùng điều kiện mua hàng |
| Đặt PO rồi hạch toán invoice | Cả dữ liệu mua và kế toán của phạm vi liên quan |
| Dùng cùng đối tác tại C200 | Mở rộng đúng company code, không tự tạo một BP mới |
| Có đối tác nhận tiền hoặc invoicing party khác | Kiểm tra partner function, payee và định danh theo đúng nghiệp vụ |

SAP khuyến nghị sử dụng đối tác hiện có và bổ sung company code/role theo nhu cầu, giúp giữ general data chung và duy trì các thiết lập riêng của từng công ty. [SAP Learning – Discovering Supplier Master Data Creation and Maintenance Methods](https://learning.sap.com/courses/explaining-payables-management-master-data/discovering-supplier-master-data-creation-and-maintenance-methods_b8dc8ba9-8bcf-410a-9b0b-0ab4ac9613d4).

Không dùng nguyên tắc này để gộp các pháp nhân nhà cung cấp khác nhau chỉ vì tên gần giống. Trước khi tái sử dụng BP, xác minh đúng đối tác thực tế và thông tin nhận diện có căn cứ.

### 4.1. Invoicing party và supplier đặt hàng có thể khác

Trong mua hàng, bên nhận PO, bên giao hàng và bên xuất hóa đơn không luôn là cùng một đơn vị. Với AP, cần xác định supplier/invoicing party thực tế của hóa đơn và company code ghi nhận.

Không lấy dữ liệu kế toán của bên đặt PO để giải thích một invoice đang ghi cho một invoicing party khác mà chưa kiểm tra quan hệ đối tác.

## 5. Reconciliation account: cầu nối AP với G/L

### 5.1. Cách hoạt động cần hiểu

Nhà cung cấp có số dư chi tiết trong subledger AP. Khi hạch toán theo quy trình, hệ thống cập nhật G/L reconciliation account liên quan song song.

Account nằm trong dữ liệu kế toán của supplier theo company code. Cùng một supplier có thể có tài khoản đối chiếu khác nhau ở hai công ty theo thiết kế hợp lệ.

Ví dụ độc lập: supplier SUP-A tại C100 có reconciliation account AP-A. Một hóa đơn dịch vụ có giá trị thuần 5.000.000 VND và thuế được khấu trừ theo ca là T:

| Vai trò | Nợ | Có |
|---|---:|---:|
| Chi phí dịch vụ | 5.000.000 | 0 |
| Thuế đầu vào theo thiết kế ca | T | 0 |
| Supplier/AP, phản ánh qua reconciliation account | 0 | 5.000.000 + T |

Bảng là minh họa một hóa đơn FI đơn giản đã đủ điều kiện; không mô tả mọi trường hợp thuế, khấu trừ hoặc hàng tồn kho.

Cần kiểm tra đồng thời:

- Open item thuộc đúng supplier và company code.
- Journal entry có G/L đối chiếu đúng thiết kế.
- Tổng phải trả gồm những thành phần nào.
- Không ghi nhận công nợ dưới một supplier khác cùng tên.

Tài liệu SAP mô tả reconciliation account là G/L đại diện cho AP subledger, còn payment terms trong company code được dùng làm mặc định cho invoice FI tương ứng. [SAP Learning – Explaining Supplier Master Data Fields relevant for Payables Management](https://learning.sap.com/courses/explaining-payables-management-master-data/explaining-supplier-master-data-fields-relevant-for-payables-management_c9fa0ac7-354f-45f5-a3f1-3e2964393059).

### 5.2. Điều không nên làm

Không nhập trực tiếp một dòng GL vào tài khoản đối chiếu để tạo hoặc sửa công nợ nhà cung cấp. Cần dùng supplier subledger và quy trình chứng từ phù hợp. Một GL tổng đúng chưa chứng minh supplier open item đã đúng.

Không đổi reconciliation account chỉ vì một báo cáo đang phân loại không như mong muốn. Trước hết xác định loại supplier, căn cứ phân loại và số đã hạch toán.

Sửa giá trị trong master không tự viết lại các journal entry cũ sang tài khoản mới. Nếu đã có open item hoặc lịch sử, cần đánh giá cách xử lý hiện hữu và giao dịch tương lai riêng.

### 5.3. Trường hợp special G/L

Các giao dịch như down payment có thể sử dụng tài khoản khác theo special G/L indicator và cấu hình. Vì vậy, thấy một tài khoản khác reconciliation account thông thường chưa đủ kết luận sai.

SAP mô tả tài khoản đối chiếu được cập nhật cho normal postings, còn special postings có thể dùng tài khoản thay thế tương ứng. Cần đọc loại giao dịch trước khi so master với journal entry. [SAP Help – AccountInformation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3c916ef10fc240c9afc594b346ffaf77/cbf3a301ef27493c8c714bdf3541c8a6.html).

## 6. Payment terms, baseline date và phương thức thanh toán

### 6.1. Master là nguồn mặc định, chứng từ cần được kiểm tra riêng

Payment terms mô tả nguyên tắc thời hạn và chiết khấu theo cấu hình. Ngày đến hạn còn phụ thuộc baseline date và điều kiện thực tế trên chứng từ.

Ví dụ học tập:

- Payment term quy ước NET30: thanh toán đủ sau 30 ngày.
- Baseline date: 15/12/2026.
- Không có chiết khấu, ngày cố định hoặc quy tắc ngày bổ sung.

Ngày đến hạn kỳ vọng là **14/01/2027**.

Nếu baseline thực tế là 20/12/2026, cùng NET30 cho **19/01/2027**. Khác ngày đến hạn không nhất thiết do payment term master sai; có thể do baseline của chứng từ.

Không tự suy mọi term có chữ “30” đều mang đúng định nghĩa đơn giản trên. Phải đọc cấu hình term được dùng.

### 6.2. FI invoice và invoice tham chiếu PO có thể có nguồn khác

Với hóa đơn FI, company code data của supplier là một nguồn mặc định quan trọng. Với Logistics Invoice Verification, phải xem chứng từ mua tham chiếu, invoicing party và logic xác định của quy trình.

Khi payment terms trên PO, supplier và invoice khác nhau, không lập tức đồng bộ mọi nơi về một mã. Cần xác định đâu là thỏa thuận có hiệu lực và giá trị đã được dùng khi tạo chứng từ.

Một thay đổi master hôm nay không chứng minh invoice đã post hôm trước có term mới. Luôn đọc term, baseline và due date ngay trên invoice/open item.

### 6.3. Payment method không bảo đảm thanh toán được

Payment method trong master là một phần của dữ liệu payment. Chương trình thanh toán còn phụ thuộc:

- Phương thức được hỗ trợ ở phạm vi quốc gia/công ty.
- Dữ liệu ngân hàng/định danh nhận tiền cần thiết.
- Số tiền, tiền tệ và ngày của khoản phải trả.
- Block ở master hoặc item.
- Cấu hình ngân hàng trả và các điều kiện khác.

Không thấy payment method được chép vào ô invoice chưa đủ kết luận master không có tác dụng. SAP ghi nhận trường hợp payment method và payment block của BP không được sao chép vào tab payment của supplier invoice theo cách người dùng kỳ vọng; phải kiểm tra hành vi của ứng dụng. [SAP KBA 3207431 – Payment method and payment block fields are not copied from Business Partner](https://userapps.support.sap.com/sap/support/knowledge/en/3207431).

Không nhập một phương thức bất kỳ để làm hết lỗi nếu chưa xác nhận phù hợp với giao dịch.

## 7. Trạng thái chặn: xác định đúng mục đích và phạm vi

| Loại kiểm soát | Câu hỏi kiểm tra |
|---|---|
| Posting block | Chặn hạch toán ở đâu: chung hay company code cụ thể? |
| Payment block | Tác động quy trình thanh toán nào và theo khóa nào? |
| Purchasing block | Chặn hoạt động mua trong purchasing organization hay phạm vi khác? |
| Deletion flag | Dấu hiệu phục vụ quản lý/xử lý dữ liệu; có phải xóa vật lý ngay không? |
| Block theo lifecycle/ILM | Có hạn chế xử lý/xem dữ liệu theo cơ chế riêng không? |
| Unconfirmed sensitive change | Có phần thay đổi đang chờ xác nhận trước xử lý payment không? |

Không gọi chung mọi trạng thái là “BP bị khóa” rồi gỡ tất cả.

### 7.1. Payment block không phải posting block

Một supplier bị payment block có thể vẫn có invoice đã hạch toán và open item. Việc không được chọn vào thanh toán khác với việc không thể ghi nhận khoản nợ.

Tác động đến payment thủ công/tự động phụ thuộc khóa block và cách sử dụng. Không khẳng định một payment block trong master luôn chặn mọi phương thức thanh toán trong mọi ứng dụng.

Khi cần kiểm chứng, dùng quy trình payment phù hợp để xem selection/exception và đọc nguyên nhân. Không thực hiện payment thật chỉ để thử block.

### 7.2. Phạm vi một công ty khác phạm vi chung

Nếu mục tiêu chỉ dừng posting tại C200, phải kiểm tra trạng thái ở company code C200. Một block chung có thể ảnh hưởng cả C100.

Ngược lại, một block riêng C200 chưa chứng minh C100 cũng bị chặn. Bằng chứng cần ghi tên trường, phạm vi và giá trị, không chỉ ảnh một biểu tượng khóa.

### 7.3. Dấu xóa không phải xóa lịch sử

Đánh dấu xóa không tự xóa invoice, open item hay journal entry. Trạng thái dữ liệu và điều kiện lưu trữ phải theo quy trình riêng. Không xóa role hoặc tạo BP mới để né một số dư chưa được xử lý.

## 8. Ca minh họa: mở rộng cùng nhà cung cấp sang công ty thứ hai

### 8.1. Dữ kiện

Giả sử đã xác minh đây là cùng một pháp nhân nhà cung cấp:

| Nội dung | Giá trị quy ước |
|---|---|
| BP | BP-S071 |
| Supplier ID | SUP-S071, đã xác minh liên kết với BP |
| Category | Organization |
| General data | Tên, địa chỉ, thông tin nhận diện và ngân hàng chung đã được xác nhận |
| Role hiện có | FLVN00 và FLVN01 |
| Company code hiện có | C100 |
| Purchasing organization hiện có | P100 |
| Company code cần bổ sung | C200 |
| Nhu cầu của C200 | Hạch toán hóa đơn FI không qua PO trong ca |
| Purchasing organization mới | Không yêu cầu trong nhánh C200 này |

Mã BP và supplier khác nhau ở bảng chỉ nhằm buộc người học ghi rõ loại định danh. Nếu môi trường dùng same number, ghi đúng số thực tế thay cho quy ước.

Dữ liệu kế toán mong đợi:

| Trường | C100 hiện có | C200 cần bổ sung |
|---|---|---|
| Reconciliation account | AP-A, hợp lệ tại C100 | AP-B, hợp lệ tại C200 |
| Payment terms | NET30 theo định nghĩa đơn giản của ca | NET45 theo định nghĩa đơn giản của ca |
| Payment method | Phương thức đã được cấp cho C100 | Phương thức được cấp cho C200 |
| Posting/payment block | Theo trạng thái đang được duyệt | Không chặn ngoài yêu cầu của ca |
| Dữ liệu WHT | Theo phạm vi áp dụng đã xác minh | Được đánh giá riêng, không sao chép máy móc |

AP-A và AP-B là vai trò tài khoản, không phải mã G/L chuẩn. Các tài khoản phải tồn tại đúng company code và đáp ứng kiểu tài khoản liên quan.

### 8.2. Trình tự mở rộng

1. Tìm đúng BP/supplier và xác minh nhận diện, tránh tạo bản ghi trùng.
2. Chọn ngữ cảnh Supplier (Fin.Accounting) phù hợp.
3. Kiểm tra C200 chưa được mở rộng hoặc đã có dữ liệu một phần.
4. Thêm company code C200 qua ứng dụng được hỗ trợ.
5. Nhập reconciliation account, payment terms và dữ liệu cần thiết của C200.
6. Đánh giá các trường thuế, phương thức và trạng thái theo C200.
7. Lưu/hoàn tất đúng trạng thái ứng dụng và đọc lại dữ liệu active.
8. Mở lại C100 để xác nhận các giá trị riêng của C100 không bị đổi.
9. Kiểm tra general data vẫn đúng và không có bản sao BP phát sinh.

Không thêm FLVN00 lần nữa chỉ để tạo company code nếu role đã có. Vai trò và các company code bên dưới là hai tầng khác nhau.

Nếu ứng dụng có Create with Reference, đọc toàn bộ trường được sao chép trước khi lưu. Dữ liệu hợp lệ ở C100 chưa mặc nhiên hợp lệ ở C200.

### 8.3. Điều không cần làm trong ca này

Vì nhánh C200 chỉ hạch toán FI không qua PO, việc tạo thêm purchasing organization mới không phải điều kiện mặc định của bài. Nếu nhiệm vụ sau mở rộng sang mua hàng, bổ sung đúng FLVN01/purchasing data và thiết kế tổ chức liên quan khi cần.

Không thay dữ liệu ngân hàng chung để biểu diễn một payment term riêng của C200. Đây là hai lớp dữ liệu khác nhau.

### 8.4. Kiểm chứng bằng hóa đơn thử phù hợp

Giả sử hai hóa đơn FI thử nghiệm độc lập, đều có baseline 15/12/2026, không chiết khấu hay quy tắc ngày khác:

| Nhánh | Giá trị thuần | Payment terms kỳ vọng | Due date kỳ vọng |
|---|---:|---|---|
| C100 | 5.000.000 VND | NET30 | 14/01/2027 |
| C200 | 7.000.000 VND | NET45 | 29/01/2027 |

Thuế của từng hóa đơn được xác định theo dữ liệu thực hành phù hợp, ký hiệu T100 và T200. Tổng phải trả lần lượt là **5.000.000 + T100** và **7.000.000 + T200**.

Đây là kỳ vọng của ca. Nếu chứng từ được nhập bằng ngoại tệ hoặc có thuế khấu trừ, cần xây dựng phép đối chiếu bổ sung; không áp số thuần trên vào mọi trường.

Kiểm tra từng nhánh:

- Supplier/invoicing party đúng.
- Company code đúng.
- Reconciliation account đúng cho nhánh.
- Term, baseline và due date thực tế đúng.
- Journal entry và open item liên kết được.
- Không có dữ liệu AP bị ghi sang công ty còn lại.

Không cộng hai open item thành một số dư “toàn supplier” mà bỏ mất company code và loại tiền. Việc phân tích tổng hợp cần dùng đồng tiền và phạm vi có ý nghĩa.

## 9. Duy trì dữ liệu có kiểm soát và đọc lại đúng trạng thái

### 9.1. Chọn ứng dụng đúng phạm vi

Các môi trường có thể cung cấp Manage Business Partner Master Data, Manage Supplier Master Data, Maintain Business Partner hoặc ứng dụng phù hợp khác. Không mặc định mọi ứng dụng đều có cùng trường hoặc cùng cách lưu.

SAP Help mô tả role-based navigation để duy trì dữ liệu chuyên biệt và draft persistence trong Manage Business Partner Master Data. Dữ liệu được tự lưu nháp không có nghĩa bản active đã hoàn tất và dùng được cho nghiệp vụ. [SAP Help – Manage Business Partner Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/e28f3bd8baff43b7a63287cf47ea5f60.html?locale=zh-CN&state=PRODUCTION&version=2608.500).

Sau thao tác, đọc lại bằng BP/supplier và đúng company code. Không chụp ảnh màn hình đang edit rồi coi đó là dữ liệu đã có hiệu lực.

### 9.2. Phân quyền theo dữ liệu cần làm

Cần tách:

- Quyền xem general data.
- Quyền sửa role hoặc dữ liệu supplier.
- Quyền xem/sửa company code C100 và C200.
- Quyền sửa ngân hàng hoặc dữ liệu nhạy cảm.
- Quyền tạo invoice và xử lý payment.

Một kế toán AP có thể được hạch toán nhưng không được thay ngân hàng nhà cung cấp. Đây là cách phân công hợp lệ, không phải lỗi cần mở mọi quyền.

Kiểm tra tổng quyền hiệu lực của user. Một role hạn chế C100 không đủ kiểm soát nếu role khác đang cấp phạm vi rộng hơn.

### 9.3. Trường nhạy cảm và thay đổi ngân hàng

Thông tin ngân hàng chung cần được xác minh theo quy trình của doanh nghiệp. Đọc nguồn yêu cầu, phạm vi và người thực hiện/xác nhận trước khi thay.

SAP có cơ chế sensitive fields/dual control khi được cấu hình, có thể tạo yêu cầu xác nhận liên quan payment. Không giả định cơ chế này tự bật cho mọi trường ngân hàng hoặc mọi ứng dụng. [SAP Learning – Managing Business Partners](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-business-partners).

Bằng chứng nên dùng dữ liệu thử hoặc thông tin đã che phần không cần thiết. Không đưa toàn bộ số tài khoản thật vào ảnh bàn giao nếu chỉ cần chứng minh một trường đã được kiểm tra.

### 9.4. Không coi sao chép là xác nhận

Một chức năng copy/reference giảm nhập lại nhưng không bảo đảm:

- Reconciliation account tồn tại ở company code mới.
- Payment term đúng thỏa thuận mới.
- Phương thức phù hợp quốc gia/công ty.
- WHT áp dụng cùng cách.
- Trạng thái block/xóa được chọn có chủ đích.

Từng trường có ý nghĩa nghiệp vụ phải được đọc lại và đối chiếu. Các lỗi sao chép thường hợp lệ về kỹ thuật nên chỉ dựa vào việc Save thành công là thiếu.

## 10. Dữ liệu chủ hiện tại và chứng từ đã tồn tại

Cần tách hai nhóm:

| Nhóm | Cách kiểm tra |
|---|---|
| Giao dịch tương lai | Master đã active và ứng dụng xác định giá trị đúng chưa? |
| Chứng từ đã tạo | Giá trị đang lưu trên chứng từ/open item, trạng thái và khả năng điều chỉnh là gì? |

Một số giá trị được sao chép khi tạo chứng từ; một số được đọc ở giai đoạn xử lý sau; một số do người dùng hoặc giao diện cấp. Không đưa ra quy tắc “mọi thay đổi master đều cập nhật invoice cũ” hoặc “master không bao giờ tác động item cũ”.

Ví dụ:

- Đổi payment terms trong master không tự chứng minh due date invoice đã post thay đổi.
- Đổi reconciliation account không tự viết lại các dòng GL lịch sử.
- Payment block trong master có thể ảnh hưởng lựa chọn payment của các open item theo cơ chế áp dụng.
- Sửa địa chỉ chung có thể ảnh hưởng cách dùng dữ liệu ở bước sau theo ứng dụng, nhưng không được giả định mọi output cũ đã được tái tạo.

Khi có yêu cầu sửa, lập danh sách chứng từ đang mở hoặc đang xử lý cần đánh giá. Nếu chỉ sửa master rồi đóng sự cố, có thể bỏ lại các khoản phải trả sai.

## 11. Chẩn đoán theo đúng lớp dữ liệu

| Hiện tượng | Kiểm tra đầu tiên | Tránh làm |
|---|---|---|
| Tìm thấy BP nhưng không hạch toán ở C200 | FLVN00 và company code C200, dữ liệu active, quyền/trạng thái | Tạo BP mới cùng tên |
| Đặt PO được nhưng FI invoice lỗi | Dữ liệu kế toán của supplier tại công ty ghi nhận | Đổi cấu hình PO để che thiếu company code |
| FI invoice được nhưng PO không dùng được | FLVN01 và purchasing organization cần dùng | Gán mọi role mà không biết nhu cầu |
| AP dùng tài khoản khác kỳ vọng | Company code, recon account, special G/L và dữ liệu chứng từ | Ghi GL trực tiếp vào tài khoản đối chiếu |
| Due date khác | Term và baseline trên invoice, nguồn từ quy trình | Sửa hàng loạt term master |
| Payment không chọn item | Block, due date, phương thức, ngân hàng và log proposal | Gỡ mọi block |
| User không thấy C200 | Quyền, ứng dụng, bộ lọc và trạng thái BP | Kết luận dữ liệu chưa được tạo |
| Lưu được nhưng quy trình chưa dùng được | Draft/active, role, phạm vi và thông báo | Coi autosave là hoàn tất |
| Đổi ngân hàng ảnh hưởng nhiều công ty | General data dùng chung, lựa chọn payee/bank và trạng thái xác nhận | Tạo bản sao supplier cho từng công ty |
| Hai mã giống tên | Nhận diện pháp nhân và liên kết ID | Gộp hoặc xóa chỉ vì tên giống |

Thông báo lỗi là điểm bắt đầu. Cần ghi mã BP/supplier, company code, role đang chọn, ứng dụng, trạng thái và thao tác gây lỗi. “Nhà cung cấp bị sai” quá chung để xác định đúng nơi sửa.

## 12. Bộ kiểm thử trước bàn giao

### 12.1. Kiểm tra cấu trúc

- Đối tác đúng category và nhận diện.
- Không có bản ghi trùng ngoài kế hoạch.
- Role phù hợp với nhu cầu.
- Company code và purchasing organization được mở đúng.
- Các giá trị riêng theo công ty đúng thiết kế.
- General data được dùng chung đúng mục đích.

### 12.2. Kiểm tra nghiệp vụ đại diện

| Ca | Kỳ vọng |
|---|---|
| Invoice FI tại công ty đã mở rộng | Dùng được supplier và có dữ liệu kế toán đúng |
| Invoice tại công ty chưa mở rộng | Được nhận diện là thiếu phạm vi hoặc bị chặn đúng nguyên nhân |
| Invoice ở hai công ty có term khác | Term/baseline/due date được kiểm tra riêng |
| Mua hàng ở purchasing organization được chuẩn bị | Supplier có dữ liệu mua phù hợp |
| User chỉ được C100 | Không có hành động C200 ngoài quyền mong đợi |
| Sau thay đổi riêng C200 | Dữ liệu company code C100 không đổi ngoài yêu cầu |
| Sau thay đổi dữ liệu chung | Các phạm vi liên quan đã được đánh giá tác động |

Ca bị chặn cần dùng đầu vào khác hợp lệ để tách đúng nguyên nhân. Nếu lỗi xảy ra vì tài khoản G/L chi phí không tồn tại, chưa chứng minh việc thiếu company code supplier đã được kiểm tra.

Khi kiểm tra payment, ưu tiên proposal/log hoặc chức năng mô phỏng được cấp nếu mục tiêu chỉ xác minh lựa chọn. Không tạo một khoản thanh toán thật ngoài bài.

### 12.3. Bằng chứng

Ghi cho mỗi ca:

> Đối tác và supplier ID: …  
> Role và phạm vi tổ chức: …  
> Giá trị master kỳ vọng: …  
> Giá trị active đọc lại: …  
> Chứng từ thử hoặc bước kiểm tra: …  
> Giá trị thực tế trên invoice/open item/journal: …  
> Kết luận và việc còn lại: …

Bản ghi hoàn tất cần chỉ rõ đã kiểm tra master, chứng từ hay cả hai. Một ảnh BP không thay bằng chứng invoice; một invoice chạy được không chứng minh mọi company code của BP đều đúng.

## 13. Bài tập tự thực hành

### Bài 1 — Tìm thấy BP

BP SUP-LAB có general data và FLVN01 ở purchasing organization P100. Người dùng muốn ghi hóa đơn FI tại C200 nhưng chưa có company code data.

1. Những dữ liệu nào đã có?
2. Cần bổ sung lớp nào?
3. Vì sao không tạo BP mới chỉ cho C200?

### Bài 2 — Vai trò của người và đối tác

Một user có business role kế toán AP. BP đang dùng chưa có FLVN00 ở company code cần hạch toán.

1. Business role của user có tự tạo dữ liệu BP còn thiếu không?
2. Gán FLVN00 cho BP có tự cấp quyền hạch toán cho mọi user không?
3. Hai lớp cần được kiểm tra thế nào?

### Bài 3 — Dữ liệu dùng chung và riêng

Một supplier dùng ở C100 và C200. C200 cần NET45 thay vì NET30; thông tin địa chỉ và ngân hàng chung vẫn đúng.

1. Nên sửa ở đâu?
2. Có cần sửa general data không?
3. Cần kiểm tra hồi quy gì tại C100?

### Bài 4 — Ngày đến hạn

Term của ca là net 30 ngày, không chiết khấu hoặc quy tắc bổ sung:

- Invoice A có baseline 15/12/2026.
- Invoice B có baseline 20/12/2026.

1. Due date từng invoice?
2. Nếu cùng supplier mà due date khác, có đủ kết luận master sai không?
3. Cần đọc những trường nào trên chứng từ?

### Bài 5 — Tài khoản đối chiếu

Supplier SUP-R tại C100 được thiết kế dùng AP-A. Invoice normal posting lại vào AP-B. Chưa xác định thời điểm master được sửa.

1. Cần thu thập những dữ kiện nào?
2. Có thể chỉ đổi master về AP-A rồi kết luận invoice cũ đã đúng không?
3. Có nên nhập GL bù trực tiếp vào AP-A để sửa công nợ supplier không?

### Bài 6 — Payment block

Supplier có payment block trong master. Invoice vẫn post được và ô payment block trên invoice trống.

1. Hai quan sát này có đủ chứng minh block không hoạt động không?
2. Cần kiểm tra phạm vi và quy trình nào?
3. Vì sao không gỡ block chỉ để invoice “trông giống kỳ vọng”?

### Bài 7 — Company code mới và dữ liệu mua hàng

C200 chỉ cần ghi nhận một hóa đơn FI không qua PO cho supplier hiện có. Một người đề nghị phải tạo purchasing organization mới và toàn bộ dữ liệu mua.

1. Đề nghị có phải điều kiện mặc định của nhu cầu này không?
2. Những phần nào cần được xác minh trước tiên?
3. Nếu sau đó C200 triển khai procure-to-pay, phạm vi kiểm tra cần mở rộng thế nào?

### Bài 8 — Chứng từ cũ

Payment terms trong supplier master được đổi từ NET30 sang NET45. Một hóa đơn posted trước đó vẫn có due date cũ.

1. Có thể kết luận lưu master thất bại không?
2. Cần phân biệt dữ liệu nào?
3. Cần làm gì nếu hóa đơn cũ cũng phải đổi theo quyết định nghiệp vụ?

## 14. Gợi ý tự đối chiếu

### Bài 1

Có dữ liệu chung và ngữ cảnh mua tại P100. Cần kiểm tra/bổ sung ngữ cảnh FI supplier và company code C200 cùng các trường kế toán bắt buộc.

Dùng lại đúng đối tác để mở rộng, tránh nhân bản general data và công nợ. Trước khi mở rộng vẫn phải xác minh đây là cùng pháp nhân, không chỉ trùng tên.

### Bài 2

Không. Business role kiểm soát user làm được gì; BP role xác định ngữ cảnh nghiệp vụ của đối tác.

Cần kiểm tra quyền của user và dữ liệu active của BP tại đúng company code. Một lớp đúng không tự hoàn thành lớp còn lại.

### Bài 3

Sửa payment terms trong dữ liệu company code C200 theo quy trình. Không cần sửa địa chỉ/ngân hàng chung vì chúng không thuộc yêu cầu.

Đọc lại C100 vẫn có term riêng đúng, các trường kế toán không bị sao chép ngược và không phát sinh BP trùng. Sau đó kiểm tra chứng từ mới của C200 theo đúng baseline.

### Bài 4

Invoice A đến hạn **14/01/2027**; invoice B **19/01/2027**.

Hai due date khác là phù hợp với baseline khác theo giả định. Đọc term, baseline, số ngày và các điều kiện hiệu lực trên invoice; không chỉ nhìn giá trị hiện tại trong BP.

### Bài 5

Thu thập company code, supplier ID, loại posting, reconciliation account đã lưu trong journal, master hiện tại, lịch sử thay đổi và thời điểm invoice được tạo.

Sửa master không tự chuyển journal cũ. Không ghi GL trực tiếp để thay cho sửa supplier subledger. Cần chọn cách điều chỉnh được hỗ trợ theo trạng thái chứng từ và quyết định kế toán.

### Bài 6

Chưa đủ. Payment block và posting block khác mục đích; một trường trống trên invoice không tự chứng minh kiểm soát trong master bị bỏ qua.

Kiểm tra khóa block, phạm vi company code/chung, loại payment, proposal/log và các thiết lập liên quan. Giữ lý do nghiệp vụ của block và sửa đúng lớp nếu thật sự sai.

### Bài 7

Không phải điều kiện mặc định. Trước tiên cần đúng supplier, FLVN00/company code C200, reconciliation account, term và dữ liệu hóa đơn FI cần dùng.

Khi triển khai procure-to-pay, bổ sung đánh giá FLVN01, purchasing organization, partner function, điều kiện mua, tổ chức và luồng chứng từ liên quan. Không cần tạo mới mọi đối tượng nếu đã có cấu trúc dùng được.

### Bài 8

Chưa thể kết luận lưu thất bại. Master hiện tại và dữ liệu đã lưu trên invoice là hai đối tượng cần đọc riêng.

Nếu quyết định nghiệp vụ yêu cầu sửa invoice cũ, xác định phạm vi item, trạng thái, quyền và cách điều chỉnh được phép. Không đổi lại master nhiều lần để thử làm due date cũ tự cập nhật.

## 15. Những điểm cần giữ khi làm việc thực tế

- Tìm thấy BP chưa đủ; phải kiểm tra role và phạm vi company code/purchasing organization.
- FLVN00 phục vụ dữ liệu kế toán supplier; FLVN01 phục vụ dữ liệu mua hàng.
- BP role không phải business role cấp quyền cho người dùng.
- Dữ liệu chung có tác động rộng; các trường theo công ty cần duy trì đúng nơi.
- Reconciliation account nối AP với G/L, không thay cho supplier open item.
- Payment terms phải được kiểm tra cùng baseline và nguồn trên chứng từ.
- Phân biệt posting block, payment block và purchasing block.
- Đọc dữ liệu active và kiểm chứng bằng chứng từ, không chỉ màn hình đang sửa.
- Sửa master cho tương lai và xử lý chứng từ đã tồn tại là hai phần việc cần theo dõi.

Dữ liệu nhà cung cấp được quản lý đúng khi mỗi giá trị có chủ sở hữu và phạm vi rõ ràng. Nhờ đó, nhóm AP có thể đối chiếu dữ liệu chủ, hóa đơn, open item và bút toán giữa các công ty mà không nhầm một đối tác chung với một bộ thiết lập kế toán chung cho mọi nơi.
