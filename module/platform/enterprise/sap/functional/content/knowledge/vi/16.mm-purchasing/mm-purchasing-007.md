# Quy trình subcontracting, consignment và stock transport theo phạm vi áp dụng

## 1. Chọn quy trình theo bản chất nghiệp vụ

Một hàng hóa đang ở ngoài kho chưa chắc đã thuộc supplier; một hàng hóa đang nằm trong kho doanh nghiệp chưa chắc đã thuộc doanh nghiệp. Một chứng từ có hình thức PO cũng chưa chắc là mua từ một supplier độc lập. Vì vậy, thiết kế mua hàng đặc biệt cần bắt đầu từ quyền sở hữu, vị trí vật lý và sự kiện làm phát sinh giá trị.

Trong phạm vi SAP Functional và chương Mua hàng, bài này nối ba nhánh subcontracting, supplier consignment và stock transport với dữ liệu chủ, chứng từ, lượng tồn và tác động kế toán. Người học cần biết chọn nhánh đúng, xác định giới hạn môi trường và lập bằng chứng đối chiếu.

| Nhánh | Câu hỏi nghiệp vụ chính |
|---|---|
| Subcontracting | Doanh nghiệp đặt sản phẩm và cấp những linh kiện nào cho bên gia công? |
| Supplier consignment | Hàng của supplier đang ở đâu, khi nào doanh nghiệp rút dùng/nhận sở hữu và phát sinh nghĩa vụ? |
| Stock transport | Plant nào cung cấp cho plant nào; có khác company code, delivery hoặc billing không? |

Item category trong Purchasing điều khiển quy trình item. Các category quen thuộc L cho subcontracting, K cho consignment và U cho stock transfer cần được hiểu trong đúng biến thể. Nguồn: [SAP Learning – Using Document Types in Purchasing](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/using-document-types-in-purchasing).

Không chọn category chỉ vì “đơn hàng này hơi đặc biệt”. Mỗi category làm thay đổi dữ liệu, goods movements và follow-on.

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Phân biệt quyền sở hữu với nơi giữ hàng.
- Giải thích linh kiện cấp subcontractor, linh kiện tiêu hao và sản phẩm nhận về.
- Tách receipt consignment khỏi withdrawal, chuyển own stock và settlement.
- Chọn biến thể STO theo company code, delivery, số bước và billing đã xác nhận.
- Truy quantity/value theo đúng material, supplier hoặc plant.
- Phát hiện double count, sai special stock và tồn chưa được giải thích.
- Viết expected/observed và giới hạn kết luận theo môi trường.

### 1.2. Phạm vi và giả định

Bài dùng các ca **giả định độc lập** cho sản xuất/mua hàng thông thường. Không có PRACTICE_CONTEXT riêng và chưa có dữ liệu SAP thực tế. Mã material, supplier, plant, ngày, giá và ID chứng từ minh họa đều do bài đặt.

Phạm vi chính:

- Subcontracting thông thường với linh kiện do doanh nghiệp sở hữu cấp cho supplier.
- Supplier consignment ở kho doanh nghiệp, phân biệt với customer consignment phía bán hàng.
- STO giữa plant trong cùng hệ thống theo biến thể đã nêu.

Chargeable components, localization, sales-order/project stock, multilevel subcontracting, Retail, warehouse integration và advanced intercompany có thể thay đổi luồng. Khi gặp chúng, cần xác minh scope/release riêng; không mở rộng công thức hoặc movement của ca chuẩn sang mọi trường hợp.

## 2. Quyền sở hữu, vị trí và đối tượng theo dõi

### 2.1. So sánh ba nhánh

| Nội dung | Subcontracting chuẩn | Supplier consignment | STO |
|---|---|---|---|
| Đối tượng chính | Sản phẩm đặt gia công và linh kiện cấp | Hàng supplier đặt tại doanh nghiệp | Hàng chuyển giữa supplying/receiving plant |
| Vị trí cần theo dõi | Kho doanh nghiệp và stock tại subcontractor | Storage location và supplier sở hữu | Plant xuất, hàng đang đi, plant nhận |
| Bản chất lượng đặc biệt | Stock linh kiện của doanh nghiệp ở supplier | Stock của supplier trong cơ sở doanh nghiệp | Quantity theo luồng nội bộ |
| Sự kiện chi phí/nghĩa vụ trọng tâm | Tiêu hao linh kiện, nhận sản phẩm và phí gia công | Withdrawal hoặc chuyển sang own stock, sau đó settlement | GI/GR và valuation/billing theo biến thể |
| Bằng chứng quan trọng | Component stock, GR/consumption và adjustment | K-stock, withdrawal và settlement documents | STO item, delivery nếu dùng, GI/GR và transit |

Bảng là khung phân tích, không phải sơ đồ hạch toán dùng chung.

### 2.2. Special stock indicator khác stock type

Hai chiều thường bị nhầm:

- Special stock thể hiện bản chất/đối tượng như O hoặc K.
- Stock type thể hiện tình trạng sử dụng như unrestricted, quality inspection hoặc blocked theo khả năng của từng loại stock.

Ví dụ: consignment unrestricted stock vẫn là stock thuộc supplier; chuyển từ quality sang unrestricted không tự làm nó thành own stock. Linh kiện ở supplier có thể thuộc doanh nghiệp nhưng không nằm trong available own-warehouse stock.

SAP phân biệt các own special stocks và externally-owned special stocks theo ownership/location, cùng các stock types liên quan. Nguồn: [SAP Help – Inventory Management: Special Stocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/64609d0ecac54654b0837cba34555b82/389bc7536e8e2a4be10000000a174cb4.html).

### 2.3. Đừng nhầm chữ cái trùng nhau

| Ký hiệu thường gặp | Phải đọc cùng nơi sử dụng |
|---|---|
| K ở PO item category | Consignment procurement item |
| K ở special stock | Supplier consignment stock |
| O ở special stock | Stock of material provided to supplier |
| L ở Purchasing item category | Subcontracting item |
| U ở Purchasing item category | Stock transfer item trong biến thể phù hợp |

Không suy từ một chữ trên report rằng đã biết toàn bộ quy trình. Cần xem field label, item category, special stock, reference và movement.

## 3. Chốt phạm vi môi trường trước khi cấu hình

### 3.1. Phiếu nhận diện

~~~text
Product/deployment:
Edition và release:
Company codes:
Supplying/receiving plants:
Purchasing organization:
Supplier hoặc internal partner:
Warehouse/QM/TM integration:
Loại stock và valuation:
Quy trình classic hay advanced:
Country/region/localization liên quan:
Chỉ thiết kế/kiểm chứng hay có yêu cầu posting:
~~~

Không suy Public Edition từ giao diện Fiori; không suy “classic” chỉ vì có mã transaction quen thuộc.

### 3.2. Các scope là điểm khởi đầu tra cứu

Trong nội dung Public Edition, SAP có các solution process như BMY cho subcontracting, 2LG cho supplier consignment, BME cho stock transfer with delivery và các nhánh intercompany. Mỗi scope cần được xác nhận ở tenant và release cụ thể. Nguồn: [SAP Learning – Outlining Subcontracting](https://learning.sap.com/courses/detailing-subcontracting-and-supplier-consignment/outlining-subcontracting_af403e3e-188d-4dbb-bde1-632253739fa6), [SAP Learning – Outlining Supplier Consignment](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/outlining-supplier-consignment_be5a11cc-76d2-4d91-be31-685dea6faa6a).

Có tài liệu scope không chứng minh hệ đã triển khai. Có app tile không chứng minh master data, account determination hoặc integration đã sẵn sàng.

### 3.3. Item category và movement type cần được đọc theo biến thể

Mã chuẩn trong bài là **ví dụ nhận diện nghiệp vụ**, không phải hướng dẫn chọn mã bất chấp reference. Khi có custom movement hoặc giao dịch được app kiểm soát, dùng chức năng và giá trị đã cấu hình cho hệ.

Ví dụ:

| Sự kiện | Mã chuẩn minh họa | Điều cần xác nhận |
|---|---|---|
| Cấp linh kiện vào stock tại subcontractor | 541 | Chưa phải tiêu hao component |
| Tiêu hao subcontracting components | 543 | Thường liên quan receipt của sản phẩm |
| Receipt sản phẩm theo PO | 101 | Reference và thành phần cùng chứng từ |
| Subsequent adjustment subcontracting | 121 trong danh mục chuẩn | Chỉnh consumption, không tự là nhận thêm sản phẩm |
| Chuyển K-stock sang own stock | 411 K | Có thay ownership/valuation |
| STO không delivery | GI 351, sau đó GR theo biến thể | Hai bước, cần theo dõi transit |

Danh mục Goods Movement Type của Public Edition mô tả các mã 101, 121, 541 và 543; không phải mọi mã có mặt trong danh mục đều được mọi app/quy trình chấp nhận. Nguồn: [SAP Help – Goods Movement Type](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/8b7b5fe73ef54063a2bfcfbe83cebd38.html).

## 4. Subcontracting: đặt sản phẩm, cấp linh kiện và kiểm soát tiêu hao

### 4.1. Bản chất của nhánh

Doanh nghiệp đặt một sản phẩm từ subcontractor và cung cấp một phần hoặc toàn bộ components cần để sản xuất. PO/scheduling agreement dùng subcontracting item và bộ components được chỉ định thủ công hoặc từ BOM. Nguồn: [SAP Learning – Working with Subcontracting](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/working-with-subcontracting).

Không đồng nhất với:

- Mua thành phẩm thông thường, supplier tự chịu toàn bộ nguyên liệu.
- Một operation external processing trong production order.
- Thuê dịch vụ nhưng không có luồng vật tư cấp và sản phẩm nhận về.

Các quy trình có thể cùng thuê một nhà cung cấp, nhưng reference, quantity và cost object khác nhau.

### 4.2. Bộ dữ liệu cần xác nhận

| Nhóm | Câu hỏi |
|---|---|
| Sản phẩm đặt | Material/mô tả, quantity, UoM và plant nhận nào? |
| Supplier | Đúng subcontractor, dữ liệu Purchasing và shipping nếu dùng? |
| Item/category | Đúng subcontracting, có components không? |
| Components | Material, lượng, UoM, ngày cần và supplier stock liên quan |
| BOM/production version | Có tự xác định components; đúng version/usage/alternative theo luồng? |
| Purchasing info | Đúng category Subcontracting, điều kiện phí/giá phù hợp? |
| Planning | Có subcontractor MRP area hoặc rule nguồn cần dùng? |
| Valuation | Giá component, sản phẩm và account determination ra sao? |

Với MRP tự tạo subcontracting proposals và components, cần kiểm tra special procurement, nguồn và dữ liệu BOM/production version theo release. Không chỉ đổi PO item category rồi cho rằng planning cũng tự chuyển sang cùng luồng.

### 4.3. Xem components thực sự trên PO

Một BOM đã sửa hôm nay không chứng minh components của PO cũ đã được cập nhật. Quantity, ngày và việc re-explode BOM cần được kiểm tra trên purchasing item.

Tài liệu SAP nêu đổi quantity có thể làm component quantities đổi tỷ lệ nếu không fixed; đổi delivery date không tự xác định lại danh sách component từ BOM. Nguồn: [SAP Learning – Working with Subcontracting](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/working-with-subcontracting).

Phiếu expected:

~~~text
PO/item:
Sản phẩm và quantity:
Component A: lượng cho base quantity, lượng cho PO
Component B: lượng và UoM
Fixed quantity nếu có:
Nguồn BOM/manual:
Ngày cần component:
Dữ liệu đã được kiểm tra trên PO:
~~~

Không chỉ đính kèm ảnh BOM rồi bỏ item component view.

### 4.4. Cấp linh kiện không phải bán linh kiện

Trong nhánh chuẩn, components gửi subcontractor vẫn là stock của doanh nghiệp, được quản lý theo supplier-related special stock O. Stock này được định giá nhưng nằm ngoài kho doanh nghiệp. Nguồn: [SAP Learning – Performing the Process of Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting).

Sự kiện 541 trong ví dụ chuẩn chuyển lượng từ own unrestricted stock sang stock provided to supplier. Nó không tự tiêu hao linh kiện, không tạo thêm một sản phẩm và không tự là invoice supplier.

~~~text
Trước cấp: component ở kho doanh nghiệp
Sau cấp: component ở stock O của supplier
Khi tiêu hao: component mới được dùng vào sản phẩm theo luồng
~~~

Với chargeable components/localization có ownership khác, phải thiết kế riêng. Không áp mệnh đề “luôn còn sở hữu” cho mọi quy trình mang chữ subcontracting. Nguồn: [SAP Help – Valuation of Chargeable Components](https://help.sap.com/docs/SAP_ERP/0db93e7d4fff428e99dab18abecb9305/6f0cc5536a51204be10000000a174cb4.html?version=6.18.latest).

### 4.5. Stock tại supplier không mặc định được dành riêng cho một PO

Provision có thể có hoặc không tham chiếu PO. Components tiêu hao phải được lấy từ stock provided của đúng supplier. Nguồn: [SAP Help – Provision of Components](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/e061bd534f22b44ce10000000a174cb4.html?q=LOG_MM_SIT&version=6.18.latest).

Trong nhánh chuẩn, stock O được theo dõi theo plant/material/supplier, không phải một kho quantity tách riêng cho mỗi PO chỉ vì lúc cấp có nhập PO reference. Không phân bổ lại cùng một quantity cho hai PO khi làm bảng theo dõi.

Bảng khảo sát nên có cả:

- Tổng stock tại supplier.
- Component requirement của các PO đang mở.
- Quantity đã tiêu hao theo GR.
- Quantity còn thừa hoặc chờ điều chỉnh.
- Chứng từ cấp/return/adjustment.

PO history riêng không nhất thiết đủ để chứng minh toàn bộ provisioning. Tài liệu SAP lưu ý provision với PO reference không được cập nhật vào PO history theo cách stock provided chuẩn đó. Nguồn: [SAP Learning – Performing the Process of Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting).

### 4.6. Hai cách cung cấp thường gặp

| Cách | Điều cần kiểm chứng |
|---|---|
| Từ stock doanh nghiệp | Quantity rời kho và tăng stock provided đúng supplier |
| Mua component từ supplier khác, giao trực tiếp subcontractor | PO component, địa chỉ/subcontractor control và receipt cập nhật stock provided |

Hàng giao trực tiếp tới subcontractor không có nghĩa được bỏ bước ghi nhận phù hợp. Nếu không có receipt/update đúng luồng, stock provided có thể không tăng dù supplier xác nhận hàng đã tới.

Nếu dùng outbound delivery, cần thêm shipping data và xác định nơi post GI trong hệ kho. Không post thêm một provision thủ công cho cùng lượng đã được delivery process ghi nhận.

### 4.7. Nhận sản phẩm và tiêu hao component

Khi GR sản phẩm theo subcontracting item, hệ thống ghi nhận receipt sản phẩm cùng consumption components; có thể điều chỉnh component quantities khi có thông tin actual khác đề xuất. Nguồn: [SAP Learning – Carrying out Subcontracting Solution Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/carrying-out-subcontracting-solution-process_ead88eaf-c299-434e-9883-e1a19bf9e521).

Cần đối chiếu hai đơn vị lượng khác nhau:

~~~text
Sản phẩm nhận: EA
Component A tiêu hao: KG
Component B tiêu hao: EA
~~~

Không cộng EA sản phẩm với KG linh kiện. Dùng BOM/ratio hoặc lượng actual để nối chúng.

Nếu supplier giao 60% sản phẩm, expected component consumption phải dựa trên lượng receipt và quy tắc component của item. Không tiêu hao toàn bộ lượng cấp chỉ vì đã gửi hết vật tư trước đó.

### 4.8. Subsequent adjustment là sửa consumption sau GR

Khi phát hiện overconsumption hoặc underconsumption sau receipt, dùng bước subsequent adjustment phù hợp để sửa phần consumption. App Post Subsequent Adjustment yêu cầu subcontracting document đã có GR và hỗ trợ chọn lượng tăng/giảm tiêu hao. Nguồn: [SAP Help – Post Subsequent Adjustment](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/79824a704b7742ff8252c0c8575fbea3.html).

Ví dụ: đã ghi tiêu hao 120 KG nhưng actual là 124 KG. Điều chỉnh **thêm 4 KG**, không ghi lại 124 KG như lượng bổ sung. Nếu actual 116 KG thì giảm consumption 4 KG theo đúng bước/indicator; không tự tạo một GR thành phẩm để “bù stock”.

Giữ reference PO/item, component, GR và thông tin supplier báo. Chỉ điều chỉnh khi có bằng chứng quantity thực tế; không dùng adjustment để ép stock O về 0 nếu vật tư vẫn đang nằm tại supplier.

### 4.9. Giá PO gia công không bằng toàn bộ chi phí sản phẩm

PO price có thể bao gồm phí gia công và phần vật tư supplier tự cung cấp; receipt product còn liên quan giá trị components doanh nghiệp cấp đã tiêu hao. Nguồn: [SAP Learning – Outlining Subcontracting](https://learning.sap.com/courses/detailing-subcontracting-and-supplier-consignment/outlining-subcontracting_af403e3e-188d-4dbb-bde1-632253739fa6).

Vì vậy tách:

~~~text
Giá trị dịch vụ/vật tư supplier tính
+ Giá trị component doanh nghiệp cấp đã tiêu hao
= Cơ sở kinh tế để giải thích chi phí nhận sản phẩm của ca
~~~

Giá trị inventory thực tế còn phụ thuộc price control, valuation và account determination. Không tự gán toàn bộ tổng trên vào stock account nếu material dùng standard price khác.

Trong tài liệu ERP, SAP còn phân biệt các posting schemas của subcontracting với standard price và cách có/không price difference theo cấu hình. Vì vậy không khẳng định mọi chênh giữa phí cộng components và standard value đều tự vào một price difference account. Nguồn: [SAP Help – Subcontracting in Invoice Verification](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/eba8b9537cceb44ce10000000a174cb4.html).

Không cộng giá trị component đã tiêu hao một lần trong product receipt rồi thêm lần nữa khi tổng hợp toàn quy trình.

### 4.10. Tồn tại supplier và các trường hợp ngoài chuẩn

Bảng đối chiếu component:

~~~text
Opening stock O
+ provision/receipt trực tiếp
− consumption
− return về doanh nghiệp
± adjustment hợp lệ
= Closing stock O
~~~

Phải đối chiếu theo từng material/supplier/plant/UoM. Components dư có thể giữ lại cho đơn sau hoặc trả về theo quyết định; hoàn tất PO sản phẩm không tự chứng minh supplier stock bằng 0.

By-product, scrap, batch, material substitution và multilevel subcontracting cần dòng dữ liệu riêng. Không đưa một quantity dư vào “scrap” nếu chưa có bằng chứng và quy trình xác nhận.

## 5. Supplier consignment: hàng ở kho nhưng chưa thuộc doanh nghiệp

### 5.1. Bản chất và điểm phát sinh nghĩa vụ

Supplier consignment là hàng supplier đặt tại doanh nghiệp nhưng vẫn thuộc supplier cho tới sự kiện rút dùng/nhận sở hữu theo quy trình. Receipt vào consignment stock chưa tạo giá trị own inventory hay nghĩa vụ thanh toán như mua stock thông thường. Nguồn: [SAP Learning – Outlining Supplier Consignment](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/outlining-supplier-consignment_be5a11cc-76d2-4d91-be31-685dea6faa6a).

Nhìn theo ba câu hỏi:

| Câu hỏi | Receipt vào K-stock | Withdrawal/transfer sang own |
|---|---|---|
| Hàng có thể đang ở kho doanh nghiệp không? | Có | Có thể còn ở kho hoặc đã tiêu dùng |
| Đã thuộc own valuated stock chưa? | Chưa theo nhánh chuẩn | Có nếu transfer own; hoặc đi vào consumption |
| Có nghĩa vụ với supplier chưa? | Chưa do receipt này | Có theo lượng rút/chuyển phù hợp |

Không coi “stock quantity có trong plant” là bằng chứng giá trị tài sản của doanh nghiệp đã tăng.

### 5.2. Phân biệt supplier consignment với customer consignment

Trong bài, doanh nghiệp là bên giữ hàng của supplier: K-stock và nghiệp vụ Purchasing/Inventory/settlement.

Customer consignment phía SD là chiều khác: doanh nghiệp đặt hàng của mình tại customer và theo dõi fill-up, issue, pickup/return theo thiết kế bán hàng. Nguồn: [SAP Help – Consignment Stock Processing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/da65b65334e6b54ce10000000a174cb4.html?locale=en-US&source=productlink-webassistant).

Không lấy hướng dẫn SD consignment issue để xử lý supplier settlement; cùng từ consignment nhưng perspective/ownership khác nhau.

### 5.3. Dữ liệu và PO consignment

Bộ điều kiện cần khảo sát:

- Material và base UoM.
- Supplier và dữ liệu tổ chức.
- Consignment purchasing info record, giá/currency/UoM và thời hạn.
- Plant/storage location, stock types cần dùng.
- PO/PR consignment nếu dùng.
- Điều kiện withdrawal và account assignment.
- Settlement selections, accounts và output theo hệ.

Trong nhánh K được SAP mô tả, material number cần có; PO không nhập giá/conditions như standard item, GR non-valuated và không thực hiện invoice trực tiếp cho PO consignment item. Nguồn: [SAP Learning – Performing the Process of Vendor Consignment](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-vendor-consignment).

“PO không có giá” không có nghĩa rút dùng miễn phí. Giá phục vụ withdrawal/settlement nằm trong consignment info data phù hợp.

### 5.4. Theo dõi K-stock theo supplier

Cùng material có thể có own stock và consignment của nhiều supplier. Cần giữ supplier trong khóa quantity và settlement.

Ví dụ:

~~~text
MAT-K01 / P100 / S001:
Own stock: 40 EA
K-stock của SUP-A: 100 EA
K-stock của SUP-B: 60 EA
~~~

Không gộp thành “own inventory 200 EA”. Nếu rút 20 EA từ SUP-A, liability phải nối với SUP-A và giá tương ứng; không lấy 20 EA từ tổng chung rồi dùng supplier đầu tiên trên report.

Stock type và chất lượng cũng cần kiểm tra. Một lượng consignment nằm quality/blocked không được xử lý như unrestricted cho consumption thông thường.

### 5.5. Hai loại withdrawal có đầu ra khác

| Nghiệp vụ | Đầu ra quantity/value |
|---|---|
| Goods issue trực tiếp từ K-stock cho consumption | K giảm, consumption được ghi nhận và liability phát sinh |
| Transfer K-stock sang own stock | K giảm, own valuated stock tăng và liability phát sinh; chưa phải consumption |

Mã chuẩn minh họa cho nhánh transfer là 411 K; giá withdrawal/transfer lấy theo consignment price phù hợp ngày nghiệp vụ trong nguồn được dẫn. Nguồn: [SAP Learning – Performing the Process of Vendor Consignment](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-vendor-consignment).

Nếu 40 EA chuyển sang own stock rồi 15 EA mới được tiêu dùng, liability gắn với 40 EA tại bước nhận sở hữu; không đợi 15 EA tiêu dùng mới ghi phần nghĩa vụ. Khi tiêu dùng 15 EA sau đó từ own stock, không tạo thêm consignment liability cho cùng quantity lần nữa.

### 5.6. Price control có thể làm tách inventory và price difference

Khi chuyển consignment sang own stock, giá trị theo consignment price liên quan nghĩa vụ. Nếu material valuation price khác, có thể phát sinh price differences theo price control. Nguồn: [SAP Help – Transfer Posting: From Consignment to Company-Owned Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/a65eb6531de6b64ce10000000a174cb4.html?locale=en-US&q=procurement+scheduling+agreements&version=LATEST).

Không giả định luôn chỉ hai dòng Nợ stock/Có liability với cùng giá khi standard price khác consignment price. Bài số sẽ dùng một phép nối kinh tế và nêu rõ ranh giới của ví dụ.

### 5.7. Settlement khác thanh toán

Withdrawal đã tạo nghĩa vụ được settlement theo kỳ/thỏa thuận phù hợp. Trong Public Edition 2608, app Create Logistics Consignment and Pipeline Settlement tạo supplier invoice trong Logistics và journal entry trong Finance cho withdrawals được xử lý khi không chờ supplier invoice thông thường. Nguồn: [SAP Help – Create Logistics Consignment and Pipeline Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/0257a41009f54cf2af4c18af65ac89b3.html?q=Purchase+Order+Output).

Phân biệt:

~~~text
Receipt K-stock
→ withdrawal / own-stock transfer
→ liability cần settlement
→ settlement document / supplier payable
→ payment theo quy trình FI
~~~

Settlement không có nghĩa tiền đã ra ngân hàng. Không dùng trạng thái đã settle để báo supplier đã được thanh toán.

Tên chức năng có thể là MRKO trong hệ classic hoặc MRKON/job tương ứng trong hệ được triển khai. Cần kiểm tra app/release; không coi hai tên là bằng chứng quy trình lưu chứng từ hoàn toàn giống nhau.

### 5.8. Giá thay đổi giữa các lần rút

Nếu giá tháng đầu và tháng sau khác nhau, không tính toàn bộ quantity đã nhận theo giá ngày receipt rồi gọi đó là settlement expected.

Phiếu từng withdrawal:

| Field | Cần ghi |
|---|---|
| Material/supplier/plant | Đúng stock owner |
| Quantity/UoM | Lượng rút hoặc nhận sở hữu |
| Ngày nghiệp vụ | Ngày dùng để định giá theo quy trình |
| Consignment price | Amount, pricing quantity, UoM, currency |
| Material document | Dòng ghi nhận withdrawal |
| Settlement | Đã settle/chưa settle và document reference |
| Reversal nếu có | Reference và ảnh hưởng settlement |

Một price update hôm nay không tự chứng minh liability đã ghi trước đó được định giá lại. Nếu cần revaluation, phải xác định chức năng/phạm vi riêng.

### 5.9. Return, reversal và stock chưa rút

Trả hàng K-stock chưa nhận sở hữu khác với trả hàng own stock đã tạo liability. Hủy withdrawal sau settlement còn có thể cần xử lý reversal và settlement credit theo chức năng phù hợp.

Tài liệu Public Edition mô tả cancellation withdrawal rồi settlement cancellation document để tạo credit memo trong nhánh app của nó. Nguồn: [SAP Help – Create Logistics Consignment and Pipeline Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/0257a41009f54cf2af4c18af65ac89b3.html?q=Purchase+Order+Output).

Không tự sửa PO quantity để xóa một withdrawal đã settle. Cần tách lỗi quantity, chuyển sở hữu và accounting follow-on.

### 5.10. Phép đối chiếu consignment

~~~text
Opening K
+ Receipt K
− Direct consumption K
− Transfer K to own
− Return K chưa nhận sở hữu
± Reversals/adjustments phù hợp
= Closing K
~~~

Đồng thời:

~~~text
Withdrawal/transfer liability phát sinh
− Liability đã được settle
± Settlement corrections
= Phần còn phải xử lý settlement
~~~

Quantity K và liability settlement là hai bảng đối chiếu khác nhau. Không nhân toàn bộ Closing K với giá để đưa vào own inventory hoặc payable của doanh nghiệp.

## 6. Stock transport: chốt biến thể trước khi đọc movement

### 6.1. STO phục vụ kế hoạch và theo dõi chuyển hàng giữa plant

Receiving plant tạo nhu cầu/stock transport order để lấy hàng từ supplying plant theo luồng. STO cho phép theo dõi kế hoạch, quantity đang đi và receipt khác với một transfer posting trực tiếp.

Có nhiều thủ tục: transfer posting không STO, STO không delivery, STO có shipping delivery và nhánh có billing/invoice. Nguồn: [SAP Help – Stock Transfer Using a Stock Transport Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html).

Không gọi mọi movement plant-to-plant là STO. Một chuyển 301 hoặc một stock-in-transfer procedure không có Purchasing document là phạm vi khác.

### 6.2. Các chiều thiết kế

Trước khi chọn document type hoặc movement, trả lời:

1. Hai plant thuộc cùng hay khác company code?
2. Có cần outbound delivery/picking/packing/shipping không?
3. One-step hay two-step?
4. Có intercompany billing và supplier invoice không?
5. Stock in transit/transfer of control được quản lý theo mô hình nào?
6. Material, batch/serial/UoM và warehouse integration thế nào?
7. Giá trị nhận theo valuation price hay điều kiện giao dịch nào?
8. Classic hay advanced intercompany, có scope nào đã active?

“Khác company code” là một chiều quan trọng, nhưng chưa đủ để suy mọi bước follow-on.

### 6.3. Ma trận biến thể điển hình

| Biến thể trong phạm vi classic tham khảo | Luồng lượng | Cần thêm |
|---|---|---|
| STO không shipping delivery | STO → GI trong IM → GR | Theo dõi transit và reference STO |
| STO có delivery, thường intra-company | STO → delivery/picking → GI → GR theo thiết kế | Shipping data, delivery status và warehouse flow |
| Cross-company với billing/invoice | Purchasing + shipping + billing + invoice verification | Internal partners, pricing và FI ở hai company codes |
| Advanced intercompany | Value chain và transfer-of-control theo scope | Cấu hình riêng, generated documents và monitor thích hợp |

Ma trận là cách phân loại để hỏi đúng câu hỏi; không coi các hàng là một chuỗi phải đi qua lần lượt.

### 6.4. STO không delivery

Trong mô hình S/4HANA on-premise được SAP mô tả, STO không delivery là two-step; issuing plant dùng GI 351, quantity đi vào stock in transit, receiving plant post GR tham chiếu STO. Giá trị theo valuation price của supplying plant trong quy trình đó. Nguồn: [SAP Help – Stock Transport Order Without Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/0601b953495bb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Không lấy khả năng one-step của một biến thể delivery để ghép vào no-delivery STO trên. Nếu nghiệp vụ chỉ cần chuyển ngay giữa plant bằng transfer posting, đánh giá procedure khác thay vì ép gọi đó là one-step STO không delivery.

### 6.5. STO có shipping delivery

Có delivery cho phép lập và thực hiện các bước shipping. Với two-step, GI và GR là hai sự kiện; quantity đã xuất nhưng chưa nhận cần được theo dõi theo luồng transit phù hợp.

SAP mô tả STO với delivery có quan hệ Purchasing và Shipping, stock in transit ở nhánh được trình bày, và receipt làm tăng stock nhận/reduce transit. Nguồn: [SAP Help – Stock Transport Order with Delivery via Shipping](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2d95c3180a974e0aad07556ee4d28e94/f960b6531de6b64ce10000000a174cb4.html).

Có delivery đã lưu chưa chứng minh PGI đã post. PGI đã post chưa chứng minh receiving plant đã nhận. Cần đọc material documents và status của cả hai phía.

### 6.6. Movement chuẩn chỉ là ví dụ nhận diện

Trong bảng ERP classic của SAP:

| Trường hợp | Ví dụ GI | Ví dụ GR/nhận |
|---|---|---|
| STO không delivery | 351 | 101 |
| Delivery không billing, two-step | 641 | 101 |
| Delivery one-step tương ứng | 647 | Nhận tự động theo procedure, không post thêm GR trùng |
| Cross-company delivery/billing, two-step | 643 | 101 |
| Cross-company one-step tương ứng | 645 | Theo procedure được cấu hình |

Nguồn: [SAP Help – Stock Transfer Using a Stock Transport Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html).

Bảng không phải hướng dẫn nhập mã trực tiếp. One-step ghi nhận hai phía theo procedure trong một lần xử lý phù hợp; không được post thêm 101 chỉ vì bảng có nhắc GR. Custom movement, stock type hoặc advanced scope có thể khác.

### 6.7. Cùng company code không đồng nghĩa luôn không có FI

Một stock transfer có thể thay đổi giá trị theo valuation area và material price control. Hai plant cùng company code vẫn có thể có accounting impact theo cấu hình. “Không có hóa đơn supplier bên ngoài” không đồng nghĩa “không có accounting document”.

Ngược lại, không yêu cầu billing trong một intra-company classic case chỉ vì có outbound delivery. Bài dùng ca quantity-only để kiểm tra transit; nếu cần đối chiếu giá trị, phải ghi rõ valuation, price control, ledger/currency và các conditions.

### 6.8. Cross-company: kiểm tra cả billing và cách clearing

Tài liệu ERP liệt kê cross-company có thể dùng nhiều procedure, gồm STO không delivery hoặc nhánh có delivery/billing; cách clearing và pricing khác theo thủ tục. Nguồn: [SAP Help – Stock Transfer Procedure for Cross-Company-Code Stock Transfer](https://help.sap.com/docs/PRODUCT_ID/b704a8db767040a08100adc846218964/9993b853dcfcb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.22).

Không kết luận “khác company code thì mọi STO bắt buộc cùng một billing sequence”. Với nhánh classic delivery/billing, cần internal supplier/customer, purchasing/sales/shipping data và account determination phù hợp.

Các mã UB/U hoặc NB/blank được dùng trong các ví dụ chuẩn để phân biệt biến thể; không bắt mọi intercompany STO dùng U nếu hệ đang thiết kế một nhánh standard item có billing.

### 6.9. Dữ liệu master cho nhánh delivery/billing

Các nhóm cần kiểm tra:

- Material ở cả supplying và receiving plant.
- Purchasing organization phục vụ receiving plant.
- Supplier/internal partner liên hệ supplying plant.
- Customer/ship-to representation của receiving plant nếu procedure yêu cầu.
- Sales area, shipping point, loading group/shipping conditions.
- Delivery type/checking rule và schedule line movement.
- MM/SD pricing, tax/localization và FI determination theo scope.

SAP mô tả các điều kiện này cho classic cross-company delivery/billing. Nguồn: [SAP Help – Prerequisites: Stock Transport Order with Delivery and Billing Document/Invoice](https://help.sap.com/docs/PRODUCT_ID/b704a8db767040a08100adc846218964/ba60bd534f22b44ce10000000a174cb4.html).

Không sao các giá trị NORM/NLCC hoặc partner mẫu vào mọi hệ nếu không được xác nhận trong thiết kế.

### 6.10. Advanced intercompany là phạm vi riêng

Public Edition 2608 mô tả Advanced Intercompany Stock Transfer scope 5HP cần enable/setup; mặc định cấu hình không có nghĩa đã bật cho dự án. Nguồn: [SAP Help – Setting Up Advanced Intercompany Stock Transfer](https://help.sap.com/docs/sap_s4hana_cloud/0e602d466b99490187fcbb30d1dc897c/b6d480858e9042d2a2493c447637b2c6.html?q=my+purchase+requisitions+new).

Trong scope advanced, có các chứng từ intercompany tạo theo value chain và điểm transfer of control cần theo dõi; không dùng mô hình “PGI là mọi thời điểm sở hữu của mọi bên” cho tất cả. Nguồn: [SAP Help – Integration of Advanced Intercompany Stock Transfer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/61e246f4b34c4e1790d8b7651c0b40a8/9e41e70f91b44bc4b95fa81616059d6b.html).

Nếu yêu cầu chỉ là STO classic giữa hai plant, không tự thêm sales order/invoice tự động của 5HP. Nếu đã dùng 5HP, không bỏ qua value-chain monitoring vì sơ đồ classic ngắn hơn.

### 6.11. Transit không phải quantity có thể nhận hai lần

Trong một two-step case đơn giản:

~~~text
Quantity đã GI ròng
− Quantity đã GR ròng
= Quantity còn đang đi theo luồng đang kiểm tra
~~~

Giữ cùng STO/item/material/UoM và xét reversal/return phù hợp. Một inbound delivery có quantity không làm transit giảm nếu GR chưa được ghi nhận.

Stock in transit theo report và thời điểm valuation có thể khác giữa intra-company, classic cross-company và advanced valuated stock-in-transit models. Phép trừ giúp điều tra quantity; không thay thế kiểm tra report/accounting của biến thể.

## 7. Ca subcontracting tự chứa: tiêu hao khác lượng đã cấp

### 7.1. Đề bài và dữ kiện

Doanh nghiệp giả định đặt 100 EA FG-SC01 từ subcontractor SUP-SC tại plant P100. PO-SC/item 10 là nhãn minh họa, item Subcontracting. Phí supplier là 20.000 VND/EA sản phẩm.

Components cho mỗi 1 EA FG-SC01:

| Component | Quantity chuẩn | UoM | Giá trị quy ước để phân tích |
|---|---:|---|---:|
| RM-SC | 2 | KG | 30.000 VND/KG |
| PK-SC | 1 | EA | 5.000 VND/EA |

Dữ kiện thêm:

- Doanh nghiệp cấp 220 KG RM-SC và 110 EA PK-SC vào stock O của SUP-SC.
- Opening stock O bằng 0 cho hai components của ca.
- Nhận đợt 1: 60 EA sản phẩm; ban đầu post consumption theo lượng chuẩn.
- Sau đợt 1, supplier báo RM-SC actual consumption là 124 KG; PK-SC vẫn 60 EA.
- Nhận đợt 2: 40 EA sản phẩm; components đúng tỷ lệ chuẩn.
- Không scrap, by-product, batch, foreign currency, delivery cost hoặc thuế trong ca.
- Không có PO khác dùng chung stock O trong dữ kiện học này.
- Cuối cùng supplier trả về doanh nghiệp toàn bộ lượng components còn dư.

Các giá là giá quy ước để phân tích quantity/value của ca. Không dùng chúng để khẳng định hạch toán thực tế của một hệ chưa quan sát.

### 7.2. Quantity expected theo từng bước

| Sự kiện | RM-SC stock O còn | PK-SC stock O còn | FG-SC01 nhận cộng dồn |
|---|---:|---:|---:|
| Sau provision | 220 KG | 110 EA | 0 |
| Sau GR 60 EA, consumption chuẩn | 100 KG | 50 EA | 60 EA |
| Sau adjustment thêm 4 KG RM-SC | 96 KG | 50 EA | 60 EA |
| Sau GR 40 EA | 16 KG | 10 EA | 100 EA |
| Sau trả components dư | 0 | 0 | 100 EA |

Điều chỉnh sau GR đợt 1:

~~~text
RM-SC đã post = 60 × 2 = 120 KG
RM-SC actual báo = 124 KG
Difference cần post = 124 − 120 = +4 KG consumption
~~~

Không nhập 124 KG như lượng overconsumption bổ sung. Không thêm 2 EA sản phẩm chỉ để “đổi” 4 KG component thành quantity receipt.

### 7.3. Cầu nối quantity

RM-SC:

~~~text
220 KG provision
= 204 KG consumed + 16 KG returned

Consumed = 120 + 4 + 80 = 204 KG
~~~

PK-SC:

~~~text
110 EA provision
= 100 EA consumed + 10 EA returned
~~~

FG-SC01:

~~~text
60 EA + 40 EA = 100 EA product received
~~~

Tổng component cung cấp ban đầu lớn hơn tiêu hao vì có phần dư. Hoàn thành receipt sản phẩm không cho phép kết luận toàn bộ 220 KG/110 EA đã tiêu hết.

### 7.4. Cầu nối giá trị kinh tế của ca

| Khoản | Phép tính | Giá trị |
|---|---|---:|
| RM-SC tiêu hao | 204 × 30.000 | 6.120.000 |
| PK-SC tiêu hao | 100 × 5.000 | 500.000 |
| Phí subcontractor | 100 × 20.000 | 2.000.000 |
| **Tổng cơ sở chi phí của ca** | | **8.620.000 VND** |
| RM-SC còn dư trả về | 16 × 30.000 | 480.000 |
| PK-SC còn dư trả về | 10 × 5.000 | 50.000 |

Giá trị components đã cấp:

~~~text
220 × 30.000 + 110 × 5.000 = 7.150.000 VND

Components consumed = 6.620.000
Components returned = 530.000
6.620.000 + 530.000 = 7.150.000
~~~

Nếu người kiểm tra lấy 7.150.000 components đã cấp cộng 2.000.000 phí, kết quả 9.150.000 đã đưa cả components dư trả về vào chi phí sản phẩm. Chênh 530.000 giải thích đúng phần đó.

8.620.000/100 = **86.200 VND/EA** là đơn giá phân tích theo dữ kiện ca. Chưa phải inventory unit price trên material master hoặc kết quả actual costing. Muốn đối chiếu FI cần biết price control, posting schema và journal entries.

### 7.5. Supplier invoice và stock components

Giả định invoice supplier chỉ tính đúng phí đã cho: 100 × 20.000 = 2.000.000 VND chưa thuế. Không ghi supplier phải thu thêm 6.620.000 cho components do doanh nghiệp đã sở hữu và cấp trong nhánh này.

Nếu thỏa thuận thực tế có chargeable components hoặc supplier tự cung cấp một phần vật tư, cần mô tả riêng; không dùng giả định của ca để loại những khoản đó.

### 7.6. Bằng chứng cần có khi kiểm chứng hệ thống

| Kết luận | Bằng chứng |
|---|---|
| Đúng 100 EA PO subcontracting | PO item/category và components |
| Đã cấp 220 KG/110 EA | Material documents và stock provided đúng SUP-SC/P100 |
| GR đầu 60 EA tiêu hao 120 KG/60 EA | Receipt và component items |
| Adjustment là +4 KG | Chứng từ adjustment và báo cáo supplier |
| Tổng tiêu hao 204 KG/100 EA | Các consumption/reversal ròng |
| Return dư 16 KG/10 EA | Return/provision reversal phù hợp và stock O cuối |
| Phí 2.000.000 | PO conditions và invoice nếu trong scope |
| Chi phí/stock/FI | Valuation controls và accounting documents thực tế |

Tất cả số trên là expected của tình huống. Observed để “chưa quan sát” cho tới khi có chứng từ thật của training system.

## 8. Ca consignment tự chứa: giá theo ngày rút và settlement

### 8.1. Dữ kiện độc lập

Ca MAT-K01 không dùng material, supplier hoặc giá của ca subcontracting.

- Plant P200 nhận 300 EA MAT-K01 vào supplier consignment của SUP-K.
- Opening K-stock và own stock của riêng ca đều bằng 0.
- Consignment price: 60.000 VND/EA từ 01/01–15/01/2027; 65.000 từ 16/01–31/01/2027.
- Ngày 10/01: rút trực tiếp 60 EA từ K cho consumption.
- Ngày 18/01: chuyển 40 EA K sang own stock, chưa tiêu dùng lượng này.
- Ngày 20/01: rút trực tiếp thêm 20 EA từ K cho consumption.
- Không return, reversal, thuế, freight, FX hoặc price difference cho phép tính nghĩa vụ trong ca.
- Mọi withdrawal dùng giá đúng ngày đã nêu theo giả định.
- Chưa có payment; settlement sẽ xử lý toàn bộ 120 EA đã rút/chuyển trong một lần theo dữ kiện.

Không gán ngày receipt thành ngày định giá cho mọi withdrawal.

### 8.2. Quantity và ownership

| Sau bước | K-stock thuộc supplier | Own stock còn tại kho | Đã tiêu dùng trực tiếp từ K |
|---|---:|---:|---:|
| Receipt 300 EA | 300 | 0 | 0 |
| Rút 60 EA | 240 | 0 | 60 |
| Transfer 40 EA sang own | 200 | 40 | 60 |
| Rút thêm 20 EA | 180 | 40 | 80 |

Quantity nằm tại cơ sở cuối ca là 180 K + 40 own = **220 EA**. Phần own chỉ 40 EA, không phải 220 EA. 80 EA đã tiêu dùng trực tiếp.

Transfer 40 EA không làm hàng vật lý rời cơ sở trong ca; nó làm thay đổi classification/ownership và phát sinh liability. Không ghi quantity tiêu dùng là 120 EA chỉ vì tổng withdrawal/transfer là 120.

### 8.3. Expected liability theo từng sự kiện

| Sự kiện | Quantity | Giá dùng | Liability |
|---|---:|---:|---:|
| Consumption 10/01 | 60 EA | 60.000 | 3.600.000 |
| Own-stock transfer 18/01 | 40 EA | 65.000 | 2.600.000 |
| Consumption 20/01 | 20 EA | 65.000 | 1.300.000 |
| **Tổng** | **120 EA** | | **7.500.000 VND** |

Phân tích theo mục đích:

~~~text
Direct consumption value = 3.600.000 + 1.300.000 = 4.900.000
Own-stock acquisition basis = 2.600.000
Total consignment liability = 7.500.000
~~~

Receipt 300 EA không tự làm liability = 300 × 60.000. Closing K-stock 180 EA cũng không phải quantity cần settlement của các withdrawal đã nêu.

### 8.4. Settlement expected

Nếu toàn bộ withdrawals/transfer chưa settle và đủ điều kiện, expected settlement value chưa thuế theo ca là **7.500.000 VND**.

Mô hình tài khoản khái niệm:

~~~text
Khi withdrawal/transfer:
Nợ Consumption hoặc Own inventory theo bản chất
    Có Consignment liability/clearing

Khi settlement:
Nợ Consignment liability/clearing
    Có Supplier payable
~~~

Các dòng trên chỉ giúp phân biệt giai đoạn. Không cam kết một account number hoặc posting layout; price control/thuế/currency có thể thêm dòng khác.

Sau settlement, K-stock còn 180 EA; settlement không tự rút số stock này. Supplier payable 7.500.000 theo ca còn là nghĩa vụ chờ thanh toán, chưa phải payment đã hoàn tất.

### 8.5. Hai sai lệch để nhận diện

| Cách tính sai | Kết quả | Lý do |
|---|---:|---|
| 120 EA × 60.000 | 7.200.000 | Áp giá cũ cho mọi withdrawal, thiếu 300.000 |
| 300 EA × 65.000 | 19.500.000 | Settlement toàn quantity receipt theo giá cuối kỳ |
| 80 EA consumption, bỏ own transfer | 4.900.000 | Thiếu liability của 40 EA chuyển own |

Một quantity đúng 120 EA vẫn có thể cho sai value nếu bỏ ngày/price history. Một value đúng 7.500.000 cũng chưa chứng minh settlement đã post; cần document/status và danh sách withdrawals được chọn.

## 9. Ca STO tự chứa: ordered, issued và received

### 9.1. Dữ kiện

Ca MAT-T01 độc lập với hai ca trên:

- Supplying plant P310 và receiving plant P320 cùng company code C300.
- Hai plant nằm trong cùng hệ.
- Chọn STO classic **không shipping delivery, two-step** theo phạm vi ca.
- STO-T/item 10 đặt 100 EA.
- P310 mở đầu có 500 EA; P320 có 20 EA.
- Không có receipts/issues khác, return/reversal, negative stock hoặc quantity loss.
- Ngày 05/02/2027 GI 80 EA từ P310.
- Ngày 06/02 GR 50 EA tại P320.
- Ngày 08/02 GR nốt 30 EA đã được GI.
- 20 EA còn lại của STO chưa GI.
- Không billing/invoice trong ca; bài chỉ đối chiếu quantity.

Đây là phạm vi riêng đã chọn, không phải lời khẳng định mọi intra-company transfer dùng procedure này.

### 9.2. Expected quantity

| Thời điểm | Stock ở P310 | Stock ở P320 | Quantity đang đi | Chưa GI trong STO |
|---|---:|---:|---:|---:|
| Trước GI | 500 | 20 | 0 | 100 |
| Sau GI 80 | 420 | 20 | 80 | 20 |
| Sau GR 50 | 420 | 70 | 30 | 20 |
| Sau GR thêm 30 | 420 | 100 | 0 | 20 |

Bảo toàn lượng trong tập ca:

~~~text
Opening = 500 + 20 = 520 EA

Sau GI: 420 + 20 + 80 = 520
Sau GR đầu: 420 + 70 + 30 = 520
Sau GR tiếp: 420 + 100 + 0 = 520
~~~

Không cộng ordered quantity 100 vào tổng stock. STO là kế hoạch, không phải một vị trí tồn khác.

### 9.3. Hai phần còn mở khác nhau

Sau GR đầu:

~~~text
Ordered − GI ròng = 100 − 80 = 20 EA chưa xuất
GI ròng − GR ròng = 80 − 50 = 30 EA đang đi
Ordered − GR ròng = 100 − 50 = 50 EA chưa nhận
~~~

50 EA chưa nhận gồm **20 chưa xuất + 30 đang đi**. Không tạo thêm GI 50 EA để xử lý “còn thiếu 50” khi đã có 30 EA đang trên đường.

Sau GR đủ 80 EA đã xuất, transit bằng 0 nhưng STO vẫn còn 20 EA chưa nhận/chưa xuất. “Transit đã hết” không đồng nghĩa “STO đủ 100 EA”.

### 9.4. Đối chiếu chứng từ

Cần giữ:

- STO number/item, supplying/receiving plant.
- GI material document/year/item.
- GR material documents/year/items và quantity.
- Posting dates, UoM và status/completion.
- Transit report cùng bộ khóa và thời điểm.

Không yêu cầu outbound delivery hoặc billing document trong ca vì thiết kế đã chọn no-delivery. Không tạo receipt theo một reference khác để làm lượng receiving plant đủ nếu còn chưa rõ GI/STO linkage.

### 9.5. Nếu có hư hỏng hoặc thiếu hàng

Ca đã loại trừ loss để phép bảo toàn rõ ràng. Nếu thực tế GI 80 nhưng chỉ nhận vật lý 78, không post 80 vào usable stock chỉ để transit về 0, cũng không tự xóa 2 khỏi kế hoạch.

Cần xác nhận quantity thực nhận, trách nhiệm vận chuyển, stock type, chứng từ/adjustment được phép và cách xử lý transit/loss của đúng procedure. Tách chênh lệch vật lý với lỗi integration hoặc sai UoM trước khi sửa.

## 10. Đối chiếu ba ca bằng cùng một khung

| Chiều | Subcontracting | Consignment | STO |
|---|---|---|---|
| Quantity cần nối | Provision → consumption/return → O cuối | Receipt K → withdrawal/own transfer → K cuối | Ordered → GI → transit → GR |
| Ownership cần giữ | Own components tại supplier trong nhánh chuẩn | Supplier stock tại doanh nghiệp trước withdrawal/transfer | Theo tổ chức/procedure/transfer of control |
| Giá cần biết | Component value và subcontract price | Consignment price theo sự kiện | Valuation/pricing theo biến thể |
| Follow-on đặc trưng | GR product + component consumption, adjustment, invoice | Withdrawal settlement | Delivery/billing/invoice nếu được thiết kế |
| Sai double count điển hình | Cộng cả components đã cấp lẫn components trong product cost | Tạo liability lần nữa khi own stock được tiêu dùng | Cộng cả transit và receipt cho cùng lượng |

Cùng một từ “gửi hàng” có thể là chuyển vị trí own stock, gửi supplier-owned stock hoặc chuyển giữa company codes. Mỗi cách cần quantity/value flow riêng.

## 11. Thực hành: chọn nhánh và giải thích sai lệch

### 11.1. Đề bài

Ba nhánh dưới đây **độc lập**, không cộng quantity hay số tiền giữa chúng. Chưa có hệ thống để quan sát; hãy dựng expected và danh sách bằng chứng.

**Nhánh A – Gia công**

- Đặt 50 EA ASM-EX từ SUP-EX.
- Cần 3 KG RM-EX cho mỗi ASM-EX.
- Cấp supplier 160 KG RM-EX, opening O bằng 0.
- Nhận đủ 50 EA và ghi tiêu hao 150 KG.
- Supplier báo actual chỉ dùng 148 KG sau khi GR đã post.
- Giá phân tích RM-EX 20.000 VND/KG, phí gia công 30.000 VND/EA.
- Không scrap/by-product/FX/thuế; lượng dư còn tại supplier, chưa trả.

**Nhánh B – Consignment**

- Nhận 200 EA MAT-KEX vào K-stock của SUP-KEX, opening 0.
- Rút trực tiếp 50 EA cho consumption ở giá 40.000 VND/EA.
- Chuyển 30 EA sang own stock ở giá 42.000 VND/EA, chưa tiêu dùng.
- Chưa settlement, không return/reversal, không thuế/FX.
- Price control của own material chưa được cung cấp.

**Nhánh C – STO**

- STO-EX đặt 150 EA từ plant P-A sang P-B.
- Hai plant cùng company code; chọn no-delivery, two-step theo ca.
- Đã GI 120 EA và GR 90 EA.
- Không reversal/return/loss hoặc movement khác.
- Không có dữ kiện giá trị.

Nhiệm vụ:

1. Chọn các luồng dữ liệu đặc trưng của từng nhánh; nêu vì sao không xử lý như standard PO receipt chung.
2. Nhánh A cần adjustment tăng hay giảm bao nhiêu consumption? O-stock sau adjustment là bao nhiêu?
3. Tính component consumption value và phí gia công của nhánh A theo giả định.
4. Nhánh B còn bao nhiêu K-stock, own stock và liability phát sinh? Có đủ dữ kiện khẳng định own inventory value đúng bằng liability transfer không?
5. Nhánh C còn bao nhiêu chưa GI, đang đi và chưa nhận?
6. Bác bỏ hoặc giới hạn ba phát biểu: “PO đã đủ product GR nên O phải 0”; “receipt K phải ghi supplier payable”; “transit 0 là STO đã xong”.
7. Viết mẫu expected/observed cho mỗi nhánh, observed để chưa quan sát.

### 11.2. Tự đối chiếu — nhánh A

Đã ghi 150 KG nhưng actual 148 KG:

~~~text
Difference = 148 − 150 = −2 KG
~~~

Cần giảm consumption 2 KG theo bước subsequent adjustment phù hợp. O-stock tăng lại 2 KG so với sau GR:

~~~text
Sau GR trước adjustment: 160 − 150 = 10 KG
Sau adjustment: 160 − 148 = 12 KG
~~~

Giá trị phân tích:

~~~text
RM consumption = 148 × 20.000 = 2.960.000
Subcontract fee = 50 × 30.000 = 1.500.000
Tổng cơ sở chi phí = 4.460.000 VND
RM còn supplier = 12 × 20.000 = 240.000
~~~

Opening/provision value = 160 × 20.000 = 3.200.000, bằng 2.960.000 consumed + 240.000 còn O.

Nhận đủ sản phẩm không làm quantity dư tự tiêu hao hoặc tự trả về. Cần bằng chứng disposition cho 12 KG.

### 11.3. Tự đối chiếu — nhánh B

~~~text
K cuối = 200 − 50 − 30 = 120 EA
Own stock tăng = 30 EA
Direct consumption = 50 EA

Liability:
50 × 40.000 = 2.000.000
30 × 42.000 = 1.260.000
Tổng = 3.260.000 VND
~~~

Physical quantity còn tại cơ sở = 120 K + 30 own = 150 EA. Receipt K không tự tạo supplier payable như standard invoice.

1.260.000 là cơ sở nghĩa vụ của transfer 30 EA theo consignment price. Đề chưa cho own material price control/valuation nên chưa đủ để khẳng định toàn bộ inventory account tăng đúng 1.260.000 mà không có dòng chênh lệch khác.

Cần source price, withdrawal documents và settlement result nếu mở rộng phạm vi. Chưa settlement nghĩa là chưa có bằng chứng giai đoạn settlement hoàn tất.

### 11.4. Tự đối chiếu — nhánh C

~~~text
Chưa GI = 150 − 120 = 30 EA
Đang đi = 120 − 90 = 30 EA
Chưa nhận = 150 − 90 = 60 EA
60 = 30 chưa GI + 30 đang đi
~~~

Không có giá trị/currency/valuation nên chỉ kết luận quantity. Không tự tính revenue hoặc GR/IR theo một giá lấy từ nhánh khác.

Nếu sau này nhận nốt 30 EA đang đi, transit về 0 nhưng vẫn 30 EA chưa GI. Không gọi STO hoàn tất 150 EA chỉ từ transit 0.

### 11.5. Mẫu kết luận có giới hạn

> Nhánh A expected O-stock còn 12 KG sau underconsumption adjustment 2 KG. Nhánh B expected K-stock 120 EA, own quantity 30 EA và liability 3.260.000 VND; chưa đủ dữ liệu own inventory valuation. Nhánh C expected 30 EA chưa xuất và 30 EA đang đi. Các số là expected theo ca, chưa có observed SAP.

Mẫu này giữ đủ kết quả và hạn chế dữ liệu, tránh trình bày như đã post giao dịch.

## 12. Khoanh vùng lỗi theo quantity, ownership và follow-on

### 12.1. Bảng điều tra

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng |
|---|---|---|
| Đã gửi component nhưng O-stock không tăng | Sai supplier/special stock, delivery chưa GI, integration hoặc reference | Material documents, supplier/plant và delivery status |
| O-stock có tổng đủ nhưng GR không tiêu được | Sai component/supplier/stock type/UoM/batch | Component item và stock chi tiết |
| Component consumption lớn hơn cần | Full lot bị tiêu ở partial GR hoặc quantity proposal/actual sai | GR component lines và ratio |
| Adjustment làm quantity sai gấp nhiều lần | Nhập tổng actual thay vì difference | Chứng từ gốc, báo cáo supplier, adjustment quantity |
| PO đã nhận đủ nhưng còn O-stock | Có components cấp dư hoặc dùng chung supplier stock | Stock O và requirements/consumption nhiều PO |
| K-stock bị ghi own value ngay receipt | Item/special stock hoặc quy trình không đúng | PO category, movement và accounting docs |
| Liability consignment thiếu | Bỏ own-stock transfer hoặc thiếu withdrawal | Withdrawal list và price theo ngày |
| Settlement total khác dự tính | Sai ngày giá/UoM, selection, đã settle/reversal | Consignment conditions và settlement list |
| Có settlement nhưng chưa trả supplier | Payment chưa thực hiện | Supplier open items/payment documents |
| STO chưa có delivery | Có thể đúng với no-delivery; hoặc thiếu shipping data ở delivery scope | Thiết kế biến thể và STO shipping data |
| GI có nhưng GR không có | Hàng chưa tới, chưa post hoặc integration lỗi | Delivery/transit/material documents |
| Quantity đã nhận đủ nhưng report còn transit | Sai reference/UoM, reversal hoặc report scope | GI–GR ròng theo STO item |
| Khác company code nhưng chưa có billing | Có thể scope no-billing hoặc thiếu follow-on | Procedure, billing relevance và document flow |
| Advanced flow có nhiều chứng từ tự sinh | Có thể là thiết kế value chain | Scope và monitor đúng quy trình |
| Tổng stock chuỗi tăng bất thường | Cộng trùng in-transit/component/value trung gian | Reconciliation theo vị trí và ownership |

Không dùng một movement chung để chữa mọi lỗi. Chọn reference và bước sửa theo bản chất nghiệp vụ đã được chứng minh.

### 12.2. Tách lỗi hiển thị, master data và posting

Một user không thấy stock O/K có thể đang lọc sai supplier hoặc special stock. Một PO không bung components có thể do item data/BOM selection. Một quantity đã post sai cần correction theo movement/ref, không phải sửa BOM rồi cho rằng lịch sử tự thay.

Hồ sơ nên tách:

~~~text
Observed ở đâu và khi nào?
Master data nào được dùng?
Transaction nào đã tạo ra quantity/value?
Có follow-on nào bị ảnh hưởng?
Expected từ dữ kiện nào?
Đề xuất sửa ở lớp nào?
~~~

### 12.3. Không ép balances về 0 khi chưa hiểu chúng

- O-stock còn có thể là linh kiện chưa dùng, không phải tự lỗi.
- K-stock còn là supplier-owned quantity chưa rút, không phải payable chưa settle.
- Transit còn có thể là hàng đang trên đường, không phải phải write-off ngay.
- Consignment clearing còn có thể là withdrawal chưa chọn settlement hoặc correction.
- Cross-company balances cần đọc cả hai phía và currency/ledger.

Mục tiêu là giải thích số dư và xử lý đúng sự kiện, không phải làm tất cả report bằng 0 bằng một posting cuối kỳ.

## 13. Thiết kế kiểm thử theo phạm vi

### 13.1. Bộ ca tối thiểu đề xuất

| Nhánh | Ca nên cân nhắc theo requirement |
|---|---|
| Subcontracting | Provision, partial GR, consumption, over/under adjustment, dư trả về và invoice |
| Consignment | Receipt K, direct consumption, own-stock transfer, đổi giá theo thời gian, settlement và reversal nếu dùng |
| STO | Chọn biến thể, GI/GR từng phần, transit, delivery/billing nếu trong scope và quantity discrepancy |
| Warehouse integration | Xác định nơi post GI/GR, integration status và tránh post trùng |
| Valuation | Material price control, special stock và FI theo các sự kiện đã chọn |
| Scope khác | Batch/serial/QM, special stock E/Q, localization hoặc advanced nếu thật sự dùng |

Không cần test mọi tổ hợp ngoài scope. Nhưng không được dùng một ca happy path để kết luận cả ba quy trình đã được triển khai.

### 13.2. Mẫu ca kiểm chứng

~~~text
Tên ca:
Nhánh nghiệp vụ:
Environment/edition/release:
Scope/procedure:
Company code(s):
Plant(s)/storage location(s):
Material và UoM/conversion:
Supplier/internal partner:
PO/STO/item hoặc reference:
Special stock/stock type:
Price control/currency nếu kiểm tra value:

Opening quantity/value:
Events theo thứ tự:
Expected quantity theo từng vị trí/owner:
Expected liability/value effect:
Expected document flow:
Observed quantity/value:
Documents và status:
Chênh lệch:
Bằng chứng còn thiếu:
Kết luận phạm vi:
~~~

Với subcontracting, thêm components/BOM và actual consumption. Với consignment, thêm price-by-date/settlement. Với STO, thêm supplying/receiving plant, delivery và số bước.

### 13.3. Expected và observed phải tách

| Loại | Ví dụ |
|---|---|
| Expected | 160 KG cấp − 148 KG tiêu = 12 KG O còn |
| Snapshot mô phỏng | Dữ kiện đề đặt để người học phân tích |
| Observed | Stock O và material documents thực đọc từ hệ |
| Kết luận | Khớp hoặc sai lệch đã giải thích trong bộ khóa |

Không gọi bảng tính tay là kết quả SAP. Nếu không có môi trường, hoàn thành thiết kế/expected và ghi observed chưa có.

### 13.4. Bằng chứng reference cần giữ

| Quy trình | References trọng tâm |
|---|---|
| Subcontracting | PO/item, component, provision document, product GR, consumption, adjustment/return |
| Consignment | Supplier/material/plant, K receipt, withdrawal/transfer, giá ngày, settlement/reversal |
| STO | STO/item, supplying/receiving plant, delivery nếu dùng, GI, GR, billing/invoice nếu dùng |
| Accounting | Material document và journal/accounting document, currency/ledger/kỳ |

Giữ số năm/document item khi cần để nhận diện chứng từ. Một số document duy nhất ở header chưa đủ phân biệt các dòng của nhiều material.

## 14. Hoàn thành thiết kế và bàn giao

### 14.1. Hồ sơ ngắn cần có

~~~text
Bản chất nghiệp vụ và ownership:
Procedure được chọn:
Môi trường và phạm vi tổ chức:
Dữ liệu chủ cần đủ:
Quantity/value flow:
Chứng từ và điểm kiểm soát:
Ngoại lệ trong scope:
Expected của ca mẫu:
Observed và references:
Khoảng trống:
Owner xử lý:
Tiêu chí nghiệm thu:
~~~

Nếu scope là classic STO no-delivery, hồ sơ không được yêu cầu billing document như tiêu chí bắt buộc. Nếu scope là advanced intercompany, hồ sơ không được bỏ qua transfer-of-control/value chain chỉ vì một sơ đồ chuẩn ngắn hơn.

### 14.2. Kết quả học tập cần đạt

Người học hoàn thành bài khi trả lời được:

1. Hàng đang ở đâu và thuộc ai?
2. Quantity thay đổi ở sự kiện nào?
3. Giá trị hoặc nghĩa vụ phát sinh ở sự kiện nào?
4. Có reference nào chứng minh số liệu?
5. Phần nào là kết quả planned, expected hay observed?
6. Kết luận có giới hạn đúng theo procedure/edition/release không?

Trong ca subcontracting chính, expected tiêu hao RM-SC là **204 KG**, phí supplier **2.000.000 VND** và tổng cơ sở chi phí **8.620.000 VND** theo giả định. Ca consignment có expected liability **7.500.000 VND**, K-stock cuối **180 EA**. Ca STO còn **20 EA chưa GI** sau khi đã nhận toàn bộ 80 EA từng xuất. Ba ca độc lập, không cộng dồn.

Một quy trình đúng giữ được quan hệ giữa quyền sở hữu, quantity, giá trị và chứng từ qua từng bước. Đó là cơ sở để cấu hình và kiểm chứng mua hàng đặc biệt mà không nhầm stock tại supplier, stock của supplier và stock đang chuyển giữa các plant.
