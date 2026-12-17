# Chuyển kho, kiểm kê, chênh lệch tồn và tác động kế toán

> **Chương:** Kiểm thử liên phòng ban  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả luồng chuyển kho một bước, hai bước và luồng có hàng đang vận chuyển.
2. Phân biệt chuyển vị trí lưu trữ, chuyển giữa nhà máy, chuyển giữa pháp nhân và giao dịch mua bán liên công ty.
3. Thiết kế kịch bản kiểm thử từ lệnh chuyển, xuất kho, vận chuyển, nhận hàng đến cập nhật tồn và kế toán.
4. Thực hiện kiểm kê, tính chênh lệch, phân loại nguyên nhân và xử lý theo thẩm quyền.
5. Xác định tác động tới tồn kho, stock-in-transit, giá trị hàng, tài khoản đối chiếu và sổ cái.
6. Đối soát số lượng, giá trị, chứng từ và bút toán giữa Kho, Inventory Control, Procurement, Production, Sales và Finance.
7. Xây dựng entry/exit criteria, test evidence và sign-off cho kiểm thử liên phòng ban.

## 2. Vì sao chuyển kho và kiểm kê cần kiểm thử liên phòng ban?

Một giao dịch chuyển kho không chỉ làm thay đổi vị trí của hàng. Nó có thể tác động tới:

- **Warehouse:** picking, packing, xuất hàng, vận chuyển, nhận hàng, put-away và kiểm đếm.
- **Inventory Management:** số lượng theo item, plant, storage location, batch, serial, stock status và stock-in-transit.
- **Procurement:** hàng mua đang chờ nhận, hàng trả nhà cung cấp hoặc hàng thuộc consignment.
- **Production:** nguyên vật liệu cấp cho lệnh sản xuất, WIP và thành phẩm nhập kho.
- **Sales/Distribution:** hàng được giữ cho đơn bán, picking, delivery và hàng trả về.
- **Finance/Controlling:** giá trị tồn kho, tài khoản đối chiếu, chênh lệch kiểm kê, giá vốn và chi phí tổn thất.
- **Quality:** hàng kiểm tra chất lượng, blocked stock, quarantine và quyết định sử dụng.

Nếu chỉ kiểm tra số lượng ở màn hình kho, có thể bỏ sót việc hàng đã bị trừ ở nguồn nhưng chưa được ghi nhận tại đích, hàng đang đi đường bị coi là mất, hoặc chênh lệch tồn được ghi vào sai tài khoản. Nếu chỉ kiểm tra bảng cân đối thử, tổng tiền có thể cân nhưng hàng vẫn nằm sai kho, sai lô hoặc sai trạng thái.

**Nguyên tắc:** kiểm thử phải theo dõi cùng một vật tư từ chứng từ nguồn, trạng thái kho, chứng từ di chuyển, kết quả kiểm kê cho tới tác động giá trị và bút toán kế toán.

## 3. Phân biệt các khái niệm tồn kho

### 3.1. Các chiều quản lý tồn

Một lượng hàng có thể được theo dõi theo nhiều chiều:

- Legal entity/company code.
- Plant/site.
- Storage location/warehouse/bin.
- Material/item.
- Batch/lot hoặc serial number.
- Stock type: unrestricted, quality inspection, blocked, returns hoặc consignment.
- Special stock/ownership.
- Unit of measure và valuation.

Không được so sánh hai con số tồn nếu chúng khác phạm vi hoặc khác stock status. Ví dụ, 100 chiếc unrestricted không tương đương 100 chiếc gồm cả quality inspection và blocked.

### 3.2. On-hand, available và reserved

- **On-hand quantity:** số lượng hiện có trong phạm vi tồn đã xác định.
- **Available quantity:** số lượng có thể sử dụng sau khi trừ reservation, allocation, hold hoặc nhu cầu khác theo quy tắc hệ thống.
- **Reserved/allocated:** lượng đã giữ cho đơn hàng, lệnh sản xuất hoặc nhu cầu.
- **In-transit:** lượng đã rời nguồn hoặc được chuyển trạng thái vận chuyển nhưng chưa được xác nhận nhận tại đích.
- **Blocked/quality stock:** lượng đang bị hạn chế sử dụng hoặc chờ quyết định.

Một lệnh chuyển kho không nên làm tăng available stock tại đích trước khi bước nhận hàng hoàn tất theo thiết kế.

### 3.3. Book quantity và physical quantity

- **Book quantity:** số lượng ghi nhận trên ERP tại thời điểm kiểm kê.
- **Physical quantity:** số lượng thực tế đếm được và được xác nhận.
- **Variance:** chênh lệch giữa physical và book quantity.

Quy ước:

\[
\text{Quantity Variance}=\text{Physical Quantity}-\text{Book Quantity}
\]

Variance dương là thừa, variance âm là thiếu. Phải ghi rõ đơn vị, thời điểm, kho, vị trí, batch/serial và trạng thái tồn.

## 4. Phân biệt các loại chuyển kho

### 4.1. Chuyển giữa storage location trong cùng plant

Hàng được chuyển từ một vị trí lưu trữ sang vị trí khác trong cùng nhà máy. Tùy cấu hình, đây có thể chỉ là thay đổi vị trí tồn và không tạo bút toán FI nếu valuation không thay đổi.

Kiểm thử cần xác minh:

- Số lượng giảm ở storage location nguồn.
- Số lượng tăng ở storage location đích.
- Plant, material, batch/serial và stock type giữ đúng.
- Reservation/warehouse task được cập nhật.
- Không tạo FI document ngoài thiết kế.

### 4.2. Chuyển giữa plant trong cùng pháp nhân

Chuyển giữa hai nhà máy có thể sử dụng quy trình một bước hoặc hai bước. Có thể có stock-in-transit, delivery, goods issue và goods receipt. Tác động FI phụ thuộc valuation area, transfer price và cấu hình.

### 4.3. Chuyển giữa pháp nhân

Chuyển hàng giữa hai company code có thể là giao dịch liên công ty, bao gồm bán/mua nội bộ, intercompany billing, thuế và công nợ liên công ty. Không coi đây đơn thuần là thay đổi vị trí kho.

Kiểm thử cần bao gồm:

- Hai pháp nhân và quyền sở hữu hàng.
- Giá chuyển giao/intercompany price.
- Sales order/purchase order nội bộ nếu quy trình sử dụng.
- Delivery, goods issue, goods receipt và billing.
- Thuế, công nợ liên công ty và đối chiếu.

### 4.4. Chuyển một bước và hai bước

| Mô hình | Cách xử lý | Điểm cần kiểm thử |
|---|---|---|
| **One-step transfer** | Nguồn giảm và đích tăng trong cùng giao dịch | Tính nguyên tử, số lượng, vị trí, quyền và bút toán |
| **Two-step transfer** | Xuất khỏi nguồn trước; nhận tại đích sau | Stock-in-transit, partial receipt, hàng thiếu/hỏng và trạng thái mở |
| **Transfer with delivery** | Có delivery/picking/shipping trước khi nhận | Warehouse execution, chứng từ vận chuyển, GI/GR và status |
| **Intercompany transfer** | Có giao dịch giữa hai pháp nhân | Ownership, giá chuyển, thuế, billing và công nợ |

Không mặc định mọi hệ ERP sử dụng cùng movement type hoặc cùng cách hạch toán. Phải kiểm tra cấu hình, valuation level, movement type và integration design của dự án.

## 5. Quy trình đầu-cuối chuyển kho

### 5.1. Các bước nghiệp vụ

Một luồng chuyển kho hai bước có thể gồm:

1. **Request:** đơn vị nhận yêu cầu hàng; xác định item, quantity, source/destination, ngày cần và lý do.
2. **Check availability:** kho nguồn kiểm tra on-hand, reservation, quality status và quyền sở hữu.
3. **Approve:** người có thẩm quyền duyệt theo hạn mức/loại hàng.
4. **Create transfer order:** hệ thống tạo transfer document với source/destination, item, UoM, batch/serial và quantity.
5. **Pick and stage:** kho nguồn lấy hàng, kiểm tra nhãn và đóng gói.
6. **Goods issue:** xác nhận hàng rời nguồn; giảm stock nguồn và ghi nhận in-transit theo thiết kế.
7. **Transport:** ghi nhận carrier, seal, shipment, thời gian và trạng thái vận chuyển nếu có.
8. **Goods receipt:** kho đích kiểm tra hàng thực nhận, tình trạng, batch/serial và số lượng.
9. **Put-away:** đưa hàng vào bin/storage location và cập nhật trạng thái sử dụng.
10. **Reconciliation:** đối chiếu transfer order, goods issue, goods receipt, stock-in-transit và FI/CO.
11. **Close:** đóng transfer khi số lượng đã được nhận, trả lại hoặc xử lý chênh lệch theo phê duyệt.

### 5.2. Sơ đồ luồng hai bước

~~~mermaid
flowchart TD
    A[Transfer request] --> B[Check stock and scope]
    B --> C{Available and approved?}
    C -->|No| D[Reject or revise request]
    C -->|Yes| E[Create transfer order]
    E --> F[Pick, pack and stage]
    F --> G[Goods issue at source]
    G --> H[Stock in transit]
    H --> I[Transport]
    I --> J[Goods receipt at destination]
    J --> K{Quantity and condition match?}
    K -->|Yes| L[Put-away and reconcile]
    K -->|No| M[Record shortage, excess or damage]
    M --> N[Investigate and approve disposition]
    N --> L
    L --> O[Close transfer]
~~~

### 5.3. Các điểm bàn giao

| Bàn giao | Bên giao | Bên nhận | Bằng chứng |
|---|---|---|---|
| Request → picking | Inventory Planner/Requesting Unit | Source Warehouse | Transfer order |
| Picking → dispatch | Source Warehouse | Transport/Carrier | Pick list, packing list, GI |
| Dispatch → receipt | Carrier/Source Warehouse | Destination Warehouse | Shipment reference, seal, delivery note |
| Receipt → put-away | Receiving Warehouse | Inventory Control | GR, inspection/count result |
| Variance → disposition | Warehouse/Inventory Control | Quality/Procurement/Finance | Variance case, approval |
| Stock posting → GL | Inventory Subledger | Finance/GL | Material document, FI document, reconciliation |

Mỗi lần bàn giao phải có người thực hiện, thời điểm, quantity, trạng thái và chứng từ tham chiếu. Không dùng một xác nhận chung “đã chuyển” thay cho các mốc xuất, vận chuyển và nhận.

## 6. Vai trò và kiểm soát liên phòng ban

| Vai trò | Trách nhiệm |
|---|---|
| Requesting Department | Xác định nhu cầu, destination và ngày cần |
| Inventory Planner | Kiểm tra tồn, reservation và kế hoạch bổ sung |
| Source Warehouse | Picking, packing, goods issue và xác nhận giao hàng |
| Carrier/Transport | Bảo quản và cập nhật hành trình/chứng từ |
| Destination Warehouse | Kiểm đếm, kiểm tra tình trạng, goods receipt và put-away |
| Inventory Control | Theo dõi stock accuracy, in-transit và variance |
| Quality | Quyết định hàng hỏng, quarantine, rework hoặc release |
| Procurement | Xử lý trách nhiệm nhà cung cấp/vận tải khi có thiếu hoặc hư hỏng |
| Production/Sales | Xác nhận ảnh hưởng đến vật tư sản xuất hoặc hàng bán |
| Finance/Costing | Xác định valuation, account determination, loss/gain và đối soát |
| IT/Integration | Bảo đảm interface, message, status và audit xuyên hệ thống |

### 6.1. Segregation of duties

- Người tạo transfer request không tự duyệt ngoại lệ có giá trị cao nếu policy yêu cầu độc lập.
- Người xuất kho không tự xác nhận số lượng nhận ở kho đích.
- Người kiểm kê không tự phê duyệt điều chỉnh chênh lệch do mình phát hiện.
- Người tạo adjustment không tự duyệt posting.
- Người cấu hình movement/account determination không tự phê duyệt thay đổi cấu hình.

### 6.2. Phân quyền theo phạm vi

Quyền phải giới hạn theo plant, warehouse, storage location, item group và stock type. Người ở kho A không mặc định được điều chỉnh tồn kho kho B. Quyền xem stock-in-transit không đồng nghĩa quyền xác nhận receipt hoặc post inventory adjustment.

## 7. Master data và cấu hình cần sẵn sàng

Trước khi kiểm thử, xác nhận:

- Material/item master, base UoM và alternative UoM conversion.
- Plant, storage location, warehouse/bin và shipping point.
- Batch/lot/serial management.
- Stock type và status mapping.
- Valuation area, valuation class và price control.
- Transfer route, lead time, carrier và delivery type nếu có.
- Movement type và posting rules.
- Account determination cho inventory, stock-in-transit, differences, scrap và price variance.
- Cost center/profit center/project nếu có phân bổ.
- Quality inspection plan, tolerance và disposition rule.
- User role, authorization và approval limits.
- Interface mapping giữa ERP, WMS, TMS, MES và hệ thống kế toán.

Thiếu master data hoặc cấu hình cần thiết phải được ghi thành dependency/blocker. Không tự thay material, warehouse hoặc valuation class bằng giá trị gần giống để làm test pass.

## 8. Stock-in-transit và trạng thái quyền sở hữu

### 8.1. Stock-in-transit là gì?

Stock-in-transit là lượng hàng đã được ghi nhận rời khỏi điểm xuất hoặc chuyển sang trạng thái vận chuyển nhưng chưa được nhận hoàn tất tại điểm đến. Nó giúp phân biệt:

- Hàng còn tại nguồn.
- Hàng đang trên đường.
- Hàng đã tới đích nhưng chưa kiểm tra/put-away.
- Hàng đã được nhận và có thể sử dụng.

Không được cộng cùng một lượng vào unrestricted stock ở cả nguồn và đích. Báo cáo tổng có thể hiển thị stock-in-transit riêng nhưng phải tránh double count.

### 8.2. Quyền sở hữu và trách nhiệm hàng hóa

Thời điểm chuyển quyền sở hữu có thể phụ thuộc điều khoản vận chuyển, pháp nhân và quy trình. Vật lý đã rời kho không nhất thiết đồng nghĩa ownership đã chuyển. Với intercompany hoặc third-party logistics, cần xác định:

- Ai sở hữu hàng tại thời điểm xuất?
- Ai chịu rủi ro mất/hư hỏng trên đường?
- Khi nào destination nhận ownership?
- Có cần ghi stock-in-transit hoặc goods received not invoiced không?
- Khi thiếu hàng, trách nhiệm thuộc carrier, source warehouse, supplier hay receiving warehouse?

### 8.3. Trạng thái kiểm soát

Một mô hình trạng thái tham khảo:

~~~text
Created
  -> Approved
  -> Picked
  -> Goods Issued
  -> In Transit
  -> Arrived
  -> Partially Received / Fully Received
  -> Quality Hold / Put Away
  -> Reconciled
  -> Closed
~~~

Các trạng thái có thể khác nhau theo ERP/WMS. Phải xác định rõ trạng thái nào làm giảm source stock, tăng destination stock, cập nhật in-transit và tạo chứng từ FI.

## 9. Tác động kế toán của chuyển kho

### 9.1. Phụ thuộc valuation và cấu hình

Không phải mọi chuyển kho đều tạo bút toán FI. Cần xác định:

- Chuyển trong cùng valuation area hay khác valuation area?
- Cùng hay khác company code/legal entity?
- One-step hay two-step?
- Có transfer price hay chỉ chuyển quantity?
- Hàng có cùng valuation class/price control không?
- Có stock-in-transit account hay không?
- Movement type có posting value hay chỉ quantity?
- Có price difference, freight, tax hoặc ownership change không?

Chuyển giữa storage location trong cùng valuation area thường chỉ thay đổi vị trí số lượng và không tạo FI document; chuyển giữa valuation areas hoặc pháp nhân có thể tạo bút toán. Đây là nguyên tắc định hướng, không thay thế xác nhận cấu hình của dự án.

### 9.2. Ví dụ bút toán minh họa cho hai bước

Giả sử chuyển 100 chiếc, giá trị đơn vị 200.000 đồng, tổng giá trị 20.000.000 đồng. Cấu hình giả định có stock-in-transit valuation:

**Khi goods issue tại nguồn:**

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Stock-in-transit | 20.000.000 | |
| Inventory at source | | 20.000.000 |

**Khi đích nhận đủ 100 chiếc:**

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Inventory at destination | 20.000.000 | |
| Stock-in-transit | | 20.000.000 |

Đây là ví dụ logic để giải thích luồng giá trị. Tên tài khoản, việc tạo FI document và thời điểm ghi nhận phụ thuộc ERP, valuation area, movement type và cấu hình. Nếu chuyển trong cùng valuation area, hệ thống có thể không tạo bút toán FI ở các bước này.

### 9.3. Chuyển giữa pháp nhân

Chuyển giữa hai pháp nhân có thể phát sinh:

- Xuất kho/giá vốn ở pháp nhân bán.
- Doanh thu hoặc intercompany clearing.
- Phải thu liên công ty.
- Phải trả và hàng mua ở pháp nhân nhận.
- Thuế, phí vận chuyển và chênh lệch giá.

Phải kiểm thử cả hai sổ cái và đối chiếu công nợ liên công ty. Không giả định chỉ có một bút toán chuyển tồn.

### 9.4. Kiểm tra kế toán sau chuyển

- Số lượng nguồn, in-transit và đích không double count.
- Giá trị chuyển khớp quantity × valuation price theo rule.
- Tài khoản inventory/stock-in-transit đúng.
- Cost center/profit center/segment được gán đúng nếu yêu cầu.
- Không phát sinh bút toán khi cấu hình quy định không FI impact.
- Nếu có FI document, debit/credit cân và reference tới material/transfer document.
- Period và posting date hợp lệ.
- Giá trị và quantity được đối chiếu ở subledger và GL.

## 10. Kiểm kê tồn kho

### 10.1. Các hình thức kiểm kê

- **Annual/periodic physical inventory:** kiểm kê theo kỳ hoặc cuối năm.
- **Cycle counting:** kiểm kê luân phiên theo nhóm item, giá trị, tần suất hoặc rủi ro.
- **Spot count:** kiểm tra đột xuất một vị trí/item.
- **Blind count:** người đếm không thấy book quantity để giảm thiên lệch.
- **Recount:** đếm lại khi variance vượt tolerance hoặc kết quả không đáng tin cậy.

### 10.2. Chuẩn bị trước kiểm kê

1. Xác định scope: plant, warehouse, bin, item, batch/serial, stock type và ownership.
2. Chốt thời điểm snapshot hoặc cơ chế ghi nhận movement trong thời gian đếm.
3. Dừng/kiểm soát nhận, xuất, chuyển, picking, put-away và production issue theo phạm vi.
4. Xác định cách xử lý hàng đang vận chuyển, hàng trả, hàng ký gửi và hàng của bên thứ ba.
5. Phát hành count document/list với version và người chịu trách nhiệm.
6. Phân công người đếm, người nhập và người duyệt độc lập.
7. Chuẩn bị thiết bị, barcode/RFID, đơn vị đếm và quy tắc làm tròn.
8. Xác định tolerance, recount threshold và approval limit.

Nếu không thể dừng movement, phải ghi nhận chính xác timestamp và movement document để điều chỉnh book quantity về cùng thời điểm với physical count. Không so số đếm 10:00 với book quantity 11:00 mà không xử lý các movement ở giữa.

### 10.3. Thực hiện kiểm kê

- Xác minh item, location, batch/serial và stock status.
- Đếm theo UoM chuẩn hoặc quy đổi có kiểm soát.
- Ghi quantity thực đếm, người đếm, thời điểm và thiết bị.
- Tách hàng hỏng, hết hạn, quarantine hoặc không rõ ownership.
- Không tự điều chỉnh book quantity trong lúc đếm.
- Nếu count result bất thường, yêu cầu recount theo policy.
- Lưu count sheet, scan event và exception.

### 10.4. Tính chênh lệch

Quy ước:

\[
\text{Quantity Variance}=\text{Counted Quantity}-\text{Book Quantity}
\]

\[
\text{Value Variance}=\text{Quantity Variance}\times\text{Applicable Unit Value}
\]

Phép tính giá trị chỉ là ước lượng ban đầu. Giá trị ghi sổ thực tế có thể phụ thuộc standard price, moving average, batch valuation, serial valuation, currency, price difference và quy tắc kế toán.

Ví dụ:

- Book quantity: 100 chiếc.
- Physical count: 96 chiếc.
- Unit value giả định: 200.000 đồng.
- Quantity variance: 96 − 100 = **−4 chiếc**.
- Estimated value variance: −4 × 200.000 = **−800.000 đồng**.

Variance âm là thiếu; variance dương là thừa. Không tự động kết luận thiếu hụt là mất cắp hoặc thừa là nhập hàng chưa ghi nhận. Cần điều tra nguyên nhân và bằng chứng.

## 11. Phân loại và xử lý chênh lệch

### 11.1. Nguyên nhân thường gặp

| Nhóm nguyên nhân | Ví dụ | Bộ phận cần phối hợp |
|---|---|---|
| Timing/cut-off | Hàng đã xuất nhưng chưa post GI; receipt chưa cập nhật | Warehouse, Inventory Control, IT |
| Transfer in transit | Source đã GI, destination chưa GR | Hai kho, Transport |
| UoM/conversion | Thùng/chiếc quy đổi sai | Master Data, Warehouse |
| Batch/serial | Hàng đúng tổng nhưng sai batch/serial | Warehouse, Quality |
| Wrong location/status | Hàng ở bin khác hoặc bị blocked | Warehouse, Quality |
| Duplicate/missing posting | Message gửi lặp hoặc mất interface | IT/Integration, Finance |
| Damage/expiry | Hàng hỏng, hết hạn hoặc bị loại | Quality, Warehouse |
| Ownership/consignment | Hàng của nhà cung cấp/bên thứ ba bị tính vào own stock | Procurement, Legal, Finance |
| Theft/loss | Thiếu hàng sau điều tra | Security, Warehouse, Finance |
| Master/valuation error | Giá, valuation class hoặc account mapping sai | Master Data, Costing, Finance |

### 11.2. Quy trình xử lý variance

1. Ghi nhận count result và variance, không post ngay nếu cần điều tra.
2. Kiểm tra snapshot/cut-off và movement phát sinh trong thời gian đếm.
3. Kiểm tra transfer orders, GI/GR, stock-in-transit và hàng chờ put-away.
4. Kiểm tra UoM, batch/serial, location, stock status và ownership.
5. Đối chiếu chứng từ nhận hàng, xuất hàng, sản xuất, bán hàng và trả hàng.
6. Recount khi vượt tolerance hoặc bằng chứng chưa đủ.
7. Phân loại nguyên nhân, xác định trách nhiệm và đề xuất disposition.
8. Lấy phê duyệt theo giá trị, loại hàng và mức rủi ro.
9. Post inventory adjustment hoặc xử lý movement gốc theo quy trình.
10. Đối soát inventory subledger với GL và đóng exception.

### 11.3. Không điều chỉnh trước khi kiểm tra hàng đang đi đường

Nếu source đã ghi goods issue 100 chiếc và destination mới nhận 96, 4 chiếc còn lại có thể đang trên đường, bị hỏng, bị giao nhầm hoặc thất lạc. Không ghi ngay 4 chiếc thành inventory loss trước khi kiểm tra carrier, shipment, seal, delivery và stock-in-transit.

Nếu hàng được tìm thấy ở một bin khác, xử lý location transfer. Nếu hàng còn ở trạng thái quality/blocked, điều chỉnh status theo quyết định Quality. Chỉ ghi nhận shortage/loss khi đã xác định và được duyệt.

### 11.4. Phê duyệt chênh lệch

Approval matrix cần dựa trên:

- Giá trị variance và currency.
- Nhóm hàng/độ nhạy cảm.
- Tỷ lệ variance so với book quantity.
- Tần suất lặp lại theo location/item/user.
- Ảnh hưởng đến sản xuất, khách hàng hoặc nghĩa vụ hợp đồng.
- Rủi ro gian lận và yêu cầu kiểm soát.

Người đếm không tự duyệt adjustment của chính mình. Variance lớn hoặc lặp lại cần Inventory Control/Finance/Quality hoặc cấp quản lý theo thẩm quyền.

## 12. Tác động kế toán của chênh lệch tồn

### 12.1. Thiếu hàng

Nếu điều tra xác nhận thiếu 4 chiếc, đơn giá trị giá được duyệt là 200.000 đồng và cấu hình sử dụng inventory difference posting, bút toán logic minh họa:

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Inventory shortage/loss/difference | 800.000 | |
| Inventory | | 800.000 |

Tài khoản thực tế có thể là inventory difference, shrinkage expense, cost of goods sold, claim receivable hoặc tài khoản khác theo nguyên nhân và policy. Không tự chọn expense account chỉ dựa vào số lượng thiếu.

### 12.2. Thừa hàng

Nếu physical count nhiều hơn book quantity và nguyên nhân xác nhận là hàng thuộc doanh nghiệp chưa được ghi nhận, bút toán logic có thể là:

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Inventory | 600.000 | |
| Inventory gain/difference | | 600.000 |

Ví dụ thừa 3 chiếc × 200.000 đồng. Nếu nguyên nhân là GR bị thiếu, cần xử lý chứng từ GR hoặc interface gốc thay vì tạo adjustment tùy tiện.

### 12.3. Hàng hỏng hoặc hết hạn

Tùy chính sách, có thể:

- Chuyển stock status sang blocked/quality.
- Ghi giảm giá trị/impairment.
- Scrap và ghi nhận loss.
- Ghi nhận claim/receivable nếu có bên chịu trách nhiệm.
- Trả lại nhà cung cấp.

Không vừa scrap quantity vừa ghi thêm shortage cho cùng một lượng hàng. Mỗi lượng phải có một đường xử lý duy nhất và được đối chiếu.

### 12.4. Ảnh hưởng tới giá vốn và sản xuất

Chênh lệch tồn có thể ảnh hưởng:

- Cost of goods sold và gross margin.
- Material consumption/production variance.
- WIP và finished goods valuation.
- Standard cost/actual cost và price difference.
- Cost center/profit center và phân bổ chi phí.
- Inventory turnover và báo cáo tồn.

Kiểm thử cần xác định thời điểm posting, kỳ kế toán, account assignment và báo cáo downstream. Không mặc định mọi shortage đi vào cùng một tài khoản chi phí.

## 13. Đối soát kho, chứng từ và sổ cái

### 13.1. Đối soát số lượng

Theo từng item, plant, storage location/bin, batch/serial và stock status:

\[
\text{Closing Stock}=\text{Opening Stock}+\text{Receipts}-\text{Issues}\pm\text{Transfers}\pm\text{Adjustments}
\]

Với chuyển nội bộ, tổng lượng sở hữu trong cùng phạm vi không nên tăng/giảm ngoài lượng đang đi đường, scrap hoặc thay đổi ownership đã được xác nhận.

### 13.2. Đối soát giá trị

- Quantity × valuation price theo valuation rule.
- Giá trị stock-in-transit.
- Inventory value theo plant/valuation area.
- Inventory difference posting.
- Price variance/freight/landed cost nếu có.
- Currency và exchange rate khi liên pháp nhân.

### 13.3. Đối soát chứng từ

Liên kết:

- Transfer request/order.
- Pick list/warehouse task.
- Goods issue/material document.
- Shipment/transport reference.
- Goods receipt/material document.
- Quality inspection/disposition.
- Physical inventory document/count result.
- Inventory adjustment/material document.
- FI document và GL line items.

Mỗi chứng từ cần trạng thái và reference có thể truy vết. Không chỉ so số tổng cuối kỳ.

### 13.4. Đối soát Inventory subledger với GL

Theo tài khoản và valuation area:

- Inventory subledger value.
- Stock-in-transit value.
- Inventory difference/adjustment.
- GL balance và journal entries.
- Unposted/unreleased documents.
- Period, currency và account determination.

Chênh lệch phải có reconciliation item, owner, nguyên nhân, giá trị và quyết định xử lý. Không bù trừ sai lệch giữa hai item hoặc hai pháp nhân chỉ để tổng GL khớp.

## 14. Kịch bản kiểm thử liên phòng ban

### 14.1. Chuyển kho một bước trong cùng valuation area

**Mục tiêu:** xác minh số lượng đổi location đúng và không tạo FI document ngoài thiết kế.

- Chuẩn bị item, plant, source/destination storage location và available quantity.
- Tạo transfer request, duyệt và post one-step transfer.
- Xác minh source giảm và destination tăng cùng lượng.
- Kiểm tra batch/serial, stock status, reservation và warehouse bin.
- Kiểm tra material document và xác nhận không có FI posting nếu cấu hình không yêu cầu.
- Đối chiếu tổng quantity/value trong valuation area trước và sau.

### 14.2. Chuyển kho hai bước có hàng đang đi đường

**Mục tiêu:** xác minh hàng không bị mất hoặc ghi nhận hai lần giữa GI và GR.

- Tạo transfer order và post goods issue.
- Kiểm tra source stock giảm và stock-in-transit tăng theo thiết kế.
- Trước GR, destination available stock chưa tăng.
- Post goods receipt và kiểm tra in-transit giảm tương ứng.
- Kiểm tra partial receipt, remaining quantity và trạng thái transfer.
- Đối chiếu chứng từ GI/GR và FI nếu cấu hình tạo posting.

### 14.3. Nhận thiếu, thừa hoặc hư hỏng

**Mục tiêu:** kiểm tra quy trình discrepancy và không tự động đóng transfer sai.

- Tạo shipment với quantity đã xuất.
- Nhận một phần hoặc phát hiện hàng hư.
- Ghi actual quantity, damage/shortage reason và evidence.
- Giữ phần còn thiếu trong in-transit/exception theo quy trình.
- Điều tra carrier/source/receiving và xác định ownership.
- Lấy approval trước khi post shortage/scrap/claim.
- Đối chiếu inventory, stock-in-transit và GL.

### 14.4. Kiểm kê có movement đồng thời

**Mục tiêu:** bảo đảm book và physical quantity cùng một thời điểm.

- Tạo count document cho item/location.
- Ghi nhận movement trước, trong và sau snapshot.
- Thử post movement trong thời gian freeze.
- Xác minh hệ thống chặn movement hoặc ghi timestamp để tính lại book quantity.
- Nhập blind count và thực hiện recount theo threshold.
- Post variance sau approval và đối chiếu GL.

### 14.5. Chuyển giữa pháp nhân

**Mục tiêu:** kiểm tra ownership, intercompany accounting và hai sổ cái.

- Tạo internal sales/purchase hoặc transfer process theo thiết kế.
- Xác minh source legal entity và destination legal entity.
- Kiểm tra transfer price, currency, tax và delivery terms.
- Post goods issue, goods receipt và billing.
- Đối chiếu intercompany AR/AP, inventory, revenue/COGS và tax.
- Kiểm tra period, exchange rate và elimination nếu thuộc scope.

### 14.6. Hàng trả về và quality stock

**Mục tiêu:** bảo đảm hàng trả không tự trở thành unrestricted stock.

- Nhận hàng trả với reference tới delivery/invoice gốc.
- Đưa hàng vào returns/quality inspection stock.
- Kiểm tra Quality disposition: release, rework, scrap hoặc return to supplier.
- Chỉ chuyển sang unrestricted khi có quyết định release.
- Kiểm tra giá trị, credit memo/return posting và stock status.

## 15. Điều kiện bắt đầu kiểm thử (entry criteria)

Trước khi chạy test chuyển kho/kiểm kê, xác nhận:

### 15.1. Quy trình và cấu hình

- Process flow và transfer type đã được phê duyệt.
- One-step/two-step, movement type và status mapping được xác định.
- Valuation area, valuation class, price control và account determination được kiểm tra.
- Stock-in-transit, ownership và intercompany rule rõ.
- Count tolerance, recount và adjustment approval được duyệt.
- Interface contract và event/status mapping được baseline.

### 15.2. Dữ liệu và môi trường

- Item, UoM, conversion, plant, warehouse/bin, batch/serial đã sẵn sàng.
- Stock quantity/value, reservation và stock status ban đầu đã được xác nhận.
- Test data có trường hợp đủ, thiếu, thừa, hỏng và in-transit.
- Environment/build, endpoint, user role và log đã sẵn sàng.
- Có cách reset test data và đối chiếu trước/sau.
- Tất cả hệ thống liên quan (ERP, WMS, TMS, Quality, Finance) sẵn sàng.

### 15.3. Nhân sự và kiểm soát

- Source Warehouse, Destination Warehouse, Inventory Control, Quality và Finance có người tham gia.
- Người tạo, người nhận, người kiểm kê và người duyệt được phân tách phù hợp.
- Test case có expected quantity/value, expected status và expected accounting result.
- Reconciliation report và evidence repository sẵn sàng.
- Các blocker môi trường/dữ liệu đã được xử lý hoặc có quyết định rõ.

## 16. Điều kiện kết thúc kiểm thử (exit criteria)

Một vòng test chỉ đủ điều kiện đóng khi:

- Các luồng chuyển kho trọng yếu pass theo scope.
- Không còn duplicate/missing movement hoặc stock double count.
- Stock-in-transit được giải thích và đối soát; không có số dư treo không owner.
- Partial receipt, shortage, excess, damage và quality hold được xử lý đúng.
- Physical count và book quantity cùng thời điểm, variance có nguyên nhân/approval.
- Inventory subledger và GL khớp theo valuation area, account và currency.
- Không có FI posting ngoài thiết kế hoặc thiếu posting bắt buộc.
- Intercompany AR/AP, tax và giá chuyển giao đạt nếu thuộc scope.
- Authorization/SoD và audit log được kiểm tra.
- Defect S1/S2 được xử lý; ngoại lệ còn lại có owner, workaround và phê duyệt.
- Warehouse, Inventory Control, Quality và Finance ký xác nhận theo trách nhiệm.

Không đóng test chỉ vì transfer document có trạng thái Completed. Phải xác minh hàng thực tế, số lượng, giá trị, chứng từ và sổ cái.

## 17. Ma trận kiểm thử chi tiết

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| XFT-01 | One-step transfer trong cùng valuation area | Source giảm, destination tăng; không FI ngoài cấu hình |
| XFT-02 | Two-step goods issue | Source giảm, in-transit tăng đúng lượng |
| XFT-03 | Goods receipt đủ | Destination tăng, in-transit giảm về 0 |
| XFT-04 | Goods receipt một phần | Phần chưa nhận vẫn được theo dõi in-transit |
| XFT-05 | Receipt vượt số lượng transfer | Chặn hoặc đưa exception theo tolerance |
| XFT-06 | Nhận thiếu hàng | Ghi variance; không tự đóng transfer |
| XFT-07 | Hàng hư hỏng | Quality hold và disposition trước adjustment |
| XFT-08 | Sai batch/serial | Bị từ chối hoặc cách ly; không gán nhầm item |
| XFT-09 | Sai UoM conversion | Validation fail hoặc variance được phát hiện |
| XFT-10 | Movement phát sinh trong count freeze | Bị chặn hoặc timestamp được dùng để điều chỉnh book |
| XFT-11 | Blind count | Người đếm không thấy book quantity nếu policy yêu cầu |
| XFT-12 | Variance vượt recount threshold | Yêu cầu recount/approval |
| XFT-13 | Inventory shortage đã duyệt | Adjustment và FI posting đúng tài khoản logic |
| XFT-14 | Inventory excess do GR bị thiếu | Xử lý chứng từ gốc; không adjustment tùy tiện |
| XFT-15 | Same valuation area transfer | Xác minh không có FI document nếu thiết kế không yêu cầu |
| XFT-16 | Different valuation area transfer | FI/stock-in-transit posting đúng cấu hình |
| XFT-17 | Intercompany transfer | Hai pháp nhân, billing, AR/AP, tax và inventory khớp |
| XFT-18 | Interface gửi GI/GR lặp | Idempotency; không tạo movement trùng |
| XFT-19 | Interface timeout sau post | Tra cứu trạng thái trước retry |
| XFT-20 | Quality stock release | Chỉ tăng unrestricted sau approval Quality |
| XFT-21 | Return to supplier | Reference gốc, stock giảm và credit/claim đúng |
| XFT-22 | Inventory subledger vs GL | Số lượng/giá trị/tài khoản đối chiếu đạt |
| XFT-23 | Stock-in-transit aging | Report phát hiện hàng quá hạn, có owner |
| XFT-24 | User kho A điều chỉnh kho B | Bị từ chối theo data scope |
| XFT-25 | Người kiểm kê tự duyệt variance | Bị chặn theo SoD |
| XFT-26 | Đóng transfer còn quantity open | Bị chặn hoặc yêu cầu exception approval |

Mỗi test cần lưu source/destination, item, batch/serial, quantity, UoM, status, material document, FI document, timestamp, user, expected/actual và reconciliation result.

## 18. Tình huống thực hành: chuyển 100 chiếc, đích nhận 96

> **Dữ liệu giả định:** Công ty TM01 chuyển vật tư MAT-01 từ WH-A sang WH-B trong cùng pháp nhân. Đơn giá định giá dùng để minh họa là 200.000 VND/chiếc. Quy trình dùng chuyển hai bước và có stock-in-transit valuation. Các con số chỉ dùng cho học tập.

### 18.1. Số liệu ban đầu

| Thuộc tính | Giá trị |
|---|---|
| Transfer ID | TR-100 |
| Item | MAT-01 |
| Source | WH-A / S-A |
| Destination | WH-B / S-B |
| Batch | LOT-26-01 |
| Quantity requested | 100 chiếc |
| Unit value giả định | 200.000 VND |
| Total value | 20.000.000 VND |
| Process | Two-step transfer |

Book stock tại WH-A trước chuyển là 100 chiếc. WH-B chưa có lượng này.

### 18.2. Goods issue tại nguồn

WH-A pick và post goods issue đủ 100 chiếc:

- WH-A giảm 100.
- Stock-in-transit tăng 100.
- Giá trị in-transit theo giả định là 20.000.000 VND.
- Transfer TR-100 chuyển sang trạng thái In Transit.

Nếu cấu hình dùng bút toán valuation minh họa ở mục 9, giá trị được chuyển từ inventory source sang stock-in-transit. Nếu cấu hình dự án khác, đối chiếu theo posting rule đã xác nhận.

### 18.3. Đích nhận một phần

WH-B đếm và nhận 96 chiếc:

- WH-B tăng 96 chiếc.
- Giá trị nhận giả định: 96 × 200.000 = **19.200.000 VND**.
- Còn 4 chiếc trong stock-in-transit.
- Giá trị còn theo dõi: 4 × 200.000 = **800.000 VND**.
- TR-100 không được đóng như đã nhận đủ.

Không ghi 4 chiếc thành shortage expense ngay tại thời điểm nhận một phần. Chúng có thể vẫn đang trên xe, chưa được dỡ hoặc được nhận ở một điểm khác.

### 18.4. Điều tra phần còn lại

Inventory Control phối hợp WH-A, WH-B và carrier:

1. Đối chiếu packing list, seal, shipment và thời điểm bàn giao.
2. Kiểm tra scan event, GPS/proof of delivery nếu thuộc phạm vi.
3. Xác minh 4 chiếc có được giao sang bin khác hoặc nhận ở ca khác không.
4. Kiểm tra batch/serial và UoM.
5. Ghi exception TR-100-EX-01 với owner và evidence.
6. Xác định disposition và xin phê duyệt.

### 18.5. Ba kết quả có thể xảy ra

**Kết quả A — tìm thấy 4 chiếc trên đường:** giữ 4 chiếc ở in-transit; khi WH-B nhận đủ, post GR bổ sung 4. Khi đó WH-B có 100, in-transit bằng 0 và transfer đóng sau reconciliation.

**Kết quả B — 4 chiếc được tìm thấy ở bin khác của WH-B:** xác nhận physical location, kiểm tra ownership/condition rồi thực hiện put-away hoặc location transfer. Không ghi shortage.

**Kết quả C — carrier xác nhận mất 4 chiếc:** lập hồ sơ claim/shortage, xác định thời điểm chuyển quyền sở hữu và trách nhiệm bồi thường. Sau phê duyệt mới xử lý stock-in-transit:

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Loss/claim receivable theo quyết định | 800.000 | |
| Stock-in-transit | | 800.000 |

Đây là ví dụ logic. Nếu doanh nghiệp ghi nhận khoản phải thu carrier, dùng claim receivable; nếu không có cơ sở thu hồi, có thể dùng loss/expense theo policy. Tài khoản và thời điểm ghi nhận phải được Finance/Legal xác nhận.

### 18.6. Đối soát cuối

Sau khi xác định kết quả C:

- WH-A: 0 chiếc từ lô đã chuyển.
- WH-B: 96 chiếc.
- Stock-in-transit: 0 sau khi xử lý shortage được duyệt.
- Shortage/claim: 4 chiếc, 800.000 VND.
- Tổng lượng được giải thích: 96 nhận + 4 xử lý = 100 xuất.
- Giá trị được giải thích: 19.200.000 + 800.000 = 20.000.000 VND.

Không kết luận hệ thống mất hàng chỉ từ chênh lệch 4 chiếc tại bước GR. Cần đóng đủ điều tra, quyết định và accounting reconciliation.

## 19. Tình huống kiểm kê độc lập: thừa/thiếu tại một vị trí

> **Tình huống riêng:** Item MAT-02 tại bin B-01 có book quantity 50 chiếc. Blind count ghi nhận 47 chiếc. Đơn giá trị giá giả định 50.000 VND/chiếc. Không gộp dữ liệu này vào transfer TR-100.

### 19.1. Tính variance

\[
\text{Variance}=47-50=-3\text{ chiếc}
\]

\[
\text{Estimated Value Variance}=-3\times50.000=-150.000\text{ VND}
\]

Trước khi post, kiểm tra:

- Có goods issue chưa post hoặc movement trong count window không?
- Có hàng ở bin khác, hàng hỏng hoặc stock status khác không?
- Có sai UoM, batch/serial hoặc duplicate posting không?
- Recount có xác nhận 47 không?
- Người duyệt có độc lập với người đếm không?

### 19.2. Xử lý và hạch toán

Nếu điều tra xác nhận thiếu 3 chiếc và được duyệt, bút toán logic minh họa:

| Tài khoản logic | Nợ | Có |
|---|---:|---:|
| Inventory shortage/difference | 150.000 | |
| Inventory | | 150.000 |

Nếu tìm thấy hàng ở bin khác, xử lý location correction. Nếu GR chưa post, hoàn tất chứng từ nguồn. Chỉ dùng inventory adjustment khi nguyên nhân và thẩm quyền đã rõ.

## 20. Thiết kế test data và expected result

### 20.1. Bộ dữ liệu cần có

Một test suite tốt nên có:

- Item thường, batch-managed, serial-managed.
- Base UoM và alternative UoM.
- Stock unrestricted, quality, blocked và returns.
- Stock đã reserve và stock available.
- Source/destination cùng plant, khác plant và khác legal entity.
- Đủ hàng, thiếu hàng, thừa hàng, hỏng và hết hạn.
- One-step, two-step, partial receipt và return.
- Giá standard, moving average hoặc valuation method dự án sử dụng.
- Movement trước/trong/sau count window.
- User có quyền và user ngoài scope.

### 20.2. Expected result phải có nhiều chiều

Không chỉ ghi “transfer thành công”. Expected result cần:

| Chiều | Kết quả mong đợi |
|---|---|
| Quantity | Source, destination, in-transit và variance |
| Location | Plant, warehouse, bin và stock status |
| Identity | Item, batch/lot, serial |
| Ownership | Legal entity và owner tại từng thời điểm |
| Document | Transfer, GI, shipment, GR, count và adjustment IDs |
| Valuation | Unit price, value, currency và valuation area |
| Accounting | Có/không có FI document, account logic, debit/credit |
| Authorization | User được phép và hành động phải bị từ chối |
| Timing | Posting date, document date, timestamp và period |
| Reconciliation | Kết quả stock ledger, inventory subledger và GL |

### 20.3. Positive, negative và boundary cases

- Positive: đủ hàng, đúng batch, đúng UoM, đủ phê duyệt.
- Negative: thiếu quyền, sai warehouse, sai batch, period đóng, stock bị hold.
- Boundary: nhận đúng tolerance, vượt tolerance một đơn vị, quantity bằng 0, decimal UoM, partial receipt cuối cùng.
- Recovery: timeout sau GI/GR, gửi lại event, consumer xử lý lặp và replay sau khi sửa dependency.

## 21. Defect, exception và quản lý thay đổi

### 21.1. Phân loại lỗi

| Severity | Ví dụ |
|---|---|
| S1 Critical | Ghi trùng goods issue/receipt; mất dấu hàng; FI posting sai trọng yếu; user trái quyền điều chỉnh tồn |
| S2 High | Stock-in-transit không khớp; sai batch/serial; không thể nhận hàng hoặc post variance trọng yếu |
| S3 Medium | Báo cáo thiếu filter nhưng chứng từ gốc và số liệu đúng |
| S4 Low | Nhãn trạng thái hoặc căn lề màn hình |

### 21.2. Defect cần chứa

- Defect ID và test ID.
- Transfer/count/material document references.
- Item, batch/serial, plant, bin và stock status.
- Quantity/value variance và currency.
- Source/target status trước và sau.
- Root cause, severity, owner và deadline.
- FI document/account impact.
- Workaround, approval và retest evidence.

### 21.3. Không dùng adjustment để che lỗi tích hợp

Nếu interface gửi GR hai lần, không điều chỉnh giảm tồn bằng một movement khác mà không xử lý nguyên nhân duplicate. Phải kiểm tra message ID/idempotency, target document, run log và cách replay. Nếu dữ liệu đã post, dùng reversal/correction theo quy trình hợp lệ và giữ audit.

### 21.4. Retest và regression

Sau khi sửa:

- Retest đúng transfer/count case bị lỗi.
- Chạy regression các movement type và stock status liên quan.
- Kiểm tra FI account determination.
- Kiểm tra interface retry/idempotency.
- Đối soát source/target và subledger/GL.
- Lưu version cấu hình, test run và sign-off.

## 22. Báo cáo kiểm thử và bằng chứng

### 22.1. Bộ bằng chứng tối thiểu

Mỗi test run cần lưu:

- Test ID, requirement/process ID và scope.
- Environment, build/configuration version.
- Item, plant, warehouse, bin, batch/serial và test data ID.
- Transfer/count document ID.
- User ID, role, thời điểm và timezone.
- Expected/actual quantity, status và value.
- Material document, FI document và GL reference nếu có.
- Screenshot, log, interface message/correlation ID.
- Reconciliation report và defect ID.
- Người thực hiện, reviewer và sign-off.

### 22.2. Mẫu báo cáo variance

| Trường | Nội dung |
|---|---|
| Variance ID | Mã ngoại lệ duy nhất |
| Count/Transfer ID | Chứng từ nguồn |
| Item/location | Item, plant, warehouse/bin |
| Batch/serial | Phạm vi truy xuất |
| Book quantity | Số lượng trên ERP tại snapshot |
| Physical quantity | Số lượng thực đếm |
| Quantity variance | Physical − Book |
| Unit value/value variance | Giá trị theo valuation rule |
| Root cause | Timing, transit, UoM, damage, loss… |
| Disposition | Recount, location correction, GR/GI correction, scrap, claim, adjustment |
| Approval | Người duyệt và hạn mức |
| Material/FI document | Chứng từ đã post |
| Reconciliation | Kết quả kho–subledger–GL |
| Owner/status | Người xử lý và trạng thái |

### 22.3. Không để bằng chứng rời rạc

Transfer order, GI, GR, count sheet, adjustment và FI document cần liên kết bằng reference/correlation. Nếu các bằng chứng nằm ở nhiều hệ thống, test report cần chỉ rõ nơi truy xuất và mã tham chiếu. Không chỉ chụp một màn hình cuối cùng mà thiếu lịch sử movement.

## 23. Chỉ số theo dõi chất lượng kho và kiểm thử

| Chỉ số | Ý nghĩa |
|---|---|
| Inventory record accuracy | Tỷ lệ item/location có book khớp physical theo quy tắc |
| Transfer completion time | Thời gian từ request tới receipt/close |
| In-transit aging | Thời gian hàng nằm trên đường |
| Partial receipt rate | Tỷ lệ transfer nhận thiếu hoặc nhiều lần |
| Inventory variance rate | Tần suất và giá trị variance |
| Recount rate | Tỷ lệ phải đếm lại |
| Duplicate movement count | Số lần phát hiện movement trùng |
| Unresolved variance aging | Tuổi ngoại lệ chưa đóng |
| Inventory-to-GL variance | Chênh lệch subledger với GL |
| Damage/shortage rate | Tỷ lệ hàng hỏng hoặc thiếu theo nguồn |

Các chỉ số cần phân đoạn theo plant, warehouse, item class, carrier, shift và process. Không dùng một tỷ lệ tổng toàn công ty để che một kho hoặc một nhóm item có rủi ro cao.

## 24. Vai trò ký nghiệm thu

| Vai trò | Phần xác nhận |
|---|---|
| Source Warehouse Lead | Picking, packing, GI và số lượng xuất |
| Destination Warehouse Lead | Physical receipt, GR, bin và stock status |
| Inventory Control | Stock ledger, in-transit, count và variance |
| Quality Owner | Quarantine, inspection, damage và disposition |
| Procurement/Transport Owner | Carrier, supplier, claim và trách nhiệm giao nhận |
| Production/Sales Owner | Tác động tới vật tư, đơn hàng và cam kết giao |
| Finance/Costing | Valuation, FI posting, inventory difference và GL |
| IT/Integration Lead | Interface, idempotency, log và status mapping |
| Test Manager | Test coverage, defect và evidence |
| Business Process Owner | Chấp nhận quy trình đầu-cuối |

Không yêu cầu Warehouse ký thay Finance về account determination hoặc Finance ký thay Warehouse về physical count. Mỗi bên xác nhận đúng phạm vi chuyên môn.

## 25. Bài tập thực hành

### Đề bài

Sử dụng tình huống TR-100 và MAT-02:

1. Sau goods issue 100 chiếc, WH-B nhận 96. Hãy tính lượng và giá trị còn ở stock-in-transit.
2. Vì sao không ghi nhận 4 chiếc thành shortage expense ngay khi WH-B nhận hàng?
3. Nêu ít nhất bốn bằng chứng cần kiểm tra để xác định 4 chiếc còn lại đang trên đường hay bị mất.
4. Nếu tìm thấy 4 chiếc ở bin khác của WH-B, xử lý thế nào?
5. Nếu carrier xác nhận mất và Finance/owner phê duyệt, minh họa cách xử lý giá trị 800.000 VND.
6. Với MAT-02, book quantity 50 và physical count 47, tính quantity variance và estimated value variance.
7. Nêu các bước phải hoàn tất trước khi post inventory adjustment.
8. Vì sao chuyển kho trong cùng valuation area có thể không tạo FI document, trong khi chuyển giữa valuation areas có thể tạo bút toán?
9. Liệt kê các đối soát cần thực hiện trước khi đóng transfer.
10. Chọn vai trò phải ký xác nhận cho physical count, variance, account posting và interface.

### Gợi ý tự đối chiếu

1. 100 − 96 = **4 chiếc**; giá trị = 4 × 200.000 = **800.000 VND**.
2. Vì 4 chiếc có thể còn đang vận chuyển hoặc đã nhận ở vị trí khác. Cần điều tra trạng thái và ownership trước khi ghi nhận loss.
3. Packing list, seal, shipment/transport reference, scan event, proof of delivery, batch/serial, carrier confirmation và receipt record.
4. Xác minh item, batch/serial, ownership và condition; ghi nhận put-away hoặc location transfer. Không tạo shortage.
5. Theo ví dụ logic, Nợ loss/claim receivable 800.000 và Có stock-in-transit 800.000; tài khoản thật theo policy, trách nhiệm và phê duyệt.
6. Variance = 47 − 50 = **−3 chiếc**; value variance = −3 × 50.000 = **−150.000 VND**.
7. Kiểm tra snapshot/cut-off, movement, in-transit, bin khác, UoM, batch/serial, stock status; recount nếu cần; xác định nguyên nhân, owner và approval; sau đó mới post.
8. Chuyển trong cùng valuation area thường chỉ đổi location/quantity; chuyển qua valuation area có thể thay đổi valuation/accounting scope và cần FI posting theo cấu hình.
9. Transfer order, GI, GR, remaining in-transit, variance/disposition, quantity/value, material/FI document và inventory subledger với GL.
10. Warehouse Lead xác nhận đếm/xuất/nhận; Inventory Control xác nhận variance; Finance/Costing xác nhận posting/GL; IT/Integration xác nhận message/status; Business Process Owner ký quy trình đầu-cuối.

## 26. Sai lầm thường gặp và checklist nghiệm thu

### 26.1. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Coi GI là đã nhận ở đích | Mất dấu hàng đang đi đường | Theo dõi stock-in-transit riêng |
| Cộng hàng in-transit vào stock đích sẵn dùng | Double count/available sai | Tách stock status và ownership |
| Đóng transfer khi còn quantity open | Bỏ sót thiếu hàng | Chỉ đóng khi nhận hoặc disposition có duyệt |
| So book và physical khác thời điểm | Variance giả | Freeze hoặc điều chỉnh movement theo timestamp |
| Đếm theo tổng item, bỏ batch/serial | Sai lô hoặc truy xuất | Count theo đúng tracking dimension |
| Post shortage trước điều tra | Ghi sai loss và trách nhiệm | Kiểm tra transit, bin, UoM và chứng từ |
| Dùng adjustment để sửa lỗi interface | Duplicate vẫn còn nguyên nhân | Xử lý idempotency và source transaction |
| Giả định mọi transfer đều có FI | Sinh bút toán không cần thiết | Xác minh valuation area/movement type |
| Giả định không có FI vì cùng công ty | Bỏ sót posting giữa valuation areas | Kiểm tra cấu hình valuation |
| Chỉ đối chiếu tổng GL | Sai item/location không bị phát hiện | Reconcile quantity, value, key và document |
| Người đếm tự duyệt adjustment | Vi phạm SoD | Approval độc lập |
| Không lưu chứng từ GI/GR/FI liên kết | Không truy vết được | Correlation/reference xuyên hệ thống |

### 26.2. Checklist nghiệm thu

- [ ] Đã phân biệt chuyển storage location, plant và intercompany.
- [ ] One-step/two-step và movement/status mapping được xác nhận.
- [ ] Item, UoM, plant, warehouse/bin, batch/serial và stock type sẵn sàng.
- [ ] Available, reserved, blocked, quality và in-transit được tính đúng.
- [ ] Ownership và trách nhiệm vận chuyển được xác định.
- [ ] GI, shipment, GR và put-away được kiểm thử đầu-cuối.
- [ ] Partial receipt, shortage, excess, damage và return được xử lý.
- [ ] Count snapshot/freeze và movement trong thời gian đếm được kiểm soát.
- [ ] Blind count, recount và approval threshold được kiểm thử.
- [ ] Variance có nguyên nhân, owner, disposition và approval.
- [ ] Không post shortage trước khi kiểm tra in-transit và các bin liên quan.
- [ ] Inventory adjustment dùng account determination đúng.
- [ ] Không có FI posting ngoài thiết kế hoặc thiếu posting bắt buộc.
- [ ] Stock-in-transit và inventory value không double count.
- [ ] Intercompany AR/AP, transfer price và tax được đối chiếu nếu thuộc scope.
- [ ] Interface retry/idempotency không tạo movement trùng.
- [ ] Authorization/SoD theo plant/warehouse được kiểm thử.
- [ ] Material document, FI document và reconciliation evidence liên kết được.
- [ ] Inventory subledger khớp GL theo valuation area/account/currency.
- [ ] Không còn S1/S2 hoặc variance trọng yếu chưa xử lý.
- [ ] Warehouse, Inventory Control, Quality, Finance, IT và Business Owner ký đúng phạm vi.

**Điểm cốt lõi:** Chuyển kho và kiểm kê là một quy trình liên phòng ban, trong đó trạng thái vật lý, trạng thái tồn trên ERP, quyền sở hữu và giá trị kế toán phải nhất quán. Hàng đã xuất nhưng chưa nhận phải được theo dõi ở trạng thái đang vận chuyển; chênh lệch chỉ được điều chỉnh sau khi kiểm tra cut-off, movement, vị trí, batch/serial và nguyên nhân. Chỉ nghiệm thu khi số lượng, giá trị, chứng từ, FI posting và GL reconciliation cùng khớp theo cấu hình đã duyệt.
