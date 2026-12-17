# Kiểm chứng hóa đơn qua mạng bị chặn, hóa đơn trùng hoặc credit memo rồi đối chiếu công nợ tại S/4HANA

## 1. Mục tiêu và kết quả cần chứng minh

Một supplier thấy invoice “Approved” trên mạng không có nghĩa tiền đã được thanh toán. Một invoice bị chặn thanh toán vẫn có thể đã ghi tăng công nợ tại S/4HANA. Một credit memo đã được gửi chưa chắc đã ghi giảm công nợ. Hai message có cùng invoice reference cũng chưa đủ để kết luận phải đảo một chứng từ.

Nhiệm vụ kiểm chứng là theo dấu **nghĩa vụ thương mại → chứng từ mạng → xử lý tích hợp → chứng từ invoice/FI → open item hoặc clearing**, rồi giải thích mọi khác biệt. Kết quả cần trả lời:

- Invoice bị chặn ở đâu, vì lý do gì và đã được hạch toán chưa?
- Dấu hiệu trùng là một lần gửi lại, một bản nhập lặp hay hai nghĩa vụ hợp lệ?
- Credit memo điều chỉnh quantity, giá trị hay đảo toàn bộ invoice, và đã giảm công nợ chưa?
- Số dư phải trả tại ngày chốt gồm những FI items nào, có payment block hoặc clearing nào?
- Hành động tiếp theo thuộc supplier, AP, mua hàng, kho, MM/FI hay integration?

Đầu ra là một bảng đối chiếu có nguồn chứng cứ, số tiền cùng cơ sở, trạng thái theo từng lớp, nguyên nhân đã xác minh hoặc đang điều tra, owner và tiêu chí xác nhận xử lý.

Bài thuộc chương “Mua sắm và công tác”, tập trung SAP Business Network/SAP Ariba invoicing và công nợ supplier tại S/4HANA. Không giả định dữ liệu công tác từ SAP Concur có cùng tuyến invoice hoặc cùng quy tắc credit memo. Mọi mã và số tiền trong tình huống là dữ liệu đào tạo độc lập.

## 2. Xác định tuyến xử lý và ngôn ngữ trạng thái

### 2.1. Hai tuyến thường cần phân biệt

| Tuyến minh họa | Chuỗi chính | Vị trí có thể phát sinh ngoại lệ |
|---|---|---|
| Invoice qua mạng về S/4HANA | Supplier → SAP Business Network → tích hợp → S/4HANA | Validation mạng; routing; mapping; invoice verification; posting; payment block |
| Invoice qua SAP Ariba invoicing | Supplier → SAP Business Network → SAP Ariba Buying and Invoicing/Invoice Management → tích hợp → ERP | Các lớp trên, cộng invoice reconciliation/approval và bước external reconciliation tùy thiết kế |

Không vẽ một tài liệu Invoice Reconciliation của SAP Ariba nếu tuyến hiện tại không sử dụng ứng dụng đó. Cũng không bỏ qua nó khi tổ chức đang dùng Ariba xử lý exceptions trước khi gửi ERP.

Trong SAP Ariba, **Invoice Reconciliation (IR)** là một approvable document tạo từ invoice để xử lý sai lệch với order/contract/receipt và kiểm tra thông tin trước khi phê duyệt thanh toán. Nó không phải là bằng chứng độc lập rằng FI đã post. [SAP — Invoice Reconciliation (IR)](https://help.sap.com/docs/buying-invoicing/approvables-reference-guide/invoice-reconciliation-ir)

Trong MM, “invoice receipt” cũng thường viết tắt IR. Trong bài này:

- **Ariba IR**: tài liệu invoice reconciliation của SAP Ariba.
- **MM invoice/IR posted**: invoice receipt đã được hạch toán trong quy trình invoice verification.
- **FI item**: dòng công nợ/accounting tương ứng tại S/4HANA.

Ghi tên đầy đủ hoặc cột có tiền tố để tránh nhầm hai nghĩa của IR.

### 2.2. Routing status và document status không phải một trục

SAP Business Network theo dõi routing và trạng thái invoice. Cần giữ cả raw status, thời điểm, history và thông điệp chi tiết. “Đã gửi” có thể nói về chặng truyền; “Approved” có thể nói về xử lý invoice. Không dịch tất cả thành một cột “đã thanh toán”. [SAP — Invoice Status Levels](https://help.sap.com/docs/business-network-for-trading-partners/business-network-invoicing/invoice-status-levels-dd32e3cdf0181014b311e168b7ea6d6b)

| Quan sát | Điều có thể biết | Điều chưa được suy ra |
|---|---|---|
| Failed ở chặng routing | Có lỗi định tuyến/truyền theo history cụ thể | Chưa chứng minh target chưa từng tạo chứng từ |
| Rejected | Có từ chối/validation failure theo lớp và lý do | Chưa tự chứng minh một invoice posted trước đó đã đảo |
| Sent/đã tới hệ thống buyer | Một chặng nhận đã xảy ra theo thiết kế | Chưa chứng minh approval, posting hoặc payment |
| Approved | Đã có cập nhật approval/matching theo tuyến | Chưa chứng minh tiền đã rời ngân hàng hay FI đã cleared |
| Paid | Có cập nhật thanh toán theo cơ chế phản hồi | Cần nối remittance/payment/clearing và ngày để xác minh |
| Canceled | Có trạng thái hủy ở lớp được báo | Không tự đồng nghĩa mọi chứng từ ERP đã reversal và clearing |

Tài liệu buyer administration của SAP định nghĩa các trạng thái như Sent, Approved, Rejected, Failed và Canceled. Chi tiết phụ thuộc trải nghiệm mạng và tuyến được triển khai; luôn dùng history để xác định sự kiện thực. [SAP — Invoice Document Status Levels](https://help.sap.com/docs/business-network-for-procurement/business-network-buyer-administration/invoice-document-status-levels-dd665325f0181014a3d4d2ee1e7dd93c)

### 2.3. Từ “blocked” phải kèm đối tượng

| Loại chặn | Đối tượng bị dừng | Có công nợ posted không? |
|---|---|---|
| Validation hoặc rule mạng không đạt | Invoice chưa qua bước nhận/gửi hợp lệ | Không suy; phải tìm target, có thể chưa có |
| Ariba exception/approval chưa xong | Ariba IR hoặc luồng gửi ERP | Không suy từ status Ariba |
| Inbound error/parked/not posted tại ERP | Chứng từ chờ xử lý hoặc chưa hạch toán | Thông thường chưa tạo nghĩa vụ posted từ bản này; xác minh FI thực |
| Posted invoice payment block | Khoản đã hạch toán bị chặn trả tiền | Có thể đã có đầy đủ FI payable |
| Supplier/payment proposal block | Thanh toán bị hạn chế ở master/item/proposal | Không thay đổi nghĩa vụ posted chỉ vì bị chặn |
| Lệnh thanh toán/ngân hàng lỗi | Chặng chi tiền chưa hoàn tất | Cần xem payment, clearing và reversal thực tế |

Một case chỉ ghi “blocked invoice” là thiếu dữ liệu để điều phối. Ghi **block layer, object ID, reason, posting status, payment block và action owner**.

## 3. Khóa ngày chốt và khóa chứng từ

### 3.1. Manifest cho lần đối chiếu

| Nhóm | Thông tin cần ghi |
|---|---|
| Môi trường | Realm/network account; business system/client S/4HANA; release; test/production |
| Tuyến | Network trực tiếp ERP hay qua SAP Ariba invoicing; middleware/giao diện |
| Tổ chức | Company code; supplier/invoicing party; purchasing organization/plant khi liên quan |
| Phạm vi FI | Normal/special G/L; tài khoản đối chiếu; loại currency; có payment/draft/reversal không |
| Thời điểm | Key date; posting-date cutoff; extraction timestamp; timezone khi dùng giờ |
| Source identity | Supplier invoice number; document type; invoice date; network document ID/version |
| Integration | Message/correlation ID; attempt/version; sender/receiver; timestamps |
| ERP identity | MM invoice number/fiscal year; FI document/company/fiscal year/line item |
| Đối chiếu mua | PO/item; GR/return/service entry khi phù hợp; credit/reference |
| Giá trị | Gross/net/tax/cost; currency; quy ước dấu; amount type |
| Trạng thái | Raw status từng hệ thống, observed timestamp, posted/parked, blocked/open/cleared |
| Truy vết | Liên kết bản gốc, resubmission, cancellation, credit memo, reversal và payment |

Network document ID, supplier reference và accounting document number là ba khóa khác nhau. Invoice reference có thể bị cắt ngắn hoặc chuẩn hóa trong một field đích; cần giữ giá trị nguyên gốc và quy tắc mapping.

Công nợ FI nên xác định bằng company code + document number + fiscal year + line item theo cấu trúc thực. Không nối chỉ bằng số accounting document nếu đang có nhiều company hoặc năm.

### 3.2. Ngày chốt khác ngày quan sát

Tình huống bài dùng:

- Ngày chốt: **30/06/2026**.
- Thời điểm trích minh họa: **02/07/2026**.
- Chỉ postings hợp lệ đến ngày chốt được tính vào snapshot công nợ.
- Clearing sau 30/06 không làm item biến mất khỏi danh sách open tại 30/06.
- Cập nhật mạng ngày 02/07 được lưu như thông tin biết sau cutoff, không viết lại sự kiện tháng 06.

Một FI item hiện tại có clearing document vẫn có thể được hiển thị open tại key date cũ nếu clearing xảy ra sau ngày đó. Đây là lý do phải xem clearing date cùng bộ lọc key date. [SAP — Cleared Items Displayed as Open at a Key Date](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

Nếu công cụ chỉ hiển thị current status, ghi giới hạn và tìm nguồn lịch sử/snapshot phù hợp. Không đổi nhãn bảng hiện tại thành “tại 30/06” mà chưa tái lập cutoff.

### 3.3. Một nghĩa vụ có thể có nhiều đối tượng kỹ thuật

```mermaid
flowchart LR
    A["Invoice thương mại<br/>supplier reference + legal identity"] --> B["Network invoice<br/>document ID + version"]
    B --> C["Message attempts<br/>correlation + timestamps"]
    C --> D["ERP invoice<br/>MM object nếu có"]
    D --> E["FI supplier item<br/>company + year + document + line"]
    E --> F["Payment/clearing<br/>documents + dates"]
    A --> G["Credit memo/correction<br/>đúng reference và loại điều chỉnh"]
    G --> C
```

Một resend có thể là một attempt mới của cùng nghĩa vụ, không phải invoice mới để cộng thêm payable. Ngược lại, hai chứng từ thương mại độc lập có thể cùng amount/date; không gộp chỉ vì các số giống nhau.

## 4. Quy ước dấu và cơ sở công nợ

### 4.1. Dấu báo cáo của bài

Để dễ đọc:

- Invoice làm tăng số phải trả supplier: **dương**.
- Credit memo/reversal/payment làm giảm số phải trả trong phép đối chiếu thích hợp: **âm**.
- Supplier FI invoice thường có credit trên dòng AP; credit memo/payment thường có debit trên AP trong tình huống thông thường.
- Raw amount ở payload/UI có thể dùng transaction type và debit/credit indicator thay cho dấu âm trực tiếp.

Đây là quy ước trình bày, không yêu cầu mọi field SAP phải có cùng dấu. Cần giữ amount nguồn, currency, debit/credit, document type và giá trị đã chuẩn hóa.

Với credit memo, kiểm tra ngữ nghĩa transaction và mapping dấu. Không đổi đồng thời document type sang credit rồi tự đảo amount lần nữa nếu interface đã quy định cách biểu diễn; nguy cơ làm credit tăng payable.

### 4.2. Công thức và giới hạn

```text
Số dư phải trả chuẩn hóa trong scope
= tổng invoice posted hợp lệ
− tổng credit/reversal hợp lệ
− các payment/offset thích hợp trong cùng scope
± các postings khác có chứng từ và giải thích
```

Để tính **open balance**, lấy các FI items open tại key date theo đúng phạm vi. Để giải thích diễn biến, xem cả open và cleared/all items cần thiết. Không chỉ lấy invoice totals trên mạng trừ credit totals trên mạng, vì một phần có thể chưa post hoặc đã bị từ chối.

Số dư net bằng 0 không chứng minh items đã được clearing. Hai open items +7 và −7 triệu vẫn có thể chưa cleared. Ngược lại, một invoice đã cleared bằng payment không còn open nhưng vẫn phải xuất hiện trong lịch sử đối chiếu.

Phân biệt:

| Chỉ tiêu | Ý nghĩa |
|---|---|
| AP posted/open balance | Nghĩa vụ và offsets đã vào FI theo phạm vi/key date |
| Blocked payable | Phần payable posted đang có payment block xác minh được |
| Disputed amount | Khoản đang tranh chấp; không tự giảm khỏi sổ |
| Pending invoice/credit | Chứng từ đang chờ trước posting; chưa thay AP từ bản đó |
| Payment proposal | Kế hoạch/đề xuất trả; chưa tự là tiền đã trả |
| Clearing | Trạng thái FI có chứng từ/ngày clearing; không tự chỉ bằng thanh toán tiền |
| GR/IR balance | Tài khoản đối chiếu nhận hàng–invoice, khác AP gross/open |

Nếu GR 80 EA nhưng invoice posted 100 EA, AP có thể là toàn bộ invoice 100 EA dù một phần vượt receipt. Không chỉ đưa phần variance vào payable.

### 4.3. Không trộn loại tiền và thành phần

Khi có thuế, freight, withholding, retention, FX hoặc special G/L, tách các thành phần và đọc FI thực tế. AP gross không bằng goods net trong nhiều tình huống hợp lệ. Với nhiều currency, đối chiếu theo từng loại tiền hoặc nêu rõ phép chuyển đổi dùng cho báo cáo.

Bộ số liệu chính dưới đây cố ý đơn giản: VND, không có thuế, FX, freight, withholding, retention hoặc cash discount. Đây là giả định số học, không phải hướng dẫn bỏ thuế trong invoice thật.


## 5. Bộ tình huống đào tạo tại 30/06/2026

### 5.1. Dữ kiện chung

- Company CL10; supplier/invoicing party V1000 tại business system S4-TRAIN.
- Mỗi mã A–J là một nghĩa vụ hoặc nhóm chứng từ độc lập; mọi mã chứng từ là nhãn đào tạo.
- Tất cả số tiền trong bảng là **triệu VND**, theo quy ước payable dương.
- Không có số dư đầu kỳ hoặc postings ngoài bộ này trong scope mô phỏng.
- Các invoice/credit có ký hiệu “posted” đã có FI supplier item tương ứng.
- Parked, rejected, inbound error hoặc chưa post không được cộng như posted AP.
- Không thực hiện hạch toán, release block, clearing hoặc payment thật từ bài tập.
- Trạng thái mạng không được tự suy từ trạng thái FI; chỉ các quan sát được nêu mới là dữ kiện.

### 5.2. Bảng dữ kiện nguồn và đích

| Case | Chứng từ và sự kiện đến 30/06 | Quan sát ERP/FI tại cutoff |
|---|---|---|
| **A — rejected trước ERP** | Invoice NET-A, reference INV-A, amount 30; validation mạng từ chối do thiếu trường buyer yêu cầu. Đã xác minh chưa có target invoice/FI trong scope | AP từ NET-A = 0; đang chờ correction có kiểm soát |
| **B — lỗi routing** | Invoice NET-B amount 12; history có routing failure. Kiểm tra correlation và target đã xác nhận chưa tạo ERP invoice | AP từ NET-B = 0; không gửi lại mù |
| **C — posted nhưng payment blocked** | PO 100 EA × 100.000 VND; GR 80 EA; invoice INV-C 100 EA = 10, posted 20/06; quantity variance, payment block đã xác minh | Một AP item +10 open, toàn invoice blocked; GR value 8 và IR goods 10 cho GR/IR debit 2 theo giả định |
| **D — bản nghi trùng bị ngăn trước post** | Bản gốc INV-D = 22 posted 15/06. Một lần gửi/bản nhập thứ hai amount 22 bị dừng bởi duplicate control trước posting; đã xác minh không có FI item thứ hai | Một AP item +22 open; không cộng candidate thêm 22 |
| **E — trùng đã post thực sự** | Một hóa đơn thương mại INV-E = 15. Bản nhập thủ công E-1 và bản qua mạng E-2 đều đã post, mỗi bản +15; điều tra đã xác nhận cùng một nghĩa vụ, không phải hai lần giao hợp lệ | Hai AP items tổng +30 open; cả hai vẫn tồn tại tại cutoff; phương án correction chưa thực hiện |
| **F — credit do trả quantity** | Invoice INV-F: 100 EA × 200.000 = 20, posted 10/06. GR ban đầu 100; return 20 ngày 24/06. Credit CM-F: 20 EA = 4 đã post 28/06, đúng reference | AP invoice +20 và credit −4 đều open, net +16; GR net 80, IR net 80 trong giả định |
| **G — giảm giá trị, không giảm quantity** | Invoice INV-G: 60 EA × 200.000 = 12 posted. Subsequent credit SC-G = 0,6 đã post, điều chỉnh giá cho lượng đã invoice; không thay đổi quantity | Hai open AP items +12 và −0,6, net +11,4; quantity invoice vẫn 60 EA |
| **H — credit chưa post** | Invoice INV-H +18 posted. Supplier gửi credit CM-H = 3, được chấp nhận ở bước nguồn theo tuyến, nhưng inbound ERP đang lỗi; đã xác minh chưa có credit FI | Một AP item +18 open; pending credit −3 ghi riêng, chưa giảm AP |
| **I — đã thanh toán và cleared** | Invoice INV-I +9 và payment/offset −9 đã post; clearing date 25/06, chứng từ clearing đã xác minh. Status feedback tới mạng đang chậm theo log | Open AP tại 30/06 = 0; all-item history giữ invoice và payment |
| **J — đảo đủ, chưa clearing** | Invoice INV-J +7 và reversal tương ứng −7 đều posted trong tháng 06, đúng liên kết; đến cutoff hai FI items vẫn open theo giả định | Hai open items +7 và −7, net 0; cần kiểm tra tuyến clearing kỹ thuật |

D không tự động là E. D có candidate bị ngăn trước posting; E đã có hai liabilities posted. A/B không có target theo **bằng chứng tìm kiếm và log được cung cấp**; một nhãn Rejected/Failed đơn lẻ không đủ tạo kết luận đó trong môi trường thực.

Case I cũng không có nghĩa mọi nhãn Paid luôn đi sau clearing theo cùng thứ tự. Dữ kiện chỉ chứng minh payment/clearing của case này đã có, còn feed mạng cần được xử lý.

### 5.3. Tính công nợ từ FI thực tế

| Case | FI payable chuẩn hóa | Net open tại 30/06 |
|---|---|---:|
| A | Chưa post | 0 |
| B | Chưa post | 0 |
| C | +10 | 10 |
| D | +22; candidate không post | 22 |
| E | +15 +15 | 30 |
| F | +20 −4 | 16 |
| G | +12 −0,6 | 11,4 |
| H | +18; credit pending chưa post | 18 |
| I | Invoice/payment đã cleared 25/06 | 0 |
| J | +7 −7, vẫn open | 0 |
| **Tổng** | **Theo scope và ngày chốt** | **107,4** |

Các số kiểm soát bổ sung:

```text
Open AP dương:
C 10 + D 22 + E 30 + F 20 + G 12 + H 18 + J 7
= 119,0 triệu VND

Open AP âm:
F −4 + G −0,6 + J −7
= −11,6 triệu VND

Net open AP = 119,0 − 11,6 = 107,4 triệu VND

Số FI open items:
C 1 + D 1 + E 2 + F 2 + G 2 + H 1 + J 2 = 11 items

Tổng tuyệt đối open items = 119,0 + 11,6 = 130,6 triệu VND
```

Không cộng A 30, B 12, candidate D 22 hoặc pending CM-H −3 vào AP posted. Chúng thuộc hàng đợi xử lý và exposure/pending riêng. Không xóa một duplicate đã post khỏi số 107,4 chỉ vì đã xác định nó không nên tồn tại: phải chờ correction hợp lệ và kỳ posting tương ứng.

Known payment-blocked amount trong dữ kiện là **10 triệu của C**, gồm cả invoice. E có 30 triệu đang cần quyết định chống trả lặp, nhưng bài không tự giả định hai items đã có block. Phải xác minh và xử lý theo quyền, không gọi toàn bộ disputed amount là blocked amount.

### 5.4. Tách số sổ khỏi số sau phương án dự kiến

Nếu sau cutoff:

- E được correction hợp lệ giảm duplicate 15 triệu;
- H được posted credit hợp lệ 3 triệu;
- các case khác không thay đổi;

thì net open trong mô phỏng sau hai correction sẽ là:

```text
107,4 − 15 − 3 = 89,4 triệu VND
```

89,4 không phải snapshot 30/06. Đây là số diễn biến dự kiến sau các bút toán đã giả định hoàn tất. Trước khi thực hiện, phải ghi “phương án/expected”, không báo đã giảm công nợ.

Nếu C có receipt còn lại 20 EA và block được release hợp lệ sau đó, **AP không giảm chỉ vì release block**. Nếu J được clearing hai dòng cân, net AP cũng không đổi. Những hành động này thay trạng thái hoặc đối chiếu tài khoản, không tự là payment hay credit.

## 6. Kiểm chứng invoice bị chặn

### 6.1. Bắt đầu bằng sự kiện dừng đầu tiên

Lấy history và log để lập một timeline:

```text
Supplier submit
→ Network validation/routing
→ Ariba receive/reconciliation nếu có
→ Middleware transform/send
→ ERP receive/validate
→ park/post
→ payment block/release
→ proposal/payment/clearing
→ status feedback
```

Tại mỗi chặng, ghi object ID, timestamp, raw status, error/reason và bước sau có tồn tại chưa. Không tìm một từ “blocked” rồi nhảy thẳng tới release trong SAP.

Với A, sửa trường thiếu là một vấn đề validation. Với C, invoice đã post và đang payment blocked do quantity variance. Hai case cần owner và bằng chứng khác nhau.

### 6.2. Network rejection và routing failure

Với một invoice bị từ chối hoặc truyền lỗi:

1. Đọc history, mã lỗi và lớp phát sinh.
2. Xác minh sender/receiver, invoice reference và đúng business system.
3. Tìm target bằng correlation và khóa nghiệp vụ; không chỉ tìm đúng một chuỗi reference.
4. Kiểm tra các attempts trước, bản sửa và đường nhập khác.
5. Xác định điều kiện được sửa/resubmit/reuse number theo rule thực tế.
6. Retest và kiểm tra chỉ có một invoice hợp lệ ở target.

Các rule mạng có thể quản lý việc reuse invoice numbers, kể cả trạng thái rejected/failed/canceled. Không yêu cầu supplier đổi số hóa đơn tùy tiện để vượt kiểm soát trùng; cách resubmit và chứng từ pháp lý phải đi theo rule và quy trình phù hợp. History có vai trò giải thích lý do và các lần xử lý. [SAP — SAP Business Network Guide to Invoicing](https://help.sap.com/doc/dd362376f01810148c09851c66fb173f/2405/en-US/ANInvoicingGuide.pdf#page=137)

Một lỗi routing có thể là lỗi transient, endpoint hoặc dữ liệu. Không sửa giá/quantity để chữa một lỗi kết nối. Trước replay, xác minh chứng từ đích chưa được tạo ở một attempt đã xử lý nhưng confirmation không về.

### 6.3. Ariba exception không phải ERP payment block

Nếu dùng SAP Ariba invoicing, kiểm tra invoice, Ariba IR, exception type, approvers và trạng thái export/external reconciliation. Approval trong Ariba và posting ở ERP có thể là các bước riêng tùy payment model/tuyến.

SAP mô tả nhiều nhánh status flow: có thể awaiting external reconciliation, push failed hoặc paying failed, và network status không có quan hệ một-một với FI posting. Vì vậy phải dùng đúng flow của site. [SAP — Invoice and Invoice Reconciliation Status Flow](https://help.sap.com/docs/buying-invoicing/creating-and-managing-invoices/invoice-and-invoice-reconciliation-status-flow)

Không dùng Force Process/Force Reject như thao tác mặc định để làm status tiến. Tính năng, vai trò và điều kiện riêng cần được xác minh. Trạng thái “Approved” bị kẹt có thể là vấn đề kỹ thuật, nhưng cũng phải chứng minh không còn bước approval hoặc external processing trước khi xử lý.

### 6.4. Parked/not posted khác posted blocked

| Kiểm tra | Parked/not posted | Posted payment-blocked |
|---|---|---|
| Có tài liệu invoice? | Có thể có | Có |
| Có FI payable posted từ bản này? | Chưa được coi là có nếu chưa post; kiểm tra FI | Có khi posting hoàn tất |
| Tác động AP | Không cộng bản chưa post vào AP posted | Giữ toàn amount posted trong AP |
| Hành động | Sửa dữ liệu/approval/reprocess để post theo quy trình | Xác minh blocking reason rồi release đúng quyền |
| Điều không được làm | Tạo thêm invoice chỉ vì chưa thấy FI trong một màn hình | Hủy hoặc loại khỏi payable chỉ vì blocked |

Invoice có thể được post với payment block khi variance vượt tolerance phù hợp; postings vẫn được tạo và block ngăn thanh toán. SAP cũng phân biệt manual, variance, amount và stochastic blocks. [SAP — Blocking Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7870b6531de6b64ce10000000a174cb4.html)

### 6.5. Kiểm tra chi tiết case C

Dữ kiện:

```text
GR = 80 EA × 100.000 = 8.000.000 VND
Invoice posted = 100 EA × 100.000 = 10.000.000 VND
Phần invoice vượt receipt = 20 EA = 2.000.000 VND
AP posted/open = 10.000.000 VND
Payment blocked = toàn invoice 10.000.000 VND theo dữ kiện
```

Cần xác minh:

- PO/item, GR-based IV và các indicators liên quan.
- Receipt thực tế và receipt đã post có khớp không.
- Invoice reference, quantity/UoM/price unit và price có đúng không.
- Tolerance và reason đã kích hoạt, không tự đặt một ngưỡng dùng chung.
- Block khác ở header/item/supplier có cùng tồn tại không.
- Invoice có FI document và dòng supplier nào.
- Những chứng từ/approval nào đủ để giải quyết nguyên nhân.

Không tạo GR 20 EA khi chưa có receipt hợp lệ. Không release chỉ vì supplier yêu cầu gấp hoặc vì AP amount đã được post. Nếu hàng đã nhận nhưng kho chưa post, kho cần xử lý receipt đúng quy trình; nếu invoice sai, theo correction với supplier/AP.

### 6.6. Release là hành động có điều kiện

Sau khi nguyên nhân được xử lý, dùng chức năng release/recheck phù hợp với môi trường. MRBR, app hoặc job có thể hỗ trợ các loại block và thao tác khác nhau; không khẳng định mọi invoice sẽ tự release ngay sau GR.

Lưu evidence trước/sau: reason, block field, log/job, người thực hiện và thời gian. Kiểm tra còn manual/supplier/payment block khác không. Release payment block không tự tạo payment, không đổi gross liability và không sửa network feed nếu chặng feedback còn lỗi.

SAP có hướng dẫn riêng cho releasing invoices; cần chọn đúng blocking procedure và phân biệt các loại block cùng tồn tại. [SAP — Releasing Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/6d71b6531de6b64ce10000000a174cb4.html?locale=en-US)

Nếu invoice chưa post, chức năng release payment block không thay được bước posting. Invoice verification in background/retry chỉ áp dụng cho trạng thái, cấu hình và job được hỗ trợ. Không bật parameter hoặc thay tolerance production trong bài kiểm chứng chỉ để bỏ lỗi.


## 7. Kiểm chứng hóa đơn trùng theo nghĩa vụ, không chỉ theo message

### 7.1. Ba hiện tượng phải tách

| Hiện tượng | Ví dụ | Cách xử lý đối chiếu |
|---|---|---|
| Duplicate transmission | Cùng invoice được retry do timeout | Nối attempts; xác minh target và kiểm soát không tạo thêm |
| Duplicate entry/posting | Một invoice được nhập tay rồi lại post từ mạng | Chứng minh cùng nghĩa vụ, tìm cả hai FI items và correction được duyệt |
| Similar legitimate invoices | Hai lần giao hàng khác nhau có cùng amount/date | Giữ riêng nếu chứng cứ xác nhận hai nghĩa vụ thật |

Cảnh báo duplicate chỉ là một kiểm soát. Không có cảnh báo không chứng minh không trùng; có cảnh báo cũng không tự chứng minh một invoice phải hủy.

Một PO có thể được invoice nhiều lần theo giao hàng từng phần. Hai invoices cùng PO, supplier và amount có thể hợp lệ. Ngược lại, cùng một invoice thương mại có thể được nhập dưới references khác do dấu cách, dấu gạch, OCR hoặc field bị cắt.

### 7.2. Bộ chứng cứ để điều tra

So sánh tối thiểu:

- Supplier legal identity/invoicing party và company code.
- Invoice type, reference gốc và reference đã chuẩn hóa.
- Invoice/document date, currency và gross amount.
- PO/item, GR/receipt/service reference và delivery.
- Dòng hàng, quantity, UoM, price unit, tax/cost.
- Bản invoice thương mại, các lần sửa/cancel và số/version liên quan.
- Network document IDs, message attempts, source channel.
- MM/FI objects, posting dates, reversal/clearing/payment.
- Lý do hai bản được coi là cùng hoặc khác nghĩa vụ.

Không kết luận bằng supplier name hoặc số tiền đơn lẻ. Cũng không cộng mọi payload attempts rồi gọi đó là liabilities.

### 7.3. Kiểm soát duplicate tại từng lớp

| Lớp | Cần xác minh | Điều không được suy |
|---|---|---|
| Network | Invoice-number rules, reuse rules, buyer validation và lịch sử | Rule mạng tự bảo vệ mọi kênh nhập tay ở ERP |
| Ariba invoicing | Exception rules, matching và approval trong site | Approved IR nghĩa là ERP đã kiểm mọi duplicate |
| Integration | Correlation, version, retry và semantics create/update | Mọi replay đều an toàn hoặc tự nhận diện cùng nghĩa vụ |
| MM invoice verification | Supplier indicator, criteria, message severity, channel và release | Cùng một bộ criteria áp mọi hệ thống |
| FI invoice entry | Cách check riêng của FI, reference và severity | Hành vi FI giống hệt Logistics Invoice Verification |
| AP/payment review | Open/cleared items, suspected duplicate và payment eligibility | Duplicate đã post tự biến mất khi gắn nhãn nghi ngờ |

SAP Learning nêu criteria như company code, reference và invoice date có thể được cấu hình trong duplicate check của Logistics Invoice Verification; kết quả còn phụ thuộc setting và release, kể cả hỗ trợ credit memo. [SAP — Adjusting Further Customizing Settings in Invoice Verification](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/adjusting-further-customizing-settings-in-invoice-verification)

Trong S/4HANA Cloud Public Edition, hướng dẫn duplicate check cũng đề cập supplier “Check Double Invoice” và cấu hình message cho các tình huống online/background. Vì vậy cần chứng minh check đã có hiệu lực cho kênh đang dùng, không chỉ thấy một checkbox ở master. [SAP — Supplier Invoice Duplication Check](https://userapps.support.sap.com/sap/support/knowledge/en/3395075)

Nếu nhập invoice bằng FI thay vì MM, kiểm tra hành vi FI riêng. SAP mô tả duplicate checks FI theo vendor, currency, company code, gross amount, reference và document date trong ngữ cảnh tương ứng. Không sao chép severity hoặc giả định warning không thể bị bỏ qua. [SAP — How Duplicate Invoice Check Works](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878522.html)

Bài không yêu cầu đổi cấu hình. Khi cần thay rule, đó là một thay đổi cần thiết kế, kiểm thử và quyền phê duyệt riêng, tránh chặn nhầm invoices hợp lệ.

### 7.4. Case D: bị ngăn trước posting

Bản gốc +22 triệu đã post. Candidate thêm 22 triệu bị dừng trước posting. Hồ sơ phải chứng minh:

1. Bản gốc có FI item duy nhất đang open.
2. Candidate không có target FI, kể cả kênh hoặc fiscal year khác.
3. Candidate là resend/duplicate hoặc đã được phân loại bằng chứng.
4. Không có một bản correction hợp lệ khác đang cần xử lý.
5. Lý do dừng và người xác nhận được lưu.

AP = +22 triệu, không phải 44. Không tạo credit −22 chỉ để “triệt” một candidate chưa post; làm vậy có thể giảm một liability hợp lệ.

Nếu candidate thực ra là invoice khác hợp lệ, cần xử lý false positive theo quyền với chứng cứ. Không đổi reference để né check mà bỏ qua nguồn thương mại.

### 7.5. Case E: trùng đã post

E-1 +15 và E-2 +15 cùng tồn tại; AP observed = +30 triệu. Điều tra đã xác nhận một hóa đơn thương mại duy nhất. Hồ sơ cần chỉ rõ bản nào giữ, bản nào correction và ảnh hưởng payment/clearing.

Các bước:

1. Xác minh cùng nghĩa vụ bằng bản invoice và line/receipt references.
2. Xem cả hai FI items, status, block, payment proposal và payment history.
3. Xác định bản ghi hợp lệ được giữ, source channel và lý do trùng.
4. Thống nhất correction theo MM/FI và trạng thái chứng từ.
5. Đánh giá kiểm soát ngăn trả lặp trong phạm vi được phép.
6. Thực hiện bởi người có quyền, lưu reversal/correction và approval.
7. Đối chiếu lại AP, PO history, GR/IR nếu liên quan và status feedback.
8. Xác nhận lỗi tích hợp/quy trình nhập hai kênh đã được xử lý.

Tại 30/06 chưa correction, không tự báo AP 15 triệu. Báo **sổ hiện có 30 triệu, phần duplicate được xác nhận 15 triệu chờ correction**. Hai con số có mục đích khác nhau.

Không yêu cầu supplier phát hành một credit memo thương mại giả cho lỗi nhập trùng nội bộ nếu nghĩa vụ gốc không thay đổi. Chọn correction phù hợp với bản chất và quy trình; một credit memo thật của supplier và reversal một bản nhập sai không phải cùng sự kiện.

### 7.6. Nếu duplicate đã trả tiền

Đây là biến thể độc lập của E, không thay số cutoff chính. Nếu hai bản đã được thanh toán, việc đảo một invoice không tự thu hồi tiền từ supplier. Cần theo dấu payment/clearing, xác định overpayment/claim hoặc bù trừ theo thỏa thuận và quyền; giữ chứng cứ và đánh giá ảnh hưởng FI.

Không báo “resolved” chỉ vì một journal đảo làm balance nhỏ hơn. Tiêu chí phải bao gồm nghĩa vụ, dòng tiền hoặc khoản thu hồi/offset và clearing liên quan.

### 7.7. Chuẩn hóa reference chỉ để hỗ trợ tìm kiếm

Có thể dùng bản chuẩn hóa như bỏ khoảng trắng đầu/cuối, thống nhất chữ hoa hoặc tách ký tự trình bày cho một **candidate search**. Giữ nguyên reference pháp lý và raw value.

Ví dụ INV-E, “INV E” và “inv-e ” có thể được đưa vào một nhóm cần điều tra; không tự coi là cùng invoice. Mã có leading zeros hoặc ký tự phân biệt phiên bản có thể có ý nghĩa. Tự xóa ký tự để ghi lại vào SAP có thể làm sai reference và truy vết.

## 8. Kiểm chứng credit memo, subsequent credit và reversal

### 8.1. Phân loại theo bản chất điều chỉnh

| Loại | Câu hỏi nghiệp vụ | Tác động cần kiểm tra |
|---|---|---|
| Credit do quantity/return | Supplier giảm lượng đã invoice vì trả/giảm lượng? | Quantity net, value, PO/GR reference và AP |
| Price/value adjustment | Giảm giá cho lượng đã invoice nhưng không trả lượng? | Value và AP; quantity không tự giảm |
| Reversal/cancellation của bản nhập sai | Hủy tác động của một posting theo quy trình? | Chứng từ gốc/đảo, reason, posting date, FI và clearing |
| Header-level credit | Điều chỉnh tổng không chi tiết từng dòng? | Khả năng hỗ trợ, allocation, tax/cost và references |
| Line-level credit | Điều chỉnh các dòng cụ thể? | Đúng line, quantity/price và invoice reference |
| Debit memo/subsequent debit | Tăng nghĩa vụ sau invoice? | Dấu ngược credit; không xử lý như khoản giảm |

SAP Ariba hỗ trợ các loại header/line-level credits và debits theo chức năng/site; line-level credits có thể phản ánh thay đổi quantity hoặc giảm giá trong các site có price-adjustment. Không giả định mọi credit từ mạng được ERP xử lý bằng cùng transaction type. [SAP — Types of Credit Memos and Debit Memos](https://help.sap.com/docs/buying-invoicing/creating-and-managing-invoices/types-of-credit-memos-and-debit-memos)

### 8.2. References có nhiều mục đích

Cần phân biệt:

- Reference tới invoice thương mại gốc để giải thích điều chỉnh.
- Network document reference.
- PO/item hoặc GR/service reference cho invoice verification.
- Invoice Reference ở payment/FI để xác định payment-related behavior.
- Original/reversal document linkage.

Một reference đúng ở PDF chưa chứng minh trường cấu trúc đúng. Một invoice reference trong payment tab cũng chưa tự chứng minh credit đã phân bổ đúng PO/item. Kiểm tra từng loại liên kết theo mục đích.

Credit không có invoice reference có thể có cách xác định due date khác credit liên quan invoice. Tài liệu S/4HANA Cloud Public Edition mô tả credit có invoice reference lấy payment terms/baseline/net due date theo invoice trong ngữ cảnh app tương ứng. Không tự đặt due date chỉ từ ngày credit. [SAP — Credit Memo Net Due Date](https://userapps.support.sap.com/sap/support/knowledge/en/3539470)

Bài không yêu cầu người học nhập một ký hiệu vào field để ép due date. Chỉ cần xác minh actual behavior và giao FI/AP xử lý khi khác thỏa thuận.

### 8.3. Case F: credit do trả 20 EA

```text
GR ban đầu = 100 EA
Return = 20 EA
GR net = 80 EA

Invoice posted = 100 EA, 20 triệu
Credit quantity posted = 20 EA, 4 triệu
IR net = 80 EA

AP = +20 −4 = +16 triệu
```

Credit phải đúng supplier/company/currency, invoice/PO/item và value. Kiểm tra return đã post thật, credit đã post chứ chưa chỉ được gửi và raw sign mapping đúng.

Không tạo thêm GR để “khớp lại” invoice 100 EA sau return. Không giảm quantity thêm một lần nếu credit đã được trừ trong normalized IR. Nếu so cả original/credit/reversal, giữ lifecycle để tránh trừ hai lần.

AP +20 và credit −4 có thể vẫn là hai open items; net +16 chưa chứng minh invoice đã được part-cleared. Cần xem clearing thực tế, invoice reference và quy trình thanh toán.

### 8.4. Case G: subsequent credit không giảm quantity

Invoice 60 EA, value 12 triệu; subsequent credit 0,6 triệu. Quantity invoice vẫn **60 EA**, payable net **11,4 triệu**.

Không chia 0,6 triệu cho đơn giá 200.000 rồi ghi credit quantity 3 EA chỉ để bảng có số lượng. Như vậy biến một giảm giá thành một return không có thật.

SAP nêu subsequent debit/credit cập nhật giao dịch trên cơ sở value, không thay quantity invoiced; ảnh hưởng accounting phải xem theo valuation và chứng từ thực. [SAP — Subsequent Debits/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/e170b6531de6b64ce10000000a174cb4.html)

Nếu phải giải thích stock/price difference/account assignment hoặc GR/IR, xem FI lines. Không suy mọi credit giá đều ghi một tài khoản cố định.

### 8.5. Case H: credit được gửi nhưng chưa giảm AP

Tại cutoff:

- Original invoice +18 triệu posted.
- Credit 3 triệu đã có ở nguồn, inbound ERP lỗi.
- Không có credit FI đã xác minh.

AP vẫn +18 triệu. Bảng ghi pending credit −3 triệu riêng, kèm lỗi, owner và target status. Không lấy “Approved” ở nguồn làm bằng chứng giảm payable xuống 15 triệu.

Sau khi credit post hợp lệ ngày 02/07, worklist hiện tại có thể là +15 triệu, nhưng snapshot 30/06 vẫn +18 triệu. Giữ resolution date và số FI document mới.

Nếu supplier statement đã trừ credit mà FI chưa trừ, đây là reconciling item có lời giải thích: credit ở một lớp nhưng chưa post ở lớp còn lại. Không hạch toán một dòng giảm công nợ không có chứng từ chỉ để hai bảng bằng nhau.

### 8.6. Không coi invoice và credit giống nhau là duplicate tự động

Một credit cùng amount/date/reference với invoice có thể là điều chỉnh hợp lệ. Chúng khác hướng nghĩa vụ và transaction type. Đồng thời, hai credit giống nhau cũng có thể là nhập lặp cần điều tra.

Trong ngữ cảnh S/4HANA Cloud Public Edition được SAP mô tả, duplicate check không so invoice với credit memo như hai documents cùng loại; check trùng có hành vi riêng theo document type. Vì vậy không dùng sự thiếu cảnh báo làm chứng cứ credit đúng, cũng không đòi chặn mọi credit chỉ vì reference giống invoice. [SAP — Duplicate Check Between Invoice and Credit Memo](https://userapps.support.sap.com/sap/support/knowledge/en/3773667)

### 8.7. Credit tới trước invoice hoặc sai trình tự

Nếu credit tới ERP trước invoice gốc, xác minh:

1. Invoice gốc đã được post ở kênh khác chưa?
2. Reference và business system có đúng không?
3. Tuyến có rule chờ/exception để tránh credit đi trước không?
4. Credit thuộc quantity hay value và có cần source invoice đã được approve/post không?
5. Giao diện hỗ trợ retry/update cho trường hợp nào?
6. Nếu phải hold, ai nhận xử lý và khi nào kiểm tra lại?

Không dựng invoice giả làm “bản gốc” chỉ để credit post. Cũng không bỏ reference để vượt validation mà không có approval và đánh giá payment/accounting. Các quy tắc trình tự ở Ariba và ERP phải xem theo site/release.

### 8.8. Reversal và clearing của J

J có +7 và −7 triệu, net 0 nhưng hai open items. Cần xác nhận cancellation/reversal hợp lệ, đúng original và kỳ posting. Sau đó chuyển tuyến FI clearing nếu phù hợp; không tự tạo thêm credit thứ ba.

Nếu reversal được post tháng 07, snapshot tháng 06 vẫn có +7 theo phạm vi thích hợp. Trong dữ kiện J của bài, cả hai đã post tháng 06, nên net cutoff bằng 0 nhưng trạng thái open còn tồn tại.


## 9. Đối chiếu công nợ tại S/4HANA

### 9.1. Chọn đúng nguồn FI

Khi môi trường hỗ trợ, dùng **Manage Supplier Line Items, F0712**, với supplier, company, item type, key date và clearing-status selection rõ ràng. Xem normal và special G/L theo phạm vi đã định nghĩa, không vô tình bỏ khoản cần đối chiếu.

App phục vụ góc nhìn supplier line items và có điều kiện về dữ liệu/quan hệ hiển thị; không dùng nó thay mọi báo cáo G/L. Nếu cần đối chiếu tài khoản reconciliation hoặc GR/IR, dùng thêm nguồn G/L phù hợp. [SAP — Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html?locale=en-US)

Ở hệ thống có giao diện khác, dùng báo cáo supplier line items tương ứng đã được xác nhận. Không suy từ việc thiếu một app rằng không có invoice. Tên app, role và khả năng thao tác phải khớp release/môi trường.

Bài yêu cầu kiểm chứng và chuẩn bị evidence, không yêu cầu dùng những chức năng edit, payment hoặc gửi email có thể có trên cùng app.

### 9.2. Trích hai góc nhìn

1. **Open tại ngày chốt:** để tính số dư open và blocked/open items.
2. **All/cleared items trong khoảng liên quan:** để giải thích invoice đã thanh toán, cancellation, reversal và chuyển trạng thái.

Chỉ xem open sẽ làm mất case I khỏi timeline. Chỉ xem all items rồi cộng mà không phân loại có thể làm payment hoặc reversal bị đếm sai. Giữ selection variant và timestamp.

Các cột nên có: supplier/company, document/year/line, document type, document/posting date, reference/assignment, amount và currency, debit/credit, due/baseline, payment terms/block, clearing document/date, invoice reference, reversal linkage, nguồn MM invoice và text khi cần.

Nếu export có giới hạn số dòng hoặc bộ lọc ẩn, kiểm tra count/control totals với nguồn. Không kết luận số lượng đủ chỉ vì file đã tải thành công.

### 9.3. Nối từng nghiệp vụ với FI, không nối tất cả theo supplier

Nên có ba bảng logic:

- **Business document table:** nghĩa vụ invoice/credit với source identity và classification.
- **Message history table:** nhiều attempts/status events, liên kết về business document.
- **FI line-item table:** postings/clearing với khóa FI duy nhất.

Sau đó lập mapping business document → target invoice → FI item. Không raw join tất cả history events với FI items rồi cộng amount; mỗi invoice có nhiều status events có thể nhân amount lên nhiều lần.

Giữ record-level lineage và control count trước/sau join. Một case có hai FI items không tự là duplicate: có thể là invoice + credit hoặc split lines hợp lệ. Phải xem loại và bản chất.

### 9.4. Đối chiếu từng case rồi tổng hợp

Với bộ ví dụ:

| Case | Kiểm chứng FI then chốt | Kết luận |
|---|---|---|
| A/B | Không có target trong scope đã tìm và log xác nhận | Chưa có AP từ bản đang kiểm tra; vẫn có pending work |
| C | FI +10 và payment block; invoice/GR refs | Có payable 10, blocked; variance 2 không phải toàn liability |
| D | Chỉ original +22, candidate không post | AP 22; duplicate prevention không tạo credit |
| E | Hai +15, cùng nghĩa vụ được chứng minh | AP observed 30, duplicate correction pending 15 |
| F | +20 và −4, đúng quantity credit | Net 16; clearing status riêng |
| G | +12 và −0,6, value-only type | Net 11,4; quantity vẫn 60 |
| H | +18, chưa có −3 | AP18, pending credit3 riêng |
| I | Invoice/payment/clearing25/06 | Open0; không bỏ lịch sử |
| J | +7/−7 còn open | Net0, technical clearing follow-up |

Tổng hợp chỉ sau khi từng loại đã được xác định. Nếu source amount và FI amount khác, kiểm tra tax/cost/withholding/currency, split AP lines, mapping và manual changes trước khi gán lỗi.

### 9.5. Công nợ khác số tiền có thể trả ngay

Không lấy 107,4 triệu làm payment instruction. Số đó gồm:

- C đang blocked.
- E có duplicate đã xác nhận cần correction/quyết định kiểm soát.
- H có credit pending.
- F/G/J có credit hoặc reversal items cần xem cách bù/clearing.
- Các khoản có due dates và payment eligibility chưa được cung cấp đầy đủ.

Một payment proposal có thể chọn subset theo due date, payment method, block và các thiết lập khác. “Có trong proposal” cũng chưa chứng minh bank execution thành công. Muốn kết luận đã trả cần các chứng từ và trạng thái thực tế của chặng thanh toán được thiết kế.

### 9.6. Payment, credit và clearing là các kết quả khác nhau

Supplier open item có thể được clearing bằng payment hoặc đối ứng phù hợp như credit; không phải mọi clearing đều chứng minh có cash outflow. SAP Learning minh họa cả payment và manual matching của open invoices với credit memos. [SAP — Managing Supplier Invoices and Line Items](https://learning.sap.com/courses/explaining-payables-invoice-processing/managing-supplier-invoices-and-line-items_e4b65dc3-036b-45c2-b73c-ff8d728442a4)

Nếu phát sinh partial payment/residual item, cần theo dấu tài liệu và dòng còn lại thực tế. Không lấy invoice ban đầu trừ một con số payment rồi suy mọi dòng gốc đã closed. Cách biểu diễn open items phụ thuộc loại xử lý được dùng; ghi rõ kết quả quan sát và liên kết.

Case I có dữ kiện clearing và payment hợp lệ; case J chỉ có posting gốc/đảo cân về net. Hai case đều net0 nhưng trạng thái và việc tiếp theo khác nhau.

### 9.7. Đối chiếu supplier statement

Statement là nguồn hỗ trợ, không thay sổ FI. So cùng supplier legal entity/company, currency, kỳ và cơ sở số dư. Lập reconciling items:

| Chênh statement với FI | Điều tra |
|---|---|
| Supplier có invoice A/B nhưng FI chưa có | Validation/routing/inbound và tính hợp lệ của invoice |
| Supplier trừ credit H nhưng FI chưa trừ | Credit pending, reference, error và posting status |
| FI có duplicate E nhưng supplier chỉ có một invoice | Chứng minh duplicate nội bộ và correction |
| Supplier chưa ghi nhận payment I | Remittance, ngày nhận, bank status và allocation |
| Credit hoặc payment chưa match đúng invoice | References, allocation và clearing history |
| Khác thuế/currency/withholding | Cùng amount basis và postings thực tế |

Không tạo một “dòng cân statement” thiếu chứng từ để tổng bằng nhau. Ghi rõ chênh thời điểm, chênh phạm vi hoặc khoản đang xác minh và owner.

## 10. Status feedback và kết quả sau ngày chốt

### 10.1. Case I: sổ đã cleared nhưng mạng chưa cập nhật

Dữ kiện FI cho thấy +9 và payment −9 đã cleared ngày25/06. Nếu network feed còn cũ:

1. Xác minh đúng invoice và payment/clearing references, không match nhầm invoice cùng amount.
2. Xem status/remittance event có được tạo và gửi không.
3. Tìm correlation, sender/receiver, message time và lỗi.
4. Kiểm tra thông điệp đến đúng network document/version chưa.
5. Kiểm tra cơ chế phản hồi thực tế: invoice status update, payment/remittance hoặc mô hình tương ứng.
6. Xử lý feed theo quyền và retest history hiển thị.

Không post payment lần nữa để làm status mạng đổi. Không sửa một chữ “Paid” trong bảng quản lý rồi coi là đồng bộ đã hoàn tất.

Các transaction status update và payment-related messages phải được cấu hình trong tuyến tích hợp tương ứng; chúng không tự xuất hiện chỉ vì FI có clearing. [SAP — Managed Gateway: Transactions for SAP Business Network](https://help.sap.com/doc/178153cff36e4d27bb8e54d23cad94e6/2608/en-US/CIGbuyer.pdf#page=103)

### 10.2. Eventual consistency không phải lý do bỏ kiểm soát

Sự khác thời gian giữa hệ thống có thể hợp lệ trong khoảng xử lý đã được tổ chức định nghĩa. Tuy nhiên, cần deadline/aging cho pending status, monitor và owner. Không gọi mọi khác biệt là “chờ sync” mà không kiểm tra log.

Giữ ba mốc:

- Business event time: ngày posting/payment/cancellation thực.
- Message time: lúc tạo/gửi/nhận feedback.
- Observation time: lúc người kiểm tra đọc status.

Một ảnh chụp status không có timestamp khó so với accounting event.

### 10.3. Cập nhật E/H trong tháng07

Giả sử ngày02/07:

- Duplicate E được correction giảm15 triệu.
- Credit H được posted giảm3 triệu.
- J được clearing +7/−7, không đổi net.
- C đã đủ receipt và được release hợp lệ, không đổi net.

Báo cáo phải trình bày:

| Góc nhìn | Kết quả |
|---|---|
| Snapshot30/06 | AP net107,4 triệu; 11 open items theo dữ kiện ban đầu |
| Diễn biến tháng07 | E−15, H−3; J đổi clearing status; C đổi block status |
| AP net sau hai bút toán điều chỉnh trong mô phỏng | 89,4 triệu |
| Số open items mới | Không suy chỉ bằng phép trừ; cần trích lại vì correction/clearing có thể tạo hoặc đóng các dòng |
| Tình trạng mạng | Kiểm tra feedback từng case, không tự cập nhật từ con số net |

Không báo item count mới chỉ từ amount changes nếu chưa biết correction dùng loại chứng từ và clearing nào. Giữ v1 của cutoff, phát hành phiên bản/update hiện tại riêng.

Nếu có posting backdated được nhập sau lần trích, đánh giá tính đầy đủ và quy trình mở kỳ/chỉnh báo cáo. Nếu cần phát hành snapshot sửa, lưu version và lý do; không ghi đè âm thầm.

## 11. Mẫu hồ sơ bàn giao

### 11.1. Data dictionary tối thiểu

| Nhóm | Trường |
|---|---|
| Identity | Case ID; parent/related case; supplier; company; source invoice/credit reference; raw type |
| Network | Document ID/version; routing/document status; timestamps; history/error |
| Ariba nếu có | Invoice/IR IDs; exception; approval/external status; export/payment-request liên quan |
| Integration | Correlation; original/retry; payload/map version; target system; response/error |
| MM | Invoice/year; PO/item; GR/return; posted/parked/error; block reasons |
| FI | Company/document/year/line; amount/currency/debit-credit; AP normalized; open/cleared key date |
| Payment | Payment block; due/baseline; proposal/payment/clearing references và dates |
| Credit/correction | Type quantity/value/reversal; original linkage; amount/quantity; post status |
| Kiểm chứng | Expected/observed; source evidence; scope; root-cause confidence; result |
| Điều phối | Owner; hỗ trợ; hành động; hạn; approval cần có; retest và resolution date |
| Phiên bản | Cutoff; extraction; snapshot version; change log và limitations |

Dùng owner chính rõ ràng. “Kho/AP/IT” trong cùng một ô mà không ai chịu trách nhiệm đến hạn là chưa đủ bàn giao.

### 11.2. Worklist A–J minh họa

| Case | Kết luận tại cutoff | Owner gợi ý | Hành động cụ thể |
|---|---|---|---|
| A | Rejected, chưa AP | Supplier/AP coordination | Bổ sung trường theo rule, kiểm soát resubmit và target uniqueness |
| B | Routing failure, chưa AP | Integration | Xử lý lỗi chặng truyền sau khi xác minh target/attempts |
| C | Posted +10, blocked | AP; kho/mua hàng/MM hỗ trợ | Xác minh20 EA và reason; giải quyết nguồn rồi recheck/release đúng quyền |
| D | Original+22; candidate chưa post | AP | Chứng minh same obligation; đóng candidate hoặc xử lý false positive theo evidence |
| E | Hai+15, actual duplicate | AP/FI/MM theo nguồn | Chọn correction có approval, kiểm soát trả lặp và kiểm tra hai kênh nhập |
| F | Credit quantity posted, net16 | AP; mua hàng/kho | Đối chiếu return/credit/IR net và clearing/payment behavior |
| G | Subsequent credit posted, net11,4 | AP/MM | Xác nhận value-only, quantity60 và accounting |
| H | AP18, pending credit3 | Integration/AP | Sửa inbound hợp lệ, post theo quy trình và kiểm tra sign/reference |
| I | Open0, feedback stale | Integration/AP | Đối chiếu payment/clearing rồi sửa feedback, không trả lại |
| J | Net0 nhưng hai open items | FI/AP | Kiểm tra clearing phù hợp và lưu chứng từ, không tạo credit bổ sung |

Hạn phải là ngày cụ thể do đơn vị thống nhất. Có thể ưu tiên C vì ảnh hưởng payment, E vì trả lặp, H vì credit đang chờ và I vì supplier có thể tiếp tục đòi khoản đã trả. Ưu tiên còn phụ thuộc value, due date, tuổi, supplier và kỳ đóng sổ; không có một SLA mặc định của bài.

### 11.3. Ví dụ bản ghi E

```text
Case: CL10-V1000-INV-E-DUP
Cutoff: 30/06/2026; extract02/07; snapshotv1
Observed FI: E-1 +15m và E-2 +15m, open
Commercial obligation verified: một invoice15m
Issue: actual duplicate posting15m, chưa correction tại cutoff
Evidence: invoice gốc; source channels; payload; MM/FI keys; receipt reference
Root cause: nhập hai kênh, đã xác nhận bằng lịch sử
Owner: AP điều phối; MM/FI/integration hỗ trợ
Next action: xác nhận bản giữ/bản sửa, approval, payment safeguards và correction đúng quy trình
Closure: có correction evidence, AP reconcile, downstream/payment và feed đã kiểm tra trong scope
```

Các evidence ID trong hồ sơ thật cần ổn định và truy cập được. Không đính kèm dữ liệu ngân hàng, thông tin cá nhân hoặc toàn bộ payload không cần thiết vào bảng gửi rộng. Giữ liên kết và quyền phù hợp với mục đích công việc.

## 12. Bộ kiểm soát và tiêu chí chấp nhận

### 12.1. Kiểm thử theo tình huống

| Test | Kỳ vọng |
|---|---|
| Network reject trước target | Không cộng AP; vẫn có case pending và evidence no-target |
| Routing timeout sau target đã tạo | Tìm target trước replay; không phát sinh liability thứ hai |
| Parked invoice | Không tính như posted AP từ bản parked |
| Posted blocked C | AP10, blocked10, variance2; ba số không bị trộn |
| Candidate duplicate D | Chỉ original22 trong AP |
| Actual duplicate E | AP observed30 đến khi correction; duplicate exposure15 riêng |
| Quantity credit F | AP16, IR net80EA, GR net80EA |
| Value credit G | AP11,4; quantity vẫn60EA |
| Pending credit H | AP18, pending3; không giảm sổ trước post |
| Paid/cleared I | Open0, giữ lịch sử và kiểm tra feed |
| Reversal J | Net0 nhưng open status riêng |
| Invoice/credit cùng reference | Không tự duplicate cross-type; xác minh bản chất |
| Amount đúng nhưng supplier/currency sai | Fail identity/cơ sở đối chiếu |
| Hai messages/many events một FI line | Không nhân amount khi join |
| Clearing sau cutoff | Open tại cutoff cũ, current status và clearing date giải thích riêng |
| Credit sign mapping | Giảm liability đúng hướng; không đảo dấu hai lần |
| False-positive duplicate | Không hủy invoice hợp lệ; lưu approval/quy trình xử lý |
| Partial payment/residual | Theo FI actual và references, không suy closed từ net đơn giản |
| Thay tolerance để bỏ lỗi | Không coi là correction nguồn; cần change process riêng |
| Chỉ network Approved | Chưa kết luận FI post, paid hoặc cleared |

### 12.2. Các tổng phải khớp trong bài

| Chỉ tiêu | Kết quả |
|---|---:|
| AP net open tại30/06 | 107,4 triệu VND |
| Open AP dương | 119,0 triệu |
| Open AP âm theo trị tuyệt đối | 11,6 triệu |
| Gross absolute open FI amount | 130,6 triệu |
| Số open FI items trong dữ kiện | 11 |
| Blocked amount đã xác minh C | 10 triệu |
| Duplicate đã post cần correction E | 15 triệu trong observed AP30 |
| Credit H pending chưa post | 3 triệu, ngoài AP reduction |
| AP sau E/H correction đã giả định | 89,4 triệu, không thay snapshot |
| J net | 0, chưa chứng minh clearing |
| I open | 0, có payment/clearing history |

Count và totals cùng đúng vẫn chưa đủ nếu mapping sai identity. Kiểm tra cả tập khóa, lineage và vòng đời chứng từ. Một dòng thiếu và một dòng trùng có thể vô tình bù amount.

### 12.3. Điều kiện bàn giao đạt

1. Tuyến xử lý và raw statuses từng lớp được nêu rõ.
2. Ngày chốt, phạm vi supplier/company/currency/item type và timestamp tái lập được.
3. Mỗi invoice/credit/attempt nối đúng business document và target FI.
4. Chứng từ trước post được tách khỏi payable posted.
5. Duplicate candidate khác duplicate đã xác nhận và posted.
6. Credit quantity/value/reversal có đúng dấu, reference và accounting evidence.
7. AP open/cleared, block, payment và pending items không bị gộp ý nghĩa.
8. Tổng107,4 triệu có chi tiết; mọi chênh còn lại có lý do hoặc owner.
9. Hành động posting/release/reversal/clearing đi theo quyền và approval thực tế.
10. Bằng chứng retest và resolution sau cutoff không ghi đè lịch sử.

Hoàn thành kiểm chứng không có nghĩa mọi case đã được sửa hoặc mọi invoice đã đủ điều kiện thanh toán. Một kết quả “chưa đủ bằng chứng” vẫn hữu ích khi nêu rõ thiếu gì, ai bổ sung và hạn kiểm tra lại.


## 13. Bài tập thực hành

Dùng dữ liệu giả lập để lập bảng và hồ sơ đối chiếu. Không cần quyền posting. Nếu dùng hệ thống học, chỉ thao tác trong phạm vi được cấp; không gửi invoice, credit, payment hoặc thông điệp thật cho supplier từ bài tập.

### Bài 1 — Xác định block layer

Ticket ghi: “Invoice 10 triệu blocked, đề nghị bỏ khỏi công nợ”. Nêu ít nhất sáu câu hỏi để xác định lớp chặn, posting status và hành động đúng. Có chấp nhận bỏ khỏi AP chỉ từ ticket không?

### Bài 2 — Network Approved

Supplier gửi ảnh invoice Approved và yêu cầu xác nhận đã trả tiền. Nêu chuỗi chứng cứ cần kiểm tra ở tuyến trực tiếp S/4HANA. Nếu qua SAP Ariba invoicing thì bổ sung đối tượng nào?

### Bài 3 — A và B

Tính AP từ A 30 triệu và B 12 triệu tại cutoff. Vì sao không áp kết luận no-target cho mọi invoice mang nhãn Rejected/Failed? Trước replay B cần kiểm tra gì?

### Bài 4 — Posted blocked C

Tính GR value, posted invoice/AP, quantity variance và value variance của C. Xác định amount blocked theo dữ kiện. Nếu chỉ cộng 2 triệu vào công nợ, sai ở đâu?

### Bài 5 — Receipt và release sau cutoff

Ngày 02/07 kho post receipt 20 EA hợp lệ còn lại của C; blocking reason được xử lý và invoice được release theo quyền. AP giữ 10, giảm xuống 8 hay về 0 triệu? Giải thích khác biệt giữa giải quyết GR/IR variance, release và payment.

### Bài 6 — Candidate duplicate D

Original 22 triệu posted; candidate 22 triệu bị dừng trước posting. Tính AP và số target FI items. Ghi candidate ở đâu? Có nên tạo credit 22 triệu để “hủy candidate” không?

### Bài 7 — Actual duplicate E

Hai FI invoices 15 triệu mỗi bản đã post cho một nghĩa vụ được xác nhận 15 triệu. Tính observed AP, duplicate amount và nghĩa vụ thương mại. Trước correction có được báo AP sổ chỉ 15 triệu không?

### Bài 8 — Hai invoices giống amount/date

Hai invoices cùng supplier, cùng ngày và cùng 22 triệu nhưng tham chiếu hai deliveries khác nhau. Cần chứng cứ nào để phân biệt hai nghĩa vụ hợp lệ với nhập lặp? Thuật toán nghi trùng có được tự hủy một bản không?

### Bài 9 — Quantity credit F

Từ GR 100, return 20, invoice 100 và credit 20 EA, giá 200.000/EA:

1. Tính GR net và IR net.
2. Tính AP net.
3. Nêu chứng cứ clearing còn cần xem.
4. Vì sao không tạo GR 20 EA để invoice gốc khớp 100?

### Bài 10 — Subsequent credit G

Invoice 60 EA, 12 triệu; subsequent credit 0,6 triệu không điều chỉnh quantity. Tính AP net và quantity invoiced. Phân tích đề xuất lấy 0,6 triệu chia 200.000 rồi trừ 3 EA khỏi IR.

### Bài 11 — Pending credit H

Credit 3 triệu đã có ở nguồn nhưng chưa post FI; original 18 triệu đã post. Tính AP tại 30/06 và sau khi credit post hợp lệ 02/07. Ghi snapshot và worklist hiện tại thế nào?

### Bài 12 — Invoice và credit cùng reference

Invoice và credit có cùng supplier/reference/date/amount. Vì sao chưa kết luận duplicate? Cần kiểm tra type/reference/sign gì? Vì sao không có warning chưa chứng minh credit hợp lệ?

### Bài 13 — I và J đều net 0

I đã payment/cleared; J có invoice/reversal cân nhưng còn open. So sánh net, open items, cash event và việc tiếp theo. Có thể gọi J là paid không?

### Bài 14 — Tổng công nợ

Từ A–J, tính open AP dương, âm theo trị tuyệt đối, net, gross absolute và số open FI items. Liệt kê bốn khoản ở nguồn không được cộng như postings AP.

### Bài 15 — Sửa sau cutoff

Sau 30/06, E được correction giảm 15 triệu; H credit post giảm 3 triệu; J được clearing; C release block. Tính AP net hiện tại theo mô phỏng. Vì sao không sửa snapshot 107,4 triệu? Đủ dữ liệu tính open item count mới chưa?

### Bài 16 — Join làm nhân amount

Một invoice 10 triệu có ba network history events và một FI line 10 triệu. Raw join theo invoice reference tạo ba dòng, mỗi dòng mang FI amount 10 triệu.

Tổng FI thật và tổng raw join sai là bao nhiêu? Thiết kế dữ liệu nào vừa tránh nhân amount vừa giữ đủ history?

### Bài 17 — Key date

Invoice 22 triệu post 20/06 và cleared bằng payment 05/07. Trích báo cáo ngày 10/07 nhưng chọn key date 30/06.

Invoice có thuộc open items tại 30/06 không? Cột clearing document đã có giá trị có chứng minh báo cáo lỗi không?

### Bài 18 — Đảo dấu credit hai lần

Giao diện đã quy định transaction type credit và cách biểu diễn amount. Mapping đã xử lý chiều credit; người lập lại nhân amount với −1. Khi test, payable tăng thay vì giảm.

Cần xem dữ liệu nào và xác nhận dấu đúng thế nào? Có một dấu mặc định áp dụng cho mọi payload SAP/cXML không?

### Bài 19 — Statement khác FI

Supplier statement đã trừ CM-H 3 triệu và chưa ghi nhận payment I 9 triệu. FI chưa có credit H nhưng I đã cleared. Lập hai reconciling items và owner. Có nên post dòng “statement adjustment” để ép tổng bằng nhau không?

### Bài 20 — Hồ sơ hoàn chỉnh

Lập bộ đối chiếu gồm:

1. Manifest scope/key date/currency/sign.
2. Case table A–J với trạng thái từng lớp.
3. Lineage business document–message–FI.
4. Totals kiểm soát và pending amounts.
5. Worklist C/E/H/I/J với owner, hành động, evidence, hạn minh họa và tiêu chí đóng.
6. Kết luận đã kiểm tra tới đâu và phần chưa đủ bằng chứng.

Tự đối chiếu theo mục 12.3. Nêu ít nhất ba giới hạn khi chỉ dùng dữ liệu giả lập.

## 14. Gợi ý đáp án

### Đáp án 1

Cần hỏi: chặn ở network/Ariba/ERP/payment hay supplier; object ID và raw reason; posted/parked/error; FI item nào; supplier/company/currency và cutoff; block ở item/header/master; receipt/reference/tolerance; payment/clearing có chưa; ai có quyền sửa/release.

Không bỏ khỏi AP chỉ vì blocked. Nếu đã posted, giữ nghĩa vụ trong sổ và phản ánh block riêng. Nếu chưa posted, ghi pending theo bằng chứng.

### Đáp án 2

Kiểm tra network history/timestamps, correlation, target invoice, FI supplier item, block/due status, payment và clearing references/dates, rồi chặng status/remittance theo thiết kế. Approved không tự là paid.

Nếu qua Ariba invoicing, thêm invoice/Ariba IR, exceptions/approval, export hoặc payment request và external reconciliation. Kết luận gắn phạm vi chứng cứ, không chỉ ảnh status.

### Đáp án 3

A = 0, B = 0 trong AP từ các bản đang kiểm tra vì dữ kiện đã xác minh không có target. Nhãn Rejected/Failed đơn lẻ không chứng minh điều đó: có thể lỗi feedback, retry hoặc target đã tồn tại.

Trước replay B, xem attempts/correlation, retry đang chạy, target search, business system, chặng lỗi và semantics create/update/duplicate. Không tạo mới chỉ vì nguồn chưa thấy confirmation.

### Đáp án 4

GR 80 × 100.000 = 8 triệu. Invoice 100 × 100.000 = 10 triệu. Quantity variance 20 EA, value variance 2 triệu. AP posted 10 triệu; amount blocked theo dữ kiện là toàn invoice 10 triệu.

Chỉ ghi AP 2 triệu là nhầm variance với liability. GR/IR debit 2 triệu và AP credit 10 triệu là các khoản thuộc hai phép đối chiếu khác nhau trong giả định.

### Đáp án 5

AP vẫn 10 triệu nếu chỉ thêm receipt và release block, chưa có payment/credit/reversal. Receipt có thể giải quyết GR/IR variance và điều kiện block; release không tự trả tiền hoặc giảm payable.

Snapshot 30/06 vẫn giữ receipt 80 EA và trạng thái lúc đó. Diễn biến 02/07 được ghi riêng.

### Đáp án 6

AP 22 triệu, một original FI item. Candidate chưa post được giữ trong history/worklist cùng reason và liên kết.

Không tạo credit 22 triệu cho bản chưa post vì có thể giảm nghĩa vụ hợp lệ xuống 0. Nếu candidate là false positive, xử lý bằng chứng và approval thay vì đổi số để né check.

### Đáp án 7

Observed AP 30 triệu; duplicate cần correction 15 triệu; nghĩa vụ thương mại đã xác nhận 15 triệu nếu không có điều chỉnh khác.

Trước correction, sổ vẫn 30 triệu. Báo observed balance, expected sau correction và action pending riêng. Xem payment status, chọn correction theo quyền và không yêu cầu credit thương mại giả cho lỗi nhập nội bộ.

### Đáp án 8

Xem invoice gốc, số/version, legal entity, delivery/receipt/PO item, quantity/UoM, line details, currency/tax/cost, message history và FI source channels. Hai deliveries hợp lệ có thể có cùng amount/date.

Thuật toán chỉ tạo candidate hoặc warning theo thiết kế; không tự cho phép hủy. Phải xác minh cùng nghĩa vụ và có người quyết định đúng quyền.

### Đáp án 9

GR net = 100 − 20 = 80 EA; IR net = 100 − 20 = 80 EA; AP = 20 − 4 = 16 triệu.

Cần xem FI open/cleared status, clearing document/date, invoice reference và payment allocation. Không tạo GR khi chưa có receipt thật. Return và credit đã giảm quantity đúng hướng; nhận bù giả sẽ làm sai lượng vật lý.

### Đáp án 10

AP = 12 − 0,6 = 11,4 triệu. Quantity invoiced vẫn 60 EA. Subsequent credit chỉ giảm value; chia amount cho đơn giá để dựng 3 EA là thay bản chất nghiệp vụ.

Lưu credit type/amount và accounting lines. Không giả định một tài khoản phân bổ cố định cho mọi material/valuation.

### Đáp án 11

AP tại 30/06 là 18 triệu; pending credit 3 triệu ghi riêng. Sau post 02/07, current net có thể 15 triệu nếu không có posting khác.

Snapshot giữ 18; update lưu credit FI document, posting date, resolution và retest. Không viết lại cutoff thành 15.

### Đáp án 12

Credit có thể giảm chính invoice đó nên reference/amount giống nhau là có chủ đích. Kiểm tra transaction type, credit thật, original invoice/PO item, quantity/value purpose, sign mapping và FI direction.

Duplicate control có phạm vi, setting và document type riêng. Không warning không chứng minh đúng nghiệp vụ; cũng không mặc định invoice-to-credit phải bị chặn như invoice-to-invoice.

### Đáp án 13

I open 0, có invoice/payment đã cleared; việc tiếp theo là xác minh và sửa feedback nếu stale. J net 0 nhưng còn hai open items, không có cash payment được cung cấp; cần kiểm tra clearing gốc/đảo.

Không gọi J paid. Clearing cũng có thể bằng credit/offset, nên muốn kết luận tiền đã trả phải có chứng cứ chặng thanh toán phù hợp.

### Đáp án 14

Open AP dương 119 triệu; âm theo trị tuyệt đối 11,6 triệu; net 107,4 triệu; gross absolute 130,6 triệu; 11 open FI items.

Không cộng A 30, B 12, candidate D 22 hoặc pending credit H −3 như postings. Không bỏ duplicate E 15 trước correction. I đã cleared không nằm trong open balance nhưng vẫn cần trong history.

### Đáp án 15

Net mô phỏng = 107,4 − 15 − 3 = 89,4 triệu. J clearing và C release không đổi net theo dữ kiện. Các hành động tháng 07 không thay snapshot 30/06; lưu version/update.

Chưa đủ dữ liệu tính open item count mới vì correction có thể tạo reversal/credit và clearing khác nhau. Cần trích lại actual FI items.

### Đáp án 16

FI thật 10 triệu; raw join sai 30 triệu. Giữ business table một invoice, history table ba events và FI table một unique line; nối qua khóa và tính tổng ở cấp FI line hoặc tổng hợp riêng trước join.

Không xóa history để amount đúng, cũng không chia 3 tùy tiện vì các invoices khác có số events khác nhau.

### Đáp án 17

Invoice open tại 30/06 vì clearing 05/07. Trích 10/07 có thể hiển thị clearing document đã có cùng trạng thái open ở key date cũ.

Xem clearing date, posting date và selection trước khi kết luận report lỗi. Current open tại 10/07 là một góc nhìn khác.

### Đáp án 18

Xem interface specification, raw transaction type, original amount/sign, debit/credit indicator, mapping trước/sau và FI line. Credit hợp lệ phải giảm payable theo quy ước báo cáo, đồng thời giữ raw data.

Không nhân âm thêm nếu mapping/type đã xử lý chiều. Mọi payload/UI không có cùng một quy ước dấu; phải theo semantics của giao diện.

### Đáp án 19

H: supplier đã trừ credit 3 triệu nhưng FI chưa post; integration/AP xử lý inbound và evidence.

I: FI đã payment/cleared 9 triệu nhưng supplier chưa ghi nhận hoặc phân bổ; AP đối chiếu remittance, dates và thông tin qua người được giao.

Không post dòng cân thiếu chứng từ. Mỗi chênh cần reason, amount, timing, owner và expected resolution.

### Đáp án 20

Bộ đúng có 107,4 triệu/11 open items, dương 119 và âm 11,6; A/B/candidate D/credit H pending riêng; E observed 30 và duplicate 15; C blocked 10 nhưng variance 2; F net 16 với 80 EA; G net 11,4 với 60 EA; I open 0; J net 0 nhưng còn open.

Worklist nêu nguyên nhân đã xác nhận hay đang điều tra, evidence keys, hành động cụ thể và quyền. Hạn do tổ chức thống nhất; không có một tên owner hoặc SLA duy nhất.

Giới hạn giả lập: chưa có IDs/timestamps/log thật; chưa xác minh release/role/rules; chưa có chứng cứ ngân hàng ngoài dữ kiện; không bao phủ tax/FX/special G/L; chưa kiểm supplier statement hoặc receipt vật lý. Tổng đúng chưa thay việc kiểm chứng hệ thống.

## 15. Nguồn SAP và cách áp dụng

Chọn tài liệu đúng trải nghiệm SAP Business Network, sản phẩm, release và tuyến tích hợp. Các liên kết không có nghĩa mọi chức năng đã được kích hoạt tại môi trường học.

| Tài liệu | Nội dung hỗ trợ |
|---|---|
| [Invoice Status Levels](https://help.sap.com/docs/business-network-for-trading-partners/business-network-invoicing/invoice-status-levels-dd32e3cdf0181014b311e168b7ea6d6b) | Routing/document status |
| [Invoice Document Status Levels](https://help.sap.com/docs/business-network-for-procurement/business-network-buyer-administration/invoice-document-status-levels-dd665325f0181014a3d4d2ee1e7dd93c) | Trạng thái theo buyer administration |
| [Invoice Reconciliation (IR)](https://help.sap.com/docs/buying-invoicing/approvables-reference-guide/invoice-reconciliation-ir) | Ariba IR khác invoice receipt/FI |
| [Invoice and Invoice Reconciliation Status Flow](https://help.sap.com/docs/buying-invoicing/creating-and-managing-invoices/invoice-and-invoice-reconciliation-status-flow) | Approval, external reconciliation và payment request |
| [Blocking Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/7870b6531de6b64ce10000000a174cb4.html) | Posted invoice và payment block |
| [Releasing Invoices](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/6d71b6531de6b64ce10000000a174cb4.html?locale=en-US) | Release theo blocking procedure |
| [Adjusting Further Customizing Settings in Invoice Verification](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/adjusting-further-customizing-settings-in-invoice-verification) | Criteria duplicate check |
| [Supplier Invoice Duplication Check](https://userapps.support.sap.com/sap/support/knowledge/en/3395075) | Supplier indicator và message configuration |
| [How Duplicate Invoice Check Works](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878522.html) | Duplicate check trong FI |
| [Types of Credit Memos and Debit Memos](https://help.sap.com/docs/buying-invoicing/creating-and-managing-invoices/types-of-credit-memos-and-debit-memos) | Các loại credit/debit trong Ariba |
| [Subsequent Debits/Credits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/e170b6531de6b64ce10000000a174cb4.html) | Value adjustment không đổi quantity invoiced |
| [Credit Memo Net Due Date](https://userapps.support.sap.com/sap/support/knowledge/en/3539470) | Invoice reference và payment-related data |
| [Duplicate Check Between Invoice and Credit Memo](https://userapps.support.sap.com/sap/support/knowledge/en/3773667) | Phạm vi check giữa các loại chứng từ |
| [Manage Supplier Line Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/26b51d1773a04bcea7d2cc029bca45b4/86248754a0cd9d62e10000000a445394.html?locale=en-US) | Supplier items và bộ lọc |
| [Cleared Items Displayed as Open at a Key Date](https://userapps.support.sap.com/sap/support/knowledge/en/3169351) | Key-date status khác current status |
| [Managing Supplier Invoices and Line Items](https://learning.sap.com/courses/explaining-payables-invoice-processing/managing-supplier-invoices-and-line-items_e4b65dc3-036b-45c2-b73c-ff8d728442a4) | Open/cleared items và manual matching |
| [Managed Gateway: Transactions for SAP Business Network](https://help.sap.com/doc/178153cff36e4d27bb8e54d23cad94e6/2608/en-US/CIGbuyer.pdf#page=103) | Transactions và trao đổi status |

Khi vận hành, thay mã đào tạo, ngưỡng ưu tiên, hạn và vai trò bằng dữ liệu thực. Giữ rõ phần đã chứng minh bằng FI, phần chỉ quan sát trên mạng và phần còn chờ xử lý.
