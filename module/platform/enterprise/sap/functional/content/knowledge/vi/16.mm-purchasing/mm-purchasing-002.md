# Document type, item category và account assignment category trong chứng từ mua

Một purchase order có thể cùng lúc chứa hàng mua để tồn kho và hàng mua dùng ngay cho một cost center. Hai dòng đều có item category Standard, nhưng tác động nhận hàng và kế toán khác nhau. Ngược lại, chữ K có thể nghĩa là Consignment ở trường item category và Cost Center ở trường account assignment category. Chỉ nhớ mã mà không đọc tên trường sẽ dễ thiết kế sai quy trình.

Ba câu hỏi cần trả lời là: **đang lập loại chứng từ nào, mỗi dòng được mua theo cách nào, và giá trị của dòng được quy về loại đối tượng nào**. Document type, item category và account assignment category phối hợp trả lời ba câu hỏi đó; chúng không thay thế nhau và không tự quyết định toàn bộ workflow, tài khoản hay bút toán.

Bài dùng tình huống giả lập MMP-02 để kiểm chứng từ dữ liệu đầu vào đến GR, xác nhận dịch vụ và invoice. Mã tổ chức, vật tư, đối tượng chi phí và số tiền chỉ phục vụ học tập. Nội dung không xác nhận đã cấu hình hoặc thực hiện giao dịch trên hệ thống SAP thật.

## 1. Bản đồ khái niệm

### 1.1. Bốn lớp cần đọc đúng

| Lớp | Ví dụ thường gặp | Câu hỏi |
|---|---|---|
| Purchasing document category | Purchase requisition, purchase order, contract | Đối tượng chứng từ thuộc họ nào? |
| Document type | Loại standard PO hoặc loại riêng của doanh nghiệp | Chứng từ trong họ đó được kiểm soát thế nào? |
| Item category | Standard, Subcontracting, Consignment, Enhanced Limit | Dòng được xử lý theo quy trình mua nào? |
| Account assignment category | Cost Center, Order, Asset, Project | Dòng cần loại đối tượng nhận giá trị nào? |

Document category và document type đều có chữ “loại” khi dịch, nhưng là hai trường khác nhau. Một mã type chỉ có nghĩa trong document category tương ứng. Đừng lấy mã NB xuất hiện ở PR để kết luận đó là một PO.

Trong mô hình thông dụng, document type thuộc header; item category và account assignment category thuộc từng item. Account assignment details có thể có nhiều dòng bên dưới một item. Vì vậy:

~~~text
Một header PO
  → nhiều items
      → mỗi item có item category riêng
      → mỗi item có account assignment category phù hợp
      → một hoặc nhiều account assignment lines nếu quy trình hỗ trợ.
~~~

Không nhân giá trị PO lên theo số account assignment lines khi lập report.

### 1.2. Ba quyết định phối hợp

| Quyết định | Điều khiển trực tiếp cần xem | Những thứ còn phải kiểm |
|---|---|---|
| Document type | Number assignment, field selection, allowed item categories, liên kết tham chiếu theo cấu hình | Workflow, quyền, output và ràng buộc app |
| Item category | Material/account assignment/stock/GR/IR được phép hoặc cần theo quy trình | Account assignment details, product type, indicators và configuration |
| Account assignment category | Loại đối tượng, dữ liệu định khoản, một số controls/defaults | G/L determination, object validity, company/CO context và follow-on document |

Một PO type không phải “tài khoản chi phí của PO”. Item category không phải loại cost center. Account assignment category không phải số G/L account.

### 1.3. Phạm vi sản phẩm và giao diện

Bài chủ yếu nói về SAP S/4 HANA Sourcing and Procurement, với một số khái niệm Purchasing truyền thống. Trước thực hành, ghi:

- Product, edition, release, tenant/client.
- GUI/classic app, Fiori app hoặc API được dùng.
- Traditional external services hay lean services.
- Stock, direct consumption, asset, project hoặc kịch bản đặc biệt.
- Configuration environment và scope được triển khai.
- Quyền của người tạo, duyệt, nhận hàng/dịch vụ và ghi invoice.

Một tính năng có trong classic app không chắc có trong mọi Fiori app hoặc API. Không dùng hướng dẫn SAP Business ByDesign, Ariba hoặc một maintenance-order component item category để thay cho PO item category mà chưa có mapping.

## 2. Document type: khung điều khiển của chứng từ

### 2.1. Nó dùng để tách quy trình có ý nghĩa

Document type có thể được dùng để tổ chức:

- Các dải số/chính sách cấp số.
- Các nhóm trường và field selection.
- Item categories được phép.
- Quan hệ chuyển PR sang external purchasing document.
- Một số quy tắc output hoặc yếu tố được workflow/authorization sử dụng theo thiết kế.

SAP trình bày các mục đích cấu hình này tại [Creating Document Types in Purchasing](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/creating-document-types-in-purchasing).

Không tạo type mới chỉ vì muốn một tên khác trong report nếu không có nhu cầu kiểm soát. Ngược lại, không mặc định một type dùng chung đã đủ tách quy trình mua tài sản, dịch vụ và hàng kho theo yêu cầu nội bộ.

### 2.2. NB, UB và mã khách hàng

Trong nhiều nội dung chuẩn, NB được dùng cho standard purchase order; UB thường gắn với stock transport order trong phạm vi chuẩn liên quan. Đó là ví dụ phổ biến, không phải bằng chứng cấu hình thực tế của mọi client.

Mã customer-defined có thể được tạo/copy trong môi trường cho phép. Khi copy, cần kiểm các dependent entries, allowed item categories, field selection, linkage và những ứng dụng/API hỗ trợ type đó. Không chỉ copy text rồi coi quy trình mới đã đầy đủ.

Bài dùng nhãn “GOODS” và “SERVICES” để mô tả nhóm ca. Chúng không phải mã document type SAP đã tồn tại hoặc yêu cầu tạo ngay. Người thực hành map sang type được phép trong tenant.

### 2.3. Number range không chứng minh bản chất nghiệp vụ

Một số bắt đầu bằng 45 không đủ để xác định item là stock hay consumption. Cùng một PO có thể có hai cách nhận giá trị khác nhau ở hai dòng.

Nếu type được dùng để tách number range, lưu cả type/category và số chứng từ trong bằng chứng. Không suy ngược type chỉ từ tiền tố số, nhất là khi có external numbering hoặc tích hợp nhiều hệ thống.

Number assignment và workflow cũng là hai kiểm soát khác nhau. PO có số không có nghĩa đã được duyệt hoặc đã gửi supplier.

### 2.4. Allowed item categories là một lớp giới hạn

Với mỗi type trong một document category, cần xác định item categories được phép. Một type mới có thể lưu header nhưng không tạo được item cần thiết nếu thiếu combination.

Các câu hỏi kiểm:

~~~text
Document category/type nào?
Item category nào được phép?
Mua trực tiếp hay copy/reference từ PR?
Product type group có ảnh hưởng quy trình không?
App/API có hỗ trợ tổ hợp đó không?
Có quy tắc nghiệp vụ bổ sung không?
~~~

Đừng chọn item category khác chỉ để vượt lỗi “not allowed”. Nếu nhu cầu là subcontracting, đổi sang Standard mà không có quy trình components to be provided có thể làm sai bản chất giao dịch.

### 2.5. Giới hạn Standard không đồng nghĩa chỉ mua hàng vật chất

Trong lean services, một planned service có thể được mua bằng Standard item với product type group Service. Do đó cấu hình type chỉ cho Standard chưa đủ để bảo đảm “chỉ được mua vật tư”.

Nếu chính sách muốn loại dịch vụ khỏi một type, cần kiểm thêm product type/scope, master data và validation/authorization được triển khai. Không gán toàn bộ trách nhiệm đó cho allowed item categories.

Đây là một ca âm hữu ích: tạo planned lean service Standard trong type được kỳ vọng “chỉ vật tư”, xem lớp kiểm soát thực sự có chặn không. Nếu type chưa có quy tắc đó, ghi khoảng trống thiết kế thay vì kết luận SAP làm sai.

## 3. Item category: bản chất xử lý của từng dòng

### 3.1. Những câu hỏi nó chi phối

Item category giúp xác định liệu dòng:

- Có cần/cho phép material number không.
- Có cần/cho phép account assignment không.
- Có được quản lý stock theo quy trình không.
- Có GR hoặc IR theo cơ chế nào.
- Cần dữ liệu chuyên biệt như components của subcontracting hay limits của một loại dịch vụ.

SAP mô tả các đặc tính tại [Item Category](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/a37eb65334e6b54ce10000000a174cb4.html).

Không suy mọi indicator sẽ có cùng giá trị cho tất cả items cùng category. Dữ liệu master, account assignment, process variant và cấu hình còn tác động đến giá trị được phép/default của từng trường.

### 3.2. Các nhóm nghiệp vụ thường gặp

| Nhóm item | Ý nghĩa chính | Điểm không được bỏ qua |
|---|---|---|
| Standard | Mua ngoài theo luồng thông thường; có thể stock hoặc consumption | Account assignment/product type/GR-IV thực tế |
| Consignment | Hàng thuộc supplier trong stock ký gửi theo quy trình | Nhận vào consignment chưa đồng nghĩa có công nợ invoice PO thông thường |
| Subcontracting | Supplier làm sản phẩm với components được cung cấp theo thiết kế | Components, stock at subcontractor, consumption và receipt |
| Stock transfer | Mua/chuyển giữa plants theo quy trình STO | Supplying plant, delivery/billing và cùng/khác company |
| Third-party | Supplier giao theo kịch bản bên thứ ba | Sales/customer reference, account assignment và luồng GR/IR hỗ trợ |
| Traditional service | External services với cấu trúc/acceptance truyền thống | Không đồng nhất với lean service Standard |
| Traditional limit | Mua theo giới hạn trong mô hình truyền thống | Không áp nguyên rules của nó cho Enhanced Limit |
| Enhanced Limit | Unplanned material/service theo scope hiện hành | Expected/overall limit, period, acceptance/IR và app support |

Bảng là bản đồ quyết định; không phải danh sách mọi combination được phép. Một kịch bản stock transfer intercompany có invoice/billing khác với STO nội bộ thông thường; không viết “mọi stock transfer không có invoice”.

### 3.3. Không đổi semantics item category bằng cách đổi nhãn

Trong cấu hình Purchasing truyền thống được SAP mô tả, core behavior của item categories là nội dung hệ thống; có thể điều chỉnh external representation/description theo phạm vi, nhưng không tạo một semantics mới chỉ bằng mã hoặc tên hiển thị.

Tham khảo [Creating and Using Document Types in Purchasing](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/creating-and-using-document-types-in-purchasing_f151c174-799f-49fd-bafd-0bd369d2857c).

Điều này khác account assignment category, nơi một số môi trường cho tạo/copy controls theo cơ chế được hỗ trợ. Không nói “copy item category Z để biến Standard thành Subcontracting” nếu công cụ/sản phẩm không có chức năng đó.

Một external key được đổi không làm mất yêu cầu mapping ở integration. Ghi internal meaning cùng external representation trong tài liệu.

### 3.4. Item category không phải material type

Một material master có material type, valuation class, procurement data và nhiều thuộc tính. PO item category là quyết định giao dịch. Một material có master vẫn có thể được mua trực tiếp để cost center tiêu dùng nếu quy trình hỗ trợ.

Ngược lại, dòng không có material number có thể vẫn là Standard consumption với short text/material group và account assignment thích hợp. Không gán tất cả dòng không có material number vào dịch vụ.

Product type group cũng cần phân biệt: “Material” hoặc “Service” mô tả nhóm sản phẩm trong các scope liên quan, không thay cho account assignment category.

### 3.5. Đọc combination, không học từng mã riêng lẻ

Ví dụ thông thường:

~~~text
Standard + không account assignment + stock material
  → mua vào stock theo quy trình.

Standard + Cost Center + material hoặc text item hợp lệ
  → mua dùng trực tiếp cho cost center theo quy trình.

Standard + Service product type group + Cost Center
  → có thể là planned lean service, nếu scope/app hỗ trợ.
~~~

Ba dòng có cùng Standard nhưng không cùng tác động nhận hàng/kế toán. Khi nghiệm thu, giữ đủ field và follow-on documents.

## 4. Account assignment category: loại đối tượng nhận giá trị

### 4.1. Category và details là hai tầng

| Tầng | Ví dụ |
|---|---|
| Account assignment category | Cost Center |
| Account assignment object | CC-OFFICE-02 cụ thể |
| G/L account | Tài khoản chi phí được xác định/nhập theo cấu hình |
| Distribution line | 60% CC-A, 40% CC-B nếu multiple assignment được dùng |
| Follow-on posting | Giá trị thực sự vào đúng account/object ở GR/IR |

Nhập K mà thiếu cost center không phải account assignment hoàn chỉnh. Có cost center nhưng thuộc sai company hoặc hết hiệu lực cũng chưa hợp lệ.

SAP trình bày vai trò category và dữ liệu cần nhập tại [Account Assignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/cd7eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

### 4.2. Các ví dụ phổ biến

| Category thường gặp | Ý nghĩa thông thường | Details phải kiểm theo cấu hình |
|---|---|---|
| K — Cost Center | Chi phí tiêu dùng cho cost center | Cost center, G/L và dữ liệu tổ chức/hiệu lực |
| F — Order | Thu vào order thích hợp | Order, account và trạng thái/loại order được phép |
| A — Asset | Mua cho asset | Asset main/subnumber, transaction/integration data tương ứng |
| P — Project | Gán cho project/WBS theo phương pháp | WBS/account, consumption/stock context và status |
| U — Unknown | Chưa xác định account assignment ở bước được cho phép | Điều kiện phải hoàn thiện trước bước tiếp theo |

Các mã trên là ví dụ chuẩn thường dùng trong đúng trường account assignment category. Không coi chúng là danh sách bắt buộc của mọi app hoặc mọi business scenario.

Order category F không tự nghĩa là “production order duy nhất”; order có nhiều loại, và hệ thống cần object phù hợp. Project P không tự bao gồm mọi kiểu valuated project stock; các account assignment/special stock settings khác phải được kiểm riêng.

### 4.3. Blank không có nghĩa không có kế toán

Với mua stock không account assignment trực tiếp, tài khoản inventory/GR-IR vẫn được xác định theo cơ chế accounting của quy trình. Không cần cost center trên PO không có nghĩa hàng miễn phí hoặc không có journal entry.

Ngược lại, category K không có nghĩa ngay lúc lưu PO đã post chi phí và công nợ. PO có thể tạo commitment theo configuration, còn actual posting ở GR/IR hoặc bước liên quan. Commitment không phải actual cost.

Không gộp account assignment category với automatic account determination. Category góp phần điều khiển; tài khoản cụ thể còn phụ thuộc master/configuration, chart of accounts, valuation/account grouping và transaction context.

### 4.4. Asset và project không phải expense cost center đổi tên

Mua asset có thể tạo giá trị tài sản theo tích hợp FI-AA, không phải expense cost center trực tiếp. Mua project cần đúng WBS và phương pháp stock/consumption của triển khai.

Khi trường G/L không được nhập thủ công hoặc không hiển thị, cần đọc derivation của quy trình. Không ép mọi category đều có cùng nhóm field required như K.

Status, validity, company/controlling context và quyền của object cần được kiểm. Đừng chọn một cost center khác chỉ vì asset/WBS đang bị chặn; đó là thay đổi người nhận giá trị, cần quyết định nghiệp vụ đúng.

### 4.5. Unknown là trì hoãn có điều kiện

U cho phép chưa biết đối tượng nhận ở một số bước/kịch bản, không phải một cách bỏ mọi kiểm soát. Phải xác định:

- Loại item/document nào cho phép.
- Bước nào bắt buộc giải quyết unknown.
- Actor nào có quyền hoàn thiện.
- Dữ liệu nào phải có trước acceptance/invoice.
- Giá trị cuối được phân bổ và kiểm ở đâu.

Trong lean service entry API, SAP có điều kiện yêu cầu account assignment category khi reference PO dùng Unknown. Tham khảo [Account Assignments — Lean Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb9f1469daf04bd894ab2167f8132a1a/51ecba02046e4ab080e96bc4efe3ee06.html).

Không kết luận Unknown luôn được giữ tới invoice hoặc luôn phải giải quyết ngay tại PO cho mọi dịch vụ. Chốt đúng flow và channel được triển khai.

## 5. Mã hiển thị, mã nội bộ và collision

### 5.1. Cùng ký tự, khác trường

| Ký tự | Khi ở item category | Khi ở account assignment category |
|---|---|---|
| K | Thường là Consignment trong external representation chuẩn | Thường là Cost Center |
| U | Thường là Stock Transfer trong external representation chuẩn | Thường là Unknown |
| Blank | Thường là Standard | Không account assignment trực tiếp trong các case stock phù hợp |

Do đó “PO dùng K” chưa đủ thông tin. Báo cáo, ticket và hướng dẫn cần tên trường, description và channel.

Một dòng item category K không trở thành cost-center purchase chỉ vì người đọc nhớ K. Nếu cố nhập cost center vào consignment item không hỗ trợ account assignment đó, lỗi combination là đúng cần xử lý theo bản chất mua.

### 5.2. Một ví dụ internal/external representation

Tài liệu Purchase Order OData V 4 của SAP phân biệt internal symbol dùng cho service với external symbol hiển thị ở classic app. Ví dụ:

| Ý nghĩa | Internal symbol trong API được dẫn | External symbol ví dụ |
|---|---|---|
| Standard | 0 | Blank |
| Subcontracting | 3 | L |
| Third-party | 5 | S |
| Enhanced Limit | A | E |
| Consignment | 2 | K |

Nguồn: [Purchase Order — OData V 4](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/c89eec80ec2043d980cb7b8c89e0a00a.html).

Bảng chỉ giải thích representation của API được dẫn. Việc một category có trong bảng mapping không tự chứng minh mọi operation/release của service hỗ trợ nó. Phải đọc phạm vi hỗ trợ và restrictions của đúng version.

Không gửi chữ L lấy từ GUI vào field yêu cầu internal symbol 3. Cũng không đổi mọi blank thành 0 trong mọi API: một inbound SOAP/API khác có thể định nghĩa representation riêng.

### 5.3. Unknown, blank và omitted trong tích hợp

Ba giá trị có thể khác nghĩa:

~~~text
Account assignment category Unknown: một category có semantics.
Blank category: không gán trực tiếp theo case được phép.
Field omitted trong request: có thể không truyền/không đổi/default theo operation.
~~~

Không chuẩn hóa cả ba về null. Với PATCH/update, missing field không tự là clear; cần contract của API. Với create, default và mandatory checks cũng khác.

Khi lưu bằng chứng, giữ payload field/value đã giảm dữ liệu nhạy cảm, response và readback description. HTTP thành công không đủ nếu readback đã thành category khác ngoài ý định.

## 6. Tổ hợp được phép và field selection

### 6.1. Ba lớp kiểm phải cùng thỏa

~~~text
Document category/type cho phép item category?
Item category cho phép account assignment category?
Details/indicators/master data phù hợp với combination đó?
~~~

Sau đó còn phải có app/API support, authorization, workflow và điều kiện follow-on. Một combination đúng về Customizing không tự có trong mọi giao diện.

Trong các môi trường phù hợp, SAP cung cấp cấu hình combination item categories/account assignment categories và controls của account assignment category. Tham khảo [Creating Account Assignment Categories](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/creating-account-assignment-categories_a6fe21e0-ed51-4041-a5ba-12bdd7a9753c).

Không bật combination hàng loạt để hết lỗi. Nó mở quy trình chưa chắc có dữ liệu/kế toán/hậu kiểm phù hợp.

### 6.2. Vì sao trường bị ẩn, chỉ xem hoặc bắt buộc?

Field status có thể chịu nhiều nguồn:

- Transaction/action và trạng thái chứng từ.
- Document type/field selection key.
- Item category.
- Account assignment category.
- Function authorization.
- Release status và các controls khác trong scope.

SAP mô tả các nhóm này tại [Configuring the Screen Layout of Purchasing Documents](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/configuring-the-screen-layout-of-purchasing-documents_b1529c29-3843-43d1-85e6-c3e5e883511c).

Không kết luận thiếu quyền chỉ vì field biến mất khi đổi item category. Không kết luận field optional ở một màn hình thì backend sẽ cho ghi thiếu trong mọi channel.

### 6.3. Không chữa mandatory field bằng cách che field

Nếu category yêu cầu cost center mà field bị ẩn bởi cấu hình khác, cần tìm xung đột và thiết kế đúng. Che field không làm mất ý nghĩa nhận chi phí; default chưa được duyệt cũng không giải quyết vấn đề.

Khi phân tích, ghi field status hiệu lực trong đúng action/create/change/display. Một field readonly sau GR/IR có thể do lịch sử đã phát sinh, không phải type thiết kế sai.

Không ghi một quy tắc “document type luôn thắng mọi thứ” cho mọi field. Xác định controls và restrictions thực tế; core process của item category không bị biến đổi chỉ bằng một cờ ở account assignment category.

## 7. GR, valuation và invoice: những cờ phải đọc cùng category

### 7.1. Các cờ có ý nghĩa khác nhau

| Trường/khái niệm | Câu hỏi |
|---|---|
| Goods Receipt expected | Có dự kiến/cho phép bước nhận theo flow không? |
| GR Non-Valuated | Bước nhận đó có cập nhật giá trị kế toán theo mô hình không? |
| Invoice Receipt expected | Có bước invoice trong flow này không? |
| GR-Based Invoice Verification | Invoice dựa theo từng receipt liên quan ra sao? |
| Service-Based Invoice Verification | Có dùng cơ sở service theo quy trình được hỗ trợ không? |
| Delivery Completed | Có còn kỳ vọng nhận tiếp theo chỉ báo/trạng thái không? |
| Final Invoice | Có còn kỳ vọng invoice tiếp theo chỉ báo/trạng thái không? |

GR Non-Valuated không có nghĩa không nhận hàng; nó khác việc không có GR. GR-Based IV không đồng nghĩa đơn giản với “đã chọn GR”. Final Invoice cũng không tự là bằng chứng invoice đã được thanh toán.

Các indicators phải phù hợp item category, account assignment, service model và scope. Đừng sao chép cờ của stock item sang một limit service rồi coi cả hai cùng luồng.

### 7.2. Stock và direct consumption

Trong case stock được định giá thông thường:

~~~text
PO stock
  → GR: inventory/GR-IR theo account determination
  → IR: GR-IR/vendor theo valuation và điều kiện thực tế
  → xuất dùng sau đó mới quy về đối tượng tiêu dùng nếu có.
~~~

Trong case direct consumption có valuated GR:

~~~text
PO account-assigned
  → GR: consumption/asset/đối tượng phù hợp và GR-IR theo thiết kế
  → IR: clearing/vendor và các chênh lệch theo quy trình.
~~~

Các dòng trên là sơ đồ nguyên lý, không phải hướng dẫn tài khoản số hoặc bút toán áp dụng mọi scenario. Thuế, price differences, delivery costs, currency, asset và stock valuation có thể tạo thêm dòng.

Khi PO dùng K, kiểm cost center thực sự trên posting, không chỉ field ở PO. Khi PO stock không K, kiểm inventory đúng, không đánh lỗi vì journal không có cost center tiêu dùng.

### 7.3. Non-valuated GR và thời điểm ghi chi phí

Với một account-assigned PO phù hợp có non-valuated GR, bước nhận vẫn ghi quantity/history theo quy trình nhưng không tạo value posting như valuated GR. Expense/account assignment được ghi ở invoice theo cơ chế tương ứng.

SAP mô tả khác biệt tại [Invoices for Purchase Orders with Account Assignment](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html).

Vì vậy một report actual cost center chưa có chi phí sau non-valuated GR có thể đúng. Không post thêm một manual expense để “bù” trước khi hiểu thời điểm hạch toán, nếu không invoice có thể làm ghi hai lần.

Ngược lại, một commitment hoặc expected value trên PO không thay cho actual posting. Chốt value type và cutoff khi đối chiếu.

### 7.4. GR/IR còn số dư không tự do category sai

Số dư có thể do partial GR, partial invoice, price/quantity difference, reversal, delivery costs hoặc thời gian ghi nhận. Truy PO history và từng item.

Nếu category/account assignment đã sai về bản chất, phải sửa theo quy trình phù hợp lịch sử. Nhưng không đổi K thành blank chỉ để GR/IR report hết chênh; đó có thể làm đổi nơi nhận giá trị.

Delivery Completed/Final Invoice là controls của item, không phải nút xóa mọi số dư kế toán. Cần clearing/correction đúng nghiệp vụ khi thực sự có sai lệch.

## 8. Nhiều account assignments trên một item

### 8.1. Một category, nhiều đối tượng phù hợp

Ví dụ một dịch vụ dùng chung cho hai cost centers:

~~~text
Item category: theo service model phù hợp.
Account assignment category: Cost Center.
Line 1: CC-A,60%.
Line 2: CC-B,40%.
~~~

Đây là một item với hai assignment lines, không phải hai PO items hoặc hai invoice độc lập. Tổng phân bổ phải khớp basis được chọn.

Không giả định multiple assignment cho phép trộn tùy ý asset, order và cost center trong cùng một category. Những tổ hợp được hỗ trợ cần kiểm theo sản phẩm và object.

### 8.2. Basis và partial distribution

Có thể phân bổ theo quantity, percentage hoặc amount nếu chức năng/combination hỗ trợ. Phải ghi thêm cách phân bổ khi receipt/invoice chỉ một phần:

- Proportional: phân bổ theo tỷ lệ của basis.
- Sequential/progressive: lấp các assignment theo thứ tự hoặc cơ chế được cấu hình.
- Điều chỉnh hợp lệ ở follow-on document trong scope hỗ trợ.

Không lấy toàn bộ PO allocation amounts áp vào mỗi partial receipt. Nếu item 2.000.000 chia 60/40, một receipt 1.200.000 theo proportional chỉ chia 720.000/480.000.

Các field/enum tích hợp cần đọc theo đúng API. SAP mô tả distribution trong [PurchaseOrderRequest_In — AccountAssignment](https://help.sap.com/docs/SAP_S4HANA_CLOUD/bb9f1469daf04bd894ab2167f8132a1a/e3f223d0d63a4e1799e9a9264eb36441.html). Không chuyển các số enum của service đó sang mọi giao diện khác.

### 8.3. Valuated và non-valuated GR với multiple assignment

Không khẳng định mọi multiple assignment đều bắt buộc non-valuated GR. Một số combination hỗ trợ valuated GR; account assignment category và process restrictions vẫn cần được kiểm.

Tài liệu [Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html) mô tả cả hai cách và các giới hạn. Chỉ chọn setup đúng scope/release và category.

Với case valuated GR, đối chiếu receipt value được phân bổ; với non-valuated GR, đối chiếu quantity/history rồi value tại invoice. Không đánh lỗi vì chưa có accounting amount trên bước không định giá.

### 8.4. Thay distribution không tự sửa chứng từ đã post

Sau khi có receipt/invoice, khả năng đổi category, account assignments và distribution bị giới hạn theo trạng thái, lịch sử, channel và quy trình. Không coi việc sửa PO mới sẽ tự cập nhật mọi posting cũ.

Nếu cần điều chỉnh dữ liệu đã ghi, xác định documents gốc, reversal/correction hoặc công cụ redistribution được hỗ trợ. Có trường hợp chỉ future follow-on được nhận rule mới.

Không sửa direct database hoặc xóa account assignment line đã có history để làm report khớp. Lưu mapping và audit của cách sửa được phê duyệt.

### 8.5. Grain báo cáo

Một PO item có value 2.000.000, hai assignment lines 60/40 và hai receipts không tạo tổng PO 8.000.000. Giá trị header/item có thể lặp khi join nhiều tầng.

Đối chiếu theo grain:

| Measure | Grain thích hợp |
|---|---|
| PO item value | Một PO/item |
| Assignment planned amount | Một PO/item/assignment line |
| Receipt amount phân bổ | Receipt/item/assignment context |
| Invoice amount phân bổ | Invoice/item/assignment context |
| PO history | Theo event/document/item, không cộng mọi loại như cùng measure |

Không dùng DISTINCT amount để xóa trùng: hai assignment có thể hợp lệ cùng amount. Dùng khóa và quan hệ đúng.

## 9. Dịch vụ truyền thống, lean services và limit

### 9.1. Không gọi mọi dịch vụ là item category D

Traditional external services có cấu trúc/service specifications và acceptance tương ứng, thường thấy external item category D trong nội dung chuẩn liên quan.

Lean services dùng mô hình khác. Planned lean services có thể dùng PO Standard item với product type group Service; unplanned lean services có thể dùng Enhanced Limit. Vì vậy cùng từ “dịch vụ” chưa quyết định mã item category.

SAP có ví dụ planned service liên quan Standard PO item và unplanned service liên quan limit item tại [Pricing in Manage Service Entry Sheets — Lean Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/0a54c6311644422180ecfde2d3c25b14.html).

Không trộn PO item category với item category N của component trong maintenance order. Cùng nhãn “non-stock/service” ở một đối tượng khác cần mapping, không phải cùng field.

### 9.2. Expected value và overall limit

Với Enhanced Limit trong scope phù hợp:

- Expected value là giá trị dự kiến của người mua.
- Overall limit là mức tối đa của item.
- Cần performance period/validity phù hợp.
- Chi tiết thực hiện/acceptance có thể được xác định ở SES theo flow.
- Account assignment và kiểm budget/approval vẫn cần giải quyết.

Expected không phải một amount đã nhận, đã invoice hoặc đã chi tiền. Overall limit không phải giá trị actual để cộng vào chi phí.

Tài liệu [Manage Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/38cbf557c328be12e10000000a4450e5.html) mô tả các options Enhanced Limit, gồm các flow có hoặc không SES theo controls được hỗ trợ. Không gán rule “mọi E item không có GR/SES” từ traditional Limit sang Enhanced Limit.

### 9.3. Giới hạn của bài test

MMP-02 chọn lean service có SES/acceptance trong môi trường hỗ trợ. Không dùng nhánh không SES để bỏ qua nghiệm thu nghiệp vụ chỉ vì dễ post invoice.

Nếu triển khai thực chỉ có traditional service, dựng fixture tương đương theo mô hình đó và ghi khác biệt; không đổi mã D thành blank mà giữ nguyên service package/payload cũ.

Để nghiệm thu, cần tên service model, item/product type, account assignment, receipt/IV settings, acceptance workflow và channel. Một ảnh PO “Service” không đủ.

### 9.4. Unknown trong dịch vụ cần đóng ở đúng bước

Nếu PO được phép Unknown nhưng tới SES phải có Cost Center/Order/Project cụ thể, kiểm:

1. Actor được cấp quyền nhập assignment.
2. Các field category/object/G/L cần thiết được cung cấp.
3. Tổng phân bổ và object validity đúng.
4. Acceptance/invoice không bỏ qua dữ liệu bắt buộc.
5. Posting cuối vào đúng đối tượng.

Không tự gán một default cost center “tạm” để qua validation rồi không có kế hoạch điều chỉnh. Cách đó làm chứng từ hợp lệ kỹ thuật nhưng sai owner chi phí.

### 9.5. Acceptance không phải supplier invoice/payment

SES được tạo chưa chắc đã được duyệt/chấp nhận. Acceptance có thể là mốc kích hoạt các bước receipt/accounting theo flow; invoice và payment là các nghiệp vụ khác.

Trong bài nộp, giữ các trạng thái riêng: PO approved, SES created/accepted, invoice posted/blocked, payment nếu có. Không ghi “đã thanh toán dịch vụ” chỉ vì có SES hoặc invoice.

## 10. Tham chiếu PR, sửa chứng từ và quyền thao tác

### 10.1. PR và PO không chỉ copy cùng mã

Khi tạo PO tham chiếu PR, cần kiểm linkage giữa document types và item categories. PR Standard có thể chuyển sang một PO process khác khi cấu hình cho phép và nghiệp vụ đúng; không tự suy mọi trường được copy không đổi.

SAP mô tả mapping và một số controls tại [Customizing Document Types in Purchasing](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/customizing-document-types-in-purchasing).

Bộ đối chiếu cần có source PR/item, source category/assignment, target PO type/item/category/assignment và lý do thay đổi nếu có.

Không tự bỏ account assignment ở PO khi PR đã có chỉ vì một mapping default làm blank. Phải xác nhận điều đó có đúng nhu cầu stock/consumption và control được phê duyệt không.

### 10.2. Sai khác giữa UI và API

Nếu GUI tạo được nhưng API không tạo được, kiểm:

- Service/version có hỗ trợ document type/category không.
- Internal/external representation đúng chưa.
- Create/update operation và mandatory fields.
- Product type, account assignments và distribution nodes.
- Role/communication user scope.
- Default/derivation và enhancement khác nhau theo channel.
- Response details và readback, không chỉ HTTP tổng.

Không nới allowed combination toàn hệ thống để chữa một payload dùng sai symbol. Cũng không coi UI optional là API có thể omit.

### 10.3. Sửa trước và sau follow-on

Trước có history, một số field có thể đổi nếu field selection và rules cho phép. Sau GR/SES/IR, category hoặc details có thể bị khóa/giới hạn.

Khi cần đổi K sang A hoặc blank sang F sau posting, đặt câu hỏi nghiệp vụ trước: đang sửa sai đối tượng gốc, thay mục đích sử dụng hay cần mua một item mới? Chọn reversal/correction/new item theo quy trình thực tế, không ép sửa field readonly.

Một field đã được duyệt thay đổi có thể tác động workflow restart/output theo configuration. Không giả định luôn tự restart hay luôn giữ approval; thu trạng thái thực tế và kiểm yêu cầu của tổ chức.

### 10.4. Quyền và combination là hai vấn đề khác nhau

Người dùng bị từ chối có thể do authorization; item category không available có thể do allowed combination hoặc app support. Một cost center không hiện có thể do validity, filter hoặc quyền.

Dùng actor có scope đúng để phân loại, không mượn credentials. Admin tạo được không thay bằng chứng buyer tạo được. Không cấp role rộng để chữa một object master bị thiếu.

Workflow approval cũng không thay quyền post GR/SES/invoice. Người duyệt PO không tự có mọi quyền kế toán của các follow-on documents.

## 11. Tình huống giả lập MMP-02

### 11.1. Bối cảnh và tổ chức

MMP-02 là dữ liệu học tập độc lập, không phải bộ dữ kiện của một module khác. Dùng VND, không thuế/FX/freight/discount/price difference; quantity và net value chính xác như đã cho. Không dùng supplier, asset hoặc tài khoản ngân hàng thật.

| Tham số | Giá trị mô tả |
|---|---|
| Company | CP20 |
| Plant | P210 |
| Purchasing organization | PO20 |
| Purchasing group | G20 |
| Supplier giả lập | SUP20 |
| Kỳ thử | 05/2027 |
| Nhóm chứng từ | GOODS, PLANNED-SERVICE, LIMIT-SERVICE |
| Mục tiêu | Chọn đúng categories, receiver và follow-on behavior |
| Cập nhật bên ngoài | Không gửi supplier/output thật; chỉ môi trường thử |

Các mã phải map sang master/organization được cấp. Bài không cho số G/L, asset main/subnumber thực tế, order ID hay WBS internal ID; người thực hành dùng fixture giả được phê duyệt và ghi mapping, không tự nhận mã mô tả đã tồn tại.

Ba nhóm chứng từ là nhãn ca. Không bắt buộc phải có ba document types khác nhau nếu thiết kế thực dùng một type; cũng không ép gộp cả ba vào một header khi channel/supplier/organizational/process constraints không phù hợp.

### 11.2. Nhóm GOODS

| Item ca | Nhu cầu | Quantity × net price | Net value |
|---|---|---|---:|
| 10 | MAT-S mua vào stock |100 EA ×10.000/EA |1.000.000 |
| 20 | MAT-C có master, dùng ngay cho cost center CC-OFFICE |40 EA ×25.000/EA |1.000.000 |
| 30 | Vật tư dùng trực tiếp cho order ORD-MAINT |5 EA ×100.000/EA |500.000 |
| 40 | Thiết bị mua cho asset ASSET-DEMO |1 EA ×12.000.000/EA |12.000.000 |
| 50 | Vật tư dùng cho WBS WBS-DEMO theo consumption |8 EA ×500.000/EA |4.000.000 |
| **Tổng** | | |**18.500.000** |

Categories kỳ vọng theo mô hình phổ biến đã map:

| Item | Item category | Account assignment | Dữ liệu cần kiểm |
|---|---|---|---|
| 10 | Standard | Blank trong case stock | Material, plant, valuation, storage/receipt data |
| 20 | Standard | Cost Center, ví dụ K | CC-OFFICE và account/object validity |
| 30 | Standard | Order, ví dụ F | ORD-MAINT, type/status và account theo cấu hình |
| 40 | Standard | Asset, ví dụ A | Asset/subnumber và integration data cần thiết |
| 50 | Standard | Project, ví dụ P | WBS-DEMO, consumption settings và account |

Tất cả items cùng Standard không làm chúng cùng nơi nhận giá trị. MAT-C có material number vẫn là direct consumption của item 20. Không chọn item category K cho item 20 chỉ vì account assignment phải là Cost Center.

GOODS chọn valuated GR và IR phù hợp từng item trong scope hỗ trợ. Case không tính các kỹ thuật tài sản phức tạp hoặc thuế. Expected của item 40 là giá trị vào asset/đối tượng FI-AA đúng theo design, không ép một expense G/L như item 20.

### 11.3. Nhóm PLANNED-SERVICE

Dùng planned lean service trong scope hỗ trợ:

~~~text
Item: 10.
Product type group: Service theo representation của channel.
Item category: Standard theo lean service model.
Account assignment category: Cost Center.
Quantity: 10 H.
Net price: 200.000 VND/H.
Net value: 2.000.000 VND.
Distribution: proportional 60% CC-A,40% CC-B.
Receipt/acceptance: SES được duyệt theo flow đã chốt.
Invoice: tham chiếu cơ sở đã được phép.
~~~

Fixture cần có service/product hoặc text theo phương án được hỗ trợ, period, account mapping và approval actors. Không gắn service package truyền thống D vào payload lean Standard rồi coi là tương đương.

Lần 1 chấp nhận 6 H, value 1.200.000; lần 2 chấp nhận 4 H, value 800.000. Invoice đúng giá trị đã chấp nhận, không chênh giá. Không tính payment trong case.

### 11.4. Nhóm LIMIT-SERVICE

Dùng Enhanced Limit cho unplanned lean service:

~~~text
Expected value: 3.000.000 VND.
Overall limit: 4.000.000 VND.
Performance period: 01/05–31/05/2027.
Account assignment: Project/WBS-DEMO phù hợp flow.
Service model: nhánh có SES/acceptance.
~~~

Các acceptance hợp lệ của baseline:

- SES-L1: 1.800.000.
- SES-L2: 1.000.000.
- Tổng accepted:2.800.000, invoice tương ứng theo flow.

Ca âm trên bản sao: đề xuất thêm 1.300.000 làm cumulative 4.100.000, vượt overall limit 4.000.000. Phải bị ngăn theo kiểm soát được thiết kế; không ghi accepted amount 4.100.000 rồi gọi là đã được duyệt bởi chỉ một approver.

Remaining overall capacity sau baseline là 1.200.000. Expected 3.000.000 không phải accepted amount; phần chưa đạt expected cũng không tự là liability.

Case không yêu cầu chi dưới overall nhưng vượt expected được tự động chấp nhận. Hành vi đó còn policy, budget, approval và restrictions; cần thiết kế ca riêng nếu muốn kiểm.

### 11.5. Các nhánh âm và baseline riêng

- Gán Cost Center nhưng bỏ CC.
- Nhập cost center hết hiệu lực/không đúng context.
- Dùng Consignment item nhưng cố account assignment K của direct consumption.
- Dùng GUI external symbol trong API yêu cầu internal symbol.
- Chọn traditional D cho payload lean service.
- Split 60/30 thiếu 10%.
- Gửi receipt/invoice vượt limit theo nhánh được kiểm soát.
- Sửa category sau posting ngoài cách được hỗ trợ.

Chạy trên fixture/bản sao, giữ request/actor/time và readback. Không cộng các lần thử lỗi vào số tiền mua của baseline.

## 12. Chạy và đối chiếu MMP-02

### 12.1. Preflight dữ liệu

| Kiểm | Kết quả cần có |
|---|---|
| Organization | Supplier/plant/purchasing org/company tương thích theo design |
| Material/service | Master hoặc text model hợp lệ cho item |
| Receiver | Cost center/order/asset/WBS tồn tại, đúng status/validity/context |
| G/L determination | Nguồn đề xuất/nhập có căn cứ, account phù hợp |
| Categories | Type→item và item→account combinations được phép |
| Channel | GUI/Fiori/API hỗ trợ các features đang thử |
| Receipt/IV | GR/Non-Valuated/IR/GR-Based/Service-Based theo flow đã chốt |
| Workflow | Người tạo/duyệt/nhận/posting map rõ |
| Baseline | Không history ngoài case, không output thật |

Nếu không có fixture asset/WBS hoặc một app không hỗ trợ, đánh BLOCKED/ngoài phạm vi có căn cứ. Không thay bằng cost center để đánh PASS cho asset/project.

### 12.2. Tạo và đọc lại PO

1. Chọn document category/type thực tế.
2. Tạo từng item, đọc đúng tên trường category.
3. Nhập receiver/details và indicators.
4. Thực hiện validation/check của app.
5. Lưu/submit theo quyền và workflow.
6. Đọc lại PO/item/account assignment nodes.
7. Kiểm giá trị, status, schedule/performance period và references.
8. Lưu evidence riêng cho từng item.

Lưu thành công là kết quả kỹ thuật của create, chưa phải end-to-end PASS. Cần kiểm follow-on và postings đúng nơi nhận.

Một header output hoặc approval log không thể thay evidence account assignment line. Đừng chỉ chụp overview trong khi category/details bị ẩn bởi layout.

### 12.3. GOODS: kiểm nhận và invoice

Với các giả định valuated receipt đúng giá của case:

| Item | Giá trị nhận/IR baseline | Điểm nhận giá trị phải kiểm |
|---|---:|---|
| 10 |1.000.000 |Inventory/stock valuation đúng, không expense CC-OFFICE ở bước này |
| 20 |1.000.000 |Consumption vào CC-OFFICE đúng account |
| 30 |500.000 |Actual cost vào ORD-MAINT phù hợp |
| 40 |12.000.000 |Asset acquisition/integration đúng ASSET-DEMO |
| 50 |4.000.000 |Consumption vào WBS-DEMO đúng context |
| **Tổng** |**18.500.000** |Không nhân amount theo account assignment/history rows |

Các journal có thể thêm clearing/offset lines; không cộng cả Nợ và Có của journal như chi phí mua hai lần. Invoice cùng giá không tạo thêm một lần expense đầy đủ nếu valuated GR đã ghi; cần đối chiếu GR-IR/vendor và các dòng theo design.

Đây không phải hướng dẫn tài khoản số. Với asset/project, đọc subledger/object evidence cần thiết. Nếu actual khác vì cấu hình valuation khác giả định, ghi nguyên nhân và không giả PASS.

### 12.4. PLANNED-SERVICE: proportional distribution

| Acceptance | Value | CC-A 60% | CC-B 40% |
|---|---:|---:|---:|
| 6 H lần 1 |1.200.000 |720.000 |480.000 |
| 4 H lần 2 |800.000 |480.000 |320.000 |
| **Tổng** |**2.000.000** |**1.200.000** |**800.000** |

Kiểm SES quantity/price, acceptance state và account assignment tại mốc được flow sử dụng. Nếu chọn valuated receipt, đọc value allocation ở receipt; nếu scope dùng non-valuated flow, đọc value ở invoice và vẫn giữ quantity/history.

Không giả định hai receipt đều phải nhận full planned allocation 1.200.000/800.000. Làm vậy sẽ double count. Nếu actual dùng sequential thay proportional, đó là khác setting/expected, không tự coi bảng trên là sai phép tính.

### 12.5. LIMIT-SERVICE: kiểm cap và actual riêng

~~~text
Expected 3.000.000.
Overall 4.000.000.
Accepted 1.800.000+1.000.000 =2.800.000.
Remaining overall 4.000.000-2.800.000 =1.200.000.

Ca âm:
2.800.000+1.300.000 =4.100.000 >4.000.000.
Không được accepted trái kiểm soát.
~~~

Sau ca âm, đọc lại SES/status, cumulative accepted và invoice history. Không chỉ nhìn error; có thể cần kiểm draft hoặc phần đã tạo trước validation. Accepted baseline phải giữ 2.800.000 nếu ca âm không có thay đổi được phép.

Không cộng overall 4.000.000 vào actual cost. Nó là control ceiling của item, không phải hàng/dịch vụ đã nhận.

## 13. Tổng đối chiếu và các con số không được cộng lẫn

### 13.1. Giá trị dự kiến khác giá trị đã thực hiện

| Chỉ tiêu của case | Phép tính | VND |
|---|---|---:|
| GOODS net order value | Các items 10–50 |18.500.000 |
| PLANNED-SERVICE net order value |10 H × 200.000 |2.000.000 |
| LIMIT-SERVICE expected value | Giá trị dự kiến |3.000.000 |
| Tổng cơ sở dự kiến mô tả |18.500.000+2.000.000+3.000.000 |23.500.000 |
| Tổng ceiling nếu dùng overall của limit thay expected |18.500.000+2.000.000+4.000.000 |24.500.000 |
| Baseline đã nhận/chấp nhận trong phạm vi |18.500.000+2.000.000+2.800.000 |23.300.000 |

Các tổng dự kiến/ceiling là phép tổng hợp nghiệp vụ của case. Một app có thể trình bày net order value và limit fields theo cách riêng; cần đọc definition trước so. Không khẳng định header mọi PO service luôn hiển thị đúng một trong các tổng trên.

Không cộng expected 3.000.000 và overall 4.000.000 cùng vào tổng mua. Chúng là hai controls của cùng limit item, không phải hai đơn hàng.

### 13.2. Tách tồn kho, tài sản và consumption

Với baseline và các giả định đã cho:

| Nhóm nhận giá trị | VND |
|---|---:|
| Inventory MAT-S |1.000.000 |
| Asset ASSET-DEMO |12.000.000 |
| CC-OFFICE từ GOODS item 20 |1.000.000 |
| Order ORD-MAINT từ item 30 |500.000 |
| WBS-DEMO từ GOODS item 50 |4.000.000 |
| CC-A từ PLANNED-SERVICE |1.200.000 |
| CC-B từ PLANNED-SERVICE |800.000 |
| WBS-DEMO từ LIMIT-SERVICE baseline |2.800.000 |
| **Tổng** |**23.300.000** |

Trong case, phần consumption vào các cost objects là 10.300.000; inventory 1.000.000 và asset 12.000.000 là các nhóm nhận giá trị khác. Không gọi toàn 23.300.000 là expense cost center.

Đây là phân loại theo giả định nghiệp vụ của bài. Kế toán thực tế cần đúng accounting principle, capitalization, account determination và integration. Không dùng bảng này làm chính sách kế toán pháp lý cho mọi doanh nghiệp.

### 13.3. Invoice không nhân đôi giá trị nhận

Nếu tất cả invoice baseline được post đúng giá đã nhận/chấp nhận, tổng vendor payable trong case là 23.300.000 trước payment, với các clearing/offset theo flow. Bài không có payment nên không kết luận payable đã tất toán.

Khi valuated GR đã ghi consumption/inventory/asset, invoice thường xử lý clearing và công nợ cùng các chênh nếu có. Không lấy “giá trị receipt 23.300.000 + giá trị invoice 23.300.000” thành 46.600.000 chi phí.

Nếu một service flow là non-valuated receipt, expense timing khác. Phải chốt value type/cutoff trước tổng; không áp hai cách ghi cùng lúc cho một item.

### 13.4. Một nhánh non-valuated để kiểm thời điểm

Trên bản sao riêng của GOODS item 20:

~~~text
Quantity 40 EA, net value 1.000.000.
Account assignment Cost Center CC-OFFICE.
Chọn non-valuated GR nếu combination hỗ trợ.
GR ghi quantity/history theo flow nhưng chưa có value posting như valuated GR.
Invoice 1.000.000 ghi giá trị theo account assignment.
~~~

Expected về tổng mua cuối cùng có thể không đổi, nhưng actual cost tại mốc ngay sau GR khác baseline valuated receipt. Không cộng nhánh này thêm vào GOODS chuẩn.

Mục tiêu là kiểm semantics của GR Non-Valuated, không thay đổi thời điểm ghi nhận của môi trường thật tùy tiện. Nếu tenant/category không hỗ trợ, ghi rõ giới hạn thay vì đổi field bằng cách ngoài quy trình.

## 14. Các quy trình đặc biệt: chọn theo bản chất mua

### 14.1. Consignment

Câu hỏi nghiệp vụ là ai sở hữu stock trước khi tiêu dùng. Trong supplier consignment chuẩn, hàng có thể ở kho doanh nghiệp nhưng vẫn thuộc supplier cho tới sự kiện tiêu dùng/chuyển quyền theo quy trình.

Do đó một receipt consignment không được coi như stock purchase thông thường đã tạo công nợ invoice PO. Cần quy trình settlement consignment phù hợp; không tự chọn IR thông thường chỉ để trả tiền.

Các điểm kiểm:

- Material và supplier consignment context.
- Item category đúng semantics và type cho phép.
- Không gán cost center direct consumption ở PO bằng một combination không hỗ trợ.
- Quantity/special stock và valuation lúc nhận.
- Sự kiện rút dùng/settlement tạo giá trị theo quy trình.
- Không suy K trong item category là K của Cost Center.

MMP-02 không có consignment receipt/settlement thực thi. Ca âm chỉ kiểm không chọn nhầm category cho nhu cầu tiêu dùng trực tiếp.

### 14.2. Subcontracting

Nhu cầu là mua sản phẩm do supplier gia công với components được cung cấp theo thiết kế. Cần kiểm components to be provided, quantities, stock at subcontractor, receipt và consumption liên quan.

Không dùng item category L như nhãn “dịch vụ thuê ngoài” cho mọi service. Một giờ bảo trì lean service và một sản phẩm gia công có components là hai quy trình khác nhau.

Item category, account assignment và receipt/IR phải phù hợp combination được hỗ trợ. Không giả định tất cả subcontracting đều blank account assignment hoặc đều có cost center. Nếu có yêu cầu multiple assignment/valuated receipt, kiểm restriction cụ thể, không áp khả năng Standard service sang subcontracting.

### 14.3. Stock transport order

STO có supplying plant và receiving plant theo thiết kế; cùng company và cross-company có thể khác về delivery, valuation, billing/invoice và account assignment.

Không lấy rule “không invoice” của một STO nội bộ để áp mọi cross-company stock transfer. Không dùng supplier ngoài giả để thay supplying plant khi flow yêu cầu plant relation.

Nếu API mua hàng thông thường không hỗ trợ STO, dùng API/app đúng scope; việc type UB có trên UI không làm service đó tự hỗ trợ. MMP-02 chỉ nêu cách phân loại, không tạo STO thiếu dữ kiện valuation.

### 14.4. Third-party

Third-party liên quan luồng supplier giao theo nhu cầu bên thứ ba và references như sales order trong kịch bản phù hợp. Không suy nó giống stock transfer hoặc direct cost-center purchase.

Cần fixture sales/customer/account assignment và quy trình receipt/invoice tương ứng. Không dùng item category S chỉ vì supplier ship-to khác địa chỉ công ty.

Mỗi quy trình đặc biệt cần expected logistics và accounting riêng. Không đánh “đã kiểm mọi item categories” khi bài chỉ tạo thành công Standard.

## 15. Quy trình cấu hình có thể kiểm chứng

### 15.1. Phiếu yêu cầu nghiệp vụ

Trước thay đổi, ghi:

~~~text
Nhu cầu mua:
Ai sở hữu hàng trước/sau receipt:
Mua stock hay trực tiếp cho đối tượng:
Material/service model:
Có quantity/price cố định hay limit:
Receipt/acceptance cần gì:
Invoice dựa cơ sở nào:
Đối tượng nhận giá trị:
Document category/type mong muốn:
Các item/account categories được phép:
Channel và release:
Workflow/output/quyền liên quan:
Tác động dự kiến đến posting/report:
~~~

Không bắt đầu bằng yêu cầu “cho nhập K ở mọi item” mà chưa biết K ở field nào và mục tiêu gì. Không mở category Unknown chỉ để bỏ qua dữ liệu master chưa chuẩn bị.

### 15.2. Cấu hình từng lớp trong môi trường được phép

Với hệ thống hỗ trợ Customizing tương ứng:

1. Chọn/copy document type theo purpose và dependent settings.
2. Chốt allowed item categories và PR→PO linkage.
3. Kiểm item category semantics/external representation.
4. Chốt account assignment categories/controls và combinations.
5. Kiểm field selection hiệu lực.
6. Chuẩn bị account determination và receiver master.
7. Kiểm GR/IR/service indicators và follow-on support.
8. Kiểm workflow, output, authorization và integration.
9. Chạy ca dương/âm trên fixture.
10. Đọc lại PO và các documents/postings liên quan.

Trong Public Edition, dùng configuration activities và scope được hỗ trợ; không mặc định có mọi transaction Customizing của Private Edition/on-premise. Không sửa bảng trực tiếp để vượt một rule hoặc app limitation.

Mục tiêu của bài là thiết kế và kiểm chứng, không cung cấp một bộ mã cấu hình hoàn chỉnh cho hệ thống chưa biết.

### 15.3. Object dùng chung và transport

Một field selection key, account assignment category hoặc validation có thể ảnh hưởng nhiều document types. Trước sửa, kiểm nơi dùng và regression scope.

Không sửa SAP-delivered content hoặc object production dùng chung chỉ để hoàn tất bài tập. Dùng môi trường và customer namespace được tổ chức cho phép; ghi change/transport reference nếu có.

Một transport cấu hình thành công không chứng minh master data, authorization, API communication và workflow đã đồng bộ. Nghiệm thu cần cả dữ liệu và hành vi tại nơi nhận.

### 15.4. Không tạo type riêng để thay kiểm quyền

Nếu muốn buyer chỉ dùng type GOODS, cần authority/control phù hợp. Một type tên “Goods only” chưa ngăn user khác đổi category hoặc service product type nếu không có rule.

Ngược lại, role không có quyền sửa category không biến một category sai thành đúng. Thiết kế process controls và access controls phối hợp, giữ ca dương nghiệp vụ cần thiết và ca âm vượt phạm vi.

## 16. Bảng chẩn đoán sai lệch

| Quan sát | Kiểm trước | Cách xử lý đúng hướng |
|---|---|---|
| Không chọn được item category | Type/category combination, channel support, product context | Kiểm rule và bản chất mua; không đổi ngẫu nhiên |
| PO type mới không nhận PR | PR→PO type/item linkage, source/target data | Bổ sung đúng mapping được duyệt |
| Chọn K nhưng field cost center không đúng | Đang ở item category hay account assignment? | Đọc tên field/description; tránh collision |
| Standard có service | Product type/service model | Không kết luận category sai chỉ vì service |
| Cost center bị mandatory nhưng field ẩn | Field selection và process requirements | Sửa xung đột cấu hình, không default sai receiver |
| Có material number nhưng post consumption | Account assignment/indicators của item | Có thể đúng direct consumption, kiểm nhu cầu |
| Blank account assignment nhưng có journal | Stock valuation/account determination | Không coi blank là không kế toán |
| Không thấy actual sau GR | Non-valuated GR, receipt status và cutoff | Kiểm timing trước khi post bù |
| Có PO nhưng chưa có expense | Commitment khác actual; chưa GR/IR phù hợp | Không cộng PO value như cost đã phát sinh |
| Invoice không dựa receipt như kỳ vọng | GR-Based/Service-Based settings và history | Chốt đúng IV basis |
| SES không có account assignment cuối | Unknown chưa được giải quyết, API fields | Hoàn thiện đúng category/object theo flow |
| Split tổng 90% | Assignment distribution sai | Chặn/sửa về đủ basis, không tự dồn phần còn thiếu vào mặc định |
| Partial receipt phân bổ khác 60/40 | Proportional/sequential setting, amount basis | Đọc rule thật, không sửa giá PO |
| Tổng report gấp đôi | Join item/assignment/history grain | Sửa aggregation, không xóa một assignment hợp lệ |
| API không nhận L/E | Internal/external symbol và support | Dùng enum đúng service/version |
| GUI được nhưng Fiori/API không được | Feature matrix, representation, roles/defaults | Dùng channel hỗ trợ hoặc sửa payload đúng |
| Sửa category sau receipt bị chặn | History/status/change rules | Chọn correction/reversal đúng, không sửa database |
| Enhanced Limit accepted vượt cap | Cumulative actual, overall value, channel/checks | Ghi defect và ngăn posting trái control |
| Asset mua vào cost center | Category/receiver/asset integration bị chọn sai | Sửa theo quy trình dữ liệu đã phát sinh |
| Output/approval không như type tên gọi | Workflow/output config và status | Kiểm điều kiện thật, không suy từ type text |

Một triệu chứng có thể do nhiều lớp. Ghi root cause đã xác minh; nếu chưa có bằng chứng, giữ trạng thái chưa xác định. Không cấp role rộng hoặc bật mọi combination để thử hết.

### 16.1. Mẫu defect

~~~text
DEFECT_ID:
SCENARIO_ENVIRONMENT_RELEASE:
DOCUMENT_CATEGORY_TYPE_AND_CHANNEL:
PO_ITEM_REFERENCE:
ITEM_CATEGORY_MEANING_EXTERNAL_INTERNAL:
PRODUCT_TYPE_SERVICE_MODEL:
ACCOUNT_ASSIGNMENT_CATEGORY_AND_OBJECTS:
GR_IR_INDICATORS:
SOURCE_PR_OR_API_REFERENCE:
EXPECTED:
ACTUAL:
RESPONSE_FIELD_STATUS_HISTORY:
POSTING_RECEIVER_AND_VALUE_EVIDENCE:
ROOT_CAUSE_VERIFIED_OR_UNDETERMINED:
APPROVED_CORRECTION:
RETEST_CREATE_READBACK:
RETEST_RECEIPT_ACCEPTANCE:
RETEST_INVOICE_POSTING:
RELATED_REGRESSION_CASES:
OWNER_OPEN_ACTION:
~~~

Không đóng defect chỉ bằng một PO mới lưu được nếu lỗi gốc là sai receiver ở posting. Không dùng một journal manual để che category sai mà không xác định các chứng từ follow-on còn có thể tạo giá trị tiếp.

### 16.2. Cặp hồi quy sau sửa

- Sửa allowed item categories: item cần dùng tạo được; item bị cấm vẫn bị chặn.
- Sửa account assignment K: CC hợp lệ đi qua; thiếu/sai CC bị chặn đúng bước.
- Sửa field status: dữ liệu bắt buộc có đường nhập/derive hợp lệ; không mất validation.
- Sửa lean service mapping: planned Standard đúng product type/SES flow; traditional payload không bị hiểu nhầm.
- Sửa API symbol: readback đúng semantics, không chỉ response thành công.
- Sửa distribution: tổng assignments đúng và partial allocation đúng rule.
- Sửa limit control: accepted baseline giữ 2.800.000; đề xuất vượt cap bị chặn và không có posting dư.
- Sửa report join: item totals giữ nguyên; assignment/history detail không bị đếm lặp.

Không lặp các giao dịch nhận/invoice thật chỉ để chụp thêm evidence. Dùng fixture/bản sao và reference để nhận diện side effects.

## 17. Ma trận kiểm thử MMP-02

| Mã | Mục tiêu | Kỳ vọng |
|---|---|---|
| MP-01 | Document category/type | Header đúng họ/type và channel |
| MP-02 | Type→item combination | Item được phép tạo được, item bị cấm bị ngăn |
| MP-03 | PR→PO linkage | Reference, source/target categories đúng rule |
| MP-04 | Standard stock item 10 | Blank direct assignment, material/plant/stock data đúng |
| MP-05 | Standard consumption item 20 | K/CC-OFFICE đúng, material master không đổi bản chất consumption |
| MP-06 | Order item 30 | F/ORD-MAINT phù hợp, actual receiver đúng |
| MP-07 | Asset item 40 | A/ASSET-DEMO và FI-AA integration đúng |
| MP-08 | Project item 50 | P/WBS-DEMO theo consumption design |
| MP-09 | GOODS total |18.500.000, không cộng receipt+invoice thành chi phí hai lần |
| MP-10 | Missing cost center | Không được hoàn tất bước yêu cầu CC mà thiếu receiver |
| MP-11 | Invalid object | Sai validity/status/context bị phát hiện có căn cứ |
| MP-12 | Collision K/U | Đọc đúng field; không dùng Consignment thay Cost Center |
| MP-13 | Planned lean service | Standard+Service, đúng SES/acceptance và account assignment |
| MP-14 | Multiple assignment |60/40 đủ 100%, tổng item 2.000.000 |
| MP-15 | Partial proportional |6 H:720.000/480.000;4 H:480.000/320.000 |
| MP-16 | Split thiếu |60/30 không được nhận như phân bổ đầy đủ |
| MP-17 | Non-valuated branch | Quantity/history và value timing đúng, không post bù trùng |
| MP-18 | Enhanced Limit setup | Expected 3.000.000, overall 4.000.000, period đúng |
| MP-19 | Limit baseline | Accepted 2.800.000, receiver WBS đúng |
| MP-20 | Vượt overall | Cumulative 4.100.000 bị ngăn theo control, readback không có accepted dư |
| MP-21 | Unknown service | Hoàn thiện category/object ở bước bắt buộc theo flow |
| MP-22 | Traditional/lean distinction | Không coi D package và lean Standard là cùng payload |
| MP-23 | API representation | Internal/external đúng service; readback đúng semantics |
| MP-24 | Channel limitation | Feature unsupported được ghi rõ, không nới combination vô căn cứ |
| MP-25 | Change after history | Không sửa ngoài rule; correction có trace khi cần |
| MP-26 | Actual value reconciliation | Inventory 1.000.000+asset 12.000.000+consumption 10.300.000=23.300.000 |
| MP-27 | Report grain | Không nhân item value theo assignments/receipts/invoices |
| MP-28 | Workflow/output/permission | Trạng thái và actor được kiểm riêng, không suy từ type |
| MP-29 | Specials scope | Consignment/subcontract/STO/third-party không bị đánh PASS khi chưa có fixture |
| MP-30 | Evidence | PO/category/details/indicators/history/postings cùng scenario |

Bảng là thiết kế expected. Những ca như asset, API, Unknown hoặc special process cần chức năng và fixture được cấp. Nếu thiếu, ghi BLOCKED hoặc ngoài phạm vi có căn cứ; không thay receiver để lấy một PASS kỹ thuật không đúng mục tiêu.

Không coi mọi lỗi validation là lỗi authorization. Với ca âm, cần request có các dữ liệu khác hợp lệ để xác định lớp kiểm đang thử.

## 18. Bài thực hành độc lập

### 18.1. Đề bài

Dùng MMP-02 với:

- GOODS: stock 1.000.000; CC-OFFICE 1.000.000; ORD-MAINT 500.000; asset 12.000.000; WBS consumption 4.000.000.
- PLANNED-SERVICE:10 H × 200.000, proportional 60% CC-A/40% CC-B; accepted 6 H rồi 4 H.
- LIMIT-SERVICE:expected 3.000.000, overall 4.000.000; accepted 1.800.000+1.000.000; ca âm thêm 1.300.000.
- Mọi giá trị VND, không thuế/FX/price differences, không payment.
- Dùng document types/keys thực tế của môi trường sau mapping; nhãn ca không phải codes đã tạo.

Nhiệm vụ:

1. Vẽ cấu trúc header–item–assignment line và phân biệt document category với document type.
2. Chọn item/account assignment categories cho năm GOODS items; nêu vì sao tất cả có thể cùng Standard nhưng receiver khác.
3. Giải thích hai nghĩa của K và U, cùng khác biệt Standard blank với internal symbol 0 trong API được dẫn.
4. Lập expected field/details/GR-IV cho stock và direct consumption; không tự bịa số G/L.
5. Thiết kế ca thiếu cost center và ca cost center không hợp lệ; phân biệt validation với authorization.
6. Chọn mô hình planned lean service, nêu vì sao không bắt buộc item D.
7. Tính phân bổ hai SES của planned service và tổng từng CC.
8. Tính accepted, remaining overall và ca vượt cap của limit service.
9. Phân biệt expected, overall, accepted, invoiced và paid; chỉ ra chỉ tiêu nào case chưa có.
10. Lập tổng stock/asset/consumption và invoice payable baseline; giải thích vì sao không cộng GR và invoice như hai lần mua.
11. Thiết kế nhánh non-valuated GR để kiểm thời điểm value posting.
12. Viết ca API dùng sai external symbol và cách xác minh sau sửa.
13. Nêu cách xử lý yêu cầu đổi category sau receipt/invoice mà không sửa dữ liệu trực tiếp.
14. Chọn một special process chưa đủ fixture và nêu dữ kiện phải có trước khi kiểm end-to-end.
15. Lập một defect sai receiver và một defect report đếm lặp account assignments; nêu bằng chứng và ca hồi quy khác nhau.

Nếu không có tenant, nộp kế hoạch/expected và để actual CHƯA THỰC HIỆN. Nếu có môi trường thử, thu đúng actor/request/document line. Không tạo output supplier hoặc payment thật để hoàn tất bài.

### 18.2. Phần tự đối chiếu

**1. Cấu trúc.** Document category là họ PR/PO/contract; type là loại trong họ. Type thuộc header của PO; item category và account assignment category ở item. Multiple assignments tạo detail lines, không tự tạo nhiều PO items.

**2. GOODS.** Item 10 Standard+blank direct assignment cho stock; item 20 Standard+Cost Center; item 30 Standard+Order; item 40 Standard+Asset; item 50 Standard+Project theo consumption. Mã K/F/A/P là ví dụ sau map. Material number của MAT-C không buộc mua stock; account assignment quyết định nhu cầu tiêu dùng trực tiếp trong flow.

**3. Collision/representation.** K ở item có thể là Consignment, K ở assignment là Cost Center; U ở item có thể là Stock Transfer, U ở assignment là Unknown. API V 4 được dẫn dùng internal 0 cho Standard, external thường blank. Không áp cùng enum cho mọi API.

**4. Field và posting.** Stock cần material/plant/valuation/receipt đúng; không cần cost center trực tiếp trong case. Consumption cần đúng receiver và account data được yêu cầu. GR/IR/non-valuated/IV basis phải chốt riêng. Blank assignment vẫn có accounting; K không tự post expense ngay khi lưu PO.

**5. Ca âm.** Thiếu CC hoặc CC sai context/validity phải bị phát hiện đúng bước. Một role thiếu quyền nhìn CC là nguyên nhân khác. Dùng fixture hợp lệ và response/trace để phân biệt; admin tạo được không thay ca buyer.

**6. Dịch vụ.** Planned lean service có thể Standard với product type group Service, không phải mọi dịch vụ đều D. Traditional service và lean có dữ liệu/acceptance/API khác nhau; không đổi một chữ category để chuyển mô hình.

**7. Split.** SES 6 H trị giá 1.200.000 phân bổ 720.000/480.000. SES 4 H trị giá 800.000 phân bổ 480.000/320.000. Tổng CC-A1.200.000, CC-B800.000. Đây là proportional; sequential cần expected khác.

**8. Limit.** Accepted 2.800.000, remaining overall 1.200.000. Thêm 1.300.000 tạo 4.100.000 vượt 4.000.000 và phải bị ngăn theo control. Sau ca âm, đọc accepted/status/history không chỉ error. Expected 3.000.000 không phải actual đã nhận.

**9. Trạng thái.** Expected là dự kiến; overall là ceiling; accepted là nghiệm thu theo flow; invoiced là invoice đã post; paid là thanh toán đã xảy ra. Case có invoice baseline theo giả định, không có payment nên không kết luận paid hoặc payable 0.

**10. Tổng.** GOODS 18.500.000+planned service 2.000.000+limit accepted 2.800.000=23.300.000. Inventory 1.000.000, asset 12.000.000, consumption 10.300.000. Invoice payable 23.300.000 trước payment nếu mọi invoice baseline đã post đúng giả định. Không cộng thêm receipt amount lần thứ hai.

**11. Non-valuated.** Item 20 bản sao nhận 40 EA theo history nhưng value posting theo invoice phù hợp flow. Chưa có expense ngay sau GR không tự là lỗi. Không post manual bù rồi để invoice post thêm. Không trộn nhánh với baseline valuated.

**12. API.** Xác định service/version/operation support và representation. Sửa payload đúng enum, không mở category toàn hệ thống. Sau response, readback PO/item/category/product type/account assignment và follow-on behavior để chắc semantics đúng.

**13. Change history.** Trước có history có thể đổi nếu rules cho phép; sau GR/SES/IR cần kiểm restriction và correction/reversal/new item phù hợp. Sửa PO không tự thay mọi posting cũ. Không bypass readonly bằng direct table update.

**14. Special process.** Ví dụ subcontracting cần components to be provided, quantity/stock/valuation và receipt/consumption/invoice expected. STO cần supplying/receiving plant, company relation và delivery/billing design. Không đánh đã kiểm end-to-end chỉ vì chọn được category.

**15. Defect.** Sai receiver cần PO assignment, follow-on documents và journal/object actual. Report duplicate cần grain/keys/join cardinality và các subtotal. Sửa report không đổi master đúng; sửa category/receiver không chỉ ẩn amount khỏi report.

## 19. Tiêu chí nghiệm thu và mẫu bàn giao

### 19.1. Điều kiện đạt

- Document category/type được ghi rõ cùng channel và release.
- Type→item→account assignment combinations đúng nhu cầu.
- External/internal representation không bị trộn.
- Receiver/details có validity, status, organization và G/L logic hợp lệ.
- Stock/consumption/asset/project/service được phân biệt đúng.
- GR/non-valuated/IR/IV basis và acceptance đúng flow.
- Multiple assignments đủ basis, partial allocation đúng rule.
- Enhanced Limit tách expected/overall/accepted và chặn vượt cap.
- Follow-on posting vào đúng object, không chỉ PO lưu được.
- History/change/reversal được xử lý đúng, không sửa dữ liệu trực tiếp.
- Actual, commitment, limit và invoice không bị cộng lẫn.
- Report không nhân amount theo detail/history joins.
- Ca chưa chạy/BLOCKED hoặc special process ngoài phạm vi có căn cứ.
- Workflow/output/authorization được kiểm riêng khi thuộc yêu cầu.

Không cần mọi PO đều dùng type riêng hoặc mọi category đều có cùng field set. Cần thiết kế nhất quán và bằng chứng đúng cho từng tổ hợp.

### 19.2. Mẫu bàn giao

~~~text
PURCHASING_CASE: MMP-02
ENVIRONMENT_PRODUCT_EDITION_RELEASE:
CHANNEL_APP_OR_API_VERSION:
DOCUMENT_CATEGORY_TYPE_NUMBER:
ITEM_REFERENCE:
ITEM_CATEGORY_MEANING_INTERNAL_EXTERNAL:
PRODUCT_TYPE_SERVICE_MODEL:
ACCOUNT_ASSIGNMENT_CATEGORY:
RECEIVER_DETAILS_AND_ORGANIZATION:
GL_DETERMINATION_SOURCE:
DISTRIBUTION_BASIS_PARTIAL_RULE:
GR_NONVALUATED_IR_IV_SETTINGS:
EXPECTED_OVERALL_PERIOD_IF_LIMIT:
PR_REFERENCE_AND_MAPPING:
WORKFLOW_OUTPUT_AUTHORIZATION_STATE:
RECEIPT_SES_ACCEPTANCE_HISTORY:
INVOICE_HISTORY_AND_POSTING:
ACTUAL_RECEIVER_VALUE_RECONCILIATION:
REPORT_GRAIN_AND_FILTERS:
NEGATIVE_TEST_AND_READBACK:
ACTUAL_RESULT: CHUA_THUC_HIEN
EVIDENCE_INDEX:
OPEN_DEFECTS_OWNER:
REVIEW_SIGNOFF:
~~~

Bộ bàn giao cần giúp người nhận hiểu vì sao mỗi dòng được xử lý theo cách đã chọn và giá trị cuối đi vào đối tượng nào. Đúng mã category chỉ có ý nghĩa khi đúng nghiệp vụ, dữ liệu và follow-on behavior.
