# Movement type và tác động đến số lượng, giá trị hoặc trạng thái tồn kho

## 1. Một goods movement có nhiều chiều tác động

Nhìn thấy quantity giảm ở một storage location chưa đủ để kết luận doanh nghiệp đã tiêu thụ hàng. Hàng có thể được chuyển sang kho khác trong cùng plant. Ngược lại, không có xe chở hàng đi đâu vẫn có thể có một posting làm thay đổi giá trị hoặc quyền sở hữu.

Movement type giúp SAP nhận diện mục đích nghiệp vụ và điều khiển cách cập nhật goods movement. Người làm SAP Functional cần đọc nó cùng dữ liệu vật tư, tổ chức, stock type, special stock và chứng từ tham chiếu để giải thích đúng ảnh hưởng đến MM, FI, CO và logistics.

SAP định nghĩa movement type là khóa ba ký tự số phân biệt các nghiệp vụ goods movement; nó tham gia kiểm soát quantity fields, valuation/stock và consumption accounts, field selection và follow-on documents. Nguồn: [SAP Help – The Movement Type Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/840b924d5a60497c8eba690bab1c5bdc.html).

### 1.1. Ba câu hỏi cần trả lời

| Chiều tác động | Câu hỏi |
|---|---|
| Quantity | Lượng ở đâu tăng/giảm? Tổng ở cấp nào có thay đổi? |
| Value | Stock value, G/L hoặc cost object nào thay đổi? |
| Stock category/status | Hàng chuyển từ loại tồn nào sang loại tồn nào? |

Bổ sung hai câu hỏi xuyên suốt:

- Hàng thuộc sở hữu của ai và được quản lý dưới special stock nào?
- Chứng từ gốc, reversal và các follow-on liên kết ra sao?

Một kết luận đủ rõ có thể là:

~~~text
Chuyển 20 EA từ storage location A sang B trong cùng plant,
cùng material và valuation type. A giảm 20, B tăng 20;
tổng plant và stock value không đổi theo giả định của ca.
Có material document; không kỳ vọng FI posting cho chuyển kho này.
~~~

Câu “movement type này làm giảm tồn” sẽ thiếu cấp tổ chức và có thể gây hiểu sai.

### 1.2. Mục tiêu học tập

Sau bài, người học cần có thể:

- Giải thích vai trò và giới hạn của movement type.
- Phân biệt receipt, issue, stock transfer, transfer posting và reversal.
- Dự đoán thay đổi quantity/value/stock category trên một ca có đủ giả định.
- Phân biệt blocked stock, non-valuated GR blocked stock và valuated GR blocked stock.
- Đọc tác động khác nhau của standard price và moving average price.
- Nối material document với accounting document và cost object.
- Tính net movement có reference, tránh cộng trùng hai đầu transfer hoặc cặp reversal.
- Chọn bằng chứng cần kiểm tra trước khi correction.

### 1.3. Phạm vi

Bài tập trung SAP Inventory Management (MM-IM), dùng standard own valuated stock để giải thích mô hình nền. Special stock, split valuation, account assignment và warehouse integration được nêu như các điều kiện làm thay đổi kết quả.

Các mã movement type là mã chuẩn thường gặp theo tài liệu SAP được dẫn, không phải cam kết mọi app/release đều cho chọn trực tiếp tất cả mã. Có app suy ra movement type từ nghiệp vụ và reference.

Mọi material, plant, storage location, cost object, số lượng, tiền và chứng từ trong ví dụ là giả định học tập. “Snapshot mô phỏng” không phải kết quả đã đọc từ SAP. Bài không thực hiện posting hoặc thay đổi cấu hình trên hệ thống thật.

## 2. Movement type điều khiển gì và không tự quyết định gì?

### 2.1. Các chức năng kiểm soát

Movement type tham gia xác định:

- Trường quantity nào được cập nhật và theo chiều nào.
- Value update và các posting liên quan.
- Field nào xuất hiện, bắt buộc hoặc được nhập.
- Account grouping và account assignment checks theo cấu hình.
- Reversal/follow-on movement types.
- Các cập nhật tiêu thụ, thống kê hoặc tích hợp liên quan.

SAP mô tả quantity string điều khiển cập nhật quantity fields, còn value string tham gia G/L account determination; update control còn phụ thuộc các indicator liên quan. Nguồn: [SAP Learning – Adjusting Settings for Goods Movements](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/adjusting-settings-for-goods-movements).

Người dùng có thể chọn nghiệp vụ/reference và hệ suy ra mã. Vì vậy cần hiểu ý nghĩa của transaction, không chỉ học thuộc ba chữ số để nhập vào một màn hình.

### 2.2. Cùng movement type vẫn có thể khác tác động

Ví dụ 101 có thể liên quan PO mua stock hoặc receipt từ production order. Hàng có thể vào unrestricted-use, quality inspection hoặc blocked stock theo luồng được phép. Account assignment, valuation và nguồn receipt ảnh hưởng bút toán.

Cũng với goods issue cho cost center, own stock và supplier consignment stock có cách ghi nhận giá trị/quyền sở hữu khác nhau.

Không viết quy tắc:

~~~text
101 luôn Dr Inventory / Cr Supplier
201 luôn có cùng một G/L account
311 không bao giờ có accounting document
~~~

Cần bổ sung scope, data và controls trước khi kết luận.

Đặc biệt, standard valuated GR của PO thường liên quan GR/IR, không trực tiếp ghi supplier payable như invoice receipt. Không suy “có GR” là “đã ghi công nợ supplier”.

### 2.3. Công thức đọc ngữ cảnh

~~~text
Kết quả goods movement
= Mục đích nghiệp vụ và movement type
+ Reference / movement indicators
+ Material type và quantity/value update
+ Organizational/valuation scope
+ Stock type và special stock
+ Price control / valuation data
+ Account assignment và account determination
+ Posting period, currency và các điều kiện liên quan
~~~

Đây là danh sách kiểm tra phân tích, không phải công thức cấu hình có thể nhập vào SAP.

Nếu thiếu một thành phần, mức kết luận phải giới hạn. Chẳng hạn biết 311 nhưng chưa biết có đổi valuation type hay không thì chưa đủ để khẳng định không có FI effect.

### 2.4. Không dùng movement type để sửa mục tiêu báo cáo

Ví dụ người dùng muốn giảm tồn cuối tháng nên đề nghị dùng 201, trong khi hàng chỉ chuyển từ kho A sang B. 201 sẽ biểu đạt tiêu thụ cho cost center theo ngữ cảnh tương ứng; nó không phải công cụ điều chỉnh một subtotal.

Bắt đầu từ sự kiện thực tế:

~~~text
Nhận từ supplier?
Xuất để tiêu thụ?
Chuyển địa điểm?
Đổi stock type?
Đổi material/valuation type?
Chuyển quyền sở hữu?
Sửa một posting sai?
Chênh lệch kiểm kê đã xác nhận?
~~~

Sau đó chọn transaction/reference/movement type phù hợp. Không chọn mã để ép quantity hoặc G/L về con số mong muốn.

## 3. Khóa tồn kho và cấp tổng hợp

### 3.1. Bộ khóa quantity

Tùy material và quy trình, cần lưu:

~~~text
System/client hoặc tenant:
Edition/release:
Material:
Plant:
Storage location:
Batch nếu có:
Stock type:
Special stock indicator:
Supplier/customer/sales order/project key nếu liên quan:
Valuation type nếu có:
Base UoM, entry UoM và conversion:
Thời điểm snapshot:
Posting date range:
~~~

Không gộp hai dòng chỉ vì cùng material number. Chúng có thể thuộc plant, stock type, batch hoặc owner khác nhau.

Ví dụ 50 EA unrestricted own stock và 50 EA supplier consignment K không phải một bucket 100 EA own valuated stock.

### 3.2. Storage location, plant và valuation area

Quantity thường được phân tích ở plant/storage location và các stock dimensions. Stock value cần đọc ở cấp valuation thích hợp; không mặc định có một giá độc lập cho từng storage location.

SAP mô tả valuation area là cấp tổ chức quản lý stock value; tùy thiết lập, cấp định giá có thể ở plant hoặc company code trong các hệ được tài liệu mô tả. Nguồn: [SAP Help – Inventory Management and Physical Inventory](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/36fbddb99d724712b94ecf72eeda08e2-350.html?q=stock%252520transfer).

Khi triển khai, xác nhận valuation level thực tế và khả năng của edition. Không dùng phát biểu tổng quát này để suy Public Edition cho phép tùy ý đổi valuation level.

### 3.3. “Tổng tồn không đổi” phải có phạm vi

Ví dụ chuyển 30 EA từ storage location A sang B:

| Cấp xem | Thay đổi |
|---|---:|
| A | −30 EA |
| B | +30 EA |
| Tổng A+B trong plant | 0 EA |
| Hàng đã tiêu thụ | Không suy là 30 EA |
| Stock value tại cùng valuation scope | Kỳ vọng không đổi nếu không đổi valuation dimensions |

Nếu báo cáo chỉ lọc A, quantity giảm là đúng. Nếu người xem gọi đó là total company inventory giảm thì kết luận sai scope.

Với chuyển plant, tổng material quantity của hai plant có thể không đổi nhưng value và FI vẫn có thể thay đổi do valuation areas hoặc prices khác nhau.

### 3.4. UoM và hướng tác động

Ví dụ:

~~~text
Base UoM: EA
Entry UoM: BOX
1 BOX = 12 EA
Movement entry: 5 BOX
Quantity chuẩn hóa = 60 EA
~~~

Không lấy 5 trừ 60 trong một phép đối chiếu. Luôn ghi quantity và UoM.

Một layout có thể hiển thị quantity dương và dùng debit/credit indicator hoặc loại nghiệp vụ để thể hiện chiều. Khi tính net, xác định dấu theo bản chất posting và scope đang phân tích.

### 3.5. Stock quantity không bằng availability

Unrestricted-use stock là một loại tồn, còn khả dụng cho một nhu cầu cụ thể có thể còn phụ thuộc reservation, ATP, batch, shelf life, warehouse status và planning controls.

Quality inspection stock và blocked stock không nên được mặc định dùng như unrestricted-use cho tiêu thụ thông thường. Tuy nhiên, cũng không gộp mọi stock restriction thành một “status lỗi”.

Để trả lời “sản xuất có dùng được không?”, phải nối stock category với chính sách kiểm tra, nhu cầu và warehouse execution. Tổng 100 EA trong plant chưa đủ.

## 4. Material document và accounting document

### 4.1. Chứng từ logistics chứng minh movement đã post

Theo document principle của SAP, goods movement được post tạo material document, gồm header và item. Nếu movement liên quan FI/update G/L, accounting document được tạo; một material document có thể liên quan nhiều accounting documents trong một số trường hợp. Nguồn: [SAP Help – Document Concept](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/1363bd534f22b44ce10000000a174cb4.html?locale=es-ES&state=PRODUCTION&version=2025.002).

Vì vậy:

~~~text
Có material document
→ Có bằng chứng posting logistics tương ứng

Có material document
≠ Mọi movement đều tạo FI document

Có FI document
≠ Supplier đã được thanh toán
~~~

Phải kiểm tra chứng từ còn hiệu lực hay đã bị reverse, không chỉ số chứng từ tồn tại.

### 4.2. Cần đọc những gì ở material document?

| Nhóm | Trường/bằng chứng cần đọc |
|---|---|
| Khóa | Number, year, item |
| Nghiệp vụ | Movement type, reference, transaction context |
| Quantity | Entry/base quantity, UoM và hướng tác động |
| Nguồn/đích | Plant, storage location, receiving fields |
| Phân loại | Stock type, batch, special stock, valuation type |
| Account assignment | Cost center, order, project hoặc đối tượng liên quan |
| Thời gian | Document date, posting date, creation time |
| Vòng đời | Cancellation/reversal reference và follow-on |

Các tên cột cụ thể phụ thuộc app/release. Một transfer có thể có dòng hoặc thông tin source/target riêng; cần hiểu layout trước khi cộng quantity.

### 4.3. Cần đọc những gì ở accounting document?

- Company code, fiscal year và document number.
- G/L account và debit/credit.
- Amount, currency và currency type.
- Material/plant/reference.
- Cost center, order, project hoặc account assignment.
- Ledger/valuation view nếu câu hỏi yêu cầu.
- Reversal và clearing liên quan.

Không so một amount ở company code currency với một amount ở group currency rồi gọi là lệch.

Cũng không xem số G/L account trong ví dụ học tập là số chuẩn áp cho mọi chart of accounts.

### 4.4. Ngày posting và thời điểm entry

Một movement nhập hôm nay có thể có posting date khác theo điều kiện hệ thống. Khi phân tích cuối kỳ, cần ghi cả khoảng posting date và thời điểm lấy dữ liệu.

Ví dụ báo cáo quantity được chạy trước khi backdated receipt được nhập sẽ khác báo cáo chạy sau. Không thể kết luận hệ tính sai nếu hai snapshot không cùng thời điểm.

Dùng mẫu:

~~~text
As-of dữ liệu:
Posting date range:
Document dates liên quan:
Các posting nhập sau nhưng tác động kỳ đang phân tích:
~~~


## 5. Các nhóm movement type thường gặp

### 5.1. Bảng nhận diện theo nghiệp vụ

Bảng dưới dùng **own stock có quantity/value update**, không split valuation, cùng valuation dimensions trừ khi dòng ghi khác. Đây là định hướng đọc, không thay việc kiểm tra chứng từ/cấu hình.

| Nhóm | Mã chuẩn minh họa | Quantity/category cần hiểu | Value cần kiểm tra |
|---|---|---|---|
| Receipt PO | 101 | Tăng bucket nhận theo stock type | Valuated hay non-valuated; GR/IR và valuation |
| Reversal receipt | 102 | Đảo receipt theo reference/phạm vi | Accounting reversal và giá trị thực |
| Return supplier | 122 | Giảm lượng trả trong luồng phù hợp | Không tự đồng nghĩa đã có credit/payment |
| Consumption cost center | 201 | Giảm stock dùng cho cost center | Consumption expense và cost center |
| Consumption order | 261 | Giảm component stock cho order | Consumption và order cost |
| SLoc transfer một bước | 311 | Source giảm, target tăng | Thường không đổi value nếu cùng valuation |
| Quality → unrestricted | 321 | Đổi stock category | Thường không đổi total value trong baseline |
| Blocked → unrestricted | 343 | Đổi stock category | Không mặc định có revaluation |
| Non-valuated GR blocked | 103 rồi 105 | Nhận có điều kiện rồi release | Valuation ở bước tương ứng, không cộng hai receipt mới |
| Valuated GR blocked | 107 rồi 109 | Đã định giá, sau đó nhận/release theo luồng | Không định giá thêm cùng lượng lần thứ hai |
| Plant transfer một bước | 301 | Chuyển quantity giữa plants | Valuation areas/prices và FI |
| Plant transfer hai bước | 303 rồi 305 | Stock removal rồi putaway | Theo dõi stock in transfer và thời điểm value update |
| Material → material | 309 | Đổi material key | Stock accounts/prices và difference nếu có |
| Scrap | 551 | Giảm unrestricted stock | Scrap expense và inventory value |
| Initial entry | 561 | Ghi số dư mở đầu | Initial stock valuation/offsetting account |

Ý nghĩa mã được đối chiếu với [SAP Help – Goods Movement Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/8b7b5fe73ef54063a2bfcfbe83cebd38.html). Bút toán cụ thể vẫn phụ thuộc ngữ cảnh từng dòng.

Không suy quy tắc reversal bằng cách cộng 1 cho mọi movement type. Nhiều cặp chuẩn có dạng đó, nhưng phải dùng mapping/cancellation function được hỗ trợ và reference đúng.

### 5.2. Receipt không luôn làm tăng warehouse own stock

Một receipt có thể:

- Vào stock của doanh nghiệp.
- Ghi nhận trực tiếp cho consumption theo account assignment.
- Vào supplier consignment.
- Vào non-valuated GR blocked stock.
- Liên quan special stock/project/sales order.
- Vào quality inspection hoặc blocked stock đã valuated.

SAP phân biệt GR vào warehouse, GR vào consumption và GR blocked trong các cập nhật sau posting. Nguồn: [SAP Help – Results of a Goods Receipt Posting](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/ac63bd534f22b44ce10000000a174cb4.html).

Vì vậy không lấy mọi dòng 101 cộng vào unrestricted own stock. Cần đọc target stock và account assignment.

Ví dụ PO vật tư tiêu hao cho cost center có thể ghi cost tại receipt theo thiết lập, thay vì tăng inventory stock như PO mua nhập kho. Cùng có reference PO nhưng mục đích và cập nhật khác nhau.

### 5.3. Issue cho consumption khác stock transfer

201 và 261 minh họa việc xuất dùng cho những cost objects khác nhau. Với own valuated stock trong ca đơn giản, inventory quantity/value giảm và cost tương ứng được ghi nhận.

311 chỉ phân phối lại quantity giữa storage locations trong baseline. Source giảm không có nghĩa consumption tăng.

551 cũng làm quantity/value giảm, nhưng nghiệp vụ là scrapping. Dùng nó thay cho issue sản xuất sẽ làm sai phân loại chi phí, consumption history và kiểm soát nghiệp vụ.

Cùng giảm 10 EA không có nghĩa ba sự kiện có thể thay thế nhau.

### 5.4. Initial entry không phải receipt mua hàng thông thường

561 phục vụ ghi nhận số dư ban đầu trong phạm vi nghiệp vụ phù hợp. Nó không phải cách xử lý khi supplier giao nhưng người dùng chưa tìm thấy PO.

Nếu dùng initial stock entry để lấp thiếu receipt của PO, stock có thể tăng nhưng PO history, GR/IR và traceability vẫn sai.

Tương tự, chênh lệch kiểm kê cần đi qua quy trình kiểm kê và nguyên nhân đã xác nhận. Không tự chọn một movement làm quantity khớp số đếm khi chưa biết có receipt/issue/transfer bỏ sót hay đếm sai.

## 6. Stock type và ba nghĩa khác nhau của “blocked”

### 6.1. Unrestricted, quality inspection và blocked stock

Trong standard own valuated stock:

| Stock type | Quantity được theo dõi | Có thể đã nằm trong stock value? | Câu hỏi nghiệp vụ |
|---|---|---|---|
| Unrestricted-use | Có | Có | Có đủ điều kiện dùng cho nhu cầu cụ thể không? |
| Quality inspection | Có | Có | Kiểm tra/nghiệm thu và stock posting đã xong chưa? |
| Blocked | Có | Có | Vì sao bị block, ai cho phép release/disposition? |

Không coi hàng không được tiêu thụ thông thường là hàng không có giá trị kế toán.

Với một receipt vào quality inspection, doanh nghiệp có thể đã ghi inventory value nhưng chưa cho sử dụng. Nếu hàng lỗi, cách disposition/return/scrap phải theo nguyên nhân và quy trình, không chỉ chuyển về unrestricted để cho phép xuất.

### 6.2. 321 là đổi category, không phải receipt từ supplier lần nữa

Ví dụ độc lập:

~~~text
Trước:
Unrestricted = 40 EA
Quality inspection = 20 EA
Tổng own stock trong scope = 60 EA

Posting 321: 15 EA từ quality inspection sang unrestricted

Sau:
Unrestricted = 55 EA
Quality inspection = 5 EA
Tổng = 60 EA
~~~

Trong baseline cùng material/valuation, không có thay đổi total value chỉ vì đổi category. Không ghi receipt 15 EA mới và cũng không ghi consumption 15 EA.

Nếu material thuộc QM-managed inspection process, stock posting có thể cần đi qua quyết định/luồng chất lượng tương ứng. Không suy cứ biết mã 321 là được bypass quy trình QM.

### 6.3. Blocked stock khác non-valuated GR blocked stock

Non-valuated GR blocked stock theo 103 là bước ghi nhận hàng nhận có điều kiện. Tài liệu SAP nêu 103 không tăng total valuated stock/stock types thông thường và không tạo accounting-relevant lines cho các item ấy; quantity được theo dõi trong PO history. Nguồn: [SAP Help – Posting a Goods Receipt into Goods Receipt Blocked Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/d963bd534f22b44ce10000000a174cb4.html).

So sánh:

~~~text
Blocked stock đã nhận vào inventory:
Có thể đã valuated, chỉ bị hạn chế sử dụng

Non-valuated GR blocked stock:
Ghi nhận bước nhận có điều kiện, chưa vào total valuated stock
theo luồng 103 được mô tả
~~~

Không dùng màu “blocked” trên màn hình để quyết định có FI hay chưa. Cần biết chính xác bucket và movement.

### 6.4. Ví dụ 103 → 105, quantity không được cộng hai lần

Ca độc lập, giả định PO standard stock, không GR-based IV trong nhánh này, price 60.000 VND/EA, không thuế/freight/FX:

| Bước | Sự kiện | Non-valuated GR blocked còn lại | Own valuated quantity tăng |
|---|---|---:|---:|
| 0 | Chưa nhận | 0 EA | 0 EA |
| 1 | 103 nhận có điều kiện 20 EA | 20 EA | 0 EA |
| 2 | 105 release 15 EA vào unrestricted | 5 EA | 15 EA |

Expected inventory value tăng ở bước release 15 EA theo mô hình bằng 900.000 VND. Vẫn còn 5 EA trong GR blocked chưa được release.

Không viết:

~~~text
Tổng nhập kho mới = 20 + 15 = 35 EA
~~~

20 và 15 mô tả hai giai đoạn, trong đó 15 là phần của 20.

Nếu còn 5 EA không được chấp nhận, cần disposition/return hoặc xử lý phù hợp theo luồng, không tự release để history hết số dư. Phải mở material documents và PO history để kiểm tra lượng nguồn–đích.

### 6.5. Valuated GR blocked stock 107 → 109

Luồng valuated GR blocked stock khác 103/105. Trong origin acceptance được SAP mô tả, 107 ghi nhận value vào own stock dù hàng chưa tới kho; 109 mô tả bước release/nhận hàng tại doanh nghiệp. Nguồn: [SAP Learning – Posting a Goods Receipt with Reference](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-a-goods-receipt-with-reference).

Ví dụ độc lập:

~~~text
20 EA được origin acceptance và post 107:
Đã thuộc phạm vi valuated stock theo luồng

Sau đó post 109 cho cùng 20 EA:
Chuyển khỏi valuated GR blocked vào stock đích theo quy trình
Không coi là mua/định giá thêm một lô 20 EA mới
~~~

Cần xác nhận điều kiện hợp đồng, PO controls, app và loại stock đích. Không chọn 107 chỉ để “có inventory value sớm” khi chưa có sự kiện nghiệp vụ phù hợp.

### 6.6. Ba nhóm cần phân biệt trong báo cáo

| Nhóm | Giá trị inventory đã có? | Có thể dùng ngay? |
|---|---|---|
| Own blocked/QI stock đã valuated | Có thể có | Cần xem hạn chế/quality/warehouse |
| Non-valuated GR blocked stock | Chưa theo nhánh 103 | Chưa coi như inventory đã chấp nhận |
| Valuated GR blocked stock | Đã có theo nhánh 107 | Chưa suy hàng đã tới/vào unrestricted |

Các câu trả lời là theo scope đã nêu; special stock và cấu hình có thể tạo nhánh khác. Khi báo cáo, giữ tên bucket gốc thay vì dịch tất cả thành “hàng chờ kiểm”.

## 7. Chuyển kho, chuyển plant và thay đổi khóa định giá

### 7.1. 311 trong cùng plant

Với cùng material, stock type, valuation type và own stock, transfer giữa storage locations thường cập nhật quantity ở hai nơi, stock value không đổi. SAP cũng nêu ngoại lệ split valuation khi valuation type thay đổi có thể tạo accounting document. Nguồn: [SAP Help – Stock Transfers From Storage Location to Storage Location](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/a464bd534f22b44ce10000000a174cb4.html?q=stock%252520transfer).

Ví dụ:

~~~text
Plant P410:
SLoc A = 80 EA
SLoc B = 20 EA
Cùng valuation, price control S, price 50.000 VND/EA

311 chuyển 25 EA A → B

Sau:
A = 55 EA
B = 45 EA
Plant = 100 EA
Total stock value = 5.000.000 VND, không đổi
~~~

Việc doanh nghiệp quy đổi nội bộ “A có 2,75 triệu, B có 2,25 triệu” trong một bảng phân tích không tự chứng minh SAP quản lý giá trị kế toán độc lập ở SLoc.

### 7.2. 301 không phải 311

301 là chuyển plant một bước. Khi source/target thuộc valuation areas khác, accounting có thể bị tác động; quantity ở hai plant và giá trị cần được đọc riêng. Nguồn: [SAP Help – Stock Transfer From Plant to Plant](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/b664bd534f22b44ce10000000a174cb4.html).

Không suy “đều trong cùng company code nên chắc chắn không FI”. Company code và valuation area trả lời những câu hỏi khác nhau.

Ví dụ quantity:

~~~text
Source plant giảm 10 EA
Target plant tăng 10 EA
Tổng hai plant tăng ròng 0 EA
~~~

Value ở mỗi plant phụ thuộc valuation/prices/logic transfer. Nếu cần giải thích chênh, mở accounting lines, không chỉ cộng quantity.

### 7.3. Hai bước và stock in transfer

Trong thủ tục hai bước, sau stock removal nhưng trước putaway cần giữ quantity ở trạng thái trung gian. Không báo quantity ấy đã mất chỉ vì chưa vào unrestricted stock tại target.

Ví dụ giả định:

~~~text
Source unrestricted ban đầu: 100 EA
Removal 303: 30 EA
Target stock in transfer: 30 EA

Putaway 305: 20 EA
Target unrestricted tăng: 20 EA
Stock in transfer còn: 10 EA
~~~

Quantity cần theo dõi là 10 EA chưa hoàn tất putaway, không phải một receipt mới 30 EA nữa.

SAP phân biệt một bước, hai bước và stock transport order; thủ tục hai bước cho phép theo dõi stock đang chuyển. Nguồn: [SAP Help – Transfer Postings and Stock Transfers: Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9e64bd534f22b44ce10000000a174cb4.html?ai=true).

Không dùng stock in transfer của 303/305 như tên thay thế cho mọi stock in transit của STO. Quy trình, reference và thời điểm valuation có thể khác.

### 7.4. Chuyển material hoặc valuation type

309 thay đổi material key; chuyển valuation type thay đổi chiều định giá của split-valuated material. Dù quantity tổng theo đơn vị tương ứng có vẻ không đổi, có thể có value/accounting effect.

SAP liệt kê các transfer postings có thay đổi value gồm chuyển plant, consignment sang own stock, material sang material và valuation type sang valuation type. Nguồn: [SAP Help – Transfer Posting](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/a05eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Cần xác minh:

- Source/target material và conversion.
- Valuation class, price control, price unit.
- Source/target valuation type.
- Stock account và difference account nếu có.
- Mục đích nghiệp vụ và traceability.

Không dùng material-to-material transfer để sửa material code trên một receipt sai mà bỏ qua PO/reference. Chọn correction theo chứng từ gốc và nguyên nhân.

## 8. Special stock: vị trí và quyền sở hữu không giống nhau

### 8.1. Supplier consignment K

Supplier consignment được quản lý theo supplier và special stock K; hàng có thể nằm tại doanh nghiệp nhưng vẫn thuộc supplier nên chưa valuated như own stock. Khi chuyển sang own stock hoặc xuất tiêu thụ theo luồng, có thể phát sinh liability. Nguồn: [SAP Learning – Performing the Process of Vendor Consignment](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-vendor-consignment).

Ví dụ quantity, giả định chưa có movement khác:

~~~text
Trước:
Own stock = 100 EA
Consignment K của supplier S1 = 40 EA

Chuyển 10 EA từ K sang own stock theo luồng 411 K

Sau:
Own stock = 110 EA
K của S1 = 30 EA
Tổng hàng vật lý tại địa điểm = 140 EA, không đổi
Own valuated quantity tăng 10 EA
~~~

Ở đây không có thay đổi tổng hàng vật lý nhưng có thay đổi ownership/valuation và liability. Cần đọc giá theo luồng consignment và accounting evidence, không lấy giá own stock hiện tại làm giá settlement mặc định.

### 8.2. Material provided to subcontractor O

Stock O là component do doanh nghiệp cung cấp cho subcontractor. Hàng ở supplier nhưng vẫn có thể là own valuated stock. Provision bằng 541 chuyển từ unrestricted stock sang stock cung cấp supplier; consumption khi gia công là sự kiện khác. Nguồn: [SAP Learning – Performing the Process of Subcontracting](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-subcontracting).

Ví dụ:

~~~text
Own warehouse = 100 EA component
Cấp subcontractor 30 EA:
Warehouse còn 70 EA
Stock O tại subcontractor tăng 30 EA

Không kết luận component đã tiêu thụ 30 EA chỉ từ provision.
~~~

Cần theo dõi component consumption, finished-product receipt và adjustment tương ứng. Không cộng quantity component với quantity thành phẩm như cùng một loại hàng.

### 8.3. Sales order/project stock và stock không valuated

Special stock indicator không tự quyết định mọi nhánh valuation. Sales order stock, chẳng hạn, có thể được quản lý valuated hoặc non-valuated theo thiết kế. Nguồn: [SAP Help – Sales Order Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/6362bd534f22b44ce10000000a174cb4.html).

Khi thấy special stock, bổ sung bộ khóa sales order/item, project hoặc owner tương ứng và xác nhận valuation. Không gộp quantity được dành riêng cho một đối tượng vào stock tự do của toàn doanh nghiệp.

### 8.4. Warehouse movement không luôn là MM-IM movement mới

Di chuyển bin, warehouse task hoặc handling unit trong WM/EWM có thể thuộc lớp thực thi kho và không tương ứng một lần nhận/xuất mới ở Inventory Management.

Nếu câu hỏi là “xe nâng đã chuyển pallet nhưng SLoc quantity chưa đổi”, cần xác định đó là bin-to-bin trong cùng stock bucket hay một nghiệp vụ tích hợp phải cập nhật IM.

Không post thêm 311 chỉ vì đã có warehouse task. Trước hết kiểm tra model tích hợp và document flow để tránh đếm hai lần cùng sự kiện.


## 9. Tác động giá trị: movement type cần đi cùng valuation

### 9.1. Price control S và V

Price control thường gặp:

| Indicator | Cách định giá nền |
|---|---|
| S | Standard price |
| V | Moving average price (MAP) |

SAP mô tả S ghi inventory postings ở standard price, chênh lệch đi vào price difference accounts theo luồng; với V, goods receipt value và các điều chỉnh phù hợp ảnh hưởng stock value/MAP. Giá MAP hiển thị có thể làm tròn, trong khi phép định giá dùng tỷ lệ value/quantity chính xác theo cơ chế hệ thống. Nguồn: [SAP Help – Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html).

Không áp công thức MAP đơn giản trong mọi trường hợp negative stock, stock coverage thiếu, prior-period posting, split valuation hoặc các luồng đặc biệt. Các ví dụ dưới cố định giả định để người học nhìn được nguyên tắc.

### 9.2. Bút toán expected cho stock PO receipt

Với own valuated stock, receipt trước invoice, cùng currency, không thuế/phụ phí/FX:

~~~text
Dr Inventory
Dr/Cr Price Difference nếu có theo price control/valuation
    Cr GR/IR
~~~

Không viết Cr Supplier ngay tại GR của ca này. Supplier payable thường thuộc bước invoice; cần đi theo document flow để xác nhận.

Nếu GR non-valuated, account-assigned receipt hoặc special stock, không ép theo bút toán trên.

### 9.3. Hai nhánh độc lập dùng cùng quantity

Ca **VAL-P1** là mô hình học tập, gồm hai nhánh S và V độc lập. Không cộng hai nhánh vào một stock balance.

Giả định chung:

~~~text
Material stock đầu: 100 EA
Giá trị đầu: 5.000.000 VND
Giá valuation đầu: 50.000 VND/EA
Receipt PO: 100 EA × 60.000 VND = 6.000.000 VND
Receipt vào unrestricted own stock
Không có invoice trước đó, phụ phí, FX, tax, negative stock
Không split valuation, price change hoặc closing revaluation trong ca
Price unit: 1 EA
~~~

Nhánh S dùng standard price 50.000 VND/EA, giữ nguyên trong ca.

Nhánh V dùng MAP đầu 50.000 VND/EA và không có ngoại lệ valuation khác.

### 9.4. Nhánh S: stock ở standard price

Quantity sau GR:

~~~text
100 + 100 = 200 EA
~~~

Value của receipt vào inventory:

~~~text
100 × 50.000 = 5.000.000 VND
~~~

Goods value theo PO là 6.000.000 VND; chênh lệch trong mô hình là 1.000.000 VND:

~~~text
Dr Inventory                 5.000.000
Dr Price Difference          1.000.000
    Cr GR/IR                             6.000.000
~~~

Stock sau GR:

~~~text
Quantity = 200 EA
Value = 5.000.000 + 5.000.000 = 10.000.000 VND
Standard price = 50.000 VND/EA
~~~

Không đổi standard price thành 60.000 chỉ vì PO receipt mới có unit price đó.

### 9.5. Nhánh V: cập nhật moving average

Quantity sau GR:

~~~text
100 + 100 = 200 EA
~~~

Value sau GR:

~~~text
5.000.000 + 6.000.000 = 11.000.000 VND
~~~

MAP mới trong mô hình:

~~~text
11.000.000 / 200 = 55.000 VND/EA
~~~

Bút toán expected đơn giản:

~~~text
Dr Inventory                 6.000.000
    Cr GR/IR                             6.000.000
~~~

MAP là bình quân gia quyền theo quantity/value, không phải luôn lấy trung bình cộng hai đơn giá. Trong ca này số lượng đầu và nhận bằng nhau nên trung bình cộng tình cờ cho cùng kết quả.

### 9.6. Cùng issue 40 EA sau receipt

Giả định cả hai nhánh tiếp tục post issue 201 cho 40 EA, không có movement nào xen giữa:

| Chỉ tiêu | Nhánh S | Nhánh V |
|---|---:|---:|
| Quantity trước issue | 200 EA | 200 EA |
| Quantity issue | 40 EA | 40 EA |
| Giá valuation dùng trong mô hình | 50.000 | 55.000 |
| Consumption value | 2.000.000 | 2.200.000 |
| Quantity cuối | 160 EA | 160 EA |
| Stock value cuối | 8.000.000 | 8.800.000 |

Cùng movement type, cùng quantity, khác price control và value history dẫn đến giá trị khác. Đây không tự là lỗi cấu hình.

Để xác nhận thực tế, cần đọc material valuation và accounting lines của từng nhánh. Các con số trên là expected theo giả định, không phải observed từ tenant.

### 9.7. Giá trị có thể đổi mà quantity không đổi

Invoice price variance hoặc adjustment phù hợp có thể ảnh hưởng stock value/price difference mà không tạo thêm stock quantity.

SAP nêu khi invoice có chênh giá, account movements phụ thuộc price control và stock coverage; với V, không phải toàn bộ chênh lệch luôn vào stock nếu coverage không đủ. Nguồn: [SAP Help – Invoices for Purchase Orders](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html).

Vì vậy:

~~~text
Quantity đã khớp
≠ Inventory value chắc chắn đã khớp

Inventory value đổi
≠ Chắc chắn có một receipt/issue quantity mới
~~~

Khi đối chiếu stock value, cần đọc cả invoice/price adjustments/closing postings thuộc scope chứ không chỉ danh sách movement types.

### 9.8. Hàng miễn phí là ví dụ quantity/value tách nhau

Trong free-of-charge receipt thuộc luồng thích hợp, material V có thể tăng quantity nhưng total stock value không tăng, làm MAP giảm. Với S, quantity tăng được valuation theo standard price và có offsetting price-difference posting theo luồng. Nguồn: [SAP Learning – Posting Goods Receipt Without Reference](https://learning.sap.com/courses/inventory-management-in-sap-cloud-erp/posting-goods-receipt-without-reference-1).

Ví dụ riêng cho V:

~~~text
Trước: 100 EA, 5.000.000 VND, MAP 50.000
Nhận miễn phí 25 EA theo luồng không tăng value
Sau: 125 EA, 5.000.000 VND
MAP = 40.000 VND/EA
~~~

Không tự áp cách xử lý “free-of-charge” cho mọi receipt có PO price bằng 0. Phải xác nhận nghiệp vụ, controls và loại receipt.

## 10. Từ movement đến tài khoản và cost object

### 10.1. Movement type không chứa một G/L account duy nhất

Automatic account determination kết hợp tổ chức, material và business transaction. Các yếu tố gồm chart of accounts, valuation area/grouping, valuation class, transaction/event key và account grouping khi áp dụng. Nguồn: [SAP Learning – Setting Up Account Determination](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).

Vì vậy cùng 201 có thể đi những consumption accounts khác nhau theo material/configuration. Cùng vật tư nhưng plant thuộc valuation grouping khác cũng có thể cần mapping khác.

Không sửa movement type khi lỗi thật nằm ở valuation class hoặc account determination thiếu tổ hợp.

### 10.2. Ba câu hỏi về cost assignment

| Câu hỏi | Bằng chứng |
|---|---|
| Xuất quantity từ đâu? | Material document/source stock |
| Ghi expense/consumption vào G/L nào? | Accounting lines/account determination |
| Chi phí thuộc cost object nào? | Cost center/order/project và CO-related evidence |

201 cho cost center và 261 cho order có thể cùng giảm inventory nhưng charge đối tượng khác nhau.

Đối với component xuất cho production order, không kết luận “thành phẩm đã nhập kho”. Issue component và receipt thành phẩm là các sự kiện khác nhau trong PP/MM/CO.

### 10.3. Mô hình bút toán consumption

Own valuated stock, price/control cố định, không ngoại lệ:

~~~text
201:
Dr Consumption Expense, gắn cost center phù hợp
    Cr Inventory

261:
Dr Consumption Expense, gắn order phù hợp
    Cr Inventory

551:
Dr Scrapping Expense theo account determination
    Cr Inventory
~~~

Tên tài khoản và cấu trúc chứng từ cụ thể phụ thuộc chart of accounts và hệ thống. Một line có thể mang nhiều dimensions; không dùng mẫu hai dòng này thay accounting evidence thực tế.

SAP mô tả account grouping giúp phân biệt các offsetting accounts cho production consumption, scrapping và inventory differences. Nguồn: [SAP Learning – Subdividing a Transaction with the Account Grouping Code](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/subdividing-a-transaction-with-the-account-grouping-code_b471cc3a-c757-43dd-b0f0-18294f8d7d37).

### 10.4. Những thông báo lỗi cần điều tra đúng lớp

| Dấu hiệu | Lớp cần kiểm tra trước |
|---|---|
| Không đủ stock | Đúng material/plant/SLoc/batch/stock type/special stock và thời điểm? |
| Thiếu cost center/order | Movement/account assignment yêu cầu gì? |
| Không xác định được account | Tổ hợp account determination và master valuation data |
| Không cho post vào stock type | Transaction, movement type và process controls |
| Posting period đóng | Period/date và quyền/quy trình kỳ |
| Không reverse được | Follow-on, quantity/reference, period và trạng thái gốc |
| App không hỗ trợ movement | Feature scope/release/app phù hợp |

Một lỗi account determination không được giải quyết bằng cách chọn movement type khác có thể post thành công nhưng sai nghiệp vụ.

Một stock shortage cũng không được giải quyết bằng receipt giả, initial entry hoặc negative-stock setting chưa có cơ sở.

## 11. Reversal, return và correction

### 11.1. Reversal giữ dấu vết, không xóa lịch sử

Khi posting sai quantity hoặc movement type, không sửa trực tiếp nội dung goods movement đã post như một bản nháp. SAP mô tả cancellation/reversal và khuyến nghị tham chiếu material document gốc khi có thể. Nguồn: [SAP Help – Cancelling a Material Document](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/4963bd534f22b44ce10000000a174cb4.html).

Bộ bằng chứng cần giữ:

~~~text
Original material document/year/item:
Cancellation document/year/item:
Quantity và UoM:
Posting dates:
Accounting documents tương ứng:
Lý do:
Correct replacement posting, nếu có:
~~~

Sau reversal, original document vẫn là bằng chứng lịch sử; tác động hiện tại được tính ròng với reversal.

### 11.2. Reversal có reference khác nhập mã ngược thủ công

Một reversal có reference giúp xác định đúng chứng từ bị đảo. Nhập một movement type ngược mà không reference có thể dẫn đến việc hệ xác định lại value theo điều kiện hiện tại.

Tài liệu SAP được dẫn phân biệt valuation khi cancellation có reference và khi nhập reversal movement không reference; không nên mặc định mọi trường hợp đều đảo đúng cùng amount. Nguồn: [SAP Help – Cancelling a Material Document](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/4963bd534f22b44ce10000000a174cb4.html).

Trong ca có price change, backdated posting hoặc PO/production reference, cần đọc accounting lines và quy tắc valuation thực tế. Quantity ròng bằng 0 chưa đủ chứng minh mọi value đã được xử lý như dự đoán.

### 11.3. Return không đồng nghĩa sửa posting sai

Ví dụ:

~~~text
Receipt thực tế 50 EA, đã post đúng.
Sau đó phát hiện lỗi và trả supplier 5 EA.
→ Nghiệp vụ return theo luồng phù hợp.

Receipt thực tế 45 EA nhưng nhập nhầm 50 EA.
→ Nghiệp vụ correction/cancellation phù hợp với chứng từ sai.
~~~

Cả hai có thể làm net receipt giảm 5 EA, nhưng logistics evidence, reference và follow-on invoice/credit khác nhau.

Không dùng reversal để che một return thật, hoặc dùng return để sửa lỗi nhập liệu mà không giải thích nguyên nhân.

### 11.4. Không tạo receipt/issue bù khi chưa biết gốc

Nếu stock thiếu 10 EA theo báo cáo, trước khi “bù” cần kiểm tra:

- Bộ lọc có bỏ sót movement/reversal không?
- Quantity đang ở QI, blocked, stock in transfer hay special stock không?
- Có nhầm UoM hoặc source/target không?
- Chứng từ nào đã post và chứng từ nào mới parked/draft?
- Có integration delay giữa IM và warehouse/source không?
- Số đếm vật lý và số sổ có cùng phạm vi không?

Correction đúng phải sửa nguyên nhân được chứng minh. Tạo một movement đối ứng tùy ý có thể làm tổng đẹp nhưng khiến PO history, CO cost hoặc G/L sai.


## 12. Ca tổng hợp: cùng một material qua nhiều chiều tác động

### 12.1. Dữ kiện ca INV-M1

Đây là ca mô phỏng mới, độc lập với VAL-P1 và các ví dụ khác.

| Thuộc tính | Dữ kiện |
|---|---|
| Company code / plant | C410 / P410 |
| Material | MAT-INV-41 |
| Storage locations | A410 và B410 |
| Base/entry UoM | Cùng EA |
| Price control | S |
| Standard price | 50.000 VND/EA, price unit 1 EA |
| Valuation | Own valuated stock, cùng valuation type |
| Batch/special stock | Không dùng trong ca |
| Tax/freight/FX | Bỏ qua |
| Price changes/invoice adjustments/closing revaluation | Không có trong khoảng phân tích |
| Kho tích hợp | Chỉ mô hình IM đơn giản, không có warehouse follow-on ngoài dữ kiện |

Snapshot M0:

| Bucket | Quantity |
|---|---:|
| A410 unrestricted | 100 EA |
| B410 unrestricted | 0 EA |
| A410 quality inspection | 20 EA |
| A410 blocked | 10 EA |
| Tổng own valuated stock | 130 EA |

Stock value đầu theo mô hình:

~~~text
130 × 50.000 = 6.500.000 VND
~~~

Quality inspection và blocked ở M0 đều là own valuated stock, không phải non-valuated GR blocked stock.

### 12.2. Các posting mô phỏng

Các alias M1–M9 biểu đạt từng posting trong ca, không phải số material document SAP thực tế.

| Step | Movement | Sự kiện |
|---|---|---|
| M1 | 101 | GR PO 40 EA vào QI tại A410, PO price cũng 50.000 VND/EA |
| M2 | 321 | Chuyển 30 EA từ QI sang unrestricted tại A410 theo luồng chất lượng hợp lệ |
| M3 | 311 | Chuyển 25 EA unrestricted từ A410 sang B410 |
| M4 | 201 | Xuất 16 EA từ B410 cho cost center CC4101 |
| M5 | 343 | Release 10 EA blocked sang unrestricted tại A410 theo quyết định hợp lệ |
| M6 | 261 | Xuất 20 EA từ A410 cho production order OR4100 |
| M7 | 551 | Scrap 4 EA unrestricted tại A410 theo bằng chứng hợp lệ |
| M8 | 202 | Reverse toàn bộ M4, tham chiếu đúng material document/item của M4 |
| M9 | 201 | Post đúng thay thế: 10 EA từ B410 cho CC4101 |

Dữ kiện correction: M4 là lỗi nhập quantity; thực tế chỉ xuất 10 EA cho CC4101. M8 hủy M4 đầy đủ, M9 ghi đúng. Không phải hàng được nhận lại rồi xuất mới hai lần ngoài nhu cầu thực tế.

M2/M5 giả định đã có quyết định/điều kiện cho phép đổi stock category. Bài không dùng các mã này để bỏ qua kiểm tra chất lượng.

### 12.3. Theo dõi bucket sau từng bước

| Sau bước | A unrestricted | B unrestricted | QI tại A | Blocked tại A | Tổng |
|---|---:|---:|---:|---:|---:|
| M0 | 100 | 0 | 20 | 10 | 130 |
| M1 | 100 | 0 | 60 | 10 | 170 |
| M2 | 130 | 0 | 30 | 10 | 170 |
| M3 | 105 | 25 | 30 | 10 | 170 |
| M4 | 105 | 9 | 30 | 10 | 154 |
| M5 | 115 | 9 | 30 | 0 | 154 |
| M6 | 95 | 9 | 30 | 0 | 134 |
| M7 | 91 | 9 | 30 | 0 | 130 |
| M8 | 91 | 25 | 30 | 0 | 146 |
| M9 | 91 | 15 | 30 | 0 | 136 |

Đơn vị của mọi quantity trong bảng là EA.

Cách đọc:

- M1 tăng tổng 40 EA.
- M2 chỉ phân phối lại QI/unrestricted.
- M3 chỉ phân phối lại A/B.
- M5 chỉ phân phối lại blocked/unrestricted.
- M4/M8 net bằng 0 vì hủy đầy đủ.
- M9 mới là quantity tiêu thụ đúng cho cost center.
- M6 và M7 giảm tổng theo mục đích riêng.

Không cộng 30 EA của 321 hoặc 25 EA đầu nhận 311 vào external receipt.

### 12.4. Đối chiếu quantity cuối

~~~text
Quantity đầu = 130 EA
Receipt mới = 40 EA
Net issue cost center = 16 − 16 + 10 = 10 EA
Issue production = 20 EA
Scrap = 4 EA

Quantity cuối
= 130 + 40 − 10 − 20 − 4
= 136 EA
~~~

Theo stock category:

~~~text
Unrestricted cuối = 91 + 15 = 106 EA
QI cuối = 30 EA
Blocked cuối = 0 EA
Tổng = 106 + 30 = 136 EA
~~~

Tổng unrestricted 106 EA không đồng nghĩa 136 EA đều được dùng ngay. Còn 30 EA QI cần xử lý theo quy trình trước khi kết luận về sử dụng.

### 12.5. Expected value và các cost objects

Theo giả định standard price không đổi:

| Sau bước | Total quantity | Expected stock value VND |
|---|---:|---:|
| M0 | 130 | 6.500.000 |
| M1–M3 | 170 | 8.500.000 |
| M4–M5 | 154 | 7.700.000 |
| M6 | 134 | 6.700.000 |
| M7 | 130 | 6.500.000 |
| M8 | 146 | 7.300.000 |
| M9 | 136 | 6.800.000 |

Expected journal effects:

| Posting | Debit theo mô hình | Credit theo mô hình |
|---|---|---|
| M1 | Inventory 2.000.000 | GR/IR 2.000.000 |
| M2 | Không có FI effect trong baseline | Không có FI effect |
| M3 | Không có FI effect trong baseline | Không có FI effect |
| M4 | Consumption, CC4101: 800.000 | Inventory 800.000 |
| M5 | Không có FI effect trong baseline | Không có FI effect |
| M6 | Consumption, OR4100: 1.000.000 | Inventory 1.000.000 |
| M7 | Scrap expense: 200.000 | Inventory 200.000 |
| M8 | Inventory 800.000 | Consumption, CC4101: 800.000 |
| M9 | Consumption, CC4101: 500.000 | Inventory 500.000 |

Đây là mô hình bút toán khái niệm, không phải journal đã quan sát.

Net stock value:

~~~text
6.500.000 + 2.000.000
− 800.000 − 1.000.000 − 200.000
+ 800.000 − 500.000
= 6.800.000 VND
~~~

Net consumption/scrap:

~~~text
CC4101 = 800.000 − 800.000 + 500.000 = 500.000
OR4100 = 1.000.000
Scrap = 200.000
Tổng = 1.700.000 VND
~~~

Receipt value 2.000.000 trừ net expense/consumption 1.700.000 tạo mức tăng stock value 300.000, từ 6.500.000 lên 6.800.000.

### 12.6. Bằng chứng observed cần có khi làm thật

| Kết luận expected | Bằng chứng phải đọc |
|---|---|
| M1 vào QI 40 EA | Material document stock type, plant/SLoc, PO reference |
| M2 chuyển category 30 EA | Source/target quantity, quality-related flow nếu áp dụng |
| M3 không tiêu thụ hàng | Source/target SLoc, cùng valuation dimensions |
| M4 đã bị hủy | Cancellation link M4–M8, accounting reversal |
| M9 mới là issue đúng | Reference/lý do correction và cost center |
| Stock cuối 136 EA | Stock overview cùng thời điểm và đủ bucket |
| Stock value 6.800.000 | Valuation/FI evidence cùng scope/currency |
| OR4100 chịu 1.000.000 | Accounting/order cost assignment |
| 30 EA còn QI | Stock category và trạng thái chất lượng hiện tại |

Chưa có dữ liệu hệ thống thì Observed để trống hoặc ghi “chưa kiểm chứng”. Không biến bảng mô phỏng thành kết quả test thực tế.

### 12.7. Những kết luận sai trong ca

| Kết luận sai | Vì sao sai |
|---|---|
| Có 321 30 EA nên nhận thêm 30 EA từ supplier | Chỉ đổi category của hàng đã có |
| Có 311 25 EA nên doanh nghiệp tiêu thụ 25 EA | Chuyển A sang B trong cùng baseline |
| M5 release blocked nên tăng inventory value 500.000 | Hàng blocked đã nằm trong own valuated stock |
| CC4101 tiêu thụ 26 EA vì có M4 16 và M9 10 | Bỏ sót M8 hủy M4 |
| Tổng cuối 136 EA nên production dùng ngay 136 EA | Còn 30 EA QI; availability cần bằng chứng riêng |
| Receipt M1 tạo supplier payable 2 triệu | Ca GR dùng GR/IR; chưa có invoice/payment |
| Không có FI cho M3 nghĩa là posting thất bại | Transfer trong baseline có thể chỉ quantity update |

## 13. Phương pháp điều tra một movement bất thường

### 13.1. Đi từ sự kiện đến chứng từ

~~~mermaid
flowchart TD
    A["Mô tả sự kiện thực tế"] --> B["Xác nhận material, tổ chức và stock bucket"]
    B --> C["Đọc movement type, reference và quantity/UoM"]
    C --> D["Mở material document và reversal/follow-on"]
    D --> E{"Có tác động valuation theo ngữ cảnh?"}
    E -->|"Có"| F["Đọc accounting lines, currency và cost object"]
    E -->|"Không"| G["Đối chiếu source-target/category và quantity"]
    F --> H["Tách expected với observed"]
    G --> H
    H --> I["Chọn xử lý đúng nguyên nhân và kiểm tra lại"]
~~~

Không bắt đầu bằng câu “movement type nào giúp sửa số này?”. Trước hết xác định số đang sai ở cấp nào và sự kiện đúng là gì.

### 13.2. Bảng khoanh vùng sai lệch

| Quan sát | Kiểm tra trước khi kết luận |
|---|---|
| SLoc thiếu nhưng plant đủ | Transfer sang SLoc khác, stock type khác, filter |
| Plant quantity giảm nhưng hàng còn ở supplier | Special stock O hoặc luồng transfer/ownership |
| Hàng ở kho nhưng own value không tăng | Consignment K, GR blocked hoặc material không value update |
| Stock value tăng nhưng quantity không tăng | Invoice/price adjustment/revaluation trong scope |
| Same movement type nhưng account khác | Valuation class, org/grouping, special stock, account assignment |
| Quantity reverse đủ nhưng value khác dự đoán | Reference, price/period, accounting valuation logic |
| Có document nhưng stock hiện tại không như ban đầu | Follow-on hoặc reversal sau đó, snapshot khác thời điểm |
| Warehouse có task nhưng IM chưa đổi | Integration flow, task/status, event hoặc synchronous/asynchronous update |
| QI chuyển unrestricted nhưng không có FI | Có thể đúng với category transfer trong cùng valuation |
| PO receipt có nhưng kho không tăng | Account-assigned consumption hoặc bucket khác |

Mỗi dòng chỉ gợi ý hướng điều tra, không phải chẩn đoán chắc chắn.

### 13.3. Phiếu bàn giao ngắn

~~~text
System/edition/release:
As-of và posting date range:
Material/plant/SLoc/batch/special stock/valuation type:
UoM/conversion:
Movement document/year/item:
Reference và source/target:
Quantity effect expected:
Value effect expected:
Stock category/ownership effect expected:
Observed material document:
Observed stock balances:
Observed accounting/cost assignment:
Reversal/follow-on:
Nguyên nhân đã chứng minh:
Điểm còn thiếu bằng chứng:
Bước tiếp theo và owner:
~~~

Một kết luận “201 sai” chưa đủ để người khác xử lý. Cần nói rõ sai quantity, cost center, stock bucket, period hay chính mục đích nghiệp vụ.

### 13.4. Cấu hình movement type cần review cả chuỗi

Nếu phát hiện thật sự cần movement type custom hoặc thay control, phải khảo sát update control, reversal, field selection, account grouping và integration liên quan.

Không chỉ copy một mã rồi thay mô tả. Cần chứng minh:

- Nghiệp vụ mới khác mã chuẩn ở điểm nào.
- Quantity/value/category được cập nhật đúng.
- Reversal và follow-on phù hợp.
- Các tài khoản/cost objects đúng.
- App/interfaces được hỗ trợ.
- Báo cáo/warehouse/quality liên quan hiểu đúng mã mới.

Bài này giải thích ảnh hưởng và cách đọc. Nó không yêu cầu tạo movement type mới trên hệ thực.


## 14. Bài tự thực hành

Các bài dưới độc lập với ca INV-M1 và VAL-P1. Không cộng dữ liệu giữa các bài.

### 14.1. Đề A — Category, location và correction

Material MAT-EX-51 tại plant P510:

~~~text
Own valuated stock, standard price 80.000 VND/EA
Không split valuation, không special stock
Không price change, invoice adjustment, FX hoặc posting khác

Ban đầu:
SLoc A unrestricted = 60 EA
SLoc B unrestricted = 0 EA
QI tại A = 20 EA
Blocked tại A = 10 EA
~~~

Các posting:

| Step | Sự kiện |
|---|---|
| A1 | 321: 10 EA QI → unrestricted tại A |
| A2 | 311: 15 EA unrestricted A → B |
| A3 | 201: 12 EA từ B cho cost center |
| A4 | 202: reverse toàn bộ A3, đúng reference |
| A5 | 201: post đúng 8 EA từ B cho cost center |

Dữ kiện: A3 nhập nhầm 12 thay vì 8 EA; A4/A5 là correction hợp lệ. Mọi điều kiện cho category posting đã được đáp ứng theo mô hình.

Yêu cầu:

1. Tính quantity ở từng bucket sau A5.
2. Tính total quantity và stock value cuối.
3. Tính net consumption quantity/value cho cost center.
4. Posting nào không làm thay đổi total quantity và value trong baseline?
5. Cần bằng chứng nào để xác nhận A3 đã bị hủy thay vì vẫn còn hiệu lực?
6. Có thể nói tất cả stock cuối đều unrestricted không?

### 14.2. Đề B — Bình quân gia quyền

Hai nhánh độc lập S và V có cùng dữ kiện đầu:

~~~text
Opening stock = 80 EA
Opening value = 2.400.000 VND
Opening valuation price = 30.000 VND/EA

GR PO = 40 EA × 45.000 VND/EA = 1.800.000 VND
Sau GR, issue 30 EA
Không có nghiệp vụ xen giữa hoặc ngoại lệ valuation
Cùng currency, không thuế/freight/FX
~~~

Nhánh S giữ standard price 30.000 VND/EA. Nhánh V dùng MAP và các giả định đủ cho công thức đơn giản.

Yêu cầu:

1. Tính quantity sau GR và sau issue.
2. Với S, tính inventory value tăng tại GR và price difference theo mô hình.
3. Với V, tính stock value và MAP sau GR.
4. Tính issue value và stock value cuối của mỗi nhánh.
5. Vì sao không lấy trung bình cộng 30.000 và 45.000 để tính MAP?
6. Nêu dữ kiện có thể làm kết quả thực tế khác mô hình này.

### 14.3. Đề C — Hàng ở đâu và thuộc ai?

Mỗi tình huống độc lập:

| Tình huống | Dữ kiện |
|---|---|
| C1 | 25 EA own stock chuyển từ A sang B trong cùng plant, cùng valuation |
| C2 | 25 EA own QI chuyển sang unrestricted, cùng valuation |
| C3 | 25 EA supplier consignment K nằm tại kho doanh nghiệp |
| C4 | 25 EA component được cấp cho subcontractor thành stock O |
| C5 | 103 ghi 25 EA non-valuated GR blocked; mới release 10 EA bằng 105 |
| C6 | Origin acceptance 107 cho 25 EA; sau đó 109 cho cùng 25 EA |

Với mỗi tình huống, trả lời:

~~~text
Quantity thay đổi ở bucket nào?
Có đủ cơ sở suy own inventory value tăng/giảm không?
Có đủ cơ sở suy consumption không?
Bằng chứng nào cần đọc thêm?
~~~

### 14.4. Đề D — Chọn cách điều tra

Một báo cáo cho thấy material “thiếu 20 EA” tại SLoc A. Người dùng đề nghị post initial entry 20 EA.

Dữ kiện:

- Chưa có stock overview đầy đủ.
- Chưa xem SLoc B, QI, blocked hoặc special stock.
- Chưa có biên bản kiểm kê.
- Có một material document transfer trong ngày nhưng chưa mở.
- Báo cáo A lấy lúc 09:00; danh sách movements lấy lúc 16:00.

Yêu cầu:

1. Đã đủ cơ sở post tăng stock chưa?
2. Cần chuẩn hóa snapshot và scope thế nào?
3. Vì sao một receipt “bù” có thể làm báo cáo A đúng nhưng tổng inventory sai?
4. Viết một kết luận điều tra phù hợp với bằng chứng hiện có.

Tự làm trước khi xem kết quả dưới đây.

## 15. Kết quả để tự đối chiếu

### 15.1. Đề A

Diễn biến:

| Sau bước | A unrestricted | B unrestricted | QI | Blocked | Tổng |
|---|---:|---:|---:|---:|---:|
| Đầu | 60 | 0 | 20 | 10 | 90 |
| A1 | 70 | 0 | 10 | 10 | 90 |
| A2 | 55 | 15 | 10 | 10 | 90 |
| A3 | 55 | 3 | 10 | 10 | 78 |
| A4 | 55 | 15 | 10 | 10 | 90 |
| A5 | 55 | 7 | 10 | 10 | 82 |

Đơn vị quantity là EA.

~~~text
Net consumption = 12 − 12 + 8 = 8 EA
Consumption value = 8 × 80.000 = 640.000 VND

Opening value = 90 × 80.000 = 7.200.000 VND
Closing value = 82 × 80.000 = 6.560.000 VND
~~~

A1 và A2 chỉ phân phối lại bucket trong baseline. A3/A4 net bằng 0; A5 là lượng issue đúng còn hiệu lực.

Cần cancellation link của A4 tới A3 cùng material document/year/item và accounting reversal. Hai dòng có quantity bằng nhau nhưng không reference chưa đủ để tự kết luận chúng là một cặp cancellation đúng.

Stock cuối gồm unrestricted 62 EA, QI 10 EA và blocked 10 EA. Không thể gọi cả 82 EA là unrestricted hoặc sẵn dùng.

### 15.2. Đề B

Quantity chung:

~~~text
Sau GR = 80 + 40 = 120 EA
Sau issue = 120 − 30 = 90 EA
~~~

Nhánh S:

~~~text
Inventory value tăng tại GR = 40 × 30.000 = 1.200.000
GR/IR value theo PO = 1.800.000
Price difference theo mô hình = 600.000

Stock value sau GR = 2.400.000 + 1.200.000 = 3.600.000
Issue value = 30 × 30.000 = 900.000
Stock value cuối = 2.700.000 VND
~~~

Nhánh V:

~~~text
Stock value sau GR = 2.400.000 + 1.800.000 = 4.200.000
MAP mới = 4.200.000 / 120 = 35.000 VND/EA
Issue value = 30 × 35.000 = 1.050.000
Stock value cuối = 4.200.000 − 1.050.000 = 3.150.000 VND
~~~

Trung bình cộng hai đơn giá là 37.500, sai vì opening quantity 80 và receipt quantity 40 có trọng số khác nhau.

Kết quả thực tế có thể khác khi có price change, invoice trước receipt, additional costs, FX, split valuation, negative stock, prior-period posting, stock coverage hoặc closing valuation thuộc scope. Khi thấy khác, mở chứng từ để xác định nguyên nhân thay vì đổi công thức tùy ý.

### 15.3. Đề C

| Tình huống | Đối chiếu |
|---|---|
| C1 | A −25, B +25; total quantity/value trong baseline không đổi. Chưa có consumption |
| C2 | QI −25, unrestricted +25; total stock/value trong baseline không đổi. Chưa có receipt mới hoặc consumption |
| C3 | Hàng ở kho nhưng thuộc supplier; không gộp vào own valuated stock. Đọc supplier/special stock và các withdrawal/settlement liên quan |
| C4 | Warehouse own stock giảm ở bucket xuất, stock O tăng theo supplier; provision chưa chứng minh component đã consumption. Đọc component/subcontracting flow |
| C5 | Còn 15 EA non-valuated GR blocked; 10 EA đã release vào bucket đích theo dữ kiện. Không cộng thành 35 EA nhận mới |
| C6 | Cùng 25 EA qua hai giai đoạn; valuation đã xảy ra theo 107 trong luồng. Không coi 109 là thêm lô 25 EA được định giá mới |

Với C5, amount cần price/valuation và chứng từ để tính; đề chỉ cho quantity nên không tự bịa value.

Với C6, cần đọc origin acceptance controls, reference và stock đích. Không suy chỉ từ 107 rằng hàng đã tới kho và có thể dùng ngay.

### 15.4. Đề D

Chưa đủ cơ sở post tăng stock. Cần:

- Chọn cùng as-of và posting date range.
- Mở transfer document để biết source/target, stock type và thời điểm.
- Xem đầy đủ SLoc và các bucket liên quan.
- Đối chiếu physical count cùng scope nếu có bằng chứng kiểm kê.
- Xác nhận quantity không ở trạng thái trung gian hoặc special stock.

Receipt bù 20 EA có thể làm SLoc A trở lại số mong muốn trong khi hàng thật đã chuyển sang B. Khi đó total inventory bị tăng giả 20 EA và value/accounting cũng có thể sai.

Kết luận phù hợp:

~~~text
Chưa xác nhận thiếu stock thực tế. Báo cáo SLoc A và danh sách
movements khác thời điểm; có transfer document chưa được kiểm tra.
Bước tiếp theo là chuẩn hóa snapshot, mở source/target của transfer
và đối chiếu toàn bộ bucket trước khi quyết định correction.
~~~

## 16. Thuật ngữ dùng trong bài

| Thuật ngữ | Nghĩa trong phạm vi bài |
|---|---|
| Goods movement | Sự kiện posting logistics làm thay đổi stock theo chiều liên quan |
| Movement type | Khóa nhận diện/điều khiển nghiệp vụ goods movement |
| Goods receipt | Receipt theo nguồn và bucket của luồng |
| Goods issue | Xuất hàng/tiêu thụ theo mục đích và account assignment |
| Stock transfer | Chuyển stock giữa các điểm tổ chức/địa điểm |
| Transfer posting | Thay đổi stock classification/key theo nghiệp vụ, có thể không có di chuyển vật lý |
| Stock type | Loại tồn như unrestricted, quality inspection, blocked |
| Special stock | Stock quản lý riêng theo owner/mục đích/đối tượng |
| Valuation area | Cấp tổ chức quản lý valuation của material |
| Valuation type | Chiều phân loại trong split valuation nếu được sử dụng |
| Valuation class | Nhóm dữ liệu material tham gia account determination |
| Standard price S | Price control dùng standard price trong mô hình transaction valuation |
| Moving average price V | Price control cập nhật giá bình quân theo value/quantity và quy tắc hệ thống |
| Material document | Bằng chứng logistics của goods movement đã post |
| Accounting document | Bằng chứng các FI postings khi movement liên quan kế toán |
| Reversal/cancellation | Đảo chứng từ/tác động theo reference và phạm vi được ghi |
| Net quantity/value | Kết quả sau khi tính đúng chiều và reference của các posting |
| Stock in transfer/transit | Các bucket trung gian theo quy trình; cần đọc đúng loại và reference |
| Expected | Kết quả dự kiến từ giả định/mô hình |
| Observed | Kết quả đã đọc được từ bằng chứng chỉ rõ |

Khi phân tích movement type, ghi đủ câu: quantity thay đổi ở đâu, value thay đổi theo valuation nào, category/ownership chuyển thế nào và chứng từ nào chứng minh kết luận. Đó là cơ sở để chọn bước xử lý đúng trong MM, FI, CO và logistics.
