# Thiết kế ma trận sự kiện nghiệp vụ với phân hệ nguồn và phân hệ nhận

## 1. Mục tiêu và phạm vi

Một nghiệp vụ SAP hiếm khi kết thúc trong một phân hệ. Khi kho nhập vật tư mua từ nhà cung cấp, **MM** ghi nhận hàng, **QM** có thể tạo quy trình kiểm tra, **FI** có thể ghi nhận giá trị tồn và GR/IR, còn **CO** có thể nhận thông tin đối tượng chịu chi phí trong những nghiệp vụ phù hợp. Về sau, nghiệp vụ đó tiếp tục qua hóa đơn, thanh toán, sản xuất hoặc bán hàng. Để xác định một sai lệch, người làm SAP Functional phải biết **sự kiện bắt đầu ở đâu, phân hệ nào nhận tác động, chứng từ nào chứng minh và bước nào cần đối soát**.

Bài thuộc chương **Tích hợp liên phân hệ** của dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm nguyên nhân sai lệch. Trọng tâm ở đây là **thiết kế ma trận sự kiện nghiệp vụ (business event matrix)**, dùng được cho phân tích yêu cầu, kiểm thử tích hợp, vận hành và xử lý sự cố.

Sau bài học, bạn có thể:

1. Xác định đúng **sự kiện nghiệp vụ**, hệ thống/phân hệ sở hữu nghiệp vụ (*source of truth*) và các phân hệ nhận tác động.
2. Tách **chứng từ nguồn**, **chứng từ phát sinh**, **trạng thái** và **bút toán kế toán** trong cùng một chuỗi nghiệp vụ.
3. Thiết kế một hàng ma trận có đủ trigger, khóa liên kết, điều kiện cấu hình, chiều tích hợp, thời điểm ghi nhận, quy tắc đối soát và cách xử lý đảo/hủy.
4. Sử dụng ma trận để tìm lỗi thiếu chứng từ, lệch số lượng, lệch giá trị, lặp giao dịch hoặc sai thời điểm giữa MM, SD, PP, QM, kho vận, FI và CO.
5. Xây dựng bộ kiểm thử tích hợp dựa trên **bằng chứng kiểm tra được** thay vì chỉ dựa vào trạng thái “thành công” của một bước.

> **Phạm vi sản phẩm:** SAP ERP/ECC, SAP S/4HANA và các giải pháp kho hoặc tích hợp đi kèm có thể dùng mô hình dữ liệu, giao diện, xác định tài khoản và ứng dụng khác nhau. Mỗi dòng trong bảng dưới đây là **mẫu thiết kế nghiệp vụ**. Nó không khẳng định rằng mọi hệ thống triển khai đều tự động phát thông điệp kỹ thuật hoặc luôn phát sinh cùng một bút toán.

## 2. Hiểu đúng “sự kiện”, “nguồn” và “phân hệ nhận”

**Sự kiện nghiệp vụ** là một thay đổi có ý nghĩa đối với quy trình: đơn mua được phê duyệt, goods receipt được post, production order được xác nhận, hàng được xuất kho, hóa đơn được ghi sổ hoặc usage decision được ghi nhận. Một sự kiện có thể tạo hoặc cập nhật chứng từ, trạng thái và dữ liệu của nhiều phân hệ.

**Phân hệ nguồn** là phân hệ chịu trách nhiệm cho **sự kiện cụ thể**, không nhất thiết là nơi chứa dữ liệu chủ ban đầu. Ví dụ, khi có sự kiện goods receipt tham chiếu purchase order, hoạt động nguồn nằm ở **MM Inventory Management**; purchase order do MM Purchasing quản lý, FI nhận tác động định giá và QM có thể nhận yêu cầu kiểm tra. Khi có sự kiện billing, nguồn nằm ở **SD Billing**, còn FI ghi nhận khoản phải thu theo tích hợp được cấu hình.

**Phân hệ nhận** là thành phần dùng hoặc phản ánh kết quả nguồn. Mối liên hệ có thể xảy ra ngay trong một SAP transaction (chứng từ logistics và kế toán cùng được ghi nhận) hoặc qua giao tiếp bất đồng bộ, hàng đợi, API, IDoc, middleware. Cần **phân biệt phụ thuộc nghiệp vụ với cách tích hợp kỹ thuật**:

| Khái niệm | Ví dụ | Không được suy diễn |
|---|---|---|
| Trigger nghiệp vụ | Post goods receipt 101 tham chiếu PO | Chỉ ấn lưu màn hình đã bảo đảm mọi tích hợp hoàn tất |
| Chứng từ nguồn | Material document của GR | Mã PO đủ để xác định một lần nhận hàng duy nhất |
| Chứng từ nhận | Accounting document, inspection lot hoặc chứng từ WMS liên quan | Mỗi sự kiện luôn tạo đúng một chứng từ ở mỗi phân hệ nhận |
| Trạng thái | Posted, released, completed, reversed, rejected | “Đã tạo” = “đã hạch toán” = “đã chấp nhận” |
| Phản hồi | Số chứng từ đích, kết quả kiểm tra, mã lỗi, thời điểm xử lý | HTTP 200 hoặc trạng thái message xanh nghĩa là bút toán đã hợp lệ |
| Source of truth | MM cho movement đã post; FI cho bút toán sổ cái đã post | Một báo cáo tổng hợp thay thế được chứng từ nguồn |

Trong thiết kế, **một phân hệ có thể là nguồn của sự kiện này nhưng là bên nhận của sự kiện khác**. Vì vậy không lập sơ đồ kiểu “MM luôn gửi cho FI”; phải lập theo từng sự kiện, loại chứng từ và thời điểm.

### 2.1. Đọc ma trận theo chuỗi bằng chứng

~~~mermaid
flowchart LR
    A["Trigger nghiệp vụ"] --> B["Phân hệ nguồn"]
    B --> C["Chứng từ nguồn và trạng thái"]
    C --> D{"Điều kiện cấu hình / loại nghiệp vụ"}
    D -->|Đạt| E["Phân hệ nhận và chứng từ kết quả"]
    D -->|Không áp dụng| F["Ghi rõ không phát sinh theo thiết kế"]
    E --> G["Đối soát số lượng, giá trị, khóa, ngày"]
    G --> H{"Khớp theo quy tắc?"}
    H -->|Có| I["Đóng kiểm tra và lưu bằng chứng"]
    H -->|Không| J["Khoanh vùng, sửa đúng nguồn, xử lý lại"]
~~~

**“Không phát sinh” có hai nghĩa rất khác nhau:** không cần chứng từ nhận theo thiết kế, hoặc lẽ ra phải có nhưng xử lý thất bại. Ma trận phải ghi điều kiện để phân biệt hai trường hợp.

## 3. Cấu trúc một hàng ma trận đủ dùng

Mỗi hàng đại diện cho **một loại sự kiện và điều kiện kích hoạt cụ thể**. Không gom “tạo PO, nhập kho, hóa đơn, thanh toán” thành một sự kiện, vì các bước có nguồn, chứng từ, điều kiện và thời gian khác nhau.

| Trường bắt buộc | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| Event ID và tên | Sự kiện nào, có xảy ra khi tạo, duyệt, post hay đảo? | P2P-03 – Goods receipt mua hàng đã post |
| Trigger và điều kiện | Hành động, movement, trạng thái, loại vật tư hoặc cấu hình nào? | Post GR tham chiếu PO, có định giá; QM active nếu cần |
| Source owner | Phân hệ/chức năng nào chịu trách nhiệm và ai vận hành? | MM Inventory Management / thủ kho |
| Source object | Chứng từ nào là bằng chứng, khóa đầy đủ ra sao? | Material document + year + item |
| Receiving module | Phân hệ nào nhận tác động theo kịch bản? | FI, QM, kho vận |
| Expected output | Chứng từ/trạng thái/dữ liệu đầu ra nào? | Accounting doc, inspection lot, stock type mới |
| Tính đồng bộ | Cùng LUW/giao dịch hay xử lý theo giao diện/hàng đợi? | Ghi rõ cho từng giao diện thực tế |
| Bộ khóa nối | Dùng ID, item, năm, plant, org và tham chiếu gì? | PO+item, material doc+year+item |
| Quantity/value/date | Đơn vị, tiền tệ, định giá, ngày nào được so sánh? | 100 EA, VND, posting date |
| Đối soát | Quan hệ nào phải đúng, mức dung sai nào được chấp thuận? | GR quantity theo PO item; accounting theo trị giá GR |
| Ngoại lệ và xử lý ngược | Khi đảo, hủy, partial posting hoặc retry thì xử lý ra sao? | GR reversal, khóa tham chiếu, loại trừ trùng |
| Chủ sở hữu kiểm soát | Ai điều tra khi không khớp, kiểm soát/nhật ký ở đâu? | MM làm đầu mối, FI/QM xác minh chứng từ nhận |

Không phải mọi hàng đều có **số lượng** hoặc **bút toán FI**. Sự kiện release production order, ghi kết quả kiểm tra chất lượng hoặc tạo sales order có thể chỉ đổi đối tượng/trạng thái và sinh nghĩa vụ xử lý tiếp theo. Nên ghi **“không kỳ vọng chứng từ kế toán tại bước này”** nếu đúng theo quy trình, tránh báo lỗi giả.

### 3.1. Quy tắc thiết kế khóa

Một khóa nghiệp vụ đủ truy vết thường cần:

- **Hệ thống/tenant nguồn** khi tích hợp nhiều hệ thống, loại đối tượng và ID có ngữ cảnh.
- **Document number + fiscal/document year + item** khi đối tượng dùng khóa thành phần; số chứng từ đơn lẻ có thể tái sử dụng theo năm hoặc tổ chức.
- **Company code, plant, sales area, purchasing organization, storage location, controlling area** khi chúng là một phần cần thiết của ngữ nghĩa/quyền dữ liệu.
- **Material + batch + unit of measure**, hoặc customer/supplier và partner role khi ảnh hưởng phân bổ số lượng.
- **Event type, lifecycle action, revision, reversal reference và correlation ID** để phân biệt create, change, cancel, post và reversal.

Không nên dùng mỗi **material + posting date** làm khóa nhận dạng vì một vật tư có thể có nhiều receipt, movement, order và batch cùng ngày. Số thứ tự message của middleware cũng không thay thế khóa nghiệp vụ gốc.

## 4. Ma trận mẫu: Mua hàng – nhận hàng – hóa đơn – thanh toán (P2P)

| ID/sự kiện | Phân hệ nguồn và chứng từ | Phân hệ nhận/ảnh hưởng mong đợi | Điểm kiểm chứng |
|---|---|---|---|
| **P2P-01 – Purchase requisition tạo/duyệt** | MM Purchasing/MRP; PR + item | MM Purchasing xử lý nhu cầu, workflow duyệt theo cấu hình | PR status, plant, material, account assignment; chưa mặc định có FI posting |
| **P2P-02 – Purchase order phát hành** | MM Purchasing; PO + item | MM GR, MM Invoice Verification, supplier communication; CO commitment nếu thiết kế áp dụng | PO release status, quantity, UoM, price, supplier, account assignment; PO thường chưa tạo bút toán tồn kho thực tế |
| **P2P-03 – Goods receipt tham chiếu PO** | MM Inventory Management; material document + year + item, thường movement 101 | MM stock, FI khi movement được định giá, QM nếu inspection active, EWM/WM theo kiến trúc | Stock type, GR quantity và giá trị, PO history, inspection lot nếu có, FI document nếu áp dụng |
| **P2P-04 – Kết quả và usage decision** | QM; inspection lot, results, UD | MM stock posting nếu lot liên quan tồn kho; thông tin chất lượng nhà cung cấp | UD code, quantity transfer, material documents; không đồng nhất UD với return delivery |
| **P2P-05 – Supplier invoice ghi sổ** | Logistics Invoice Verification/MM; invoice document | FI-AP, GR/IR clearing, CO nếu chi phí được hạch toán, thuế theo thiết lập | Invoice reference, PO/GR, amount, currency, tax, accounting doc, blocked invoice và sai lệch giá/số lượng |
| **P2P-06 – Thanh toán nhà cung cấp** | FI-AP/Treasury; payment/clearing document | FI bank/bank clearing và đối tượng công nợ | Open item clearing, payment amount, bank posting, reference vendor; không đổi stock |
| **P2P-R – Hủy/đảo nghiệp vụ** | Phân hệ chủ chứng từ gốc; ví dụ GR reversal hoặc invoice reversal | Các phân hệ đã nhận tác động liên quan | Document đảo tham chiếu đúng chứng từ gốc; tính lại stock, GR/IR, FI và QM theo trạng thái thật |

Ở **GR có định giá**, tài khoản FI có thể phản ánh **tăng tồn kho và GR/IR** nếu vật tư dùng quy trình mua hàng tồn kho phù hợp. Nếu PO là dịch vụ, tài sản, tiêu dùng trực tiếp hoặc có account assignment khác, mô hình bút toán sẽ khác. Không gán cố định một tài khoản debit/credit cho mọi P2P.

Với QM, inspection lot origin **01** là tình huống thông dụng cho kiểm tra khi nhập mua hàng, nhưng lot chỉ phát sinh khi inspection type và điều kiện liên quan có hiệu lực. Việc chuyển **quality inspection → unrestricted-use** trong cùng phạm vi định giá có thể chỉ thay đổi loại stock; kiểm chứng FI bằng material/accounting document thực tế, không tự suy ra bút toán định giá mới.

## 5. Ma trận mẫu: Hoạch định và thực thi sản xuất (PP – MM – QM – CO/FI)

| ID/sự kiện | Phân hệ nguồn và chứng từ | Phân hệ nhận/ảnh hưởng mong đợi | Điểm kiểm chứng |
|---|---|---|---|
| **MFG-01 – Planned order hoặc production order tạo** | PP/MRP; planned order hoặc production order | PP scheduling/capacity, MM material requirement, CO kế hoạch theo cấu hình | BOM/routing/production version, dates, quantity, plant; chưa coi là goods movement |
| **MFG-02 – Production order release** | PP; production order + status | Shop floor, kho chuẩn bị cấp vật tư, QM in-process nếu type có hiệu lực | Trạng thái release; inspection lot origin 03 nếu cấu hình; kiểm tra component availability và capacity |
| **MFG-03 – Goods issue vật tư sản xuất** | MM Inventory Management; thường movement 261 tham chiếu order | PP production order actual consumption, FI định giá và CO chi phí lệnh nếu áp dụng | Material document, order ID, component, batch, quantity, giá trị; 262 reversal nếu phát sinh |
| **MFG-04 – Confirmation công đoạn** | PP execution; confirmation + order/operation | PP progress, CO activity/cost, QM theo quy trình tích hợp đã định nghĩa | Yield, scrap, actual time, operation, status; không nhầm confirmation với GR hoặc QM result |
| **MFG-05 – QM kiểm tra trong quá trình** | QM; lot origin 03, characteristic/inspection point | PP xử lý lỗi/rework, quality notification nếu sử dụng | Lot gắn đúng production order/operation; kết quả và trạng thái kiểm tra |
| **MFG-06 – Goods receipt từ sản xuất** | MM/PP; material document cho receipt, thường movement 101 tham chiếu production order | MM thành phẩm, FI tồn kho, CO production order, QM lot origin 04 nếu cấu hình | Material/plant/batch, yield, quantity, giá trị, order reference và lot nếu có |
| **MFG-07 – Usage decision sau GR sản xuất** | QM; lot origin 04, UD | MM stock posting theo quyết định; kho/sản xuất tiếp tục sử dụng thành phẩm hợp lệ | Chuyển quality inspection/blocked/unrestricted thực tế, chứng từ kho và lượng còn mở |
| **MFG-08 – Xử lý cuối kỳ/settlement** | CO/PP/FI theo cấu hình; order cost, variance, settlement run | FI/CO và đối tượng nhận phân bổ chi phí | Actual/target cost, WIP/variance/settlement, company code, cost object; đối soát bút toán thật |

**Không đồng nhất hai nhóm số liệu**: dữ liệu năng lực/định mức từ PP là thông tin lập kế hoạch; goods movement là biến động kho có lượng và khả năng định giá; confirmation ghi tiến độ/thời gian; CO phản ánh chi phí thực tế hoặc tính toán. Không yêu cầu tổng tiền của từng operation bằng tiền của một material document nếu chưa xác định công thức và điểm ghi sổ.

Goods issue có thể được ghi thủ công hoặc tự động theo **backflush** khi confirmation, phụ thuộc thiết lập. Trong ma trận vẫn cần một hàng **sự kiện material movement 261** với chứng từ và tham chiếu của nó, ngay cả khi người dùng không trực tiếp thao tác màn hình xuất kho.

## 6. Ma trận mẫu: Bán hàng – giao hàng – lập hóa đơn – thu tiền (O2C)

| ID/sự kiện | Phân hệ nguồn và chứng từ | Phân hệ nhận/ảnh hưởng mong đợi | Điểm kiểm chứng |
|---|---|---|---|
| **O2C-01 – Sales order tạo/xác nhận** | SD Sales; sales order + item | ATP, PP/MRP nếu tạo nhu cầu, credit management theo thiết kế | Material, sales area, sold-to/ship-to, quantity, requested/confirmed date; không mặc định có FI posting |
| **O2C-02 – Outbound delivery tạo/pick** | SD Logistics/LE; delivery + item | Warehouse Management/EWM hoặc kho thực thi theo kiến trúc | Delivery status, picked quantity, batch/serial/warehouse reference; picking chưa đồng nghĩa PGI |
| **O2C-03 – Post goods issue (PGI)** | SD/LE và MM inventory; goods movement, thường movement 601 | MM stock, FI inventory/COGS theo định giá, SD delivery status, CO-PA nếu áp dụng | Material document, delivered/shipped qty, cost, posting date, batch, accounting doc khi có |
| **O2C-04 – Billing document ghi sổ** | SD Billing; billing document + item | FI-AR, revenue/tax, profitability reporting tùy cấu hình | Billing reference, customer, quantity, net value, tax, FI posting status, accounting document |
| **O2C-05 – Incoming payment/clearing** | FI-AR/Treasury; bank/payment document | FI customer open-item clearing, ngân hàng | Cleared receivable, payment/clearing reference, currency và tỷ giá; không tự đồng nhất với vận chuyển |
| **O2C-R – Return, credit memo, cancellation** | SD/MM/FI tùy nghiệp vụ; return order/return delivery/billing cancellation | Kho, AR, revenue, FI/CO và QM nếu kiểm tra hàng trả | Reference chuỗi gốc, loại movement, lượng hàng nhận lại, credit memo và reversal documents |

**PGI và billing là hai sự kiện khác nhau**. PGI có thể ghi giảm tồn và giá vốn, còn billing thường ghi phải thu và doanh thu; ngày posting, giá trị và trạng thái của chúng có thể khác nhau. Nếu hàng đã PGI nhưng hóa đơn chưa được ghi sổ, báo cáo kho và báo cáo doanh thu không nhất thiết cùng đổi ở một thời điểm.

Một hệ thống EWM tích hợp có thể thực hiện picking/packing theo chứng từ kho riêng, rồi phản hồi xác nhận sang ERP/S/4HANA. Ma trận phải ghi rõ **hệ thống nào là nơi post goods issue và chứng từ nào chứng minh posting**, không xem xác nhận picking là bằng chứng FI hoặc tồn kho đã đổi.

## 7. Thiết kế chiều thông tin và vòng đời sự kiện

Ma trận ở mức nghiệp vụ nên đi kèm một **hợp đồng dữ liệu trao đổi** cho từng giao diện có thật:

| Nhóm dữ liệu | Ý nghĩa | Kiểm soát đề xuất |
|---|---|---|
| Event identity | Loại event, source object, company/plant context, message key | Unique key theo loại đối tượng và lần thay đổi |
| Business reference | Document no., year, item, order, PO, delivery, invoice, batch | Giữ tham chiếu để tìm chứng từ nguồn và đích |
| Lifecycle action | Created, released, posted, changed, cancelled, reversed | Không biến reversal thành create mới |
| Business timestamp | Created at, posting date, document date, actual movement time | Phân biệt thời điểm kỹ thuật với ngày nghiệp vụ |
| Quantity/UoM | Base quantity, document unit, alternative UoM, conversion | Không cộng CS và EA trước quy đổi |
| Value/currency | Transaction currency, local currency, value, exchange rate date | Không so số tiền khác đơn vị tiền hay khác cơ sở định giá |
| Organizational scope | Company code, plant, storage location, sales area, purchasing org | Khóa tổ chức phải phù hợp mapping |
| Processing evidence | Message status, target doc ID, accounting doc, updated status | Phân biệt transport success với business commit |
| Reconciliation | Số lượng/giá trị kỳ vọng, tolerance và snapshot time | Báo lỗi có thể điều tra; không im lặng làm tròn |
| Retry/reversal | Idempotency key, revision, original reference, correction reason | Không double-post khi gửi lại; không mất dấu bản gốc |

Ví dụ bản ghi trung gian cho một **goods receipt đã post**:

~~~yaml
# Payload minh họa cho hợp đồng dữ liệu nội bộ, KHÔNG phải API SAP chuẩn.
eventId: P2P-03
eventAction: POSTED
sourceModule: MM_IM
sourceSystem: S4_PROD
sourceBusinessObject: MATERIAL_DOCUMENT
sourceDocument:
  number: "5000001001"
  year: "2027"
  item: "0001"
references:
  purchaseOrder: "4500001001"
  purchaseOrderItem: "00010"
material: RM-100
plant: VN01
batch: LOT-RM-01
postingDate: "2027-01-12"
quantity: 100
unit: EA
currency: VND
valuationRelevant: true
inspectionExpected: true
correlationId: "S4_PROD:2027:5000001001:0001:POSTED"
~~~

Các ID là **mã giả lập dành cho bài học**. Trong thực tế, một event từ chứng từ có nhiều item có thể cần record per-item hoặc cấu trúc header/items; cách chọn phải thống nhất và không tạo trùng. Các trường **valuationRelevant** và **inspectionExpected** ở đây là kết quả kiểm tra quy tắc nghiệp vụ của dự án, không phải trường tiêu chuẩn bắt buộc của mọi API.

### 7.1. Kiểm soát tính toàn vẹn và thứ tự

1. **Idempotency:** cùng một sự kiện đã xử lý thành công được gửi lại không được tự tạo một goods movement hay invoice thứ hai. Với middleware, phải quản lý kết quả đã commit và khóa nghiệp vụ tương ứng.
2. **Sequencing:** nếu giao diện bất đồng bộ, không để thông điệp “cancel” được xử lý như “create” hoặc “change” khi chứng từ nền chưa có. Có cơ chế chờ/replay và xác định trạng thái cuối.
3. **Reversal:** thực hiện bằng quy trình đảo/hủy của nghiệp vụ SAP được hỗ trợ, lưu link tới chứng từ gốc và các chứng từ nhận. Không xóa im lặng lịch sử post.
4. **Partial processing:** một PO có thể có nhiều GR, một delivery có thể liên quan nhiều item, một invoice có nhiều dòng. Đối soát theo dòng nghiệp vụ và tổng đã xử lý, không bắt buộc 1:1 không có căn cứ.
5. **Business validation:** middleware báo giao thành công chỉ cho biết trạng thái truyền nhận. Phải xác minh **target document/status** hoặc posting thực tế trước khi báo thành công cho người dùng.

## 8. Tình huống xuyên suốt: từ mua nguyên vật liệu đến thu tiền

Tình huống dưới đây là **một chuỗi đào tạo thống nhất**, dùng để luyện thiết kế ma trận và phép đối soát. Không phải cấu hình, mã tài khoản hay dữ liệu giao dịch thật. Giả định mọi lượng bằng đơn vị cơ sở **EA**, mọi giá trị bằng **VND**, không xét VAT, vận chuyển, chênh lệch tỷ giá, scrap, hoàn trả, đánh giá lại tồn hoặc thuế khác. Vật tư tồn kho có giá trị được thống nhất với giá ghi nhận minh họa; hệ thống đã được cấu hình tích hợp MM, PP, QM, SD, FI/CO phù hợp.

### 8.1. Bộ dữ kiện

| Thành phần | Giá trị giả định |
|---|---|
| Nhà máy và công ty | Plant **VN01**, company code **C001** |
| Nguyên vật liệu | **RM-100**, 1 EA = 50.000 VND |
| Mua hàng | PO **4500001001/10**, mua 100 EA RM-100 từ SUP-01 |
| Nhận hàng | GR **5000001001/2027/0001**, 100 EA, ngày 12/01/2027 |
| QM sau GR | Inspection lot **IL-001** (origin 01), kiểm mẫu không phá hủy; 90 EA được phép sử dụng, 10 EA chuyển blocked theo UD và stock posting được phê duyệt |
| Hóa đơn nhà cung cấp | 100 EA × 50.000 = **5.000.000 VND**, invoice đã post |
| Lệnh sản xuất | **PRD-200**, dùng 60 EA RM-100 để sản xuất 30 EA **FG-200** |
| Chi phí chuyển đổi sản xuất | **600.000 VND**, đã xác định cho lệnh qua cơ chế CO phù hợp |
| Nhập thành phẩm | GR sản xuất 30 EA FG-200; tổng giá trị giả định 3.000.000 + 600.000 = **3.600.000 VND** |
| Bán hàng | Sales order **SO-300**, bán 10 EA FG-200, giá 200.000 VND/EA |
| Giao hàng | Delivery **DL-300**, PGI 10 EA FG-200 |
| Billing | 10 EA × 200.000 = **2.000.000 VND**, billing đã post FI |
| Thu tiền | Khách hàng thanh toán đúng **2.000.000 VND**, đã clearing AR |

**Giả định riêng về định giá thành phẩm:** 30 EA FG-200 được ghi tăng kho theo 120.000 VND/EA, không có WIP hoặc chênh lệch sản xuất tồn đọng trong bài toán. Đây là **cách đơn giản hóa để đối soát**, không thay thế quy tắc tính giá standard/moving average, Material Ledger, activity allocation, variance hay order settlement của triển khai thực.

### 8.2. Ma trận sự kiện có số lượng và bằng chứng dự kiến

| Sự kiện | Phân hệ nguồn | Bên nhận và chứng từ cần tìm | Đối soát nghiệp vụ |
|---|---|---|---|
| **E01 – PO 100 EA được phát hành** | MM Purchasing | MM Purchasing/Receiving; PO 4500001001/10 | Có commitment/đơn mua hợp lệ; **chưa** đếm tăng tồn 100 EA |
| **E02 – GR 100 EA** | MM Inventory Management | MM stock, FI nếu định giá, QM IL-001; material doc 5000001001/2027/0001 | Stock nhận 100 EA; accounting và lot theo cấu hình |
| **E03 – QM UD và stock posting** | QM → MM stock posting | QM IL-001, MM stock movement | 90 EA quality → unrestricted, 10 EA quality → blocked; tổng vẫn 100 EA |
| **E04 – Invoice nhà cung cấp post** | MM Invoice Verification | FI-AP, GR/IR clearing | Invoice 5.000.000 VND so PO và GR, không tăng kho thêm 100 EA |
| **E05 – Xuất RM cho sản xuất** | MM Inventory Management | PP PRD-200, FI/CO khi định giá; goods issue 261 theo cấu hình | 60 EA RM chuyển từ unrestricted sang tiêu hao cho order; lượng unrestricted RM còn 30 EA |
| **E06 – Confirmation/chuyển đổi** | PP execution / CO | PP order, CO order cost | 30 EA output theo PP; thêm chi phí chuyển đổi 600.000 VND; kiểm chứng chứng từ CO thực |
| **E07 – GR thành phẩm 30 EA** | MM/PP | MM FG stock, FI/CO, QM nếu inspection type 04 có hiệu lực | FG tăng 30 EA, giá trị giả định 3.600.000 VND; production order liên kết đúng |
| **E08 – Sales order và delivery** | SD Sales/Logistics | ATP, warehouse/LE | SO/DL 10 EA; chưa lấy việc tạo delivery làm bằng chứng giảm kho |
| **E09 – PGI 10 EA** | SD/LE + MM stock | FI/COGS nếu định giá, SD delivery status | FG giảm 10 EA, giá vốn giả định 1.200.000 VND |
| **E10 – Billing 10 EA** | SD Billing | FI-AR và revenue | AR và revenue 2.000.000 VND theo chứng từ billing đã post |
| **E11 – Khách hàng trả tiền** | FI-AR/Treasury | FI bank và clearing AR | Khoản phải thu 2.000.000 VND được clearing, không tự động tăng tồn kho |

**Không cộng “100 EA RM nhập” với “30 EA FG thành phẩm”** để báo tổng sản lượng của một vật tư: đây là **hai material khác nhau**. Cũng không lấy việc QM chấp nhận 90 EA để trừ ngay 10 EA khỏi tổng inventory: trong ví dụ, 10 EA được chuyển **blocked stock**, vẫn còn là tồn kho.

### 8.3. Phép đối soát số lượng

~~~text
RM-100 tại VN01, trước các sự kiện:               0 EA
GR mua hàng:                                    +100 EA
UD / stock posting:                 90 EA unrestricted + 10 EA blocked
Xuất vật tư cho PRD-200:                         -60 EA unrestricted
RM-100 sau các sự kiện:              30 EA unrestricted + 10 EA blocked = 40 EA

FG-200 tại VN01, trước các sự kiện:               0 EA
GR từ sản xuất:                                 +30 EA
PGI cho SO-300:                                 -10 EA
FG-200 còn lại:                                  20 EA
~~~

Kết quả cần so với **material documents, stock type, batch nếu có, plant/storage location và thời điểm chụp số liệu**. Báo cáo tồn trước E03 khác báo cáo sau E03 nhưng tổng lượng RM-100 không thay đổi vì đây là chuyển loại stock nội bộ theo giả định.

### 8.4. Phép đối soát giá trị kế toán minh họa

Các dòng dưới đây dùng tên tài khoản **theo bản chất nghiệp vụ**, không phải mã GL thực tế:

| Sự kiện | Ảnh hưởng minh họa | Điều kiện/giới hạn |
|---|---|---|
| E02 – GR 100 EA RM | Nợ hàng tồn nguyên vật liệu **5.000.000**; Có GR/IR **5.000.000** | Giả định valuated stock, PO giá khớp và không có chênh lệch |
| E03 – chuyển quality stock | Không giả định phát sinh bút toán giá trị mới trong cùng phạm vi định giá | Phải kiểm tra material/accounting document nếu có |
| E04 – Invoice nhà cung cấp | Nợ GR/IR **5.000.000**; Có AP nhà cung cấp **5.000.000** | Không VAT/price difference theo giả định; AP còn mở nếu chưa thanh toán |
| E05 – Goods issue 60 EA | Giảm nguyên vật liệu **3.000.000**; ghi nhận chi phí/giá trị tiêu hao cho production order | Tên account và kiểm soát CO tùy valuation/account determination |
| E06 – Chi phí chuyển đổi | **600.000** được phân bổ/tập hợp cho production order | CO activity allocation và chứng từ FI liên quan phụ thuộc cách ghi nhận; không mặc định ghi một bút toán GL mới tại confirmation |
| E07 – GR 30 EA FG | Tăng tồn FG **3.600.000** theo định giá giả định, ghi đối ứng phù hợp với production order | Việc ghi nhận/chênh lệch/settlement phải theo cấu hình actual costing và order settlement |
| E09 – PGI 10 EA FG | Giảm FG **1.200.000**, ghi giá vốn tương ứng theo mô hình giả định | Giá vốn thực phụ thuộc price control/định giá thực tế |
| E10 – Billing | Nợ AR **2.000.000**; Có doanh thu **2.000.000** | Không VAT theo giả định; chú ý billing release to accounting |
| E11 – Payment khách hàng | Tăng tài khoản ngân hàng/clearing **2.000.000**; giảm AR **2.000.000** | Đối soát open item và thời điểm bank clearing thực tế |

Kiểm tra thêm:

- **Giá trị RM-100 còn ở kho:** 40 EA × 50.000 = **2.000.000 VND**, gồm 30 EA unrestricted và 10 EA blocked trong giả định cùng định giá.
- **Giá trị FG-200 còn ở kho:** 20 EA × 120.000 = **2.400.000 VND**.
- **Giá vốn số FG đã bán:** 10 EA × 120.000 = **1.200.000 VND**.
- **Doanh thu từ billing:** 10 EA × 200.000 = **2.000.000 VND**.
- **Biên gộp minh họa trên lượng bán:** 2.000.000 − 1.200.000 = **800.000 VND**, trước mọi chi phí và thuế không được mô hình hóa.
- **AP nhà cung cấp:** vẫn còn **5.000.000 VND** nếu chưa thanh toán; việc thu tiền từ khách hàng không làm clearing nghĩa vụ này.

**Điểm mấu chốt:** số lượng MM/QM/PP, giá trị FI/CO và doanh thu SD không thể so bằng một phép bằng nhau duy nhất. Cần thiết kế **phương trình đối soát riêng cho từng event**, sau đó nối các event bằng tham chiếu chứng từ và giả định định giá.

## 9. Chuyển ma trận thành bộ kiểm soát tích hợp

### 9.1. Bốn lớp kiểm chứng

| Lớp kiểm tra | Câu hỏi | Bằng chứng |
|---|---|---|
| **1. Trigger & status** | Sự kiện nguồn có thực sự được post/release hay mới lưu nháp? | Trạng thái và chứng từ nguồn đã commit |
| **2. Mapping & transport** | Message/interface có mang đúng khóa, đơn vị, tiền tệ và đối tượng nhận không? | Mapping, IDoc/API/message log, correlation ID, trạng thái retry nếu có |
| **3. Business posting** | Đích đã tạo/cập nhật đúng đối tượng và trạng thái nghiệp vụ? | Target object ID, material/billing/accounting document, inspection lot, confirmation |
| **4. Reconciliation** | Số lượng, giá trị, kỳ, status và đối tượng chi phí có nhất quán? | Đối chiếu 1:1 hoặc 1:n theo quy tắc, với snapshot timestamp rõ ràng |

**Các giao diện kỹ thuật không có sẵn trong một triển khai vẫn cần ma trận nghiệp vụ**, nhưng lớp transport khi đó có thể ghi “chuyển nội bộ qua posting transaction” thay vì dựng một IDoc/API không tồn tại.

### 9.2. Xác định chính xác thời điểm và loại ngày

Để phân tích một mismatch, phân biệt:

- **Document date:** ngày ghi trên chứng từ, có thể khác ngày post.
- **Posting date:** ngày nghiệp vụ gắn với kỳ kế toán/tồn kho khi post.
- **Creation timestamp:** lúc hệ thống tạo bản ghi hoặc thông điệp.
- **Actual execution timestamp:** khi hàng ra/vào kho, máy hoàn tất hoặc giao vận được xác nhận.
- **Clearing date:** thời điểm công nợ được thanh toán/bù trừ theo ghi nhận.

Ví dụ một PGI thực hiện cuối ngày 31/01 nhưng billing post ngày 01/02 có thể khiến báo cáo giá vốn tháng 01 và doanh thu tháng 02 khác nhau. **Không sửa posting date chỉ để số hai phân hệ nhìn khớp**; phải điều tra chính sách cutoff, nghiệp vụ thực tế và kỳ sổ.

### 9.3. Trường hợp 1:n, n:1 và partial posting

Một PO item có thể được nhận qua nhiều goods receipts; một lệnh sản xuất có nhiều lần goods issue hoặc partial confirmations; một delivery hoặc billing có nhiều dòng. Vì vậy, ma trận cần khai báo **cardinality**:

| Quan hệ | Cardinality thường gặp | Cách kiểm chứng |
|---|---|---|
| PO item → GR material document items | 1:n | Cộng lượng đã nhận hợp lệ, xét return/reversal, so tolerance của PO |
| Production order → GI 261/262 | 1:n | Tính lượng tiêu hao ròng theo component + batch + order |
| Production order → confirmation | 1:n | Tổng yield/scrap theo operation; xét final/partial status |
| GR tham chiếu QM → inspection lot | Tùy loại/thiết lập; không mặc định 1:1 | Đọc reference, batch, lot origin, status và quy tắc tạo lot |
| Delivery → material document item(s) | Tùy xử lý/đảo/tách | So goods movement reference, actual PGI quantity |
| Billing document → FI posting | Theo trạng thái và cấu hình; có thể blocked/failed | Kiểm tra release to accounting và accounting document thật |

Sử dụng **net movement** khi đối soát lượng đã thực thi; reversal phải triệt tiêu hoặc điều chỉnh sự kiện gốc theo tham chiếu phù hợp. Không trừ hai lần cùng một reversal khi dữ liệu nguồn đã trả giá trị ròng.

## 10. Những sai lệch hay gặp và cách khoanh vùng

| Hiện tượng | Khả năng nguyên nhân | Kiểm chứng và hướng xử lý |
|---|---|---|
| PO đã phát hành nhưng FI chưa có bút toán | Đang ở bước PO, chưa có GR/invoice; có thể hoàn toàn đúng | Xem event kỳ vọng trước khi báo lỗi |
| GR đã post nhưng không có inspection lot | Inspection type không active, origin không áp dụng, điều kiện QM khác thiết kế | Xem material–plant QM setup, movement, lot reference |
| GR số lượng đúng nhưng FI thiếu/chênh | Non-valuated movement, account assignment, price difference, lỗi account determination hoặc posting chưa thành công | Truy material document và accounting document, valuation/account configuration |
| GR/IR còn dư sau invoice | Partial receipt/invoice, khác giá, thuế, số lượng hoặc kỳ posting | Đối chiếu PO history, quantity, value, GR/IR clearing |
| Lệnh sản xuất có output nhưng thiếu goods receipt | Chỉ có confirmation, GR không tự động hoặc xử lý lỗi | Tra PP confirmation và material document receipt riêng |
| Chi phí CO tăng nhưng tồn thành phẩm không tăng | Actual activity/giờ máy đã ghi nhưng chưa GR hoặc valuation/settlement khác | Xem CO line items, PP order, GR và cấu hình định giá |
| Inspection lot UD ACCEPT nhưng stock còn ở quality | Chưa stock posting, partial posting, sai batch hoặc thời điểm chụp | Kiểm tra stock posting status và material documents |
| Delivery picked nhưng kho chưa giảm | Chưa PGI hoặc giao tiếp EWM ↔ ERP chưa hoàn tất | Xem delivery goods movement status và material document |
| PGI rồi nhưng chưa có doanh thu | Billing chưa tạo/chưa post FI, lỗi tích hợp hoặc khác kỳ | So delivery, billing, accounting status và posting date |
| Billing tồn tại nhưng AR không đúng | Billing chưa release to accounting, customer/org mapping, thuế/tỷ giá, credit memo | Xem accounting doc, open item và các tham chiếu ngược |
| Hệ thống nhận có bản ghi trùng | Retry không idempotent, gửi lại create, khóa mapping thiếu item/year | Đối chiếu source event key và document references, xử lý theo quy trình sửa/đảo được duyệt |
| Số hàng trả khớp nhưng giá trị hoàn không khớp | Return movement và credit memo ở các thời điểm/giá khác nhau | Đối chiếu stock valuation, billing adjustment, FI postings |

Để xác định **phân hệ chịu trách nhiệm sửa**, bắt đầu từ sự kiện nguồn đầu tiên không đúng. Nếu source document sai material/plant/amount, sửa nghiệp vụ nguồn theo quy trình. Nếu nguồn đúng nhưng message mapping sai, xử lý tại tích hợp. Nếu message đúng nhưng đích reject, kiểm tra master, cấu hình và quyền ở đích. Nếu đã post nhưng tổng hợp báo cáo sai, xem kỳ, tỷ giá, đơn vị, filter và cách nhóm dữ liệu.

## 11. Bài thực hành: tự thiết kế một ma trận nhỏ

### Đề bài

Dùng tình huống ở mục 8 và trả lời:

1. Với sự kiện **E02 – GR 100 EA RM-100**, hãy xác định source module, source document key, hai phân hệ nhận có điều kiện và dấu vết cần tìm để xác nhận sự kiện đã tác động đúng.
2. Vì sao sau khi QM chuyển 90 EA sang unrestricted và 10 EA sang blocked, không được nói “10 EA đã mất khỏi tồn kho”?
3. Nếu hệ thống có **confirmation 30 EA FG-200** nhưng không tìm được **material document GR thành phẩm**, bạn được phép kết luận đã có 30 EA tồn thành phẩm chưa?
4. Nếu delivery của SO-300 đã pick 10 EA và chưa PGI, có thể ghi giá vốn 1.200.000 VND theo giao hàng chưa?
5. Nếu PGI post 31/01/2027 và billing post 01/02/2027, báo cáo theo tháng có thể lệch gì? Kiểm tra những loại ngày nào?
6. Một message của E02 bị gửi lại hai lần sau khi hệ thống đích đã commit. Hành vi mong đợi của lớp nhận là gì và cần lưu khóa nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Source = **MM Inventory Management**; khóa tối thiểu của material document **5000001001 + 2027 + 0001**, tham chiếu PO 4500001001/10. Receiver có điều kiện là **FI** khi valuated posting và **QM** khi inspection setup active. Kiểm chứng accounting doc, inspection lot, stock type/quantity và reference đúng.
2. Vì **blocked stock vẫn là tồn kho** trong giả định. Sau GR tổng RM-100 = 100 EA; sau UD vẫn là 90 + 10 = 100 EA, trước khi GI 60 EA cho sản xuất.
3. **Chưa.** Confirmation là sự kiện PP; cần GR đã post và material document/stock balance để chứng minh tồn thành phẩm tăng.
4. **Chưa.** Picking và PGI là hai sự kiện. Đối chiếu goods movement đã post và account determination/valuation thực tế trước khi ghi nhận giá vốn.
5. Giá vốn có thể thuộc **tháng 01**, doanh thu/AR thuộc **tháng 02**, tùy posting date của chứng từ. Kiểm tra document date, posting date, actual movement date, billing accounting status và kỳ sổ.
6. Phải kiểm tra **idempotency** để không tạo thêm một chứng từ nhận từ cùng event. Lưu source system, object type, document number + year + item, event action/revision và correlation/idempotency key; xác minh trạng thái commit trước khi retry.

</details>

### Ma trận kiểm thử tối thiểu

| Test | Dữ kiện kích hoạt | Kết quả kỳ vọng |
|---|---|---|
| **X01 – Tạo PO** | PO phát hành, chưa GR/invoice | Có PO hợp lệ; không kỳ vọng bút toán tồn kho thực |
| **X02 – GR có định giá** | GR tham chiếu PO 100 EA, stock-valuated | Material doc và FI doc phù hợp, quantity/amount đối soát |
| **X03 – GR có QM** | Inspection type hợp lệ active | Lot đúng origin/reference; không tạo lot sai material/plant |
| **X04 – UD partial stock posting** | 90 EA unrestricted, 10 EA blocked | 100 EA được bảo toàn, có posting thực tế |
| **X05 – Invoice khác GR** | Invoice vượt quantity/price tolerance | Cơ chế block/variance theo cấu hình, FI/GRIR được đối soát |
| **X06 – Backflush** | PP confirmation tạo GI tự động theo thiết lập | Có goods movement và consumption reference; không ghi trùng GI thủ công |
| **X07 – GR thành phẩm trễ** | Confirmation có trước receipt | Không báo tồn tăng khi chưa có GR |
| **X08 – PGI chưa billing** | Delivery PGI, billing chưa post | Tồn/giá vốn có thể đổi; AR/revenue chưa được coi đã post |
| **X09 – Billing chưa release to accounting** | Billing doc có nhưng FI chưa post | Báo đúng trạng thái và nguyên nhân, không coi AR đã tăng |
| **X10 – Retry duplicate** | Lặp lại event đã commit | Không double-post, trả trạng thái/chứng từ đã có |
| **X11 – Reversal** | Đảo GR/PGI/billing theo luồng hỗ trợ | Giữ link original–reversal, tính net movement/value đúng |
| **X12 – Cross-period** | PGI và billing khác tháng | Đối soát đúng posting date, cutoff và kỳ tài chính |

## 12. Checklist bàn giao ma trận cho kiểm thử và vận hành

- [ ] Mỗi hàng ghi một **event trigger cụ thể**, phân hệ nguồn và owner nghiệp vụ.
- [ ] Có điều kiện cấu hình và trạng thái để biết khi nào phân hệ nhận phải có chứng từ.
- [ ] Có khóa nguồn–đích đầy đủ: document, year, item, org, reference và batch nếu cần.
- [ ] Phân biệt **sự kiện logistics, sự kiện QM, confirmation, FI posting và CO costing**.
- [ ] Quy tắc UoM, tiền tệ, giá trị và thời gian được ghi rõ; có chuẩn so sánh và tolerance.
- [ ] Có cardinality 1:n hoặc n:1, logic partial posting, change, cancel và reversal.
- [ ] Có ID chứng từ đích, trạng thái post, correlation ID và kiểm soát idempotency.
- [ ] Có test case dương tính, không áp dụng theo thiết kế, lỗi mapping, retry, duplicate và cross-period.
- [ ] Mỗi mismatch có người nhận xử lý, bằng chứng, phương án sửa và bước đối soát sau sửa.
- [ ] Ma trận được xác nhận bởi chủ quy trình MM, SD, PP, QM, FI/CO và đội tích hợp liên quan trước khi áp dụng vào hệ thống thực tế.

**Nguyên tắc kết luận:** một ma trận tích hợp hữu ích phải chỉ ra **sự kiện bắt đầu ở phân hệ nào, chứng từ nào chứng minh, phân hệ nào nhận tác động, điều kiện nào tạo tác động đó và cách kiểm tra đúng–sai bằng số lượng, giá trị, trạng thái và thời gian**. Khi các cột này rõ ràng, người làm SAP Functional có thể truy lỗi qua nhiều phân hệ mà không nhầm một bước lập kế hoạch, một thao tác kho hay một trạng thái giao tiếp với một bút toán hoặc kết quả nghiệp vụ đã hoàn tất.
