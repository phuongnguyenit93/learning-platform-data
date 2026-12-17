# Theo dõi purchase order history để xác định chứng từ kế tiếp hoặc bước còn thiếu

## 1. Từ một dòng lịch sử đến quyết định xử lý

Một PO có số chứng từ chưa chứng minh đã được gửi cho supplier. Một dòng invoice trong màn hình chưa chứng minh invoice đã post. Tổng goods receipt bằng quantity đặt hàng cũng chưa chứng minh toàn bộ hàng có thể sử dụng hoặc supplier đã được thanh toán.

Người làm SAP Functional cần đọc purchase order history như chuỗi bằng chứng của **từng PO item**, rồi đối chiếu với loại mua và trạng thái thực tế. Mục tiêu là xác định bước cần xử lý tiếp, đồng thời tránh tạo lại chứng từ đã có.

SAP mô tả PO history là lịch sử các giao dịch liên quan một PO item, như goods receipt, invoice receipt, delivery costs và down payments. Header statistics phản ánh cả chứng từ; item history giúp đi vào đối tượng cần điều tra. Nguồn: [SAP Help – Monitoring Purchase Orders](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/d97eb65334e6b54ce10000000a174cb4.html?locale=en-).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Chọn đúng PO item và điều kiện xem dữ liệu.
- Đọc loại nghiệp vụ, quantity/value, ngày và reference của từng dòng.
- Tính net GR và net IR có xét return, reversal và credit phù hợp.
- Phân biệt posted, parked, blocked, reversed và paid.
- Xác định khi nào cần receipt, nghiệm thu dịch vụ, invoice, correction hoặc chỉ cần làm rõ dữ liệu.
- Nối Purchasing với material documents, supplier invoice và FI.
- Ghi bước kế tiếp dựa trên bằng chứng và giới hạn của kết luận.

### 1.2. Phạm vi

Bài dùng standard stock procurement làm ca chính. Service procurement, subcontracting, consignment và stock transport được trình bày như những nhánh cần điều chỉnh cách đọc.

Các số PO, item, material, supplier, chứng từ, ngày và tiền trong bài là **giả định học tập**. Bảng mang tên “snapshot mô phỏng” là dữ kiện đề bài, không phải dữ liệu đã lấy từ SAP. Chưa có thao tác post, reverse, gửi thông báo hay cập nhật hệ thống thực tế.

Tên app, layout, trạng thái và phạm vi hiển thị phụ thuộc edition/release/cấu hình. Khi áp dụng phải ghi môi trường đã đọc; không lấy một màn hình ERP hoặc Public Edition để suy toàn bộ hệ khác.

## 2. PO history nằm ở đâu trong bộ bằng chứng?

### 2.1. Phân biệt bốn loại thông tin

| Thông tin | Câu hỏi trả lời được |
|---|---|
| PO header/item hiện tại | Đang đặt gì, quantity/price/control/status hiện tại là gì? |
| Change history | Ai hoặc luồng nào đã đổi dữ liệu, từ giá trị nào sang giá trị nào? |
| PO transaction history | Đã có GR/IR/return/reversal hoặc nghiệp vụ liên quan nào? |
| Document/process flow | Các chứng từ trước/sau liên kết với nhau ra sao? |

Không gọi change log là lịch sử receipt. Không dùng transaction history để mặc định có toàn bộ approval/output history.

Ví dụ một PO quantity hiện tại là 80 EA nhưng đã từng là 100 EA. Muốn hiểu “vì sao 80 EA được coi là đủ”, cần đọc change history cùng receipt history. Chỉ cộng GR không giải thích được thay đổi nhu cầu.

### 2.2. History là điểm dẫn vào chứng từ gốc

Một history row có thể cho biết delivered quantity, material document/item, movement type và posting date. Muốn xác nhận stock type, plant, reversal hoặc accounting impact, cần mở chứng từ liên quan. Nguồn: [SAP Help – Displaying the Purchase Order History](https://help.sap.com/docs/SAP_ERP/a58165ba587b4a7ebd5930c381a11649/8181cf535b804808e10000000a174cb4.html).

Chuỗi đọc:

~~~text
PO/item
→ dòng history
→ chứng từ gốc và item
→ trạng thái/reference/cancellation
→ accounting hoặc logistics follow-on nếu liên quan
→ kết luận bước tiếp theo
~~~

Đừng dừng ở một dòng tổng nếu câu hỏi là “GR nào đang thiếu invoice?” hoặc “invoice nào đã bị hủy?”.

### 2.3. Có history chưa đủ để suy mọi bước đã xong

History có GR nhưng:

- Có thể là receipt từng phần.
- Có thể có reversal sau đó.
- Có thể vào stock type chưa sẵn dùng.
- Có thể không đúng PO item mà nghiệp vụ mong muốn.

History có invoice nhưng:

- Có thể là posted invoice bị payment block.
- Có thể màn hình đang hiển thị parked documents trong phần riêng.
- Có thể invoice đã được reverse.
- Có thể là subsequent debit/credit chỉ điều chỉnh value.
- Chưa chứng minh đã payment.

Vì vậy câu “có dòng chứng từ” cần bổ sung **loại, trạng thái và tác động ròng**.

## 3. Cố định bộ khóa và phạm vi xem

### 3.1. Bắt đầu ở item

Trước khi tính bất kỳ tổng nào, ghi:

~~~text
System/client hoặc tenant:
Edition/release:
PO number:
PO item:
Supplier:
Company code:
Plant:
Material/service:
Item category và loại mua:
Account assignment nếu có:
Ordered quantity/UoM:
Price, price unit và currency:
Schedule/delivery dates:
GR/IR/GR-based IV controls:
Completion/final invoice/deletion indicators:
Thời điểm snapshot và bộ lọc:
~~~

Nếu cùng PO có một item stock và một item service, hai item có thể đang ở hai bước khác nhau. Tổng header “đã invoiced 100%” có thể che việc một item thiếu GR hoặc item khác bị invoice thừa.

### 3.2. Đọc current controls cùng history

Các chỉ báo ảnh hưởng bước kế tiếp:

| Kiểm soát | Ý nghĩa cần xác nhận |
|---|---|
| Goods Receipt expected | Item có nhận hàng/nghiệm thu theo luồng không? |
| GR non-valuated | Receipt có quantity nhưng valuation ở bước nào? |
| Invoice Receipt expected | Có invoice follow-on theo PO item này không? |
| GR-based IV | Invoice gắn với receipt/delivery cụ thể hay ở mức PO item? |
| Delivery completed | Không còn kỳ vọng receipt theo trạng thái item |
| Final invoice | Không còn kỳ vọng invoice theo đánh giá nghiệp vụ |
| Returns/special item category | Công thức và follow-on có khác standard purchase không? |

Không biến cờ “final” thành bằng chứng hàng/invoice đủ về số học. Cần đọc nó như trạng thái có tác động riêng, rồi đối chiếu quantity và lý do.

### 3.3. UoM và price unit

Lưu cả:

- Quantity theo order unit.
- Quantity theo base UoM nếu có.
- Order price unit và pricing quantity.
- Conversion.
- Currency/currency type của amount.

Ví dụ:

~~~text
PO = 10 BOX
1 BOX = 10 EA
Price = 1.000.000 VND/BOX
GR = 60 EA = 6 BOX
~~~

Quantity chưa nhận theo số học là 4 BOX = 40 EA. Không lấy 10 − 60 rồi báo âm 50.

PO có order unit và order price unit, có thể khác nhau và cần conversion tương ứng. Nguồn: [SAP Help – Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html).

### 3.4. Ngày chứng từ, posting date và entry date

Một receipt có thể được nhập hôm nay nhưng posting cho kỳ trước theo điều kiện hệ thống. Khi điều tra “cuối tháng thiếu GR”, cần biết report lọc theo ngày nào và dữ liệu được chụp lúc nào.

Không kết luận một chứng từ không tồn tại chỉ vì nó không nằm trong khoảng posting date đang lọc. Cũng không đổi posting date để làm khớp một báo cáo nếu chưa có cơ sở nghiệp vụ.

Dùng ít nhất hai mốc:

~~~text
As-of của dữ liệu quan sát:
Khoảng ngày nghiệp vụ/posting được chọn:
~~~

Nếu có integration hoặc central hub, thêm thời điểm cập nhật dữ liệu ở từng hệ.

### 3.5. Kiểm tra layout và bộ lọc trước khi nói “thiếu”

Mở rộng toàn bộ các nhóm nghiệp vụ liên quan; kiểm tra có đang chỉ xem GR, chỉ IR hoặc một năm chứng từ không. Cột quantity/value có thể là subtotal theo loại nghiệp vụ, không phải một dòng giao dịch.

Phiếu đọc nên có cột “nguồn hiển thị”: history tab, process flow, invoice worklist hoặc material document. Hai màn hình có thể cùng nói tới một invoice nhưng hiển thị ở các giai đoạn khác nhau.

## 4. Đọc từng loại dòng và trạng thái

### 4.1. Bảng phân loại để tránh cộng sai

| Dòng/sự kiện | Tác động cần hiểu | Bước kiểm tra tiếp |
|---|---|---|
| GR posted | Tăng lượng nhận theo movement/control | Material document, stock type và reference |
| GR reversal | Đảo tác động GR gốc theo phạm vi | Cặp gốc–hủy và quantity/value ròng |
| Return delivery | Hàng trả theo luồng | Reference, replacement/credit mong muốn |
| Invoice posted | Ghi nhận invoice quantity/value theo nghiệp vụ | Invoice/FI status và GR assignment |
| Invoice reversal | Hủy invoice gốc | Cancellation link và phần còn hiệu lực |
| Credit memo thông thường | Có thể giảm quantity/value invoice theo bản chất | Loại nghiệp vụ và quantity tác động thật |
| Subsequent debit/credit | Điều chỉnh value, không tăng/giảm net invoiced quantity | Nguồn điều chỉnh và FI posting |
| Parked/held invoice | Chứng từ chưa post theo trạng thái | Tiếp tục xử lý chứng từ đã có |
| Down payment | Ứng trước theo quy trình | Không dùng làm receipt/invoice quantity |
| Delivery costs | Giá trị chi phí giao hàng riêng | Cùng currency và account scope trước cộng |

Mỗi dòng phải được phân loại theo nghĩa nghiệp vụ; không quyết định dấu chỉ từ con số đang hiển thị.

### 4.2. GR không phải mọi dòng đều là receipt mới

Ví dụ mã chuẩn thường gặp gồm 101 receipt, 102 reversal, 122 return; có luồng 103/105 cho GR blocked stock. Mã chỉ giúp nhận diện, không thay chứng từ/reference.

Nếu cùng lượng 20 EA có 101 rồi 102, net của cặp đó là 0. Không gọi là “nhận 40 EA” hoặc “hai lần nhập” khi một dòng là hủy dòng kia.

Return và reversal cũng không thay thế nhau về nghiệp vụ. Cần biết hàng đã thực sự trả supplier hay chỉ sửa một posting sai. Khi xác định bước tiếp theo, đọc thông tin gốc thay vì chọn loại correction theo mục tiêu làm tổng bằng 0.

### 4.3. Invoice posted nhưng blocked vẫn là invoice đã post

Một invoice có payment block có thể đã tạo accounting document. Cần giải quyết lý do block theo quy trình để chuyển sang payment; không tạo invoice mới cho cùng nội dung.

SAP mô tả release blocked invoice là bước bỏ blocking indicator đã được đặt khi invoice được post. Nguồn: [SAP Help – Releasing Invoices](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/91b2ba538c95b54ce10000000a174cb4.html).

Phân biệt:

~~~text
Posted + blocked:
Đã ghi sổ, đang bị chặn thanh toán

Parked/held:
Chưa post theo trạng thái tương ứng

Paid:
Có bằng chứng clearing/payment ở FI
~~~

Ba câu hỏi khác nhau cần ba nhóm bằng chứng, không dùng một màu status duy nhất.

### 4.4. Parked invoice không phải posted invoice

Invoice worklist có thể chứa held, parked hoặc complete-for-posting documents chưa post. PO structure có thể hiển thị tổng parked invoice trong nhóm riêng. Nguồn: [SAP Help – Worklist](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/e66eb6531de6b64ce10000000a174cb4.html?version=6.18.latest), [SAP Help – PO Structure](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/706fb6531de6b64ce10000000a174cb4.html).

Nếu thiếu posted IR 30 EA nhưng đã có parked invoice 30 EA, bước tiếp theo thường là kiểm tra/hoàn tất chứng từ đã có khi đủ điều kiện. Không tạo bản thứ hai để lấp khoảng thiếu, vì có thể gây duplicate khi bản parked sau đó được post.

Để kết luận trạng thái, mở invoice và xác nhận posted accounting document hoặc trạng thái lưu tương ứng. Một invoice number không tự chứng minh đã ghi sổ.

### 4.5. Subsequent debit/credit có quantity tham chiếu nhưng không đổi net quantity

SAP nêu subsequent debit/credit cập nhật giao dịch theo value, không theo quantity; invoiced quantity không đổi dù chứng từ có quantity làm phạm vi tham chiếu. Nguồn: [SAP Help – Subsequent Debits / Subsequent Credits](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST).

Ví dụ:

~~~text
Invoice 100 EA = 10.000.000 VND
Subsequent debit tham chiếu 100 EA = +200.000 VND

Net invoiced quantity = 100 EA
Net invoice goods value sau điều chỉnh = 10.200.000 VND
~~~

Không cộng thành 200 EA. Ngược lại, một normal credit memo gắn quantity return cần xem tác động quantity thực; đừng coi mọi credit đều chỉ là giá.

### 4.6. Payment nằm ở chuỗi kế toán

PO history hỗ trợ truy invoice, nhưng kết luận đã trả tiền cần supplier open item/clearing/payment documents theo FI. Có invoice cleared cũng cần hiểu cơ chế clearing, không chỉ nhìn subtotal PO.

Trong bài, khi quantity/value đã đối chiếu và invoice đủ điều kiện, đầu ra là “bàn giao kiểm tra payment ở FI”. Không báo supplier đã nhận tiền chỉ vì PO không còn quantity to be invoiced.


## 5. Lập bảng đối chiếu quantity ròng

### 5.1. Quy ước trước khi tính

Trong bảng phân tích của người học, quy ước:

- Receipt hợp lệ tăng lượng nhận: dấu cộng.
- Reversal của receipt và return giảm lượng nhận: dấu trừ.
- Posted invoice tăng lượng đã invoiced.
- Invoice cancellation và credit memo có quantity thực làm giảm lượng đã invoiced theo chứng từ.
- Subsequent debit/credit chỉ đi vào cột value.
- Parked/held được theo dõi riêng, không đưa vào posted IR.

Đây là **quy ước phân tích**. Không khẳng định mọi layout SAP đều trình bày dấu giống bảng này. Một màn hình có thể hiển thị quantity dương và dùng debit/credit indicator hoặc transaction category để biểu đạt hướng tác động.

Cần giữ số chứng từ gốc, năm, item và reference của reversal/return. Nếu không biết một dòng đang giảm receipt hay chỉ điều chỉnh giá, chưa đủ cơ sở đưa nó vào công thức.

### 5.2. Công thức cho standard stock item trong phạm vi đã chọn

~~~text
Net GR quantity
= Tổng receipt quantity có hiệu lực
− Tổng quantity reversal receipt
− Tổng quantity return có tác động giảm nhận
+ Tác động đảo return, nếu có

Net posted IR quantity
= Tổng quantity posted invoice
− Quantity cancellation invoice
− Quantity normal credit memo làm giảm invoiced quantity
+ Tác động đảo credit tương ứng, nếu có

Chênh lệch receipt so với posted invoice
= Net GR quantity − Net posted IR quantity
~~~

Không trừ cancellation hai lần. Có hai cách làm hợp lệ:

1. Giữ cả chứng từ gốc và cancellation với dấu ngược nhau.
2. Loại cả cặp đã bị hủy hoàn toàn khỏi nhóm còn hiệu lực.

Không dùng đồng thời hai cách cho cùng một cặp. Hủy một phần cần tính đúng phần quantity bị hủy, không xóa toàn bộ receipt gốc.

### 5.3. Phân biệt các khoảng còn lại

| Đại lượng phân tích | Cách hiểu trong standard item |
|---|---|
| Ordered quantity − net GR | Khoảng thiếu giao hàng theo số học |
| Net GR − net posted IR | Phần đã nhận nhưng chưa được posted invoice theo quantity, nếu dương |
| Net posted IR − net GR | Phần invoiced vượt receipt hiện tại, nếu dương |
| Parked quantity | Nội dung đang ở chứng từ chưa post, cần kiểm tra riêng |
| Open delivery quantity của hệ thống | Kết quả theo logic item, completion indicator, tolerance và luồng |
| Quantity còn khả dụng | Dữ liệu stock/quality/warehouse; không đồng nghĩa net GR của PO |

“Khoảng thiếu giao hàng theo số học” không tự động bằng giá trị open quantity trên app. Nếu PO đã thay quantity, đặt completion indicator hoặc dùng luồng khác, cần giải thích chênh lệch.

Nếu net IR lớn hơn net GR, đừng tạo GR để làm khớp trước khi xác nhận hàng thực sự đã nhận. Có thể invoice đúng và GR đang chậm nhập; cũng có thể invoice sai quantity, return chưa được credit, hoặc đang đọc khác UoM.

### 5.4. GR-based IV phải đối chiếu theo nhóm receipt

Trong GR-based invoice verification, invoice liên quan từng delivery/GR, và PO item phải được đặt chỉ báo tương ứng. Receipt xảy ra trước bước invoice theo luồng này; history có thông tin assignment GR–invoice. Nguồn: [SAP Help – Goods-Receipt-Based Invoice Verification](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Ví dụ phân tích độc lập:

| Nhóm receipt | Net GR | Posted IR gắn nhóm | Chênh lệch |
|---|---:|---:|---:|
| G-A | 50 EA | 60 EA | −10 EA |
| G-B | 50 EA | 40 EA | +10 EA |
| Tổng item | 100 EA | 100 EA | 0 EA |

Tổng item bằng nhau vẫn che hai nhóm chưa phù hợp. Cần mở assignment, invoice lines, return/cancellation và chứng từ nhận thực tế. Không đổi reference chỉ để tổng từng nhóm bằng nhau khi chưa biết invoice của supplier thực sự ứng với đợt giao nào.

Nếu dùng PO-based IV, vẫn cần hiểu receipt và invoice thực tế, nhưng đừng áp yêu cầu gán từng GR giống hệt GR-based IV. Luồng invoice trước GR có thể hợp lệ ở item/cấu hình thích hợp; phải kiểm tra controls trước khi kết luận “thiếu bước bắt buộc”.

### 5.5. Tách ba câu hỏi về hàng nhận

1. Hàng đã tới và được ghi nhận ở bước nào?
2. Hàng đã được chấp nhận/định giá theo luồng chưa?
3. Hàng đã sẵn dùng cho tiêu thụ hoặc sản xuất chưa?

Ví dụ độc lập: 20 EA vào **non-valuated GR blocked stock** bằng 103, sau đó 20 EA được release bằng 105. Đây là hai giai đoạn của cùng lượng hàng, không phải 40 EA giao mới. SAP mô tả valuation/stock update xảy ra khi release bằng 105; hàng sau release có thể vào unrestricted use, quality inspection hoặc blocked stock tùy xử lý. Nguồn: [SAP Learning – Posting a Goods Receipt with Reference](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-a-goods-receipt-with-reference).

Không dùng phép cộng chung cho các movement thuộc những bước khác nhau. Trước hết xác định history view và quantity category đang xem; sau đó đối chiếu lượng còn ở GR blocked và lượng đã release.

Quality inspection stock cũng không đồng nghĩa với non-valuated GR blocked stock. Khi câu hỏi là “vì sao sản xuất chưa dùng được hàng?”, cần đi tiếp vào stock type, quality status và warehouse process tương ứng. Một PO receipt đủ quantity chưa trả lời được câu hỏi khả dụng.

Ví dụ 103/105 này là nhánh minh họa riêng, không áp vào ca GR-based IV ở phần sau nếu controls không hỗ trợ tổ hợp ấy.

## 6. Completion indicators và giá trị kế toán

### 6.1. Delivery Completed không chứng minh nhận đủ số học

Với standard purchase order item, Delivery Completed biểu thị không còn kỳ vọng receipt; open PO quantity có thể trở về 0 dù giao thiếu. SAP cũng nêu vẫn có thể post receipt phần còn lại trong hành vi được mô tả, nên cờ này không phải một lệnh cấm tuyệt đối mọi GR. Nguồn: [SAP Help – Underdeliveries, Overdeliveries, and Final Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/af63bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Ví dụ:

~~~text
Ordered quantity = 100 EA
Net received quantity = 95 EA
Delivery Completed = X
Open quantity hiển thị theo trạng thái = 0
Khoảng thiếu theo số học = 5 EA
~~~

Kết luận phù hợp: item đang được coi là hoàn tất giao hàng, nhưng chỉ có 95 EA net receipt. Phải xác nhận 5 EA được chấp nhận không giao nữa, PO cần thay đổi hay indicator bị đặt sai.

Không kết luận “đã nhận 100 EA”. Cũng không tự bỏ cờ rồi yêu cầu supplier giao 5 EA nếu nhu cầu đã được đóng hợp lệ.

### 6.2. Final Invoice không thay việc đối chiếu GR/IR

Ở cách xử lý chung của standard item, Final Invoice cho biết không còn kỳ vọng invoice và liên quan giảm commitment; nó không ngăn mọi invoice bổ sung và không tự giải quyết chênh lệch GR/IR. Nguồn: [SAP Help – Final Invoice Indicator](https://help.sap.com/docs/BI_CONTENT_747/45e4eda3753c458ead20c81f77c55921/726f88537cb83d58e10000000a174cb4.html).

Ví dụ net GR 90 EA, net posted IR 80 EA, Final Invoice được đặt. Vẫn cần giải thích phần chênh 10 EA: invoice còn thiếu, receipt sai, thỏa thuận không còn invoice hay nguyên nhân khác. Đặt cờ không tạo invoice 10 EA.

Không mở rộng phát biểu này thành “Final Invoice không bao giờ ảnh hưởng GR/IR trong mọi luồng”. Classic external services có cách xử lý riêng, gồm trường hợp Final Invoice đi kèm GR/IR Clearing indicator. Khi gặp service PO, phải xác nhận service-based IV và cơ chế clearing thực tế. Nguồn: [SAP Help – Partial Invoices for Service Purchase Orders](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/e96eb6531de6b64ce10000000a174cb4.html).

### 6.3. Quantity khớp chưa chắc value hoặc GR/IR đã khớp

Cùng 100 EA nhưng value có thể khác do:

- Price tại receipt và invoice khác nhau.
- Price unit hoặc UoM conversion.
- Exchange rate và currency type.
- Planned/unplanned delivery costs.
- Subsequent debit/credit.
- Material price control và account determination.
- Non-valuated receipt hoặc nhánh account assignment.
- Correction/clearing đã xảy ra ở thời điểm khác.

Do đó cần hai bảng:

~~~text
Bảng logistics: quantity, UoM, receipt/invoice assignment, trạng thái

Bảng kế toán: accounting document, account, debit/credit,
currency, amount, reference và clearing status
~~~

Đừng lấy “tổng amount GR trong history trừ tổng amount IR trong history” làm số dư FI chính thức mà chưa xác định scope. Các dòng có thể gồm value categories/currencies khác nhau; một phần chênh được post vào stock, expense hoặc price difference thay vì GR/IR.

### 6.4. Mô hình bút toán dùng để dự đoán, không thay bằng chứng

Với **valuated stock receipt**, cùng giá, cùng currency, không thuế/phụ phí/FX và chưa có correction khác, mô hình đơn giản là:

~~~text
Khi receipt:
Dr Inventory
    Cr GR/IR

Khi invoice:
Dr GR/IR
    Cr Supplier payable
~~~

Mô hình giúp đặt câu hỏi: đã có GR nhưng chưa có IR thì có thể còn credit GR/IR. Tuy nhiên, bài thực tế phải mở journal/accounting lines để xác nhận tài khoản, số tiền và chiều tác động.

Receipt non-valuated hoặc loại mua khác không được ép theo mô hình này. Một material document cũng không luôn chứng minh có journal entry cùng giá trị tại bước GR.

### 6.5. Ví dụ value-only sau khi đã invoice đủ

Ca độc lập với các ca khác:

~~~text
PO/GR/posted invoice: 100 EA × 100.000 VND = 10.000.000 VND
Sau đó có subsequent debit: +200.000 VND
Material dùng standard price
Quantity dùng trong subsequent debit không vượt delivered quantity
~~~

Net invoiced quantity vẫn là 100 EA. Không kết luận GR/IR còn debit 200.000 VND từ chênh tổng value trong history. SAP mô tả phân bổ subsequent debit/credit phụ thuộc quantity đã giao và price control; trong nhánh standard price được mô tả, value có thể vào price difference account. Nguồn: [SAP Help – Posting Subsequent Debits/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html).

Bước tiếp theo là mở accounting document của adjustment, đọc account/amount/reference, rồi đối chiếu supplier payable. Chỉ điều tra receipt/invoice quantity nếu có bằng chứng quantity sai; không tạo thêm receipt cho adjustment giá.


## 7. Chọn bước kế tiếp theo bằng chứng

### 7.1. Quy trình điều tra sáu bước

**Bước 1 — Xác định luồng mong đợi.** Đọc item category, GR/IR controls, account assignment, GR-based IV, service/special process và current quantity. Xác định một receipt hay invoice có thực sự được kỳ vọng trong luồng đó không.

**Bước 2 — Chụp trạng thái quan sát.** Ghi thời điểm, bộ lọc, history rows và chứng từ gốc. Tách posted, parked, cancelled và blocked. Không thay đổi dữ liệu trong lúc đang lập snapshot.

**Bước 3 — Tính quantity ròng và ghép reference.** Chuẩn hóa UoM; ghép reversal với gốc; gom GR-based IV theo receipt. Giữ các adjustment value-only riêng.

**Bước 4 — Đối chiếu thực tế nghiệp vụ.** Hỏi bằng chứng nào cho biết hàng đã đến, dịch vụ đã được nghiệm thu, hàng đã trả, invoice supplier đã nhận hay supplier còn phải giao. Khoảng chênh trên màn hình chỉ là dấu hiệu cần giải thích.

**Bước 5 — Mở kế toán khi kết luận liên quan value/payment.** Xem journal lines, supplier items và clearing theo đúng câu hỏi. Xác định chênh quantity, price, currency hoặc delivery costs trước khi chọn cách xử lý.

**Bước 6 — Ghi một bước tiếp theo có điều kiện.** Nêu chứng từ sẽ được tiếp tục kiểm tra, người phụ trách, bằng chứng còn thiếu và expected result. Sau thao tác được phép, chụp lại snapshot mới để biết kết quả thật.

Không cần đi đến thao tác post ở mọi cuộc điều tra. Nếu thiếu bằng chứng hàng đến, đầu ra đúng có thể là “kho xác nhận tình trạng giao hàng trước khi quyết định GR”.

### 7.2. Ma trận quyết định

| Quan sát sau khi kiểm tra scope | Cần xác minh | Bước tiếp theo phù hợp |
|---|---|---|
| Không thấy GR, supplier nói đã giao | Chứng từ giao nhận, plant/item, movement đã post ở nơi khác chưa | Kho đối chiếu nhận thực tế và tìm material document |
| Chưa có GR, hàng chưa tới | Schedule, confirmation, inbound/delivery nếu có | Theo dõi giao hàng; chưa có cơ sở post GR |
| Có GR nhưng bị reverse toàn bộ | Lý do reverse, receipt đúng thay thế đã có chưa | Tìm correction hợp lệ; nếu chưa có thì xử lý theo thực tế |
| GR nhiều hơn posted IR | Parked/held invoice, invoice chưa nhận, return và assignment | Tiếp tục invoice có sẵn hoặc xác nhận invoice còn thiếu |
| Posted IR nhiều hơn GR | Hàng đã nhận chưa post, invoice quantity, credit/return, IR-first control | Xác định nguyên nhân trước khi sửa GR hay invoice |
| Có posted invoice bị block | Blocking reason, mức invoice/item, workflow và điều kiện release | Xử lý block của chính invoice đó |
| Quantity khớp, value lệch | Price, price unit, FX, costs, value-only adjustment và FI lines | Phân loại chênh giá trị, không tạo quantity chứng từ để bù |
| Delivery Completed nhưng receipt thiếu | Quyết định chấp nhận giao thiếu, change history/tolerance | Xác nhận trạng thái đóng hoặc yêu cầu sửa theo thẩm quyền |
| Service entry đang In Approval | Đúng SES/workflow, chưa có receipt tự sinh hay integration chậm | Tiếp tục phê duyệt/chỉnh SES đã có |
| Hub không thấy follow-on nhưng connected system có | System ID, extraction time, reference và lỗi đồng bộ | Đối chiếu đồng bộ, tránh post lại tại source |
| Net quantity/value đã phù hợp, payment chưa rõ | FI supplier item, clearing/payment evidence | Bàn giao FI kiểm tra thanh toán |

Các dòng là định hướng điều tra. Chúng không thay authorization, release strategy hay quy trình correction của đơn vị.

### 7.3. Sơ đồ chống tạo trùng chứng từ

~~~mermaid
flowchart TD
    A["Chọn đúng PO item và thời điểm"] --> B["Xác định luồng và chứng từ được kỳ vọng"]
    B --> C{"Đã có chứng từ liên quan?"}
    C -->|"Có"| D["Mở bản gốc: trạng thái, reference, reversal"]
    D --> E{"Chưa post hoặc đang chờ xử lý?"}
    E -->|"Có"| F["Tiếp tục chứng từ đã có theo điều kiện"]
    E -->|"Không"| G["Tính tác động ròng và đối chiếu bước còn lại"]
    C -->|"Chưa tìm thấy"| H["Kiểm tra filter, hệ nguồn và bằng chứng thực tế"]
    H --> I{"Đã đủ cơ sở cho bước mới?"}
    I -->|"Chưa"| J["Ghi vấn đề, chủ xử lý và bằng chứng cần bổ sung"]
    I -->|"Đủ"| K["Thực hiện bước phù hợp theo quyền và quy trình"]
    F --> L["Đọc lại history và follow-on sau xử lý"]
    G --> J
    K --> L
~~~

Câu hỏi “đã có chứng từ chưa?” phải bao gồm chứng từ chưa post ở nơi có thể tra cứu. Chỉ nhìn posted history không đủ để loại khả năng invoice đang parked.

### 7.4. Dùng đúng công cụ cho đúng câu hỏi

| Nhu cầu | Điểm bắt đầu có thể dùng | Giới hạn cần nhớ |
|---|---|---|
| Xem PO và item history | Display Purchase Order/Advanced hoặc màn hình tương đương trong edition | Kiểm tra layout, item và drill-down |
| Tìm item cần theo dõi giao/invoice | Monitor Purchase Order Items, nếu có trong release | Không mặc định bao phủ mọi item category |
| Xác nhận receipt/cancellation | Material document và logistics document flow | Receipt history không thay stock/quality status |
| Kiểm tra invoice chưa post hoặc posted/block | Invoice display, overview/worklist phù hợp | Một worklist có thể chỉ hiển thị phạm vi người dùng hoặc filter |
| Điều tra số dư GR/IR | Reconcile GR/IR Accounts cùng FI open items | Cần đúng release, scope và account configuration |
| Xác nhận paid/cleared | Supplier item và accounting/payment documents | Không dựa vào PO quantity status |

SAP mô tả Monitor Purchase Order Items (F2358) hỗ trợ lọc và mở thông tin ở item; tài liệu được dẫn nêu item category Service không nằm trong danh sách app. Delivery forecast cũng là dự báo, không phải receipt thực tế. Nguồn: [SAP Help – Monitor Purchase Order Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/e069cb1c9d624a4aad48631d9920a024.html?locale=en-US&q=Purchase+order&state=PRODUCTION&version=2025.002).

Monitor GR/IR Account Reconciliation (F3303) cung cấp KPI purchasing items/FI open items và điều hướng phân tích. Một KPI tổng theo currency không thay việc đọc item đang có lỗi. Nguồn: [SAP Help – Monitor GR/IR Account Reconciliation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/8700d78b2faf49f6aff17857bd674f27.html).

Reconcile GR/IR Accounts (F3302) cho phép xem Purchasing cạnh FI, history, open items và processing log; có thể ghi status, root cause và processor. Tài liệu được dẫn có giới hạn không hỗ trợ scheduling agreements. Nguồn: [SAP Help – Reconcile GR/IR Accounts](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/17f3a45189524e78b4a80bf51ff2b741.html).

Trong bài này dùng các khả năng trên để điều tra và bàn giao. Không chọn write-off chỉ vì một khoản đã lâu ngày hoặc để dashboard hết cảnh báo; trước hết phải biết nguyên nhân và chứng từ hợp lệ.

## 8. Ca chính: receipt đã sửa, hàng trả và invoice parked

### 8.1. Dữ kiện và giả định

Ca giả định **MM-HIS-A** tại một hệ SAP S/4HANA có chức năng hiển thị PO, material document và supplier invoice tương ứng. Không khẳng định đã mở một tenant thực.

| Thuộc tính | Giá trị giả định |
|---|---|
| PO/item | 4500098100 / 10 |
| Supplier | SUP-HIS-01 |
| Company code / plant | C100 / P100 |
| Material | MAT-HIS-01, standard stock item |
| Ordered quantity | 100 EA |
| Order/base/price UoM | Cùng EA; price unit 1 EA |
| Net unit price | 100.000 VND/EA |
| Ordered goods value | 10.000.000 VND |
| GR / IR expected | Có / có |
| GR-based IV | Có |
| Receipt valuation | Valuated GR |
| Delivery Completed / Final Invoice | Chưa đặt ở đầu ca |
| Tax, freight, FX, rounding | Bỏ qua trong mô hình tính |
| Replacement | Supplier còn phải giao phần thiếu; chưa chấp nhận đóng thiếu |

G1, I1, G2, R2, G3, T3, P1 là alias học tập của các chứng từ, không phải số SAP thực tế. Khi làm trên hệ thống phải lưu số/năm/item đầy đủ.

### 8.2. Snapshot A mô phỏng tại 17:00 ngày 10/09/2026

Cột dấu đã được chuẩn hóa theo quy ước phân tích; amount trong bảng là goods value của mô hình, không gồm thuế.

| Thứ tự | Alias | Sự kiện/trạng thái | Quantity tác động | Value tác động | Reference |
|---:|---|---|---:|---:|---|
| 1 | G1 | Posted GR | +60 EA | +6.000.000 | PO/item 10 |
| 2 | I1 | Posted invoice | +60 EA IR | +6.000.000 IR | G1 |
| 3 | G2 | Posted GR | +40 EA | +4.000.000 | PO/item 10 |
| 4 | R2 | Reversal của G2 | −40 EA | −4.000.000 | G2 bị hủy toàn bộ |
| 5 | G3 | Posted GR đúng thay thế | +35 EA | +3.500.000 | PO/item 10 |
| 6 | T3 | Return delivery | −5 EA | −500.000 | Hàng thuộc G3 |
| 7 | P1 | Parked invoice, chưa post | 30 EA tham chiếu | 3.000.000 tham chiếu | Dự kiến cho net G3 |

Dữ kiện bổ sung của ca:

- G2 là posting sai và R2 hủy toàn bộ; không còn receipt hiệu lực từ cặp đó.
- T3 là 5 EA đã trả supplier; supplier có trách nhiệm bù trong phần giao còn lại.
- I1 chưa bị cancellation.
- P1 đang parked, chưa có posted accounting document của invoice.
- Chưa có invoice/credit khác trong scope.
- Chưa đặt completion indicators; ordered quantity vẫn 100 EA.
- Không có hệ khác hoặc năm chứng từ khác chứa follow-on bị bỏ sót trong dữ kiện đề.

### 8.3. Tính quantity tại snapshot A

~~~text
Net GR
= 60 + 40 − 40 + 35 − 5
= 90 EA

Net posted IR
= 60 EA

Đã nhận nhưng chưa posted-invoiced
= 90 − 60
= 30 EA

Khoảng thiếu giao hàng theo số học
= 100 − 90
= 10 EA
~~~

P1 không được cộng vào net posted IR. Nó được giữ ở cột “chứng từ đã có, chờ xử lý”:

~~~text
Posted IR: 60 EA
Parked invoice tham chiếu: 30 EA
Không viết: posted IR = 90 EA tại snapshot A
~~~

Đối chiếu theo GR-based IV:

| Nhóm receipt | Net receipt còn hiệu lực | Posted IR | Chưa posted-invoiced | Chứng từ đang có |
|---|---:|---:|---:|---|
| G1 | 60 EA | 60 EA | 0 EA | I1 |
| G2/R2 | 0 EA | 0 EA | 0 EA | Cặp đã hủy |
| G3/T3 | 30 EA | 0 EA | 30 EA | P1 parked |
| Tổng | 90 EA | 60 EA | 30 EA | P1 cần kiểm tra |

### 8.4. Expected và observed phải tách biệt

Trong mô hình cùng giá/currency, GR goods value ròng là 9.000.000 VND; posted invoice goods value là 6.000.000 VND. **Expected** theo mô hình bút toán đơn giản là GR/IR credit 3.000.000 VND.

Đó chưa phải số dư FI đã quan sát. Bảng kết luận nên ghi:

| Hạng mục | Expected từ mô hình | Observed trong dữ kiện |
|---|---|---|
| Net GR | 90 EA | Các dòng receipt/return/reversal mô phỏng cho phép tính 90 EA |
| Posted IR | 60 EA | I1 posted; P1 chưa post |
| Chưa posted-invoiced | 30 EA | Nhóm G3/T3 có P1 parked |
| GR/IR | Credit 3.000.000 VND nếu không có posting khác | Chưa có FI lines thực để xác nhận |
| Payment của I1 | Không suy từ PO history | Chưa được cung cấp |

Không ghi “đã kiểm tra GR/IR trên hệ thống và khớp 3 triệu”. Chỉ có phép dự đoán trên dữ kiện mô phỏng.

### 8.5. Bước kế tiếp tại snapshot A

Ưu tiên mở **P1 đã có**:

1. Xác nhận supplier invoice reference, company code, PO/item và duplicate check.
2. Xác nhận quantity 30 EA ứng với net receipt G3/T3, không phải G2 đã hủy.
3. Kiểm tra price, currency, tax thực tế và các điều kiện invoice ngoài mô hình.
4. Hoàn tất chính P1 theo workflow/quyền nếu đủ điều kiện.
5. Đọc lại invoice status, accounting document và history sau xử lý.

Song song, Purchasing theo dõi 10 EA còn thiếu với supplier. “30 EA chưa invoice” và “10 EA chưa giao” là hai công việc khác nhau, không dùng một invoice 40 EA để thay cả hai.

Không tạo invoice mới 30 EA trong khi P1 vẫn tồn tại mà chưa được giải quyết. Nếu P1 sai, phải xác định cách sửa/loại bỏ theo trạng thái và quyền của chứng từ đó, rồi mới đánh giá có cần bản khác.

### 8.6. Snapshot B: cùng invoice được post nhưng bị payment block

Giả định sau khi kiểm tra, nội dung P1 được post thành invoice I2 cho 30 EA, 3.000.000 VND. Mối liên hệ P1–I2 được ghi rõ; parked content và posted invoice là một tiến trình xử lý, không phải hai invoice độc lập.

Ca quy định I2 có **manual payment block**. Quantity/price trong dữ kiện đã khớp; không tự bịa thêm lỗi quantity/price để giải thích block.

~~~text
Net GR = 90 EA
Net posted IR = I1 60 + I2 30 = 90 EA
Chênh receipt − posted IR = 0 EA
Khoảng thiếu giao hàng = 10 EA
~~~

Expected GR/IR theo mô hình bằng 0; muốn xác nhận thực tế vẫn phải xem FI. Trạng thái posted + blocked không biến I2 thành “invoice còn thiếu”.

Bước tiếp theo:

- Xác định người đặt block, lý do và điều kiện release của I2.
- Bàn giao xử lý chính block đó theo quy trình.
- Tiếp tục theo dõi 10 EA supplier còn phải giao.
- Không post invoice 30 EA lần nữa.
- Không báo PO đã paid hoặc đủ hàng chỉ vì receipt/invoice hiện tại bằng nhau.

### 8.7. Nhận phần còn lại

Giả định supplier giao tiếp 10 EA; kho xác nhận và post G4 đúng. Sau đó invoice I3 cho 10 EA được kiểm tra và post theo GR-based IV.

~~~text
Net GR mới = 90 + 10 = 100 EA
Net posted IR mới = 90 + 10 = 100 EA
Goods value ròng theo mô hình: 10.000.000 VND mỗi phía
Khoảng thiếu giao hàng theo số học = 0 EA
~~~

Kết luận phù hợp là quantity receipt/invoice của ca đã đối chiếu đủ theo dữ kiện mới. Payment block của I2 và thanh toán supplier vẫn phải được xác nhận ở luồng FI; G4/I3 không tự giải phóng block cũ.

Nếu G4 chỉ là inbound delivery hoặc supplier confirmation mà chưa có receipt thực, không được dùng nó để tăng net GR.


## 9. Dịch vụ: đọc nghiệm thu trước khi tìm receipt còn thiếu

### 9.1. Service entry không đồng nghĩa đã được chấp nhận

Với Lean Services trong luồng dùng service entry sheet (SES), cần phân biệt SES đã nhập, đang In Approval và đã Approved. SAP mô tả khi SES được phê duyệt thì hệ thống tạo goods receipt document và có thể tiếp tục invoice. Nguồn: [SAP Help – Approval Process of Service Entry Sheets](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/ddb5845dfd6744ffbfada3470be8e36d.html?version=2023.latest).

Vì vậy “đã nhập SES” chưa đủ để nói receipt/nghiệm thu đã hoàn tất. Khi chưa thấy GR, kiểm tra:

- SES có tham chiếu đúng PO/item và service line không?
- Trạng thái hiện tại là gì?
- SES đã được gửi approval hay vẫn đang sửa?
- Có approval/rejection/withdrawal hoặc lỗi follow-on không?
- Có GR tự sinh nhưng bộ lọc hoặc quyền đang che không?
- Đang xem Classic Services hay Lean Services, edition/release nào?

Không mặc định Classic SES, Lean SES và mọi service item dùng cùng màn hình hoặc cơ chế quantity/value. Với limit item, có thể cần đối chiếu giá trị thực hiện và giới hạn thay vì áp nguyên công thức ordered quantity của stock material.

### 9.2. Ca dịch vụ độc lập MM-HIS-S

Dữ kiện giả định:

~~~text
PO/item: 4500098200 / 20
Dịch vụ: 20 H
Giá: 500.000 VND/H
Giá trị đặt: 10.000.000 VND
Luồng đã chọn: Lean Services có SES và approval
Không thuế/phụ phí; chưa đặt Final Entry/Delivery Completed
Không có reversal hoặc service entry khác
~~~

Snapshot S1:

| Đối tượng | Dữ kiện quan sát mô phỏng |
|---|---|
| SES-S1 | 12 H, 6.000.000 VND, In Approval |
| GR liên quan | Chưa có theo dữ kiện đề |
| Posted invoice | Chưa có |

Bước tiếp theo là làm rõ/hoàn tất approval của SES-S1 theo quyền, không tạo SES khác cho cùng 12 H và không tự post GR độc lập để “lấp history”.

Snapshot S2, giả định approval đã hoàn tất hợp lệ:

| Đối tượng | Dữ kiện quan sát mô phỏng |
|---|---|
| SES-S1 | Approved, 12 H |
| GR-S1 | Hệ thống tạo cho 12 H theo SES-S1 |
| Invoice-S1 | Đã post 8 H, 4.000.000 VND cho phần đã nghiệm thu |

Đối chiếu:

~~~text
Dịch vụ đã được chấp nhận theo SES/GR: 12 H
Đã posted invoice: 8 H
Đã chấp nhận nhưng chưa posted-invoiced: 4 H = 2.000.000 VND
Phần order chưa được chấp nhận: 20 − 12 = 8 H
~~~

Không cộng SES 12 H + GR 12 H thành 24 H. Hai chứng từ biểu đạt các bước liên kết của cùng dịch vụ trong luồng được chọn.

Bước tiếp theo gồm tìm invoice/parked invoice cho 4 H đã nghiệm thu và theo dõi thực hiện/nghiệm thu 8 H còn lại. Không invoice 12 H lần nữa nếu 8 H đã có posted invoice hợp lệ.

### 9.3. Dùng process flow để kiểm tra liên kết

Manage Service Entry Sheets – Lean Services hỗ trợ xem preceding/follow-on documents của SES item. Final Entry của SES cũng cần đọc theo tác động lên Delivery Completed sau approval trong phạm vi chức năng được tài liệu mô tả. Nguồn: [SAP Help – Manage Service Entry Sheets – Lean Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/4ac8acf820ad41a8a5841420085ba68d.html).

Nếu service entry bị reject, nhiệm vụ trước mắt là xem decision note và sửa SES theo quy trình. Không gọi invoice missing là nguyên nhân gốc khi nghiệm thu còn chưa được chấp nhận.

Nếu SES/GR bị reverse sau invoice, phải mở cả invoice và accounting follow-on trước khi chọn cách correction. Không chỉ reverse thêm một dòng để quantity bằng nhau.

## 10. Những luồng làm thay đổi “chứng từ kế tiếp”

### 10.1. Subcontracting

PO receipt của thành phẩm và chuyển linh kiện cho subcontractor là những nghiệp vụ liên quan nhưng không thể suy đầy đủ từ một subtotal.

SAP Learning nêu provision of components dù tham chiếu PO không cập nhật vào PO history, vì stock vật tư cấp cho supplier không được quản lý theo từng PO. Nguồn: [SAP Learning – Performing the Process of Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting).

Vì vậy không thấy dòng cấp linh kiện trong PO history chưa chứng minh chưa cấp. Cần đối chiếu stock vật tư ở subcontractor, material documents, component consumption và adjustment tương ứng.

Câu hỏi điều tra nên cụ thể:

~~~text
Thiếu receipt của thành phẩm?
Thiếu cấp component thực tế?
Component đã cấp nhưng chưa được phản ánh ở stock view?
Consumption/adjustment có đúng với receipt không?
~~~

Không lấy quantity component cộng với quantity thành phẩm. Hai loại vật tư và UoM có thể khác nhau; phải dùng bộ khóa material/component và quan hệ nghiệp vụ phù hợp.

### 10.2. Consignment

Với supplier consignment, không áp máy móc chuỗi “receipt vào consignment stock → supplier gửi normal PO invoice cho đúng receipt đó”. SAP mô tả settlement đối với withdrawal/return thuộc consignment thay cho việc chờ invoice từ supplier theo luồng thông thường. Nguồn: [SAP S/4HANA 2025 – Feature Scope Description, Consignment and Pipeline Settlement](https://help.sap.com/doc/e2048712f0ab45e791e6d15ba5e20c68/2025/en-US/FSD_OP2025_latest.pdf#page=170).

Khi PO history có receipt nhưng chưa thấy normal IR, trước hết kiểm tra item category, consignment stock, withdrawal và settlement evidence. Nếu chưa có withdrawal thì kết luận “AP quên invoice toàn bộ hàng đã nhận” có thể sai.

Nếu đã có settlement, theo link tới chứng từ settlement/accounting phù hợp; không tạo thêm một normal invoice chỉ vì subtotal PO history khác standard stock case.

### 10.3. Stock transport order

STO có nhiều biến thể: không delivery, có delivery, có billing/invoice. SAP phân biệt các chuỗi này; không phải STO nào cũng có invoice receipt. Nguồn: [SAP Help – Stock Transfer Using a Stock Transport Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html).

Ở nhánh hai bước, cần xác định:

- Goods issue ở supplying plant đã post chưa?
- Hàng đang ở stock in transit bao nhiêu?
- Receiving plant đã post GR bao nhiêu?
- Có delivery/billing/intercompany invoice được kỳ vọng trong biến thể này không?

Ví dụ GI 50 EA, GR 30 EA có thể dẫn đến câu hỏi 20 EA đang transit hoặc receipt chưa hoàn tất. Không suy “cần supplier invoice 20 EA” nếu nhánh STO không dùng invoice ấy.

Một delivery được tạo nhưng chưa GI không đồng nghĩa hàng đã rời supplying plant. Một GI đã post cũng chưa chứng minh receiving plant đã nhận.

### 10.4. Non-valuated GR và account assignment

Khi GR non-valuated, quantity receipt và thời điểm ghi nhận value có thể khác ca stock có valuated GR. Cần đối chiếu chỉ báo trong PO cùng account assignment; đừng dùng mô hình Dr Inventory/Cr GR/IR cho mọi item.

SAP cho phép chọn non-valuated GR cho một số PO có account assignment, gồm multiple account assignment theo các điều kiện tương ứng. Nguồn: [SAP Help – Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html).

Nếu mục tiêu là xác nhận cost center, internal order, project hoặc asset đã nhận đúng cost, cần đọc account assignment và accounting lines liên quan. Cùng một PO number không chứng minh chi phí đã vào đúng CO object/asset.

Khi quy trình cho phép invoice trước GR, net IR lớn hơn net GR có thể là trạng thái đang chờ receipt theo kế hoạch. Tuy nhiên vẫn cần xác nhận invoice hợp lệ và việc nhận hàng thực tế; “luồng cho phép” không chứng minh mọi invoice vượt receipt đều đúng.

### 10.5. Central Purchasing và dữ liệu đồng bộ

Trong Central Purchasing, SAP mô tả thông tin GR/IR được extract cùng PO, còn follow-on documents được post ở connected systems. Nguồn: [SAP Help – Central Purchasing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/aebe72c11c34491aa9e2ccb8267807a5.html?locale=en-US&state=PRODUCTION&version=2025.002).

Nếu hub nói chưa có invoice nhưng người dùng backend cung cấp invoice posted:

1. Xác nhận cùng source system, PO/item và invoice.
2. Xem trạng thái/chứng từ gốc tại connected system.
3. Ghi thời điểm extraction/cập nhật ở hub.
4. Xác định dữ liệu chưa import, lỗi mapping hay chỉ khác filter.
5. Chuyển vấn đề đồng bộ cho đúng nhóm nếu source document hợp lệ.

Không post lại invoice ở connected system để làm hub cập nhật nhanh hơn. Dữ liệu hiển thị chậm và thiếu nghiệp vụ thực tế là hai loại vấn đề có cách xử lý khác nhau.

## 11. Ghi bằng chứng và bàn giao để người sau tiếp tục được

### 11.1. Mẫu kết luận cho một PO item

~~~text
PO/item:
System/client hoặc tenant:
Edition/release:
As-of và bộ lọc:

Luồng/control được xác nhận:
Ordered quantity/UoM và current price:
Completion/final indicators:

History:
- Receipt gốc và receipt còn hiệu lực:
- Reversal/return và reference:
- Posted invoice/cancellation/credit:
- Subsequent debit/credit:
- Parked/held:
- SES/process flow nếu có:

Đối chiếu:
- Net GR:
- Net posted IR:
- Khoảng chênh và UoM:
- Assignment theo receipt:
- Value/currency/account scope:
- FI evidence đã xem hoặc chưa xem:

Kết luận được chứng minh:
Điểm chưa đủ bằng chứng:
Bước kế tiếp:
Owner dự kiến:
Điều kiện trước khi xử lý:
Expected result:
Observed result sau xử lý:
~~~

Ghi số chứng từ chính xác ở nơi được phép lưu trữ. Không sao chép thông tin supplier nhạy cảm vào kênh không phù hợp; một báo cáo nội bộ thường chỉ cần bộ khóa và dữ kiện giúp tái hiện.

### 11.2. Ví dụ bàn giao từ snapshot A

~~~text
PO 4500098100 / item 10, snapshot mô phỏng 10/09/2026 17:00.
Standard stock item, ordered 100 EA, GR-based IV.

Net GR 90 EA:
G1 60; G2/R2 net 0; G3/T3 net 30.

Posted IR 60 EA từ I1.
P1 parked 30 EA cho nhóm G3/T3, chưa được tính là posted IR.
Chênh receipt − posted IR 30 EA.
Khoảng thiếu giao hàng theo số học 10 EA, chưa đặt Delivery Completed.

Bước kế tiếp:
AP kiểm tra và hoàn tất P1 nếu đủ điều kiện, xác nhận GR assignment;
Purchasing theo dõi 10 EA supplier còn phải giao.

Expected GR/IR theo mô hình cùng giá: credit 3.000.000 VND.
Chưa có FI lines quan sát nên chưa xác nhận số dư thực tế.
Chưa kết luận payment.
~~~

Mẫu này phân biệt việc AP cần xử lý với việc Purchasing cần theo dõi. Câu “PO còn thiếu 40 EA” sẽ sai vì gộp 30 EA chưa invoice với 10 EA chưa giao.

### 11.3. Đầu ra đủ để review

Một kết luận tốt cho phép đồng nghiệp:

- Mở lại đúng PO item và các chứng từ liên quan.
- Tái hiện net quantity từ các dòng còn hiệu lực.
- Biết một con số là observed hay expected.
- Thấy rõ parked/blocked/reversed đã được xử lý trong phép tính thế nào.
- Hiểu vì sao chọn bước tiếp theo.
- Biết phải kiểm tra gì sau thao tác.

Không cần kèm toàn bộ ảnh màn hình nếu một bảng khóa chứng từ và giải thích đủ rõ. Nhưng nếu lý do phụ thuộc filter/status đặc biệt, phải lưu được bằng chứng về điều kiện xem đó.


## 12. Bài tự thực hành

Các ca trong phần này độc lập với MM-HIS-A và MM-HIS-S. Không cộng quantity hoặc value giữa các ca.

### 12.1. Đề A — Khác order unit và price unit

Ca giả định **MM-HIS-U**:

| Thuộc tính | Dữ kiện |
|---|---|
| PO/item | 4500098300 / 10 |
| Loại mua | Standard stock, valuated receipt |
| Ordered quantity | 200 KG |
| Order/base unit | KG |
| Price unit | BAG |
| Conversion | 1 BAG = 25 KG, dùng cố định trong ca |
| Price | 1.000.000 VND/BAG |
| GR-based IV | Có |
| Completion/final indicators | Chưa đặt tại snapshot U1 |
| Currency | VND, không thuế/freight/FX/rounding |
| Physical return | Supplier còn phải giao bù; chưa chấp nhận đóng thiếu |

Snapshot U1 mô phỏng:

| Alias | Sự kiện | Quantity | Reference/trạng thái |
|---|---|---:|---|
| UG1 | GR | +150 KG | Còn hiệu lực |
| UI1 | Invoice | 150 KG | Posted, gắn UG1 |
| UG2 | GR | +50 KG | Sau đó bị hủy toàn bộ |
| UR2 | GR reversal | −50 KG | Hủy UG2 |
| UG3 | GR | +40 KG | Receipt đúng thay thế |
| UT3 | Return | −10 KG | Trả từ UG3 |
| UP1 | Invoice | 30 KG | Parked, chưa post, dự kiến cho net UG3 |

Không có chứng từ khác trong scope.

Yêu cầu:

1. Tính ordered goods value và giá quy đổi cho 1 KG.
2. Tính net GR bằng KG và BAG.
3. Tính net posted IR, phần đã nhận chưa posted-invoiced và khoảng thiếu giao hàng.
4. Tính goods value của phần chưa posted-invoiced trong mô hình cùng giá.
5. Nêu bước tiếp theo giúp tránh invoice trùng.
6. Nêu bằng chứng còn thiếu để xác nhận số dư GR/IR thực tế và payment.

Snapshot U2 độc lập về thời điểm nhưng là diễn biến tiếp của U1: người có thẩm quyền chấp nhận không nhận thêm 20 KG và đặt Delivery Completed; không có GR/IR mới.

7. Net GR có tăng lên 200 KG không?
8. Nếu open delivery quantity hiển thị 0, điều đó có mâu thuẫn với net GR 180 KG không?
9. Cần ghi gì để người sau hiểu vì sao không theo dõi giao thêm?

### 12.2. Đề B — Tổng khớp nhưng nhóm receipt lệch

Một item khác dùng GR-based IV có:

| Receipt group | Net GR | Posted IR gắn nhóm |
|---|---:|---:|
| BG1 | 70 EA | 80 EA |
| BG2 | 30 EA | 20 EA |

Không có parked invoice theo dữ kiện đề.

Yêu cầu:

1. Tính tổng net GR và posted IR.
2. Có đủ cơ sở kết luận toàn bộ assignment đúng không?
3. Cần mở những chứng từ/reference nào trước khi correction?
4. Có nên tạo thêm invoice 10 EA cho BG2 ngay để làm nhóm đó khớp không?

### 12.3. Đề C — Trạng thái và bước tiếp theo

Mỗi dòng là một tình huống độc lập:

| Tình huống | Dữ kiện |
|---|---|
| C1 | Invoice 25 EA đã post, accounting document có, đang manual payment block |
| C2 | Invoice 25 EA mới parked, chưa có accounting posting |
| C3 | Receipt 25 EA có chứng từ gốc và cancellation 25 EA, chưa có receipt thay thế |
| C4 | Lean SES 25 H đang In Approval, chưa có GR theo dữ kiện |
| C5 | Invoice 100 EA đã post; subsequent credit tham chiếu 100 EA giảm 300.000 VND |
| C6 | Central hub chưa thấy IR; connected system có invoice posted đúng PO/item |

Với mỗi tình huống, viết:

~~~text
Điều đã được chứng minh:
Điều chưa được chứng minh:
Bước kiểm tra kế tiếp:
Một hành động tạo trùng hoặc kết luận sai cần tránh:
~~~

Tự làm trước khi đọc phần đối chiếu dưới đây.

## 13. Kết quả để tự đối chiếu

### 13.1. Đề A

Giá quy đổi:

~~~text
1.000.000 VND / 25 KG = 40.000 VND/KG
200 KG = 8 BAG
Ordered goods value = 8 × 1.000.000 = 8.000.000 VND
~~~

Quantity tại U1:

~~~text
Net GR = 150 + 50 − 50 + 40 − 10 = 180 KG
180 KG / 25 = 7,2 BAG

Net posted IR = 150 KG = 6 BAG
Đã nhận nhưng chưa posted-invoiced = 180 − 150 = 30 KG = 1,2 BAG
Khoảng thiếu giao hàng = 200 − 180 = 20 KG = 0,8 BAG

Goods value của phần chưa posted-invoiced
= 30 × 40.000
= 1.200.000 VND
~~~

UP1 parked 30 KG được giữ riêng; không cộng vào posted IR. Bước tiếp theo là kiểm tra UP1 đúng supplier, PO/item, receipt assignment, price/conversion và các điều kiện invoice, rồi tiếp tục chính chứng từ đó nếu đủ điều kiện. Purchasing theo dõi 20 KG supplier còn phải giao theo dữ kiện U1.

Expected GR/IR ở mô hình cùng giá là credit 1.200.000 VND. Để xác nhận số dư thực cần journal/FI lines đúng account, currency, reference và clearing scope. Để xác nhận payment cần supplier item/clearing/payment evidence; quantity reconciliation không đủ.

Tại U2:

- Net GR vẫn 180 KG vì không có goods movement mới.
- Open delivery quantity 0 có thể phù hợp với Delivery Completed.
- Khoảng thiếu số học so với ordered quantity vẫn 20 KG.
- Cần lưu quyết định chấp nhận giao thiếu, người/thẩm quyền, thời điểm và indicator đã đặt; không ghi “đã nhận 200 KG”.

Không áp diễn biến U2 vào U1 ngược thời điểm. Tại snapshot trước khi được chấp nhận đóng thiếu, 20 KG vẫn cần được theo dõi theo giả định đề.

### 13.2. Đề B

~~~text
Tổng net GR = 70 + 30 = 100 EA
Tổng posted IR = 80 + 20 = 100 EA

BG1: GR − IR = −10 EA
BG2: GR − IR = +10 EA
~~~

Tổng bằng nhau chưa chứng minh assignment đúng. Cần xem invoice item/reference, receipt/delivery note gốc, quantity supplier thực invoiced, cancellation/return và UoM trước khi chọn cách sửa.

Không tạo invoice 10 EA cho BG2 ngay: có thể chỉ đang có assignment sai hoặc invoice đã bao gồm lượng đó ở BG1. Invoice mới sẽ làm tổng posted IR thành 110 EA nếu không có correction hợp lệ khác.

Kết luận cần giới hạn: “tổng item quantity khớp, nhưng phân bổ theo receipt group cần làm rõ”, không ghi “toàn bộ PO đã hoàn tất”.

### 13.3. Đề C

| Tình huống | Kết luận và bước kiểm tra |
|---|---|
| C1 | Invoice đã post; kiểm tra lý do/điều kiện release của block trên chính invoice đó. Chưa có bằng chứng paid. Không tạo invoice mới 25 EA |
| C2 | Invoice chưa post; mở và hoàn tất parked document theo điều kiện. Không tính 25 EA vào net posted IR và không tạo duplicate |
| C3 | Net của cặp receipt/cancellation bằng 0; kiểm tra lý do hủy và bằng chứng nhận thực tế. Không kết luận đã nhận hiệu lực 25 EA |
| C4 | SES đang chờ approval theo luồng; kiểm tra workflow/SES đã có. Không nhân đôi SES hoặc post GR độc lập để lấp khoảng thiếu |
| C5 | Subsequent credit chỉ giảm value; net invoiced quantity của invoice gốc vẫn 100 EA nếu không có nghiệp vụ quantity khác. Kiểm tra accounting impact, không trừ 100 EA |
| C6 | Source đã có invoice posted theo dữ kiện; xác nhận khóa hệ thống/chứng từ và extraction status. Không post lại invoice chỉ để hub hiển thị |

### 13.4. Các câu tự kiểm tra trước khi kết thúc điều tra

- Tôi đã đọc đúng item, system và snapshot chưa?
- Tôi có đang nhầm history transaction với change log hoặc confirmation không?
- Dấu quantity do tôi phân loại theo bản chất nghiệp vụ hay chỉ chép dấu hiển thị?
- Reversal/return đã ghép đúng chứng từ gốc chưa?
- Parked và posted của cùng invoice có bị đếm hai lần không?
- Subsequent debit/credit có bị cộng vào quantity không?
- GR-based IV đã kiểm tra từng nhóm receipt chưa?
- Open quantity 0 có đang do completion indicator không?
- Tôi đã tách hàng nhận, hàng sẵn dùng, invoice posted và payment chưa?
- Luồng service/special procurement có làm thay đổi chứng từ được kỳ vọng không?
- Số dư FI được quan sát thật hay chỉ là expected từ mô hình?
- Bước tiếp theo có chỉ rõ chứng từ, điều kiện và owner để tránh xử lý trùng không?

## 14. Thuật ngữ dùng trong bài

| Thuật ngữ | Nghĩa trong phạm vi bài |
|---|---|
| PO item | Dòng mua hàng là đơn vị đối chiếu chính |
| PO history | Lịch sử giao dịch liên quan PO item |
| GR | Goods receipt; cần đọc movement/status/stock/valuation theo luồng |
| IR | Invoice receipt; trong phép tính net IR của bài chỉ gồm posted quantity có hiệu lực |
| Net quantity | Quantity sau khi tính đúng chiều tác động của các chứng từ |
| Reversal/cancellation | Đảo chứng từ gốc theo reference và phạm vi được ghi |
| Return | Trả hàng theo nghiệp vụ, cần làm rõ replacement/credit |
| Parked/held | Trạng thái chưa post tương ứng, theo dõi riêng |
| Payment block | Chặn thanh toán; có thể tồn tại trên invoice đã post |
| GR-based IV | Đối chiếu invoice theo từng receipt/delivery |
| Subsequent debit/credit | Điều chỉnh value sau invoice, không đổi invoiced quantity |
| Delivery Completed | Item không còn kỳ vọng receipt theo trạng thái; không tự chứng minh nhận đủ |
| Final Invoice | Không còn kỳ vọng invoice theo nghiệp vụ, cần đọc tác động theo loại item/luồng |
| SES | Service entry sheet, chứng từ ghi nhận dịch vụ trong luồng áp dụng |
| GR/IR | Tài khoản/chuỗi đối chiếu receipt–invoice, cần kiểm tra FI khi kết luận số dư |
| Expected | Kết quả dự kiến theo dữ kiện/giả định và mô hình |
| Observed | Kết quả đã đọc được từ bằng chứng được chỉ rõ |

Một báo cáo có ích không chỉ ghi “thiếu GR” hoặc “thiếu invoice”. Nó nối đúng PO item với chứng từ còn hiệu lực, giải thích phần chênh, xác nhận trạng thái đã có và chỉ ra bước kế tiếp có đủ căn cứ.
