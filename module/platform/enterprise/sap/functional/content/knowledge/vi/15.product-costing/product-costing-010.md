# Đối chiếu kết quả giá thành với tồn kho, giá vốn và chứng từ kế toán

## 1. Tổng giá thành đúng chưa đủ để kết luận sổ kho và kế toán đúng

Một lệnh có actual costs 7.650.000 VND không có nghĩa toàn bộ số tiền đó phải nằm ở thành phẩm cuối kỳ. Một phần sản phẩm đã xuất bán, một phần còn kho; giá nhập theo standard có thể khác actual costs và phần chênh còn ở lệnh hoặc đã được settlement tới receiver. Nếu cộng lại tất cả báo cáo mà không hiểu quan hệ giữa chúng, người đối chiếu sẽ đếm cùng một giá trị nhiều lần.

Bài học dùng NM-06 để nối bốn lớp:

1. **Chi phí nguồn**: vật tư, nhân công và overhead được ghi vào lệnh.
2. **Nhập kho sản phẩm**: good output được nhận theo valuation của giao dịch.
3. **Xuất và tồn**: lượng đã giao tạo giá vốn, lượng còn lại tạo tồn kho.
4. **Chênh lệch và kế toán**: remaining order balance được xử lý theo settlement và các quy trình tiếp theo.

Một phép đối chiếu có thể review phải trả lời được:

- Quantity nào thực sự là good output, scrap, rework hoặc WIP?
- Actual costs có đầy đủ và chỉ được ghi một lần không?
- Goods receipt đã dùng giá nào và credit lệnh bao nhiêu?
- Giá trị nhập đã chia giữa tồn kho và giá vốn thế nào?
- Chênh lệch còn ở đâu, receiver nào nhận và chứng từ nào xác nhận?
- Các số đang là preliminary valuation hay kết quả sau actual revaluation?
- Report có cùng material, plant, period, currency và valuation context không?

SAP mô tả goods receipt từ manufacturing order tạo inventory valuation và credit order hoặc product cost collector theo mô hình. Với standard-price valuation, goods receipt sử dụng standard price; kết quả nhận kho là valuation tại bước nhập, không tự chứng minh toàn bộ actual costs đã được phân bổ vào stock. [SAP – Goods Receipts in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f1d0d7531a4d414de10000000a174cb4.html)

## 2. Phạm vi, context và các loại số phải gọi đúng

### 2.1. Phạm vi của ca NM-06

Dữ liệu giả lập thuộc NM01, tháng 06/2026, giờ Việt Nam, tiền VND. Bỏ qua thuế và những khoản ngoài đề. Các nhánh lắp ráp, MTO, phối trộn, thu hồi và bảo trì được kiểm tra riêng.

Bài lấy ca lắp ráp MO-06 làm phép đối chiếu chính. MO-07 chỉ kiểm phiên bản trên bản sao. Nhánh SO-M6, ME-20 và PM-22 có bridge riêng. Không cộng chi phí bảo trì 700.000 hoặc mẻ phối trộn 12.600.000 vào actual costs của MO-06.

Mọi mã trong ca là định danh học tập. Ca chưa cho technical company code, controlling area, valuation area key, G/L account numbers, document types, fiscal year của từng technical document hoặc settlement receiver key thật. Các trường đó phải lấy từ môi trường test; không tự suy NM01 là tất cả các organizational keys.

### 2.2. Kết quả costing, actual costs và inventory valuation

| Số đang đọc | Ý nghĩa | Điều chưa thể suy |
|---|---|---|
| Planned/standard cost estimate | Phép tính theo quantity structure, giá và cấu hình đã chọn | Đã trở thành current standard price |
| Actual debit của lệnh | Costs thực tế đã ghi trong scope | Đã nhập toàn bộ vào kho |
| GR value | Giá trị nhập kho và credit tương ứng cho object | Bằng toàn bộ actual costs |
| COGS | Giá trị hàng đã xuất theo valuation/report scope | Đã bao gồm mọi variance actual |
| Ending stock value | Giá trị lượng stock còn trong scope | Lượng đó đều khả dụng |
| Order balance | Chênh debit–credit còn trên sender | Mọi trường hợp đều là WIP |
| Settlement amount | Giá trị được chuyển theo rule | Một expense mới cộng ngoài costs nguồn |
| Actual revaluation | Điều chỉnh theo quy trình actual closing | Đã post chỉ vì có kết quả calculation |

Một report mang nhãn “actual unit cost” có thể là actual costs chia good output, hoặc periodic unit price của Material Ledger, hoặc một thước đo khác. Phải đọc định nghĩa trước khi dùng nó để sửa inventory price.

### 2.3. Cùng context trước khi so

Bảng đối chiếu cần giữ material, plant/valuation area, storage/stock scope, batch nếu liên quan, sales order item nếu có stock riêng, period/date, currency, price unit và trạng thái closing.

Nếu hệ thống sử dụng ledger hoặc valuation view song song, ghi đúng context đó. Không so legal valuation với group valuation chỉ vì cùng mã vật tư. Không so current inventory snapshot với historical cost estimate mà không giữ ngày.

Cũng cần phân biệt company-wide G/L balance với stock của riêng MO-06. Account tồn kho có thể chứa nhiều materials và orders. Total của một account không tự là value của 65 bộ trong ca.

## 3. Bộ dữ kiện chính: MO-06

### 3.1. Quantity structure và hiệu lực

MO-06 phát hành 14/06 cho 100 bộ V6. B1 dùng một thân và hai G1 cho mỗi bộ, có hiệu lực tới hết 14/06. B2 thay G1 bằng G2 từ 15/06 cho lệnh mới. EC-06 ký 13/06 cho phép MO-06 giữ B1.

MO-07 phát hành 15/06 cho 10 bộ mới dùng B2: 10 thân và 20 G2. Đây là phép kiểm bản sao, không được cấp phát từ kho của MO-06.

Không dùng current BOM B2 để kết luận G1 trên MO-06 là sai resource. Phải truy order snapshot, effective dates và phê duyệt. Một cấu hình hiện tại đúng không chứng minh historical order đã dùng cùng phiên bản.

### 3.2. Giá và tồn đầu

| Vật tư | Đơn giá | Tồn đầu ca chính |
|---|---:|---:|
| Thân | 50.000/chiếc | 105 |
| G1 | 5.000/vòng | 220 |

Ca chính không có giao dịch vật tư khác ngoài những lần issue được mô tả. Không đưa lô nhận IQ-06 của nhánh thử nhà cung cấp vào các tồn này.

### 3.3. Diễn biến và costs

| Ngày | Logistics | Costs |
|---|---|---:|
| 14/06 | Issue 100 thân, 200 G1 lô G-14 | Vật tư 6.000.000; labor 1.000.000; OH 500.000 |
| 15/06 | 90 đạt, 6 chờ làm lại, 4 loại | Chưa thêm costs ngoài đã ghi |
| 16/06 | Issue thêm 6 G1 lô G-16, thay một vòng mỗi bộ rework | Vật tư 30.000; labor rework 120.000 |
| 17/06 | Tái kiểm 5 đạt, 1 loại; GR toàn bộ 95 good; xuất 30 good lần đầu theo PX-06 | GR và COGS theo standard 75.000/bộ |

Tại 15/06, 90 bộ đã hoàn tất nhưng chờ GR phải được theo dõi riêng với sáu bộ đang làm lại. Cả 100 đã qua lắp ráp. Không gọi cả 96 bộ chưa phải scrap là cùng một trạng thái WIP vật lý.

### 3.4. CF-16 và phiếu material riêng

CF-16 được MES ghi 14:00 ngày 16/06, tới ERP 14:20 và lặp lại 14:25. Expected là ghi nhận một lần 6 bộ đã qua rework và 120.000 labor. Phiếu cấp 6 G1 đã ghi riêng phải được nối theo reference, không issue thêm khi CF-16 đến.

Sáu bộ chờ tái kiểm tới 17/06, nên CF-16 không tự tạo 6 good receipts. Replay không tạo thêm quantity, cost hoặc output.

## 4. Chốt grain: đếm gì và không cộng gì?

### 4.1. Operation throughput khác good output

~~~text
15/06: 90 đạt + 6 chờ rework + 4 loại = 100 bộ đã lắp ráp

17/06: 90 đạt đầu + 5 đạt sau rework = 95 good
        4 loại đầu + 1 loại sau tái kiểm = 5 scrap
        95 good + 5 scrap + 0 WIP = 100 bộ
~~~

Sáu rework units là cùng các units được xử lý tiếp. Không cộng 100 assembled + 6 rework để báo output 106. Không cộng 95 good + 6 rework để GR 101.

Nếu report MES đếm thao tác và report ERP đếm sản phẩm nhập, hai metrics khác nhau. Reconcile bằng object/reference, không ép total operations bằng final good output.

### 4.2. Warehouse tasks không tạo thêm sản lượng

Ngày 17/06:

| Tác vụ | Thời gian thực hiện | Quantity | Rate |
|---|---|---:|---:|
| IN-06 | 08:00–08:30 | 95 | 190 bộ/giờ |
| PK-06 | 09:00–09:15 | 30 | 120 bộ/giờ |
| GI-06 | 09:20–09:30 | 30 | 180 bộ/giờ |

95 là receipt quantity; 30 picking và 30 GI là cùng hàng đang đi qua các bước tiếp theo. Không cộng 95 + 30 + 30 thành sản lượng 155. Xác nhận PK-06 lặp 09:16 không làm quantity xuất tăng thành 60.

Đã picking không tự có nghĩa PGI/accounting đã post. Cần material document và valuation-relevant accounting evidence cho bước xuất có tác động tài chính.

### 4.3. Một physical movement có nhiều dòng kế toán

Goods movement có thể sinh material document, accounting document và các updates khác tùy nghiệp vụ. Không đếm số dòng journal làm số lần xuất kho.

SAP Learning phân biệt material document lưu material, quantity, movement và organizational context với accounting document được sinh khi có financial impact. Không phải mọi thay đổi stock type hoặc thao tác kho đều có cùng tác động valuation. [SAP Learning – Introducing Goods Movements](https://learning.sap.com/courses/managing-inventory-movements-and-stock-transfers-in-sap-s4hana-cloud-public-edition/introducing-goods-movements_ba906e87-54e8-4f56-837e-bde4d82599de)

## 5. Reconcile quantity trước value

### 5.1. Thân và vòng G1

~~~text
Thân issue = 100
Thân tồn cuối = 105 − 100 = 5

G1 issue = 200 + 6 = 206
G1 tồn cuối = 220 − 206 = 14
~~~

Bridge 206 vòng:

| Nơi nằm hoặc đã xử lý | Vòng |
|---|---:|
| 95 good × 2 | 190 |
| 5 scrap × 2 | 10 |
| Vòng cũ bị tháo bỏ khi rework | 6 |
| Tổng | 206 |

Không tạo usable return cho 6 vòng tháo bỏ khi đề không có chứng từ và quyết định chất lượng như vậy. Chúng giải thích consumption, không phải tồn kho cuối.

### 5.2. Good stock và shipment

~~~text
95 good GR − 30 PX-06 = 65 good còn kho
~~~

Để trace theo lô, TP-14 chứa 90 good đầu; TP-16 chứa 5 good sau rework. PX-06 lấy 30 TP-14. Cuối ca còn:

- TP-14: 60.
- TP-16: 5.
- Tổng: 65.

Batch trace không tự làm cả hai batches có actual unit cost riêng. Ca đang dùng giá chuẩn 75.000 cho good GR. Muốn financial valuation theo batch cần design và valuation context phù hợp; không suy từ batch ID.

### 5.3. Nhánh shortage là bản sao

Bản sao shortage có 190 G1 trước phát hành, thiếu 10 so nhu cầu ban đầu 200. Bổ sung 16 trước cấp phát để đáp ứng 206 gồm rework, cuối G1 bằng 0.

Không cộng 16 vào tồn đầu 220 của ca chính. Một worksheet cần cột scenario/run ID để hai test branches không bị trộn.

### 5.4. Khối lượng đúng không tự chứng minh giá đúng

Nếu 95 GR và 30 GI đúng, vẫn có thể valuation sai do giá, price unit, currency hoặc context. Nhưng nếu quantities sai, sửa amount hoặc price để làm total khớp sẽ che lỗi logistics.

Thứ tự kiểm nên là quantity → selected valuation basis → accounting amount → remaining differences.

## 6. Actual costs của lệnh

### 6.1. Từ source line tới total

| Thành phần | Quantity/rate hoặc nguồn | Actual |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| G1 ban đầu | 200 × 5.000 | 1.000.000 |
| G1 bổ sung | 6 × 5.000 | 30.000 |
| Labor ban đầu | Dữ kiện | 1.000.000 |
| OH | Dữ kiện | 500.000 |
| Labor rework | CF-16, một lần | 120.000 |
| Tổng | | 7.650.000 |

Các nhóm rút gọn:

~~~text
Material = 5.000.000 + 1.030.000 = 6.030.000
Labor = 1.000.000 + 120.000 = 1.120.000
OH = 500.000

6.030.000 + 1.120.000 + 500.000 = 7.650.000
~~~

500.000 là overhead đã cho, không được chạy thêm một khoản 500.000 chỉ vì cuối kỳ thường có bước OH. Cần xác định khoản đã post hay chỉ planned trước khi quyết định tác vụ thật.

### 6.2. Reference quan trọng hơn message count

Bảng evidence nên nối:

| Business reference | Logistics/cost evidence | Kiểm |
|---|---|---|
| MO-06 initial issue | Material documents 100 thân/200 G1 | Không lấy BOM hiện tại tính lại issue |
| Phiếu thêm G-16 | Material document 6 G1 | Chỉ 30.000 |
| CF-16 | Confirmation/activity cost reference | Chỉ 120.000 |
| CF-16 replay | Attempt/message ID thứ hai | Không thêm business posting |
| EC-06 | Approval giữ B1 | Giải thích historical input |

Message ID mới có thể là cùng event. Ngược lại, hai legitimate events khác nhau có thể cùng amount. Không deduplicate chỉ theo quantity và số tiền; cần business key, version và processing state.

### 6.3. Đừng sửa tổng bằng một dòng vô danh

Nếu actual lên 7.800.000 do duplicate labor 120.000 và duplicate material 30.000, cần đảo đúng posting sai hoặc xử lý theo supported correction path. Một credit tay 150.000 làm total về đúng nhưng không giải thích inventory quantity, MES event và journal flow.

Kết quả cần đúng cả amount, quantity, reference và trạng thái. Một điều chỉnh cân số chưa tự là root-cause fix.

## 7. Giá nhập kho và credit lệnh

### 7.1. Giá chuẩn 75.000 là valuation basis của ca

Dữ kiện quy định nhập 95 bộ theo standard 75.000 VND/bộ:

~~~text
GR value = 95 × 75.000 = 7.125.000 VND
~~~

Đây là giá trị inventory tăng ở bước GR và credit tương ứng cho cost object theo mô hình. Actual 7.650.000 chưa bị thay bằng 7.125.000; phần còn lại phải được giải thích.

Không lấy 100 bộ planned × 75.000 để credit 7.500.000 khi chỉ có 95 good GR. Không nhập thêm 5 scrap như good units để làm actual và GR gần nhau.

### 7.2. Những trường cần đọc từ GR

| Trường | Ý nghĩa kiểm |
|---|---|
| Material/order | Đúng V6 và MO-06 |
| Plant/valuation context | Đúng phạm vi NM01 trong hệ thống |
| Quantity/unit | 95 bộ, không quantity thao tác |
| Batch và stock type | Đúng output groups và tình trạng kho |
| Posting date | Ngày/kỳ accounting thực sự |
| Price/price unit | 75.000 cho một bộ theo ca |
| Currency/amount | VND, 7.125.000 |
| Material document/year/item | Technical reference thật |
| Accounting reference | Journal có financial impact tương ứng |
| Order credit | Credit 7.125.000 nối được với GR |
| Reversal/status | Không lấy dòng đã đảo làm receipt active |

Một số màn hình tổng hợp có thể hiển thị amount theo lot hoặc price unit khác. Quy đổi về cùng basis trước khi so.

### 7.3. GR vật lý và trạng thái chất lượng

Availability không phải valuation. Hàng đã GR vào inspection/blocked category có thể vẫn có giá trị tùy loại stock và quy trình. Một lần quality release có thể chỉ đổi khả dụng, không tạo thêm production cost hoặc quantity.

Với MO-06, đề quy định toàn 95 good được GR ngày 17/06. Không suy một phiếu đạt ngày 15/06 đã là GR/accounting từ ngày đó. Phải có actual documents.

## 8. Bút toán theo ý nghĩa nghiệp vụ

### 8.1. Tên tài khoản trong bài là nhãn giải thích

Ca không cung cấp số G/L, document type hoặc automatic account determination thật. Bảng dưới trình bày luồng giá trị, không phải posting schema bắt buộc của mọi SAP deployment.

Đặc biệt, “debit MO-06” và “credit MO-06” là cách nhìn cost object. MO-06 không phải một G/L account có tên như vậy. FI lines, secondary allocation và controlling assignments cần được đọc theo design.

### 8.2. Material issue

Ý nghĩa của issue vật tư:

~~~text
Tăng material cost trên MO-06: 6.030.000
Giảm raw-material inventory: 6.030.000
~~~

Trong FI/CO thực tế, đọc inventory account, consumption/offset account, order account assignment và source material document. Không cộng material issue vào factory cost hai lần qua cả FI expense và CO report.

### 8.3. Labor và overhead

Labor allocation 1.120.000 và overhead 500.000 làm tăng costs của sender order. Counterpart có thể là cost center hoặc allocation flow liên quan, không mặc nhiên là vendor payable hoặc cash.

Một expense nguồn có thể đã được tập hợp ở cost center rồi phân bổ vào production. Khi tính company-wide expense, cần hiểu internal allocation; không cộng cost center total và order debit không loại transfer.

Trong phạm vi MO-06, source costs cần được giải thích là 7.650.000. Bài không xây đầy đủ trial balance của toàn nhà máy.

### 8.4. Finished goods receipt

Ý nghĩa kế toán giản lược của GR:

~~~text
Nợ tồn kho thành phẩm                7.125.000
Có biến động tồn kho/đối ứng sản xuất 7.125.000
~~~

Đồng thời, cost object MO-06 được credit 7.125.000 theo mô hình. Không đọc hai mặt này như hai receipts độc lập.

SAP mô tả việc GR có material document và accounting document, inventory debit và inventory-change offset cùng order credit. Cần dùng document linkage để nối hai cách nhìn logistics và cost object. [SAP – Goods Receipts in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f1d0d7531a4d414de10000000a174cb4.html)

### 8.5. Goods issue cho PX-06

Giá vốn mẫu của 30 bộ:

~~~text
30 × 75.000 = 2.250.000

Nợ giá vốn                    2.250.000
Có tồn kho thành phẩm         2.250.000
~~~

Đây là stock giảm sau GR, không phải một chi phí sản xuất mới ghi thêm vào MO-06. Production order đã được credit khi 95 bộ nhập kho, nên không trừ GI value một lần nữa để tính order balance.

Picking 30 bộ không tự sinh bút toán này. Cần PGI/material/accounting evidence của đúng quantity và delivery reference.

### 8.6. Billing là luồng khác

Goods issue tạo stock/COGS effect trong phạm vi đã nêu. Billing tạo revenue/receivable theo quy trình. Main MO-06 không cho sales price trong ca chính, nên không tính doanh thu hoặc gross margin của PX-06 bằng cách lấy giá bán từ nhánh thu hồi.

Nếu chứng từ billing tồn tại trong môi trường, đối chiếu document flow và accounting status riêng. Một billing document đã tạo nhưng chưa chuyển accounting không đồng nghĩa receivable đã ghi.

## 9. Tồn kho thành phẩm và giá vốn phải chia đúng giá trị nhập

### 9.1. Bridge chuẩn

~~~text
GR quantity = 95
GI quantity = 30
Ending quantity = 65

GR value = 95 × 75.000 = 7.125.000
COGS = 30 × 75.000 = 2.250.000
Ending FG value = 65 × 75.000 = 4.875.000
~~~

Phép kiểm:

~~~text
COGS + Ending FG value
= 2.250.000 + 4.875.000
= 7.125.000 GR value
~~~

Mỗi số có thể xuất hiện ở report khác nhau, nhưng phải cùng period, currency và scope. Không cộng 7.125.000 GR value với cả COGS và ending FG value: GR đã được chia thành hai phần đó.

### 9.2. Balance sheet và P&L không cùng loại số

Ending stock là stock value tại thời điểm; COGS là flow của kỳ. Chúng có thể cộng để reconcile một nguồn giá trị trong scope, nhưng không nên hiển thị dưới cùng nhãn “expense”.

Một report income statement không bắt buộc chứa ending stock như expense. Một inventory report không cần thể hiện production variance của receiver. Reconciliation worksheet nối chúng, không thay định nghĩa của từng báo cáo.

### 9.3. Stock khả dụng và stock có giá trị

TP-14/TP-16 có thể bị cách ly trong một nhánh chất lượng. Quantity vật lý vẫn còn nhưng available quantity thay đổi. Không giảm inventory value chỉ vì available stock giảm, nếu chưa có movement/valuation/write-down được quy định.

Ngược lại, stock không nằm trong scope sở hữu hoặc valuation có thể không tạo value theo cách kho thông thường. Phải đọc stock category và ownership, không áp “quantity × 75.000” cho mọi returns stock.

### 9.4. Price unit và rounding

Nếu SAP lưu giá 7.500.000 cho price unit 100 bộ, unit cost vẫn 75.000. Không đọc 7.500.000 như đơn giá một bộ.

Trong ca, 95, 30 và 65 đều nhân với 75.000 cho kết quả nguyên. Nếu report khác vài đồng do display precision ở ví dụ khác, đối chiếu total authoritative amount và tolerance được thống nhất; không tạo journal chỉ từ phép nhân giá đã làm tròn.

## 10. Từ actual costs tới variance

### 10.1. Order balance trước settlement

~~~text
Actual debit = 7.650.000
GR credit = 7.125.000
Remaining balance = 525.000 VND bất lợi
~~~

Giá vốn 2.250.000 không nằm trong công thức trừ tiếp của order. Nếu làm:

~~~text
7.650.000 − 7.125.000 − 2.250.000
~~~

sẽ trừ cùng output value thêm một lần ở bước sau kho và tạo kết luận sai.

### 10.2. Bridge kinh tế của 525.000

~~~text
100 × 75.000 = 7.500.000
Rework costs thêm = 6 × 5.000 + 120.000 = 150.000
Good receipt thấp hơn 100 bộ = 5 × 75.000 = 375.000

150.000 + 375.000 = 525.000
~~~

Bridge giúp giải thích total. Nó không tự gắn 375.000 vào SAP scrap variance category và 150.000 vào một category cụ thể. Muốn phân loại cần target-cost basis, actual line items/quantities và variance settings của solution.

MO-06 giữ B1 hợp lệ theo EC-06, nên không lấy B2 để tạo một resource substitution variance giả. Basis lịch sử phải đúng trước khi phân tích category.

### 10.3. Actual average khác valuation price

~~~text
Actual costs/good output = 7.650.000 ÷ 95
                         ≈ 80.526,315789 VND/bộ
~~~

Đây là ratio phân tích cho ca. Nó không tự là:
- Giá GR đã post.
- Current standard price.
- Periodic unit price đã close trong Material Ledger.
- Giá vốn mới của 30 bộ đã xuất.

Không thay COGS bằng khoảng 2.415.789,47 hoặc ending FG bằng khoảng 5.234.210,53 chỉ vì chia actual theo good units. Đó là phép phân bổ giả định, trong khi đề yêu cầu giữ values theo standard trước bước phân bổ tiếp.

## 11. Settlement và nơi giữ chênh lệch

### 11.1. Sender balance về 0

Bài thử yêu cầu chuyển đủ 525.000 tới receiver đã được duyệt:

| Thành phần sender | Debit | Credit |
|---|---:|---:|
| Actual costs | 7.650.000 | 0 |
| GR | 0 | 7.125.000 |
| Settlement phần còn lại | 0 | 525.000 |
| Balance cuối | | 0 |

Technical receiver key/category chưa được cho. Cần đọc approval, settlement rule và actual document trong môi trường. Không lấy CC-01 của PM-22 làm receiver mặc định cho MO-06.

Một sender balance 0 không đủ kết luận receiver đúng. Phải đọc cả receiver debit/reference, currency và period.

### 11.2. Settlement không tạo thêm source cost

Sai:

~~~text
7.650.000 actual + 525.000 settlement = 8.175.000 total cost
~~~

Đúng:

~~~text
7.650.000 actual
= 7.125.000 GR value + 525.000 remaining variance
~~~

Settlement chuyển hoặc xử lý phần đã có trong actual cost chain. Nếu báo cáo cộng sender actual với receiver settlement, cần loại internal transfer/subtotal theo mục tiêu báo cáo.

SAP mô tả settlement có thể làm order balance về 0 bằng cách chuyển difference giữa preliminary valuation và actual costs tới FI/các thành phần liên quan; WIP và variances có flows riêng theo design. [SAP – Settlement in Product Cost by Order or Period](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/5c35d85275c8d142e10000000a4450e5.html)

### 11.3. Bridge toàn cost output

~~~text
Ending FG 4.875.000
+ COGS 2.250.000
+ Variance tại receiver 525.000
= Actual MO-06 7.650.000
~~~

Sau settlement, variance không còn là balance treo trên MO-06 nhưng vẫn tồn tại ở nơi nhận theo chứng từ. Không “xóa” 525.000 khỏi reconciliation chỉ vì sender balance đã 0.

### 11.4. Ranh giới với Actual Costing

Settlement sản xuất không tự chứng minh inventory và consumption đã được revalue theo actual. Nếu Material Ledger/Actual Costing có scope tiếp theo, cần run, calculation result, exceptions và closing postings riêng.

SAP phân biệt amount revaluation được tính với closing entry đưa nó vào FI; consumption có thể được xử lý theo original hoặc collective account assignments tùy cấu hình. [SAP – Revaluation of Consumption](https://help.sap.com/docs/r/7f47a6d9441c46ac86c96fd27f6015f0/2608.500/en-US/adf0d353ca9f4408e10000000a174cb4.html)

NM-06 chưa cho phân bổ 525.000 vào COGS hoặc FG. Vì vậy kết luận ở bài là stock 4.875.000, COGS 2.250.000 và variance receiver 525.000 trước quy trình downstream.

## 12. WIP checkpoint không được cộng vào final cost

### 12.1. Định nghĩa của đề

Ngày 15/06, 6 bộ đang rework được định giá giản lược theo material:

~~~text
6 × (50.000 + 2 × 5.000) = 360.000
~~~

Khoản này đã nằm trong 100 thân và 200 G1 ban đầu. Không cộng vào actual 7.650.000 và không trừ khỏi final variance 525.000.

90 good awaiting GR là trạng thái khác với sáu unfinished units. Nếu một actual-cost WIP model của SAP dùng order balance trước GR, scope có thể khác 360.000. Bài không coi 360.000 là kết quả WIP chuẩn cho mọi system.

### 12.2. Final WIP quantity 0

Cuối 17/06 có 95 good, 5 scrap và 0 WIP. Khi đọc kết quả cuối kỳ, không giữ snapshot 15/06 như một asset cuối bên cạnh toàn bộ FG và variance.

Nếu có WIP đã được post trong một kỳ/bản thử trước, phải kiểm clearing theo solution. Không tự bỏ dòng khỏi report mà không xác định accounting effect.

### 12.3. Đối chiếu scope là điều kiện của bridge

Bridge final:

~~~text
Stock + COGS + variance = actual
~~~

không có WIP cuối vì dữ kiện final WIP bằng 0. Ở một ca đang sản xuất thật, WIP có thể là một thành phần cần thêm trong bridge, nhưng amount phải lấy từ method và context đúng. Không áp công thức final MO-06 cho mọi lệnh.

## 13. Mở rộng kiểm soát tới nguyên vật liệu còn lại

### 13.1. Giá trị tồn raw của ca chính

Tính từ số lượng và giá đã cho, không có giao dịch khác:

~~~text
Thân còn = 5 × 50.000 = 250.000
G1 còn = 14 × 5.000 = 70.000
Ending raw value = 320.000
~~~

Initial raw value:

~~~text
105 × 50.000 + 220 × 5.000
= 5.250.000 + 1.100.000
= 6.350.000
~~~

Material consumed:

~~~text
6.350.000 − 320.000 = 6.030.000
~~~

Số này khớp material debit trên MO-06.

### 13.2. Bridge phạm vi nguyên liệu và sản xuất

Added labor/OH:

~~~text
1.120.000 + 500.000 = 1.620.000
~~~

Giá trị cần giải thích trong phạm vi mô hình:

~~~text
Initial raw 6.350.000 + added labor/OH 1.620.000
= 7.970.000
~~~

Phân bố cuối:

~~~text
Ending raw 320.000
+ Ending FG 4.875.000
+ COGS 2.250.000
+ Production variance 525.000
= 7.970.000
~~~

Đây là bridge giá trị của ca, không phải full trial balance của nhà máy. Internal labor/overhead có counterpart trong hệ thống; không suy bài đã bao phủ cash, AP, cost center balances hoặc toàn bộ P&L.

### 13.3. Bridge nào dùng cho câu hỏi nào?

| Câu hỏi | Bridge |
|---|---|
| Material đã dùng đủ chưa? | Initial raw − ending raw = material debit |
| Lệnh còn balance bao nhiêu? | Actual debit − GR credit − settlement credit |
| Giá trị GR đi đâu? | Ending FG + COGS |
| Actual sản xuất được giải thích chưa? | Ending FG + COGS + variance |
| Toàn phạm vi ca có cân không? | Ending raw + FG + COGS + variance = initial raw + added cost |

Không dùng bridge toàn phạm vi để thay từng subledger reconciliation. Tổng cân có thể che hai lỗi bù trừ.

## 14. Từ chứng từ kho tới journal

### 14.1. Tập khóa truy vết

Giữ ít nhất:

- Business reference: MO-06, CF-16, PX-06.
- Material document number, fiscal year và item thực tế.
- Order và order item nếu giải pháp có.
- Delivery/item và sales order item khi có.
- Accounting document/company code/fiscal year hoặc journal identifier tương ứng.
- Posting date, document date và timestamp hệ thống khi cần cutoff.
- Movement, stock type, special stock và valuation context.
- Material/batch, quantity/unit, value/currency.
- Reversal reference và active/cancelled status.

Một document number không kèm year/company/context có thể chưa xác định duy nhất. Không nối chỉ theo text description hoặc amount.

### 14.2. Document flow không bắt buộc một-một

Một material document có thể liên hệ nhiều journal lines hoặc nhiều valuations. Một FI document có thể summarize sources theo thiết kế. Một delivery có batch split có nhiều items.

Bảng nối cần biết cardinality trước khi join. Nếu join journal header với mọi material items chỉ theo document number rồi cộng amount, có thể nhân đôi values.

Cách an toàn là xác định grain của source và target, dùng technical item references được cung cấp, và reconcile subtotal theo document cùng currency. Nếu không có item-level link trong report đang dùng, giữ bridge được giải pháp hỗ trợ; không đoán join từ số tiền trùng nhau.

### 14.3. Reversal

Khi sửa goods movement sai, truy đúng original và reversal references. Report có thể hiển thị original/reversal thành hai dòng, nhưng net active quantity/value phải đúng.

Không xóa original khỏi evidence. Nó giải thích tại sao stock và accounting đã thay đổi. Khi rerun report, cần chọn rõ gross movements hay net balance.

## 15. Đọc cost component split mà không cộng trùng

### 15.1. Actual source groups không tự là standard split

MO-06 cho actual material 6.030.000, labor 1.120.000 và OH 500.000. Ca không cung cấp released standard cost estimate itemization hay cost component structure chi tiết cho đơn giá 75.000.

Vì vậy không được suy standard composition bằng cách chia các actual groups theo 95 rồi gọi đó là split của standard price. Actual structure và standard structure có thể phục vụ những góc nhìn khác nhau.

Cần truy đúng cost estimate được dùng cho valuation, lot size, stock-relevant view, fixed/variable scope và component split. Nếu không có, báo thiếu evidence của cơ cấu standard, không bịa percentages để journal split nhìn đủ.

### 15.2. COGS split là refinement, không nhân thêm total

Nếu dùng COGS split, 2.250.000 có thể được phân vào các target G/L accounts theo profile và basis phù hợp. Tổng net COGS phải được reconcile, gồm source/offsetting lines theo thiết kế.

Không cộng original COGS 2.250.000 với tất cả target split debits rồi kết luận COGS 4.500.000 mà bỏ clearing/offsetting lines. Đây là một dạng double count theo posting structure.

SAP mô tả COGS split được cấu hình qua cost splitting profile, source/target accounts và các assignments, có basis selection và document riêng trong các kịch bản được hỗ trợ. [SAP – Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/2dd0c7548342b109e10000000a423f68.html)

### 15.3. Những câu hỏi cần đặt với split report

- Đây là standard, actual, main hay auxiliary split?
- Component values là cho một unit, lot hay total posted quantity?
- View có bao gồm S&A hoặc fixed costs không?
- Source cost estimate/actual run nào được chọn?
- Các rows là original posting, target split hay offset?
- Report có netting đúng cùng account scope không?
- Có actual revaluation delta riêng chưa?

Nếu structure đúng nhưng FI COGS split sai, kiểm profile/account mapping/basis. Nếu amount valuation gốc sai, không sửa target component mapping để che total.

## 16. Stock subledger, G/L và các báo cáo phân tích

### 16.1. Ba bước đối chiếu

**Bước quantity:** Stock movements giải thích ending quantity. MO-06: 95 GR − 30 GI = 65.

**Bước valuation:** Giá và context giải thích movement values. 95 × 75.000 = 7.125.000; 30 × 75.000 = 2.250.000.

**Bước accounting:** Các valuation-relevant movements nối đúng journal/accounts. Ending stock subledger trong scope nối tới phần balance G/L tương ứng, sau khi xử lý scope và mọi postings khác.

Một order report không thay stock subledger. Một G/L line-item report không tự cho biết stock nào khả dụng hoặc batch nào nằm trong delivery.

### 16.2. Những khác scope dễ gặp

| Report A | Report B | Sai lệch có thể do |
|---|---|---|
| Material một plant | G/L cả company | Nhiều materials/plants dùng cùng account |
| Stock tại ngày 17/06 | Balance cuối 30/06 | Transactions sau cutoff |
| Unrestricted only | Total valuated stock | Inspection/blocked/special stock |
| Quantity theo base unit | Quantity theo sales unit | Unit conversion |
| Preliminary value | Actual closing value | Revaluation postings |
| Ledger/currency một loại | Ledger/currency khác | Valuation basis |
| Active business documents | Gross original/reversal | Netting và cancellation |
| Một sales order item | Tồn tất cả sales orders | Special stock scope |

Giải thích scope trước khi tạo adjustment. Một difference report có giá trị chỉ khi hai phía cùng định nghĩa.

### 16.3. Material Price Analysis

Khi giải pháp cung cấp Material Price Analysis, có thể dùng để đọc beginning inventory, receipts, cumulative inventory, consumption và ending inventory, cùng price differences và results theo price determination.

SAP mô tả dữ liệu hiển thị khác nhau khi material dùng transaction-based price determination so với actual-price structure. Report có thể cho biết differences chưa được phân bổ trong những conditions liên quan. [SAP – Material Price Analysis](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/a787d353c6244308e10000000a174cb4.html)

Không coi một ô actual price có số là bằng chứng closing đã post tới mọi account. Đi từ process category tới source line và actual run/documents.

### 16.4. Không chọn table làm nguồn đúng duy nhất theo thói quen

Các releases và deployments có data models, apps và released views khác nhau. Ưu tiên report/API/view được hỗ trợ cho mục tiêu. Nếu extract kỹ thuật, cần hiểu fields, signs, valuation views và currencies.

Không join tùy ý material master current price với historical quantity để dựng lại lịch sử. Giá current không tự là giá đã dùng lúc GR/GI. Chứng từ valuation và price history có vai trò riêng.

## 17. Nhánh MTO: đối chiếu theo sales order item

### 17.1. Dữ kiện riêng SO-M6

SO-M6 của KH-M có hai dòng, mỗi dòng có order và stock riêng. Không cộng ca này với MO-06.

| Dòng | Lệnh | Quantity | Giá bán | Cost ban đầu/unit | Cost cuối/unit |
|---|---|---:|---:|---:|---:|
| 10 | MO-M10 | 10 | 150.000 | 90.000 | 100.000 |
| 20 | MO-M20 | 5 | 140.000 | 80.000 | 80.000 |

Khách bổ sung một X 10.000 cho mỗi bộ dòng 10, giá bán giữ nguyên. Cần 10 X, có 6; bốn còn lại về 25/06. Hai bên chấp thuận giao 6 bộ dòng 10 ngày 24/06, 4 bộ ngày 25/06. Dòng 20 đủ 5 bộ từ 23/06 và giao 25/06.

Thử lấy bốn bộ của dòng 20 để hoàn tất dòng 10 ngày 24/06 phải bị từ chối theo scope ca. Tồn vật lý có thể có nhưng không được phép dùng cho dòng khác.

### 17.2. Ngày 24/06

~~~text
Dòng 10 delivered = 6
Revenue = 6 × 150.000 = 900.000
COGS = 6 × 100.000 = 600.000
Gross margin = 300.000

Dòng 10 còn phải sản xuất/giao = 4
Dòng 20 stock = 5 × 80.000 = 400.000
~~~

Bốn bộ chưa sản xuất của dòng 10 không phải stock trị giá 400.000. Số 400.000 đang là inventory của dòng 20. Không lấy một số đúng amount nhưng sai sales order item để lấp cost của dòng 10.

### 17.3. Ngày 25/06 và tổng

| Dòng | Revenue | COGS | Gross margin |
|---|---:|---:|---:|
| 10 | 1.500.000 | 1.000.000 | 500.000 |
| 20 | 700.000 | 400.000 | 300.000 |
| Tổng | 2.200.000 | 1.400.000 | 800.000 |

Tồn riêng và open delivery quantities cuối đều 0. Cost increase dòng 10:

~~~text
10 × 10.000 = 100.000
Original expected margin dòng 10
= 10 × (150.000 − 90.000) = 600.000
Final margin = 500.000
Margin giảm = 100.000
~~~

Không cộng order costs 1.400.000 thêm lần nữa vào COGS 1.400.000. Chúng là nguồn và đích của cùng cost chain trong giả định mẫu.

### 17.4. Technical strategy và valuation chưa được cho

Trên SAP, phải ghi rõ môi trường dùng valuated hay nonvaluated sales order stock hoặc strategy nào được hỗ trợ. Điều này ảnh hưởng cost object, valuation và settlement flow.

Đề quy định COGS bằng cost của số giao, nhưng chưa cho technical customizing. Không gọi mọi MTO strategy là có cùng GR accounting. Trong test, trace từng item qua order, stock segment, GR/GI, billing và receiver.

Một amount đúng tổng mà gắn sai dòng 10/20 vẫn không đạt. Chỉ total company margin đúng có thể che cross-item misallocation.

## 18. Nhánh thu hồi: quantity, receivable và return valuation tách riêng

### 18.1. Reset đúng trạng thái đầu nhánh

Bắt đầu từ cuối MO-06: 60 TP-14 và 5 TP-16 trong kho; 30 TP-14 tại KH-06. Nhánh lỗi đóng gói chỉ ảnh hưởng TP-14 và TH-14 bao phủ cả 90 TP-14.

Không cộng nhánh G-16 lỗi vào TH-14. Nếu chỉ G-16 lỗi, giữ 5 TP-16 và truy một unit đã loại, không có TP-16 trong PX-06.

### 18.2. Quantity recall

| Mốc | TP-14 đã cách ly tại nhà máy | TP-14 còn tại khách | TP-16 khả dụng |
|---|---:|---:|---:|
| Bắt đầu TH-14 | 60 | 30 | 5 |
| Sau RT-14A nhận 18 | 78 | 12 | 5 |
| Sau RT-14B nhận 12 | 90 | 0 | 5 |

Replay RT-14A không làm returned quantity tăng thêm 18. Chỉ đóng hồ sơ sau đủ số lượng và quyết định xử lý, không chỉ vì receivable đã 0.

90 bị cách ly không đồng nghĩa đã scrap 90. Không tạo scrap expense hoặc write-off khi chưa có quyết định và chứng từ.

### 18.3. Revenue và AR

Riêng nhánh này giá bán 110.000/bộ, INV-14 cho 30 bộ là 3.300.000 và chưa thu tiền. Chỉ lập chứng từ giảm sau nhận hàng.

~~~text
RT-14A: 18 × 110.000 = 1.980.000 credit
AR còn = 3.300.000 − 1.980.000 = 1.320.000

RT-14B: 12 × 110.000 = 1.320.000 credit
AR cuối = 0
~~~

Không refund cash vì invoice chưa thanh toán. Số 110.000 là giá bán, không dùng để định giá 18/12 returned units trong inventory.

### 18.4. Nhận hàng không tự quyết định inventory value

Customer returns có thể đi valuated hoặc nonvaluated returns stock, và thời điểm ownership/valuation phụ thuộc quy trình, compensation decision và configuration. SAP mô tả những lựa chọn đó trong returns logistics; valuation cũng có thể tham chiếu preceding sales process theo setting. [SAP – Returns Logistics and Returns Stock](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ec5057f7b5d04f9f95231713116b9a98.html)

Vì ca chưa cho technical return valuation, không khẳng định:
- 18 units đã tự tăng inventory theo 110.000.
- AR credit 1.980.000 chính là COGS reversal.
- Toàn bộ 90 cách ly đã có cùng một valuation/write-down.
- Return GR chắc chắn sinh FI ngay trong mọi solution.

Cần material document, stock ownership/type và accounting evidence của return. Credit memo và returned stock value trả lời hai câu hỏi khác nhau.

### 18.5. Kết luận được phép từ dữ kiện

Có thể xác nhận quantities TH-14, credit amounts và AR 0 theo đề. Inventory/COGS effects của return phải được báo theo actual design/documents, không tự bổ sung assumptions để làm margin report đầy đủ.

SAP mô tả returns valuation transactions và credit memo là các sự kiện cần trace nhất quán qua controlling object trong những scenarios tương ứng. [SAP – Tracking Customer Returns](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/7b24a64d9d0941bda1afa753263d9e39/88d0722f83c84365a9a9f88f9994c466.html)

## 19. Nhánh ME-20: joint cost và stock availability

### 19.1. Quantity/mass balance

ME-20 riêng dùng 250 KG NL-40 40% và 750 KG nước để giữ 100 KG hoạt chất trong tổng 1.000 KG. Dùng CT-02 hiệu lực từ 18/06; không dùng NL-39 hết hạn hoặc NL-41 chưa duyệt. Phiếu cân 250.000 g bằng 250 KG.

Outputs:

~~~text
SP-A 600 + SP-B 300 + PP-20 60 + hao hụt 40
= 1.000 KG
~~~

Không nhập 40 KG hao hụt như stock. Không tăng A/B để bù một phiếu phụ phẩm bị thiếu.

### 19.2. Cost bridge

~~~text
Joint cost = 12.600.000
By-product credit = 60 × 10.000 = 600.000
Net co-product cost = 12.000.000
~~~

Approved weights 3:1:

| Output | Allocated cost | Quantity produced | Unit cost |
|---|---:|---:|---:|
| SP-A | 9.000.000 | 600 KG | 15.000/KG |
| SP-B | 3.000.000 | 300 KG | 10.000/KG |
| Tổng co-products | 12.000.000 | 900 KG | Không dùng average chung thay từng output |

Theo đề, unit costs phân bổ dùng produced quantities, gồm A2 còn chờ kiểm. Không đổi mẫu số A thành 400 vì chỉ A1 available.

### 19.3. Available quantity và allocated value

A1 đạt 400, A2 chờ kiểm 200, B1 đạt 300. Trước release A2, co-products available 700 KG; sau release là 900 KG.

Theo allocation giả định của bài, A1 và A2 có thể được phân tích:

~~~text
A1: 400 × 15.000 = 6.000.000
A2: 200 × 15.000 = 3.000.000
B1: 300 × 10.000 = 3.000.000
~~~

Đây là breakdown trên allocation của mẫu. Nó không tự chứng minh từng batch có technical separate valuation trong SAP hoặc A2 là WIP accounting. Cần kiểm GR, stock type, cost assignment và valuation design thật.

### 19.4. Lỗi thiếu PP-20

Không có phiếu PP-20:

~~~text
Quantity mới giải thích được = 600 + 300 + 40 = 940 KG
Thiếu output record = 60 KG
Thiếu cost credit = 600.000
~~~

Nạp đúng phiếu PP-20, không tạo 60 KG A/B. Sau correction cần đọc cả mass balance lẫn cost bridge.

Nhánh weights 2:1 cho A 8.000.000 và B 4.000.000, tổng vẫn 12.000.000. Không cộng với allocation 3:1; đây là bản thử khác.

### 19.5. Batch correction và genealogy

Blend 50 KG A1 + 30 KG A2 thành 80 KG A3 phải ghi cả hai parents; A1 còn 350, A2 còn 170. Không tính 80 KG A3 như output mới ngoài 600 KG SP-A.

Nếu 200 KG nhập nhầm A1 thay A2, đảo đúng phiếu sai rồi ghi đúng A2. Reconcile SP-A tổng 600. Một journal reclassification không tự sửa genealogy hoặc QM state.

## 20. Nhánh đầu vào và bảo trì: ngăn cost double count

### 20.1. IQ-06 độc lập

Nhận 100 G1 vào IQ-06, 92 đạt, 8 reject và trả theo RTV-06 trước invoice. Bên mua đồng ý đóng phần thiếu, chỉ chấp nhận:

~~~text
92 × 5.000 = 460.000
~~~

Không ghi invoice 500.000 rồi bỏ 40.000 vào production variance của MO-06. Đây là procurement branch độc lập. Không cộng 92 vòng vào G-14/G-16 hoặc stock cuối MO-06.

### 20.2. PM-22 độc lập

PM-22 issue 2 phụ tùng và return 1:

~~~text
Net material = (2 − 1) × 150.000 = 150.000
Labor = 1,5 × 200.000 = 300.000
Service = 250.000
Total = 700.000
~~~

Settlement tới CC-01 theo đề. Nếu service cost đã được ghi khi nghiệm thu, invoice khớp không tạo expense thứ hai. Chứng từ logistics/service acceptance, invoice và settlement cần nối đúng reference.

Không đưa 700.000 vào MO-06. Một báo cáo factory-wide có thể phân tích maintenance theo mục tiêu khác, nhưng phải có scope/allocations thật, không tự tạo quan hệ vì cùng NM01.

### 20.3. Một nguyên tắc chung

Giao dịch tiếp theo thường xác nhận, thanh toán hoặc chuyển một value đã ghi trước. Trước khi cộng amount, hỏi nó là source cost mới, movement của stock, settlement transfer, invoice clearing hay reclassification.

Đây là cách tránh double count qua cả PP, MM, CO, FI và SD.

## 21. Quy trình đối chiếu có thể bàn giao

### Bước 1 — Chốt scope và thời điểm

Ghi scenario/run ID, period, orders/materials, plant/valuation area, stock segments, currency, ledger/view và preliminary/actual stage. Đối với ca chính, scope là MO-06 và transactions đã nêu tới trạng thái cuối.

Không trộn TH-14, SO-M6, ME-20, IQ-06 hoặc PM-22 vào một table total không có scenario key.

### Bước 2 — Lấy nguồn theo grain

Giữ riêng material movement items, confirmation events, cost line items, GR/GI, inventory snapshot, settlement records và journal lines. Ghi khóa nối và quan hệ một-nhiều.

Không join header amount với mọi items mà không kiểm duplication. Không lấy total report rồi phân ngược xuống từng item theo tỷ lệ tùy ý nếu cần source trace.

### Bước 3 — Reconcile quantities

Kiểm inputs, outputs, rework, scrap, WIP và ending stocks. Với MO-06, phải giải thích được 100 assembled, 95 good, 5 scrap, 0 WIP; 206 vòng issue và 65 FG ending.

Nếu quantity sai, dừng kết luận value tại phần bị ảnh hưởng và xử lý source. Vẫn có thể tiếp tục các checks độc lập khác, nhưng không báo toàn scope đạt.

### Bước 4 — Reconcile source costs

Đọc actual lines 7.650.000. Kiểm signs, cancellations, duplicate CF-16 và phiếu 6 G1. Xác định overhead đã ghi đúng một lần và không trộn PM costs.

### Bước 5 — Kiểm valuation của receipt/issue

Đọc price basis, price unit và posting date của GR/GI. Expected 95 × 75.000 và 30 × 75.000. Không dùng current master price để dựng lại historical values nếu đã có documents.

### Bước 6 — Nối inventory subledger với accounting

Truy material document tới accounting effect trong scope. Đọc stock accounts, consumption/COGS, offset lines, company/ledger/currency và reversals.

Nếu G/L report chứa nhiều vật tư, cần bridge phạm vi account; không yêu cầu total account bằng riêng 4.875.000.

### Bước 7 — Reconcile order balance và receiver

Actual 7.650.000 − GR 7.125.000 = 525.000. Kiểm settlement rule/receiver approval, actual document và sender balance 0 theo bài thử. Sau settlement, đưa variance receiver vào bridge, không để nó biến mất khỏi explanation.

### Bước 8 — Xác định trạng thái closing

Ghi WIP final, variance calculation scope, settlement và downstream Actual Costing đã tới đâu. Bài chính chưa phân bổ variance vào COGS; giữ 2.250.000.

### Bước 9 — Đọc report presentation

Kiểm COGS split, fixed/variable, subtotal, main/auxiliary, unit/lot và scenarios. Nhiều apparent differences nằm ở display scope, nhưng chỉ kết luận như vậy khi source evidence chứng minh.

### Bước 10 — Lập kết luận và exceptions

Mỗi exception cần amount/quantity, source reference, expected, actual, root-cause layer, owner, correction reference và trạng thái readback. Không viết một cột “đã xử lý” cho cả logistics, valuation và FI.

## 22. Chẩn đoán theo triệu chứng

### 22.1. Quantity đúng nhưng GR value sai

Nếu 95 good GR nhưng value 7.650.000, cần kiểm price selection/price unit và có đang đọc actual allocation report thay GR document không. Expected GR của ca là 7.125.000.

Không chia amount sai cho 95 rồi đổi standard master để hợp thức hóa historical posting. Xác định document source và correction path.

### 22.2. Inventory quantity 65 nhưng value 5.234.210,53

Số này gần 65 × actual average 80.526,315789. Có thể báo cáo đã tự phân bổ toàn actual theo good quantity. Nó không phải stock value theo standard của ca.

Kiểm report formula và trạng thái revaluation. Nếu chưa có downstream run/posting, không sửa ledger theo formula của spreadsheet. Nếu một environment thật đã post revaluation, phải bổ sung scope/evidence của quy trình đó và tách khỏi expected stage của ca.

### 22.3. COGS bị nhân đôi thành 4.500.000

Kiểm đã cộng original COGS với target COGS split nhưng bỏ offset chưa. Cũng kiểm duplicate PGI hoặc report join lặp.

Hai nguyên nhân khác nhau có thể cùng amount. Chỉ sửa sau khi xác định document flow, không tự chia đôi report total.

### 22.4. COGS bằng 3.300.000

Đây là 30 × 110.000 của nhánh recall sales price, không phải 30 × 75.000 standard cost. Kiểm báo cáo có dùng revenue amount như valuation cost không, hoặc trộn scenarios.

Một billing amount không thay GI value. Credit memo cũng không tự bằng cost reversal.

### 22.5. Order variance chỉ 150.000

Có thể report đang chỉ đọc incremental rework, hoặc GR credit đã dùng planned 100 × 75.000 thay actual 95. Kiểm scope và quantities.

Total order gap của ca là 525.000. Không ép một variance-category report riêng phải bằng total nếu chính report chỉ hiển thị một phần; cần label và bridge.

### 22.6. Actual 7.800.000

Chênh 150.000 khớp duplicate material 30.000 plus labor 120.000 của CF-16. Tra references và processing state để xác nhận, không kết luận chỉ từ phép trừ.

Correction phải xử lý đúng duplicate business posting. Một journal credit vô danh chưa sửa quantity, MES state hoặc trace.

### 22.7. Không thấy accounting document

Kiểm thao tác đã post hay mới save delivery/picking, movement có financial impact không, stock có valuated không, document accounting có lỗi interface không và quyền đọc có đủ không.

Không mọi stock-status change đều sinh valuation journal. Nhưng với GR/GI valuated expected của ca, cần trace actual accounting evidence. Nếu đang dùng nonvaluated returns stock, kết luận khác với ordinary FG GR.

### 22.8. Stock report và G/L chênh đúng 525.000

Có thể đang cộng variance account vào inventory scope, hoặc so actual allocation với standard stock. Kiểm account selection và closing stage.

Không đưa variance vào stock account chỉ để hai report bằng. Trước hết xác định report nào đang đọc stock, production difference hoặc actual valuation.

### 22.9. Quantity return đúng, AR sai

Kiểm credit documents chỉ được tạo sau receipts, quantities 18/12, selling price 110.000 và references INV-14. Replay RT-14A không được tạo credit lặp.

Không tăng goods return quantity để làm AR giảm đúng. Logistics return và commercial credit cần nối nhau, nhưng là hai loại effect.

### 22.10. Total margin MTO đúng nhưng dòng sai

Dòng 10 có thể bị credit cost của dòng 20 và dòng 20 nhận ngược phần khác, khiến total vẫn 800.000. Phải reconcile từng sales order item, không chỉ customer total.

Test từ chối dùng stock dòng 20 cho dòng 10 giúp chứng minh business scope, nhưng accounting assignment vẫn cần đọc sau GR/GI/billing.

### 22.11. Mẻ ME-20 thiếu 600.000 credit

Kiểm PP-20 receipt và cost treatment. Không thay weight A/B để “hấp thụ” khoản thiếu mà bỏ source. Mass balance thiếu 60 KG cũng là bằng chứng cùng lỗi.

### 22.12. Rounding hay scope?

Nếu difference vài đồng, kiểm precision và price unit. Nếu difference hàng trăm nghìn khớp một transaction hoặc scenario khác, kiểm scope/source trước.

Tolerance phải được định nghĩa theo mục đích và currency, không dùng một phần trăm tùy ý để bỏ mọi sai lệch có tổng nhỏ.

## 23. Ma trận kiểm tra có ý nghĩa

| Case | Điều kiện | Expected result |
|---|---|---|
| Version trace | MO-06/EC-06 | B1 và G1 hợp lệ cho ca |
| Material quantity | 100 thân, 206 G1 | Tồn 5 thân, 14 G1 |
| Output grain | Rework sáu bộ | 95 good, 5 scrap, không thêm output |
| CF-16 replay | Event đến hai lần | Cost và quantity chỉ một lần |
| Receipt valuation | GR 95 bộ | 7.125.000 theo 75.000 |
| PGI | PX-06 30 TP-14 | COGS 2.250.000 và stock giảm 30 |
| Picking replay | PK-06 lặp | Không GI thêm 30 |
| Ending FG | 95 − 30 | 65 bộ, 4.875.000 |
| Raw balance | Tồn đầu trừ issue | 320.000 ending raw value theo giá đề |
| Actual costs | Source đầy đủ | 7.650.000 |
| Order balance | Actual − GR | 525.000 |
| Settlement | Receiver đã duyệt | 525.000 đúng receiver, sender 0 |
| WIP checkpoint | 15/06 material-only | 360.000 không cộng actual |
| Final WIP | 17/06 final output | 0 theo ca; accounting clearing nếu có |
| COGS split | Nếu được dùng | Net COGS không nhân đôi |
| Closing stage | Chưa có actual revaluation trong đề | Không tự phân bổ 525.000 vào COGS/stock |
| MTO | SO-M6 item scope | Margins 500.000 và 300.000, total 800.000 |
| Recall | TH-14/RT-A/B | Quantities đúng, AR 0, không cash refund |
| Joint production | ME-20 riêng | 600.000 by-product credit, net 12.000.000 |
| Procurement/PM | Các nhánh riêng | Không trộn inventory/cost vào MO-06 |

Mỗi dòng cần actual result, actor, thời gian, system/context và technical references. Expected table không phải bằng chứng đã chạy trên một SAP system thật.

Không tạo một bộ test chỉ để kiểm các công thức bảng tính. Giá trị của test nằm ở source references, selected valuation và document/accounting linkage thực tế.

## 24. Hồ sơ đối chiếu để reviewer đọc được

### 24.1. Cấu trúc evidence pack

| Phần | Nội dung |
|---|---|
| Scope | Scenario, period, objects, currency, valuation/ledger, closing stage |
| Master/config | Price control, price unit, variant/valuation basis, account determination trong scope |
| Quantity | Inputs, good/scrap/rework/WIP, stock segments và movements |
| Source costs | Material, labor, OH và references |
| Valuation | GR/GI amounts và price basis |
| Accounting | Journals, account assignments, reversals và net amounts |
| Order/settlement | Debit/credit, remaining balance, rule, receiver, documents |
| Reconciliation | Quantity bridge, GR split, actual bridge, optional raw-scope bridge |
| Exceptions | Root cause, correction, rerun/readback và owner |
| Limits | Những phần chưa close, chưa revalue hoặc chưa có technical keys |

Không cần xuất toàn bộ dữ liệu nhạy cảm cho mọi reviewer. Chỉ cung cấp trường và references đủ cho kết luận theo quyền. Không lưu bank/user secrets trong worksheet.

### 24.2. Mẫu bảng đối chiếu chính

| Chỉ tiêu | Expected | Actual readback | Reference | Kết luận |
|---|---:|---|---|---|
| Good GR quantity | 95 | Điền từ hệ thống | Material document/item | Đạt hoặc exception |
| GR value | 7.125.000 | Điền | Journal/order credit | |
| GI quantity | 30 | Điền | PX-06 technical link | |
| GI/COGS value | 2.250.000 | Điền | Material + accounting | |
| Ending FG quantity | 65 | Điền | Stock snapshot date | |
| Ending FG value | 4.875.000 | Điền | Valuation scope | |
| Actual order debit | 7.650.000 | Điền | Cost line items | |
| Remaining before settle | 525.000 | Điền | Order balance | |
| Settlement to approved receiver | 525.000 | Điền | Settlement document | |
| Sender balance after settle | 0 | Điền | Same context readback | |

Không điền actual bằng số expected khi chưa đọc hệ thống. Nếu chỉ đang làm bài giấy, gọi đây là expected worksheet và giữ rõ giới hạn.

### 24.3. Kết luận đủ phạm vi

Sau khi có evidence thực tế phù hợp, cách trình bày có thể là:

> MO-06 dùng B1 theo EC-06. Material/labor/OH source lines cho actual debit 7.650.000; CF-16 replay không thêm material, labor hoặc GR. 95 good được nhận theo 75.000, tạo GR value và order credit 7.125.000. PX-06 xuất 30 TP-14 với COGS 2.250.000; tồn 60 TP-14 + 5 TP-16 có value 4.875.000 theo scope standard. Remaining 525.000 được settle tới receiver đã duyệt, sender balance 0. Stock + COGS + variance receiver khớp actual. Chưa có downstream allocation/revaluation variance vào COGS trong phạm vi này.

Đây là mẫu expected conclusion, không phải thông báo hệ thống thực tế đã được thao tác trong lúc đọc bài.

### 24.4. Những điều cần ghi khi chưa đủ evidence

Nếu technical receiver chưa được cung cấp, không kết luận settlement posted đúng receiver. Nếu chỉ có source worksheet, không kết luận G/L đã khớp. Nếu Actual Costing chưa post, không gọi một actual-price calculation là giá trị inventory cuối đã revalue.

Một giới hạn rõ giúp người nhận biết bước tiếp theo. Nó tốt hơn một kết luận “all reconciled” không có document links.

## 25. Bài tập thực hành

Tự giải trước khi xem mục 26. Không cộng các branches độc lập. Dùng VND và bỏ qua thuế.

### Bài 1 — Quantity và source cost

Từ ca MO-06, tính tồn thân/G1, giải thích 206 vòng, good/scrap/WIP cuối và actual total. Vì sao sáu rework units không tạo output thêm? Nếu PK-06 xác nhận lặp, quantity xuất có tăng không?

### Bài 2 — GR, COGS và tồn

Với standard 75.000, GR 95 và GI 30, tính GR value, COGS, ending FG quantity/value. Viết bridge đúng giữa ba values. Có cộng GR value với cả COGS và stock để thành total cost không?

### Bài 3 — Remaining variance

Actual 7.650.000 và GR 7.125.000. Tính remaining balance. Giải thích 150.000 + 375.000. Có được gọi hai amounts đó là categories SAP chính thức từ dữ kiện hiện có không?

### Bài 4 — Settlement và actual average

Tính actual costs/good output. Nếu settlement 525.000 tới approved receiver, costs của lệnh có tăng thêm không? Có được dùng actual average để tự đổi giá vốn 30 bộ và stock 65 bộ trước downstream run không?

### Bài 5 — Bridge cả raw và FG

Tính initial raw value, ending raw value, material consumed và added labor/OH. Viết bridge từ initial raw + added costs tới ending raw, FG, COGS và variance. Đây có phải toàn bộ trial balance của NM01 không?

### Bài 6 — Documents và duplicate

CF-16 bị ghi thêm labor 120.000 và tự issue thêm sáu G1, trong khi phiếu material riêng đã có. Actual debit sai sẽ bao nhiêu? Cần những references nào để sửa đúng? Có thể dùng một credit tay 150.000 làm đủ bằng chứng không?

### Bài 7 — MTO

Tính revenue, COGS và margin dòng 10/20 cuối 25/06. Dòng 10 giảm margin bao nhiêu so original estimate? Vì sao total margin đúng chưa đủ nếu assignments giữa hai dòng bị đổi chéo? Có lấy stock dòng 20 cho dòng 10 ngày 24/06 không?

### Bài 8 — Recall và AR

TH-14 cách ly 60, nhận 18 RT-14A rồi 12 RT-14B. Tính quarantined TP-14 và quantity tại khách từng mốc. Với selling price 110.000 và invoice unpaid, tính credits/AR. Có dùng 110.000 để định giá return inventory hoặc cash refund không?

### Bài 9 — ME-20

Tính by-product credit, net cost, allocation 3:1 và unit costs A/B. Nếu A2 chưa QM release, có chia A cost cho 400 KG available không? Nếu thiếu PP-20, sửa quantity/cost thế nào? Có cộng 80 KG A3 blend như output mới không?

### Bài 10 — Chẩn đoán report

Một report stock ghi 5.234.210,53, report COGS ghi 2.415.789,47, còn ledger standard ghi 4.875.000 và 2.250.000. Chưa có Actual Costing closing documents. Nêu một nguyên nhân formula có thể tạo hai số đầu và cách xác định report nào đáp ứng scope đề.

Một COGS split report cộng original 2.250.000 và target debits 2.250.000 thành 4.500.000. Cần kiểm gì trước khi kết luận duplicate PGI?

## 26. Đáp án và cách tự đối chiếu

### Bài 1

~~~text
Thân cuối = 105 − 100 = 5
G1 cuối = 220 − 200 − 6 = 14
206 G1 = 190 trên good + 10 trên scrap + 6 tháo bỏ

Good = 90 + 5 = 95
Scrap = 4 + 1 = 5
WIP cuối = 0

Actual = 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000
       = 7.650.000
~~~

Sáu rework units là cùng units được xử lý lại và chờ tái kiểm, không phải sáu sản phẩm mới. PK-06 replay không làm tăng picked/GI quantity. Tác vụ kho không được cộng như sản lượng sản xuất mới.

### Bài 2

~~~text
GR = 95 × 75.000 = 7.125.000
COGS = 30 × 75.000 = 2.250.000
Ending FG quantity = 95 − 30 = 65
Ending FG value = 65 × 75.000 = 4.875.000

COGS + ending FG = 7.125.000 = GR
~~~

Không cộng GR + COGS + ending FG. COGS và ending FG là hai phần của cùng GR value.

### Bài 3

~~~text
Remaining = 7.650.000 − 7.125.000 = 525.000 bất lợi

Rework increment = 6 × 5.000 + 120.000 = 150.000
Credit giảm so 100 good chuẩn = 5 × 75.000 = 375.000
150.000 + 375.000 = 525.000
~~~

Chỉ là bridge theo dữ kiện. Chưa đủ released target cost itemization, actual quantities/accounts và variance settings để gán SAP categories. Không gọi toàn 525.000 là scrap hoặc toàn bộ là rework.

### Bài 4

~~~text
7.650.000 ÷ 95 ≈ 80.526,315789 VND/bộ
~~~

Đây là analytical average, không phải GR price đã post hoặc PUP đã close. Settlement chuyển phần remaining, actual source costs vẫn 7.650.000, không 8.175.000.

Theo scope đề, không tự đổi COGS/stock bằng average hoặc phân bổ variance 30/95 và 65/95. Bridge đúng:

~~~text
4.875.000 FG + 2.250.000 COGS + 525.000 variance = 7.650.000
~~~

### Bài 5

~~~text
Initial raw = 105 × 50.000 + 220 × 5.000 = 6.350.000
Ending raw = 5 × 50.000 + 14 × 5.000 = 320.000
Material consumed = 6.030.000

Added labor/OH = 1.120.000 + 500.000 = 1.620.000

6.350.000 + 1.620.000 = 7.970.000
320.000 + 4.875.000 + 2.250.000 + 525.000 = 7.970.000
~~~

Đây là modeled-value bridge trong scope ca, không phải full company trial balance. Nó chưa bao phủ cash/AP, counterparts của internal allocations hoặc các operations khác.

### Bài 6

~~~text
Sai actual = 7.650.000 + 120.000 + 6 × 5.000
           = 7.800.000
~~~

Cần CF-16 business reference, message attempts/timestamps, confirmation/activity document, original material document 6 G1, duplicate material document nếu có, accounting/cost lines và reversal/correction references.

Một credit tay 150.000 không đủ chứng minh quantity, source state và trace đã sửa. Phải xử lý đúng posting sai bằng supported flow và đọc lại inventory cùng costs.

### Bài 7

| Dòng | Revenue | COGS | Margin |
|---|---:|---:|---:|
| 10 | 10 × 150.000 = 1.500.000 | 10 × 100.000 = 1.000.000 | 500.000 |
| 20 | 5 × 140.000 = 700.000 | 5 × 80.000 = 400.000 | 300.000 |
| Tổng | 2.200.000 | 1.400.000 | 800.000 |

Original expected margin dòng 10 là 10 × (150.000 − 90.000) = 600.000, giảm 100.000 do X. Assignments đổi chéo có thể bù trừ ở total nhưng sai margin từng item và stock permissions.

Thử lấy stock dòng 20 cho dòng 10 ngày 24/06 phải bị từ chối theo ca. Đúng physical quantity không thay đúng sales order item.

### Bài 8

| Mốc | TP-14 cách ly | TP-14 tại khách |
|---|---:|---:|
| Trước returns | 60 | 30 |
| Sau RT-14A | 78 | 12 |
| Sau RT-14B | 90 | 0 |

TP-16 vẫn khả dụng 5. RT-14A replay không thêm 18.

~~~text
Invoice = 30 × 110.000 = 3.300.000
Credit A = 18 × 110.000 = 1.980.000
AR sau A = 1.320.000
Credit B = 12 × 110.000 = 1.320.000
AR cuối = 0
~~~

Không cash refund vì invoice unpaid. Selling price không tự là return inventory valuation. Return stock/accounting cần technical design, ownership, valuation basis và documents riêng; quarantine không tự là scrap/write-down.

### Bài 9

~~~text
PP credit = 60 × 10.000 = 600.000
Net cost = 12.600.000 − 600.000 = 12.000.000

A = 9.000.000; unit = 9.000.000 ÷ 600 = 15.000/KG
B = 3.000.000; unit = 3.000.000 ÷ 300 = 10.000/KG
~~~

Đề dùng produced quantities, nên không chia A cost chỉ cho 400 KG available. A2 chưa release không tự là WIP accounting.

Thiếu PP-20 thì nạp đúng 60 KG receipt và 600.000 credit, không tăng A/B. A3 80 KG là blend từ 50 A1 + 30 A2; phải giữ parents và remaining A1 350/A2 170, không tăng tổng SP-A 600.

### Bài 10

Hai số đầu có thể do actual average 7.650.000/95 được nhân với 65 và 30:

~~~text
65 × 80.526,315789 ≈ 5.234.210,53
30 × 80.526,315789 ≈ 2.415.789,47
~~~

Chúng chia toàn actual cost theo good quantity. Chưa có downstream posting nên không thay ledger standard của đề. Kiểm report formula, label, scope và closing evidence; bridge của bài giữ standard stock/COGS và variance receiver riêng.

Với COGS split 4.500.000, trước hết kiểm original/target/offsetting lines và net account scope. Nếu chỉ cộng positive debits đã bỏ offset, total report sai dù PGI không duplicate. Nếu technical GI references có hai active postings, đó là một nguyên nhân khác cần correction theo source.

## 27. Những câu hỏi trước khi ký xác nhận

Một kết quả đối chiếu chỉ đủ rõ khi reviewer trả lời được:

- Đang reconcile quantity, source cost, GR value, COGS, stock hay variance receiver?
- Các reports có cùng scenario, date, currency và valuation stage không?
- Có một giá trị đang xuất hiện ở cả subtotal và detail hoặc sender và receiver không?
- Rework, picking, GI, billing và returns có giữ đúng grain không?
- Giá standard, analytical actual average và actual revaluation đã được gọi đúng tên chưa?
- Mỗi amount có source document và accounting effect phù hợp không?
- Những kết quả chưa có technical keys hoặc chưa post đã được ghi rõ giới hạn chưa?

Với ca chính NM-06, đường đối chiếu cần giữ là 7.650.000 actual costs → 7.125.000 GR + 525.000 variance, rồi 7.125.000 GR → 4.875.000 ending FG + 2.250.000 COGS. Documents và references phải giải thích được cả hai bước trước khi xem các phân bổ tiếp theo.
