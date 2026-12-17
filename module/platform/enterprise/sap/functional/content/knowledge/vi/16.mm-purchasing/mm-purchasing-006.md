# Phân biệt mua hàng tồn kho, vật tư tiêu hao, dịch vụ và tài sản

## 1. Phân loại đúng trước khi chọn trường trên PO

Cùng một máy bơm có thể được mua để dự trữ phụ tùng, cấp thẳng cho một lệnh bảo trì hoặc đưa vào một dự án đầu tư. Một dịch vụ lắp đặt có thể ghi vào chi phí vận hành hoặc được tập hợp cho một tài sản theo chính sách đã được xác nhận. Tên hàng và tên nhà cung cấp không tự quyết định toàn bộ quy trình.

Khi thiết kế mua hàng trên SAP, cần tách hai chiều:

1. **Đối tượng được mua**: hàng hóa có số lượng vật lý, dịch vụ có phạm vi thực hiện, hoặc một gói gồm nhiều thành phần.
2. **Mục đích và nơi nhận giá trị**: tồn kho, chi phí trực tiếp, order/project hay tài sản.

Bốn nhóm trong tên bài hữu ích để tổ chức quy trình, nhưng không phải bốn loại item loại trừ hoàn toàn nhau. Dịch vụ là loại đầu vào; tài sản là một đích kế toán và quản lý vòng đời. Một service item có thể liên hệ cost center hoặc một investment object theo khả năng của hệ thống và thiết kế được duyệt.

Bài học giúp người làm SAP Functional:

- Chọn đúng loại dòng và account assignment theo bản chất nhu cầu.
- Phân biệt physical stock, quantity update, inventory value và expense.
- Hiểu khi nào GR/SES/IR tạo ghi nhận giá trị.
- Đối chiếu PO, nhận hàng/nghiệm thu, hóa đơn và accounting object.
- Tránh ghi chi phí hai lần hoặc vốn hóa sai do chọn trường chỉ để hệ thống cho lưu.

Không có practice context riêng được giao. Các mã ST-01, CON-01, SES-01, AS-01, CC-O và số liệu là ví dụ giả lập của bài, không phải dữ liệu thật hoặc chính sách kế toán mặc định.

## 2. Những câu hỏi quyết định mô hình

Trước khi tạo PR hoặc PO, ghi rõ:

| Câu hỏi | Ý nghĩa thiết kế |
|---|---|
| Mua vật gì hoặc công việc gì? | Material/service, unit, specifications và cách nghiệm thu |
| Có giữ trong kho theo số lượng không? | Inventory management và địa điểm |
| Có giữ giá trị tồn kho không? | Valuated stock hay một mô hình khác |
| Ai sử dụng và chịu chi phí? | Cost center, order, project hoặc object liên quan |
| Có phải acquisition được phép ghi vào tài sản không? | Asset Accounting hoặc investment flow |
| Khi nào nhận và xác nhận? | GR, SES, approval, delivery/performance dates |
| Khi nào giá trị được ghi nhận theo cấu hình? | Valuated/non-valuated GR và IR |
| Có invoice reference và matching nào? | PO-based/GR-based hoặc service flow |
| Có phân bổ nhiều receivers không? | Multiple account assignment và distribution |
| Nền tảng/app có hỗ trợ mô hình này không? | Deployment, release, item categories và APIs |

Người mua hàng không tự quyết định tiêu chuẩn vốn hóa chỉ vì chọn được account assignment Asset. Với khoản có thể là tài sản hoặc expense, bộ phận có thẩm quyền phải xác nhận policy và đối tượng phù hợp. Bài không đặt ngưỡng vốn hóa, thời gian sử dụng hữu ích hay quy tắc thuế cho một quốc gia.

Ngược lại, một quyết định nghiệp vụ đúng vẫn phải được chuyển thành master data, cấu hình và thao tác đúng. Email “mua cho dự án” không tự tạo WBS account assignment trong SAP.

## 3. Bảng so sánh bốn nhóm

| Nhóm | Mục tiêu điển hình | Nhận/xác nhận | Nơi nhận giá trị | Kiểm chính |
|---|---|---|---|---|
| Hàng tồn kho có định giá | Giữ hàng để dùng/bán sau | GR vào stock | Inventory tại receipt; consumption/COGS khi xuất theo flow | Material, quantity/value, valuation, stock segment |
| Vật tư tiêu hao trực tiếp | Cấp thẳng cho nhu cầu cụ thể | GR nếu quy trình yêu cầu | Consumption account và object chịu chi phí | Account assignment, thời điểm valuation, receiver |
| Dịch vụ | Xác nhận công việc đã thực hiện | SES/acceptance hoặc quy trình khác được hỗ trợ | Expense/order/project/asset theo design | Scope, quantity/value accepted, approval, invoice basis |
| Tài sản | Acquisition hoặc đầu tư theo policy | GR/IR, nghiệm thu hoặc investment flow | Asset/AuC hoặc object tập hợp trước settlement | Asset identity, acquisition value, dates và document flow |

Các cột mô tả một số trường hợp phổ biến, không khẳng định:
- Tất cả physical goods đều cần inventory value.
- Tất cả consumables không có material master.
- Tất cả services dùng cùng item category.
- Tất cả assets bắt đầu tăng giá trị ngay khi PO được duyệt.
- Mọi GR đều sinh cùng một FI posting.

Trong mua cho stock thông thường, SAP dùng material master và automatic account determination; mua trực tiếp cho consumption dùng account assignment phù hợp. Cùng material có thể được mua cho stock hoặc trực tiếp cho một mục đích sử dụng. [SAP Learning – Comparing Stock and Consumption Procurement](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/comparing-procurement-processes-for-stock-and-consumption)

## 4. Bốn lớp trường dữ liệu không được trộn

### 4.1. Document type

Document type xác định loại chứng từ cùng các controls của nó, như number range, permitted item categories hoặc lựa chọn workflow theo thiết kế. Nó không tự nói dòng PO đi vào stock hay expense.

Một PO cùng header có thể có nhiều loại items được phép, nhưng khả năng kết hợp và app support phải được kiểm. Không chia PO chỉ vì nhìn có hai labels khác nhau, cũng không ép chung nếu workflow hoặc nghiệp vụ cần tách.

### 4.2. Item category và product type

Item category kiểm soát cách mua và follow-on processing. Product type group hoặc service indicators giúp xác định loại product trong những mô hình tương ứng.

Standard material item, legacy external-service item và lean-service item không phải các tên thay thế tự do. Item category của consignment hoặc subcontracting cũng mang ý nghĩa riêng, không dùng chỉ vì muốn account assignment biến mất.

SAP mô tả item category ảnh hưởng các yêu cầu về material number, account assignment, stock management và GR/IR. Danh sách và khả năng chi tiết phải đọc theo release, nhất là khi chuyển từ external services truyền thống sang lean services. [SAP – Item Category](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/a37eb65334e6b54ce10000000a174cb4.html)

### 4.3. Account assignment category

Account assignment category nói đối tượng nào nhận giá trị và các dữ liệu kế toán bắt buộc. Trong các chuẩn thường gặp:

| Category thường gặp | Ý nghĩa | Đối tượng cần xác nhận |
|---|---|---|
| Để trống trong ordinary stock procurement | Không direct account assignment vào một receiver riêng tại PO | Material/valuation data và automatic accounts |
| K | Cost center | G/L consumption và cost center hợp lệ |
| A | Asset | Asset chính/subnumber phù hợp |
| F | Order | Order/account fields theo design |
| P | Project | WBS/account data theo design |
| U | Unknown | Chỉ trong scenario cho phép xác định sau, không phải fallback bỏ accounting |

Bảng là ý nghĩa phổ biến; app, custom categories và process context có thể giới hạn. Chọn F không tự nói order đó là production hay maintenance đúng; phải kiểm object thực tế và trạng thái.

SAP định nghĩa account assignment category kiểm loại assignment, các accounts được charged và dữ liệu phải cung cấp. Nhiều assignments có thể chia giá trị một item giữa các receivers theo phương thức được hỗ trợ. [SAP – Account Assignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/cd7eb65334e6b54ce10000000a174cb4.html?locale=en-us)

### 4.4. Material type và quantity/value updating

Material type liên hệ với cách quản lý master và stock. Material group là cách phân nhóm business; valuation class liên quan account determination. Ba khái niệm không thay nhau.

Không đổi material type hoặc valuation class để lách một required field của PO. Những thay đổi master/config có thể ảnh hưởng open documents và inventory hiện hữu. Trước hết xác định nhu cầu thuộc mô hình nào.

### 4.5. Ví dụ lỗi do nhầm mã

Trong một số danh sách chuẩn, chữ K có thể xuất hiện với ý nghĩa khác nếu đang nhìn **item category consignment** so với **account assignment cost center K**. Không chọn theo chữ cái mà bỏ tên field.

Tương tự, category A của account assignment không phải một tuyên bố rằng material type tự là Asset. Asset master có miền quản lý riêng. Technical codes chỉ có ý nghĩa khi kèm object và field.

## 5. Mua vào tồn kho có định giá

### 5.1. Đặc trưng

Mục tiêu là nhận hàng vào stock để quản lý quantity và value, rồi sử dụng theo goods issue hoặc bán theo flow. Trong ordinary valuated stock procurement, PO không gắn thẳng một cost center như receiver của expense tại receipt.

Dữ liệu cần có thường gồm material master, plant, storage location khi liên quan, base/order units, valuation data, source/supplier và purchasing conditions. Automatic account determination xác định accounts theo context, không phải purchaser tự nhập inventory G/L cho mọi dòng.

Price control, valuation class và valuation area cần được đọc đúng. Price control S/V không quyết định hàng là service hay asset; nó là lớp valuation của material.

### 5.2. Nhập kho không tự là expense sử dụng cuối cùng

GR tăng inventory trong ví dụ valuated stock. Khi xuất 30 units cho một cost center hoặc order, giá trị tương ứng mới chuyển theo consumption flow.

Không gọi tồn kho còn lại là “đã dùng hết” chỉ vì invoice đã được post hoặc paid. PO/invoice status không tự thay quantity stock.

Một receiving location trên PO direct consumption cũng không tự làm hàng trở thành valuated stock. Địa chỉ nhận hàng và mô hình accounting khác nhau.

### 5.3. Material có thể mua cho stock hoặc direct use

Một motor có material number M-MOTOR và stock valuation data có thể được mua vào kho dự trữ. Cũng có thể mua thẳng cho order OM-EX với account assignment và process được phép.

Material number giúp tái sử dụng specifications và units. Nó không khóa mọi PO vào stock procurement. Ngược lại, một free-text ordinary stock item không đủ cho mọi yêu cầu inventory/valuation vì thiếu material master theo mô hình.

## 6. Vật tư tiêu hao: trực tiếp, không phải mặc nhiên “không có mã”

### 6.1. Direct consumption

Mua trực tiếp cho consumption có account assignment tới object chịu chi phí. Có thể là:
- Hàng có mã material nhưng cấp thẳng cho một cost center.
- Non-stock material master.
- Free-text material trong app/process cho phép.
- Một quantity-managed non-valuated material theo thiết kế.

Receiver là điều cần xác định. “Phòng kỹ thuật dùng” phải thành cost center/order/project thật, đúng company/controlling context và validity.

### 6.2. Material master không bắt buộc trong mọi direct purchase

Khi free-text được hỗ trợ, phải nhập mô tả rõ, material group, quantity/unit, price/price unit và accounting data. Không tạo material master giả chỉ để vượt trường bắt buộc của một app không đúng quy trình.

Nếu app đang dùng không hỗ trợ item/account assignment cần thiết, chọn capability được hỗ trợ hoặc điều chỉnh design. Không đổi nhu cầu từ asset sang cost center chỉ để value help hiện dữ liệu.

### 6.3. NLAG và UNBW khác nhau

Trong standard settings được tài liệu mô tả:
- **NLAG**: không cập nhật inventory quantity/value theo cách stock material; master có thể dùng lại dữ liệu purchasing.
- **UNBW**: quản lý quantity stock nhưng không giữ stock value; costs đi theo account assignment và receipt/invoice control.

SAP mô tả rõ hai material types và quantity/value behavior khác nhau. [SAP Learning – Creating Material Master Records for Purchasing](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-material-master-records-for-purchasing)

Do đó “có tồn số lượng” không tự có nghĩa “có giá trị tồn kho trên balance sheet”. Một báo cáo 200 tờ giấy còn kho theo quantity không tự cho phép nhân với giá PO rồi kết luận đó là financial inventory value nếu đang dùng mô hình UNBW.

Custom material types có thể được thiết lập khác. Đọc quantity/value updating của môi trường, không chỉ description.

## 7. Non-valuated material khác GR non-valuated

Đây là hai thuật ngữ dễ nhầm nhất:

| Khái niệm | Lớp điều khiển | Điều nó nói |
|---|---|---|
| Non-valuated material | Material/stock design | Stock có thể giữ quantity nhưng không giữ inventory value theo model |
| GR non-valuated | PO/item process control | Receipt này không thực hiện value posting tại GR theo flow |

Một PO direct consumption có valuated GR có thể ghi expense tại receipt mà không tạo inventory asset. Vì thế “GR valuated” không đồng nghĩa “nhập vào kho có giá trị”.

Một asset PO có non-valuated GR có thể ghi nhận receipt về logistics nhưng acquisition value chỉ được cập nhật khi IR theo flow. Điều đó không làm máy trở thành một UNBW material.

Để đọc đúng, luôn hỏi:
1. Quantity có được cập nhật vào stock không?
2. Value có được cập nhật vào inventory không?
3. Account/object nào được debit?
4. Value posting xảy ra ở GR, service acceptance, IR hay bước khác?
5. Báo cáo đang nói về material hay về một receipt transaction?

Không dùng một chữ “non-valuated” để kết luận không có chi phí hoặc không cần invoice.

## 8. Thời điểm ghi nhận: PR, PO, GR, SES và IR

### 8.1. PR/PO không tự là actual expense

PR mô tả nhu cầu; PO là chứng từ mua với supplier, quantities, prices và điều khoản. Chúng có thể cập nhật commitments hoặc kiểm ngân sách khi chức năng đó được thiết lập.

Commitment không phải vendor payable, và không tự là actual cost. Không lấy PO value cộng với invoice expense để tính tổng chi phí nếu chúng là các giai đoạn của cùng giao dịch.

PO đã được duyệt cũng chưa chứng minh hàng đã nhận hoặc dịch vụ hoàn tất. Cần evidence riêng cho receipt/acceptance.

### 8.2. Valuated GR cho consumption

Với direct-consumption item có valuated GR, receipt có thể ghi debit consumption account/object và credit GR/IR. Invoice khớp sau đó xóa GR/IR và ghi payable, không debit lại toàn expense.

Nếu invoice cao hơn GR value, phần chênh có thể được xử lý vào consumption/object theo flow và cấu hình. Không giả định chênh của mọi category đều đi cùng một account.

### 8.3. Non-valuated GR cho consumption

Nếu item có non-valuated GR, receipt cập nhật logistics/PO history theo quy trình nhưng không có expense posting tại GR. Invoice mới ghi expense và payable trong ví dụ điển hình.

SAP phân biệt rõ accounting timing: valuated GR ghi vào cost account và GR/IR ở receipt; non-valuated/no GR đưa giá trị vào account khi invoice được post trong scenarios tương ứng. [SAP – Invoices for POs with Account Assignment](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html)

Hai branches cần được test riêng. Không đổi checkbox GR Non-Valuated chỉ để invoice chạy được, vì nó thay timing và reconciliation.

### 8.4. Cutoff và period

Hàng nhận cuối tháng nhưng invoice sang tháng sau có tác động khác giữa hai mô hình. Nếu non-valuated GR khiến accounting chưa có value, quy trình close có thể cần accrual hoặc xử lý khác theo policy đã được xác nhận.

Bài không đưa ra kết luận period-end accounting bắt buộc cho mọi doanh nghiệp. Người Functional cần báo rõ receipt đã có nhưng expense/asset posting đã hay chưa, để owner xử lý cutoff đúng quy trình.

Không tạo invoice giả để lấp expense kỳ. Không backdate chỉ vì muốn một báo cáo bằng nhau.

### 8.5. IR không tự là cash payment

Invoice receipt tạo hoặc cập nhật payable/accounting theo flow. Payment còn có approval, payment run và bank execution. Đã IR chưa có nghĩa supplier đã được trả.

Khi invoice khớp một valuated receipt, đừng cộng amount ở receipt và invoice thành expense gấp đôi. Cần đọc debit/credit accounts, không chỉ danh sách amounts trên PO history.

## 9. Ví dụ ST-01: mua vào kho rồi xuất dùng

### 9.1. Assumptions của ví dụ

Mua 100 EA RM-ST giá 20.000 VND/EA, total 2.000.000. Đây là ordinary valuated stock, material có price control S và current standard 20.000/EA. Tồn đầu bằng 0, GR đầy đủ trước invoice, invoice khớp PO/GR.

Sau receipt, xuất 30 EA cho CC-O theo goods issue hợp lệ. Không tax, freight, exchange differences, price changes hoặc transactions khác. Các account names dưới đây chỉ thể hiện ý nghĩa, không là số G/L bắt buộc.

### 9.2. Goods receipt

~~~text
GR quantity = 100 EA
GR value = 100 × 20.000 = 2.000.000

Nợ tồn kho                 2.000.000
Có GR/IR                   2.000.000
~~~

Tại thời điểm này:
- Stock quantity 100.
- Stock value 2.000.000.
- Expense sử dụng cuối cùng của CC-O chưa phát sinh từ số hàng này.
- GR/IR có credit cần đối chiếu invoice.
- Supplier payable chưa phát sinh từ receipt trong flow giả lập.

### 9.3. Invoice khớp

~~~text
Nợ GR/IR                   2.000.000
Có phải trả supplier       2.000.000
~~~

GR/IR của dòng khớp về 0; payable là 2.000.000. Inventory vẫn 2.000.000 trước GI. Invoice không debit inventory thêm lần hai trong nhánh matched-price đã cho.

Nếu source price hoặc invoice khác standard, cần phân tích differences theo price control/stock coverage và cấu hình. Không thêm những assumptions đó vào ST-01 vì đề ví dụ đang matched.

### 9.4. Xuất 30 EA sử dụng

~~~text
GI value = 30 × 20.000 = 600.000

Nợ chi phí sử dụng, CC-O      600.000
Có tồn kho                   600.000
~~~

Cuối nhánh:

| Chỉ tiêu | Kết quả |
|---|---:|
| Received | 100 EA |
| Issued | 30 EA |
| Stock còn | 70 EA |
| Stock value | 1.400.000 |
| Expense trên CC-O | 600.000 |
| Supplier payable sau IR, chưa payment | 2.000.000 |

Phép kiểm:

~~~text
100 − 30 = 70 EA
1.400.000 inventory + 600.000 consumption = 2.000.000 purchase value
~~~

Không cộng thêm PO 2.000.000 hoặc invoice 2.000.000 vào vế consumption. Chúng không phải costs nguồn mới ngoài giá trị đã được receipt và phân bố.

### 9.5. Cùng RM-ST mua thẳng cho một nhu cầu

Nếu một PO khác dùng RM-ST nhưng gắn account assignment trực tiếp tới CC-O, behavior cần được đọc theo item setup. Không thể chỉ nhìn material master có standard price và kết luận PO đó cũng tăng 100 EA valuated stock như ST-01.

Phải so account assignment, quantity/value updating và document flow của item. Đây là lý do thiết kế không được dựa chỉ vào danh sách material types.

## 10. Ví dụ CON-01: tiêu hao trực tiếp và hai branches GR

### 10.1. Dữ kiện chung

Mua 10 cartridge dùng trực tiếp cho CC-O, giá PO 50.000/EA, order value 500.000. Có thể dùng material master phù hợp hoặc free-text trong process cho phép.

Nhận 6 EA, invoice cho đúng 6 EA với giá 55.000/EA:
- GR basis 6 × 50.000 = 300.000.
- Invoice value 6 × 55.000 = 330.000.
- Price difference 30.000.
- Còn 4 EA chưa nhận, không có giao dịch khác.

Chọn expense/object assignment đúng cho CC-O. Ví dụ giả định phần chênh hợp lệ được chấp nhận và ghi vào cùng consumption object theo setup; không có tolerance block hay cost khác cần xử lý.

### 10.2. Branch A: valuated GR

Tại receipt:

~~~text
Nợ chi phí cartridge, CC-O   300.000
Có GR/IR                    300.000
~~~

Không tăng ordinary valuated inventory của cartridge trong branch direct consumption này. Dòng expense đã nhận giá trị trước invoice.

Tại IR:

~~~text
Nợ GR/IR                    300.000
Nợ chi phí cartridge, CC-O    30.000
Có phải trả supplier        330.000
~~~

Expense cumulative 330.000, không phải 630.000. GR/IR của six received/invoiced units về 0.

### 10.3. Branch B: non-valuated GR

Branch này là bản sao riêng, không cộng với A.

Receipt 6 EA ghi history/logistics theo flow nhưng không tạo value journal ở GR. Tại IR:

~~~text
Nợ chi phí cartridge, CC-O   330.000
Có phải trả supplier        330.000
~~~

Cumulative expense sau IR cũng 330.000 theo assumptions, nhưng thời điểm ghi nhận khác. Không có một GR/IR credit 300.000 từ receipt non-valuated của branch này để xóa như A.

### 10.4. So branches ở hai thời điểm

| Chỉ tiêu | A: valuated GR | B: non-valuated GR |
|---|---:|---:|
| Quantity received trước IR | 6 | 6 |
| Expense ngay sau GR | 300.000 | 0 theo flow ví dụ |
| Expense thêm tại IR | 30.000 | 330.000 |
| Expense cumulative sau IR | 330.000 | 330.000 |
| Payable sau IR | 330.000 | 330.000 |
| Quantity còn nhận | 4 | 4 |

Bốn units còn lại tương ứng remaining PO value 4 × 50.000 = 200.000 theo giá gốc. Đây không phải actual expense đã phát sinh trong dữ kiện. Commitment/report behavior cụ thể phải đọc theo chức năng được dùng.

Nếu receipt và invoice nằm hai kỳ khác nhau, bảng timing này giúp xác định cái đã post, không thay quy trình accrual của doanh nghiệp.

### 10.5. Vì sao không dùng checkbox để chữa sai receiver?

Nếu CC-O bị sai, chuyển GR sang non-valuated không tự làm receiver đúng. Nó chỉ thay lúc value được ghi. Nếu đã có valuated receipt, không được mặc định đổi category/object của PO rồi mọi journal cũ tự đổi theo.

Cần xử lý document và account-assignment correction bằng supported flow, có approval và readback. Không sửa table trực tiếp hoặc tạo một offset vô danh để che nguồn sai.

## 11. Dịch vụ: cần scope, đơn vị thực hiện và evidence nghiệm thu

### 11.1. Dịch vụ không đi qua kho hàng theo cùng nghĩa

Một dịch vụ bảo dưỡng 12 giờ không tạo “12 giờ inventory available” như 12 vòng bi. Tuy vậy, SAP có thể tạo GR document từ service acceptance trong mô hình dịch vụ. Đây là receipt event trong chuỗi mua hàng, không phải bằng chứng có hàng vật lý cần shelf/bin.

Thông tin cần có:
- Service scope/deliverable.
- Unit như H, EA hoặc đơn vị đo công việc phù hợp.
- Performance period.
- Rate/price unit hoặc limit.
- Account assignment.
- Người xác nhận thực hiện và người approval.
- Reference supplier/PO/item/SES.
- Invoice basis.

Không mua dịch vụ bằng một material line tùy ý chỉ để bỏ qua nghiệm thu, nếu design yêu cầu service acceptance. Ngược lại, không phải mọi loại service đều bắt buộc cùng SES flow; phải chọn scenario được hỗ trợ và policy.

### 11.2. External services truyền thống và lean services

Trong mô hình external services truyền thống, có thể gặp service specifications và service item category tương ứng. Lean services sử dụng product type group Service và những item/process controls được giải pháp cung cấp; planned và unplanned/limit services có cách khai báo riêng.

SAP Learning mô tả planned lean services có thể dùng service product master hoặc free short text cùng product type group Service. Limit items có expected value, overall limit và performance period trong phạm vi được hỗ trợ. [SAP Learning – Procurement of Services Process Steps](https://learning.sap.com/courses/detailing-service-purchasing-and-recording/carrying-out-procurement-of-services-process-steps_d7e7ed75-95a3-4392-a4eb-ef66728bdad7)

Không khẳng định mọi service PO đều dùng item category D. Cũng không lấy một app lean services để xử lý mọi legacy external-service item. Field codes, app support và availability phụ thuộc deployment/release.

### 11.3. Planned service và limit

Planned service có mô tả/quantity/rate đủ để đặt trước. Limit service cho phép ghi actual scope về sau trong điều kiện có kiểm soát. Overall limit không phải cho phép supplier invoice bất kỳ amount không evidence.

Expected value và overall limit có chức năng khác nhau theo process. Không dùng expected value làm actual accepted amount. Test vượt limit và phần đã accepted trước đó trong cumulative scope.

Nếu procurement model cho phép invoice trực tiếp không SES/GR, cần ghi rõ control thay thế và conditions. Không áp nguyên prerequisites SES cho branch không dùng SES, hoặc bỏ GR indicator chỉ để né một lỗi setup.

### 11.4. SES là record thực hiện, approval là một bước riêng

SES được lưu chưa tự là approved. Khi flow yêu cầu approval, cần người có trách nhiệm xác nhận quantity và chất lượng. PO approval trước mua không thay việc dịch vụ đã hoàn thành.

Trong lean-services flow được SAP mô tả, approved SES có thể tạo GR document và cho phép tiếp tục invoice processing. Cần giữ process flow, không ghi thêm GR thủ công cho cùng service nếu background đã tạo. [SAP – Manage Service Entry Sheets, Lean Services](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/4ac8acf820ad41a8a5841420085ba68d.html)

Revoke/withdraw không có cùng điều kiện ở mọi trạng thái. Khi đã có follow-on documents, correction cần đọc cả flow thay vì xóa SES hoặc hủy một journal riêng lẻ.

## 12. Ví dụ SES-01: nghiệm thu một phần và invoice

### 12.1. Dữ kiện

PO planned service 20 H × 200.000/H = 4.000.000 cho order OM-SVC. Đây là order nhận chi phí theo design của ví dụ, không phải asset hoặc ordinary inventory.

Supplier thực hiện và được chấp nhận 12 H, amount 2.400.000. Tám giờ còn lại chưa thực hiện. Branch dùng lean service với SES approval, valuated receipt và IR khớp accepted value. Không tax, rate difference hoặc khoản khác.

### 12.2. Trước approval

SES draft/in approval chưa tự chứng minh service receipt/accounting đã post. Có thể có commitments từ PO, nhưng actual value của receipt chỉ được kết luận từ status và documents của flow.

Approver cần xem performance period, quantity, rate, scope và evidence. Không approve chỉ vì PO còn ngân sách.

### 12.3. Sau approval và generated receipt

Ý nghĩa kinh tế giả lập:

~~~text
Accepted value = 12 × 200.000 = 2.400.000

Nợ chi phí service, OM-SVC   2.400.000
Có GR/IR                    2.400.000
~~~

Sau đó invoice khớp:

~~~text
Nợ GR/IR                    2.400.000
Có phải trả supplier        2.400.000
~~~

Actual service cost vẫn 2.400.000, không 4.800.000. Hai stages receipt và invoice không tạo hai lần service performed.

### 12.4. Quantity/value còn lại

~~~text
Planned = 20 H
Accepted = 12 H
Còn theo PO = 8 H

Remaining planned value = 8 × 200.000 = 1.600.000
~~~

Chưa có actual expense 1.600.000 từ tám giờ đó trong dữ kiện. Không đóng PO chỉ vì một invoice đã match, trừ khi business đồng ý kết thúc phần còn lại và điều chỉnh đúng status/commitment theo quy trình.

### 12.5. Duplicate hoặc invoice vượt nhận

Nếu gửi lại SES-01 business reference, không tạo thêm accepted 12 H hoặc GR 2.400.000. Technical message mới không tự là một service event mới.

Nếu invoice 20 H trong khi chỉ 12 H được accepted, phải xử lý theo invoice verification/tolerances và design. Không tăng SES lên 20 để invoice khớp khi chưa thực hiện. Invoice bị payment block và invoice bị từ chối/posting error có thể là các kết quả khác nhau; ghi actual status, không giả định mọi mismatch đều bị cấm lưu.

## 13. Mua tài sản: đích giá trị và dữ liệu vòng đời

### 13.1. Không phân loại asset chỉ theo giá mua

Một thiết bị đắt chưa tự là fixed asset trong mọi policy; một phần phụ tùng hoặc một chi phí lắp đặt có thể cần đánh giá khác. Bộ phận kế toán tài sản cần chốt acquisition/capitalization treatment.

Bài không đưa ngưỡng pháp lý hay useful life. Những decisions đó là inputs phải được cung cấp trước khi cấu hình và test.

Cần xác định:
- Direct acquisition cho asset đã sẵn sàng theo flow.
- Asset under Construction hoặc investment object tập hợp trước.
- Expense vận hành/sửa chữa.
- Các components trong một bundle có cần tách riêng.
- Asset classes và depreciation areas/ledger scopes liên quan.

### 13.2. Asset master khác material master

Material có thể mô tả hàng mua và purchasing/logistics attributes. Asset master nhận acquisition value, quản lý depreciation và các thông tin vòng đời trong FI-AA.

Một material serial number hoặc equipment number không tự là asset main/subnumber. Chúng có thể có liên hệ theo design, nhưng cần mapping và evidence. Không gắn asset bằng tên description giống thiết bị.

Asset đặt cost center trong master không tự biến PO category A thành K. Cost center phục vụ các mục đích liên quan trong asset lifecycle, không thay acquisition receiver là asset.

### 13.3. Direct asset acquisition với A

Trong flow tiêu biểu, account assignment A yêu cầu asset identity phù hợp, company code và các dữ liệu kế toán liên quan. GR có thể valuated hoặc non-valuated theo process control.

Một asset master được tạo trước không tự đã có acquisition value. PO cũng không tự vốn hóa. Cần receipt/invoice postings theo setup.

Nếu asset chưa sẵn sàng để ghi nhận theo direct flow, không dùng A chỉ để PO cho lưu. Có thể cần AuC/investment flow; phải chốt thiết kế thay vì chọn receiver ngẫu nhiên.

### 13.4. Technical clearing trong S/4HANA

Các bút toán asset trong bài sẽ trình bày theo ý nghĩa kinh tế. Trong S/4HANA, integrated acquisition có thể được tách operational và valuating parts, sử dụng technical clearing cùng các document/ledger structures liên quan.

SAP mô tả technical clearing cho integrated asset acquisition và cách tách các phần của giao dịch. Không bắt một giao dịch asset phải chỉ có hai FI lines đúng như bảng giảng giải. [SAP – Asset Accounting Integration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d56edf94353d4beeabb7f9b90adf081a/aff0cc53a8b77214e10000000a174cb4.html)

Reviewer cần reconcile net acquisition value và clearing trong đúng ledger/currency, đồng thời giữ technical documents.

## 14. Ví dụ AS-01: asset acquisition và timing

### 14.1. Assumptions

Một máy được policy của ví dụ xác nhận ghi nhận trực tiếp vào asset AS-01. PO quantity 1, net price 200.000.000. Invoice sau receipt là 205.000.000; phần chênh 5.000.000 hợp lệ và được phép đưa vào acquisition value theo assumptions.

Không tax, freight khác, cash discount, exchange differences hoặc depreciation trong bài. Asset master, company và các controls đã được chuẩn bị phù hợp. Hai branches là bản sao riêng.

### 14.2. Branch A: valuated GR

Receipt ghi acquisition theo basis PO:

~~~text
Nợ acquisition value của AS-01  200.000.000
Có GR/IR                       200.000.000
~~~

Invoice:

~~~text
Nợ GR/IR                       200.000.000
Nợ acquisition value AS-01        5.000.000
Có phải trả supplier           205.000.000
~~~

Net acquisition value sau invoice 205.000.000, payable 205.000.000. Các dòng là economic summary; technical clearing/documents của solution phải được đọc riêng.

SAP Learning mô tả valuated GR cho asset có capitalization/acquisition effect ở receipt và invoice differences có thể điều chỉnh asset value trong flow tương ứng. [SAP Learning – Asset Procurement with Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-valuated-goods-valuated-goods_fb1f621d-4b67-4de2-9ff3-1e0e64c3b703)

### 14.3. Branch B: non-valuated GR

Receipt có record logistics nhưng không tạo acquisition posting tại GR trong flow ví dụ. Invoice ghi:

~~~text
Nợ acquisition value AS-01    205.000.000
Có phải trả supplier         205.000.000
~~~

SAP mô tả nhánh non-valuated GR không có GL posting/capitalization tại receipt và acquisition được ghi khi invoice trong flow này. [SAP Learning – Asset Procurement with Non-Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-non-valuated-goods_e2eee1ef-63be-42e7-9ff2-5717603d9236)

Hai branches có net acquisition sau IR bằng nhau theo assumptions, nhưng timing trước IR khác. Không cộng 200.000.000 receipt ở branch A với 205.000.000 invoice thành asset 405.000.000.

### 14.4. Không tự tính depreciation

Acquisition value 205.000.000 chưa đủ để tính depreciation. Cần asset class, depreciation key, useful life, value dates, areas và policy. Không lấy ngày PO hoặc ngày payment làm depreciation start mặc định.

Capitalization date, asset value date, in-service date và posting date có liên hệ nhưng không được coi cùng một trường. Readback phải nói rõ ngày nào được hệ thống xác định và theo rule nào.

### 14.5. Không sửa category sau posting để phân loại lại lịch sử

Nếu máy đã bị mua sai vào CC-O và expense đã post, đổi PO field sang A không tự chuyển expense cũ vào asset. Cần đánh giá correction của logistics, invoice và FI-AA theo supported process, cùng approval và evidence.

Tương tự, một acquisition sai asset number không được “sửa báo cáo” bằng cách đổi description. Receiver cần đúng technical ID và document flow.

## 15. Asset under Construction và investment object

### 15.1. Khi chưa dùng direct acquisition

Một hệ thống hoặc công trình có thể cần tập hợp nhiều khoản mua, lắp đặt và chi phí khác trước khi chuyển vào completed asset theo thiết kế đã được duyệt. SAP hỗ trợ các cách quản lý AuC trực tiếp hoặc qua investment measure như order/WBS trong những solutions tương ứng.

Không coi mọi PO gắn WBS là expense cuối cùng. WBS có thể là object tập hợp trước settlement. Cũng không coi mọi WBS là investment: phải đọc project/investment setup và receiver thật.

SAP phân biệt direct capitalization với acquisitions qua AuC và các investment measures. Đường đi được chọn phải phù hợp business scenario và cấu hình. [SAP – Acquisition in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/16d44e52ecbacc71e10000000a44176d.html)

### 15.2. Ví dụ INV-P độc lập

Dự án đầu tư INV-P được design xác nhận tập hợp:
- Thiết bị: 200.000.000.
- Dịch vụ lắp đặt: 20.000.000.
- Tổng đủ điều kiện chuyển trong phạm vi ví dụ: 220.000.000.

Các costs có thể đi qua WBS/order và AuC theo configuration được hỗ trợ. Sau completion và settlement hợp lệ, 220.000.000 chuyển tới completed asset nhận. Không cộng 220.000.000 source cost với 220.000.000 settlement để báo acquisition 440.000.000.

Đây là nhánh riêng với AS-01, không cộng thành một máy 425.000.000. Các con số minh họa transfer của giá trị đã có, không thêm source expense mới.

### 15.3. Service có thể là một phần investment

Dịch vụ lắp đặt vẫn là service về cách mô tả, nghiệm thu và invoice. Việc nó đi expense hay được đưa vào investment value là quyết định kế toán và design của object nhận.

Không cần đổi service thành material stock line chỉ để vốn hóa. Cũng không được vốn hóa mọi service của supplier lắp đặt mà không có xác nhận phạm vi đủ điều kiện. Một hợp đồng có thể có cả phần thiết lập và vận hành định kỳ, cần tách items hoặc phân bổ theo căn cứ rõ.

### 15.4. Settlement và completed asset

Khi model dùng AuC/investment object, cần kiểm source costs, receiver rules, phần đã settled, phần chưa settled và trạng thái completion. Giá trị ở object nguồn và giá trị ở asset nhận không được cộng hai lần trong report tổng.

Không tự đặt completed asset hoặc depreciation start từ ngày invoice nếu design chưa cho. Nếu chỉ mới có costs tập hợp, báo đúng trạng thái đó.

Nếu dùng Central Asset Accounting hoặc một kiến trúc đặc biệt, flow còn có thể khác direct asset PO tại local system. Phải xác nhận nơi quản lý asset và nơi posting; không áp ví dụ integrated acquisition cho mọi landscape.

## 16. Multiple account assignment

### 16.1. Chia một item cho nhiều receivers

Một PO consumption 10.000.000 có thể được phân cho CC-A 60% và CC-B 40% nếu item/scenario hỗ trợ. Cần biết distribution theo quantity, percentage hay amount, cùng rule cho partial receipts/invoices.

Không chỉ nhập hai receivers và kỳ vọng hệ thống tự hiểu 50:50. Tổng tỷ lệ/quantity/value phải đầy đủ theo chosen method. Các receivers phải hợp lệ trong organizational context và thời gian.

### 16.2. Ví dụ MAA-01

PO 100 EA × 100.000 = 10.000.000, valuated GR, phân bổ proportional:
- CC-A: 60%.
- CC-B: 40%.

Nhận và invoice khớp 40 EA:

~~~text
Value nhận = 40 × 100.000 = 4.000.000
CC-A = 4.000.000 × 60% = 2.400.000
CC-B = 4.000.000 × 40% = 1.600.000
~~~

Tại valuated receipt, tổng expense là 4.000.000 chia hai objects. Invoice match chuyển GR/IR sang payable, không ghi thêm expense 4.000.000.

Nếu branch dùng non-valuated GR, distribution của expense được kiểm tại IR theo rule và dữ liệu phù hợp. Hai timing branches không được cộng.

### 16.3. Proportional khác progressive distribution

Một distribution theo amount có thể xử lý partial value theo proportional hoặc fill-up/progressive behavior trong scenarios hỗ trợ. Ví dụ một account assignment được điền đầy trước rồi mới receiver kế tiếp sẽ khác 60:40 cho mỗi partial receipt.

SAP mô tả distribution và partial receipt/invoice controls, bao gồm proportional và progressive approaches, cùng những giới hạn sau các postings. Cần đọc settings thực tế trước khi so từng receiver. [SAP – Entering Account Assignments](https://help.sap.com/docs/SAP_ERP/967e1c2a6a8c4183b7e07d28e7574445/b47db65334e6b54ce10000000a174cb4-103.html)

Không gọi kết quả khác 60:40 là sai ngay nếu item đang được thiết kế fill-up. Ngược lại, nếu policy đòi proportional, fill-up không được coi là đúng chỉ vì total bằng nhau.

### 16.4. Invoice difference và partial sequence

Nếu invoice giá khác receipt, phải kiểm cách additional value phân vào receivers, không chỉ total payable. Nếu invoice khớp total nhưng bị charge toàn vào CC-A thay vì 60:40 theo design, total FI vẫn cân nhưng cost center report sai.

Giữ account-assignment item numbers, distribution method và source reference. Không join mọi invoice line với hai receivers rồi cộng duplicated amount.

### 16.5. Giới hạn capability

Multiple assignment không được hỗ trợ giống nhau cho mọi item category, stock scenario, assets hoặc API. Kiểm release/app và accounting rules. Không lấy việc một consumption item K có hai receivers để chứng minh asset item A hoặc stock transfer có cùng khả năng.

Chỉ chọn nhiều receivers khi có căn cứ nghiệp vụ. Một item mô tả cả hàng vào kho và chi phí trực tiếp thường cần tách scope rõ; đừng dùng multiple assignment như công cụ trộn hai quantity/value models không tương thích.

## 17. Chọn mô hình cho một nhu cầu hỗn hợp

### 17.1. Cùng supplier không có nghĩa cùng loại posting

Supplier cung cấp một máy, gói lắp đặt và vật tư vệ sinh định kỳ. Có thể cần các items khác nhau vì:
- Asset identity khác cost center receiver.
- Service acceptance khác goods receipt.
- Performance period khác delivery date.
- Capitalization treatment khác operating expense.
- Approver và evidence khác.
- Tax hoặc commercial conditions có thể khác trong thực tế.

Không gộp một dòng “gói thiết bị” nếu sự gộp đó làm mất cách nghiệm thu hoặc phân loại giá trị. Nhưng cũng không tách tùy tiện để tránh approval threshold; thiết kế phải theo bản chất nhu cầu và policy.

### 17.2. Spare parts: ba hướng khác nhau

| Nhu cầu | Hướng cần đánh giá |
|---|---|
| Mua 10 phụ tùng để dự trữ | Valuated stock hoặc model quantity/value được design chấp nhận |
| Mua một phụ tùng cấp thẳng OM-REPAIR | Direct consumption tới order nếu phù hợp |
| Phụ tùng thuộc một acquisition/investment được xác nhận | Asset/investment treatment theo policy và scenario |

Tên “phụ tùng” không tự quyết định expense. Thời gian giữ trong kho cũng không tự quyết định asset capitalization. Cần use case và policy owner.

### 17.3. Laptop: material, expense hay asset?

Laptop có thể có material master/catalog item để quản lý purchasing; asset master để theo dõi acquisition; serial/equipment hoặc một hệ thống quản lý thiết bị khác để vận hành. Đây là các lớp khác nhau.

Nếu policy xác nhận expense trực tiếp, account assignment cost center có thể phù hợp. Nếu policy xác nhận fixed asset, cần asset/investment flow. Không đưa ra một giá tiền phổ quát để chọn nhánh.

Có mã material không cấm asset assignment trong process hỗ trợ. Có serial number không tự vốn hóa. Có asset number không tự sinh receipt hoặc invoice.

### 17.4. Giấy in quantity-managed non-valuated

Một doanh nghiệp có thể muốn quản lý số lượng giấy nhưng không giữ material inventory value. Model UNBW/custom tương tự có thể phù hợp trong scope được design.

Điều đó khác:
- Ordinary valuated stock, nơi unused quantity còn value.
- NLAG/free-text direct consumption, không quản lý stock quantity theo cùng cách.
- Non-valuated GR checkbox, chỉ thay timing của một receipt flow.

Bằng chứng cần là quantity/value update của material type và actual postings, không phải nhãn “vật tư văn phòng”.

### 17.5. Subscription, cloud service và các khoản trả trước

Những purchases này có thể liên quan service period, accrual/prepayment, intangible hoặc policy khác. Không chọn Asset chỉ vì dùng nhiều kỳ, hoặc expense toàn bộ chỉ vì là invoice của dịch vụ.

Trong phạm vi bài, ghi chúng là trường hợp cần design bổ sung. Cần đúng business object, acceptance/invoice control và accounting policy; không mở rộng ví dụ SES 12 H thành một quy tắc cho mọi subscription.

## 18. Master data và cấu hình cần phối hợp

### 18.1. Material/service master

Kiểm material/product type, units, material group, purchasing views và các attributes liên quan quantity/value. Với service product, xác nhận product type group thực sự là Service trong process dùng lean services.

Một description “Service” trong material text không thay product type. Một account assignment A không sửa một item category không được hỗ trợ.

### 18.2. Organizational context

Plant, company code, purchasing organization, controlling area, valuation area và receiver context có quan hệ nhưng không đồng nghĩa. Một cost center hoặc asset cùng tên ở company khác không thể được chọn tùy ý.

Kiểm validity và status của cost center/order/project/asset. Một receiver tồn tại không tự có nghĩa đang được phép nhận posting.

### 18.3. Account determination

Ordinary stock cần inventory/offset/GR/IR accounts theo automatic determination. Consumption cần expense G/L và receiver phù hợp; giá trị có thể được default nhưng vẫn phải kiểm đúng semantics. Asset accounts còn liên hệ asset class và FI-AA integration.

Không dùng account number từ demo làm cấu hình chuẩn. Không đổi valuation class chỉ để làm G/L thành một account được user mong muốn nếu bản chất material khác.

Các defaults hỗ trợ data entry, không thay review. Một default cost center từ user profile có thể sai cho nhu cầu hôm nay.

### 18.4. Process control

Đọc các indicators và controls liên quan:
- GR expected.
- IR expected.
- GR non-valuated.
- GR-based invoice verification hoặc basis khác.
- Delivery completed/final invoice theo ý nghĩa và scenario.
- Service entry requirement trong flow được dùng.
- Account-assignment distribution và partial processing.
- Tolerances và invoice blocks.
- Approval workflow và roles.

Không đặt tất cả checkbox giống nhau cho stock, consumption, service và asset. Cần map từng setting tới behavior muốn có.

### 18.5. Deployment và app support

Một account assignment được customizing cho phép chưa chắc xuất hiện hoặc được xử lý giống nhau trong mọi Fiori app/API của release. Nếu field không available, kiểm capability và app phù hợp.

Public Edition sử dụng configuration activities và released extensibility; on-premise/private có những công cụ khác. Không dùng transaction của một release như chỉ dẫn bắt buộc cho mọi platform.

Trong thiết kế, ghi app/interface thực sự tạo PR/PO, nhận hàng/SES và invoice. Chỉ test trên một app rồi áp kết luận cho toàn integrated flow là thiếu evidence.

## 19. Approval và phân tách trách nhiệm

### 19.1. Nhu cầu, cam kết và thực hiện

PR/PO approval xác nhận nhu cầu hoặc cam kết mua trong scope policy. GR xác nhận hàng nhận, SES/acceptance xác nhận service đã làm. Invoice verification xác nhận invoice nội dung/giá/accounting. Payment là bước tiếp.

Không cho người duyệt PO tự động là người đã xác nhận mọi service. Không coi một receipt được tạo tự động là evidence vật lý độc lập nếu source confirmation chưa được kiểm.

### 19.2. Asset review cần tham gia đúng lúc

Nếu mua asset, cần asset accounting review trước khi transactions làm phát sinh acquisition sai. Asset number, class, company, dates và intended use phải được xác nhận.

Không đợi invoice mới hỏi toàn bộ acquisition là expense hay asset nếu PO/GR đã post theo model khác. Khi chưa đủ dữ liệu, giữ exception hoặc bước phê duyệt theo quy trình thay vì điền U/Unknown vô thời hạn.

### 19.3. Budget và authority

Budget availability/commitment không tự quyết định account classification. Có ngân sách cost center không biến một investment thành operating expense. Một dự án còn budget cũng không làm mọi supplier cost đủ điều kiện vốn hóa.

Tuyến phê duyệt có thể dùng account assignment và category; cần test thay category/receiver có reapproval hoặc control phù hợp. Không đổi từ A sang K để làm threshold hoặc approver dễ hơn.

### 19.4. Negative tests

Test:
- Receiver sai company hoặc hết validity.
- Account không phù hợp category.
- Creator tự nghiệm thu/approve ngoài policy.
- Invoice vượt quantity accepted.
- Asset chưa được chuẩn bị.
- Service không có scope/performance evidence.
- Thiếu account assignment cho item bắt buộc.

Kết quả có thể là error, block hoặc exception theo solution/design. Ghi actual state; không gọi mọi tình huống “bị từ chối” nếu document đã posted nhưng chỉ payment-blocked.

## 20. Truy chứng từ và đối chiếu giá trị

### 20.1. Bộ khóa cần giữ

Mỗi item cần PR/PO number và item, receiver/account-assignment item, material/service/asset IDs, plant/company context, quantities/units, price unit, currency và dates.

Với receiving, giữ material document/year/item hoặc SES/item và generated GR. Với invoice, giữ invoice document/fiscal year, accounting reference và quantity/value. Với asset/investment, giữ acquisition/settlement documents và asset/item receiver.

Một amount đúng không đủ nối hai documents nếu có nhiều items cùng giá. Một header ID không đủ nếu report join một-nhiều gây nhân đôi.

### 20.2. Tách quantity và value bridge

| Mô hình | Quantity bridge | Value bridge |
|---|---|---|
| Stock ST-01 | 100 received − 30 issued = 70 stock | 2.000.000 receipt = 1.400.000 stock + 600.000 consumption |
| Direct CON-01 | 6 received/invoiced, 4 còn | Expense cumulative 330.000 theo timing branch |
| Service SES-01 | 20 planned − 12 accepted = 8 còn | Accepted cost 2.400.000, không cộng invoice lần hai |
| Asset AS-01 | Một machine nhận theo evidence | Net acquisition 205.000.000, timing theo GR setup |
| Investment INV-P | Deliverables theo scope | 220.000.000 source chuyển receiver, không thêm cost mới |

Không tổng hợp tất cả rows thành một giá trị inventory chung. Chúng là các ví dụ độc lập và các loại balances khác nhau.

### 20.3. Commitment, actual, liability và cash

PO commitment, actual expense/asset, AP liability và cash payment là những dimensions khác nhau:
- Commitment nói phần mua chưa được xử lý theo flow và chức năng budget.
- Actual cost/acquisition nói value đã ghi vào object.
- AP nói obligation với supplier.
- Cash nói payment thực tế.

Một report tổng hợp phải đặt tên measures rõ. Cộng bốn measures vào một cột “total spent” có thể đếm cùng purchase nhiều lần.

### 20.4. Reversal và corrections

Nếu sai receipt, reverse đúng source movement khi điều kiện cho phép và xử lý follow-on documents theo design. Nếu sai SES đã có GR/invoice, đọc conditions revoke/reversal của solution. Nếu sai asset acquisition, phối hợp FI-AA với purchasing/invoice flow.

Không xóa old documents khỏi evidence. Reversal tạo đường truy giải thích net quantity/value. Ghi original, reversal và corrected references.

### 20.5. Không tạo source cost lần hai ở invoice

Đây là phép kiểm chung quan trọng:
- Stock GR đã tăng inventory; matched IR xóa GR/IR, không tăng inventory thêm lần hai.
- Valuated consumption GR đã ghi expense; matched IR không ghi expense full lần hai.
- Approved service receipt đã ghi cost trong ví dụ; invoice match không tạo service cost mới.
- Valuated asset GR đã ghi acquisition; IR chỉ thêm adjustment hợp lệ, không cộng full invoice ngoài receipt.
- Non-valuated branches có timing khác, nên phải đọc setup trước khi kết luận.

Nếu receipt và invoice cùng hiển thị amount trong PO history, đó không phải bằng chứng duplicate expense. Đọc accounts, signs và clearing.

## 21. Chẩn đoán lựa chọn sai

### 21.1. Hàng có mã nhưng không tăng stock

Kiểm PO account assignment và material quantity/value settings. Có mã không bảo đảm mua cho stock; item có thể direct consumption đúng thiết kế.

Nếu yêu cầu business là stock, cần xem procurement/item model có bị chọn sai không. Không thêm receipt tay không reference để bù stock trước khi xử lý transaction đã post.

### 21.2. Free-text item đòi cost center

Có thể app/process yêu cầu account assignment cho direct consumption. Xác nhận receiver phù hợp; không điền một cost center ngẫu nhiên.

Nếu thực sự cần ordinary stock, cần material master và process phù hợp. Không bỏ category để hệ thống tự hiểu nơi nhận value.

### 21.3. Có stock quantity nhưng inventory value bằng 0

Kiểm non-valuated material/special stock design, quantity/value updating và financial posting. Không tự gọi dữ liệu lỗi hoặc missing price.

Nếu model là UNBW, quantity-managed stock và consumption accounting có thể là kết quả đúng. Nếu requirement là valuated stock, cần design/master correction, không nhập price ở một field bất kỳ rồi kỳ vọng historical value được tạo.

### 21.4. GR không có FI document

Kiểm GR non-valuated, stock/ownership, movement financial relevance và document status. Non-valuated GR của CON-01 B hoặc AS-01 B là expected trong ví dụ.

Ngược lại, nếu valuated receipt được expected mà accounting lỗi, cần log và interface/account determination. “Không có FI” có nhiều nguyên nhân; không chuyển checkbox để che.

### 21.5. Cost center expense bị nhân đôi

Kiểm total report có cộng receipt amount và invoice amount mà không đọc GR/IR chưa. Với CON-01 A, expense đúng 300.000 + 30.000 = 330.000, không 630.000.

Nếu journal thực sự debit expense full hai lần, tra duplicate receipt/invoice hoặc posting sai. Không chỉ sửa report khi subledger đã sai.

### 21.6. Service invoice không khớp quantity

Tách planned, performed, accepted và invoiced quantity. SES draft không tự là accepted. Tolerances có thể cho posting kèm block hoặc một behavior khác; ghi actual.

Không tăng accepted hours để làm invoice hết block khi work chưa performed. Sửa supplier invoice hoặc acceptance evidence theo kết quả thật.

### 21.7. Asset value tăng gấp đôi

Kiểm economic net effect của GR, invoice và technical clearing, cùng report grain. Một transaction có nhiều ledger/document parts không được cộng gross debits thiếu offsets.

Nếu AS-01 đã ghi 200.000.000 receipt và invoice adjustment 5.000.000, net acquisition 205.000.000. Đọc asset value report và linked documents, không cộng receipt full với invoice full từ PO history.

### 21.8. Chọn A nhưng không có asset number

Kiểm field control và app/scenario. Unknown assignment không tự thay asset identity khi acquisition posting cần receiver cụ thể.

Nếu business chưa quyết direct/AuC/expense, đây là design input còn thiếu. Không đổi K để order lưu được rồi hứa sửa sau khi đã GR.

### 21.9. Receiver sai nhưng total đúng

Multiple account assignment có thể charge CC-A toàn 4.000.000 thay 60:40. AP vẫn đúng, nhưng management accounting sai. Cần readback từng receiver và distribution rule.

Một company total cân không thay object-level reconciliation.

### 21.10. Item category giống nhau nhưng flow khác

Lean-service standard items có thể cùng một item-category label với material trong một app, nhưng product type group và process controls khác. Legacy services lại có cấu trúc riêng.

Không dùng một field duy nhất để phân loại toàn bộ PO. Đọc kết hợp category, product type, account assignment và receipt/invoice indicators.

## 22. Ma trận kiểm tra theo mô hình

### 22.1. Kiểm sự lựa chọn trước transactions

| Case | Điều kiện cần chứng minh |
|---|---|
| Ordinary stock | Material và quantity/value setup phù hợp; không direct receiver ngoài design |
| Direct consumption | Account assignment, expense account và receiver đúng |
| Non-stock master | Purchasing data dùng lại được, không tự tạo stock valuation |
| Quantity-managed non-valuated | Stock quantity và financial value được giải thích riêng |
| Lean service | Product type/process controls đúng, SES hoặc alternative flow được xác nhận |
| Legacy external service | App/specification/acceptance của đúng model |
| Direct asset | Asset identity, class/context và receipt valuation được chốt |
| Investment/AuC | Object tập hợp, receiver và settlement flow đúng design |
| Mixed need | Các items giữ đúng scope và không dùng một category che toàn gói |

Không áp hết matrix cho một change nhỏ không liên quan. Chọn những cases đủ chứng minh behavior trong scope, nhưng phải có cả negative path quan trọng.

### 22.2. Kiểm value timing

| Case | Expected của ví dụ |
|---|---|
| ST-01 GR | Inventory 2.000.000; không consumption CC-O tại receipt |
| ST-01 IR matched | GR/IR về 0, AP 2.000.000, không tăng kho thêm |
| ST-01 GI | CC-O expense 600.000; stock 70 EA/1.400.000 |
| CON-01 valuated GR | Expense 300.000 trước IR |
| CON-01 matched scope IR có chênh | Expense cumulative 330.000; AP 330.000 |
| CON-01 non-valuated branch | Không value posting tại GR; expense 330.000 tại IR |
| SES-01 approval/receipt | Accepted 12 H, cost 2.400.000 một lần |
| SES-01 IR matched | AP 2.400.000; không cost lần hai |
| AS-01 valuated branch | Acquisition 200.000.000 tại GR, thêm 5.000.000 tại IR |
| AS-01 non-valuated branch | Acquisition 205.000.000 tại IR trong flow giả lập |
| MAA-01 partial | CC-A 2.400.000, CC-B 1.600.000 theo proportional rule |
| INV-P settlement | Source 220.000.000 chuyển receiver, không cost 440.000.000 |

Actual result phải điền từ hệ thống hoặc ghi rõ chỉ đang làm expected worksheet. Không gọi bảng số trên giấy là bằng chứng posting.

### 22.3. Kiểm partial và exceptions

Chọn theo process đang dùng:
- Partial receipt/SES/invoice không vượt lượng hoặc scope được chấp nhận ngoài tolerance/design.
- Invoice mismatch có đúng block/error/exception state.
- Receiver invalid hoặc sai organization không được sử dụng ngoài policy.
- Missing asset data không bị thay bằng cost center tùy ý.
- Non-valuated GR thật sự không có value posting tại receipt trong branch đã chọn.
- Multiple distribution có đúng tổng và từng receiver.
- Duplicate reference không tạo receipt/cost/liability lần hai.
- Reversal nối được original và corrected documents.

Một error message phải được lưu cùng document context. Chỉ ghi “system blocked” không đủ để biết bị chặn ở posting, approval hay payment.

### 22.4. Kiểm authorization và nghiệm thu

Người tạo PO, người nhận hàng/nghiệm thu, người duyệt và người post invoice có thể có responsibilities khác. Test đúng actor và scope được giao.

Không dùng một account có mọi quyền để chứng minh toàn bộ segregation. Cũng không mở rộng role vì một trường không thấy trước khi kiểm app capability và business context.

### 22.5. Regression theo tác động

Nếu đổi account assignment default cho CC-O, cần test sources dùng default đó và cases không nên bị đổi. Nếu đổi material type quantity/value update hoặc asset integration, scope rộng hơn nhiều và cần impact analysis riêng.

Không thay master/configuration có transactions rồi chạy vài receipts để kết luận migration hoàn tất. Bài này dạy phân biệt và kiểm flow, không cho phép bỏ qua restrictions của change lifecycle.

## 23. Quy trình thiết kế và bàn giao

### Bước 1 — Ghi business use case

Mô tả hàng/dịch vụ, cách dùng, ownership, quantity tracking, financial target và evidence receipt/acceptance. Không bắt đầu bằng “chọn K hay A” trước khi biết câu trả lời.

### Bước 2 — Chốt accounting treatment

Owner xác nhận inventory, expense, asset hay investment/AuC trong scope. Những cases chưa rõ cần được giải quyết trước value postings; không dựa vào price threshold do người cấu hình tự đặt.

### Bước 3 — Map sang fields/process

Chọn document/item/product type, material/master requirement, account assignment, receiver, GR/IR controls và approval model. Ghi rõ deployment/app/release.

### Bước 4 — Chuẩn bị dependencies

Material/service/asset masters, supplier, organization, receivers, account determination, units và workflow responsibilities phải đúng. Một receiver description đúng tên nhưng technical ID sai vẫn không đạt.

### Bước 5 — Xây expected journal/value bridge

Vẽ receipt, invoice và issue/settlement effects theo mô hình. Nêu timing và không double count. Với asset, giữ economic summary cùng yêu cầu đọc technical clearing.

### Bước 6 — Chạy test trong scope được phép

Dùng full/partial và negative cases có ý nghĩa. Giữ business references, technical documents và actual readback. Không chạy payment hoặc capitalization ngoài scope chỉ để hoàn tất checklist.

### Bước 7 — Đối chiếu source tới receiver

Quantity, inventory value, expense/acquisition, GR/IR và AP phải giải thích được. Với multiple assignments, kiểm từng object. Với asset/investment, đọc receiver value và settlement khi có.

### Bước 8 — Ghi limitations và ownership

Nêu phần chưa post, chưa nghiệm thu, chưa có invoice hoặc chưa đủ master. Giao owner cho accounting treatment, purchasing process, master/config và vận hành exceptions.

Một kế hoạch cụ thể có thể review trước khi actual posting. Việc approval cuối cùng của dự án không thay evidence test, và evidence test không tự cho phép thực hiện posting ngoài authorization của công việc.

## 24. Hồ sơ bằng chứng đủ để kiểm lại

### 24.1. Bộ thông tin tối thiểu

| Nhóm | Nội dung |
|---|---|
| Context | System/release/deployment, company, plant, period/currency |
| Business decision | Stock/direct use/service/asset/investment và người xác nhận |
| Item setup | Document/item/product type, material/master, account assignment |
| Receiver | Cost center/order/WBS/asset technical key và validity |
| Process controls | GR, IR, GR non-valuated, matching/distribution |
| Approval | PO/SES và các quyết định trong scope |
| Receipt | GR/SES quantities, performance/delivery dates, status |
| Invoice | Quantity/value, source reference, posted/blocked state |
| Accounting | Inventory/expense/asset, GR/IR, AP và technical clearing nếu áp dụng |
| Reconciliation | Quantity/value bridge, timing, remaining quantities |
| Corrections | Original/reversal/corrected references |
| Limits | Chưa post/chưa invoice/chưa settle hoặc phụ thuộc còn mở |

Không cần xuất dữ liệu nhạy cảm vượt quyền. Tên supplier, asset và user có thể dùng test data; evidence phải vẫn có references đủ truy trong environment.

### 24.2. Mẫu kết luận sau khi có actual evidence

> ST-01 đã nhận 100 EA và xuất 30 EA, tồn 70 EA/1.400.000; CC-O nhận expense 600.000. CON-01 branch valuated GR ghi 300.000 tại receipt và 30.000 invoice difference, cumulative expense 330.000. SES-01 accepted 12 H và ghi cost 2.400.000 một lần, invoice matched không tăng cost. AS-01 branch valuated GR có acquisition 200.000.000 và adjustment 5.000.000, net 205.000.000; technical documents đã được nối. Các branches độc lập và không cộng các giai đoạn receipt/invoice như nguồn cost mới.

Đây là mẫu expected conclusion của bài học, không phải thông báo một SAP tenant đã được thao tác khi đọc tài liệu. Nếu mới có design hoặc expected worksheet, dùng đúng nhãn đó.

### 24.3. Các kết luận cần tách

| Kết luận | Bằng chứng cần có |
|---|---|
| Chọn đúng mô hình | Business requirement và design được xác nhận |
| Cấu hình/master sẵn sàng | Readback setup và dependencies |
| Receipt đúng | Logistics/SES và quantity/status |
| Value posted đúng | Accounting/asset/object values |
| Invoice matched | Invoice/accounting và clearing |
| Supplier đã paid | Payment/bank evidence riêng |
| Investment đã settled | Settlement document và receiver value |
| Asset depreciation đúng | FI-AA dates/areas/rules và kết quả riêng |

Không dùng “PO completed” hoặc “workflow completed” thay tất cả kết luận trên.

## 25. Bài tập thực hành

Tự giải trước khi đọc mục 26. Tất cả số liệu giả lập, VND, không thuế, không FX. Mỗi branch là độc lập.

### Bài 1 — Chọn mô hình

Với mỗi nhu cầu sau, nêu mô hình cần xem xét và dữ kiện còn phải xác nhận:
1. Mua 20 vòng bi để dự trữ cho nhiều lệnh trong năm.
2. Mua một motor giao thẳng cho OM-REPAIR đã xác định.
3. Thuê 12 H bảo dưỡng hệ thống.
4. Mua một thiết bị đã được policy xác nhận là fixed asset.
5. Mua thiết bị và dịch vụ lắp đặt cho một investment chưa hoàn tất.

Có thể chọn chỉ từ tên supplier hoặc có/không có material number không?

### Bài 2 — Các trường khác nhau

Giải thích khác nhau giữa document type, item category/product type, account assignment category, material type và valuation class. Chữ K trong item category consignment có luôn là cost center không? Category A có tự tạo asset master không?

### Bài 3 — Stock ST-01

Mua/nhận 100 EA × 20.000, invoice matched, xuất 30 cho CC-O. Tính inventory và expense cuối. Tại invoice có debit lại stock 2.000.000 không? PO, GR, invoice và GI values có được cộng thành một cột total cost không?

### Bài 4 — CON-01 hai branches

Nhận sáu cartridge theo PO 50.000, invoice 55.000/EA. Tính expense sau GR và sau IR ở valuated branch và non-valuated branch. GR non-valuated có nghĩa cartridge là UNBW material không? GR valuated có nghĩa vào inventory asset không?

### Bài 5 — NLAG và UNBW

Doanh nghiệp cần theo dõi số lượng giấy trong kho nhưng value đã được charge theo direct/account-assigned flow. Một người đề xuất NLAG vì “không định giá”.

Cần kiểm và phân biệt gì? Nếu report thấy quantity 200 nhưng financial inventory value 0, có đủ kết luận hệ thống thiếu price không?

### Bài 6 — Service SES-01

PO 20 H × 200.000, accepted 12 H, valuated receipt và invoice matched 12 H. Tính actual cost, remaining quantity/value. Nếu invoice 20 H nhưng chỉ 12 accepted, có được tăng SES lên 20 để match không? Approved SES có thể đã tạo GR không?

### Bài 7 — Asset AS-01 và AuC

AS-01 PO 200.000.000, invoice 205.000.000; assumptions cho adjustment 5.000.000 vào acquisition. So value timing của valuated và non-valuated GR branches. Có cộng receipt 200.000.000 và invoice 205.000.000 thành 405.000.000 không?

INV-P độc lập có thiết bị 200.000.000 và lắp đặt 20.000.000 đủ điều kiện theo policy. Sau settlement tới completed asset, có cost 440.000.000 không? Có đủ dữ liệu tính depreciation không?

### Bài 8 — Multiple account assignment

MAA-01 100 EA × 100.000, CC-A 60%, CC-B 40%, partial receipt/invoice 40 EA theo proportional rule. Tính value của từng receiver. Nếu report charge hết 4.000.000 cho CC-A nhưng AP đúng, có đạt không? Nếu actual setting là progressive, có dùng expected 60:40 tự động không?

### Bài 9 — Sửa phân loại sau posting

Một máy được mua sai vào CC-O và valuated GR đã ghi expense. Người dùng đổi PO từ K sang A và nói historical expense tự vào asset. Đánh giá. Nếu app không cho chọn A, có nên dùng K để lưu rồi sửa sau không?

### Bài 10 — Đối chiếu và double count

PO history có receipt 2.400.000 và invoice 2.400.000 cho SES-01, report cộng thành expense 4.800.000. Cần đọc gì để xác định lỗi report hay duplicate posting? Nếu non-valuated GR không có FI document, có nên tạo journal tay bằng receipt amount để “đủ ba chứng từ” không?

## 26. Đáp án và giải thích

### Bài 1

1. Vòng bi dự trữ: xem ordinary valuated stock hoặc stock model được design chọn; cần material, quantity/value, valuation và warehouse controls.
2. Motor giao thẳng OM-REPAIR: xem direct consumption tới order, cần order identity/status, account và receipt/IR timing.
3. Bảo dưỡng: service scope, units, acceptance/SES hoặc alternative supported flow, receiver và invoice basis.
4. Thiết bị fixed asset: asset/integrated acquisition hoặc investment flow phù hợp, cần asset identity, context, dates và process controls.
5. Investment chưa hoàn tất: đánh giá WBS/order/AuC và settlement tới completed asset theo design.

Không chọn chỉ bằng supplier hoặc material number. Cùng material có thể stock hoặc direct use; service có thể charge expense hay investment. Policy owner phải chốt accounting treatment.

### Bài 2

Document type là loại chứng từ và controls của header. Item category/product type điều khiển cách mua, loại product và follow-on process trong scenario. Account assignment chỉ object nhận và required accounting data. Material type liên quan master/quantity/value setup. Valuation class là một yếu tố account determination, không chọn cùng nghĩa với account assignment.

K chỉ có nghĩa khi kèm field: item-category consignment khác account-assignment K cost center. A là Asset category trong phạm vi chuẩn thường gặp, không tự tạo asset master hoặc chứng minh acquisition đã post.

### Bài 3

~~~text
GR value = 100 × 20.000 = 2.000.000
GI/expense = 30 × 20.000 = 600.000
Stock quantity = 70
Stock value = 1.400.000

1.400.000 + 600.000 = 2.000.000
~~~

Matched IR xóa GR/IR và ghi AP, không tăng inventory thêm trong assumptions. Không cộng PO + GR + invoice + GI làm total cost: nhiều amounts là các bước của cùng value chain.

### Bài 4

~~~text
GR basis = 6 × 50.000 = 300.000
IR value = 6 × 55.000 = 330.000
Difference = 30.000
~~~

Valuated branch: expense 300.000 tại GR, thêm 30.000 tại IR, cumulative 330.000. Non-valuated branch: không expense posting tại GR theo ví dụ, expense 330.000 tại IR. AP sau IR đều 330.000 trong hai copies.

GR non-valuated là process control, không chứng minh material type UNBW. Valuated GR có thể debit direct consumption account/object, không bắt buộc inventory asset.

### Bài 5

Cần xem có cần stock quantity update không, và material type actual settings. Standard NLAG không quản lý stock quantity/value theo mô hình stock; UNBW giữ quantity nhưng không value. Custom types phải đọc cấu hình, không suy từ tên.

Quantity 200 và value 0 có thể đúng với quantity-managed non-valuated design. Chưa đủ kết luận missing price. Cần source accounting, account assignment và receipt/IR timing để giải thích costs đã charge ở đâu.

### Bài 6

~~~text
Accepted cost = 12 × 200.000 = 2.400.000
Remaining = 20 − 12 = 8 H
Remaining planned value = 1.600.000
~~~

Matched invoice không thêm cost lần hai nếu valuated receipt đã ghi 2.400.000. Không tăng SES lên 20 khi chưa performed/accepted để làm invoice match.

Trong lean-services flow đã chọn, approved SES có thể tạo GR trong background. Kiểm process flow; không tạo một GR tay thứ hai. SES saved/in approval chưa tự là approved receipt.

### Bài 7

Valuated branch: acquisition 200.000.000 tại GR và adjustment 5.000.000 tại IR, net 205.000.000. Non-valuated branch: receipt không acquisition posting theo flow; IR ghi 205.000.000. Không cộng full receipt với full invoice thành 405.000.000.

INV-P source costs là 220.000.000. Settlement chuyển value tới receiver, không tạo source cost mới, nên không 440.000.000. Cũng không cộng INV-P với AS-01 vì là nhánh độc lập.

Chưa đủ tính depreciation: thiếu rules, useful life, dates, areas và policy. Economic two-line summary không thay technical clearing/documents của S/4HANA.

### Bài 8

~~~text
Partial value = 40 × 100.000 = 4.000.000
CC-A = 2.400.000
CC-B = 1.600.000
~~~

AP total đúng nhưng charge hết CC-A vẫn sai proportional distribution của ví dụ. Phải đọc từng receiver, assignment items và actual rules.

Nếu actual setting là progressive, không tự áp expected 60:40 cho mỗi partial transaction. Cần design xác nhận rule mong muốn; so cùng model trước khi báo mismatch.

### Bài 9

Không đúng. Historical expense/acquisition chỉ đổi khi correction được thực hiện qua supported document/accounting flow. Thay field PO không tự chuyển các postings đã có. Cần phối hợp purchasing, receipt, invoice và FI-AA, giữ original/reversal/corrected references.

Không dùng K chỉ để lưu khi nhu cầu đã được xác nhận cần A. Kiểm app capability, master/field control hoặc chọn process được hỗ trợ. Nếu accounting treatment còn thiếu, giải quyết design input trước actual value posting.

### Bài 10

Đọc journal debit/credit, GR/IR clearing, receiver cost lines, SES/GR/invoice references, status và duplicates. Nếu receipt debit expense 2.400.000 và invoice debit GR/IR 2.400.000, expense vẫn một lần; report cộng gross history amounts là sai.

Nếu expense actual bị debit thêm full lần thứ hai, tra duplicate hoặc posting sai và correction theo source. Amount trùng không tự chứng minh duplicate.

Non-valuated GR không FI có thể là expected. Không tạo journal tay để đủ hình thức chứng từ. Muốn điều chỉnh cutoff/value cần accounting decision và supported process riêng, không biến non-valuated branch thành valuated ngoài design.

## 27. Các câu hỏi trước khi xác nhận mô hình mua hàng

Một item chỉ đủ rõ khi người review trả lời được:

- Mua hàng hóa hay dịch vụ, và dùng cho mục đích gì?
- Quantity được giữ ở stock hay chỉ trên document history?
- Inventory value có được cập nhật không?
- Expense/acquisition được debit vào object nào, từ thời điểm nào?
- Item/product type, account assignment và material type có cùng ý nghĩa với requirement không?
- GR/SES/IR controls và approval đã được hiện thực bằng capability đúng của nền tảng chưa?
- Receipt và invoice có đang bị cộng như hai source costs không?
- Asset/AuC và completed asset có được phân biệt với consumption objects không?
- Mỗi kết luận có document/reference và actual readback tương ứng chưa?

Tên hàng, mã material và một PO lưu thành công chưa đủ để quyết định phân loại. Kết quả cần nối được bản chất nhu cầu với quantity/value behavior, receiver, thời điểm ghi nhận và các chứng từ kế toán.
