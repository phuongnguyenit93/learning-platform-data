# Phân biệt số dư sổ cái, số dư ngân hàng và tiền khả dụng theo ngày giá trị

## 1. Ba câu hỏi khác nhau cần ba loại bằng chứng

Một báo cáo G/L có số dư tiền gửi 800 triệu, sao kê ngân hàng ghi 1.090 triệu, còn số tiền khả dụng chỉ là 740 triệu. Ba con số có thể cùng đúng nếu chúng phản ánh các cơ sở ngày, nguồn dữ liệu và trạng thái xử lý khác nhau.

Người làm SAP Functional không nên bắt đầu bằng yêu cầu “làm cho ba số bằng nhau”. Trước hết cần biết từng số đang trả lời câu hỏi nào:

- **Số dư sổ cái của doanh nghiệp:** doanh nghiệp đã ghi nhận bao nhiêu trên các tài khoản kế toán, trong ledger, loại tiền và kỳ đã chọn?
- **Số dư ngân hàng:** ngân hàng đang báo số dư nào cho tài khoản, tại thời điểm nào, theo loại balance nào?
- **Tiền khả dụng:** theo bằng chứng và điều kiện áp dụng, phần tiền nào thực sự sẵn để sử dụng tại ngày/thời điểm cần xem?

Ngày giá trị giúp giải thích khi nào một dòng tiền có hiệu lực về mặt giá trị trong ngữ cảnh ngân hàng hoặc báo cáo cash management. Tuy nhiên, số dư tính theo ngày giá trị không tự bao hàm mọi khoản giữ tiền, điều kiện giải ngân, hạn mức hoặc giao dịch chưa phản ánh.

Bài tập trung vào FI-GL, dữ liệu sao kê và Cash and Liquidity Management trong SAP. Mục tiêu là phân biệt, đối chiếu và truy nguyên; không hướng dẫn quyết định đầu tư, vay vốn hay chuyển tiền thực tế.

Các mã tài khoản, company code và con số đều là dữ liệu học tập. Điều kiện khả dụng trong từng ca được nêu rõ, không phải quy tắc chung của mọi ngân hàng.

## 2. Số dư G/L của doanh nghiệp

### 2.1. Định nghĩa và cơ sở tính

Số dư G/L được hình thành từ số dư đầu và các bút toán đã ghi nhận trong phạm vi kế toán. Với tài khoản tài sản tiền gửi, bài dùng quy ước Nợ dương, Có âm:

~~~
Số dư G/L cuối = Số dư đầu
                + Phát sinh Nợ
                − Phát sinh Có
~~~

Con số này phụ thuộc company code, ledger, fiscal year/period, posting date, tài khoản và currency type. Nó phản ánh việc ghi sổ của doanh nghiệp, không trực tiếp là xác nhận ngân hàng cho phép chi đúng bằng số đó.

Chọn đúng chức năng số dư và line items; tài liệu [Display G/L Account Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/7a0c8054747b053de10000000a441470.html) là một tham chiếu theo phạm vi sản phẩm tương ứng. Không coi mọi app hoặc edition có cùng bộ trường và biến thể.

### 2.2. Tài khoản tiền gửi chính khác tài khoản trung gian

Trong một mô hình thanh toán điển hình, chứng từ thanh toán có thể ghi vào tài khoản trung gian trước khi sao kê cập nhật tài khoản tiền gửi chính. Vì vậy, phải nói rõ đang xem:

- Riêng main bank G/L/bank reconciliation account.
- Các tài khoản thanh toán đi/thu vào đang chờ đối chiếu.
- Hay một nhóm tài khoản tiền được cộng theo định nghĩa báo cáo.

Ví dụ, main bank G/L là Nợ 800 và tài khoản trung gian thanh toán đi là Có 150. Tổng có dấu của hai tài khoản là 650. Không gọi riêng cả 800 và 650 là “số dư ngân hàng” mà không giải thích phạm vi.

Số dư trung gian thể hiện một trạng thái kế toán cần truy nguyên. Nó có thể liên quan lệnh chưa gửi, lệnh đang xử lý, chưa nhập sao kê hoặc khoản bị từ chối chưa xử lý lại. Không mặc định toàn bộ số dư đó là tiền đã ra ngân hàng.

### 2.3. Một G/L không nhất thiết chỉ đại diện một tài khoản ngân hàng

Một số thiết kế dùng một bộ G/L cho từng house bank account; thiết kế khác cho phép nhiều bank accounts dùng chung bank reconciliation account và các subaccounts phù hợp. SAP mô tả hai cách trong [Define G/L Accounts for Payment Processes, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/5c1eb2ea64bb425abd373c98c96db0c1.html?locale=en-US).

Do đó, không so toàn bộ số dư G/L dùng chung với sao kê của riêng một tài khoản. Cần bank account identity, house bank/account ID và các chiều dữ liệu thực tế để xác định phần thuộc tài khoản đang kiểm.

Nếu báo cáo chỉ cung cấp tổng G/L mà không có cách tách bank account liên quan, người kiểm tra phải bổ sung nguồn chi tiết. Không chia tổng theo tỷ lệ tùy ý để tạo số dư cho từng ngân hàng.

## 3. Số dư ngân hàng: cần đọc loại balance, không chỉ đọc số tiền

### 3.1. “Ledger balance” có thể là số của ngân hàng

Đây là điểm dễ nhầm khi đối chiếu SAP:

- “G/L balance” trong kế toán doanh nghiệp là số trên sổ cái của doanh nghiệp.
- “Closing ledger balance” trong một báo cáo số dư tài khoản ngân hàng có thể là số dư đóng ngày do ngân hàng gửi.

Hai nơi cùng dùng từ ledger nhưng không cùng nguồn và không tự cùng thời điểm cập nhật.

[Manage Bank Account Balances, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html?locale=en-US&state=PRODUCTION&version=2608.500) phân biệt closing ledger balance do ngân hàng báo, closing value date balance và closing available balance. Khi trích xuất, phải giữ trường balance type và nguồn dữ liệu bên cạnh amount.

### 3.2. Các cách trình bày cần tách

| Chỉ tiêu dùng trong bài | Câu hỏi nó trả lời | Không tự chứng minh |
|---|---|---|
| G/L của doanh nghiệp | Đã ghi sổ bao nhiêu đến posting cutoff? | Ngân hàng đã ghi nhận và cho phép dùng đủ số đó |
| Số dư ngân hàng theo ghi sổ/booked | Ngân hàng đã đưa giao dịch vào số dư theo quy ước báo cáo nào? | Mọi khoản ghi Có đều sẵn dùng ngay |
| Số dư ngân hàng theo ngày giá trị | Phần số dư có hiệu lực giá trị cho ngày đang xét là bao nhiêu? | Không còn hạn chế hoặc khoản giữ tiền |
| Available balance do ngân hàng báo | Ngân hàng báo số sẵn dùng tại thời điểm nào? | Số đó còn nguyên ở thời điểm ra quyết định sau đó |
| Cash position dự tính | Theo nguồn và giả định đã chọn, tiền sẽ ở mức nào? | Ngân hàng đã xác nhận mọi dòng dự báo |

Bảng này là cách phân loại làm việc. Khi một ngân hàng dùng tên gọi khác, đọc định nghĩa trong thông điệp/hợp đồng/kênh báo cáo, không chỉ dịch tên sang tiếng Việt rồi áp cùng công thức.

### 3.3. Closing balance và intraday balance

Số dư cuối ngày là ảnh chụp tại một mốc đóng ngày. Số dư trong ngày phản ánh một thời điểm khác, có thể đã bao gồm các biến động mới.

Không so “G/L đến cuối 30/09” với “số dư ngân hàng lúc 10:30 ngày 01/10” rồi gọi toàn bộ chênh lệch là lỗi tháng 9. Cần đưa cả hai về cùng mốc hoặc lập cầu nối các biến động giữa hai mốc.

Với dữ liệu trong ngày, lưu timestamp, ngày làm việc, múi giờ và nguồn. “Latest” nghĩa là bản mới nhất trong nguồn đang có; nó không bảo đảm ngân hàng vừa cập nhật trong vài giây gần nhất.

### 3.4. Kiểm dấu và tiền tệ

Trong toàn bài, tiền vào tài khoản doanh nghiệp là dương, tiền ra là âm. Khi đọc format ngân hàng, phải chuyển credit/debit indicator theo đúng nghĩa của message về quy ước này. Nhãn Nợ/Có của báo cáo ngân hàng không được dùng máy móc như nhãn Nợ/Có trong sổ doanh nghiệp.

Ví dụ, ngân hàng ghi Có tài khoản tiền gửi của doanh nghiệp là tiền vào; trên sổ doanh nghiệp, việc tăng tài sản tiền gửi thường là Nợ. Nếu đảo dấu sai, một khoản thu 100 có thể tạo chênh lệch giả 200.

Giữ cả bank account currency và currency type trong SAP. Tài khoản ngân hàng 10.000 USD không được so trực tiếp với số dư quy đổi VND rồi gọi phần tỷ giá là chênh tiền thiếu. Trước hết kiểm số lượng tiền trong cùng currency, sau đó kiểm lớp quy đổi/định giá riêng.

## 4. Ngày hạch toán, ngày ngân hàng ghi sổ và ngày giá trị

### 4.1. Ba loại ngày có chức năng khác nhau

| Ngày | Nguồn/ý nghĩa | Dùng trong câu hỏi nào? |
|---|---|---|
| Posting date của doanh nghiệp | Ngày ghi sổ FI theo kỳ kế toán | Số dư G/L tại ngày/kỳ nào? |
| Booking date của ngân hàng | Ngày ngân hàng đưa giao dịch vào sổ/tài khoản theo báo cáo | Khoản nào đã được ngân hàng ghi nhận? |
| Value date | Ngày hiệu lực giá trị của dòng tiền trong ngữ cảnh ngân hàng/báo cáo | Dòng tiền ảnh hưởng số dư theo giá trị vào ngày nào? |
| Requested execution date | Ngày đề nghị thực hiện lệnh | Có phải dòng tiền đã được thực hiện hay mới là yêu cầu? |
| Due/expected date | Ngày đến hạn hoặc dự kiến thu/chi | Dự báo dòng tiền, chưa tự là tiền đã có |
| Snapshot/available-at time | Mốc ảnh chụp hoặc thời điểm số dư được cung cấp | Bằng chứng còn mới đến đâu? |

Một khoản thu có thể được ngân hàng booking ngày 30/09 nhưng value date là 01/10. Một phí ngân hàng có thể đã booking và value date 30/09 nhưng doanh nghiệp nhập sao kê ngày 01/10, nên G/L tại bản trích trước đó còn thiếu phí.

Ngày đến hạn hóa đơn cũng không tự là ngày tiền về tài khoản. Trong dự báo, có thể dùng ngày kỳ vọng được suy từ dữ liệu nguồn và quy tắc; cần gắn nhãn kỳ vọng thay vì xác nhận.

### 4.2. Cơ sở tính theo ngày giá trị

Khi có giao dịch đã nằm trong booked balance nhưng value date còn ở tương lai, số dư theo ngày giá trị của ngày hiện tại cần loại ảnh hưởng chưa có hiệu lực.

SAP minh họa việc loại các bank statement items có value date sau statement date, kể cả item từ sao kê trước, trong phần tính value date balance. Xem [Check Bank Account Balances, Best Practices J78](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-se/check-bank-account-balances).

Với quy ước tiền vào dương, tiền ra âm, công thức làm việc cho tình huống này là:

~~~
Số dư theo giá trị tại D
  = Booked/ledger balance tại D
    − Tổng có dấu của các khoản đã booked nhưng value date > D
~~~

Phải dùng tổng có dấu. Loại một khoản thu tương lai là trừ số dương; loại một khoản chi tương lai là trừ số âm, tức cộng lại ảnh hưởng đã bị giảm trong booked balance.

Ví dụ độc lập:

| Thành phần | Giá trị |
|---|---:|
| Booked balance cuối ngày | 900 |
| Khoản thu đã booked, value date tương lai | +200 |
| Khoản chi đã booked, value date tương lai | −50 |
| Tổng có dấu phần chưa hiệu lực | +150 |
| Số dư theo giá trị | 900 − 150 = 750 |

Không tính 900 − 200 − 50 = 650; cách đó xử lý sai dấu của khoản chi −50.

Công thức này mô tả phép điều chỉnh theo ngày giá trị trong phạm vi đã nêu. Nó không phải công thức tổng quát cho mọi available balance do ngân hàng cung cấp.

### 4.3. Không chỉ đọc các item của sao kê cuối cùng

Giả sử sao kê ngày 29/09 có một khoản thu value date 02/10. Đến sao kê 30/09, khoản ấy vẫn nằm trong ledger balance nhưng chưa đến value date. Nếu chỉ tìm future-dated items trong sao kê 30/09, bạn có thể bỏ sót khoản từ ngày trước.

Vì vậy, cần xem lịch sử các item chưa có hiệu lực tại ngày chốt và cách hệ thống đã tính adjustment. Không tự tính lại bằng một file xuất thiếu lịch sử rồi kết luận tính toán SAP sai.

### 4.4. Lịch làm việc và thời điểm yêu cầu

Một dự báo trả vào ngày nghỉ có thể được dịch theo calendar hoặc quy tắc của profile. Requested execution date không bảo đảm value date cuối cùng giống hệt khi có cut-off, ngày nghỉ hoặc ngân hàng xử lý khác dự kiến.

Không sửa posting date của chứng từ chỉ để báo cáo cash position chuyển sang một cột khác. Trước tiên xác định có sai ngày nghiệp vụ thật hay chỉ chọn sai date basis/profile của báo cáo.

## 5. Tiền khả dụng không chỉ là số dư theo ngày giá trị

### 5.1. Xác định ai cung cấp con số khả dụng

Có ít nhất ba nguồn có thể được gọi là “available” trong trao đổi công việc:

1. Available balance do ngân hàng báo.
2. Một dòng available balance được hệ thống tạo hoặc sao chép theo logic ứng dụng.
3. Tiền được bộ phận ngân quỹ coi là có thể bố trí sau khi xét hạn mức và các khoản đã dành.

Phải đặt tên khác nhau trong hồ sơ. Một dòng cùng số tiền không chứng minh chúng cùng nguồn hoặc cùng độ chắc chắn.

SAP nêu rằng khi sao kê không cung cấp closing available balance, ứng dụng có thể tạo giá trị này bằng cách sao chép value date balance. Vì vậy, thấy một dòng Available trong SAP chưa đủ để khẳng định ngân hàng đã gửi riêng số đó; cần kiểm nguồn và chi tiết theo [Manage Bank Account Balances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html?locale=en-US&state=PRODUCTION&version=2608.500).

### 5.2. Những yếu tố có thể làm khả dụng khác booked balance

Tùy thỏa thuận và loại tài khoản, ngân hàng có thể xét tiền chưa được giải phóng, giao dịch đang chờ, khoản giữ chỗ, hạn chế sử dụng và hạn mức được phép. Đây là các yếu tố cần xác minh, không phải công thức cộng/trừ mặc định.

Ngân hàng TD minh họa sự khác biệt giữa posted balance và available balance do pending transactions/holds trong [Available Balance vs Posted Balance](https://www.td.com/us/en/personal-banking/learning/money-management/available-balance-vs-posted-balance). Tài liệu đó là ví dụ từ sản phẩm ngân hàng; không áp nguyên các điều kiện sản phẩm cá nhân cho tài khoản doanh nghiệp ở ngân hàng khác.

Nếu một khoản giữ tiền đã được ngân hàng phản ánh trong available balance, không trừ lại lần thứ hai. Nếu một lệnh chưa gửi mới chỉ có ở SAP, ngân hàng có thể chưa trừ khoản đó; khi lập kế hoạch phải nhận diện nó là nghĩa vụ ngoài số đã được ngân hàng tính.

### 5.3. Hạn mức thấu chi không phải tiền gửi đã có

Hạn mức là khả năng tài trợ trong các điều kiện được xác nhận, không tự tạo thêm tài sản tiền gửi trên G/L. Khi chưa sử dụng, không hạch toán tăng tiền chỉ vì hạn mức được duyệt.

Ví dụ riêng: ngân hàng báo available 400, xác nhận còn hạn mức được sử dụng 100 nhưng con số 400 chưa bao gồm phần này. Khả năng chi xét theo giả định đó có thể là 500 trước các ràng buộc khác. Nếu available 400 đã bao gồm 100 hạn mức, cộng thêm lần nữa thành 500 là sai.

Khi kiểm, cần biết hạn mức thuộc tài khoản/currency nào, còn hiệu lực không, đã sử dụng bao nhiêu và báo cáo có bao gồm chưa. Không lấy hạn mức của tài khoản A bù vào khả dụng tài khoản B khi chưa có cơ chế thực hiện và căn cứ phù hợp.

### 5.4. Ngưỡng dự phòng nội bộ là một lớp quyết định riêng

Ngân hàng có thể cho dùng 740 nhưng doanh nghiệp đặt ngưỡng giữ tối thiểu 100 cho vận hành. Khi đó, phần có thể bố trí theo chính sách nội bộ là 640 trong giả định đơn giản, không làm bank available balance đổi thành 640.

Giữ riêng hai chỉ tiêu: ngân hàng cho phép dùng bao nhiêu và doanh nghiệp cho phép bố trí bao nhiêu. Không sửa số ngân hàng nhập vào SAP để thể hiện một quy tắc quản trị nội bộ.

## 6. Chọn đúng góc nhìn trong SAP Cash Management

### 6.1. Cash position và bank account balances khác nguồn tính

Cash Flow Analyzer tổng hợp cash positions, liquidity forecasts và actual cash flows từ các nguồn được tích hợp vào One Exposure from Operations. Tài liệu [Cash Flow Analyzer, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html) lưu ý dùng Short-Term Cash Positioning khi cần số dư tài khoản dựa trên bank statements.

Do đó, hai báo cáo khác số không tự là lỗi. Một báo cáo có thể bắt đầu từ số dư ngân hàng, báo cáo khác đang tổng hợp các flows đã được tạo từ chứng từ. Cần đọc nguồn, profile và phạm vi trước khi so.

| Nhu cầu | Nguồn/chức năng nên kiểm | Điểm cần giữ |
|---|---|---|
| Kiểm số tiền đã ghi sổ kế toán | G/L balances và G/L line items | Ledger, tài khoản, posting date, currency type |
| Kiểm ngân hàng đã báo gì | Bank statement/bank account balances | Bank account, balance type, statement date và nguồn |
| Kiểm khả dụng trong ngày | Dữ liệu intraday/instant nếu triển khai | Available-at time và loại số dư |
| Phân tích vị thế và dự báo | Cash position/forecast phù hợp | Số dư nền, nguồn flows, date basis và profile |
| Giải thích một dòng tổng | Cash flow item details và chứng từ nguồn | Source application, reference, certainty và trạng thái |

Không đọc một cột forecast của Cash Flow Analyzer như một xác nhận ngân hàng về số tiền rút được ngay. Ngược lại, số dư ngân hàng hiện tại không chứa đầy đủ mọi khoản phải chi trong những ngày tới.

### 6.2. Profile có thể làm kết quả thay đổi

Một cash position profile có thể quyết định loại số dư, opening/closing view, hierarchy, việc đưa overdue vào kỳ đầu, lịch dịch ngày, loại tiền hiển thị và các bộ lọc.

Các tùy chọn này được mô tả trong [Define Cash Position Profiles, SAP S/4HANA 2025 FPS01](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/14818f57547d4dd8b32302379c2df348.html). Khi thực hành Public Edition 2608 hoặc edition khác, kiểm profile và giao diện thực tế của release đó.

Ví dụ, hai người cùng xem ngày 30/09 nhưng một người có Include Overdue và người kia không có. Khoản chi quá hạn 80 có thể làm số kỳ đầu khác nhau. Chênh lệch đó không tự chứng minh thiếu dữ liệu; trước hết kiểm cách profile đưa khoản quá hạn vào phép tính.

Tương tự, báo cáo Balance View thể hiện số dư không được so trực tiếp với Delta View chỉ thể hiện biến động kỳ. Cần nối opening + delta = closing trong cùng phạm vi.

### 6.3. Available trong ngày và dấu thời gian

Public Edition 2608 bổ sung current available balance từ intraday statements hoặc instant balances. Khi có nhiều bản trong ngày, dữ liệu hiển thị theo timestamp mới nhất; cột Available At cho biết mốc ngân hàng cung cấp. Xem [New Balance Type Current Available Balance](https://help.sap.com/docs/PRODUCTS/ee9ee0ca4c3942068ea584d2f929b5b1/fe35a4b44c934677bb6ef041d7859668.html).

Khả năng này cần được hỗ trợ/kích hoạt và có nguồn dữ liệu thực. Không giả định mọi hệ thống cũ hoặc mọi bank account đã có số khả dụng tức thời.

Ví dụ, báo cáo mở lúc 15:00 nhưng Available At là 09:10. Ghi chú đúng là “khả dụng 09:10 theo nguồn đang có”, không phải “khả dụng 15:00”. Nếu từ 09:10 đến 15:00 đã có lệnh chi, phải xác định chúng có được phản ánh trong bản số dư hay chưa.

### 6.4. Forecast không phải một lớp cộng thêm mãi mãi

Một nghĩa vụ có thể xuất hiện qua nhiều giai đoạn: đơn mua hàng, hóa đơn, lệnh thanh toán, dòng ngân hàng và actual cash flow. Chúng có thể là các biểu hiện tiếp nối của cùng một dòng tiền.

Không tự cộng toàn bộ PO + AP + payment + bank statement để tính tiền sẽ ra. Cần quy tắc cập nhật/thay thế, certainty, reconciliation và phạm vi chọn nguồn của hệ thống.

SAP cung cấp [Reconcile Cash Flows, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/eb100328e8464540b2616356eec2f62f.html) để nối bank statement flows với forecasted flows, giúp loại các dự báo đã được xác nhận khỏi phần cần xét tiếp. Đây là đối chiếu phục vụ cash position; không đồng nhất với clearing G/L hoặc clearing nhà cung cấp.

Nếu sao kê đã có khoản chi 150 và available balance nền đã trừ khoản ấy, giữ thêm forecast −150 sẽ làm thiếu tiền giả 150. Khi điều tra, kiểm trạng thái thay thế/reconciliation thay vì xóa dòng tổng trên báo cáo.

## 7. Ca số chính: bốn số dư khác nhau nhưng nối được

### 7.1. Phạm vi và dữ kiện

Company code L100 có một tài khoản ngân hàng A, currency VND. Đơn vị triệu VND. Trong ca học, main bank G/L được dùng riêng cho A; chọn ledger 0L và company code currency VND. Không có tỷ giá, tiền lãi, overdraft hoặc tài khoản khác.

Tại đầu ngày 30/09/2026, main G/L và booked balance ngân hàng đều là Nợ/dương 1.000. Không có khoản ngày giá trị tương lai từ sao kê trước.

Sao kê cuối ngày 30/09 có ba giao dịch:

| Mã | Nội dung | Booking date | Value date | Số tiền có dấu |
|---|---|---|---|---:|
| B1 | Khách hàng chuyển tiền vào | 30/09 | 01/10 | +300 |
| B2 | Chuyển tiền đi đã được ngân hàng ghi Nợ | 30/09 | 30/09 | −200 |
| B3 | Phí ngân hàng | 30/09 | 30/09 | −10 |

Tại bản trích G/L ban đầu, doanh nghiệp đã ghi nhận B2 nhưng chưa ghi B1/B3 vào main bank G/L. Kỳ kế toán liên quan còn mở trong giả định; cách ghi nhận bổ sung phải theo ngày và quy trình đã được phê duyệt.

Có thêm một lệnh chi P1 là 150 đã được FI hạch toán vào trung gian thanh toán đi nhưng chưa gửi ngân hàng; dự kiến thực hiện 01/10. Ngân hàng chưa đưa P1 vào booked hoặc available balance.

Ngân hàng báo riêng closing available balance 740 cho cuối 30/09. Theo điều kiện giả định của ca, khoản 300 chưa sẵn dùng trước 01/10 và còn 50 bị giữ. Không có hạn mức hoặc điều chỉnh khả dụng nào khác. Khoản giữ 50 đã được phản ánh trong số available 740.

### 7.2. Số dư G/L ban đầu là 800

~~~
Main G/L đầu ngày                         1.000
B2 đã ghi nhận                            (200)
Main G/L cuối ngày, bản trích ban đầu        800
~~~

Tài khoản trung gian của P1 có số dư Có 150. Vì P1 chưa tác động vào main G/L trong mô hình này:

| Phạm vi sổ cái ban đầu | Giá trị có dấu |
|---|---:|
| Riêng main bank G/L | 800 |
| Trung gian thanh toán đi của P1 | −150 |
| Tổng hai tài khoản theo định nghĩa ca học | 650 |

800 và 650 là hai chỉ tiêu kế toán có phạm vi khác nhau. Không dùng một trong hai để tự khẳng định ngân hàng đang cho phép chi bao nhiêu.

### 7.3. Ngân hàng booked balance là 1.090

~~~
Booked balance đầu ngày                   1.000
B1 được ngân hàng booking                   +300
B2 được ngân hàng booking                   (200)
B3 phí ngân hàng                             (10)
Booked balance cuối ngày                  1.090
~~~

Cầu nối main G/L với booked balance:

~~~
Main G/L ban đầu                             800
Cộng khoản thu B1 chưa ghi sổ                300
Trừ phí B3 chưa ghi sổ                       (10)
Booked balance ngân hàng                  1.090
Chênh lệch chưa giải thích                     0
~~~

Chênh 290 được giải thích bằng B1 và B3. Không cộng lệnh P1 −150 vào cầu nối này như một khoản ngân hàng đã ghi Nợ, vì đề cho P1 chưa gửi và chưa nằm trong booked balance.

Sau khi nghiệp vụ còn thiếu được ghi nhận đúng theo quy trình và chạy lại báo cáo cùng phạm vi, main G/L trong ca trở thành 1.090. Trung gian P1 vẫn là Có 150, nên tổng hai tài khoản lúc đó là 940.

### 7.4. Số dư theo ngày giá trị là 790

B1 +300 đã nằm trong booked balance nhưng có value date 01/10, sau ngày sao kê. Loại ảnh hưởng chưa hiệu lực tại 30/09:

~~~
Booked balance cuối 30/09                  1.090
Trừ B1 chưa đến value date                  (300)
Closing value date balance 30/09             790
~~~

Đây không phải bỏ mất khoản thu. Khoản thu đã có trong số ngân hàng booked, nhưng chưa góp vào số dư theo giá trị của ngày đang xét.

Không loại B2 −200 hoặc B3 −10 lần nữa; chúng đã có value date 30/09 và đã nằm trong mức 790.

### 7.5. Ngân hàng available balance là 740

Theo đúng điều kiện được cho:

~~~
Số dư theo ngày giá trị                      790
Phần giữ tiền đã được ngân hàng phản ánh      (50)
Available do ngân hàng báo                   740
~~~

Đây là cầu nối riêng của ca số. Ở ngân hàng khác, cách tính có thể khác; khi có số ngân hàng báo, cần kiểm định nghĩa và nguồn thay vì thay bằng một công thức tự nghĩ.

Nếu dùng 740 làm nền, không trừ lại 50 giữ tiền. Khoản đó đã được phản ánh. Lệnh P1 150 chưa nằm trong 740; nó là dòng cần xét thêm khi lập kế hoạch thực hiện theo ngày phù hợp.

### 7.6. Bảng tổng hợp tại cuối 30/09

| Chỉ tiêu | Số tiền | Cơ sở |
|---|---:|---|
| Main G/L trong bản trích ban đầu | 800 | Chưa ghi B1/B3 |
| Main G/L sau ghi nhận bổ sung trong ca | 1.090 | Đã có đủ B1/B2/B3 |
| Main G/L + trung gian P1 sau bổ sung | 940 | 1.090 − 150 theo phạm vi hai tài khoản |
| Bank booked balance | 1.090 | Giao dịch ngân hàng đã booking |
| Bank value date balance | 790 | Loại +300 có value date 01/10 |
| Bank available balance | 740 | Theo nguồn ngân hàng, đã xét giữ 50 |

Không cần tạo bút toán G/L giảm 350 chỉ để main G/L 1.090 bằng available 740. Phần 300 khác ngày giá trị và phần giữ 50 không tự là một khoản chi phí hoặc tiền mất.

Bút toán chỉ được thực hiện khi có nghiệp vụ kế toán cần ghi nhận; chênh lệch giữa hai chỉ tiêu có định nghĩa khác nhau không tự tạo ra nghiệp vụ đó.

## 8. Chuyển từ số dư hiện tại sang dự báo theo ngày giá trị

### 8.1. Đặt số dư nền đúng với các dòng sắp cộng

Tại cuối 30/09, dùng available 740 làm nền cho một bảng dự báo riêng. Giả định:

- Khoản B1 300 trở thành sẵn dùng ngày 01/10 đúng điều kiện đã cho.
- P1 150 sẽ thực hiện ngày 01/10; chưa được phản ánh trong số dư nền.
- Khoản giữ 50 tiếp tục tồn tại suốt kỳ dự báo.
- Ngày 02/10 dự kiến thu thêm 120 và chi thêm 400; đây là các khoản khác B1/P1.
- Không có dòng tiền, phí hoặc thay đổi khả dụng nào khác.

| Ngày | Nền đầu ngày theo bảng dự báo | Tăng khả dụng chưa nằm trong nền | Giảm khả dụng chưa nằm trong nền | Khả dụng cuối ngày dự tính |
|---|---:|---:|---:|---:|
| 01/10 | 740 | +300 B1 đến ngày hiệu lực | −150 P1 | 890 |
| 02/10 | 890 | +120 khoản thu khác | −400 khoản chi khác | 610 |

890 và 610 là số dự tính theo giả định, không phải số ngân hàng đã xác nhận cho hai ngày tương lai. Khi nhận dữ liệu thực tế, cập nhật hoặc đối chiếu phần dự báo thay vì cộng thêm một lớp actual lên trên số đã chứa cùng dòng tiền.

### 8.2. Vì sao không bắt đầu từ 1.090 rồi cộng thêm 300?

1.090 booked balance đã chứa B1 +300. Cộng lại 300 vào 01/10 mà không đổi cơ sở nền sẽ đếm đôi khoản thu.

Nếu bắt đầu từ value date balance 790 thì cần xét giữ tiền 50 theo đúng quy tắc khả dụng của ca. Nếu bắt đầu từ available 740 thì không xét giữ 50 thêm lần nữa. Mỗi nền cần một bộ adjustment tương thích.

| Nền | Đã chứa B1 ở mặt số tiền chưa? | Đã phản ánh giữ 50 chưa? | Rủi ro nếu dùng sai |
|---|---|---|---|
| Booked 1.090 | Có, dù value date tương lai | Không theo giả định ca | Cộng lại B1 |
| Value date 790 | Chưa tính B1 cho ngày 30/09 | Chưa | Bỏ qua giữ tiền |
| Available 740 | Chưa cho dùng B1 tại 30/09 | Có | Trừ giữ tiền hai lần |
| Tổng G/L 940 | Có B1, đồng thời đã có ảnh hưởng P1 ở trung gian | Không có đủ lớp ngân hàng | Trộn trạng thái kế toán với dòng khả dụng |

Tổng G/L 940 không thể được dùng như available rồi trừ P1 150 lần nữa nếu mục tiêu là kế hoạch không đếm đôi. Phải dựng lại phạm vi và trạng thái các thành phần.

### 8.3. Đến hạn không bằng chắc chắn thu được

Khoản thu dự kiến 120 có thể dựa vào ngày đến hạn hóa đơn hoặc cam kết của khách hàng. Nếu chưa có xác nhận dòng tiền, không gắn cùng độ chắc chắn với số ngân hàng đã báo.

Nên giữ source, expected/value date, certainty hoặc trạng thái nghiệp vụ và reference. Khi một khoản chậm thu, cập nhật giả định hoặc trình bày overdue theo đúng profile; không tự coi tiền đã đến chỉ vì ngày dự kiến đã trôi qua.

Đối với chi 400, cần biết đó là nghĩa vụ dự kiến, lệnh đã duyệt, lệnh đã gửi hay khoản ngân hàng đã giữ/trừ. Những giai đoạn này có thể đã được phản ánh trong số dư nền theo các cách khác nhau.

## 9. Số dư nhóm, cash pool và khả dụng tại từng tài khoản

### 9.1. Tổng dương không bảo đảm tài khoản cần chi có tiền

Giả sử hai tài khoản cùng currency: A khả dụng 100, B khả dụng 900. Nhóm có tổng 1.000, nhưng một lệnh 300 từ A không tự được thực hiện nếu chưa có chuyển tiền hoặc cơ chế tài trợ phù hợp.

Company code, chủ tài khoản, hạn chế sử dụng, currency và thời gian chuyển có thể làm việc bố trí tiền khác với cộng tổng. Không lấy số dư một công ty làm khả dụng cho công ty khác chỉ vì cùng xuất hiện trong hierarchy.

### 9.2. Cash pool là cấu trúc cần kiểm hiệu lực và phạm vi

SAP cho phép quản lý cash pool với header/subaccounts và thời gian hiệu lực, kể cả cấu trúc nhiều cấp hoặc nhiều currency trong phạm vi hỗ trợ. Xem [Manage Cash Pools, Version 2, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/f7a76f4160db4fe6914262fdd8787e10.html?locale=en-US&source=productlink-webassistant).

Khi cộng theo pool, cần tránh đếm vừa số dư header đã phản ánh cơ chế tập trung vừa cùng giá trị ở các subaccounts nếu nguồn báo cáo có quan hệ đó. Phải biết số đang là physical account balance, notional aggregation hay vị thế trong cấu trúc.

Không mặc định giao dịch nội bộ giữa hai tài khoản luôn có hiệu lực cùng thời điểm ở hai phía. Tiền có thể đã ra ở A nhưng chưa sẵn dùng ở B, tạo khoảng chuyển tiếp cần thể hiện trong phân tích theo ngày giá trị.

### 9.3. Quy đổi phục vụ báo cáo không tạo khả dụng bằng ngoại tệ khác

Có 10.000 USD và một số dư VND không nghĩa doanh nghiệp có thể dùng ngay tổng quy đổi để trả một lệnh EUR. Cần cơ chế chuyển đổi, thời điểm và điều kiện thực hiện nếu muốn dùng currency khác.

Trong báo cáo hợp nhất, ghi rõ display currency, exchange rate type và ngày tỷ giá. Khi đối chiếu số dư ngân hàng, quay về account currency để phân biệt lỗi số lượng tiền với khác biệt quy đổi.

## 10. Quy trình đối chiếu ba lớp số dư trên SAP

### Bước 1 — Đặt tên đầy đủ cho từng con số

Một dòng tổng nên có ít nhất: amount, currency, loại số dư, nguồn, ngày cơ sở và thời điểm trích xuất.

Ví dụ, viết “740 triệu VND, closing available do ngân hàng báo cho A, cuối 30/09” thay vì “tiền hiện có 740”. Cách đặt tên này giúp tránh so một số dư kế toán cuối kỳ với một số intraday mới hơn.

### Bước 2 — Xác nhận cùng tài khoản và phạm vi tổ chức

Đối chiếu bank account identity với house bank/account ID và G/L mapping. Kiểm tài khoản có dùng chung reconciliation account với tài khoản khác không.

Nếu tổng ở company code khác tổng riêng bank account, tách dữ liệu theo phạm vi trước khi tìm chứng từ thiếu. Với nhiều currency, đối chiếu theo account currency rồi kiểm phần quy đổi.

Không lấy số dư của một nhóm tài khoản trung gian cộng với main G/L rồi gọi đó là số ngân hàng gửi; cần giữ định nghĩa của nhóm.

### Bước 3 — Lấy số dư G/L và các khoản trung gian

Lấy đầu kỳ, phát sinh đến ngày chốt và số dư cuối của main G/L trong ledger/currency type đã chọn. Tách các khoản trung gian với khóa chứng từ và trạng thái hiện tại.

Nếu G/L khác sao kê, kiểm sao kê đã được nhập chưa, các item đã hạch toán/clearing đến đâu, có phí, lãi, khoản trả lại hoặc ghi sổ lùi ngày không.

Không dùng một bút toán bù tổng để ép cân. Phần thiếu phải được nối đến một nghiệp vụ cụ thể và xử lý đúng theo chứng từ.

### Bước 4 — Kiểm dữ liệu ngân hàng gốc

Đọc statement/account, ngày và kỳ sao kê, opening/closing balances, credit/debit indicator và các item. Với intraday hoặc API balance, đọc timestamp và balance type.

Đối chiếu cả tính liên tục: số dư cuối một ngày có nối với đầu ngày tiếp theo theo cùng loại số dư không? Nếu có file bổ sung hoặc điều chỉnh, phải biết bản nào thay thế bản nào.

Một bản import thành công không chứng minh đã có đủ mọi item hoặc đã xử lý kế toán hoàn tất. So log, số dòng và control totals theo format, rồi kiểm chứng từ được tạo.

### Bước 5 — Dựng cầu nối G/L với bank booked balance

Chia chênh lệch thành các nhóm không chồng lấn: ngân hàng đã ghi nhưng doanh nghiệp chưa ghi; doanh nghiệp đã ghi nhưng ngân hàng chưa phản ánh; khác cutoff/phạm vi; hoặc sai sót cần xử lý.

Với mỗi nhóm, ghi số tiền có dấu và reference. Không dùng một dòng “khác” bằng đúng phần chênh để tạo kết quả 0 mà không có bằng chứng.

Khi main G/L và nhóm trung gian có vai trò khác nhau, lập hai bảng kiểm riêng. Khoản đang ở trung gian không phải lúc nào cũng là một adjustment trực tiếp vào main G/L.

### Bước 6 — Dựng cầu nối booked với value date balance

Liệt kê các item đã nằm trong booked nhưng có value date sau ngày chốt. Giữ dấu và cả các item còn hiệu lực từ sao kê trước.

Kiểm phép tính bằng tổng chi tiết, không chỉ bằng tổng cuối. Một khoản +200 và một khoản −50 có tổng điều chỉnh +150; nếu bỏ một trong hai, có thể chưa thấy sai lớn nhưng cấu trúc theo ngày tương lai đã sai.

Nếu value date balance có dữ liệu khởi tạo hoặc điều chỉnh từ nguồn khác, cần kiểm riêng nguồn đó. Không mặc định mọi số đều được tính chỉ từ file sao kê đang mở.

### Bước 7 — Xác định available là reported hay derived

Kiểm ngân hàng có gửi available balance riêng không, SAP có sao chép value date balance không, hay số được nhập từ một nguồn quản trị khác.

Sau đó xác nhận hạn chế/holds và overdraft có được bao gồm chưa. Chỉ lập adjustment bổ sung khi biết nó chưa nằm trong nền.

Nếu không có thông tin cần thiết, kết luận đúng là chưa đủ bằng chứng về khả dụng thực tế tại thời điểm yêu cầu. Không dùng giá trị 0 thay cho thiếu dữ liệu; cũng không coi số khả dụng sao chép là xác nhận ngân hàng.

### Bước 8 — Nối báo cáo cash position với các flows nguồn

Dùng drill-down từ dòng tổng đến cash flow item. SAP mô tả khả năng xem nguồn và chứng từ gốc trong [Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html).

Kiểm source application, bank assignment, planning level/certainty, ngày và reconciliation status liên quan. Một chứng từ FI đã posted không có nghĩa mọi cách tổng hợp cash management đều phải đưa nó vào cùng nhóm và cùng ngày.

Với actual cash flow sau xử lý sao kê, SAP chỉ ra đường truy từ bank ledger document, value date và amount đến Cash Flow Analyzer/Check Cash Flow Items trong [KBA 3215652](https://userapps.support.sap.com/sap/support/knowledge/en/3215652). Dùng đường truy này để giải thích nguồn, không sửa planning level tùy tiện để đưa số vào báo cáo.

### Bước 9 — Kiểm profile, ngày cơ sở và dữ liệu trùng

So cùng profile hoặc ghi rõ khác biệt: opening/closing, balance/delta, overdue, forecast sources, reconciliation result, calendar và display currency.

Khi dự báo và actual cùng phản ánh một nghĩa vụ, kiểm quy tắc reconciliation/thay thế. Không cộng hai dòng chỉ vì chúng đến từ hai ứng dụng khác nhau.

Nếu dòng xuất hiện dưới Bank Account: Not Assigned, kiểm dữ liệu house bank/account ID và nguồn. [SAP KBA 3064742](https://userapps.support.sap.com/sap/support/knowledge/en/3064742) nêu tình huống thiếu các thông tin này làm bank account không được gán trong Cash Flow Analyzer. Việc rebuild/load phải được xem xét theo nguyên nhân và quy trình hỗ trợ, không chạy hàng loạt như bước chữa mọi chênh lệch.

### Bước 10 — Kết luận theo từng lớp

Một kết luận tốt có thể là:

“Main G/L còn thiếu phí 10 và khoản thu 300 trong bản trích ban đầu; sau xử lý, main G/L nối với bank booked 1.090. Value date balance là 790 do khoản thu 300 có ngày giá trị 01/10. Available do ngân hàng báo là 740, đã bao gồm giữ tiền 50. Lệnh chưa gửi 150 được xét riêng trong dự báo ngày 01/10.”

Không cần mọi dòng kết luận đều có cùng số. Cần không còn chênh lệch chưa giải thích trong phạm vi đã kiểm và nêu rõ dữ liệu nào vẫn còn là dự báo.

## 11. Bảng chẩn đoán các khác biệt thường gặp

| Dấu hiệu | Khả năng cần kiểm | Cách kiểm cụ thể | Kết luận/hành động phù hợp |
|---|---|---|---|
| G/L thấp hơn bank booked đúng một khoản thu | Ngân hàng đã ghi, doanh nghiệp chưa ghi | Statement item và posting status | Ghi nhận nghiệp vụ còn thiếu theo quy trình |
| G/L cao hơn booked đúng phí/lãi âm | Chưa ghi chi phí hoặc khác cutoff | Statement date, posting date và document | Xác định kỳ và hạch toán đúng nghiệp vụ |
| Main G/L khớp nhưng nhóm tiền không khớp | Có trung gian thanh toán/thu tiền | Tách main và clearing accounts | Giải thích trạng thái từng khoản trung gian |
| Booked khác value date balance | Có item giá trị tương lai | Tổng có dấu các item chưa hiệu lực | Dựng adjustment, không tạo bút toán bù |
| Chỉ tính sao kê cuối thì khác SAP | Bỏ item từ sao kê trước | Lịch sử item còn future-dated | Bổ sung đủ lịch sử |
| Available đúng bằng value date balance | Ngân hàng không gửi riêng và hệ thống sao chép | Nguồn balance và dữ liệu message | Không tự coi là bank-reported available |
| Available thấp hơn value date balance | Holds/hạn chế hoặc cách ngân hàng tính | Định nghĩa và thông tin ngân hàng | Tách lớp khả dụng, tránh trừ hai lần |
| Tiền đủ theo nhóm nhưng một lệnh bị thiếu tiền | Số dư không nằm ở tài khoản chi trả | Tách từng account/currency và cơ chế chuyển | Đánh giá khả năng bố trí ở đúng tài khoản |
| Forecast thấp bất thường sau nhận sao kê | Dự báo cũ và actual cùng bị tính | Reference và reconciliation | Loại ảnh hưởng trùng theo cơ chế hỗ trợ |
| Forecast cao bất thường ngày tiền về | Cộng khoản thu đã nằm trong booked nền | Kiểm thành phần số dư nền | Đổi nền hoặc adjustment nhất quán |
| Cash report có Bank Account: Not Assigned | Thiếu bank assignment | Source document, house bank/account ID | Xử lý nguồn/tích hợp sau khi xác định nguyên nhân |
| G/L có số nhưng cash report không có | Khác phạm vi, nguồn chưa tích hợp hoặc lọc | Cash flow item, profile và nguồn dữ liệu | Khoanh lớp gây thiếu, không mặc định mất tiền |
| Hai người cùng xem nhưng khác số | Khác profile, date basis hoặc timestamp | Lưu variant và thời điểm | Chạy cùng phạm vi để so |
| Chênh khi đổi display currency | Khác tỷ giá hoặc loại tiền | Account currency, currency type và rate | Tách chênh quy đổi với chênh tiền thực |
| Available intraday cũ hơn mong đợi | Nguồn chưa cập nhật hoặc integration trễ | Available At và inbound log | Ghi rõ mức độ cập nhật, không gắn nhãn real-time tùy ý |
| Tổng pool tăng sau chuyển nội bộ | Đếm hai phía hoặc khác thời điểm hiệu lực | Account hierarchy và reference | Kiểm phạm vi tổng, thời điểm và cash in transit |

Một chênh lệch có thể gồm nhiều nguyên nhân trái dấu. Ví dụ +300 khoản thu chưa ghi và −10 phí chưa ghi tạo tổng +290. Tìm thấy một dòng có số tiền gần 290 không đủ để dừng điều tra; phải chứng minh cấu trúc chi tiết.

### Các thao tác không giải quyết đúng nguyên nhân

Không nên sửa ngày giá trị chỉ để đưa tiền vào ngày mong muốn, sửa số dư ngân hàng gốc để bằng G/L, hoặc hạch toán khoản giữ tiền như chi phí khi chưa có nghiệp vụ tương ứng.

Cũng không xóa forecast bằng cách sửa dữ liệu nguồn ngoài quy trình chỉ để báo cáo đẹp hơn. Cần biết dòng đó đã được actual thay thế chưa, còn nghĩa vụ thực không và chức năng nào quản lý sự thay thế.

## 12. Bài thực hành độc lập

### 12.1. Phạm vi và dữ liệu

Company code L200 có tài khoản ngân hàng Z bằng VND. Đơn vị triệu VND. Chọn ledger 0L và main G/L riêng cho tài khoản này. Tất cả số tiền kế toán được xét trong cùng currency; không có tỷ giá hoặc hạn mức thấu chi.

Đầu ngày 18/11/2026, main G/L và bank booked balance cùng là 600. Không có item ngày giá trị tương lai từ sao kê trước.

Sao kê cuối 18/11:

| Mã | Nội dung | Booking date | Value date | Tiền vào/(ra) |
|---|---|---|---|---:|
| Z1 | Khoản chi đã thực hiện | 18/11 | 18/11 | −140 |
| Z2 | Khoản thu đã booking | 18/11 | 19/11 | +220 |
| Z3 | Phí ngân hàng | 18/11 | 18/11 | −5 |
| Z4 | Khoản chi đã booking, hiệu lực giá trị sau | 18/11 | 20/11 | −30 |

Trong bản trích G/L ban đầu, doanh nghiệp chỉ đã ghi Z1 vào main G/L. Z2, Z3 và Z4 chưa được ghi nhận tại bản trích đó. Kỳ liên quan còn mở theo giả định.

Có thêm P-Z là lệnh chi 100 đã hạch toán vào trung gian thanh toán đi nhưng chưa gửi ngân hàng. Ngân hàng chưa phản ánh lệnh này trong bất kỳ số dư nền nào của đề; dự kiến thực hiện 19/11.

Sao kê được nhập SAP không chứa available balance riêng. Hệ thống tạo dòng Available bằng cách sao chép value date balance. Một nguồn ngân hàng khác được xác minh cho cùng mốc cuối 18/11 báo available 415. Theo quy tắc được cho, phần chênh so với value date balance là khoản giữ tiền 40; không có yếu tố khả dụng nào khác.

Dự báo từ cuối 18/11 sử dụng các giả định:

- Z2 +220 trở thành sẵn dùng ngày 19/11.
- P-Z −100 sẽ thực hiện ngày 19/11 và chưa bị trừ trong nền.
- Ngày 20/11, khoản giữ 40 được giải phóng; đây là thay đổi khả dụng, không phải khoản thu tiền mới.
- Z4 −30 có hiệu lực giá trị ngày 20/11.
- Ngày 20/11 có thêm một khoản chi khác −180.
- Không có biến động khác; các ngày và điều kiện trên được giữ nguyên trong bài tập.

### 12.2. Yêu cầu tự làm

1. Tính main G/L ban đầu tại cuối 18/11 và bank booked balance.
2. Dựng cầu nối G/L với bank booked theo các nghiệp vụ chưa ghi.
3. Tính value date balance tại 18/11, chú ý dấu của Z4.
4. Tính dòng Available được SAP tạo từ sao chép; phân biệt nó với available 415 do nguồn ngân hàng báo.
5. Sau khi doanh nghiệp ghi nhận đủ các nghiệp vụ sao kê trong giả định, tính main G/L và tổng main + trung gian P-Z. Vì sao tổng đó không tự là available?
6. Dùng available ngân hàng 415 làm nền, tính khả dụng cuối 19/11 và 20/11 theo dự báo.
7. Chỉ ra lỗi nếu người dùng trừ 40 giữ tiền lần nữa từ nền 415, hoặc cộng Z2 220 vào nền bank booked mà không điều chỉnh cơ sở.
8. Viết kết luận ngắn về các loại số dư và bằng chứng cần giữ.

Hãy tự lập bảng theo từng ngày trước khi đọc đáp án. Không coi việc dòng Available trong SAP có số là bằng chứng ngân hàng đã cung cấp riêng con số đó.

## 13. Đáp án và diễn giải

### 13.1. Số dư G/L ban đầu và số ngân hàng booked

~~~
Main G/L ban đầu cuối 18/11 = 600 − 140 = 460

Bank booked cuối 18/11
  = 600 − 140 + 220 − 5 − 30
  = 645
~~~

Chênh lệch 185 được giải thích:

~~~
Main G/L ban đầu                                  460
Z2 thu chưa ghi                                   +220
Z3 phí chưa ghi                                     −5
Z4 chi chưa ghi                                    −30
Bank booked                                       645
Chênh lệch chưa giải thích                           0
~~~

P-Z −100 chưa nằm trong bank booked và trong mô hình không tác động main G/L ở bước này. Không đưa nó vào cầu nối như một khoản ngân hàng đã ghi Nợ.

### 13.2. Số dư theo ngày giá trị

Tại 18/11, Z2 +220 và Z4 −30 đã booked nhưng chưa đến value date. Tổng có dấu phần này là +190.

~~~
Value date balance 18/11
  = 645 − [220 + (−30)]
  = 645 − 190
  = 455
~~~

Một cách kiểm khác:

~~~
600 đầu ngày − 140 đã hiệu lực − 5 phí đã hiệu lực = 455
~~~

Nếu tính 645 − 220 − 30 = 395 thì đã trừ sai chiều khoản chi tương lai. Khi chưa đến ngày giá trị, cần loại ảnh hưởng −30 đã nằm trong booked, tức cộng lại 30.

### 13.3. Hai dòng Available có nguồn khác nhau

| Chỉ tiêu | Số tiền | Nguồn/ý nghĩa |
|---|---:|---|
| Value date balance | 455 | Tính từ booked và item tương lai |
| Available trên SAP do sao chép | 455 | Giá trị dẫn xuất, không phải bank-reported riêng |
| Available do nguồn ngân hàng xác minh | 415 | Đã phản ánh giữ tiền 40 |
| Chênh giữa hai nguồn available | 40 | Phần giữ tiền chưa có trong giá trị sao chép |

Không cần ghi chi phí 40 hoặc điều chỉnh main G/L giảm 40 chỉ vì hai số available khác nhau. Cần thể hiện đúng nguồn và xử lý cách sử dụng dữ liệu khả dụng theo quy trình được hỗ trợ.

Nếu chưa có nguồn ngân hàng 415, kết luận chỉ có thể nói SAP đang dùng giá trị dẫn xuất 455; chưa đủ bằng chứng độc lập về số khả dụng thực tế theo các hạn chế ngoài value date balance.

### 13.4. G/L sau ghi nhận đủ

~~~
Main G/L sau bổ sung = 645
Trung gian P-Z = Có 100
Tổng có dấu main + trung gian = 645 − 100 = 545
~~~

545 gồm tác động kế toán của booked items và lệnh P-Z đang ở trung gian. Nó không xử lý cùng cơ sở ngày giá trị và giữ tiền như số 415. Vì vậy, không tự gọi 545 là tiền có thể chi ngay.

Khi lập dự báo từ 415, trừ P-Z vào ngày dự kiến thực hiện là hợp lý theo dữ kiện vì ngân hàng chưa phản ánh P-Z trong nền. Khi dùng một nền khác đã chứa P-Z, phải điều chỉnh cách tính để không trừ hai lần.

### 13.5. Dự báo khả dụng

| Ngày | Nền đầu | Tăng khả dụng chưa tính trong nền | Giảm khả dụng chưa tính trong nền | Cuối ngày dự tính |
|---|---:|---:|---:|---:|
| 19/11 | 415 | +220 Z2 đến hiệu lực | −100 P-Z | 535 |
| 20/11 | 535 | +40 giải phóng giữ tiền | −30 Z4 và −180 khoản chi khác | 365 |

Phép tính:

~~~
19/11: 415 + 220 − 100 = 535
20/11: 535 + 40 − 30 − 180 = 365
~~~

+40 ở ngày 20/11 chỉ là giải phóng phần hạn chế khả dụng. Nó không tạo khoản thu khách hàng mới hoặc bút toán Nợ tiền gửi 40 trong giả định này.

Z4 đã giảm booked balance từ 18/11 nhưng chưa giảm value date/available tại ngày ấy theo điều kiện đề. Do đó, khi dự báo từ nền available, nó được xét vào 20/11 một lần.

### 13.6. Hai lỗi đếm đôi

**Trừ giữ tiền lần nữa:** 415 đã chứa tác động −40. Nếu trừ thêm sẽ tạo nền 375 và làm dự báo ngày 19/11 thành 495 thay vì 535, thiếu giả 40.

**Cộng Z2 vào booked nền:** 645 đã có +220. Nếu lấy 645 rồi cộng thêm 220 để “đến ngày tiền về”, người dùng đếm cùng khoản thu hai lần. Muốn dùng booked làm nền cho phân tích khả dụng, phải dựng đủ cầu nối ngày giá trị/giữ tiền và các biến động còn lại.

Không thể chọn một nền bất kỳ rồi dùng nguyên danh sách flows của nền khác.

### 13.7. Kết luận mẫu

“Cuối 18/11, main G/L bản trích ban đầu là 460 triệu; các nghiệp vụ Z2/Z3/Z4 giải thích chênh 185 đến bank booked 645 triệu. Value date balance là 455 triệu do loại tổng có dấu 190 của các item giá trị tương lai. Available 455 trên SAP là số sao chép; nguồn ngân hàng riêng xác nhận 415 triệu sau giữ tiền 40. Sau ghi đủ sao kê, main G/L là 645 triệu; trung gian còn Có 100 của P-Z. Dự báo từ nền khả dụng ngân hàng cho cuối 19/11 là 535 và cuối 20/11 là 365, theo các giả định chưa phải actual.”

Bằng chứng cần giữ: tham số G/L và thời điểm trích, sao kê có booking/value dates, lịch sử balance/source, nguồn available 415 và thông tin giữ tiền, chứng từ P-Z cùng tình trạng chưa gửi, profile và danh sách các biến động dự báo.

## 14. Mẫu hồ sơ bàn giao

| Thành phần | Nội dung cần lưu |
|---|---|
| Phạm vi | Company code, bank account, house bank/account ID, G/L, ledger và currency type |
| Ngày cơ sở | Posting cutoff, statement/booking date, value date và snapshot timestamp |
| Số dư nguồn | G/L, bank booked, value date, reported/derived available |
| Cầu nối kế toán | Các item chưa ghi/đã ghi khác thời điểm và chứng từ xử lý |
| Cầu nối giá trị | Các item đã booked nhưng chưa có hiệu lực, giữ đủ dấu và lịch sử |
| Lớp khả dụng | Nguồn ngân hàng, holds/hạn mức và phần đã được bao gồm |
| Dự báo | Nền, flows chưa nằm trong nền, độ chắc chắn và quy tắc thay thế/reconciliation |
| Kết luận | Phần đã nối được, phần chưa rõ, giới hạn thời điểm và việc cần làm tiếp |

Trước khi xác nhận, hãy kiểm sáu câu: cùng tài khoản chưa; cùng currency chưa; cùng ngày cơ sở chưa; số do ai cung cấp; item nào đã nằm trong nền; và khoản nào vẫn còn là dự báo.

Số dư sổ cái phục vụ ghi nhận kế toán, số dư ngân hàng phản ánh dữ liệu ngân hàng theo từng loại balance, còn khả dụng phục vụ đánh giá phần có thể sử dụng trong điều kiện và thời điểm cụ thể. Kỹ năng đối chiếu là giải thích được các cầu nối giữa chúng và giữ rõ mức độ chắc chắn của từng con số.
