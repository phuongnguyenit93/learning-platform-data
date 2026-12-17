# Đối chiếu chi phí kiểm tra, làm lại và trả hàng với chứng từ vật tư liên quan

## 1. Mục tiêu và phạm vi

Trong **SAP Quality Management (QM)**, việc phát hiện một lô vật tư không đạt chất lượng mới là bước đầu. Người làm **SAP_FUNCTIONAL** cần kiểm chứng được **vật tư nào bị ảnh hưởng, số lượng đã thực sự xử lý, chi phí phát sinh ở đâu và các chứng từ MM, PP, SD, FI/CO đã phản ánh kết quả như thế nào**. Nếu chỉ nhìn inspection lot hoặc quality notification, doanh nghiệp rất dễ báo cáo thiếu chi phí sửa lỗi, hủy hàng hoặc đếm hai lần cùng một giao dịch.

Bài học thuộc nhóm **Quản lý chất lượng SAP QM**, vận dụng nghiệp vụ cấu hình và đối chiếu dữ liệu chủ, chứng từ, bút toán liên phân hệ cho ba nhóm:

1. **Chi phí kiểm tra (inspection):** nhân công và máy kiểm định, tiêu hao mẫu thử, chi phí thử nghiệm bên ngoài.
2. **Chi phí làm lại (rework):** vật tư bổ sung, công sửa lỗi, tái kiểm, xử lý chênh lệch trên lệnh sản xuất/làm lại.
3. **Trả hàng (returns):** trả lại nhà cung cấp hoặc nhận hàng khách trả, hủy/tái nhập hàng, vận chuyển và credit memo liên quan.

Phải phân biệt ba lớp dữ liệu:

- **Sự kiện chất lượng:** inspection lot, kết quả, lỗi, quyết định sử dụng (*usage decision*, UD), nhiệm vụ khắc phục.
- **Dòng vật tư:** nhập, xuất, chuyển loại tồn, tiêu hao mẫu, làm lại, hủy và trả hàng; có thể tạo chứng từ vật tư mà không tạo bút toán giá trị.
- **Giá trị và chi phí:** bút toán FI, CO actual cost, settlement, thay đổi định giá hàng tồn, công nợ và doanh thu.

**Không phải mọi thao tác QM đều tạo FI document.** Ghi kết quả kiểm tra, ghi UD hoặc chuyển giữa hai trạng thái tồn trong cùng phạm vi định giá có thể không làm thay đổi giá trị kế toán. Ngược lại, xuất hủy vật tư có định giá thường làm giảm tồn kho và có bút toán đối ứng. Khi xác minh, phải dựa trên thực tế **movement type, stock type, material valuation và account determination**.

Sau bài học, người học có thể nối **inspection lot → UD → material document → FI/CO document → kết quả xử lý**, cân đối số lượng và giá trị, tách phát sinh chi phí khỏi điều chuyển nội bộ, phân tích sai lệch và thiết kế UAT.

> **Giả định kỹ thuật:** Ví dụ dựa trên các nguyên tắc QM/MM/PP/SD/FI/CO phổ biến. Tên ứng dụng, mã movement type, tài khoản G/L, khả năng kiểm tra/stock posting và cách quản lý chi phí phụ thuộc phiên bản SAP ECC/S/4HANA và cấu hình doanh nghiệp. Không coi tên giao dịch hoặc sơ đồ định khoản minh họa là quy tắc chung.

## 2. Đối tượng dữ liệu và bằng chứng cần thu thập

| Đối tượng | Vai trò trong quy trình | Trường/quan hệ quan trọng |
| --- | --- | --- |
| **Material master** | Dữ liệu chủ vật tư và quy tắc QM/định giá | Material, plant, UoM, batch/serial, inspection type, valuation class, price control |
| **Inspection lot** | Hồ sơ kiểm tra của một tập vật tư | Lot number, material, plant, quantity, inspection type, nguồn phát sinh lot |
| **Inspection results và defects** | Kết quả đo và ghi nhận không phù hợp | Characteristic, sample, lỗi, số lượng bị ảnh hưởng, thời điểm, người ghi |
| **Usage decision (UD)** | Quyết định chấp nhận/từ chối hoặc hướng xử lý | UD code, người duyệt, thời điểm, phân bổ/stock posting nếu có |
| **Quality notification** | Theo dõi lỗi, nguyên nhân và hành động khắc phục | Notification ID, lỗi, item, task, reference material/order/delivery |
| **Material document** | Bằng chứng vật tư đã thực sự di chuyển | Số chứng từ/năm/item, movement type, quantity, UoM, stock type, plant, batch |
| **Purchase order / goods receipt** | Chứng từ gốc cho vật tư mua | PO item, GR item, supplier, giá mua/giá trị khi nhập |
| **Production/rework order** | Căn cứ sửa lỗi, sử dụng vật tư, xác nhận thời gian | Order ID, operation, component GI, confirmation, GR, settlement |
| **Sales/returns documents** | Giao hàng bán và nhận lại từ khách | Sales/delivery/billing item, returns order, returns delivery, stock type |
| **FI document** | Hạch toán kho, công nợ, doanh thu, khoản chi | Company code, fiscal year, accounting document/item, G/L, currency, debit/credit |
| **CO posting / cost object** | Quy tập chi phí thực tế và phân bổ | Cost center, activity type, order, cost element, posting period, settlement receiver |

**Inspection lot không mặc định là nơi tập hợp chi phí CO.** Nhân công kiểm định có thể nằm ở cost center QM, nhân công làm lại tại production/rework order, dịch vụ thuê ngoài nằm ở invoice/chi phí đơn hàng, còn hàng hủy đi qua goods movement. Phải xác định khóa nối chi phí với lot hoặc notification theo thiết kế dữ liệu; không suy rằng chỉ cần mã inspection lot là sẽ truy được mọi actual cost.

Trong một số hệ thống S/4HANA, có thể đối chiếu chứng từ vật tư qua dữ liệu/ứng dụng liên quan **MATDOC** và các bút toán kế toán qua **ACDOCA**. Tuy nhiên, cần dùng **document flow và khóa item thực tế**; số material document không đồng nghĩa số accounting document.

## 3. Luồng chứng từ giữa QM và các phân hệ

```mermaid
flowchart TD
    A["Nguồn hàng: PO/GR, production order, customer return"] --> B["Inspection lot / kiểm tra"]
    B --> C["Results, defects, notification"]
    C --> D{"Usage decision / xử lý"}
    D -->|Đạt| E["Stock posting sang tồn phù hợp"]
    D -->|Làm lại| F["Rework / production order"]
    D -->|Hủy| G["Scrap goods movement"]
    D -->|Trả NCC| H["Vendor return delivery / GI"]
    D -->|Khách trả| I["Returns receipt, tái kiểm, xử lý"]
    F --> J["GI + confirmation + reinspection"]
    J --> K["CO actual cost / settlement"]
    G --> L["Material document + FI nếu có định giá"]
    H --> M["Vendor credit memo / FI-AP nếu áp dụng"]
    I --> N["Customer credit memo / FI-AR nếu duyệt"]
    E --> O["Cân đối stock type và quantity"]
    K --> P["Đối chiếu chi phí chất lượng"]
    L --> P
    M --> P
    N --> P
    O --> P
```

Đây là **sơ đồ quan hệ nghiệp vụ**, không phải mọi nhánh đều được thực hiện trên một inspection lot. Một lot có thể chia thành lượng đạt, lượng phải làm lại, lượng lấy mẫu phá hủy, lượng hủy và lượng trả. Nếu cùng một sản phẩm đi qua nhiều bước sửa và tái kiểm, phải ghi được **các trạng thái theo thời gian**, đồng thời chỉ tính **một đơn vị vật tư ở trạng thái cuối**.

### 3.1. Kiểm tra đầu vào từ nhà cung cấp

Tuyến kiểm soát điển hình:

`PO item → goods receipt → inspection lot → result recording → usage decision → stock posting/rework/scrap/vendor return → material document → FI/CO/AP`.

Nếu material được bật kiểm tra tại goods receipt (ví dụ inspection type thường gặp **01**), hệ thống có thể tạo inspection lot khi nhập hàng. Tuy nhiên **GR đã post ≠ đã UD** và **UD đã lưu ≠ đã có mọi stock posting**. Để xác nhận hàng không đạt đã thực sự hủy/trả, bắt buộc truy material document và trạng thái tồn sau xử lý.

### 3.2. Kiểm tra trong hoặc sau sản xuất

Tùy cấu hình, các inspection type thường gặp cho sản xuất là **03** (kiểm tra trong sản xuất) hoặc **04** (kiểm tra tại goods receipt từ sản xuất). Đường truy vết có thể là:

`Production order → component GI → operation/inspection → rework → confirmation → goods receipt → settlement`.

Nếu rework nằm trong **order sản xuất gốc**, phải tách phần thời gian/vật tư tăng thêm do lỗi khỏi chi phí sản xuất bình thường. Nếu rework dùng **order riêng**, phải lưu quan hệ với order, batch/serial hoặc notification gốc; không mặc định tạo order riêng luôn là lựa chọn tiêu chuẩn bắt buộc.

### 3.3. Trả hàng mua và hàng bán

**Vendor return:** theo PO/GR, hàng thực xuất trả và vendor credit memo hoặc FI-AP. **Customer return:** theo delivery/billing bán gốc, hàng thực nhận và customer credit memo hoặc FI-AR. Hai luồng có vai trò công nợ khác nhau. **Credit memo là chứng từ thương mại/kế toán; không tự chứng minh đã có goods receipt hoặc goods issue.**

## 4. Đối chiếu chi phí kiểm tra

| Loại chi phí | Bằng chứng nghiệp vụ | Nguồn chi phí thực tế | Điều cần tránh |
| --- | --- | --- | --- |
| Nhân công kiểm định | Timesheet/confirmation, kết quả kiểm, người thực hiện | Actual activity allocation hoặc chứng từ CO/cost center | Giờ ghi trong inspection result không tự là actual cost |
| Thời gian máy/phòng lab | Machine time, activity type, operation | CO posting hoặc phương pháp phân bổ được duyệt | Cộng cả chi phí nguồn và phân bổ như hai chi phí độc lập |
| Mẫu thử bị phá hủy | Sampling record + GI/consumption thực tế | Material document, giá trị xuất tồn và FI/CO nếu áp dụng | Coi mọi mẫu đã lấy là mẫu bị tiêu hao |
| Dịch vụ kiểm nghiệm bên ngoài | PO/service entry, invoice, liên kết lot/order | Supplier invoice/AP, cost center/order | Đếm cả PO cam kết và invoice actual thành hai khoản chi |
| Dụng cụ/vật tư tiêu hao | Goods issue, invoice, chi phí cost center | GI có giá trị hoặc AP/CO | Nhầm vật tư đem kiểm với vật tư dùng để kiểm |
| Tái kiểm sau làm lại | Inspection result mới, confirmation | Cost center/rework order theo cấu hình | Bỏ sót chi phí tái kiểm hoặc đếm trùng lần đầu |

Phân biệt **planned cost** với **actual cost**. Chẳng hạn, 3 giờ kiểm định × đơn giá dự toán chỉ là chi phí ước tính nếu chưa có bút toán CO thực tế hoặc quy tắc phân bổ đã được chấp thuận. Báo cáo nên có cột *planned*, *actual*, *variance* và *nguồn chứng từ* riêng.

Đối với **mẫu phá hủy**, phải xác định mẫu được rút từ loại tồn nào và có ghi giảm lượng thực tế không. Việc kiểm tra không phá hủy có thể không phát sinh material GI; nếu báo cáo cứ nhân số lượng mẫu với đơn giá vật tư thì sẽ làm tăng giả chi phí kiểm tra.

## 5. Làm lại: số lượng không tăng, nguồn lực có thể tăng

**Rework** biến một đơn vị hàng không đạt thành hàng có thể được chấp nhận sau xử lý. Đơn vị hàng đã làm lại **vẫn là hàng ban đầu**. Vì vậy, việc chuyển vào rework và sau đó trở lại tồn sử dụng được phải được theo dõi theo luồng vật tư, không cộng hai lần lượng thành phẩm.

| Phát sinh | Chứng từ cần đối chiếu | Điểm kiểm soát |
| --- | --- | --- |
| Vật tư bổ sung | Material goods issue tới production/rework order | Material, batch, quantity, valuation, order nhận chi phí, reversal |
| Nhân công/giờ máy sửa lỗi | Operation confirmation, actual activity allocation | Số giờ, activity rate, cost object, trạng thái xác nhận |
| Thuê ngoài làm lại | PO dịch vụ/gia công, service entry/GR, supplier invoice | Actual cost, tham chiếu order/lỗi, kỳ ghi nhận |
| Kiểm tra lại | Result record, inspection lot/characteristic, sampling | Phân biệt tái kiểm với kiểm tra ban đầu |
| Hàng làm lại thất bại | Giấy chấp thuận scrap, material document và FI | Giá trị ghi sổ thực, không tự lấy giá bán |
| Settlement | CO posting và receiver | Chi phí có thể được chuyển sang tồn kho, order khác, variance hoặc expense |

Một công thức quản trị, với số liệu **không chồng lấn**:

`Rework cost tăng thêm = Vật tư bổ sung thực xuất + Nhân công/giờ máy thực tế + Dịch vụ ngoài + Chi phí tái kiểm và các phát sinh khác quy thuộc`.

**Không cộng giá trị sổ sách ban đầu của sản phẩm đang làm lại như chi phí mới**. Khi chi phí rework được settlement vào tồn kho hoặc chuyển sang một đối tượng chi phí khác, không cộng **cùng giá trị trước và sau settlement** thành hai lần phát sinh. Cần kiểm tra chi phí được vốn hóa, đang nằm ở order hay đã ghi nhận vào P&L để giải thích chênh lệch FI/CO.

**Cân đối trạng thái làm lại:** lượng được phân loại cần rework phải truy được lượng đã rework đạt, lượng rework không đạt đã xử lý và lượng còn mở. Nếu một serial phải làm lại hai lần, lượng ở trạng thái cuối vẫn là **1**, còn chi phí của cả hai lần có thể phải tính đủ.

## 6. Trả hàng: phân biệt xuất/nhập vật tư với credit memo

### 6.1. Trả vật tư cho nhà cung cấp

Một số quy trình sử dụng movement type liên quan **return to vendor** như 122 hoặc 161; mã và chuỗi xử lý chính xác phụ thuộc cấu hình. Cần nối:

1. **PO/GR gốc, material/batch, inspection lot/notification** ghi nhận lỗi.
2. **Return goods movement/return delivery**, đúng lượng đã thực xuất trả.
3. **Supplier invoice và vendor credit memo**, trạng thái công nợ FI-AP.
4. Giá trị kho giảm, giá mua và phần price difference/Material Ledger nếu phát sinh.

**Vendor credit memo** là bước điều chỉnh mua hàng/công nợ, không mặc định là chi phí chất lượng mới. Không cộng giá trị vật tư xuất trả 400.000 VND với vendor credit memo 400.000 VND thành 800.000 VND “tổn thất” khi chúng phản ánh hai phía của một giao dịch hoàn trả.

### 6.2. Nhận hàng khách trả

Đường chứng từ thường là:

`Sales order/delivery/billing → returns order → returns delivery/receipt → QM inspection/decision → credit memo nếu duyệt → FI-AR`.

**Goods receipt hàng khách trả chưa chắc tạo tăng tồn có định giá.** Hàng có thể được ghi vào **returns blocked stock không định giá** hoặc một khu vực/loại tồn khác. Vì vậy, kiểm tra **stock type và FI document thực tế** trước khi nói đã nhập tài sản 480.000 VND. Sau khi kiểm tra, hàng có thể được chuyển sang tồn khả dụng, rework, scrap hoặc xử lý khác theo quy trình.

| Sự kiện | Cần bằng chứng | Không thể suy ra |
| --- | --- | --- |
| Khách yêu cầu trả | Returns order, billing reference | Đã nhập kho, đã ghi có |
| Kho nhận hàng | Material document, quantity, batch/serial, stock type | Đã ghi tăng tồn giá trị |
| QM đánh giá | Result/UD hoặc kết quả kiểm tra phù hợp | Hàng đã đủ điều kiện bán lại |
| Chấp thuận ghi có | Billing credit memo, FI-AR | Đã chuyển tiền hoàn cho khách |
| Tái nhập khả dụng | Stock posting và valuation nếu áp dụng | Không có chi phí kiểm tra/sửa chữa |
| Hủy sau trả | GI scrap và FI nếu thuộc movement định giá | Giá trị scrap bằng giá bán cho khách |

**Giá trị credit memo khách** phản ánh giảm doanh thu/công nợ; **giá trị vật tư hủy** phản ánh mất tồn kho/chi phí liên quan; **phí vận chuyển, tái kiểm và rework** là nguồn lực có thể phải chi thêm. Phải giữ các chỉ tiêu riêng, sau đó mới xây dựng KPI tổn thất theo định nghĩa đã được thống nhất.

## 7. Ma trận đối chiếu chứng từ vật tư, FI và CO

| Nghiệp vụ QM | Chứng từ nguồn | Material document | FI/CO cần đối chiếu | Kiểm soát |
| --- | --- | --- | --- | --- |
| Nhập hàng để kiểm | PO hoặc production order + inspection lot | GR có material/year/item | FI stock/AP hoặc đối ứng nếu có định giá | Lượng GR, giá trị, stock type, kỳ |
| Ghi result/UD | Inspection result, UD | Có thể không tạo goods movement | Có thể **không** có FI | Không ép quan hệ 1 UD = 1 FI |
| Chuyển hàng đạt | UD/stock posting | Transfer posting nếu được dùng | Có thể không thay đổi giá trị | Lượng từ quality sang unrestricted đúng |
| Mẫu thử phá hủy | Lot + sampling record | GI/consumption nếu đã tiêu hao | FI/CO theo cách ghi nhận | Số lượng mẫu thực tiêu hao |
| Hủy hàng lỗi | Notification/UD + phê duyệt | GI scrap từ đúng stock type | Giảm stock có định giá; expense/CO theo account determination | Giá trị ghi sổ, lượng scrap |
| Làm lại | Rework/production order | GI vật tư và GR nếu áp dụng | CO actual, activity, settlement | Chi phí phát sinh thêm, trạng thái thành phẩm |
| Trả NCC | PO/GR/notification | Return GI/delivery | FI-AP/vendor credit memo, price diff | Không trộn giá trị return và credit memo |
| Khách trả | Delivery/billing + returns order | Return receipt, transfer/scrap | FI-AR credit memo, FI stock nếu có định giá | Đúng chứng từ bán gốc và stock type |
| Đảo/hủy nghiệp vụ | Original + reversal reference | Material reversal nếu áp dụng | FI reversal/reposting và CO adjustment | Tính lượng/giá trị **ròng**, không đếm trùng |

### Khóa liên kết an toàn

Không nối chỉ theo **material + ngày**: một vật tư có thể được nhập, kiểm, trả nhiều lần trong cùng ngày. Khi trích dữ liệu nên lưu:

- **Material + plant + storage location + batch/serial** nếu có.
- **Inspection lot** và nguồn gốc: PO/GR, production order, sales/returns delivery.
- **Material document number + year + item**, movement type, posting date và document reference.
- **FI accounting document + company code + fiscal year + item**, G/L, debit/credit, amount/currency.
- **Cost object (cost center/order)**, activity posting, original/settlement receiver, fiscal period.
- **Document reversal** và tham chiếu đến bản gốc, để lập báo cáo net.

Một inspection lot có thể liên kết nhiều material documents; một order có nhiều CO lines; một material document có nhiều FI lines. Khi join bảng **một-nhiều hoặc nhiều-nhiều**, phải chuẩn hóa đúng cấp dữ liệu và không lặp lại lượng/giá trị ở các dòng con.

## 8. Quy trình đối chiếu sáu bước cho SAP Functional

**Bước 1 — Chốt phạm vi.** Xác định plant, company code, posting period, material/batch/serial, inspection lot, notification, order và loại lỗi. Ghi cả document date lẫn posting date để xử lý khác kỳ.

**Bước 2 — Cân đối số lượng.** Phân loại lượng ở **trạng thái cuối**: đạt, đạt sau rework, mẫu thực tiêu hao, scrap, trả nhà cung cấp, còn chờ. Loại các bước chuyển trạng thái trung gian khỏi tổng; xử lý UoM, batch split và reversal.

**Bước 3 — Đối chiếu movement thực tế.** Kiểm tra material document/item, movement type, stock type trước/sau, ngày post, người post và tài liệu nguồn. Ví dụ UD dự kiến hủy 3 cái nhưng không có GI scrap hợp lệ là một chênh lệch nghiệp vụ cần điều tra.

**Bước 4 — Đối chiếu định giá/FI.** Với từng movement có định giá, kiểm tra accounting document, valuation class, standard/moving-average price, chênh lệch giá, currency và tax khi liên quan. Nếu thiếu FI, xác minh movement có tạo FI theo thiết kế hay không trước khi kết luận lỗi.

**Bước 5 — Đối chiếu CO actual và settlement.** Thu thập activity allocation, vật tư dùng thêm, phí ngoài, order actual cost, settlement và receiver. Báo cáo theo **phát sinh kinh tế gốc**, không cộng đồng thời một khoản ở sender và receiver.

**Bước 6 — Chốt kết quả.** So stock sau xử lý, kết quả reinspection, goods return, vendor/customer credit memo và nghĩa vụ còn mở. Gắn nguyên nhân, người phụ trách, thời hạn xử lý cho từng chênh lệch.

### Quy tắc định lượng

Với nhóm trạng thái không chồng lấn, một cân đối minh họa:

`Lượng đã nhận = Lượng đạt trực tiếp + Lượng đạt sau làm lại + Lượng mẫu phá hủy + Lượng hủy + Lượng trả NCC + Lượng còn chờ`.

Với **customer return**, cần một phương trình riêng dựa trên hàng **thực nhận**, rồi phân loại hàng tái nhập, cần sửa, hủy hoặc còn blocked; không cộng các bước trung gian như hai lượng vật tư khác nhau.

Về chi phí, có thể lập KPI theo định nghĩa:

`Chi phí chất lượng trực tiếp = Actual kiểm tra + Rework tăng thêm + Tổn thất hàng hủy ròng + Phí xử lý trả hàng không được hoàn`.

**Không tự cộng** vào chỉ tiêu này toàn bộ doanh thu bị ghi có, giá trị nhập/xuất kho trung gian, giá trị nguyên sản phẩm trước rework, hoặc settlement/CO allocation đã được tính ở nơi khác. Nếu có Material Ledger hoặc actual costing cuối kỳ, cần xác định báo cáo dùng giá tại ngày posting hay giá sau điều chỉnh kỳ.

## 9. Ví dụ A — Kiểm tra đầu vào, làm lại và hủy

**Dữ liệu giả lập:** ngày **10/11/2026**, plant `P100` nhập **100 cái** `MAT-VALVE-A` theo `PO-4500101/10`. Giá trị ghi sổ minh họa lúc nhập **200.000 VND/cái**, chưa xét thuế và chênh lệch giá cuối kỳ. Inspection lot `IL-100901` ghi các nhóm kết quả cuối:

| Trạng thái cuối | Lượng | Bằng chứng cần có |
| --- | ---: | --- |
| Đạt lần đầu và được đưa vào tồn sử dụng | **90 cái** | Result, UD, stock posting |
| Lỗi, được làm lại và kiểm tra lại đạt | **5 cái** | Notification, rework order, GI/confirmation, reinspection |
| Mẫu bị phá hủy khi kiểm tra | **2 cái** | Sampling và GI/consumption thực tế |
| Không thể phục hồi, hủy | **3 cái** | Quyết định scrap, material document và FI nếu định giá |
| Còn chờ xử lý | **0 cái** | Stock overview và trạng thái lot |

Giả định đã có chứng từ **actual** cho chi phí:

- Nhân công kiểm định: **4 giờ × 120.000 = 480.000 VND**, qua activity allocation được phê duyệt.
- Vật tư bổ sung để sửa 5 cái: **5 × 20.000 = 100.000 VND**, có goods issue thực tế.
- Nhân công làm lại: **5 giờ × 100.000 = 500.000 VND**, actual confirmation/activity allocation.
- Không có phí kiểm nghiệm thuê ngoài, vận chuyển, thu hồi phế liệu và điều chỉnh giá khác.

### 9.1. Đối chiếu số lượng

`100 = 90 đạt trực tiếp + 5 đạt sau rework + 2 mẫu phá hủy + 3 scrap`.

Vì **5 cái rework là hàng gốc được sửa**, tồn cuối có thể sử dụng là **95 cái**, không phải 100 hay 105 cái. Hai mẫu phá hủy và ba cái scrap làm giảm tổng tồn thực tế của lô **5 cái**. Nếu báo cáo cộng thêm 5 cái nhận từ rework nhưng không loại bước chuyển trung gian, báo cáo đã đếm trùng.

### 9.2. Đối chiếu giá trị vật tư ban đầu

| Chỉ tiêu | Phép tính | Kết quả |
| --- | --- | ---: |
| Giá trị ban đầu của 100 cái | 100 × 200.000 | **20.000.000 VND** |
| Giá trị 2 mẫu phá hủy | 2 × 200.000 | **400.000 VND** |
| Giá trị 3 cái scrap | 3 × 200.000 | **600.000 VND** |
| Giá trị gốc còn lại của 95 cái | 95 × 200.000 | **19.000.000 VND** |
| Kiểm tra cân đối giá trị gốc | 19.000.000 + 400.000 + 600.000 | **20.000.000 VND** |

Con số **19.000.000 VND** chỉ là phần **giá trị gốc** của hàng còn lại. Nếu 600.000 VND rework được settlement và vốn hóa vào tồn kho, giá trị tồn sau đó có thể khác; cần kiểm tra posting thực tế thay vì buộc sổ cái đúng 19.000.000 VND.

### 9.3. Đối chiếu chi phí trực tiếp theo góc nhìn quản trị

| Khoản | Phép tính | Giá trị |
| --- | --- | ---: |
| Nhân công kiểm định | 4 × 120.000 | **480.000 VND** |
| Mẫu thử phá hủy | 2 × 200.000 | **400.000 VND** |
| Vật tư bổ sung rework | 5 × 20.000 | **100.000 VND** |
| Nhân công rework | 5 × 100.000 | **500.000 VND** |
| Giá trị vật tư scrap | 3 × 200.000 | **600.000 VND** |
| **Tổng chi phí/tổn thất chất lượng trực tiếp** | 480.000 + 400.000 + 100.000 + 500.000 + 600.000 | **2.080.000 VND** |

**2.080.000 VND là chỉ tiêu quản trị theo giả định nguồn chi phí**, không có nghĩa toàn bộ là chi phí P&L trong cùng kỳ. Rework cost có thể ở order rồi vốn hóa hoặc settlement, trong khi activity allocation có thể là bút toán điều chuyển CO từ cost center nguồn. Khi lấy KPI, tránh tính chi phí lương tại cost center lần nữa nếu đã đưa cùng phần chi phí vào giá hoạt động được phân bổ.

Chứng từ giả lập để lập biên bản kiểm thử gồm: `GR-500101`, `IL-100901`, `QN-300015`, `RW-700020`, các item GI mẫu, GI scrap, GI vật tư bổ sung, xác nhận công, stock posting UD, FI accounting documents và CO allocations tương ứng. Chúng là **mã giả lập**, không phải movement type hoặc transaction code SAP.

## 10. Ví dụ B — Khách trả hàng, kiểm tra rồi hủy

**Ca độc lập; không cộng với ví dụ A.** Giả sử khách `BP-C200` đã mua **10 cái** `FIN-P200` với giá bán **400.000 VND/cái** trước thuế; giá vốn/giá trị tồn gốc minh họa **240.000 VND/cái**. Khách trả **2 cái** do lỗi kỹ thuật. Kho nhận đủ 2 cái, QM xác nhận không thể phục hồi; doanh nghiệp chấp thuận credit memo. Có phí vận tải hàng trả thực tế **40.000 VND**. Bỏ qua thuế để tập trung vào mối quan hệ chứng từ.

| Sự kiện | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Customer credit memo | 2 × 400.000 = **800.000 VND** | Giảm doanh thu/công nợ FI-AR, không phải goods movement |
| Receipt hàng khách trả | **2 cái** | Đối chiếu returns delivery, stock type, tình trạng định giá |
| Giá trị gốc hai cái nếu được ghi vào tồn có định giá | 2 × 240.000 = **480.000 VND** | Cơ sở minh họa, phải kiểm tra actual valuation |
| Scrap hai cái nếu đã nằm trong tồn định giá theo giá đó | **480.000 VND** | Giảm giá trị kho và ghi nhận tổn thất theo bút toán thực tế |
| Phí vận chuyển hàng trả | **40.000 VND** | Chi phí xử lý bổ sung đã có chứng từ |

Nếu hàng nhận vào **tồn có định giá**, có thể có bút toán tăng tồn và điều chỉnh COGS/đối ứng; sau đó scrap làm giảm tồn. **Không cộng 480.000 VND lúc nhập với 480.000 VND lúc hủy thành tổn thất 960.000 VND.** Nếu hàng ở **returns blocked stock không định giá**, vẫn có chứng từ nhận số lượng nhưng FI stock value có thể chưa phát sinh. Bước chuyển tồn/định giá và hủy sau đó mới là nguồn để xác định khoản ghi sổ.

Khi báo cáo, giữ riêng **800.000 VND doanh thu/công nợ điều chỉnh**, **480.000 VND giá trị hủy giả định** và **40.000 VND phí xử lý**. Muốn tính lãi/lỗ ròng liên quan hàng trả, còn phải truy giao dịch bán và **COGS gốc/đảo giá vốn**. Phép cộng `800.000 + 480.000 + 40.000` không phải công thức chi phí QM.

## 11. Ví dụ C — Trả một phần nguyên liệu cho nhà cung cấp

**Ca độc lập với A và B.** PO có **10 cái** nguyên liệu giá ghi sổ giả lập **200.000 VND/cái**, trong đó 2 cái bị QM xác định không đạt và xuất trả nhà cung cấp. Vendor xác nhận credit memo **400.000 VND** trước thuế; bỏ qua phí và chênh lệch định giá.

Lượng **xuất trả** = **2 cái**; lượng còn lại = **8 cái** nếu không có giao dịch khác. Giá trị minh họa của 2 cái = **400.000 VND** và vendor credit memo = **400.000 VND**. Hai chứng từ ghi **vật tư đã trả** và **khoản nhà cung cấp ghi có** là hai phía của nghiệp vụ, không tạo ra hai khoản lỗ 400.000 VND độc lập.

Nếu vendor chỉ ghi có **350.000 VND**, phần chênh **50.000 VND** cần được phân tích theo giá mua, định giá kho, chi phí không được bồi hoàn và bút toán tài chính; không tự động phân loại toàn bộ thành chi phí QM.

## 12. Sai lệch thường gặp và hướng điều tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Lot đã UD nhưng hàng vẫn ở quality inspection stock | Stock posting chưa hoàn tất, xử lý sau UD lỗi | Kiểm tra UD, stock overview, material document |
| Có lượng scrap nhưng FI amount bằng 0 | Movement không định giá, valuation bằng 0, báo cáo thiếu FI, sai movement | Kiểm tra stock type, movement, account determination và document flow |
| Scrap value khác số lượng × giá PO | Standard/moving-average price, price difference, Material Ledger, chênh lệch kỳ | Kiểm tra giá ghi sổ thực tại thời điểm post và FI |
| Nhân công kiểm định bị tính hai lần | Cộng cost center gốc với activity allocation của cùng nguồn lực | So sender/receiver CO, xác định lớp chi phí báo cáo |
| Order làm lại có actual nhưng KPI rework bằng 0 | Thiếu liên kết notification/order; bộ lọc chỉ đọc inspection lot | Đối chiếu rework order, goods issue, confirmation, CO |
| Rework tạo lượng thành phẩm tăng không hợp lý | Cộng goods receipt rework vào đơn vị gốc chưa xử lý | Cân đối batch/serial và trạng thái cuối |
| Customer return có receipt nhưng không thấy FI nhập tồn | Returns blocked stock không định giá hoặc chưa xử lý tiếp | Kiểm tra movement, stock type và valuation |
| Customer credit memo không khớp số hàng thực nhận | Chấp thuận giảm giá không nhận hàng, xử lý một phần hoặc sai phê duyệt | So returns order, goods receipt, billing item và decision |
| Vendor return đã ra kho nhưng FI-AP chưa điều chỉnh | Chưa có credit memo, invoice bị tranh chấp | So return material document, invoice và open items |
| Báo cáo chi phí gấp đôi số sổ | Join nhiều dòng material với nhiều dòng FI/CO | Kiểm tra khóa item và loại dòng reversal/settlement |
| Chênh lệch kỳ QM và FI | UD cuối tháng, invoice hoặc settlement tháng sau | So document date, posting period và lý do chuyển kỳ |
| Báo cáo vẫn tính chứng từ bị hủy | Không xử lý reversal hoặc repost | Tính số lượng và giá trị **ròng** theo chứng từ hiệu lực |

Khi có sai lệch, phải lưu nguyên chứng từ nguồn, xác định nguyên nhân và đề xuất correction/reversal theo quyền hạn; không chỉnh tay một con số báo cáo để che sự không khớp giữa QM, kho và FI/CO.

## 13. Bộ kiểm thử UAT liên phân hệ

| Ca | Đầu vào / thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T01 — GR kiểm tra đạt** | GR từ PO tạo inspection lot; toàn bộ đạt | Lot liên kết GR, UD/stock posting đúng; không có scrap cost |
| **T02 — Lấy mẫu không phá hủy** | Kiểm mẫu rồi hoàn trả | Có result nhưng không tự GI tiêu hao mẫu |
| **T03 — Mẫu thử phá hủy** | Hai cái bị tiêu hao | Có GI/chi phí hợp lệ, đúng lượng và đối tượng nhận |
| **T04 — Scrap từ tồn kiểm** | UD hủy ba cái | Material document scrap net = 3; FI/CO theo valuation |
| **T05 — Rework order riêng** | Năm cái lỗi, xuất vật tư bổ sung và xác nhận công | Actual cost đúng, năm đơn vị gốc không bị tăng số lượng |
| **T06 — Làm lại hai lượt** | Một serial sửa hai lần | Đếm một đơn vị cuối; tính đúng chi phí cả hai lượt |
| **T07 — Settlement rework** | Chuyển actual cost từ order tới receiver | KPI không cộng hai lần sender và receiver |
| **T08 — Vendor return một phần** | PO 10 cái, trả 2 cái | Vật tư ròng còn 8; credit memo/AP phù hợp |
| **T09 — Returns blocked không định giá** | Nhận 2 cái hàng khách trả | Có quantity và stock type đúng; không ép tạo FI stock tại receipt |
| **T10 — Ghi có không nhận hàng** | Chính sách chấp thuận commercial credit | FI-AR đúng, không phát sinh GR giả |
| **T11 — Nhận hàng có định giá rồi scrap** | Nhập và hủy cùng hai cái | Không cộng entry và exit như hai khoản mất mát |
| **T12 — Reversal và post lại** | Đảo GI scrap gốc, tạo lại hợp lệ | Quantity/amount net đúng và có audit trail |
| **T13 — Đơn vị tính khác nhau** | PO theo hộp, inspection theo cái | Quy đổi UoM đúng khi cân đối |
| **T14 — Hai batch cùng material** | Chỉ một batch lỗi | Chi phí và return gắn đúng batch |
| **T15 — Chuyển kỳ** | UD tháng này, phí lab tháng sau | KPI và FI phản ánh đúng posting period, chênh lệch được giải thích |
| **T16 — Join nhiều-một** | Một lot, nhiều GI và nhiều CO lines | Báo cáo không nhân bản quantity/amount |

Biên bản UAT nên ghi **material, plant, batch/serial, inspection lot, reference PO/order/billing, movement type, material document/item, FI/CO document/item, stock type, posting date, G/L, cost object, amount/currency và bằng chứng màn hình**. Trường hợp không tạo FI theo cấu hình, ghi rõ **lý do hợp lệ** thay vì tự động đánh dấu Fail.

## 14. Checklist nghiệm thu

- [ ] Lot/notification gắn đúng vật tư, plant, batch/serial và chứng từ nguồn.
- [ ] Kết quả kiểm, UD và stock postings nhất quán với trạng thái kho.
- [ ] Số lượng ở **trạng thái cuối** cân bằng; không đếm lại bước chuyển trung gian.
- [ ] Phân biệt mẫu thử phá hủy với mẫu không tiêu hao.
- [ ] Chi phí kiểm định dựa trên actual postings hoặc được gắn nhãn ước tính rõ ràng.
- [ ] GI vật tư, xác nhận công, tái kiểm, rework cost và settlement có chứng từ đủ.
- [ ] Giá trị scrap/return đối chiếu theo valuation và FI thực tế.
- [ ] Vendor return nối đúng PO/GR và FI-AP; customer return nối billing/receipt và FI-AR.
- [ ] Credit memo, biến động tồn và cost object allocations không bị cộng trùng.
- [ ] Báo cáo xử lý đúng company code, fiscal year, currency, stock không định giá và reversal.
- [ ] Tồn tại bằng chứng đóng lỗi, nghiệm thu lại, giải trình chênh lệch và phê duyệt điều chỉnh.

**Điểm cần nhớ:** đối chiếu chi phí chất lượng luôn bắt đầu từ **đơn vị vật tư và sự kiện chất lượng thực tế**; tiếp theo là **chứng từ vật tư**, **định giá**, **FI/CO** và **kết quả xử lý cuối cùng**. Báo cáo hữu ích phải tách chi phí kiểm tra, chi phí làm lại tăng thêm, tổn thất hàng hủy, khoản giảm doanh thu/công nợ và điều chuyển chi phí nội bộ, đồng thời loại bỏ đếm trùng khi kết nối nhiều chứng từ.
