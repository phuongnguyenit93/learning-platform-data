# Truy từ hóa đơn hoặc thanh toán đến chứng từ kế toán và nguồn nghiệp vụ

## Mục tiêu và phạm vi

Một số hóa đơn, một số payment run hoặc một dòng “cleared” chưa đủ để giải thích khoản phải trả. Kết quả cần đạt là một chuỗi bằng chứng: **đối tượng ban đầu → chứng từ FI → quan hệ clearing/thanh toán → nguồn nghiệp vụ**, với đúng company code, năm, item và mốc thời gian.

Bài này hướng dẫn kiểm chứng trong SAP Functional. Người học đọc và đối chiếu chứng từ của mua hàng, kho và kế toán; không cần truy vấn bảng dữ liệu hoặc lập trình. Các bước là cách xem chứng từ và thu thập bằng chứng, không phải chỉ dẫn tạo thanh toán, sửa dữ liệu hay đảo chứng từ trên production.

Sau bài học, người học có thể:

- Bắt đầu từ hóa đơn gốc, invoice MM, FI invoice hoặc payment document mà vẫn tìm đúng nhánh.
- Phân biệt invoice document, accounting document, clearing document, payment run và bằng chứng ngân hàng.
- Truy từ FI về invoice MM và PO/GR khi có tích hợp, hoặc về hồ sơ FI trực tiếp khi không có nhánh mua hàng đó.
- Xác định một payment đã xử lý những invoice/credit memo nào.
- Giải thích invoice còn mở dù đã có payment, hoặc invoice cleared dù không có chi tiền mới.
- Lập kết luận có thể mở lại kiểm tra, gồm số tiền, ngày post, nguồn và giới hạn bằng chứng.

Các ca số trong bài dùng dữ liệu giả lập, không có số dư đầu kỳ, thuế, ngoại tệ, phí ngân hàng, chiết khấu, down payment hoặc reversal, trừ khi tình huống nói khác. Tên tài khoản chỉ vai trò nghiệp vụ, không phải mã tài khoản bắt buộc.

Ứng dụng được nêu theo SAP S/4HANA. ECC, on-premise, Private Edition và Public Edition có thể khác về giao dịch, tile, cách điều hướng và quyền. Hãy giữ nguyên logic truy vết dù tên nút khác; kiểm tra đúng release thay vì coi ảnh hoặc đường dẫn của một hệ thống là chuẩn chung.

## 1. Nhận diện đúng đối tượng đang cầm

| Điểm bắt đầu | Nó cho biết điều gì? | Chưa đủ để kết luận điều gì? |
|---|---|---|
| PDF/hóa đơn do supplier phát hành | Supplier invoice number, ngày, nội dung, amount | Chưa chứng minh đã được nhập hoặc post trong SAP |
| MM supplier invoice document | Dữ liệu invoice trong Logistics Invoice Verification | Chưa chứng minh actual posted nếu chỉ mới park/hold |
| FI invoice/accounting document | Ghi nhận kế toán theo nguồn tạo | Chưa chứng minh đã trả tiền hoặc có PO |
| Supplier line item | Dòng công nợ, amount, trạng thái tại góc nhìn đang xem | Chưa luôn chứa đủ PO item hoặc mọi nguồn nghiệp vụ |
| Payment proposal | Các khoản dự kiến xử lý theo tham số | Chưa phải payment FI đã post |
| Payment document | Hạch toán thanh toán theo nghiệp vụ | Chưa tự chứng minh mọi invoice cùng supplier đã được chọn |
| Clearing document/information | Quan hệ xử lý các open items | Chưa tự chứng minh có chi tiền mới |
| Payment medium/advice | Thông tin/file phục vụ thanh toán hoặc thông báo | Chưa tự xác nhận ngân hàng đã thực hiện thành công |
| Bank statement và chứng từ liên quan | Bằng chứng bước ngân hàng, đối chiếu theo phạm vi | Chưa tự chỉ rõ từng PO nếu là dòng gộp |

Một invoice MM đã post tạo invoice document và accounting document liên quan; việc thanh toán công nợ là nhiệm vụ FI riêng. Không cộng hai đối tượng này thành hai hóa đơn phải trả. [SAP Learning — Entering an Invoice for Stock Material](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/entering-an-invoice-for-stock-material_c5215178-39f9-4023-8c54-2a8976f9566a).

Sơ đồ định hướng:

```text
Nguồn mua hàng: PO/item → GR hoặc nghiệm thu → invoice MM
                                                ↓
Nguồn FI trực tiếp: hồ sơ khoản chi ─────────→ FI invoice
                                                ↓
                           supplier item → clearing/payment
                                                ↓
                           bank clearing → bước ngân hàng
```

Không phải mọi giao dịch đều có đủ mọi nút. FI trực tiếp có thể không có PO; invoice MM cũng có thể không có PO reference; payment on account có thể chưa được phân bổ vào invoice; clearing bằng credit memo có thể không có dòng ngân hàng.

Sơ đồ là bản đồ câu hỏi, không phải mẫu bắt buộc để điền đủ số chứng từ.

## 2. Chuẩn hóa khóa, thời điểm và phạm vi trước khi tìm

### 2.1. Một số chứng từ đơn lẻ không phải khóa đầy đủ

| Đối tượng | Khóa nên ghi nhận |
|---|---|
| FI accounting document/journal entry | Company code + document number + fiscal year |
| Supplier item | Khóa FI + line item cần theo dõi |
| MM invoice | Invoice document number + document year |
| PO item | PO number + item number |
| Material document | Material document number + document year + item |
| Payment run | Run date + identification và phạm vi company code; sau đó giữ từng payment document |
| Clearing | Clearing document, company code, năm của chứng từ clearing và clearing date |
| Hóa đơn gốc | Supplier + invoice reference + ngày + amount/currency và nội dung |
| Bước ngân hàng | Bank statement/item hoặc mã giao dịch/payment reference thích hợp theo chức năng |

SAP phân biệt số/năm của invoice MM và material document với khóa FI gồm company code, số accounting document và fiscal year. Các chứng từ riêng biệt được liên kết; không yêu cầu số MM và FI bằng nhau. [SAP Learning — Analyzing Material Valuation](https://learning.sap.com/courses/describing-master-data-for-sourcing-and-procurement/analyzing-material-valuation_f73a0789-fa13-42c1-86d1-fe6be79aa124).

Không suy loại chứng từ từ tiền tố số hoặc document type riêng lẻ. Number range và document type phụ thuộc thiết lập; một “số 510...” cần được gắn rõ là invoice MM hay FI trước khi sử dụng.

### 2.2. Năm của invoice không nhất thiết là năm payment

Ví dụ độc lập:

```text
Invoice FI:  V100 / 1900009011 / 2025
Posting date invoice: 29/12/2025

Payment FI:  V100 / 1500009012 / 2026
Clearing date: 05/01/2026
```

Nếu lấy năm 2025 của invoice để tìm payment 1500009012, kết quả có thể rỗng hoặc sai. Mở payment bằng năm của chính nó và kiểm tra quan hệ clearing.

Ghi riêng document date, posting date, clearing date và mốc báo cáo. Ngày trên invoice gốc không thay thế posting date; ngày tạo payment file không thay thế clearing date; ngày clearing trong AP không thay thế ngày ngân hàng ghi nợ.

### 2.3. Giữ cùng góc nhìn khi đối chiếu số tiền

Trước khi cộng, xác nhận amount là document currency, company-code currency hay loại tiền khác. Khi xem journal entry theo nhiều ledger hoặc G/L view, không cộng lặp cùng một nghiệp vụ qua các góc nhìn.

Nếu một invoice có nhiều dòng phân bổ, supplier line tổng có thể không mang duy nhất một PO/item. Cần quay về invoice source để xem item references, thay vì dùng amount header làm giá trị của từng item.

Dữ liệu scope tối thiểu nên được ghi ở đầu phiếu kiểm tra:

```text
Hệ thống/tenant:
Company code:
Supplier:
Mốc chốt cần trả lời:
Đối tượng/số ban đầu:
Loại tiền và ledger/góc nhìn:
Câu hỏi: nguồn nghiệp vụ, tình trạng công nợ hay xác nhận ngân hàng?
```

## 3. Hướng A: truy từ hóa đơn tới FI và nguồn

### Bước 1 — Tìm đúng invoice đang hỏi

Nếu bắt đầu bằng PDF hoặc supplier invoice number, tìm theo supplier, company code, reference, ngày và số tiền. Xem cả các trạng thái cần thiết, không chỉ invoice đã post.

Một invoice có thể đã được upload thành draft, park hoặc bị đảo. Tài liệu SAP về Upload Supplier Invoices nêu việc upload tạo draft invoice và gắn file làm attachment; upload thành công không tự chứng minh actual FI đã post. [SAP Help — Upload Supplier Invoices, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/210c1c5845359344e10000000a4450e5.html?workflow-scenario=WS00800193).

Khi có nhiều kết quả cùng reference, không chọn dòng đầu tiên. So supplier, company code, currency, amount, trạng thái và liên kết reversal. Nếu chưa đủ thông tin để phân biệt, kết luận “chưa xác định được bản ghi tương ứng”, không tự lấy chứng từ gần ngày nhất.

### Bước 2 — Xác nhận trạng thái và mở accounting document

Nếu là invoice MM, mở invoice document và dùng chức năng journal entries, follow-on documents, accounting documents hoặc process flow được hỗ trợ. Ghi đầy đủ khóa FI, trạng thái và các dòng thực tế.

Nếu là invoice FI trực tiếp, mở FI document và đọc nguồn/hồ sơ khoản chi của chính nghiệp vụ. Create Incoming Invoices được SAP mô tả cho invoice không có PO trong Financial Accounting; vì vậy thiếu PO có thể là đúng với luồng đó. [SAP Help — Create Incoming Invoices, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/ff26d53af3274a6b9d8a59be00a493a4.html?locale=en-US).

Có số FI chưa đủ nếu nó là parked/noted hoặc thuộc nghiệp vụ khác. Đọc status và bản chất đối tượng trước khi dùng làm bằng chứng actual posting.

### Bước 3 — Đọc supplier line và đối ứng

Đối chiếu những gì đã hỏi trên hóa đơn gốc với:

- Supplier/invoicing party và company code.
- Số tiền, tiền tệ, document/posting date.
- Dòng supplier, tài khoản đối ứng và account assignment liên quan.
- Reference, nguồn chứng từ và trạng thái reversal.
- Payment block và dữ liệu clearing nếu có.

Một invoice FI trực tiếp có thể Nợ chi phí/Có supplier trong ca đơn giản. Một invoice MM sau GR định giá có thể Nợ GR/IR/Có supplier. Nhưng cặp tài khoản không phải dấu hiệu phân loại tuyệt đối: nguồn và tham chiếu mới là bằng chứng cần mở.

### Bước 4 — Từ FI quay về nguồn invoice

Kiểm tra original/source/related document của FI. Nếu nguồn là invoice MM, mở lại invoice MM và so số, năm, amount, supplier cùng FI follow-on. Quan hệ chính thức đáng tin cậy hơn text có ghi số PO.

SAP KBA về thông tin PO trống trong Manage Supplier Line Items đề xuất dùng Original Reference Document/Reference Document Type, Related Documents trong Manage Journal Entries hoặc Display Process Flow – Accounts Payable để tìm quan hệ. PO/item có thể trống trên supplier line do một invoice gom nhiều PO. [SAP Support — KBA 3772482](https://userapps.support.sap.com/sap/support/knowledge/en/3772482).

Do đó, cột Purchasing Document trống không tự chứng minh invoice không có PO. Ngược lại, text có một số PO không tự chứng minh đã phân bổ qua Logistics Invoice Verification.

### Bước 5 — Mở PO item và chứng từ nhận khi có nhánh MM

Từ invoice MM, đọc purchasing document references ở cấp item. Mở PO/item, lịch sử/process flow, rồi mở GR hoặc chứng từ nghiệm thu theo nhánh. Kiểm tra lượng, đơn vị, giá, account assignment và các reversal liên quan.

Nếu invoice không có PO reference, đừng ép tạo một liên kết giả. SAP cho phép nhập invoice không PO trong Logistics Invoice Verification, với chức năng direct posting phù hợp. “Không PO” vì vậy chưa đủ để phân loại là FI trực tiếp. [SAP Learning — Entering Invoices Without Reference to a Purchase Order](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-without-reference-to-a-purchase-order).

Nếu là PO tiêu dùng, dịch vụ, GR không định giá hoặc loại mua hàng khác, dự kiến bút toán có thể khác ca stock. Truy nguồn trước, rồi mới đánh giá đúng/sai tài khoản theo nhánh.

### Bước 6 — Từ invoice kiểm tra tình trạng công nợ

Mở supplier item tương ứng, xem open/cleared status tại đúng key date. Nếu có clearing information, mở chứng từ clearing và xem **những item nào** đã được xử lý cùng invoice.

Không dùng payment block để kết luận invoice chưa có FI. Một invoice posted có thể đang bị chặn thanh toán. Cũng không dùng trạng thái cleared để kết luận toàn bộ giá trị invoice đã được chuyển khoản; phải xem payment, credit memo, down payment, residual hoặc nghiệp vụ đối ứng thực tế.

Đầu ra của hướng A nên đủ một câu:

> Invoice gốc ... được ghi nhận bằng FI ...; nguồn là ...; tham chiếu nghiệp vụ ...; tại mốc ... khoản mục còn mở/đã clearing qua ...; bước ngân hàng đã xác minh đến ...

Nếu mới xác minh tới FI hoặc clearing, ghi rõ giới hạn đó.

## 4. Hướng B: truy từ thanh toán tới các hóa đơn và nguồn

### Bước 1 — Xác định “thanh toán” đang là đối tượng nào

Người hỏi có thể đưa run ID, payment document, payment advice, file chuyển tiền hoặc dòng sao kê. Hãy nhận diện đúng trước khi tìm FI.

| Dữ liệu được đưa | Điểm vào kiểm tra |
|---|---|
| Run date/identification | Mở payment run, phân biệt proposal/payment status, đọc payment list |
| FI payment document | Mở đầy đủ company code/document/year và các dòng |
| Advice/file reference | Tìm payment run/payment document liên quan theo chức năng được hỗ trợ |
| Dòng sao kê | Mở bank statement item và chứng từ xử lý, rồi lần tới bank clearing/payment |
| Chỉ có supplier và tổng tiền | Tìm theo ngày, tiền tệ, reference và chứng từ liên quan; chưa ghép invoice chỉ bằng tổng |

Manage Automatic Payments có chức năng proposal, payment, payment list, log và payment media. Các đối tượng này phục vụ những bước khác nhau; status của proposal không được dùng thay cho bằng chứng payment FI đã post. [SAP Help — Manage Automatic Payments, Public Edition 2602](https://help.sap.com/docs/r/031c345485b84c8c94265be9ef61d3a8/2602.500/en-US/45698054f87c033de10000000a441470.html).

### Bước 2 — Tìm các payment documents thực sự đã post

Một payment run có thể xử lý nhiều supplier và nhiều payment documents. Run ID không phải số của một FI document duy nhất. Mở payment list/log và ghi các payment documents thuộc phạm vi đang hỏi.

Nếu run failed hoặc canceled, kiểm tra kết quả thực tế theo từng phần. SAP phân biệt những trường hợp chưa có payment documents với trường hợp đã có documents/payment orders trong hướng dẫn xử lý payment run không thành công. Không suy từ status lỗi của run rằng chắc chắn chưa post gì. [SAP Help — Resetting Unsuccessful Payments or Proposals](https://help.sap.com/docs/sap_s4hana_cloud/031c345485b84c8c94265be9ef61d3a8/26996f2bdf2f4dc0bbc318db34eeb203.html?q=payment+media).

Trong bài kiểm chứng, chỉ đọc trạng thái và kết quả. Không xóa proposal/output hoặc chạy lại thanh toán để thử xem invoice có biến mất không.

### Bước 3 — Đọc FI payment và supplier items liên quan

Đối với payment document đã tìm được, kiểm tra supplier, amount/currency, ngày post và dòng ngân hàng/bank clearing. Sau đó đọc clearing data và danh sách items được xử lý.

Một payment có thể trả nhiều invoice; một invoice có thể trải qua nhiều payment hoặc residual items. Không áp quan hệ “một payment = một invoice”.

Không tự chia tiền payment theo tỷ lệ các invoice chỉ vì tổng bằng nhau. Dùng item allocation/clearing relationships và payment list/related documents làm bằng chứng.

### Bước 4 — Mở clearing relationship, rồi mở từng invoice

Kiểm tra clearing document/date, năm của chứng từ clearing và các item tham gia. Trong nhiều nhánh payment cũng thực hiện clearing, nhưng không yêu cầu mọi clearing document đều là payment document hoặc đều chứa dòng bank.

Nếu payment được post on account, supplier debit item có thể còn mở và chưa phân bổ invoice. Nếu payment partial, original invoice có thể vẫn mở. Nếu dùng residual item, cần theo thêm khoản mục còn lại thay vì dừng ở invoice gốc đã cleared.

Từ mỗi invoice được xác nhận trong tập clearing, thực hiện hướng A: mở FI invoice → nguồn invoice MM hoặc FI → PO/item/GR hoặc hồ sơ khoản chi phù hợp.

### Bước 5 — Đối chiếu tổng giá trị được xử lý

Trong ca đơn giản không thuế/phí/chiết khấu/tỷ giá/chênh lệch:

```text
Tổng invoice được chọn − credit memo/đối ứng được dùng
    = số tiền payment, nếu không có phần còn lại hoặc nghiệp vụ khác
```

Công thức là phép kiểm tra dữ kiện của ca, không thay thế việc đọc các dòng. Nếu số tiền không bằng, xem cash discount, tax withholding, exchange differences, phí, residual item, down payment và các khoản khác thực tế. Không kết luận thiếu invoice chỉ từ phép trừ tổng.

### Bước 6 — Tách kết quả AP khỏi kết quả ngân hàng

Ở nhánh dùng bank clearing, payment FI có thể ghi Nợ supplier/Có bank clearing và clearing supplier items; bước sao kê xử lý dòng bank clearing sau đó. Khi có returned/rejected payment, còn có chứng từ xử lý tiếp.

SAP mô tả outgoing payments được khởi tạo từ payment run, được xác nhận qua bank statement và có thể bị returned sau đó; một bank statement item còn có thể là tổng nhiều payment documents. Vì vậy cần giữ payment reference và quan hệ ngân hàng, không ghép một–một chỉ bằng tổng tiền. [SAP Help — Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html).

Câu trả lời “payment đã post và invoice đã clearing trong AP; chưa có bằng chứng bước ngân hàng trong phạm vi kiểm tra” là kết luận đầy đủ nếu đó là dữ liệu đang có. Không nâng nó thành “supplier đã nhận tiền” khi chưa có bằng chứng tương ứng.

## 5. Các điểm vào trên màn hình

| Mục tiêu | SAP Fiori theo phạm vi được triển khai | SAP GUI ở hệ thống cho phép |
|---|---|---|
| Tìm supplier items và clearing data | Manage Supplier Line Items | FBL1N |
| Mở FI/journal entry và related documents | Manage Journal Entries/Display Journal Entries hoặc chức năng tương ứng | FB03 và điều hướng chứng từ gốc/liên quan |
| Xem invoice MM | Manage Supplier Invoices, Supplier Invoices List, Display Supplier Invoice – Advanced theo phạm vi | MIR4 |
| Xem PO và lịch sử item | Manage Purchase Orders/Display Purchase Order – Advanced | ME23N |
| Xem material document | Material Documents Overview/chức năng display liên quan | MIGO ở chế độ hiển thị phù hợp |
| Xem payment run/list/log | Manage Automatic Payments và các ứng dụng payment log/list được hỗ trợ | F110 và các danh sách liên quan |
| Xem quan hệ AP | Display Process Flow – Accounts Payable | Dùng quan hệ từ FI, invoice, PO và supplier items |
| Xem dòng ngân hàng | Manage Bank Statements/Reprocess Bank Statement Items theo vai trò | Chức năng sao kê được triển khai |

Đây là các lựa chọn xem dữ liệu. Không cần có mọi ứng dụng trong cùng một hệ thống, và không chuyển sang giao dịch nhập/post chỉ để tìm chứng từ khi có chức năng display phù hợp.

SAP mô tả Display Process Flow – Accounts Payable có thể bắt đầu theo loại PO, goods movement, incoming invoice, journal entry hoặc clearing entry; cần nhập các khóa theo loại được chọn và có thể xem đồ thị hoặc bảng. [SAP Help — Display Process Flow Accounts Payable, J60 Public Edition 2608](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-no/display-process-flow-accounts-payable?locale=en-US&state=PRODUCTION&version=2608).

Với Manage Supplier Line Items, có thể điều chỉnh layout để xem clearing data và đi tới journal entry; tài liệu SAP cũng mô tả đối chiếu invoice với credit memo bằng manual clearing. [SAP Learning — Managing Supplier Invoices and Line Items](https://learning.sap.com/courses/explaining-payables-invoice-processing/managing-supplier-invoices-and-line-items_e4b65dc3-036b-45c2-b73c-ff8d728442a4).

Đồ thị giúp tìm đường, nhưng cần mở các node để đọc amount, status và item. Nếu không hiện node, kiểm tra khóa, item, quyền và giới hạn ứng dụng trước khi nói chứng từ không tồn tại.

## 6. Ca chính: một payment trả hai invoice khác nguồn

### 6.1. Dữ kiện giả lập

Supplier S-TRACE được dùng trong company code V100. Có hai invoice độc lập, cùng VND:

- Invoice M-1201: vật tư stock, 20 EA × 600.000 = 12.000.000 VND, nguồn MM/LIV, tham chiếu PO 4500071000 item 10.
- Invoice F-1202: chi phí tiện ích 8.000.000 VND, nguồn FI trực tiếp, không có PO trong ca này.

Stock có giá chuẩn bằng giá PO; GR có định giá đã post đủ 20 EA. Không thuế, phí, chiết khấu, ngoại tệ, credit memo, down payment hoặc reversal. Một payment 20.000.000 VND được post để clearing cả hai invoice. Nhánh ngân hàng dùng một tài khoản bank clearing giản lược; bank statement được xử lý sau.

Các khóa chứng từ:

| Vai trò | Khóa/nguồn |
|---|---|
| PO | 4500071000/item 10 |
| GR | Material document 5000071000/2026/item 1 |
| FI của GR | V100/4900071000/2026 |
| MM invoice | 5100071000/2026 |
| FI invoice M-1201 | V100/5100071100/2026 |
| FI invoice F-1202 | V100/1900071200/2026 |
| Payment FI | V100/1500071300/2026 |
| Clearing của hai supplier invoice items | Dữ kiện ca xác nhận payment 1500071300/2026 thực hiện, ngày 10/12/2026 |
| Bank statement posting | V100/1400071400/2026, ngày 11/12/2026, được nối tới dòng bank clearing của payment |

Tất cả chứng từ actual trong ca đều posted; các liên kết ghi trong bảng đã được kiểm chứng theo dữ kiện giả lập. Không dùng các số này để tìm trong hệ thống thật.

### 6.2. Đi từ invoice vật tư

Mở invoice M-1201 → MM invoice 5100071000/2026 → FI V100/5100071100/2026. Từ invoice MM mở PO/item 4500071000/10; từ lịch sử item mở GR và FI của GR.

| Sự kiện | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GR: tồn kho | 12.000.000 | 0 |
| GR: GR/IR | 0 | 12.000.000 |
| IR: GR/IR | 12.000.000 | 0 |
| IR: supplier | 0 | 12.000.000 |

Invoice MM và FI invoice là hai đối tượng của cùng IR 12 triệu. Không cộng thành công nợ 24 triệu.

Bằng chứng cần đủ cả nguồn, PO item và accounting document; chỉ nói “tìm thấy 12 triệu trên supplier” chưa giải thích được đó là hàng gì, theo PO nào và GR nào.

### 6.3. Đi từ invoice FI trực tiếp

Mở invoice F-1202 → FI V100/1900071200/2026. Nguồn được xác nhận là FI trực tiếp; đối chiếu hồ sơ chi phí, supplier, reference và account assignment phù hợp.

| Dòng FI invoice F-1202 | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí tiện ích | 8.000.000 | 0 |
| Supplier | 0 | 8.000.000 |

Trong ca này không có material document hoặc PO để mở cho invoice F-1202. Thiếu các nút đó là phù hợp với nhánh đã xác nhận, không phải mất chứng từ.

### 6.4. Đi từ payment ngược tới hai invoice

Mở FI V100/1500071300/2026:

| Dòng payment | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Supplier — phần xử lý invoice M-1201 | 12.000.000 | 0 |
| Supplier — phần xử lý invoice F-1202 | 8.000.000 | 0 |
| Bank clearing | 0 | 20.000.000 |

Bảng biểu thị phần phân bổ theo dữ kiện. Trên màn hình, supplier lines có thể được trình bày theo cấu trúc khác; phải dùng clearing items để chứng minh hai invoice, không đòi payment luôn hiển thị đúng hai dòng supplier như bảng học tập.

Mở các items được clearing: thấy invoice FI 5100071100 và 1900071200, đúng supplier/company code, tổng Có 20 triệu. Kiểm tra clearing document/date trên từng invoice item khớp payment trong ca.

Từ invoice 5100071100, truy về MM invoice và PO/GR. Từ invoice 1900071200, truy về hồ sơ FI trực tiếp. Như vậy một payment chung không làm hai invoice có chung loại nguồn.

### 6.5. Mốc sau payment, trước bank statement

Ngay sau ngày 10/12:

| Vai trò tài khoản | Phần phát sinh thuần |
|---|---:|
| Tồn kho | Nợ 12.000.000 |
| Chi phí tiện ích | Nợ 8.000.000 |
| GR/IR | 0 |
| Supplier | 0, các invoice items được clearing theo dữ kiện |
| Bank clearing | Có 20.000.000 |
| Ngân hàng chính từ bước sao kê | Chưa có bút toán trong ca ở mốc này |

Kết luận: AP đã ghi payment và clearing hai invoice. Bank clearing còn chờ bước sao kê của ca. Không nói payment bị thiếu chỉ vì bank clearing còn Có; đó là trạng thái trung gian cần đối chiếu bước tiếp theo.

### 6.6. Mốc sau bank statement giản lược

Ngày 11/12, chứng từ ngân hàng được post và nối tới payment:

| Dòng sao kê trong nhánh giản lược | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Bank clearing | 20.000.000 | 0 |
| Ngân hàng chính | 0 | 20.000.000 |

Sau đó bank clearing của ca thuần 0 và ngân hàng chính ghi giảm 20 triệu. Bút toán sao kê không phải một lần trả thêm 20 triệu cho supplier; nó xử lý bước ngân hàng của khoản đã khởi tạo.

Mẫu báo cáo kết quả:

> Payment V100/1500071300/2026 đã xử lý invoice M-1201 12 triệu và F-1202 8 triệu, với clearing date 10/12. Invoice M-1201 có nguồn MM và liên kết PO 4500071000/item 10 cùng GR 5000071000/2026; F-1202 là FI trực tiếp. Dữ kiện có bank statement posting ngày 11/12 xử lý đúng dòng bank clearing 20 triệu. Không có khoản còn mở hoặc reversal khác trong phạm vi ca.

Kết luận này nêu từng nhánh và từng lớp bằng chứng. Không cần chép mọi dòng G/L vào báo cáo nếu khóa và phép đối chiếu đã đủ để người khác mở lại.

## 7. Các trường hợp làm thay đổi cách đọc chuỗi chứng từ

### 7.1. Cleared bằng credit memo, không có chi tiền mới

Ca độc lập: invoice FI 6 triệu Có supplier, credit memo phù hợp 6 triệu Nợ supplier. Hai khoản được manual clearing, không có payment mới và không có dòng bank trong dữ kiện.

Kết quả: invoice cleared, supplier thuần 0, tiền chi mới bằng 0. Muốn giải thích phải mở credit memo và clearing relationship, không tìm bằng được một payment document 6 triệu.

“Cleared” là trạng thái xử lý open items, không phải tên một phương thức thanh toán. Trong báo cáo, dùng câu “invoice được clearing với credit memo...” thay cho “invoice đã được trả bằng tiền” ở ca này.

### 7.2. Partial payment: đã có tiền nhưng invoice vẫn mở

Ca độc lập: invoice 10 triệu, payment 4 triệu được post theo nhánh partial payment, không chênh lệch hoặc phí.

| Khoản mục | Số tiền | Trạng thái dự kiến của nhánh |
|---|---:|---|
| Invoice | Có 10.000.000 | Còn mở |
| Partial payment | Nợ 4.000.000 | Còn mở |
| Supplier thuần | Có 6.000.000 | Cần xử lý phần còn lại |

Invoice không bị sửa amount từ 10 xuống 6 triệu. Người kiểm tra cần giữ invoice reference hoặc liên kết payment được cung cấp và đối chiếu cả hai khoản mục. Không trả lời “chưa thanh toán gì” chỉ vì invoice còn đỏ/open.

### 7.3. Residual item: invoice gốc cleared nhưng vẫn còn nghĩa vụ

Cùng dữ kiện invoice 10 triệu, chi 4 triệu, nếu chọn nhánh residual item phù hợp:

| Đối tượng | Cách đọc |
|---|---|
| Invoice gốc 10 triệu | Được clearing trong nhánh residual |
| Payment 4 triệu | Được xử lý theo nghiệp vụ |
| Residual item 6 triệu | Còn mở, cần truy tiếp về invoice gốc |
| Tiền chi mới | 4 triệu, không phải 10 triệu |

SAP phân biệt partial payment, nơi các chứng từ còn mở, với residual item, nơi chứng từ gốc/payment được clearing và tạo khoản mục mới cho phần chênh lệch. Điều kiện xử lý còn liên quan tolerance/reason code. [SAP Learning — Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

Nếu chỉ mở invoice gốc và dừng ở “cleared”, sẽ bỏ sót residual item 6 triệu. Truy tiếp related documents, invoice reference và các khoản mục còn mở; không suy nghĩa vụ đã hết từ trạng thái của một document duy nhất.

Các ví dụ trên chỉ minh họa logic lượng tiền và khoản mục. Không tự post difference/write-off để làm hết khoản mở. SAP cho phép reason code giải thích và điều khiển một số cách post residual/difference; cần đọc reason code và account movements thực tế. [SAP Help — Reason Codes, SAP ERP 6.0 EHP7](https://help.sap.com/docs/SAP_ERP_SPV/72b431fb78a649da9c8b46951e64fb88/cbe9d353ca9f4408e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.30).

### 7.4. Payment on account chưa phân bổ invoice

Có thể đã có payment debit item trên supplier nhưng chưa được clearing với invoice đang hỏi. Amount của payment bằng invoice không tự chứng minh đã phân bổ.

Cần tìm chứng từ payment, trạng thái mở và quan hệ tham chiếu/clearing thực tế. Nếu chưa có quan hệ, báo đúng là payment on account/chưa phân bổ theo dữ kiện. Không tự gán nó cho invoice mới nhất hoặc invoice có số tiền bằng nhau.

### 7.5. Open on key date và trạng thái hiện tại

Ví dụ độc lập: invoice post ngày 28/11, clearing ngày 05/12. Báo cáo “open on key date 30/11” vẫn có thể hiển thị invoice là open, dù cột clearing journal entry hiện đã có số chứng từ ngày 05/12.

SAP xác nhận đây là hành vi theo key date: khoản mục mở ở mốc quá khứ vẫn xuất hiện trong tập open tại mốc đó, đồng thời dữ liệu clearing được hiển thị vì đã được cập nhật sau này. [SAP Support — KBA 3169351](https://userapps.support.sap.com/sap/support/knowledge/en/3169351).

Do đó, lưu cả bộ lọc và clearing date trong bằng chứng. Không báo lỗi “vừa có clearing document vừa open” trước khi kiểm tra mốc chọn.

### 7.6. Park, payment block và noted item

Ba nhãn này cần được đọc riêng:

- Invoice parked: dữ liệu được lưu để xử lý tiếp; không tính như invoice actual posted chỉ vì có số.
- Invoice posted, payment blocked: đã có bút toán invoice; bước thanh toán có thể bị chặn.
- Down payment request dạng noted item: thông tin yêu cầu, không phải khoản tiền đã chi hay invoice actual.

Tài liệu SAP nêu park/save as completed có thể tạo FI document ở trạng thái parked và cập nhật PO history; vì vậy cả số FI lẫn sự xuất hiện trong lịch sử đều phải đọc cùng status. [SAP Learning — Parking of Documents](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/parking-of-documents).

SAP cũng mô tả các trường hợp invoice vượt tolerance vẫn post được nhưng bị chặn thanh toán. Không dùng payment block làm bằng chứng invoice chưa post. [SAP Learning — Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Nếu điểm bắt đầu là request hoặc payment liên quan special G/L, kiểm tra đúng line item type, indicator và chứng từ actual; không lấy request amount làm số tiền đã trả.

### 7.7. Reversal, reset clearing và returned payment

Khi thấy reversal link, giữ cả chứng từ gốc lẫn chứng từ đảo, ngày post và số tiền có dấu. Chỉ cộng trị tuyệt đối sẽ làm phóng đại phát sinh.

Reset clearing và reversal payment không phải cùng một việc. Một bước có thể thay đổi quan hệ/trạng thái khoản mục; bước khác tạo ảnh hưởng kế toán ngược. Khi đang truy vết, chỉ xác nhận điều đã xảy ra qua chứng từ, không tự thực hiện các chức năng này.

Nếu invoice có nguồn MM, kiểm tra quy trình hủy/correction của nguồn để giữ cập nhật tích hợp. Không coi một journal entry FI ngược dấu là đã hủy invoice MM.

Nếu ngân hàng trả lại payment, quan hệ AP có thể có thêm các chứng từ xử lý và khoản phải trả được mở/lập lại theo nhánh. Kết luận phải ghi mốc và xem chuỗi mới nhất; ảnh chụp “cleared” trước khi returned payment không đủ để kết luận trạng thái hiện tại.

## 8. Khi đường truy vết bị đứt

| Quan sát | Kiểm tra trước | Kết luận cần tránh |
|---|---|---|
| Không tìm được FI từ một số invoice | Đúng loại số, company code, năm, trạng thái và môi trường chưa? | “Invoice bị mất” |
| FI mở được nhưng không thấy PO | Mở original/related invoice và item references | “Chắc chắn FI trực tiếp” |
| MM invoice có số nhưng FI chưa actual | Draft/held/parked/error hay posted? | “Có số là đã ghi công nợ” |
| Payment run có ID nhưng không có payment mong đợi | Proposal/payment status, payment list và log từng phần | “Có run là đã trả” |
| Invoice có clearing nhưng không có bank | Credit memo, transfer hoặc nhánh clearing khác | “Thiếu bút toán ngân hàng” |
| Payment posted nhưng invoice còn mở | Partial/on account/residual, đúng item và mốc chưa? | “Phải chi lại” |
| Supplier tổng bằng 0 nhưng còn item mở | Bù net, special G/L, key date và clearing data | “Đã xử lý hết” |
| Tổng payment khác tổng invoice | Credit, discount, tax withholding, tỷ giá, phí, residual hoặc lựa chọn item | “Thiếu/chồng chứng từ” |
| Đồ thị trống hoặc chậm | Khóa, item, quyền và giới hạn ứng dụng | “Không có nguồn nghiệp vụ” |

Nếu Display Document Flow gặp luồng quá lớn, SAP có KBA về giới hạn hiệu năng và khuyến nghị mở các ứng dụng riêng để phân tích từng phần. Một đồ thị không tải xong không chứng minh các chứng từ không tồn tại. [SAP Support — KBA 3783921](https://userapps.support.sap.com/sap/support/knowledge/en/3783921).

Trong một số phiên bản S/4HANA, SAP còn ghi nhận tình huống tìm purchasing document trong Display Document Flow cần item để hiện đủ follow-on documents. Phần công khai của KBA là dấu hiệu để kiểm tra phạm vi tìm, không phải căn cứ suy ra mọi lỗi hoặc toàn bộ giải pháp cần đăng nhập. [SAP Support — KBA 3535694](https://userapps.support.sap.com/sap/support/knowledge/en/3535694).

Cách xử lý hợp lý là thu hẹp câu hỏi: từ supplier item mở FI, từ FI mở nguồn invoice, từ invoice mở từng PO item, từ payment mở clearing items. Nếu thiếu quyền ở một bước, ghi đúng khóa và loại quyền/thông báo bị chặn để người phụ trách xác minh tiếp. Không tự tạo hoặc sửa chứng từ nhằm “nối lại” đường hiển thị.

## 9. Phiếu bằng chứng và cách viết kết luận

### 9.1. Ghi quan hệ, không chỉ chép số

| Từ đối tượng | Quan hệ đã kiểm chứng | Tới đối tượng | Dữ liệu so khớp |
|---|---|---|---|
| Hóa đơn gốc | Được ghi nhận bằng | MM/FI invoice | Supplier, reference, currency, amount |
| Invoice MM | Tạo accounting document | FI invoice | Source/follow-on, year, company code |
| Invoice MM item | Tham chiếu | PO/item | Material/service, quantity, value |
| PO/item | Có lịch sử nhận | GR/nghiệm thu | Lượng, ngày, reversal |
| Supplier invoice item | Được xử lý trong | Clearing/payment | Item allocation, amount, date |
| Payment | Được đối chiếu bằng | Bank statement/posting | Payment/bank reference, amount và quan hệ |

Một hình đồ thị đẹp nhưng không có khóa hoặc status chưa đủ để người khác kiểm tra lại. Ngược lại, bảng quan hệ rõ khóa và phép so khớp có thể đủ dù người xem không có cùng bố cục màn hình.

### 9.2. Kết luận theo bốn lớp

1. **Nhận diện:** hóa đơn/payment nào, supplier/company code và mốc chốt.
2. **Hạch toán:** FI nào đã post, amount/currency và nguồn.
3. **Công nợ:** item nào còn mở hoặc clearing với những đối tượng nào.
4. **Ngân hàng và giới hạn:** đã xác minh tới bước nào, còn thiếu bằng chứng gì.

Mẫu ngắn:

```text
Đối tượng bắt đầu: ...
FI/nguồn nghiệp vụ: ...
PO/GR hoặc hồ sơ FI trực tiếp: ...
Clearing/payment: ...
Kết quả tại mốc ...: ...
Bước ngân hàng: ...
Chưa xác minh được: ...
```

Không dùng “đã thanh toán” làm một nhãn duy nhất cho cả proposal, payment posting, AP clearing và bank confirmation. Nếu người dùng hỏi về một lớp, trả lời trực tiếp lớp đó rồi nói rõ phần đã kiểm tra thêm.

## 10. Bài tập độc lập: lần theo payment có credit memo

### 10.1. Dữ kiện

Toàn bộ dữ kiện sau thuộc ca riêng, company code V200, supplier S-EX, VND. Không số dư đầu kỳ, thuế, ngoại tệ, phí, chiết khấu, down payment, xuất kho hoặc reversal.

| Mã | Bằng chứng được cung cấp |
|---|---|
| PO | 4500092000/item 10, stock MAT-X, 15 EA × 600.000 = 9.000.000; giá chuẩn bằng giá PO |
| GR | Material document 5000092000/2026/item 1; FI V200/4900092000/2026 posted ngày 05/12: Nợ tồn kho 9.000.000, Có GR/IR 9.000.000 |
| I-A | Supplier reference EX-M01; MM invoice 5100092000/2026 posted ngày 06/12, có PO/item reference; FI V200/5100092100/2026: Nợ GR/IR 9.000.000, Có supplier 9.000.000 |
| I-B | Supplier reference EX-F02; nguồn FI trực tiếp; FI V200/1900092200/2026 posted ngày 07/12: Nợ chi phí 6.000.000, Có supplier 6.000.000 |
| C-B | Credit memo FI liên quan I-B, V200/1600092300/2026 posted ngày 08/12: Nợ supplier 1.000.000, Có chi phí 1.000.000 |
| Proposal | Run date 11/12, ID EX01; proposal dự kiến chi 14.000.000, chưa có payment FI ở thời điểm proposal |
| P1 | FI V200/1500092400/2026 posted ngày 12/12: Nợ supplier 14.000.000, Có bank clearing 14.000.000 |
| Clearing | Đã xác nhận I-A, I-B và C-B được xử lý cùng P1; clearing date 12/12, đúng company code và năm của P1 |
| Ngân hàng | Chưa cung cấp bank statement, bank confirmation hoặc chứng từ xử lý sao kê |

Tại ngày 13/12, một người chạy report “Open on Key Date = 10/12”. Report vẫn hiển thị các invoice trong tập open tại mốc đó, đồng thời cột clearing journal entry đã có P1.

Yêu cầu:

1. Vẽ hoặc viết chuỗi từ I-A về PO/GR và FI; chuỗi từ I-B về nguồn phù hợp.
2. Bắt đầu từ P1, cần mở những invoice/credit memo nào? Vì sao payment chỉ 14 triệu trong khi hai invoice cộng 15 triệu?
3. Có bao nhiêu FI documents actual posted được chỉ rõ trong dữ kiện? Có được cộng MM invoice như thêm một khoản phải trả nữa không?
4. Tính phần phát sinh thuần tồn kho, chi phí, GR/IR, supplier và bank clearing sau P1, trước bước ngân hàng.
5. Proposal ngày 11/12 có chứng minh đã chi 14 triệu không?
6. Có đủ bằng chứng nói supplier đã nhận tiền thành công chưa?
7. Vì sao report key date 10/12 vẫn hiển thị open dù có clearing document P1?
8. Nếu cột PO trong supplier line item của I-A trống, bước kiểm tra tiếp theo là gì?
9. Nếu đồng nghiệp đề xuất tạo payment mới vì “report vẫn open”, cần phản hồi thế nào?

### 10.2. Phần tự đối chiếu

**Câu 1.** I-A → MM invoice 5100092000/2026 → FI V200/5100092100/2026; từ MM item → PO 4500092000/10 → GR 5000092000/2026/1 → FI V200/4900092000/2026. I-B → FI V200/1900092200/2026 → hồ sơ chi phí FI trực tiếp; không cần một PO không có trong ca.

**Câu 2.** P1 clearing hai invoice I-A và I-B cùng credit memo C-B. Phép đối chiếu: 9.000.000 + 6.000.000 − 1.000.000 = 14.000.000. Credit memo làm giảm nghĩa vụ; không phải thiếu 1 triệu payment.

**Câu 3.** Có năm FI documents actual được nêu: FI của GR, FI của I-A, FI của I-B, credit memo C-B và payment P1. MM invoice là nguồn liên kết của FI I-A, không phải một công nợ thứ hai. Proposal không cộng vào tập FI actual posted.

**Câu 4.** Phần phát sinh sau P1:

| Vai trò | Phép tính | Kết quả |
|---|---|---:|
| Tồn kho | GR của MAT-X | Nợ 9.000.000 |
| Chi phí | I-B 6.000.000 − C-B 1.000.000 | Nợ 5.000.000 |
| GR/IR | Có 9.000.000 tại GR, Nợ 9.000.000 tại I-A | 0 |
| Supplier | Có 15.000.000 − Nợ credit memo 1.000.000 − Nợ payment 14.000.000 | 0 |
| Bank clearing | Có từ P1, chưa có sao kê đối ứng | Có 14.000.000 |

Dữ kiện đã xác nhận clearing của các supplier items; không chỉ dựa vào tổng 0 để tự suy ra trạng thái. Tồn kho Nợ 9 + chi phí Nợ 5 cân với bank clearing Có 14 trong phần phát sinh thuần của ca.

**Câu 5.** Không. Proposal là dự kiến. P1 ngày 12/12 mới là bằng chứng payment FI posted được cung cấp.

**Câu 6.** Chưa đủ. Đã xác nhận payment posting và AP clearing, nhưng chưa có bằng chứng bước ngân hàng. Bank clearing còn Có 14 triệu trong phạm vi ca cần được đối chiếu tiếp.

**Câu 7.** Clearing date 12/12 sau key date 10/12. Các khoản còn mở ở mốc 10/12, dù dữ liệu clearing cập nhật sau đó đã hiển thị trong cột. Đây không phải bằng chứng cần thanh toán lại.

**Câu 8.** Mở original reference/related documents để tìm MM invoice 5100092000/2026, rồi purchasing references của item. Không kết luận I-A không có PO chỉ từ cột trống trên supplier line tổng.

**Câu 9.** Trước hết kiểm tra bộ lọc key date và P1 đã post/clearing ngày 12/12. Report lịch sử không tạo thêm một nghĩa vụ mới; không lập payment trùng chỉ vì các item vẫn xuất hiện trong tập open ở ngày 10/12.

### 10.3. Câu hỏi mở rộng

Invoice 10 triệu được payment 4 triệu theo nhánh residual item. Invoice gốc đã cleared. Một người chỉ gửi ảnh invoice gốc và nói “không còn phải trả”. Bằng chứng bổ sung tối thiểu là gì?

Phần tự đối chiếu: cần residual item 6 triệu, quan hệ tham chiếu tới invoice gốc, trạng thái còn mở và payment 4 triệu; sau đó kiểm tra có xử lý tiếp/reversal nào không. Trạng thái cleared của invoice gốc riêng lẻ chưa đủ kết luận hết nghĩa vụ.

## 11. Danh sách kiểm tra trước khi trả lời

- Đã xác định đúng loại số ban đầu và khóa đầy đủ.
- Đã ghi company code, supplier, năm, item cần thiết và mốc chốt.
- Đã phân biệt invoice gốc, invoice MM, FI invoice, proposal, payment và clearing.
- Đã mở source/follow-on/related documents để chứng minh nguồn.
- Đã truy về đúng PO item/GR hoặc hồ sơ FI trực tiếp theo nhánh.
- Đã kiểm tra amount/currency và không cộng lặp MM invoice với FI.
- Đã xem các credit, partial/residual/on-account và reversal liên quan.
- Đã tách trạng thái tại key date khỏi trạng thái hiện tại.
- Đã phân biệt AP clearing với bước ngân hàng.
- Đã ghi rõ phần chưa xác minh thay vì suy từ màn hình trống.

Một kết luận hữu ích phải nối được **chứng từ, quan hệ và số tiền**. Khi ba yếu tố khớp trong cùng phạm vi, người kiểm tra có thể giải thích một hóa đơn đến từ đâu, payment đã xử lý những khoản nào và còn bước gì chưa được chứng minh.
