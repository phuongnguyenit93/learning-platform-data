# Ánh xạ account, contact và sản phẩm giữa SAP Sales Cloud, SAP Commerce Cloud với Business Partner và dữ liệu bán hàng S/4HANA

## 1. Mục tiêu và phạm vi

Một khách hàng hiện đúng tên trên cả ba hệ thống vẫn có thể được ánh xạ sai. Account trong Sales Cloud có thể trỏ nhầm customer, contact có thể thuộc sai tổ chức, còn sản phẩm trên Commerce có thể chỉ tồn tại trong catalog Staged hoặc thiếu đơn vị bán để tạo đơn S/4HANA.

Bài học thuộc SAP_FUNCTIONAL: cấu hình và kiểm chứng nghiệp vụ bằng cách nối dữ liệu chủ, quan hệ và chứng từ giữa các hệ thống. Trọng tâm là ánh xạ đúng đối tượng, khóa, phạm vi tổ chức và kết quả bán hàng; không phải cài đặt đầy đủ một gói tích hợp.

Sau bài, người học có thể:

- Phân biệt account, contact, B2B unit, người dùng đăng nhập, Business Partner và customer role.
- Tách BP number, customer number, contact identifier, technical UUID và external ID.
- Ánh xạ dữ liệu bán theo sales area, partner function và company code.
- Ánh xạ product/material cùng đơn vị, distribution chain và catalog version.
- Xác định nguồn quản lý từng field, chiều đồng bộ và cách xử lý xung đột.
- Kiểm tra initial load, delta, replay và quan hệ phụ thuộc.
- Chứng minh mapping qua một giao dịch thử có đúng customer, partner, material, quantity và đơn vị tại S/4HANA.

**Các mã, tên tổ chức, địa chỉ email, số lượng và giá trong bài đều là giả định. Chưa có thay đổi dữ liệu, tạo tài khoản người dùng, gửi thông điệp hoặc tạo sales order nào trên hệ thống thật.** Các địa chỉ dùng miền .example chỉ để minh họa.

### 1.1. Phạm vi sản phẩm được chọn

Bài dùng tình huống **B2B** với:

- SAP Sales Cloud **Version 2** cho account, contact và product phục vụ bán hàng.
- SAP Commerce Cloud **2211** và nội dung tích hợp phù hợp cho B2B unit/customer, product và giao dịch.
- SAP S/4HANA làm nguồn customer/BP và material được duyệt trong mô hình giả định.
- SAP Cloud Integration làm lớp chuyển đổi/định tuyến trong luồng minh họa.

Đây là lựa chọn để làm bài tự chứa, không khẳng định mọi doanh nghiệp phải chọn cùng hệ thống chủ hoặc middleware. SAP Cloud for Customer/Sales Cloud đời trước, SAP Sales Cloud Version 2, S/4HANA Public Edition và on-premise/private edition có package, API, màn hình và phạm vi hỗ trợ khác nhau.

Tài liệu Integration Extension Pack 2211 nêu phạm vi tương thích với Commerce Cloud 2211. Khi thực hành, phải chọn đúng release, extension, package và iFlow đang được triển khai. [SAP Help – SAP Commerce Cloud, Integration Extension Pack](https://help.sap.com/docs/r/product/SAP_COMMERCE_INTEGRATIONS/latest/en-US)

Bài không giả định có sẵn một luồng chuẩn đồng bộ trực tiếp mọi field giữa Sales Cloud Version 2 và Commerce. Hai nhánh có thể cùng nhận dữ liệu chuẩn từ S/4HANA hoặc dùng một thiết kế khác được hỗ trợ. Phải ghi topology thực tế trước khi bảo trì mapping.

### 1.2. B2C và identity cần nhánh thiết kế riêng

Trong B2C, một người tiêu dùng có thể được biểu diễn bằng individual customer và quy trình đăng ký khác. Không biến mọi B2C customer thành B2B unit hoặc contact của tổ chức chỉ vì cùng có email.

Đối tượng nghiệp vụ người liên hệ và đối tượng đăng nhập cũng khác nhau. Đồng bộ contact không tự cấp quyền mua hàng, mật khẩu, MFA hoặc quan hệ identity provider. Nếu mục tiêu bao gồm đăng nhập, phải kiểm tra quy trình provisioning và authorization riêng.

## 2. Bản đồ khái niệm giữa ba hệ thống

### 2.1. Các đối tượng tương ứng về ý nghĩa

| Ý nghĩa nghiệp vụ | Sales Cloud Version 2 | Commerce B2B | S/4HANA | Điều cần chú ý |
|---|---|---|---|---|
| Tổ chức mua hàng | Account | B2BUnit theo mô hình tổ chức đã chọn | BP tổ chức và dữ liệu customer | Không phải luôn một bản ghi một-một ở mọi hệ thống |
| Người liên hệ của tổ chức | Contact và account relationship | B2BCustomer/người dùng nếu được phép mua | BP person và contact relationship theo luồng | Contact không tự là payer hoặc login |
| Khách hàng cá nhân | Individual customer trong phạm vi phù hợp | B2C customer | BP person/customer theo thiết kế | Không dùng nguyên mapping B2B |
| Sản phẩm bán | Product | Product/variant trong catalog version | Material/product và dữ liệu bán liên quan | Product tồn tại chưa đủ để order được |
| Đối tác nhận hàng/thanh toán | Party role/quan hệ theo cấu hình | Unit/address/context giao dịch theo integration | Partner functions trong dữ liệu bán/chứng từ | Không gán tất cả bằng account hiện tại |
| Tổ chức bán | Sales organization/sales area theo tích hợp | Base store/site/SAP configuration đã chọn | Sales organization/channel/division | Base store không tự bằng sales organization |
| Dữ liệu kế toán khách | Chỉ phần được hỗ trợ/thiết kế | Không phải sổ phụ FI | Customer company code data | Không copy mọi dữ liệu FI lên storefront |

Bảng mô tả ý nghĩa; tên type/field cụ thể phải theo data model và integration object thực tế. Một cột không có đối tượng tương đương trực tiếp không phải lỗi; có thể cần quan hệ hoặc bảng mapping.

Sales Cloud Version 2 phân biệt account để quản lý thông tin khách/prospect/partner và contact để quản lý người liên hệ/quan hệ với account. Không nên đọc từ “account” ở đây là G/L account kế toán. [SAP Help – SAP Sales Cloud Version 2 Feature Scope Description](https://help.sap.com/docs/PRODUCT_ID/d6b1239c62d34c118fd2a59073358496/29cf7874113d4ea2ab0d8dfe599ca281.html)

### 2.2. Bốn lớp không được trộn

~~~text
Danh tính nghiệp vụ:
  Công ty / người / sản phẩm là ai hoặc là gì?
        ↓
Vai trò và quan hệ:
  Customer, contact của ai, sold-to, ship-to, payer?
        ↓
Phạm vi sử dụng:
  Sales area, company code, store, catalog version, thời hạn?
        ↓
Quyền và giao dịch:
  Ai đăng nhập, được mua cho đơn vị nào, order gửi gì sang S/4?
~~~

Mapping đúng tên và mã chỉ giải quyết một phần lớp danh tính. Tạo sales order thành công còn cần role, dữ liệu bán, product, partner và điều kiện hợp lệ. Đăng nhập thành công chỉ giải quyết một phần lớp identity; chưa chứng minh người dùng được mua cho đúng công ty.

### 2.3. Account không đồng nhất với B2BUnit mọi trường hợp

Account Sales Cloud thường đại diện một đối tác tổ chức ở góc nhìn bán hàng. B2BUnit Commerce có thể tổ chức công ty, chi nhánh hoặc cấu trúc mua hàng theo thiết kế. Một customer S/4 có thể được dùng trong nhiều sales area, trong khi thiết kế Commerce có thể tách nhiều unit theo phạm vi.

Vì vậy, cần công bố cardinality:

- Một BP/customer → một account hay nhiều account theo system/scope?
- Một BP/customer → một B2BUnit hay nhiều unit theo sales area/branch?
- Một person → một contact hay các contact theo tenant/source?
- Một contact relationship → một quyền truy cập Commerce hay chỉ dữ liệu liên hệ?

Không dùng “mỗi customer một unit” hoặc “mỗi email một person” như quy tắc toàn cục khi chưa xác nhận.

### 2.4. B2BCustomer là người dùng trong mô hình B2B

SAP mô tả B2B customers được gán cho B2B unit và nhóm, với phạm vi hiển thị/hành động theo tổ chức/nhánh. Tình trạng active/inactive ảnh hưởng khả năng đăng nhập. Vì vậy, mapping contact cần được đối chiếu thêm unit, group và trạng thái user nếu được dùng làm buyer. [SAP Help – Managing Customers, Commerce Cloud 2211](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/7e47d40a176d48ba914b50957d003804/8c0b8e288669101498e4842bd8b36d26.html)

Một contact phục vụ trao đổi thương mại có thể không được cấp user. Ngược lại, một tài khoản tích hợp kỹ thuật không nên trở thành contact của khách vì cùng có email. Ghi rõ đối tượng được tạo và mục đích sử dụng.

## 3. S/4HANA: category, role, relationship và dữ liệu tổ chức

### 3.1. BP category khác BP role

BP category trả lời đối tượng là tổ chức, người hoặc nhóm. BP role trả lời đối tượng tham gia nghiệp vụ nào. Không thay category bằng role trong mapping.

Ví dụ giả định:

- Công ty mua hàng: BP category Organization, có customer role cần thiết.
- Người mua: BP category Person, có contact role/relationship theo luồng.
- Cùng BP tổ chức có thể có nhiều role; không tạo một BP mới cho từng role chỉ để đủ chức năng.

Trong dữ liệu khách, FLCU00 thường phục vụ Financial Accounting, còn FLCU01 phục vụ Sales với sales area. Tồn tại BP general không tự có nghĩa đã đủ dữ liệu bán hoặc dữ liệu FI. [SAP Help – Creating Customer Master Data – General Data](https://help.sap.com/docs/s4hana-best-practices/create-customer-master-bnd/creating-customer-master-data-general-data)

### 3.2. BP number và customer number có thể khác

Customer/Vendor Integration liên kết BP với customer/supplier. Cấu hình grouping, account group và number assignment ảnh hưởng việc dùng cùng số hay số khác. Không giả định BP number luôn bằng customer number.

SAP đưa các lựa chọn number assignment và ví dụ Same No. trong cấu hình CVI. Vì vậy, phải đọc quan hệ thực tế thay vì tạo customer number bằng cách cắt/thêm số 0 của BP number. [SAP Help – Making Settings for Customer/Vendor Integration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/79781e03a08248de96ff4d84863488ef/5c8189abfed6435b854f6e73cd53f2f4.html)

Trong integration có thể còn legacy contact number hoặc các external IDs khác. Giữ namespace và ID type để biết mã nào đại diện BP, customer, person hay contact trong mô hình cũ.

### 3.3. Ba lớp dữ liệu khách

| Lớp | Ví dụ nội dung | Khóa phạm vi |
|---|---|---|
| General/central | Tên, địa chỉ, thông tin liên hệ/định danh phù hợp | BP/customer theo system |
| Company code | Reconciliation account, payment/accounting data theo thiết kế | Customer + company code |
| Sales area | Currency bán, shipping, payment terms, tax/pricing/partner data theo thiết kế | Customer + sales org + distribution channel + division |

SAP phân biệt các data segment theo phạm vi tổ chức; sales area là tổ hợp ba thành phần. Central data không nên bị nhân bản chỉ vì khách có nhiều sales area. [SAP Help – Required Organizational Units for Customer Master](https://help.sap.com/docs/s4hana-best-practices/create-customer-master-bnd-982e94d5f072f9a0ade948ef90c00af1/required-organizational-units?locale=en-US&state=PRODUCTION&version=2508)

Một account đã đồng bộ đúng central data nhưng thiếu sales area cần dùng vẫn có thể chưa tạo được order. Đó không phải lý do tạo thêm account trùng tên.

### 3.4. Contact person và contact relationship

Người và quan hệ với tổ chức cần được kiểm chứng riêng:

~~~text
BP Organization A ── contact relationship ── BP Person P
BP Organization B ── contact relationship ── BP Person P
~~~

Một person có thể có nhiều quan hệ trong phạm vi data model được hỗ trợ. Không tự clone person vì họ liên hệ với hai công ty; đồng thời không tự cấp quyền Commerce cho cả hai công ty chỉ vì có quan hệ contact.

SAP liệt kê BUR001 là Contact Person Relationship, có hướng và các ràng buộc cardinality/time theo phạm vi. Mapping cần giữ hai đầu, category, hướng và validity; chỉ có contact record chưa đủ. [SAP Help – Business Partner Relationship Categories](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/daaf594a02d54b6dad5a7c26a542f61c.html)

Nếu hệ thống dùng customer contact identifier ngoài BP person, ghi thêm mapping tương ứng. Không dùng person BP number thay cho contact identifier của một API khi schema đang yêu cầu loại mã khác.

### 3.5. Partner function khác contact relationship

Sold-to, ship-to, bill-to và payer là các vai trò đối tác trong nghiệp vụ bán hàng. Người contact thường không phải pháp nhân chịu nợ.

Một công ty có thể đặt hàng cho chi nhánh nhận hàng và dùng trung tâm thanh toán khác. Mapping “account = sold-to = ship-to = bill-to = payer” chỉ hợp lệ nếu đúng thiết kế của giao dịch đó.

Các mã hiển thị có thể phụ thuộc ngôn ngữ, ví dụ SP/SH/PY/BP so với database values trong migration. Không viết mapping bằng nhãn UI mà chưa kiểm tra code/schema. [SAP Help – Customer, Mapping Instructions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/b251af240d9c41e9b9baf94603b9491a.html?locale=en-US&state=PRODUCTION&version=2608.500)

Bài dùng tên vai trò đầy đủ trong bảng thiết kế. Khi thực hành, ghi code kỹ thuật đúng interface và value mapping; không đưa ví dụ code vào production một cách mặc định.

## 4. Khóa định danh và bảng mapping

### 4.1. Giữ ba loại ID

| Loại ID | Ví dụ hình thức | Dùng để làm gì? |
|---|---|---|
| Technical ID | UUID/PK nội bộ | Xác định record trong hệ thống cụ thể |
| Business/display ID | Account display ID, product code, BP number | Tra cứu/hiển thị và một số API theo hợp đồng |
| External ID/key mapping | Mã nguồn + system + ID type | Nối cùng đối tượng giữa hệ thống |

Không dùng Commerce PK nội bộ như mã vật tư S/4. Không dùng Sales Cloud display ID ở API yêu cầu technical UUID. Không xem external ID là duy nhất toàn landscape nếu thiếu source system và object type.

Sales Cloud Version 2 có cơ chế ID Mapping cho các entity như Accounts, Contacts, Products và Product Groups, cho phép liên kết external key với technical ID/UUID theo phạm vi. Cần dùng đúng loại mapping và quyền của tính năng thực tế. [SAP Help – ID Mapping](https://help.sap.com/docs/CX_NG_SALES/348d3cace0eb4146a4af6e018cbbb88c/3d67e62600374f918a5028aec388026b.html?locale=en-US&q=customer+insights&state=PRODUCTION&version=CSS_SHIP)

Không đồng nhất mapping của Data Import với mọi integration runtime; kiểm tra business system và hợp đồng interface đang dùng.

### 4.2. Cấu trúc key tối thiểu để thiết kế

Một khóa nguồn thực hành có thể được mô tả:

~~~text
Source system / tenant-client
+ Object type
+ Source identifier
+ Scope nếu object phụ thuộc scope
~~~

Ví dụ customer sales data cần sales area; product Commerce cần catalog/version theo type. Key của central BP không nhất thiết chứa sales area. Không thêm hoặc bỏ scope tùy tiện giữa hai loại đối tượng.

Bảng mapping nên có:

| Cột | Mục đích |
|---|---|
| Source system/tenant/client | Phân biệt cùng mã từ hai hệ thống |
| Source object và ID type | BP, customer, contact, product, relationship… |
| Source ID nguyên dạng | Giữ zeros, case và kiểu dữ liệu theo hợp đồng |
| Target system/object | Xác định đúng đối tượng đích |
| Target technical/business ID | Đọc lại record thực |
| Scope | Sales area, company code, catalog/version, store nếu cần |
| Validity/status | Mapping có hiệu lực khi nào, active hay retired |
| Nguồn tạo mapping | Initial load, response, migration hoặc steward |
| Message/run và timestamp | Truy vết lần đồng bộ |
| Kết quả readback | Bằng chứng mapping trỏ đúng entity |

Đây là mẫu thiết kế, không khẳng định SAP lưu tất cả cột trong một bảng chuẩn duy nhất.

### 4.3. Quy tắc chuyển đổi phải có căn cứ

Không tự:

- Bỏ toàn bộ leading zeros.
- Chuyển mã alphanumeric thành số.
- Uppercase mọi UID/email.
- Ghép tên công ty và email làm ID lâu dài.
- Dùng substring cuối mã để match.
- Gộp hai source systems vì cùng customer number.
- Thay ID khi tên/email thay đổi mà không có quy trình.

Một số interface có conversion cụ thể cho BP/material. Phải giữ quy tắc theo field và release, có ví dụ input/output và test collision. Nếu một alias được dùng cho hiển thị, giữ canonical ID nguồn để reverse mapping.

### 4.4. Tên và email hỗ trợ tìm ứng viên, không phải bằng chứng duy nhất

Hai công ty có thể cùng tên viết tắt; một tổ chức có nhiều địa chỉ; người dùng có thể đổi email hoặc dùng hộp thư chung. Matching theo tên/email chỉ nên tạo ứng viên theo quy tắc được duyệt, không tự merge.

Với record trùng nghi ngờ, giữ source IDs và giao data steward xác minh. Nếu cần merge/mapping correction, đánh giá giao dịch lịch sử, contact relationship, quyền người dùng và downstream trước khi thực hiện.

Không xóa mapping cũ chỉ vì một record mới có tên đẹp hơn. Một thay đổi định danh phải có lịch sử và cách tra giao dịch cũ.

## 5. Ánh xạ account và dữ liệu bán hàng

### 5.1. Tách central account khỏi sales arrangement

Mapping account có hai phần:

1. Định danh và dữ liệu chung của đối tác.
2. Các thỏa thuận bán theo sales area được dùng trong giao dịch.

Một account Sales Cloud có thể mang external ID đúng customer nhưng sales arrangement sai channel hoặc division. Khi đó tên và address đúng vẫn không đủ.

| Nhóm field | Quy tắc kiểm tra |
|---|---|
| Legal/display name | Đúng đối tác, có quy tắc ngôn ngữ và tên viết tắt |
| Address | Đúng loại/usage, địa chỉ nào dùng cho vai trò nào |
| Customer/prospect status | Đúng loại đối tác và điều kiện replicate |
| Sales organization/channel/division | Đúng code mapping, không chỉ nhãn |
| Currency | Đúng phạm vi sales arrangement/giao dịch |
| Payment terms | Phân biệt sales area và company code context |
| Shipping data | Đúng shipping conditions/default plant nếu thuộc interface |
| Tax classification | Đúng scope và code list; không suy từ tên quốc gia |
| Partner functions | Đúng sold-to/ship-to/bill-to/payer theo sales area |
| Blocks/status | Đúng loại block, không gộp tất cả thành inactive |

Sales area là tổ hợp sales organization, distribution channel và division; distribution chain chỉ gồm sales organization và distribution channel. Không gán ba khái niệm này vào một code store mà chưa có bảng ánh xạ. [SAP Help – Sales Organization, phần Sales Area](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/dcc34e55aa0c4444a14ba8e969b88561.html?locale=en-US)

### 5.2. Phân biệt customer account group và account assignment group

Hai trường có thể cùng xuất hiện với tên “group”, nhưng mục đích khác nhau:

| Trường/khái niệm | Vai trò cần hiểu |
|---|---|
| BP grouping | Number assignment và thiết kế BP |
| Customer account group | Phân loại/kiểm soát dữ liệu customer theo cấu hình |
| Customer account assignment group | Tiêu chí revenue account determination trong SD |
| Customer group/price group | Phân loại phục vụ các quy trình tương ứng |
| Commerce user group | Quyền/chức năng trong nền tảng Commerce |
| Sales Cloud account team | Trách nhiệm/quyền tiếp cận theo thiết kế CRM |

Không map tất cả sang cùng một “customerGroup” chỉ vì nhãn gần nhau. Đọc field semantics và schema để biết mục tiêu đang yêu cầu gì.

Một unit Commerce gán nhóm buyer không tự có nghĩa customer S/4 đã có account assignment group. Một account team Sales Cloud không tự trở thành partner function payer.

### 5.3. B2BUnit và sales area cần quy tắc riêng

Luồng SAP Cloud Integration cho Commerce có nội dung map BP và BP relationship sang B2BUnit/B2BCustomer. Tài liệu cũng nêu các tình huống additional ship-to hoặc reassigned bill-to theo sales area cần dữ liệu đơn vị liên quan trước. [SAP Help – Mapping Business Partner Data from SAP S/4HANA to SAP Commerce Cloud](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/9b7fba7fb23645fcb03d294ddee98752/084e664ffdd04deabfb2a3546969187d.html)

Đây là lý do bảng mapping cần ghi:

- Unit đại diện customer nào.
- Unit dùng cho sales area nào hoặc chứa nhiều scope theo model nào.
- Ship-to và bill-to được lấy từ BP/address nào.
- Payer có được truyền theo giao dịch hoặc do S/4 xác định.
- Base store/site chọn backend và sales context ra sao.
- Các branch/subunit là cấu trúc mua hàng hay là pháp nhân riêng.

Trong bài tập, unit UID có thể được đặt bằng quy tắc riêng để minh họa. Không khẳng định chuẩn SAP luôn tạo UID bằng customer number ghép sales area. Muốn biết UID thực tế, đọc iFlow, integration object và persistence hook của release đang dùng.

### 5.4. Địa chỉ mặc định không thay partner function

Một tổ chức có địa chỉ trụ sở, kho nhận hàng và bộ phận thanh toán khác nhau. Có thể dùng BP riêng hoặc nhiều address với usage theo chức năng được hỗ trợ; lựa chọn này phải theo model thực tế.

Khi kiểm tra order, đối chiếu:

1. Sold-to định danh ai đặt hàng.
2. Ship-to và địa chỉ nhận đúng nơi.
3. Bill-to đúng nơi nhận hóa đơn.
4. Payer đúng đối tượng chịu thanh toán.
5. Contact đúng người, không bị đặt vào vai payer.
6. Sales area và các quan hệ có hiệu lực.

Không chỉ so address string sau khi đồng bộ. Hai address giống nhau có thể thuộc hai BP khác; hai address khác nhau có thể là những usage hợp lệ của cùng BP.

### 5.5. Prospect không phải customer ready-to-order

Một Sales Cloud account có thể là prospect. Chuyển thành customer hoặc tạo dữ liệu bán/credit cần quy trình riêng.

SAP Sales Cloud/Service Cloud Version 2 có tùy chọn chặn replication của prospect và các contact/relationship liên quan theo điều kiện; việc đã có external mapping cũng có thể ảnh hưởng hành vi. Do đó, phải đọc configuration và log thay vì kết luận “account không sang S/4 là lỗi”. [SAP Help – Prospect Blocking in Master Data Replication to External SAP Systems](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/c6eaf12e1ac941108b426304ce2ab65f.html)

Nếu prospect chưa được phép mua, không tự cấp customer role hoặc tạo Commerce buyer active chỉ để test thành công. Trong ca thực hành, cần nêu rõ đối tác đã qua bước phê duyệt nào.

## 6. Ánh xạ contact, relationship và quyền mua hàng

### 6.1. Mapping người không đủ nếu mất quan hệ

Một person được replicate thành contact nhưng account relationship chưa về có thể hiện trong tìm kiếm, song chưa thuộc đúng account. Tương tự, user Commerce tồn tại nhưng default unit sai có thể nhìn thấy hoặc đặt hàng trong phạm vi không mong muốn.

Bảng kiểm tra contact nên có:

| Thành phần | Nội dung cần xác minh |
|---|---|
| Person identity | Source person/BP/contact ID type đúng |
| Target contact | Technical ID/display ID đúng record |
| Account endpoint | Account/BP organization đúng |
| Relationship | Category, hướng, validity và dữ liệu liên quan |
| Communication | Email/phone đúng loại và nguồn quản lý |
| Commerce user | UID, external mapping, active state nếu được provision |
| Default unit/membership | Đúng tổ chức/nhánh theo model |
| Groups/permissions | Buyer/admin/approver theo quyền được duyệt |
| Identity provider | Liên kết đăng nhập nếu scope có, không suy từ contact sync |

Nên kiểm chứng relation bằng cả hai đầu và ngày hiệu lực, không chỉ “contact name có xuất hiện dưới account”.

### 6.2. Initial load phải tôn trọng phụ thuộc

Về thiết kế, entity gốc và endpoint của relationship cần được giải quyết trước khi relationship có thể gắn đúng. Nhưng thứ tự chạy thật phải theo package/release, không dùng một thứ tự chung cho mọi API.

Tài liệu Sales Cloud Version 2 với S/4HANA nêu khả năng tách BP và relationship bằng BPSEL; đồng thời có thứ tự reload riêng sau migration ERP→S/4HANA và CVI để tạo mapping chính xác. Không áp thứ tự migration đó như một script phổ quát cho mọi initial load mới. [SAP Help – Business Partner, Sales Cloud/Service Cloud Version 2 Integration with SAP S/4HANA](https://help.sap.com/docs/CX_NG_SALES_SVC/8bd4421e7f9542208c9918dbe8046714/c9c6dc521aed45e9b5c05175eef48f90.html)

Nếu relationship đến trước và bị pending/lỗi, giữ message và dependency. Sau khi endpoint đã có, dùng cơ chế reprocess được phép. Không tạo contact trùng bằng tên/email để tránh lỗi mapping.

### 6.3. Một người liên hệ nhiều account

Contact relationship có thể nhiều-nhiều trong data model S/4. Commerce B2B lại có quy tắc default unit, branch, group và quyền riêng. Vì vậy, một person P liên hệ với A và B không đủ để tự cho user P truy cập cả A/B.

Chọn một cách được hỗ trợ và kiểm thử:

- Một user với quyền/membership hợp lệ theo model của ứng dụng.
- Các user hoặc identity contexts riêng nếu thiết kế yêu cầu.
- Contact tồn tại trong CRM nhưng chỉ một quan hệ được provision sang Commerce.
- Các trường hợp khác được solution design phê duyệt.

Không nhân bản person/BP chỉ để bù giới hạn quyền ở Commerce nếu requirement không có hai danh tính nghiệp vụ. Cũng không đổi default unit tùy tiện mà chưa đánh giá order history và nhóm quyền.

### 6.4. Thay đổi và kết thúc quan hệ

Khi người mua rời công ty, có thể cần chấm dứt relationship, thu hồi quyền đăng nhập hoặc cập nhật người phụ trách. Ba việc này không tự đồng nghĩa.

Một sự kiện “relationship hết hiệu lực” cần được map theo khả năng của từng luồng: end date, status, inactive hoặc xử lý được quy định. Không giả định xóa BP person là bước bắt buộc.

Kiểm tra cả giao dịch lịch sử và quan hệ hiện hành. Order cũ cần giữ người và đơn vị tại thời điểm đặt; mapping hiện tại đổi không được âm thầm viết lại lịch sử.

### 6.5. Email thay đổi và khóa user

Nếu Commerce UID đang theo email, đổi email có thể khác thao tác đổi một communication field trên contact. Tùy thiết kế, cần quy trình đổi UID/login hoặc identity link.

Giữ cross-reference theo stable ID đã được duyệt; không tự tạo user mới cho email mới rồi để user cũ active. Khi kiểm tra, xác nhận:

1. Contact identity vẫn đúng người.
2. Account relationship không bị mất.
3. Login mới/cũ tuân theo thiết kế.
4. Unit/groups/permissions đúng.
5. Order history và external mapping còn truy được.

Không đồng bộ mật khẩu như một field contact. Đó là phạm vi identity management, có cơ chế riêng.

## 7. Ánh xạ sản phẩm và dữ liệu bán

### 7.1. Product master khác danh mục hiển thị

Một material/product trong S/4 có thể được replicate thành product trong Sales Cloud và Commerce, nhưng mỗi hệ thống còn quản lý các lớp khác:

| Lớp | Ví dụ |
|---|---|
| Danh tính sản phẩm | Material number, product code, external ID |
| Đơn vị | Base unit, sales unit, conversion |
| Tổ chức bán | Sales organization/distribution chain, plant và status liên quan |
| Nội dung | Tên, mô tả, hình ảnh, category, language |
| Catalog | Catalog ID, version, approval/synchronization |
| Giá | Condition hoặc price row/external pricing theo thiết kế |
| Khả dụng | Stock/ATP, nguồn và thời điểm |
| Giao dịch | Product ID thực được gửi, quantity và UoM |

Không coi có tên/hình ảnh trên web là material đã bán được trong S/4. Ngược lại, material dùng được trong SD không tự xuất hiện trong Online catalog hoặc kết quả tìm kiếm Commerce.

### 7.2. Mapping ID của product phải giữ scope

Material S/4 có thể là số có leading zeros hoặc alphanumeric. Sales Cloud có technical ID/display ID/external mapping; Commerce có product code và catalog version.

Ví dụ khái niệm:

~~~text
S4 system A / material "000000000000700100"
    ↔ Sales Cloud product external mapping cho system A
    ↔ Commerce product code "SKU-700100"
       + catalog "b2bMain"
       + version "Online"
~~~

SKU-700100 là alias giả định, không phải phép chuyển đổi chuẩn. Nếu hệ thống thật dùng code bằng material number, vẫn phải giữ source system, unit và catalog context.

Một base product và một variant có thể cần mapping khác nhau. Không gửi mã base vào order nếu cấu hình yêu cầu mã variant/material bán thực tế. Bài cơ bản không xử lý configurable product hoặc bundle; nếu gặp, tách nhánh thiết kế.

### 7.3. Catalog version là một phần định danh Commerce

SAP Commerce catalog framework cho phép các version khác nhau và các type như product/category phụ thuộc catalog version. Vì vậy, product code phải được đọc cùng catalog/version khi tra đúng instance. [SAP Help – Extensibility of Catalog Framework](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/aa417173fe4a4ba5a473c93eb730a417/8bbeaf2686691014987af3be37f45d6d.html)

SKU-700100 trong Staged và Online có thể là hai instance liên quan theo quy trình sync, không phải hai sản phẩm kinh doanh khác nhau. Đếm cả hai thành hai SKU bán là sai nếu KPI đang đo business products.

Ngược lại, product có trong Staged chưa chứng minh storefront nhìn thấy. Kiểm tra catalog assignment, synchronization, approval, date/visibility và search/index theo triển khai. Không tạo product code thứ hai để khắc phục việc chưa publish đúng.

### 7.4. Base material và sales material không được bỏ scope

Nội dung tích hợp Commerce có luồng replicate base material và sales material qua SAP Cloud Integration. Đây là các lớp dữ liệu cần được đối chiếu theo phạm vi, không chỉ gửi một tên sản phẩm. [SAP Help – Replicating Material from SAP S/4HANA or SAP ERP to SAP Commerce Cloud, 2211](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/9b7fba7fb23645fcb03d294ddee98752/5406d5caa5304e7da44ae44b21a24bf6.html?locale=en-US)

Với Sales Cloud Version 2, nguồn tài liệu Public Edition yêu cầu material groups tương ứng trước product replication và cho phép filter theo material/sales organization cùng các tiêu chí của luồng đó. Không dùng filter của một nhánh để suy rằng mọi sản phẩm nguồn đều phải xuất hiện ở đích. [SAP Help – Material (Product), Sales Cloud Version 2 Integration](https://help.sap.com/docs/CX_NG_SALES/97ac3a9bd95b453e91cf6356ea0fde35/d4737225ffeb4918bf34155ca8b6a7c3.html)

Khi product thiếu ở một kênh, kiểm tra group, organization, filter và target scope trước khi kết luận material chưa tồn tại.

### 7.5. Đơn vị bán và conversion

Bảng mapping phải ghi cả code unit và tỷ lệ:

| Thành phần | Ví dụ giả định |
|---|---|
| Base unit S/4 | EA |
| Sales unit được dùng trong ca | BOX |
| Conversion | 1 BOX = 12 EA |
| Commerce order quantity | 2 BOX |
| Quantity tương đương base | 24 EA |
| Sales Cloud quote quantity | Phải cùng ngữ nghĩa 2 BOX hoặc chuyển rõ 24 EA |

Map BOX sang code unit khác mà không chuyển quantity không phải chỉ đổi nhãn. Nếu gửi 2 EA thay 2 BOX, order thiếu 22 EA; nếu chuyển quantity 24 nhưng vẫn gửi BOX, order có thể thành 288 EA theo tỷ lệ đó.

Giữ conversion direction, numerator/denominator và pricing unit nếu có. Không dùng một tỷ lệ toàn cục cho mọi material chỉ vì cùng tên BOX.

### 7.6. Giá, tồn và quyền bán là các luồng riêng

Product replication không tự bảo đảm price condition, customer-specific price, stock/ATP hoặc listing đã đồng bộ. Khi hai kênh giá khác nhau, cần biết mỗi kênh dùng local pricing hay external pricing, sales context và thời điểm nào.

Không tự kết luận lỗi product ID chỉ từ việc giá khác. Đọc currency, customer, sales area, unit, pricing date và source price logic.

Tương tự, stock level replication hoặc ATP có endpoint/flow riêng trong thiết kế. Tồn hiển thị có thời điểm và phạm vi kho; không coi product active là có hàng để giao.

## 8. Nguồn quản lý dữ liệu và chiều đồng bộ

### 8.1. Quyền sở hữu cần ở cấp field và scope

Nói “S/4 là master” chưa đủ nếu Commerce quản lý mô tả tiếp thị, Sales Cloud quản lý account owner và S/4 quản lý điều khoản bán. Cần ma trận cụ thể.

Ví dụ thiết kế giả định của bài:

| Nhóm dữ liệu | Nguồn quản lý trong ca | Đích nhận | Quy tắc |
|---|---|---|---|
| BP/customer ID và vai trò customer | S/4HANA | Sales Cloud, Commerce theo scope | Không tự sửa ID ở đích |
| Tên pháp lý và địa chỉ được duyệt | S/4HANA | Hai kênh | Đề nghị sửa ở kênh được gửi về quy trình master |
| Account owner/ghi chú bán hàng | Sales Cloud | Giữ ở Sales Cloud trừ khi có interface riêng | Không ghi đè central BP |
| Person/contact identity và quan hệ đã duyệt | S/4HANA trong ca | Sales Cloud, Commerce theo điều kiện | Không tự thêm quyền mua hàng từ relationship |
| User/group/login Commerce | Commerce/identity process | Không replicate mật khẩu về BP | Theo quy trình quyền riêng |
| Material, base unit, conversion và dữ liệu bán | S/4HANA | Sales Cloud/Commerce | Đọc đúng distribution chain |
| Tên tiếp thị, ảnh, category Commerce | Commerce content process trong ca | Storefront | Không tự thay material number |
| Giá giao dịch được xác nhận | Cơ chế pricing được chọn của ca | Giao dịch | Kiểm tra context, unit và ngày |
| Technical/external ID mapping | Cơ chế integration có kiểm soát | Cross-reference | Không sửa tay ngoài quy trình xử lý |

Bảng là quyết định của tình huống, không phải danh sách hệ thống chủ bắt buộc do SAP quy định.

Nếu một field được phép sửa hai chiều, cần quy tắc giải quyết xung đột: owner theo loại thay đổi, approval, version hoặc cách so sánh khác. Không chỉ dùng “bản mới nhất thắng” khi clock hoặc thời gian tiếp nhận khác nhau.

### 8.2. Tránh vòng lặp cập nhật

Ví dụ: đổi tên ở Sales Cloud gửi sang S/4, rồi S/4 replicate trở lại Sales Cloud. Nếu đích coi mọi update là thay đổi mới và phát tiếp, có thể tạo vòng lặp hoặc overwrite.

Thiết kế nên nêu:

- Event origin và version được giữ thế nào.
- Field nào được phép ghi vào từng chiều.
- Có phân biệt no-op update với thay đổi thực không.
- Delta chứa patch hay toàn bộ snapshot.
- Khi thiếu field là “không đổi”, “xóa” hay “không hỗ trợ”.
- Có acknowledgment/mapping response riêng không.

Không tự áp null thành xóa hoặc bỏ field thành giá trị rỗng. Semantics phụ thuộc API/iFlow và operation cụ thể.

### 8.3. Một đường phân phối cho cùng đối tượng trong một scope

Có thể chọn direct S/4 integration hoặc một đường qua SAP Master Data Integration nếu phạm vi được hỗ trợ. Không chạy hai luồng initial load cùng entity/scope mà chưa có thiết kế tránh trùng và reconcile.

SAP mô tả khả năng dùng Master Data Integration cho BP, BP relationship và product tới Sales/Service Cloud Version 2, đồng thời hướng dẫn loại các replication tương ứng khỏi đường tích hợp trực tiếp khi chọn phương án đó. [SAP Help – Integration with SAP Master Data Integration](https://help.sap.com/docs/PRODUCTS/23ec04ee830846958605622f27ff5c3d/09e9685da9f04fc78a4bede9ab6d77d6.html)

Bài dùng một nguồn S/4 cho mỗi nhánh đích, không vừa nạp BP từ direct flow vừa nạp lại từ MDI. Khi kiểm thử một kiến trúc khác, ghi rõ route và business system mapping; không coi gateway/middleware là một khách hàng nghiệp vụ mới.

### 8.4. Business system ID là một phần ngữ cảnh

Cùng customer number 0000500100 ở S4A và S4B có thể là hai khách khác nhau. External mapping phải phân biệt hệ thống nguồn và ID type.

Một cấu hình communication system sai có thể làm target tạo bản ghi mới hoặc không tìm được reference dù payload có đúng số. Kiểm tra cả sender/receiver system, logical system, tenant/client và loại object.

Không sửa source number để làm target nhận nếu nguyên nhân thực là namespace sai. Điều đó tạo alias không có căn cứ và làm reverse mapping khó truy.

### 8.5. Bộ mã dùng chung cần được chuẩn bị

Country/region, language, currency, unit, sales organization, distribution channel, division, payment terms và relationship category có thể cần code list/value mapping theo interface.

Một label “Wholesale” ở đích không đủ nếu code 10 đang bị map thành 20. Bảng mapping cần có source code, target code, ý nghĩa, scope và ví dụ giao dịch.

Không map tất cả code chưa biết về một default để thông điệp chạy qua. Nếu default là quy tắc được duyệt, phải có điều kiện và kiểm thử; nếu không, đưa vào ngoại lệ.

## 9. Tình huống thực hành: công ty mua hàng, người mua và một sản phẩm

### 9.1. Dữ kiện giả định và phạm vi

Ca CX-01 độc lập, dùng ba môi trường test:

| Thành phần | Nhãn của ca |
|---|---|
| S/4HANA nguồn | S4A, client 100 |
| Sales Cloud Version 2 | SCV2-Q |
| Commerce Cloud | COM-Q |
| Middleware | CI-Q |
| Company code | C310 |
| Sales area | 3100 / 10 / 00 |
| Commerce base store | store-b2b-a |
| Commerce catalog | b2bMain |
| Catalog dùng giao dịch | Online |

Base store được giả định có cấu hình backend và sales context đúng 3100/10/00. Đây là mapping cấu hình của ca, không phải phép đồng nhất mặc định giữa base store và sales organization.

Ba tổ chức trong S/4:

| Vai trò trong giao dịch | BP number | Customer number | Mô tả giả định |
|---|---|---|---|
| Sold-to | 0000100100 | 0000500100 | Công ty A mua hàng |
| Ship-to | 0000100200 | 0000500200 | Kho nhận của A |
| Bill-to và payer | 0000100300 | 0000500300 | Trung tâm thanh toán A |

BP và customer cố ý dùng số khác nhau để kiểm tra việc không nhầm ID. Các role/data theo sales area và company code cần thiết đã được duyệt trong ca. Quan hệ partner của sold-to ở 3100/10/00 đã xác nhận ship-to 0000500200 và bill-to/payer 0000500300.

Một người mua:

| Dữ kiện | Giá trị |
|---|---|
| BP person | 0000200100 |
| Tên giả định | Người mua A |
| Email minh họa | buyer.a@company-a.example |
| Contact relationship | Người 0000200100 liên hệ tổ chức 0000100100, đúng category/hướng theo cấu hình |
| Hiệu lực dùng kiểm thử | Còn hiệu lực tại thời điểm thử |
| Quyền Commerce | Buyer cho unit được chỉ định; không có quyền admin |

Person BP không mang vai trò payer của giao dịch này. Email không được dùng làm khóa BP/customer. Quy trình provisioning đã cho phép tạo user Commerce cho người này; contact khác chưa được duyệt không tự nhận quyền.

### 9.2. Cross-reference account và contact

Target IDs dưới đây là alias dễ đọc trong bài. Các ký hiệu UUID-ACC-A, UUID-CON-A đại diện technical ID hệ thống cấp, không phải chuỗi UUID hợp lệ để gọi API.

| Entity nguồn | ID nguồn và loại | Target | Định danh target giả định |
|---|---|---|---|
| Sold-to organization | BP 0000100100 | Sales Cloud Account | Display ACC-A; technical UUID-ACC-A |
| Ship-to organization | BP 0000100200 | Sales Cloud Account | Display ACC-S; technical UUID-ACC-S |
| Payer organization | BP 0000100300 | Sales Cloud Account | Display ACC-P; technical UUID-ACC-P |
| Person | BP 0000200100 | Sales Cloud Contact | Display CON-A; technical UUID-CON-A |
| Contact relation | Org 0000100100 → person 0000200100 | Sales Cloud account-contact relation | ACC-A ↔ CON-A, đúng hiệu lực |
| Sold-to customer context | Customer 0000500100, area 3100/10/00 | Commerce primary B2BUnit | UID UNIT-A |
| Người được cấp quyền | Person 0000200100 và quan hệ đã duyệt | Commerce B2BCustomer | UID BUY-A; default unit UNIT-A |

Trong ca, Commerce giữ thêm mapping partner/address cần thiết cho ship-to và bill-to/payer theo integration data model được chọn. Không dùng default address của BUY-A làm thay thế tự động cho payer. Các target unit phụ hoặc dữ liệu partner mà package yêu cầu phải được nạp đúng; bài không giả định một schema vật lý chung cho mọi release.

Bảng mapping giữ cả BP và customer identifiers ở đúng ID type:

~~~text
S4A/100 / BP       / 0000100100 → Account ACC-A
S4A/100 / Customer / 0000500100 → Sold-to context của UNIT-A
S4A/100 / BP       / 0000200100 → Contact CON-A
S4A/100 / Person   / 0000200100 → User BUY-A theo provisioning được duyệt
~~~

Hai dòng cho person tới contact/user có target object khác nhau và mục đích khác nhau. Không dùng UID BUY-A như customer chịu thanh toán ở S/4.

### 9.3. Product và đơn vị

| Thành phần | Giá trị trong ca |
|---|---|
| Material S/4 | 000000000000700100 |
| Material description | Bộ hàng CX-01 |
| Base unit | EA |
| Sales unit dùng trong giao dịch | BOX |
| Conversion | 1 BOX = 12 EA |
| Distribution chain | 3100/10 |
| Division dùng order | 00 |
| Sales Cloud product | Display PRD-A; technical UUID-PRD-A; external mapping về material nguồn |
| Commerce product code | SKU-700100 |
| Catalog instances | b2bMain/Staged và b2bMain/Online |
| Trạng thái giả định | Online được publish/approved và thấy được bởi buyer trong ca |
| Giá test | 240.000 VND/BOX |
| Quantity test | 2 BOX |
| Thuế, discount, freight, FX | Không xét |
| Cấu hình variant | Không có |

Giá là dữ kiện test, không suy ra từ replication product. Ca giả định pricing của giao dịch đã xác nhận đúng giá 240.000/BOX. Không dùng 240.000/EA.

~~~text
Base quantity tương đương = 2 × 12 = 24 EA
Net amount dự kiến = 2 × 240.000 = 480.000 VND
Đơn giá tương đương mỗi EA = 240.000 / 12 = 20.000 VND
~~~

Dữ liệu bán của material và customer trong đúng scope đã có. Có product trong Sales Cloud chưa chứng minh Commerce Online đã có; cần readback từng target.

### 9.4. Trình tự kiểm tra master trước giao dịch

1. Đọc central BP/customer và xác nhận BP↔customer link trong S4A/100.
2. Đọc sales area 3100/10/00 của customer, partner functions và company code data cần thiết.
3. Đọc BP person và contact relationship đúng tổ chức/hiệu lực.
4. Đọc external mappings Account/Contact ở SCV2-Q, không chỉ search tên.
5. Đọc UNIT-A, mapping sold-to và partner/address context ở COM-Q.
6. Đọc BUY-A, default unit, active status và buyer group/permission đã duyệt.
7. Đọc material, sales unit/conversion và distribution chain trong S/4.
8. Đọc PRD-A và external mapping trong Sales Cloud.
9. Đọc SKU-700100 ở b2bMain/Online; đối chiếu Staged/Online và trạng thái xuất bản.
10. Đọc route/business system và code mapping ở CI-Q nếu có lỗi hoặc chưa đủ evidence.

Không cần tạo giao dịch thật nếu preflight master chưa đạt. Trong sandbox được giao, chỉ tạo order sau khi master và quyền đúng; không dùng “order tạo được” để bỏ qua sai organization hoặc payer.

### 9.5. Sales Cloud và Commerce không cùng tạo một đơn cho ca này

Sales Cloud được dùng để kiểm tra account/contact/product và có thể lập **bản nháp quote độc lập để xem dữ liệu** nếu môi trường cho phép. Bản nháp đó không được submit tạo sales order của ca Commerce.

Chỉ có một giao dịch đặt hàng thử từ Commerce, nhãn **WEB-01**, được chuyển theo luồng đã cấu hình đến sales order S/4, nhãn **SO-01**. Khi thực hành, ghi order number thật, external order reference và correlation/message ID.

Quy tắc này giúp tránh việc hai kênh cùng gửi một nhu cầu kinh doanh rồi người kiểm tra nhầm hai sales order là replication duplicate. Nếu requirement thật cần chuyển quote Sales Cloud sang Commerce hoặc S/4, phải có chuỗi tham chiếu và chống tạo trùng riêng.

### 9.6. Payload nghiệp vụ cần đối chiếu

Không cần viết một JSON giả làm schema chuẩn. Bảng canonical dưới đây mô tả nội dung phải giải thích được sau mapping:

| Trường nghiệp vụ | Nguồn ở Commerce/context | Kết quả S/4 mong đợi |
|---|---|---|
| External order reference | WEB-01 | Truy được đúng order test |
| Người đặt | BUY-A | Contact/person reference nếu interface hỗ trợ; không thay sold-to |
| Sales area | store-b2b-a đã map | 3100/10/00 |
| Sold-to | UNIT-A mapping | Customer 0000500100 |
| Ship-to | Partner/address đã chọn đúng | Customer 0000500200 và địa điểm nhận đúng |
| Bill-to | Context thanh toán đã duyệt | Customer 0000500300 |
| Payer | Context theo thiết kế | Customer 0000500300 |
| Product | SKU-700100 + b2bMain/Online | Material 000000000000700100 |
| Quantity/UoM | 2 BOX | 2 BOX, tương đương 24 EA |
| Currency | VND | VND |
| Net test | 480.000 | 480.000 theo giả định pricing |

Nếu API không hỗ trợ contact reference ở vị trí dự kiến, ghi giới hạn và giữ evidence liên hệ trong chuỗi được hỗ trợ. Không nhét person BP vào field payer hoặc ship-to để payload nhận đủ field.

### 9.7. Đọc kết quả đích trước khi kết luận

Một message thành công chỉ cho biết mức xử lý của nó theo contract. Cần mở SO-01 và kiểm tra header/partner/item:

- Đúng external reference và chỉ một sales order cho WEB-01 theo quy tắc test.
- Sales area đúng.
- Bốn vai trò đối tác đúng customer number.
- Material đúng, quantity 2 BOX và conversion 24 EA.
- Net 480.000 VND trong giả định ca.
- Contact reference được giữ theo khả năng interface đã duyệt.
- Không có item thay thế/material khác hoặc account tự tạo ngoài ý định.

Không chỉ so total 480.000. Sai sold-to hoặc ship-to vẫn có thể cho cùng total. Quantity 24 BOX với đơn giá bị chia 12 cũng có thể vô tình cho total giống nhau nhưng lượng giao sai.

Order creation ở đây chứng minh một giao dịch bán đã dùng mapping theo dữ kiện; chưa chứng minh đã delivery, PGI, billing hoặc FI posted. Các bước đó có evidence riêng nếu mục tiêu mở rộng.

### 9.8. Tiêu chí kết quả ca

| Lớp | Kết quả dự kiến |
|---|---|
| Identity | BP/customer/person/material không bị nhầm ID type |
| Sales Cloud | Đúng ba account, một contact và quan hệ được chọn trong scope nạp ca; IDs không nhân khi replay |
| Commerce | UNIT-A/BUY-A đúng vai trò; partner data đủ; quyền buyer đúng |
| Product | Một business material, các catalog instances đúng scope; unit/conversion đúng |
| Integration | Route, external IDs và correlation truy được |
| Order | Một SO-01 từ WEB-01, partner/material/quantity/net đúng |
| Trạng thái thực hành | Chỉ dự kiến cho đến khi có readback SAP thật |

“Đúng ba account” là kỳ vọng của phạm vi initial load giả định trong ca, không phải chuẩn rằng mọi sold-to/ship-to/payer đều bắt buộc có ba Sales Cloud account trong mọi thiết kế. Khi thay scope, cập nhật expected set trước khi so count.

## 10. Các phép thử thay đổi và gửi lại

Mỗi phép thử bắt đầu từ baseline CX-01 hoặc một bản sao test đã được nêu. Không cộng số order hay số record của các bản sao thành kết quả kinh doanh.

### 10.1. Đổi tên tổ chức, giữ nguyên identity

Đổi display/legal name theo quy trình nguồn được duyệt, không đổi BP/customer key.

Kỳ vọng:

- ACC-A được cập nhật đúng field do S/4 quản lý.
- Mapping vẫn trỏ về cùng technical account.
- UNIT-A giữ cùng identity; field được nhận cập nhật đúng.
- Không có ACC-A2 hoặc UNIT-A2 chỉ vì tên thay đổi.
- Giao dịch lịch sử vẫn giữ quan hệ khách hàng và dữ liệu lịch sử theo thiết kế.

Nếu target tạo mới, kiểm tra business system ID, ID type và upsert key. Không merge ngay chỉ bằng tên giống nhau; cần tìm nguyên nhân mapping.

### 10.2. Đổi email contact, không đổi người

Email của person thay từ buyer.a@company-a.example sang buyer.new@company-a.example; BP person vẫn 0000200100.

Kỳ vọng trong thiết kế UID ổn định của ca:

- CON-A vẫn cùng technical contact.
- Email communication cập nhật theo owner rule.
- BUY-A vẫn là user đã được provision, không phát sinh BUY-A2.
- Unit/group không bị reset.
- Cơ chế đăng nhập dùng email phải được xử lý riêng theo identity design nếu có.

Baseline dùng BUY-A làm UID giả định ổn định; không suy rằng mọi Commerce implementation mặc định làm như vậy. Nếu hệ thống dùng email-as-UID, test phải bao gồm quy trình đổi UID/identity link được hỗ trợ.

### 10.3. Relationship đến trước endpoint

Giả định relationship payload tới target khi account hoặc contact chưa có mapping. Kết quả phù hợp là giữ pending/error theo cơ chế tích hợp, nêu dependency, rồi reprocess sau khi endpoint được nạp đúng.

Không tạo “Unknown Account” hoặc contact trùng bằng email để thông điệp chạy qua, trừ khi một cơ chế staging như vậy thực sự thuộc thiết kế và được kiểm soát. Sau reprocess, đọc hai đầu relationship, validity và số record.

Một ACK nhận message không tự chứng minh relationship đã lưu. Phải tìm relation tại target bằng ID/endpoint tương ứng.

### 10.4. Replay cùng source key

Gửi lại đúng BP/customer/product payload với cùng key và cùng nội dung.

Kỳ vọng nghiệp vụ:

- Không thêm account/contact/unit/product business identity ngoài dự kiến.
- Mapping không đổi sang record khác.
- Các scope con không bị mất.
- Lượng record tăng mới bằng 0 đối với entity đã tồn tại theo test.
- Log cho phép truy lần gửi lại và kết quả.

Một API có thể xử lý update/no-op và ghi log khác nhau; không yêu cầu cùng một HTTP status cho mọi stack. “Không tạo duplicate” phải được chứng minh bằng target key set và readback, không chỉ bằng response.

Replay order có rủi ro khác replay master data. Cần external order key và cơ chế idempotency riêng; master upsert đúng không tự bảo đảm order retry chống trùng.

### 10.5. Event cũ đến sau event mới

Giả định tên nguồn version 2 đã tới đích, sau đó message version 1 cũ được gửi lại. Cần biết luồng có version/sequence/timestamp guard hay không.

Nếu không có guard chuẩn trong package, ghi giới hạn và cách orchestration/reconciliation của thiết kế. Không tự khẳng định mọi SAP API chống stale update.

Kết quả mong muốn của requirement là dữ liệu được duyệt mới hơn không bị ghi đè bằng nội dung cũ. Để kiểm chứng, giữ source event time/version, receive time và current target state. Không dùng receive time làm bằng chứng payload mới hơn.

### 10.6. Cùng số customer từ hai nguồn

Trong bản sao riêng, S4B/client 200 cũng có customer 0000500100 nhưng là công ty khác.

Không được map nó vào UNIT-A chỉ vì customer number giống. Khóa source system/client + object/ID type + ID cần phân biệt hai nguồn. Nếu target chỉ cho một UID, phải có quy tắc UID/mapping tương ứng theo kiến trúc, không bỏ namespace.

Nếu đơn vị thực sự là cùng công ty qua hai ERP, việc hợp nhất cần quyết định master data governance và cross-reference được duyệt. Cùng tên, tax number hoặc địa chỉ có thể là evidence bổ sung; không tự merge trong worker integration.

### 10.7. Thiếu sales area cần dùng

Customer có general data và FLCU00 nhưng chưa có sales area 3100/10/00 cho giao dịch. Hoặc có FLCU01 ở area khác.

Account hiện ở Sales Cloud không chứng minh order-ready. Kiểm tra source và scope replication; nếu cần extension sales area, giao chủ master/SD thực hiện đúng quy trình. Không tạo account mới hoặc thay store context sang area khác để tránh lỗi.

Sau sửa, đọc lại sales data, partner functions, mapping và giao dịch thử. Một field currency đã có ở target không chứng minh source area tồn tại đúng.

### 10.8. Product chỉ có Staged

SKU-700100 đã được tạo trong b2bMain/Staged, chưa có bản Online phù hợp hoặc chưa publish/sync theo thiết kế.

Kết luận: material/product replication vào scope Staged có thể đã đạt, còn storefront publication chưa đạt. Không gọi là “S/4 không có material” và không tạo SKU mới.

Đọc synchronization result, catalog assignment, approval/visibility và search/index nếu có. Sau xử lý, kiểm tra buyer thật trong scope test nhìn thấy đúng product instance, không chỉ Backoffice thấy mã.

### 10.9. Sai conversion BOX–EA

Trong bản sao lỗi, outbound order map 2 BOX thành 2 EA. Cần phát hiện trước hoặc khi đọc SO đích:

~~~text
Kỳ vọng = 24 EA
Thực tế lỗi = 2 EA
Thiếu lượng tương đương = 22 EA
~~~

Nếu map quantity 24 nhưng UoM vẫn BOX, lượng base có thể thành 288 EA theo conversion của ca, vượt kỳ vọng 264 EA. Các số này là phép tính của dữ kiện, không phải một tác động tồn kho đã xảy ra.

Sửa mapping quantity/UoM như một cặp, cùng pricing unit. Không chỉ sửa total tiền để order nhận.

### 10.10. Thu hồi quyền buyer nhưng giữ hồ sơ contact

Giả định người mua không còn quyền đặt hàng từ một ngày xác định, nhưng doanh nghiệp cần giữ contact/order history theo quy trình.

Kiểm tra user active/groups/identity access được thu hồi đúng, trong khi person/contact và các giao dịch lịch sử vẫn truy được theo chính sách. Relationship nghiệp vụ có thể kết thúc hoặc tiếp tục dưới vai trò khác; xử lý theo quyết định.

Không xóa customer organization hoặc payer vì một contact rời công ty. Không coi replication contact status tự động xử lý mọi authentication session/token nếu thiết kế không có cơ chế đó.

## 11. Quy trình kiểm chứng từ mapping đến giao dịch

### 11.1. Bước 1 — Ghi product/version và topology

Trước khi sửa field, ghi:

- Sales Cloud đời nào và tenant nào.
- Commerce release, extensions/integration pack và base store/catalog.
- S/4 edition/release/client.
- Middleware/package/iFlow/API/operation đang dùng.
- Chiều, nguồn quản lý và filter.
- Có MDG/MDI, legacy CVI hoặc route thứ hai không.
- Scope B2B/B2C, initial load/delta/migration.

Một hướng dẫn cho C4C đời trước hoặc IDoc customer replication không tự thay được hướng dẫn BP/relationship qua services của một route khác. Có thể cả hai được hỗ trợ trong những kiến trúc riêng; chỉ dùng cấu hình của route đã chọn.

SAP có tài liệu riêng cho replication customer/contact dùng ALE/IDoc và cho BP master data dùng S/4 cùng Cloud Integration. Không ghép các bước của hai route thành một luồng mới chưa được thiết kế. [SAP Help – Replicating Customers and Contact Persons](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/b63e4f0effcc4e2c9e7fd7467599c12e/8c3b11e18669101482c0a56d25d7e7a7.html), [SAP Help – Replicating Business Partner Master Data from SAP S/4HANA](https://help.sap.com/docs/SAP_COMMERCE_INTEGRATIONS/9b7fba7fb23645fcb03d294ddee98752/a5edbcf3da0c41dd84a4801649706162.html)

### 11.2. Bước 2 — Chốt object/field mapping

Lập bảng song song source và target. Mỗi dòng có object, field semantics, ID type, scope, transform, owner, null/update rule và expected result.

Ví dụ:

| Source | Target nghiệp vụ | Transform/điều kiện |
|---|---|---|
| BP organization key | Account identity | Giữ system/ID type và external mapping |
| Customer sales area | Sales arrangement/order context | Map đủ ba code |
| BP person + relation | Contact/account relation | Giải quyết endpoint và validity |
| Contact được provision | Commerce buyer | Tách unit/group/identity decision |
| Material + sales unit | Product/order item | Map ID và unit/conversion cùng nhau |
| Product content | Catalog instance | Giữ catalog/version/language scope |

Nếu schema không có field cần thiết, xác định gap và giải pháp được hỗ trợ: extension, lookup, rule hoặc hạn chế scope. Không dùng một field gần tên để chứa dữ liệu khác ngữ nghĩa.

### 11.3. Bước 3 — Chuẩn bị dữ liệu phụ thuộc và filter

Code lists, tổ chức, material/product group và các endpoint BP có thể cần trước entity phụ thuộc. Dùng thứ tự trong integration guide đúng release.

Nguồn hướng dẫn Sales Cloud Version 2 Public Edition nêu thứ tự initial load theo các nhóm dữ liệu và yêu cầu tổ chức/mã liên quan được chuẩn bị. Đây là thứ tự của phạm vi được dẫn, không phải script cho on-premise hoặc mọi route. [SAP Help – Sales Cloud Version 2 Integration Guide, initial load](https://help.sap.com/doc/ebb390eb0c6344aa81107b95a0edc9fe/CSS_SHIP/en-US/CX_NG_CSS_Sales-Int-S4HANA_GrowPremium.pdf#page=12)

Kiểm tra filter có chọn đúng BP role, material, sales organization, language hoặc relationship category. Đích thiếu record có thể là kết quả đúng của filter, không phải lỗi truyền.

### 11.4. Bước 4 — Nạp phạm vi nhỏ và đọc lại mapping

Với initial load, chọn bộ test nhỏ có account, contact relation và product đại diện. Đọc source, payload, transformed payload và target entity nếu quyền cho phép.

Không copy payload nhạy cảm vào hồ sơ mở rộng không cần thiết. Chỉ giữ field cần kiểm chứng hoặc bản được lưu theo quy trình. Các ví dụ trong bài dùng dữ liệu giả.

Expected count phải theo entity/scope, không lấy tổng BP source so với tổng record target của mọi type. Ba org BP và một person có thể thành ba accounts và một contact trong phạm vi ca; Commerce còn có user/unit/address/cat instances theo model nên số đếm khác.

### 11.5. Bước 5 — Đọc trạng thái ở ba lớp

| Lớp | Câu hỏi |
|---|---|
| Transport/message | Đã gửi, được tiếp nhận hay lỗi kỹ thuật? |
| Persistence/mapping | Target đã lưu đúng entity và external link chưa? |
| Business use | Entity có đủ role/scope/permission để dùng trong giao dịch không? |

Sales Cloud Version 2 có Message Monitoring cho inbound/outbound, filter và retry theo quyền. Dùng message để tìm nội dung và lỗi, sau đó vẫn đọc target data. [SAP Help – Monitor Messages](https://help.sap.com/docs/CX_NG_SALES/ea5ff8b9460a43cb8765a3c07d3421fe/07af0b9875c94c139cf407f179dbe69e.html)

Commerce Integration API cung cấp các extension cho inbound/outbound và monitoring trong Backoffice. Cần xác nhận monitoring/retention được cấu hình và quyền phù hợp trong môi trường thực tế. [SAP Help – Integration API Architecture](https://help.sap.com/docs/SAP_COMMERCE_CLOUD_PUBLIC_CLOUD/bad9b0b66bac476f8a4a5c4a08e4ab6b/fdfe5d67b6ed44eeb583bfb0c928ac17.html)

Một HTTP success không thay thế kiểm tra unit/group/product scope. Một UI không thấy dữ liệu cũng chưa đủ để kết luận persistence thất bại nếu filter/quyền đang hạn chế.

### 11.6. Bước 6 — Kiểm thử dữ liệu bán và quyền

Đọc sales area, partner functions, material unit và store mapping. Kiểm tra user buyer chỉ có quyền theo requirement.

Dùng phép thử có cả kỳ vọng được phép và không được phép. Ví dụ BUY-A được mua cho UNIT-A; không được tự dùng unit của công ty không liên quan. Nếu giao diện cho chọn đối tượng ngoài scope, điều tra authorization/model, không sửa BP mapping bừa để che triệu chứng.

Không suy “buyer thấy product” nghĩa là customer có đúng payment terms hoặc payer. Các field đó cần kiểm tra ở order context.

### 11.7. Bước 7 — Chạy một giao dịch thử và đọc S/4

Trong sandbox được giao, tạo một order có external reference duy nhất. Ghi message/correlation và số đích, rồi so:

- Source user/unit.
- Sales area.
- Sold-to/ship-to/bill-to/payer.
- Contact reference nếu hỗ trợ.
- Material/variant.
- Quantity/UoM/pricing unit.
- Currency, price và value trong giả định test.
- Các reference phản hồi và status.

Chọn dữ liệu có thể phát hiện lỗi, ví dụ BP và customer khác số, ship-to/payer khác sold-to, BOX khác EA. Nếu tất cả dùng cùng một mã và 1 EA, mapping sai có thể không lộ.

### 11.8. Bước 8 — Thử update, replay và ngoại lệ

Sau baseline đạt, chạy các ca độc lập cần thiết: update tên/email, missing endpoint, replay, source ID collision, stale event và unit mismatch.

Không phát sinh thêm order kinh doanh khi chỉ muốn replay master. Nếu replay order, phải có test chống trùng cụ thể và đối chiếu số order đích.

Khi cần sửa mapping trên dữ liệu đã có giao dịch, giao data steward/solution owner đánh giá. Không đổi external ID của một target sang đối tác khác chỉ để xử lý message pending.

### 11.9. Bước 9 — Đối chiếu tập đối tượng, không chỉ tổng

So source eligible set với target mapping set:

1. Key nào expected.
2. Key nào missing.
3. Key nào dư/duplicate.
4. Key nào có entity nhưng thiếu relation/scope.
5. Key nào map sai ID type hoặc source namespace.
6. Field nào đúng identity nhưng sai nội dung.
7. Record nào đã đủ master nhưng chưa đủ quyền/catalog để dùng.

Đếm catalog Staged/Online riêng với business material. Đếm user riêng với person/contact. Không dùng một grand total record để chứng minh dữ liệu đầy đủ.

### 11.10. Bước 10 — Đóng bằng evidence

Một lỗi chỉ đóng khi có target readback và, khi mục tiêu cần, giao dịch đích đúng. Ghi trạng thái còn chờ nếu chưa có quyền hoặc phụ thuộc.

Mẫu kết luận:

> Account/contact/product đã có mapping đúng trong scope test. Quan hệ contact và quyền buyer được xác minh riêng. WEB-01 tạo một SO-01 đúng 3100/10/00, bốn vai trò đối tác, material và 2 BOX/24 EA, net 480.000 VND theo giả định. Chưa kiểm tra delivery, billing hoặc FI ngoài phạm vi.

Không ghi “tích hợp hoàn tất toàn bộ” từ một message master data thành công.

## 12. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Điều kiểm tra trước | Tránh xử lý sai |
|---|---|---|
| Account có tên đúng nhưng order sai khách | BP/customer ID type, external mapping, unit→sold-to | Không match lại bằng tên |
| Contact không nằm dưới account | Endpoint, relationship category/hướng/validity và message | Không tạo contact trùng bằng email |
| Buyer đăng nhập được nhưng sai phạm vi mua | Default unit, groups, branch và identity/provisioning | Không đổi payer thành user |
| Customer có BP nhưng không order được | Role và sales area đúng, blocks và data completeness | Không tạo BP mới chỉ để có sales data |
| Product có Backoffice nhưng không thấy storefront | Catalog/version, publication/sync, visibility/search | Không tạo SKU alias mới |
| Quantity order sai | Unit code, conversion, pricing unit và payload | Không sửa total tiền để bù |
| Hai account sau update tên | System ID, ID type, upsert/mapping | Không merge tự động theo tên |
| Message retry tạo thêm record | Key/business operation và idempotency thật | Không chỉ tăng timeout/retry |
| Field cũ ghi đè field mới | Ownership, event version/ordering, patch semantics | Không mặc định arrival time là mới nhất |
| Giá/tồn khác giữa kênh | Pricing/availability route, scope và thời điểm | Không kết luận product ID sai ngay |
| Source và target count khác | Entity type, filter, relationships, catalog instances | Không ép count tổng bằng nhau |
| External mapping có nhưng trỏ sai record | Mapping history, master decision và giao dịch liên quan | Không đổi target ID ngoài quy trình |

Mỗi ngoại lệ cần object/key, quan sát, expected, source/payload/target evidence, owner, hành động và tiêu chí readback. Tên nguyên nhân phải phản ánh evidence, không chỉ là phỏng đoán quen thuộc.

## 13. Bài tập tự thực hiện

Các bài dưới đây độc lập với nhau. Dùng dữ kiện CX-01 khi được nhắc; không coi các biến thể là những thay đổi đã chạy trên SAP. Viết lời giải trước khi đọc phần đáp án.

### Bài 1 — Định danh tổ chức và người

Trong CX-01:

- BP tổ chức sold-to: 0000100100.
- Customer sold-to: 0000500100.
- BP person: 0000200100.
- Commerce unit: UNIT-A.
- Commerce user: BUY-A.
- Sales Cloud account: ACC-A.
- Sales Cloud contact: CON-A.

Yêu cầu:

1. Nêu đối tượng nào là tổ chức, người liên hệ, người dùng kênh số và customer được dùng cho sold-to.
2. API order yêu cầu customer identifier cho sold-to. Có được gửi BP person hoặc UID BUY-A không?
3. Account và contact có thể cùng được tìm theo tên trên UI. Vì sao vẫn cần external mapping và technical ID?
4. Nếu BP/customer number khác nhau, có được bỏ leading zeros rồi coi chúng là cùng mã không?

### Bài 2 — Sales area và partner functions

Một bản sao test có account ACC-A đúng external ID, nhưng customer 0000500100 chỉ được duy trì cho sales area 3100/20/00. Store context của đơn vẫn là 3100/10/00.

Người dùng muốn đổi account mapping sang một customer khác có tên gần giống vì customer đó tạo order được. Đồng thời họ định gửi BUY-A vào payer vì BUY-A là người đang đặt.

Yêu cầu:

1. Nêu hai vấn đề khác nhau đang tồn tại.
2. Những dữ liệu nào cần kiểm tra ở source trước khi sửa?
3. Có nên đổi customer mapping chỉ để order chạy không?
4. Bốn vai trò đối tác expected của baseline CX-01 là gì?

### Bài 3 — Contact và quyền Commerce

BP person 0000200100 có contact relationship hợp lệ với hai tổ chức A và B. Sales Cloud hiển thị contact dưới cả hai account. Requirement chỉ cho người này mua cho A trên Commerce.

Yêu cầu:

1. Hai relationship có tự cấp quyền mua cho cả A và B không?
2. Cần kiểm tra gì ở BUY-A?
3. Có cần tạo thêm một BP person chỉ vì có hai account không?
4. Khi quyền mua cho A bị thu hồi, có bắt buộc xóa person/contact và lịch sử order không?

### Bài 4 — Product, catalog và đơn vị

Baseline CX-01 có material 000000000000700100, Commerce SKU-700100, 1 BOX = 12 EA và giá 240.000 VND/BOX. Buyer đặt 2 BOX.

Trong biến thể riêng:

- Product mới có ở b2bMain/Staged, chưa có instance Online đúng.
- Outbound mapping sau đó gửi quantity 2, UoM EA thay vì BOX.

Yêu cầu:

1. Tính quantity base và net expected của baseline.
2. Product xuất hiện trong Staged có chứng minh storefront bán được chưa?
3. Quantity base lỗi là bao nhiêu, chênh bao nhiêu so expected?
4. Nếu sửa quantity thành 24 nhưng giữ BOX, quantity base sẽ là bao nhiêu?
5. Những thành phần nào phải được sửa/đối chiếu cùng nhau?

### Bài 5 — Replay và namespace

Tại COM-Q đã có UNIT-A cho S4A/100/Customer/0000500100.

Hai thông điệp đến:

- M1: cùng key, cùng payload, gửi lại sau timeout.
- M2: S4B/200/Customer/0000500100, là công ty khác.

Yêu cầu:

1. M1 có nên tạo unit mới không? Cần evidence gì để kết luận không trùng?
2. M2 có được trỏ vào UNIT-A chỉ vì cùng số customer không?
3. Có thể dùng run ID làm business identity của unit không?
4. Nếu target đã ghi M1 nhưng response mất, bước kiểm tra trước retry là gì?

### Bài 6 — Cập nhật email và stale event

Baseline dùng UID BUY-A ổn định. Contact email được đổi ở source được duyệt; payload version 2 đến đích trước version 1 cũ.

Yêu cầu:

1. Email mới có tự đồng nghĩa người mới không?
2. Có nên tạo user mới và để user cũ active mặc định không?
3. Cần biết gì về ordering/version guard của flow?
4. Nếu package không tự chặn stale update, cần ghi và kiểm thử gì trong solution design?
5. Arrival time có luôn chứng minh dữ liệu mới hơn không?

### Bài 7 — Bằng chứng mapping hoàn tất

Một báo cáo chỉ ghi:

> “Ba message đều HTTP success; buyer đăng nhập được; order net 480.000 VND. Tích hợp account/contact/product đã hoàn tất.”

Yêu cầu:

1. Chỉ ra ít nhất sáu bằng chứng còn thiếu để bảo vệ kết luận baseline CX-01.
2. Nếu order có đúng net nhưng ship-to là sold-to, có đạt không?
3. Nếu không có quyền xem external ID mapping hoặc S/4 order, nên báo thế nào?
4. Các bước delivery, billing và FI có được coi đã hoàn tất từ báo cáo trên không?

## 14. Hướng dẫn tự đối chiếu

### Đáp án bài 1

ACC-A biểu diễn account tổ chức ở Sales Cloud. CON-A là contact nghiệp vụ; BP person 0000200100 là định danh người ở source. UNIT-A biểu diễn phạm vi đơn vị mua hàng theo model của ca; BUY-A là user được provision. Sold-to của order dùng customer 0000500100 theo contract interface của ca.

Không gửi person BP hoặc UID BUY-A vào field sold-to customer. Nếu một interface khác yêu cầu BP ID, phải dùng đúng ID type của interface đó, không đổi quy tắc chỉ vì tên field tương tự.

Tên hỗ trợ người dùng đọc, nhưng có thể thay đổi/trùng. Technical ID định danh entity tại target; external mapping nối đúng source namespace/object/ID. BP/customer link được cấu hình qua CVI, không được suy bằng cách xóa zeros.

### Đáp án bài 2

Hai vấn đề:

1. Customer chưa có dữ liệu bán cho sales area giao dịch 3100/10/00.
2. Người đặt bị nhầm với payer/customer chịu thanh toán.

Cần kiểm tra role FLCU01, sales area source, các code tổ chức, partner functions, filter và mapping store→backend/sales context. Dữ liệu FI của payer cũng cần đạt scope khi thực hiện các bước liên quan.

Không đổi identity mapping sang công ty khác chỉ vì tạo order được. Cần xử lý extension/scope đúng cho customer A theo quy trình.

Expected baseline:

| Vai trò | Customer |
|---|---|
| Sold-to | 0000500100 |
| Ship-to | 0000500200 |
| Bill-to | 0000500300 |
| Payer | 0000500300 |

BUY-A không thay payer. BP numbers tương ứng cần giữ trong mapping, nhưng field customer của ca dùng customer numbers.

### Đáp án bài 3

Relationship contact không tự cấp quyền Commerce cho cả hai tổ chức. Kiểm tra BUY-A: external link về đúng person, default unit, membership/groups, active state, branch restrictions và identity access theo requirement.

Không tự tạo person thứ hai để xử lý quyền. Nếu một hạn chế nền tảng cần nhiều user contexts, đó là thiết kế identity/channel riêng có mapping về cùng person, phải được solution owner xác nhận.

Thu hồi quyền mua không bắt buộc xóa person hoặc order history. Xử lý user/group/session theo identity design, quan hệ contact theo quyết định nghiệp vụ và giữ lịch sử theo quy trình.

### Đáp án bài 4

~~~text
Baseline:
  2 BOX × 12 EA/BOX = 24 EA
  2 BOX × 240.000 VND/BOX = 480.000 VND

Lỗi quantity2/UoM EA:
  2 EA
  Thiếu tương đương = 24 – 2 = 22 EA

Lỗi quantity24/UoM BOX:
  24 × 12 = 288 EA
  Vượt expected = 288 – 24 = 264 EA
~~~

Staged không chứng minh Online/storefront đã bán được. Cần kiểm tra đúng catalog/version, publish/sync, approval/visibility và các điều kiện sử dụng.

Sửa quantity và unit như một cặp, kiểm tra conversion và pricing unit/currency. Đọc material ID thực gửi và SO đích. Không chỉ sửa total tiền.

### Đáp án bài 5

M1 không nên tạo business unit mới theo requirement replay của ca. Cần tìm key/mapping và readback target, so technical/business identity, field values và count mới; response success một mình chưa đủ.

M2 thuộc namespace S4B/200, không được trỏ vào UNIT-A từ cùng số. Nếu requirement hợp nhất hai nguồn thật sự cùng pháp nhân, cần cross-reference được duyệt, không suy từ equality của ID.

Run ID định danh một lần xử lý, không phải identity unit. Trước retry M1, kiểm tra đích đã lưu đúng entity chưa, mapping/response và message state; sau đó mới chọn reprocess theo cơ chế được hỗ trợ.

### Đáp án bài 6

Đổi email không tạo người mới khi stable person ID không đổi. Không tự tạo user mới rồi để user cũ active.

Cần biết API/flow xử lý version/sequence, event time, patch/full replacement và no-op ra sao. Nếu không có guard chuẩn, solution design phải nêu cơ chế ordering, kiểm tra version hoặc reconcile/khôi phục theo owner, cùng test event cũ đến muộn.

Arrival time chỉ là thời điểm tiếp nhận; payload cũ có thể tới sau. Giữ cả source version/time và receive time.

### Đáp án bài 7

Các evidence còn thiếu gồm:

- BP↔customer mapping đúng ID type.
- Sales Cloud Account/Contact external IDs và target records.
- Contact relationship đúng account/hướng/validity.
- UNIT-A/BUY-A đúng default unit, group và quyền.
- Sales area và store/backend context.
- Sold-to/ship-to/bill-to/payer trên SO.
- Material ID, catalog/version và đơn vị/conversion.
- Quantity 2 BOX/24 EA và pricing basis.
- Correlation/external order reference và số order đích.
- Kiểm tra không có duplicate và trạng thái xử lý thực.
- Field ownership, version và scope của test.

Đúng net nhưng sai ship-to không đạt. Sai quantity và sai price có thể triệt tiêu làm total đúng, nên phải đọc từng thành phần.

Nếu thiếu quyền/evidence, báo “message đã tiếp nhận/thành công theo monitor; mapping và giao dịch đích chưa được xác minh đầy đủ” cùng owner/bằng chứng cần bổ sung. Không giả lập kết quả đã đọc.

Order creation không chứng minh delivery, PGI, billing hoặc FI đã hoàn tất. Các lớp này nằm ngoài kết luận baseline nếu chưa kiểm tra.

## 15. Mẫu hồ sơ và tiêu chí chấp nhận

### 15.1. Phiếu mapping một đối tượng

~~~text
MỤC TIÊU / CASE:
PHẠM VI B2B HOẶC B2C:
SYSTEM / TENANT / CLIENT / RELEASE:
PACKAGE / IFLOW / API / OPERATION:
SOURCE OF RECORD / FIELD OWNER:
CHIỀU / FILTER / INITIAL-DELTA:

SOURCE OBJECT:
SOURCE ID TYPE / ID NGUYÊN DẠNG:
SOURCE SCOPE:
TARGET OBJECT:
TARGET TECHNICAL ID:
TARGET BUSINESS/DISPLAY ID:
EXTERNAL MAPPING / BUSINESS SYSTEM:
CARDINALITY / VALIDITY / STATUS:

FIELD NGUỒN / FIELD ĐÍCH:
Ý NGHĨA:
TRANSFORM / CODE MAPPING:
NULL / OMITTED / UPDATE RULE:
CONFLICT / ORDERING RULE:

MESSAGE / CORRELATION / RUN:
SOURCE EVENT TIME / VERSION:
RECEIVE / PERSIST / READBACK TIME:
TARGET READBACK:
RELATIONSHIP / SCOPE READBACK:
DUPLICATE / MISSING / CONFLICT:
OWNER / HÀNH ĐỘNG / TIÊU CHÍ ĐÓNG:
~~~

Đối với relationship, ghi hai endpoint và category/validity. Đối với product Commerce, ghi catalog/version. Đối với sales arrangement, ghi đủ sales area. Đối với user, ghi unit/groups và identity scope được phép.

### 15.2. Phiếu kiểm tra giao dịch bán

~~~text
SOURCE CHANNEL / STORE / USER / UNIT:
EXTERNAL ORDER REFERENCE:
CORRELATION / MESSAGE:
TARGET S4 ORDER / ITEM:
SALES ORGANIZATION / CHANNEL / DIVISION:

SOLD-TO:
SHIP-TO / ADDRESS:
BILL-TO:
PAYER:
CONTACT REFERENCE NẾU HỖ TRỢ:

PRODUCT CODE / CATALOG / VERSION:
SOURCE MATERIAL / TARGET MATERIAL:
QUANTITY / UOM:
BASE QUANTITY / CONVERSION:
PRICING UNIT / PRICE / CURRENCY:
NET / TAX SCOPE / DISCOUNT SCOPE:
EXPECTED VS ACTUAL:

SỐ ORDER CHO CÙNG EXTERNAL REFERENCE:
RESPONSE / STATUS:
READBACK EVIDENCE:
NGOẠI LỆ:
PHẦN CHƯA KIỂM TRA:
~~~

Không ghi “S/4 order đúng” mà không có số đích thực và nội dung đã đọc. Trong bài hiện tại, tất cả kết quả vẫn là expected vì chưa chạy hệ thống.

### 15.3. Ma trận evidence chấp nhận

| Kết luận | Evidence cần có |
|---|---|
| Account map đúng | Source BP/customer và target Account, external ID type/system đúng |
| Customer ready cho sales context | Role, sales area và dữ liệu/blocks đúng scope |
| Contact map đúng | Stable person ID, contact target và relation hai đầu/validity |
| Buyer được cấp quyền đúng | User mapping, unit/group/active và identity process |
| Product map đúng | Material→product, catalog/version và unit/sales scope |
| Giá/availability đúng | Nguồn pricing/availability và context/time được đối chiếu riêng |
| Replay không tạo trùng | Target key set/readback và số entity tăng mới đúng expected |
| Update không mất dữ liệu | Owner fields/scope được giữ, entity không đổi ngoài ý định |
| Order map đúng | Partner/material/quantity/unit/value và reference trên S/4 |
| Có thể đóng lỗi | Kết quả đích và hồi quy phạm vi liên quan đạt, ngoại lệ còn lại nêu rõ |

Một bản mapping có entity đúng nhưng relation sai chưa đạt contact mapping. Một product đúng material nhưng sai Online catalog chưa đạt mục tiêu storefront. Một user đúng người nhưng sai unit/group chưa đạt quyền mua.

### 15.4. Cách viết kết luận ngắn và rõ giới hạn

Khi chỉ master data đạt:

> Phạm vi test đã đối chiếu account/contact/product theo source system và ID type. Sales area, contact relationship và product unit/catalog đã đọc lại đúng. Chưa kiểm tra giao dịch bán; chưa kết luận order integration đạt.

Khi baseline CX-01 đạt sau thực hành:

> WEB-01 đã tạo một sales order S/4 đúng customer roles, sales area 3100/10/00 và material nguồn. Quantity là 2 BOX, tương đương 24 EA, net 480.000 VND theo dữ kiện test. Account/contact/user mappings và replay master đã được đối chiếu; delivery/billing/FI chưa thuộc kết luận.

Khi còn thiếu evidence:

> Monitor cho thấy message đã xử lý, nhưng chưa xác minh được target relationship hoặc sales order trong phạm vi quyền hiện tại. Chuyển owner cung cấp readback theo key; chưa đóng phần mapping nghiệp vụ.

Ánh xạ tốt phải giải thích được đối tượng là ai, mã nào được dùng, phạm vi nào có hiệu lực và giao dịch đã sử dụng nó ra sao. Khi có sai lệch, giữ key và evidence để sửa đúng lớp dữ liệu, quan hệ hoặc quyền; không dùng tên giống nhau, tổng tiền đúng hoặc trạng thái message thành công để thay toàn bộ chuỗi kiểm chứng.
