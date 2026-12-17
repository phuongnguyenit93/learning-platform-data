# Phân tích công nợ theo ngày đến hạn, trạng thái và đối tác

Một bảng công nợ hữu ích phải trả lời được ba câu hỏi: **đến khi nào phải trả, khoản nào đang ở trạng thái gì và nghĩa vụ thuộc đối tác nào**. Tổng số dư của supplier chỉ là điểm bắt đầu.

Hóa đơn còn mở 60 triệu có thể đã được trả một phần 20 triệu. Một khoản quá hạn có thể bị payment block vì chênh lệch hàng hóa. Một supplier có số dư nhỏ vẫn có thể có hóa đơn rất cũ và payment chưa ghép. Nếu chỉ xếp hạng theo tổng nợ, người vận hành dễ bỏ qua các trường hợp này.

Bài học hướng dẫn xây dựng một ảnh chụp công nợ tại ngày chốt, phân tích tuổi nợ và trạng thái, khoanh theo đối tác, rồi kiểm chứng bằng chứng từ và sổ cái. Các ca sử dụng dữ kiện giả định, không phải cấu hình hay ngưỡng mặc định SAP.

Sau khi học, bạn có thể:

- Chọn đúng ngày chốt, loại tiền và phạm vi khoản mục.
- Tính ngày quá hạn từ net due date và phân nhóm không trùng.
- Tách số dư ròng, tổng hóa đơn và phần đã được thanh toán/giảm nợ.
- Phân tích khoản mở, cleared, blocked, on-account và khoản chưa ghi.
- Xác định đối tác cần ưu tiên xử lý mà không bù tùy tiện giữa supplier.
- Đối chiếu tổng phân tích với AP/G/L và tạo danh sách hành động có bằng chứng.

## 1. Xác định câu hỏi trước khi mở báo cáo

| Câu hỏi | Chỉ tiêu cần dùng | Điều cần tránh |
|---|---|---|
| Tổng AP tại cuối tháng là bao nhiêu? | Số dư/khoản mở ròng tại ngày chốt | Chỉ cộng hóa đơn Có, bỏ payment Nợ |
| Có bao nhiêu nghĩa vụ quá hạn? | Số tiền thuộc tập quá hạn với quy tắc gross/net rõ | Gọi mọi khoản mở là quá hạn |
| Khoản nào cần trả trong tuần tới? | Nghĩa vụ đến hạn trong cửa sổ và điều kiện xử lý | Dùng tổng AP như lệnh chi |
| Vì sao quá hạn chưa được trả? | Trạng thái block, payment, xác minh nguồn và ngoại lệ | Tự bỏ block hoặc đổi ngày cho hết quá hạn |
| Supplier nào cần ưu tiên? | Tuổi nợ, giá trị, trạng thái và bối cảnh đối tác | Chỉ nhìn top tổng nợ |
| Payment chưa ghép nằm ở đâu? | Khoản Nợ mở và liên kết invoice | Trừ payment vào hóa đơn tùy ý |

Các ứng dụng AP phục vụ những mục tiêu khác nhau: aging, overdue, future payables, open payments và cash discount. Đừng dùng một KPI tổng hợp thay cho tất cả các phép phân tích này. [SAP Help: Reporting and Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/9f889d58dc1f4b6b8d3e479a44539cd3.html).

Cũng không suy từ số tiền “due invoices free for payment” rằng ngân hàng đã sẵn sàng trả đúng số đó. Payment proposal, tài khoản ngân hàng, phương thức, phê duyệt và các điều kiện khác còn cần được kiểm tra theo quy trình.

## 2. Chốt phạm vi và lưu ảnh chụp dữ liệu

### 2.1. Phiếu tham số bắt buộc

```text
Hệ thống / release / thời điểm trích xuất:
Company code:
Key date:
Supplier hoặc tập supplier:
Normal items / special G/L / noted items:
Posted / parked / các trạng thái nguồn:
Open tại key date / hiện tại / cleared:
Ledger hoặc phạm vi kế toán tương thích:
Loại tiền / display currency / đơn vị:
Net due date hay cơ sở tuổi nợ khác:
Khoảng aging:
Cách xử lý payment/credit memo:
Bộ lọc, top N, quyền và giới hạn xuất:
```

Ngày chốt và ngày chạy báo cáo khác nhau. Một báo cáo chạy ngày 10/10 cho key date 30/09 phải tái hiện đúng các khoản còn mở ở 30/09 theo khả năng và tham số của nguồn được dùng.

Manage Supplier Line Items cho phép chọn company code, trạng thái, open on key date và loại khoản mục trong quy trình SAP mô tả. Những lựa chọn này quyết định tập số chứ không chỉ đổi cách trình bày. [SAP Help: View Supplier Line Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-at/view-supplier-line-items?locale=en-US&state=PRODUCTION&version=2608).

### 2.2. Khoản clear sau ngày chốt vẫn có thể thuộc số lịch sử

Invoice ghi 01/09, còn mở tại 30/09 và clear 05/10:

- Thuộc số mở tại 30/09.
- Không còn thuộc currently open sau ngày 05/10.
- Không được bỏ khỏi báo cáo tháng 09 chỉ vì trạng thái hiện tại đã cleared.

Khi dùng một báo cáo không tái hiện lịch sử theo cùng cách, cần đọc hướng dẫn của chính báo cáo và đối chiếu bằng line items. Không áp tên checkbox của một báo cáo địa phương cho mọi ứng dụng có chữ Aging.

Đặc biệt, payment block có thể được thay sau ngày chốt. Một báo cáo số tiền mở lịch sử nhưng đang hiển thị thuộc tính block hiện tại chưa chắc là ảnh chụp trạng thái lịch sử đầy đủ. Nếu cần phân tích “bị block tại 30/09”, phải có dữ liệu snapshot hoặc lịch sử thay đổi chứng minh điều đó.

### 2.3. Currency và company code phải nhất quán

Không cộng 100 USD với 100 VND rồi gọi tổng 200. Chọn một loại tiền báo cáo có quy tắc quy đổi được xác định, hoặc tách theo transaction currency.

Nếu so AP với G/L, dùng cùng company code, ngày/kỳ, loại tiền và phạm vi ledger tương thích. Không tự cho rằng một báo cáo supplier không có trường ledger đại diện tổng mọi ledger.

Khi gộp nhiều company code, giữ định danh từng đơn vị và loại tiền. Hai company code cùng dùng một supplier không có nghĩa các khoản tự được bù hay trả chung theo mọi quy trình.

## 3. Tính tuổi nợ từ ngày đến hạn

### 3.1. Không lấy ngày hóa đơn thay net due date

Net due date phụ thuộc điều kiện thanh toán và baseline date của khoản mục. Baseline không mặc nhiên bằng posting date hoặc ngày trên hóa đơn. Các mốc chiết khấu cũng khác ngày net due.

Ví dụ giả định:

```text
Document date: 01/09
Posting date: 03/09
Baseline đã xác nhận: 01/09
Net 30 ngày → net due 01/10
```

Tại 30/09, hóa đơn này chưa quá hạn theo quy tắc ngày đơn giản của ca. Gọi nó “quá hạn 29 ngày” vì đã qua 29 ngày từ document date là dùng sai chỉ tiêu.

Payment term có thể đến từ tuyến FI hoặc dữ liệu mua hàng/PO và được lưu trên khoản mục. Vì vậy, phân tích phải đọc term/baseline/due thực tế thay vì chỉ tra master hiện tại. [SAP Learning: Configuring Payment Terms and Cash Discounts](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts).

Nếu due date bất thường, truy nguồn và thay đổi phù hợp trước khi sửa. Đổi due date chỉ để giảm tuổi nợ báo cáo sẽ che nguyên nhân và làm sai kế hoạch trả.

### 3.2. Định nghĩa bucket không chồng lấn

Trong ca học này, dùng:

```text
d = key date − net due date, tính theo ngày lịch

d < 0: chưa đến hạn
d = 0: đến hạn hôm nay
1 ≤ d ≤ 30: quá hạn 1–30
31 ≤ d ≤ 60: quá hạn 31–60
61 ≤ d ≤ 90: quá hạn 61–90
d ≥ 91: quá hạn trên 90
```

Đây là quy ước của bài; ứng dụng có thể có cấu trúc kỳ và nhãn khác. Khi đối chiếu, kiểm tra biên 0, 1, 30, 31, 60, 61, 90 và 91 để tránh một khoản rơi vào hai nhóm hoặc không nhóm nào.

“Due today” được tách khỏi quá hạn trong ca. Nếu một KPI gom due today cùng nhóm khác, cần lập cầu nối trước khi so.

Không mặc định mọi nhóm “30 ngày” của future payables có nghĩa quá hạn 30 ngày. Một biểu đồ tương lai và một biểu đồ quá hạn dùng hai hướng thời gian khác nhau.

### 3.3. Gross invoice aging và số dư ròng là hai thước đo

Có invoice Có 60 và partial payment Nợ 20 cùng mở:

- Tổng giá trị invoice mở: 60.
- Số dư ròng: Có 40.
- Phần còn nợ gắn với invoice, khi đã xác nhận quan hệ: 40.

Payment không tự biến thành một hóa đơn âm có cùng ngày đến hạn. Khi lập bảng aging ròng, phải xác định quy tắc gán các khoản giảm nợ. Không phân bổ tùy ý payment chưa ghép vào bucket cũ nhất chỉ để tổng đẹp hơn.

Tài liệu SAP mô tả partial payment giữ invoice và payment ở trạng thái mở; cơ chế này cũng áp dụng trong AP theo quy trình phù hợp. [SAP Help: Payment Differences — Partial Payment](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/ecb2c7e53e3940e6978a588e434091cb.html?locale=pt-br).

Nếu báo cáo chuẩn xử lý các khoản Nợ theo quy tắc khác bảng phân tích nội bộ, ghi rõ khác biệt và đối chiếu tổng. Không tuyên bố mọi màn hình SAP phải có đúng từng bucket theo phương pháp tự xây.

## 4. Phân tích trạng thái như những chiều giao nhau

### 4.1. Trạng thái không phải một cột duy nhất

Một khoản có thể đồng thời:

```text
Đã ghi + còn mở + quá hạn 46 ngày + bị block thanh toán
```

Khoản đó vẫn là nghĩa vụ được ghi nhận; block không xóa số dư hoặc dừng đồng hồ quá hạn. Mục tiêu tiếp theo là xử lý lý do block đúng quy trình.

| Chiều trạng thái | Giá trị minh họa | Câu hỏi nghiệp vụ |
|---|---|---|
| Ghi sổ | Posted, parked/draft theo đối tượng | Đã có tác động AP/G/L chưa? |
| Clearing | Open, cleared | Khoản đã được tất toán kế toán chưa? |
| Thời hạn | Future, due today, overdue | Tình trạng theo net due date là gì? |
| Block | Không block, item block, supplier block | Có điều kiện nào đang ngăn xử lý trả? |
| Payment | Chưa có, đang xử lý, đã ghi, open payment | Tiền và khoản mục đã đi đến bước nào? |
| Xác minh | Đã khớp, chờ credit memo, tranh chấp… | Cần ai làm rõ trước hành động? |

Không cộng các tổng “overdue” và “blocked” thành tổng ngoại lệ nếu có khoản nằm ở cả hai. Đây là tập giao nhau. Hãy dùng bảng chéo để biết số không trùng.

### 4.2. Block ở supplier và block ở khoản mục

Manage Payment Blocks hỗ trợ theo dõi và xử lý block ở cấp supplier hoặc invoice/open item. Cần đọc cả lý do và phạm vi; không chỉ nhìn cột item block trống rồi kết luận supplier không có hạn chế. [SAP Help: Manage Payment Blocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fb5d2d65546b434e967c5f1193854380.html?locale=en-US&q=manage+supplier+line+items).

Ngược lại, thấy blocked amount không có nghĩa được bỏ qua khi báo cáo AP. Nó giúp tạo nhóm công việc: chênh giá/lượng, chờ phê duyệt, thông tin cần xác minh hoặc lý do khác được cấu hình.

Không tháo block chỉ để KPI overdue giảm. Sau khi giải quyết nguyên nhân và đủ thẩm quyền, thay trạng thái theo quy trình rồi kiểm tra lại tác động.

### 4.3. Khoản chưa ghi và noted item phải tách riêng

Parked/draft invoice có thể cần theo dõi vì ảnh hưởng pipeline và kế hoạch, nhưng không tự được cộng như AP đã ghi. Down payment request/noted item cũng khác khoản ứng trước thực tế.

Nếu mục tiêu là số dư sổ cái, chọn tập đã ghi tương ứng. Nếu mục tiêu là dự kiến nhu cầu tiền, có thể trình bày thêm pipeline nhưng phải gắn nhãn và tránh cộng trùng khi invoice được post.

Một residual đã ghi là open item mới có điều kiện và liên kết riêng; nó khác khoản pending/draft chưa có tác động. Đọc dữ liệu thực tế để phân loại.

## 5. Phân tích theo đối tác với khóa và mẫu số đúng

### 5.1. Dùng supplier ID cùng company code

Tên đối tác có thể giống hoặc khác cách viết. Phân tích nên giữ supplier ID, company code và thông tin nhóm phù hợp. Khi hóa đơn có invoicing party khác supplier đặt hàng, công nợ cần được đối chiếu theo đối tượng thực tế của dòng AP.

Có thể nhóm supplier theo tiêu chí kinh doanh như trọng yếu vận hành, nội bộ, nội địa/nước ngoài hoặc nhóm ngành nếu có dữ liệu đã được xác nhận. Không suy một supplier “ít rủi ro” chỉ vì số tiền nhỏ hoặc không nằm top tổng nợ.

Các chiều tổ chức như profit center hoặc segment hữu ích khi có dữ liệu và thiết kế báo cáo phù hợp. Không tự gán một supplier duy nhất vào một profit center nếu các hóa đơn của họ phục vụ nhiều đơn vị.

### 5.2. Tránh bù trừ tùy tiện giữa đối tác

Supplier A Có 100, supplier B Nợ 20 thì AP ròng toàn tập là Có 80. Nhưng nghĩa vụ A vẫn 100 trước khi xem các điều kiện của riêng A. Số Nợ B không tự cấp quyền trả ít hơn cho A.

Trình bày ít nhất:

```text
Tổng supplier có số dư Có
Tổng supplier có số dư Nợ
Số dư ròng toàn tập
```

Nếu mục tiêu đo tập trung công nợ phải trả, chọn mẫu số rõ. Dùng tổng số dư Có của supplier khác với số dư ròng sau supplier có Nợ; cả hai có thể là chỉ tiêu hợp lệ nhưng trả lời câu hỏi khác.

### 5.3. Top N là góc nhìn, không phải toàn bộ tập

Aging Report for Accounts Payable (F4401) có phân tích theo khoảng tuổi và supplier; tài liệu SAP mô tả chế độ mặc định top suppliers, các lựa chọn đổi số lượng và giới hạn drill của bảng. Khi lấy tổng đầy đủ hoặc xuất dữ liệu, cần kiểm tra những giới hạn hiển thị này. [SAP Help: Aging Report for Accounts Payable](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fc4a548fca2b4a0998985e1411317431.html).

Không cộng 10 hàng đang nhìn rồi so với toàn bộ tài khoản AP nếu còn các supplier ngoài top 10. Giữ một dòng “còn lại” hoặc xuất đủ tập phù hợp.

Tương tự, một tài khoản supplier có thể có nhiều loại tiền. Không đưa hai số dư khác loại tiền vào cùng thứ hạng giá trị mà chưa thống nhất phương pháp quy đổi.

## 6. Ca thực hành: snapshot công nợ tại 30/09/2026

### 6.1. Phạm vi và giả định

Mọi mã và số trong ca là giả định học tập. Đơn vị các bảng là **triệu VND**.

```text
Company code: C100
Ledger G/L đối chiếu: 0L
Key date: 30/09/2026
Loại tiền: company code currency, VND
Phạm vi: AP thường đã ghi, mở tại key date
Supplier: S_A, S_B, S_C, S_D, S_E
Reconciliation account: R_AP cho toàn tập
```

Không thuế, FX, discount, withholding tax, special G/L, đánh giá lại, reclassification, số dư ngoài bảng hoặc bút toán khác. Nguồn supplier của ca có phạm vi tương thích với ledger 0L. Mọi invoice được post không muộn hơn 30/09.

Trạng thái block được xác nhận đúng tại ngày chốt. Không có supplier-level block trong ca. Các khoản không có block vẫn cần các kiểm tra khác nếu đưa vào payment run thực tế.

### 6.2. Dữ liệu invoice và khoản giảm nợ

| ID | Supplier | Loại/chiều | Giá trị | Net due date | Tình trạng tại 30/09 |
|---|---|---|---:|---|---|
| I1 | S_A | Invoice Có | 60 | 31/08/2026 | Open, không block |
| P1 | S_A | Partial payment Nợ | 20 | Không dùng như due date invoice | Open, liên kết và xác nhận dành cho I1 |
| I2 | S_A | Invoice Có | 30 | 15/10/2026 | Open, không block |
| I3 | S_B | Invoice Có | 50 | 15/08/2026 | Open, block do ngoại lệ đã ghi nhận |
| C3 | S_B | Credit memo Nợ | 5 | Được xác nhận giảm I3 | Open, chưa clear với I3 |
| I4 | S_B | Invoice Có | 20 | 30/09/2026 | Open, không block |
| I5 | S_C | Invoice Có | 25 | 15/07/2026 | Open tại key date; sẽ clear 05/10 |
| P_C | S_C | Payment on-account Nợ | 10 | Chưa phân bổ | Open, chưa đủ bằng chứng gắn vào I5 |
| I6 | S_D | Invoice Có | 15 | 15/06/2026 | Open, không block |
| I7 | S_D | Invoice Có | 10 | 05/10/2026 | Open, không block |
| P_E | S_E | Payment on-account Nợ | 8 | Chưa phân bổ | Open, không có invoice trong tập |

P1 là partial payment thông thường: I1 vẫn mở 60, P1 mở Nợ 20. C3 chưa được clear nhưng quan hệ giảm I3 đã được xác nhận về nghiệp vụ. Đối với bảng phân tích phần còn nợ theo invoice, ca cho phép giảm I1 bởi P1 và I3 bởi C3.

P_C và P_E chỉ được tính vào số dư supplier và AP ròng; chưa gán chúng vào một bucket invoice cụ thể. Không coi P_C tự giảm I5 chỉ vì cùng S_C.

Có thêm hai đối tượng **ngoài phạm vi AP đã ghi**:

| ID | Giá trị | Trạng thái |
|---|---:|---|
| D1 | 12 | Invoice draft/parked chưa post theo dữ kiện ca |
| N1 | 7 | Payment request dạng noted item, chưa có tiền thực tế |

Hai giá trị này được theo dõi như pipeline/ngoại lệ riêng, không cộng vào AP ròng hoặc R_AP của ca.

### 6.3. Đề bài

Tính và giải thích:

1. Số ngày quá hạn và bucket của từng invoice.
2. Tổng gross invoice theo aging.
3. Phần nghĩa vụ còn nợ đã gắn invoice sau P1/C3.
4. Tổng Nợ chưa phân bổ và AP ròng.
5. Công nợ ròng theo supplier; tổng supplier Có và supplier Nợ.
6. Số quá hạn có block/không block và số đến hạn hôm nay.
7. Phạm vi ứng viên xem xét trả từ quá hạn đến 07/10, chưa tính các điều kiện payment run khác.
8. Tỷ lệ tập trung của S_A và S_A + S_B với mẫu số là tổng supplier có số dư Có.
9. Khác biệt nếu sau 05/10 dùng currently open thay key date 30/09.
10. Những ngoại lệ cần xử lý trước khi dùng bảng làm kế hoạch chi.

## 7. Tự đối chiếu ca: ngày đến hạn và số tiền

### 7.1. Aging gross của invoice

Áp dụng d = 30/09 − net due date:

| Invoice | d | Bucket | Gross invoice |
|---|---:|---|---:|
| I1 | 30 | Quá hạn 1–30 | 60 |
| I2 | −15 | Chưa đến hạn | 30 |
| I3 | 46 | Quá hạn 31–60 | 50 |
| I4 | 0 | Đến hạn hôm nay | 20 |
| I5 | 77 | Quá hạn 61–90 | 25 |
| I6 | 107 | Quá hạn trên 90 | 15 |
| I7 | −5 | Chưa đến hạn | 10 |

Tổng gross invoice:

```text
60 + 30 + 50 + 20 + 25 + 15 + 10 = 210 triệu
```

| Bucket | Gross invoice |
|---|---:|
| Chưa đến hạn | 40 |
| Đến hạn hôm nay | 20 |
| Quá hạn 1–30 | 60 |
| Quá hạn 31–60 | 50 |
| Quá hạn 61–90 | 25 |
| Quá hạn trên 90 | 15 |
| Tổng | 210 |

Quá hạn gross là 60 + 50 + 25 + 15 = 150 triệu. Đây là tổng các invoice mở trước khi giảm bởi những khoản Nợ liên quan, không phải toàn bộ tiền còn cần trả.

### 7.2. Phần còn nợ đã gắn invoice

Theo bằng chứng ca:

```text
I1 còn = 60 − P1 20 = 40
I3 còn = 50 − C3 5 = 45
Các invoice khác chưa có giảm nợ được gắn
```

| Bucket | Gross invoice | Giảm đã gắn | Phần còn nợ theo invoice |
|---|---:|---:|---:|
| Chưa đến hạn | 40 | 0 | 40 |
| Đến hạn hôm nay | 20 | 0 | 20 |
| Quá hạn 1–30 | 60 | 20 | 40 |
| Quá hạn 31–60 | 50 | 5 | 45 |
| Quá hạn 61–90 | 25 | 0 | 25 |
| Quá hạn trên 90 | 15 | 0 | 15 |
| Tổng | 210 | 25 | 185 |

Quá hạn theo phần còn nợ đã gắn invoice là:

```text
40 + 45 + 25 + 15 = 125 triệu
```

Cấu trúc khoản mục thực tế vẫn gồm invoice và các dòng Nợ mở; bảng này là cách phân tích nghiệp vụ đã quy định, không phải nói SAP đã tự giảm dòng I1 từ 60 xuống 40 hoặc đã clear I3.

### 7.3. Cầu nối về AP ròng

| Thành phần | Giá trị |
|---|---:|
| Gross invoice Có | 210 |
| Partial payment đã gắn I1 | −20 |
| Credit memo đã gắn I3 | −5 |
| Payment on-account P_C chưa phân bổ | −10 |
| Payment on-account P_E chưa phân bổ | −8 |
| AP ròng tại key date | 167 |

Tổng mở Có 210, tổng mở Nợ 43, ròng Có 167. D1 12 và N1 7 không thuộc số đã ghi theo giả định nên không có trong phép cộng.

Không lấy 167 trừ thêm P1/C3 lần nữa: chúng đã nằm trong tổng Nợ 43. Cũng không phân bổ cả 18 payment on-account vào bucket trên 90 để tự làm giảm khoản cũ nhất khi chưa có bằng chứng.

Nếu báo cáo chuẩn đưa payment/credit memo vào các bucket theo quy tắc khác, tổng sau chuẩn hóa phạm vi phải có cầu nối về 167. Phương pháp trong bảng giúp người đọc nhìn được những khoản đã xác định quan hệ và những khoản còn cần làm rõ.

### 7.4. Công nợ theo supplier

| Supplier | Invoice Có | Khoản Nợ mở | Số dư ròng | Ghi chú |
|---|---:|---:|---:|---|
| S_A | 90 | 20 | Có 70 | I1 đã có partial; I2 chưa đến hạn |
| S_B | 70 | 5 | Có 65 | I3 còn block; I4 đến hạn hôm nay |
| S_C | 25 | 10 | Có 15 | Payment 10 chưa phân bổ; I5 25 cần theo dõi riêng |
| S_D | 25 | 0 | Có 25 | Có 15 quá hạn lâu và 10 sắp đến hạn |
| S_E | 0 | 8 | Nợ 8 | Payment chưa ghép, không có invoice trong tập |

```text
Tổng supplier có số dư Có = 70 + 65 + 15 + 25 = 175
Tổng supplier có số dư Nợ = 8
AP ròng = Có 175 − Nợ 8 = Có 167
```

S_C ròng Có 15 không đủ để khẳng định I5 chỉ cần trả 15. Cần xác nhận P_C có thực sự dành cho I5, trạng thái tiền và sự chấp thuận ghép. Cho đến lúc đó, giữ I5 25 cùng ngoại lệ payment 10.

S_E Nợ 8 không được dùng để giảm số phải trả S_A. Nó cần một công việc riêng: xác định tài liệu nguồn, khả năng ghép, hoàn tiền hoặc hướng xử lý đúng nghiệp vụ.

## 8. Tự đối chiếu ca: trạng thái và ưu tiên hành động

### 8.1. Bảng chéo tránh đếm hai lần

Dùng **phần còn nợ đã gắn invoice 185**:

| Tình trạng thời hạn | Không block | Block | Tổng |
|---|---:|---:|---:|
| Chưa đến hạn | 40 | 0 | 40 |
| Đến hạn hôm nay | 20 | 0 | 20 |
| Quá hạn | 80 | 45 | 125 |
| Tổng | 140 | 45 | 185 |

I3 sau credit memo còn 45, đồng thời quá hạn và block. Không cộng “quá hạn 125 + block 45” thành ngoại lệ 170; block 45 đã nằm trong quá hạn 125.

Quá hạn không block 80 gồm I1 còn 40, I5 25 và I6 15. Hành động không giống nhau:

| Đối tượng | Việc cần làm rõ |
|---|---|
| I1/P1 | Đọc liên kết và tránh trả lại phần 20 đã thanh toán |
| I3/C3 | Xử lý nguyên nhân block và credit memo theo quy trình |
| I5/P_C | Xác minh payment 10 chưa phân bổ trước quyết định tiền mới |
| I6 | Điều tra nguyên nhân khoản quá hạn 107 ngày chưa trả |
| I4 | Đến hạn hôm nay; kiểm tra điều kiện đưa vào kế hoạch |
| I7 | Đến hạn 05/10; thuộc cửa sổ tuần tới |
| P_E | Ngoại lệ debit supplier, không xóa khỏi danh sách chỉ vì không có invoice |

### 8.2. Ứng viên phân tích không phải số tiền được phép chi

Theo ngày, các nghĩa vụ không block từ quá hạn đến hết 07/10 gồm:

```text
Quá hạn không block: 80
Đến hạn hôm nay: 20
I7 đến hạn 05/10: 10
Tổng ứng viên theo điều kiện ngày/block của ca: 110 triệu
```

I2 đến hạn 15/10 nằm ngoài cửa sổ. I3 bị block nên thuộc nhóm cần xử lý nguyên nhân, không tự đưa vào trả.

Số 110 chưa là lệnh chi. Với I5, còn phải xác minh P_C 10; ngoài ra cần kiểm tra payment đang xử lý, phê duyệt, ngân hàng và các điều kiện thực tế khác. Nếu P_C được xác nhận áp dụng đúng I5 thì phần tiền mới của nhóm có thể thay đổi; phải cập nhật bằng chứng và bảng cầu nối trước khi thực hiện.

Không lấy 110 trừ luôn 18 payment chưa phân bổ của cả S_C/S_E. Đó là cách bù thiếu căn cứ theo đối tác và nghiệp vụ.

### 8.3. Tập trung công nợ với mẫu số xác định

Mẫu số được chọn là **175 triệu tổng supplier có số dư Có**, không phải AP ròng 167:

```text
S_A: 70 / 175 = 40%
S_A + S_B: (70 + 65) / 175 = 77,14%
```

S_A và S_B chiếm tỷ trọng lớn trong tập Có, nhưng S_D có I6 quá hạn 107 ngày cần hành động riêng. Một supplier không nằm top hai vẫn có thể là ngoại lệ quan trọng.

Nếu dùng mẫu số khác như tổng invoice gross 210, kết quả phần trăm sẽ khác. Luôn đặt tên chỉ tiêu cùng mẫu số thay vì ghi một tỷ lệ “tập trung AP” không thể tái hiện.

### 8.4. Sau ngày 05/10 không thay lịch sử tháng 09

I5 đã được clear ngày 05/10 theo dữ kiện. Báo cáo currently open sau đó có thể loại invoice 25 này, trong khi báo cáo open tại 30/09 vẫn cần bao gồm nó.

Không tự suy số AP hiện tại bằng 167 − 25 nếu chưa có dữ liệu chi tiết về payment hoặc chứng từ clearing mới và cách xử lý P_C. Đề chỉ cho trạng thái I5 sẽ clear, không cung cấp đủ mọi phát sinh sau ngày chốt để tính toàn bộ snapshot hiện tại.

Đây là giới hạn quan trọng: biết một khoản đã clear chưa đủ suy tất cả biến động tiền, residual hoặc tài khoản trong kỳ sau.

## 9. Từ bảng phân tích đến danh sách hành động

### 9.1. Dùng hai luồng công việc song song

**Luồng thanh toán:** khoản đến hạn, quan hệ invoice/payment đã rõ và các điều kiện trả được xác nhận.

**Luồng ngoại lệ:** block, payment chưa ghép, debit balance, due date bất thường, tranh chấp hoặc tài liệu chưa post.

Không phải mọi khoản quá hạn cần hành động “trả ngay”. Có khoản cần làm rõ để biết số tiền mới; có khoản cần sửa dữ liệu hoặc xử lý chênh lệch mua hàng. Mục tiêu là đưa từng khoản đến đúng bước tiếp theo.

Một danh sách công việc nên ghi:

| Trường | Nội dung |
|---|---|
| Supplier/company code | Đối tượng chịu công nợ |
| Document/fiscal year/item | Khoản cần xử lý |
| Key date và thời điểm lấy trạng thái | Phạm vi của nhận định |
| Due date, ngày quá hạn | Cơ sở ưu tiên |
| Gross, giảm đã gắn, phần còn lại | Không trả lại phần đã giảm |
| Block/payment status | Điều kiện cần xử lý |
| Chứng từ nguồn và bằng chứng | PO, invoice, payment, credit memo… |
| Chủ xử lý | AP, mua hàng, nhận hàng, chủ dữ liệu, ngân quỹ… |
| Hành động và điều kiện đóng | Việc cụ thể, kết quả phải đọc lại |

Giữ giá trị và trạng thái riêng. Nếu một khoản vừa quá hạn vừa blocked, một người có thể chịu trách nhiệm theo dõi AP còn người khác chịu trách nhiệm giải quyết nguồn; không nhân số tiền thành hai ngoại lệ kế toán.

### 9.2. Truy từ KPI xuống khoản mục

Các ứng dụng overdue có thể phân tích theo company code, supplier group, supplier và lý do block, giúp chọn nơi cần điều tra. Các ngưỡng critical hoặc khoảng ngày là điều kiện của báo cáo, không phải nhãn rủi ro chung không đổi. [SAP Help: Configuration Settings — Overdue Payables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/fd47a9536b412109e10000000a441470.html).

Quy trình đọc:

1. Chọn đúng snapshot và phạm vi.
2. Xác định bucket/supplier có số lớn hoặc tuổi lâu.
3. Mở line items giải thích số đó.
4. Kiểm tra payment/credit memo/residual liên quan.
5. Theo liên kết về chứng từ nguồn nếu có.
6. Chỉ sau đó đề xuất hành động.

Không dùng nhãn đỏ trên dashboard làm bằng chứng đủ để sửa payment term, bỏ block hoặc write-off.

### 9.3. Lập kế hoạch tiền có giả định rõ

Aging cho biết nghĩa vụ theo thời hạn, còn kế hoạch tiền cần thêm dữ liệu:

- Khoản đã có payment đang xử lý để tránh chi lại.
- Ngân hàng/phương thức, dữ liệu nhận tiền và phê duyệt.
- Cash discount hợp lệ, withholding tax, phí hoặc FX.
- Khả năng bù trừ đúng đối tượng theo thiết kế.
- Các hạn chế hoặc thỏa thuận đã được xác nhận.

Nếu thêm pipeline chưa post vào dự kiến, trình bày thành lớp riêng. Khi invoice pipeline được ghi, loại khỏi lớp dự kiến hoặc cập nhật trạng thái để không cộng hai lần.

Không tính “tiền cần trả” bằng AP ròng nếu AP còn nhiều payment chưa ghép và supplier debit. Trước hết làm rõ các khoản này, rồi xác định tiền mới ở cấp nghĩa vụ phù hợp.

## 10. Kiểm chứng dữ liệu và tổng phân tích

### 10.1. Cầu nối AP–G/L

Trong phạm vi đơn giản của ca:

```text
Mở Có 210 − mở Nợ 43 = AP ròng Có 167
= R_AP C100/0L, cùng key date và company code currency
```

Nếu R_AP có nhiều supplier hơn, mở rộng tập chi tiết hoặc khoanh đúng phần tài khoản. Nếu có alternative reconciliation hoặc special G/L, kiểm tra từng nhánh; một tài khoản thường không đại diện tất cả nghĩa vụ.

Không cộng AP 167 với R_AP 167 thành tổng 334. Số trên sổ phụ và tài khoản tổng hợp phản ánh cùng nghĩa vụ.

Với kỳ có số dư đầu, cần số dư đầu cộng phát sinh ròng. Một danh sách dòng chỉ trong tháng không chứa toàn bộ nghĩa vụ mở từ các tháng trước.

### 10.2. Kiểm tra tổng hàng, tổng cột và tập giao

Ba kiểm tra cho ca:

```text
Tổng aging gross = 210
Tổng phần còn nợ đã gắn invoice = 185
185 − debit chưa phân bổ 18 = 167
```

```text
Tổng supplier Có 175 − supplier Nợ 8 = 167
```

```text
Phần còn nợ theo trạng thái:
Future 40 + due today 20 + overdue 125 = 185
Không block 140 + block 45 = 185
```

Các tổng là kiểm tra chéo với cùng thước đo. Không dùng kiểm tra chéo để ép mọi số trung gian bằng 167 khi chúng có định nghĩa khác.

### 10.3. Phép nối dữ liệu có thể tạo sai số

Khi kết hợp supplier line items với G/L hoặc bảng chứng từ nguồn:

- Giữ đủ company code, fiscal year, document number và item.
- Thêm ledger/view khi dữ liệu cần.
- Hiểu quan hệ một-nhiều nếu G/L được split theo profit center/segment.
- Không lặp số tiền đầu invoice trên từng dòng rồi cộng.
- Không cộng dòng tổng/subtotal cùng các dòng con.
- Giữ cả các dòng âm và giá trị tổ chức trống trước khi kết luận thiếu.

Ví dụ invoice 50 được split 30/20. Nối giá trị đầu 50 vào cả hai dòng rồi cộng ra 100 là lỗi khai thác dữ liệu, không phải AP ghi gấp đôi. Hãy tổng hợp về cùng cấp hoặc cộng đúng số tiền dòng của từng phía.

### 10.4. Quyền và giới hạn hiển thị

Nếu một user chỉ thấy vài supplier hoặc chỉ một phần company code, tổng họ xuất có thể khác người có phạm vi rộng hơn. So quyền và bộ lọc bằng cùng nguồn, cùng thời điểm; không mặc định một phía thiếu chứng từ.

Kiểm tra top N, số dòng hiển thị, drill limit và giới hạn export. Một biểu đồ chỉ cho top 10 hoặc bảng chưa tải hết dữ liệu không tự cung cấp tổng toàn bộ tập.

Nếu cần đối chiếu nhiều lần, lưu variant và phiếu tham số. Lưu cả thời điểm vì các bút toán mới hoặc thay đổi trạng thái sau đó có thể làm lần chạy sau khác.

## 11. Phân biệt nguyên nhân và cách xử lý

| Hiện tượng | Kiểm tra bằng chứng | Hành động sau khi xác nhận |
|---|---|---|
| Quá hạn tăng đột ngột | Key date, due rule, invoice mới, bộ lọc | Sửa lựa chọn hoặc xử lý nhóm nghiệp vụ thật |
| AP ròng thấp nhưng invoice cũ lớn | Payment/credit memo/residual và liên kết | Làm rõ tiền đã trả trước quyết định tiền mới |
| Blocked amount bị bỏ khỏi AP | Phạm vi số đã ghi và lớp block | Bổ sung vào báo cáo nghĩa vụ, giữ ngoại lệ riêng |
| Chỉ một supplier có ngày hạn lạ | Term, baseline, PO và giá trị đã lưu | Sửa nguồn/dữ liệu theo quy trình, không đổi ngày tùy tiện |
| Hóa đơn tháng trước biến mất | Clearing date sau key date | Chọn đúng lịch sử và lập cầu nối |
| Supplier có debit balance | Payment chưa ghép, trả thừa, credit memo, ứng trước | Xác minh bản chất; không bù sang supplier khác |
| Dashboard khác line items | Definition, currency, top N, status, key date | Chuẩn hóa phạm vi và giải thích từng chênh |
| Invoice đã clear nhưng còn nợ | Residual mới, tài khoản thay thế | Theo chuỗi còn mở thay vì chỉ invoice gốc |
| G/L khớp nhưng supplier sai | Đối tác trên chứng từ và nguồn | Sửa đúng đối tượng; cân tổng chưa đủ |
| Không có AP nhưng có invoice pending | Trạng thái post, lỗi nguồn hoặc nháp | Xử lý bước ghi sổ, không đưa nháp vào AP đã ghi |

Đừng tạo bút toán điều chỉnh chỉ vì một dashboard không khớp file. Chỉ sửa chứng từ khi bằng chứng xác nhận dữ liệu kế toán sai; khác chỉ tiêu hoặc phạm vi cần sửa phép phân tích.

Các trường đã ghi không phải luôn được phép sửa trực tiếp. Khi dữ liệu nguồn sai, chọn quy trình được hỗ trợ cho loại invoice và trạng thái hiện tại, có thể gồm đảo/ghi lại. Sau sửa, kiểm tra tránh hóa đơn hoặc payment trùng.

## 12. Bộ kiểm thử cho báo cáo phân tích AP

| Nhánh | Dữ kiện cần có | Kết quả cần kiểm tra |
|---|---|---|
| Biên tuổi nợ | d = −1, 0, 1, 30, 31, 60, 61, 90, 91 | Mỗi invoice thuộc đúng một nhóm theo quy ước |
| Baseline khác posting date | Hai ngày khác nhau | Dùng due thực tế; không aging từ ngày nhập |
| Cleared sau key date | Open ở ngày chốt, clear kỳ sau | Vẫn có trong snapshot lịch sử |
| Partial payment | Invoice Có và payment Nợ cùng mở | Gross/net và phần còn lại có cầu nối |
| Credit memo | Có quan hệ được xác nhận | Không bỏ khoản giảm hoặc trừ hai lần |
| Unallocated payment | Nợ mở chưa gắn | Tách ngoại lệ, không tùy tiện đẩy vào bucket invoice |
| Item/supplier block | Một khoản đủ tuổi nhưng bị hạn chế | Nghĩa vụ vẫn nằm trong AP, nhóm hành động đúng |
| Supplier debit | Không có invoice hoặc trả thừa | Không bù tự động giữa đối tác |
| Draft/noted | Chưa thuộc AP đã ghi | Theo dõi lớp riêng, không tăng R_AP của tập |
| Multi-currency/company code | Nhiều phạm vi | Tách hoặc quy đổi có cơ sở, không cộng số thô |
| Top N và export | Có supplier ngoài top | Tổng đủ tập hoặc có dòng còn lại |
| G/L split | Một invoice nhiều dòng | Không nhân tiền khi nối |

Ca biên không cần thao tác tiền thật. Có thể kiểm tra bằng bộ chứng từ test đã chuẩn bị, mô phỏng và dữ liệu được phép dùng. Với ca lịch sử, lưu snapshot/lịch sử trạng thái cần thiết để kết quả có thể tái hiện.

Điều kiện chấp nhận:

- Tham số và định nghĩa chỉ tiêu được ghi.
- Toàn bộ khoản thuộc phạm vi được lấy, không thiếu hoặc nhân lặp.
- Ngày quá hạn, dấu và giá trị được tính lại đúng.
- Tổng bucket, supplier và G/L có cầu nối.
- Phân loại trạng thái không đếm hai lần.
- Danh sách hành động chỉ rõ số tiền còn phải xác minh và điều kiện tiếp.
- Không tự biến một đề xuất phân tích thành thanh toán hoặc thay đổi dữ liệu chưa có căn cứ.

## 13. Bài tập tự thực hành

Các bài độc lập với snapshot chính, trừ câu nhắc rõ. Đơn vị là triệu VND; không thuế, FX hoặc nghiệp vụ khác.

### Bài 1: Biên bucket

Key date là 30/11/2026. Invoice A due 30/11; B due 31/10; C due 30/10; D due 01/12.

Dùng quy tắc của bài, xác định d và nhóm của từng invoice. Có khoản nào cần nằm đồng thời hai bucket không?

### Bài 2: Gross, linked và net

Invoice A Có 80, partial payment Nợ 25 được xác nhận cho A; invoice B Có 20 chưa có giảm; payment on-account Nợ 10 chưa xác định dùng cho invoice nào.

Tính gross invoice, phần còn nợ đã gắn invoice, debit chưa phân bổ và AP ròng. Có thể coi B chỉ cần trả 10 ngay không?

### Bài 3: Status giao nhau

Phần còn nợ theo invoice của một tập là 100: quá hạn 70, chưa đến hạn 30. Trong 70 quá hạn có 25 bị block; trong 30 future có 5 bị block.

Lập bảng chéo thời hạn/block. Tổng blocked là bao nhiêu? Vì sao 70 + 30 blocked không phải tổng AP 100?

### Bài 4: Key date và clearing

Invoice Có 18 mở tại 30/06, clear ngày 04/07. Người chạy currently open ngày 10/07 không thấy invoice.

Khi đối chiếu G/L tại 30/06, cần xử lý thế nào? Có đủ dữ kiện để suy toàn bộ số dư hiện tại của supplier không?

### Bài 5: Supplier debit và tập trung

Supplier A Có 60, B Có 40, C Nợ 20. Không có supplier khác.

Tính tổng supplier Có, tổng supplier Nợ và AP ròng. Nếu mẫu số tập trung là tổng supplier Có, A chiếm bao nhiêu phần trăm? Có nên lấy debit C để giảm tiền trả A không?

### Bài 6: Ngày đến hạn bất thường

Invoice có document date 01/08, posting date 05/08; baseline thực tế 01/08 và net 30. Một báo cáo tự xây dùng posting date + 30 để tính tuổi nợ.

Chỉ ra nguồn sai tiềm tàng và dữ liệu cần đọc. Có nên sửa payment term master ngay vì báo cáo khác 4 ngày không?

### Bài 7: Kiểm tra tổng của snapshot

Dựa trên ca chính, người phân tích ghi: “AP là 185, quá hạn 125 và blocked 45, nên tổng cần trả 355”.

Hãy chỉ ra ba vấn đề về chỉ tiêu hoặc phép cộng. Viết lại một phát biểu có thể kiểm chứng.

### Bài 8: Ưu tiên và điều kiện trả

Một supplier có invoice còn 12 quá hạn 95 ngày nhưng bị block do chênh nhận hàng. Một supplier khác có invoice còn 50 chưa đến hạn 20 ngày. Người quản lý chỉ nhìn top amount và yêu cầu bỏ block khoản 12 để làm sạch overdue.

Nêu cách phân tích và việc tiếp theo phù hợp. Tổng số tiền lớn/nhỏ có thay việc xử lý nguyên nhân block không?

## 14. Đáp án tự đối chiếu

### Bài 1

```text
A: d = 0 → đến hạn hôm nay
B: d = 30 → quá hạn 1–30
C: d = 31 → quá hạn 31–60
D: d = −1 → chưa đến hạn
```

Mỗi khoản chỉ thuộc một bucket theo quy tắc. Không dùng điều kiện “đến 30” và “từ 30” cùng lúc cho hai nhóm.

### Bài 2

```text
Gross invoice = 80 + 20 = 100
Phần còn nợ đã gắn = (80 − 25) + 20 = 75
Debit chưa phân bổ = 10
AP ròng = 75 − 10 = Có 65
```

Chưa đủ bằng chứng gán payment 10 vào B; không tự nói B còn 10. Giữ số dư ròng và ngoại lệ liên kết riêng.

### Bài 3

| Nhóm | Không block | Block | Tổng |
|---|---:|---:|---:|
| Quá hạn | 45 | 25 | 70 |
| Chưa đến hạn | 25 | 5 | 30 |
| Tổng | 70 | 30 | 100 |

Tổng blocked 30 nằm bên trong hai nhóm thời hạn. Cộng overdue 70 với blocked 30 sẽ trùng 25 và đồng thời không thể hiện đúng future không block 25; nó không phải một phép phân hoạch AP. Phải dùng bảng chéo hoặc các tập không trùng.

### Bài 4

Invoice thuộc snapshot mở tại 30/06. Dùng báo cáo lịch sử/key date phù hợp hoặc line items với bằng chứng posting/clearing. Currently open ngày 10/07 trả lời ngày khác. Biết một invoice đã clear chưa đủ tính toàn bộ số dư hiện tại vì chưa có toàn bộ phát sinh payment, residual hoặc khoản khác.

### Bài 5

Tổng Có 100; tổng Nợ 20; AP ròng Có 80. Với mẫu số 100, A chiếm 60%. Debit C không tự cho phép giảm nghĩa vụ A; cần xử lý theo đối tác và quy trình bù trừ phù hợp nếu có.

### Bài 6

Báo cáo tự xây đang dùng posting date làm gốc thay baseline/due thực tế. Đọc term, baseline, số ngày, net due đã lưu và nguồn FI/PO/giao diện. Chênh 4 ngày chưa chứng minh master sai, nên không sửa master chỉ từ kết quả báo cáo tự tính.

### Bài 7

185 là phần còn nợ đã gắn invoice, chưa trừ 18 debit chưa phân bổ để về AP ròng 167. Quá hạn 125 nằm trong 185; blocked 45 cũng nằm trong quá hạn 125. Cộng ba số tạo trùng và không cho biết số tiền được phép trả.

Có thể viết: “Tại 30/09, phần nghĩa vụ còn lại gắn invoice là 185 triệu; trong đó quá hạn 125, gồm 45 bị block. Debit chưa phân bổ 18 đưa AP ròng về Có 167; cần làm rõ quan hệ trước khi xác định tiền mới.”

### Bài 8

Khoản 12 là ngoại lệ tuổi lâu cần chủ xử lý và bằng chứng nhận hàng/invoice; không bỏ block chỉ để giảm KPI. Khoản 50 thuộc kế hoạch tương lai và có thể cần xem discount hoặc lịch trả. Ưu tiên xem cả tuổi, trạng thái và bối cảnh supplier; giá trị lớn/nhỏ không thay điều kiện xử lý nguyên nhân block.

## 15. Phiếu kiểm tra trước khi dùng kết quả

- Tôi đã xác định rõ ngày chốt và thời điểm lấy trạng thái chưa?
- Tập dữ liệu là đã ghi hay gồm pipeline/noted/draft?
- Tuổi nợ dùng net due date hay cơ sở khác đã được ghi rõ?
- Bucket có bao phủ và không chồng lấn, kể cả due today không?
- Gross invoice, phần còn nợ gắn invoice và AP ròng có bị gọi lẫn không?
- Payment/credit memo đã gắn có bị trừ hai lần không?
- Debit chưa phân bổ có được giữ riêng cho đến khi có bằng chứng không?
- Khoản clear sau ngày chốt có bị mất khỏi số lịch sử không?
- Block được phân tích đúng cấp và đúng thời điểm chưa?
- Tổng supplier Có/Nợ, top N, currency và company code có mẫu số rõ chưa?
- Các bảng có cầu nối về AP/G/L cùng phạm vi không?
- Danh sách hành động có tách việc xác minh, giải quyết block và đề xuất trả không?

Một báo cáo AP có ích khi người đọc biết số nào là nghĩa vụ, số nào là ngoại lệ và điều kiện nào còn thiếu trước hành động. Giữ được ngày chốt, định nghĩa chỉ tiêu và liên kết chứng từ giúp biến bảng tuổi nợ thành công việc có thể kiểm tra lại.
