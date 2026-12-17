# Đối chiếu linh kiện gửi nhà cung cấp gia công với lượng tiêu hao, hao hụt và linh kiện trả lại

## 1. Đối chiếu theo quyền sở hữu, vị trí và cách sử dụng

Khi doanh nghiệp chuyển linh kiện tới nhà cung cấp gia công, hàng đã rời kho nội bộ nhưng chưa mặc nhiên được tiêu hao hoặc bán cho supplier. Khi nhận sản phẩm gia công, hệ thống có thể ghi tiêu hao linh kiện theo component quantities. Nếu supplier báo lượng dùng thực tế khác số đã ghi, cần điều chỉnh tiêu hao. Nếu phần dư được gửi về, cần một giao dịch nhận lại linh kiện khác với việc giảm tiêu hao.

Một bảng chỉ có “đã gửi” và “sản phẩm đã nhận” chưa đủ. Người đối chiếu cần phân biệt:

- Linh kiện thuộc doanh nghiệp nhưng đang nằm tại nhà gia công.
- Linh kiện đã được ghi tiêu hao cho sản phẩm.
- Linh kiện mất, hỏng hoặc phế ngoài tiêu hao đã ghi.
- Linh kiện còn usable hoặc đang bị giữ để kiểm chất lượng.
- Linh kiện đã trả về kho nội bộ.
- Hàng đang vận chuyển hoặc một sự kiện chưa được ghi vào ERP.
- Những chênh lệch chưa có nguyên nhân và chưa được phép điều chỉnh.

Tổng khối lượng hoặc số lượng chỉ cân khi các nhóm này có định nghĩa không chồng nhau. Hai chứng từ có cùng quantity không tự là duplicate; một quantity xuất hiện ở cả báo cáo tiêu hao và báo cáo hao hụt cũng không tự là hai lần mất hàng.

Bài này tập trung subcontracting thông thường trong SAP MM Purchasing và Inventory Management. Không có bộ tình huống thực hành riêng được giao. Các mã SC-01, NCC-GC, C-A, C-B, FG-X và các số liệu là giả lập, không phải cấu hình chuẩn SAP hoặc dữ liệu của nhà máy thật.

Mục tiêu của người làm SAP Functional là nối được nhu cầu component, material movements, actual consumption, xác nhận nhà gia công và accounting effects; sau đó xác định đúng lớp cần sửa khi có chênh lệch.

## 2. Xác nhận mô hình subcontracting trước khi dùng movement types

### 2.1. Phạm vi mô hình chính

Ví dụ chính dùng:
- Ordinary subcontracting PO cho material output FG-X.
- Nhà cung cấp NCC-GC.
- Linh kiện thuộc doanh nghiệp, quản lý theo stock provided to supplier.
- Special stock O trong mô hình tiêu biểu được SAP mô tả.
- Plant và valuation context được xác nhận trong môi trường test.
- Không sales order stock, project stock, consignment-owned stock hoặc MRO special scenario.
- Không taxes, exchange differences, freight hoặc movements ngoài những dòng của ví dụ.

Trong hệ thống thực tế, ghi deployment, release, app/API, document/item category và stock model. Item category L thường gặp ở PO subcontracting trong hệ thống chuẩn; không chỉ thấy chữ L rồi suy toàn bộ prerequisites đã đúng.

Gia công một công đoạn ngoài của production order, subcontract repair và ordinary subcontracting PO có thể dùng các object hoặc special stock flows khác nhau. Không áp mọi movement code của bài cho tất cả các trường hợp đó.

### 2.2. Tồn gửi gia công vẫn cần được đối chiếu như tài sản của doanh nghiệp

Trong ordinary model, SAP quản lý components tại supplier dưới supplier-related special stock, vẫn thuộc total valuated stock của doanh nghiệp. Provision là transfer từ kho nội bộ sang stock provided, còn consumption xảy ra ở một bước khác. SAP mô tả cả khả năng kiểm kê loại stock này. [SAP – Subcontracting](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/4f13b953495bb44ce10000000a174cb4.html?version=6.18.latest)

Vì vậy:
- Không ghi expense toàn bộ chỉ vì xe đã rời cổng trong transfer model này.
- Không xóa khỏi inventory reconciliation vì hàng không ở kho nội bộ.
- Không coi supplier invoice phí gia công là invoice bán lại toàn bộ components do doanh nghiệp cung cấp.
- Không lấy kho nội bộ còn ít làm bằng chứng components đã được dùng hết.

Các trường hợp chuyển quyền sở hữu, thuế hoặc trade flow đặc biệt cần thiết kế riêng. Bài không đưa kết luận pháp lý hoặc thuế cho việc gửi hàng ra ngoài.

### 2.3. Vendor consignment và stock provided khác nhau

“Vendor stock” trong hội thoại dễ gây nhầm:
- Stock do supplier sở hữu đặt tại doanh nghiệp có ownership/valuation khác.
- Stock doanh nghiệp cung cấp cho subcontractor vẫn là components của doanh nghiệp trong model chính.
- Mã supplier cùng xuất hiện không làm hai loại stock giống nhau.

Giữ special stock indicator và owner trong evidence. Không chỉ lọc supplier name rồi cộng mọi special stock.

### 2.4. Movement type cần kèm business meaning

Một số movement types thường gặp trong ordinary flow:

| Code tham khảo | Ý nghĩa phổ biến trong mô hình chính | Cần phân biệt |
|---|---|---|
| 541 | Chuyển components sang stock provided to supplier | Chưa phải consumption |
| 542 | Chuyển ngược từ stock provided về kho nội bộ theo flow | Không tự là underconsumption adjustment |
| 101 | GR của sản phẩm subcontracting trong flow tiêu biểu | Không phải receipt của linh kiện dư |
| 543 | Consumption từ stock provided | Không phải lần chuyển vật lý tới supplier |
| 544 | Giảm/reverse consumption hoặc cập nhật component theo process liên quan | Cần đọc event, sign và reference, không đoán từ code |
| 121 | Header/reference của subsequent adjustment trong flow liên quan | Không tự là thêm output units |
| 551 O | Scrapping của special stock khi chức năng và cấu hình cho phép | Không dùng cho phần scrap đã nằm trong consumption |

Các codes chỉ hướng dẫn nhận diện. Custom movements, deployment và special scenarios có thể khác. Người vận hành phải chọn business transaction được hỗ trợ và đọc generated lines, không nhập mã theo trí nhớ để làm số dư bằng nhau.

SAP mô tả provision, GR có component consumption và subsequent adjustment là những bước riêng trong Inventory Management. [SAP – Subcontracting in Inventory Management](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/dd61bd534f22b44ce10000000a174cb4.html?version=6.18.latest)

## 3. Ba lớp quantity cần đối chiếu riêng

### 3.1. Planned requirement

Nhu cầu theo PO/BOM cho biết components dự kiến để sản xuất output. Quantity có thể đã bao gồm scrap factors, fixed quantities hoặc conversions theo thiết kế. Không cộng thêm một tỷ lệ hao hụt lần nữa nếu nó đã nằm trong requirement.

Planned requirement không phải quantity đã gửi. Có thể gửi ít trước, bổ sung sau hoặc giữ buffer tại supplier. Cũng không tự là actual consumption: GR có proposal nhưng cần kiểm thực tế.

### 3.2. Posted movements

ERP lưu các transfers, consumption, adjustments, returns và scrap. Đây là số lượng đã được hệ thống ghi nhận, không tự chứng minh physical reality ở supplier.

Báo cáo phải dùng signed movements và đúng units, supplier, plant, material, batch và stock type. Không cộng absolute quantities của original và reversal.

### 3.3. Physical reconciliation

Supplier xác nhận:
- Còn nguyên vật liệu usable bao nhiêu.
- Có WIP chứa component chưa được ghi consumption hay không.
- Đã dùng/làm hỏng trong quá trình bao nhiêu.
- Phế rời chưa ghi nhận bao nhiêu.
- Đã trả về, đang trên đường hoặc chuyển đi nơi khác theo authorization nào.

Một physical count 18 EA chỉ nói số thấy ở thời điểm và scope đó. Nó không tự xác định 2 EA chênh là consumption, theft, transit hay chưa post return. Cần giải thích source trước khi chọn movement.

### 3.4. Bảng thiết kế chỉ tiêu

| Chỉ tiêu | Nguồn dự kiến | Không thay bằng |
|---|---|---|
| Planned component need | PO component list/BOM snapshot | Current BOM chưa biết hiệu lực |
| Provided quantity | Transfer/material documents | Chỉ PO order quantity |
| Posted consumption | GR component items và adjustments | Tất cả quantity đã gửi |
| Physical on-site stock | Count/statement có cutoff | ERP balance chưa xác nhận |
| Returned to plant | Material/transport receipt references | Email “đã gửi về” |
| Independent scrap/loss | Approved record và posting riêng | Phần đã nằm trong consumption |
| Unexplained difference | Reconciliation result | Một tự động “hao hụt cho phép” |

## 4. Số dư supplier stock thường không được tách riêng theo từng PO

### 4.1. Ý nghĩa của việc provision có reference PO

Công cụ có thể cho reference subcontract PO để đề xuất component và quantities khi provision. Điều đó không đồng nghĩa stock O được reserve vật lý và tài chính riêng cho đúng PO đó.

SAP Learning nêu provision có PO reference không được cập nhật như một PO-history receipt trong ordinary model, vì stock provided không phải PO-based. Phải dùng material movement và stock reporting, không chỉ PO history. [SAP Learning – Performing Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting)

Do đó không kết luận “không có 541 trong PO history nên chưa gửi”. Cũng không coi supplier stock 220 của một material là toàn bộ đã được dành riêng cho SC-01 nếu supplier còn PO khác.

### 4.2. Đối chiếu hai cấp

**Cấp stock pool:** Theo material/plant/supplier và các stock dimensions mà solution quản lý, gồm beginning stock và mọi movements của tất cả relevant orders.

**Cấp PO/output:** Nhu cầu và consumption có reference tới GR/PO, cùng bảng phân bổ hoặc trace được thiết kế nếu business cần xác định components của từng order.

Cấp stock pool phải cân trước khi gán trách nhiệm PO. Một bridge theo PO không thể tạo ra quantity riêng biệt trong ERP nếu stock model không tách như vậy.

### 4.3. Ví dụ không được bỏ beginning stock

Supplier đã có 10 EA C-A từ kỳ trước. Kỳ này gửi 220, tiêu hao 202, trả về 15:
- Nếu không có movements khác, on-site balance trước independent scrap là 13.
- Bỏ beginning 10 sẽ ra 3 và báo supplier “thừa 10” không đúng.

Đây là ví dụ độc lập để giải thích scope. Ca chính ở mục 6 có beginning supplier stock 0 và không PO khác, nên bridge gọn hơn.

### 4.4. MRP area không tự là PO ownership

Subcontractor MRP areas có thể hỗ trợ planning riêng cho supplier theo thiết kế. Điều đó không tự chia mọi stock thành một bin hoặc valuation riêng từng PO. Nếu có additional supply assignment, segmentation hoặc special stock model khác, phải ghi đúng capability và dimensions thật.

Không dùng dữ liệu MRP expected balance thay physical count. Planning và posted actual stock là hai lớp.

## 5. Công thức đối chiếu không chồng lặp

### 5.1. Stock tại supplier

Cho một material và unit nhất quán:

~~~text
Ending supplier stock
= Beginning supplier stock
+ Components provided tới supplier
+ External receipts trực tiếp tới supplier, nếu có
+ Underconsumption adjustments làm tăng stock
+ Other authorized stock increases
− Posted consumption tại GR
− Overconsumption adjustments
− Components returned về plant
− Independent scrap/loss đã post
− Other authorized stock decreases
~~~

Nếu dùng net actual consumption đã bao gồm adjustments, rút gọn:

~~~text
Ending supplier stock
= Beginning + Provided + Other net inflows
− Net actual consumption
− Returned to plant
− Independent scrap/loss
− Other net outflows
~~~

Không dùng cả gross consumption, net consumption và adjustment amounts trong cùng vế trừ. Phải chọn một phương thức rõ.

### 5.2. Quantity toàn quyền sở hữu trong ví dụ đơn giản

Nếu không purchase/sale components, không transfers khác:

~~~text
Beginning total components
= Ending components tại plant
+ Ending components tại supplier
+ Net consumed components
+ Independent scrapped/lost components
~~~

Return về plant chỉ đổi vị trí, nên không nằm như một expense bổ sung trong công thức toàn ownership. Provision cũng không phải consumption.

### 5.3. WIP và thời điểm consumption

Physical component đã nằm trong WIP ở supplier nhưng chưa có output GR/consumption có thể vẫn còn trong ERP special stock. Vì vậy physical count cần tách loose stock và WIP content; không chỉ đếm hàng rời rồi coi phần còn lại mất.

Nếu process ghi consumption ở thời điểm khác GR hoặc có supported model khác, dùng actual event model của môi trường. Không sửa posting date hoặc backflush tùy ý để khớp một snapshot.

### 5.4. Chênh lệch chưa rõ không tự thành hao hụt

Có thể chênh do:
- Gửi hàng đã post nhưng còn transit.
- Supplier đã consume nhưng report chưa tới.
- Sai units hoặc batch.
- Missing/duplicate GR hoặc adjustment.
- Return đã gửi nhưng plant chưa nhận.
- Tồn beginning hoặc PO khác bị bỏ.
- Physical count thiếu WIP.
- Mất/hỏng thật chưa được approval.

Không ghi 551 O hoặc tăng consumption để làm balance về 0 trước khi xác định nguyên nhân.

## 6. Ca SC-01: linh kiện gửi, dùng và trả lại

### 6.1. Dữ kiện trước giao dịch

SC-01/10 đặt NCC-GC gia công 100 EA FG-X. Component list đã được xác nhận cho phiên bản này:

| Component | Nhu cầu cho 1 FG-X | Nhu cầu cho 100 | Unit | Đơn giá dùng trong ví dụ |
|---|---:|---:|---|---:|
| C-A | 2 | 200 | EA | 10.000/EA |
| C-B | 0,5 | 50 | KG | 40.000/KG |

Phí gia công theo PO là 30.000 cho mỗi EA FG-X. Không tax, freight, currency conversion hoặc giá biến động. Không planned scrap factor, by-product hoặc replacement material trong ca chính.

Tồn đầu:
- Tại plant: 260 EA C-A và 70 KG C-B.
- Tại NCC-GC: 0 C-A và 0 C-B.
- Không supplier khác, PO khác hoặc component movements ngoài bảng.
- FG-X đầu kỳ 0.
- Giá standard FG-X để minh họa valuation là 70.000/EA; các price controls của components cho giá trị đúng đơn giá đã cho.

Các fields technical plant/company, material document/year/item và G/L thật phải được điền từ môi trường. Tên đơn giản trong bài không thay technical context.

### 6.2. Các sự kiện cần ghi

| Reference học tập | Business event | C-A | C-B |
|---|---|---:|---:|
| SEND-01 | Provision tới NCC-GC | 220 EA | 60 KG |
| GR-01 | Nhận 60 FG-X; consumption theo component list | 120 EA | 30 KG |
| GR-02 | Nhận 40 FG-X; consumption theo component list | 80 EA | 20 KG |
| ADJ-01 | Sau final receipt, báo actual consumption cumulative | 202 EA | 48 KG |
| RET-01 | Linh kiện chưa dùng được nhận về plant | 15 EA | 10 KG |
| LOSS-01 | Một C-A khác bị hỏng trong bảo quản, ngoài consumption202 | 1 EA | 0 |
| COUNT-01 | Kiểm cuối scope tại supplier | 2 EA | 2 KG |

ADJ-01 chứa **cumulative actual** để đối chiếu. Amount phải post trong subsequent adjustment là **difference**, không phải post thêm 202 và 48.

Hai C-A trong excess consumption202−200 đã được supplier giải thích là hỏng trong quá trình gia công và đã nằm trong actual consumption202. LOSS-01 là một C-A khác, hỏng khi còn stock ở supplier; không trùng hai C-A của process consumption.

RET-01 là unused components thực sự đã về plant. Nó không phải return delivery của FG-X và không phải supplier credit memo.

### 6.3. Components gửi nhiều hơn planned need

C-A gửi220 so planned200, C-B gửi60 so planned50. Buffer20 EA và10 KG chưa phải consumption. Không lấy shipped/planned ratio để báo efficiency hoặc write-off buffer ngay.

Đơn vị tiền của fee30.000/FG-X cũng không phải giá mua C-A/C-B. Supplier chỉ invoice phần gia công được đặt trong ca; components do doanh nghiệp cung cấp có value riêng.

## 7. Provision: thay vị trí stock, chưa phải dùng hết

### 7.1. SEND-01

Trong one-step ordinary provision, biểu diễn quantity:

| Component | Plant trước | Gửi | Plant sau | Supplier stock sau |
|---|---:|---:|---:|---:|
| C-A, EA | 260 | 220 | 40 | 220 |
| C-B, KG | 70 | 60 | 10 | 60 |

Total owned quantity vẫn:
- C-A: 40 + 220 = 260.
- C-B: 10 + 60 = 70.

Giá trị components được gửi:
- C-A: 220 × 10.000 = 2.200.000.
- C-B: 60 × 40.000 = 2.400.000.
- Tổng ở supplier sau provision: 4.600.000.

Plant component value sau gửi là 800.000:
- 40 C-A = 400.000.
- 10 KG C-B = 400.000.

~~~text
800.000 tại plant + 4.600.000 tại supplier
= 5.400.000 component value đầu kỳ
~~~

Trong cùng ownership/valuation context của ví dụ, provision không tạo expense 4.600.000. Đọc actual documents để xác nhận posting structure; không yêu cầu một FI expense line chỉ vì có material transfer document.

### 7.2. Physical dispatch và system stock

One-step transfer có thể ghi supplier stock theo thời điểm posting, còn xe đang trên đường. Nếu physical statement dùng thời điểm trước nhận tại supplier, cần một transit explanation.

Nếu quy trình dùng two-step provision, delivery, warehouse hoặc component supplier giao thẳng, states khác. Không dùng stock sau one-step như thể mọi implementation đều có trạng thái in-transit riêng.

Bằng chứng SEND-01 cần shipping/hand-over record, quantities/units, batch nếu có, posting time và supplier acknowledgment phù hợp policy. Email nhận hàng không tự cập nhật ERP; ERP posting không tự là physical count.

### 7.3. Provision không phải cấp phát vô hạn

Người test cần chứng minh đúng supplier/plant/material và đủ quantity theo design. Nếu chọn nhầm NCC-GC-B thay NCC-GC, tổng special stock material có thể vẫn220 nhưng supplier thật chưa có stock để consumption.

Không sửa consumption supplier để mượn stock ở nơi khác. Phải xác định posting sai và chuyển/sửa đúng theo evidence.

## 8. Nhận sản phẩm và consumption được tạo cùng flow

### 8.1. GR-01: 60 sản phẩm

Component proposal theo list:

~~~text
C-A = 60 × 2 = 120 EA
C-B = 60 × 0,5 = 30 KG
~~~

Sau GR-01:

| Component | Supplier trước | Consumption | Supplier sau |
|---|---:|---:|---:|
| C-A | 220 | 120 | 100 |
| C-B | 60 | 30 | 30 |

FG-X tăng60. Không post một manual consumption120/30 nữa nếu GR đã sinh component items. Một GR document có output item và component items không phải nhiều receipts của FG-X.

SAP mô tả material document của subcontracting GR có receipt item cho output cùng issue items của components; quantities có thể được sửa tại receipt nếu actual đã được biết. [SAP – Subcontracting in Inventory Management](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/dd61bd534f22b44ce10000000a174cb4.html?version=6.18.latest)

### 8.2. GR-02: 40 sản phẩm còn lại

~~~text
C-A = 40 × 2 = 80 EA
C-B = 40 × 0,5 = 20 KG
~~~

Sau GR-02:
- FG-X cumulative100.
- Consumption C-A cumulative200.
- Consumption C-B cumulative50.
- Supplier C-A20.
- Supplier C-B10.

Không tính consumption theo total ordered100 lần thứ hai khi nhận40. Nếu user nhập component cumulative200/50 vào GR-02 thay80/20, total consumption sẽ bị đẩy sai lên320/80.

### 8.3. Buffer còn tại supplier chưa phải discrepancy

Sau hai GR, special stock20 EA C-A và10 KG C-B là expected theo posted consumption. Supplier báo actual cumulative202/48 nên cần điều chỉnh, nhưng trước report đó, buffer không tự là loss.

Một PO output đủ100 không tự hoàn tất components. Linh kiện còn supplier vẫn phải được xác nhận, dùng cho order khác có căn cứ, trả về hoặc xử lý theo quyết định hợp lệ.

### 8.4. Nếu actual biết ngay lúc GR

Có thể điều chỉnh component quantities ngay trong supported receipt flow. Khi actual đã post đúng tại GR, subsequent adjustment chỉ còn dùng nếu có thay đổi mới hợp lệ; không post lại cùng difference vì một report gửi sau.

Ví dụ branch riêng: final GR đã ghi tổng202/48 đúng. ADJ-01 cùng nội dung đến sau cần được nhận diện là thông tin đã phản ánh, không tạo another +2/−2. Event contract cần nói rõ quantity là cumulative actual hay delta.

## 9. Subsequent adjustment: post difference, không nhập cumulative như một lần dùng mới

### 9.1. Tính delta

Trước ADJ-01, ERP đã consume200 C-A và50 C-B. Actual cumulative supplier xác nhận202 và48:

~~~text
C-A overconsumption = 202 − 200 = 2 EA
C-B underconsumption = 50 − 48 = 2 KG
~~~

Quantity sau adjustment:
- C-A stock20 − 2 = 18.
- C-B stock10 + 2 = 12.
- Net consumption C-A202.
- Net consumption C-B48.

Đúng sign rất quan trọng. Underconsumption làm giảm consumption và tăng available provided stock theo process. Nó không nhận thêm2 KG từ một vendor purchase và không tự đưa2 KG về plant.

### 9.2. Flow và reference

Dùng subsequent-adjustment function được deployment hỗ trợ, reference đúng subcontract PO/item/GR context. Trong flow tiêu biểu có header121 và component movements phù hợp, nhưng header đó không tạo FG-X thêm.

SAP Learning hướng dẫn subsequent adjustment nhập difference cho excess/underconsumption, với indicator/action riêng cho underconsumption, sau khi đã có GR. Không dùng nó như một receipt output giả để giải quyết stock imbalance. [SAP Learning – Performing Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting)

Cần lưu source actual statement, prior posted quantities, delta được tính, actor và technical documents. Nếu hệ thống không hỏi GR cụ thể trong màn hình đang dùng, vẫn phải có evidence scope cho period/output/batches được điều chỉnh.

### 9.3. Không post202 và48 thêm

Sai:
- Additional C-A consumption202 sau đã có200.
- Additional C-B consumption48 sau đã có50.
- Hoặc dùng dấu âm48 để biểu thị toàn bộ underconsumption.

Đúng trong ca là delta+2 EA C-A consumption và−2 KG C-B consumption. Net result phải đọc từ active history chứ không chỉ số user gõ.

Một request có hai components cần kiểm cả hai results. Không suy cả document đúng chỉ vì C-A đã giảm. Nếu posting có lỗi, tra commit/result theo flow trước retry để không tạo một side effect bị lặp.

### 9.4. Không tự gán adjustment cho một batch output

Nếu supplier chỉ báo cumulative actual cho SC-01/100 output, chưa đủ dữ kiện để phân202 C-A hoặc48 KG C-B chính xác cho60 ở GR-01 và40 ở GR-02.

Có thể cần detail từ supplier hoặc một approved allocation model. Đừng chia60:40 rồi gọi đó là actual genealogy từng output batch. Financial allocation và physical trace không đồng nghĩa.

Trong test, ghi method và scope cần system xử lý. Nếu yêu cầu trace thực tế từng batch, cần capture sources ở mức đó trước posting.

### 9.5. Batch defaults không thay validation

Một số flows có default batch hoặc mức check không bảo đảm toàn bộ batch-level quantity đúng. SAP có lưu ý về batch/split valuation khi adjustment và mức kiểm của component returns/underconsumption trong tài liệu tương ứng. Vì vậy cần verify batch thực tế, không coi default được đề xuất là một phê duyệt. [SAP – Posting a Subsequent Adjustment](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/ef61bd534f22b44ce10000000a174cb4.html)

Bài không dùng các giới hạn kỹ thuật của một release cũ làm khẳng định cho mọi release mới. Nguyên tắc test là luôn có expected material/batch/context và actual readback.

## 10. Nhận lại unused components

### 10.1. RET-01 khác underconsumption

Sau adjustment, supplier có18 C-A và12 KG C-B. Actual return15 C-A và10 KG C-B:

| Component | Supplier trước | Return về plant | Supplier sau | Plant sau return |
|---|---:|---:|---:|---:|
| C-A | 18 | 15 | 3 | 40 + 15 = 55 |
| C-B | 12 | 10 | 2 | 10 + 10 = 20 |

Net consumption vẫn202/48. Return thay location; không giảm actual consumption lần nữa.

Nếu cùng lượng C-B underconsumption2 được adjustment tăng supplier stock, rồi một phần stock returned bằng RET-01, đó là hai events hợp lệ. Nếu nhận về plant10 nhưng chỉ post underconsumption10 mà không transfer return, plant stock chưa được phản ánh đúng.

### 10.2. Movement và chứng từ

Trong ordinary model, có thể dùng transfer ngược với movement542 theo supported function. Vì542 là reverse direction của provision541, không tự suy mọi542 là hủy sai một chuyến gửi ban đầu. Nó có thể biểu diễn return unused components theo flow.

Ghi business reason, physical return note, source supplier/plant/material/batch, actual quantity và receipt vào đúng stock type. Không dùng return delivery của finished product để đưa unused components về.

Nếu returned item chờ kiểm, không post vào unrestricted usable stock chỉ để thuận lợi số liệu. Quantity về plant và usable quantity có thể khác; phải đọc stock categories.

### 10.3. Value của return trong ca

~~~text
C-A returned value = 15 × 10.000 = 150.000
C-B returned value = 10 × 40.000 = 400.000
Total returned = 550.000 VND
~~~

Giá trị550.000 chuyển từ supplier component stock về plant component stock, không tạo supplier payable550.000. Không yêu cầu supplier credit memo cho chính linh kiện thuộc doanh nghiệp chưa dùng, trừ khi có commercial transaction riêng được thiết kế.

Supplier invoice phí gia công không tự giảm vì return buffer. Cần commercial agreement riêng nếu có phí hoặc claim khác; bài không cho chúng.

### 10.4. Goods on the way home

Một return note supplier tạo chưa tự là plant receipt. Nếu ERP one-step posting được thực hiện trước khi xe tới, physical count cutoff phải có transit bridge. Nếu two-step return model được hỗ trợ, giữ cả status và quantities của từng bước.

Không cùng lúc đếm15 returned C-A ở supplier physical statement và plant count nếu hai bên ghi cutoff không khớp. Chọn time boundary và evidence vận chuyển rõ.

## 11. Hao hụt trong consumption và independent stock loss

### 11.1. Hai C-A hỏng trong quá trình

Actual consumption202 gồm:
-200 C-A cấu thành100 FG-X theo giả định output.
-2 C-A process scrap đã được xác nhận trong consumption.

Hai C-A đã được ghi decrease qua overconsumption adjustment. Nếu post thêm scrap2 từ supplier stock, sẽ trừ hai lần.

Có thể lưu một reason/quality record cho process scrap2 để phân tích. Record giải thích không đồng nghĩa cần một material decrease khác. Nếu một solution có cấu trúc postings phân loại riêng, phải thiết kế bridge net đúng thay vì tự nhân transactions.

### 11.2. Một C-A hỏng khi còn stock

LOSS-01 là một C-A riêng, chưa nằm trong202 consumption:
- Sau RET-01 supplier C-A3.
- Post approved independent scrap/loss1 bằng flow được hỗ trợ.
- Supplier C-A cuối2.
- Value loss10.000 trong assumptions.

Không gọi tất cả ba C-A hỏng là một material scrap posting3 ngoài consumption. Physical scrap count3 có thể gồm2 đã accounted through consumption và1 stock loss; reconciliation phải tách trạng thái kế toán.

### 11.3. Approved loss không tự được suy từ tolerance

Supplier có thể có contractual loss allowance, nhưng allowance không tự là actual physical loss. Một planned scrap percentage cũng không tự là license write-off stock cuối kỳ.

Cần actual quantity, cause, ownership/commercial responsibility, approval và accounting treatment đúng policy. Bài không quy định mức hao hụt hợp pháp hoặc account number.

Nếu doanh nghiệp claim supplier, receivable/credit của claim là flow khác. Không tự debit supplier thay scrap posting khi chưa có decision và evidence.

### 11.4. Expected count cuối

Sau toàn chuỗi:
- Supplier C-A2 EA.
- Supplier C-B2 KG.
- Plant C-A55 EA.
- Plant C-B20 KG.
- Net consumed C-A202 EA/C-B48 KG.
- Independent scrapped C-A1 EA.
- FG-X100 EA nhận, không issue FG trong ca.

COUNT-01 phải xác nhận đúng các dimensions đó. Nếu count khác, ghi unexplained variance và điều tra; không tự tạo additional adjustment để supplier stock về0.

## 12. Bảng đối chiếu toàn bộ quantity

### 12.1. Supplier ledger

| Event | C-A thay đổi | C-A balance | C-B thay đổi | C-B balance |
|---|---:|---:|---:|---:|
| Beginning | 0 | 0 | 0 | 0 |
| SEND-01 | +220 | 220 | +60 | 60 |
| GR-01 consumption | −120 | 100 | −30 | 30 |
| GR-02 consumption | −80 | 20 | −20 | 10 |
| ADJ-01 | −2 | 18 | +2 | 12 |
| RET-01 | −15 | 3 | −10 | 2 |
| LOSS-01 | −1 | 2 | 0 | 2 |

Không cộng các quantities C-A và C-B vì đơn vị khác. Supplier còn“4” không phải một total có nghĩa: đó là2 EA và2 KG.

### 12.2. Ownership bridge

~~~text
C-A: 260 beginning
   = 55 plant ending
   + 2 supplier ending
   + 202 net consumed
   + 1 independent scrap

C-B: 70 KG beginning
   = 20 KG plant ending
   + 2 KG supplier ending
   + 48 KG net consumed
~~~

Phép kiểm output/component:
-100 FG-X đã nhận không phải100 C-A.
-Consumption C-A202 có thể khác BOM200 với reason.
-Consumption C-B48 có thể thấp hơn planned50 với confirmation.
-Returned quantities không làm output100 thay đổi.

### 12.3. Ba totals phải cùng tồn tại

| Góc nhìn | C-A | C-B |
|---|---:|---:|
| Provided trong kỳ | 220 | 60 |
| Net actual consumption | 202 | 48 |
| Returned to plant | 15 | 10 |
| Independent scrap | 1 | 0 |
| Supplier ending | 2 | 2 |

~~~text
220 = 202 + 15 + 1 + 2
60 = 48 + 10 + 0 + 2
~~~

Bridge này dùng beginning supplier0, không direct receipt hoặc other flows. Nếu có beginning hoặc PO khác, phải bổ sung; không đem công thức thiếu terms vào một supplier pool thật.

## 13. Planned scrap, actual scrap và chênh lệch tiêu hao

### 13.1. Planned scrap nằm trong requirement như thế nào?

Ca SC-01 không có planned scrap factor. Requirement 200 EA và 50 KG là basis đã cho. Nếu một BOM thật đã có component scrap, hệ thống có thể tăng input quantity theo logic quantity structure.

SAP mô tả component scrap có thể được duy trì ở BOM item hoặc material master để tính dependent requirement; BOM-specific setting có vai trò theo cấu hình được mô tả. Không cộng một allowance giống nhau lần nữa lên quantity đã được explosion tính. [SAP – Component Scrap](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/7cabce5314894208e10000000a174cb4.html)

Trong test, lưu:
- BOM/component version và ngày chọn.
- Base quantity và component quantity.
- Scrap parameters liên quan.
- Quantity đã được hệ thống đề xuất.
- Actual issue/consumption và reason của chênh lệch.

Một tỷ lệ scrap 2% ở một trường không đủ để tính khi còn assembly scrap, fixed quantity, rounding hoặc unit conversions. Đọc explosion result của đúng release/process.

### 13.2. Không dùng allowance thay actual report

Giả sử requirement của một branch đã là 204 EA, còn actual supplier xác nhận 202. Không được cộng thêm 2 EA “scrap allowance” để consume 204 nếu actual chỉ 202.

Ngược lại, actual 206 không tự hợp lệ chỉ vì đã có allowance. Cần record actual và policy review. Planning giúp dự tính, không sửa lịch sử vật lý.

Báo cáo nên có cả:
- Base design quantity.
- Planned requirement sau factors.
- Posted consumption.
- Actual confirmed consumption.
- Reason-coded scrap hoặc losses.
- Unexplained difference.

### 13.3. Actual quantity variance không luôn là supplier fault

C-B dùng 48 thay 50 có thể do tiết kiệm, thay đổi kỹ thuật được duyệt, measurement hoặc một báo cáo chưa đầy đủ. C-A dùng 202 thay 200 có thể do process scrap đã biết. Cần reason và evidence trước khi đánh giá performance.

Không claim supplier chỉ vì net consumption cao hơn một BOM hiện tại có hiệu lực sau ngày order. Cũng không thưởng efficiency khi component còn nằm trong WIP chưa được báo.

### 13.4. Khối lượng thành phẩm không tự bằng tổng component units

C-A tính EA và C-B tính KG, nên không cộng chúng thành mass input. Muốn làm mass balance phải có trọng lượng chuyển đổi và scope phù hợp.

Bài chỉ chứng minh quantity balance cho từng material cùng unit. Một equation cân không chứng minh chemical yield hoặc process engineering correctness khi không có dữ kiện đó.

## 14. Batch, stock type và chất lượng

### 14.1. Các dimensions cần giữ

Với batch-managed components, reconciliation key cần có material, plant, supplier, batch, stock type và valuation type nếu áp dụng. Một total supplier balance đúng có thể che việc tiêu hao nhầm batch.

Đối với serial-managed hoặc special-purpose material, còn cần serial/object reference theo capability thực tế. Không tự suy serial tracking từ một batch number.

Một dispatch statement có thể ghi supplier batch và ERP batch khác nhau. Phải có mapping đã xác nhận; không gộp bằng description hoặc ngày sản xuất gần giống.

### 14.2. Ví dụ batch độc lập

Sau adjustment SC-01 có 18 EA C-A ở supplier. Để minh họa, một branch xác nhận:
- Batch A-01 còn 10 EA.
- Batch A-02 còn 8 EA.
- Tổng 18 EA.

RET-01 trả 15 EA bằng 10 A-01 và 5 A-02. Trước independent loss, supplier còn 3 A-02. Nếu LOSS-01 lấy đúng một A-02, cuối còn 2 A-02.

Đây là **batch allocation giả định của branch**, không phải suy từ dữ kiện cumulative của ca chính. Muốn dùng nó làm actual trace phải có actual documents/count tương ứng.

Nếu return 15 được post toàn A-01 trong khi A-01 chỉ có 10 theo physical evidence, total 18−15 vẫn ra 3 nhưng genealogy và batch balances sai. Không báo đạt chỉ vì material total đúng.

### 14.3. Stock quality không tự là scrap

Một component bị giữ để kiểm không tự là lost/consumed. Nếu supplier statement chỉ đếm unrestricted usable stock, phải thêm inspection/blocked categories và WIP để reconcile total ownership.

Trong ordinary subcontracting model, consumption có điều kiện stock type; không giả định mọi stock tại supplier đều đủ điều kiện issue. Nếu component bị quality hold, dùng đúng release/transfer/quality decision thay vì gán vào một batch khác để consumption chạy.

Một record reject chất lượng cũng chưa tự là material decrease. Cần quyết định return, rework, scrap hoặc hold và corresponding transaction.

### 14.4. Lỗi batch khi subsequent adjustment

Default batch trên adjustment có thể đến từ component list hoặc context đã ghi. Supplier actual có thể dùng một batch khác hoặc nhiều batches. Kiểm component details trước post, và đọc lại source batch consumption.

Không reverse toàn GR output chỉ để đổi một component batch nếu solution có supported correction phù hợp khác. Ngược lại, cũng không dùng adjustment để che việc output hoặc batch thực sự bị post sai. Chọn transaction theo nguyên nhân.

### 14.5. Kiểm kê tại supplier

Một count pack cần:
- Cutoff date/time và vị trí.
- Material/unit/batch/stock type.
- Quantity hàng rời.
- Components đang trong WIP hoặc line-side nếu thuộc scope.
- Hàng đã đóng để trả nhưng chưa dispatch.
- Hàng đã dispatch/nhận ở phía kia theo cutoff.
- Người kiểm, supplier xác nhận và người đối chiếu.
- Movements quanh cutoff và unresolved items.

Không luôn bắt supplier count đúng ERP rồi ký xác nhận. Count là evidence vật lý để đối chiếu, không phải một thao tác sửa số cho khớp hệ thống.

## 15. Từ quantity sang value

### 15.1. Component value đầu kỳ

Theo giá của SC-01:

~~~text
C-A: 260 × 10.000 = 2.600.000
C-B: 70 × 40.000 = 2.800.000
Total beginning component value = 5.400.000 VND
~~~

Giá không đổi, cùng currency và không giao dịch khác trong ví dụ. Trong môi trường thật, component price control, valuation type, currency/ledger và posting dates có thể làm value bridge cần nhiều terms hơn quantity bridge.

Không dùng giá master hiện tại để nhân mọi historical movement rồi khẳng định journal quá khứ sai. Truy actual valuation của documents.

### 15.2. Component consumption value

Trước adjustment:

~~~text
C-A planned posted consumption = 200 × 10.000 = 2.000.000
C-B planned posted consumption = 50 × 40.000 = 2.000.000
Total = 4.000.000
~~~

ADJ-01:

~~~text
C-A extra consumption = 2 × 10.000 = +20.000
C-B underconsumption = 2 × 40.000 = −80.000
Net component consumption value change = −60.000
~~~

Net actual:

~~~text
202 × 10.000 + 48 × 40.000
= 2.020.000 + 1.920.000
= 3.940.000 VND
~~~

Một material dùng thừa và một material dùng ít có thể bù nhau về value. Net −60.000 không xóa việc C-A có process scrap 2 EA. Báo cáo cần quantity và value từng component, không chỉ favorable net total.

### 15.3. Ending components và independent loss

Tại plant:

~~~text
55 C-A × 10.000 = 550.000
20 KG C-B × 40.000 = 800.000
Plant ending = 1.350.000
~~~

Tại supplier:

~~~text
2 C-A × 10.000 = 20.000
2 KG C-B × 40.000 = 80.000
Supplier ending = 100.000
~~~

Independent loss:

~~~text
1 C-A × 10.000 = 10.000
~~~

Value bridge:

~~~text
1.350.000 plant ending
+ 100.000 supplier ending
+ 3.940.000 net component consumption
+ 10.000 independent scrap
= 5.400.000 beginning component value
~~~

Return 550.000 không được cộng thêm vào total này vì đã chuyển vào plant ending. Provision 4.600.000 cũng không phải source cost bổ sung.

### 15.4. Phí gia công và output

Supplier fee:

~~~text
100 FG-X × 30.000 = 3.000.000
~~~

Economic input cost cho output trong scope ví dụ:

~~~text
Components consumed 3.940.000 + fee 3.000.000
= 6.940.000
~~~

Independent storage loss 10.000 được giữ riêng. Nếu một policy/costing model khác yêu cầu xử lý loss vào output, cần design và postings cụ thể; bài không tự chuyển nó.

Invoice phí gia công matched 3.000.000 không tạo AP cho components 3.940.000 lần nữa. Components thuộc doanh nghiệp đã có value trước provision.

SAP mô tả invoice subcontracting được kiểm theo purchasing/invoice flow, trong khi component consumption được post ở receipt; value output có thể gồm dịch vụ ngoài và components, còn journal cụ thể phụ thuộc valuation/configuration. [SAP – Subcontracting in Invoice Verification](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/eba8b9537cceb44ce10000000a174cb4.html)

### 15.5. Standard output value không tự đổi thành economic average

Với standard FG-X 70.000/EA:

~~~text
Output GR value = 100 × 70.000 = 7.000.000
Economic component + fee basis = 6.940.000
Gap relative to standard output = −60.000
~~~

Gap −60.000 là favorable difference theo phép so của ví dụ, trước việc xét journal/account placement thật. Subsequent adjustment có thể tác động accounts/value theo price control và configuration; không khẳng định mọi system tự đưa −60.000 vào cùng account hoặc revalue FG.

Không lấy 6.940.000 ÷ 100 = 69.400 để viết lại standard price, hoặc tự gọi đó là periodic unit price đã close. Đây là analytical ratio của scope đã cho.

### 15.6. Economic bridge không thay FI journal

Một bridge toàn phạm vi:

~~~text
Beginning components 5.400.000 + external fee 3.000.000
= ending components 1.450.000
+ output economic basis 6.940.000
+ independent loss 10.000
= 8.400.000
~~~

Nếu trình bày output theo standard 7.000.000 thì cần giữ reconciling gap −60.000:

~~~text
1.450.000 + 7.000.000 + 10.000 − 60.000 = 8.400.000
~~~

Dòng −60.000 ở đây là **bridge item**, chưa phải xác nhận G/L account đã post. Muốn kết luận accounting phải đọc receipt/consumption/adjustment documents, invoice, differences và closing stage của actual environment.

Không tạo một journal tay −60.000 chỉ để làm bảng tính cân. Có thể amount đã được generated posting phản ánh, hoặc cần phương pháp khác theo setup; phải kiểm source.

## 16. Đối chiếu accounting theo business event

### 16.1. Provision và return components

Trong cùng ownership/valuation scope giả lập, 541/542 chuyển component stock giữa plant và supplier. Chúng không tự là purchase/sale hoặc expense/revenue theo quantity shipped.

Technical material documents vẫn quan trọng dù không có expense journal. Không yêu cầu mọi movement có hai FI lines giống receipt valuated. Nếu có logistics, localization hoặc valuation differences trong môi trường thật, báo đúng evidence của chúng.

### 16.2. Output GR và component consumption

Một subcontracting receipt có thể sinh:
- Finished/processed material inventory update.
- Component inventory decrease qua consumption.
- Subcontracting service/clearing effects theo design.
- Price differences hoặc accounts khác theo configuration.
- Relevant CO/valuation updates.

Đừng áp một journal hai dòng “Nợ FG/Có AP” cho toàn flow rồi mất component value. Fee và components cần được giải thích nhưng không đếm hai lần.

Bảng source tới target nên ghi output item, component item(s), PO, supplier, valuation context, amounts/signs và journal references.

### 16.3. Adjustment không phải invoice sửa giá

ADJ-01 sửa component quantity consumption. Supplier subsequent debit/credit cho phí gia công là commercial invoice process khác.

Nếu supplier tăng phí từ 30.000 lên 32.000, đó không phải lý do post extra C-A. Nếu actual consumption giảm, không giảm invoice fee ngoài agreement. Đừng dùng material adjustment để làm AP khớp một invoice khác giá.

### 16.4. Independent loss và claim

LOSS-01 giảm stock riêng 1 C-A theo approval. Nếu có claim supplier, claim/recovery cần document và accounting quyết định riêng; không tự net against invoice fee khi chưa có quyền và agreement.

Một claim receivable không làm component stock tự xuất hiện trở lại. Physical stock decrease và recovery amount trả lời hai câu hỏi khác nhau.

### 16.5. Reports có thể nhân đôi

Nếu export gồm output GR amount 7.000.000, components consumed 3.940.000 và fee invoice 3.000.000, cộng tất cả thành 13.940.000 không phải “tổng cost thực tế output”. Nhiều amounts là các mặt của cùng value transformation.

Chọn câu hỏi:
- Output inventory ledger value: dùng relevant output movements và valuation.
- Component consumption: dùng component movements net.
- External supplier fee/AP: dùng invoice/clearing scope.
- Economic input basis: components consumed + fee theo assumptions.
- Company-wide expenses: cần accounting scope và internal transfers đúng, không dùng một tổng gross của PO history.

## 17. Components dư không được giải quyết bằng cách đóng PO output

### 17.1. Output delivery complete không clear component stock

SC-01 nhận đủ 100 FG-X, supplier còn components 2 EA/2 KG sau các events. Đó là kết quả hợp lệ của ca. Đóng delivery của output không tự chuyển quantity đó về plant hoặc tiêu hao nó.

Cần quyết định:
- Giữ lại cho nhu cầu khác được phê duyệt.
- Nhận lại theo return flow.
- Giữ để kiểm kê/quality.
- Scrap/dispose theo authorization.
- Điều tra unexplained difference.

Không consume toàn bộ buffer chỉ để supplier stock bằng 0 khi PO complete.

### 17.2. Giữ lại cho PO khác

Nếu supplier có PO-SC02 cần cùng component, business có thể cho dùng residual stock trong pool theo design. Phải giữ scope và avoid double reservation/planning.

Không tạo một transfer vật lý giả “từ SC-01 sang SC-02” nếu stock model không quản lý theo PO. Một allocation/trace record có thể được dùng để giải thích kế hoạch, nhưng không nên làm material quantity tăng giảm không cần thiết.

### 17.3. Return của sản phẩm gia công

Trả FG-X không đạt cho supplier là flow khác unused components return. Tùy process, return/reversal của output có thể có associated component movements hoặc behavior riêng.

Không mặc định supplier nhận FG-X trả về thì components vật lý tự xuất hiện thành loose stock hoặc plant usable stock. Đọc generated component lines và actual disassembly/rework situation.

Nếu có replacement output, subsequent GR/consumption có thể làm double count nếu original return/reversal link không đúng. Cần case riêng với original GR, output return, component effects và replacement references.

### 17.4. Không reverse GR để giải unused buffer

SC-01 có 15 C-A unused gửi về. Reverse output GR để “trả lại linh kiện” sẽ thay quantity FG-X và các component/accounting effects ngoài yêu cầu. Correct flow là return unused components theo physical event.

Ngược lại, nếu output GR thật sự sai thì phải correction output, không sửa 542 chỉ để amounts cân.

## 18. Các phạm vi nâng cao cần tách khỏi ca chính

### 18.1. Direct component supply từ vendor khác

Một supplier khác có thể giao components thẳng tới subcontractor theo supported PO delivery-address setup. Khi có evidence receipt, stock provided cần được update đúng bằng relevant procurement receipt.

Không post thêm 541 từ plant cho cùng quantity chỉ vì bảng reconciliation luôn có cột “gửi từ kho”. Công thức phải có **direct receipts** riêng, và AP của component purchase thuộc supplier cung cấp components.

Nếu thiếu ERP receipt vì hàng không qua plant, enterprise inventory và supplier stock có thể thiếu dù dock supplier đã nhận. Physical bypass plant không đồng nghĩa bỏ business posting.

### 18.2. By-products

Một subcontracting flow có thể có by-product components với negative quantities và stock/value effects riêng. SAP mô tả receipt by-products vào stock provided và subsequent transfer về plant trong kịch bản liên quan. [SAP – By-Products in Subcontracting](https://help.sap.com/docs/sap_erp_spv/96bf9ad642cf4b26a29595e3d573fb8c/f561bd534f22b44ce10000000a174cb4.html?locale=en-US)

Do đó movement 544 không nên được phân loại mù là “sửa tiêu hao sai” cho mọi record. Nó có thể thuộc by-product flow. Đọc material, item sign và event.

By-product có value không phải cùng unused component return. Không lấy một scrap/recovered product receipt để xóa missing C-A mà không có physical conversion và design.

### 18.3. Sales order/project stock

Một số solutions có subcontracting cho sales order/project stock với direct withdrawals hoặc special stock logic khác ordinary O. SAP mô tả scope đó riêng, nên không suy mọi provision là 541 O và mọi stock pool có cùng dimensions. [SAP – Subcontracting for Sales Order and Project Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f861bd534f22b44ce10000000a174cb4.html?version=2023.latest)

Bài chính không dùng special scenarios này. Nếu thực hiện, phải thiết kế quantity/value bridge riêng và fields sales order/WBS/item.

### 18.4. MRO, refurbished và serial-managed parts

Một repairable part gửi đi sửa có thể đồng thời là vật được sửa và cần thêm consumables. Ownership, serials, valuation types và account assignment có thể phức tạp hơn standard assembly.

Không coi mọi vật gửi supplier đều là component sẽ consumed. Một serial repairable part có thể trở về chính object đó. Chọn scenario supported rồi map movement semantics.

### 18.5. Network stock replication

ERP có thể gửi supplier component-stock information tới SAP Business Network. SAP mô tả replication của những events như provision, consumption, correction và scrap trong scope Public Edition tương ứng. [SAP – Subcontracting, Component Stock Replication](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/857bfa75f4c3453bacf512c3f9a1a970.html)

Network view và ERP actual stock cần cùng update time. Notification/replication success không tự chứng minh physical count. Supplier portal balance cũng không tự có authority điều chỉnh ERP.

Khi chênh, kiểm event references, units, timestamps, replication status và duplicate handling trước khi post stock adjustment.

## 19. Quy trình đối chiếu cuối kỳ hoặc cuối đợt gia công

### Bước 1 — Chốt scope và cutoff

Ghi supplier, plant, materials, stock dimensions, period/date/time, currencies và các orders liên quan. Xác định số dư beginning, physical count và transactions đang transit.

Với SC-01, scope đơn giản có supplier beginning 0 và không PO khác. Trong thực tế, đừng tái dùng assumption đó nếu supplier đang giữ stock của nhiều orders.

### Bước 2 — Khóa quantity structure của PO

Đọc component list đang áp dụng cho SC-01, BOM/version/date và các changes. Xác nhận planned quantities đã hay chưa có scrap factors.

Giữ source snapshot cho yêu cầu 200 EA C-A/50 KG C-B. Nếu master hiện tại đổi định mức, nó không tự sửa basis lịch sử đã được phê duyệt.

### Bước 3 — Thu thập movements ở cấp stock pool

Lấy provision, direct receipts nếu có, returns về plant, transfers, quality-stock changes, consumption, adjustments và scrap. Giữ signs, units và reference years/items.

Không chỉ extract PO history. Provision không PO-based trong ordinary model nên cần nguồn movement/stock phù hợp. Nếu dùng cockpit, report/API, ghi filters và snapshot time.

### Bước 4 — Nối output GR với component consumption

Với từng receipt, đối chiếu output quantity và component items. SC-01 có GR-01 60 và GR-02 40, proposal consumption 120/30 rồi 80/20.

Kiểm corrections và cancellations trước cộng cumulative. Không lấy số lượng đặt hàng 100 dùng cho mọi partial GR.

### Bước 5 — Đối chiếu actual statement

Supplier statement cần cho biết quantity là cumulative hay delta, component/unit, period/output/batch scope và loại hao hụt. So actual 202/48 với posted 200/50 để có deltas.

Nếu statement thiếu scope hoặc không tách WIP, giữ exception và làm rõ với owner. Không tự phân bổ một total actual theo tỷ lệ rồi gọi đó là measured consumption.

### Bước 6 — Xử lý đúng loại chênh

- Actual consumed khác posted: supported consumption correction.
- Unused physical components về plant: component return/transfer.
- Stock loss riêng: approved scrap/loss process.
- Output GR sai: correction output flow.
- Wrong batch/unit/supplier: correction đúng dimensions.
- Thiếu source hoặc không rõ: investigation, không force balance.

Một nguyên nhân chỉ nên có một net inventory effect phù hợp. Reason record phân tích có thể tồn tại song song, nhưng không được lặp decrease.

### Bước 7 — Reconcile physical stock

Đối chiếu ERP supplier ending với count gồm đúng stock categories/WIP/transit. Trong SC-01 expected cuối là C-A 2 EA và C-B 2 KG.

Kiểm count của plant cũng phản ánh returns. Nếu supplier balance giảm 15 nhưng plant chưa tăng theo path/cutoff, cần transit/correction evidence; không bỏ một vế.

### Bước 8 — Reconcile value

Dùng actual valuation của documents trong cùng context. So component consumption, remaining components, fee invoice, independent loss và output valuation.

Trong example, quantity prices cố định nên value bridge tính đơn giản. Trong actual system, price changes, split valuation và multiple currencies cần được giữ riêng.

### Bước 9 — Kiểm exceptions và replay

Đọc duplicate business events, errors, returns chưa về, count differences, unposted consumption và invoices. Không rerun một posting mới chỉ vì response trước timeout.

Nếu đã sửa, giữ original/correction references và actual readback. Không ghi “đã xử lý” khi mới có email supplier đồng ý.

### Bước 10 — Kết luận và ownership phần còn mở

Nêu rõ stock còn tại supplier là valid residual hay unexplained, quantity/value đã reconcile tới đâu, và output PO completion khác component closure như thế nào.

Nếu còn 2 EA/2 KG được chấp nhận giữ lại, không báo “supplier stock zero”. Nếu business yêu cầu trả hết, task chỉ hoàn tất khi có decisions/returns đúng scope, không tự write-off số dư.

## 20. Thiết kế dữ liệu báo cáo tránh nhân đôi

### 20.1. Grain của từng nguồn

| Dataset | Grain nên xác định |
|---|---|
| PO components | PO item/component line và version |
| Material movements | Document/year/item và valuation/stock dimensions |
| Output receipts | PO/item/output receipt item |
| Supplier statement | Reference/version/material/batch/unit và scope thời gian |
| Physical counts | Count document/item/location/stock type/cutoff |
| Invoice | Supplier invoice/item/PO reference và amount |
| Accounting | Journal/item/ledger/currency/context |
| Responsibility/approval | Decision reference/actor/time/scope |

Không join 220 C-A provision vào từng output GR rồi cộng provision thành 440. Nếu có hai receipts, pool provision không tự biến thành hai dispatches.

Không join một invoice fee 3.000.000 vào cả hai component rows rồi cộng AP thành 6.000.000. Cần tổng hợp ở grain đúng trước khi nối hoặc dùng bridge có allocation semantics rõ.

### 20.2. Net movements và reversals

Nếu một provision220 bị post sai supplier rồi reverse220 và ghi lại220 đúng supplier:
- Gross absolute movements có thể là660.
- Net cung cấp đúng supplier vẫn220 trong branch đã sửa.
- Wrong-supplier pair phải giải thích bằng original/reversal.

Report phải giữ sign và reversal relationship. Không chỉ lọc code541 vì một reversal hoặc return code khác có thể cần netting.

Cũng không loại mọi542 khỏi báo cáo vì tưởng “chỉ hủy”. RET-01 là unused return thật cần giảm supplier stock và tăng plant stock.

### 20.3. Tránh cộng nhiều loại measure thành một “total quantity”

Provided220, consumed202, returned15 và ending2 là các terms của bridge C-A, không cộng chúng thành439 để báo components handled hoặc purchased nếu chưa định nghĩa metric.

Thông lượng vận tải có thể dùng gross send/return, performance có thể dùng net actual consumption, inventory dùng ending balance. Chọn tên measure theo câu hỏi và unit.

Không tạo một total “2 EA + 2 KG = 4 linh kiện”. Dù report có thể hiển thị total rows, phải ngăn diễn giải sai khi units khác nhau.

### 20.4. Lưu version của statement

Supplier có thể gửi report preliminary202/48 rồi sửa thành201/49 sau kiểm kê. Một event mới cùng period không tự là additional201/49.

Contract dữ liệu phải nói:
- New version thay cumulative statement hay là delta mới.
- Prior version đã được reflected bao nhiêu.
- Difference cần post hoặc reverse.
- Approval và audit của correction.
- Cách tránh replay version cũ ghi đè version mới.

Không lấy “message đến sau luôn đúng” cho mọi source. Payload cũ có thể tới trễ sau correction mới.

## 21. Chẩn đoán các sai lệch điển hình

### 21.1. ERP supplier C-A 20, actual18

Sau GR đủ100 mà chưa adjustment, đây phù hợp dấu hiệu overconsumption2 chưa reflected. Kiểm actual statement và physical/WIP/transit scope trước.

Nếu đúng actual202 và posted200, post difference2 theo supported flow. Không tạo additional provision2 vì sẽ làm supplier balance22 thay18.

### 21.2. ERP C-B 10, actual12

Có thể underconsumption2 chưa được ghi. Không post additional consumption2 vì sẽ giảm còn8, ngược chiều.

Kiểm units, batch và source: actual report12 có thể gồm stock khác ngoài scope. Khi đã xác nhận actual consumption48, correction giảm2 KG consumption và tăng supplier stock2.

### 21.3. Supplier đã gửi trả10 nhưng plant không có10

Xác định return mới có packing/delivery note hay đã có ERP movement. Có thể còn transit, posted sai supplier/plant/batch hoặc system update chưa hoàn tất.

Không dùng underconsumption10 để tăng plant stock; adjustment thông thường chỉ sửa consumption/supplier-stock effect. Chọn đúng component return flow và receipt timing của implementation.

### 21.4. ERP đã giảm consumption nhưng supplier vẫn nói không có hàng

Underconsumption adjustment làm tăng book stock nhưng không tạo vật lý. Nếu supplier actual statement sai hoặc quantity thực tế đã lost, cần correction và loss decision.

Không giữ một balance ảo để tránh báo scrap. Một adjustment cần physical/business evidence, không chỉ mục tiêu làm cost giảm.

### 21.5. C-A ending âm hoặc thiếu để GR

Kiểm provision đúng supplier/plant, stock type đủ điều kiện, batch, other PO consumption và negative-stock controls. Total material ở mọi suppliers có thể đủ nhưng riêng NCC-GC không đủ.

Không bật negative stock hoặc chuyển consumption sang supplier khác để làm GR chạy. Nếu vật lý đã tới nhưng posting thiếu, sửa source receipt/provision theo evidence.

### 21.6. Supplier stock giảm hai lần khi nhận FG

Kiểm người dùng đã manual issue components ngoài generated consumption của GR chưa. Một integration có thể gửi riêng consumption trong khi ERP GR đã tự tạo.

Cần xác định source of truth và contract: chỉ một process tạo net consumption, process còn lại cung cấp actual detail hoặc delta theo thiết kế. Không giữ cả hai “để đủ chứng từ”.

### 21.7. Actual statement cumulative bị post như delta

Nếu C-A consumption sau ADJ là402 thay202, có thể202 cumulative đã được cộng thêm vào200. Nếu C-B cũng thêm48 vào50 thành98, đây là dấu hiệu cùng lỗi semantics.

Sửa đúng adjustment sai với reference, rồi post delta hợp lệ. Không chỉ giảm quantity trong PO BOM vì sẽ ảnh hưởng requirement và receipts mới khác root cause.

### 21.8. Underconsumption bị post thành extra receipt FG

Nếu output từ100 lên102 hoặc thành148 do xử lý actual components, kiểm transaction được chọn. ADJ sửa components, không tạo thêm FG-X.

Không đổi output ordered quantity cho hợp với accidental GR. Correct original source và đọc component/accounting reversals theo supported flow.

### 21.9. Tất cả components bị consume để supplier về0

Nếu system consumption C-A220/C-B60 trong khi actual202/48 và return15/10, đã có double decreases hoặc fake consumption. Supplier zero không phải tiêu chí duy nhất.

Dùng bridge để xác định phần dư/loss/returns đúng. Không sửa physical count về0 cho phù hợp system.

### 21.10. Total quantity đúng nhưng batch sai

Material-level balance có thể cân dù return/adjustment đẩy stock giữa batches ngoài thực tế. Kiểm documents ở batch/valuation type và actual genealogy.

Một default batch trong app không đủ approval. Nếu business cần precise trace, evidence supplier phải chi tiết tương ứng.

### 21.11. Fee invoice bị cộng với components lần nữa

Invoice3.000.000 là external fee trong SC-01. Output economic basis6.940.000 đã gồm component consumption3.940.000 cộng fee. Không invoice hoặc cộng AP6.940.000 chỉ vì output có cost đó.

Nếu supplier tự cung cấp thêm vật tư thuộc giá service, cần chỉ rõ phần nào trong price và không đồng thời ghi như components thuộc doanh nghiệp đã gửi. Ca chính không có phần đó.

### 21.12. Tồn trên portal khác ERP

Kiểm timestamp, stock replication events, units, batches, filters và scope. Portal có thể cập nhật trễ hoặc hiện available thay total.

Không post ERP stock adjustment chỉ để screen hai bên giống nhau trước khi tra messages/source. Một ACK không chứng minh portal đã nhận đúng business version hoặc supplier count đúng.

## 22. Bộ kiểm thử đề xuất

### 22.1. Happy path SC-01

| Case | Action hoặc checkpoint | Expected |
|---|---|---|
| S01 | Beginning supplier stock | 0 C-A/0 C-B |
| S02 | SEND-01 | Plant40 EA/10 KG, supplier220 EA/60 KG |
| S03 | GR-01 60 FG | Consumption120 EA/30 KG; supplier100/30 |
| S04 | GR-02 40 FG | Cumulative output100, consumption200/50; supplier20/10 |
| S05 | ADJ-01 delta | C-A extra2, C-B under2; net consumed202/48 |
| S06 | Sau ADJ | Supplier18 EA/12 KG; output vẫn100 |
| S07 | RET-01 | Plant55 EA/20 KG; supplier3 EA/2 KG |
| S08 | LOSS-01 riêng | Supplier2 EA/2 KG |
| S09 | COUNT-01 | Physical scope giải thích được supplier ending |
| S10 | Component value | Remaining1.450.000, consumed3.940.000, independent loss10.000 |
| S11 | Fee invoice matched | 3.000.000, không duplicate component payable |
| S12 | Output valuation | Standard GR7.000.000; economic bridge gap được tách và actual journals được đọc |

Trong bảng, cột supplier quantity có hai units khác nhau; không cộng ngang. Actual results phải lấy từ môi trường, không điền bằng expected.

### 22.2. Negative và boundary cases

| Case | Điều kiện | Cần chứng minh |
|---|---|---|
| N01 | Provision nhầm supplier | Không dùng balance supplier khác làm evidence đúng |
| N02 | Không đủ eligible component stock | Behavior error/block theo design; không fake provision |
| N03 | Actual report thiếu component/unit | Exception, không post quantity đoán |
| N04 | Statement cumulative được nhận lại | Không post full cumulative thành delta |
| N05 | ADJ-01 replay | Không extra consumption/reversal lần hai |
| N06 | RET-01 replay | Không return quantity/value lần hai |
| N07 | Process scrap2 đã trong202 | Không independent scrap thêm2 |
| N08 | Wrong batch return | Phát hiện mismatch qua trace dù total material cân |
| N09 | Return đã dispatch chưa nhận | Transit/cutoff được giải thích |
| N10 | Output GR reversal/return | Associated component effects được đọc, không giả định |
| N11 | PO output complete còn stock2/2 | Không tự clear unused components |
| N12 | User thiếu authority loss | Không post/write-off ngoài control design |

Không phải mọi release tự kiểm được tất cả N-cases ở mức hard-stop. Nếu chuẩn không kiểm một policy, thiết kế validation, workflow hoặc review control cụ thể trong phạm vi được phép và ghi evidence. Một warning không đủ cho yêu cầu cấm posting.

### 22.3. Isolate branches

Wrong supplier, batch example, beginning stock10, by-product và special stock scenarios là các branches độc lập. Không chạy chồng cùng baseline rồi cộng quantities vào ca chính.

Mỗi branch cần pre-state và reset/correction plan. Nếu test dùng material chung với nhiều documents, report phải lọc scope đúng hoặc giữ pool movements đầy đủ; không xóa stock tùy ý.

### 22.4. Appropriate regression

Nếu sửa mapping statement cumulative/delta, test replay, version correction và cả over/under directions. Nếu sửa component BOM requirement, test partial GR và source version. Nếu sửa stock-return integration, test quantities hai phía, transit và duplicates.

Không cần test mọi procurement scenario khi change chỉ liên quan một parser nhỏ, nhưng phải bao phủ net quantity/value effects mà nó có thể gây ra.

## 23. Hồ sơ bàn giao có thể review

### 23.1. Thiết kế và prerequisites

Giữ:
- Deployment/release, ordinary hoặc special subcontracting model.
- Supplier/plant/material/batch/stock dimensions.
- Item category và component source/version.
- Unit/conversion/price unit.
- Source of truth cho actual consumption.
- Statement cumulative/delta và version semantics.
- Movement/process mapping.
- Authority cho adjustments, returns, scrap và claims.
- Valuation/fee/accounting scope.
- Integration, monitoring và cutoff rules.

Không chỉ ghi “subcontracting đã bật”. Từng dependency cần owner và một cách verify.

### 23.2. Evidence thực thi

| Nhóm | References và dữ liệu |
|---|---|
| Requirement | SC-01 components, snapshot và approvals |
| Provision | SEND-01 business reference, material/year/item, supplier/batch quantities |
| Output | GR-01/02, output quantity và generated component lines |
| Actual report | ADJ-01 source/version, cumulative202/48 và approved deltas |
| Adjustment | Technical documents, quantities/signs, output unchanged |
| Return | RET-01 physical note và stock transfer readback hai phía |
| Loss | LOSS-01 decision, không chồng process scrap, actual decrease |
| Counts | Plant/supplier/cutoff, WIP/transit và unresolved differences |
| Value | Consumption/stock/loss, fee invoice, output valuation và journal links |
| Retry/correction | Attempts, originals, reversals, corrected references |
| Limits | Những batches, periods, channels hoặc closing stages chưa kiểm |

Technical document number cần context năm/item/company khi relevant. Không nối chỉ theo header text.

### 23.3. Mẫu bảng kết quả

| Measure | Expected SC-01 | Actual | Reference | Kết luận |
|---|---:|---|---|---|
| C-A provided | 220 EA | Điền readback | SEND-01 technical link | |
| C-A consumed | 202 EA | Điền | GR + ADJ net | |
| C-A returned | 15 EA | Điền | RET-01 | |
| C-A independent loss | 1 EA | Điền | LOSS-01 | |
| C-A supplier ending | 2 EA | Điền | Stock + count | |
| C-B consumed | 48 KG | Điền | GR + ADJ net | |
| C-B returned | 10 KG | Điền | RET-01 | |
| C-B supplier ending | 2 KG | Điền | Stock + count | |
| Output received | 100 EA | Điền | GR-01/02 | |
| Component value net consumed | 3.940.000 | Điền | Valuation scope | |
| Fee invoice | 3.000.000 | Điền | Invoice/accounting | |

Expected worksheet không phải observed execution. Nếu chưa có actual documents, chỉ báo thiết kế hoặc bài giấy đã hoàn tất.

### 23.4. Mẫu kết luận sau khi có evidence

> Trong scope SC-01, supplier beginning bằng0. C-A gửi220, net consumption202, unused return15 và independent loss1, cuối supplier2; C-B gửi60 KG, net consumption48, return10 và cuối2 KG. Plant ending55 C-A và20 KG C-B khớp movements. Hai C-A process scrap đã nằm trong202 nên không post stock loss lần hai. Output receipts giữ100 units. Component value bridge khớp5.400.000, fee invoice3.000.000 được đối chiếu riêng với output valuation. Các adjustments và returns có reference, replay không tạo net effect thứ hai.

Đây là mẫu expected conclusion của bài học, không phải xác nhận một SAP tenant thật đã được thao tác trong lúc đọc tài liệu.

### 23.5. Điều kiện chưa đủ để đóng đối chiếu

Không báo đã xong nếu:
- Supplier statement chưa tách WIP hoặc chưa xác nhận unit.
- Count date khác posting cutoff mà chưa có transit bridge.
- Adjustment đã tính nhưng chưa post/readback.
- Output complete nhưng components dư chưa có quyết định.
- Fee invoice matched nhưng component consumption còn không rõ.
- Total material cân nhưng batch/object trace sai.
- Một replay response không rõ và chưa kiểm commit/result.

Nếu chỉ remaining stock hợp lệ và được xác nhận giữ tại supplier, không cần giả lập nó về0. Kết luận cần đúng phạm vi và ownership phần tiếp theo.

## 24. Bài tập thực hành

Tự giải trước khi đọc mục25. Dùng SC-01, không thêm transactions ngoài câu hỏi. Các branches ghi rõ là độc lập.

### Bài 1 — Provision và quyền sở hữu

Đầu plant260 C-A và70 KG C-B, supplier0. Gửi220/60. Tính stock từng nơi và total ownership. Có được ghi consumption toàn220/60 chỉ vì hàng đã rời plant không? Tại sao PO history thiếu dòng provision chưa đủ kết luận chưa gửi?

### Bài 2 — Partial GR

Nhận60 FG rồi40 FG theo định mức2 EA C-A và0,5 KG C-B mỗi FG. Tính consumption và supplier balance sau từng GR. Nếu user nhập component200/50 vào GR thứ hai thay80/20, cumulative consumption sẽ bao nhiêu?

### Bài 3 — Cumulative actual và adjustment

Sau GR đủ100, ERP consume200/50. Supplier actual cumulative202/48. Tính deltas, directions và supplier balances sau adjustment. Có tạo thêm FG output không? Nếu delta đã được phản ánh ở GR, có post ADJ cùng nội dung lần nữa không?

### Bài 4 — Underconsumption và return

Sau ADJ, NCC-GC có18 C-A và12 KG C-B. Trả15 C-A và10 KG C-B về plant. Tính balances hai phía. Vì sao chỉ post underconsumption cho lượng returned không thay được component-return transaction? Net consumption có giảm tiếp không?

### Bài 5 — Hao hụt không đếm đôi

Actual202 C-A đã gồm2 process scrap. Sau return còn3 C-A, một C-A riêng hỏng trong bảo quản. Tính final supplier quantity. Có post stock scrap3 để phản ánh tổng ba C-A hỏng không? Nếu làm vậy, quantity nào bị giảm hai lần?

### Bài 6 — Component value và fee

Tính net component consumption, plant/supplier ending values, independent loss và bridge5.400.000. Fee100 ×30.000. Tính economic output basis, rồi so standard output100 ×70.000. Có invoice supplier6.940.000 vì đó là economic output cost không?

### Bài 7 — Batch branch

Sau ADJ có A-01 10 và A-02 8. Return15 thực tế là10 A-01 +5 A-02; loss1 từ A-02. Tính final batch balances. Nếu total material đúng2 nhưng system ghi2 A-01, có đạt trace không? Có suy allocation này từ cumulative actual202 mà không có supplier detail không?

### Bài 8 — Physical count thiếu WIP

ERP supplier stock20 C-A, supplier đếm loose stock12 và nói mất8. Sau kiểm tra thấy8 C-A đang trong WIP chưa có output receipt/consumption theo model. Có ghi scrap8 ngay không? Cần bổ sung count/cutoff evidence gì?

### Bài 9 — PO complete và unused stock

SC-01 nhận đủ100 FG-X nhưng supplier cuối2 C-A/2 KG C-B. Buyer đặt delivery complete. Components có tự về0 hoặc tự về plant không? Nếu muốn giữ cho SC-02, có tạo một material transfer giả giữa PO chỉ để đổi nhãn allocation không?

### Bài 10 — Retry và reports

Một external statement ADJ-01202/48 được gửi lại với message ID mới. Một receipt retry cũng timeout. Cần kiểm gì trước posting lại? Một report join SEND-01 vào hai output GR rows rồi cộng supplied C-A440 có đúng không? Nếu AP invoice3.000.000 được nối với hai component rows, có cộng AP6.000.000 không?

## 25. Đáp án và giải thích

### Bài 1

~~~text
Plant C-A =260 −220 =40 EA
Supplier C-A =220 EA
Total C-A =260 EA

Plant C-B =70 −60 =10 KG
Supplier C-B =60 KG
Total C-B =70 KG
~~~

Provision đổi stock position trong ordinary model, không tự consume. Stock provided vẫn thuộc doanh nghiệp theo scope.

Provision có thể dùng PO reference để đề xuất components nhưng stock pool không PO-based trong ordinary model; PO history riêng lẻ không đủ. Cần material movement, supplier-stock report và physical evidence.

### Bài 2

GR60:
- Consume120 C-A/30 KG C-B.
- Supplier100 C-A/30 KG C-B.

GR40:
- Consume80 C-A/20 KG C-B.
- Cumulative consume200/50.
- Supplier20/10.

Nếu GR thứ hai nhập200/50, cumulative sẽ320 C-A và80 KG C-B. Đây là nhầm cumulative requirement với quantity của receipt mới. Actual posting có thể bị stock check hoặc có behavior khác theo setup, nhưng dù system cho post, expected business quantities vẫn sai.

### Bài 3

~~~text
C-A:202 −200 =+2 EA extra consumption
C-B:48 −50 =−2 KG consumption, tức underconsumption2

Supplier C-A =20 −2 =18
Supplier C-B =10 +2 =12
~~~

Output vẫn100. Subsequent adjustment không tạo extra FG. Nếu actual202/48 đã được post đúng ở GR, cùng information không tạo delta mới. Cần prior reflected state/version, không chỉ message arrival.

### Bài 4

~~~text
Supplier C-A =18 −15 =3
Plant C-A =40 +15 =55

Supplier C-B =12 −10 =2
Plant C-B =10 +10 =20
~~~

Net consumption vẫn202/48. Underconsumption sửa amount consumed và supplier stock; unused return thay location và phải phản ánh plant receipt. Chỉ ghi một loại khi có hai business events khác nhau sẽ làm ledger một phía sai.

Return components không tự tạo supplier credit memo hoặc giảm fee.

### Bài 5

Sau return còn3 C-A; independent loss1 làm còn2. Hai process scrap đã nằm trong202 consumed.

Không post stock scrap3 ngoài202. Làm vậy sẽ giảm thêm2 đã được accounting through consumption, khiến quantity bị double decrease. Có thể report total physical damaged3 nhưng phải giữ hai nhóm treatment, không tạo ba decreases mới.

### Bài 6

~~~text
Consumption =202 ×10.000 +48 ×40.000
            =3.940.000

Plant ending =55 ×10.000 +20 ×40.000 =1.350.000
Supplier ending =2 ×10.000 +2 ×40.000 =100.000
Independent loss =10.000

1.350.000 +100.000 +3.940.000 +10.000 =5.400.000

Fee =100 ×30.000 =3.000.000
Economic output basis =3.940.000 +3.000.000 =6.940.000
Standard GR =100 ×70.000 =7.000.000
Gap =−60.000
~~~

Supplier invoice chỉ3.000.000 trong commercial assumptions của ca. Components thuộc doanh nghiệp, không được mua lại từ supplier trong invoice fee.

Gap−60.000 là bridge theo valuation basis; actual accounting placement cần journals/configuration. Không tự đổi standard price thành69.400 hoặc gọi đó là PUP đã close.

### Bài 7

~~~text
A-01:10 −10 =0
A-02:8 −5 −1 =2
~~~

Total2 đúng nhưng batch2 A-01 thay A-02 vẫn sai trace. Không suy batch allocation từ cumulative consumption202 nếu thiếu actual source detail. Cần movement/batch statement hoặc approved model được ghi đúng tên; allocation phân tích không tự là physical genealogy.

### Bài 8

Không scrap8 ngay. Physical loose12 cộng WIP8 có thể giải thích stock20 trong model consumption at output GR, nếu scope/evidence xác nhận.

Cần WIP identification, quantities/components, location, time, output chưa received, movements quanh cutoff và supplier confirmation. Nếu một số WIP đã consume theo model khác, tránh cộng lại. Actual method quyết định book treatment.

### Bài 9

Delivery complete của output không tự clear hoặc return component stock. Cần decision giữ lại, trả về, xử lý quality/loss hoặc investigation theo actual state.

Nếu giữ cho SC-02 trong pooled stock model, không tạo transfer vật lý giả giữa PO. Dùng planning/trace allocation đúng supported dimensions; nếu model thật có segmentation riêng, làm theo design đó và giữ references.

### Bài 10

Tra business reference/version, prior postings, PO/component history phù hợp, supplier stock, technical material/accounting documents và message state. Message ID mới không tự là event mới, timeout không chứng minh chưa commit.

SEND-01 chỉ provision220, join qua hai receipts không làm supplied440. Invoice fee3.000.000 cũng không thành6.000.000 vì có hai component rows. Cần grain/cardinality đúng, aggregate/net theo source và bridges không nhân amount.

Không deduplicate chỉ bằng quantity/date: hai legitimate events có thể giống nhau. Business keys và correction/version contract mới giúp phân biệt.

## 26. Những câu hỏi trước khi ký đối chiếu

Reviewer cần trả lời:

- Đang kiểm ordinary supplier stock O hay một special subcontracting model khác?
- Beginning stock, các PO khác và direct receipts đã nằm đúng scope chưa?
- Provision, consumption, adjustment và physical return đã được tách không?
- Actual report là cumulative hay delta, và đã reflected tới version nào?
- Hao hụt nào đã nằm trong consumption, hao hụt nào là stock loss riêng?
- Supplier count có gồm WIP, quality holds và transit theo cutoff không?
- Quantity và value có đúng material/unit/batch/valuation context không?
- Supplier fee/AP có bị cộng lại với components của doanh nghiệp không?
- Output completion có đang bị hiểu nhầm là clear components không?
- Mỗi correction và retry đã có actual readback và references chưa?

Một bảng cân không cần làm supplier stock về0. Nó cần giải thích được từng quantity còn lại, từng decrease hợp lệ và đường đi của value từ linh kiện tới output hoặc loss trong đúng phạm vi.
