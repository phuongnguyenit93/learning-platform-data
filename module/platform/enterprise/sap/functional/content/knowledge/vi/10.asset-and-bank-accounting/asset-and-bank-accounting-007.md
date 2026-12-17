# Kiểm tra luồng thanh toán, thông tin thụ hưởng và trạng thái xử lý

## 1. Mục tiêu kiểm tra: đúng khoản, đúng người nhận, đúng giai đoạn

Một dòng “payment run completed” không trả lời đầy đủ câu hỏi tiền đã đến đâu. Trong cùng một giao dịch, SAP có thể đã hạch toán chứng từ thanh toán, hóa đơn đã clearing, nhưng batch vẫn chờ duyệt hoặc ngân hàng đã từ chối lệnh.

Người làm SAP Functional cần kiểm chứng ba nội dung đồng thời:

- Khoản phải trả nào được chọn, số tiền và tài khoản chi trả có đúng phạm vi không?
- Người thụ hưởng, ngân hàng và tài khoản nhận thực tế trong lệnh có đúng căn cứ được phê duyệt không?
- Trạng thái đang đọc thuộc kế toán, phê duyệt, tạo phương tiện thanh toán, truyền thông hay xử lý tại ngân hàng?

Kết quả kiểm tra phải chỉ ra được giao dịch cụ thể đang ở bước nào, bằng chứng nào xác nhận bước đó và hành động tiếp theo thuộc nhóm nào. Không dùng một nhãn “đã thanh toán” chung cho tất cả các giai đoạn.

Bài tập trung vào thanh toán chuyển khoản đi cho nhà cung cấp trong FI-AP, liên kết với FI-GL, quản lý ngân hàng và các thành phần thanh toán đã được triển khai. Thanh toán khách hàng hoàn tiền có nhiều điểm kiểm tương tự, nhưng không giả định toàn bộ cách chọn khoản và hạch toán giống FI-AP. Các quy trình payroll, treasury payment request, direct debit hoặc séc cần kiểm theo chức năng riêng.

Không phải hệ thống nào cũng dùng SAP Bank Communication Management — BCM hoặc SAP Multi-Bank Connectivity — MBC. Tên app, trạng thái và khả năng tự động hóa phụ thuộc edition, release, payment method, bank format và phạm vi tích hợp. Bài nêu rõ các giả định khi minh họa.

## 2. Dựng bản đồ luồng thanh toán trước khi điều tra

### 2.1. Luồng khái quát

~~~
Khoản phải trả đã ghi sổ
  → Chọn khoản và tạo payment proposal
  → Kiểm tra proposal, ngoại lệ và dữ liệu thụ hưởng
  → Payment run/ghi nhận nghiệp vụ thanh toán
  → Batch và phê duyệt nếu mô hình yêu cầu
  → Tạo payment medium/message
  → Truyền đến kênh ngân hàng
  → Phản hồi chấp nhận, chờ xử lý hoặc từ chối
  → Sao kê/đối chiếu ghi nợ và xử lý khoản hoàn trả nếu có
~~~

Đây là bản đồ kiểm tra, không khẳng định mọi hệ thống chạy đúng cùng một chuỗi kỹ thuật. Một số bước có thể được gộp, tự động hóa hoặc được xử lý trong công cụ khác.

SAP mô tả payment program có các khả năng chọn open items, tạo payment documents và tạo payment media trong [Executing an Automatic Payment Run](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/executing-an-automatic-payment-run). Phải phân biệt kết quả của từng khả năng; tạo chứng từ và tạo lệnh không đồng nghĩa ngân hàng đã thực hiện chuyển tiền.

### 2.2. Bảng bằng chứng theo giai đoạn

| Giai đoạn | Đối tượng cần kiểm | Bằng chứng chính | Chưa được kết luận |
|---|---|---|---|
| Khoản phải trả | Invoice, credit memo, residual hoặc khoản mở liên quan | FI document, due date, payment block, số dư mở | Tất cả khoản mở đều phải trả trong lần chạy này |
| Proposal | Run date + identification, proposal items và exceptions | Tham số, danh sách đề xuất, application log | Đã phát sinh thanh toán tại ngân hàng |
| Hạch toán thanh toán | Payment document hoặc cơ chế payment order tương ứng | Journal entry, clearing link, payment list | Người thụ hưởng đã nhận tiền |
| Phê duyệt | Batch và từng item | Workflow, người duyệt, thời điểm, kết quả | Đã gửi lệnh nếu mới duyệt |
| Payment medium | File/message theo format | Nội dung, số giao dịch, control total và reference | File đã đến ngân hàng |
| Truyền thông | Outbound message và kênh kết nối | Message ID, thời điểm gửi, technical acknowledgment | Ngân hàng đã chấp nhận nghiệp vụ |
| Phản hồi ngân hàng | Trạng thái file/batch/transaction | Phản hồi gốc, reason và tham chiếu lệnh | Mọi item đều có cùng kết quả |
| Sao kê và đối chiếu | Bank statement, item và chứng từ xử lý | Dòng ghi nợ/ghi có, value date, reference, clearing | Không thể có trả lại sau đó |

Một danh sách payment advice gửi cho nhà cung cấp giải thích các hóa đơn được xử lý; nó không thay cho xác nhận ngân hàng. Tương tự, file tải xuống thành công chỉ chứng minh khả năng lấy dữ liệu tại bước đó.

### 2.3. Ba ranh giới cần nêu trong hồ sơ

**Ranh giới hệ thống:** dữ liệu nằm ở SAP, middleware/MBC hay ngân hàng? Một trạng thái của connector không được đọc như trạng thái cuối tại ngân hàng.

**Ranh giới đối tượng:** đang nói về toàn file, một payment batch hay một giao dịch? Một file có thể có nhiều nhóm thanh toán; một nhóm có thể có giao dịch thành công và giao dịch bị từ chối.

**Ranh giới thời gian:** trạng thái có hiệu lực lúc nào và bản phản hồi thuộc lần gửi nào? Phải giữ cả thời điểm sự kiện và thời điểm hệ thống nhận/xử lý. Tin nhắn đến muộn không tự động là sự kiện mới hơn.

## 3. Chốt phạm vi và khóa truy nguyên

Trước khi hỏi “vì sao chưa thanh toán”, ghi rõ phạm vi cần kiểm.

| Tham số | Nội dung phải xác nhận |
|---|---|
| Hệ thống | Tenant/client, môi trường, release và kênh ngân hàng |
| Company code | Công ty phát sinh nghĩa vụ và công ty chi trả nếu có khác biệt |
| Đối tượng | Supplier/customer, payment recipient và chứng từ gốc |
| Lần chạy | Run date, identification, proposal hay payment thật |
| Thời gian | Ngày hạch toán, ngày yêu cầu thực hiện, cut-off và ngày giờ trích xuất |
| Tiền tệ | Invoice currency, payment currency, currency type và số tiền tương ứng |
| Phương thức | Payment method thực tế, format và kênh gửi |
| Ngân hàng chi trả | House bank, account ID/tài khoản chi trả thực tế |
| Phê duyệt | Có BCM/workflow không, rule nào áp dụng, đã hoàn thành mức nào |
| Kết nối | File thủ công, connector, MBC hoặc mô hình khác |
| Ngân hàng | Có những loại acknowledgment, status report và sao kê nào |

Không suy payment method chỉ từ một ký tự. Cùng mã phương thức có thể được cấu hình khác giữa các quốc gia, company code hoặc hệ thống.

### 3.1. Khóa phải nối được từ hóa đơn đến ngân hàng

| Lớp | Khóa hoặc reference nên giữ |
|---|---|
| Chứng từ nguồn | Company code, fiscal year, accounting document, item |
| Payment run | Run date và identification; phạm vi company code |
| Chứng từ thanh toán | Company code, fiscal year, payment document; clearing link |
| Batch | BCM batch ID và batch item nếu có |
| Medium/message | Payment medium ID, outbound message ID, phiên bản/nội dung liên quan |
| Lệnh ngân hàng | Các reference được format hỗ trợ, ví dụ message, payment information hoặc end-to-end reference |
| Phản hồi | Reference về lệnh gốc, trạng thái, reason, thời điểm và message ID của phản hồi |
| Sao kê | Bank account, statement number/date, item và journal entries liên quan |

Một hóa đơn có thể được gộp với credit memo trong một giao dịch. Một giao dịch thanh toán có thể chi trả nhiều hóa đơn. Vì vậy, số hóa đơn không bắt buộc bằng số payment documents, số dòng trong file hoặc số dòng sao kê.

Khi không có một reference chuẩn được trả về đầy đủ, cần dùng tổ hợp account, currency, amount, date và nguồn liên quan để khoanh vùng, rồi kiểm chứng bằng tài liệu ngân hàng. Hai khoản cùng số tiền không đủ để khẳng định là cùng một lệnh.

### 3.2. Phân biệt các loại ngày

Run date và identification là khóa quản lý lần chạy, không phải bằng chứng ngân hàng thực hiện đúng ngày ấy. Posting date quyết định kỳ kế toán của chứng từ. Requested execution date là ngày đề nghị ngân hàng xử lý. Booking date và value date trên sao kê có vai trò khác nhau.

Ngoài ra, trường “Docs. Entered Up To” trong quy trình payment program liên quan ngày nhập chứng từ, không đơn thuần là posting date. SAP lưu ý điểm này trong [Automatic Scheduling of the Payment Program](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/826a056436794da3871d5737c6419bf9.html). Khi thiếu hóa đơn trong proposal, phải kiểm đúng ý nghĩa bộ lọc.

Lưu múi giờ khi so log từ SAP, middleware và ngân hàng. Chênh lệch vài giờ do UTC và giờ địa phương không được biến thành kết luận “gửi trước khi phê duyệt” nếu chưa chuẩn hóa thời gian.

## 4. Kiểm tra khoản được trả và ngân hàng chi trả

### 4.1. Từ open item đến proposal

Trên mỗi khoản được chọn, kiểm:

- Chứng từ có thật và đã hạch toán; khoản còn mở đúng số tiền đang đề xuất.
- Due date, payment terms, discount, payment block và phương thức có phù hợp.
- Credit memo, partial/residual hoặc khoản ứng trước liên quan đã được xử lý đúng trong phạm vi lần chạy.
- Khoản có đang được giữ bởi proposal/run khác hoặc bị khóa vì dữ liệu chủ chưa được xác nhận không.
- Tổng số tiền và số lượng khoản nguồn có nối được với danh sách thanh toán không.

Không tháo payment block chỉ vì muốn khoản xuất hiện trong proposal. Cần biết nguyên nhân block và căn cứ cho phép thanh toán.

Ứng dụng [Manage Automatic Payments, tài liệu 2602](https://help.sap.com/docs/r/031c345485b84c8c94265be9ef61d3a8/2602.500/en-US/45698054f87c033de10000000a441470.html) hỗ trợ xem proposal/payment status, payment lists và log liên quan phương thức, house bank. Khi có ngoại lệ, dùng log để xác định bước chọn khoản thay vì phỏng đoán từ tổng tiền.

### 4.2. Tài khoản chi trả và tài khoản người nhận là hai phía

| Phía | Cần kiểm gì? | Ví dụ sai thường gặp |
|---|---|---|
| Doanh nghiệp chi trả | Paying company code, house bank, account ID, currency, quyền sử dụng | Chọn nhầm tài khoản ngân hàng của doanh nghiệp |
| Người thụ hưởng | Payment recipient, tên, ngân hàng nhận, tài khoản/IBAN, định danh được dùng | Nhà cung cấp đúng nhưng tài khoản nhận sai |
| Phương thức/kênh | Payment method, format, hạn mức, loại giao dịch và yêu cầu ngân hàng | Format không phù hợp loại chuyển khoản |

Không sửa dữ liệu ngân hàng của nhà cung cấp để chữa lỗi không xác định được house bank. Hai lỗi thuộc hai nhánh khác nhau.

SAP mô tả việc tìm tổ hợp payment method và house bank, cùng cách dùng additional log tại [KBA 2671294 — No Valid Payment Method Found](https://userapps.support.sap.com/sap/support/knowledge/en/2671294). Các kiểm tra có thể liên quan ranking, account assignment, currency, available amounts hoặc dữ liệu bắt buộc.

Số “available amount” cấu hình cho payment program không tự là số dư ngân hàng trực tiếp theo thời gian thực. Người kiểm tra cần phân biệt giới hạn của chương trình, dự báo thanh khoản và số dư thực tế từ ngân hàng.

### 4.3. Giải thích chênh lệch số tiền trước khi gửi

Số tiền trên hóa đơn không nhất thiết bằng tiền chuyển. Có thể có credit memo, cash discount, withholding tax, phí hoặc quy đổi ngoại tệ. Mỗi thành phần phải có cơ sở.

Một bảng kiểm đơn giản:

~~~
Giá trị các khoản phải trả được chọn
  − Các khoản giảm/đối trừ hợp lệ
  = Giá trị nghĩa vụ được xử lý theo phương án thanh toán

Số tiền lệnh chuyển, các dòng thuế/chiết khấu/chênh lệch
  phải nối được với chứng từ thanh toán tương ứng.
~~~

Không cộng tiền nhiều currency thành một tổng số học không có ý nghĩa. Nếu file chứa nhiều currency, đối chiếu count và total theo từng currency hoặc cấu trúc control total phù hợp của format.

## 5. Xác minh người thụ hưởng và thông tin tài khoản thực tế

### 5.1. Supplier không phải lúc nào cũng là payment recipient

Doanh nghiệp có thể được phép thanh toán cho alternative payee, ví dụ bên nhận chuyển nhượng khoản phải thu. Trường hợp đó cần căn cứ được phê duyệt và được thể hiện đúng trong dữ liệu/quy trình.

SAP mô tả alternative payee ở master và document, với dữ liệu cụ thể hơn có thể được ưu tiên trong [Alternative Payee, SAP ERP EHP8](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/cde8d353ca9f4408e10000000a174cb4.html?locale=en-US). Khi áp dụng S/4HANA, kiểm trường và phạm vi thực tế của app, không chỉ đọc tên supplier trên danh sách.

Trong Public Edition, SAP cũng nêu việc alternative payee không làm thay đổi supplier đang được tham chiếu; cần kiểm Payee Code/Payment Recipient tương ứng. Xem [KBA 2861128](https://userapps.support.sap.com/sap/support/knowledge/en/2861128).

Vì vậy, câu hỏi đúng là: “Ai là chủ thể được phép nhận khoản này và lệnh đã chỉ định ai?”, không chỉ là “mã nhà cung cấp có đúng không?”.

### 5.2. Các lớp dữ liệu phải đối chiếu

| Lớp dữ liệu | Cần so sánh |
|---|---|
| Căn cứ nghiệp vụ được phê duyệt | Tên người nhận, ngân hàng, tài khoản và điều kiện thay đổi |
| Business partner/master | Bank details, hiệu lực, payment recipient và trạng thái xác nhận |
| Chứng từ/open item | Partner bank type, payee tại document hoặc chỉ định liên quan |
| Proposal/payment details | Người nhận và bank detail thực tế đã được lựa chọn |
| Payment medium/message | Dữ liệu thực tế đã chuyển cho ngân hàng |
| Phản hồi ngân hàng | Reference, tài khoản hoặc mô tả liên quan nếu được cung cấp |

Partner bank type/bank details ID có thể tham gia việc chọn bank detail. Nếu có nhiều tài khoản, không khẳng định chương trình luôn lấy tài khoản mới nhất hay tài khoản nhìn thấy đầu tiên. SAP ghi nhận trường hợp chọn partner bank type cần điều tra tại [KBA 2983466](https://userapps.support.sap.com/sap/support/knowledge/en/2983466); phải dùng payment details và log của lần chạy để xác minh.

### 5.3. Bộ trường kiểm tra người nhận

Tùy quốc gia và format, kiểm tên người nhận, quốc gia/ngân hàng nhận, bank key, số tài khoản hoặc IBAN, BIC/SWIFT khi yêu cầu, currency, bank account alias nếu được dùng, cùng reference thanh toán.

Tên hiển thị giống nhau không chứng minh tài khoản giống nhau. Số tài khoản/IBAN đúng cấu trúc không tự chứng minh tài khoản thuộc đúng bên được phép nhận hoặc còn hoạt động. Kiểm tra cấu trúc, quyền thụ hưởng và hiệu lực là các việc khác nhau.

Trong tài liệu làm việc thông thường nên dùng phần đuôi tài khoản và định danh hồ sơ để đối chiếu; dữ liệu đầy đủ cần xem trong nguồn được cấp quyền. Các số đuôi tài khoản trong bài đều giả lập.

### 5.4. Xác minh thay đổi ngân hàng theo đúng thời điểm

Không dùng master hiện tại để khẳng định file gửi ngày hôm qua đã chứa cùng dữ liệu. Cần giữ hoặc truy được dữ liệu payment proposal/payment run và nội dung medium/message tại thời điểm phát sinh.

Nếu thông tin ngân hàng thay đổi sau khi lệnh đã gửi, sửa master không thay đổi lệnh cũ tại ngân hàng. Phải xác định lệnh cũ đang ở giai đoạn nào trước khi quyết định xử lý tiếp.

SAP có chức năng dual control cho các sensitive fields được cấu hình; thay đổi có thể làm tài khoản bị chặn thanh toán đến khi người có quyền thứ hai xác nhận. Xem [KBA 3018771 — Sensitive Field for Customer/Vendor](https://userapps.support.sap.com/sap/support/knowledge/en/3018771). Đây là khả năng phải được cấu hình, không phải bảo đảm mọi hệ thống tự chặn mọi thay đổi ngân hàng.

Khi có yêu cầu đổi tài khoản, hồ sơ cần chỉ ra nguồn yêu cầu và kết quả xác minh theo kênh đã được doanh nghiệp thiết lập. Không lấy chính một email thay đổi tài khoản làm bằng chứng độc lập xác nhận email đó là hợp lệ.

## 6. Đọc trạng thái theo đúng lớp, không dịch mọi trạng thái thành “đã trả”

### 6.1. Kế toán có thể đi trước phê duyệt ngân hàng

Trong một số luồng, payment run hạch toán chứng từ và clearing khoản nhà cung cấp trước khi batch hoàn tất phê duyệt. SAP nêu đây là hành vi chuẩn trong ngữ cảnh Public Edition tại [KBA 3155242 — Journal Entry Posted Before Payment Approval Process](https://userapps.support.sap.com/sap/support/knowledge/en/3155242).

Do đó, cần duy trì hai câu kết luận riêng:

- “Khoản phải trả đã được xử lý clearing bằng chứng từ thanh toán trên SAP.”
- “Lệnh đã được ngân hàng tiếp nhận/thực hiện đến mức nào theo bằng chứng nhận được.”

Câu thứ nhất không bao hàm câu thứ hai. Nếu batch bị từ chối nội bộ hoặc ngân hàng từ chối, cần kiểm tác động kế toán đã được hệ thống xử lý ra sao; không mặc định hóa đơn tự mở lại trong mọi mô hình.

Một số phương thức sử dụng payment order hoặc cơ chế khác, khiến thời điểm clearing khác ví dụ ở bài. Phải xác định loại quy trình trước khi áp bút toán minh họa.

### 6.2. Ví dụ trạng thái trong Monitor Payments

Theo [SAP KBA 3285645, Public Edition](https://userapps.support.sap.com/sap/support/knowledge/en/3285645), các nhóm trạng thái có ý nghĩa như sau:

| Nhóm | Ý nghĩa trong tài liệu SAP |
|---|---|
| New | Batch đã tạo, chờ phê duyệt đầu tiên |
| In Approval | Đã có phê duyệt nhưng chưa phải mức cuối |
| Approved | Hoàn tất phê duyệt, payment medium đã tạo |
| Sent to Bank | Có phản hồi ngân hàng chấp nhận lệnh; có thể qua MBC |
| Completed | Batch được đối chiếu bằng bank statement |
| Exceptions | Các batch không được ngân hàng chấp nhận |

Không dùng bảng này làm mapping chung cho mọi connector, ERP release hay hệ thống ngân hàng. Đặc biệt, trạng thái “sent” của một thành phần truyền thông có thể chỉ nói rằng thành phần đó đã gửi message; nó không tự bằng nhóm Sent to Bank nêu trên.

### 6.3. Batch, file và item có thể khác kết quả

Một batch được duyệt không bảo đảm mọi lệnh được ngân hàng xử lý. Một phản hồi ở mức file có thể xác nhận kiểm tra định dạng trong khi từng giao dịch tiếp tục chờ kiểm tra.

Vì vậy, với một trạng thái tổng:

1. Xác định mức của trạng thái.
2. Mở chi tiết các item.
3. Đọc reason và reference về lệnh gốc.
4. Đối chiếu với phản hồi tiếp theo và sao kê.

Không gán trạng thái của một item thành công cho toàn bộ batch. Cũng không gửi lại toàn file chỉ vì một item bị từ chối nếu các item khác đã được thực hiện.

### 6.4. pain.001 và pain.002 chỉ là một mô hình thông điệp

Trong mô hình ISO 20022 được ngân hàng sử dụng, pain.001 thường chứa yêu cầu chuyển khoản của khách hàng và pain.002 phản hồi trạng thái. Cần kiểm phiên bản message, hướng dẫn ngân hàng và cách mapping của kênh tích hợp; không coi mọi file ngân hàng đều là pain.001.

Ví dụ cách đọc trong [hướng dẫn Payout Status của Goldman Sachs Transaction Banking](https://developer.gs.com/docs/services/transaction-banking/best-practices-iso-paystatus):

| Mã | Cách hiểu có ích khi kiểm tra |
|---|---|
| ACTC | Qua kiểm tra kỹ thuật, chưa tự chứng minh dòng tiền |
| ACCP | Được chấp nhận cho bước xử lý tiếp theo |
| PDNG | Đang chờ xử lý hoặc kiểm tra thêm |
| ACSP | Đang ở giai đoạn xử lý thanh toán; ý nghĩa kết thúc phụ thuộc kênh |
| ACSC | Trạng thái hoàn thành settlement theo bằng chứng mà ngân hàng/kênh cung cấp |
| RJCT | Bị từ chối/hoàn trả theo trường hợp; cần đọc reason và mức phản hồi |

Không mặc định ACSC chứng minh tài khoản người thụ hưởng đã ghi Có trong mọi ngân hàng. Chẳng hạn, [tài liệu pain.002 của LHV](https://docs.lhv.com/home/connect/services/payments/response) mô tả ACSC gắn với việc ghi Nợ tài khoản khách hàng và vẫn có thể có thông báo trả lại sau đó. Phải đọc đúng mức bằng chứng mà ngân hàng cam kết cung cấp.

Không áp một mã reason như “tài khoản không hợp lệ” cho mọi lỗi RJCT. Một mã trạng thái nói kết quả; reason cho biết nguyên nhân và có thể là mã chuẩn hoặc mã riêng của ngân hàng.

### 6.5. Không có phản hồi không đồng nghĩa lệnh thất bại

Thiếu trạng thái có thể do ngân hàng chưa phát hành, kênh chưa nhận, inbound processing lỗi, reference không khớp hoặc mapping chưa cập nhật. SAP ghi nhận tình huống đã nhận pain.002 tại MBC nhưng Monitor Payments chưa cập nhật trong [KBA 2763473](https://userapps.support.sap.com/sap/support/knowledge/en/2763473).

Khi điều tra, lần lượt xem message gốc, trạng thái truyền, phản hồi inbound, application log và reference của giao dịch. Không đổi trạng thái thủ công thành thành công hoặc tự gửi lại để “thử” khi chưa biết ngân hàng đã thực hiện chưa.

## 7. Payment medium, phê duyệt và truyền lệnh

### 7.1. Kiểm nội dung lệnh tại điểm cuối trước truyền

Payment medium là nơi cần xác minh dữ liệu đã được chuyển thành định dạng ngân hàng. So với dữ liệu đã được phê duyệt:

| Nhóm | Điểm kiểm |
|---|---|
| Bên chi trả | Tên/định danh và tài khoản chi trả |
| Bên nhận | Tên, payment recipient, bank detail/tài khoản hoặc alias |
| Giá trị | Amount, currency, số giao dịch, control total theo format |
| Thời gian | Requested execution date và các điều kiện liên quan |
| Reference | Liên kết hóa đơn, payment document, end-to-end hoặc mã lệnh |
| Phí/chỉ dẫn | Charge bearer và chỉ dẫn có liên quan theo format |
| Nguồn | Run/batch tạo lệnh, phiên bản và thời điểm tạo |

Một ký tự hoặc nhãn mô tả payment method đúng không đủ nếu mapping đưa nhầm tài khoản nhận vào file. Ngược lại, tài khoản hiển thị trong master đúng nhưng file cũ chứa dữ liệu khác vẫn là vấn đề phải xử lý ở lệnh cũ.

Nếu công cụ có hash hoặc định danh nội dung, có thể giữ để chứng minh đối tượng đã được kiểm là đối tượng đã gửi. Tên file đơn thuần không bảo đảm nội dung không đổi.

### 7.2. Ranh giới BCM và MBC

BCM quản lý batch/phê duyệt theo phạm vi triển khai; MBC là thành phần kết nối ngân hàng. Hai thành phần có vai trò khác nhau và không phải điều kiện bắt buộc cho mọi hệ thống SAP.

Trong luồng BCM có phê duyệt, medium có thể chỉ được tạo sau mức duyệt cuối. Nếu không triển khai BCM, medium có thể được tạo sau payment run theo cấu hình. SAP nêu các biến thể này trong [Send Payment Medium File, Best Practices 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/bond-management-3wy-tw/send-payment-medium-file-a0d6d88897684820b6dfe52a8694924c?locale=en-US&state=PRODUCTION&version=2608).

Với kết nối MBC, cần kiểm outbound processing thực tế, không chỉ thấy file trong SAP. [Outbound Message Processing, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b8e68a90bfff4ff0906d5db5342bdece/c4dee5cb8c574aadbbfe66dd1c073d56.html?locale=zh-CNversion%3D2208.503) mô tả chuỗi phê duyệt khi áp dụng, tạo format và gửi message đến MBC.

### 7.3. Tải lại, tạo lại và gửi lại là ba việc khác nhau

- Tải lại một medium lấy thêm một bản dữ liệu; không nhất thiết tạo nghĩa vụ thanh toán mới.
- Tạo lại medium có thể tạo một đối tượng hoặc reference mới tùy chức năng; cần kiểm nội dung và liên kết.
- Gửi lại có thể khiến ngân hàng nhận thêm một lệnh; phải xác định khả năng xử lý trùng và tình trạng lệnh trước.

Không coi đổi tên file là cách kiểm soát thanh toán trùng. Cũng không suy ngân hàng chắc chắn chặn trùng chỉ vì amount và payee giống nhau. Cần quy ước ID, retry và duplicate checking của kênh thực tế.

Xóa file tại SAP không phải lệnh hủy thanh toán tại ngân hàng. Khi lệnh đã ra ngoài hệ thống, việc hủy/thu hồi là một quy trình khác có kết quả phải được xác nhận.

## 8. Ca số: FI đã clearing nhưng một giao dịch bị ngân hàng từ chối

### 8.1. Dữ kiện và giả định

Company code T100 chạy thanh toán ngày 15/09/2026, identification PAY07. Đơn vị triệu VND, cùng payment currency VND, không có tỷ giá, cash discount hoặc withholding tax trong ca này.

Dữ liệu khoản mở trước lần chạy:

| Mã khoản | Supplier | Nội dung | Phải trả Có | Giảm phải trả Nợ | Xử lý dự kiến |
|---|---|---|---:|---:|---|
| A-I | V-A | Hóa đơn | 110 | 0 | Chọn trả |
| A-C | V-A | Credit memo | 0 | 10 | Đối trừ với A-I |
| B-I | V-B | Hóa đơn | 60 | 0 | Chọn trả |
| C-I | V-C | Hóa đơn | 40 | 0 | Đang payment block, loại khỏi run |
| Tổng | | | 210 | 10 | Phải trả thuần ban đầu 200 |

Proposal chọn ba khoản nguồn A-I, A-C và B-I. Sau đối trừ, tạo hai giao dịch chuyển: A là 100 và B là 60. Khoản C còn mở 40.

Thông tin thụ hưởng:

| Giao dịch | Supplier nguồn | Payment recipient được phép | Bank detail đã chọn lúc tạo lệnh |
|---|---|---|---|
| A | V-A | V-A | Tài khoản giả lập kết thúc 1101 |
| B | V-B | F-B — bên nhận thay có hồ sơ hợp lệ | Tài khoản giả lập kết thúc 2201 |

F-B là alternative payee được phê duyệt; việc supplier nguồn V-B khác payment recipient F-B không tự là lỗi.

Doanh nghiệp dùng mô hình payment documents hạch toán ngay ở payment run, BCM cần hai mức phê duyệt trong ca học, sau đó truyền lệnh qua kênh ngân hàng. Chỉ giả định của ca này yêu cầu hai mức; không khẳng định mọi batch đều cần hai người.

### 8.2. Dòng thời gian

| Thời điểm | Sự kiện | Điều đã được chứng minh |
|---|---|---|
| 15/09 09:00 | Proposal đã kiểm, hai giao dịch tổng 160 | Lựa chọn khoản và dữ liệu đề xuất |
| 15/09 10:00 | Payment run hạch toán, A và B clearing | SAP đã xử lý kế toán 160 |
| 15/09 11:00 | Hoàn tất hai mức phê duyệt | Batch được phép tiếp tục theo quy trình |
| 15/09 11:05 | Medium gồm hai lệnh được tạo | Nội dung lệnh A 100, B 60 |
| 15/09 11:10 | Kênh nhận/gửi message thành công | Truyền thông đạt bước được log xác nhận |
| 15/09 14:00 | Ngân hàng báo A được thực hiện, B bị từ chối do tài khoản nhận đã đóng | Kết quả từng giao dịch khác nhau |
| 15/09 16:00 | Master F-B được đề nghị đổi sang đuôi 2202 | Chưa làm thay đổi lệnh B đã gửi |
| 16/09 09:00 | Sao kê có ghi Nợ 100 của A và phí ngân hàng 2 riêng | Tiền ra thực tế trong ca học là 102 |

Đề bài giả định phản hồi ngân hàng đã được xác minh đúng reference và ngân hàng xác nhận B không bị ghi Nợ. Dữ liệu master 2202 còn phải hoàn tất quy trình xác nhận trước khi được dùng cho một phương án thanh toán mới.

### 8.3. Tại sao supplier line item của B đã clearing?

Trong mô hình được chọn, payment run ghi nhận bản chất:

~~~
Nợ phải trả V-A                                      100
Nợ phải trả V-B                                       60
Có tài khoản trung gian thanh toán đi                160
~~~

Các khoản nguồn A-I/A-C và B-I được xử lý clearing theo chứng từ thanh toán. Số dư phải trả còn lại trên sổ phụ lúc này là C 40, dù ngân hàng chưa chuyển thành công B 60.

Điều này không chứng minh B đã nhận tiền. Nó chứng minh FI đã chuyển phần nghĩa vụ được xử lý sang vị trí kế toán của lệnh thanh toán đi trong mô hình này.

Không lấy danh sách hóa đơn đang mở sau payment run, thấy chỉ còn 40 rồi báo rằng toàn bộ 160 đã đến người nhận.

### 8.4. Đối chiếu sao kê và tài khoản trung gian

Giả định sơ đồ tài khoản đơn giản: khi sao kê được xử lý, lệnh A được ghi giảm tiền ngân hàng và clearing tài khoản trung gian; phí 2 ghi riêng vào chi phí.

~~~
Nợ tài khoản trung gian thanh toán đi                100
Có tài khoản tiền gửi ngân hàng                     100

Nợ chi phí ngân hàng                                  2
Có tài khoản tiền gửi ngân hàng                       2
~~~

Chứng từ thực tế có thể có tài khoản trung gian/bước posting khác theo cấu hình. Mục tiêu ca học là kiểm tổng và vị trí giá trị, không cung cấp sơ đồ tài khoản bắt buộc.

| Chỉ tiêu sau sao kê, trước xử lý lại B | Giá trị |
|---|---:|
| Tổng payment run | 160 |
| Lệnh A đã đối chiếu với ghi Nợ ngân hàng | 100 |
| Lệnh B bị từ chối, chưa có ghi Nợ | 60 |
| Số dư Có còn lại trên trung gian thanh toán đi | 60 |
| Phí ngân hàng riêng | 2 |
| Tổng giảm tiền gửi theo sao kê | 102 |
| Phải trả còn mở trên AP tại thời điểm này | 40 |

Hai phép kiểm khác nhau:

~~~
160 lệnh đã hạch toán = 100 đã đối chiếu ngân hàng + 60 B cần xử lý
102 tiền ngân hàng giảm = 100 chuyển A + 2 phí
~~~

Không lấy 160 − 102 = 58 rồi gọi 58 là lệnh thất lạc. Phí 2 không phải phần ngân hàng đã thực hiện của B.

### 8.5. Xử lý B sau khi có đủ bằng chứng

Trong ca học, bộ phận có trách nhiệm xác nhận B bị từ chối trước ghi Nợ, lệnh cũ không còn thực hiện và chưa có thanh toán khác cho nghĩa vụ này. Sau đó thực hiện quy trình được hỗ trợ để xử lý clearing/chứng từ thanh toán B.

Giả định kết quả kế toán được xác nhận sau xử lý là:

~~~
Nợ tài khoản trung gian thanh toán đi                 60
Có phải trả V-B                                      60
~~~

B-I trở lại trạng thái phải trả phù hợp với quy trình xử lý; tài khoản trung gian không còn 60 treo của B. Đây là kết quả minh họa của quy trình reset/reversal đã được xác nhận, không phải chỉ dẫn luôn nhập thủ công bút toán trên.

| Chỉ tiêu sau xử lý B | Giá trị |
|---|---:|
| A đã đối chiếu thanh toán | 100 |
| B trở lại phải trả, chờ phương án hợp lệ | 60 |
| C vẫn bị block/chưa trả | 40 |
| AP còn phải xử lý | 100 |
| Trung gian của hai lệnh trong ca học | 0 |
| Tiền ngân hàng đã giảm | 102 |

Phép kiểm nghĩa vụ ban đầu là 200 = 100 A đã trả + 60 B cần trả lại theo phương án mới + 40 C chưa được phép trả. Phí 2 là chi phí riêng, không làm giảm thêm nghĩa vụ với supplier trong giả định này.

Việc gửi lại B chỉ được xem xét sau khi hoàn tất xác minh bank detail 2202, tình trạng lệnh cũ và quy trình phê duyệt tương ứng. Không sửa master rồi gửi lại cả file 160, vì A 100 đã được thực hiện.

### 8.6. Báo cáo đúng trạng thái của từng giao dịch

| Giao dịch | Kế toán | Thụ hưởng | Ngân hàng | Kết luận phù hợp |
|---|---|---|---|---|
| A | Clearing và trung gian đã đối chiếu | Đúng V-A/1101 theo hồ sơ | Có phản hồi và sao kê ghi Nợ 100 | Đã đối chiếu được lệnh đi trong phạm vi bằng chứng |
| B | Clearing cũ đã được xử lý lại theo quy trình | F-B hợp lệ, tài khoản cũ 2201 đã đóng | Bị từ chối trước ghi Nợ | Chưa thanh toán thành công; chờ phương án mới |
| C | Vẫn còn mở | Chưa đưa vào lệnh | Không gửi trong PAY07 | Ngoài phạm vi lệnh đã chạy; đang bị block |

Master hiện tại có 2202 không chứng minh lệnh B đã gửi vào 2202. Bằng chứng cần giữ là payment details/medium của PAY07 chứa 2201 và lịch sử thay đổi sau đó.

## 9. Từ chối trước ghi Nợ khác với hoàn trả sau ghi Nợ

Hai trường hợp cần tách rõ:

| Trường hợp | Dòng tiền quan sát | Điểm kiểm kế toán |
|---|---|---|
| Ngân hàng từ chối trước khi ghi Nợ | Không có tiền ra của lệnh theo bằng chứng xác nhận | Trạng thái lệnh và chứng từ payment/clearing cần xử lý |
| Lệnh đã ghi Nợ rồi được trả lại | Có tiền ra trước, sau đó có tiền vào hoàn trả | Nối cả hai sao kê, phí và mở lại/điều chỉnh nghĩa vụ đúng quy trình |
| Chưa rõ đã ghi Nợ hay chưa | Bằng chứng chưa đủ | Giữ trạng thái điều tra, xác minh với kênh/ngân hàng trước khi trả lại |

SAP có quy trình xử lý returned payments và các journal entries liên quan trong [Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html). Không áp cách xử lý reject trước ghi Nợ cho khoản đã được ghi Nợ và trả lại sau đó.

Ví dụ độc lập: một lệnh 50 đã được ngân hàng ghi Nợ; sau đó trả lại 49 do trừ phí 1. Phần tiền hoàn 49 và phí 1 phải được giải thích cùng trạng thái nghĩa vụ gốc 50. Không tự giảm nghĩa vụ supplier còn 49 chỉ vì tiền về ngân hàng là 49.

## 10. Quy trình kiểm tra từ yêu cầu đến kết luận

### Bước 1 — Xác định giao dịch và câu hỏi thực tế

Viết câu hỏi đủ phạm vi, ví dụ: “Lệnh B thuộc run PAY07 đã được ngân hàng thực hiện chưa, lệnh dùng tài khoản thụ hưởng nào và FI đang ghi nhận ra sao?”

Không bắt đầu bằng việc tạo payment run mới. Trước tiên lấy đủ khóa nguồn, run, payment document, batch/message và reference ngân hàng.

### Bước 2 — Kiểm khoản phải trả và proposal

Đối chiếu invoice/credit memo, due date, payment block, phương thức, currency và số tiền thuần. Mở exception/application log nếu khoản không được chọn.

Lập tổng theo từng supplier/payee và currency. Đếm cả khoản nguồn và giao dịch dự kiến; giải thích việc nhiều khoản nguồn được gộp vào một giao dịch.

Nếu tài khoản bị khóa bởi một proposal hoặc run khác, xác định đối tượng đang giữ. Không xóa proposal của người khác hoặc tháo block hàng loạt chỉ để làm lại lựa chọn.

### Bước 3 — Kiểm người thụ hưởng tại từng lớp

Xác minh người được phép nhận, bank detail được chỉ định ở document, bank detail được proposal chọn và dữ liệu đã đi vào payment medium nếu medium tồn tại.

Nếu có alternative payee, đọc Payee Code/Payment Recipient và hồ sơ liên quan. Không coi supplier name trên danh sách là tên người nhận cuối cùng.

Nếu có thay đổi dữ liệu sau proposal, xác định ảnh hưởng đến chính đối tượng đang xử lý. Một thay đổi master không tự chứng minh mọi dữ liệu của run/batch cũ đã cập nhật.

### Bước 4 — Kiểm chứng từ kế toán và trạng thái clearing

Mở payment document hoặc đối tượng thanh toán tương ứng, xác định số tiền, các khoản được clearing và tài khoản đối ứng.

Đối chiếu payment list với sổ phụ. Nếu invoice đã clearing, ghi rõ clearing document/date; vẫn tiếp tục kiểm phê duyệt và ngân hàng.

SAP Learning minh họa cách dùng Manage Automatic Payments, payment logs, payment media và supplier line items trong [Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8). Khi dùng GUI hoặc app khác, vẫn giữ cùng chuỗi chứng từ và bằng chứng.

### Bước 5 — Kiểm batch và phê duyệt

Xác định batch nào chứa giao dịch, rule/approval pattern nào áp dụng, đã qua mức nào và có item bị từ chối nội bộ hay không.

Kiểm phạm vi quyền, người thực hiện và thời điểm qua các bước được hệ thống ghi nhận. Không suy rằng tất cả item đều được duyệt từ việc một approver đã xử lý batch.

Nếu quy trình có auto approval, phải nhận diện rule thực tế; việc không thấy người duyệt thủ công không tự chứng minh thiếu kiểm soát, nhưng cũng không được tự bỏ qua việc xác minh rule.

### Bước 6 — Kiểm medium và truyền thông

Đối chiếu nội dung medium với dữ liệu được phép, số lượng giao dịch và tổng tiền. Tìm outbound message, channel, thời điểm gửi và acknowledgment tương ứng.

Phân biệt “medium created”, “downloaded”, “message sent” và phản hồi ngân hàng. Nếu dùng upload thủ công, lưu bằng chứng nộp trên kênh được doanh nghiệp áp dụng; file trên máy người dùng không chứng minh ngân hàng đã nhận.

Khi gặp lỗi kỹ thuật, xác định lỗi xảy ra trước hay sau điểm ngân hàng có thể đã nhận lệnh. Đây là điều kiện quan trọng để quyết định retry.

### Bước 7 — Đọc phản hồi ngân hàng ở đúng mức

Mở phản hồi gốc, kiểm reference, mức file/batch/transaction, status, reason và thời điểm. So với các phản hồi trước/sau cho cùng lệnh.

Nếu có partial result, tách item thành công, pending và rejected. Không áp một trạng thái nhóm cho tất cả item khi dữ liệu chi tiết cho thấy khác biệt.

Nếu phản hồi đã đến nhưng app chưa cập nhật, kiểm inbound log/reference và mapping; đừng gửi lại vì một màn hình đang giữ trạng thái cũ.

### Bước 8 — Kiểm sao kê và số dư tài khoản trung gian

Đối chiếu bank account, currency, booking/value date, amount, reference và các dòng phí/hoàn trả. Sau nhập sao kê, kiểm cả trạng thái import và trạng thái posting/clearing.

SAP phân biệt các công cụ nhập, xem và xử lý sao kê trong [Bank Statement Processing, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e042e6cb0bae4718ba0e025825f73e88.html). “Imported” không tự chứng minh item đã được hạch toán và clearing.

Các item chưa được xử lý tự động cần được kiểm trong chức năng tương ứng, chẳng hạn [Reprocess Bank Statement Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/bc1fe656fe590950e10000000a44147b.html). Chọn đúng khoản để đối chiếu; không ghép chỉ dựa vào số tiền bằng nhau.

### Bước 9 — Xác định hành động theo vị trí lỗi

| Vị trí | Hành động phù hợp về nguyên tắc |
|---|---|
| Khoản không đủ điều kiện/proposal sai | Sửa nguyên nhân nghiệp vụ hoặc tham số rồi tạo lại proposal theo chức năng hỗ trợ |
| Người nhận hoặc bank detail chưa được xác minh | Hoàn tất xác minh/xác nhận và đánh giá đối tượng payment hiện có |
| Chưa qua phê duyệt | Xử lý đúng workflow, không chuyển sang kênh khác để bỏ qua |
| Medium sai nhưng chưa gửi | Xử lý lại theo chức năng và phê duyệt phù hợp, giữ dấu vết phiên bản |
| Lỗi truyền chưa rõ ngân hàng nhận chưa | Xác minh trạng thái ngoài hệ thống trước retry |
| Bank reject đã được xác nhận | Xử lý lệnh cũ và chứng từ/clearing theo quy trình trước phương án trả lại |
| Return sau ghi Nợ | Nối dòng tiền ra/vào, phí và nghiệp vụ mở lại/điều chỉnh phù hợp |
| Chỉ sai hiển thị trạng thái | Xử lý integration/reference/mapping; không tạo thanh toán mới để chữa màn hình |

SAP có hướng dẫn reset đối với một số proposal/payment run thất bại trong [Resetting Unsuccessful Payments or Proposals](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/26996f2bdf2f4dc0bbc318db34eeb203.html?q=payment+media). Chức năng này có điều kiện trạng thái cụ thể; không phải quy trình hủy chung cho lệnh đã gửi hoặc đã thực hiện tại ngân hàng.

### Bước 10 — Chạy lại kiểm tra và đóng phần đã có bằng chứng

Sau xử lý, đối chiếu lại các đối tượng bị ảnh hưởng: invoice, payment document, batch, medium/message, bank response, statement và clearing.

Kết luận nên ghi một trong các tình trạng có nội dung rõ: đang chờ phê duyệt; đã tạo lệnh chưa có bằng chứng gửi; đã gửi đang chờ phản hồi; ngân hàng chấp nhận đến mức nào; đã đối chiếu sao kê; bị từ chối/hoàn trả đang xử lý; hoặc thiếu bằng chứng.

Không đóng hồ sơ bằng “thành công” nếu còn thiếu mối nối giao dịch với phản hồi hoặc dòng tiền.

## 11. Bảng chẩn đoán nhanh

| Hiện tượng | Kiểm trước | Không nên suy ra | Hướng điều tra |
|---|---|---|---|
| Hóa đơn không vào proposal | Due date, block, bộ lọc, khóa run khác | Hệ thống mất hóa đơn | Application log và điều kiện chọn |
| Proposal đúng nhưng payment run lỗi | Job, kỳ hạch toán, quyền và log | Ngân hàng chắc chắn chưa nhận lệnh nào | Xác định đã tạo chứng từ/medium/message đến đâu |
| Invoice cleared nhưng batch chờ duyệt | Clearing document và approval | Người thụ hưởng đã có tiền | Theo dõi đúng workflow |
| Medium created nhưng không thấy tại ngân hàng | Kênh gửi, outbound log và acknowledgement | Phải chạy payment run mới | Truy vết đối tượng đã tạo |
| Kênh báo sent, app SAP chưa chuyển trạng thái | Mức trạng thái và phản hồi inbound | Giao dịch thất bại | Kiểm mapping/reference |
| Bank accepted ở file level | Item-level response và ngày thực hiện | Toàn bộ giao dịch đã hoàn tất | Mở chi tiết từng lệnh |
| Một item bị reject | Reason, reference và khả năng ghi Nợ | Cả batch cần gửi lại | Tách phần đã thực hiện |
| Bank detail hiện tại khác lệnh cũ | Change history và dữ liệu run/medium | File cũ tự đổi theo master | Kiểm snapshot tại thời điểm gửi |
| Supplier đúng nhưng tên thụ hưởng khác | Alternative payee/document data | Chắc chắn chuyển nhầm | Kiểm căn cứ và Payment Recipient |
| IBAN qua kiểm tra cấu trúc | Hồ sơ người nhận và hiệu lực | Đúng chủ tài khoản và còn hoạt động | Xác minh theo quy trình nghiệp vụ |
| Statement imported nhưng clearing treo | Posting status, reference và xử lý item | Ngân hàng chưa chuyển tiền | Kiểm cả bank và subledger/G/L posting |
| Tiền về thấp hơn tiền đã chuyển | Return, bank charges và currency | Nghĩa vụ supplier tự giảm cùng số tiền về | Tách phí và nghĩa vụ |
| Không có status report | Hợp đồng/kênh phản hồi, lỗi nhận, chậm xử lý | Có thể trả lại ngay | Xác minh tình trạng lệnh cũ |
| Nhận cùng phản hồi nhiều lần | Message ID, original reference và dấu vết xử lý | Có nhiều giao dịch thanh toán | Loại trùng sự kiện khi báo cáo |

Khi giao diện và bằng chứng ngân hàng khác nhau, ghi rõ cả hai. Ví dụ: “Connector nhận phản hồi rejection lúc 14:00, Monitor Payments chưa cập nhật tại 14:15.” Câu này giúp nhóm tích hợp điều tra, rõ hơn kết luận “SAP thanh toán sai”.

## 12. Kiểm soát retry và thay đổi dữ liệu trong một hồ sơ cụ thể

Một phương án xử lý lại cần trả lời được bốn câu:

1. Lệnh cũ đã có khả năng được ngân hàng thực hiện chưa?
2. Đã có bằng chứng cuối cùng hoặc xác nhận cần thiết về lệnh cũ chưa?
3. Trạng thái FI/clearing và batch cũ đã được xử lý nhất quán chưa?
4. Lệnh mới dùng dữ liệu, reference và phê duyệt nào để không nhầm với lệnh cũ?

Đối với timeout, câu trả lời thường chưa có ngay ở ứng dụng SAP. Timeout có thể xảy ra sau khi bên nhận đã tiếp nhận message. Vì vậy, không tự tạo ID mới và gửi lại chỉ để tránh lỗi duplicate. Cần truy được lệnh cũ theo cơ chế kênh đã thiết lập.

Đối với thay đổi tài khoản thụ hưởng, phải đánh giá cả master, proposal, payment, medium và trạng thái gửi. Chỉ sửa master rồi bỏ qua các đối tượng đã hình thành có thể để lại một lệnh cũ không phù hợp hoặc gây thêm một lệnh mới.

Việc thực hiện reset clearing/reversal, xử lý lại statement hay retry phải theo chức năng được hỗ trợ và quyền nghiệp vụ. Người Functional cần xác định tác động mong đợi trước, sau đó kiểm bằng chứng sau xử lý; không sửa trực tiếp trạng thái hoặc dữ liệu kế toán ở tầng bảng.

## 13. Bài thực hành độc lập

### 13.1. Dữ kiện

Company code Q300 chạy thanh toán ngày 20/10/2026, identification PM007. Đơn vị triệu VND; không có ngoại tệ, discount hoặc withholding tax.

Các khoản phải trả trước run:

| Khoản | Supplier | Giá trị Có phải trả | Giá trị Nợ giảm phải trả | Lựa chọn |
|---|---|---:|---:|---|
| D1-I | S-1 | 90 | 0 | Chọn |
| D1-C | S-1 | 0 | 15 | Chọn đối trừ |
| D2-I | S-2 | 50 | 0 | Chọn |
| D3-I | S-3 | 30 | 0 | Chọn |
| D4-I | S-4 | 20 | 0 | Bị block, không chọn |

Mô hình của đề hạch toán payment documents và clearing các khoản được chọn trước phê duyệt BCM. Chương trình tạo ba giao dịch và ba batch riêng do rule nhóm của hệ thống. Tài khoản đối ứng là trung gian thanh toán đi.

Đến 21/10/2026 lúc 10:00 có các dữ kiện:

| Giao dịch | Giá trị | Kế toán | Batch/kênh/ngân hàng |
|---|---:|---|---|
| P1 cho S-1 | Tự tính | Payment đã hạch toán và clearing | Hoàn tất duyệt, đã gửi; sao kê có ghi Nợ đúng lệnh và đã xử lý clearing |
| P2 cho S-2 | 50 | Payment đã hạch toán và clearing | Batch đang In Approval; chưa tạo medium, chưa gửi |
| P3 cho S-3 | 30 | Payment đã hạch toán và clearing, chưa xử lý lại | Ngân hàng reject trước ghi Nợ; reference đã xác minh, chưa có tiền ra |

Thông tin khác:

- S-2 có alternative payee F-2 với hồ sơ hợp lệ.
- Proposal của P2 đã chọn bank detail F-2 kết thúc 5201.
- Sau proposal, có yêu cầu đổi tài khoản F-2 sang đuôi 5202; thay đổi chưa được xác nhận theo dual control của hệ thống.
- Chính sách của ca học yêu cầu hoàn tất xác minh thông tin thụ hưởng trước khi giải phóng lệnh phù hợp.
- Sao kê ngoài lệnh P1 còn có phí ngân hàng 1,5 riêng, đã hạch toán chi phí; không có dòng tiền nào khác.
- Có một technical acknowledgment của P3 báo kênh gửi thành công trước khi nhận phản hồi reject. Không có bằng chứng khác cho thấy ngân hàng đã ghi Nợ P3.
- Chưa có thao tác xử lý lại P3 hoặc thanh toán khác cho các nghĩa vụ trên.

### 13.2. Yêu cầu

1. Tính phải trả thuần ban đầu, tổng payment run, số khoản nguồn được chọn và số giao dịch chuyển.
2. Tính số AP còn mở ngay sau payment run. Vì sao số đó không phản ánh toàn bộ nghĩa vụ chưa được thanh toán thành công tại ngân hàng?
3. Tính tổng tiền ngân hàng đã giảm và số dư trung gian thanh toán đi ở thời điểm 21/10 10:00.
4. Phân loại trạng thái P1, P2, P3 theo kế toán, phê duyệt và ngân hàng.
5. Nêu cần kiểm gì với alternative payee và hai bank details 5201/5202 của P2.
6. Có được dùng technical acknowledgment của P3 để kết luận đã trả không? Có nên gửi lại cả run không?
7. Giả sử quy trình được phép đã xử lý P3, làm mở lại nghĩa vụ 30 và xóa số dư trung gian tương ứng. Tính AP còn mở, trung gian còn lại và tổng phần nghĩa vụ chưa được ngân hàng thanh toán thành công.
8. Viết kết luận ngắn, chỉ rõ phần đã đối chiếu và phần cần xử lý tiếp.

Tự lập bảng trước khi đọc đáp án. Không giả định dữ liệu master mới tự đi vào batch cũ hoặc trạng thái reject tự làm đảo chứng từ trong mô hình của đề.

## 14. Đáp án và diễn giải

### 14.1. Tổng ban đầu và lần chạy

~~~
Phải trả thuần = 90 − 15 + 50 + 30 + 20 = 175
P1 = 90 − 15 = 75
Tổng payment run = 75 + 50 + 30 = 155
Khoản không chọn S-4 = 20
175 = 155 được xử lý trong run + 20 chưa chọn
~~~

Có bốn khoản nguồn được chọn: D1-I, D1-C, D2-I và D3-I. Chúng tạo ba giao dịch chuyển; credit memo của S-1 được gộp đối trừ với hóa đơn nên không tạo một lệnh chuyển riêng trong giả định này.

### 14.2. Kế toán sau payment run

Bản chất ghi nhận:

~~~
Nợ phải trả S-1                                      75
Nợ phải trả S-2                                      50
Nợ phải trả S-3                                      30
Có trung gian thanh toán đi                        155
~~~

AP còn mở là 20 của S-4. Tuy nhiên, P2 là 50 chưa gửi và P3 là 30 bị reject. Do đó, còn 100 nghĩa vụ chưa được thanh toán thành công tại ngân hàng trong phạm vi dữ kiện: 50 + 30 + 20.

Không cộng AP mở 20 với tổng payment run 155 rồi gọi 175 là toàn bộ số “đang chờ ngân hàng”. P1 75 đã được sao kê xác nhận và đối chiếu.

### 14.3. Tiền gửi và tài khoản trung gian

~~~
Tiền ngân hàng đã giảm = P1 75 + phí 1,5 = 76,5
Trung gian còn Có = 155 − 75 = 80
80 = P2 chờ duyệt 50 + P3 cần xử lý 30
~~~

Phí 1,5 ghi vào chi phí riêng. Nó không làm giảm số dư trung gian của P2/P3 trong sơ đồ giả định và không làm giảm nghĩa vụ supplier.

### 14.4. Trạng thái từng giao dịch

| Giao dịch | Kế toán | Phê duyệt/truyền | Ngân hàng | Kết luận |
|---|---|---|---|---|
| P1 | Cleared, trung gian đã đối chiếu | Hoàn tất và đã gửi | Có sao kê ghi Nợ 75 đã xử lý | Đã đối chiếu lệnh đi theo bằng chứng |
| P2 | Cleared nhưng còn 50 trên trung gian | Đang In Approval, chưa medium | Chưa gửi | Chưa thanh toán tại ngân hàng |
| P3 | Cleared, 30 còn trên trung gian | Đã truyền kỹ thuật | Reject trước ghi Nợ | Chưa thành công, cần xử lý lệnh/chứng từ cũ |

Technical acknowledgment của P3 chứng minh bước truyền đã đạt trạng thái tương ứng. Nó không phủ nhận phản hồi reject về nghiệp vụ nhận sau đó.

### 14.5. Thông tin thụ hưởng P2

Cần xác minh F-2 là người được phép nhận, kiểm bank detail mà proposal/batch hiện có đang tham chiếu, hồ sơ đổi sang 5202 và trạng thái xác nhận thay đổi.

Không coi việc supplier nguồn S-2 khác F-2 là lỗi vì đề đã cho alternative payee hợp lệ. Cũng không khẳng định lệnh sẽ dùng 5202 chỉ vì master có dữ liệu mới; hiện chưa có medium để xác minh đầu ra cuối cùng.

Sau khi hoàn tất xác minh theo chính sách, phải xử lý đối tượng payment hiện có bằng chức năng phù hợp, kiểm lại dữ liệu đầu ra và phê duyệt. Không giải phóng lệnh chỉ để qua bước đang chờ rồi dự kiến sửa dữ liệu ở ngân hàng sau.

### 14.6. Phương án xử lý P3

Không gửi lại cả run 155, vì P1 75 đã thực hiện và P2 50 chưa hoàn tất phê duyệt. Cần xử lý riêng P3 sau khi xác nhận lệnh cũ không còn được thực hiện và trạng thái FI/clearing được xử lý đúng.

Giả sử quy trình đã thực hiện kết quả được đề cho:

~~~
Nợ trung gian thanh toán đi                          30
Có phải trả S-3                                      30
~~~

Sau đó:

| Chỉ tiêu | Giá trị |
|---|---:|
| AP còn mở | 20 + 30 = 50 |
| Trung gian còn Có | 80 − 30 = 50 |
| Nghĩa vụ còn chờ xử lý trong dữ kiện | 50 AP + 50 P2 trên trung gian = 100 |
| Tiền ngân hàng đã giảm | Vẫn 76,5 |

Đây là hai vị trí kế toán khác nhau của phần chưa thanh toán thành công. Không tạo một hóa đơn mới 30 cho S-3, vì điều đó có thể ghi tăng nghĩa vụ lần thứ hai.

### 14.7. Kết luận mẫu

“Run PM007 của Q300 xử lý 155 triệu từ bốn khoản nguồn thành ba giao dịch. P1 75 triệu đã đối chiếu sao kê; phí ngân hàng 1,5 triệu được hạch toán riêng. P2 50 triệu đang chờ phê duyệt và xác minh thay đổi tài khoản của F-2, chưa gửi ngân hàng. P3 30 triệu bị reject trước ghi Nợ, cần/đã được xử lý riêng theo bằng chứng và trạng thái chứng từ thực tế. Không gửi lại toàn bộ run. S-4 20 triệu vẫn bị block ngoài lần thanh toán.”

Khi lập báo cáo thật, thay cụm “cần/đã” bằng trạng thái đã xác minh tại thời điểm chốt, nêu rõ số chứng từ và bước còn thiếu.

## 15. Hồ sơ bàn giao có thể kiểm tra lại

| Thành phần | Nội dung tối thiểu |
|---|---|
| Phạm vi | Company code, run, ngày giờ chốt, payment method, currency và kênh |
| Khoản nguồn | Invoice/credit memo, amount, due date, block và clearing link |
| Người nhận | Supplier, payment recipient, bank detail tại thời điểm dùng và căn cứ xác minh |
| Kế toán | Payment document, tài khoản trung gian, AP status và các bút toán xử lý lại |
| Phê duyệt | Batch/item, workflow/rule, người và thời điểm xử lý |
| Lệnh truyền | Medium/message ID, count/total, nội dung đã kiểm và bằng chứng gửi |
| Ngân hàng | Phản hồi gốc, reason, original reference và sao kê liên quan |
| Kết luận | Phần đã đối chiếu, phần pending/rejected/returned, hành động và người phụ trách |

Một kết luận đáng tin cậy phải nối được khoản phải trả, người thụ hưởng thực tế, lệnh đã gửi và bằng chứng ngân hàng. Khi thiếu một mắt nối, cần nêu đúng phần chưa biết và điều tra tại lớp đó, thay vì suy toàn bộ luồng từ một trạng thái trên màn hình.
