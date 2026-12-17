# Theo dõi GR/IR và phân tích khoản chênh lệch chưa được xử lý

## 1. GR/IR là điểm đối chiếu giữa mua hàng và kế toán

Một PO đã có goods receipt nhưng chưa có invoice không nhất thiết bị sai. Hàng và hóa đơn thường đến khác thời điểm. Vấn đề cần giải thích là khoản chênh lệch thuộc nghiệp vụ nào, còn chờ chứng từ gì, ai xử lý và khi nào có thể kết thúc.

Trong quy trình thông thường có valuated goods receipt, GR ghi Nợ tồn kho/chi phí và Có GR/IR; invoice receipt ghi Nợ GR/IR và Có supplier. SAP mô tả GR/IR như tài khoản kết nối việc nhận hàng và nhận hóa đơn. Nguồn: [SAP Learning – Exploring the Procure-to-Pay Process](https://learning.sap.com/courses/explaining-payables-invoice-processing/exploring-the-procure-to-pay-process_d7a4061e-3d6a-44ff-bab5-e548bc258dfc).

Vai trò SAP Functional trong bài là nối dữ liệu PO, chứng từ logistics, invoice và FI để xác định nguyên nhân. Một báo cáo có số dư bằng 0 chưa đủ chứng minh mọi PO item đã được xử lý; một báo cáo có số dư khác 0 cũng chưa đủ để quyết định write-off.

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Xác định đúng phạm vi company code, tài khoản, PO item, currency và ngày chốt.
- Tính net GR, net invoiced quantity và số dư từ các dòng kế toán.
- Phân biệt timing difference, quantity difference, value difference và vấn đề clearing.
- Giải thích vì sao invoice amount không luôn bằng GR/IR clearing amount.
- Đối chiếu báo cáo mua hàng với FI line items theo cùng phạm vi.
- Chọn hướng follow-up, correction, automatic clearing hoặc account maintenance có căn cứ.
- Theo dõi owner, evidence, aging và kết quả sau xử lý.
- Phân biệt xử lý nghiệp vụ với reclassification phục vụ closing.

### 1.2. Phạm vi và assumptions

Bài tập trung SAP Logistics Invoice Verification tích hợp FI cho PO hàng hóa thông thường có valuated GR. Các nhánh account assignment, planned delivery costs, GR-based invoice verification, foreign currency và services được nhận diện riêng.

Tên app, transaction, field và khả năng truy cập phụ thuộc edition, release và cấu hình. Không coi một transaction SAP GUI là hướng dẫn truy cập bắt buộc cho Public Edition.

Mọi company code, PO, chứng từ, ngày, số tiền và người phụ trách trong ca là dữ liệu giả định học tập. Không có posting, clearing, write-off hoặc thay đổi cấu hình trên hệ thật trong bài. Các bảng Expected là thiết kế đối chiếu; Observed được giữ là chưa chạy.

## 2. Phân biệt số dư, chênh lệch và trạng thái xử lý

### 2.1. Bốn câu hỏi khác nhau

| Câu hỏi | Nguồn evidence cần đọc |
|---|---|
| Hàng đã nhận bao nhiêu? | Material document, receipt/return/reversal và PO history |
| Đã invoiced bao nhiêu? | Posted invoice/credit/cancellation và PO history |
| GR/IR còn dư bao nhiêu tiền? | Các journal entry line tác động GR/IR theo scope |
| Các dòng FI đã cleared chưa? | Open/cleared item status, clearing document/date |

Không thay một câu trả lời bằng câu trả lời khác. Quantity cân bằng không chứng minh value cân bằng. Value cân bằng không chứng minh clearing đã được thực hiện.

### 2.2. Account balance bằng 0 khác FI items đã cleared

Trong tài liệu FI của SAP, postings cùng PO và item được cập nhật nhưng không tự động được clear chỉ vì phát sinh chứng từ đối ứng. Automatic clearing có thể nhóm các open items theo PO/item; những nhóm không cân bằng hoặc không gán được vẫn còn open. Nguồn: [SAP Help – GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/f47fd1538cdf4608e10000000a174cb4.html?q=Feature+Comparison).

Ví dụ học tập:

| Dòng | Nợ GR/IR | Có GR/IR | FI status trước clearing |
|---|---:|---:|---|
| GR của PO A/item10 | — | 5.000.000 | Open |
| IR đúng PO A/item10 | 5.000.000 | — | Open |
| Tổng | 5.000.000 | 5.000.000 | Có thể vẫn là hai open items |

Số dư bằng 0 cho thấy hai dòng có thể bù nhau trong scope đang xét. Muốn ghi “cleared” cần clearing evidence; không chỉ nhìn tổng số tiền.

### 2.3. Tổng tài khoản bằng 0 có thể che nhiều PO item chưa giải quyết

Ví dụ hai khoản độc lập:

- PO B/item10 còn credit GR/IR 500.000.
- PO C/item10 còn debit GR/IR 500.000.

Net toàn tài khoản bằng 0. Nhưng PO B vẫn cần giải thích phần hàng chưa được invoiced, còn PO C vẫn cần giải thích phần invoice chưa có receipt tương ứng trong mô hình.

Không đối trừ hai PO chỉ để báo cáo sạch. Phải giữ khóa nghiệp vụ và clearing criteria phù hợp.

### 2.4. Status công việc khác status kế toán

Một analyst có thể gán “đã chuyển buyer” hoặc “chờ supplier” cho work item. Các status đó không tự tạo GR, invoice, correction hay clearing document.

Tương tự:

- “Approved for review” không đồng nghĩa posted.
- “Write-off requested” không đồng nghĩa đã có accounting entry.
- “Invoice released” không đồng nghĩa GR/IR balanced.
- “Supplier paid” không đồng nghĩa mọi receipt/invoice match.
- “PO delivery completed” không tự chứng minh khoản chênh lệch đã biến mất.

Thiết kế tracker cần hai nhóm field: trạng thái xử lý công việc và kết quả chứng từ/kế toán.

## 3. Quy ước tính và mô hình accounting

### 3.1. Chọn một quy ước dấu

Bài dùng:

~~~text
GR/IR signed balance = Tổng Nợ GR/IR − Tổng Có GR/IR

Số dương: debit balance
Số âm:    credit balance
~~~

Bảng báo cáo có thể hiển thị dấu ngược hoặc dùng cột surplus riêng. Trước khi ghép dữ liệu, cần đọc semantics của từng cột.

Trong mô hình thông thường:

| Signed balance | Cách đọc ban đầu |
|---|---|
| Âm, credit | GR value lớn hơn phần IR đối ứng |
| Dương, debit | IR value lớn hơn phần GR đối ứng |
| 0 | Value trong scope cân bằng; cần kiểm clearing status |

Đây là chỉ báo để điều tra. Các posting đảo, correction, account maintenance và special processes có thể làm kết luận nghiệp vụ phức tạp hơn.

### 3.2. Net quantity phải tính theo loại chứng từ

Với ca đơn giản:

~~~text
Net GR quantity = Received quantity − Quantity làm giảm GR hợp lệ

Net invoiced quantity = Invoice quantity − Quantity làm giảm IR hợp lệ

Quantity gap = Net GR quantity − Net invoiced quantity
~~~

Không coi mọi dòng âm trong export là một loại chứng từ giống nhau. Xem document category, debit/credit direction, reference và status.

Credit memo thông thường có thể giảm quantity đã invoiced trong PO history. Subsequent credit dùng cho thay đổi value mà không giảm tổng invoiced quantity. Nguồn: [SAP Help – Credit Memo](https://help.sap.com/docs/PRODUCT_ID/b704a8db767040a08100adc846218964/3471b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.34).

Nếu đã trừ cancellation ở cấp net source, không trừ lần thứ hai khi tổng hợp. Nếu parked invoice chưa có posting GR/IR, không đưa amount đó vào tổng FI posted chỉ vì ảnh hóa đơn đã được tải lên.

### 3.3. Công thức quantity × price có điều kiện

Giả định đơn giá không đổi, cùng đơn vị, cùng currency, không tax/cost/FX/price difference hoặc account maintenance:

~~~text
Expected GR/IR balance = (Net IR quantity − Net GR quantity) × Price basis
~~~

Ví dụ GR 40 EA, IR 25 EA, price basis 100.000 VND/EA:

~~~text
(25 − 40) × 100.000 = −1.500.000 VND
~~~

Kết quả là credit balance 1.500.000.

Công thức này phục vụ kiểm tra logic. Actual GR/IR balance phải lấy từ journal lines. Khi price basis hoặc lifecycle thay đổi, không ép actual value bằng quantity gap nhân current PO price.

### 3.4. Tách invoice amount và GR/IR clearing amount

Ví dụ giả định vật tư standard price, GR đã nhận đủ, PO và standard price đều 100.000 VND/EA:

- GR 80 EA: credit GR/IR 8.000.000.
- Invoice 80 EA × 103.000 = 8.240.000.
- IR có thể debit GR/IR 8.000.000 và debit price difference 240.000.
- Supplier credit là 8.240.000.

GR/IR cân bằng về value dù invoice net amount cao hơn GR value.

SAP mô tả price variance phụ thuộc price control; standard price dùng price difference account, còn moving average price có thể tác động stock tùy stock coverage. Nguồn: [SAP Help – Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

Không lấy supplier gross amount trừ GR value rồi gọi toàn bộ là GR/IR residual. Trước hết tách tax, delivery costs, price differences và các dòng khác theo actual accounting document.

### 3.5. Không dùng payment status để tính GR/IR

Khi invoice đã posted nhưng blocked for payment, liability và các dòng GR/IR có thể đã tồn tại. Payment release giải quyết điều kiện thanh toán; nó không tự làm receipt quantity thay đổi.

Ngược lại, supplier đã được paid vẫn có thể còn một khoản GR/IR cần phân tích do receipt, reference hoặc value không khớp.

Trong worksheet, giữ riêng:

- Invoice posting status.
- Payment block/release status.
- Supplier open/cleared payable status.
- GR/IR balance.
- GR/IR FI open/cleared item status.

Không lọc bỏ mọi blocked invoice khỏi IR history chỉ vì chúng chưa được thanh toán.

## 4. Chốt scope và ngày đối chiếu

### 4.1. Khóa phân tích tối thiểu

| Nhóm | Trường cần xác định |
|---|---|
| Tổ chức | Company code, plant/purchasing scope nếu dùng |
| Kế toán | GR/IR G/L account, ledger/reporting view, fiscal year/period |
| Tiền tệ | Company code currency, document currency, currency type |
| Mua hàng | Purchasing document, item, account assignment nếu liên quan |
| Loại khoản | Goods, planned delivery cost hoặc nhóm riêng |
| Thời gian | Key date, posting-date scope, extraction timestamp |
| Trạng thái | Open at key date, all items, cleared items hoặc current open |
| Quy trình | PO-based/GR-based IV, material/service, valuated/non-valuated GR |

Không ghép theo supplier và amount rồi bỏ PO item. Một supplier có thể có nhiều PO, nhiều currency và nhiều tài khoản cần tách.

### 4.2. Ngày hóa đơn không thay posting date

Ví dụ:

- Supplier invoice date: 29/11.
- SAP posting date: 03/12.
- Key date của reconciliation: 30/11.

Nếu chưa có FI posting trước hoặc tại 30/11, không đưa invoice posted ngày 03/12 vào số dư tại 30/11. Có thể dùng nó làm evidence subsequent resolution, với ngày tháng tách rõ.

Nếu doanh nghiệp quyết định điều chỉnh closing, phải thực hiện theo quy trình kế toán được giao và có posting phù hợp; không sửa worksheet để giả định chứng từ đã tồn tại tại key date.

### 4.3. Open hiện tại khác open tại key date

Một dòng có thể open tại 30/11 và được cleared ngày 04/12. Current open item report có thể không còn hiện dòng đó.

Để đối chiếu số dư cuối tháng, phải dùng lựa chọn/key-date logic phù hợp của báo cáo, kể cả clearing date khi cần. Ghi rõ report mode và các filters đã dùng.

Nếu app chỉ phản ánh current worklist, không gọi nó là toàn bộ snapshot lịch sử tại key date. Dùng FI report phù hợp để kiểm số liệu closing và liên kết với current processing evidence.

### 4.4. Đồng nhất currency trước tổng hợp

Không cộng 100 USD với 100.000 VND rồi ghi tổng chung. Với cùng document currency, company code currency amount vẫn có thể khác do các cơ chế valuation/translation.

Mẫu worksheet nên có:

| Document currency | Amount in document currency | Company code currency | Amount in company code currency |
|---|---:|---|---:|
| Theo actual line | Theo actual line | Theo actual line | Theo actual line |

Khi so report, chọn cùng currency type. Nếu chỉ một currency cân bằng, phân tích currency basis và actual postings trước khi gán nguyên nhân.

Bài không giả định mọi FX difference đều đi vào GR/IR hoặc đều được MR11 xử lý. Cách posting phụ thuộc nghiệp vụ và cấu hình; cần đọc dòng kế toán thực tế.

### 4.5. Phạm vi tài khoản phải đầy đủ

Goods GR/IR và delivery-cost clearing có thể được theo dõi khác nhau. Custom account determination hoặc thay đổi tài khoản qua thời gian cũng cần xét.

Đọc danh sách tài khoản thuộc scope được xác nhận. Nếu một report lấy goods account nhưng report khác có cả delivery costs, chênh lệch tổng chưa chứng minh dữ liệu bị lỗi.

Một chứng từ IR debit sai tài khoản có thể làm một account còn credit dù tổng giữa hai account bằng 0. Cần giữ G/L account trong khóa đối chiếu.

## 5. Công cụ và cách đọc evidence

### 5.1. Bắt đầu bằng tổng quan, kết thúc ở chứng từ

Luồng thực hành:

~~~text
Monitor / summary
        ↓ chọn phạm vi cần điều tra
PO-item worklist
        ↓ kiểm smart facts và history
PO / GR / IR documents
        ↓ đối chiếu journal lines
Root cause + action owner
        ↓ xử lý đúng lifecycle
Readback balance + clearing + status
~~~

Không chọn action chỉ từ màu KPI. KPI chỉ giúp ưu tiên; chứng từ mới giải thích actual posting.

### 5.2. Monitor GR/IR Account Reconciliation

SAP mô tả Monitor GR/IR Account Reconciliation, app F3303, có KPIs cho purchasing document items và FI open items, với nhóm GR surplus, IR surplus và amounts match. Có thể drill down sang Reconcile GR/IR Accounts hoặc FI line items theo phạm vi hỗ trợ. Nguồn: [SAP Help – Monitor GR/IR Account Reconciliation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/8700d78b2faf49f6aff17857bd674f27.html?local=20en-US&locale=en-US).

Khi đọc KPI, ghi rõ:

- Đây là count PO items, count FI lines hay amount?
- Có cộng các currency khác nhau không?
- Có gồm items value bằng nhau nhưng FI còn open không?
- Filter company code/account/processor nào đang active?
- Người xem có đủ quyền thấy toàn scope không?

Không so “20 items” ở một card với “35 FI lines” rồi kết luận thiếu 15 item.

### 5.3. Reconcile GR/IR Accounts

App này có thể kết hợp procurement và accounting information, PO history, FI open items cùng processing log. SAP cũng mô tả assignment status, priority, processor/department và root cause cho worklist cần làm rõ. Nguồn: [SAP Help – Reconcile GR/IR Accounts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/17f3a45189524e78b4a80bf51ff2b741.html).

Trong thực hành, một processing note nên nêu được:

~~~text
Đã đối chiếu PO/item và actual GR/IR lines tại ngày chốt.
Khoản chênh: credit/debit, amount, currency.
Root cause: confirmed / suspected / chưa đủ evidence.
Còn chờ: chứng từ hoặc quyết định cụ thể.
Owner: bộ phận xử lý.
Next review date:
Evidence links/IDs:
~~~

Gán root cause “missing invoice” chỉ khi đã kiểm reference/history và không có posted invoice tương ứng, thay vì chỉ vì balance đang credit.

### 5.4. Các báo cáo cổ điển cần xác nhận availability

Trong môi trường phù hợp, người dùng có thể gặp MB5S cho GR/IR balances, báo cáo G/L line items và display PO history. Không coi chúng là các báo cáo cùng selection logic.

SAP có KBA về việc tìm app tương ứng MB5S trong Public Edition; vì vậy cần xác nhận công cụ theo edition thay vì yêu cầu người học gõ MB5S trong mọi landscape. Nguồn: [SAP KBA 2824670 – Fiori App for MB5S](https://userapps.support.sap.com/sap/support/knowledge/en/2824670).

Bài dùng tên chức năng làm trọng tâm:

- Xem GR/IR balance theo PO item.
- Xem PO history.
- Xem source logistics/invoice document.
- Xem journal entry và open/cleared line items.
- Xem processing/account maintenance log.

Không bắt buộc truy vấn bảng hoặc sửa dữ liệu backend để hoàn thành việc đối chiếu.

### 5.5. Đối chiếu hai report khi tổng không bằng nhau

Lần lượt kiểm:

1. Company code, G/L accounts và ledger/view.
2. Key date, posting dates và extraction time.
3. Currency type và sign convention.
4. Goods so với delivery-cost scope.
5. Open/current/all/cleared status.
6. PO item và GR-based reference grouping.
7. Reversal, credit, maintenance và reclassification lines.
8. Authorization hoặc dữ liệu không còn trong scope app.

Ghi khoản chênh chưa giải thích thành một reconciliation difference riêng. Không phân bổ tùy ý vào các PO để ép tổng bằng nhau.


## 6. Phân loại khoản chênh lệch theo bằng chứng

### 6.1. Còn chờ receipt hoặc invoice hợp lệ

| Tình huống ban đầu | Câu hỏi cần trả lời |
|---|---|
| GR đã post, chưa có IR | Invoice chưa đến, đang parked, đang lỗi interface hay reference sai? |
| IR đã post, GR thiếu | Hàng chưa đến, receiving chưa post, receipt vào PO khác hay invoice quá quantity? |
| GR và IR một phần | Các đợt giao/invoice tiếp theo còn được kỳ vọng không? |
| Chứng từ đến sau key date | Tại key date còn open, subsequent event giải quyết khi nào? |

Không gán write-off chỉ vì khoản đã tồn tại lâu. Aging giúp ưu tiên; expectation và evidence quyết định hướng xử lý.

SAP mô tả khi invoiced quantity vượt received quantity thì hệ chờ thêm receipt, và ngược lại chờ thêm invoice. Nếu không còn phát sinh, residual cần được xử lý riêng. Nguồn: [SAP Help – Posting Quantity Variances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/4b70b6531de6b64ce10000000a174cb4.html).

### 6.2. Chứng từ sai cần correction

Các dấu hiệu:

- Hai invoice cùng quantity cho cùng nghiệp vụ.
- GR hoặc IR gắn sai PO item.
- Quantity/UoM bị nhập sai.
- Return/reversal chưa được phản ánh đủ.
- Giá hoặc condition không phù hợp chứng từ hợp lệ.
- Invoice đã hủy ngoài quy trình nhưng chưa có cancellation trong SAP.

Hướng điều tra là xác định chứng từ sai và lifecycle correction. Không dùng account maintenance để làm biến mất evidence của một duplicate invoice còn hiệu lực.

Một KBA SAP Public Edition mô tả MR11 có thể báo inconsistent PO history khi có duplicate invoiced quantities; hướng xử lý là kiểm và sửa invoice thừa bằng reversal hoặc credit thích hợp. Nguồn: [SAP KBA 3738653 – MR11 error caused by duplicate invoice quantities](https://userapps.support.sap.com/sap/support/knowledge/en/3738653).

Không suy mọi thông báo inconsistent history đều có cùng nguyên nhân. Lưu actual message và nhờ nhóm support phân tích nếu evidence không khớp tình huống được mô tả.

### 6.3. Quantity bằng nhau nhưng value chưa khớp

Cần kiểm:

- Actual GR/IR amount của từng receipt và invoice.
- Các PO price/condition changes theo thời gian.
- Document/company code currency amounts.
- Price unit và order-price UoM.
- Subsequent debit/credit.
- Phân bổ delivery costs.
- Account determination hoặc posting vào account khác.
- Correction/maintenance đã có.
- Các dòng trực tiếp hoặc special process ngoài mô hình.

Không tính lại toàn history bằng current PO price rồi gọi phần còn lại là “hệ tính sai”.

SAP có KBA riêng về MR11/F.13 khi không có quantity difference nhưng WRX values/accounts không tương ứng. Phần preview xác nhận đây là nhóm vấn đề cần phân biệt, không cung cấp đủ lời giải cho mọi trường hợp. Nguồn: [SAP KBA 2050268 – MR11/F.13 GR/IR clearing process](https://userapps.support.sap.com/sap/support/knowledge/en/2050268).

### 6.4. Quantity và value đã khớp, FI items còn open

Đây là candidate để kiểm automatic clearing:

- Đúng account và company code?
- Đúng PO/item/reference grouping?
- Amount có net zero trong currency và scope của clearing không?
- Có clearing run phù hợp chưa?
- Có log cho item bị loại hoặc không match không?
- Có special processing cho GR-based IV trong landscape không?

Không chạy account maintenance để ghi thêm expense khi đã không còn residual kinh tế cần xử lý.

### 6.5. Không còn kỳ vọng receipt/invoice

Chỉ phân loại terminal difference sau khi có evidence:

- Receiving xác nhận hàng đã nhận và không còn pending delivery.
- AP xác nhận invoice/credit nào còn chờ và kết quả tìm kiếm chứng từ.
- Procurement xác nhận agreement, dispute và tình trạng PO item.
- Owner có thẩm quyền chốt hướng xử lý.
- Không còn chứng từ sai cần correction trước.

Một dòng PO có final flag là evidence hỗ trợ, không tự thay toàn bộ các xác nhận trên.

### 6.6. Planned delivery costs và khoản khác

Nếu goods quantity/value đã match nhưng freight clearing vẫn còn dư, đừng gửi lại kho để “nhận thêm hàng”.

Tách:

- Goods GR/IR.
- Planned delivery-cost clearing.
- Unplanned costs hoặc expense khác.
- Supplier payable.
- Tax và FX/price-difference lines.

Chọn đúng responsible party: freight invoice có thể do supplier khác và có timeline khác goods invoice.

### 6.7. Reclassification phục vụ trình bày kỳ cuối

Một khoản open hợp lệ có thể vẫn cần closing presentation. Reclassification thay cách trình bày theo bản chất khoản debit/credit, không chứng minh root cause nghiệp vụ đã được xử lý.

SAP Learning tách automatic clearing, write-off và GR/IR reclassification thành các hành động khác nhau trong reconciliation. Nguồn: [SAP Learning – Monitoring Goods Receipt and Invoice Receipt](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/monitoring-goods-receipt-and-invoice-receipt_b3c1efc8-1887-4cdb-bf2b-eadeb2c2a62d).

Không đổi work item thành “resolved” chỉ vì closing đã có reclassification entry.

## 7. Ca chính: đối chiếu sáu PO item tại ngày chốt

### 7.1. Dữ liệu và assumptions chung

Company code học tập L340, key date 30/11/2026.

Giả định:

- Currency của toàn bộ ca là VND; không có FX.
- Mỗi mã PO bên dưới là một PO độc lập, đều xét item10.
- Hàng hóa thông thường, valuated GR; không service/limit item.
- PO-based IV; không cần phân bổ theo từng GR reference trong ca.
- Đơn vị EA, price basis theo 1 EA.
- Không tax, discount, delivery cost, return hoặc reversal trong bảng nền.
- Các quantity là net posted quantities tại key date.
- Không có account maintenance hoặc reclassification trong opening dataset.
- Các bảng accounting là dữ liệu giả định đã cho để thực hành, không phải extract từ SAP.
- Những điểm cần làm rõ được ghi riêng, không tự bổ sung chứng từ chưa có.

Dữ liệu:

| Case | PO/item | Price basis tham chiếu | Net GR | Net IR |
|---|---|---:|---:|---:|
| A | 4500912001/10 | 200.000 | 120 EA | 90 EA |
| B | 4500912002/10 | 150.000 | 60 EA | 75 EA |
| C | 4500912003/10 | 100.000 | 80 EA | 80 EA |
| D | 4500912004/10 | 50.000 | 100 EA | 98 EA |
| E | 4500912005/10 | 80.000 | 48 EA | 50 EA |
| F | 4500912006/10 | 100.000 hiện tại | 30 EA | 30 EA |

Case F chỉ cung cấp current reference price. Không giả định toàn history đều dùng price100.000.

### 7.2. Các dòng GR/IR giả định tại 30/11

| Case | Tổng debit GR/IR từ IR | Tổng credit GR/IR từ GR | Signed balance |
|---|---:|---:|---:|
| A | 18.000.000 | 24.000.000 | −6.000.000 |
| B | 11.250.000 | 9.000.000 | +2.250.000 |
| C | 8.000.000 | 8.000.000 | 0 |
| D | 4.900.000 | 5.000.000 | −100.000 |
| E | 4.000.000 | 3.840.000 | +160.000 |
| F | 2.940.000 | 3.000.000 | −60.000 |
| Tổng | 49.090.000 | 52.840.000 | −3.750.000 |

Control totals:

~~~text
Gross credit residual = 6.000.000 + 100.000 + 60.000
                      = 6.160.000

Gross debit residual  = 2.250.000 + 160.000
                      = 2.410.000

Net signed balance    = 2.410.000 − 6.160.000
                      = −3.750.000
~~~

Không cộng80 EA của case C với100 EA của case D để suy một quantity gap chung có ý nghĩa nghiệp vụ. Các material/PO khác nhau cần giữ riêng; tổng tiền chỉ dùng theo scope currency/account đã chốt.

### 7.3. Evidence bổ sung của từng case

| Case | Thông tin tại lúc review |
|---|---|
| A | Receiving xác nhận120 EA đúng; còn chờ invoice30 EA; chưa có posted IR30 tại key date |
| B | AP xác nhận invoice75 EA có căn cứ; kho xác nhận15 EA còn đang vận chuyển |
| C | Material S, standard và PO price100.000; invoice80 EA có net amount8.240.000; price difference240.000 đã có dòng riêng |
| D | Procurement/AP xác nhận không còn invoice hoặc delivery; quantity receipt100 và invoiced98 là đúng; cần quyết định terminal residual |
| E | Procurement/AP/receiving xác nhận không còn receipt hoặc credit; invoice50 và received48 là số liệu đã chốt; có review terminal residual |
| F | Quantity match nhưng credit60.000; chưa đủ evidence về lịch sử price/accounting; không có quyết định write-off |

Các xác nhận ở D/E là assumptions học tập cho bước quyết định. Trong hệ thật phải lưu evidence và quyền xử lý thực tế.

### 7.4. Case A: receipt lớn hơn invoice

~~~text
Quantity gap = 120 − 90 = 30 EA
Value check  = (90 − 120) × 200.000
             = −6.000.000
~~~

Actual balance giả định khớp logic quantity gap.

Phân loại ban đầu: goods received, phần invoice30 EA còn chờ. Không đủ lý do account maintenance vì vẫn kỳ vọng invoice.

Action:

- AP tìm invoice theo PO, supplier, delivery/reference và parked/interface queue.
- Procurement xác nhận invoicing schedule.
- Ghi owner và ngày review tiếp theo.
- Giữ credit6.000.000 trong reconciliation tại 30/11.

Giả sử invoice30 EA được posted ngày03/12/2026 với debit GR/IR6.000.000. Khi đó current balance của case A có thể về0 trong assumptions, nhưng số dư tại30/11 vẫn là credit6.000.000.

Note phù hợp:

~~~text
Case A: credit6.000.000 VND tại30/11.
Invoice30 EA đã posted03/12, evidence được gắn làm subsequent resolution.
Chờ FI clearing readback trước khi ghi cleared.
~~~

Không backdate trong worksheet hoặc gọi khoản tại30/11 là0 chỉ vì ngày03/12 đã có IR.

### 7.5. Case B: invoice lớn hơn receipt

~~~text
Quantity gap = 60 − 75 = −15 EA
Value check  = (75 − 60) × 150.000
             = +2.250.000
~~~

Action:

- Receiving/logistics xác nhận delivery15 EA và thời điểm dự kiến.
- AP giữ liên kết invoice75 EA với goods reference hợp lệ.
- Nếu có payment block, xử lý status đó như một luồng liên quan riêng.
- Không tạo receipt cho hàng chưa thực nhận.

Giả sử15 EA thực nhận và được post ngày05/12, credit GR/IR2.250.000. Case B có thể cân bằng về value sau đó; vẫn cần kiểm clearing result.

Nếu hàng thực tế không đến và invoice quá quantity, phải xem correction/credit theo căn cứ. Không mặc định MR11 là hành động đầu tiên.

### 7.6. Case C: invoice net cao hơn GR nhưng GR/IR không dư

Quantity gap =80−80=0.

Mô hình IR đã cho:

| Dòng IR case C | Nợ | Có |
|---|---:|---:|
| GR/IR | 8.000.000 | — |
| Price difference | 240.000 | — |
| Supplier | — | 8.240.000 |

Không ghi residual240.000 vào GR/IR tracker. Nó là price variance có dòng accounting riêng trong dữ kiện.

Phải kiểm hai câu hỏi:

1. GR/IR value đã cân bằng và FI lines đã cleared chưa?
2. Price variance có được chấp thuận, có invoice block và được xử lý ra sao?

Hai câu có thể có kết quả khác. Ca không cung cấp release/payment evidence, nên không suy “paid” hoặc “released”.

### 7.7. Case D: delivery surplus đã chốt không còn invoice

~~~text
Quantity gap = 100 − 98 = +2 EA
Balance      = 4.900.000 − 5.000.000
             = −100.000
~~~

Với xác nhận không còn GR/IR mới và dữ liệu nền đúng, đây là candidate cho terminal difference processing theo quyền.

Giả định vật tư S và account determination phù hợp. Mô hình account maintenance để đưa residual về0:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| GR/IR | 100.000 | — |
| Price difference | — | 100.000 |

Không phát sinh supplier invoice mới hoặc quantity receipt mới từ bảng này. Mục tiêu là xử lý accounting residual dựa trên quyết định đã có căn cứ.

Không gọi100.000 là doanh nghiệp “được miễn trả” chỉ từ posting. Phải giữ xác nhận về nghĩa vụ và thỏa thuận nghiệp vụ của case.

### 7.8. Case E: invoice surplus đã chốt không còn receipt

~~~text
Quantity gap = 48 − 50 = −2 EA
Balance      = 4.000.000 − 3.840.000
             = +160.000
~~~

Trước tiên phải chắc không có invoice sai hoặc credit đang chờ. Trong assumptions đã cho, các nhóm đã review và chốt không còn chứng từ mới.

Với vật tư S và account determination phù hợp, mô hình account maintenance:

| Dòng minh họa | Nợ | Có |
|---|---:|---:|
| Price difference | 160.000 | — |
| GR/IR | — | 160.000 |

Đối chiếu sau posting phải thấy actual maintenance document, FI entry và residual mới. Không chỉ đổi tracker thành “write-off completed”.

Các bảng D/E minh họa sign của residual. Actual tài khoản và phân bổ phải xem simulation/setup, đặc biệt với moving average price hoặc account-assigned PO.

### 7.9. Case F: quantity match, value residual chưa rõ

~~~text
Net GR = Net IR = 30 EA
Actual credit GR/IR = 60.000
~~~

Nếu máy móc dùng quantity gap×current price thì được0. Actual FI lại khác0. Đây là tín hiệu cần điều tra basis, không phải lý do bỏ qua FI.

Các bước:

1. Lấy từng GR/IR journal line và source document.
2. Kiểm PO price/conditions tại các lần post.
3. Kiểm current price có khác historical basis không.
4. Kiểm debit2.940.000 đã gồm đúng toàn bộ IR lines chưa.
5. Tìm value adjustment, account khác hoặc correction.
6. So report scope/currency.
7. Chỉ phân loại root cause confirmed khi có evidence.

Không chọn MR11 chỉ vì khoản60.000 nhỏ hoặc đã cũ. Case F chưa đáp ứng điều kiện “hiểu rõ nguyên nhân và action phù hợp”.

### 7.10. Tổng hợp quyết định ban đầu

| Case | Loại khoản | Next action | Owner chính giả định | Kết luận hiện tại |
|---|---|---|---|---|
| A | Chờ invoice30 EA | Tìm/theo dõi IR | AP + buyer | Giữ open tại key date |
| B | Chờ receipt15 EA | Theo dõi actual delivery/GR | Receiving + buyer | Giữ open tại key date |
| C | Value match, kiểm FI clearing | Kiểm clearing run/log | FI | Không tạo residual240.000 |
| D | Terminal credit100.000 | Review account maintenance | MM/FI theo quyền | Candidate, chưa post |
| E | Terminal debit160.000 | Review account maintenance | MM/FI theo quyền | Candidate, chưa post |
| F | Value-only residual chưa rõ | Phân tích journal/history | FI + MM | Unresolved, không write-off |

Observed của toàn ca: NOT RUN. Các posting ở D/E mới là expected minh họa.

### 7.11. Control sau những xử lý giả định

Nếu chỉ D/E được account maintenance đúng như mô hình, còn A/B/F giữ nguyên:

~~~text
Residual sau D/E:
A −6.000.000
B +2.250.000
C          0
D          0
E          0
F    −60.000
Tổng −3.810.000
~~~

Net credit tăng từ3.750.000 lên3.810.000 vì đã loại credit100.000 và debit160.000; net thay đổi−60.000. Đây không phải lỗi cộng nếu từng posting được giải thích.

Nếu sau đó A có IR30 EA và B có GR15 EA đúng assumptions, balance còn credit60.000 của F. Không gọi toàn bộ portfolio closed.

Các control trên dùng để kiểm arithmetic của mô hình, không thay evidence chạy thật.

## 8. Automatic clearing, account maintenance và reclassification

### 8.1. Ba thao tác cần phân biệt

| Thao tác | Mục đích | Evidence kết quả |
|---|---|---|
| Automatic clearing | Clear open FI items đủ điều kiện match theo grouping | Clearing document/date và run log |
| GR/IR account maintenance | Xử lý residual theo PO item khi không còn GR/IR kỳ vọng | Maintenance document, accounting impact, PO history |
| Reclassification | Trình bày open balances phù hợp tại closing | Valuation/reclassification log và adjustment entries |

Thao tác nào cần dùng phụ thuộc nguyên nhân. Không dùng một nút “clear” làm tên chung cho mọi thay đổi.

### 8.2. Automatic clearing cho các dòng đủ điều kiện

Trong môi trường cổ điển phù hợp, SAP mô tả automatic clearing với F.13/F.13E. Trong các mô hình khác có job tương ứng; phải xác nhận open-item management và configuration thực tế.

Đối với case C, quy trình kiểm:

1. Xác nhận debit/credit GR/IR cùng scope và net0.
2. Kiểm PO/item/reference và clearing criteria.
3. Dùng test/simulation mode nếu có.
4. Đọc nhóm được chọn và các messages.
5. Chạy update theo quyền quy trình thực tế.
6. Kiểm FI lines có clearing evidence.

Không tạo price-difference posting mới chỉ vì hai dòng chưa có clearing date.

### 8.3. GR-based IV có thể cần grouping chi tiết hơn

SAP Automatic Clearing mô tả special processing có thể dùng material document ngoài PO/item khi GR-related invoice verification được định nghĩa. Nguồn: [SAP Help – Automatic Clearing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/8db4855746fa0322e10000000a44147b.html?locale=en-us).

Vì vậy một PO item tổng0 chưa chứng minh từng receipt reference được match đúng. Khi có nhiều GR, kiểm:

- Invoice đang tham chiếu receipt nào.
- Các reversal/subsequent delivery có đúng reference.
- Clearing grouping có dùng đúng dữ liệu.
- Có đang vô tình bù hai nhóm không nên bù nhau không.

Bài không áp cấu hình special processing cho mọi company code; đây là nhánh cần xác nhận theo landscape.

### 8.4. Extended open item management là một nhánh khác

SAP có job GR/IR Automatic Clearing With Extended OIM, với chế độ chọn open items, simulate hoặc update. Tài liệu nêu grouping theo sort key hoặc clearing criteria và cần giữ PO/item trong logic phù hợp. Nguồn: [SAP Help – GR/IR Automatic Clearing With Extended Open Item Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/db556fdbcd354972a00971e4b0fc48be.html).

Không đưa tên job/setting của Extended OIM vào hướng dẫn classic OIM như thể chỉ là đổi giao diện. Trước khi thiết kế execution guide, ghi rõ account dùng mô hình nào và release hỗ trợ gì.

### 8.5. Không nới clearing criteria để bù chéo tùy ý

Một net total0 giữa nhiều PO không có nghĩa business matching đã đúng. Nếu bỏ PO/item khỏi grouping để clear được nhiều dòng hơn, có thể mất khả năng thấy hai nguyên nhân độc lập.

Review clearing proposal cần hỏi:

- Dòng debit và credit thuộc cùng nghiệp vụ không?
- Có đủ reference để giải thích grouping không?
- Có bù account/currency/company code ngoài policy không?
- Proposal có che lỗi chứng từ hoặc tài khoản không?

Không thay đổi cấu hình clearing trong bài; chỉ nhận diện tiêu chí cần review.


## 9. GR/IR account maintenance có căn cứ

### 9.1. Điều kiện trước khi xem xét

SAP Learning nhấn mạnh cần xác lập không còn goods receipt hoặc invoice receipt kỳ vọng cho PO item trước khi account maintenance. Việc này thường được thực hiện định kỳ cho các item đã đủ điều kiện kết thúc. Nguồn: [SAP Learning – Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance).

Một checklist nghiệp vụ ngắn:

| Câu hỏi | Evidence cần có |
|---|---|
| Quantity GR đúng chưa? | Receiving confirmation và material documents |
| Quantity IR đúng chưa? | Invoice/credit/cancellation và PO history |
| Có invoice/credit đang chờ không? | AP queue, supplier confirmation, reference search |
| Có hàng đang vận chuyển hoặc return chưa xong không? | Delivery/return status |
| Value residual được giải thích chưa? | Journal line reconciliation |
| Ai chốt không còn follow-on? | Decision owner và ngày xác nhận |
| Tài khoản đối ứng sẽ là gì? | Price control/account assignment và simulation |
| Có đủ quyền thực hiện chưa? | Quy trình/role thực tế của tổ chức |

Một số field có thể cần “không áp dụng” theo process. Không dùng ô trống để thay cho việc chưa kiểm.

### 9.2. MR11 hoặc app Clear GR/IR Clearing Account

SAP mô tả Clear GR/IR Clearing Account, app ID MR11, để xử lý chênh lệch quantity giữa goods và invoice receipt khi không còn follow-on kỳ vọng; scope có thể gồm delivery costs. Nguồn: [SAP Help – Clear GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/72256b54f94c8f4ce10000000a4450e5.html).

Trong thực hành, chuẩn bị selection hẹp:

- Company code/organizational scope theo chức năng hỗ trợ.
- PO/item cụ thể đã review.
- Goods account hoặc delivery-cost clearing đúng scope.
- Surplus direction cần xử lý.
- Key date/last movement criteria đúng ý nghĩa của màn hình.
- Posting date/period và document header phù hợp.
- Prepare list/test hoặc bước preview được chức năng hỗ trợ.

Không lấy toàn bộ supplier rồi Post mà chưa nhìn từng item. Dữ liệu đã review có thể thay đổi khi mới có receipt hoặc invoice.

### 9.3. Đối ứng phụ thuộc price control và account assignment

SAP mô tả:

- Moving average price: có thể tác động stock trong phạm vi stock coverage; phần còn lại có thể đi price difference.
- Standard price: đối ứng price difference.
- Account-assigned PO: đối ứng theo cost/fixed asset account assignment phù hợp.

Nguồn: [SAP Help – Clear GR/IR Clearing Account](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/72256b54f94c8f4ce10000000a4450e5.html).

Vì vậy không sao chép dòng đối ứng của case D/E sang mọi PO.

Câu hỏi reviewer cần trả lời:

~~~text
GR/IR đang debit hay credit?
Để đưa residual về0, GR/IR cần posting chiều nào?
Offset account nào được hệ đề xuất?
Có stock coverage/account assignment nào làm phân bổ khác mô hình không?
Tổng debit và credit có cân bằng?
~~~

Không chọn tài khoản đối ứng theo mục tiêu muốn giảm expense. Phải dựa trên nghiệp vụ và setup hợp lệ.

### 9.4. Ví dụ MAP cần tách khỏi case S

Ca độc lập giả định:

- Delivery surplus2 EA.
- Residual credit200.000.
- Vật tư moving average price.
- Có đủ stock coverage theo điều kiện của ca.
- Không có special valuation khác.

Một mô hình account maintenance có thể debit GR/IR200.000 và credit stock200.000.

Nếu stock coverage không đủ, không tiếp tục khẳng định toàn200.000 đi stock. SAP mô tả phần stock hiện có và phần difference account có thể được phân bổ khác. Nguồn: [SAP Help – GR/IR Clearing Account Maintenance](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/d95eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Bài không tính stock coverage từ on-hand screenshot đơn lẻ. Lấy actual proposal và kiểm valuation context của môi trường.

### 9.5. Account maintenance không thay physical receipt

Sau maintenance, quantity đã thực nhận và quantity đã invoiced của lịch sử gốc không được coi là tự sửa để bằng nhau. Maintenance xử lý khoản kế toán dựa trên difference đã xác nhận.

Trong case D:

- Received quantity vẫn là100 EA theo dữ kiện.
- Invoiced quantity vẫn là98 EA theo dữ kiện.
- Có thêm maintenance evidence để giải thích vì sao residual tiền đã được xử lý.

Tracker nên giữ cả original quantity gap và maintenance result, thay vì sửa cột IR từ98 thành100 để worksheet nhìn cân.

### 9.6. Readback sau maintenance

Tối thiểu:

1. Có maintenance document number/year phù hợp.
2. PO history phản ánh transaction maintenance theo chức năng.
3. Có accounting entry và đúng amount/direction.
4. Offset accounts/assignments đúng proposal đã review.
5. Residual GR/IR sau xử lý đúng expected trong scope.
6. FI open/cleared status được kiểm riêng.
7. Processing status/note đã cập nhật bằng evidence.

SAP Learning mô tả maintenance document được thể hiện trong PO history và có thể display/cancel qua MR11SHOW hoặc app tương ứng trong môi trường hỗ trợ. Nguồn: [SAP Learning – Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance).

Không gộp “balance đã về0” với “mọi FI item đã cleared” nếu chưa đọc status.

### 9.7. Nếu sau maintenance lại có receipt/invoice

Một follow-on bất ngờ làm thay đổi basis quyết định ban đầu. Cần:

- Giữ maintenance document reference.
- Kiểm chứng từ mới thuộc đúng PO/item và nghiệp vụ.
- Đánh giá cancellation của maintenance theo lifecycle và chức năng được hỗ trợ.
- Kiểm period/date và accounting impact.
- Đối chiếu lại toàn bộ nhóm sau xử lý.

SAP Learning nêu có thể cancel account maintenance document nếu phát sinh GR/IR bất ngờ sau đó. Nguồn: [SAP Learning – Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance).

Không tạo một manual journal ngược tùy ý để né việc liên kết maintenance và follow-on. Không xóa original evidence khỏi tracker.

### 9.8. Final invoice/delivery indicators cần đọc theo process

Đối với hàng hóa thông thường được mô tả trong tài liệu, final invoice indicator không tự xóa chênh lệch GR/IR và không thay account maintenance. Nguồn: [SAP Help – Final Invoice Indicator](https://help.sap.com/docs/BI_CONTENT_747/45e4eda3753c458ead20c81f77c55921/726f88537cb83d58e10000000a174cb4.html).

Không mở rộng kết luận đó thành mọi process đều có cùng behavior. SAP có tài liệu partial invoices cho service PO với GR/IR Clearing indicator và tương tác riêng với Final Invoice trong scope được mô tả. Nguồn: [SAP Help – Partial Invoices for Service Purchase Orders](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/e96eb6531de6b64ce10000000a174cb4.html).

Do đó:

- Ghi rõ material/service và invoice-verification variant.
- Đọc actual indicators và posting behavior.
- Không dùng bài về goods PO để suy chi tiết service PO.
- Không bật flag chỉ để che residual chưa giải thích.

## 10. Các nhánh làm sai kết luận nếu bỏ qua

### 10.1. Return và reversal

Ca nhỏ độc lập:

~~~text
GR lần1                 100 EA
Return/reversal hợp lệ  −10 EA
Net GR                   90 EA
Posted IR                90 EA
~~~

Nếu analyst chỉ cộng receipt dương100 và bỏ dòng−10, sẽ tạo quantity gap giả10 EA.

Cần phân biệt:

- Return thật có liên quan nghiệp vụ.
- Cancellation của một receipt sai.
- Receipt mới thay thế sau cancellation.
- Các chứng từ liên quan được post ở kỳ khác.

Không chỉ nhìn text “reverse” hoặc amount âm. Dùng document/reference chain và posting date để xác định tác động tại key date.

### 10.2. Credit memo và subsequent credit

Credit memo giảm quantity đã invoiced trong scope thông thường; subsequent credit điều chỉnh value mà giữ nguyên total invoiced quantity.

SAP Learning mô tả subsequent debit/credit được lưu riêng trong PO history và cách đối ứng phụ thuộc quantity liên quan đã delivered hay chưa. Nguồn: [SAP Learning – Entering Subsequent Debits/Credits](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-subsequent-debits-credits).

Vì vậy worksheet cần document type/category thay vì chỉ cột “invoice amount”:

| Document category | Quantity effect cần xác nhận | Value/accounting effect cần đọc |
|---|---|---|
| Invoice | Tăng invoiced quantity | Actual IR/GR/IR lines |
| Credit memo | Có thể giảm invoiced quantity theo nghiệp vụ | Actual supplier/GR/IR/other lines |
| Subsequent debit | Không xem như receipt quantity mới | Value adjustment |
| Subsequent credit | Không tự giảm total invoiced quantity | Value adjustment |
| Cancellation | Đối chiếu original và reversal | Net theo key date |
| Maintenance | Không nhập như supplier invoice | Maintenance accounting |

Không gán toàn bộ subsequent credit vào GR/IR nếu actual offset đang là stock hoặc price difference.

### 10.3. Planned delivery costs

Ví dụ giả định:

- Goods GR/IR của PO đã match.
- Freight clearing credit120.000.
- Freight supplier chưa có invoice.
- Không có quantity discrepancy của goods.

Action đúng là kiểm planned cost condition, freight supplier, cost invoice và cost clearing account. Không post thêm goods GR để xử lý120.000.

Nếu delivery costs không còn được settled, account maintenance là nhánh có thể cần xem xét sau xác nhận. SAP Learning có mô tả scope planned delivery costs khi quantity delivered và quantity settled không khớp. Nguồn: [SAP Learning – Performing GR/IR Account Maintenance](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/performing-gr-ir-account-maintenance).

Theo dõi goods và delivery costs riêng trước khi tổng hợp portfolio.

### 10.4. Non-valuated GR và account assignment

Không phải mọi material receipt đều tạo credit GR/IR như mô hình chính.

SAP phân biệt valuated goods receipt của account-assigned PO, có posting vào cost account và GR/IR, với non-valuated GR mà posting phát sinh tại invoice receipt theo scope mô tả. Nguồn: [SAP Help – Invoices for Purchase Orders with Account Assignment](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html).

Khi quantity GR có trong logistics nhưng không thấy FI credit như dự kiến:

1. Kiểm valuated/non-valuated indicator.
2. Kiểm item category và account assignment.
3. Kiểm actual accounting documents.
4. Xác nhận kỳ vọng của process.
5. Chỉ sau đó mới phân loại missing accounting.

Không tạo manual credit GR/IR để bắt hệ giống ví dụ valuated GR của bài.

### 10.5. Historical price và giá hiện tại

Nếu PO đổi giá sau một số receipts/invoices:

- Giữ actual amount của từng posting.
- Ghi price/condition history nếu cần phân tích.
- Không tái định giá worksheet bằng current PO price rồi so với FI.
- Tách phần giải thích được với phần chưa rõ.

Case F thuộc nhóm cần kiểm này, nhưng dữ kiện chưa chứng minh chính price change là nguyên nhân. Không biến một giả thuyết thành root cause confirmed.

### 10.6. Ngoại tệ và currency types

Khi quantity khớp nhưng một currency còn residual:

- Đọc document currency và local/company code currency lines.
- Kiểm exchange-rate context và treatment theo setup.
- Kiểm clearing currency và valuation entries nếu có.
- Đối chiếu cả report mode và amount fields.
- Ghi rõ phần nào do business posting, phần nào do closing valuation.

Không dùng một tỷ giá hiện tại để chuyển lại mọi dòng quá khứ rồi kết luận chúng phải match.

### 10.7. Invoice workflow/interface

Invoice ở ngoài SAP, đang parked hoặc inbound lỗi không tương đương posted IR.

Các tình huống cần phân biệt:

| Evidence | Ý nghĩa giới hạn |
|---|---|
| Có file PDF invoice | Chưa chứng minh SAP đã post |
| Có inbound message | Cần kiểm processing result |
| Có parked invoice number | Chưa mặc định có FI GR/IR debit |
| Có posted MM invoice/FI document | Có basis để đưa actual posting vào đối chiếu |
| Có posted invoice sau key date | Subsequent evidence, không đổi snapshot cũ |

Tìm document trước khi nhập lại. Nếu invoice đã có nhưng reference không được nhận diện, tạo thêm bản có thể làm tăng discrepancy.

## 11. Theo dõi aging, owner và tiến độ xử lý

### 11.1. Aging là cách ưu tiên, không phải quyết định write-off

Có nhiều mốc tuổi:

- Ngày posting của oldest open FI item.
- Ngày latest movement của PO item.
- Ngày bắt đầu cần follow-up theo nghiệp vụ.
- Ngày work item được tạo.
- Ngày processing status thay đổi gần nhất.

Các mốc trả lời câu hỏi khác nhau. Một latest movement mới không có nghĩa old residual đã được giải quyết; một work item mới tạo cũng không làm khoản cũ trở thành khoản mới.

Ghi rõ aging basis trong report header.

### 11.2. Ví dụ aging buckets học tập

Giả sử chính sách nội bộ của bài chọn tuổi từ oldest relevant open-item posting date đến key date:

| Bucket giả định | Mục đích ưu tiên |
|---|---|
| 0–30 ngày | Theo dõi timing thông thường và lịch chứng từ |
| 31–60 ngày | Kiểm pending action và evidence |
| 61–90 ngày | Review với owner nghiệp vụ |
| Trên90 ngày | Tăng ưu tiên phân tích và quyết định |

Đây là ví dụ thiết kế, không phải ngưỡng SAP hoặc yêu cầu chung cho doanh nghiệp.

Một amount rất lớn mới10 ngày có thể ưu tiên hơn một amount nhỏ120 ngày. Có thể thêm direction, materiality theo policy, due date và dispute status để phân loại.

### 11.3. Giữ gross debit và gross credit

Report portfolio nên có tối thiểu:

- Gross credit residual.
- Gross debit residual.
- Net balance.
- Số PO items có discrepancy.
- Số FI lines open.
- Value match nhưng FI chưa cleared.
- Các khoản terminal candidates đã/chưa có quyết định.
- Các khoản chưa có owner hoặc quá ngày review.

Với ca chính, net credit3.750.000 không thể thay cho gross credit6.160.000 và gross debit2.410.000. Hai chiều có nguyên nhân và người xử lý khác nhau.

### 11.4. Phân công theo việc cần làm

| Root cause/next action | Owner cần phối hợp |
|---|---|
| Receipt thiếu/chưa post | Receiving/warehouse/logistics |
| Invoice chưa đến/chưa post | AP và supplier contact theo quy trình |
| PO price/condition chưa rõ | Buyer/procurement |
| Duplicate/sai invoice | AP + MM support |
| Clearing grouping/status | FI |
| Terminal difference | Owner nghiệp vụ + MM/FI theo quyền |
| Account/currency inconsistency | FI + cấu hình/integration support |
| Service acceptance | Service requester/acceptance owner |

Một item có thể có nhiều người phối hợp, nhưng cần một responsible owner theo dõi kết quả. Không chuyển “chờ buyer” rồi bỏ ngày review.

### 11.5. Mẫu worklist

| Field | Ví dụ nội dung |
|---|---|
| Case ID | L340-A |
| Key date | 30/11/2026 |
| PO/item | 4500912001/10 |
| Account/currency | Theo scope, VND |
| Net quantities | GR120, IR90 |
| Balance | Credit6.000.000 |
| Root cause | Pending IR30 EA, confirmed theo evidence |
| Owner | AP |
| Next action | Kiểm invoice/supplier reference và posting status |
| Next review | Ngày do team chốt |
| Business status | Chờ invoice |
| Accounting status | Open tại key date |
| Subsequent evidence | IR ngày03/12 nếu đã có |
| Closure evidence | Chưa có clearing readback |
| Last updated | Timestamp thực tế |

Không điền tên người, ngày hoàn thành hoặc số chứng từ giả để làm tracker nhìn hoàn chỉnh.

### 11.6. Closure criteria

Một item có thể kết thúc dưới các kết quả khác nhau:

- Chứng từ thiếu đã được post hợp lệ và residual được đối chiếu.
- Chứng từ sai đã được correction, history/accounting nhất quán.
- Matched FI lines đã cleared và có log.
- Terminal residual đã xử lý bằng chức năng phù hợp, có chứng từ/evidence.
- Khoản còn open hợp lệ được chuyển sang theo dõi kỳ sau với owner rõ ràng.

Kết quả cuối cùng không phải lúc nào cũng là0 ngay tại key date. Một timing difference hợp lệ có thể được giải thích và vẫn cần carry forward.

Không gọi “resolved” khi mới gửi yêu cầu mà chưa có evidence kết quả; cũng không gọi số dư hợp lệ là lỗi chỉ vì chưa về0.

## 12. Quy trình closing và kiểm lại sau xử lý

### 12.1. Trình tự đề xuất

1. Chốt scope/key date/currency.
2. Trích tổng FI và PO-item evidence theo cùng phạm vi.
3. Kiểm control totals và các reconciliation differences.
4. Phân loại timing, document error, value-only và clearing candidates.
5. Hoàn tất correction/follow-up có thể làm trong scope.
6. Kiểm automatic clearing cho matched eligible groups.
7. Review terminal candidates và xử lý theo quyền.
8. Đối chiếu remaining debit/credit.
9. Thực hiện reclassification/valuation theo closing process khi thuộc scope.
10. Lưu residual worklist, owner và subsequent evidence.

Không xem trình tự này là lệnh chạy job hoặc posting thật. Người thực hiện cần mapping vào lịch closing và chức năng của landscape.

### 12.2. Reclassification không xóa nghiệp vụ gốc

SAP Learning mô tả open GR/IR credit/debit được đánh giá theo bản chất hàng đã nhận chưa invoice hoặc invoice đã có chưa nhận hàng; target accounts phụ thuộc cấu hình và accounting framework. Nguồn: [SAP Learning – Performing Period-End Valuations](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/performing-period-end-valuations_d758520e-e0e4-4b52-b9df-6b02ed17153f).

Đối với ca A tại30/11, chưa có invoice30 EA thì nghiệp vụ vẫn cần AP theo dõi, dù closing có adjustment presentation.

Lưu riêng:

- Original GR/IR residual.
- Adjustment/reclassification document.
- Reversal date/process nếu có.
- Subsequent GR/IR resolution.
- FI clearing evidence.

Không cộng adjustment vào original PO transaction rồi nói supplier invoice đã đến.

### 12.3. Reclassification reversal cần theo dõi

SAP mô tả chương trình phân tích GR/IR có thể tạo adjustment entries và đảo tại reversal date được xác định trong quy trình. Nguồn: [SAP Help – GR/IR Clearing Account](https://help.sap.com/docs/SAP_ERP/17ec785ed2294431b933daf9a926af80/f47fd1538cdf4608e10000000a174cb4.html).

Khi đối chiếu đầu kỳ sau:

- Phân biệt reversal của closing adjustment với receipt/invoice mới.
- Không tính adjustment reversal như goods movement.
- Kiểm original residual còn bao nhiêu.
- Gắn subsequent business documents vào đúng PO item.

Một reversal tự động của reclassification không phải evidence nguyên nhân gốc đã hết.

### 12.4. Control tổng trước và sau

Mẫu reconciliation bridge:

~~~text
Opening GR/IR balance
+ Debit postings trong kỳ
− Credit postings trong kỳ
= Closing signed balance

Closing signed balance
= Tổng các PO-item residual trong scope
+ Các dòng chưa phân bổ/ngoài PO scope đã giải thích
+ Reconciliation difference còn điều tra
~~~

Dòng “reconciliation difference” phải có owner và evidence, không dùng như nơi chứa số plug không được giải thích.

Sau maintenance/correction/clearing, kiểm:

- Amount đã đổi hay chỉ FI status đổi?
- Quantity history đã đổi hay vẫn như cũ?
- Có account hoặc currency nào còn residual không?
- Report hiện tại có bỏ các cleared lines khỏi scope không?
- Key-date report còn tái lập được kết quả cũ không?

### 12.5. Evidence gói kết quả

Gói review cần đủ để người khác tái kiểm:

1. Selection parameters và extraction timestamp.
2. Danh sách tài khoản/currency/report mode.
3. Control totals gross debit/credit/net.
4. PO-item calculations và source documents.
5. Root cause và quyết định xử lý.
6. Posting/maintenance/clearing/reclassification evidence liên quan.
7. Residual sau xử lý.
8. Owner và next action của các khoản còn open.

Không cần chép toàn bộ dữ liệu hệ thống vào một note; dùng reference đủ rõ để truy ngược. Nếu một bước chưa chạy, ghi chưa chạy.


## 13. Ma trận nghiệm thu một quy trình GR/IR reconciliation

### 13.1. Kiểm chứng theo từng outcome

Các case dưới đây cần baseline độc lập hoặc được kiểm soát history. Không post các test nối tiếp trên cùng PO rồi dùng lại expected của baseline cũ.

| ID | Tình huống kiểm | Expected cần chứng minh | Observed |
|---|---|---|---|
| G01 | GR có, IR thiếu, invoice còn kỳ vọng | Credit residual được giữ, owner AP và next action rõ | NOT RUN |
| G02 | IR có, GR thiếu, hàng còn kỳ vọng | Debit residual được giữ, receiving follow-up | NOT RUN |
| G03 | GR/IR amounts match, FI còn open | Phân biệt value0 với chưa cleared; kiểm clearing proposal/log | NOT RUN |
| G04 | Quantity match, value còn dư | Điều tra actual lines/basis; không tự áp quantity maintenance | NOT RUN |
| G05 | Hai PO dư đối chiều bằng nhau | Net0 nhưng giữ từng PO/item và gross residuals | NOT RUN |
| G06 | Terminal delivery surplus S | Proposal debit GR/IR/credit difference đúng sign và scope | NOT RUN |
| G07 | Terminal invoice surplus S | Proposal credit GR/IR/debit difference đúng sign và scope | NOT RUN |
| G08 | MAP và stock coverage khác nhau | Offset allocation được lấy từ actual proposal, không copy S | NOT RUN |
| G09 | Goods match, freight clearing còn dư | Chọn delivery-cost scope/owner, không thêm goods receipt | NOT RUN |
| G10 | Final invoice flag có, residual còn | Đọc đúng process; flag không thay evidence xử lý | NOT RUN |
| G11 | GR/IR mới sau maintenance | Liên kết original maintenance, đánh giá cancellation/lifecycle | NOT RUN |
| G12 | Invoice posted sau key date | Snapshot key date giữ nguyên, subsequent resolution ghi riêng | NOT RUN |
| G13 | Cleared sau key date | Historical open-at-key-date khác current open | NOT RUN |
| G14 | Return/reversal trong history | Net quantities và values phản ánh đúng chain/date | NOT RUN |
| G15 | Duplicate invoice | Correction chứng từ thừa trước khi ép residual về0 | NOT RUN |
| G16 | Reclassification rồi reversal | Không nhầm adjustment với business GR/IR resolution | NOT RUN |

Không ghi PASS chỉ vì màn hình không báo lỗi. Từng dòng cần evidence cho outcome cụ thể.

### 13.2. Kết luận test

| Result | Khi nào dùng |
|---|---|
| PASS | Input, calculations, document/status và evidence khớp expected hợp lệ |
| FAIL | Có sai khác được xác định và đủ evidence |
| INCONCLUSIVE | Thiếu basis/history/configuration hoặc khác scope chưa giải thích |
| BLOCKED TEST | Chưa chạy được do data/environment/authorization |
| NOT RUN | Chưa thực hiện |

Ví dụ G03 không được PASS nếu chỉ thấy net0 trong spreadsheet. Cần actual clearing evidence nếu test mục tiêu là FI clearing.

G06 không được PASS nếu maintenance post thành công nhưng vào sai PO item. Technical success của action không thay correctness của business scope.

### 13.3. Mẫu biên bản test

~~~text
Test ID:
System / edition / release:
Company code:
G/L account / ledger / currency type:
Key date / report mode:
PO / item / relevant receipt reference:
Configuration/process variant:
Baseline document list:
Net GR quantity:
Net IR quantity:
Actual GR/IR debit total:
Actual GR/IR credit total:
Signed balance:
Expected classification:
Expected action/outcome:
Observed source documents: NOT RUN
Observed accounting/clearing: NOT RUN
Residual after action: NOT RUN
Evidence:
Decision: NOT ASSESSED
~~~

Nếu một field không liên quan, ghi N/A kèm lý do ngắn. Nếu chưa biết, ghi chưa xác minh; không thay bằng0.

## 14. Bài tập thực hành độc lập

Mỗi bộ dưới đây là một tình huống mới, không cộng dồn với ca L340. Giải trước khi đọc phần tự đối chiếu.

### 14.1. Bộ A – Quantity gap, balance và quyết định theo expectation

Giả định chung:

- Company code học tập L450.
- VND, EA, price theo1 EA.
- Valuated GR, PO-based IV, không tax/cost/FX.
- Giá không đổi, actual GR/IR values bằng quantity×price.
- Chưa có maintenance hoặc reclassification.
- Mỗi dòng là một PO/item độc lập.

| Câu | Price | Net GR | Net IR | Follow-on expectation |
|---|---:|---:|---:|---|
| A1 | 75.000 | 64 EA | 50 EA | Còn chờ invoice14 EA |
| A2 | 120.000 | 30 EA | 36 EA | Còn chờ receipt6 EA |
| A3 | 40.000 | 100 EA | 97 EA | Đã xác nhận không còn GR/IR |
| A4 | 90.000 | 48 EA | 50 EA | Chưa rõ invoice có sai không |

Yêu cầu:

1. Tính quantity gap theo GR−IR.
2. Tính signed GR/IR balance theo debit−credit.
3. Xác định credit/debit.
4. Chọn next action có căn cứ.
5. Câu nào mới là candidate terminal maintenance, câu nào chưa đủ evidence?

Không giả định A4 đã được duyệt write-off chỉ vì amount nhỏ.

### 14.2. Bộ B – Invoice price difference không phải GR/IR residual

Dữ kiện:

- Material S.
- PO và standard price đều60.000 VND/EA.
- GR40 EA đã post credit GR/IR2.400.000.
- Invoice40 EA, net amount2.520.000.
- Accounting của IR: debit GR/IR2.400.000; debit price difference120.000; credit supplier2.520.000.
- Các FI GR/IR lines chưa có clearing evidence.
- Invoice có payment block; chưa có release evidence.

Yêu cầu:

1. Quantity gap và GR/IR balance là bao nhiêu?
2. Có residual120.000 trên GR/IR không?
3. Có thể ghi FI GR/IR items cleared chưa?
4. Có thể ghi supplier đã được pay chưa?
5. Tách action cho price block và action cho matched GR/IR lines.

### 14.3. Bộ C – Net0 che khoản chưa giải quyết

Hai PO items cùng company code/account/currency:

| PO/item | GR/IR balance |
|---|---:|
| PO-C1/10 | Credit450.000 |
| PO-C2/10 | Debit450.000 |

Cả hai chưa rõ root cause.

Yêu cầu:

- Tính gross credit, gross debit và net.
- Giải thích vì sao portfolio chưa thể closed.
- Có nên bỏ PO/item khỏi clearing criteria để hai khoản bù nhau?
- Cần evidence nào trước quyết định?

### 14.4. Bộ D – Key date và subsequent resolution

Key date31/10/2026:

- Ngày25/10: GR20 EA, credit GR/IR2.000.000.
- Ngày28/10: IR12 EA, debit GR/IR1.200.000.
- Supplier document cho8 EA có invoice date30/10.
- IR8 EA được SAP posted ngày04/11, debit GR/IR800.000.
- Các dòng được FI cleared ngày06/11.

Yêu cầu:

1. Số dư và quantity gap tại31/10?
2. Số dư sau posting04/11?
3. Current open report sau06/11 có thể khác open-at31/10 thế nào?
4. Invoice date30/10 có đủ để đưa IR8 EA vào FI tại31/10 không?
5. Ghi processing note với ba mốc key date, posting, clearing.

### 14.5. Bộ E – Net history và subsequent credit

Dữ kiện quantity:

- GR ban đầu90 EA.
- Return hợp lệ10 EA đã post trước key date.
- Invoice80 EA.
- Có subsequent credit giảm value160.000, total invoiced quantity vẫn80 EA theo dữ kiện.
- Chưa cung cấp actual accounting của subsequent credit.

Yêu cầu:

1. Net GR và net invoiced quantity?
2. Có được trừ tiếp quantity của subsequent credit để kết luận IR còn78 EA không?
3. Có đủ dữ kiện để tính actual GR/IR residual sau subsequent credit không?
4. Cần đọc thêm source nào?

Không tự lấy160.000 chia current price để tạo quantity credit.

### 14.6. Bộ F – Sign của account maintenance

Mỗi dòng là một ca độc lập đã được review, không còn follow-on; goods data đúng và không có correction pending.

Material S, account determination phù hợp:

| Câu | Residual trước maintenance |
|---|---:|
| F1 | Credit120.000 |
| F2 | Debit180.000 |

Yêu cầu:

1. GR/IR cần debit hay credit bao nhiêu để residual về0?
2. Price difference đối ứng chiều nào trong mô hình?
3. Có cần tạo supplier invoice mới hoặc sửa physical GR quantity không?
4. Nêu evidence sau maintenance.
5. Nếu sau đó xuất hiện invoice hợp lệ, bước đánh giá tiếp theo là gì?

### 14.7. Bộ G – Aging và phân công

Key date30/11:

- Khoản G1: credit8.000.000, oldest relevant posting15/11; invoice đang chờ AP kiểm.
- Khoản G2: debit100.000, oldest relevant posting từ kỳ cũ; work item mới được tạo hôm nay; chưa có owner.
- Khoản G3: goods GR/IR balanced, freight clearing credit300.000; freight invoice chưa có.
- Khoản G4: quantity/value matched, FI items open; last processing note đã lâu không cập nhật.

Yêu cầu:

- Nêu aging basis cần dùng và điều cần bổ sung.
- Có thể kết luận G2 là khoản “mới” do work item vừa tạo không?
- Owner/next action thích hợp cho từng khoản?
- Chỉ từ tuổi có được write-off G2 không?
- G4 cần receipt mới, invoice mới hay kiểm clearing?

### 14.8. Bộ H – Chọn bước xác minh tiếp theo

Giải thích ngắn:

- H1: PO item final invoice flag bật; credit GR/IR vẫn còn.
- H2: Current PO price nhân quantity gap cho0 nhưng FI residual60.000.
- H3: Supplier nói đã gửi invoice, SAP chỉ có parked document.
- H4: Goods report và G/L report khác nhau đúng bằng freight clearing amount.
- H5: Reclassification đã post cuối tháng; analyst muốn gán status “supplier invoice received”.
- H6: Maintenance completed trong tracker nhưng không có document number hoặc FI evidence.
- H7: Quantity khớp bằng EA, nhưng order price unit là KG.
- H8: Một account credit, account khác debit cùng amount cho cùng PO; analyst muốn coi đã cleared.

Với mỗi câu, chỉ nêu điều evidence cho phép và một bước kiểm tiếp theo.

## 15. Tự đối chiếu

### 15.1. Đáp án bộ A

| Câu | Quantity gap GR−IR | Signed balance | Direction | Next action |
|---|---:|---:|---|---|
| A1 | +14 EA | −1.050.000 | Credit | AP theo dõi invoice14 EA |
| A2 | −6 EA | +720.000 | Debit | Receiving theo dõi receipt6 EA |
| A3 | +3 EA | −120.000 | Credit | Candidate terminal processing sau review |
| A4 | −2 EA | +180.000 | Debit | Kiểm invoice/receipt/correction, chưa maintenance |

Tính A1:

~~~text
(50 − 64) × 75.000 = −1.050.000
~~~

Tính A2:

~~~text
(36 − 30) × 120.000 = +720.000
~~~

A1/A2 còn follow-on expected nên không đủ điều kiện kết luận terminal. A3 có basis để chuẩn bị proposal theo quyền, chưa đồng nghĩa đã post. A4 chưa rõ correctness của invoice; phải giải quyết câu hỏi đó trước.

### 15.2. Đáp án bộ B

Quantity gap40−40=0. GR/IR debit2.400.000 bằng credit2.400.000, nên balance0 trong scope.

120.000 được dữ kiện cho là price difference line, không phải GR/IR residual. Supplier net amount lớn hơn GR/IR clearing amount vì có dòng đối ứng khác.

FI clearing chưa được chứng minh. Cần proposal/run log và clearing document/date theo chức năng thực tế.

Payment chưa được chứng minh. Price blocking reason và release process cần theo dõi riêng với GR/IR matched-line clearing.

Không post thêm120.000 vào GR/IR chỉ vì invoice cao hơn PO.

### 15.3. Đáp án bộ C

~~~text
Gross credit = 450.000
Gross debit  = 450.000
Net          = 0
~~~

Vẫn có hai khoản khác bản chất cần điều tra. Không dùng net0 để kết luận cả hai đã resolved.

Cần PO history, GR/IR source documents, actual FI lines, grouping/reference và xác nhận nguyên nhân của từng PO item. Không bỏ khóa PO/item chỉ để tạo clearing kết quả mong muốn.

### 15.4. Đáp án bộ D

Tại31/10:

~~~text
Net GR20 − Net IR12 = 8 EA
Balance = 1.200.000 − 2.000.000 = −800.000
~~~

Sau posting04/11:

~~~text
IR total = 12 + 8 = 20 EA
GR/IR balance = 0
~~~

Sau clearing06/11, current open report có thể không còn các dòng đã cleared. Historical open-at31/10 vẫn phải phản ánh scope tại31/10.

Invoice date30/10 chưa đủ chứng minh FI debit đã tồn tại tại31/10. Dữ kiện xác định posting04/11.

Processing note mẫu:

~~~text
Credit800.000 tại31/10 do IR còn thiếu8 EA.
IR8 EA đã posted04/11, số dư hiện tại theo nhóm đã về0.
FI clearing thực hiện06/11 theo evidence tương ứng.
Snapshot31/10 giữ nguyên và gắn subsequent resolution riêng.
~~~

Không ghi “balance31/10 đã về0 ngày06/11”. Ngày chốt và ngày xử lý là hai mốc khác nhau.

### 15.5. Đáp án bộ E

~~~text
Net GR = 90 − 10 = 80 EA
Net IR = 80 EA
Quantity gap = 0
~~~

Không trừ quantity cho subsequent credit trong dữ kiện đã cho. Đây là value adjustment giữ total invoiced quantity80.

Chưa đủ dữ kiện tính actual GR/IR residual. Phải đọc accounting của subsequent credit, delivered quantity liên quan, stock/price-difference/consumption hoặc GR/IR offset thực tế và toàn history.

Không suy160.000 luôn credit GR/IR, cũng không suy nó không bao giờ tác động GR/IR.

### 15.6. Đáp án bộ F

| Câu | Posting GR/IR để về0 | Offset trong mô hình S |
|---|---|---|
| F1 | Debit120.000 | Credit price difference120.000 |
| F2 | Credit180.000 | Debit price difference180.000 |

Không tạo supplier invoice mới hoặc sửa physical receipt quantity chỉ để làm hai quantity bằng nhau trong worksheet.

Evidence gồm maintenance document, PO history, actual FI entry/offset, residual và FI clearing status được kiểm riêng.

Nếu phát sinh invoice hợp lệ sau đó, xem liên kết với maintenance, đánh giá display/cancel theo lifecycle và đối chiếu lại. Không giữ nguyên tracker “closed” mà bỏ qua chứng từ mới.

### 15.7. Đáp án bộ G

G1 có amount lớn dù mới phát sinh; AP cần kiểm invoice status, expected date và follow-up. Tuổi tính từ mốc đã chọn, không chỉ từ ngày analyst mở báo cáo.

G2 không trở thành khoản mới do work item vừa tạo. Cần actual oldest relevant date, root cause và owner; tuổi lâu chưa đủ để write-off.

G3 cần AP/phụ trách freight và planned-cost evidence, không cần post thêm goods receipt để cân freight account.

G4 cần FI kiểm matching/grouping/run log và clearing status. Nếu dữ liệu thật đã match, không tạo thêm business document chỉ vì FI còn open.

Không có một priority duy nhất suy ra từ dữ liệu này; cần policy về amount, age và business impact.

### 15.8. Đáp án bộ H

| Câu | Điều cần kiểm tiếp |
|---|---|
| H1 | Process variant, actual residual và follow-on expectation; flag chưa chứng minh đã xử lý |
| H2 | Historical price/basis, full journal lines, account/currency scope |
| H3 | Parked/posted status và FI document; không cộng parked amount vào posted IR nếu chưa có posting |
| H4 | Xác nhận goods/delivery-cost scope của hai reports trước kết luận lỗi |
| H5 | Giữ reclassification status riêng; chưa có invoice evidence |
| H6 | Tìm maintenance/FI evidence; tracker label chưa đủ xác nhận completed |
| H7 | Chuẩn hóa order-price quantity/UoM conversion và đọc actual values |
| H8 | Kiểm account determination/correction và clearing eligibility; số tiền bù nhau giữa account chưa chứng minh cleared |

Mỗi bước nhằm giải quyết một điểm chưa biết. Khi evidence chưa đủ, ghi suspected root cause hoặc unresolved; không ghi confirmed vì một giả thuyết có vẻ hợp lý.

## 16. Những sai lầm thường gặp và cách kiểm ngắn

| Sai lầm | Cách kiểm |
|---|---|
| Net tài khoản0 nên mọi PO đã xong | Xem gross debit/credit và từng PO item |
| Quantity match nên không còn vấn đề | Đọc actual GR/IR amounts và FI status |
| Invoice gross trừ GR value là residual | Tách tax, price difference, costs và actual GR/IR lines |
| Value0 nghĩa FI cleared | Tìm clearing document/date |
| Payment block làm IR chưa ghi nhận | Kiểm posted MM/FI document |
| Current open report là snapshot cuối tháng | Dùng đúng key-date/clearing-date logic |
| Final flag tự xử lý chênh lệch | Đọc process và maintenance evidence |
| Khoản cũ thì chạy MR11 | Xác nhận no further GR/IR và root cause trước |
| Maintenance sửa physical receipt | Giữ quantity history gốc và maintenance record riêng |
| Reclassification là root-cause resolution | Tiếp tục theo dõi business residual và subsequent event |
| Subsequent credit luôn giảm quantity | Đọc document category và PO history semantics |
| Bù chéo PO/account để dọn report | Giữ grouping/reference và giải thích từng khoản |

## 17. Cách trình bày một kết luận Functional có thể review

Một kết luận tốt nối được dữ liệu, nguyên nhân và hành động:

~~~text
Tại key date…, PO…/item… có net GR…, net IR…
Actual GR/IR debit… và credit… tạo residual… currency…
Đã kiểm source documents… và các điều kiện…
Root cause hiện là confirmed/suspected…
Còn kỳ vọng… / không còn kỳ vọng… theo evidence…
Next action… do owner… theo dõi, review ngày…
Sau xử lý cần đọc lại balance, document và clearing status…
Observed hiện tại…; các bước chưa chạy được ghi rõ…
~~~

Với ca chính, không thể dùng một kết luận chung “MR11 toàn bộ để đóng tháng”. A/B còn chờ chứng từ, C cần kiểm clearing, D/E là terminal candidates theo assumptions, F còn thiếu nguyên nhân.

Kết quả của việc theo dõi GR/IR là mỗi khoản có lời giải thích và hướng xử lý kiểm chứng được. Số dư, quantity, trạng thái chứng từ và trạng thái công việc phải nhất quán với evidence tại đúng thời điểm.
