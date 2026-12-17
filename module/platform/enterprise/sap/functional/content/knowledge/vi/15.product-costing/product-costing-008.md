# Xác định WIP, variance và settlement trong quy trình cuối kỳ

## 1. Ba câu hỏi khác nhau trong cùng một quy trình đóng kỳ

Một lệnh sản xuất đã phát sinh 7.650.000 VND chi phí và nhập kho 95 bộ theo giá chuẩn 75.000 VND/bộ. Người vận hành nói đã hoàn tất sản xuất. Kế toán thấy số dư lệnh 525.000 VND. Báo cáo kho còn 65 bộ. Nếu gọi tất cả những số này là “giá thành”, việc đối chiếu sẽ khó rõ ràng.

Cuối kỳ cần trả lời ba câu hỏi riêng:

| Nội dung | Câu hỏi |
|---|---|
| WIP – Work in Process | Phần nào còn dở dang và được đánh giá theo phương pháp nào? |
| Variance – Chênh lệch | Chi phí thực tế khác giá trị mục tiêu hoặc giá trị đã ghi có lệnh như thế nào? |
| Settlement – Quyết toán/chuyển chi phí | Giá trị cần chuyển đi được ghi tới receiver nào và bằng chứng nào xác nhận? |

WIP không phải một chi phí mới cộng thêm vào actual debit. Variance không phải luôn là “thực tế trừ kế hoạch ban đầu”. Settlement không xóa lịch sử chi phí và cũng không tự nói rằng giá vốn hàng đã bán được điều chỉnh tới actual cost.

Bài học dùng nhánh MO-06 của NM-06 làm trọng tâm. Từ dữ liệu sản xuất, người học cần đi đến bảng cân đối số lượng, chi phí, giá trị nhập kho, số dư lệnh, WIP theo phạm vi được cho và settlement. Các nhánh phối trộn, MTO và bảo trì chỉ xuất hiện khi cần phân biệt phương pháp; không cộng chi phí các nhánh đó vào MO-06.

SAP mô tả lệnh nhận actual consumption costs ở bên debit và được credit khi nhập kho. Trạng thái hoàn tất cùng receiver quyết định cách xử lý WIP hoặc order balance. Từng giải pháp có thể thực hiện định kỳ hoặc theo business events. [SAP – Work in Process, Variances, and Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/a5787e40787a4b4eb7c8c69d1faeba38.html?locale=en-US)

## 2. Xác định giải pháp trước khi chọn thao tác

### 2.1. Không có một chuỗi transaction chung cho mọi hệ thống

Trước khi chạy cuối kỳ, ghi:

- SAP S/4HANA Public Edition, Private Edition hoặc on-premise, cùng release.
- Product Cost by Order, Product Cost by Period hay một mô hình khác.
- Lệnh production, process order, product cost collector hoặc cost object liên quan.
- Traditional period-end processing hay Event-Based Production Cost Posting.
- Settlement type, receiver và cơ chế WIP được hỗ trợ.
- Company code, controlling context, period, currency và ledger/valuation view khi áp dụng.

Trong một số môi trường truyền thống, có thể gặp KKAX/KKAO cho WIP, KKS2/KKS1 cho variance và KO88/CO88 cho settlement đơn lẻ hoặc tập thể. Tên transaction không thay yêu cầu xác định đúng quy trình, quyền và release. Public Edition có apps/jobs và cấu hình scope riêng; không yêu cầu mọi tenant dùng SAP GUI transaction.

Với event-based processing, nhiều giá trị có thể được tính hoặc post khi phát sinh business event. Cuối kỳ vẫn cần kiểm exceptions, completeness và kết quả accounting; không chạy lại một chuỗi định kỳ truyền thống nếu điều đó không thuộc thiết kế.

### 2.2. Quy trình là đối tượng kiểm soát, không phải danh sách nút bấm

Một flow đủ rõ phải cho biết:

1. Khi nào logistics được chốt.
2. Đầu vào chi phí nào phải đầy đủ.
3. Status nào đã đạt thật sự.
4. WIP được tính hoặc clear ra sao.
5. Variance được tính theo basis nào.
6. Receiver nào nhận settlement.
7. Postings nào chứng minh kết quả.
8. Nếu có late cost, reversal hoặc lỗi thì xử lý theo đường nào.

Không đổi trạng thái TECO chỉ để làm WIP biến mất. Không settle vào một cost center bất kỳ để số dư lệnh về 0. Hai thao tác có thể làm báo cáo cân nhưng trái bản chất nghiệp vụ.

## 3. Dữ liệu MO-06 đủ để người học tự đối chiếu

### 3.1. Phạm vi ca chính

Nhà máy giả lập NM01, tháng 06/2026, giờ Việt Nam. Bỏ qua thuế và mọi khoản ngoài dữ kiện. MO-06 phát hành ngày 14/06 cho 100 bộ V6.

BOM B1 có hiệu lực đến hết 14/06, mỗi bộ dùng một thân và hai vòng G1. B2 dùng G2 từ 15/06 cho lệnh mới. MO-06 giữ B1 theo phê duyệt EC-06 ký ngày 13/06. Không tự thay G1 thành G2 trên MO-06 chỉ vì ngày xử lý đã qua 15/06.

Giá và tồn đầu vật tư:

| Vật tư | Giá | Tồn đầu |
|---|---:|---:|
| Thân | 50.000/bộ phận | 105 |
| Vòng G1 | 5.000/vòng | 220 |

MO-07 cho 10 bộ mới ngày 15/06 dùng B2, cần 10 thân và 20 G2. MO-07 chỉ là lệnh đối chứng phiên bản trên bản sao; không xuất vật tư từ kho ca chính MO-06.

### 3.2. Diễn biến sản xuất

| Mốc | Ghi nhận |
|---|---|
| 14/06 | Cấp 100 thân, 200 vòng G1 lô G-14; nhân công 1.000.000 và chi phí chung 500.000 |
| 15/06 | 90 đạt lần đầu, 6 chờ làm lại, 4 loại; cả 100 đã qua lắp ráp |
| 16/06 | Thêm 6 vòng G1 lô G-16; mỗi bộ làm lại thay một vòng; nhân công làm lại 120.000 |
| 17/06 | Tái kiểm 5 đạt, 1 loại; nhập 95 bộ tốt; xuất 30 bộ đạt lần đầu theo PX-06 |

Ngày 15/06, 6 bộ là dở dang; 90 bộ hoàn tất nhưng chờ nhập kho phải theo dõi riêng. Bài tập giản lược đánh giá phần dở dang theo vật tư:

~~~text
6 × (50.000 + 2 × 5.000) = 360.000 VND
~~~

**360.000 là giả định kiểm thử cho 6 bộ của ca, không phải công thức WIP mặc định của SAP.** Khoản này đã nằm trong vật tư đã cấp, không cộng thêm vào tổng chi phí lệnh.

### 3.3. Mốc MES và replay

CF-16 do MES ghi lúc 14:00 ngày 16/06, ERP nhận 14:20 và nhận lặp 14:25. Phải chỉ ghi một lần:

- 6 bộ đã qua thao tác làm lại.
- 6 vòng thay, đối chiếu với phiếu cấp riêng.
- 120.000 nhân công làm lại.

Phiếu cấp 6 vòng đã ghi riêng không được xuất tiếp khi nhận CF-16. Sáu bộ còn chờ tái kiểm tới 17/06, chưa phải sáu thành phẩm nhập thêm.

### 3.4. Kết quả cuối ca và giá chuẩn

| Chỉ tiêu | Dữ kiện |
|---|---:|
| Sản phẩm tốt | 95 bộ |
| Phế cuối cùng | 5 bộ |
| Dở dang cuối | 0 |
| Giá nhập tiêu chuẩn | 75.000/bộ |
| Giá trị nhập 95 bộ | 7.125.000 |
| Giá vốn xuất 30 bộ | 2.250.000 |
| Tồn thành phẩm 65 bộ | 4.875.000 |
| Chi phí thực tế lệnh | 7.650.000 |
| Chênh lệch bất lợi trước settlement | 525.000 |

Trong bài thử settlement, chuyển đủ 525.000 tới receiver đã được duyệt và số dư lệnh về 0. Chưa phân bổ chênh lệch vào giá vốn. Không tự tăng giá vốn 30 bộ hoặc giá tồn 65 bộ theo tỷ lệ.

## 4. Các loại số dư và số tiền cần phân biệt

### 4.1. Actual debit, goods receipt credit và balance

Một cách đọc rút gọn:

~~~text
Actual debit của lệnh
− Actual credit từ nhập kho
− Các credit hợp lệ khác, nếu có
= Balance trước settlement trong phạm vi đang đọc
~~~

Balance dương cho thấy debit lớn hơn credit. Nó chưa tự là WIP, vì interpretation còn phụ thuộc status, phương pháp và scope. Một lệnh chưa nhập kho có thể có balance lớn dù nhiều sản phẩm đã hoàn tất vật lý.

Với MO-06 cuối ca:

~~~text
7.650.000 debit − 7.125.000 GR credit = 525.000
~~~

Không đưa giá vốn PX-06 trừ thêm vào lệnh: giá vốn là bước xuất thành phẩm sau GR, còn lệnh đã được credit khi 95 bộ nhập kho.

### 4.2. Kế hoạch, target và actual

Planned cost của 100 bộ dự tính không tự là target cost của 95 bộ delivered. Target cost phụ thuộc costing basis, delivered/yield quantities và target cost version trong giải pháp.

Ca cho giá chuẩn 75.000 nhưng không cung cấp toàn bộ released standard cost estimate itemization, target cost version, variance key và variance variant. Vì vậy tính được order balance/total gap 525.000, nhưng chưa đủ để gắn từng đồng vào các variance categories chuẩn của SAP.

### 4.3. WIP calculation và WIP posting

Trong quy trình truyền thống, WIP được tính rồi posting thông qua settlement theo rules. Trong event-based processing, calculation/posting có thể được kích hoạt bởi sự kiện. Dù cách nào, một số tiền trên màn hình tính chưa thay accounting document.

Cần đọc riêng:
- Logistics/physical state.
- WIP calculation result.
- WIP posting/clearing document.
- Remaining order balance và settlement result.

### 4.4. Số dư 0 không có nghĩa actual cost bằng 0

Sau settlement, lệnh có thể hết balance nhưng vẫn có lịch sử actual debit 7.650.000, GR credit 7.125.000 và settlement credit 525.000. Không xóa dòng actual khỏi báo cáo phân tích chỉ vì balance bằng 0.

Tổng giá trị đã được chuyển tới receiver phải nối với nguồn, không được coi như một chi phí mới cộng vào factory total lần nữa.

## 5. Đối chiếu số lượng trước khi đối chiếu giá trị

### 5.1. Sản lượng không được nhân đôi qua trạng thái

Tại 15/06:

~~~text
90 đạt + 6 chờ làm lại + 4 loại = 100 bộ đã qua lắp ráp
~~~

Tại 17/06:

~~~text
90 đạt lần đầu + 5 đạt sau làm lại = 95 tốt
4 loại ban đầu + 1 loại sau tái kiểm = 5 phế
95 + 5 + 0 WIP = 100 bộ
~~~

Không cộng 6 bộ làm lại vào 100 để báo 106 output. Sáu bộ là cùng đối tượng được xử lý tiếp, không phải sáu bộ mới.

Không nhập 6 bộ khi CF-16 đến. Chỉ 5 bộ làm lại đạt được nhập cùng 90 bộ ban đầu sau kết quả 17/06.

### 5.2. Vật tư

~~~text
Thân xuất = 100
Thân tồn cuối = 105 − 100 = 5

Vòng xuất = 200 + 6 = 206
Vòng tồn cuối = 220 − 206 = 14
~~~

206 vòng đã xuất được giải thích:

| Nơi sử dụng | Vòng |
|---|---:|
| 95 bộ tốt × 2 | 190 |
| 5 bộ phế × 2 | 10 |
| Vòng cũ bị tháo bỏ | 6 |
| Tổng | 206 |

Sáu vòng tháo bỏ là vật tư đã xuất và đã thay, không phải sáu vòng còn nằm trên sản phẩm tốt. Không trả lại kho như usable stock nếu ca không có chứng từ trả và chất lượng phù hợp.

### 5.3. Thành phẩm và xuất bán

~~~text
95 nhập − 30 xuất = 65 tồn
~~~

Nhánh trace gắn TP-14 cho 90 bộ đạt đầu và TP-16 cho 5 bộ đạt sau làm lại. PX-06 xuất 30 TP-14, nên tồn là 60 TP-14 + 5 TP-16. Dữ kiện này hỗ trợ chứng minh không có TP-16 trong hàng đã xuất, nhưng không tự tạo một cách phân bổ variance kế toán theo lô.

Nếu G-16 lỗi, chỉ khoanh vùng 5 TP-16 trong kho và một bộ đã loại; không thu hồi 30 TP-14 đã xuất vì giả định lỗi này. Đây là bằng chứng logistics, không phải một posting settlement.

### 5.4. Nhánh thiếu vật tư là bản sao riêng

Bản sao chỉ có 190 vòng trước release, thiếu 10 cho kế hoạch 200. Bổ sung 16 trước cấp phát để có đủ 206 cả làm lại, cuối G1 bằng 0.

Không cộng thêm 16 vào tồn đầu 220 của ca chính. Hai nhánh thử khác nhau. Một báo cáo trộn nhánh sẽ làm lượng và chi phí sai ngay trước khi chạy WIP.

## 6. Thu thập actual cost đầy đủ và đúng một lần

### 6.1. Debit cuối MO-06

| Nguồn | Công thức | Actual debit |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| Vòng G1 ban đầu | 200 × 5.000 | 1.000.000 |
| Vòng làm lại | 6 × 5.000 | 30.000 |
| Nhân công ban đầu | Dữ kiện | 1.000.000 |
| Chi phí chung | Dữ kiện | 500.000 |
| Nhân công làm lại | Dữ kiện | 120.000 |
| Tổng | | 7.650.000 |

Có thể gộp vòng thành 1.030.000, nhưng bridge vẫn cần phân biệt phiếu ban đầu và phiếu thêm để kiểm replay.

CF-16 replay không làm tăng 120.000 thành 240.000. Nếu hệ thống ghi thêm vòng từ confirmation trong khi phiếu material riêng đã có, actual debit có thể bị tăng sai 30.000. Phải đối chiếu reference chéo giữa MES event, confirmation, material document và cost line.

### 6.2. 500.000 overhead là số đã cho, không phải công thức cần sáng tác

Ca không cung cấp costing sheet rate/base thật. Không tự tính lại overhead theo một tỷ lệ mới hoặc chạy thêm một khoản 500.000 để “hoàn tất cuối kỳ”.

Trong SAP thật, cần xác định overhead đã được tính theo event hay chạy định kỳ, đã post hay chỉ là planned cost. Sau đó mới quyết định bước còn phải thực hiện. Bằng chứng là overhead cost line, run/reference và account assignment.

### 6.3. Không đưa chi phí bảo trì vào MO-06

PM-22 thuộc nhánh độc lập. Settlement 700.000 về CC-01 không được cộng vào 7.650.000 của MO-06. CC-01 không tự là receiver của 525.000 production variance.

Nếu doanh nghiệp thật phân bổ maintenance qua activity rate hoặc overhead, cần thiết kế và nguồn dữ liệu riêng. Ca này không cung cấp quan hệ phân bổ đó.

### 6.4. Cutoff và late posting

Ngày phát sinh, giờ MES ghi, giờ ERP nhận và posting date không phải một trường. CF-16 làm lúc 14:00, nhận 14:20 và lặp 14:25. Cutoff cần xác định event đã ghi bao nhiêu lần và vào kỳ nào.

Nếu một chi phí hợp lệ đến sau close, không tự đổi posting date hoặc xóa settlement cũ. Kiểm status, kỳ mở, approvals và quy trình điều chỉnh. Số dư mới cần được giải thích bằng late posting, không bị che bởi một lần settlement không rõ reference.

## 7. WIP vận hành và WIP kế toán

### 7.1. Mốc 15/06 là một checkpoint, chưa phải mặc nhiên khóa sổ tháng 6

Dữ kiện dừng ở 15/06 để quan sát 6 bộ đang làm lại. Đây là checkpoint trong tháng. Nếu người học muốn mô phỏng một kỳ cắt tại mốc đó, phải nói rõ đó là bản thử; không gọi việc tính 360.000 là posting cuối tháng 6 thực tế.

Tại mốc này có ba nhóm:

| Nhóm | Số bộ | Tình trạng vật lý | Cách đọc trong bài |
|---|---:|---|---|
| Đạt lần đầu | 90 | Hoàn tất, chờ GR | Theo dõi finished-awaiting-receipt riêng |
| Chờ làm lại | 6 | Chưa hoàn tất | WIP vận hành của giả định mẫu |
| Loại | 4 | Phế ban đầu | Theo dõi scrap, không good output |

Cả 100 đã nhận material và đã qua công đoạn lắp ráp. Chỉ sáu bộ đang làm lại không có nghĩa chỉ sáu bộ còn nằm trong order balance kế toán. Goods receipt chưa ghi thì credit từ GR chưa có.

### 7.2. Tính 360.000 đúng phạm vi

~~~text
Material cho một bộ = 50.000 + 2 × 5.000 = 60.000
WIP giản lược của sáu bộ = 6 × 60.000 = 360.000 VND
~~~

Phạm vi giả định chỉ dùng vật tư đã cấp của sáu bộ; không thêm tỷ lệ labor hoặc overhead vì ca không cho phép. Không chia toàn bộ actual 7.500.000 ngày 15/06 theo sáu phần trăm rồi tự nhận đó là cùng phương pháp.

Không cộng 360.000 lên actual debit. Material của sáu bộ đã nằm trong 100 thân và 200 vòng xuất ban đầu:

~~~text
Actual debit đã ghi tới 15/06
= 5.000.000 thân + 1.000.000 vòng + 1.000.000 labor + 500.000 OH
= 7.500.000
~~~

360.000 là một cách trình bày phần material dở dang trong tổng đó. Nó không phải một giao dịch mua hoặc xuất mới.

### 7.3. Vì sao SAP có thể cho một số WIP khác?

Trong mô hình Product Cost by Order truyền thống với actual-cost WIP, WIP thường liên quan chi phí hợp lệ đã debit trừ credit của lệnh còn đang sản xuất, có kiểm status và results analysis settings.

Nếu toàn bộ 7.500.000 debit tại 15/06 thuộc nguồn được tính và chưa có GR credit, một phép tính dựa toàn order balance có thể xuất phát từ 7.500.000, không từ 360.000. Số được post cuối cùng vẫn cần cấu hình và logs; không được lấy 7.500.000 ở đây làm kết luận hệ thống đã tính hoặc post thật.

Sai khác không tự là lỗi SAP. Hai phép tính đang có scope khác:

| Phép tính | Đối tượng |
|---|---|
| 360.000 trong đề | Material của 6 bộ rework chưa hoàn tất |
| Actual-cost order-based WIP | Các costs/credits của order được phương pháp chọn |
| Giá trị 90 bộ chưa GR | Sản phẩm hoàn tất vật lý nhưng chưa có receipt credit |
| Scrap | Có logic và dữ liệu riêng, không tự loại theo tỷ lệ nếu không có design |

Muốn SAP chỉ phản ánh đúng số 360.000 phải xác định giải pháp và dữ liệu hỗ trợ phương pháp đó. Không nhập tay hoặc sửa status để ép một công thức giả lập trở thành standard WIP.

### 7.4. Không dùng QM stock status thay order status

Một sản phẩm đã GR vào quality inspection stock có thể vẫn chờ QM release nhưng đã tạo inventory và credit lệnh theo valuation của giao dịch. “Chờ kiểm” vì vậy không đồng nghĩa mọi trường hợp đều là WIP của manufacturing order.

Trong MO-06, đề cho GR của toàn 95 good units diễn ra 17/06. Với một thiết kế khác, thời điểm GR và QM release có thể khác. Người Functional phải đọc material/accounting document, không chỉ phiếu chất lượng.

## 8. WIP theo order status và phương pháp

### 8.1. Status có vai trò kế toán

Trong mô hình truyền thống Product Cost by Order với full settlement, lệnh released nhưng chưa DLV/TECO có thể được tính WIP theo actual costs. Khi DLV hoặc TECO, WIP được clear theo phương pháp và variance của lệnh hoàn tất được xử lý. SAP nhấn mạnh status là đầu vào của WIP, variance và settlement trong scenario này. [SAP – Product Cost by Order Scenario](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361878410.html)

Điều này không có nghĩa gắn TECO là bằng chứng tất cả vật tư, confirmations và invoices đã đủ. Người vận hành cần xác nhận việc hoàn tất theo quy trình; kế toán cần kiểm đầy đủ chi phí và receipt.

### 8.2. Trạng thái thường gặp cần đọc đúng ý nghĩa

| Trạng thái hoặc dấu hiệu | Cần kiểm |
|---|---|
| REL | Lệnh đã release; không chứng minh sản lượng đã hoàn tất |
| PDLV hoặc partial receipt | Đã nhận một phần; số dư còn có thể liên quan WIP |
| DLV | Delivery completed theo logic/tolerances hệ thống; kiểm final quantities |
| TECO | Technical completion được xác lập; không thay invoice completeness |
| CLSD hoặc đóng nghiệp vụ | Kiểm điều kiện và balance theo giải pháp |
| Final confirmation | Thao tác đã được xác nhận cuối; không tự thay final GR |
| QM accepted | Kết quả chất lượng; không tự thay logistics/accounting status |

Ca không chỉ định technical status code thực tế đã được ghi cho MO-06. Trong môi trường test phải điền status thật, thời điểm, actor và reference trước khi kết luận WIP/variance routine nào được dùng.

### 8.3. Cumulative và periodic không được trộn

Mô hình full settlement/cumulative thường tập trung toàn bộ cycle của manufacturing order. Mô hình periodic có basis theo kỳ và WIP/variance logic khác. Product cost collectors thường thuộc periodic approach.

SAP mô tả cumulative variance yêu cầu settlement type FUL và status DLV/TECO trong mô hình được tài liệu nêu; periodic calculation có settlement type PER và điều kiện khác. [SAP – Variance Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/c2de385313e57d77e10000000a441470.html)

Không lấy câu “WIP và variance không cùng tồn tại” của một full-order scenario rồi áp cho mọi periodic collector hoặc mô hình khác. Cần ghi method và target cost basis trước.

### 8.4. WIP cuối MO-06

Tới 17/06, dữ kiện vật lý là 95 good đã GR, 5 scrap, không còn dở dang. Kết quả vận hành phải là WIP quantity 0. Trong bài thử cuối kỳ, sau kiểm status hoàn tất và phương pháp đúng, không được giữ 360.000 WIP của checkpoint 15/06 như một số cộng thêm cuối kỳ.

Nếu có WIP đã post ở một kỳ/checkpoint mô phỏng trước, khi kết quả WIP chuyển về 0 cần có clearing/reversal theo cơ chế hỗ trợ. Không tự bỏ một dòng report mà không đối chiếu accounting effect.

## 9. Cấu hình WIP cần kiểm trong mô hình truyền thống

### 9.1. Chuỗi cấu hình

Những đối tượng cần đọc tùy giải pháp gồm results analysis key/version, valuation method, line IDs, assignment nguồn costs, update và posting rules. Với Product Cost by Order thực hiện actual-cost WIP, SAP mô tả các lớp cấu hình này cùng việc chọn G/L accounts cho WIP posting. [SAP – Work in Process in Product Cost by Order](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/ebfe8c53d7d8ec23e10000000a174cb4.html)

Không dùng một mã results analysis key từ tài liệu làm default cho mọi customer. Đọc key đang gắn order, phiên bản cấu hình, chart và accounts thực tế.

### 9.2. Source completeness

Kiểm các debit cost elements/accounts của material, labor, overhead và các credits có nằm đúng scope WIP không. Một account mới bị thiếu assignment có thể làm WIP sai dù tổng actual order vẫn đúng.

Line IDs giúp nhóm dữ liệu theo yêu cầu phân tích và capitalization của giải pháp. Chúng không tự đồng nghĩa mọi component của Product Cost Planning. Nếu design liên hệ hai nhóm, cần bảng mapping.

### 9.3. Calculation version và posting

Không so simulation version với posted version rồi gọi chênh lệch. Ghi year/period, version, currency và run type. Với actual FI posting, cần reference tới order và posting rules thực dùng.

Một lỗi mapping G/L có thể ngăn posting dù calculation có số. Kết luận “WIP calculated” và “WIP posted” phải được ghi riêng.

### 9.4. Kiểm giá trị mới và delta

Trong một mô hình WIP theo số dư lũy kế, kết quả kỳ mới có thể là tổng WIP cần có cuối kỳ, còn settlement post phần thay đổi so với đã post. Không coi mỗi lần chạy là một khoản WIP mới để cộng vào tồn.

Nếu tháng trước đã có 100.000 và tháng này kết quả cần có là 360.000 trong một ví dụ độc lập, phần chênh cần giải thích là 260.000 theo logic của mô hình. Đây chỉ là minh họa cơ chế delta, không bổ sung dữ kiện vào MO-06.

## 10. Event-Based WIP và variance

### 10.1. Business events có thể kích hoạt kết quả

Trong giải pháp event-based được cấu hình, goods issue, activity confirmation, goods receipt và status completion có thể làm WIP tăng, giảm hoặc được clear, thay vì đợi một routine cuối tháng riêng.

SAP mô tả với event-based WIP ở Product Cost by Order, goods issue/confirmation khi lệnh đang sản xuất có thể tăng WIP, partial GR làm giảm và DLV/TECO làm clear theo trạng thái. [SAP – Event-Based WIP Posting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/265226628667455c9b30e98fe5978917.html?version=2022.3_UPA)

Đây là logic của chức năng được tài liệu mô tả, không phải bằng chứng tenant NM01 đã kích hoạt. Trong bài triển khai, phải ghi đúng processing key và scope.

### 10.2. Event-based không loại bỏ cuối kỳ

Cuối kỳ vẫn cần kiểm:

- Events bị lỗi hoặc chưa tới ERP.
- Postings thiếu account determination.
- Duplicates và reversals.
- Trạng thái lệnh chưa đúng.
- Late costs và confirmations.
- Receiver và settlement exceptions.
- Parallel ledger/currency values khi áp dụng.

Một màn hình near-real-time không tự bảo đảm cutoff đầy đủ. CF-16 nhận lặp là ví dụ business event có thể gây tác động nếu idempotency không được thiết kế đúng.

### 10.3. Manual processing trong giải pháp event-based

Một số configurations hỗ trợ settlement được trigger theo events hoặc chạy job theo phương án được hỗ trợ. SAP mô tả cả hai cách trong Event-Based Production Cost Posting. [SAP – Event-Based Settlement and Manual Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/1171ebffae444d9fa9072364aae1b070.html?version=2608.500)

Không đồng nhất “manual” ở đây với việc chạy tùy ý một transaction cổ điển. Phải dùng path của đúng processing model và đọc log exceptions.

### 10.4. Không posting cùng giá trị hai lần

Nếu WIP đã được event-based post, không tạo thêm một journal tay chỉ vì thấy report cuối kỳ có 360.000. Nếu cần điều chỉnh, phải biết nguồn event, document và cách xử lý supported.

Khi reversal logistics, kiểm phản ứng WIP/variance của giải pháp. Không hủy một accounting document riêng lẻ rồi để logistics nguyên trạng nếu quy trình không hỗ trợ; sẽ phá link nguồn.

## 11. Variance cuối MO-06

### 11.1. Order balance có thể tính chắc chắn từ dữ kiện

~~~text
Actual debit = 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000
             = 7.650.000

GR credit = 95 × 75.000
          = 7.125.000

Balance trước settlement = 7.650.000 − 7.125.000
                          = 525.000 VND bất lợi
~~~

Chỉ có 95 bộ tốt tạo GR theo dữ kiện. Không credit lệnh cho 100 bộ kế hoạch và không credit thêm sáu bộ ở CF-16.

### 11.2. Bridge từ kế hoạch số lượng 100 tới kết quả 95

Một bridge số học hữu ích:

~~~text
100 × 75.000 = 7.500.000
Actual thêm rework = 30.000 vòng + 120.000 labor = 150.000
Giảm GR do good output chỉ 95 = 5 × 75.000 = 375.000

525.000 = 150.000 + 375.000
~~~

Bridge này giải thích vì sao balance tăng từ một cơ sở 100 bộ giá chuẩn tới kết quả thực tế. **375.000 không tự là SAP scrap variance category, và 150.000 không tự là một variance category duy nhất.**

Muốn phân loại cần target-cost basis, scrap settings, costing itemization và actual line items. Một bridge kinh tế đúng không thay engine variance calculation.

### 11.3. Không dùng actual average thay giá chuẩn đã nhập

~~~text
Actual average trên 95 good units = 7.650.000 ÷ 95
                                  ≈ 80.526,315789 VND/bộ
~~~

Đây là tỷ lệ phân tích trên phạm vi chi phí ca. Nó không tự là giá nhập kho mới hoặc periodic unit price của Material Ledger. Ca quy định GR 75.000/bộ và chưa phân bổ variance vào giá vốn.

Không lấy 80.526,315789 × 30 để viết lại COGS. Chênh lệch đang được xử lý tại receiver đã duyệt trong bước settlement của bài thử.

## 12. Target costs và variance categories

### 12.1. Chọn đúng basis

Một report có thể so actual với preliminary order plan, released standard cost hoặc alternative cost estimate. Phải biết target cost version và allocation base.

Trong cách dùng chuẩn của mô hình truyền thống, SAP phân biệt total variance, production variance, planning variance và các target cost versions tương ứng; chỉ một số kết quả liên quan settlement. Không cộng các versions thành một “tổng variance” vì chúng là các phép so khác basis. [SAP – Types of Variance Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/259142530fafff4fe10000000a44176d.html)

Với NM-06, thiếu itemization target nên không tự đặt từng amount của SAP category. Bài chỉ kết luận chắc chắn số dư 525.000 và bridge theo dữ kiện.

### 12.2. Các nhóm nguyên nhân điển hình

| Nhóm | Cần tìm trong dữ liệu |
|---|---|
| Input price | Giá material/activity actual khác basis |
| Input quantity | Lượng tiêu hao hoặc thời gian actual khác target |
| Resource usage | Dùng resource/account khác planned hoặc resource planned không dùng |
| Scrap | Số scrap và cấu hình định giá scrap |
| Output price | Giá credit output khác basis theo logic model |
| Lot size | Fixed/lot-size-independent costs và output quantity |
| Remaining | Những phần chưa được phân loại hoặc không đủ dữ liệu |

Các nhóm có thể khác khả năng hỗ trợ giữa solutions. Không giả định một event-based report có toàn bộ categories của mô hình truyền thống.

SAP có ví dụ phân biệt quantity, price và resource usage từ thay đổi lượng, giá hoặc material/cost center nguồn. [SAP – Example for Variance Calculation](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/4ecad8530439414de10000000a174cb4-334.html)

### 12.3. Áp dụng thận trọng cho MO-06

Có sáu vòng thêm và 120.000 rework labor. Chúng là actual costs phát sinh thêm theo dữ kiện. Việc chúng vào input quantity, resource usage hoặc remaining phụ thuộc source accounts, quantities target, quantities actual và variance settings.

Năm scrap có thể ảnh hưởng target và scrap analysis. Không gọi toàn bộ 525.000 là scrap. Ngược lại, không gọi toàn bộ là rework vì rework increment theo bridge chỉ 150.000.

MO-06 giữ B1 có phê duyệt, nên G1 không tự là unplanned substitute chỉ vì B2 đã có hiệu lực cho lệnh mới. Phải so với basis đúng của MO-06, không dùng MO-07 để tạo resource-usage variance giả.

### 12.4. Dữ liệu thiếu quantities

Nếu actual cost line có amount nhưng không có consumption quantity, engine có thể không tách được price và quantity theo mong đợi. Cần đọc report definitions và logs; một phần có thể nằm ở remaining categories.

Không bổ sung quantity giả chỉ để variance category đẹp. Sửa capture nguồn hoặc cấu hình theo thiết kế, rồi xử lý lại bằng reference rõ.

## 13. Settlement chuyển giá trị tới đâu?

### 13.1. Sender, receiver và rule

Sender là đối tượng đang mang costs, ở đây là MO-06. Receiver là đối tượng được phép nhận theo settlement design. Rule xác định receiver, tỷ lệ/phạm vi, thời gian và settlement type khi chức năng áp dụng.

Một receiver ghi sai có thể làm sender balance bằng 0 nhưng sai toàn bộ phân tích ở nơi nhận. Vì vậy số dư 0 là điều kiện cần của bài thử, không đủ để kết luận settlement đúng.

Ca chỉ nói **receiver chênh lệch đã duyệt**, chưa cung cấp technical receiver key, receiver category hoặc G/L thật. Người triển khai phải điền các giá trị này từ môi trường và phê duyệt, không tự lấy CC-01 của bảo trì.

### 13.2. Không phải mọi lệnh đều settle cùng receiver

| Mô hình | Receiver cần kiểm theo thiết kế |
|---|---|
| Make-to-stock | Thường liên hệ material/inventory valuation và price differences |
| Sales-order production với valuated stock | Cần đọc valuation của stock theo sales order |
| Sales-order production với nonvaluated stock | Có thể dùng sales order item làm cost object receiver theo giải pháp |
| Project-related production | Có thể liên hệ project stock hoặc WBS theo thiết kế |
| Maintenance/internal order | Có thể settle tới cost center hoặc object được duyệt |
| Joint production | Cần xem order items và phân bổ co-products |

Bảng giúp đặt câu hỏi, không phải lệnh đổi receiver. SAP mô tả settlement rules và receiver khác nhau theo scenario, với settlement profile kiểm allowed receivers và các structures liên quan. [SAP – Settlement in Product Cost by Order or Period](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/5c35d85275c8d142e10000000a4450e5.html)

### 13.3. Full settlement và settlement của kỳ

“Full” trong settlement type không có nghĩa chạy mọi kỳ bằng một amount tự nhập. Nó thể hiện cách xử lý của mô hình và liên hệ cumulative variance. “Periodic” có logic theo kỳ riêng.

Ghi đúng type thực dùng, year/period và processing state. Không đổi FUL sang PER chỉ vì một chương trình đang báo lỗi; cần hiểu khác biệt phương pháp và prerequisites.

### 13.4. Source và allocation

Allocation structure bao phủ sources cần settlement và cách phân nhóm/settlement assignment. Source structure được dùng khi chi phí từ các nguồn khác nhau cần đến receivers khác nhau theo thiết kế; không phải mọi production order đều bắt buộc có source structure.

Nếu một account rework mới chưa được coverage, settlement có thể báo thiếu assignment hoặc chỉ xử lý không đủ scope. Kiểm mọi actual debit liên quan, không chỉ material chính.

Không thêm một range bao trùm toàn chart chỉ để hết lỗi. Cần biết khoản nào thuộc scope và receiver nào được phép nhận.

## 14. WIP settlement khác settlement order balance

### 14.1. Khi còn dở dang

Trong mô hình truyền thống, settlement có thể chuyển WIP đã tính sang FI theo posting rules mà không làm actual sender balance biến mất theo cách full settlement của completed order.

Vì vậy, với một lệnh còn REL và có WIP được capitalized, không yêu cầu actual order balance phải 0 như một lệnh đã hoàn tất. Cần reconcile WIP result với accounting asset/change account theo model, cùng balance và logistics.

SAP phân biệt chuyển WIP sang FI với settlement chênh lệch debit-credit của lệnh; price differences và dữ liệu profitability có thể được truyền theo cấu hình. [SAP – Settlement in Product Cost by Order or Period, Overview](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/5c35d85275c8d142e10000000a4450e5.html)

### 14.2. Bút toán WIP khái niệm

Nếu có một WIP amount hợp lệ phải capitalized trong một mô hình phù hợp, ý nghĩa kế toán có thể biểu diễn:

~~~text
Nợ tài sản dở dang
Có biến động dở dang
~~~

Khi WIP về 0, cần clear theo cơ chế model:

~~~text
Nợ biến động dở dang
Có tài sản dở dang
~~~

Không gán amount 360.000 cho các dòng này như một kết luận SAP thật của MO-06. Amount posted phải đến từ kết quả WIP của đúng solution và approved policy. Bút toán trên giải thích loại tác động, không quy định account number hoặc document type.

### 14.3. Khi đã hoàn tất

Với MO-06 completed trong bài thử, WIP cuối bằng 0, GR credit 7.125.000 và remaining balance 525.000. Settlement chuyển remaining balance theo receiver được duyệt.

Nếu kỳ trước/bản thử đã post WIP, phải kiểm clearing WIP và settlement balance riêng để không giữ đồng thời một asset WIP cũ và một variance mới cho cùng phần giá trị ngoài chủ đích.

Không trừ 360.000 khỏi 525.000 rồi settle 165.000. Checkpoint WIP đó không còn dở dang cuối và không phải một khoản credit độc lập đã làm giảm final variance trong dữ kiện.

## 15. Settlement 525.000 của MO-06

### 15.1. Bảng balance

| Dòng | Debit tăng | Credit tăng | Balance lũy kế |
|---|---:|---:|---:|
| Actual costs | 7.650.000 | 0 | 7.650.000 |
| GR 95 × 75.000 | 0 | 7.125.000 | 525.000 |
| Settlement balance tới receiver đã duyệt | 0 | 525.000 | 0 |

Đây là cách nhìn sender theo cost object, không nói rằng mỗi dòng là một tài khoản FI tên “lệnh”. Accounting document có accounts và line structure theo cấu hình thực tế.

Người kiểm cần đọc actual settlement credit và receiver debit/reference. Không tự ghi một journal ngoài lệnh rồi tuyên bố sender đã settle nếu CO/object balance chưa phản ánh.

### 15.2. Tổng chi phí không tăng thành 8.175.000

7.650.000 là actual costs của lệnh. 525.000 là phần remaining được chuyển, không phải một nguồn chi phí mới ngoài actual.

Sai:

~~~text
Actual 7.650.000 + settlement 525.000 = chi phí lệnh 8.175.000
~~~

Đúng trong bridge:

~~~text
Actual 7.650.000
= GR value 7.125.000 + remaining variance 525.000
~~~

Ở báo cáo toàn chuỗi sender–receiver, cần loại internal transfer/subtotal phù hợp để tránh double count. Lịch sử sender vẫn cần giữ cho phân tích nguồn.

### 15.3. Stock và COGS ở mức giá nhập của ca

~~~text
Stock = 65 × 75.000 = 4.875.000
COGS = 30 × 75.000 = 2.250.000

4.875.000 + 2.250.000 = 7.125.000
~~~

Thêm variance ở đúng lớp để reconcile toàn phạm vi:

~~~text
4.875.000 stock + 2.250.000 COGS + 525.000 variance
= 7.650.000
~~~

Đây là bridge trước bất kỳ downstream allocation/revaluation nào khác. Không nói cả 525.000 đã vào giá vốn 30 bộ. Không tự chia 525.000 theo 30/95 và 65/95.

### 15.4. Standard-price variance và Actual Costing

Trong những settings tiêu chuẩn phù hợp, goods receipt standard tạo preliminary valuation, còn settlement chuyển difference theo cơ chế kế toán. SAP nêu standard-price inventory vẫn giữ giá standard sau settlement của variance theo cách mô tả. [SAP – Goods Receipts in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f1d0d7531a4d414de10000000a174cb4.html)

Nếu sau đó dùng Actual Costing/Material Ledger để phân bổ/revalue, đó là quy trình tiếp theo cần run, scope và journal riêng. NM-06 không cho kết quả phân bổ tiếp theo, nên không tự tính actual COGS hoặc actual inventory price đã post.

“Settlement completed” và “Actual Costing closed/revalued” là hai kết luận khác nhau.

### 15.5. Chi phí tốt bình quân chỉ dùng phân tích

Actual average 80.526,315789 có thể giúp thảo luận cost per good unit, nhưng không thay 75.000 trong stock ledger của bài.

Nếu một dashboard chia 7.650.000 cho 95 rồi hiển thị “giá thành thực tế”, cần ghi đúng định nghĩa. Không lấy giá đó so với inventory unit price rồi đòi sửa ledger cho bằng khi bước revaluation chưa được giao.

## 16. Cấu hình settlement cần được review

### 16.1. Các lớp cần đối chiếu

Một checklist cấu hình nên đi từ source đến receiver:

| Lớp | Điều cần xác minh |
|---|---|
| Order type/plant defaults | Quy trình cost accounting và default settlement rule đúng design |
| Order master | Profile, rule và receiver thực sự đang gắn |
| Allowed receiver | Receiver category được hỗ trợ và được profile cho phép |
| Distribution rule | Receiver key, tỷ lệ, dates và type đúng |
| Allocation mapping | Actual cost sources được bao phủ đầy đủ, không chồng ngoài design |
| WIP posting | Source và FI accounts phù hợp khi xử lý WIP |
| Variance settings | Basis, key, variant và categories trong scope |
| FI/account determination | Accounts tồn kho, offset/difference và những accounts liên quan |
| Profitability transfer | Nếu dùng, mapping/characteristics đúng solution |
| Currency/ledger | Đúng các valuations cần post |

Không chỉ review default trong customizing. Một order cũ có thể giữ values khác default mới hoặc có rule đã được điều chỉnh hợp lệ. Runtime order phải được đọc lại.

### 16.2. Receiver hợp lệ về thời gian

Cost center, WBS hoặc object nhận cần hợp lệ và ở trạng thái cho phép. Một receiver đúng mã nhưng hết validity hoặc blocked có thể làm settlement fail.

Không đổi sang receiver còn mở bất kỳ để làm run thành công. Ghi exception và sửa đúng dependency theo approval.

### 16.3. Source coverage và rework

Trong MO-06, labor làm lại 120.000 hoặc account của material thêm 30.000 có thể là nguồn dễ bị bỏ sót nếu design chỉ test initial issue.

Kiểm settlement log theo actual line items. Nếu chỉ settle 405.000 vì một source 120.000 bị loại ngoài chủ đích, balance không thể được báo 0 đạt yêu cầu. Nếu order balance về 0 do một adjustment tay, vẫn phải điều tra source.

### 16.4. Test run và actual run

Test run có thể kiểm rules và amounts nhưng không chứng minh document đã post. Sau actual run hoặc event-based processing, cần settlement document, journal, receiver readback và sender balance.

Nếu một job timeout hoặc status chưa rõ, tra run/reference trước. Chạy lại không được tạo chuyển giá trị trùng. Cơ chế kiểm duplicate của hệ thống cần được xác minh trong phạm vi nghiệp vụ, không chỉ tin số job khác nhau.

### 16.5. Late posting sau settlement

Nếu đã settle rồi có một actual debit hợp lệ mới, sender có thể lại có balance và cần xử lý theo status/period/solution. Không giữ “settled” như một nhãn bất biến khiến bỏ qua costs tới muộn.

Không tự reopen technical completion hoặc backdate nếu chưa hiểu workflow. Hành động cần dựa trên approved correction process, có reference và reconciliation sau cùng.

## 17. Trình tự cuối kỳ có thể review

### Bước 1 — Chốt scope và cutoff

Ghi period, danh sách orders, models, currencies/ledgers và người chịu trách nhiệm. Với MO-06, dùng dữ kiện ca chính tháng 6; checkpoint 15/06 là phép quan sát riêng.

### Bước 2 — Reconcile logistics

Kiểm material issues, returns, confirmations, yield, rework, scrap và GR. Với ca chính: 100 assembled, 95 good, 5 scrap, WIP quantity 0; 206 vòng issued, 14 còn kho.

### Bước 3 — Reconcile costs

Kiểm 5.000.000 thân, 1.030.000 vòng, 1.000.000 labor, 500.000 OH và 120.000 labor rework. Truy CF-16 và phiếu material để chắc không ghi đôi.

### Bước 4 — Kiểm status và accounting model

Đọc status thật, settlement type, receiver và processing approach. Không áp cumulative/full routine cho một periodic/event-based object khác design.

### Bước 5 — Hoàn tất allocations trước kết quả cuối

Nếu design có actual activity price calculation, overhead hoặc các allocations khác trước closing, xác định chúng đã thực hiện chưa. Trong NM-06, 500.000 overhead và các costs đã được cho; không tự cộng thêm allocations.

### Bước 6 — Tính/kiểm WIP

Giữ rõ WIP vận hành 360.000 ở checkpoint và final physical WIP 0. Đối chiếu actual SAP result theo method. Nếu WIP đã post trước, kiểm clear đúng khi hoàn tất.

### Bước 7 — Tính/kiểm variance

Kiểm GR credit 7.125.000, balance 525.000, target basis và categories nếu có đủ dữ liệu. Không suy category từ bridge 150.000 + 375.000.

### Bước 8 — Kiểm rule và thực hiện settlement

Đúng receiver đã duyệt, đúng source coverage và kỳ. Test/exception handling theo path của giải pháp. Actual run/event phải có documents và logs.

### Bước 9 — Readback

Sender balance 0 theo bài thử; receiver nhận đúng 525.000; WIP cuối không còn; stock 4.875.000 và COGS 2.250.000 trước downstream allocation giữ đúng.

### Bước 10 — Bàn giao exceptions và trạng thái

Ghi phần đã tính, phần đã post, phần chưa close và mọi late events. Không dùng một cột “done” cho cả logistics, WIP, variance, settlement và Actual Costing.

## 18. Đối chiếu theo từng cấp bằng chứng

| Cấp | Expected của MO-06 | Bằng chứng |
|---|---|---|
| Identity/version | MO-06 giữ B1 theo EC-06 | Order/BOM snapshot, approval reference |
| Material quantity | 100 thân, 206 G1; tồn 5 và 14 | Material documents và stock report |
| Output | 95 good, 5 scrap, 0 WIP | Confirmations, quality và GR |
| Actual debit | 7.650.000 | Order cost line items |
| Receipt credit | 7.125.000 | GR/accounting và order credit |
| Balance trước settle | 525.000 | Order balance đúng scope |
| WIP | Final 0 theo ca; SAP method được giải thích | Calculation/clearing evidence |
| Settlement | 525.000 tới approved receiver | Settlement document và receiver |
| Balance sau settle | 0 | Readback sender |
| Stock và COGS | 4.875.000 và 2.250.000 | Inventory/GI accounting |
| Replay | CF-16 không thêm cost/output | Before/after và business references |
| Downstream | Chưa tự phân bổ variance vào COGS | Scope statement, chưa có run giả |

Bằng chứng không nhất thiết là ảnh màn hình nếu API/report có dữ liệu đầy đủ và được phép dùng. Điều quan trọng là reference, thời gian, context và khả năng đọc lại.

## 19. Chẩn đoán các sai lệch thường gặp

### 19.1. WIP hệ thống khác 360.000

Không bắt đầu bằng cách sửa amount. Hỏi:

- Report đang tính operational WIP hay actual-cost order WIP?
- Ngày cắt là 15/06 hay cuối tháng?
- 90 completed units đã có GR credit chưa?
- Actual sources nào được đưa vào WIP?
- Status và method đang được dùng là gì?
- Kết quả là calculation hay FI posting?

Nếu SAP actual-cost WIP dùng toàn order balance trước GR, khác 360.000 có thể hoàn toàn do scope. Cần bridge và design, không ép bằng một journal tay.

### 19.2. WIP cuối vẫn 360.000

Kiểm report có đang giữ snapshot 15/06, WIP calculation đã được refresh chưa, status có cập nhật đúng không và clearing đã post chưa. Không giữ sáu bộ rework ở WIP sau khi kết quả cuối là năm good, một scrap và toàn 95 good đã GR.

Nếu snapshot 15/06 được lưu cho audit, giữ nó với nhãn ngày rõ. Đừng overwrite historical evidence để làm report cuối nhìn đẹp.

### 19.3. Actual debit thành 7.770.000 hoặc 7.800.000

7.770.000 cao hơn đúng 120.000, nên cần kiểm duplicate labor của CF-16. Nếu thêm cả 30.000 vật tư do nhận confirmation kích hoạt issue lần nữa, tổng có thể lên 7.800.000.

Số tiền là dấu hiệu điều tra, không đủ một mình để kết luận nguyên nhân. Tra business reference, material document và confirmation reversal/duplicate records.

Không tạo một credit điều chỉnh vô danh chỉ để đưa về 7.650.000. Phải đảo đúng giao dịch sai hoặc dùng đường correction được hỗ trợ.

### 19.4. GR quantity 101 hoặc 106

Nếu 95 good cuối cộng thêm sáu rework, kết quả 101 là đếm lại cùng đối tượng. Nếu 100 assembled cộng sáu rework thành output 106, cũng sai grain.

CF-16 chỉ là bước làm lại. Expected good receipt vẫn 95, không 100, 101 hay 106. Tách operation throughput khỏi final good output.

### 19.5. Variance chỉ 150.000

150.000 là incremental rework so với actual ban đầu 7.500.000. Nó không bao gồm difference do chỉ 95 bộ được credit theo 75.000.

GR thực 7.125.000 chứ không phải 7.500.000. Nếu report variance 150.000, kiểm credit quantity có bị dùng planned 100 không, hoặc report đang chỉ hiển thị một variance category/thành phần.

### 19.6. Variance 885.000

525.000 + 360.000 = 885.000. Đây là dấu hiệu WIP checkpoint có thể bị cộng như expense mới. Kiểm source line có journal/material issue nào tạo thêm 360.000 ngoài dữ kiện không.

WIP là cách đánh giá/phân loại phần costs đã có; không tự tạo thêm debit 360.000 cho sáu bộ.

### 19.7. Settlement thành công nhưng balance chưa 0

Có thể:

- Chỉ là test run.
- Một số sources chưa coverage.
- Late posting sau run.
- Đọc khác period/currency/ledger.
- Rule chỉ settle một phần theo design.
- WIP settlement được thực hiện khi order còn sản xuất, không phải full balance settlement.
- Event-based exception chưa được postprocess.

Với bài thử cuối MO-06, expected là chuyển đủ 525.000 và balance 0. Nếu model hoặc status khác expected, phải ghi exception thay vì báo pass.

### 19.8. Balance 0 nhưng receiver sai

Đọc rule và document không chỉ amount. Nếu 525.000 đi CC-01 của maintenance ngoài phê duyệt, số dư 0 vẫn sai.

Không sửa report mapping để làm receiver sai xuất hiện dưới tên đúng. Phải xử lý accounting correction theo document flow và approval.

### 19.9. COGS cao hơn 2.250.000

Kiểm report có đang cộng một phần variance ngoài dữ kiện hoặc đã đọc downstream Actual Costing result của một nhánh khác không. Ca chính trước phân bổ tiếp theo dùng 30 × 75.000.

Nếu một quy trình downstream thực sự được chạy trong môi trường khác, cần giữ run scope và journal; không phủ nhận dữ liệu đó, nhưng không dùng nó làm actual result của NM-06 khi đề chưa cho.

### 19.10. Chi phí lệnh tăng 700.000

Kiểm scope có trộn PM-22/CC-01. Maintenance là nhánh riêng. Một báo cáo toàn nhà máy có thể chứa cả hai theo mục tiêu của nó, nhưng cost của MO-06 không được tăng theo cách gộp đó.

## 20. Những nhánh khác cho thấy vì sao receiver và WIP phải theo mô hình

### 20.1. Mẻ phối trộn ME-20 và co-products

ME-20 là ca riêng. Chi phí chung 12.600.000, phụ phẩm PP-20 có giá trị thu hồi 60 KG × 10.000 = 600.000. Giá trị còn phân bổ cho co-products là 12.000.000.

Theo trọng số 3:1:

~~~text
SP-A = 9.000.000 cho 600 KG = 15.000/KG
SP-B = 3.000.000 cho 300 KG = 10.000/KG
~~~

Nhánh đổi trọng số 2:1 cho A 8.000.000 và B 4.000.000, tổng vẫn 12.000.000. Đây là thử allocation khác, không cộng với kết quả 3:1.

Trong joint production, cần kiểm cost assignment/order items và preliminary settlement/apportionment phù hợp. SAP mô tả phân bổ actual costs từ order header tới co-products theo apportionment và receiver ở order-item level trong những kịch bản liên quan. [SAP – Preliminary Settlement for Co-Products](https://help.sap.com/docs/sap_s4hana_on-premise/5e23dc8fe9be4fd496f8ab556667ea05/3ed10653c511bc0ce10000000a4450e5-2243.html)

Không settle toàn mẻ vào A rồi gọi B là by-product nếu đề đã định nghĩa A và B là co-products.

### 20.2. A2 chờ kiểm không tự là manufacturing WIP

SP-A có A1 đạt 400 KG và A2 chờ kiểm 200 KG; SP-B có 300 KG đạt. Theo giả định mẫu, allocation dùng toàn lượng đã sản xuất 600/300 kể cả A2 chưa QM release.

Trước A2 release, co-products khả dụng 700 KG; sau release là 900 KG. Availability và cost allocation đang có scope khác.

Không tự gọi 200 KG A2 là WIP của manufacturing order hoặc treo riêng 3.000.000 như một kết luận kế toán. Cần kiểm GR, stock type, order/item status và method. Dữ kiện chỉ quy định allocation và availability, chưa cung cấp toàn bộ settlement/WIP configuration.

Nếu PP-20 bị bỏ phiếu, thiếu 60 KG trong material balance và thiếu credit 600.000. Nạp bù đúng phiếu, không tăng A/B để cân số. Đây là nguyên tắc sửa nguồn trước khi tính chi phí cuối kỳ.

### 20.3. MTO theo dòng sales order

SO-M6 là nhánh riêng. Dòng 10 liên hệ MO-M10, dòng 20 liên hệ MO-M20 và mỗi dòng có tồn riêng. Cần ghi strategy và valuation model mà môi trường test thực sự hỗ trợ.

Kết quả sau 25/06 theo đề:

| Dòng | Doanh thu | COGS | Lãi gộp |
|---|---:|---:|---:|
| 10 | 1.500.000 | 1.000.000 | 500.000 |
| 20 | 700.000 | 400.000 | 300.000 |
| Tổng | 2.200.000 | 1.400.000 | 800.000 |

Không cộng lại order cost đã chuyển vào COGS. Không dùng tồn của dòng 20 để giao dòng 10 khi design không cho phép. Trace phải giữ sales order item, manufacturing order, goods movements, billing và cost receiver.

Receiver của MTO có thể khác make-to-stock tùy valuated/nonvaluated stock và giải pháp. Không sao chép rule MO-06 cho mọi MTO order.

### 20.4. PM-22 về CC-01

PM-22 có vật tư net 1 chiếc × 150.000, labor 1,5 H × 200.000 = 300.000 và service 250.000:

~~~text
150.000 + 300.000 + 250.000 = 700.000
~~~

Settlement về CC-01 là dữ kiện của maintenance, không phải receiver mặc định cho production variance. Nếu service đã ghi expense lúc acceptance, invoice khớp không tăng thêm 250.000 expense.

Nguyên tắc chung là mỗi sender–receiver chain có own scope và evidence. Chuyển cost không tạo thêm source cost mới; invoice match không tạo expense lần hai khi expense đã được ghi theo flow.

## 21. Ma trận kiểm thử cuối kỳ cho MO-06

| Test | Điều kiện | Expected |
|---|---|---|
| Phiên bản | MO-06 release 14/06, EC-06 giữ B1 | G1 vẫn đúng; B2 chỉ cho lệnh mới |
| Material initial | 100 thân, 200 G1 | 6.000.000 material debit |
| Rework material | Phiếu riêng 6 G1 | Thêm 30.000 đúng một lần |
| CF-16 replay | ERP nhận 14:20 và 14:25 | Labor 120.000 một lần; không issue thêm |
| Rework status | Sáu bộ chờ tái kiểm | Không GR sáu bộ từ CF-16 |
| Output cuối | 90 + 5 good, 4 + 1 scrap | 95 good, 5 scrap, WIP 0 |
| Checkpoint WIP | 15/06, giả định material-only | 360.000, không cộng actual |
| SAP WIP | Theo method/status thật | Giải thích được khác biệt với giả định mẫu |
| GR | 95 × 75.000 | Credit 7.125.000 |
| Actual debit | Theo source lines | 7.650.000 |
| Balance trước settle | Same scope | 525.000 bất lợi |
| Variance categories | Basis/config đầy đủ nếu test | Không tự gán amount từ bridge |
| Receiver | Key/category được duyệt | Đúng object, không lấy CC-01 tùy ý |
| Actual settlement | Đúng kỳ/source/rule | Chuyển đủ 525.000, balance 0 |
| Replay run | Không có source mới | Không chuyển giá trị trùng |
| Inventory | 95 GR − 30 GI | 65 bộ, 4.875.000 |
| COGS | 30 × 75.000 | 2.250.000 trước phân bổ tiếp |
| Late posting | Nếu thêm ca độc lập | Balance mới được truy nguồn, không che bằng old done status |

Bảng expected không thay test execution. Mỗi dòng cần actor, thời gian, system/client hoặc tenant, order reference, actual result và evidence link/reference trong môi trường.

Không cố ý ghi sai trên production để test duplicate. Dùng bản sao và chức năng replay được phép, giữ môi trường và scope rõ.

## 22. Bằng chứng đủ cho reviewer

### 22.1. Evidence từ logistics

- MO-06 header và B1 snapshot.
- EC-06 approval, giữ decision date và effective scope.
- Material documents cho 100 thân, 200 G1 và 6 G1.
- Confirmations cho initial work và CF-16.
- Quality/rework results 90/6/4 rồi 5/1.
- GR 95 good và GI 30.
- Stock report cho vật tư và thành phẩm.
- References xác nhận duplicate không tạo giao dịch mới.

### 22.2. Evidence từ controlling và accounting

- Actual line items 7.650.000 và account assignments.
- GR credit 7.125.000.
- Order balance trước settlement 525.000.
- Status history, method/processing approach và period.
- WIP calculation/posting/clearing nếu được thực hiện.
- Variance calculation basis/version/category results nếu có.
- Settlement rule, profile/reference và receiver approval.
- Settlement document và receiver readback 525.000.
- Sender balance cuối 0.
- Inventory/COGS theo giá chuẩn trước downstream allocation.
- Exceptions, late events và những bước chưa được thực hiện.

Không cần mọi reviewer đọc mọi payload nhạy cảm. Cung cấp đủ trường và reference theo quyền để giải thích kết luận.

### 22.3. Mẫu kết luận có thể kiểm lại

Sau khi có actual evidence tương ứng, có thể viết:

> MO-06 giữ B1 theo EC-06. Actual debit gồm material 6.030.000, labor 1.120.000 và overhead 500.000, tổng 7.650.000. CF-16 chỉ ghi một lần và phiếu 6 vòng không bị issue lại. Lệnh kết thúc 95 good, 5 scrap, WIP quantity 0; GR credit 7.125.000 theo 75.000/bộ. Remaining balance 525.000 đã chuyển đủ tới receiver được duyệt theo document đính kèm, sender balance còn 0. Stock 65 bộ là 4.875.000 và COGS 30 bộ là 2.250.000 trước phân bổ variance tiếp theo. Số 360.000 thuộc checkpoint WIP material-only ngày 15/06, không được cộng thêm vào actual hoặc giữ làm WIP cuối.

Đoạn trên là mẫu expected conclusion của ca, không phải thông báo một SAP tenant thật đã được thao tác trong lúc đọc bài. Nếu chỉ soạn design hoặc chạy test calculation, phải ghi đúng mức hoàn thành.

### 22.4. Trạng thái bàn giao nên tách

| Trạng thái | Ý nghĩa |
|---|---|
| Logistics reconciled | Số lượng và references đã kiểm |
| Costs complete | Costs trong scope đã được kiểm đầy đủ |
| WIP calculated | Có kết quả tính theo method |
| WIP posted/cleared | Có accounting effect đã đọc lại |
| Variance calculated | Có basis và result |
| Settlement tested | Test run đạt, chưa tự có posting |
| Settlement posted | Có document và receiver |
| Balance reconciled | Sender/receiver được đối chiếu |
| Downstream closed | Chỉ dùng nếu quy trình tiếp theo đã thực sự hoàn tất |

Không dùng “COMPLETED” của một job để suy mọi lớp trên đã đạt.

## 23. Bài tập thực hành

Tự giải trước khi xem mục 24. Dùng ca chính MO-06 trừ khi câu hỏi ghi rõ nhánh độc lập. Không thêm thuế, costs ngoài đề hoặc chi phí bảo trì.

### Bài 1 — Grain và WIP

Ngày 15/06 có 90 good, 6 chờ rework và 4 scrap. Tính WIP material-only của đề. Vì sao 90 completed-awaiting-GR không được gộp vào sáu bộ dở dang vật lý? Vì sao SAP actual-cost WIP không bắt buộc bằng 360.000?

### Bài 2 — Số lượng vật tư và output

Tính vật tư tồn cuối, giải thích 206 vòng đã issue, good output và scrap cuối. CF-16 có tạo thêm sáu thành phẩm không?

### Bài 3 — Duplicate MES

CF-16 đến ERP hai lần. Phiếu 6 vòng đã ghi riêng. Nếu hệ thống ghi thêm 120.000 labor và issue thêm sáu vòng ở lần replay, actual debit sai sẽ là bao nhiêu? Cần sửa bằng cách nào để giữ trace?

### Bài 4 — Actual, GR credit và variance

Tính actual debit, GR credit và remaining balance. Viết bridge 150.000 + 375.000. Có được gọi 375.000 là SAP scrap variance chính thức và 150.000 là một category duy nhất không?

### Bài 5 — Stock, COGS và settlement

Tính stock 65 bộ, COGS 30 bộ và bridge tới actual 7.650.000. Nếu settlement chuyển đủ 525.000, actual costs của lệnh có tăng lên 8.175.000 không? Có tự tăng COGS theo 30/95 của variance không?

### Bài 6 — Status và WIP cuối

Lệnh đã hoàn tất vật lý, toàn bộ 95 good đã GR, nhưng report cuối vẫn giữ WIP 360.000. Nêu các điểm cần kiểm. Có được đổi TECO chỉ để làm số WIP biến mất không?

### Bài 7 — Receiver và scope

Settlement 525.000 làm sender balance 0 nhưng receiver là CC-01 được lấy từ PM-22, chưa có phê duyệt cho MO-06. Có đạt không? Giải thích khác nhau giữa WIP settlement, balance settlement và Actual Costing tiếp theo.

### Bài 8 — Variance categories

Báo cáo cho toàn bộ 525.000 ở Remaining. Từ dữ kiện bài có thể kết luận hệ thống sai không? Cần thêm dữ liệu gì để phân loại price, quantity, resource usage, scrap hoặc lot-size variance?

### Bài 9 — Nhánh phối trộn độc lập

ME-20 tổng 12.600.000, phụ phẩm credit 600.000, trọng số A:B = 3:1, outputs A 600 KG và B 300 KG. Tính allocation và unit cost. A2 chờ kiểm 200 KG có tự là WIP kế toán 3.000.000 không? Nếu bỏ PP-20, có sửa bằng tăng quantity A/B không?

### Bài 10 — Readback và late event

Test settlement báo xanh, chưa có actual document. Có được báo balance đã settle về 0 không? Nếu actual settlement đã xong rồi có một valid cost đến muộn, phải kiểm những gì trước khi chạy lại?

## 24. Đáp án và cách giải thích

### Bài 1

~~~text
Material/bộ = 50.000 + 2 × 5.000 = 60.000
Sáu bộ WIP theo giả định = 6 × 60.000 = 360.000 VND
~~~

90 bộ đã hoàn tất vật lý và đang chờ GR; sáu bộ chưa hoàn tất cần rework; bốn bộ loại là scrap. Ba trạng thái cần theo dõi riêng để không đếm sai throughput và output.

360.000 là valuation giả lập material-only của sáu bộ. SAP actual-cost order WIP có thể dựa actual eligible debits trừ credits của order theo status/method. Tại 15/06, actual đã ghi 7.500.000 và chưa có GR credit theo đề, nên scope không giống sáu bộ material-only. Cần đọc configuration/result, không ép số.

Không cộng 360.000 vào 7.500.000 vì material đó đã nằm trong actual.

### Bài 2

~~~text
Thân còn = 105 − 100 = 5
G1 còn = 220 − 200 − 6 = 14

206 vòng issue = 190 trên 95 good
              + 10 trên 5 scrap
              + 6 tháo bỏ
~~~

Good cuối 90 + 5 = 95; scrap 4 + 1 = 5; WIP 0. CF-16 ghi bước rework sáu bộ, không phải sáu output mới. Chỉ năm good sau tái kiểm được nhập cùng 90 good ban đầu.

### Bài 3

~~~text
Correct actual = 7.650.000
Duplicate labor = 120.000
Duplicate material = 6 × 5.000 = 30.000
Sai actual = 7.800.000 VND
~~~

Cần tìm đúng confirmation/material document duplicate theo business reference, dùng reversal/correction supported và giữ link nguồn. Không tạo credit vô danh để làm total khớp. Chứng minh replay cùng CF-16 không tạo thêm records hoặc costs, và phiếu material riêng không bị thực hiện lại.

### Bài 4

~~~text
Actual debit = 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000
             = 7.650.000
GR credit = 95 × 75.000 = 7.125.000
Balance = 525.000 bất lợi
~~~

Bridge:

~~~text
Rework increment = 30.000 + 120.000 = 150.000
Credit thấp hơn 100 bộ chuẩn = 5 × 75.000 = 375.000
150.000 + 375.000 = 525.000
~~~

Không tự gán category. Cần target-cost itemization, actual quantities/prices/accounts, variance settings và status/basis. 375.000 là phần bridge theo output credit, không tự là scrap category của SAP.

### Bài 5

~~~text
Stock = 65 × 75.000 = 4.875.000
COGS = 30 × 75.000 = 2.250.000
Stock + COGS = 7.125.000

4.875.000 + 2.250.000 + 525.000 = 7.650.000
~~~

Settlement là chuyển remaining balance, không tạo source cost mới. Actual vẫn 7.650.000. Không tự phân bổ variance vào COGS hoặc thay giá stock vì đề chưa cho bước đó. Sender credit 525.000 cộng GR credit 7.125.000 giải thích actual debit và balance 0.

### Bài 6

Kiểm ngày snapshot, logistics/GR, status history, method, calculation version, run result, WIP posting/clearing và period/currency. Nếu đang xem snapshot 15/06, phải ghi rõ đó không phải final view.

Không đổi TECO chỉ để xóa số. Status phải phản ánh nghiệp vụ và workflow. Nếu status đúng mà calculation/posting chưa cập nhật, xử lý đúng bước còn thiếu theo solution, giữ evidence clearing.

### Bài 7

Không đạt. Số dư 0 không bù receiver sai. CC-01 là receiver của maintenance branch, không có căn cứ tự nhận production variance.

WIP settlement chuyển giá trị dở dang theo method, không nhất thiết clear actual sender balance của order đang sản xuất. Completed-order balance settlement chuyển remaining 525.000 theo receiver rule. Actual Costing tiếp theo có thể phân bổ/revalue theo scope riêng, cần run và postings riêng. Không suy completed Actual Costing từ settlement MO-06.

### Bài 8

Chưa đủ căn cứ kết luận sai. Remaining có thể do category settings, target basis, source data hoặc thiếu quantities; cũng có thể là cấu hình không đáp ứng yêu cầu phân tích.

Cần xem target cost version/basis, valid cost estimate và itemization, actual lines với quantities/prices/accounts/origin, scrap postings/settings, fixed/lot-size-independent costs, variance key/variant hoặc event-based processing definitions và logs. Không phân loại chỉ từ tổng 525.000.

### Bài 9

~~~text
Net allocatable = 12.600.000 − 600.000 = 12.000.000
A = 12.000.000 × 3/4 = 9.000.000
A unit = 9.000.000 ÷ 600 = 15.000/KG
B = 12.000.000 × 1/4 = 3.000.000
B unit = 3.000.000 ÷ 300 = 10.000/KG
~~~

A2 chờ kiểm không tự chứng minh WIP accounting 3.000.000. Phải đọc GR/stock type, order/item status và method. Đề quy định allocation dùng produced quantities và availability trước release chỉ 700 KG.

Bỏ PP-20 thì thiếu quantity/credit ở nguồn. Nạp đúng phiếu, không tăng A/B để cân. Không cộng allocation ME-20 vào MO-06.

### Bài 10

Test run chưa có accounting posting, nên chỉ báo test đạt và expected settlement amount. Cần actual/event posting document, sender balance và receiver readback để báo đã settle.

Late valid cost cần kiểm business date, posting date, period open/closed, source reference, status lệnh, existing settlement documents, approval và correction path. Sau xử lý, reconcile delta và balance mới; không chạy lại mù theo một nhãn done cũ hoặc tạo duplicate.

## 25. Những câu hỏi trước khi ký kết quả cuối kỳ

Người review cần trả lời được:

- Đây là checkpoint vận hành hay kết quả accounting cuối kỳ?
- Số WIP dùng method nào, cho những costs và credits nào?
- Sản phẩm hoàn tất chờ GR, sản phẩm rework và scrap đã được tách chưa?
- Status đúng nghiệp vụ hay chỉ được đổi để chạy chương trình?
- Actual costs đã đủ và chỉ ghi một lần chưa?
- GR credit dựa good quantity nào, theo giá nào?
- Variance đang là total balance hay category theo target basis nào?
- Receiver đã được duyệt và đọc lại đúng chưa?
- Test calculation, actual posting và downstream close đã phân biệt chưa?
- Sender balance, receiver amount, stock và COGS có cùng scope không?

Với MO-06, kết quả cần giải thích là actual 7.650.000, GR 7.125.000, remaining 525.000, final WIP 0 và settlement đúng receiver đưa sender balance về 0. Số 360.000 ở checkpoint giúp hiểu phần material dở dang, nhưng không thay phương pháp WIP của hệ thống và không tạo thêm chi phí.
