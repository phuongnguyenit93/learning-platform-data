# Truy nguyên thiếu hụt thanh khoản do lệch ngày giá trị hoặc lệnh bị ngân hàng trả lại

## 1. Mục tiêu và phạm vi

Một báo cáo có thể cho thấy số dư dương nhưng lệnh chi vẫn bị từ chối vì tiền chưa đến ngày giá trị hoặc không nằm ở đúng tài khoản cần chi. Một khoản tiền được ngân hàng trả về cũng có thể làm số dư tăng trong khi nghĩa vụ thanh toán vẫn còn, khiến forecast kỳ sau thiếu khoản chi phải thực hiện lại.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào lần theo dữ liệu từ báo cáo tiền tới balance type, ngày giá trị, payment status, bank statement, AP/AR và forecast. Mục tiêu là xác định nguyên nhân và lượng hóa mức thiếu theo đúng thời điểm, không chỉ làm một số tổng hết âm.

Sau bài học, người học cần:

- Phân biệt ngày hạch toán, ngày ngân hàng ghi sổ, value date, ngày dự kiến và ngày đến hạn.
- Phân biệt ledger balance, value date balance, available balance và projected closing.
- Tách lệnh bị từ chối trước debit khỏi khoản đã debit rồi được trả về.
- Dựng cầu nối giữa dòng tiền, nghĩa vụ còn mở và lần thanh toán lại.
- Tính mức thiếu để không âm và mức thiếu để giữ số dư đệm đã quy định.
- Phát hiện forecast sai vì giữ trùng flow, mất flow hoặc chuyển ngày không có căn cứ.
- Lập hồ sơ nguyên nhân, chứng từ và kết quả kiểm chứng sau xử lý.

Các tình huống trong bài là giả định độc lập, không dùng TM-08 hoặc dữ liệu của bài khác. Đơn vị chính là triệu VND, cùng một tài khoản trong mỗi ca, không có thuế, tỷ giá hoặc hạn mức thấu chi trừ khi nêu. Các mã account, payment và chứng từ chỉ là ký hiệu học tập.

Bài không khẳng định đã vận hành SAP hoặc gửi lệnh ngân hàng. Khi thực hành trên môi trường thử, phải ghi release, cấu hình, dữ liệu đầu vào, thời điểm và kết quả thực tế. Tên app, status, balance source và các cơ chế returned payment cần được đối chiếu đúng phiên bản triển khai.

## 2. “Thiếu thanh khoản” phải gắn với một câu hỏi cụ thể

### 2.1. Bốn tình huống khác nhau

| Tình huống | Ý nghĩa |
|---|---|
| Số dư dự kiến âm nếu trả đủ nghĩa vụ | Chưa đủ nguồn theo basis/horizon để thực hiện mọi khoản đã chọn |
| Số dư dự kiến dương nhưng dưới mức đệm | Có thể chưa âm nhưng vi phạm mức giữ lại của chính sách ca |
| Ngân hàng từ chối một lệnh | Cần đọc reason và trạng thái; không tự là thiếu tiền |
| Số dư actual còn dương vì lệnh chưa thực hiện | Nghĩa vụ có thể vẫn tồn tại, chưa được giải quyết bằng tiền thật |

Không kết luận “không còn thiếu tiền” chỉ vì ngân hàng đã từ chối khoản chi và số dư chưa giảm. Doanh nghiệp vẫn cần đáp ứng nghĩa vụ hoặc xử lý lịch thanh toán theo quyết định được duyệt.

Cũng không coi mọi rejection là bằng chứng thiếu tiền. Lý do có thể là dữ liệu hưởng sai, account đóng, format, quy tắc xử lý hoặc điều kiện ngân hàng khác.

### 2.2. Xác định phạm vi cần có tiền

Phải chốt ít nhất:

- Company code và chủ thể chịu nghĩa vụ.
- Bank account/house bank/account ID thực sự dùng chi.
- Currency của khoản cần thanh toán.
- Mốc ngày/giờ và cutoff liên quan trong dữ kiện.
- Balance basis và các khoản hạn chế đã biết.
- Những inflow/outflow nào thuộc forecast đang xét.
- Mức đệm và quyền sử dụng hạn mức nếu có.

Một total toàn nhóm dương không tự cung cấp đúng currency tại account chi đúng thời điểm. Báo cáo quy đổi không tự thực hiện chuyển tiền hoặc đổi ngoại tệ.

## 3. Các ngày cần lần theo

| Ngày/thời điểm | Câu hỏi được trả lời |
|---|---|
| Document date | Chứng từ gốc mang ngày nào? |
| Posting date FI | Giá trị kế toán được ghi vào kỳ/ngày nào? |
| Bank booking/statement date | Ngân hàng ghi giao dịch trên sổ/sao kê ngày nào? |
| Bank value date | Giao dịch có hiệu lực giá trị theo dữ liệu ngân hàng ngày nào? |
| Payment requested date | Doanh nghiệp yêu cầu thực hiện khi nào? |
| Payment actual execution/return time | Ngân hàng thực hiện hoặc trả lại khi nào? |
| Invoice due date | Nghĩa vụ đến hạn theo điều kiện nào? |
| Forecast/planning date | Báo cáo đang đặt dòng tiền vào bucket nào? |
| Message event/receipt time | Sự kiện xảy ra và được hệ thống biết lúc nào? |

Không đổi tên một ngày thành ngày khác. Một invoice đến hạn ngày D không chứng minh khách sẽ trả và ngân hàng sẽ cho dùng tiền ngày D. Một journal đã post ngày D cũng không tự bảo đảm available balance đã tăng.

### 3.1. Lệch ngày có thể không đổi tổng nhưng đổi điểm thiếu

Giả sử inflow 300 bị chuyển từ D sang D+1. Tổng thu của cả hai ngày vẫn 300, nhưng khả năng trả khoản đến hạn D có thể thay đổi lớn.

~~~text
Ảnh hưởng tại D:   -300 so với kế hoạch cũ
Ảnh hưởng tại D+1: +300 so với ngày dự kiến cũ
Tổng hai ngày:        0
~~~

Tổng horizon không thay đổi không có nghĩa không có liquidity gap. Cần xem số dư thấp nhất theo các mốc cần chi.

### 3.2. Calendar shift của báo cáo không tự đổi dữ kiện ngân hàng

Profile có thể chuyển flow của ngày nghỉ sang bucket làm việc theo setting. Điều đó là quy tắc hiển thị/tính toán được cấu hình, không tự là xác nhận ngân hàng đã đổi value date.

Kiểm tra date indicator, calendar, overdue và profile trước khi kết luận nguồn sai. SAP minh họa lựa chọn Date Indicator và balance/delta view trong [Cash Flow Analyzer – Basic Cash Operations](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-cash-operations-bfb-br/cash-flow-analyzer).

## 4. Phân biệt số dư kế toán, giá trị và khả dụng

### 4.1. Các loại balance

| Chỉ tiêu | Nội dung cần hiểu |
|---|---|
| Bank ledger balance | Số dư closing ngân hàng ghi nhận theo nguồn statement/balance |
| Value date balance | Số dư tính theo hiệu lực giá trị theo logic và dữ liệu áp dụng |
| Available balance | Số ngân hàng/nguồn xác định cho khả năng sử dụng tức thời, cần biết cách hình thành |
| G/L balance | Giá trị đã hạch toán theo ledger/currency và key date trong FI |
| Projected balance | Điểm đầu cộng các dòng được chọn theo giả định và thời gian |

Trong ngữ cảnh bank balances, “ledger balance” không tự là số dư ledger FI 0L. Cần đọc source và balance type.

SAP mô tả các loại và nguồn trong [Manage Bank Account Balances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html).

### 4.2. Giao dịch đã booking nhưng value date ở tương lai

Một statement có thể đã đưa giao dịch vào ledger balance trong khi value date sau statement date. SAP có chức năng xem điều chỉnh value date balance và các item bị loại theo logic đó; xem [Balance Adjustment Details for Value Date Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e296651f454c4284ade361292c633d69/53af9b07d91d4107a579b512ae9e5700.html?locale=en-US&state=PRODUCTION&version=2022.000).

Điều này giúp giải thích vì sao hai balance type khác nhau dù cùng một account/ngày. Không sửa một balance type thành balance type khác bằng cách nhập lại amount.

### 4.3. Available không luôn bằng value date balance

Hai chỉ tiêu có thể bằng trong ca đơn giản, nhưng không dùng quan hệ đó như quy tắc cho mọi bank. Cần kiểm tra hạn chế, hold, limit và nguồn balance được báo.

Một số triển khai có giá trị available được hệ thống suy dẫn hoặc sao chép khi ngân hàng không cung cấp riêng. Vì vậy cần biết source/method trước diễn giải; không chỉ thấy field có số rồi khẳng định đó là xác nhận độc lập mới từ bank.

Trong ca A, bài sẽ cho rõ available bằng 600 từ bằng chứng của tình huống. Đó là dữ kiện, không phải phép suy từ tên account.

### 4.4. Một khoản tiền chỉ được đưa vào điểm đầu hoặc flow đúng một lần

Nếu opening dùng ledger balance đã bao gồm inflow 300, không cộng thêm chính 300 đó chỉ vì value date đến sau. Nếu opening dùng value date balance chưa có 300, cần thể hiện tác động giá trị ở ngày thích hợp theo thiết kế.

Phải chọn basis nhất quán. Trộn opening ledger với future flow vốn đã nằm trong ledger có thể làm báo cáo cao hơn thực tế 300.

## 5. Phân biệt rejected, returned và chưa rõ kết quả

### 5.1. Bảng hướng dòng tiền

| Tình huống | Tác động tiền cần xác minh | Nghĩa vụ liên quan |
|---|---|---|
| Chi bị rejected trước debit | Chưa có cash outflow cho lần đó; không tự có cash refund | Phải trả vẫn còn hoặc phải được mở lại nếu FI đã xử lý |
| Chi đã debit, sau đó được bank trả về | Có outflow gốc và inflow return thực, có thể bị trừ phí | Phải trả có thể cần mở lại để trả đúng |
| Thu/direct debit đã vào, sau đó bị trả/người trả reclaim | Có thể có outflow return làm mất nguồn đã kỳ vọng | Phải thu có thể cần mở lại |
| Mất phản hồi/timeout | Chưa biết đã thực hiện hay chưa | Tra cứu gốc; không tự gửi lại hoặc xóa nghĩa vụ |
| Bank accepted ở một bước | Cần biết mức chấp nhận và bước tiếp | Không tự thay statement/clearing |

SAP mô tả cả outgoing và incoming returned payments, cùng khả năng amount return khác do fees trong [Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html).

Vì vậy “ngân hàng trả lại” không tự mang dấu cộng. Phải biết dòng gốc là chi hay thu và có debit/credit thực nào trong statement.

### 5.2. Trạng thái ngân hàng và trạng thái FI

Payment document có thể đã clearing invoice trước kết quả bank. Rejection hoặc return phải được nối tới document gốc để xử lý đúng; không chỉ đổi status trên một bảng theo dõi.

Một invoice còn hoặc được mở lại làm thay đổi nghĩa vụ forecast. Nếu forecast mất khoản phải trả chỉ vì payment từng được tạo, báo cáo có thể nhìn đủ tiền trong khi kỳ thanh toán lại sắp thiếu.

### 5.3. Giữ reference và từng cấp đối tượng

| Cấp | Thông tin cần giữ |
|---|---|
| Nghĩa vụ | Company code, BP, invoice, due date, amount/currency |
| Payment | Run/batch, instruction, root reference, bank account |
| Message/status | ID, event type, status/reason, original reference, timestamps |
| Bank transaction | Statement/item, debit/credit, booking/value date, amount/fees |
| FI | Payment, statement, reset/reverse, clearing documents |
| Forecast | Source, certainty, planning date, reconciliation/lifecycle và owner |

Không ghép một return với payment chỉ vì amount gần bằng. Phí có thể làm amount khác, nhưng phải có nguồn giải thích chênh.

Không dùng một statement gộp để reset mọi payment trong batch nếu chỉ một item bị trả. Cần xác định đúng khoản và số tiền được tác động.

## 6. Phương pháp lượng hóa thiếu hụt

### 6.1. Số dư dự kiến theo một basis thống nhất

Với một account, một currency và dữ kiện đã chốt:

~~~text
Projected balance tại mốc t
= Balance đầu theo basis đã chọn
+ Inflows được chọn có hiệu lực tới t
- Outflows cần thực hiện tới t
~~~

Các flow phải chưa nằm trong opening và không trùng đại diện cùng nghiệp vụ. Actual khác forecast cần được tách rõ.

### 6.2. Thiếu để không âm và thiếu để giữ đệm

Nếu không có overdraft trong ca:

~~~text
Gap về 0 = max(0, -Projected balance)

Gap giữ đệm = max(0, Mức đệm - Projected balance)
~~~

Ví dụ projected -100 và mức đệm 100: thiếu 100 để về 0, thiếu 200 để đạt 100. Không gọi cả hai là “thiếu 100” mà không nói mục tiêu.

Mức đệm của bài là chính sách giả định, không phải default SAP hoặc mức bắt buộc chung.

### 6.3. Xem điểm thấp nhất, không chỉ closing cuối horizon

Nếu buổi sáng thiếu trước lúc inflow buổi chiều được dùng, closing cuối ngày dương không giải quyết nhu cầu tại buổi sáng. Cần bucket thời gian đủ sát với câu hỏi và dữ liệu có sẵn.

Để kết luận có thể bù thiếu, cần nguồn có hiệu lực trước mốc thiếu. Một nguồn đến sau không được đưa ngược vào ngày cũ để làm forecast hết âm.

### 6.4. Phân biệt số dư giả định thực hiện với actual sau rejected

Projected -100 có thể mô tả tình huống nếu trả đủ nghĩa vụ. Nếu bank chặn lệnh, actual có thể vẫn +600 vì chưa chi. Hai số không mâu thuẫn: một số đo nhu cầu chưa được đáp ứng, số kia đo tiền chưa rời account.

Không xóa outflow nghĩa vụ chỉ vì lần thanh toán bị rejected. Giữ hoặc lập lại đúng forecast với ngày và trạng thái được xác nhận, tránh vừa giữ attempt cũ vừa cộng attempt mới.

## 7. Ca A — Thu 300 đã booking nhưng value date sang ngày sau

### 7.1. Dữ kiện đầy đủ

Đây là ca giả định, mọi giờ là giờ địa phương được dùng thống nhất trong ca. D = 16/09/N, D+1 = 17/09/N; không có ảnh hưởng ngày nghỉ trong phép tính.

| Dữ kiện | Giá trị |
|---|---|
| Company code | L930 |
| House bank/account ID | HB93/VND01 |
| Currency | VND |
| Tiền đầu D theo bank/value/available của ca | 600 triệu |
| Inflow dự kiến | 300 triệu |
| Payment P-A cho invoice INV-A | 700 triệu, dự kiến chi D |
| Mức đệm quản trị | 100 triệu |
| Overdraft được dùng trong ca | Không |
| Thuế, phí, FX và giao dịch khác | 0 |

Kế hoạch lúc 08:00 đặt inflow 300 vào D và dự kiến chi 700 trong D. Lúc 09:00, bằng chứng ngân hàng cho thấy khoản 300 đã được booking ngày D nhưng **value date là D+1**. Ledger balance của bank là 900, value date balance 600 và available balance được xác nhận trong dữ kiện vẫn 600.

Lệnh P-A được yêu cầu thực hiện lúc 11:00 ngày D. Lúc 11:05, ngân hàng từ chối do nguồn khả dụng không đủ; **không có debit 700**. Invoice INV-A vẫn là nghĩa vụ 700 sau xử lý phù hợp.

Các dữ kiện available và reason ở trên là giả định đã được xác minh của ca, không phải kết luận chỉ từ việc thấy ngày khác nhau.

### 7.2. Báo cáo cũ trông có đủ tiền

~~~text
Projected closing cũ = 600 + 300 - 700 = 200
Headroom so với mức đệm = 200 - 100 = 100
~~~

Người xem có thể kết luận còn dư 100 so với mức đệm. Lỗi là 300 được đặt vào ngày D như nguồn có thể dùng cho P-A, trong khi bằng chứng đã xác định value date D+1 và available D không tăng.

Đây là sai lệch timing/basis, không phải mất hẳn khoản 300.

### 7.3. Cầu nối bank ledger với value date balance

Theo dữ kiện tại 09:00:

~~~text
Bank ledger balance D = 600 + 300 = 900
Khoản đã booking nhưng value date tương lai = 300
Value date balance D = 900 - 300 = 600
Available balance D theo bằng chứng ca = 600
~~~

Cần giữ statement/transaction reference, booking date D, value date D+1 và balance snapshot. Không chỉ chụp số 900 rồi bỏ phần chi tiết value date.

Nếu một báo cáo cash position dùng một basis khác, phải giải thích từ setting/source của nó. Không thay amount 900 thành 600 trên statement master để hai cột giống nhau.

### 7.4. Định lượng nhu cầu trước khi bank rejected

Nếu vẫn phải thực hiện toàn bộ P-A trong D bằng nguồn khả dụng của ca:

~~~text
Projected balance đúng basis D = 600 - 700 = -100
Gap để không âm = 100
Gap để giữ đệm 100 = 100 - (-100) = 200
~~~

So với closing cũ 200, closing theo nguồn có hiệu lực D thấp hơn đúng 300. Không nói doanh nghiệp “mất 300”: khoản thu vẫn tồn tại nhưng chưa đúng ngày để đáp ứng nghĩa vụ D.

Hai mức thiếu 100 và 200 khác mục tiêu. Báo cáo phải chỉ rõ đang dùng mức nào.

### 7.5. Sau khi P-A bị từ chối

Do ngân hàng không debit 700:

| Chỉ tiêu actual cuối D theo dữ kiện | Giá trị |
|---|---:|
| Bank ledger balance | 900 |
| Value date balance | 600 |
| Available balance | 600 |
| Debit ngân hàng cho P-A | 0 |
| Nghĩa vụ INV-A chưa được trả | 700 |

Actual available không âm vì lệnh bị chặn. Tuy nhiên nghĩa vụ 700 chưa được thực hiện; không được kết luận không có vấn đề thanh khoản chỉ vì số dư còn 600.

Cũng không ghi inflow hoàn tiền +700: P-A chưa hề được bank debit. Nếu hệ thống tạo payment document qua clearing trước phản hồi, phải xử lý FI đúng trạng thái, không giả lập một giao dịch tiền về.

### 7.6. Quan hệ FI minh họa

Giả sử khoản thu 300 được post ở bank main theo booking D và dữ kiện kế toán của ca:

| Nợ | Có | Số tiền |
|---|---|---:|
| Bank main | Khách hàng/phải thu | 300 |

G/L main có thể là 900 trong khi khả dụng D vẫn 600. Sự khác biệt cần được giải thích bằng value date/source, không tự là G/L sai.

Nếu P-A đã được FI post trước kết quả bank:

| Nợ | Có | Số tiền |
|---|---|---:|
| Supplier/phải trả INV-A | Outgoing clearing | 700 |

Khi rejected trước debit, logic đảo tác động payment theo quy trình là Nợ outgoing clearing/Có supplier 700 sau các bước reset/reverse cần thiết. INV-A trở lại mở; main không có biến động -700 rồi +700 trong ngân hàng.

Nếu P-A chưa có payment document, giữ invoice mở và không tạo reversal không có nguồn. Cần đọc journal và clearing thực tế trước xử lý.

### 7.7. Chỉnh forecast sang D+1

Giả sử sau xác minh và phê duyệt lịch hợp lệ, khoản 300 có hiệu lực D+1 như dữ kiện, không có hold mới, available trước chi D+1 là 900. Payment thay thế P-AR cần 700, liên kết P-A và cùng INV-A.

~~~text
Available trước chi D+1 = 600 + 300 = 900
Projected sau trả 700 = 900 - 700 = 200
Headroom so với đệm 100 = 100
~~~

Không tạo invoice INV-A mới cho lần thanh toán lại. Giữ P-A rejected và liên kết P-AR theo quy trình.

Mốc D+1 được dùng vì có dữ kiện/policy chấp nhận trong ca. Ngoài thực tế, không tự kéo hạn hoặc cho rằng trả chậm không có hệ quả nếu chưa có quyết định.

### 7.8. Ngày giá trị đến không phải một lần thu thứ hai

Khoản 300 đã booking và ghi main ở D. Khi value date đến D+1, không post thêm Nợ main 300 chỉ để value date balance tăng. Phải theo cơ chế nguồn/balance của hệ thống.

Hai cách dựng phép tính cần nhất quán:

| Điểm đầu chọn | Cách xử lý 300 |
|---|---|
| Value date balance cuối D = 600 | Thể hiện hiệu lực 300 ở D+1 theo đúng logic nguồn |
| Ledger balance đã gồm 300 = 900 | Không cộng lại 300 như một inflow mới; cần bridge về basis khả dụng đúng thời điểm |

Nếu lấy opening ledger 900 rồi cộng thêm 300 và trừ 700, forecast sai thành 500, cao hơn đúng kết quả 200 là 300.

### 7.9. Chuỗi nguyên nhân và kết quả

~~~text
Forecast đặt 300 ở D
       |
       v
Bằng chứng bank: booking D, value date D+1
       |
       v
Available D chỉ 600
       |
       v
Nghĩa vụ 700 cần nguồn vượt 600
       |
       v
P-A rejected trước debit
       |
       v
INV-A vẫn mở; cần lịch/nguồn được phê duyệt
       |
       v
D+1 có đủ nguồn theo giả định và forecast lại đúng
~~~

Rejection là kết quả thực hiện trong chuỗi. Nguyên nhân gốc của forecast quá cao ở D là dùng sai thời điểm có hiệu lực của inflow, không phải đơn giản “SAP không chi được”.

## 8. Ca B — Chi 200 đã debit, sau đó trả về 198 vì phí 2

### 8.1. Dữ kiện độc lập

Không cộng số của ca này vào ca A.

| Dữ kiện | Giá trị |
|---|---|
| Company code/account | L940/HB94/VND01 |
| Currency | VND |
| Balance đầu D1 | 500 triệu |
| Invoice INV-B của SUP-B | 200 triệu |
| Payment P-B ngày D1 | Bank đã debit đủ 200 |
| Return ngày D2 | Bank credit lại 198 |
| Reason đã xác minh | Tài khoản hưởng cũ đã đóng |
| Return fee | 2 triệu, doanh nghiệp chịu theo giả định ca |
| Nghĩa vụ cần trả lại | Đủ 200 triệu |
| Các khoản chi khác cần D3 | 350 triệu |
| Mức đệm | 100 triệu |
| Overdraft, thuế, FX và flow khác | Không |

D1 = 21/09/N, D2 = 22/09/N, D3 = 23/09/N. Trong ca này booking/value/available được giả định cùng ngày cho các biến động đã có, để tách lỗi return khỏi lỗi ngày giá trị.

Kế hoạch D3 bao gồm trả lại 200 sau khi dữ liệu hưởng và lịch mới được xác nhận theo quy trình; 350 là nghĩa vụ khác đã chọn trong forecast. Chưa giả định ngân hàng thực hiện các khoản D3 khi chưa có đủ nguồn.

### 8.2. Cash thực sau debit và return

~~~text
Sau debit D1 = 500 - 200 = 300
Sau return D2 = 300 + 198 = 498
~~~

Bank history phải giữ cả -200 và +198. Không xóa debit gốc để giả như P-B chưa từng được gửi.

Net cash effect của vòng chưa thành công là:

~~~text
-200 + 198 = -2 triệu
~~~

Hai triệu là phí theo dữ kiện, không phải supplier được trả 2 triệu và không làm nghĩa vụ INV-B giảm còn 198.

### 8.3. Điều gì đã thay đổi về công nợ?

Trước payment, SUP-B có phải trả 200. Payment có thể đã clearing invoice theo FI. Sau khi return được xử lý đúng, invoice/remaining obligation phải được phản ánh là 200 còn cần trả.

Không tạo invoice mới 200. Không gọi 198 trả về là doanh thu hoặc thu khách hàng.

Phí 2 do doanh nghiệp chịu là thành phần riêng. Nếu nghiệp vụ thực phân bổ phí khác, phải theo chính sách và cấu hình; không suy mọi return net đều dùng cùng tài khoản đối ứng.

### 8.4. Logic FI tổng hợp

Payment ban đầu qua clearing:

| Bước | Nợ | Có | Số tiền |
|---|---|---|---:|
| Payment P-B | SUP-B | Outgoing clearing | 200 |
| Bank debit | Outgoing clearing | Bank main | 200 |

Khi return, cần reset/điều chỉnh clearing và post theo quy trình để giữ đúng invoice gốc. Tác động tổng hợp của return và phí trong ca có thể được hiểu như:

| Nợ | Có | Số tiền |
|---|---|---|---:|
| Bank main | — | 198 |
| Return fee expense | — | 2 |
| — | SUP-B/phải trả | 200 |

Đây là cách nhìn tác động cuối, không phải hướng dẫn bỏ qua những bước technical clearing/reset của hệ thống. Trong quá trình chuẩn, item payment và invoice gốc có thể được mở lại rồi clearing đúng các dòng liên quan; kết quả cần là cash 498, expense phí 2 và obligation 200 còn mở.

SAP hỗ trợ nhận diện returned payment từ bank statement, tìm AP/AR item liên quan và reset clearing theo quy trình được hỗ trợ; tham khảo [Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html).

### 8.5. Vì sao số dư tăng nhưng forecast lại thiếu?

Một forecast chưa nhận cập nhật return có thể đã bỏ INV-B khỏi nghĩa vụ vì payment P-B từng được tạo/cleared. Sau D2, người xem chỉ nhìn cash 498 và chi khác 350:

~~~text
Closing sai vì bỏ nghĩa vụ trả lại = 498 - 350 = 148
Headroom tưởng có = 148 - 100 = 48
~~~

Nhìn bề ngoài, ngày D3 vẫn trên mức đệm. Nhưng nghĩa vụ 200 chưa được thanh toán thành công.

Forecast đúng, khi ngày trả lại hợp lệ được đặt D3:

~~~text
Projected D3 = 498 - 350 - 200 = -52
Gap về 0 = 52
Gap giữ đệm 100 = 100 - (-52) = 152
~~~

Phần sai forecast chính là bỏ outflow 200. Cash return 198 là có thật; lỗi không nằm ở việc bank tăng balance mà ở việc nghĩa vụ tương lai biến mất khỏi báo cáo.

### 8.6. Tách ảnh hưởng principal và phí

Nếu người dùng nhầm return là đủ 200, opening D3 sẽ bị nâng từ 498 lên 500. Khi đó closing dự kiến là -50, thiếu 50 về 0, thấp hơn gap đúng 52 là 2.

Cần giải thích cả:

- Khoản principal 200 chưa được thanh toán thành công.
- Cash return thực chỉ 198.
- Fee 2 làm giảm nguồn thực.
- Kế hoạch trả lại 200 cần có lại trong forecast đúng ngày.

Không dùng tolerance để tự giảm nghĩa vụ 200 thành 198 chỉ vì return net nhỏ hơn. Căn cứ chịu phí đã được cho riêng trong ca.

### 8.7. Xử lý dữ liệu hưởng và retry

Reason là account hưởng cũ đóng. Trước trả lại, cần dữ liệu hưởng mới đã được xác minh và phê duyệt theo quy trình; có thể cần payment block phù hợp cho tới khi nguyên nhân được giải quyết.

Giữ P-B, return reference, reason, statement -200/+198 và các document. Lần thanh toán lại có quan hệ gốc rõ; không giữ song song hai outflow forecast 200 cho cùng nghĩa vụ chỉ vì vừa có invoice mở vừa có payment mới.

Không coi số tiền trả về là nguồn “thừa” để chi hết 350 mà không tính nhu cầu trả lại. Bước điều độ tiền phải dùng forecast đầy đủ, đúng mốc và đúng thẩm quyền.

### 8.8. Điểm cần chứng minh trước kết luận

| Lớp | Kết quả của ca B |
|---|---|
| Bank history | -200 D1, +198 D2, fee net 2 theo bằng chứng |
| Cash thực D2 | 498 |
| Công nợ | INV-B vẫn là nghĩa vụ 200 sau xử lý return |
| Dữ liệu hưởng | Account cũ đóng, cần sửa được xác minh |
| Forecast D3 | 350 khác + 200 trả lại, không bỏ và không tính trùng |
| Projected nếu thực hiện đủ | -52 |
| Gap theo mục tiêu | 52 về 0 hoặc 152 giữ đệm 100 |

Clearing accounts có thể về 0 sau xử lý return nhưng nghĩa vụ supplier vẫn còn. Clearing balance 0 không có nghĩa không còn outflow cần dự báo.

## 9. Nhánh C — Khoản thu đã vào rồi bị trả lại

Nhánh độc lập này cho thấy return không luôn làm cash tăng.

Giả sử L950 có cash 400. Một khoản thu/direct debit 250 đã được bank credit, đưa cash lên 650. Doanh nghiệp dự kiến chi 500 nên tưởng còn 150, trên mức đệm 100.

Sau đó khoản thu bị trả/reclaim; ngân hàng ghi giảm 250 và thu phí 5 do doanh nghiệp chịu theo dữ kiện. Không có flow khác:

~~~text
Cash sau return = 400 + 250 - 250 - 5 = 395
Projected sau chi 500 = 395 - 500 = -105
Gap về 0 = 105
Gap giữ đệm 100 = 205
~~~

Phải thu 250 cần được phản ánh lại theo quá trình xử lý, không tự xóa nợ vì khách từng được clearing ở lần thu trước. Phí 5 là thành phần riêng.

Không vừa để inflow forecast 250 ở hôm nay, vừa giữ actual +250 đã có trong opening, rồi bỏ qua actual return -250. Đó là ba lỗi đại diện có thể làm báo cáo cao hơn nguồn thực.

Ngày dự kiến thu lại phải có căn cứ mới từ xử lý nghiệp vụ. Không mặc định khoản phải thu mở lại sẽ thành tiền ngay trong ngày cần chi.

## 10. So sánh nguyên nhân giữa các ca

| Ca | Số nhìn bề ngoài | Dữ kiện bị bỏ hoặc hiểu sai | Kết quả cần theo dõi |
|---|---|---|---|
| A | Ledger 900 hoặc forecast cũ closing 200 | Inflow 300 value D+1, available D chỉ 600 | Thiếu 100 để trả 700 trong D; actual còn dương vì lệnh bị từ chối |
| B | Cash phục hồi lên 498, forecast sai closing 148 | Nghĩa vụ trả lại 200 và phí 2 | Projected D3 -52 khi tính đủ nghĩa vụ |
| C | Cash từng là 650, projected cũ 150 | Return thu -250 và fee -5 | Cash 395, projected sau chi -105 |

Không cộng các gap A/B/C thành một tổng. Chúng là ba ca độc lập với ba dòng thời gian và bộ nghĩa vụ khác nhau.

Ca A chủ yếu là sai thời điểm hiệu lực của inflow. Ca B là cash quay lại nhưng payment chưa giải quyết nghĩa vụ, làm forecast bỏ outflow. Ca C làm mất nguồn đã kỳ vọng từ một khoản thu. Một nhãn chung “bank return” không giải thích đủ cả ba.

## 11. Quy trình truy nguyên từ số thiếu tới chứng từ

### 11.1. Bước 1 — Cố định kết quả đang bị nghi ngờ

Ghi lại company code, bank account, currency, ngày/giờ báo cáo, profile, balance type, display currency nếu có, horizon và các bộ lọc source/certainty/reconciliation.

Cần biết câu hỏi là “tại thời điểm nào thiếu bao nhiêu để trả khoản nào”. Một ảnh tổng cuối tuần không đủ để giải thích lệnh 11:00 ngày D bị từ chối.

Nếu dữ liệu được refresh giữa quá trình điều tra, giữ thời điểm từng lần xem và phân biệt số trước/sau. Không trộn một balance snapshot mới với forecast cũ mà không ghi rõ.

### 11.2. Bước 2 — Chia variance thành các thành phần

| Thành phần | Ví dụ |
|---|---|
| Điểm đầu khác basis | Ledger 900 so với available 600 |
| Inflow sai ngày | 300 được đặt D thay vì D+1 |
| Outflow chưa thực hiện | Payment rejected nhưng invoice vẫn cần trả |
| Return thực | Cash credit 198 sau debit 200 |
| Fees | 2 do doanh nghiệp chịu, đã phản ánh trong cash 498 |
| Flow bị bỏ | Nghĩa vụ trả lại 200 không còn trong forecast |
| Flow trùng | Cùng obligation ở payable và payment/actual |
| Scope | Account khác, currency khác hoặc filter bỏ item |

Không gộp tất cả thành một dòng “ngân hàng chậm”. Phân loại thành phần giúp chọn đúng nơi sửa: profile, dữ liệu nguồn, FI, bank status hoặc planning date.

### 11.3. Bước 3 — Kiểm tra bank balances và transaction details

Từ balance, drill-down tới những item có booking date và value date khác nhau. Kiểm tra account, currency, dấu và ngày nguồn.

Với ca A, cần chứng minh 300 thuộc đúng account, booking D và value D+1, đồng thời available D 600. Không chỉ dựa vào value date của một invoice chưa được bank xác nhận.

Kiểm tra nguồn available: ngân hàng cung cấp trực tiếp hay phương pháp hệ thống khác. Nếu có hold/restriction riêng, đưa vào giải thích theo đúng nguồn, không ngầm đồng nhất với value date balance.

### 11.4. Bước 4 — Kiểm tra kết quả từng payment

Dùng original instruction/message/batch reference để xác định:

- Đã gửi chưa.
- Bank accepted ở cấp nào.
- Chưa rõ hay rejected rõ.
- Đã có debit chưa.
- Có return sau debit không.
- Return đủ principal hay net fees.
- Chỉ một item hay toàn batch bị tác động.

Không xem header batch là kết quả của mọi item. Một return của P2 trong batch P1/P2 không cho phép reset cả P1 nếu P1 đã thanh toán thành công.

Nếu mất phản hồi, tra cứu theo mã gốc và bank evidence. Không suy timeout thành rejected, cũng không coi việc bấm cancel trong SAP là bank đã xác nhận hủy.

### 11.5. Bước 5 — Kiểm tra FI và công nợ

Đọc invoice, payment document, bank main/clearing, statement document, clearing/reset/reversal và amount còn mở.

| Câu hỏi | Vì sao cần |
|---|---|
| Invoice đã clearing bởi document nào? | Theo được payment thật, tránh mở nhầm item |
| Payment đã làm main đổi chưa? | Phân biệt tiền thật với tiền đang chuyển |
| Return đã post chưa? | Cash report và FI có thể cập nhật khác thời điểm |
| Supplier/customer có mở đúng principal không? | Không dùng net return thay nghĩa vụ gốc |
| Fee đã được post vào đâu? | Tránh giảm invoice hoặc trừ cash hai lần |
| Clearing còn item nào? | Chưa hoàn tất hoặc có dòng sai cần đối chiếu |

Không trực tiếp post vào một reconciliation/technical account để bù tổng. Dùng nghiệp vụ chuẩn theo document/source và trạng thái được hỗ trợ.

### 11.6. Bước 6 — Kiểm tra cash flow source và lifecycle

Trong Cash Management, kiểm tra source reference, bank account, amount/currency, transaction/planning date, certainty/planning level và trạng thái reconciliation. Nếu chuyển ngày, cần biết chuyển ở source hay bằng planning override hợp lệ.

Một nghĩa vụ có thể đi qua payable/receivable, cash in transit và actual. Dữ liệu thô có nhiều đại diện không tự là nhiều dòng tiền kinh tế.

Reconcile Cash Flows giúp đối chiếu bank statement flows với forecast, loại phần đã được xác nhận theo chức năng và phạm vi hỗ trợ. Nó khác với account clearing trong FI; xem [Reconcile Cash Flows](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/eb100328e8464540b2616356eec2f62f.html).

Không chỉ thấy FI clearing xong rồi mặc định mọi profile đã loại forecast trùng. Cần kiểm tra setting có sử dụng kết quả reconciliation hay không.

### 11.7. Bước 7 — Dựng lại chuỗi theo ngày và thời điểm cần chi

Tạo bảng mỗi mốc gồm opening, inflow có hiệu lực, outflow cần đáp ứng, projected balance, mức đệm và gap. Giữ actual riêng với giả định thực hiện đủ.

Với ca A, D thiếu để thực hiện 700 dù actual sau rejected vẫn 600. Với ca B, D2 cash 498 đúng nhưng D3 thiếu vì còn 550 nghĩa vụ. Một bảng chỉ liệt kê actual past flows không thể thay forecast các nghĩa vụ chưa thực hiện.

### 11.8. Bước 8 — Chốt nguyên nhân, bước sửa và giới hạn kết luận

Một kết luận rõ có dạng:

~~~text
Scope: L930/HB93/VND01, VND, D
Nguyên nhân: inflow 300 được dự báo khả dụng D nhưng bank value date D+1
Bằng chứng: transaction/balance snapshot, booking/value dates, reason P-A rejected
Ảnh hưởng: projected nếu trả đủ giảm từ 200 xuống -100
Gap: 100 về 0; 200 để giữ đệm 100
Actual: chưa debit P-A, available vẫn 600, invoice 700 chưa trả
Bước tiếp: cập nhật forecast/lịch hoặc nguồn theo quyết định được duyệt
~~~

Không viết “thiếu 300” chỉ vì đó là amount bị chuyển ngày nếu gap cần đáp ứng nghĩa vụ thực là 100 hoặc 200 theo mục tiêu.

## 12. Đọc và sửa báo cáo đúng basis

### 12.1. Công cụ theo từng câu hỏi

| Câu hỏi | Nhóm công cụ theo phiên bản |
|---|---|
| Ledger/value/available khác nhau ở item nào? | Manage Bank Account Balances và balance detail |
| Cash position theo profile đang tính thế nào? | Short-Term Cash Positioning/profile |
| Flow nào tạo projected âm? | Cash Flow Analyzer/Check Cash Flow Items |
| Forecast đã được bank xác nhận chưa? | Reconcile Cash Flows và trạng thái reconciliation |
| Payment có bank reject/return gì? | Monitor Payments, incoming status/message và statement |
| AP/AR đã mở lại đúng chưa? | Supplier/Customer Line Items, journal và clearing/reset |
| Statement return còn bước nào? | Manage Bank Statements/Reprocess Bank Statement Items |
| Nguồn flow chưa cập nhật? | Source integration/job/log phù hợp |

Không dùng một app thay mọi nguồn. Cash Flow Analyzer dựa trên dữ liệu One Exposure theo scope và cấu hình; bank statement-based balances có công cụ/basis tương ứng. SAP lưu ý khác biệt này trong [Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/cd6705281eef4230b81ef5a7b1ec54ee.html?state=PRODUCTION&version=2608.500).

### 12.2. Hai lớp reconciliation khác nhau

**Account clearing:** giải quyết quan hệ các item FI theo chứng từ. Nó có thể đóng payment/clearing entries và giữ invoice còn nghĩa vụ sau return.

**Cash flow reconciliation:** xác định forecast nào đã được actual/bank statement xác nhận trong báo cáo tiền. Kết quả này chỉ có hiệu lực theo những app/profile và phạm vi hỗ trợ.

SAP nêu các lựa chọn Consider End-of-Day/Intraday Reconciliation Result có thể loại reconciled forecasted flows khỏi Short-Term Cash Positioning để không tính trùng; xem [Cash Flows Reconciliation](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-gb/cash-flows-reconciliation).

Không thực hiện cash flow reconciliation để thay việc mở lại invoice, và không reset FI clearing chỉ để làm forecast đổi trạng thái khi FI đang đúng.

### 12.3. Sửa ngày nguồn hay sửa planning date?

Nếu source chứa sai value date do mapping/import, cần sửa theo nguồn và quy trình hỗ trợ, giữ dữ liệu bank gốc làm bằng chứng. Nếu ngày bank đúng nhưng forecast cũ chưa được cập nhật, sửa đúng layer planning/lifecycle.

Không lùi bank value date từ D+1 về D để che liquidity gap. Cũng không đẩy payment due date đi chỉ vì báo cáo thiếu tiền nếu chưa có căn cứ nghiệp vụ.

Nếu doanh nghiệp phê duyệt lịch mới, ghi ngày, reason, owner và reference. Phân biệt kỳ vọng thu lại với bank-confirmed incoming cash.

### 12.4. Cấu hình returned payment tự động cần điều kiện đúng

Processing rule có thể nhận diện returned payment, tìm item liên quan, xử lý phí và block theo thiết kế. Điều kiện quá rộng có thể ghép nhầm một incoming credit thông thường thành return hoặc mở nhầm công nợ.

SAP mô tả action Process Returned Payments cùng các lựa chọn phí/block trong [How to Create Processing Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4865ed7d26304aa1b011db7a52131bea.html).

Khi kiểm chứng, dùng return reference, original payment, house bank account, amount và memo details; không chỉ điều kiện contains một từ chung. Sau post, kiểm tra invoice còn mở và cash đúng, không chỉ status item chuyển Completed.

### 12.5. Nguyên nhân sửa xong chưa đủ để coi đã có tiền

Account hưởng đã được sửa không tự là bank đã thực hiện retry. Khách hứa thanh toán lại không tự là available cash. Payment được duyệt không tự là account đã debit.

Forecast có thể cập nhật theo bằng chứng và policy certainty, nhưng phải giữ nhãn dự kiến. Khi có bank actual, đối chiếu/thay đại diện đúng, không cộng cả hai.

## 13. Chọn phương án xử lý theo nguyên nhân đã xác định

### 13.1. Lỗi chỉ ở dữ liệu/báo cáo

Nếu thiếu hụt do dùng sai balance type, currency, profile hoặc tính trùng, sửa selection/cấu hình dữ liệu và đọc lại. Không tạo journal tiền để giải quyết một phép cộng sai.

Tuy nhiên đừng chỉ chuyển sang ledger balance cao hơn để làm cảnh báo biến mất. Phải chọn basis đúng câu hỏi khả dụng, kể cả khi nó cho thấy thiếu thật.

### 13.2. Thiếu đúng ngày

Khi nguồn đến sau nhu cầu, hồ sơ cần lượng hóa amount và mốc thiếu. Những phương án điều độ chỉ được xem xét khi có căn cứ, như nguồn chuyển vào được xác minh có hiệu lực trước mốc chi hoặc thay đổi lịch nghĩa vụ được phê duyệt.

Bài không chọn sản phẩm vay, hạn mức hoặc ngân hàng cho doanh nghiệp. Mục tiêu ở đây là đưa đúng nhu cầu nguồn, thời điểm, tài khoản và currency để người có thẩm quyền quyết định.

Không coi tiền ở bank account khác hoặc currency khác tự nằm sẵn ở account chi. Phải tính cả thời gian, điều kiện và trạng thái chuyển/đổi nếu phương án được chọn.

### 13.3. Rejected trước debit

Giữ/mở lại nghĩa vụ đúng, sửa reason có căn cứ, kiểm tra không có bank debit và chuẩn bị retry theo quy trình. Không tạo cash return cho khoản chưa từng chi.

Nếu reason là thiếu khả dụng như ca A, sửa beneficiary code không giải quyết funding gap. Nếu reason là account đóng như ca B, thêm tiền vào nguồn cũng chưa sửa được dữ liệu hưởng.

### 13.4. Return sau debit

Giữ chuỗi debit và return, tách fees, xử lý FI và AP/AR đúng, rồi cập nhật forecast nghĩa vụ còn lại. Không nhập principal return thay amount thực hoặc xóa original payment khỏi lịch sử.

Nếu return nhận lại nhiều lần cùng sự kiện, không tạo thêm cash và công nợ. Cần cơ chế và bằng chứng chống trùng theo định danh bank event/source; amount/date đơn lẻ không luôn đủ.

### 13.5. Thu bị trả lại

Ghi đúng cash outflow/fee thực tế, khôi phục nghĩa vụ khách theo quy trình và xác định lại ngày kỳ vọng thu. Không chuyển phần thu thất bại sang doanh thu hoặc tự xóa receivable để báo cáo không còn quá hạn.

Nhu cầu bù thiếu phải dựa vào cash hiện có sau return và các nguồn đã được xác minh, không dựa vào chính khoản thu đang tranh chấp như một inflow chắc chắn cùng ngày.

### 13.6. Không trừ fee hai lần

Trong ca B, cash 498 đã là 500 - 200 + 198, tức đã phản ánh fee net 2. Forecast đúng là:

~~~text
498 - 350 - 200 = -52
~~~

Không trừ thêm 2 lần nữa để ra -54 nếu không có một fee mới khác. G/L expense 2 giải thích phần net cash mất đi, không phải thêm một outflow ngoài amount return đã dùng trong opening.

Tương tự, ca C cash 395 đã bao gồm fee 5. Đừng lấy 395 - 500 - 5 để làm projected thấp thêm một lần.

## 14. Bảng chẩn đoán nhanh

| Hiện tượng | Bằng chứng xem trước | Khả năng cần kiểm tra |
|---|---|---|
| G/L hoặc bank ledger dương nhưng lệnh bị từ chối | Available snapshot, reason, value date | Tiền chưa có hiệu lực, hold hoặc source/basis khác |
| Thiếu đúng amount một inflow | Booking/value/planning dates | Inflow đặt sai ngày hoặc bị bỏ |
| Closing ngày sau đúng nhưng ngày trước âm | Time buckets và cutoff | Timing gap bị che bởi tổng horizon |
| Return chi làm cash tăng, forecast nhìn dư | AP reopened và retry plan | Nghĩa vụ trả lại bị mất |
| Return net thấp hơn principal | Bank fee/source và policy chịu phí | Không dùng net return làm giảm invoice tùy ý |
| Khoản thu bị returned, report vẫn đủ | Actual return, AR và forecast cũ | Nguồn cũ chưa bị loại/thay đúng |
| Forecast tăng gấp đôi khi value date đến | Opening basis và actual/forecast flow | Cộng lại khoản đã nằm trong balance |
| Clearing 0 nhưng vẫn cần trả supplier | Original invoice/reset/return docs | Hết item trung gian không nghĩa hết nghĩa vụ |
| Supplier mở lại quá nhiều | Item-level return reference | Đã reset cả batch thay vì đúng payment |
| Payment không có phản hồi | Query/original reference/statement | Chưa rõ, không tự là rejected |
| Hai báo cáo khác gap | Profile, balance type, currency, time/source | Chưa cùng basis |
| Account khác có tiền nhưng account chi thiếu | Full account/currency/owner | Tổng nhóm che thiếu cục bộ |
| Gap thay đổi sau refresh | As-of time và source updates | Chưa cùng snapshot |
| Journal đã đúng nhưng cash forecast chưa đổi | Integration/lifecycle/reconciliation | Độ trễ hoặc filter/profile |
| Thấy bank message “return” rồi post ngay | Source/reference/account/amount | Có thể ghép nhầm nghiệp vụ hoặc duplicate |

Bảng chỉ định hướng, không thay bằng chứng. Trước sửa, xác định nguyên nhân nào được chứng minh và nguyên nhân nào còn là giả thuyết.

## 15. Hồ sơ và tiêu chí kiểm chứng

### 15.1. Mẫu kết quả điều tra

| Nội dung | Cần ghi |
|---|---|
| Scope | Company code, bank account, currency, mốc cần tiền |
| Report basis | Balance type, opening, profile, date indicator và source selection |
| Symptom | Số thiếu/đệm và nghĩa vụ bị ảnh hưởng |
| Evidence | Statement, value dates, available snapshot, payment status/reason và FI |
| Root cause | Lỗi timing, dữ liệu hưởng, return, forecast lifecycle hoặc phạm vi |
| Quantification | Principal, fees, flow bị chuyển/bỏ/trùng, gap theo mục tiêu |
| Action | Sửa source/profile, xử lý FI, retry hoặc phương án điều độ được duyệt |
| Owner/time | Người chịu trách nhiệm và mốc kiểm tra lại |
| Validation | Số sau xử lý, invoice còn mở, forecast và document liên quan |
| Remaining issue | Khoản chưa rõ, giả định hoặc bằng chứng chưa có |

Không ghi “gap đã xử lý” nếu chỉ tắt cảnh báo hoặc chuyển sang một balance type cao hơn.

### 15.2. Các ca kiểm chứng nên bao phủ

- Inflow booking D/value D+1 không được coi là available D nếu nguồn xác nhận chưa dùng được.
- Rejected trước debit không sinh một cash refund giả.
- Debit rồi return giữ đủ hai dòng tiền và fee.
- Công nợ mở đúng principal, không phải amount net sau fee khi policy của ca quy định khác.
- Retry dùng cùng nghĩa vụ và quan hệ gốc, không tạo invoice mới.
- Forecast giữ nghĩa vụ cần trả lại đúng một lần và đúng ngày.
- Incoming return làm giảm nguồn và khôi phục khoản phải thu phù hợp.
- Profile có/không dùng kết quả reconciliation cho thấy khác biệt được giải thích.
- Message return lặp không tạo journal hoặc cash flow trùng.
- Gap được tính tại đúng account/currency/time, không chỉ tổng cuối horizon.

Các kiểm chứng trong bài là định hướng thực hành. Chỉ đánh dấu đã chạy khi có log/document và môi trường cụ thể; đọc tài liệu không tự chứng minh hệ thống thực đã hành xử đúng.

## 16. Bài tập thực hành

Từng bài độc lập. Đơn vị triệu VND, không có overdraft, thuế, FX hoặc flow khác trừ khi nêu. Mức đệm là giả định của từng bài.

### Bài 1 — Phân biệt nguyên nhân

Đánh giá đúng/sai:

1. Bank ledger balance dương luôn chứng minh account đủ available để chi.
2. Value date và posting date có thể khác nhau.
3. Lệnh rejected trước debit tạo một khoản cash hoàn về cùng principal.
4. Outgoing return tăng cash nhưng có thể làm nghĩa vụ trả lại xuất hiện trong forecast.
5. Incoming return luôn là tiền vào doanh nghiệp.
6. Clearing account 0 có thể đi cùng supplier invoice còn mở sau return.
7. Gap về 0 và gap giữ đệm luôn bằng nhau.
8. Tổng inflow cả tuần không đổi nghĩa là không có thiếu tiền trong ngày.

### Bài 2 — Lệch ngày giá trị

Đầu D có available 450. Kế hoạch cũ cho inflow 250 ở D và outflow 600 ở D. Bằng chứng bank cho biết inflow đã booking D nhưng value D+2; ledger balance D là 700, available D vẫn 450. Mức đệm 75.

Lệnh chi bị từ chối trước debit. Sau đó ngày D+2 có đủ hiệu lực 250, không có hold mới, và lịch trả 600 ở D+2 được phê duyệt.

Yêu cầu tính projected cũ, projected D đúng basis nếu trả đủ, gap về 0 và gap giữ đệm. Nêu actual available sau rejected, nghĩa vụ còn lại và projected D+2 sau trả. Có post thêm Nợ main 250 khi value date tới không?

### Bài 3 — Return chi có phí

Cash đầu 800. Bank debit một payment 300 rồi credit return 297; fee 3 doanh nghiệp chịu. Invoice gốc cần trả lại đủ 300. Ngày tiếp theo còn nghĩa vụ khác 600; mức đệm 100.

Tính cash sau return, projected nếu trả đủ ngày tiếp theo, gap về 0 và gap giữ đệm. Nếu forecast bỏ nghĩa vụ trả lại, nó báo closing bao nhiêu? Có trừ thêm fee 3 từ cash sau return một lần nữa không?

### Bài 4 — Return khoản thu

Cash đầu 300. Direct debit thu 180 đã được bank credit. Sau đó bank trả/reclaim khoản thu 180 và ghi fee 2 doanh nghiệp chịu. Cần chi 350; mức đệm 50. Không có nguồn khác.

Tính cash sau return, projected sau chi, hai loại gap. Phải thu gốc 180 và fee cần được hiểu riêng ra sao? Có tự đưa lại inflow 180 vào ngay ngày cần chi không?

### Bài 5 — Tổng nhóm đủ, account chi thiếu

Account A available 100, account B 300, cùng VND nhưng không có bằng chứng chuyển từ B sang A trước thời điểm cần chi. Payment từ A cần 250, không có overdraft và mục tiêu chỉ không âm.

Tính tổng nhóm và gap riêng A nếu thực hiện payment. Có thể dùng tổng nhóm để kết luận A đủ tiền không? Nêu dữ liệu bổ sung cần có nếu muốn xét phương án chuyển.

### Bài 6 — Opening đã gồm actual nhưng extract giữ forecast cũ

Opening available 600 đã gồm một khoản thu actual 200. Extract còn một forecast receivable +200 cho cùng khoản, đồng thời thêm actual bank flow +200 đó như một inflow sau opening. Cần chi 500, không có flow mới khác.

Tính projected sai theo extract và projected đúng basis. Số bị nâng quá cao là bao nhiêu? Cần kiểm tra gì thay vì xóa mọi dòng amount 200?

### Bài 7 — Ba balance type khác nhau

Bank ledger 800, value date balance 500 vì có inflow 300 giá trị ngày sau. Available bank xác nhận 450 do thêm hold 50 theo dữ kiện. Cần chi 600, mức đệm 50.

Nếu dùng ledger hoặc value date balance thay available, mỗi cách báo projected và gap giữ đệm ra sao? Tính projected/gap đúng theo available. Có được mặc định value date balance bằng available không?

### Bài 8 — Chỉ một item trong batch bị return

Batch có P1 trả invoice 100 và P2 trả invoice 200. Bank đã debit tổng 300. Sau đó bank trả về 198, có original reference xác định thuộc P2 và fee 2 doanh nghiệp chịu. P1 thành công, không có return của P1.

Yêu cầu nêu invoice/obligation nào cần mở lại, amount bao nhiêu; P1 có được reset theo P2 không? Có ghi return 200 thay cho 198 hoặc giảm nghĩa vụ P2 còn 198 không? Cần làm gì nếu cùng return notification được gửi lại?

## 17. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Cần available/source/time và điều kiện ngân hàng |
| 2 | Đúng | Các ngày có vai trò khác nhau |
| 3 | Sai | Chưa debit thì không tự có cash refund |
| 4 | Đúng | Cash quay lại không tự giải quyết nghĩa vụ |
| 5 | Sai | Return khoản thu có thể là cash outflow |
| 6 | Đúng | Clearing xử lý xong không đồng nghĩa invoice đã được trả thành công |
| 7 | Sai | Mức đệm làm mục tiêu khác, ví dụ thiếu 100 về 0 nhưng 200 để giữ 100 |
| 8 | Sai | Timing trong ngày/horizon có thể tạo gap |

### Đối chiếu Bài 2

~~~text
Projected cũ = 450 + 250 - 600 = 100
Projected D đúng nếu trả đủ = 450 - 600 = -150
Gap về 0 = 150
Gap giữ đệm 75 = 75 - (-150) = 225
~~~

Sau rejected không có debit, actual available vẫn 450 theo dữ kiện và nghĩa vụ 600 chưa trả. Không gọi actual là -150; -150 là projected nếu thực hiện đủ nhu cầu.

D+2 có available 700 trước trả; trả 600 còn 100, trên mức đệm 75 là 25. Không post thêm bank main +250 chỉ vì đến value date nếu khoản đã được booking/ghi nhận trước đó; kiểm tra đúng logic balance/source.

### Đối chiếu Bài 3

~~~text
Cash sau return = 800 - 300 + 297 = 797
Projected đủ nghĩa vụ = 797 - 600 - 300 = -103
Gap về 0 = 103
Gap giữ đệm 100 = 203
~~~

Forecast bỏ retry báo 797 - 600 = 197, cao hơn đúng projected 300. Cash 797 đã bao gồm tác động net fee 3, không trừ thêm 3 nếu không có phí mới.

Invoice gốc cần trả lại 300; return 297 và fee 3 là cầu nối, không tạo invoice mới 300.

### Đối chiếu Bài 4

~~~text
Cash sau return = 300 + 180 - 180 - 2 = 298
Projected sau chi = 298 - 350 = -52
Gap về 0 = 52
Gap giữ đệm 50 = 102
~~~

Phải thu 180 cần được phản ánh lại qua quy trình tương ứng; fee 2 là chi phí riêng theo dữ kiện. Ngày thu lại phải có căn cứ mới, không tự đưa +180 vào ngày cần chi để hết âm.

### Đối chiếu Bài 5

Tổng nhóm 100 + 300 = 400. Riêng A, projected 100 - 250 = -150, gap về 0 là 150.

Tổng nhóm không chứng minh A đủ. Muốn xét chuyển cần đúng ownership/quyền thực hiện theo quy trình, source account/currency, thời điểm có hiệu lực, cutoff, phí nếu có và trạng thái chuyển đã được xác minh. Không gán amount B vào available A trong báo cáo như thể đã có tiền.

### Đối chiếu Bài 6

~~~text
Projected sai = 600 + 200 + 200 - 500 = 500
Projected đúng = 600 - 500 = 100
Nâng quá cao = 400
~~~

Cả forecast cũ và actual flow được thêm đều đã trùng với khoản nằm trong opening theo dữ kiện. Cần kiểm tra opening timestamp/basis, source reference, flow date/certainty/lifecycle và reconciliation/profile.

Không xóa mọi row amount 200: giao dịch khác nhau có thể cùng số tiền. Phải theo quan hệ nghiệp vụ đã xác minh.

### Đối chiếu Bài 7

| Basis dùng | Projected sau chi 600 | Gap giữ đệm 50 |
|---|---:|---:|
| Ledger 800 | 200 | 0 |
| Value date 500 | -100 | 150 |
| Available đúng theo dữ kiện 450 | -150 | 200 |

Value date và available chênh 50 do hold đã được cho. Không mặc định chúng bằng nhau hoặc bỏ hold để forecast tốt hơn.

Chênh ledger→value là 300 do ngày giá trị; chênh value→available là 50 do hold. Cần phân loại hai nguyên nhân riêng.

### Đối chiếu Bài 8

P2/invoice 200 cần được xử lý mở lại nghĩa vụ 200 theo quy trình. P1 invoice 100 đã thành công và không được reset chỉ vì cùng batch.

Cash return thực là 198; fee 2 doanh nghiệp chịu riêng. Không ghi bank return thành 200, không tự giảm nghĩa vụ 200 thành 198.

Khi notification lặp, nhận diện cùng bank event/original reference và document hiện có; không tạo lại cash credit, fee hoặc công nợ. Giữ log lần nhận nhưng chỉ một tác động kinh tế cho cùng return.

## 18. Kết quả cần bàn giao

Một kết luận truy nguyên tốt cần nối được số thiếu với balance basis, ngày hiệu lực, payment outcome, công nợ và forecast. Phải ghi rõ amount thiếu theo mục tiêu nào và tại tài khoản/currency/mốc nào.

Ca A thiếu nguồn để thực hiện 700 trong D vì 300 chỉ có hiệu lực D+1; actual sau rejected không âm nhưng invoice vẫn chưa được trả. Ca B cash 498 sau return là đúng, song cần đưa nghĩa vụ 200 trở lại forecast để thấy projected D3 -52. Ca C cho thấy return khoản thu có thể làm nguồn thực giảm và phải thu mở lại. Các ca được giữ độc lập; chỉ kết luận đã xử lý khi bằng chứng, số dư, nghĩa vụ và forecast sau sửa nhất quán.

