# Thiết kế luồng purchase requisition, sourcing, purchase order và giao nhận

## 1. Bắt đầu từ nhu cầu và điểm kiểm chứng

Một luồng mua hàng tốt trả lời được bốn câu hỏi: cần mua gì và khi nào, vì sao chọn nguồn cung đó, đã đặt chính xác điều gì với nhà cung cấp, và bằng chứng nào xác nhận đã nhận hàng. Việc tạo đủ chứng từ không tự chứng minh luồng đúng nếu sai plant, đơn vị tính, lịch giao hoặc đối tượng nhận chi phí.

Trong phạm vi SAP Functional và chương Mua hàng, bài này hướng dẫn thiết kế luồng từ purchase requisition (PR), xác định nguồn cung, purchase order (PO) đến giao nhận. Mỗi bước được nối với dữ liệu chủ, điều kiện xử lý, trạng thái và bằng chứng để kiểm chứng sai lệch giữa MM, logistics và FI/CO.

SAP mô tả chu trình mua ngoài bắt đầu từ xác định nhu cầu, chọn nguồn, xử lý đơn mua và các bước tiếp theo; PR có thể được tạo thủ công hoặc từ MRP. Các bộ phận yêu cầu, kế hoạch, Purchasing, kho và kế toán tham gia ở các điểm khác nhau. Nguồn: [SAP Learning – Outlining a General Procurement Process](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/outlining-a-general-procurement-process_dfbc33f8-72f1-4d30-a4cd-bd63d48d7a70).

### 1.1. Mục tiêu học tập

Người học cần có khả năng:

- Xác định loại nhu cầu và chọn nhánh mua phù hợp.
- Nối PR item với nguồn cung và PO item, tránh mua trùng hoặc bỏ sót.
- Thiết kế PO theo quantity, UoM, price unit, delivery schedule và account assignment.
- Phân biệt supplier confirmation, inbound delivery và goods receipt.
- Đối chiếu lượng đã đặt, đã nhận ròng và còn phải giao.
- Giải thích điểm bắt đầu tác động tồn kho/FI và ranh giới chuyển sang invoice verification.
- Viết test có expected/observed rõ ràng.

### 1.2. Giới hạn và dữ kiện minh họa

Bài tập trung vào mua hàng hóa thông thường từ nhà cung cấp ngoài doanh nghiệp. Mua cho tiêu dùng và dịch vụ được dùng để so sánh thiết kế; subcontracting, consignment, stock transport và tích hợp sourcing bên ngoài cần nhánh riêng khi phát sinh.

Tất cả mã company code, plant, material, supplier, PR/PO, giá và ngày trong ví dụ là **giả định học tập**. Chưa có thao tác hoặc dữ liệu SAP thực tế. Các ID chứng từ minh họa không phải số đã được hệ thống cấp.

Tên ứng dụng, phê duyệt và cách xác định nguồn có thể khác theo ERP/S/4HANA, edition, release và cấu hình. Khi áp dụng, đọc tài liệu đúng môi trường; không dùng một sơ đồ chung như danh sách bước bắt buộc của mọi quy trình.

## 2. Vai trò của từng chứng từ

### 2.1. PR ghi nhận nhu cầu nội bộ

PR là yêu cầu gửi tới Purchasing để mua một danh sách vật tư hoặc dịch vụ và là chứng từ nội bộ. Nguồn: [SAP Help – All About Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/50b67e2048a4462e92cba0884d29a9fb.html).

PR nên trả lời:

~~~text
Ai cần?
Cần material/service nào?
Bao nhiêu, theo UoM nào?
Cần ở plant/địa điểm nào?
Cần dùng vào ngày nào?
Mua cho stock hay consumption/đối tượng chi phí?
Nguồn phát sinh và ưu tiên nghiệp vụ là gì?
~~~

PR không phải bằng chứng đã đặt hàng với supplier, không xác nhận đã giao hàng và không thay material document.

PR có thể đã có source of supply hoặc chưa. Một giá ước tính trên PR không tự trở thành giá cuối của PO nếu bước sourcing/price determination tạo ra điều kiện khác.

### 2.2. Sourcing nối nhu cầu với nguồn đủ điều kiện

Sourcing trong bài gồm kiểm tra nguồn sẵn có hoặc thực hiện RFQ/quotation khi cần. Kết quả phải giải thích được supplier/outline agreement nào được chọn, phạm vi material/plant, hiệu lực, điều kiện giá và khả năng đáp ứng thời gian.

Không phải mọi PR đều phải có một RFQ mới. Có thể đã có nguồn phù hợp trong dữ liệu Purchasing. Ngược lại, PR được tạo thành công không có nghĩa source determination đã hoàn tất.

### 2.3. PO chốt nội dung đặt mua

PO ghi nhận nội dung đặt mua với supplier: tổ chức mua, material/service, quantity, giá, delivery dates, điều kiện giao và kiểm soát follow-on. Nó là tham chiếu quan trọng cho kho nhận hàng và kế toán đối chiếu hóa đơn.

Khi chuyển PR sang PO, cần kiểm tra phần nội dung được mang theo và phần được xác định/điều chỉnh tại PO. Không mặc định mọi giá trị của PR sẽ sao chép y nguyên hoặc mọi thay đổi PO sẽ tự cập nhật PR theo cùng cách.

### 2.4. Confirmation và inbound delivery chưa phải goods receipt

Supplier confirmation phản ánh thông tin supplier xác nhận về giao hàng. Inbound delivery hỗ trợ lập kế hoạch và xử lý giao nhận; GR là ghi nhận goods movement thực tế theo quy trình.

Trong Public Edition, màn hình Inbound Delivery có document flow nối tới PO và material document của goods receipt nếu đã post. Điều này cho phép phân biệt delivery document với chứng từ ghi nhận GR. Nguồn: [SAP Help – Inbound Delivery](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/c32f8f05a8a24ad4ba42920db72a0be7.html).

Một ASN hoặc inbound delivery ghi 100 EA không chứng minh kho đã nhận đủ 100 EA. Muốn kết luận đã nhận, cần kiểm tra GR status và material document đúng item/quantity.

### 2.5. Bản đồ chứng từ

~~~mermaid
flowchart LR
    N["Nhu cầu thủ công / MRP"] --> PR["Purchase requisition"]
    PR --> S["Nguồn sẵn có hoặc sourcing"]
    S --> PO["Purchase order"]
    PO --> C["Supplier confirmation nếu dùng"]
    C --> D["Inbound delivery nếu quy trình yêu cầu"]
    PO --> G["Goods receipt tham chiếu PO trong luồng phù hợp"]
    D --> G
    G --> H["Material document và lịch sử PO"]
    H --> IV["Invoice verification: ranh giới bước tiếp theo"]
~~~

Sơ đồ minh họa các nhánh. Không hiểu nó thành yêu cầu phải post GR hai lần: nếu luồng dùng inbound delivery, GR đi theo tham chiếu và kho được thiết kế; không tạo thêm một GR độc lập theo PO cho cùng lần nhận.

## 3. Chọn nhánh mua trước khi thiết kế trường dữ liệu

### 3.1. Stock, consumption và service có đầu ra khác nhau

SAP phân biệt các biến thể mua stock material, mua trực tiếp cho consumption, self-service requisitioning, quy trình tự động và mua Lean Services với service entry/acceptance. Nguồn: [SAP Learning – Outlining Specific Procurement Processes](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/outlining-specific-procurement-processes_dd48bf09-94da-4a07-93bd-399d91546bf7).

| Nhánh | Câu hỏi thiết kế chính | Bằng chứng nhận/hoàn thành |
|---|---|---|
| Mua stock | Hàng thuộc plant, storage location và stock type nào? | GR/material document và quantity stock |
| Mua consumption | Chi phí cho cost center/order/WBS/asset nào? | Receipt theo kiểm soát của item, account assignment và chi phí |
| Mua service | Phạm vi thực hiện, lượng/giới hạn và người nghiệm thu là ai? | Service entry/acceptance hoặc luồng đã chọn |
| Mua đặc biệt | Ownership, nguồn cung và movement khác thông thường ở đâu? | Bộ chứng từ riêng phù hợp từng loại |

Không bắt service phải nhập unrestricted stock như hàng vật chất. Không để account assignment trống cho một nhu cầu consumption chỉ vì muốn tạo PO nhanh.

### 3.2. PR có thể không nằm trong mọi luồng thực tế

Có quy trình tạo PO trực tiếp hoặc từ nguồn khác; có quy trình đi qua PR do chính sách doanh nghiệp. Nguồn SAP về các biến thể mua cũng mô tả luồng đơn giản bắt đầu bằng PO.

Khi đề bài yêu cầu thiết kế PR → sourcing → PO → giao nhận, chọn nhánh này làm phạm vi và ghi rõ. Không khẳng định SAP luôn bắt PR trước mọi PO.

Với mua khẩn cấp hoặc mua theo hợp đồng, vẫn cần quy tắc nghiệp vụ rõ về trường hợp được dùng, dữ liệu tham chiếu và người chịu trách nhiệm. Không tự bỏ PR trong một test khi thiết kế đã xác nhận yêu cầu tham chiếu PR.

### 3.3. Đặt điểm bắt đầu và kết thúc

Ví dụ phạm vi thiết kế:

> Bắt đầu từ PR đã được xác nhận nhu cầu, kết thúc khi số lượng nhận ròng, chứng từ GR và trạng thái giao hàng của PO được đối chiếu. Invoice verification chỉ là điểm bàn giao dữ liệu.

Nếu đưa invoice vào test tích hợp, ghi điều kiện riêng. Nhận đủ hàng không có nghĩa supplier đã được thanh toán; GR/IR cũng không phải tài khoản payable của supplier.

## 4. Tổ chức và dữ liệu chủ

### 4.1. Đúng tổ chức trước khi chọn supplier

| Thành phần | Vai trò cần hiểu |
|---|---|
| Company code | Bối cảnh kế toán của nghiệp vụ |
| Plant | Nơi có nhu cầu/nhận hàng theo thiết kế |
| Storage location | Vị trí quản lý stock trong plant khi liên quan |
| Purchasing organization | Đơn vị tổ chức mua và thương lượng điều kiện |
| Purchasing group | Buyer hoặc nhóm buyer chịu trách nhiệm xử lý |
| Receiving/delivery address | Địa chỉ hàng phải tới, cần đối chiếu với item |

Purchasing organization có thể phục vụ một hoặc nhiều plant theo assignments. Purchasing group thể hiện trách nhiệm buyer và không được gán cố định vào các đơn vị khác như một cấp bắt buộc của enterprise structure. Nguồn: [SAP Learning – Identifying the Organizational Units in Procurement](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/identifying-the-organizational-units-in-procurement).

Một lỗi phổ biến là chọn supplier hợp lệ nhưng purchasing organization không đúng, khiến nguồn giá hoặc purchasing data không tìm được. Một lỗi khác là chọn đúng PO nhưng GR vào sai plant/storage location.

### 4.2. Dữ liệu chủ cần có theo luồng

Danh sách kiểm tra đề xuất:

| Dữ liệu | Nội dung cần xác nhận |
|---|---|
| Material/product | Mã, mô tả, base UoM, purchasing data, plant, conversion và trạng thái |
| Supplier/business partner | Dữ liệu purchasing/accounting cần cho tổ chức, trạng thái sử dụng |
| Purchasing info record | Quan hệ supplier–material, tổ chức/plant, điều kiện và delivery data |
| Source list/quota nếu dùng | Hiệu lực, nguồn được dùng/bị chặn, fixed/MRP relevance theo trường hợp |
| Outline agreement | Item, validity, target/open quantity/value và điều kiện cần |
| Account assignment | Đối tượng, hiệu lực và trách nhiệm nếu mua consumption |
| Warehouse/QM data | Stock type, batch/serial/inspection và inbound process nếu liên quan |

Trong S/4HANA, dữ liệu supplier thường được quản lý qua business partner; không mặc định một BP tồn tại là đã đủ purchasing/accounting data cho mọi company code hoặc purchasing organization.

### 4.3. Info record cung cấp dữ liệu mua, không thay PO

Purchasing info record có general data và purchasing organization-specific data; có thể duy trì thêm mức plant. Nó lưu các thông tin quan hệ mua để hỗ trợ xác định điều kiện và kiểm soát. Nguồn: [SAP Learning – Maintaining Purchasing Info Record](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/maintaining-purchasing-info-record).

Một info record còn tồn tại chưa chứng minh:

- Giá đó phù hợp ngày/quy mô đặt mua.
- Supplier có thể đáp ứng lịch cần hàng.
- Outline agreement còn khả năng sử dụng.
- PO đã được tạo, duyệt hoặc gửi.
- Hàng đã được nhận.

Thiết kế cần nói rõ dữ liệu nào lấy mặc định và trường hợp nào buyer phải kiểm tra lại.

## 5. Thiết kế PR theo item và ngày cần hàng

### 5.1. Tối thiểu một PR item cần thể hiện được nhu cầu

| Trường/nhóm dữ liệu | Câu hỏi kiểm chứng |
|---|---|
| Material hoặc mô tả dịch vụ | Có đủ định danh/thông số kỹ thuật để mua đúng không? |
| Quantity và UoM | Bao nhiêu, theo đơn vị nào, có conversion không? |
| Plant/địa điểm | Hàng/dịch vụ phục vụ đâu? |
| Delivery date/need date | Là ngày mong nhận hàng hay ngày bắt đầu sử dụng? |
| Purchasing group | Ai xử lý nguồn và PO? |
| Account assignment nếu cần | Ai/đối tượng nào chịu chi phí? |
| Giá ước tính và currency | Dùng cho đánh giá nhu cầu/phê duyệt với cơ sở nào? |
| Reference | Do người yêu cầu, MRP, order hay nguồn khác tạo? |

Nếu người sử dụng cần vật tư sẵn sàng sản xuất ngày 20, cần xét thời gian nhận, kiểm tra và đưa vào sử dụng. Ngày supplier giao tới cổng kho và ngày material sẵn dùng có thể khác nhau.

### 5.2. Phê duyệt nhu cầu và phê duyệt đơn mua

Phê duyệt PR kiểm soát nhu cầu; phê duyệt PO kiểm soát nội dung đặt mua theo thiết kế. Hai bước có thể dựa vào giá trị, loại mua, plant, account assignment hoặc điều kiện khác. Không suy PR được duyệt thì PO chắc chắn không cần duyệt.

Public Edition có flexible workflow cho PR, gồm điều kiện xử lý và restart khi có thay đổi theo cấu hình. Nguồn: [SAP Help – Workflow Features for Purchase Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/2c6e00fd27944d7aa6a2ff1231a76d29.html).

Với ERP/classic release hoặc S/4HANA workflow khác, dùng cơ chế phù hợp hệ. Không đặt tên một approver cụ thể hoặc một ngưỡng tiền như thể đó là mặc định SAP.

### 5.3. Quan hệ quantity giữa PR và PO

Một PR item có thể được xử lý thành các follow-on items phù hợp; thiết kế phải lưu tham chiếu và kiểm soát lượng đã xử lý.

Ví dụ giả định:

~~~text
PR cần 100 EA
PO-A tham chiếu 60 EA
PO-B tham chiếu 40 EA
Tổng lượng đã đặt cho nhu cầu này = 100 EA
~~~

Nếu buyer tạo thêm PO-C 100 EA mà không xét PO-A/PO-B, hệ thống có thể có nhiều cam kết cho cùng một nhu cầu. Không dựa vào số chứng từ PR để kết luận không mua trùng; phải xem item, quantity, trạng thái và các follow-on đang có.

Trong hồ sơ test, ghi reference ở cấp item, không chỉ ghi PR number và PO number tại header.

## 6. Thiết kế sourcing: chọn nguồn theo điều kiện

### 6.1. Phân biệt các đối tượng nguồn

| Đối tượng | Vai trò trong thiết kế |
|---|---|
| Supplier | Bên có thể cung cấp hàng/dịch vụ |
| Purchasing info record | Dữ liệu quan hệ mua, giá/điều kiện và thông tin mua liên quan |
| Source list | Quản lý nguồn cho material/plant theo thời hạn và các chỉ báo sử dụng |
| Quota arrangement | Phân bổ nhu cầu giữa nguồn trong một thời kỳ theo quy tắc quota |
| Contract | Thỏa thuận khung được tham chiếu khi tạo nghiệp vụ mua phù hợp |
| Scheduling agreement | Thỏa thuận dài hạn dùng các lịch giao theo quy trình riêng |
| RFQ/supplier quotation | Yêu cầu báo giá và phản hồi để hỗ trợ so sánh/chọn nguồn |

Không tạo đủ mọi đối tượng chỉ để sơ đồ trông hoàn chỉnh. Nếu một nguồn đã hợp lệ và đáp ứng nhu cầu, luồng có thể đi thẳng tới chuẩn bị PO theo chính sách. Nếu nguồn chưa đủ thông tin hoặc cần cạnh tranh, mở nhánh RFQ/quotation.

Sourcing có thể diễn ra trong S/4HANA hoặc tích hợp nền tảng như SAP Ariba/Central Procurement theo landscape. Không mặc định mọi dự án có các thành phần này. Nguồn: [SAP Learning – Outlining the Different Solutions for Sourcing in SAP](https://learning.sap.com/courses/sourcing-in-sap-s4hana/outlining-the-different-solutions-for-sourcing-in-sap).

### 6.2. Tách điều kiện đủ khỏi điểm so sánh

Một ma trận thiết kế nên kiểm tra điều kiện trước khi xếp hạng:

| Câu hỏi | Loại kiểm tra |
|---|---|
| Supplier/source có được dùng cho material/plant và thời điểm này không? | Điều kiện đủ |
| Có purchasing data, currency và điều kiện cần không? | Điều kiện đủ |
| Nguồn có bị chặn hoặc hết hiệu lực không? | Điều kiện đủ |
| Có đáp ứng deadline bắt buộc không? | Điều kiện đủ hoặc ngoại lệ cần xử lý |
| Giá và các chi phí liên quan thế nào? | So sánh thương mại |
| Chất lượng, năng lực và lịch sử giao hàng ra sao? | So sánh theo chính sách |
| Có quota/contract đã được duyệt phải xét không? | Quy tắc nguồn |

Nguồn có giá thấp nhất nhưng giao sau thời điểm bắt buộc chưa chắc là lựa chọn phù hợp. Ngược lại, chọn nguồn giá cao hơn phải có lý do và cơ sở phê duyệt theo chính sách đã đặt ra.

### 6.3. Source determination không phải thuật toán luôn chọn giá rẻ nhất

SAP phân biệt source determination trong MRP với ngoài MRP. Quota, source list, outline agreements và info records có cách tham gia theo ngữ cảnh và điều kiện; không có một thứ tự dùng chung cho mọi luồng. Nguồn: [SAP Learning – Identifying Additional Aspects of Source Determination](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/identifying-additional-aspects-of-source-determination).

Khi không tìm được nguồn, kiểm tra:

1. PR được tạo trong ngữ cảnh nào?
2. Source determination có được yêu cầu/thực hiện không?
3. Material, plant và delivery date dùng để xét là gì?
4. Dữ liệu nguồn có đúng tổ chức và validity không?
5. Có nhiều nguồn hợp lệ nhưng chưa chọn được duy nhất không?
6. Có điều kiện chặn, MRP relevance hoặc quota tác động không?

Đừng đổi supplier trên PO chỉ để qua thông báo khi chưa hiểu PR đang tham chiếu nguồn nào.

### 6.4. Source list và quota cần đọc đúng ý nghĩa

Source list có thể kiểm soát nguồn được dùng/bị chặn và MRP relevance theo cấu hình. Một source được liệt kê không tự chứng minh outline agreement chưa hết target quantity/value; cần xem thêm điều kiện sử dụng. Nguồn: [SAP Learning – Controlling Source Determination with Source Lists](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-source-lists-1).

Quota là công cụ điều phối nhu cầu qua thời gian. SAP lưu ý quota không có nghĩa mỗi PR thủ công tự bị chia tỷ lệ thành nhiều nguồn; trong trường hợp được mô tả, toàn bộ PR item được gán cho một nguồn theo quota. Nguồn: [SAP Learning – Controlling Source Determination with Quota Arrangements](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-quota-arrangements-1).

Nếu thiết kế cần 60 EA cho supplier A và 40 EA cho supplier B, phải làm rõ cách chia item/follow-on phù hợp. Không đặt quota 60/40 rồi mặc định một PR 100 EA luôn sinh đúng hai PO như mong muốn.

### 6.5. Đầu ra của sourcing

Một quyết định nguồn nên có:

~~~text
PR/item:
Material/service và plant:
Ngày/quantity cần:
Các nguồn được xem xét:
Nguồn được chọn:
Info record/contract/item nếu dùng:
Giá, price unit, currency và điều kiện:
Khả năng giao:
Lý do loại nguồn khác:
Trạng thái gán nguồn:
Bằng chứng và owner quyết định:
~~~

Nguồn đã chọn nhưng chưa gán vào PR hoặc chưa được dùng ở PO là một khoảng trống xử lý. Để kiểm chứng phải so source được duyệt với source thực sự trên follow-on document.

## 7. Thiết kế PO ở ba mức: header, item và lịch giao

### 7.1. Header: thống nhất đối tác và bối cảnh đặt mua

Các nội dung cần xác nhận ở header hoặc phạm vi chứng từ tương ứng:

- Supplier và purchasing organization.
- Company code, purchasing group.
- Document type và currency.
- Ngày chứng từ, payment/delivery terms liên quan.
- Trạng thái approval và output.

Không gom PR của nhiều supplier vào một PO có một supplier rồi kỳ vọng hệ thống tự chia theo supplier. Quy tắc gộp/tách follow-on phải phù hợp các dữ liệu tổ chức và thương mại.

### 7.2. Item: vật tư, quantity và đích nhận

| Nhóm | Cần kiểm tra |
|---|---|
| Material/service | Mã hoặc mô tả, specification và item category |
| Quantity | Lượng, order UoM, conversion về base UoM |
| Giá | Net price, price unit, order price UoM, currency, conditions |
| Tổ chức nhận | Plant, storage location/delivery address nếu áp dụng |
| Chi phí | Account assignment category và object nếu cần |
| Kiểm soát follow-on | GR expected, invoice expected, GR-based IV nếu dùng |
| Giao hàng | Tolerances, confirmations, delivery completion |
| Tham chiếu | PR item, info record hoặc outline agreement item |

Item category và account assignment category giải quyết hai câu hỏi khác nhau: cách xử lý mua và đối tượng nhận chi phí. Không xem chúng là hai tên của cùng một field.

### 7.3. Schedule lines: tách “cần đủ” thành lượng theo ngày

Ví dụ giả định một PO item 100 EA:

| Schedule line | Ngày cần giao | Quantity |
|---|---|---:|
| 1 | 10/01/2027 | 60 EA |
| 2 | 15/01/2027 | 40 EA |
| **Tổng** | | **100 EA** |

Nếu chỉ ghi delivery date 15/01 cho toàn bộ, báo cáo có thể không thể hiện yêu cầu bắt buộc phải có 60 EA ngày 10/01 theo cách mong muốn. Nếu dùng hai PO items thay cho schedule lines, phải có lý do thiết kế và cách tham chiếu PR rõ ràng.

Lịch giao trên PO, lịch supplier xác nhận và ngày GR là ba loại thông tin cần giữ riêng để đo đúng chậm giao. Không sửa ngày yêu cầu gốc chỉ để báo cáo không còn overdue khi supplier đã giao trễ.

### 7.4. Order unit, order price unit và base unit

PO có order unit gắn với quantity và order price unit gắn với giá. Chúng có thể khác nhau và cần conversion phù hợp. Nguồn: [SAP Help – Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html).

Ví dụ tự tạo:

~~~text
Base UoM: EA
Order UoM: BOX
1 BOX = 10 EA
Order quantity: 10 BOX = 100 EA
Net price: 1.200.000 VND cho 1 BOX
Tổng net value: 12.000.000 VND
Giá quy về EA: 120.000 VND/EA
~~~

Price unit là số lượng cơ sở của mức giá, còn order price UoM là loại đơn vị áp dụng cho giá; cần đọc cả hai. Nếu giá 1.200.000 cho 10 BOX thay vì 1 BOX, kết quả sẽ khác mười lần.

Khi GR nhập theo một đơn vị khác base UoM, hệ thống quy đổi về stockkeeping unit theo dữ liệu đơn vị phù hợp. Nguồn: [SAP Help – Units of Measure in Inventory Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/f962bd534f22b44ce10000000a174cb4.html).

Bảng đối chiếu phải giữ cả lượng gốc và lượng chuẩn hóa. Không so số “10 BOX” với “60 EA” bằng phép trừ trực tiếp.

### 7.5. Giá PO không chỉ là một số lấy từ supplier master

Purchasing conditions có thể gồm giá cơ bản, giảm giá, surcharge và các yếu tố khác; calculation schema và access sequence hỗ trợ cách xác định giá. Nguồn: [SAP Learning – Maintaining Purchasing Info Record](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/maintaining-purchasing-info-record).

Trước khi duyệt PO, cần xác nhận net price, price unit, currency, nguồn điều kiện và các khoản delivery cost/thuế nếu có. Không dùng giá ước tính PR để kết luận PO sai khi dữ liệu sourcing đã được cập nhật hợp lệ.

Nếu giá PO khác info record, kiểm tra conditions và change history thay vì sửa info record theo ngược một PO đơn lẻ mà chưa rõ mục đích.

### 7.6. Approval, output và supplier confirmation là các mốc riêng

Trong Public Edition, workflow của PO có preconditions, steps/recipients và điều kiện restart khi dữ liệu quan trọng thay đổi. Nguồn: [SAP Help – Manage Workflows for Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/46c9e5b6ba7a4feeb920ca1cbad68c73.html).

Thiết kế cần tách:

~~~text
PO được lưu
→ PO được phê duyệt theo cấu hình
→ Output được xử lý theo kênh đã chọn
→ Supplier xác nhận nếu quy trình dùng
→ Hàng được giao/nhận
~~~

Có PO number chưa chứng minh supplier đã nhận đơn. Output preview cũng không phải original output đã gửi; SAP nêu rõ giới hạn này trong app Manage Purchase Orders. Nguồn: [SAP Help – Manage Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/38cbf557c328be12e10000000a4450e5.html).

Trong bài chỉ thiết kế và kiểm chứng các mốc; không có thao tác gửi thông báo/PO tới supplier thật.

### 7.7. Tự động chuyển PR thành PO cần điều kiện

Gán một source chưa tự bảo đảm job sẽ tạo PO. Trong chức năng automatic PO generation được SAP mô tả, cần các điều kiện như nguồn duy nhất đã gán và các chỉ báo automatic PO liên quan; dữ liệu thiếu có thể để lại item chưa xử lý. Nguồn: [SAP Help – Automatic Generation of POs from Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/a87fb65334e6b54ce10000000a174cb4.html).

Nếu chọn tự động hóa, bổ sung vào thiết kế:

- Điều kiện chọn PR và release status.
- Nguồn duy nhất và điều kiện giá.
- Quy tắc gộp/tách.
- Phê duyệt/output sau tạo.
- Log item thành công và chưa thành công.
- Người xử lý ngoại lệ.
- Cách tránh chạy lại tạo follow-on trùng cho cùng lượng.

Không tự đổi indicator chỉ để job lấy được một PR mẫu khi chưa xác nhận mô hình nghiệp vụ.

## 8. Thiết kế giao nhận

### 8.1. Chọn có hoặc không inbound delivery theo quy trình

Hai nhánh phổ biến để phân tích:

| Nhánh | Cách thiết kế |
|---|---|
| GR tham chiếu PO | Kho dùng open PO items và nhập lượng thực nhận theo luồng được phép |
| Qua inbound delivery | Quản lý delivery/warehouse process trước và trong GR, giữ liên kết tới PO |

SAP có các scope/process minh họa tạo PO với inbound delivery và confirmation control phù hợp. Nguồn: [SAP Help – Create Purchase Order with Inbound Delivery](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/fa180c97a9bce438d0fac1d2386d71c2/fe6b478362b845cda64208ea58857ab9.html?locale=en-US&state=PRODUCTION&version=2608).

Nếu có EWM hoặc kho tích hợp, phải xác định nơi thực hiện GR, cập nhật về Inventory Management và nơi xem lỗi integration. Không lấy một hướng dẫn IM đơn giản áp nguyên cho warehouse-managed process.

### 8.2. Nhận thực tế khác thông tin supplier dự kiến

Trước khi post, kho kiểm tra:

- Supplier và delivery note/reference.
- PO item/inbound delivery đúng.
- Material, quantity và UoM thực nhận.
- Plant, storage location, stock type.
- Batch/serial/shelf-life nếu material yêu cầu.
- Tình trạng chất lượng và bước kiểm tra.
- Posting date và document date theo quy trình.

Đừng nhập đủ lượng PO chỉ vì màn hình đề xuất open quantity. Quantity đề xuất cần đối chiếu với hàng thực nhận.

### 8.3. Goods receipt và các chứng từ tạo ra

Với stock procurement thông thường, GR tham chiếu PO tạo material document, cập nhật stock; nếu movement có liên quan valuation thì có accounting document. Nguồn: [SAP Learning – Posting a Goods Receipt for Stock Material](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/posting-a-goods-receipt-for-stock-material_ed2c23f1-b874-4f21-8b87-f6063bde0dd4), [SAP Learning – Analyzing Material Valuation](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/analyzing-material-valuation).

Không khẳng định mọi GR đều tạo cùng một bút toán inventory/GRIR. Non-valuated GR, account-assigned item, price control, conditions và special procurement có thể làm kết quả khác.

### 8.4. Nhận hàng không đồng nghĩa stock đã sẵn dùng

Một material có QM có thể tạo inspection lot và stock được xử lý qua kiểm tra/usage decision theo cấu hình. Nguồn: [SAP Learning – Performing Quality Inspection at Goods Receipt](https://learning.sap.com/courses/performing-quality-management-at-goods-receipt-and-during-goods-movement/performing-quality-inspection-at-goods-receipt_ae444a15-af7d-4f17-b217-628c1e51758f).

Thiết kế phân biệt:

~~~text
Đã tới kho
→ đã post GR
→ stock type và vị trí nhận
→ kiểm tra/putaway/release nếu cần
→ sẵn sàng cấp phát
~~~

Thứ tự các bước kho chi tiết tùy giải pháp được dùng. Người làm Functional cần xác định điểm nào thực sự chứng minh “available for use”, không chỉ đọc tổng stock quantity.

### 8.5. Partial delivery, tolerance và delivery completed

Open quantity đơn giản bắt đầu từ lượng đã đặt trừ lượng đã giao ròng. Tuy nhiên trạng thái delivery completed và tolerance ảnh hưởng cách hệ thống coi item còn mở.

Trong tài liệu Inventory Management, SAP nêu delivery completed có thể làm open PO quantity bằng 0 dù chưa nhận đủ; cờ này thể hiện không còn kỳ vọng nhận thêm, không phải bằng chứng vật lý đủ hàng và không phải một chặn tuyệt đối mọi GR tiếp theo. Nguồn: [SAP Help – Underdeliveries, Overdeliveries, and Final Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/af63bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Vì vậy báo cáo kiểm chứng nên tách:

- Ordered quantity.
- Net received quantity.
- Chênh lượng số học.
- Open quantity theo hệ thống.
- Delivery completed/tolerance và lý do không kỳ vọng phần còn lại.

Không tick delivery completed chỉ để xóa overdue khi supplier vẫn còn nghĩa vụ giao theo thiết kế.

### 8.6. Return và reversal cần có ý nghĩa nghiệp vụ

Return delivery phản ánh việc hàng được trả theo quy trình; reversal sửa/hủy một movement đã ghi nhận theo tham chiếu và điều kiện cho phép. Không tự thay chúng cho nhau để làm PO history khớp.

Khi đối chiếu, tính lượng nhận ròng có xét chiều cộng/trừ và chứng từ tham chiếu. Nếu GR 60 EA, GR tiếp 40 EA rồi reversal 40 EA, lượng nhận ròng là 60 EA; không cộng mọi dòng dương/âm theo trị tuyệt đối thành 140 EA.

Không dùng movement type hoặc ngày tùy ý để xử lý sai stock/plant. Xác định chứng từ gốc, tình trạng stock, hóa đơn và các follow-on trước khi chọn bước sửa thích hợp.

## 9. Đối chiếu chứng từ và điểm bàn giao FI

### 9.1. Ma trận liên kết cần lưu theo item

| Bước | Khóa/bằng chứng | Cần khớp với bước trước |
|---|---|---|
| PR | PR number/item và nguồn nhu cầu | Material/service, plant, quantity, ngày cần |
| Sourcing | Source decision và đối tượng nguồn | PR item, validity, khả năng giao |
| PO | PO number/item, reference PR | Quantity, tổ chức, supplier, giá và lịch giao |
| Confirmation | Reference PO item, confirmed dates/quantity | Nội dung supplier xác nhận khác yêu cầu ở đâu |
| Inbound delivery nếu dùng | Delivery/item và PO reference | Material/quantity/địa điểm/lịch |
| GR | Material document/year/item | Quantity/UoM, stock type, reference và posting date |
| FI nếu movement valuated | Accounting document theo material document | Inventory/expense, GR/IR và price difference phù hợp |
| Return/reversal | Reference và hướng quantity/value | Sửa/giảm lần nhận nào |
| Invoice readiness | PO history và GR-based IV nếu dùng | Lượng/giá/ref nhận hàng dùng đối chiếu |

Một ID header không đủ khi cùng PO có nhiều item. Với integration, cần giữ thêm external reference để lần theo thông điệp supplier/warehouse mà không nhầm hai lần giao có cùng quantity.

### 9.2. Phép nối quantity

Trong một ca đơn giản chưa dùng delivery completed, chưa đổi ordered quantity và không có luồng đặc biệt:

~~~text
Net received
= GR receipts − returns − reversals làm giảm receipt
  + các movement bổ sung có tác động nhận phù hợp

Expected remaining for delivery
= Ordered quantity − Net received
~~~

Chuẩn hóa về cùng UoM trước khi tính. Khi dùng lịch giao, cần đối chiếu cả tổng item lẫn phần theo ngày; đủ tổng sau cùng chưa chứng minh đã giao đúng lịch.

Nếu report báo open quantity khác phép trừ, kiểm tra cờ completion, tolerance, thay đổi PO và phạm vi movement trước khi kết luận report sai.

### 9.3. Tác động giá trị cần xét price control

Trong ví dụ standard price, giá trị stock tại GR được tính theo standard price, GR/IR theo cơ sở PO phù hợp và chênh lệch có thể vào price difference account. Với moving average price, cách cập nhật stock value khác. Nguồn: [SAP Learning – Analyzing Material Valuation](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/analyzing-material-valuation).

Vì thế hai phép đối chiếu khác nhau:

~~~text
Lượng: PO/GR/return/stock quantity
Giá trị: valuation price, PO conditions, GR/IR và price differences
~~~

Đúng quantity không đảm bảo đúng accounting amount. Giá PO cao hơn standard price cũng không tự là lỗi; cần xác minh đúng giá mua và đúng quy tắc valuation.

### 9.4. Handover sang invoice verification

Trong GR-based invoice verification, invoice được gắn với individual deliveries/GR; cần chỉ báo ở PO item và GR có trước theo luồng tài liệu ERP được mô tả. PO history hỗ trợ xem quan hệ receipt–invoice. Nguồn: [SAP Help – Goods-Receipt-Based Invoice Verification](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Điểm bàn giao cần có:

- PO/item, supplier và currency.
- Goods/service receipt references đã được ghi đúng.
- Quantity/value ròng, return/reversal và lịch sử liên quan.
- GR-based IV hoặc PO-based logic đã được xác định.
- Các chênh lệch chưa giải quyết và người chịu trách nhiệm.

“Three-way match” là cách mô tả mục tiêu kiểm soát giữa PO, receipt và invoice; không nên dùng nó để khẳng định mọi item luôn có cùng bộ chứng từ. Service, non-valuated GR hoặc các quy trình khác cần đọc control của item.

### 9.5. Nhánh service để không nhầm giao nhận

Với service item của Public Edition được tài liệu mô tả, có thể chọn luồng invoice trực tiếp hoặc service entry sheet; các chỉ báo GR và GR-based IV liên quan cách chọn đó. Nguồn: [SAP Help – FAQ About Purchase Order](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e099f7fc66a54731b0373a434cf81f9b.html?locale=en-US&q=Service+performer&state=PRODUCTION&version=2608.500).

Vì vậy một PO dịch vụ không có inbound delivery hàng hóa chưa đủ chứng minh thiếu bước. Thiết kế phải ghi người xác nhận khối lượng/acceptance, kỳ thực hiện, đối tượng chịu chi phí và bằng chứng follow-on đúng loại dịch vụ.

## 10. Ca thiết kế tự chứa: nhu cầu 100 EA, đặt theo BOX và giao từng phần

### 10.1. Bối cảnh

Công ty giả định cần vật tư MAT-P01 để nhập stock tại plant P100, storage location S001. Company code C100, purchasing organization O100 và purchasing group G01 chỉ là mã học tập.

| Nhu cầu | Dữ kiện |
|---|---|
| Material | MAT-P01, base UoM EA |
| PR item | PR-A/item 10, nhãn giả định |
| Tổng quantity cần | 100 EA |
| Mốc cần | 60 EA trước hoặc trong 10/01/2027; 40 EA trước hoặc trong 15/01/2027 |
| Ngày xử lý sourcing | 05/01/2027 |
| Loại mua | Mua stock thông thường, không account assignment consumption |
| Order UoM | BOX |
| Conversion | 1 BOX = 10 EA |
| Giá trị | VND, chưa thuế, không freight/discount/FX |
| Valuation của ca | Standard price S = 110.000 VND/EA |
| Giao nhận | Qua inbound delivery theo thiết kế ca |
| Tolerance | Không overdelivery; không tự delivery completed trước khi nhu cầu được đáp ứng |
| Loại trừ | Không QM, batch, serial, WMS/EWM tích hợp hoặc special stock trong ca |

Ngày và mã không đến từ hệ thống thực tế. Thiết kế này chọn mua có PR và phê duyệt riêng PR/PO theo chính sách giả định; không đại diện mặc định SAP.

### 10.2. Sourcing theo điều kiện đã cho

Hai supplier có dữ liệu hợp lệ cho material/plant trong thời hạn cần xét, không bị chặn, không có quota arrangement tác động trong ca:

| Supplier | Giá cho 1 BOX | Khả năng giao được xác nhận để chọn nguồn |
|---|---:|---|
| SUP-A | 1.200.000 VND | 6 BOX ngày 10/01, 4 BOX ngày 15/01 |
| SUP-B | 1.100.000 VND | Sớm nhất 18/01 cho toàn bộ 10 BOX |

Theo chính sách giả định, hai mốc nhu cầu là bắt buộc; SUP-A được chọn vì đáp ứng hai mốc, còn SUP-B chưa đạt điều kiện thời gian. Quyết định này là kết quả đánh giá của buyer theo dữ kiện, không phải khẳng định source determination tự so thời gian/giá và chọn SUP-A.

So sánh:

~~~text
SUP-A: 10 BOX × 1.200.000 = 12.000.000 VND
SUP-B: 10 BOX × 1.100.000 = 11.000.000 VND
Chênh giá: 1.000.000 VND
~~~

Nguồn giá thấp hơn không được chọn vì không đáp ứng deadline trong ca. Hồ sơ giữ lý do cùng xác nhận khả năng giao, không ghi đơn giản “chọn supplier tốt nhất”.

### 10.3. Thiết kế PO expected

PO-A/item 10 là nhãn giả định cho follow-on của PR-A/item 10.

| Nội dung PO | Expected |
|---|---|
| Supplier | SUP-A |
| Quantity | 10 BOX |
| Conversion/base | 100 EA |
| Price | 1.200.000 VND/1 BOX |
| Net value | 12.000.000 VND |
| Plant/storage location | P100/S001 |
| PR reference | PR-A/item 10, 100 EA được xử lý qua PO này |
| Schedule line 1 | 6 BOX ngày 10/01/2027 |
| Schedule line 2 | 4 BOX ngày 15/01/2027 |
| Confirmation/inbound | Dùng theo thiết kế; lưu liên kết PO item |
| Approval/output | Phải có bằng chứng trạng thái riêng theo chính sách ca |

Kiểm tra quantity:

~~~text
6 BOX + 4 BOX = 10 BOX = 100 EA
~~~

Nếu PR vẫn được xem còn 100 EA chưa xử lý dù PO đã tạo, điều tra reference và processing status theo item. Không vội tạo một PO mới để “đáp ứng PR còn mở”.

### 10.4. Snapshot giao nhận mô phỏng

Giả sử các sự kiện sau đã xảy ra trong dữ kiện đề. Chúng không phải quan sát thực tế trên SAP:

| Ngày | Sự kiện | Quantity | Quantity nhận ròng cộng dồn |
|---|---|---:|---:|
| 10/01 | GR tham chiếu inbound delivery A1 | +6 BOX = +60 EA | 60 EA |
| 16/01 | GR tham chiếu inbound delivery A2 | +4 BOX = +40 EA | 100 EA |
| 17/01 | Trả 1 BOX từ lô nhận ngày 16/01 | −1 BOX = −10 EA | 90 EA |
| 20/01 | GR giao bù tham chiếu inbound delivery A3 | +1 BOX = +10 EA | 100 EA |

Giả định return làm giảm net received, supplier có nghĩa vụ giao bù theo lượng PO, PO quantity giữ 10 BOX và completion được xử lý đúng thiết kế.

Sau return ngày 17/01:

~~~text
Gross receipts đã post = 60 + 40 = 100 EA
Returns = 10 EA
Net received = 90 EA
Remaining arithmetic = 100 − 90 = 10 EA = 1 BOX
~~~

Sau giao bù:

~~~text
Gross receipts = 60 + 40 + 10 = 110 EA
Returns = 10 EA
Net received = 100 EA
~~~

110 EA gross receipts không phải overdelivery ròng trong ca vì có 10 EA return. Muốn đánh giá tolerance thật phải đọc control và PO history; không chỉ so tổng dòng GR dương với ordered quantity.

### 10.5. Đánh giá thời gian

- Mốc 60 EA ngày 10/01 được đáp ứng theo snapshot.
- Mốc 40 EA ngày 15/01 bị trễ ở receipt thứ hai ngày 16/01.
- Return khiến quantity đáp ứng ròng giảm vào ngày 17/01.
- Nhu cầu 100 EA ròng được hoàn tất lại ngày 20/01.

Không sửa schedule line gốc thành 16/01 hoặc 20/01 chỉ để lịch sử trông đúng hạn. Nếu có thay đổi cam kết được duyệt, giữ change history và tách requested date, confirmed date, actual receipt date.

### 10.6. Expected accounting cho ca standard price

Vì ca đã loại thuế, freight và ngoại tệ, preliminary receipt values minh họa như sau:

| Sự kiện | Stock tại 110.000/EA | GR/IR tại PO 120.000/EA | Price difference tăng |
|---|---:|---:|---:|
| GR 60 EA | Nợ 6.600.000 | Có 7.200.000 | Nợ 600.000 |
| GR 40 EA | Nợ 4.400.000 | Có 4.800.000 | Nợ 400.000 |
| Return 10 EA, giả định đảo theo cùng giá | Có 1.100.000 | Nợ 1.200.000 | Có 100.000 |
| GR giao bù 10 EA | Nợ 1.100.000 | Có 1.200.000 | Nợ 100.000 |

Tổng tác động ròng của ca:

~~~text
Stock quantity tăng = 100 EA
Stock value tăng = 11.000.000 VND
GR/IR credit ròng = 12.000.000 VND
Price difference debit ròng = 1.000.000 VND
~~~

Phép nối:

~~~text
11.000.000 + 1.000.000 = 12.000.000 VND
~~~

Đây là expected theo giả định của bài; tài khoản thật, chứng từ và valuation của return phụ thuộc reference/configuration thực tế. Không ghi các số trên vào observed nếu chưa có material/FI documents.

PO net value 12.000.000 không phải stock value 12.000.000 trong ca S-price này. Chênh lệch stock–PO đã được giải thích bằng standard price và price difference.

### 10.7. Phiếu kiểm chứng

| Điểm | Expected | Observed thực tế của bài |
|---|---|---|
| PR quantity | 100 EA | Chưa có hệ thống quan sát |
| PO reference | PR-A/item 10 | Chưa quan sát |
| PO quantity/value | 10 BOX; 12.000.000 VND | Chưa quan sát |
| Schedule lines | 6 BOX ngày 10/01; 4 BOX ngày 15/01 | Chưa quan sát |
| Net GR sau return | 90 EA | Chưa quan sát |
| Net GR cuối | 100 EA | Chưa quan sát |
| Stock increase cuối | 100 EA; 11.000.000 VND theo ca | Chưa quan sát |
| Material/FI docs | Đúng reference và chiều quantity/value | Chưa quan sát |
| Approval/output/confirmation | Trạng thái riêng được xác nhận | Chưa quan sát |

Snapshot mô phỏng được dùng để giải bài, không điền như một observation thật. Khi làm trên training system, người học bổ sung số chứng từ và kết quả thực sự.

## 11. Thực hành độc lập: nguồn giá rẻ, conversion và giao thiếu

### 11.1. Đề bài

Ca MAT-EX01 độc lập với MAT-P01. Không dùng conversion, giá, standard price hoặc supplier của ca trước.

Nhu cầu:

- Plant P200 cần 240 EA MAT-EX01 nhập stock trước hoặc trong 12/02/2027.
- PR-EX/item 10 ghi 240 EA; cần tham chiếu PR khi tạo PO.
- Base UoM EA; supplier bán theo CARTON.
- 1 CARTON = 12 EA.
- Không thuế, freight, ngoại tệ, QM, batch/serial hoặc warehouse integration trong bài.
- Không overdelivery; chưa đặt delivery completed khi vẫn cần giao bù.

Hai nguồn có dữ liệu mua hợp lệ và không bị chặn. Chính sách ca coi deadline là bắt buộc, không có quota/source rule khác:

| Supplier | Giá cho 1 CARTON | Quantity/lịch có thể cung cấp |
|---|---:|---|
| SUP-X | 960.000 VND | 20 CARTON ngày 12/02 |
| SUP-Y | 900.000 VND | 20 CARTON ngày 15/02 |

Snapshot mô phỏng của PO chọn SUP-X:

| Ngày | Sự kiện | Quantity |
|---|---|---:|
| 12/02 | GR đợt 1 | 15 CARTON |
| 13/02 | GR đợt 2 | 5 CARTON |
| 14/02 | Return từ đợt 2, supplier giao bù | 2 CARTON |
| 18/02 | GR giao bù | 2 CARTON |

Nhiệm vụ:

1. Chọn nguồn theo điều kiện của đề, tính PO quantity theo CARTON và net value.
2. Lập bảng quantity nhận ròng sau từng sự kiện theo EA và lượng còn cần.
3. Đánh giá phát biểu “đã nhận đủ 240 EA ngày 12/02 vì PO ghi 20 CARTON”.
4. Đánh giá phát biểu “tổng GR dương là 22 CARTON nên đã nhận vượt 2 CARTON”.
5. Một người báo rằng inbound delivery đủ 20 CARTON nhưng PO history chỉ có GR 15 CARTON: cần thêm bằng chứng nào trước khi sửa PO?
6. Nêu ít nhất bốn reference cần giữ để tránh nhận trùng khi có inbound delivery.

Tự tính trước khi đọc đáp án. Không có yêu cầu post giao dịch lên hệ thống.

### 11.2. Tự đối chiếu — sourcing và PO

SUP-X đáp ứng deadline trong dữ kiện nguồn; SUP-Y không đáp ứng ngày bắt buộc. Đây là quyết định theo chính sách ca, không phải thuật toán mặc định SAP.

~~~text
Order quantity = 240 / 12 = 20 CARTON
PO net value = 20 × 960.000 = 19.200.000 VND
Giá quy về EA = 960.000 / 12 = 80.000 VND/EA
~~~

PR-EX/item 10 cần được nối với đúng PO item 20 CARTON tương ứng 240 EA. Nếu PO thiếu conversion hoặc bị nhập 240 CARTON, quantity sẽ sai lớn.

### 11.3. Tự đối chiếu — lượng ròng và deadline

| Sau sự kiện | GR dương cộng dồn | Return cộng dồn | Net received | Còn cần theo số học |
|---|---:|---:|---:|---:|
| GR 12/02 | 15 CARTON | 0 | 180 EA | 60 EA = 5 CARTON |
| GR 13/02 | 20 CARTON | 0 | 240 EA | 0 |
| Return 14/02 | 20 CARTON | 2 CARTON | 216 EA | 24 EA = 2 CARTON |
| GR bù 18/02 | 22 CARTON | 2 CARTON | 240 EA | 0 |

Theo snapshot, đến hạn 12/02 chỉ có 180 EA được nhận. Receipt thêm ngày 13/02 muộn một ngày so với mốc nhu cầu. Quantity ròng sau return chỉ trở lại đủ vào ngày 18/02.

Tổng GR dương 22 CARTON gồm 2 CARTON giao bù cho return; ròng là 20 CARTON. Chưa có căn cứ gọi là overdelivery ròng.

### 11.4. Tự đối chiếu — inbound delivery và bằng chứng

Inbound delivery đủ quantity không chứng minh đã có GR đủ. Trước khi sửa PO, kiểm tra:

- Inbound delivery/item, quantity và GR status.
- Material document đã post hay chưa; có bị reverse không.
- GR thực tế gắn đúng PO item/delivery không.
- UoM và conversion trên các chứng từ.
- Có luồng kho/integration và log còn lỗi không.
- Stock quantity/type và posting date nếu cần xác nhận hàng đã sử dụng được.

Reference tối thiểu nên giữ gồm PR/item, PO/item, inbound delivery/item và material document/year/item. Bổ sung delivery note/supplier confirmation cùng reference return/reversal khi có.

Không post thêm 5 CARTON chỉ để làm history đủ trước khi xác định GR đã thiếu thật hay chỉ đang xem sai item/trạng thái.

## 12. Những sai lệch cần phát hiện khi thiết kế và kiểm thử

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng |
|---|---|---|
| PR vẫn còn nhu cầu dù đã có PO | Thiếu/sai item reference hoặc chỉ một phần quantity được xử lý | PR follow-on và PO item |
| PO chọn supplier không mong muốn | Khác ngữ cảnh source determination, validity hoặc nguồn đã gán | PR source, source list/quota/contract và ngày |
| Giá PO lệch 10/100 lần | Price unit/UoM/conversion sai | Conditions và quantity chuẩn hóa |
| PO number đã có nhưng supplier chưa biết | Approval/output chưa hoàn tất | Workflow và output log |
| Supplier báo đã giao nhưng stock chưa tăng | Có confirmation/delivery nhưng chưa GR hoặc integration lỗi | Delivery flow, material document và status |
| Hàng đã GR nhưng chưa cấp phát được | Stock type/QM/putaway hoặc restriction | Stock và warehouse/QM process |
| Gross receipts lớn hơn PO | Có return/reversal/giao bù | PO history theo dấu quantity |
| Open quantity 0 dù nhận thiếu | Delivery completed/tolerance hoặc quantity PO đã đổi | Item control và change log |
| Stock value khác PO value | Price control/conditions và price difference | Material/FI documents |
| Receipt cùng quantity xuất hiện hai lần | Nhận trùng theo PO và delivery hoặc hai lần post | References và timestamps |
| Return không mở lại nhu cầu mong muốn | Completion/control hoặc nghiệp vụ replacement khác thiết kế | PO item và history |
| Invoice không match receipt | GR-based IV/reference/date/quantity khác | PO controls, GR documents và invoice reference |

Mỗi dấu hiệu là giả thuyết khởi đầu. Không thay quantity, supplier hoặc completion flag chỉ vì một report tổng cho kết quả bất ngờ.

## 13. Thiết kế test và tiêu chí nghiệm thu

### 13.1. Happy path không đủ cho luồng giao nhận

Tối thiểu nên có các ca phù hợp phạm vi:

| Ca test | Expected cần chứng minh |
|---|---|
| PR chuẩn → nguồn hợp lệ → PO | Reference item/quantity và dữ liệu tổ chức đúng |
| Nhiều nguồn hợp lệ | Chọn nguồn theo quy tắc đã xác nhận, không gán mơ hồ |
| Nguồn không hợp lệ/hết hiệu lực | Có xử lý ngoại lệ đúng, không ép nguồn |
| Giá hoặc quantity thay đổi sau approval | Trạng thái/reapproval theo cấu hình được kiểm chứng |
| Partial receipt | PO history và open quantity phản ánh đúng |
| UoM khác nhau | Quantity/value quy đổi đúng |
| Return hoặc reversal | Net quantity và reference đúng |
| Inbound delivery chưa GR | Không bị báo thành đã nhận |
| Delivery completed khi nhận thiếu | Phân biệt physical quantity và open status |
| Valuated stock GR | Material/FI documents và giá trị khớp quy tắc |

Không cần mọi dự án kiểm thử mọi chức năng ngoài scope. Chọn ca theo requirement và các nhánh thực sự được thiết kế.

### 13.2. Mẫu ca kiểm chứng

~~~text
Tên ca:
Môi trường/edition/release:
Loại mua:
Company code/plant/storage location:
Purchasing organization/group:
Material/service:
Supplier và source reference:
Account assignment nếu cần:
UoM/conversion/price unit:
PR/item và quantity:
PO/item, quantity, value:
Schedule lines và ngày cần:
Approval/output expected:
Confirmation/inbound expected:
Receipt/return events:
Expected net received:
Expected stock/FI effect theo giả định:
Observed:
Reference chứng từ:
Sai lệch và nguồn cần điều tra:
Kết luận phạm vi:
~~~

Ghi expected trước khi chạy. Nếu observed khác, giữ lại giá trị gốc và giải thích; không sửa expected cho khớp mà không có thay đổi requirement được xác nhận.

### 13.3. Tiêu chí nghiệm thu

Một luồng được kiểm chứng khi:

- Có nhu cầu rõ loại mua, quantity, deadline và nơi nhận.
- Source được chọn có điều kiện và lý do, reference được giữ.
- PR–PO không bị bỏ sót hoặc mua trùng quantity.
- PO chốt đúng supplier, tổ chức, price/UoM và lịch.
- Approval, output và confirmation được kiểm tra riêng.
- GR chỉ phản ánh quantity thực và đúng luồng tham chiếu.
- Partial/return/reversal được tính theo ròng.
- Stock/value và FI được đối chiếu theo đúng control của item/material.
- Những điểm chưa có bằng chứng được ghi rõ.
- Handover invoice có đủ references và các ngoại lệ.

Kết quả không chỉ là “tạo được PO”. Người học cần có thể giải thích từ nhu cầu ban đầu đến quantity đã nhận ròng và giá trị ghi nhận, cùng nguyên nhân của mọi thay đổi trên đường đi.

## 14. Kết quả cần nhớ khi áp dụng

PR ghi nhu cầu nội bộ, sourcing xác định nguồn phù hợp, PO chốt nội dung đặt mua, còn receipt phải được chứng minh bằng quy trình giao nhận và chứng từ đúng. Mỗi bước có trạng thái riêng; không dùng trạng thái của bước trước để suy bước sau đã hoàn thành.

Với ca MAT-P01, quantity cuối ròng là **100 EA**, PO net value **12.000.000 VND** và stock value tăng **11.000.000 VND** theo standard price đã giả định. Với ca MAT-EX01, PO là **20 CARTON = 240 EA**, net value **19.200.000 VND**; receipt ròng chỉ đủ trở lại ngày 18/02 trong snapshot. Hai ca độc lập và không phải dữ liệu SAP thực tế.

Một bản thiết kế có giá trị là bản cho phép truy lại từng PR item, nguồn, PO item, lần giao và GR, đồng thời phân biệt rõ expected với observed. Đây là nền tảng để cấu hình, kiểm chứng và xử lý sai lệch giữa mua hàng, kho và kế toán.
