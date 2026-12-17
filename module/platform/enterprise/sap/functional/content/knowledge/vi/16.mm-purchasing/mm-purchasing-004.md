# Purchasing info record, source list và các dữ liệu hỗ trợ chọn nguồn

## 1. Chọn được supplier chưa đủ để chứng minh chọn đúng nguồn

Khi một purchase requisition được gán supplier không như mong đợi, nguyên nhân có thể nằm ở plant, thời hạn source list, loại info record, dữ liệu MRP, quota hoặc nguồn đã được gán sẵn. Nếu PO có giá khác giá người dùng đang xem, đó có thể là vấn đề condition record hoặc price unit, chưa chắc là lỗi chọn nguồn.

Bài thuộc chương Mua hàng và phạm vi SAP Functional, nối dữ liệu master của MM với PR, PO và các điều kiện kiểm chứng. Mục tiêu là giải thích **nguồn nào được phép dùng, nguồn nào được hệ thống chọn và giá nào được đưa vào chứng từ** bằng bằng chứng cụ thể.

Sau bài, người học cần có thể:

- Đọc purchasing info record theo supplier, material, purchasing organization, plant và loại mua.
- Phân biệt source list với info record, quota và outline agreement.
- Kiểm tra ngày hiệu lực, quantity/UoM, price unit và nguồn condition.
- Giải thích khác biệt giữa source determination trong MRP và ngoài MRP.
- Tách Fixed source, Regular supplier, automatic sourcing và automatic PO.
- Khoanh vùng trường hợp không tìm thấy nguồn, có nhiều nguồn hoặc nguồn/giá khác kỳ vọng.
- Lập ca kiểm chứng có expected và observed riêng.

### 1.1. Ba câu hỏi độc lập

| Câu hỏi | Dữ liệu thường cần xem |
|---|---|
| Nguồn nào tồn tại và phù hợp phạm vi? | Supplier, info record, contract/scheduling agreement, source list |
| Vì sao nguồn được gán cho nhu cầu? | Ngữ cảnh PR/MRP, ngày tham chiếu, quota, Fixed/MRP relevance và nguồn trên item |
| Vì sao PO dùng mức giá đó? | Info record/outline agreement conditions, ngày xác định giá, scale, UoM và điều kiện trên PO |

Không dùng một ảnh chụp giá thấp nhất để trả lời cả ba câu hỏi.

SAP Learning mô tả source determination là bước xác định nguồn cho PR và chỉ rõ logic trong MRP khác logic ngoài MRP. Nguồn: [SAP Learning – Identifying Additional Aspects of Source Determination](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/identifying-additional-aspects-of-source-determination).

### 1.2. Phạm vi ví dụ

Bài dùng stock material mua ngoài thông thường để làm rõ quan hệ dữ liệu. Các mã material, supplier, plant, tổ chức mua, giá, ngày và nhãn PR/PO đều **giả định độc lập để học**. Chưa có thao tác hoặc dữ liệu quan sát trên SAP thực tế.

Quy tắc và tên app trong nguồn có phạm vi edition/release riêng. Không coi bảng dữ liệu của bài là cấu hình chuẩn của mọi SAP ERP, S/4HANA on-premise/Private Edition hoặc Public Edition. Khi kiểm chứng hệ thật, ghi đúng môi trường và chức năng đã dùng.

## 2. Bản đồ các đối tượng dữ liệu

~~~mermaid
flowchart TD
    R["Nhu cầu: material, plant, lượng, ngày, loại mua"] --> S["Xác định nguồn theo ngữ cảnh"]
    BP["Supplier và dữ liệu tổ chức"] --> S
    PIR["Purchasing info record"] --> S
    SL["Source list theo material / plant / thời hạn"] --> S
    Q["Quota arrangement nếu áp dụng"] --> S
    OA["Contract / scheduling agreement"] --> S
    S --> A["Nguồn được gán trên PR hoặc follow-on"]
    A --> PO["PO item"]
    PIR --> P["Điều kiện giá và dữ liệu mua"]
    OA --> P
    P --> PO
    PO --> V["Đối chiếu nguồn, giá, UoM và tham chiếu"]
~~~

Sơ đồ là bản đồ điều tra, không mô tả một thuật toán ưu tiên áp dụng cho mọi quy trình.

### 2.1. Mỗi đối tượng trả lời một câu hỏi khác nhau

| Đối tượng | Vai trò chính khi khảo sát | Không tự chứng minh |
|---|---|---|
| Supplier/business partner | Bên cung cấp và dữ liệu sử dụng theo tổ chức | Có giá hoặc được phép cung cấp mọi material |
| Material master | Định danh, UoM và các điều khiển mua/kế hoạch | Supplier nào sẽ được chọn |
| Purchasing info record | Dữ liệu quan hệ supplier–material và dữ liệu mua theo tổ chức | Là nguồn duy nhất hoặc đã có PO |
| Source list | Nguồn theo material/plant và thời hạn, với các chỉ báo liên quan | Giá thấp nhất, còn quota hợp đồng hoặc supplier đã xác nhận giao |
| Quota arrangement | Điều phối nhu cầu giữa nguồn qua thời kỳ | Chia mọi PR thành nhiều tỷ lệ cố định |
| Outline agreement | Nguồn theo một thỏa thuận khung/item cụ thể | Thỏa thuận còn khả năng dùng chỉ vì source list còn hiệu lực |
| PR item | Nhu cầu và nguồn thực sự đã được gán nếu có | PO đã được tạo hoặc đã gửi |
| PO item | Nguồn/điều kiện thực tế của đơn mua | Dữ liệu master sau đó đã được sửa thì PO cũ tự thay |

### 2.2. Không nhầm danh mục nguồn với kết quả gán nguồn

Danh sách có ba supplier là **candidate set**. PR đã được gán supplier B là **assignment result**. PO có supplier B nhưng không tham chiếu contract mong muốn là một follow-on result cần kiểm tra thêm.

Một bảng kiểm chứng nên giữ đủ ba tầng:

~~~text
Nguồn tồn tại
→ nguồn hợp lệ theo điều kiện và ngữ cảnh
→ nguồn thực sự được gán
→ nguồn/điều kiện thực sự trên PO
~~~

Nếu chỉ đọc master data sau khi sự cố đã xảy ra, chưa đủ để giải thích lựa chọn của một PR được tạo trước lần thay đổi. Cần ngày và change history phù hợp.

## 3. Purchasing info record: dữ liệu quan hệ mua

### 3.1. Phạm vi của một info record

Purchasing info record lưu thông tin về material và supplier, gồm giá/conditions theo purchasing organization hoặc plant, planned delivery time, tolerances và tham chiếu last PO trong phạm vi tài liệu mô tả. Nguồn: [SAP Help – Purchasing Info Record](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/4b7fb65334e6b54ce10000000a174cb4.html?version=2023.latest).

Điều cần tránh là đọc “supplier A có info record” như một câu đầy đủ. Phải có tổ hợp:

~~~text
Supplier
+ Material hoặc phạm vi không có material nếu được dùng
+ Purchasing organization
+ Plant nếu có dữ liệu riêng plant
+ Info record category
+ Dữ liệu/conditions hiệu lực cần kiểm tra
~~~

Một số chức năng hỗ trợ info record theo material group khi không có material; bài không mở rộng ca stock material sang mọi loại free-text procurement.

### 3.2. Cấp dữ liệu

General data và purchasing organization data là các phần khác nhau; có thể có thêm dữ liệu riêng purchasing organization/plant. Nguồn: [SAP Learning – Maintaining Purchasing Info Record](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/maintaining-purchasing-info-record).

| Cấp/phạm vi | Câu hỏi cần trả lời |
|---|---|
| General | Có đúng quan hệ supplier–material và thông tin chung không? |
| Purchasing organization | Dữ liệu mua của tổ chức O100 có tồn tại không? |
| Purchasing organization/plant | P100 có điều kiện riêng cần dùng không? |
| Conditions | Giá/điều kiện nào phù hợp thời điểm và quantity? |

Nếu một người chỉ mở general data, việc không thấy giá không tự chứng minh toàn bộ info record không có conditions. Ngược lại, có general record không chứng minh đã mở rộng đủ purchasing organization.

SAP support cũng phân biệt PIR có hoặc không có purchasing organization data; chức năng tạo/display chỉ với material và supplier có thể chỉ cho thấy phần general. Nguồn: [SAP Help – Purchasing Info Record (MM-PUR-VM-REC)](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362168709.html?q=VE86).

### 3.3. Info record category phải phù hợp loại mua

Các category được SAP mô tả gồm Standard, Subcontracting, Consignment và Pipeline. Category xác định quy trình mua mà dữ liệu phục vụ. Nguồn: [SAP Help – Manage Purchasing Info Records](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/49e387576b49ab76e10000000a441470.html?locale=en-US).

Ví dụ một standard procurement đang tìm giá nhưng người dùng mở subcontracting info record cùng supplier/material. Hai giá trị cùng mã đối tác không làm chúng trở thành cùng nguồn dữ liệu.

Phiếu điều tra nên có cột category, thay vì chỉ info record number. Không chuyển category hoặc tạo bản ghi trùng khi chưa xác định quy trình.

### 3.4. Dữ liệu mua ảnh hưởng các bước sau

Khi thiết kế, kiểm tra tối thiểu các nhóm sau:

| Nhóm | Nội dung cần ghi nhận | Điểm tác động cần thử |
|---|---|---|
| Đơn vị | Order unit, conversion, order price unit | Lượng và giá trên PO |
| Quantity | Standard/minimum quantity hoặc rounding nếu có | Khả năng đặt đúng nhu cầu |
| Delivery | Planned delivery time, shipping instructions | Lịch đề xuất và điều kiện giao |
| Tolerance | Under/overdelivery controls | Cách nhận từng phần hoặc vượt lượng |
| Invoice/confirmation | Các chỉ báo sử dụng trong quy trình | Follow-on của PO |
| Text/reference | Ghi chú, PO text, last document | Nội dung được mang sang chứng từ |
| Pricing | Giá, scale, currency, validity | Net/effective value theo conditions |

Đây là phiếu kiểm tra đề xuất, không phải cam kết mọi app hiển thị mọi field. Planned delivery time là dữ liệu kế hoạch, không phải xác nhận supplier đã hứa giao đúng ngày; tolerance là điều khiển chấp nhận nghiệp vụ, không phải lượng đặt mua.

### 3.5. General memo khác PO text

Info record có thể chứa internal memo và PO text với mục đích hiển thị/in khác nhau theo tài liệu. Nguồn: [SAP Help – Purchasing Info Record](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/4b7fb65334e6b54ce10000000a174cb4.html?version=2023.latest).

Với một thông số kỹ thuật phải thông báo supplier, cần kiểm tra nó xuất hiện trong nội dung PO/output đúng cách. Không đặt thông tin bắt buộc chỉ ở một memo nội bộ rồi coi là đã được truyền tới supplier.

Với ghi chú chỉ phục vụ buyer, cần biết nó có được in/truyền hay không theo cấu hình. Đây là câu hỏi về đầu ra dữ liệu, không phải thao tác gửi PO trong bài.

## 4. Conditions và giá: tách khỏi quyết định nguồn

### 4.1. Có info record khác có điều kiện giá dùng được

Khi điều tra giá, cần đọc một tập giá trị:

~~~text
Condition/source
+ validity hoặc ngày liên quan
+ amount
+ currency
+ pricing quantity / price unit
+ order price UoM
+ scale và quantity dùng để xét
+ cấp purchasing organization/plant
~~~

Info record tồn tại nhưng conditions hết hiệu lực là tình huống khác với không có info record. Giá hiển thị ở một overview cũng chưa đủ để kết luận condition nào sẽ đi vào PO.

### 4.2. Condition technique không phải source determination

Condition types, access sequence và calculation schema tổ chức các yếu tố giá như gross price, discount, surcharge và freight. Info record/contract có thể chứa time-dependent conditions, trong khi PO lưu conditions theo phạm vi chứng từ. Nguồn: [SAP Learning – Maintaining Purchasing Info Record](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/maintaining-purchasing-info-record).

Cách phân biệt hai luồng:

~~~text
Source determination:
Material/plant/ngày/ngữ cảnh → source được gán

Price determination:
Supplier/source/điều kiện/ngày/quantity → giá trên purchasing document
~~~

Nếu PR chọn supplier A vì source rule, PO có thể dùng conditions của A. Điều đó không nói hệ thống đã so giá A với tất cả supplier rồi chọn rẻ nhất.

Khi tìm nguyên nhân, không dùng pricing condition analysis để giả định có một màn hình tương tự giải thích toàn bộ source determination. Hai chức năng có cách điều tra khác nhau.

### 4.3. Cấp plant có thể giải thích giá khác kỳ vọng

Tài liệu Public Edition mô tả cách PO tìm dữ liệu info record riêng purchasing organization/plant trước khi dùng cấp purchasing organization; conditions hợp lệ và last purchasing document có thể tham gia đề xuất giá tùy dữ liệu. Nguồn: [SAP Learning – Maintaining Purchasing Info Record, Public Edition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-purchasing-info-record_a3b03f6b-d796-43f2-88e5-cdaa282ac99d).

Ví dụ giả định supplier A/material M1:

| Phạm vi | Giá được cung cấp |
|---|---:|
| O100, không riêng plant | 2.000.000 VND/BOX |
| O100/P100 | 1.900.000 VND/BOX |

Một PO cho P100 có giá 1.900.000 có thể phù hợp với dữ liệu riêng plant, dù người dùng mở overview cấp O100 thấy 2.000.000. Cần xác nhận điều kiện thực sự trên PO và cách xác định giá của hệ đang dùng.

Không thay giá P100 thành 2.000.000 chỉ để khớp màn hình người kiểm tra đang xem.

### 4.4. Không lấy standard price của material làm giá mua mặc định

Standard price hoặc moving average price ở dữ liệu valuation phục vụ mục đích định giá tồn kho theo thiết kế; không xem chúng như một supplier quotation.

Trong ví dụ tự tạo, standard price 88.000 VND/EA và net PO price 95.000 VND/EA là hai đại lượng có thể khác hợp lệ. Chọn nguồn/giá PO cần căn cứ Purchasing, không tự chép giá valuation vào info record.

Nếu cần phân tích tác động FI của giá mua khác valuation, đó là bước đối chiếu giá trị tiếp theo; không sửa nguồn thương mại chỉ để giảm price difference.

### 4.5. UoM và price unit

PO có order unit gắn quantity và order price unit gắn net price; cần conversion nếu khác nhau. Nguồn: [SAP Help – Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html).

Ví dụ tự tạo:

~~~text
Base UoM = EA
Order UoM = BOX
1 BOX = 20 EA
Info price = 1.900.000 VND cho 1 BOX

Price per EA = 1.900.000 / 20 = 95.000 VND/EA
Demand 240 EA = 12 BOX
Net value = 12 × 1.900.000 = 22.800.000 VND
~~~

Nếu người dùng so 1.900.000 với 95.000 và kết luận một giá cao hơn 20 lần, họ đang so khác UoM. Nếu giá 1.900.000 áp cho 10 BOX thay vì 1 BOX, phép tính phải chia thêm pricing quantity.

Luôn giữ giá gốc và giá chuẩn hóa trong bảng so sánh để kiểm tra ngược được.

### 4.6. Scale phải được xác định rõ

Một ca giá theo lượng cần nêu:

- Quantity dùng để xét scale.
- UoM của scale.
- Ngưỡng và giá ở từng ngưỡng.
- Cách scale áp dụng theo condition type/cấu hình.
- Giá trị cuối cùng trên PO.

Không tự mặc định mọi scale đều tính giá một mức cho toàn bộ quantity. Trong ví dụ của bài, nếu dùng all-units scale thì sẽ ghi rõ giả định đó.

### 4.7. Info Update không đồng nghĩa mọi PO price viết lại conditions

Info record có thể được tạo/cập nhật từ purchasing documents theo Info Update và cấu hình; loại chứng từ quyết định nội dung nào được cập nhật. Không hiểu đó là một thao tác luôn ghi đè mọi condition bằng giá PO mới nhất. Tài liệu ERP phân biệt cập nhật conditions từ quotation với cập nhật last document/order price history từ PO. Nguồn: [SAP Help – Updating Info Records (InfoUpdate)](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/517fb65334e6b54ce10000000a174cb4.html).

Khi cần giải thích giá default, kiểm tra cả điều kiện hiện có lẫn last document/reference. Khi cần sửa giá lâu dài, chọn đúng công việc duy trì conditions, không mặc định chỉnh một PO là đã sửa toàn bộ master data.

Trong chiều ngược lại, sửa conditions hôm nay không chứng minh mọi PO/PR đã lưu trước đó tự nhận giá mới. Muốn biết tác động, kiểm tra chứng từ cụ thể, thời điểm và thao tác repricing nếu quy trình có dùng.

## 5. Source list: nguồn theo material, plant và thời hạn

### 5.1. Đọc đúng một record

Một source list record gắn material/plant với nguồn và thời gian áp dụng. Nguồn có thể được nhận diện bằng supplier/purchasing organization hoặc outline agreement item phù hợp. Các nội dung Fixed, blocked và MRP relevance có vai trò khác nhau. Nguồn: [SAP Learning – Controlling Source Determination with Source Lists](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-source-lists-1).

Bảng kiểm tra:

| Field/nhóm | Câu hỏi |
|---|---|
| Material/plant | Đúng nhu cầu đang xử lý không? |
| Valid from/to | Ngày tham chiếu có nằm trong thời hạn không? |
| Supplier/purchasing organization | Đúng nguồn và tổ chức mua không? |
| Outline agreement/item | Đang chỉ supplier chung hay chỉ thỏa thuận cụ thể? |
| Fixed source | Có tác dụng ưu tiên trong ngữ cảnh nào? |
| Blocked source | Nguồn đang bị loại trong phạm vi record nào? |
| MRP indicator | Có được dùng trong planning run, theo cách nào? |

Không chuyển một kết luận ở P100 sang P200 chỉ vì hai plant mua cùng material.

### 5.2. Ngày validity phải gắn với ngữ cảnh

Trong tài liệu học S/4HANA được dẫn, source list khi xác định nguồn thủ công xét delivery date của PR; trong MRP xét requirements date, với lưu ý cho reorder-point planning. Nguồn: [SAP Learning – Controlling Source Determination with Source Lists](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-source-lists-1).

Cách kiểm tra không nên chỉ ghi “ngày hôm nay”. Tách:

~~~text
Ngày tạo/chạy
Ngày delivery của PR
Requirements date trong planning nếu liên quan
Ngày hiệu lực source list
Ngày/loại xác định giá của purchasing document
Ngày hiệu lực conditions
~~~

Một record kết thúc 31/03 có thể không áp cho nhu cầu 10/04 dù PR được tạo ngày 20/03. Đồng thời, thời hạn source list và thời hạn condition price là hai bộ dữ liệu khác nhau.

Nếu tài liệu release hoặc quy trình cụ thể dùng ngày khác, phải ghi đúng ngày thực sự đã dùng. Không dựa vào một cột “Valid” trên list mà bỏ ngữ cảnh.

### 5.3. Fixed source không phải global favorite supplier

Fixed đánh dấu một nguồn ưu tiên trong source list theo điều kiện của chức năng. Nó không phải cờ đánh giá chất lượng supplier cho toàn doanh nghiệp, cũng không thay thế MRP relevance.

Ví dụ giả định source A là Fixed cho material M1/P100 trong tháng 3. Điều đó không có nghĩa A là supplier ưu tiên của material M2 hoặc P200, hay A được chọn cho nhu cầu tháng 4.

Cũng cần phân biệt Fixed trên source list với supplier/source đã gán trên một PR item. Sửa master data không tự chứng minh PR cũ đã được gán lại.

### 5.4. Source list requirement

Có thể có yêu cầu source list ở plant hoặc trong dữ liệu purchasing của material. Nếu có yêu cầu này, việc duy trì nguồn hợp lệ trở thành điều kiện cần kiểm tra trong quy trình mua liên quan. Nguồn: [SAP Help – Maintaining the Source List](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/787fb65334e6b54ce10000000a174cb4.html).

Không suy từ “info record có giá” rằng mọi điều kiện source list requirement đã được đáp ứng. Hai tình huống phải tách:

| Info record | Source list hợp lệ theo yêu cầu | Kết luận điều tra |
|---|---|---|
| Có | Có | Kiểm tra tiếp điều kiện nguồn/ngữ cảnh |
| Có | Không | Giá tồn tại chưa giải quyết điều kiện source list |
| Không hoặc thiếu scope | Có | Source list chưa bảo đảm dữ liệu giá/PO đầy đủ |
| Thiếu cả hai | Không | Hai nhóm gap cần xử lý riêng |

Source list requirement không nên được mô tả như một bộ chặn toàn bộ mọi loại giao dịch trong hệ. Nếu cần kiểm soát một ngoại lệ cụ thể, phải test đúng quy trình đó.

### 5.5. Blocked source có phạm vi

Block trong source list khác với block supplier/business partner, purchasing block hoặc một trạng thái chất lượng. Khi nguồn không được dùng, ghi đúng đối tượng và thời hạn block.

Phiếu điều tra:

~~~text
Block đang nằm ở:
Material/plant/source:
Thời hạn:
Quy trình đang bị tác động:
Thông báo quan sát:
Điều kiện sử dụng lại:
Owner xác nhận:
~~~

Không gỡ block như một bước thử mặc định. Nếu block có lý do nghiệp vụ, lựa chọn nguồn thay thế cần đi theo dữ kiện đó.

Deletion flag cũng không được dùng như tên khác của functional block. Nội dung hỗ trợ SAP lưu ý info record đánh dấu deletion có thể vẫn được xem xét trong purchasing theo hành vi được mô tả. Nguồn: [SAP Help – Purchasing Info Record (MM-PUR-VM-REC)](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362168709.html?q=VE86).

### 5.6. MRP indicator và scheduling agreement

MRP relevance điều khiển nguồn tham gia planning run. Với scheduling agreement, có chỉ báo cho phép sinh schedule lines theo cơ chế phù hợp. Không đặt chỉ báo chỉ để một record trông giống mẫu nếu quy trình không dùng scheduling agreement.

Nếu requirement là tạo PR có supplier, expected khác requirement tạo delivery schedule lines của agreement. Test phải nói rõ follow-on mong đợi.

### 5.7. Source list không kiểm tra mọi ràng buộc hợp đồng

Source list còn hiệu lực không đủ chứng minh contract còn target/open quantity hoặc value. SAP Learning lưu ý source list không tự kiểm tra outline agreement đã dùng hết; cần giải pháp kiểm soát thích hợp cho yêu cầu đó. Nguồn: [SAP Learning – Controlling Source Determination with Source Lists](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-source-lists-1).

Khi nguồn là agreement item, kiểm tra cả:

- Document/item đúng.
- Thời hạn.
- Release/processing/block status.
- Material/plant/purchasing scope.
- Target và lượng/giá trị đã sử dụng theo hợp đồng.
- Điều kiện follow-on và workflow liên quan.

Không coi source list như một bản sao đầy đủ của contract.

## 6. Quota và các chỉ báo khác

### 6.1. Quota điều phối nhu cầu theo thời kỳ

Quota arrangement quản lý các nguồn ở plant và phân bổ nhu cầu phát sinh qua một khoảng thời gian. Trong source determination ngoài MRP được nguồn SAP mô tả, quota rating dựa trên quota-allocated quantity, quota base quantity và quota; nguồn có rating nhỏ hơn được chọn. Một PR thủ công không mặc nhiên bị chia theo phần trăm quota. Nguồn: [SAP Learning – Controlling Source Determination with Quota Arrangements](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/controlling-source-determination-with-quota-arrangements-1).

~~~text
Quota rating
= (Quota-allocated quantity + Quota base quantity) / Quota
~~~

Quota-allocated quantity phản ánh lượng đã gán theo cơ chế áp dụng. Quota base quantity giúp điều chỉnh điểm xuất phát. Không sửa các số này để ép một supplier cho một đơn khẩn khi chưa có quyết định về chính sách nguồn.

### 6.2. Ví dụ quota độc lập

Giả định material M-QUOTA/P300 có ba nguồn hợp lệ và đủ các điều kiện khác. Nhu cầu PR thủ công tiếp theo là 60 EA; mọi nguồn có capacity, không có giới hạn bổ sung trong ca.

| Nguồn | Quota | Allocated quantity | Base quantity | Rating trước |
|---|---:|---:|---:|---:|
| A | 3 | 900 | 0 | 300 |
| B | 2 | 400 | 0 | 200 |
| C | 1 | 0 | 250 | 250 |

Theo công thức và giả định ca, B được chọn cho **toàn bộ 60 EA**. Sau khi lượng gán được cập nhật:

~~~text
B allocated quantity = 400 + 60 = 460
B rating = 460 / 2 = 230
~~~

Không chia 30 EA cho A, 20 cho B và 10 cho C chỉ vì quota là 3:2:1. Cũng không kết luận B rẻ nhất; bảng không cung cấp giá.

Ca này chỉ minh họa một lựa chọn ngoài MRP với các điều kiện đã loại trừ. Nếu có splitting, minimum/maximum quantity hoặc quy tắc MRP khác, phải thiết kế và kiểm tra riêng.

### 6.3. Các cờ dễ bị gọi chung là “supplier ưu tiên”

| Tên/nhóm | Nơi/phạm vi cần kiểm tra | Không tương đương |
|---|---|---|
| Fixed source | Source list record theo material/plant/thời hạn | MRP relevance |
| Regular supplier | Info record và điều kiện cấu hình liên quan | Luôn dùng trong mọi MRP |
| Relevant for automatic sourcing | Info record trong logic hỗ trợ tương ứng | Được phép tự tạo PO |
| Automatic PO | Dữ liệu và điều kiện conversion/automation | Nguồn đã hợp lệ duy nhất |
| Assigned source/fixed supplier trên PR | Trạng thái của nhu cầu cụ thể | Master source list đã đổi theo |
| Blocked source | Phạm vi nguồn bị chặn | Deletion indicator |

Regular supplier có điều kiện riêng và ngữ cảnh Retail/MRP có khác biệt; không lấy từ “regular” để suy mọi nguồn đều dùng cùng thứ tự. Nguồn: [SAP Learning – Identifying Additional Aspects of Source Determination](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/identifying-additional-aspects-of-source-determination).

### 6.4. Nguồn duy nhất chưa đủ để automatic PO thành công

Automatic generation of PO còn xét các điều kiện dữ liệu/chỉ báo và có thể để lại item chưa xử lý nếu thiếu dữ liệu hoặc không có nguồn duy nhất. Nguồn: [SAP Help – Automatic Generation of POs from Requisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/a87fb65334e6b54ce10000000a174cb4.html).

Đánh giá tự động hóa theo từng lớp:

~~~text
PR đủ điều kiện xử lý
→ có nguồn hợp lệ duy nhất đã gán
→ đủ dữ liệu giá/đơn vị/tổ chức
→ thỏa điều kiện automatic PO
→ tạo follow-on
→ xử lý approval/output theo thiết kế
~~~

Không đánh dấu “nguồn lỗi” khi nguồn đã gán đúng nhưng PO conversion thất bại do một điều kiện sau đó.

## 7. Ngữ cảnh chọn nguồn và cách dự đoán kết quả

### 7.1. Không dùng một bảng ưu tiên cho mọi SAP process

Các câu hỏi cần chốt:

1. PR được tạo thủ công, từ MRP hay từ một nghiệp vụ khác?
2. Chức năng có yêu cầu automatic source determination không?
3. Nguồn đã gán sẵn hay đang tìm mới?
4. Ngày delivery/requirements và plant là gì?
5. Có quota hoặc source list requirement không?
6. Có outline agreement/info record đủ điều kiện không?
7. Có phân biệt classic MRP/MRP Live hoặc giải pháp planning tích hợp cần đọc tài liệu riêng không?

Không dùng thuật toán pricing trong Product Cost Planning, retail sales-price calculation hoặc một planning solution khác để giải thích trực tiếp lựa chọn source của PR mua hàng.

### 7.2. Khung so sánh MRP và ngoài MRP

| Nội dung | Ngoài MRP, ví dụ PR thủ công | Trong MRP |
|---|---|---|
| Mục tiêu xử lý | Gán nguồn cho nhu cầu đang xử lý | Tạo procurement proposals trong planning |
| Source list Fixed | Có ý nghĩa ưu tiên theo điều kiện chức năng | Không thay cho MRP indicator |
| MRP relevance | Không phải cùng điều kiện như Fixed | Cần kiểm tra trong dữ liệu và thuật toán release |
| Nguồn không duy nhất | Có thể cần chọn/xử lý bổ sung | Có thể áp quy tắc lựa chọn khác hoặc tạo proposal chưa có source |
| Agreement/schedule lines | Phụ thuộc thao tác follow-on | Có thể tạo schedule lines khi đáp ứng điều kiện |

SAP Learning trình bày trong manual source determination: quota được xét trước, sau đó source list và các nguồn tiếp theo; trong planning run, tiêu chí MRP-related được dùng. Nguồn: [SAP Learning – Outlining Source Determination](https://learning.sap.com/courses/sourcing-in-sap-s4hana/outlining-source-determination).

Bảng không thay thế toàn bộ thuật toán của release. Dùng nó để tránh suy luận sai, rồi kiểm tra tài liệu và kết quả thật cho chức năng đã chọn.

### 7.3. Khi có nhiều nguồn

Phân biệt:

- Nhiều nguồn được liệt kê nhưng chỉ một nguồn hợp lệ tại ngày cần.
- Nhiều nguồn hợp lệ nhưng có một Fixed/quota result rõ.
- Nhiều nguồn vẫn đủ điều kiện và hệ không xác định được duy nhất.
- Nguồn đã gán trước khi người dùng chạy chức năng đang quan sát.

Không tự tạo thêm source list chỉ vì thấy hai info records. Cần biết nghiệp vụ muốn giữ quyền chọn cho buyer hay muốn một quy tắc tự động.

### 7.4. Khi không có nguồn

“Không có nguồn” có thể do:

| Nhóm | Ví dụ |
|---|---|
| Dữ liệu thiếu | Không có purchasing organization data hoặc agreement phù hợp |
| Khác scope | Đúng supplier nhưng sai plant/category/purchasing organization |
| Thời gian | Source list/condition không phù hợp ngày cần |
| Điều khiển | Block, requirement hoặc chỉ báo MRP/automatic sourcing |
| Ngữ cảnh | Chức năng chưa chạy source determination hoặc đã có assigned source khác |
| Kết quả chưa cập nhật | Đang xem PR cũ trước khi master data thay đổi |

Mỗi giả thuyết cần bằng chứng. Không điền một supplier thủ công chỉ để che việc requirement của source list chưa thỏa.

### 7.5. Nguồn được chọn khác thiết kế chưa đồng nghĩa master data sai

Trước khi sửa:

- So ngữ cảnh thật với ngữ cảnh expected.
- So ngày và quantity đã dùng.
- Ghi nguồn trên PR item và trên PO.
- Kiểm tra ai/luồng nào gán nguồn trước đó.
- Đọc change history để biết dữ liệu tại thời điểm xử lý.
- Xác định expected có được xây từ đúng release hay chỉ từ kinh nghiệm ở hệ khác.

Nếu expected sai, sửa tài liệu test. Nếu master data sai, xác định record, field, thời hạn và phạm vi ảnh hưởng; không sửa rộng hơn nguyên nhân đã chứng minh.

## 8. Duy trì dữ liệu và kiểm chứng tác động

### 8.1. Cách tạo dữ liệu không thay mục đích dữ liệu

Source list có thể được duy trì thủ công, từ info record/outline agreement hoặc tạo tự động từ các nguồn đã có. Trước khi tạo, cần chốt material/plant, thời hạn và cách xử lý records cũ. Nguồn: [SAP Help – Maintaining the Source List](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/787fb65334e6b54ce10000000a174cb4.html).

Tạo tự động không đồng nghĩa mọi nguồn sinh ra đều được nghiệp vụ phê duyệt làm Fixed hoặc MRP-relevant. Một danh sách sinh thành công vẫn cần review:

| Kiểm tra sau tạo | Lý do |
|---|---|
| Material/plant đúng | Tránh mở rộng nguồn sang nơi không cần |
| Validity phù hợp | Tránh gap hoặc giữ nguồn cũ quá thời hạn |
| Reference agreement/item đúng | Tránh gán supplier nhưng mất thỏa thuận cụ thể |
| Fixed/blocked/MRP flags đúng | Tránh kết quả tự động khác thiết kế |
| Dữ liệu giá và tổ chức đủ | Source list không bổ sung mọi dữ liệu còn thiếu |
| Record hiện hữu được xử lý có chủ ý | Tránh thay thế nhầm hoặc giữ rule mâu thuẫn |

Không sử dụng tùy chọn replace/delete records cũ như một thao tác vệ sinh mặc định.

### 8.2. Thay đổi thời hạn theo điểm chuyển nguồn

Ví dụ thiết kế:

~~~text
Nguồn A dùng tới hết 31/03
Nguồn B bắt đầu từ 01/04
~~~

Trước khi lưu thay đổi:

1. Xác định ngày nghiệp vụ được dùng trong source determination.
2. Kiểm tra không tạo gap cho nhu cầu đúng ngày chuyển.
3. Kiểm tra các chỉ báo ưu tiên của cùng loại nguồn trong thời hạn giao nhau.
4. Đọc thêm info record/conditions/agreement của B.
5. Xác định PR/PO đã tồn tại sẽ được giữ hay xử lý lại theo quy trình nào.
6. Test một nhu cầu trước và một nhu cầu sau điểm chuyển.

Không cấm mọi trường hợp hai nguồn có validity trùng nhau. Nhiều nguồn có thể cùng được duy trì; cần kiểm tra chính xác rule nào mâu thuẫn hoặc đòi một lựa chọn duy nhất.

### 8.3. Đừng gộp ngày nguồn và ngày giá

Một thay đổi supplier từ 01/04 có thể đi cùng một thay đổi condition từ 01/04, nhưng chúng là hai thiết kế riêng.

| Source list | Conditions | Rủi ro cần kiểm tra |
|---|---|---|
| Có hiệu lực | Có hiệu lực | Kiểm tra source/price thực tế |
| Hết hiệu lực | Vẫn có giá | Giá không làm source list hợp lệ trở lại |
| Có hiệu lực | Thiếu/hết giá | Nguồn hợp lệ chưa bảo đảm có giá mong đợi |
| Cả hai đổi từ ngày mới | Cùng mốc nhưng cần test riêng | Ngày source và ngày pricing có thể được xác định khác |

Khi bàn giao lỗi, ghi “source validity gap” hoặc “pricing condition gap” theo bằng chứng. Không dùng một nhãn “master data thiếu” cho mọi vấn đề nếu đã xác định được lớp nào.

### 8.4. Thay giá ở cấp nào?

Một supplier áp giá riêng cho P100 nhưng giữ giá chung ở O100 cho các plant khác. Nếu chỉ cần sửa P100, cần xác nhận record/condition phạm vi plant, không đổi giá chung theo thói quen.

Mẫu thay đổi đề xuất:

~~~text
Đối tượng:
Supplier/material/category:
Purchasing organization:
Plant hoặc không riêng plant:
Field/condition:
Giá trị hiện tại:
Giá trị mong muốn:
Valid from/to:
Quantity/scale/UoM/currency:
Lý do và owner:
Chứng từ đã tồn tại chịu tác động:
Ca kiểm chứng:
~~~

Mẫu giúp người thực hiện biết phạm vi tác động. Nó không yêu cầu duyệt thêm trong một công việc chỉ đọc, nhưng là đầu vào cụ thể khi có yêu cầu sửa dữ liệu.

### 8.5. Overview price và conditions có thể chưa đồng bộ cách hiển thị

Trong Public Edition, tài liệu Manage Purchasing Info Records nêu việc cập nhật displayed price sau thay conditions có thể liên quan job Determine and Update Price of Purchasing Info Record. Nguồn: [SAP Help – Manage Purchasing Info Records](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/49e387576b49ab76e10000000a441470.html?locale=en-US).

Tài liệu hỗ trợ ERP cũng phân biệt condition records với các giá trị overview và các phương thức duy trì/cập nhật. Nguồn: [SAP Help – Purchasing Info Record – Conditions](https://help.sap.com/docs/SUPPORT_CONTENT/spmm/3362167609.html).

Vì vậy, khi hai màn hình hiển thị giá khác:

- Xác định đúng bản ghi, cấp tổ chức và ngày.
- Mở condition detail thay vì chỉ đọc một net price overview.
- Xem price unit/scale.
- Kiểm tra PO conditions thực sự.
- Đọc cơ chế cập nhật phù hợp release.

Không chạy job/report cập nhật chỉ để xem điều gì xảy ra. Trước hết cần xác định có sự khác biệt hiển thị hay có dữ liệu nguồn sai.

### 8.6. Change history là bằng chứng thời điểm

Public Edition có chức năng xem source list và changes, đồng thời hỗ trợ simulate automatic source determination trong ứng dụng liên quan. Nguồn: [SAP Help – Maintain Changes to Source List](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/877fb65334e6b54ce10000000a174cb4.html).

Khi PR được tạo trước lần sửa Fixed/source validity, cần đọc dữ liệu tại thời điểm đó và nguồn đã gán trên item. Không lấy state master data hiện tại để khẳng định lựa chọn quá khứ sai.

Một hồ sơ có ích giữ:

~~~text
Thời điểm PR được tạo/gán nguồn
Thời điểm source list hoặc condition thay đổi
Trường nào đổi và thời hạn nào áp dụng
Trạng thái/source của PR trước và sau
Có thao tác xác định lại nguồn hay không
~~~

## 9. Công cụ đọc, phân tích và mô phỏng

### 9.1. Chọn app theo câu hỏi

| Câu hỏi | Công cụ có thể phù hợp theo hệ |
|---|---|
| Info record đúng scope và có dữ liệu gì? | Display/Manage Purchasing Info Records |
| Các nguồn nào đang có cho material? | Manage Sources of Supply |
| Source list có hiệu lực/flags thế nào? | Display/Manage Source Lists |
| Material nào thiếu source list? | Analyze Source List |
| Vì sao nguồn thay đổi theo thời điểm? | Change history và record details |
| Nguồn mặc định cho bộ material/plant/date? | Simulation phù hợp chức năng |
| PR thực sự được gán gì? | PR item và follow-on data |
| Giá PO đến từ đâu? | PO conditions, reference và change log |

Tên transaction như ME13/ME03 hoặc app Fiori chỉ là cách truy cập phù hợp khi hệ hỗ trợ; không bắt buộc dùng tất cả. Chọn đúng app cũng không thay việc xác nhận role và phạm vi dữ liệu.

### 9.2. Mô phỏng nguồn mặc định

Manage Sources of Supply trong Public Edition cho phép xem nguồn theo material/plant/date và simulate default source assignment. Khi không xác định được một nguồn mặc định duy nhất, nhiều nguồn có thể được hiển thị. Nguồn: [SAP Help – Manage Sources of Supply](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/57c7e45776bddf12e10000000a4450e5.html).

Một kết quả mô phỏng cần lưu:

- Chức năng đã dùng.
- Material/plant/date và những tham số khác.
- Nguồn trả về.
- Thời điểm lấy dữ liệu.
- Kỳ vọng được so sánh.
- Phạm vi mô phỏng có tương ứng ngữ cảnh PR/MRP cần kiểm tra không.

Không dùng một default-source simulation làm bằng chứng rằng MRP run thực tế đã chọn cùng nguồn. Muốn kiểm chứng MRP, cần dữ liệu planning/run/proposal của đúng ca.

### 9.3. Phân tích thiếu source list

Analyze Source List hỗ trợ tìm material/plant thiếu records trong một khoảng thời gian, đặc biệt nơi có source list requirement. Có thể phân tích theo số nguồn dưới một threshold. Nguồn: [SAP Help – Analyze Source List](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/a82eeac247254cffbe725bb5f278c6c7.html).

Report “không thiếu source list” chưa chứng minh mọi giá, agreement capacity hoặc source assignment đã đúng. Nó trả lời một tập câu hỏi hẹp hơn. Ghi tiêu chí report để tránh dùng nó làm chứng nhận đầy đủ master data.

### 9.4. Không có quyền không có nghĩa không có dữ liệu

Nếu người kiểm tra không thấy app hoặc record, xác định:

- Quyền/role/catalog.
- Bộ lọc và organizational authorization.
- Đúng system/client/tenant chưa.
- Đúng material/supplier/plant chưa.
- Record có ở app/chức năng khác được hỗ trợ không.

Ghi “chưa quan sát được do thiếu quyền” khi đó là giới hạn hiện tại. Không tạo bản ghi mới chỉ vì một user không tìm thấy dữ liệu đã có.

## 10. Ca minh họa tự chứa: source và giá là hai quyết định khác nhau

### 10.1. Bộ dữ kiện chung

Doanh nghiệp giả định có material MAT-S01 tại P100, purchasing organization O100. Các ngày trong ca thuộc năm 2027.

| Thuộc tính | Dữ kiện |
|---|---|
| Loại mua | Standard stock procurement |
| Base UoM | EA |
| Order UoM | BOX |
| Conversion | 1 BOX = 20 EA |
| Demand | 240 EA = 12 BOX |
| PR delivery date | 20/03/2027 |
| Ngày tạo PR/PO mẫu | 10/03/2027 |
| Pricing date cho ca PO | 10/03/2027, được giả định đã xác nhận |
| Source list requirement | Có cho material/plant trong ca |
| Quota | Không có |
| Outline agreement | Không có |
| Nguồn đã gán sẵn | Chưa có trong các nhu cầu mới của ca |
| Các điều kiện khác | Supplier và info data hợp lệ; không có custom logic hoặc ngoại lệ khác |

Không có thuế, freight, discount, foreign currency, quantity scale hoặc minimum order constraint trong ca. Giá dưới đây là net price theo một BOX.

### 10.2. Info records và source list

Info record Standard, cùng material MAT-S01:

| Supplier | Cấp dữ liệu | Giá hợp lệ 01/03–31/03 | Planned delivery time của ca |
|---|---|---:|---:|
| SUP-A | O100, không riêng plant | 2.000.000 VND/BOX | 8 ngày |
| SUP-A | O100/P100 | 1.900.000 VND/BOX | 6 ngày |
| SUP-B | O100/P100 | 1.800.000 VND/BOX | 7 ngày |
| SUP-C | O100/P100 | 1.700.000 VND/BOX | 5 ngày |

Source list MAT-S01/P100, mọi dòng có validity 01/03–31/03:

| Supplier | Fixed | Blocked | MRP relevance |
|---|---|---|---|
| SUP-A | Có | Không | Không |
| SUP-B | Không | Không | 1, relevant to MRP |
| SUP-C | Không | Có | Không |

Ba trường cần đọc riêng: SUP-A là Fixed cho ngữ cảnh manual đã chọn; SUP-B là nguồn MRP-relevant; SUP-C có giá nhưng bị block theo dữ kiện. Việc SUP-C rẻ nhất không làm block tự hết hiệu lực.

### 10.3. Nhánh A — PR thủ công có automatic source determination

Giả định ca dùng cơ chế ngoài MRP được nguồn học S/4HANA mô tả, source determination được gọi cho nhu cầu mới và không có rule cao hơn.

Expected:

1. Nhu cầu đúng MAT-S01/P100, delivery 20/03 nằm trong source validity.
2. Không có quota.
3. SUP-C không dùng do blocked.
4. SUP-A là Fixed của loại nguồn liên quan trong tập còn lại.
5. PR mới được gán SUP-A theo giả định cơ chế ca.

Không chọn SUP-B chỉ vì 1.800.000 thấp hơn 1.900.000. Giá thấp hơn không phải rule thay thế Fixed trong tình huống đã nêu.

### 10.4. Giá PO của nhánh A

Nếu PO mới dùng điều kiện info record đúng cấp P100 tại pricing date đã nêu:

~~~text
12 BOX × 1.900.000 VND/BOX = 22.800.000 VND
Price per EA = 95.000 VND
~~~

Hai sai cách tính để người học đối chiếu:

| Cách dùng dữ liệu | Giá trị | Vấn đề |
|---|---:|---|
| 12 × 2.000.000 | 24.000.000 | Đọc giá chung O100 thay vì dữ liệu P100 của ca |
| 240 × 1.900.000 | 456.000.000 | Nhân EA với giá BOX, chưa quy đổi |
| 12 × 1.900.000 | 22.800.000 | Đúng theo giả định nhánh |

Kết quả này cần được tách khỏi quyết định source. SUP-A đã được chọn theo source rule; mức giá plant giải thích số tiền PO.

### 10.5. Nhánh B — MRP với nguồn MRP-relevant

Đây là một nhu cầu mới độc lập cùng quantity; không tạo thêm PO cộng dồn cho cùng PR của nhánh A.

Giả định MRP requirements date của ca là 20/03, source determination dùng source list và không có quota hoặc quy tắc khác. SUP-B là nguồn duy nhất MRP-relevant và không bị chặn.

Expected source của nhánh B là SUP-B. Fixed của SUP-A không thay thế MRP indicator trong tình huống này.

Nếu sau đó tạo PO mới với cùng giả định giá:

~~~text
12 BOX × 1.800.000 = 21.600.000 VND
Price per EA = 90.000 VND
~~~

Chênh so nhánh A = 22.800.000 − 21.600.000 = **1.200.000 VND**. Đây là tác động của hai nguồn khác nhau theo ngữ cảnh, không đủ cơ sở kết luận source determination sai.

### 10.6. Nhánh C — Nhu cầu sang tháng 4

Nhánh độc lập có PR được tạo 25/03 nhưng delivery date 10/04. Source list không có record tháng 4. Info record của SUP-A được giả định có condition mới 2.050.000 VND/BOX cho tháng 4.

Expected đánh giá:

- Condition tháng 4 tồn tại là dữ liệu giá.
- Source list tháng 3 không được coi là hợp lệ chỉ vì ngày tạo PR còn tháng 3.
- Với source list requirement và không có record hợp lệ theo dữ kiện, chưa đủ điều kiện tiếp tục chọn nguồn/mua theo luồng ca.
- Không tự kéo dài record tháng 3; cần owner xác nhận nguồn nào được phép từ tháng 4.

Bài không ấn định một mã/severity thông báo SAP; chúng phụ thuộc hệ và chức năng. Expected cần nêu gap, còn observed phải ghi message thực tế nếu chạy test.

### 10.7. Tập bằng chứng cần lấy

| Kết luận cần kiểm chứng | Bằng chứng |
|---|---|
| SUP-A là expected manual source | Source list đúng ngày, chức năng/ngữ cảnh và PR mới |
| SUP-B là expected MRP source | MRP relevance, planning parameters/proposal và dates |
| SUP-C bị loại | Block trong đúng record/thời hạn |
| 22.800.000 là giá trị nhánh A | PO conditions, plant info data, UoM/price unit |
| Nhu cầu tháng 4 còn gap | Source list requirement và absence of valid record theo ngày |
| Không mua trùng giữa các nhánh | Test IDs riêng, không cộng nhu cầu độc lập |

Các kết quả trên là expected theo dữ kiện giả định; chưa có observed từ SAP.

### 10.8. Một nhận xét sai và cách sửa

Nhận xét: “SAP không tối ưu vì chọn SUP-A đắt hơn SUP-C.”

Cách sửa:

> Cần xác định ngữ cảnh và rule chọn nguồn. Trong ca manual, SUP-A là Fixed; SUP-C bị blocked nên không phải nguồn dùng được. Giá thấp nhất không thay thế các điều kiện đó. Nếu mục tiêu nghiệp vụ muốn chọn nguồn theo cách khác, cần đánh giá thiết kế source rule thay vì gọi kết quả hiện tại là lỗi giá.

## 11. Thực hành độc lập: ngày nguồn, scale và PR đã gán nguồn

### 11.1. Đề bài

Ca MAT-EX04 độc lập với MAT-S01 và M-QUOTA. Không dùng supplier, giá, conversion hoặc source list của các ca trước.

Doanh nghiệp giả định cần 500 KG MAT-EX04 tại plant P400, purchasing organization O400. Loại mua Standard; base UoM KG; order UoM BAG; 1 BAG = 50 KG.

Nhu cầu mới:

| Tham số | Dữ kiện |
|---|---|
| Ngày tạo PR mới | 10/04/2027 |
| Delivery date | 25/04/2027 |
| Quantity | 500 KG = 10 BAG |
| Ngữ cảnh | PR thủ công mới, automatic source determination được gọi |
| Nguồn gán trước | Chưa có |
| Source list requirement | Có |
| Quota/agreement | Không có |
| Pricing date cho PO giả định | 10/04/2027 |
| Yếu tố loại trừ | Không thuế, freight, foreign currency, min/max quantity hoặc custom logic |

Source list MAT-EX04/P400, validity 01/04–30/04:

| Supplier | Fixed | Blocked | MRP relevance |
|---|---|---|---|
| SUP-X | Có | Không | Không |
| SUP-Y | Không | Không | 1 |
| SUP-Z | Không | Có | Không |

Info records Standard đủ tổ chức:

| Supplier/scope | Điều kiện trong tháng 4 |
|---|---|
| SUP-X/O400 chung | 1.400.000 VND cho 50 KG |
| SUP-X/O400/P400 | Dưới 500 KG: 1.250.000 VND cho 50 KG; từ 500 KG: 1.200.000 VND cho 50 KG |
| SUP-Y/O400/P400 | 1.150.000 VND cho 50 KG |
| SUP-Z/O400/P400 | 1.100.000 VND cho 50 KG |

Scale của SUP-X được giả định là **all-units**: khi quantity đạt ngưỡng, một mức giá được áp cho toàn bộ quantity. Scale quantity được xét bằng KG. Không suy đây là cách mọi scale trong SAP hoạt động.

Một PR cũ PR-OLD được tạo 02/04 và đã gán SUP-Y theo một quyết định trước đó. Source list được sửa sang bộ dữ liệu trên ngày 08/04. Đề không cung cấp thao tác xác định lại nguồn cho PR-OLD.

Một nhánh khác độc lập PR-MAY được tạo 20/04, delivery date 05/05. Không có source list tháng 5. Info record SUP-X có condition tháng 5 còn hiệu lực.

Nhiệm vụ:

1. Xác định expected source cho PR mới ngày 10/04 và expected PO value.
2. Giải thích tại sao không dùng SUP-Y hoặc SUP-Z trong nhánh manual đã cho.
3. Tính expected value cho một nhu cầu mới độc lập 450 KG cùng ngày/cùng rule giá, giả định supplier chấp nhận 9 BAG.
4. PR-OLD vẫn hiển thị SUP-Y có đủ để kết luận source list mới không hoạt động không?
5. PR-MAY có đủ điều kiện nguồn chỉ vì info record còn giá tháng 5 không?
6. Lập bảng expected/observed, giữ observed trống nếu chưa có hệ thống.

Làm trước phần tự đối chiếu. Không có yêu cầu tạo PR/PO, sửa source list hoặc gửi đơn ra supplier thật.

### 11.2. Tự đối chiếu — PR mới 500 KG

Theo giả định manual source determination của ca, SUP-X là Fixed hợp lệ, không blocked và không có quota. SUP-Z bị blocked. SUP-Y rẻ hơn nhưng không thay rule Fixed của nhánh đã cho.

Quantity:

~~~text
500 KG / 50 KG mỗi BAG = 10 BAG
~~~

Giá áp dụng của SUP-X là plant-specific ở ngưỡng từ 500 KG:

~~~text
Price = 1.200.000 VND cho 50 KG
Price per KG = 1.200.000 / 50 = 24.000 VND/KG

Expected PO net value = 500 × 24.000 = 12.000.000 VND
~~~

Không dùng 1.400.000 của cấp chung O400 hoặc 1.250.000 của ngưỡng dưới 500 KG cho bộ dữ kiện này.

### 11.3. Tự đối chiếu — nhánh 450 KG

Nhu cầu 450 KG là 9 BAG và ở dưới ngưỡng 500 KG:

~~~text
Price = 1.250.000 VND/50 KG = 25.000 VND/KG
Net value = 450 × 25.000 = 11.250.000 VND
~~~

So sánh:

| Nhu cầu độc lập | Quantity BAG | Đơn giá/KG | Net value |
|---|---:|---:|---:|
| 450 KG | 9 | 25.000 | 11.250.000 |
| 500 KG | 10 | 24.000 | 12.000.000 |

Tăng 50 KG làm tổng tăng 750.000 VND trong scale all-units giả định. Không lấy chênh quantity 50 KG nhân máy móc với 25.000 để giải thích toàn bộ biến động, vì mức giá của toàn bộ quantity đã đổi.

Hai nhánh không phải một lệnh mua cộng dồn 950 KG. Mỗi nhánh dùng để kiểm tra riêng một ngưỡng scale.

### 11.4. Tự đối chiếu — PR cũ và nhu cầu tháng 5

PR-OLD có nguồn SUP-Y được gán trước thay đổi source list. Chưa có bằng chứng nó đã chạy lại source determination. Vì vậy không đủ căn cứ kết luận rule mới không hoạt động.

Cần kiểm tra:

- Thời điểm và thao tác gán nguồn cho PR-OLD.
- Source list state tại thời điểm đó.
- Field source trên PR, manual changes và follow-on đã có.
- Có chức năng xác định lại nguồn hay không.
- Kết quả của một PR mới cùng điều kiện với expected.

Với PR-MAY, delivery date 05/05 nằm ngoài source list tháng 4. Condition tháng 5 không thay được source list hợp lệ theo requirement của ca. Cần xác nhận nguồn được phép trong tháng 5 và duy trì theo công việc được giao, thay vì kéo dài record cũ bằng suy đoán.

### 11.5. Tự đối chiếu — mẫu expected/observed

| Mục | Expected của PR mới 500 KG | Observed |
|---|---|---|
| Context | Manual PR mới, source determination được gọi | Chưa quan sát |
| Source | SUP-X | Chưa quan sát |
| Source reference | MAT-EX04/P400, tháng 4, Fixed không blocked | Chưa quan sát |
| Order quantity | 10 BAG = 500 KG | Chưa quan sát |
| Price scope | O400/P400 | Chưa quan sát |
| Scale | Ngưỡng từ 500 KG, all-units theo ca | Chưa quan sát |
| Net price | 1.200.000 VND/50 KG | Chưa quan sát |
| Net value | 12.000.000 VND | Chưa quan sát |
| PR-OLD | Không tự kết luận phải đổi nguồn | Chưa quan sát |
| PR-MAY | Còn gap nguồn theo validity | Chưa quan sát |

Không nhập expected vào observed để bảng trông đầy đủ. Khi có training system, điền record IDs, dates, source assignment và PO conditions thực sự.

## 12. Quy trình điều tra khi nguồn hoặc giá khác kỳ vọng

### 12.1. Chốt khóa trước khi đọc dữ liệu

Ghi:

~~~text
System/edition/release:
Chức năng/ngữ cảnh:
Material:
Plant:
Purchasing organization:
Info record category:
Quantity và UoM:
PR delivery/requirements date:
Ngày xử lý:
Pricing date/category nếu liên quan:
PR/item và assigned source hiện có:
PO/item và reference nếu có:
~~~

Nếu hai người kiểm tra khác plant hoặc ngày, họ có thể nhìn đúng hai kết quả khác nhau. Trước khi tạo ticket, thống nhất bộ khóa này.

### 12.2. Tách ba tầng điều tra

**Tầng nguồn hợp lệ:** Có record đúng scope và ngày không? Có block/requirement không? Agreement và supplier status thế nào?

**Tầng assignment:** Chức năng có chạy source determination không? MRP hay ngoài MRP? Có quota/Fixed/MRP relevance? Nguồn đã gán sẵn từ trước không?

**Tầng price:** Đúng supplier/source đã gán nhưng conditions/price unit/scale/scope có phù hợp không?

Lập ticket riêng hoặc chia nguyên nhân trong cùng ticket nếu có nhiều gap. Đừng sửa giá khi source chưa xác định, cũng đừng đổi supplier chỉ vì price unit sai.

### 12.3. Bảng triệu chứng và bằng chứng

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng phân biệt |
|---|---|---|
| Info record mở được nhưng không có giá mong đợi | Chỉ general data, sai org/plant/category hoặc conditions | Record scope và condition detail |
| PO dùng giá khác overview | Plant condition, scale, date, last document hoặc manual change | PO conditions và source/reference |
| PR thủ công chọn A, MRP chọn B | Fixed và MRP relevance khác, context khác | PR/proposal cùng bộ dates và master data |
| Nguồn rẻ nhất không được chọn | Không có rule lowest-price, blocked hoặc ưu tiên khác | Source rule và candidate eligibility |
| Không tìm thấy source dù có PIR | Requirement/validity/scope hoặc chức năng chưa chạy | Source list, dates, assigned source |
| Nhiều nguồn trả về | Không có nguồn duy nhất theo ngữ cảnh | Các record hợp lệ và simulation |
| Cờ deletion đã có nhưng vẫn lấy dữ liệu | Deletion không tương đương functional block | Hành vi app/release và block đúng đối tượng |
| Source list Fixed đổi nhưng PR cũ không đổi | Assignment được lưu trước thay đổi | Change history và thời điểm PR |
| Nguồn agreement được tìm nhưng không mua được | Agreement status/target/control khác | Agreement item và release order history |
| Tự tạo PO thất bại dù nguồn đúng | Thiếu dữ liệu/chỉ báo/approval condition cho automation | Conversion log và item detail |
| Giá lệch hệ số 20/50/100 | UoM, conversion hoặc price unit | Giá gốc và giá chuẩn hóa |
| Source tháng sau không còn | Record validity hết, chưa có nguồn thay | Phân tích theo đúng ngày cần |
| Kết quả chỉ khác trên một user | Filter/quyền/defaults hoặc thao tác khác | Cùng system, key và parameters |

### 12.4. Đọc thông báo thực tế thay vì đoán mã lỗi

Bài không gán mã SAP cho mỗi triệu chứng. Khi có message:

- Lưu class/number và severity thực tế.
- Đọc short/long text.
- Ghi material/plant/source/item mà message chỉ tới.
- So với điều kiện trong master data.
- Phân biệt lỗi thiếu source, thiếu price và lỗi follow-on.

Một source không unique có thể cần buyer lựa chọn theo quy trình; không nên tự gọi mọi kết quả nhiều nguồn là “master data lỗi”. Một warning về dữ liệu cũ cũng cần đánh giá nội dung, không chỉ nhìn màu.

### 12.5. Chọn thay đổi nhỏ đúng nguyên nhân

Ví dụ đề xuất cụ thể:

> MAT-A/P100 cần nguồn SUP-B từ 01/05 theo quyết định nghiệp vụ. Source list hiện chỉ tới 30/04. Cần tạo phạm vi tháng 5 cho đúng source, giữ nguyên điều kiện giá tháng 4 và xác nhận condition tháng 5 riêng. Kiểm tra PR mới delivery 30/04 và 01/05; không tự đổi các PO đã tồn tại.

Cách bàn giao này giúp review được tác động. Một đề xuất “sửa hết source list và info record cho sạch” không đủ cụ thể.

## 13. Thiết kế bộ kiểm thử

### 13.1. Một ca thành công chưa bao phủ dữ liệu nguồn

Chọn test theo rule thực sự dùng:

| Nhánh | Expected cần chứng minh |
|---|---|
| Manual PR đúng source Fixed | Assignment đúng source và reference |
| MRP cùng material | MRP relevance/logic planning tạo kết quả đã thiết kế |
| Ngày trước/sau validity boundary | Không dùng record ngoài thời hạn mong muốn |
| Plant có giá riêng | Đúng phạm vi price condition |
| Plant không có dữ liệu riêng | Hành vi fallback hoặc xử lý thiếu dữ liệu đúng release |
| UoM khác base | Quantity/price chuẩn hóa đúng |
| Scale dưới/đúng/trên ngưỡng | Mức giá và cách áp scale đúng |
| Source blocked | Không được dùng theo luồng kiểm tra |
| Có nhiều nguồn | Chọn được duy nhất hoặc xử lý thủ công đúng thiết kế |
| Agreement trong source list | Tham chiếu item và kiểm tra điều kiện agreement |
| Info Update | Biết phần nào được cập nhật, phần nào giữ |
| PR cũ sau master change | Không nhầm data hiện tại với assignment quá khứ |
| Automatic PO | Đủ điều kiện và có log ngoại lệ |

Không bật cờ hoặc tạo dữ liệu ngoài scope chỉ để có đủ mọi hàng trong bảng. Bộ test phải bám thiết kế được duyệt của doanh nghiệp.

### 13.2. Mẫu test source và pricing

~~~text
Tên test:
Mục tiêu: source assignment / price determination / cả hai
Edition/release/chức năng:
Material/plant/purchasing organization:
Loại mua/category:
Context: manual / MRP / other
Quantity và UoM:
Delivery date/requirements date:
Pricing date và conditions:
Source list requirement:
Source list records và flags:
Quota/agreement nếu dùng:
Nguồn đã gán trước:
Expected source:
Expected price scope/source:
Expected conversion/scale/value:
Observed source và reference:
Observed PO conditions:
Thông báo/log:
Bằng chứng:
Chênh lệch:
Kết luận và phạm vi:
~~~

Ghi expected trước khi chạy; nếu kết quả khác, điều tra đúng tầng. Nếu một thay đổi yêu cầu làm expected đổi, ghi lý do và phiên bản dữ kiện, không thay số âm thầm.

### 13.3. Mẫu review dữ liệu trước rollout

| Nhóm | Cần xác nhận |
|---|---|
| Scope | Supplier/material/category/purchasing organization/plant |
| Thời gian | Source validity, condition validity và ngày reference của test |
| Source control | Fixed, block, MRP relevance, requirement và quota nếu dùng |
| Price | Amount, currency, pricing quantity, UoM, scale và condition source |
| Agreement | Reference item, validity/status và target/open usage |
| Follow-on | PR assignment, PO price/reference và automation nếu dùng |
| Lịch sử | Record cũ, change history và cách xử lý PR/PO đang mở |
| Bằng chứng | Expected/observed và phần chưa quan sát |

Bản review không thay kiểm thử. Nó giúp tránh lỗi dữ liệu đơn giản trước khi xem kết quả chức năng.

## 14. Tiêu chí hoàn thành bài học

Người học đạt yêu cầu khi giải thích được một lựa chọn nguồn bằng chuỗi:

~~~text
Đúng material / plant / category / tổ chức
→ đúng ngày và điều kiện dùng nguồn
→ đúng ngữ cảnh manual hoặc MRP
→ đúng rule quota / source list / agreement / info data
→ nguồn thực sự được gán
→ giá thực sự dùng trên PO theo đúng UoM và condition scope
~~~

Một kết luận tốt có thể giới hạn như sau:

> Nguồn được gán đúng cho PR mới trong ngữ cảnh đã kiểm tra. PO dùng plant-specific condition và conversion được đối chiếu. Chưa có bằng chứng cho MRP hoặc các plant khác, nên không mở rộng kết luận.

Với ca MAT-S01, nhánh manual có expected source SUP-A và net value **22.800.000 VND**; nhánh MRP độc lập có expected source SUP-B và **21.600.000 VND** theo các giả định đã nêu. Với MAT-EX04, nhu cầu 500 KG đạt ngưỡng all-units có expected value **12.000.000 VND**. Đây đều là số học của ca giả định.

Purchasing info record, source list, quota và agreement cung cấp các mảnh dữ liệu khác nhau. Công việc Functional là nối đúng các mảnh đó với chứng từ và ngữ cảnh, giữ bằng chứng từng bước để phân biệt lỗi nguồn, lỗi giá và kỳ vọng chưa đúng.
