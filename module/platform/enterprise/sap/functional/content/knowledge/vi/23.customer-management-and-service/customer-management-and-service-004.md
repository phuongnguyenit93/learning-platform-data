# Truy đơn hàng trên kênh đến sales order, delivery, billing và công nợ khi có hủy, trả hàng hoặc hoàn tiền

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong hoạt động **khách hàng và dịch vụ**, nhân viên có thể nhận một yêu cầu rất ngắn: “Đơn trên website báo đã hủy nhưng sao vẫn có hóa đơn?”, “Tôi đã trả hàng, khi nào nhận tiền?” hoặc “Ứng dụng báo thanh toán thành công, tại sao SAP còn công nợ?”. Để trả lời đúng, phải lần theo **cả hành trình chứng từ và dòng tiền**, thay vì chỉ đọc trạng thái của một hệ thống.

Bài học thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm ở đây là luồng **kênh bán/OMS/CRM → SAP SD (sales order, delivery, billing) → SAP FI-AR (công nợ khách hàng, thu tiền, hoàn tiền)** và các nhánh ngoại lệ do hủy, trả hàng, giảm tiền hoặc hoàn tiền.

Sau bài này, người học có thể:

1. Tìm được một hoặc nhiều sales order SAP từ mã đơn bên ngoài, kể cả khi đơn bị tách theo kho, pháp nhân hoặc đợt giao.
2. Dùng document flow và dữ liệu theo **dòng hàng** để xác định số lượng đã giao, đã xuất kho, đã lập hóa đơn, đã trả và còn mở.
3. Phân biệt **hủy phần chưa thực hiện**, **đảo chứng từ lập sai**, **trả hàng sau giao**, **credit memo** và **thanh toán hoàn tiền**.
4. Đối chiếu hóa đơn, khoản phải thu, chứng từ thu tiền và bút toán hoàn tiền để đưa ra trạng thái có bằng chứng cho khách hàng.
5. Khoanh vùng điểm lệch giữa kênh, tích hợp, logistics, billing và kế toán; ghi nhận được người phụ trách bước tiếp theo.

> **Nguyên tắc:** “Đơn hàng đã hủy”, “hàng đã trả”, “đã phát hành credit memo”, “không còn công nợ” và “khách đã nhận hoàn tiền” là **năm kết luận khác nhau**. Mỗi kết luận cần chứng từ hoặc sự kiện xác nhận riêng.

## 2. Bản đồ chứng từ từ kênh đến công nợ

```mermaid
flowchart TD
    A["Đơn trên kênh / OMS<br/>external order ID, line ID"] --> B["Sales order SAP SD<br/>đơn đặt hàng và từng dòng"]
    B --> C["Outbound delivery<br/>số lượng theo đợt giao"]
    C --> D["PGI / xuất kho<br/>ghi nhận hàng rời kho"]
    D --> E["Billing document<br/>invoice"]
    E --> F["FI-AR<br/>phải thu / bút toán"]
    F --> G["Thu tiền và đối trừ<br/>open / cleared item"]
    B --> H["Hủy dòng chưa thực hiện<br/>rejection / điều chỉnh"]
    D --> I["Return order<br/>yêu cầu trả hàng"]
    I --> J["Return delivery<br/>nhận và xử lý hàng trả"]
    J --> K["Credit memo / điều chỉnh<br/>tùy chính sách và cấu hình"]
    K --> L["FI-AR: khoản ghi Có<br/>đối trừ hoặc trả tiền"]
    L --> M["Chứng từ chi tiền / PSP<br/>xác nhận hoàn tiền"]
```

Sơ đồ biểu diễn **luồng thường gặp**, không phải chuỗi bắt buộc giống nhau ở mọi doanh nghiệp. Có hệ thống lập billing theo đơn hàng, có hệ thống giao nhiều lần rồi billing gộp; luồng thu tiền trả trước, thu hộ COD, marketplace hoặc payment service provider (PSP) cũng khác nhau. Trong SAP S/4HANA, quy trình returns management và các ứng dụng Fiori có thể được cấu hình khác luồng SD truyền thống. Khi điều tra, phải kiểm tra **luồng thực tế và cấu hình hiện hành**.

| Lớp dữ liệu | Chứng từ/đầu mối cần tìm | Điều có thể xác nhận | Điều **chưa** đủ để khẳng định |
| --- | --- | --- | --- |
| Website, app, marketplace, CRM/OMS | Mã đơn kênh, mã dòng, sự kiện đồng bộ, trạng thái thanh toán/hoàn tiền | Khách đặt gì, gửi yêu cầu gì, lúc nào | SAP đã giao hàng hoặc đã hạch toán |
| SAP SD sales order | Sales order, item, schedule line; VA03 hoặc ứng dụng Fiori tương ứng | Số lượng đặt, dòng bị từ chối, lịch giao, khối giao/billing | Hàng đã xuất kho hoặc khách đã thanh toán |
| SAP delivery | Outbound delivery và item; VL03N, document flow | Đã tạo giao hàng, picking, lượng giao, trạng thái PGI | Đã có doanh thu hay người mua đã nhận hàng |
| SAP billing | Invoice, credit memo, cancellation document; VF03, document flow | Chứng từ tính tiền/điều chỉnh được tạo và trạng thái kế toán | Tiền đã vào hoặc đã chuyển trả khách |
| SAP FI-AR | Customer line items, accounting document, clearing document | Dư nợ, khoản ghi Có, khoản mở/đã đối trừ | Khoản ghi Có đã trở thành tiền hoàn về ngân hàng |
| Ngân hàng/PSP/đối tác thu hộ | Payment, settlement, refund transaction, sao kê/biên nhận | Thu hoặc chi tiền thực tế theo đối tượng quản lý | Các dòng hàng và chứng từ SAP đã được cập nhật đúng |

**Khóa truy vết quan trọng:** mã đơn kênh có thể không phải số sales order SAP. Cần lấy từ bản ghi tích hợp hoặc trường tham chiếu được thiết kế (ví dụ customer PO number tại dữ liệu kinh doanh, trường mở rộng, bảng ánh xạ hoặc correlation ID). Không mặc định trường tham chiếu nào cũng lưu đúng mã kênh ở mọi dự án.

Một đơn kênh có thể sinh **nhiều sales order**, một sales order có **nhiều delivery**, một delivery có thể được billing cùng các delivery khác, và một hóa đơn có thể có **nhiều khoản thu/đối trừ**. Vì vậy khóa điều tra tối thiểu là **hệ thống nguồn + mã đơn kênh + mã dòng kênh**, tiếp theo là **SAP system/client + sales order/item + delivery/item + billing/item**. Với FI, dùng **company code + accounting document number + fiscal year** để phân biệt bút toán.

## 3. Quy trình truy vết một yêu cầu khách hàng

### Bước 1 — Chốt thông tin xuất phát ở kênh

Ghi nhận mã đơn, mã từng dòng, mã sản phẩm, số lượng, giá/chiết khấu, thuế và phí, loại tiền, khách hàng/đối tác thanh toán, địa chỉ giao, trạng thái hiển thị và thời điểm phát sinh. Với khiếu nại hủy/trả/hoàn tiền, cần biết **khách yêu cầu thao tác nào, trên dòng nào, với số lượng bao nhiêu, và trước hay sau giao hàng**.

Đồng thời kiểm tra lịch sử sự kiện: đặt đơn, xác nhận, yêu cầu hủy, chấp thuận hủy, giao hàng, xác nhận trả, phát hành refund, kết quả refund. Một sự kiện “refund requested” hoặc “refund initiated” chưa chứng minh “refund settled”. Lưu cả timestamp và múi giờ; sự kiện kênh, ngày chứng từ và **posting date** kế toán có thể nằm ở các ngày khác nhau.

### Bước 2 — Tìm ánh xạ từ kênh sang sales order SAP

Tìm external order ID ở bảng/bản ghi tích hợp được phê duyệt, log message hoặc trường tham chiếu của sales order. Kiểm tra trạng thái chuyển đổi: nhận thành công, bị lỗi, gửi trùng, được xử lý lại hay bị tách thành nhiều đơn. Nếu không có ánh xạ tin cậy, **không ghép theo tên khách, số tiền hoặc ngày gần giống** để kết luận đó là cùng đơn.

Trên sales order, xem header và từng item: sold-to/ship-to, sales organization, công ty liên quan, material, ordered quantity, unit, giá, thuế, delivery/billing block, rejection reason, schedule line và các reference gốc. Đối chiếu với kênh theo **mã dòng**, không chỉ tổng đơn: một đơn có thể còn 1 dòng mở trong khi các dòng khác đã hoàn tất.

**Dấu hiệu cần phân tích:** đơn kênh đã hủy nhưng order SAP vẫn mở; hàng bị credit block; thiếu master data; lịch giao chưa tới; integration tạo hai order cho một request; hoặc người dùng chỉ từ chối một item mà kênh đánh dấu hủy cả đơn.

### Bước 3 — Đọc delivery và sự kiện hàng hóa

Mở document flow từ sales order để tìm các outbound delivery và line tương ứng. Đọc **delivered quantity**, picking/packing nếu có, **Post Goods Issue (PGI)**, thời điểm xuất kho và chứng từ vật tư liên quan. Delivery đã tạo nhưng chưa PGI khác với hàng đã xuất kho; carrier status “đang giao” hoặc POD “đã giao cho người nhận” lại là một lớp bằng chứng khác, thường từ WMS/TMS/đối tác vận chuyển.

Với giao một phần, lập bảng từng dòng: số đặt, số đã PGI, số còn mở, số từ chối/hủy và số đã trả. Nếu một sales order được giao qua hai delivery, phải cộng đúng **số lượng theo line**, tránh nhân đôi khi join document flow.

### Bước 4 — Kiểm tra billing và hiệu lực kế toán

Từ document flow, mở từng billing document để xem loại chứng từ, số lượng, giá trị, điều chỉnh, reference, thời điểm và trạng thái chuyển sang accounting. Phân biệt:

- **Invoice hợp lệ:** chứng từ thu tiền/doanh thu cần đưa vào phép đối chiếu.
- **Billing cancellation:** chứng từ đảo việc billing đã lập sai, có tham chiếu đối ứng; khi hạch toán hợp lệ cần xem tác động đảo bút toán tương ứng.
- **Credit memo:** điều chỉnh giảm khoản phải thu hoặc ghi Có cho khách hàng, thường đi từ yêu cầu giảm tiền/trả hàng theo cấu hình; **chưa tự động chứng minh đã hoàn tiền**.
- **Debit memo/điều chỉnh tăng:** có thể làm tăng công nợ, cần có lý do nghiệp vụ.

Không tính một hóa đơn đã bị hủy như hóa đơn đang có hiệu lực. Đồng thời không bỏ qua billing bị lỗi chuyển sang FI: chứng từ SD có thể tồn tại nhưng kế toán chưa được hạch toán thành công. Quy tắc số invoice, credit memo và cancellation phụ thuộc cấu hình loại chứng từ ở từng hệ thống.

### Bước 5 — Lần sang FI-AR và dòng tiền

Từ billing, mở accounting document (nếu đã tạo); kiểm tra customer account/business partner, company code, fiscal year, currency, posting date, số tiền nợ, tax, reconciliation account và reference. Có thể dùng **FBL5N**, ứng dụng **Manage Customer Line Items** hoặc công cụ FI tương đương tùy hệ thống/quyền.

Với từng open item, tìm chứng từ thu tiền, clearing document và clearing date. **Cleared** có nghĩa khoản mục đã được đối trừ trên sổ FI, có thể do thanh toán, credit memo, bù trừ công nợ hoặc xử lý khác; nó **không đương nhiên** có nghĩa tiền hoàn đã rời ngân hàng. Cần nhìn chứng từ thanh toán ra, trạng thái thực thi tại ngân hàng/PSP và bằng chứng settlement.

Trường hợp thanh toán trực tiếp trên kênh, kênh hoặc PSP có thể thu trước rồi chuyển tiền tổng theo kỳ, trừ phí giao dịch. Nếu trên SAP bên phải thu là **đối tác thu hộ** chứ không phải khách cuối, cần đối chiếu qua tài khoản clearing và báo cáo settlement; không lấy việc khách đã bị trừ tiền để kết luận customer open item trong FI đã cleared.

### Bước 6 — Kết luận có thể kiểm chứng

Trả lời khách theo **chặng đã được xác nhận**, kèm đơn/khoản tiền/số lượng bị ảnh hưởng và bước còn chờ. Ví dụ: “Đã nhận lại 1 sản phẩm và ghi nhận credit memo 1.100.000 VND; lệnh hoàn qua PSP đang chờ xác nhận” chính xác hơn “đã hoàn tiền”. Với điều tra nội bộ, ghi lại tài liệu nguồn, timestamp, chứng từ đối ứng, người/nhóm xử lý tiếp và số tiền còn cần xử lý.

## 4. Xử lý từng nhánh ngoại lệ

Không có một thao tác SAP “cancel order” có thể áp dụng an toàn cho mọi giai đoạn. Phải bắt đầu từ **điểm cuối đã thực hiện trên thực tế**:

| Tình huống | Hướng xử lý nghiệp vụ thường gặp | Bằng chứng cần chốt |
| --- | --- | --- |
| Kênh hủy **trước khi** tạo sales order | Chặn/ghi nhận event ở lớp tích hợp, đối chiếu xác nhận hủy trên kênh | Không còn message tạo đơn chờ xử lý hoặc phát sinh SO về sau |
| SO có nhưng chưa delivery/PGI | Từ chối hoặc điều chỉnh **item/số lượng chưa thực hiện**, xử lý block và lịch giao theo quy trình | Rejection reason, lượng mở, không có PGI không hợp lệ |
| Delivery đã tạo, **chưa PGI** | Phối hợp kho để bỏ picking, sửa/hủy delivery phù hợp, sau đó từ chối phần chưa giao ở SO | Delivery/picking được xử lý, không còn lượng chuẩn bị giao ngoài ý muốn |
| Đã PGI nhưng phát hiện **ghi xuất kho nhầm** | Xác minh điều kiện và thực hiện nghiệp vụ đảo PGI (ví dụ VL09 trong luồng phù hợp), xử lý lại delivery | Chứng từ vật tư đảo và trạng thái logistics nhất quán; có lý do kiểm toán |
| Hàng đã giao thực tế, khách yêu cầu trả | Tạo return order theo reference, return delivery/nhận hàng, kiểm tra và định đoạt chất lượng, sau đó xử lý credit theo chính sách | Lượng nhận trả được xác nhận; credit memo phản ánh đúng số được duyệt |
| Billing đã lập **sai** (đơn giá, pháp nhân, thuế, trùng) | Kiểm tra kỳ kế toán và điều kiện để cancel billing/rebill hoặc chứng từ điều chỉnh phù hợp | Billing gốc, cancellation/replacement, accounting reversal hoặc adjustment |
| Invoice đúng, cần giảm tiền do trả hàng/khuyến mại | Credit memo/adjustment đúng căn cứ; quyết định đối trừ công nợ hay chi trả | Credit memo đã post và liên kết với dòng/nguồn giảm tiền |
| Kênh đã thu tiền, đơn chưa được giao và hủy hợp lệ | Xử lý refund tại PSP/ngân hàng hoặc quy trình chi tiền, hạch toán phần nhận/hoàn tương ứng | Transaction ID, số tiền, trạng thái settled và đối chiếu FI/clearing |
| Credit memo đã post nhưng chưa hoàn tiền | Xác định khoản phải trả/credit balance, tạo hoặc theo dõi thanh toán ra tùy cấu hình | Chứng từ chi tiền + xác nhận ngân hàng/PSP; không chỉ mã credit memo |

**Hai phân biệt cốt lõi:**

1. **Reverse PGI** dành cho tình huống ghi xuất kho cần đảo theo nghiệp vụ phù hợp. Nếu hàng thực sự đã giao rồi khách trả về, phải theo dõi **luồng trả hàng**, tránh dùng đảo PGI để che mất hành trình giao–trả.
2. **Cancel billing** dùng cho hóa đơn/chứng từ billing cần đảo; **return + credit memo** dùng khi giao dịch bán thật sự phát sinh rồi khách trả hàng/được giảm tiền. Không hủy invoice đúng chỉ để làm biến mất dấu vết một giao dịch trả hàng.

Tên loại chứng từ như sales order thường, return order (ví dụ RE), return delivery và credit memo (ví dụ G2) chỉ là **minh họa theo cấu hình SAP SD thường gặp**. Doanh nghiệp có thể dùng loại chứng từ riêng, workflow duyệt, credit memo request, advanced returns management hoặc yêu cầu kiểm tra hàng trả trước khi phát hành credit.

## 5. Đối chiếu số lượng, giá trị và công nợ

### 5.1. Đối chiếu theo đơn vị và dòng hàng

Với mỗi **channel order item ↔ SAP sales order item**, lập một hàng dữ liệu như sau:

| Trường cần đối chiếu | Nguồn thường dùng | Cách kiểm |
| --- | --- | --- |
| Mã đơn/dòng kênh, SKU, UoM | OMS, mapping tích hợp | Mỗi dòng kênh có bao nhiêu dòng SAP; có đổi đơn vị hoặc tách đơn không |
| Ordered quantity | Sales order item/schedule | Đúng số đặt sau các thay đổi được chấp thuận |
| Quantity chưa giao, bị từ chối | Sales order/status/schedule | Không để lượng còn mở bị hiểu thành “đã hủy” |
| Quantity đã PGI | Delivery/item + goods movement | Tổng từng delivery có PGI hợp lệ, tính cả reversal |
| Quantity trả về được nhận | Return order/delivery/GR | Chỉ lượng thực nhận hoặc được xác nhận theo chính sách |
| Billed quantity, amount | Billing item | Không nhân đôi khi nhiều invoice/credit; loại trừ chứng từ bị đảo |
| Customer balance, receipts, refunds | FI-AR + ngân hàng/PSP | Match theo customer/đối tác thu hộ, pháp nhân, currency và reference |

Trong tình huống đơn giản **không có giao bù, thay sản phẩm hay điều chỉnh tăng số lượng**:

- **Số lượng đặt = số lượng đã PGI hợp lệ + số lượng hủy trước PGI + số lượng chưa xử lý.**
- **Số lượng bán ròng = số lượng đã PGI hợp lệ − số lượng trả hàng được chấp thuận**, nếu tất cả thuộc cùng đơn vị tính và cách ghi nhận.

Trong thực tế, phải mở rộng phép đối chiếu cho replacement, free goods, bundle, unit conversion, hủy sau khi pick, hoặc lượng mất mát. Không gán “mất số lượng” cho return nếu chưa có chứng từ return phù hợp.

### 5.2. Đối chiếu giá trị với FI-AR

Khi các khoản cùng **customer account, company code và currency**, và đã cộng đủ chứng từ liên quan, dùng phép kiểm định hướng:

**Dư công nợ cuối = Dư đầu + invoice hợp lệ − credit memo hợp lệ − tiền thu + tiền hoàn cho khách ± điều chỉnh khác.**

Ở đây quy ước **dư dương là khách còn nợ**, **dư âm là khoản ghi Có/chưa hoàn hoặc chưa đối trừ**. Công thức phục vụ kiểm tra dòng giá trị, không thay cho đọc chi tiết bút toán Nợ/Có, tax line, chênh lệch tỷ giá, write-off, khoản trả trước hoặc clearing chéo nhiều invoice. Với thu hộ marketplace/PSP, thực hiện thêm phép đối chiếu **gross amount – phí – khoản giữ lại/điều chỉnh = net settlement** theo hợp đồng và chứng từ thực tế.

Một invoice hợp lệ có thể tạo **Nợ phải thu khách hàng, Có doanh thu và Có thuế đầu ra**; khoản thu tiền được đối trừ vào phải thu. Credit memo trả hàng có thể giảm doanh thu/thuế và ghi Có phải thu. Khi hoàn tiền thực tế, sổ cái ghi nhận dòng chi trả phù hợp để xử lý số dư ghi Có. Ngày ghi sổ, loại tài khoản và bút toán chính xác phụ thuộc thiết kế kế toán và pháp lý của đơn vị.

## 6. Ví dụ xuyên suốt: khách trả một phần sau khi đã thanh toán

**Dữ liệu giả định để luyện tập**, không dùng làm quy tắc thuế thực tế:

- Đơn kênh **WEB-2026-016** có 2 sản phẩm A, giá trước thuế **1.000.000 VND/sản phẩm**; giả sử thuế **10%**, không có phí hoặc chiết khấu. Tổng phải trả: **2.200.000 VND**.
- Mapping xác nhận sales order **50001234**, item **10**, ordered quantity **2**. Outbound delivery **80004567** có PGI **2**; billing invoice **90007890** là **2.200.000 VND** và đã tạo FI accounting document cho đúng pháp nhân.
- Khách đã thanh toán **2.200.000 VND**; FI ghi nhận khoản thu và đối trừ invoice, số dư invoice **0**.
- Sau đó khách gửi yêu cầu trả **1 sản phẩm A**. Return order **60000321**, return delivery **85000021** ghi nhận đã nhận **1** sản phẩm. Sau kiểm tra, doanh nghiệp duyệt credit memo **94000021** với giá trị **1.100.000 VND** gồm thuế.

| Mốc kiểm tra | Bằng chứng nhìn thấy | Điều được phép trả lời |
| --- | --- | --- |
| Sau giao và thanh toán | PGI 2; invoice 2.200.000; receipt và clearing 2.200.000 | “2 sản phẩm đã xuất kho, hóa đơn đã được thanh toán.” |
| Sau khi nhận trả hàng | Return delivery xác nhận 1; chưa thấy credit memo | “Đã nhận lại 1 sản phẩm; xử lý giảm tiền còn chờ.” |
| Sau khi credit memo được hạch toán | Credit memo 1.100.000; khoản ghi Có công nợ 1.100.000 | “Đã ghi nhận khoản hoàn/giảm 1.100.000; chưa xác nhận tiền đã chuyển.” |
| Sau khi payment refund được thực hiện và xác nhận | Chứng từ FI chi ra, transaction tại ngân hàng/PSP khớp 1.100.000 | “Đã chuyển hoàn 1.100.000 VND theo giao dịch được đối chiếu.” |

Tại thời điểm **đã có credit memo nhưng chưa chi tiền**, công nợ theo quy ước ở mục 5 là **−1.100.000 VND** (khách đang có số dư Có), không phải 0. Sau hoàn **1.100.000 VND**, số dư về **0** nếu không có giao dịch khác. Số lượng bán ròng là **1** và doanh thu trước thuế theo ví dụ còn **1.000.000 VND**. Nhân viên chăm sóc khách hàng phải phân biệt mốc **duyệt trả hàng**, **ghi Có công nợ** và **hoàn tiền hoàn tất**.

Nếu yêu cầu của khách là **hủy một sản phẩm chưa xuất kho** thay vì trả sản phẩm đã giao, sẽ không có lý do để tạo return delivery cho sản phẩm đó. Phải kiểm tra phần delivery/PGI thực tế, từ chối lượng chưa thực hiện và xử lý khoản trả trước nếu kênh đã thu tiền.

## 7. Mẫu bảng truy vết và chẩn đoán sai lệch

Khi một khiếu nại liên quan nhiều chứng từ, bảng làm việc nên có **một dòng cho mỗi quan hệ chứng từ/item**, kèm trạng thái và số lượng, rồi tổng hợp theo channel item. Không nối trực tiếp hai bảng có quan hệ 1–n ở cả hai phía và SUM số tiền sau phép join; cách này tạo số tiền nhân bản.

| Channel order/item | SAP SO/item | Delivery/item / PGI | Billing/item | FI reference và clearing | Return/credit/refund | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| WEB-2026-016 / A-1 | 50001234 / 10 | 80004567 / 10; PGI 2 | 90007890 / 10; invoice 2.200.000 | FI invoice, receipt 2.200.000, cleared | Return 60000321; receipt 1; CM 94000021 1.100.000; refund chờ | Đã nhận trả 1; tiền chưa xác nhận hoàn |

Đây là **dòng minh họa**, không phải dữ liệu hệ thống thực. Trong báo cáo thật cần thêm company code/fiscal year, currency, đơn vị tính, posting date, reference ID, loại chứng từ và nguồn timestamp. Mã FI không được suy ra chỉ từ số billing; phải đọc mối liên kết/accounting document thực tế.

| Hiện tượng | Điểm kiểm tra đầu tiên | Những khả năng cần xác minh |
| --- | --- | --- |
| Kênh có đơn, SAP không có SO | Mapping, message/integration log | Chưa xử lý, lỗi master data, message chết, retry chưa thành công |
| Kênh đã hủy, SAP vẫn có lượng mở | Event hủy + SO item/schedule | Hủy chưa đồng bộ, chỉ hủy một dòng, không cập nhật rejection |
| SO có nhưng không có PGI | Delivery, block, warehouse status | Chưa tạo giao, picking chưa xong, credit/delivery block |
| Có PGI nhưng thiếu billing | Document flow, billing due list, lỗi billing | Chưa đến kỳ, bị block, dữ liệu định giá/thuế thiếu |
| Có billing nhưng FI-AR không thấy invoice | Trạng thái accounting của billing | Lỗi chuyển FI, posting bị chặn, chọn sai company code/year |
| Kênh báo thanh toán, FI còn open item | PSP settlement, FI customer/clearing account | Chưa settle, chưa phân bổ tiền, posting vào đối tác thu hộ, sai reference |
| Kho xác nhận đã nhận trả, chưa có credit | Return order, inspection, credit approval | Chưa hoàn tất kiểm tra, workflow chưa duyệt, billing credit chưa post |
| Credit memo đã có, khách nói chưa nhận tiền | FI outgoing payment, bank/PSP refund ID | Chưa tạo chi tiền, lệnh chờ xử lý, bị từ chối, settlement chưa hoàn tất |
| Có hai invoice cho một đơn | Document flow, cancellation và reference | Giao nhiều đợt hợp lệ, hóa đơn trùng, hủy rồi lập lại, join trùng item |

Ở môi trường SAP SD truyền thống, các bảng thường được dùng để **đối chiếu kỹ thuật bởi người có quyền** gồm VBAK/VBAP (sales order), VBKD (dữ liệu kinh doanh/PO reference), VBFA (document flow), LIKP/LIPS (delivery), VBRK/VBRP (billing) và BKPF/BSEG hoặc ACDOCA cùng công cụ customer line-item ở FI. Đây là gợi ý định hướng; **cấu trúc dữ liệu, nơi lưu status và cách truy xuất có thể khác giữa ECC, S/4HANA và mô hình tích hợp**. Khi làm báo cáo, ưu tiên ứng dụng, CDS/API hoặc interface đã được dự án phê duyệt; kiểm tra hướng quan hệ previous/subsequent document và item trước khi tổng hợp.

## 8. Quy tắc xác nhận trạng thái để không trả lời sai khách hàng

| Câu cần xác nhận | Bằng chứng tối thiểu |
| --- | --- |
| “Đã hủy phần chưa giao” | Hủy/rejection hoặc điều chỉnh hợp lệ ở dòng SO, không còn delivery/PGI đang thực hiện cho lượng đó |
| “Hàng đã xuất kho” | PGI hợp lệ với quantity, không bị đảo tương ứng |
| “Khách đã nhận hàng” | Proof of delivery hoặc xác nhận giao từ hệ thống logistics có thẩm quyền |
| “Đã nhận trả hàng” | Return receipt/goods movement hoặc bằng chứng trả hàng được chính sách chấp nhận |
| “Đã giảm hóa đơn/công nợ” | Credit memo/điều chỉnh có hiệu lực và accounting được hạch toán đúng |
| “Hóa đơn đã thanh toán” | FI clearing hợp lệ, hoặc trạng thái xác nhận thu tiền khác được quy định rõ khi FI đang chờ đồng bộ |
| “Đã hoàn tiền” | Chứng từ chi tiền và trạng thái xác nhận thành công của ngân hàng/PSP, số tiền và transaction ID khớp |

Trước khi chốt kết quả, kiểm tra thêm:

- **Khóa quan hệ:** mapping chính thức, không khớp mơ hồ; kiểm tra split order, partial delivery, consolidated billing và retry sinh trùng.
- **Phạm vi đối chiếu:** cùng pháp nhân, customer/đối tác thu hộ, loại tiền, đơn vị tính, gross/net và kỳ chốt; không cộng chéo công nợ của pháp nhân khác.
- **Hiệu lực chứng từ:** loại bỏ/đối ứng billing cancellation, PGI reversal, credit memo cancellation và payment reversal; không tự xóa dấu vết gốc.
- **Tính thời điểm:** ghi cả channel event time, PGI time, billing date, posting/clearing date và bank settlement time; xét giao dịch đến muộn.
- **Quyền và bảo mật:** chỉ truy cập dữ liệu theo vai trò, che thông tin tài khoản/người nhận khi chia sẻ hồ sơ khiếu nại; không sửa trạng thái trực tiếp để làm đẹp báo cáo.
- **Quản trị ngoại lệ:** lưu evidence, sai lệch, owner, hành động khắc phục và thời điểm kiểm lại; phân biệt lỗi tích hợp, giao nhận, billing và FI.

## 9. Tình huống tự kiểm tra

Một đơn kênh đặt **3** sản phẩm B, mỗi sản phẩm **1.000.000 VND trước thuế** (thuế giả định **10%**, không phí). SAP đã PGI và lập invoice cho **2** sản phẩm, tổng **2.200.000 VND**, và đã ghi nhận thanh toán đủ. Khách yêu cầu **hủy sản phẩm thứ ba chưa giao** và **trả 1 sản phẩm trong 2 sản phẩm đã nhận**. Sau khi kho xác nhận nhận lại hàng, credit memo **1.100.000 VND** đã được hạch toán nhưng ngân hàng chưa có giao dịch refund.

Hãy tự trả lời: (a) lượng nào dùng rejection/hủy phần chưa thực hiện, lượng nào dùng luồng return; (b) lượng bán ròng; (c) khoản cần hoàn; (d) có thể nói “đã hoàn tiền” chưa; (e) trước khi chi tiền, dư công nợ theo quy ước mục 5 là bao nhiêu?

**Đáp án tự đối chiếu:** (a) 1 sản phẩm chưa PGI được hủy ở dòng/số lượng còn mở, 1 sản phẩm đã giao đi theo return; (b) số bán ròng = 2 đã PGI − 1 trả = **1**; (c) cần hoàn **1.100.000 VND** nếu đã duyệt đầy đủ; (d) **chưa**, vì mới có credit memo; (e) nếu không có khoản khác, **−1.100.000 VND**. Để khép hồ sơ, cần thêm chứng từ chi tiền và xác nhận PSP/ngân hàng, đồng thời kiểm tra lượng mở của đơn đã được xử lý.

**Kết quả mong đợi trong công việc:** từ một mã đơn kênh, lập được cây chứng từ có liên kết theo item, tính đúng lượng giao–hủy–trả và invoice–credit–thu–hoàn, sau đó nêu chính xác giao dịch nào đã xong, giao dịch nào còn chờ và bằng chứng nào chứng minh kết luận đó.
