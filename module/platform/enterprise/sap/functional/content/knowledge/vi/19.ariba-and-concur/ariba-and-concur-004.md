# Thiết lập catalog, hướng dẫn mua, account assignment và phê duyệt yêu cầu mua trên Ariba

Một catalog đã tải thành công chưa chắc đã sẵn cho người dùng mua. Một cost center được điền mặc định chưa chắc đúng cho nhu cầu đang yêu cầu. Một PR có nút Submit chưa chứng minh đã có đủ approver hoặc đã được ERP chấp nhận.

Bài nối bốn phần cấu hình thành một luồng kiểm chứng: **người dùng tìm đúng mặt hàng → được hướng dẫn đúng cách mua → ghi đúng đối tượng chịu chi phí → gửi tới đúng người duyệt**. Đây là phạm vi SAP Functional trong chương Mua sắm và công tác, liên kết mua hàng, dữ liệu chủ, kiểm soát chi phí và kết quả chứng từ ở hệ thống tích hợp.

## 1. Mục tiêu và mô hình áp dụng

### 1.1. Kết quả cần đạt

Sau bài, người học có thể:

1. Phân biệt catalog content, catalog activation và quyền nhìn thấy catalog.
2. Thiết kế landing page, tile, form và thông điệp hướng dẫn theo loại nhu cầu.
3. Xác định nguồn/default/validation của company, account assignment, G/L và cost object.
4. Kiểm split accounting theo line và tổng hợp chi phí theo cost center.
5. Chuyển ma trận thẩm quyền thành điều kiện approval rõ số tiền, category và actor.
6. Kiểm preview, submit, thay đổi PR và actual approval history.
7. Đối chiếu dữ liệu PR/PO/ERP thay vì coi approval là bằng chứng đã ghi sổ.
8. Phân công lỗi catalog, dữ liệu chủ, policy, workflow và integration cho đúng owner.

### 1.2. Giới hạn sản phẩm

Bài dùng mô hình **SAP Ariba Buying hoặc SAP Ariba Buying and Invoicing với guided buying**, trong đó requisition approval của ca chính do SAP Ariba Buying quản lý. Các tên menu được nêu để định hướng, có thể khác theo release, quyền và cấu hình realm.

Guided buying dùng dữ liệu và quy trình của giải pháp Buying; nó không thay thế toàn bộ giải pháp đó. SAP mô tả dữ liệu dùng chung gồm users, purchasing units, accounting, commodity codes, suppliers, catalog và active approval process. [Managing Buying and Invoicing Data — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/managing-buying-and-invoicing-data_ad0c4532-0a18-452e-8186-060550cd4a41).

Nếu môi trường dùng next-gen SAP Ariba, workflow ngoài Ariba hoặc guided buying chuyển PR sang S/4HANA để duyệt, cần phiếu thiết kế riêng về nơi sở hữu approval, trigger và phản hồi. Không copy nguyên vị trí cấu hình hoặc ma trận nguồn chứng từ của bài sang mọi sản phẩm mang tên Ariba.

Bài không thiết lập Concur, sourcing event hoặc payment. Không có PRACTICE_CONTEXT riêng được cung cấp; ca GB194 là tình huống giả lập tự chứa để thực hành.

### 1.3. Phiếu đầu vào cấu hình

~~~text
Environment/realm/product/deployment/release:
Guided buying đã được bật trong scope nào:
Purchasing units và user populations:
Loại catalog: nội bộ/nhà cung cấp/PunchOut:
Catalog subscription/version/activation scope:
Supplier và organization mapping:
Nguồn accounting master và lịch cập nhật:
Nguồn requester/preparer/manager:
Approval sở hữu tại hệ thống nào:
PR/PO/ERP integration pattern:
Currency và amount basis cho approval:
Budget check nếu có, thời điểm và owner:
Role cấu hình và role kiểm thử:
~~~

Thiếu thông tin không có nghĩa phải đoán. Có thể soạn thiết kế chức năng và expected, nhưng bước phụ thuộc dữ kiện chưa có phải ghi BLOCKED hoặc NOT RUN.

## 2. Bốn lớp cấu hình và ba loại kết quả

### 2.1. Bốn lớp

| Lớp | Câu hỏi | Không thay thế được |
|---|---|---|
| Catalog | Mặt hàng/supplier/price/UoM nào được cung cấp? Ai tìm được? | Thẩm quyền duyệt PR hoặc validity của cost center |
| Hướng dẫn mua | Người dùng vào đường mua nào, cần thông tin và lý do gì? | Quyền dữ liệu hoặc approval bắt buộc |
| Account assignment | Chi phí thuộc company/account/cost object nào, chia bao nhiêu? | Xác nhận người duyệt có đúng authority |
| Approval | Actor nào quyết định, điều kiện và thứ tự ra sao? | ERP validation, actual posting hoặc payment |

Một dòng chữ “chỉ mua từ supplier ưu tiên” là hướng dẫn. Nó chưa chứng minh hệ thống đã ngăn supplier khác. Một tile không hiển thị cũng chưa chứng minh item không thể được tìm qua search hoặc nhập non-catalog. Mỗi yêu cầu cần chọn control phù hợp và kiểm đúng hành vi.

### 2.2. Ba loại kết quả phải tách

- **Kết quả nội dung:** item, amount, supplier, accounting và lý do mua đúng.
- **Kết quả phê duyệt:** đúng actors, conditions, version và approval outcome.
- **Kết quả tích hợp/chứng từ:** PR/PO/ERP target có đúng dữ liệu và trạng thái.

PR được duyệt chưa tạo ngay chi phí thực tế hay AP trong phép kiểm của bài. Default accounting ở PR là dữ liệu cho giao dịch tiếp theo; thời điểm ghi nhận kế toán phụ thuộc receipt/invoice/process tương ứng.

### 2.3. Thứ tự phụ thuộc

~~~mermaid
flowchart TD
    M["Users, purchasing units, suppliers và accounting master"] --> C["Catalog và quyền nhìn thấy"]
    M --> G["Landing pages, forms và policies"]
    M --> A["Default/validation account assignment"]
    C --> R["Giỏ hàng và PR có dữ liệu đúng"]
    G --> R
    A --> R
    R --> W["Approval rules và approver lookup"]
    W --> S["Submit, actual flow và quyết định"]
    S --> T["PR/PO/ERP target readback trong scope"]
~~~

Không sửa approval rule để che cost center không hợp lệ. Không mở catalog cho toàn công ty chỉ để một tester tìm thấy item khi user mapping mới là nguyên nhân.

## 3. Ca GB194: dữ kiện và quy tắc cố định

### 3.1. Phạm vi tổ chức và người dùng

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company | C194 |
| Purchasing unit | PU-VN-OFF |
| Ship-to | PL194/OFF194 |
| Supplier | SUP194 |
| Currency | VND |
| Price unit | 1 EA |
| Requester chính | REQ194 |
| Preparer chính | REQ194, tự mua cho mình trong main case |
| Manager | MGR194 |
| Cost center owner A/B | OWN-A / OWN-B |
| Finance approver | FIN194 |
| IT approver | IT194 |
| Buyer approver cho non-catalog | BUY194 |
| Watcher | AUD194 |
| Thuế/FX/freight/discount | Không xét trong phép tính chính |

Actors chính là các người dùng khác nhau, active và có quyền phù hợp. Không giả định một tài khoản admin đại diện mọi role.

### 3.2. Accounting master

| Mã | Ý nghĩa trong fixture |
|---|---|
| CC194A | Cost center active thuộc C194; owner OWN-A |
| CC194B | Cost center active thuộc C194; owner OWN-B |
| CC194X | Cost center inactive; không được dùng trong ca hợp lệ |
| CC294A | Cost center thuộc company khác, không hợp lệ cho C194 trong fixture |
| GL-IT-194 | Nhãn G/L chi phí cho commodity CG-IT-194 |
| GL-OFF-194 | Nhãn G/L chi phí cho commodity CG-OFF-194 |
| K | Account assignment category cost center của tích hợp SAP trong bài |

Các nhãn G/L không phải số tài khoản chuẩn hoặc quy định kế toán địa phương. Category và mapping phải lấy từ tenant; không dùng ký tự K như hằng số cho mọi ERP.

Default user của REQ194 là company C194, purchasing unit PU-VN-OFF, cost center CC194A, ship-to PL194/OFF194. Commodity CG-IT-194 gợi/default GL-IT-194; CG-OFF-194 gợi/default GL-OFF-194 theo rule đã thiết kế.

### 3.3. Catalog và PR chính

Catalog subscription CAT194, version V1, đã được buyer chấp nhận nội dung và activated cho population của ca.

| Line | Item | Commodity | Quantity | Unit price | Amount |
|---|---|---|---:|---:|---:|
| L1 | IT-DCK-194, thiết bị kết nối văn phòng | CG-IT-194 | 10 EA | 1.000.000 | 10.000.000 |
| L2 | OFF-ACC-194, phụ kiện văn phòng | CG-OFF-194 | 10 EA | 200.000 | 2.000.000 |
| Tổng | | | | | 12.000.000 |

Main PR có nhãn PR-GB194. Mọi mã trong bài là mã học tập, không bắt buộc tenant sinh đúng số này.

### 3.4. Split accounting

L1 chia theo percentage:

~~~text
CC194A: 60% × 10.000.000 = 6.000.000.
CC194B: 40% × 10.000.000 = 4.000.000.
Tổng L1: 100% = 10.000.000.
~~~

L2 toàn bộ vào CC194A:

~~~text
CC194A: 2.000.000.
Tổng L2: 2.000.000.
~~~

Tổng theo cost center:

~~~text
CC194A: 6.000.000 + 2.000.000 = 8.000.000.
CC194B: 4.000.000.
Tổng PR: 12.000.000.
~~~

Main case là mua trực tiếp cho cost center, không phải mua tồn kho. Chưa có GR/invoice/payment tại checkpoint PR approval.

### 3.5. Quy tắc approval của bài

Đây là policy giả lập đã chốt cho GB194, không phải default của SAP:

| Rule | Điều kiện | Kết quả |
|---|---|---|
| R-MGR | Mọi PR hợp lệ | MGR194 duyệt nhu cầu |
| R-CC | Một cost center có allocation amount dương | Owner của từng cost center đó phải duyệt |
| R-FIN | Tổng net amount của PR ≥ 10.000.000 VND | FIN194 phải duyệt |
| R-IT | Có line commodity CG-IT-194 với amount dương | IT194 phải duyệt |
| R-BUY | Có ít nhất một non-catalog line | BUY194 phải duyệt |
| R-WATCH | Mọi PR của ca | AUD194 chỉ theo dõi |

Amount basis của R-FIN là tổng net line amounts ở PR, VND, không gồm thuế/charges trong fixture. R-CC xét tổng allocation theo cost center, không lấy toàn header amount cho mỗi split.

Thứ tự:

1. MGR194.
2. OWN-A và OWN-B song song nếu cả hai cost center có amount dương; cả hai quyết định đều cần.
3. FIN194 và IT194 song song theo điều kiện; BUY194 được thêm cùng giai đoạn nếu có non-catalog.
4. AUD194 là watcher, không thay một quyết định approval.

Main PR cần MGR194, OWN-A, OWN-B, FIN194 và IT194; không cần BUY194 vì cả hai line đều từ catalog. Policy cấm người yêu cầu tự duyệt thay vai trò bắt buộc; missing owner hoặc self-approval conflict phải được xử lý theo fallback đã thiết kế, không tự bỏ node.

## 4. Thiết lập catalog từ nội dung tới khả năng mua

### 4.1. Chọn loại catalog theo nhu cầu

| Loại | Cách cung cấp nội dung | Điểm kiểm chức năng |
|---|---|---|
| Catalog content được nạp vào Buying | Item/price/UoM ở phiên bản catalog quản lý trong solution | Validation, approval, activation, search và cập nhật version |
| PunchOut | Người dùng chuyển tới site supplier rồi trả giỏ hàng về | Đúng supplier, item IDs, currency, UoM, returned price và checkout |
| Non-catalog | Người dùng nhập nhu cầu ngoài catalog theo quyền | Đủ mô tả/commodity/price/supplier và review bổ sung |

Non-catalog là đường yêu cầu ngoài catalog, không phải một phương pháp upload catalog. Catalog item có thể cần thông tin bổ sung; không đánh đồng mọi item hiển thị sẵn với line đã đủ dữ kiện.

### 4.2. Data contract cho CAT194

Trước khi nạp, catalog owner và buyer xác nhận:

~~~text
Supplier ID và supplier part number:
Supplier auxiliary ID nếu dùng:
Description và ngôn ngữ:
Commodity/category:
UoM và conversion cần thiết:
Unit price, price unit và currency:
Ngày hiệu lực/expiry:
Lead time/availability nếu trong scope:
Contract reference nếu có:
Item type và order method:
Organization/user visibility:
Owner cập nhật và version:
~~~

Trong CAT194, IT-DCK-194 có price 1.000.000 cho 1 EA, không phải cho BOX gồm 10 EA. OFF-ACC-194 là 200.000 cho 1 EA.

Cùng description không đủ để phân biệt item. Dùng supplier/item keys và version để tránh cập nhật một sản phẩm thành hai item trùng hoặc gán giá của supplier khác.

### 4.3. Validation khác approval và activation

Luồng quản trị cần đọc theo trạng thái thực tế của sản phẩm:

~~~text
Nội dung nhận/upload
→ kiểm cấu trúc và validation rules
→ catalog approval theo thiết kế
→ activation/indexing trong scope
→ người dùng đúng population tìm và chọn được item.
~~~

SAP phân biệt catalog được validated với buyer approved và activated; Activated mới thể hiện catalog được buyer đưa vào sử dụng trong Buying. Cần xem cả bên supplier và buyer, không dừng ở thông báo upload thành công. [Validation and Statuses for Catalogs — SAP Help](https://help.sap.com/docs/business-network-for-trading-partners/creating-and-managing-catalogs/validation-and-statuses-for-catalogs).

Approval catalog là chấp nhận nội dung/giá theo quy trình catalog. Nó không phải approval cho mọi PR sau này. Việc skip catalog approval nếu được cấu hình cũng không làm PR được auto-approve theo mặc định.

SAP mô tả catalog sau validation cần approval trước activation trừ trường hợp subscription được thiết lập Skip Approval. Catalog approver và requester approver là hai phạm vi phải map riêng. [Approving the Customer Catalog — SAP Help](https://help.sap.com/docs/buying-invoicing/catalog-administration-guide-for-buyers/how-to-approve-catalog).

### 4.4. Runbook cấu hình và readback

1. Chốt supplier, subscription, version và dữ liệu chuẩn cho CAT194.
2. Kiểm supplier mapping và quyền catalog administrator.
3. Nhận/import catalog bằng công cụ được tenant hỗ trợ.
4. Đọc validation result đến item/field; xử lý dữ liệu nguồn sai.
5. Thực hiện approval catalog theo policy được giao.
6. Activate/publish theo quy trình của sản phẩm.
7. Đọc status cuối và dữ liệu item của version đang phục vụ.
8. Đăng nhập bằng REQ194 để tìm IT-DCK-194/OFF-ACC-194.
9. Thêm vào giỏ, kiểm amount và fields ở PR.
10. Kiểm user ngoài population không được mua theo thiết kế visibility/control.

Nếu item có trong admin nhưng requester không tìm thấy, tiếp tục kiểm activation, indexing, catalog views/groups và supplier scope. Không nạp thêm một catalog trùng chỉ để tìm thấy qua tên khác.

### 4.5. Kiểm version và giá đổi

Clone CAT-V2 đổi IT-DCK-194 thành 1.100.000/EA, effective theo ngày lab được xác nhận.

- Giỏ/PR mới sau hiệu lực cần dùng đúng version/price theo design.
- PR đang soạn hoặc đã submit cần kiểm hành vi refresh/reprice được sản phẩm hỗ trợ.
- PR/PO lịch sử giữ nguồn giá và change history tương ứng.
- Approval có thể thay đổi nếu amount đổi; phải kiểm lại basis và version.

Không ép toàn bộ chứng từ cũ đổi giá chỉ vì catalog mới. Cũng không giả định item trên site supplier và item trong giỏ luôn đồng thời cập nhật.

### 4.6. PunchOut không phải phát hành PO

Ở clone POUT194, supplier site trả 10 EA × 1.000.000 về giỏ. Người dùng checkout ở site supplier để chuyển nội dung giỏ về Ariba; PR vẫn cần data validation và approval.

SAP mô tả PunchOut đưa người dùng tới catalog supplier rồi chuyển giỏ hàng về Buying. Vì vậy, returned cart là đầu vào mua, không phải bằng chứng PO đã được gửi supplier. [Creating a Requisition — SAP Learning](https://learning.sap.com/courses/creating-requisitions-in-sap-ariba-buying-and-invoicing/creating-a-requisition).

Kiểm returned supplier part IDs, quantity, price unit, currency và commodity. Nếu supplier trả 1 BOX còn ERP hiểu 1 EA, giải quyết mapping/contract dữ liệu; không sửa cost center để chữa quantity/price sai.

## 5. Quyền nhìn thấy và quyền mua

### 5.1. Visibility có nhiều điều kiện

REQ194 thuộc PU-VN-OFF và nhóm được phép dùng CAT194. Clone REQ294 thuộc population khác không có quyền catalog này theo fixture.

Kiểm độc lập:

- User active và membership đúng.
- Purchasing unit/hierarchy đúng.
- Catalog view/group và supplier scope đúng.
- Catalog version đã active trong đúng phạm vi.
- Search terms/category có đưa tới item không.
- Direct path/form/non-catalog có control tương ứng không.

SAP mô tả group assignments ảnh hưởng customer catalog views và khả năng tiếp cận catalog/supplier; purchasing units còn ảnh hưởng landing pages, forms và policies. Không dùng một ảnh admin để nghiệm thu trải nghiệm từng user population. [Users and Groups in Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/users-and-groups-in-guided-buying-cb0886e98ea647899a6611cef84c0ddc).

### 5.2. Tile visibility chưa phải quyền dữ liệu

Tile là lối vào. Yêu cầu “không cho nhóm B mua item X” cần kiểm catalog/data access và submission controls theo thiết kế, không chỉ ẩn tile.

Nếu user tìm thấy item qua search nhưng tile bị ẩn, đó có thể là đúng cơ chế tile filter, chưa phải bằng chứng quyền catalog sai. Phân biệt yêu cầu UI với yêu cầu quyền mua để chọn và test đúng control.

### 5.3. Bộ chứng cứ catalog

~~~text
Subscription/version và supplier:
Validation results:
Catalog approval/status:
Activation và thời điểm:
Visibility/view/group/PU scope:
Requester test identity:
Search item keys:
Item details trong result và cart:
PR line amount/UoM/price unit:
Ngoại lệ và owner:
~~~

Không coi “không thấy lỗi validation” là bằng chứng user đã mua được đúng mặt hàng. Cần readback item trong giỏ/PR bằng role người dùng thật của ca.

## 6. Thiết kế hướng dẫn mua trong guided buying

### 6.1. Hướng dẫn phải trả lời quyết định của người mua

Landing page của PU-VN-OFF cần giúp REQ194 chọn đúng đường:

| Nhu cầu | Lối vào của GB194 | Thông tin cần đưa ra |
|---|---|---|
| Thiết bị/phụ kiện có trong CAT194 | Tile tìm catalog theo nhóm hàng | Tên item, supplier, giá/UoM và cách chọn |
| Nhu cầu tương đương nhưng chưa có catalog item | Form/non-catalog được phép | Mô tả, commodity, quantity, price, supplier và lý do |
| Nhu cầu chưa rõ loại hàng hoặc accounting | Hướng dẫn/contact của buyer/finance | Người hỗ trợ và thông tin cần chuẩn bị |
| Nhu cầu ngoài scope của site | Lối đi được tổ chức quy định | Quy trình phù hợp, không biến mọi yêu cầu thành PR vật tư |

Không đưa tài khoản kỹ thuật hoặc cách sửa mapping vào hướng dẫn cho requester. Nội dung người dùng cần là mua gì, cần điền gì, khi nào phải hỏi và ai chịu trách nhiệm.

### 6.2. Landing page và tiles

Cấu hình theo các bước chức năng:

1. Xác định purchasing unit và user population.
2. Tạo/kiểm form trước nếu tile dẫn tới form.
3. Tạo page set và tile type phù hợp.
4. Gắn category/search terms/form/target theo mục đích.
5. Viết title và guidance ngắn, không gây hiểu rằng tile tự phê duyệt mua.
6. Chốt phạm vi PU/hierarchy và bản dịch nếu dùng.
7. Publish/activate theo công cụ của tenant.
8. Kiểm bằng REQ194 và user ngoài scope.

SAP hỗ trợ quản lý landing pages/tiles bằng UI hoặc các phương pháp import được sản phẩm cung cấp. Các page sets có thể gắn purchasing unit; cần test catalog Activated và trải nghiệm người dùng sau cấu hình. [Creating Landing Pages and Tiles — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/creating-landing-pages-and-tiles).

Tải mẫu/export hiện có từ đúng tenant khi dùng Excel/JSON. Không tự tạo tên cột chỉ từ ví dụ khái niệm trong bài rồi upload vào hệ thống.

### 6.3. Purchasing unit khác company code

PU-VN-OFF phân nhóm hoạt động mua và nội dung guided buying trong ca. Company C194 xác định scope kế toán/ERP của giao dịch. Hai object có thể được map theo thiết kế, nhưng không tự là cùng mã hoặc cùng ý nghĩa.

SAP mô tả purchasing units có thể là cấu trúc riêng của Buying hoặc map tới ERP; hierarchy ảnh hưởng pages/forms/policies. Khi user thấy nhầm nội dung, kiểm cả membership và quan hệ cha–con thay vì chỉ sửa title của page. [Purchasing Units in Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/purchasing-units-in-guided-buying-7c4f5a7ce9c8495f986821fc4c32b439).

GB194 chỉ có PU-VN-OFF trong main case. Nếu mở thêm child purchasing unit, phải test inheritance/fallback theo cơ chế được bật; không mặc định child không có page riêng sẽ thấy trang trắng.

### 6.4. Guidance khác validation khác approval

| Loại | Ví dụ yêu cầu của GB194 | Kết quả cần kiểm |
|---|---|---|
| Guidance | “Ưu tiên chọn item từ CAT194; nếu không có, dùng form ngoài catalog” | Người dùng hiểu và đi đúng route |
| Information | Nhắc kiểm ship-to trước khi gửi | Hiển thị đúng lúc, không cản submit theo design |
| Justification | Non-catalog phải nêu lý do không chọn catalog | Thiếu lý do thì không hoàn thành điều kiện yêu cầu của ca |
| Error/validation | Accounting thiếu hoặc tổ hợp company/cost center không hợp lệ | Không submit thành công với dữ liệu sai |
| Approval | PR có non-catalog thêm BUY194 | Đúng approver trong graph và actual task |

Information không tự làm phát sinh approver. Justification không thay quyền duyệt của buyer. Approval không được dùng để hợp thức hóa một accounting combination bị cấm.

SAP mô tả validation policies có thông tin, cảnh báo/yêu cầu justification và lỗi ngăn submit; policies được đánh giá tại các hành động quy định. Cần test thông điệp lẫn hành vi submit sau khi người dùng sửa dữ liệu. [Creating Validation Policies — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/creating-validation-policies_cfb6d841-3fc2-404f-937a-8006e175e7c9).

### 6.5. Ma trận policy của GB194

Đây là đặc tả chức năng, không phải file import SAP:

| ID | Phạm vi và điều kiện | Hành vi expected | Nơi thực thi phải chốt |
|---|---|---|---|
| P-GUIDE | REQ194 mua commodity trong scope | Hướng tới catalog trước | Page/tile/content |
| P-NCAT | Có non-catalog line | Thu lý do mua ngoài catalog | Form/policy được hỗ trợ |
| P-ACCOUNT | Thiếu accounting bắt buộc | Chặn bước gửi hợp lệ | Buying validation/field rules |
| P-COMB | CC inactive hoặc khác company | Từ chối tổ hợp sai | Master filtering và validation, ERP check nếu thiết kế dùng |
| P-SPLIT | Split không đủ tổng phân bổ | Không chấp nhận accounting sai | Split validation của sản phẩm |
| P-APPROVER | Không xác định owner bắt buộc | Không cho tự bỏ approval | Approval lookup/error/fallback theo thiết kế |
| P-CONTEXT | Dữ liệu company/PU/user đổi | Kiểm lại defaults, policies và approval | Các rule/event phù hợp |

Không phải mọi dòng đều được triển khai bằng một guided buying policy file. Object validity, quyền và validation tích hợp có thể nằm ở các lớp khác nhau. Functional design phải chỉ rõ nơi thực thi và bằng chứng; người học không suy một policy UI đủ kiểm mọi tổ hợp ERP.

### 6.6. Nội dung thông điệp giúp sửa lỗi

Thông điệp tốt có dữ kiện và bước tiếp theo:

~~~text
Cost center đã chọn không hợp lệ cho company C194
hoặc không còn hiệu lực.
Chọn cost center được phép cho nhu cầu này;
nếu dữ liệu chưa có, liên hệ owner dữ liệu kế toán.
~~~

Không viết “Hệ thống lỗi, hãy nhập cost center bất kỳ”. Với non-catalog, nên yêu cầu lý do nghiệp vụ, không khuyến khích chọn sai commodity để giảm số approver.

Khi nhiều lỗi cùng tồn tại, kiểm khả năng người dùng sửa từng lỗi và submit lại. Một error message biến mất sau khi đổi field chưa tự chứng minh hệ thống đã xác nhận toàn bộ PR hợp lệ.

### 6.7. Quản trị policy file và tác động

Nếu dùng file policy, bắt đầu từ export/mẫu đúng release. Chốt IDs, scope, conditions, message và severity; giữ các policies hiện hữu cần bảo toàn theo cơ chế upload của tenant.

SAP Learning lưu ý file upload cần bao gồm các policies đã nạp trước đó theo quy trình mô tả. Không coi việc thêm một dòng mới là thao tác không ảnh hưởng bộ rule cũ. Kiểm dữ liệu sau import và ca hồi quy thuộc scope thay đổi. [Creating Validation Policies — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/creating-validation-policies_cfb6d841-3fc2-404f-937a-8006e175e7c9).

Thay đổi phải có owner, version và môi trường thử. Nội dung bài không phải yêu cầu upload hoặc bật policy trực tiếp trên production.

## 7. Thiết kế account assignment

### 7.1. Các chiều không được gộp

| Chiều | Vai trò trong GB194 |
|---|---|
| Company C194 | Scope tổ chức/kế toán của giao dịch |
| Account assignment category K | Mua trực tiếp cho cost center trong fixture |
| G/L | Loại chi phí/định khoản dự kiến theo mapping |
| Cost center | Bộ phận/đối tượng chịu chi phí |
| Commodity | Phân loại hàng phục vụ catalog, default và approval |
| Ship-to/plant | Nơi nhận và các điều kiện tổ chức liên quan |
| Purchasing unit | Scope hoạt động mua và nội dung/policy Ariba |

Commodity không tự là G/L. Ship-to không tự là cost center. Hai cost centers có thể cùng dùng một G/L; hai line cùng supplier có thể cần G/L hoặc cost object khác nhau.

### 7.2. Mua tiêu dùng khác mua stock

GB194 dùng account assignment cho cost center. Nếu đổi sang stock procurement, asset, WBS hoặc order, phải thiết kế field requirements, valid combinations và integration tương ứng.

SAP phân biệt account assignment cho đối tượng như cost center, asset, WBS và order với mua stock; stock valuation không được suy từ một cost-center default của requester. [Explaining the Requisitioning Process — SAP Learning](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/explaining-the-requisitioning-process_ca458f11-1693-4ad9-9ee1-20c49bb364bd).

Không đặt K cho mọi item để vượt required field, rồi kỳ vọng ERP tự đổi về stock. Không chọn asset category chỉ vì giá item cao nếu quy trình tài sản của tổ chức chưa được xác nhận.

### 7.3. Nguồn accounting master

Trong GB194:

- Company, cost center, G/L và các quan hệ hợp lệ dùng để tích hợp có nguồn chuẩn từ ERP/master-data owner.
- Buying nhận dữ liệu theo lịch/chiều tích hợp đã chốt.
- User profile và commodity mapping tạo defaults theo rule của ca.
- Người dùng chỉ chọn trong các giá trị/tổ hợp được phép.
- ERP vẫn có quyền reject nếu master/context tại thời điểm nhận không hợp lệ.

Accounting fields có thể phục vụ approval, budget và dữ liệu cho hệ thống kế toán; split cho phép phân bổ giữa các đối tượng tài chính. [Accounting Concepts and Functionality — SAP Learning](https://learning.sap.com/courses/sap-ariba-procurement-overview-1/accounting-concepts-and-functionality).

Dữ liệu nằm trong dropdown không chứng minh nó còn hợp lệ cho mọi ngày hoặc company. Cần kiểm hiệu lực, trạng thái và scope, đặc biệt sau khi master thay đổi nhưng import chưa cập nhật.

### 7.4. Data contract accounting

~~~text
Object type và ID:
Description:
Source ERP/client/system:
Company hoặc organization scope:
Active/valid-from/valid-to:
Quan hệ được phép với G/L/category/cost object:
Owner nghiệp vụ và owner import:
Mapping source ID → Ariba ID → target ID:
Ngày/giờ đồng bộ và lỗi import:
Field hiển thị, required, editable:
Approval lookup sử dụng object nào:
~~~

Không dùng description làm khóa nếu có hai cost centers cùng tên. Không bỏ leading zeros hoặc chuyển ID sang số tùy ý khi import; so sánh khóa thực tế theo format của hệ thống.

### 7.5. Default, valid và authorized khác nhau

Với REQ194:

~~~text
Default cost center: CC194A.
Cost centers được chọn trong ca: CC194A hoặc CC194B.
Không hợp lệ: CC194X, CC294A.
G/L theo line:
  L1 → GL-IT-194.
  L2 → GL-OFF-194.
~~~

Default giúp giảm nhập liệu; validation xác nhận dữ liệu đúng; authorization quyết định user được phép xem/chọn/sửa gì. Ba việc cần bằng chứng riêng.

Nếu requester mua cho bộ phận B, default A có thể cần đổi sang B theo quyền. Không dùng default của user như bằng chứng nhu cầu thuộc A, cũng không cho user đổi company/cost center ngoài phạm vi chỉ vì field editable.

### 7.6. Chốt precedence và redefault

Một functional specification phải mô tả:

1. Dữ liệu nào lấy từ requester/preparer/on-behalf-of.
2. Dữ liệu nào lấy từ item/commodity.
3. Dữ liệu nào lấy từ header/company/plant.
4. Field nào cho người dùng override.
5. Sự kiện nào làm redefault hoặc revalidate.
6. Giá trị người dùng đã chọn có bị ghi đè không.
7. Split accounting được bảo toàn hoặc phải tính lại ra sao.

Không khẳng định có một precedence mặc định duy nhất cho mọi realm. Dùng GB194 làm expected rồi kiểm actual configuration.

Ví dụ: khi L1 đổi commodity từ CG-IT-194 sang CG-OFF-194 trong clone, cần kiểm G/L, IT approval và policy scope. Không chỉ kiểm text commodity đã thay.

### 7.7. Quy trình kiểm từng line

1. Mở PR bằng role requester.
2. Xác nhận company, ship-to và user context.
3. Đọc account assignment category.
4. Đọc G/L/cost center mặc định trước khi sửa.
5. Chọn cost object được phép theo nhu cầu.
6. Kiểm các split segments và tổng.
7. Save/checkout rồi mở lại để xác nhận giá trị giữ đúng.
8. Kiểm preview approval theo accounting mới.
9. Submit và đọc actual version/flow.
10. Nếu có tích hợp, đọc target distributions và mapping.

Mỗi bước cần gắn PR/item/split keys. Một ảnh header không chứng minh accounting của L2 hoặc segment thứ hai đúng.

## 8. Split accounting và kiểm số liệu

### 8.1. Các kiểu split

Guided buying hỗ trợ các kiểu phân bổ như percentage, quantity hoặc amount trong phạm vi cấu hình được phép. Mỗi kiểu cần hiểu mẫu số và tổng của line. [Accounting — Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-finding-items-and-making-purchases/accounting-c39461df451d4438ab5daaa3d18c51fc).

GB194 dùng percentage cho L1:

| Segment | Cost center | G/L | Percentage | Amount |
|---|---|---|---:|---:|
| L1-S1 | CC194A | GL-IT-194 | 60% | 6.000.000 |
| L1-S2 | CC194B | GL-IT-194 | 40% | 4.000.000 |

L2 có một segment CC194A/GL-OFF-194/2.000.000.

Không chia header 12.000.000 theo 60/40 nếu chỉ L1 được split. Kết quả sai đó sẽ là 7.200.000/4.800.000, khác allocation thực tế 8.000.000/4.000.000.

### 8.2. Amount và quantity variants

Clone AMT-SPLIT dùng L1 10.000.000 chia amount 6.000.000/4.000.000. Clone QTY-SPLIT dùng 10 EA chia 6 EA/4 EA khi line và integration hỗ trợ.

Trong case đơn giá đồng nhất, hai clone cho cùng chi phí split như percentage. Chúng vẫn cần tests riêng cho rounding và thay quantity/price; không giả định hệ thống luôn tự giữ tỷ lệ hoặc amount như mong muốn sau mọi change.

Accounting quantity split chưa phải hai lần nhận vật lý. Khi chưa GR, nó chỉ diễn tả cách phân bổ theo line; không tạo stock quantity cho từng cost center.

### 8.3. Sai tổng và trùng segment

Các ca cần chặn hoặc xử lý theo validation thiết kế:

~~~text
60% + 30% = 90%: thiếu 10%.
60% + 50% = 110%: vượt 10%.
6.000.000 + 3.000.000: thiếu 1.000.000 cho L1.
6 EA + 5 EA: vượt quantity 10 EA của L1.
Một segment dùng CC194X inactive.
Một segment dùng CC294A khác company.
~~~

Hai segments cùng cost center không tự là sai nếu khác dimensions có ý nghĩa; nhưng người kiểm phải hiểu tại sao tách. Không xóa dòng chỉ vì trùng description khi accounting keys khác nhau.

### 8.4. Rounding và residual

Main case không có residual vì amounts chia hết. Clone ROUND194 có line amount 101 VND, chia 50/50. Đề clone quy định làm tròn nguyên VND và gán residual cho segment đầu: 51/50.

Đây là quy tắc fixture để kiểm, không phải tuyên bố chuẩn làm tròn mặc định hoặc quy định kế toán. Tenant phải chốt stored precision, display precision và residual handling thực tế.

Expected:

~~~text
Stored total phân bổ: 101.
Segments theo fixture: 51 và 50.
Không tự thành 102 vì làm tròn từng 50,5 lên 51
mà bỏ qua residual reconciliation.
~~~

Không đặt tolerance sau khi thấy chênh lệch để mọi lỗi đều PASS. Precision và tolerance cần được xác định trước theo currency/measure.

### 8.5. Split và approval owners

R-CC của GB194 dùng unique cost centers có allocation dương:

~~~text
CC194A: 8.000.000 → OWN-A.
CC194B: 4.000.000 → OWN-B.
~~~

OWN-A không cần xuất hiện hai lần chỉ vì A có ở hai lines trong đặc tả ca; graph cần giữ đủ lý do/coverage cho owner theo configuration. Nếu engine hiển thị node khác theo scope, phải chứng minh các phần chi phí vẫn có approval cần thiết.

Không đánh giá R-FIN hai lần bằng mỗi segment rồi kết luận PR 12.000.000 không cần FIN vì segments dưới 10.000.000. R-FIN dùng header net total của fixture.

## 9. Budget check và ERP validation trong đúng phạm vi

Budget checking là capability/thiết kế riêng; account assignment đúng không tự chứng minh còn ngân sách. Approval manager cũng không tự nghĩa budget check đã chạy.

Nếu mở rộng GB194 có budget, phải chốt:

- Budget owner, object và fiscal period.
- Check ở Ariba, ERP hay dịch vụ được tích hợp.
- Check tại lúc save/submit/approval/PO nào.
- Amount/currency và cách tính split/charges.
- Warning hay blocking error.
- Cách kiểm commitment/reservation và release khi deny/cancel.
- Hành vi khi service timeout hoặc dữ liệu chưa đồng bộ.

Main case không tính budget balance và không khẳng định PR approval tạo FI expense. Chỉ đánh PASS cho accounting/approval trong scope đã xác nhận; budget extension chưa chạy là NOT RUN.

## 10. Chuyển ma trận thẩm quyền thành approval rules

### 10.1. Đặc tả rule phải đủ để hai người tính ra cùng kết quả

Mỗi rule cần:

~~~text
Rule ID và business purpose:
Loại approvable:
Organization/PU/company scope:
Điều kiện theo header, line hoặc split:
Amount basis/currency và toán tử:
Nguồn actor/lookup:
Serial/parallel placement:
Yêu cầu người/group quyết định:
Fallback nếu không tìm thấy actor:
Self-approval và duplicate handling:
Watchers nếu có:
Hành vi khi edit/withdraw/resubmit:
Owner, version và ngày hiệu lực:
~~~

Một câu “trên 10 triệu cần Finance” chưa đủ cho lập trình rule nếu không rõ > hay ≥, net hay gross, header hay line, VND hay converted amount.

### 10.2. Pseudocode của GB194

Đoạn sau diễn giải policy, không phải cú pháp import hoặc API SAP:

~~~text
Khi PR hợp lệ được gửi phê duyệt:

Stage 1:
  Thêm manager của requester.

Stage 2:
  Tổng hợp allocation amount theo cost center.
  Với mỗi cost center có amount > 0:
    Xác định owner hợp lệ.
    Nếu thiếu owner hoặc có conflict chưa được giải:
      Không tự bỏ node; xử lý theo fallback đã chốt.
    Thêm owner vào tập approvals bắt buộc.

Stage 3:
  Nếu PR net total >= 10.000.000 VND:
    Thêm FIN194.
  Nếu có line CG-IT-194 với amount > 0:
    Thêm IT194.
  Nếu có non-catalog line:
    Thêm BUY194.

Watcher:
  AUD194.

Hoàn tất:
  Chỉ khi mọi quyết định bắt buộc của graph đã đạt
  và validations liên quan vẫn đáp ứng.
~~~

Pseudocode tách điều kiện với actor resolution. Không thay “owner của cost center” bằng manager requester chỉ vì hai người đôi lúc là cùng người.

### 10.3. Generated flow của main PR

~~~mermaid
flowchart LR
    S["PR hợp lệ 12.000.000"] --> M["MGR194"]
    M --> A["OWN-A: CC194A 8.000.000"]
    M --> B["OWN-B: CC194B 4.000.000"]
    A --> J["Đủ approval cost centers"]
    B --> J
    J --> F["FIN194: tổng PR đạt ngưỡng"]
    J --> I["IT194: có commodity IT"]
    F --> E["Approval hoàn tất theo graph"]
    I --> E
    W["AUD194: watcher"] -. "Theo dõi" .-> S
~~~

BUY194 không xuất hiện ở main PR catalog. Nếu có non-catalog clone, BUY194 là approver bổ sung ở stage 3, không thay FIN194 hoặc IT194.

### 10.4. Approver khác watcher, serial khác parallel

SAP mô tả approval rules có thể thêm người theo total cost, commodity và non-catalog; lookup có thể xác định approvers. Watcher nhận thông tin nhưng không quyết định approve/deny. Serial chờ bước trước; parallel chia các nhánh đồng thời. [Attaining Approvals — SAP Learning](https://learning.sap.com/courses/sap-ariba-overview-for-indirect-spend/attaining-approvals).

Trong GB194, OWN-A và OWN-B là hai quyết định bắt buộc, không phải một group “bất kỳ owner nào duyệt là xong”. Nếu triển khai group thay person, cần chốt một thành viên hay tất cả members phải duyệt theo capability/configuration. Không suy từ group name rằng nó có cùng nghĩa với hai parallel nodes.

AUD194 có comment không thay approval FIN194. Nhận email thông báo không chứng minh người đó là approver đang chờ hành động.

### 10.5. Actor resolution và lookup

Lookup owner của GB194:

| Company | Cost center | Owner | Trạng thái |
|---|---|---|---|
| C194 | CC194A | OWN-A | Active |
| C194 | CC194B | OWN-B | Active |

Lookup không có hàng cho CC194X/CC294A trong ca hợp lệ. Người kiểm phải phân biệt:

- Cost center không hợp lệ: lỗi dữ liệu/validation.
- Cost center hợp lệ nhưng thiếu owner: lỗi thiết kế/lookup approval.
- Owner có nhưng inactive hoặc không có quyền: lỗi actor/master/role.
- Owner trùng requester: conflict cần fallback/control đã chốt.
- Lookup đúng nhưng graph không có node: kiểm scope/conditions/active process.

Không thêm user vào mọi group để “workflow chạy được”. Xác nhận nguồn lookup, keys, effective dates và cách refresh.

### 10.6. On behalf of và người quản lý

Clone BEHALF194 có preparer PREP194 tạo cho requester REQ194. Policy của clone giữ manager theo requester REQ194 là MGR194; không lấy manager của PREP194.

Cần kiểm riêng:

~~~text
Ai đăng nhập/thao tác:
Ai là preparer:
Ai là requester/on-behalf-of:
PU/company/ship-to nào áp dụng:
Accounting default lấy theo ai:
Manager lookup lấy theo ai:
Ai được phép chọn hoặc sửa on-behalf-of:
Approval history thể hiện actor nào:
~~~

Đây là expected của clone, không phải khẳng định mọi realm tự chọn requester theo cùng rule. Nếu default theo preparer ở một field nhưng authority theo requester ở field khác, phải ghi rõ và kiểm.

### 10.7. Self-approval và delegation

Policy GB194 yêu cầu không tự duyệt thay approval bắt buộc. Nếu OWN-A cũng là REQ194 trong clone SELF194, không tự coi R-CC đã đạt khi requester submit.

Trước test, thiết kế phải xác định người thay thế/escalation hoặc hành vi chặn. Nếu chưa có fallback, ghi BLOCKED cho ca thực thi thay vì tự chọn admin.

Với delegation:

- Ai ủy quyền cho ai, thời gian và scope nào?
- Actor thay thế có authority tương ứng không?
- Task được chuyển hợp lệ hay chỉ forward email?
- History ghi người thực hiện thực tế và quan hệ delegation ra sao?
- Khi hết hiệu lực, request mới và task đang chờ xử lý thế nào?

Không suy từ việc user xem được task rằng họ được quyền approve cho owner.

## 11. Thiết lập approval process và kiểm preview

### 11.1. Các bước cấu hình chức năng

1. Xác nhận active requisition approval process và scope.
2. Lập bảng rule/lookup như GB194 trước khi sửa.
3. Kiểm dữ liệu user/manager/cost center owners.
4. Tạo hoặc sửa process bằng công cụ quản trị được tenant hỗ trợ.
5. Gắn conditions đúng header/line/split fields.
6. Chốt stage placement, group semantics và fallback.
7. Dùng chức năng test/preview để sinh flow cho các fixtures.
8. So expected actors với actual flow và lý do áp rule.
9. Kiểm version/activation của process trong môi trường thử.
10. Submit PR thật của lab và đọc tasks/history sau đó.

SAP mô tả approval process của Buying gồm rules và có thể preview flow sinh ra cho requests; guided buying tham chiếu active process để thêm approvers. Vì vậy, chỉ xem một sơ đồ được lưu trong admin chưa đủ chứng minh PR đang dùng đúng process. [Managing Buying and Invoicing Data — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/managing-buying-and-invoicing-data_ad0c4532-0a18-452e-8186-060550cd4a41).

### 11.2. Preview cần có dữ liệu đại diện

Giữ lại:

~~~text
PR ID/version hoặc test fixture ID:
Process/rule/lookup version:
Header net total/currency:
Line commodities và catalog/non-catalog flags:
Accounting distributions:
Requester/manager và organization:
Generated actors/groups/watchers:
Serial/parallel relations:
Reason/rule references:
Missing hoặc extra nodes:
~~~

Nếu tester dùng PR chỉ có một line 2.000.000, preview không kiểm được R-FIN hoặc split owners của main PR. Dùng data đúng mục tiêu thay vì một PR bất kỳ chạy qua được.

### 11.3. Ba ca biên Finance

Clone FIN-LOW, FIN-EQ, FIN-HIGH đều là PR không IT, catalog, một cost center hợp lệ; chỉ thay header net amount:

| Clone | Net amount VND | Expected R-FIN |
|---|---:|---|
| FIN-LOW | 9.999.999 | Không thêm FIN194 |
| FIN-EQ | 10.000.000 | Thêm FIN194 |
| FIN-HIGH | 10.000.001 | Thêm FIN194 |

MGR194 và cost-center owner vẫn theo các rule còn lại. Không dùng amount “khoảng 10 triệu” hoặc UI format rút gọn để so ngưỡng.

Nếu đổi currency, cần thiết kế rate/date/converted basis riêng. Không so số 10.000 của currency khác trực tiếp với ngưỡng 10.000.000 VND.

### 11.4. Header, line và split conditions

Main PR có:

~~~text
Header total: 12.000.000 → R-FIN đúng.
L1 IT amount: 10.000.000 → R-IT đúng.
L2 OFF amount: 2.000.000.
CC194A aggregate: 8.000.000 → owner A.
CC194B aggregate: 4.000.000 → owner B.
Non-catalog flag: false trên cả hai line → không R-BUY.
~~~

Không dùng R-FIN như line amount ≥10.000.000 chỉ vì main L1 tình cờ đúng bằng ngưỡng. Clone TWO-SMALL có hai catalog OFF lines 6.000.000 + 6.000.000 phải thêm FIN194 dù từng line dưới 10.000.000.

Không quên owner B chỉ vì default cost center của requester là A. Rule phải đọc actual distribution sau override/split.

### 11.5. Extra nodes cũng là sai lệch cần giải thích

Approval flow thiếu owner là rủi ro bỏ qua authority. Flow thừa approvers cũng có thể là lỗi scope, gây trì hoãn hoặc phơi dữ liệu ngoài population.

Nếu BUY194 xuất hiện trong main PR, kiểm non-catalog flag, copied item type hoặc rule condition. Nếu IT194 xuất hiện ở clone chỉ OFF, kiểm commodity mapping và inherited field, không xóa thủ công node để kết thúc test.

## 12. Submit, quyết định và thay đổi yêu cầu

### 12.1. Trước submit main PR

Requester kiểm:

1. Hai item keys và supplier đúng.
2. Quantity, UoM, price unit và amount 12.000.000.
3. Company/ship-to/requester đúng.
4. Accounting L1 60/40 và L2 A100%.
5. Tổng A/B 8.000.000/4.000.000.
6. Required fields và justification nếu có.
7. Preview có manager, hai owners, Finance, IT và watcher đúng.
8. Không có lỗi validity hoặc missing actor.

Preview là bước kiểm, không phải quyết định approval. Sau Send/Submit cần đọc actual PR state và actual graph.

### 12.2. Khi approver xử lý

MGR194 đánh giá nhu cầu; OWN-A/B kiểm chi phí vào đối tượng của mình; FIN194 kiểm authority/financial review trong policy; IT194 kiểm phạm vi hàng IT.

Approver cần đọc PR/item/splits đúng version và reasons. Không chỉ duyệt theo title “mua phụ kiện” nếu line thực tế là IT và giá trị khác.

Khi node deny theo thiết kế của ca, request không được tiếp tục như mọi approval đã đạt. Người tạo phải sửa/resubmit theo workflow hỗ trợ và giữ lịch sử.

### 12.3. Chỉnh quantity hoặc price

Clone CHANGE-AMT bắt đầu từ PR OFF-only 9.000.000, sau đó tăng thành 11.000.000 trước khi hoàn tất. Expected của policy là version cần phê duyệt phải có FIN194.

Cần kiểm:

~~~text
Version trước và sau:
Field thay đổi:
Amount basis trước và sau:
Approval graph được tính lại thế nào:
Các quyết định cũ còn hiệu lực theo rule nào:
Nodes bị thêm/giữ/reset:
Actual task và history:
Target PR/PO version nếu trong scope:
~~~

Không suy mọi edit đều reset toàn bộ approvals hoặc không bao giờ reset. Hành vi phải được cấu hình/xác nhận theo trường và trạng thái; ca đạt khi authority cho dữ liệu cuối cùng không bị bỏ qua.

### 12.4. Chỉnh accounting hoặc commodity

Clone CHANGE-CC bỏ allocation B và chuyển toàn bộ L1 sang A. L2 vẫn A. Expected data cuối là A12.000.000/B0; owner B không còn cơ sở chi phí dương ở version cuối, còn owner A và FIN194/IT194 theo policy.

Nếu B đã duyệt version cũ, history vẫn phải giải thích được; không xóa lịch sử như chưa từng có. Kiểm actual graph/version và hiệu lực decisions theo thiết kế change.

Clone CHANGE-COMMODITY thay line theo phạm vi hợp lệ từ IT sang OFF. Kiểm G/L và R-IT trên dữ liệu cuối. Không chỉ thay commodity text rồi giữ G/L IT sai.

### 12.5. Catalog và PR là hai vòng approval khác nhau

Nếu CAT194 V1 đã được catalog approver duyệt, PR 12.000.000 vẫn phải theo R-MGR/R-CC/R-FIN/R-IT. Không skip Finance vì “giá catalog đã approved”.

Nếu CAT194 V2 đang chờ approval, điều đó không tự hủy PR/PO lịch sử dùng V1. Phải xem version đang phục vụ, hiệu lực và policy đối với cart/PR đang mở.

### 12.6. Saved request và master thay đổi

Clone STALE194 được lưu khi CC194B còn active. Sau đó master đích khóa B và Ariba chưa đồng bộ. Khi mở lại/submit/resubmit, cần kiểm lại dữ liệu theo điểm validation đã thiết kế.

Nếu local dropdown còn B nhưng ERP reject, không sửa source amount để tránh lỗi. Master-data/integration owner xác định dữ liệu, hiệu lực và resync; business owner xác nhận cost center thay thế nếu cần.

Một saved PR không được coi là giấy phép giữ mọi giá trị cũ hợp lệ mãi. Cũng không tự redefault toàn bộ làm mất split đã được người dùng có thẩm quyền thiết lập.

## 13. Nối account assignment và approval sang chứng từ tích hợp

### 13.1. Chốt mô hình trước khi kiểm ERP

Main case dùng approval ở Ariba. Nếu dự án xuất PO sang S/4HANA, cần có quan hệ PR → PO Ariba → PO ERP theo thiết kế. Nếu guided buying xuất PR sang S/4HANA, target là PR và approval có thể có vai trò khác.

Không áp cùng expected target hoặc thời điểm export cho cả hai mô hình. Với sites có chức năng chuyển splits/comments trong request tới S/4HANA, cần xác nhận enablement và field mapping đúng scope. [Adding Accounting Splits and Comments on Requests in Sites Integrated with SAP S/4HANA — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/adding-accounting-splits-and-comments-on-requests-in-sites-integrated-with-sap-s-4hana-or-sap-s-4hana-cloud?version=2605).

### 13.2. Readback nội dung đích

Trong extension GB194-ERP, mapping được giả định hỗ trợ hai line và split của ca. Expected phải kiểm bằng actual target:

| Source | Expected target nội dung |
|---|---|
| Company C194 | Company tương ứng đúng mapping |
| L1 IT, 10 EA × 1.000.000 | Item/quantity/UoM/price unit/currency đúng |
| L1 GL-IT-194 | G/L mapped đúng |
| L1 A60%/B40% | Hai distributions đúng cost objects và amounts |
| L2 OFF, 2.000.000 | Item và GL-OFF-194 đúng mapping |
| L2 A100% | Distribution A2.000.000 |
| Tổng net | 12.000.000 VND |
| References | Source PR/item/splits nối được target |

Không yêu cầu ID vật lý của split giống nhau ở hai hệ thống; cần map và chứng minh semantics/amount đúng. Không dùng header PO total làm bằng chứng target cost center B đã có.

### 13.3. Approval thành công nhưng ERP reject

Nếu Ariba đã approved nhưng ERP reject vì CC194B inactive:

- Approval history vẫn là sự kiện đã xảy ra.
- ERP target/posting chưa đạt expected.
- Owner accounting/master và integration xử lý dữ liệu/validation.
- Requester/buyer quyết định business correction tại nguồn được phép.
- Sau reprocess phải đọc target và phản hồi trạng thái.
- Không tạo thêm PR/PO thủ công mà bỏ quan hệ nguồn chỉ để có một target success.

Không đánh toàn bộ end-to-end PASS vì approvers đã bấm duyệt. Ngược lại, ERP document được tạo không chứng minh mọi authority ở Ariba đã được áp đúng.

### 13.4. PR không phải FI actual expense

Ở checkpoint main PR approval:

~~~text
PR net demand: 12.000.000 VND.
Accounting allocation dự kiến: A8.000.000/B4.000.000.
Chưa có GR/invoice/payment trong main case.
Không dùng PR amount làm AP hoặc actual expense đã ghi sổ.
~~~

Nếu hệ thống budget tạo commitment/reservation ở bước PR, ghi đúng object/status của budget. Không đổi tên commitment thành FI expense hoặc payment.

## 14. Phân công cấu hình và vận hành

| Công việc | Owner chính trong GB194 | Evidence khi bàn giao |
|---|---|---|
| Catalog content/price/UoM | Catalog owner và buyer | Subscription/version và item data |
| Catalog approval/activation | Catalog approver/admin theo quyền | Actual status và visibility test |
| Landing pages/forms | Guided buying admin và category owner | Page/form IDs, PU scope, user test |
| Hướng dẫn/justification policy | Procurement policy owner | Conditions/messages/expected behavior |
| Company/G/L/cost centers | Finance/master-data owner | Validity, scope, mapping và import result |
| User/manager/groups | User/master/identity owner | Active users, relations và quyền |
| Approval rules/lookups | Purchasing administrator và authority owner | Rule/lookup version, preview và actual history |
| Integration accounting | Integration và ERP functional owner | Trace, target distributions, errors |
| Request content | Requester/preparer | PR version và justification |
| Approve/deny | Actors có authority | Decision/history đúng version |
| End-to-end acceptance | Process owner | Expected/actual và open issues |

Owner kỹ thuật không tự quyết cost center thay thế. Approver không tự sửa cấu hình để bỏ qua rule đang yêu cầu chính mình duyệt. Người làm catalog không tự đổi authority threshold.

## 15. Chẩn đoán sai lệch

| Triệu chứng | Kiểm trước | Tránh sửa sai |
|---|---|---|
| Upload catalog PASS nhưng user không thấy | Validation/approval/activation, view/group/PU | Import bản trùng hoặc mở toàn site |
| Tile hiện nhưng search không có item | Catalog status/indexing/query scope | Xóa approval rule |
| Tile ẩn nhưng user tìm được item | Yêu cầu UI hay quyền mua, catalog views | Kết luận quyền sai chỉ từ tile filter |
| Giá cart khác catalog mới | Version/effective date/refresh behavior | Ghi đè chứng từ lịch sử |
| PunchOut trả sai UoM | Return payload/item mapping/price unit | Đổi accounting để amount khớp |
| Default CC sai người | Requester/preparer/on-behalf-of/default rules | Cho mọi user chọn mọi company |
| CC có trong dropdown nhưng ERP reject | Master validity, sync time và combination | Dùng G/L tạm không có căn cứ |
| Split tổng 90% vẫn lưu | Split mode, stored values và validation | Bù ở report thay source |
| Owner B thiếu | Actual distributions, lookup và rule scope | Thêm watcher B rồi coi đủ approval |
| FIN thiếu với PR 12 triệu | Header/line basis, ≥, currency, active process | Tách PR để tránh ngưỡng |
| BUY thừa ở main catalog | Item type flag và rule condition | Xóa thủ công node trong test |
| Sửa quantity nhưng graph cũ | Version/change triggers và approval reset rules | Coi approval cũ bao phủ mọi amount |
| Workflow chờ user inactive | User/lookup/delegation/fallback | Duyệt bằng admin không trace |
| Ariba approved nhưng ERP thiếu split | Integration mapping và target distributions | Chỉ so tổng header |
| Report allocation nhân đôi | Join keys/grain giữa line/split/approval nodes | Sửa số tiền source đúng |

Một nguyên nhân đã giải thích chưa có nghĩa đã xử lý xong. Incident chỉ đóng khi actual data/control/readback đạt tiêu chí, hoặc được owner chấp nhận theo quy trình ngoại lệ rõ ràng.

## 16. Runbook cấu hình và kiểm chứng GB194

### 16.1. Chuẩn bị

~~~text
Case/clone ID:
Realm/product/release:
Nguồn approval và integration pattern:
Catalog subscription/version:
User/PU/group population:
Supplier/commodity/UoM/price unit:
Company/account assignment/G/L/cost centers:
Default/validation rules:
Approval process/lookup version:
Currency/amount basis và thresholds:
Opening data/cutoff:
Roles được dùng:
Expected checkpoints:
~~~

Chỉ thực hiện thao tác cấu hình/gửi yêu cầu trong môi trường thử và dữ liệu được dự án cho phép. Bài cung cấp cách kiểm, không tự yêu cầu phát hành đơn mua hoặc giao dịch thật.

### 16.2. Trình tự cấu hình

1. Hoàn tất user/PU/supplier/accounting master.
2. Xác minh các quan hệ company–cost object và active dates.
3. Nạp/validate/approve/activate CAT194 V1.
4. Kiểm catalog visibility theo REQ194 và user ngoài scope.
5. Thiết lập page/tile/form cho PU-VN-OFF.
6. Thiết lập guidance, justification và validations theo lớp phù hợp.
7. Thiết lập defaults/field controls và split behavior.
8. Thiết lập approval rules/lookups/actor fallback.
9. Preview main case và boundary clones.
10. Kiểm submit/actual approvals bằng role đại diện.
11. Đọc dữ liệu còn giữ đúng sau save/reopen/change.
12. Đọc target distributions nếu có integration trong scope.

Không bắt đầu bằng approval rule trên dữ liệu giả tùy ý rồi để master/visibility chốt sau; cách đó khó phân biệt rule sai với actor/data chưa chuẩn bị.

### 16.3. Thực hiện main case

Requester tạo PR-GB194 với hai item và accounting như mục 3. Khi kiểm:

~~~text
Catalog: đúng subscription/version và items.
PR amount: 12.000.000 VND.
L1: GL-IT-194, CC194A 60% / CC194B 40%.
L2: GL-OFF-194, CC194A 100%.
Cost center totals: A 8.000.000 / B 4.000.000.
Graph: MGR → OWN-A và OWN-B → FIN và IT.
Watcher: AUD.
Không BUY vì không có non-catalog.
~~~

Giữa các stage, đọc actual tasks/history theo trạng thái đang có. Không nhấn approve bằng một tài khoản thay mọi người rồi đánh role tests PASS.

Sau cùng, ghi riêng outcome của catalog, guidance, accounting, approval và ERP extension. Nếu integration chưa được cấu hình, phần ERP là NOT RUN; các phần độc lập có thể vẫn được kiểm.

### 16.4. Evidence pack

| Nhãn | Nội dung |
|---|---|
| E-SCOPE | Realm/release, mô hình approval và organization scope |
| E-CATALOG | Subscription/version, validation, approval, activation, item prices/UoM |
| E-VISIBILITY | User/PU/groups/views và kết quả search/cart |
| E-GUIDE | Page/tile/form, policy version, messages và actions |
| E-MASTER | Company/account/cost center validity, mapping và import time |
| E-DEFAULT | Giá trị mặc định trước/sau các context changes |
| E-SPLIT | PR/item/segment keys, type, percentages/amounts và totals |
| E-RULE | Conditions, actor lookup, threshold basis, placement/fallback |
| E-PREVIEW | Generated graph và rule reasons |
| E-ACTUAL | Submitted PR version, tasks, decisions và history |
| E-TARGET | PR/PO/ERP references, accounting distributions và errors |
| E-RESULT | Expected/actual, outcome, owner và việc còn lại |

Đây là nhãn học tập, không phải tên SAP object types. Evidence cần vừa đủ để trace; không xuất danh sách người dùng hoặc payload ngoài scope chỉ để có nhiều ảnh.

### 16.5. Khóa và grain của dữ liệu kiểm

~~~text
Catalog subscription/version/supplier/item keys.
PR ID/version/line.
Accounting split segment và cost object dimensions.
Approval process/rule/lookup version.
Approval node/task/actor/decision timestamp.
Source-target PR/PO/item/distribution references.
Company/currency/amount basis.
Extraction time/timezone.
~~~

Một line có hai splits và nhiều approval nodes. Nếu join mỗi split với năm nodes, amount không được cộng năm lần.

GB194 có tổng allocation 12.000.000. Export nhân các segments theo approval tasks không làm PR amount thành 60.000.000. Khi phân tích phân bổ, dùng grain line/segment; khi phân tích workflow, dùng task/node và không lặp measure tài chính.

### 16.6. Mẫu kết quả actual

~~~text
Case/clone:
Environment/product/release:
PR ID/version:
Catalog subscription/version/items:
Requester/preparer/PU/company:
Line quantity/UoM/price unit/currency:
Expected vs actual line amounts:
Default accounting trước override:
Final accounting/splits và cost-center totals:
Policy messages/justifications:
Expected vs actual approvers/watchers/order:
Process/lookup version:
Submission/decision timestamps:
Change/resubmit history:
Target references/distributions nếu có:
Differences và owner:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Evidence:
~~~

## 17. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm chứng, không phải kết quả đã chạy trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Scope sản phẩm/approval | Chốt mô hình Buying/guided buying và nơi sở hữu approval |
| T02 | Master readiness | Users, PU, supplier, company, G/L và cost centers đúng scope |
| T03 | Catalog validation | Field/item errors được giữ và xử lý tại nguồn thích hợp |
| T04 | Catalog validated chưa activated | Không coi upload/validation là đã sẵn mua |
| T05 | Catalog approval | Đúng catalog approver, không thay PR approval |
| T06 | CAT194 V1 activated | REQ194 tìm và thêm đúng hai items |
| T07 | User ngoài population | Visibility/quyền mua theo design, không chỉ tile |
| T08 | Tile/page PU | Nội dung đúng purchasing unit và hierarchy scope |
| T09 | Catalog search route | Tới đúng items, supplier và category |
| T10 | Form/non-catalog | Thu đủ fields và lý do; không biến thành catalog flag sai |
| T11 | Info policy | Hiển thị đúng, không chặn nếu design chỉ information |
| T12 | Justification policy | Hành vi khi thiếu/đủ lý do đúng expected |
| T13 | Error validation | Không submit hợp lệ với lỗi bắt buộc chưa sửa |
| T14 | CAT194 V2 | Price/effectivity và PR mới/cũ được giải thích |
| T15 | PunchOut return | Supplier/item/UoM/price unit/currency và cart đúng |
| T16 | Default main user | C194/PU-VN-OFF/CC194A và ship-to đúng |
| T17 | On behalf of | Phân biệt preparer/requester, default và manager theo rule |
| T18 | Commodity change | G/L và approval category được kiểm lại |
| T19 | Inactive CC194X | Không chấp nhận accounting invalid |
| T20 | Cross-company CC294A | Không chấp nhận tổ hợp sai trong fixture |
| T21 | L1 split 60/40 | A 6.000.000 / B 4.000.000, tổng 100% |
| T22 | Tổng allocation main | A 8.000.000 / B 4.000.000, tổng 12.000.000 |
| T23 | Split 90%/110% | Không chấp nhận tổng sai |
| T24 | Amount/quantity split | Semantics và totals đúng cho từng clone |
| T25 | Rounding clone | 101 phân bổ 51/50 theo fixture đã chốt |
| T26 | Owner lookup | A → OWN-A, B → OWN-B; không mất segment B |
| T27 | Missing/inactive owner | Không tự bỏ required node; có lỗi/fallback đúng |
| T28 | Main approval | Manager, hai owners, Finance, IT; không Buyer |
| T29 | Watcher | AUD194 không thay approval bắt buộc |
| T30 | Serial/parallel | Đúng thứ tự, mọi node bắt buộc phải hoàn tất |
| T31 | FIN-LOW | 9.999.999 không thêm Finance |
| T32 | FIN-EQ | 10.000.000 thêm Finance |
| T33 | FIN-HIGH | 10.000.001 thêm Finance |
| T34 | TWO-SMALL | 6.000.000 + 6.000.000 vẫn thêm Finance |
| T35 | Non-catalog clone | Buyer được thêm, các rule khác vẫn xét |
| T36 | Self/delegation | Không vượt authority, history actor đúng |
| T37 | Change amount sau submit | Version cuối đạt ngưỡng phải có authority Finance |
| T38 | Change accounting sau submit | Graph/data cuối và hiệu lực decisions đúng design |
| T39 | Deny/withdraw/resubmit | History, validations và graph không bị bỏ qua |
| T40 | Saved PR/master stale | Revalidation và data correction theo nguồn |
| T41 | ERP target splits | Đúng G/L/cost objects/amounts, không chỉ header total |
| T42 | Approval PASS/ERP reject | Hai kết quả tách rõ; chưa end-to-end PASS |
| T43 | Report joins | Không nhân amounts theo splits/tasks |
| T44 | Role permissions | Requester/admin/approver làm đúng scope được giao |

Các clones dùng dữ kiện độc lập. Chưa có capability hoặc dữ liệu phải ghi BLOCKED/NOT RUN, không thay bằng việc một ca gần giống đã chạy được.

## 18. Bài tập độc lập

### 18.1. Quy ước

Dùng VND, price unit 1 EA, không tax/FX/freight. Các câu độc lập; không cộng các PR/clones với nhau. Quy tắc R-MGR/R-CC/R-FIN/R-IT/R-BUY/R-WATCH theo mục 3.

### 18.2. Đề bài

**A — Catalog state.** Supplier báo CAT194 đã upload và validated, nhưng buyer chưa approve/activate. REQ194 không tìm thấy item. Có thể kết luận lỗi approval PR hoặc lỗi supplier account ngay không? Cần evidence nào tiếp theo?

**B — Phân bổ main case.** L1 10.000.000 chia A 60% / B 40%, L2 2.000.000 toàn A. Tính tổng cost center và tập approvers/watchers của PR. Có cần BUY194 không?

**C — Hai dòng dưới ngưỡng.** PR catalog chỉ OFF, hai lines 6.000.000 và 6.000.000, đều CC194A. Có Finance không? Có IT không? Explain amount basis.

**D — Đúng bằng ngưỡng.** PR catalog OFF, một line 10.000.000, CC194A. So sánh approval với clone 9.999.999.

**E — Sai tổng split.** L1 10.000.000 có A 60% / B 30%. Người dùng đề nghị lấy 1.000.000 thiếu đưa vào dòng L2 để header vẫn cân. Cách này đúng không? Cần sửa ở đâu?

**F — Lý do non-catalog.** PR non-catalog OFF 3.000.000, CC194A, đã có justification đầy đủ. Có thể bỏ BUY194 vì requester đã giải thích không? Tập approvers dự kiến là gì?

**G — Thay đổi trong approval.** PR OFF catalog 9.000.000 đang duyệt, sau đó đổi thành 11.000.000. Flow cũ không có Finance. Cần kiểm gì để chứng minh version cuối không vượt authority?

**H — ERP thiếu phân bổ.** Ariba main PR đã approved; target PO ERP vẫn có total 12.000.000 nhưng toàn bộ đưa vào A. Có thể PASS accounting integration vì total đúng không? Expected A/B là bao nhiêu?

**I — Stale accounting.** CC194B đã khóa ở ERP nhưng vẫn còn trong Ariba dropdown. Người dùng chọn B và PR được local approval; target reject. Đây là lỗi catalog, actor hay validity/sync? Cần ai xác nhận cost object thay thế?

**J — Report nhân node.** Main PR có amounts 12.000.000 nhưng report join allocations với năm approval nodes rồi cộng thành 60.000.000. Cần kiểm grain nào? Có sửa PR amount xuống 2.400.000 để report về 12.000.000 không?

### 18.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Chưa đủ bằng chứng kết luận lỗi PR approval hoặc supplier. Kiểm buyer catalog approval, activation, version và visibility/indexing. Catalog validated không thay activated. |
| B | A 8.000.000 / B 4.000.000. Approvers: MGR194, OWN-A, OWN-B, FIN194, IT194; watcher AUD194. Không BUY194 vì không có non-catalog. |
| C | Có Finance vì header total 12.000.000; không IT vì chỉ OFF. Có MGR194 và OWN-A; watcher AUD194. |
| D | 10.000.000 có FIN194 theo ≥; 9.999.999 không có FIN194. Manager/owner A/watcher vẫn theo các rule còn lại. |
| E | Sai. Split của từng line phải đủ tổng đúng line đó. Sửa L1 theo nhu cầu được xác nhận, không chuyển thiếu sót sang L2 để cân header. |
| F | Justification không thay Buyer approval. Approvers MGR194, OWN-A, BUY194; không Finance/IT theo dữ kiện. Watcher AUD194. |
| G | Kiểm PR version/amount cuối, rule basis và graph recalculation, authority Finance, task/history và hiệu lực decisions cũ theo design. Không dùng graph 9.000.000 làm bằng chứng cho 11.000.000. |
| H | FAIL integration allocation dù header đúng. Expected A 8.000.000 / B 4.000.000; kiểm line/split mapping và target distributions. |
| I | Kiểm accounting validity, hiệu lực và sync/mapping. Finance/master-data owner cùng business owner xác nhận cost object thay thế; integration hỗ trợ cập nhật/trace. Không chọn ngẫu nhiên CC khác. |
| J | Kiểm grain PR line/split và join với approval task/node. Không sửa source đúng để khớp report sai; total PR vẫn 12.000.000. |

### 18.4. Viết bridge cho bài B

~~~text
L1 amount: 10.000.000.
L1 A: 6.000.000.
L1 B: 4.000.000.
L2 amount: 2.000.000.
L2 A: 2.000.000.

A total: 8.000.000.
B total: 4.000.000.
A + B = 12.000.000 = PR net total.

R-CC: owners A và B.
R-FIN: PR total >= 10.000.000.
R-IT: có L1 IT amount dương.
R-BUY: false.
~~~

Không cộng A8.000.000 + B 4.000.000 + header12.000.000 thành chi phí 24.000.000. Header và allocations là hai cách nhìn cùng amount, không phải các khoản chi độc lập.

### 18.5. Câu hỏi giải thích

1. Vì sao catalog approval khác PR approval?
2. Vì sao tile visibility không đủ chứng minh quyền mua?
3. Vì sao purchasing unit không tự là company code?
4. Vì sao default đúng với user vẫn có thể sai với nhu cầu?
5. Vì sao owner lookup phải đọc actual splits?
6. Vì sao header threshold khác line/split threshold?
7. Vì sao watcher không thay approver?
8. Vì sao preview cần thêm actual submit/history?
9. Vì sao approved PR chưa phải FI expense hoặc AP?
10. Vì sao ERP total đúng vẫn có thể mapping accounting sai?

Trả lời bằng dữ kiện, rule basis và evidence; không chỉ ghi tên tính năng.

## 19. Nghiệm thu và quản trị thay đổi

### 19.1. Điều kiện đạt

Một triển khai trong scope bài đạt khi:

1. Catalog có dữ liệu và version/effectivity đúng.
2. User populations tìm/chọn được đúng items theo quyền.
3. Guidance/form giúp chọn đúng route và đủ thông tin.
4. Severity của policy phù hợp hành vi thực tế.
5. Accounting defaults có nguồn và override rules rõ.
6. Valid combinations, active dates và sync được kiểm.
7. Splits cân từng line và tổng cost objects đúng.
8. Approval conditions có amount/currency/grain/toán tử rõ.
9. Actor resolution, stages, watchers và fallback đúng.
10. Change/resubmit không bỏ qua authority cho dữ liệu cuối.
11. Actual target giữ đúng distributions nếu có integration.
12. Kết quả phân biệt PASS/FAIL/BLOCKED/NOT RUN.

Không yêu cầu mọi PR có cùng approvers. Mục tiêu là request đúng dữ liệu sẽ sinh đúng approval theo policy và được kiểm chứng ở các hệ thống trong scope.

### 19.2. Version và khả năng hồi quy

Bộ cấu hình liên quan gồm catalog, pages/forms, policies, accounting defaults/validations, user/master imports, approval process và lookups. Thay đổi một thành phần có thể ảnh hưởng nhiều bước.

Ví dụ:

| Thay đổi | Phần cần kiểm lại có mục tiêu |
|---|---|
| Catalog price từ 1.000.000 lên 1.100.000 | Cart/PR amount, effectivity, thresholds và approval version |
| Commodity mapping | G/L default, IT/Buyer conditions, reporting |
| Cost center owner | Lookup/active actor, tasks của request mới và request đang chờ theo design |
| Company/PU/user mapping | Visibility, defaults, manager và policy scope |
| Policy upload | Message/severity mới và policies cũ thuộc scope cần bảo toàn |
| Integration mapping | Target item/account/split keys và amounts |

Không thay đổi hàng loạt các thành phần cùng lúc rồi chỉ kiểm một PR happy path. Giữ baseline và tác động dự kiến để khi actual sai có thể chỉ ra lớp cần sửa.

### 19.3. Mẫu defect

~~~text
Title: [layer][case] Sai lệch cụ thể
Environment/product/release:
Case/PR ID/version:
Catalog/policy/process/lookup versions:
User/requester/preparer/PU/company:
Line/split/accounting keys:
Expected:
Actual:
Rule basis và actor:
Action dẫn tới lỗi:
Source/target references nếu có:
Timestamp và cutoff:
Impact:
Evidence:
Business/configuration/integration owner:
Tiêu chí đóng:
~~~

Ví dụ defect rõ: “Main PR 12.000.000 chỉ có owner A; actual distribution B 4.000.000 nhưng R-CC không thêm OWN-B”. Cách mô tả này giúp kiểm split scope/lookup, thay cho câu “workflow không đúng”.

### 19.4. Mẫu bàn giao

~~~text
Scope/product/release/realm:
Approval/integration pattern:
Catalog subscription/version/effectivity:
Purchasing unit và populations:
Pages/forms/policy IDs:
Supplier/commodity/UoM/price unit:
Accounting master/default/validation sources:
PR/items/splits và amount bridge:
Approval rule/lookup versions:
Expected graph và actual decisions:
Change/resubmit behavior:
ERP target distributions:
Các ca đã chạy và outcome:
Các ca chưa chạy hoặc blocked:
Evidence:
Exceptions/owner/việc tiếp theo:
~~~

Catalog owner chịu nội dung và version; procurement owner chịu route/policy; Finance/master-data chịu accounting validity; authority owner chịu rule và actor; integration owner chịu mapping/trace. Process owner tập hợp kết quả end-to-end, không thay quyết định chuyên trách.

## 20. Tài liệu tham khảo

Chọn đúng sản phẩm, deployment, release và integration pattern. GB194, các mã tổ chức/user/account, giá trị và ngưỡng approval trong bài là dữ liệu học tập, không phải cấu hình mặc định của SAP hoặc bằng chứng tenant.

- [Managing Buying and Invoicing Data — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/managing-buying-and-invoicing-data_ad0c4532-0a18-452e-8186-060550cd4a41): shared data, catalog và approval process của guided buying.
- [Validation and Statuses for Catalogs — SAP Help](https://help.sap.com/docs/business-network-for-trading-partners/creating-and-managing-catalogs/validation-and-statuses-for-catalogs): phân biệt upload/validated/approved/activated.
- [Approving the Customer Catalog — SAP Help](https://help.sap.com/docs/buying-invoicing/catalog-administration-guide-for-buyers/how-to-approve-catalog): catalog approval và readiness trước activation.
- [Creating Landing Pages and Tiles — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/creating-landing-pages-and-tiles): page/tile configuration và purchasing-unit scope.
- [Purchasing Units in Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/purchasing-units-in-guided-buying-7c4f5a7ce9c8495f986821fc4c32b439): hierarchy và tác động tới pages/forms/policies.
- [Users and Groups in Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/users-and-groups-in-guided-buying-cb0886e98ea647899a6611cef84c0ddc): role/group và catalog views.
- [Creating Validation Policies — SAP Learning](https://learning.sap.com/courses/sap-ariba-guided-buying-configuration/creating-validation-policies_cfb6d841-3fc2-404f-937a-8006e175e7c9): information, justification/warning, errors và policy uploads.
- [Creating a Requisition — SAP Learning](https://learning.sap.com/courses/creating-requisitions-in-sap-ariba-buying-and-invoicing/creating-a-requisition): catalog/PunchOut/non-catalog và line accounting.
- [Accounting — Guided Buying — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-finding-items-and-making-purchases/accounting-c39461df451d4438ab5daaa3d18c51fc): accounting và split types.
- [Accounting Concepts and Functionality — SAP Learning](https://learning.sap.com/courses/sap-ariba-procurement-overview-1/accounting-concepts-and-functionality): financial objects, split và chức năng sử dụng accounting.
- [Explaining the Requisitioning Process — SAP Learning](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/explaining-the-requisitioning-process_ca458f11-1693-4ad9-9ee1-20c49bb364bd): account assignment và các đối tượng chịu chi phí.
- [Attaining Approvals — SAP Learning](https://learning.sap.com/courses/sap-ariba-overview-for-indirect-spend/attaining-approvals): rules, approvers/watchers và serial/parallel.
- [Adding Accounting Splits and Comments on Requests in Sites Integrated with SAP S/4HANA — SAP Help](https://help.sap.com/docs/buying-invoicing/guided-buying-administration/adding-accounting-splits-and-comments-on-requests-in-sites-integrated-with-sap-s-4hana-or-sap-s-4hana-cloud?version=2605): split/comment integration của request theo scope hỗ trợ.

Tài liệu giải thích cơ chế. Nghiệm thu cần actual catalog/PR/approval/target readback và evidence đúng organization, version, amount basis và thời điểm.
