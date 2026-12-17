# Partner determination cùng các vai trò sold-to, ship-to, bill-to và payer

Một khách hàng đặt mua, một chi nhánh nhận hàng, một trung tâm nhận hóa đơn và một đơn vị thanh toán tập trung có thể là bốn đối tượng khác nhau. Nếu hệ thống tự gán cả bốn vai trò cho cùng một mã khách hàng, đơn bán vẫn có thể có giá đúng nhưng giao sai nơi, gửi sai hóa đơn hoặc ghi công nợ sai đối tượng.

Bài hướng dẫn thiết kế và kiểm chứng **partner determination trong SAP S/4HANA Sales**. Người học cần đi từ quan hệ dữ liệu chủ tới partner có hiệu lực trên từng chứng từ, từng item, rồi đối chiếu logistics và FI khi các bước đó nằm trong scope. Đây là nội dung SAP Functional của chương Đơn bán và giá bán, nối master data, đơn hàng, giao hàng, billing và công nợ.

## 1. Kết quả cần đạt và phạm vi

### 1.1. Mục tiêu

Sau bài, người học có thể:

1. Giải thích sold-to, ship-to, bill-to và payer bằng trách nhiệm nghiệp vụ.
2. Phân biệt Business Partner role, customer account group, partner type và partner function.
3. Thiết kế các quan hệ partner theo sales area, chứng từ header và item.
4. Chốt partner nào bắt buộc, nguồn xác định, lựa chọn thay thế và quyền thay đổi.
5. Phân biệt đổi mã partner với đổi địa chỉ của cùng partner.
6. Đọc partner có hiệu lực của từng item khi có kế thừa header.
7. Kiểm partner qua quotation/order/delivery/billing và accounting theo scope.
8. Phân loại lỗi master, procedure, copy, địa chỉ, interface và report.

### 1.2. Mô hình của bài

Bài dùng SAP S/4HANA Sales với customer master theo mô hình Business Partner. Không dùng partner processing của SAP CRM/Sales Cloud hoặc các quy tắc của SAP Business One thay cho cấu hình SD.

App, transaction, configuration activities và tính năng mở rộng phụ thuộc deployment/release. Bài dùng đặc tả chức năng; người thực hành map sang môi trường được giao, không tự giả định mọi cloud/private/on-premise có cùng quyền tùy chỉnh.

Không có PRACTICE_CONTEXT riêng được cung cấp. Tình huống **PD203** là dữ liệu giả lập tự chứa. Các mã, số tiền và quan hệ trong bài không đại diện khách hàng thật.

### 1.3. Phiếu đầu vào

~~~text
Product/deployment/release:
Company và sales area:
Customer/BP number mapping:
Customer account groups và partner-function eligibility:
BP roles/sales/company-code extensions:
Partner procedures ở master/header/item/delivery/billing:
Nguồn xác định và default-selection rules:
Mandatory/changeability/cardinality requirements:
Header-item inheritance/override policy:
Create-with-reference/copy rules:
Address model và multiple-address capability:
Output recipient determination:
Billing/FI/credit scope:
External interface partner mappings:
Roles, approvals và evidence:
~~~

Nếu một mục chưa được xác nhận, ghi assumption hoặc BLOCKED cho bước phụ thuộc. Không tạo partner tùy ý để vượt một lỗi master và coi đó là kết quả thiết kế.

## 2. Bốn chức năng cần tách

| Partner function | Câu hỏi nghiệp vụ | Điều không được suy ra |
|---|---|---|
| Sold-to party | Ai đặt hàng và là đối tượng thương mại của đơn bán? | Chính họ luôn nhận hàng, nhận hóa đơn và trả tiền |
| Ship-to party | Hàng được giao cho bên nhận nào? | Đây là debtor trong FI hoặc người thanh toán |
| Bill-to party | Hóa đơn được lập/gửi tới bên nhận nào theo quy trình? | Đây luôn là tài khoản công nợ |
| Payer | Bên nào chịu trách nhiệm thanh toán theo thiết kế giao dịch? | Tiền thực tế đã được nhận hoặc bank statement luôn mang cùng tên |

SAP cho phép cùng một partner đảm nhiệm nhiều functions; trường hợp đơn giản một customer có thể là cả sold-to, ship-to, bill-to và payer. Tách function không bắt buộc tạo bốn mã master khác nhau, nhưng mỗi function vẫn có ý nghĩa riêng. [Partner Type and Partner Function — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/0871bd534f22b44ce10000000a174cb4.html).

### 2.1. Sold-to: đặt hàng và điều kiện thương mại

Sold-to là điểm bắt đầu thường gặp khi tạo sales order. Từ customer/sales-area data và quan hệ của sold-to, hệ thống có thể đề xuất các partners và business data theo procedure.

Sold-to không phải tên người dùng sales đang nhập chứng từ. Người mua/contact của khách có thể là một contact person riêng; không thay contact vào sold-to field chỉ vì họ gửi email đặt hàng.

### 2.2. Ship-to: người nhận và địa điểm giao

Ship-to xác định bên nhận hàng. Địa chỉ, thông tin logistics và các dữ liệu được dùng cho shipping cần được kiểm cùng partner ID.

Một ship-to có thể có unloading point hoặc receiving information theo master/process. Không nhầm unloading point của customer với shipping point của bên bán. Chúng là các object khác nhau.

Đúng ship-to ID nhưng sai address usage hoặc địa chỉ cũ vẫn có thể làm delivery sai. Đúng địa chỉ text nhưng sai ship-to ID cũng có thể làm mất các controls/dữ liệu liên quan.

### 2.3. Bill-to: nhận hóa đơn, không tự là debtor

Bill-to dùng cho thông tin bên nhận hóa đơn trong quy trình billing. Kênh gửi, email, output recipient hoặc e-invoice recipient còn phụ thuộc output/localization settings.

SAP mô tả bill-to nhận invoice, payer thanh toán và ship-to nhận sản phẩm; các partners có thể được hiển thị ở header và item của billing document. [Functional Details: Manage Billing Documents — Version 2 — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US&q=Change+Billing+documents).

Không chỉ sửa email trên output form để chữa bill-to sai trên chứng từ. Cũng không đổi payer thành bill-to chỉ để hóa đơn in đúng tên người nhận.

### 2.4. Payer: thanh toán và công nợ trong đúng thiết kế

Payer có vai trò tài chính. Trong ca chuẩn FI-AR của bài, payer là customer account được ghi receivable khi billing chuyển thành công sang accounting.

Tuy nhiên, dự án có thể có head-office/branch, alternative payer hoặc các thiết kế FI khác. Phải đọc actual accounting và cấu hình tương ứng trước khi quy đồng payer với mọi khóa thu tiền/dunning/credit.

Tên người chuyển tiền trên bank statement không tự thay payer đã được ghi nhận trên billing/FI. Incoming payment và clearing cần quy trình đối chiếu riêng.

### 2.5. Một identity nhiều roles, nhiều identities một quy trình

Ví dụ một customer nhỏ tự mua, tự nhận, tự nhận invoice, tự trả: cùng mã có thể xuất hiện ở bốn functions. Ví dụ tập đoàn: HQ đặt, hai chi nhánh nhận, shared-service center nhận invoice, treasury trả.

Cả hai mô hình đều có thể hợp lệ. Sai lệch là actual không đúng quan hệ đã được chốt, không phải cứ bốn codes khác nhau mới đúng hoặc cứ một code mới đơn giản đúng.

## 3. Các khái niệm cấu hình không được trộn

### 3.1. Bảng phân biệt

| Khái niệm | Quyết định điều gì? | Không thay thế |
|---|---|---|
| BP category | Person/organization/group theo mô hình BP | Chức năng sold-to hay payer của một order |
| BP grouping | Nhóm/number assignment trong BP theo thiết kế | Partner-function procedure của sales document |
| BP role | Tập dữ liệu/vai trò ứng dụng như Customer FI/Sales | Partner function trên chứng từ |
| Customer account group | Phân loại/control customer master, field/number/partner eligibility theo scope | Sales-area relationship cụ thể giữa hai customers |
| Partner type | Loại đối tượng được dùng, ví dụ Customer, Supplier, Personnel, Contact Person | Partner function cụ thể |
| Partner function | Nhiệm vụ trong business transaction | User role được phép sửa chứng từ |
| Partner determination procedure | Các functions và controls xác định tại một object level | Master relationship data thực tế |
| Customer relationship/assignment | Mã nào được gán function nào cho customer/sales area | Procedure của mọi document type |

Trong S/4HANA, các BP roles thường dùng là **FLCU00 cho Customer Financial Accounting/company-code data** và **FLCU01 cho Customer Sales/sales-area data**. Chỉ có tên/địa chỉ BP chưa đủ để dùng mọi nghiệp vụ Sales và FI. [Appropriate Role Is Not Maintained — SAP KBA 2736246](https://userapps.support.sap.com/sap/support/knowledge/en/2736246).

Không yêu cầu mọi ship-to phải có toàn bộ FI fields như payer. Mức dữ liệu cần có phụ thuộc functions, account group và các processes mà customer thực sự tham gia.

### 3.2. Partner type và function

Bốn functions chính của bài thuộc partner type Customer. Forwarding agent có thể thuộc type Supplier; sales employee hoặc contact person dùng type khác theo hệ thống.

Một function có description “người liên hệ thanh toán” chưa chắc là payer. Nếu tạo function riêng cho contact, nó không tự tác động AR như payer chuẩn.

Không tạo function custom cho một đối tượng chỉ vì muốn hiển thị thêm tên trên form mà chưa xác định source/type/cardinality/downstream use.

### 3.3. Mã nội bộ và mã hiển thị theo ngôn ngữ

Các functions chuẩn thường gặp:

| Chức năng | Internal key dùng trong API được trích dẫn | English display thường gặp |
|---|---|---|
| Sold-to | AG | SP |
| Ship-to | WE | SH |
| Bill-to | RE | BP |
| Payer | RG | PY |

SAP API documentation nêu rõ phải dùng abbreviation mà API yêu cầu; UI có thể hiển thị mã phụ thuộc ngôn ngữ. Không truyền “SH” vào field đòi internal “WE” chỉ vì UI tiếng Anh đang hiển thị SH. [Partner — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/89d75897601d428b8c4bf89b3fd49610.html).

Chữ **BP** trong cột English display có thể chỉ bill-to; chữ BP khi nói về master là Business Partner. Khi viết mapping, luôn kèm full function name và code system để tránh hiểu nhầm.

### 3.4. Account group eligibility khác quan hệ được phép

Một payer master có account group phù hợp là điều kiện về loại master. Nó chưa chứng minh được chọn làm payer cho mọi sold-to hoặc mọi sales area.

Cần kiểm hai lớp:

~~~text
Customer X có được dùng cho function payer theo master/config không?
Customer X có thuộc quan hệ/scope được phép của sold-to và giao dịch này không?
~~~

Nếu rule của tenant cho chọn partner ngoài relationship list, requirement hạn chế quan hệ phải có control được thiết kế. Không giả định procedure tiêu chuẩn tự kiểm toàn bộ chính sách authorization thương mại.

## 4. Case PD203: tổ chức và dữ liệu chủ

### 4.1. Phạm vi chung

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company | C203 |
| Sales organization/distribution channel/division | S203/D20/V20 |
| Sales area | S203/D20/V20 |
| Order | SO203 |
| Materials | MAT203A, MAT203B |
| Currency/UoM | VND/EA |
| Price unit | 1 EA |
| Thuế/FX/freight/discount | Không xét trong main amounts |
| Goods issue/billing/FI/payment | Chưa thực hiện tại main order checkpoint |

Mỗi master trong ca đã có extensions/validity phù hợp functions được giao. Không có one-time customer, head-office/branch posting exception hoặc intercompany trong main.

### 4.2. Các partner identities

| Mã | Vai trò nghiệp vụ của fixture |
|---|---|
| ST-HQ203 | Trụ sở đặt hàng, sold-to |
| SH-N203 | Bên nhận hàng N, ship-to mặc định |
| SH-S203 | Bên nhận hàng S, ship-to thay thế được phép |
| BT-SSC203 | Trung tâm dịch vụ nhận hóa đơn |
| PY-TRE203 | Đơn vị thanh toán tập trung, payer mặc định |
| PY-ALT203 | Payer thay thế trong clone, chỉ dùng khi đủ thẩm quyền và master |
| UNREL203 | Customer không có quan hệ được phép cho SO203 trong fixture |

Các chữ N/S là nhãn phân biệt hai điểm nhận, không phải yêu cầu địa lý hoặc tax jurisdiction thật. Mỗi partner có address ID/snapshot được xác nhận trong lab.

### 4.3. Quan hệ master của ST-HQ203 trong sales area

| Function | Candidate(s) của fixture | Default hoặc rule |
|---|---|---|
| Sold-to | ST-HQ203 | Chính customer này |
| Ship-to | SH-N203, SH-S203 | SH-N203 mặc định |
| Bill-to | BT-SSC203 | Một giá trị hợp lệ của main |
| Payer | PY-TRE203 | Mặc định của main |
| Contact nếu có | Chưa xét | Extension riêng |

PY-ALT203 không tự được chọn vì trùng tên công ty. Clone dùng payer thay thế phải có relation/validation và authorization đã được xác nhận trước.

### 4.4. Order items và partner có hiệu lực

| Item | Material | Quantity | Unit net | Net value | Ship-to có hiệu lực |
|---|---|---:|---:|---:|---|
| 10 | MAT203A | 60 EA | 1.000.000 | 60.000.000 | SH-N203, kế thừa header |
| 20 | MAT203B | 40 EA | 500.000 | 20.000.000 | SH-S203, item override |
| Tổng | | 100 EA | | 80.000.000 | Hai nơi nhận theo items |

Header partners của SO203:

~~~text
Sold-to: ST-HQ203.
Ship-to: SH-N203.
Bill-to: BT-SSC203.
Payer: PY-TRE203.
~~~

Main fixture đã xác nhận item-level ship-to được hỗ trợ và cho phép override item20. Bill-to và payer của cả hai items vẫn là BT-SSC203/PY-TRE203 theo kế thừa header.

Đừng đọc header SH-N203 rồi kết luận cả100 EA giao N. Partner có hiệu lực item20 là SH-S203.

### 4.5. Controls của fixture

- Bốn functions cần có tại header trước khi coi order hoàn chỉnh theo ca.
- Sold-to không được đổi tự do sau khi order đã tạo theo policy của lab.
- Ship-to được chọn trong scope quan hệ/địa chỉ được phép.
- Item ship-to override được bật cho item categories trong ca.
- Bill-to/payer changes chỉ qua roles và quy trình đã thiết kế.
- UNREL203 không được dùng trong ca hợp lệ.
- Main order chưa có receivable hoặc payment chỉ từ save order.
- Logistics/billing/FI extensions kiểm riêng với source–target readback.

Đây là requirements của PD203, không phải khẳng định mọi standard SAP procedure tự enforce tất cả.

### 4.6. Roles học tập

| Role | Trách nhiệm |
|---|---|
| SALES203 | Tạo/đọc order và lựa chọn partner trong quyền |
| MD203 | Customer/BP relations, addresses, extensions và validity |
| SD203 | Procedures, assignments, copy và item/header behavior |
| LOG203 | Địa chỉ/recipient logistics và delivery extension |
| BILL203 | Billing partners/output/split extension |
| FI203 | Payer/AR/payment/credit-related verification |
| INT203 | External partner mapping và target readback |
| AUD203 | Đối chiếu evidence và báo cáo |

Role là nhãn nhiệm vụ trong bài, không phải tên business catalog/authorization object. Khi thực hành phải dùng account đại diện đúng role thay cho một admin làm mọi bước.

## 5. Thiết kế và kiểm dữ liệu chủ

### 5.1. Bắt đầu từ quan hệ nghiệp vụ

MD203 cần nhận câu trả lời rõ:

~~~text
Ai đặt mua?
Ai được nhận hàng, có nhiều điểm nhận không?
Ai nhận invoice?
Ai chịu thanh toán?
Quan hệ áp dụng trong sales area nào?
Partner nào là default?
Khi nào user được chọn partner khác?
Ai duyệt thay đổi?
Địa chỉ có validity hoặc address usage nào?
Các extensions cần cho sales/billing/FI là gì?
~~~

Không dùng organizational chart để tự suy mọi chi nhánh đều là ship-to hợp lệ. Không dùng cùng tên tập đoàn để tự cho một customer làm payer của customer khác.

### 5.2. Các tầng dữ liệu cần đọc

| Tầng | Kiểm trong PD203 |
|---|---|
| BP/general | Identity, tên, địa chỉ, communication và trạng thái phù hợp |
| Customer sales area | S203/D20/V20, partner functions và business data liên quan |
| Customer company code | PY-TRE203 đủ dữ liệu FI cho C203 trong billing/FI extension |
| Account-group/function controls | Loại customer được dùng cho functions tương ứng |
| Address data | ID/usage/validity và dữ liệu áp dụng |
| Relationships/alternatives | SH-N203/SH-S203 và default đúng |
| Blocking/validity | Không bị block ngoài expected của ca |
| ID mapping | BP/customer/external IDs nối đúng |

Không giả định BP number luôn bằng customer number. Nếu CVI/number assignment của môi trường tạo hai số khác nhau, mapping cần giữ đúng cả hai.

### 5.3. Sales area là một phần của context

Quan hệ ST-HQ203→BT-SSC203 trong S203/D20/V20 không tự chứng minh quan hệ giống hệt ở sales area khác.

Clone AREA203 dùng cùng sold-to nhưng sales organization/channel khác. Expected phải lấy master/procedure đúng context. Nếu quan hệ thiếu, không copy partner từ order cũ ở sales area khác mà bỏ validation.

Các cơ chế common distribution channel/division hoặc master reuse nếu được bật cần được ghi trong scope. Bài không giả định có hay không các cơ chế đó để suy dữ liệu từ một màn hình.

### 5.4. Nhiều ship-to trong master

Trong master có hai candidate SH-N203 và SH-S203, điều đó không nghĩa một item cùng lúc được giao cho cả hai. Khi tạo order, hệ thống cần default/selection và mỗi item có effective recipient rõ.

Nếu business muốn split một quantity giữa hai ship-tos, cần cấu trúc order/items phù hợp và supported process. Không thêm hai header ship-to rows rồi mặc định60/40 phân bổ theo thứ tự rows.

### 5.5. Đủ dữ liệu theo function

Ship-to cần dữ liệu phục vụ shipping trong scope. Payer cần dữ liệu cho FI/company code khi billing transfer theo quy trình.

SAP customer-master documentation nêu customer cần sales-area data để xử lý sales activities và payer cần company-code/FI view để billing theo scope mô tả. Điều này giúp tách “BP tồn tại” khỏi “partner sẵn cho nghiệp vụ”. [Customers: Creating a Customer (Sold-To Party) Master Record — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/eda80453348d2851e10000000a44538d.html).

Đừng thêm mọi role/extension cho mọi customer để vượt lỗi. Chọn dữ liệu cần cho chức năng và kiểm message cụ thể tại bước đang chạy.

### 5.6. Data ownership và ngày hiệu lực

Mỗi relation/address/master change cần owner và effective-date rule:

- Default mới áp dụng cho documents mới từ khi nào?
- Quote/order đang mở có được đổi không?
- Existing delivery/billing giữ dữ liệu gì?
- Interface replication đi theo chiều nào?
- Có phải revalidate/reapprove/re-output không?
- Historical report lấy current master hay document snapshot?

Một master change hôm nay không tự chứng minh order tuần trước sai. Ngược lại, source document cũ không tự cấp quyền dùng địa chỉ hết hiệu lực cho một delivery mới nếu validation yêu cầu địa chỉ hợp lệ.

## 6. Partner determination procedure và assignment

### 6.1. Procedure là tập rules tại một object level

Procedure xác định functions được dùng, functions cần có và các controls/source có liên quan. Quan hệ master cung cấp những mã partners thực tế.

Hai phần cần cùng đúng:

~~~text
Procedure yêu cầu payer.
Master/context phải cung cấp hoặc cho phép xác định PY-TRE203.
Document phải lưu/effective payer đúng.
~~~

Có procedure nhưng master thiếu relation có thể làm thiếu proposal. Master relation đúng nhưng document type gắn procedure sai cũng có thể làm target thiếu function.

### 6.2. Assignment keys thường gặp

| Partner object | Key assignment cần kiểm theo scope |
|---|---|
| Customer master | Account group |
| Sales document header | Sales document type |
| Sales document item | Sales item category |
| Delivery header | Delivery type |
| Billing header | Billing type |
| Billing item | Billing type |

SAP Learning mô tả các levels và assignment keys này. Đừng sửa procedure customer master rồi cho rằng order/delivery/billing sẽ dùng mọi controls giống nhau. [Configuring Partner Functions and a Partner Determination Procedure — SAP Learning](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-partner-functions-and-a-partner-determination-procedure_b9d77500-5034-440e-86bb-883b1961fc51).

Tools và khả năng đổi assignments khác theo deployment. Dùng configuration activity/IMG được tenant hỗ trợ; không sửa bảng trực tiếp hoặc tự tạo procedure mới chỉ vì tên chuẩn không giống nhãn trong bài.

### 6.3. Functional matrix trước cấu hình

| Object level | Function | Required của PD203 | Source/selection | Change policy |
|---|---|---|---|---|
| Customer master của sold-to | Sold-to | Có | ST-HQ203 | Theo master governance |
| Customer master của sold-to | Ship-to | Có, có alternatives | N/S, default N | MD203 quản lý relation |
| Customer master của sold-to | Bill-to | Có | BT-SSC203 | MD203/FI owner |
| Customer master của sold-to | Payer | Có | PY-TRE203 | MD203/FI owner |
| Order header | Bốn functions | Có trước complete checkpoint | Theo master hoặc source copy policy | Role/process được chốt |
| Order item | Ship-to | Effective required | Inherit header hoặc override item20 | Cho phép trong scope |
| Order item | Bill-to/payer | Effective required | Inherit header trong main | Không override trong main |
| Delivery/billing | Theo extension | Chốt riêng | Source transfer/procedure tương ứng | Theo object/capability |

Đây là thiết kế có ngữ nghĩa, không là file import. “Effective required” ở item không luôn đòi physical partner row riêng cho mọi item nếu hệ thống dùng kế thừa header.

### 6.4. Mandatory, changeability và cardinality

Cần tách ba câu:

1. Function có bắt buộc phải xác định không?
2. Có được thay sau determination không và ở object level nào?
3. Được duy trì/chọn bao nhiêu candidates hoặc effective partners?

Một function bắt buộc vẫn có thể cho phép chọn partner thay thế hợp lệ. Một function không cho sửa trong document vẫn cần đúng source/default. Nhiều candidate trong master không nghĩa nhiều effective payers trong một billing header.

SAP quy định attributes không áp dụng đồng nhất ở mọi level; ví dụ changeability không được cấu hình cho billing documents như cho sales orders trong tài liệu được dẫn. Phải đọc help của activity đang dùng thay vì tìm cùng checkbox ở mọi nơi. [Partner Control in Master Records and Documents — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/0b71bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=latest).

### 6.5. Thiếu function bắt buộc

Clone MISSING-PAYER203 bỏ payer relation/data cần thiết. Expected requirement: không coi order sẵn cho processing/billing khi payer chưa xác định hợp lệ.

Actual có thể là error, incompleteness hoặc trạng thái chặn tại bước thiết kế. Cần chốt consequence trong tenant và kiểm save/complete/follow-on riêng; không tự viết rằng mọi missing partner luôn chặn save.

Nếu user điền ST-HQ203 vào payer chỉ để hết lỗi nhưng financial arrangement là PY-TRE203, data đủ hình thức vẫn FAIL nghiệp vụ.

### 6.6. Nguồn xác định

Thông thường document có thể đề xuất partners từ sold-to master. Procedure cũng có thể dùng partner khác làm nguồn cho một function phù hợp, và documents được tạo with reference có dữ liệu từ predecessor/copy rules.

SAP nêu source control cho phép tìm partner từ nguồn khác sold-to; ví dụ forwarding agent theo ship-to. Cần chốt dependency và thứ tự determination nếu dùng nguồn phụ thuộc. [Partner Determination Procedure — SAP Help](https://help.sap.com/docs/SAP_ERP_SPV/a428aae377ba4a1199c3ecc8b7f5f33d/0e71bd534f22b44ce10000000a174cb4.html).

Không mặc định payer luôn lấy từ ship-to hoặc luôn lấy từ bill-to. PD203 dùng payer của quan hệ sold-to trong main; một source khác phải có spec/test riêng.

### 6.7. Thứ tự và vòng phụ thuộc

Nếu custom function ZCONTACT lấy từ bill-to, bill-to cần được xác định trước theo rule được hỗ trợ. Nếu hai functions lấy nguồn lẫn nhau, thiết kế phải tránh vòng không có điểm bắt đầu.

Bài không yêu cầu tạo ZCONTACT; ví dụ cho thấy source field là một decision có dependency. Chọn source chỉ vì thấy tên partner phù hợp trên màn hình không đủ.

### 6.8. Runbook cấu hình

1. Chốt matrix functions/object levels.
2. Đối chiếu standard function types và account-group eligibility.
3. Kiểm customer master procedure/assignment.
4. Kiểm master relations trong đúng sales area.
5. Kiểm order header procedure theo document type.
6. Kiểm item procedure theo item category nếu dùng override.
7. Chốt mandatory/changeability/source/cardinality controls theo capability.
8. Chốt create-with-reference/copy behavior.
9. Chốt delivery/billing procedures cho extension.
10. Tạo fixture và đọc proposals sau save bằng role thực tế.
11. Test ca thiếu/sai/alternative/multi-item.
12. Ghi actual partner IDs/addresses và effective item values.

Không thay cả source master và procedure trong cùng một test rồi bỏ baseline. Cần biết phần thay đổi nào tạo ra actual mới.

## 7. Tạo order và lựa chọn partner

### 7.1. Main SO203

SALES203 chọn sales area S203/D20/V20 và sold-to ST-HQ203. Expected proposal:

~~~text
Sold-to ST-HQ203.
Default ship-to SH-N203.
Bill-to BT-SSC203.
Payer PY-TRE203.
~~~

SALES203 thêm item10 60 EA và item20 40 EA. Sau đó thay effective ship-to item20 thành SH-S203 theo quyền/configuration của fixture.

Kiểm lại header không bị đổi thành SH-S203 cho mọi items và item10 vẫn effective SH-N203. Save rồi mở lại để xác nhận data persisted, không chỉ proposal trước commit.

### 7.2. Lựa chọn khi có nhiều candidates

Nếu UI/API yêu cầu chọn ship-to vì có nhiều values, người dùng phải chọn theo customer instruction/đơn hàng được xác nhận. Không chọn row đầu chỉ vì muốn tạo nhanh.

Default N giúp giảm thao tác; nó không chứng minh mọi nhu cầu đều giao N. Một pop-up selection không phải lỗi nếu thiết kế yêu cầu người dùng xác nhận.

Nếu requirement là luôn default N nhưng actual chọn S, kiểm master default flag/rules và source context. Không xóa S khỏi master nếu business còn cần ship-to đó.

### 7.3. Header và item effective partners

Bảng readback của main:

| Level/item | Sold-to | Ship-to | Bill-to | Payer |
|---|---|---|---|---|
| Header | ST-HQ203 | SH-N203 | BT-SSC203 | PY-TRE203 |
| Item10 effective | ST-HQ203 | SH-N203 | BT-SSC203 | PY-TRE203 |
| Item20 effective | ST-HQ203 | SH-S203 | BT-SSC203 | PY-TRE203 |

Không yêu cầu mọi field ở item table phải lưu lặp header. Hệ thống/report có thể chỉ lưu/show exceptions. Thiếu item-specific payer row không có nghĩa item không có payer; cần resolve inheritance theo supported data semantics.

### 7.4. Thay header ship-to sau item override

Clone HEADER-CHANGE203 đổi header SH-N203 thành một ship-to hợp lệ khác theo process. Trước test phải chốt item nào kế thừa, item nào explicit override và action có propagate/reset/reconfirm thế nào.

Không khẳng định mọi item overrides luôn giữ hoặc luôn bị reset. Actual expected cần đúng configuration/capability và user action.

Evidence:

~~~text
Header trước/sau.
Item10 effective trước/sau.
Item20 override trước/sau.
Related address/business data trước/sau.
Messages/confirmations và change history.
Delivery documents đã có hay chưa.
~~~

### 7.5. Partner được phép thay không đồng nghĩa mọi value đều được phép

Editable field chỉ chứng minh capability sửa. Role authorization, master validity, business relationship và policy còn cần kiểm.

Clone UNRELATED203 cố dùng UNREL203 làm payer hoặc ship-to. Requirement của fixture là không chấp nhận partner ngoài scope đã được phê duyệt. Nếu SAP configuration chỉ cảnh báo hoặc cho chọn customer bất kỳ, đó là gap cần control/design được hỗ trợ; không đánh PASS vì field đã có một mã.

### 7.6. Thay sold-to cần quy trình riêng

Đổi sold-to có thể ảnh hưởng toàn bộ partner set, pricing, terms và business context. Không xử lý như sửa một label.

Trong main, không đổi sold-to sau create. Clone khác chỉ chạy khi capability/policy cho phép và đã chốt redetermination/data retention. Nếu không, dùng supported cancel/recreate/change process với references và history phù hợp.

Không đổi sold-to để né một credit/master block mà vẫn giữ offer/conditions của customer cũ.

## 8. Tạo với reference và nguồn partner

### 8.1. Current master không tự thay predecessor

Clone COPY203:

~~~text
Quotation QT203 đã lưu:
  Sold-to ST-HQ203.
  Ship-to SH-N203.
  Bill-to BT-SSC203.
  Payer PY-TRE203.

Sau đó master default ship-to đổi thành SH-S203.
Tạo sales order với reference QT203.
Policy clone: giữ source quote partner/address
trong scope copy đã được duyệt; revalidate theo controls.
~~~

Expected clone là order ship-to SH-N203, không tự đổi S chỉ vì current master default mới. Đây là lựa chọn của clone, không là khẳng định mọi copy operation luôn giữ toàn bộ partners/addresses.

### 8.2. Direct creation khác copy

Clone DIRECT203 tạo mới sau master change, không reference QT203. Expected default theo fixture mới là SH-S203.

Nếu COPY203 và DIRECT203 cho values khác nhau, cần giải thích bằng source/copy policy. Không kết luận một case sai chỉ vì hai orders cùng sold-to nhưng partners khác.

### 8.3. Data transfer và partner procedure phải cùng khớp

Khi target thiếu payer dù quote có PY-TRE203, kiểm:

1. Target type và procedure có function tương ứng không.
2. Copy/data-transfer behavior có giữ hoặc determine lại partner không.
3. Source object/item có partner thật hay chỉ output text.
4. Partner master/eligibility/context có hợp lệ không.
5. Có manual change/enhancement/API override không.
6. Actual target sau save có khác proposal trước save không.

Không sửa quotation PDF hoặc bổ sung note payer để thay partner field bị thiếu trên order.

### 8.4. Downstream documents là bản kiểm mới

Order partners đúng là điều kiện đầu vào, chưa chứng minh delivery/billing đúng. Các procedures và transfer rules ở downstream object có thể khác.

Khi order được đổi sau delivery/billing đã tạo, phải đọc từng chứng từ actual. Không mặc định document flow tự cập nhật mọi partner cũ theo current order.

## 9. Partner identity khác địa chỉ

### 9.1. Ba trường hợp khác nhau

| Trường hợp | Identity | Câu hỏi phải kiểm |
|---|---|---|
| Chọn SH-S203 thay SH-N203 | Hai customer/partner records khác nhau | Relation, eligibility, address và business data có đúng không? |
| Chọn địa chỉ khác của SH-N203 | Cùng partner, address reference khác | Address usage/validity và dependent data có đúng không? |
| Sửa địa chỉ riêng trên document | Cùng partner nhưng document address override | Có được phép, audit và downstream/output dùng giá trị nào? |

Đừng tạo một customer mới cho mỗi lần sửa lỗi chính tả địa chỉ. Cũng đừng gom hai legal/customer identities khác nhau thành một BP chỉ vì cùng địa chỉ hoặc cùng tập đoàn.

### 9.2. Baseline address của PD203

| Partner | Address label | Dùng trong main |
|---|---|---|
| ST-HQ203 | ADDR-HQ203 | Thông tin bên đặt |
| SH-N203 | ADDR-N203 | Giao item10 |
| SH-S203 | ADDR-S203 | Giao item20 |
| BT-SSC203 | ADDR-BT203 | Bên nhận invoice |
| PY-TRE203 | ADDR-PY203 | Dữ liệu payer theo scope |

Labels là nhãn giả lập, không phải mã address UUID chuẩn. Trong test thật, giữ address number/UUID/snapshot theo mô hình của hệ thống.

Không suy bill-to và payer dùng cùng địa chỉ. Không lấy address của ST-HQ203 thay ADDR-BT203 chỉ vì invoice có cùng sold-to ở header.

### 9.3. Multiple address handling là capability có điều kiện

SAP Business Partner có thể duy trì nhiều addresses; SD documents sử dụng multiple addresses/address-dependent data cần enablement và master preparation theo deployment. Một BP có nhiều addresses trong master không tự chứng minh order đang chọn đúng usage hoặc API hỗ trợ mọi field.

Tài liệu SAP về multiple-address handling mô tả các bước activation và dữ liệu cần chuẩn bị; chức năng activation được nêu là không thể tắt lại trong scope tài liệu. Vì vậy, đây là quyết định triển khai, không là bước bật thử để hoàn thành PD203. [Multiple Address Handling in SD Documents Using SAP Business Partner — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/9494ae375ef74a2a962388b96a086393.html).

Main PD203 có hai ship-to identities và addresses đã hợp lệ; không yêu cầu kích hoạt multiple-address capability mới.

### 9.4. Address selection và validity

Clone ADDR203 độc lập dùng một ship-to có hai địa chỉ:

~~~text
SH-M203, cùng customer identity.
ADDR-M1: delivery usage, valid cho ngày xử lý của clone.
ADDR-M2: chỉ billing usage hoặc hết hiệu lực theo dữ kiện clone.
Requirement: chọn đúng delivery address hợp lệ.
~~~

Cần kiểm partner ID, address reference, usage, relevant date và actual address trên document. Không chỉ so description của address.

SAP mô tả address determination theo settings của partner procedure/function và BP address usages; chức năng này có phạm vi hỗ trợ, trong đó payer không dùng cùng cơ chế multiple-address determination như các customer functions khác được nêu. [Address Determination in SD Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/3ca897ae1c384861ab8df820af8859e4.html).

Không copy address-UUID logic của ship-to sang payer mà không kiểm API/configuration help. UI có field địa chỉ payer không đủ để suy mọi address usage feature đều áp dụng.

### 9.5. Address-dependent business data

Khi chọn address khác, có thể có dữ liệu phụ thuộc địa chỉ được determine/propagate trong supported feature. Cần chốt fields nào trong scope và đọc actual trước/sau.

Không đổi ship-to address rồi mặc định pricing, tax, delivery route hoặc conditions đều giữ nguyên đúng. Cũng không khẳng định tất cả đều tự tính lại; phụ thuộc configuration, action và business data.

Nếu thay address làm required tax/logistics checks khác, owner tương ứng xác nhận expected. Bài không đưa tax-rate/legal conclusions cho một địa chỉ thật.

### 9.6. Current master và historical document

Report lịch sử phải biết nó đang hiển thị:

- Partner ID trên document.
- Address được document tham chiếu hoặc lưu.
- Current standard address từ master.
- Address text đã dùng trên output tại thời điểm gửi.
- Change history hoặc re-output sau đó.

Nếu master SH-N203 đổi địa chỉ hôm nay, không tự sửa file output cũ để giống master mới. Nếu order hiện dùng address reference có validity rule, đọc system behavior cụ thể thay cho giả định mọi địa chỉ luôn snapshot vĩnh viễn.

### 9.7. Document-specific override

Trong clone OVERRIDE203, user được phép sửa địa chỉ riêng của SH-N203 cho một order theo policy. Expected không phải đổi master SH-N203 cho mọi orders.

Evidence cần:

~~~text
Partner ID vẫn là ai.
Address trước/sau và source/reference.
Ai sửa, vì sao, vào lúc nào.
Có approval hoặc validation cần thiết không.
Item/header scope.
Delivery/billing/output nào đã tạo trước và sau.
Master có bị thay ngoài scope không.
~~~

Text ghi chú “giao địa chỉ mới” không thay effective ship-to address mà delivery/output sử dụng. Ngược lại, output address chỉnh tay không chứng minh source document partner data đã đúng.

## 10. Truyền partners sang delivery

### 10.1. Logistics extension của PD203

Main dừng ở order. Extension **LOG203** giả định đủ quantity/availability và được phép tạo deliveries:

~~~text
SO203/item10:
  60 EA → SH-N203/ADDR-N203.
SO203/item20:
  40 EA → SH-S203/ADDR-S203.
~~~

Fixture kỳ vọng hai outbound deliveries theo hai ship-to recipients khác nhau:

- DLV203N cho item10, 60 EA.
- DLV203S cho item20, 40 EA.

Đây là expected được chốt cho extension; cần đọc actual delivery references/partners và split controls. Không chỉ tạo hai delivery numbers rồi cho rằng recipients đúng.

### 10.2. Header recipient phải phù hợp items

Nếu order header N nhưng item20 override S, delivery của item20 phải mang recipient/address theo effective partner và rules của fixture.

Một delivery có header SH-N203 chứa item20 dự kiến giao S là sai với LOG203 dù tổng delivery quantity100 EA khớp order. Quantity cân không chữa recipient sai.

Nếu item override không được supported process cho phép, thiết kế cần tách order/items/path thích hợp trước; không in hai packing labels thủ công để che partner model không đáp ứng.

### 10.3. Shipping point, plant, route và ship-to khác nhau

Các object này liên quan nhưng không đồng nhất:

| Object | Câu hỏi |
|---|---|
| Delivering plant | Hàng được cung ứng từ plant nào? |
| Shipping point | Đơn vị shipping xử lý outbound theo determination |
| Route | Lộ trình/điều kiện vận chuyển theo rules |
| Ship-to | Khách/bên nhận nào? |
| Unloading point | Điểm dỡ/nhận tại phía khách theo dữ liệu |
| Forwarding agent | Bên vận chuyển theo function/process |

Đừng đổi ship-to thành plant bên bán vì muốn sửa nguồn xuất hàng. Đừng dùng forwarding agent làm ship-to chỉ vì xe giao hàng đi qua kho của agent.

Nếu source-control extension determine forwarding agent theo ship-to, test source dependency riêng; hai ship-tos có thể dùng agents khác nhau nhưng không làm sold-to/payer đổi theo nếu policy không yêu cầu.

### 10.4. Delivery created khác goods issue posted

Tạo DLV203N/S chưa chứng minh stock đã giảm hoặc customer đã nhận hàng. Partner test logistics cần nói rõ checkpoint: delivery data, picking, goods issue hay proof of delivery.

Nếu có goods issue, source material/FI documents cần scope riêng. Bài không lấy partner rows làm bằng chứng inventory value hoặc COGS đã đúng.

## 11. Bill-to, payer và billing

### 11.1. Billing extension của PD203

Extension **BIL203** độc lập với main order checkpoint, nối các deliveries/references của LOG203 nếu đã được thực hiện:

~~~text
BIL203N net: 60.000.000.
BIL203S net: 20.000.000.
Bill-to cả hai: BT-SSC203.
Payer cả hai: PY-TRE203.
Không tax/FX/charges trong fixture.
~~~

Đề chọn tạo hai billing documents để dễ trace, không khẳng định cùng payer/bill-to bắt buộc phải tách hoặc bắt buộc phải gộp. Actual billing combination/split cần tiêu chí riêng.

### 11.2. Vì sao cùng payer chưa đủ gộp invoice?

Billing có thể dùng nhiều split-relevant fields. Cùng payer nhưng khác bill-to, payment terms, dates hoặc các dữ liệu liên quan có thể không được gộp theo controls thực tế.

SAP nêu nếu split-relevant item values, chẳng hạn bill-to, khác nhau thì có thể tạo các billing documents riêng. Cần đọc split analysis và fields thực tế thay vì sửa payer để ép một invoice. [Split Criteria — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/89c6419872644e1dbb8db0a17dbd67b7.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500).

Clone BT-SPLIT203 dùng cùng PY-TRE203 nhưng hai bill-tos BT-A203/BT-B203, fixture quy định bill-to là split criterion. Expected là không gộp hai variations thành một billing header có một bill-to giả.

### 11.3. Bill-to khác output recipient

Main BT-SSC203 là bên nhận invoice theo dữ liệu chứng từ. Tuy nhiên, email/EDI/e-invoice route có thể dùng rules, partner/contact và localization riêng.

Kiểm hai lớp:

~~~text
Billing partner dữ liệu:
  Sold-to/ship-to/bill-to/payer đúng scope.
Output:
  Form/version/recipient/address/channel/language/status đúng.
~~~

Invoice PDF hiện đúng BT-SSC203 không chứng minh payer trong FI đúng. Output gửi tới email treasury cũng không tự thay bill-to party thành PY-TRE203.

Nếu requirement là gửi invoice cho contact của BT-SSC203, cần contact relation/output mapping; không thay bill-to bằng user login hoặc email string.

### 11.4. Không đồng nhất partner changeability ở mọi level

Có thể cho sửa payer ở sales order theo procedure và role nhưng không cho sửa trực tiếp partner ở billing theo cùng cách. Phải thiết kế correction tại object/process được hỗ trợ.

Nếu billing đã tạo từ order sai payer, đừng chỉ đổi order rồi giả định billing tự cập nhật. Đọc actual billing/FI state, dependencies và supported cancellation/rebilling/correction.

### 11.5. Pricing, payment terms, tax và credit cần kiểm sau partner changes

Partner data có thể là input cho nhiều determinations:

- Sold-to/customer sales data cho commercial context.
- Ship-to/address cho logistics và các checks liên quan.
- Payer cho financial/business data theo configuration.
- Bill-to/output/address cho invoice communication.
- Các partner characteristics dùng trong conditions hoặc enhancements nếu được thiết kế.

Không nói “đổi partner không đổi amount” như quy tắc chung. PD203 cố định giá/tax-free arithmetic để cô lập partner identity; extension cần expected re-determination/retention rõ.

Credit management account/segment và risk assignment có thể có mô hình riêng. Không dùng payer code như bằng chứng duy nhất credit check đã chạy đúng hoặc mọi risk tự gom vào đúng entity.

## 12. Payer và Financial Accounting

### 12.1. FI extension chuẩn của fixture

Extension **FI203** giả định BIL203N/S đã chuyển thành công sang FI-AR của C203, không có head-office/branch exception hoặc alternative posting rule.

Expected logical effects:

~~~text
BIL203N:
Nợ AR customer PY-TRE203: 60.000.000
    Có Revenue: 60.000.000

BIL203S:
Nợ AR customer PY-TRE203: 20.000.000
    Có Revenue: 20.000.000

Total open receivable PY-TRE203:80.000.000.
BT-SSC203 không có thêm AR 80.000.000 từ cùng invoices.
Chưa có payment/clearing.
~~~

Actual revenue account determination và line splitting là phần cấu hình khác; bài chỉ dùng nhãn chức năng. Không ép số line/FI document giống minh họa nếu actual effects và references đúng.

### 12.2. Chứng minh debtor bằng FI readback

Phải đọc:

~~~text
Billing document và accounting transfer status.
FI company/document/fiscal year.
Customer line và customer account.
Amount/currency/debit-credit.
Reconciliation account theo master/rules.
Payment terms/baseline/due date trong scope.
Billing/source references.
Open/cleared state.
Head-office/branch hoặc alternative posting settings nếu có.
~~~

SAP mô tả transfer billing data sang Financial Accounting và các controls về customer/branch khi payer khác sold-to. Vì vậy, kết luận debtor phải gắn với actual FI và thiết kế, không chỉ suy từ invoice layout. [Forwarding Billing Data to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9da51938e0a54f708ebda0b1f44aff05/9c70b6535fe6b74ce10000000a174cb4.html).

Nếu billing saved nhưng transfer lỗi, không báo AR 80.000.000 đã tồn tại chỉ vì payer đúng trên billing. Nếu FI posted nhưng output lỗi, công nợ không tự biến mất; hai checkpoints khác nhau.

### 12.3. Đúng amount nhưng sai account

Clone WRONG-PAYER203 có FI debit 80.000.000 vào BT-SSC203 dù requirement là PY-TRE203.

Kết luận: journal cân nhưng FAIL debtor mapping. Không sửa revenue xuống0 hoặc đổi ship-to để chữa sai payer.

Triage source order partners, billing procedure/copy, FI transfer settings, customer master và manual changes. Correction cần source references và supported process; không dùng một journal chuyển công nợ tùy ý làm mất sự nhất quán SD–FI.

### 12.4. Đổi payer trước và sau billing

Clone PAYCHANGE203 đổi PY-TRE203 sang PY-ALT203 theo approval của fixture.

Trước billing, cần kiểm:

1. PY-ALT203 có relation/eligibility/company data hợp lệ.
2. User có quyền và business authorization.
3. Financial/credit/payment/pricing implications đã được đánh giá theo scope.
4. Source item/header effects đúng.
5. Billing/FI được tạo sau change mang đúng payer.

Sau billing/FI đã tạo, không giả định order edit retarget open item cũ. Cần FI/SD owner quyết định correction/rebilling/transfer process theo actual state và dependencies.

### 12.5. Payer khác người chuyển tiền thực tế

Nếu bank receipt do một related entity chuyển thay PY-TRE203, incoming payment process phải nối remittance/reference và clearing đúng customer item.

Không đổi historical billing payer chỉ vì bank statement display name khác. Không tạo cash receipt giả hoặc clearing trên bill-to cho đẹp report.

Trong FI203 chưa có payment nên open receivable 80.000.000 vẫn còn. Payer đúng là statement of responsibility trong dữ liệu, không phải bằng chứng tiền đã nhận.

### 12.6. Một giao dịch không thành bốn doanh thu

Sold-to, ship-to, bill-to và payer là các dimensions của cùng order/billing. Không ghi sales 80.000.000 cho mỗi function rồi tổng320.000.000.

Nếu làm analysis theo payer, total80.000.000. Theo sold-to, total80.000.000. Theo ship-to, N 60.000.000/S 20.000.000. Đây là các views của cùng amount, không cộng các views với nhau.

## 13. Integration và external partner mapping

### 13.1. Khóa phải gồm cả vai trò và scope

External customer code không tự là internal customer number. Mapping cần:

~~~text
Source system/trading partner.
External partner ID và code scheme.
Partner function.
Sales area/company scope nếu liên quan.
Internal BP/customer ID.
Address ID/reference nếu gửi.
Validity/version.
Header/item scope.
Fallback và error khi thiếu.
~~~

Một external code dùng cho sold-to không tự được map giống cho bill-to. Cùng external number ở hai buyer systems có thể là hai identities khác nhau.

SAP mô tả flexible partner-number determination cho inbound orders, với mapping theo buyer system và partner function tới internal partner. Đây là capability cần kiểm theo interface được dùng. [Flexible Determination of Internal Partner Numbers — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/479a8e83e9fc4485b5351192b85348ea.html).

### 13.2. Function code và address code

Interface specification phải nói dùng AG/WE/RE/RG hay các field semantic riêng của API. Không dịch label UI thành code tùy ý.

Address UUID/number cần thuộc đúng BP/customer và supported function. Không lấy UUID của SH-S203 gửi cùng customer SH-N203 rồi chỉ so address text.

Nếu payload không gửi ship-to, expected default phải được chốt. Nếu gửi explicit ship-to, cần biết precedence giữa explicit value, master proposal và source reference.

### 13.3. Readback sau create/update

Một response success phải được nối với saved target:

- Header bốn partners.
- Item20 override S và item10 inheritance N.
- Addresses/effective data.
- Relation/source references.
- User/API changes và status.
- Downstream impacts nếu có.

Payload đúng không tự chứng minh target đúng. Target đúng khi test lần đầu không tự chứng minh update/retry giữ đúng override.

### 13.4. Timeout và retry

Nếu API timeout nhưng SO203 đã commit, không tạo order thứ hai chỉ để nhận success. Tìm target theo business/external references, kiểm queued retries và hỗ trợ reprocess feedback.

Một order duplicate có thể làm order demand gấp đôi, dù partners giống nhau. Sửa partner mapping không tự xóa duplicate business documents; cần correction/owner riêng.

## 14. Runbook kiểm chứng PD203

### 14.1. Trước khi chạy

~~~text
Case/clone:
Environment/product/deployment/release:
Company/sales area:
Customer/BP/partner mapping:
Account groups và required extensions:
Master relations/defaults/validity:
Header/item procedures và assignments:
Source/copy/redetermination policy:
Mandatory/changeability/cardinality controls:
Address model và selection rules:
Output/delivery/billing/FI scope:
Roles và authorized actions:
Expected partner matrix:
Cutoff/timezone:
~~~

Chỉ dùng sandbox/test hoặc chứng từ read-only được dự án giao. Bài không yêu cầu gửi order/invoice hoặc thực hiện payment thật.

### 14.2. Kiểm master trước order

1. Xác nhận ST-HQ203 và mã customer/BP tương ứng.
2. Đọc sales-area relations trong S203/D20/V20.
3. Kiểm N/S là candidates và N là default theo fixture.
4. Kiểm BT-SSC203/PY-TRE203 đúng function.
5. Đọc account-group eligibility và data extensions cần thiết.
6. Kiểm addresses/validity/blocking.
7. Chốt source version/thời điểm đọc master.
8. Không chỉnh dữ liệu ngoài partners của ca.

Một ảnh danh sách BP không thay các bước trên. Customer có tên đúng nhưng sales-area relation sai vẫn có thể đề xuất payer khác.

### 14.3. Tạo và readback main order

1. SALES203 tạo SO203 với sales area và sold-to đúng.
2. Đọc proposals header trước override.
3. Thêm item10 MAT203A 60 EA, item20 MAT203B 40 EA.
4. Kiểm amounts 60.000.000/20.000.000, tổng 80.000.000.
5. Gán ship-to item20 SH-S203 theo quyền.
6. Kiểm header vẫn SH-N203, item10 effective N, item20 effective S.
7. Kiểm bill-to/payer cả hai items là BT-SSC203/PY-TRE203.
8. Save, đọc lại target ID và actual partners/addresses.
9. Ghi messages/incompleteness/blocks theo controls.
10. Ghi rõ main chưa delivery/billing/FI/payment.

Nếu item20 không cho override, phân loại missing capability/configuration/role. Không đổi header thành S rồi tiếp tục coi item10 N vẫn đúng.

### 14.4. Chạy extensions có kiểm soát

LOG203, BIL203 và FI203 có dependencies riêng. Trước mỗi bước, xác nhận source đã đạt và scope cho phép:

~~~text
LOG203:
  Item10 → N 60 EA.
  Item20 → S 40 EA.
  Actual deliveries và addresses đúng.

BIL203:
  BT-SSC203/PY-TRE203.
  Source items/amounts 60.000.000 và 20.000.000.
  Output recipient/channel đúng design.

FI203:
  Actual accounting transfer posted.
  Customer account PY-TRE203.
  Total AR 80.000.000.
  Chưa payment/clearing tại checkpoint.
~~~

Không dùng expected FI của bài thay cho actual posted documents. Nếu chỉ main order được tạo, các extensions là NOT RUN.

### 14.5. Chạy negative cases độc lập

Mỗi clone phải có baseline riêng:

- MISSING-PAYER203: thiếu required payer.
- UNRELATED203: partner ngoài relation scope.
- HEADER-CHANGE203: header change khi có item override.
- COPY203/DIRECT203: predecessor khác current default.
- ADDR203/OVERRIDE203: địa chỉ và identity.
- BT-SPLIT203: billing split theo bill-to trong fixture.
- PAYCHANGE203/WRONG-PAYER203: payer change và debtor sai.
- API203: codes/mapping/address/update/retry.

Không dùng cùng order đang có delivery/FI cho mọi clone rồi suy kết quả từ một baseline chưa có dependencies.

## 15. Evidence và đối chiếu dữ liệu

### 15.1. Evidence pack

| Nhãn | Nội dung |
|---|---|
| E-SCOPE | Product/release/sales area/company, object levels và functions |
| E-MASTER | BP/customer keys, account groups, roles/extensions, relations/defaults |
| E-PROCEDURE | Procedure assignments, sources, required/change/cardinality controls |
| E-ADDRESS | Address IDs/usages/validity/snapshots và override history |
| E-ORDER | Header/item effective partners, quantities, amounts và save result |
| E-COPY | Source quote/order và copy/redetermination policy/result |
| E-DELIVERY | Delivery recipients/addresses/source-item references |
| E-BILLING | Bill-to/payer, split analysis và accounting-transfer status |
| E-OUTPUT | Form/version/channel/recipient/status |
| E-FI | Customer line, amount/currency, references và open/cleared state |
| E-API | External/function/address mappings, payload, target và feedback |
| E-RESULT | Expected/actual, gaps, owners và outcome |

Đây là nhãn học tập, không phải tên object SAP. Không xuất dữ liệu partner ngoài phạm vi cần thiết chỉ để tăng số ảnh evidence.

### 15.2. Khóa/grain tối thiểu

~~~text
System/client hoặc tenant context.
BP ID và customer ID.
Sales organization/distribution channel/division.
Company code khi kiểm FI.
Document/type/item.
Partner function và partner counter/key nếu có.
Header/item level và inheritance rule.
Address number/UUID/reference theo mô hình.
Source document/item nếu copy.
Delivery/billing/FI references.
Currency và amount measure.
Change/extraction timestamps.
~~~

Partner code một mình chưa đủ nếu cùng customer dùng nhiều roles hoặc nhiều address references. Document number một mình chưa đủ khi item20 override khác header.

### 15.3. Effective partners trong report

Một report có thể resolve:

~~~text
Nếu item có partner override hợp lệ:
  dùng partner đó cho function tương ứng.
Nếu không:
  dùng header partner theo semantics của source.
~~~

Đây là logic khái niệm, không là SQL dùng trực tiếp. Actual API/view/table có cách biểu diễn khác; report owner phải dùng released/supported data definitions của environment.

Không coi missing item row là missing effective partner. Cũng không lấy mọi item partner row ghi đè mọi functions; override ship-to không tự đổi payer.

### 15.4. Không nhân quantity/value theo partner rows

SO203 có:

~~~text
Order total: 80.000.000.
Sold-to view: ST-HQ203, 80.000.000.
Payer view: PY-TRE203, 80.000.000.
Bill-to view: BT-SSC203, 80.000.000.
Ship-to view: N 60.000.000, S 20.000.000.
~~~

Bốn views không tạo total 320.000.000. Một order item nối với bốn partner functions vẫn giữ quantity 60 hoặc 40, không thành 240 hoặc 160.

Report “sales by ship-to” phải chọn effective ship-to của item trước aggregate. Nếu dùng header ship-to cho tất cả, N sẽ sai 80.000.000 và S 0 thay vì 60.000.000/20.000.000.

### 15.5. Order, billing và receivable khác measures

- Order value 80.000.000 là giá trị order tại main checkpoint.
- Billing value 80.000.000 chỉ có khi BIL203 được tạo đúng scope.
- Receivable 80.000.000 chỉ có khi FI203 posted.
- Cash received 0 trong fixture chưa payment.
- Partner master count không phải customer sales volume.

Không cộng order 80.000.000 + billing 80.000.000 + AR 80.000.000 thành sales 240.000.000. Chúng là các measures của các giai đoạn liên quan, không phải ba lần bán hàng.

### 15.6. Cutoff và historical master

Khi report dùng current master default thay document partners, cần ghi rõ đó là phân tích theo quan hệ hiện tại, không phải actual transaction recipients.

Giữ source document timestamp, master change time, output time và extraction time. Một order created trước default change có thể đúng N trong khi direct order mới default S.

Không đổi historical report để N/S khớp current master mà bỏ document snapshot/reference semantics.

## 16. Chẩn đoán sai lệch và correction

### 16.1. Triage theo lớp

| Triệu chứng | Kiểm trước | Tránh sửa sai |
|---|---|---|
| Không đề xuất payer | Master relation, procedure assignment, required data | Nhập sold-to tùy ý làm payer |
| Default ship-to không đúng | Sales area/default/source/copy context | Xóa alternative còn cần dùng |
| Master đúng nhưng order thiếu function | Target procedure/type và copy/enhancement | Nạp lại toàn BP không có căn cứ |
| Item20 giao N thay S | Item procedure, override và inheritance | Đổi header S rồi bỏ item10 |
| User đổi được partner ngoài scope | Control/authorization/relation validation | Coi editable field là business authorization |
| Bill-to đúng trên PDF nhưng FI sai debtor | Billing payer và FI transfer | Sửa form để che ledger sai |
| Order payer mới, billing payer cũ | Thời điểm tạo và downstream copy | Giả định order edit tự sửa FI |
| Cùng payer nhưng billing tách | Split analysis và bill-to/other criteria | Đổi payer để ép gộp |
| Address đúng text, sai partner | Identity mapping và address reference | Gộp hai customers vào một |
| BP nhiều addresses nhưng order dùng sai | Enablement/usage/validity/source | Bật feature trên production để thử |
| API UI-code bị reject | API code scheme/internal key | Đổi ngôn ngữ UI rồi gửi lại tùy ý |
| N báo sales 80.000.000, S 0 | Effective item partners và grain | Sửa order amount thay report |
| AR biến mất vì output fail | Actual FI/open item/status | Loại billing posted khỏi receivable report |
| Retry tạo hai orders | Target commit/external refs/queue | Chỉ sửa partner trên duplicate rồi giữ cả hai |

### 16.2. Lỗi đã hiểu khác lỗi đã xử lý xong

Nếu tìm được procedure assignment sai nhưng order/delivery cũ vẫn sai, issue mới explained, chưa resolved. Cần correction plan, owner và readback.

Nếu hai documents có partners khác nhau do COPY203 và DIRECT203 đúng policies đã chốt, đó có thể là explained valid result, không cần ép giống nhau.

Một journal cân hoặc output đẹp không đủ đóng lỗi sai payer. Một address text giống nhau không đủ đóng lỗi sai identity.

### 16.3. Correction trước downstream

Nếu chỉ có order, người có thẩm quyền thực hiện supported partner/address change rồi kiểm lại:

~~~text
Header và item effective partners.
Addresses/dependent business data.
Pricing/tax/credit/terms trong scope.
Approval/output cần làm lại.
Actual save/history.
~~~

Không đổi bill-to/payer để né master blocking. Nếu requirement thay đổi người chịu trả, FI/business owner cần xác nhận quan hệ mới trước.

### 16.4. Correction sau delivery/billing/FI

Khi đã có dependencies, plan cần nêu:

1. Documents nào đã tạo/posted/output.
2. Partner/address nào sai ở cấp nào.
3. Hàng đã giao, invoice đã gửi, payment đã nhận chưa.
4. Supported action tại source và downstream.
5. Cancellation/reversal/rebilling hoặc correction khác nếu cần.
6. Cumulative quantity/amount/AR effects sau correction.
7. Original/corrected references và audit trail.
8. Người duyệt và người thực hiện.
9. Readback đúng recipient/debtor/output cuối.

Không xóa master relation cũ để làm lịch sử khó đọc. Không dùng việc current master đúng làm bằng chứng chứng từ sai đã tự được sửa.

### 16.5. Mẫu defect

~~~text
Title: [partner level/function][case] Sai lệch cụ thể
Environment/product/deployment/release:
Company/sales area:
Master BP/customer/account group:
Procedure/type/item category:
Source document/item nếu có:
Target document/item:
Function và partner/address expected:
Function và partner/address actual:
Header/item inheritance/override:
Action và timestamp:
Output/delivery/billing/FI states:
Amount/quantity/currency impact:
Prior changes/retries/corrections:
Evidence:
Owner master/SD/logistics/billing/FI/integration/report:
Tiêu chí đóng:
~~~

Ví dụ: “SO203/item20 expected ship-to SH-S203 nhưng delivery DLV203S mang SH-N203; order item override đúng, lỗi ở downstream transfer/procedure cần kiểm”. Mô tả này giúp giữ đúng checkpoint đã PASS và điểm sai đầu tiên.

## 17. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm chứng, chưa phải biên bản đã chạy trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Product/deployment scope | Chốt SD partner model và supported features |
| T02 | BP/customer mapping | Không suy BP ID luôn bằng customer ID |
| T03 | BP roles/extensions | Sales/company data đúng function/scope |
| T04 | Account-group eligibility | Customer có thể dùng đúng partner function |
| T05 | Sales-area relations | ST-HQ203 có N/S, BT, PY trong context đúng |
| T06 | Default selection | N default, S alternative theo fixture |
| T07 | Multiple candidates | Chọn/default rõ, không random first row |
| T08 | Header procedure | Bốn functions đúng type/source/controls |
| T09 | Missing payer | Không hoàn tất processing trái requirement |
| T10 | Partner changeability | Đúng object-level control và role |
| T11 | Main header proposal | ST-HQ/N/BT-SSC/PY-TRE |
| T12 | Main item inheritance | Item10 effective N, BT/PY giữ theo header |
| T13 | Item override | Item20 effective S, không đổi item10 |
| T14 | Item row absent | Không báo missing nếu inherit header đúng |
| T15 | Header change | Item override/inheritance theo design đã chốt |
| T16 | Unrelated partner | Không chấp nhận UNREL203 trái fixture |
| T17 | Sold-to change | Authority/redetermination hoặc supported process đúng |
| T18 | COPY203 | Giữ source partner N theo copy policy |
| T19 | DIRECT203 | Dùng current default S sau master change |
| T20 | Source control extension | Dependency/sequence đúng khi lấy partner từ nguồn khác |
| T21 | Identity vs address | Không đổi customer khi chỉ đổi address của cùng identity |
| T22 | Multiple address scope | Enablement/usage/validity/API support được xác nhận |
| T23 | Invalid/expired address | Không dùng địa chỉ sai trong supported validation scope |
| T24 | Document address override | Scope/history/downstream đúng, không sửa master ngoài yêu cầu |
| T25 | Logistics extension | N 60 EA và S 40 EA, actual recipients đúng |
| T26 | Shipping object distinctions | Không nhầm ship-to/plant/shipping point/agent |
| T27 | Delivery vs goods issue | Không gắn stock/accounting effects chỉ từ create delivery |
| T28 | Billing partners | Bill-to BT-SSC203, payer PY-TRE203 |
| T29 | Bill-to split clone | Same payer không ép gộp khác bill-to trái criteria |
| T30 | Output recipient | Partner data và channel/contact/address đúng riêng |
| T31 | FI transfer | Actual customer AR PY-TRE203, total 80.000.000 |
| T32 | Wrong debtor | BT-SSC AR 80.000.000 vẫn FAIL dù journal cân |
| T33 | Billing/FI pending | Không giả định receivable từ billing saved |
| T34 | Payer change trước billing | Master/authority/data impacts và target đúng |
| T35 | Payer change sau FI | Không tự retarget posted open items |
| T36 | Incoming payment khác tên | Clearing theo evidence, không đổi history tùy ý |
| T37 | API function codes | Internal/display mappings đúng interface |
| T38 | External IDs | Source system/function/sales scope mapping đúng |
| T39 | API address mapping | Address thuộc đúng partner/function hỗ trợ |
| T40 | Timeout/retry | Đọc commit, không tạo order trùng |
| T41 | Pricing/tax/credit impacts | Kiểm theo scope sau partner/address change |
| T42 | Report by ship-to | N 60.000.000 / S 20.000.000, không dùng header cho mọi items |
| T43 | Report joins | Không nhân 80.000.000 theo bốn partner functions |
| T44 | Historical master/cutoff | Document partners và current master được phân biệt |
| T45 | Roles/correction | Đúng thẩm quyền và original/corrected references |
| T46 | Final handoff | Expected/actual/gaps/owners đầy đủ |

Các extension chưa có master/capability/quyền cần ghi BLOCKED/NOT RUN. Không dùng main order test để đánh logistics, billing, FI hoặc multiple-address features đã PASS.

## 18. Bài tập độc lập

### 18.1. Quy ước

Dùng PD203 trừ khi đề ghi khác. Các câu độc lập; không cộng clones vào SO203. Main không có tax/FX/freight/payment và không có delivery/billing/FI ngoài extension được nêu.

### 18.2. Đề bài

**A — Bốn functions.** ST-HQ203 đặt hàng, SH-N203 nhận hàng, BT-SSC203 nhận invoice, PY-TRE203 thanh toán. Hãy gán bốn functions và chỉ ra tại sao BT-SSC203 không tự là debtor.

**B — Item override.** SO203 header ship-to N. Item10 60 EA/value 60.000.000 kế thừa; item20 40 EA/value 20.000.000 override S. Tính quantity/value theo ship-to. Có thể dùng header để báo toàn 100 EA/80.000.000 cho N không?

**C — Master alternatives.** ST-HQ203 có hai ship-tos N/S, default N. User muốn giao item20 S. Có nên xóa N hoặc đổi default toàn master sang S để đáp ứng một order không? Cần controls nào?

**D — Missing payer.** Order có sold-to/ship-to/bill-to, payer thiếu. User định nhập sold-to vào payer cho đủ field dù hợp đồng thanh toán của fixture là treasury. Kết luận và bước xử lý?

**E — Copy vs direct.** QT203 giữ ship-to N. Master default đổi sang S. COPY203 policy giữ source quote partners; DIRECT203 dùng current master. Expected hai orders có thể khác nhau không? Cần evidence nào?

**F — Address vs identity.** Cùng SH-M203 có hai addresses; chỉ ADDR-M1 phù hợp delivery usage/validity của clone. User chọn ADDR-M2 chỉ vì text gần giống. Kiểm keys và rules nào? Có phải tạo customer mới không?

**G — Billing/FI.** BIL203 total 80.000.000, bill-to BT-SSC203 và payer PY-TRE203. FI đã posted theo fixture chuẩn. Expected customer account và AR bao nhiêu? Nếu debit BT-SSC203 80.000.000 thì có PASS vì amount đúng không?

**H — Same payer khác bill-to.** Hai billing candidates cùng PY-TRE203 nhưng bill-tos A/B. Fixture quy định bill-to là split criterion. Có ép gộp bằng cách sửa bill-to trên output không?

**I — Report joins.** Order 80.000.000 join với bốn partner functions, report SUM thành 320.000.000. Cần sửa source order amount xuống 20.000.000 hay sửa grain/measure? Report ship-to đúng phải có gì?

**J — Payer đổi sau FI.** Order được sửa sang PY-ALT203 sau khi billing/FI vẫn ghi PY-TRE203 và còn open. Có thể kết luận receivable đã chuyển sang payer mới chưa? Cần correction evidence nào?

**K — API codes.** UI tiếng Anh hiển thị SH/PY nhưng API yêu cầu internal function codes như tài liệu đã dẫn. Cần dùng code scheme nào và readback gì? Có chỉ đổi language UI để giải quyết mapping không?

### 18.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Sold-to ST-HQ203; ship-to SH-N203; bill-to BT-SSC203; payer PY-TRE203. Debtor cần actual FI và posting design, không suy từ người nhận invoice. |
| B | N 60 EA/60.000.000, S 40 EA/20.000.000. Không dùng header N cho mọi items; resolve effective item partner. |
| C | Dùng selection/item override được hỗ trợ và role/relation hợp lệ. Không đổi default/master cho mọi orders chỉ để đáp ứng một ngoại lệ. |
| D | Không điền mã tùy ý. Kiểm relation, procedure, required master và owner; bổ sung payer đúng theo authorized process rồi readback. |
| E | Có thể khác: COPY N theo source policy, DIRECT S theo current default. Giữ source quote, master change time, copy rules và saved target partners. |
| F | Kiểm partner ID, address ID/reference, usage, validity/relevant date và supported address determination. Không tự tạo customer mới chỉ vì cùng partner cần address khác. |
| G | PY-TRE203 AR 80.000.000 và chưa payment theo fixture. Debit BT-SSC203 là FAIL debtor mapping dù journal cân. |
| H | Không. Dùng split analysis và tiêu chí billing; output text không thay billing partner model. |
| I | Sửa report grain/measure. Order vẫn 80.000.000; ship-to view N 60.000.000 / S 20.000.000. Không cộng bốn roles như bốn lần bán. |
| J | Chưa. Order edit không tự chứng minh posted open item retarget. Cần original/corrected SD/FI documents, approval, supported correction và readback balances. |
| K | Dùng codes mà API specification yêu cầu, ví dụ WE cho ship-to và RG cho payer ở API đã dẫn. Kiểm target header/item/address; UI language không thay mapping contract. |

### 18.4. Bridge cho B và G

~~~text
SO203:
Item10 → SH-N203: 60 EA × 1.000.000 = 60.000.000.
Item20 → SH-S203: 40 EA × 500.000 = 20.000.000.
Order total: 80.000.000.

Bill-to view: BT-SSC203, 80.000.000.
Payer view: PY-TRE203, 80.000.000.
Sold-to view: ST-HQ203, 80.000.000.
Đây là các views, không cộng thành nhiều lần sales.

Nếu FI203 đã posted:
AR PY-TRE203: 80.000.000.
Chưa payment: open 80.000.000.
Cash received của fixture: 0.
~~~

Một bridge đúng nối recipient/debtor theo cùng source items/amounts. Nó không tự chứng minh tax, revenue account determination hoặc goods issue đã được kiểm.

### 18.5. Câu hỏi giải thích

1. Vì sao BP role khác partner function?
2. Vì sao account-group eligibility chưa chứng minh relation được phép?
3. Vì sao nhiều ship-to candidates không nghĩa một item có nhiều recipients?
4. Vì sao missing item partner row có thể vẫn có effective partner?
5. Vì sao create-with-reference có thể khác direct creation?
6. Vì sao đổi address không luôn là đổi partner identity?
7. Vì sao bill-to khác output email/contact?
8. Vì sao payer đúng trên billing chưa đủ nếu FI transfer fail?
9. Vì sao order edit không tự sửa posted accounting?
10. Vì sao sales by sold-to/payer/ship-to không được cộng các views với nhau?

Trả lời bằng object level, source/rule và actual readback, không chỉ bằng tên của function.

## 19. Nghiệm thu và bàn giao

### 19.1. Điều kiện đạt

Một thiết kế và ca kiểm partner đạt khi:

1. Business responsibilities của bốn functions rõ.
2. BP/customer/role/account-group/function codes không bị trộn.
3. Master relations/defaults đúng sales area và validity.
4. Procedure assignments đúng object/type/item category.
5. Required/changeability/source/cardinality controls đáp ứng policy.
6. Header/item effective partners và overrides đúng.
7. Addresses/usage/validity đúng mô hình được hỗ trợ.
8. Copy/direct/update behaviors có expected và evidence riêng.
9. Delivery/billing/output/FI recipients/debtor đúng nếu nằm trong scope.
10. Partner changes có authority và downstream-impact checks.
11. Interface keys/codes/retry không làm sai identity hoặc tạo trùng.
12. Report measures/grain/cutoff đúng và outcomes được ghi rõ.

Không yêu cầu bốn functions luôn có bốn customer codes khác nhau. Mục tiêu là mỗi business responsibility được gán đúng partner/address trong context của giao dịch.

### 19.2. Trạng thái kiểm

- **PASS:** đủ preconditions, actual functions/IDs/addresses/effects đúng expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng determination/control/recipient/debtor/report sai.
- **BLOCKED:** thiếu master, quyền, supported capability, source hoặc dữ kiện cần thiết.
- **NOT RUN:** chưa thực hiện bước/extension.

Main SO203 PASS không làm BIL203/FI203 PASS tự động. Chỉ được kết luận FI debtor đúng khi actual accounting được đọc trong scope.

### 19.3. Mẫu bàn giao

~~~text
Case/clone:
Environment/product/deployment/release:
Company/sales area:
BP/customer/account groups/roles:
Master relation/default/validity:
Partner procedures và assignments:
Header/item effective partner matrix:
Address model/IDs/usages/validity/overrides:
Source/copy/direct creation policy:
Order/items/quantity/value:
Delivery/billing/output references:
FI customer/amount/currency/open-cleared state:
Partner change/correction history:
API code/ID/address mapping:
Report measure/grain/cutoff:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Exceptions/owner:
Evidence:
Việc tiếp theo:
~~~

Master-data owner chịu identities/relations/addresses; SD owner chịu determination/copy/header-item behavior; Logistics chịu recipient trong delivery; Billing chịu invoice partners/output/split; FI chịu debtor/receivable/clearing; Integration chịu external mapping/trace. Process owner tổng hợp, không thay chuyên trách.

## 20. Tài liệu tham khảo

Chọn đúng product/deployment/release. PD203, codes, addresses và amounts là dữ liệu học tập, không phải customer master hoặc cấu hình mặc định của tenant.

- [Partner Type and Partner Function — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/0871bd534f22b44ce10000000a174cb4.html): partner types/functions và một partner có nhiều functions.
- [Partner Control in Master Records and Documents — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/0b71bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=latest): object levels, source/changeability và master/document partners.
- [Configuring Partner Functions and a Partner Determination Procedure — SAP Learning](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-partner-functions-and-a-partner-determination-procedure_b9d77500-5034-440e-86bb-883b1961fc51): procedure assignments theo object keys.
- [Partner Determination Procedure — SAP Help](https://help.sap.com/docs/SAP_ERP_SPV/a428aae377ba4a1199c3ecc8b7f5f33d/0e71bd534f22b44ce10000000a174cb4.html): required/change controls và source control.
- [Appropriate Role Is Not Maintained — SAP KBA](https://userapps.support.sap.com/sap/support/knowledge/en/2736246): FLCU00 company-code data và FLCU01 sales data.
- [Customers: Creating a Customer (Sold-To Party) Master Record — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/eda80453348d2851e10000000a44538d.html): sales-area partners và dữ liệu phục vụ sales/billing.
- [Partner — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/89d75897601d428b8c4bf89b3fd49610.html): internal codes so với labels UI và API partner fields.
- [Multiple Address Handling in SD Documents Using SAP Business Partner — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/9494ae375ef74a2a962388b96a086393.html): capability/activation và preparation cho multiple addresses.
- [Address Determination in SD Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/3ca897ae1c384861ab8df820af8859e4.html): address usages, priorities và supported functions.
- [Split Criteria — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/89c6419872644e1dbb8db0a17dbd67b7.html?locale=en-US&q=billing+split&state=PRODUCTION&version=2608.500): split-relevant data và bill-to example.
- [Functional Details: Manage Billing Documents — Version 2 — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US&q=Change+Billing+documents): billing partners ở header/item và chức năng của các bên.
- [Forwarding Billing Data to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9da51938e0a54f708ebda0b1f44aff05/9c70b6535fe6b74ce10000000a174cb4.html): transfer billing sang FI và customer/branch controls.
- [Flexible Determination of Internal Partner Numbers — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/479a8e83e9fc4485b5351192b85348ea.html): external-to-internal partner mapping theo interface context.

Tài liệu mô tả cơ chế và phạm vi. Nghiệm thu cần actual master/documents, effective partners/addresses, downstream effects và report readback cùng context, thời điểm và references.
