# Xác định điểm kiểm soát để ngăn sai lệch lan từ vận hành sang kế toán

## 1. Vì sao cần kiểm soát ở ranh giới phân hệ?

Trong quy trình SAP, người dùng có thể thực hiện đúng thao tác ở phân hệ của mình nhưng toàn bộ giao dịch vẫn sai về kế toán. Một phiếu nhập kho được ghi nhận sai plant làm đổi giá trị tồn kho; một lần xuất hàng chưa thực sự hoàn tất nhưng hóa đơn đã phát hành có thể làm lệch doanh thu và công nợ; một production order có định mức sai có thể kéo theo chi phí sản xuất và chênh lệch giá thành. Nếu chỉ tìm lỗi ở bước kết sổ FI, chi phí sửa chữa lớn hơn và dấu vết nghiệp vụ khó khôi phục.

Bài thuộc chương **Tích hợp liên phân hệ** của **SAP_FUNCTIONAL**. Phạm vi là **cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch**. Đề bài trực tiếp là xác định **điểm kiểm soát** giúp ngăn hoặc phát hiện sai trước khi nó đi từ MM, SD, PP, QM và kho sang **FI/CO**.

Sau bài học, người học có thể:

1. Lập đường đi của một nghiệp vụ từ **dữ liệu chủ → chứng từ vận hành → giao dịch ghi sổ → bút toán → đối chiếu và kết kỳ**.
2. Phân biệt **kiểm soát ngăn ngừa** (preventive), **phát hiện** (detective), **khắc phục** (corrective), cùng giới hạn thực tế của mỗi loại.
3. Chọn nơi đặt kiểm soát phù hợp cho các rủi ro: master data sai, sai giá/số lượng, nhập/xuất sai kỳ, thiếu chứng từ đối ứng, lỗi giao diện, ghi nhận trùng và sai mã hạch toán.
4. Dùng **khóa truy vết**, luồng chứng từ và bút toán Nợ/Có để chứng minh giao dịch vận hành đã phản ánh đúng vào FI/CO.
5. Thiết kế kịch bản ngoại lệ có **người sở hữu, ngưỡng kiểm, thời điểm đóng và bằng chứng xử lý**, tránh sửa số tay làm che sai lệch.

> **Nguyên tắc nền tảng:** một giao dịch “hoàn tất ở vận hành” chỉ có thể được coi là “hoàn tất về kế toán” khi **sự kiện kế toán theo thiết kế đã diễn ra**, chứng từ liên quan được ghi nhận hợp lệ, và phép đối chiếu theo đúng phạm vi không còn chênh lệch chưa giải thích. Không phải mọi bước vận hành đều sinh bút toán FI.

## 2. Bản đồ luồng vận hành tới FI/CO

```mermaid
flowchart TB
    MD["Dữ liệu chủ và customizing<br/>material, BP, GL, giá, thuế, valuation, account determination"]
    MD --> P["Đề nghị, kế hoạch và cam kết<br/>PR/PO, SO, PIR, production order"]
    P --> O{"Sự kiện vận hành<br/>đã đủ điều kiện ghi sổ?"}
    O -->|MM| GR["GR / GI / chuyển loại tồn<br/>material document"]
    O -->|SD| DEL["Delivery / PGI / billing<br/>SD document flow"]
    O -->|PP/QM| PQ["Goods issue, GR sản xuất,<br/>quality stock posting, order costs"]
    GR --> ACC["Giao dịch FI / CO<br/>accounting document và cost object"]
    DEL --> ACC
    PQ --> ACC
    ACC --> REC["Đối chiếu chứng từ, số lượng,<br/>giá trị, kỳ và trạng thái"]
    REC --> CLOSE["Clearing, settlement,<br/>đóng kỳ và báo cáo"]
    O --> G1["Cổng 1: xác thực nghiệp vụ<br/>quyền, master, số lượng, giá"]
    ACC --> G2["Cổng 2: kiểm bút toán<br/>tài khoản, đối tượng, trạng thái"]
    REC --> G3["Cổng 3: kiểm sai lệch và ngoại lệ<br/>đúng owner, có evidence"]
```

Sơ đồ mô tả **các điểm đặt kiểm soát**; không khẳng định mọi luồng đều chạy theo đúng thứ tự đó. Ví dụ **PO** thông thường không tự tạo công nợ nhà cung cấp; **GR có định giá** thường tạo chứng từ kế toán, còn **invoice verification** phát sinh nghĩa vụ phải trả. **SO** thường là chứng từ nhu cầu bán, **PGI** ảnh hưởng tồn kho/giá vốn, còn **billing** liên quan doanh thu và phải thu khi đủ điều kiện chuyển FI. Một số quy trình có đặt cọc, milestone billing, revenue recognition hoặc đặc thù pháp lý cần cách kiểm soát khác.

Cần phân biệt rõ hai quan hệ:

- **Quan hệ chứng từ (document flow):** chứng từ nào tham chiếu/chuyển sang chứng từ nào; ví dụ PO item → GR item → supplier invoice, hoặc SO item → delivery item → billing item.
- **Quan hệ ghi sổ (accounting impact):** sự kiện nào tạo FI accounting document, làm đổi tài khoản nào, số tiền và kỳ nào; không suy chỉ từ trạng thái “Created” hoặc “Approved”.

Một nguồn vận hành có thể sinh **nhiều chứng từ tài chính**, một giao dịch có thể được **phân bổ theo dòng** hay đảo một phần; do đó kiểm ở cấp **item, loại nghiệp vụ và reference**, rồi mới cộng tổng.

## 3. Bốn lớp kiểm soát cần bố trí

### 3.1. Kiểm soát nền: dữ liệu chủ và cấu hình

Đây là lớp ngăn sai từ trước khi người dùng post. Những thuộc tính trọng yếu cần bảo đảm:

| Phân hệ / đối tượng | Dữ liệu cần kiểm | Sai lệch lan sang đâu? |
| --- | --- | --- |
| **MM / material master** | Material type, plant, valuation area/class, price control, đơn vị tính, batch/stock category, procurement data | Sai tồn và giá trị vật tư, sai tài khoản tồn kho hoặc giá vốn |
| **FI / CO** | G/L account, chart of accounts, posting period, company code, cost center, internal order, profit center, controlling area | Chi phí hạch toán sai đối tượng, sai kỳ hoặc sai báo cáo |
| **Business partner / supplier** | Supplier account, payment terms, tax data, reconciliation account, ngân hàng được phê duyệt | AP sai đối tượng, thanh toán sai hoặc thuế sai |
| **Business partner / customer** | Customer account, reconciliation account, credit terms, tax classification, partner functions | AR, doanh thu, thuế và xác nhận hạn mức lệch |
| **SD pricing / billing** | Condition records, currency, price unit, tax determination, account assignment group, billing relevance | Hóa đơn sai số tiền/thuế/tài khoản doanh thu |
| **PP / costing** | BOM, routing/recipe, work center, cost center/activity type, production version, standard cost, overhead rules | Lượng tiêu hao, chi phí hoạt động, WIP và variance sai |
| **QM và warehouse** | Inspection type, stock posting rules, movement type, plant/SLoc/warehouse mapping, stock owner | Hàng bị đưa vào trạng thái tồn sai hoặc không truy được dấu vết hàng hóa |
| **Tích hợp** | Source system/client, mapping khóa ngoại, event ID, UoM/currency, IDoc/API mapping, posting date rules | Trùng/thiếu giao dịch hoặc sai pháp nhân, kỳ và số tiền |

**Kiểm soát trước khi phê duyệt master data:** dùng quy trình tạo/sửa có người kiểm khác người nhập cho trường nhạy cảm; giới hạn quyền thay đổi account determination, tax code, valuation và bank detail; kiểm trùng BP/material; lưu change documents. Không giả định dữ liệu chủ “đã có” là “đã hợp lệ”.

### 3.2. Kiểm soát tại cổng giao dịch

Đặt quy tắc **ngay trước hành động có khả năng tạo tác động kế toán**: post GR, post GI/PGI, invoice verification, release billing to accounting, post CO allocation hoặc settlement. Ví dụ:

- Kiểm nguồn chứng từ, **material–plant–storage location**, số lượng, UoM, batch và tình trạng nhận hàng trước **GR**.
- Kiểm SO/delivery, lượng pick và điều kiện xuất thực tế trước **PGI**.
- Kiểm PO–GR–invoice, đơn giá, thuế, số lượng và dung sai trước **MIRO** hoặc quy trình supplier invoice tương ứng.
- Kiểm billing block, quantity billed, pricing, customer, currency/tax và tính đủ điều kiện chuyển FI trước khi **billing** ghi công nợ.
- Kiểm production order, cost object và số lượng tiêu hao/nhập kho trước goods movement hoặc settlement.

Tùy hệ thống, một sai lệch có thể **chặn ghi sổ**, chỉ **cảnh báo**, **đưa hóa đơn vào payment block**, hoặc **cho ghi sổ rồi đưa vào hàng đợi ngoại lệ**. Hãy kiểm cơ chế thật trong customizing và thử kịch bản âm tính; không nói “đã bị chặn” chỉ vì có trường tolerance.

### 3.3. Kiểm soát sau ghi sổ

Sau khi posting thành công, đối chiếu **chứng từ vận hành, material document, accounting document, line item và clearing/settlement**. Bên S/4HANA, dữ liệu FI/CO có thể được biểu diễn trong **Universal Journal (ACDOCA)**; ở hệ thống ECC hoặc tùy loại chứng từ cần xem các đối tượng FI/CO phù hợp. Không tự suy rằng mỗi chứng từ logistics đều phải có một accounting document riêng: có movement không định giá, giao dịch nội bộ hoặc xử lý cập nhật theo thiết kế.

Ví dụ: sau GR, cần thấy lượng vào đúng plant/stock type và giá trị tài khoản hàng tồn/GR-IR đúng với định giá; sau PGI, xác minh lượng tồn giảm và bút toán giá vốn theo tài khoản phù hợp; sau invoice, xem customer/vendor open item, tax line, reference và trạng thái clearing.

### 3.4. Kiểm soát định kỳ và đóng kỳ

Dù từng giao dịch đúng, **khác posting date, cutoff, reversal, exchange rate hoặc sự kiện đến muộn** vẫn có thể làm báo cáo lệch. Kiểm tra theo ngày/kỳ: hàng đã nhận nhưng chưa hóa đơn, đã giao nhưng chưa billing, customer/vendor open items, stock vs G/L, WIP/variance, tài khoản clearing, intercompany và các interface queues còn treo.

Đóng kỳ phải có **snapshot theo company code, plant, currency, fiscal period và trạng thái nguồn**; danh sách chênh lệch có owner và lý do. Không đóng ngoại lệ chỉ vì tổng giá trị bằng 0: hai lỗi đối ứng có thể vô tình bù nhau.

## 4. Ma trận điểm kiểm soát dọc các luồng chính

Đây là **mẫu thiết kế kiểm soát**, cần hiệu chỉnh theo kiến trúc SAP, tính trọng yếu, chính sách kế toán và các quyền hiện hành.

| ID | Điểm chuyển tiếp | Rủi ro phải ngăn | Kiểm soát ngăn ngừa | Kiểm soát phát hiện / bằng chứng | Owner thường gặp |
| --- | --- | --- | --- | --- | --- |
| C01 | Material/BP master → giao dịch | Sai UoM, valuation class, tax, account, BP | Workflow duyệt và kiểm trường bắt buộc; phân quyền thay đổi | Change log; mẫu master vs config được duyệt | Data steward + FI/MM/SD |
| C02 | PO → GR | Nhận sai material, plant, quantity, batch hoặc nhận trùng | Reference PO, tolerance, kiểm quyền/đợt nhận | PO history; GR item; material document và tồn | Mua hàng + kho/MM |
| C03 | GR → invoice verification | Invoice sai lượng/giá, GR/IR treo | Three-way match PO–GR–invoice, price/quantity tolerances và block phù hợp | Invoice doc, GR/IR line, blocked invoice list, aging | AP + MM |
| C04 | SD SO → delivery/PGI | Xuất vượt, xuất sai khách/kho hoặc chưa giao thực tế | ATP/credit/delivery checks, picking confirmation và PGI gate | SO/delivery item, movement, PGI status và inventory | SD + warehouse |
| C05 | PGI → billing → FI-AR | Billing trùng, thiếu, sai quantity/tax/account hoặc không post FI | Billing relevance, reference control, pricing/tax validation | Billing document flow, FI accounting status, AR open items | SD billing + AR |
| C06 | PP lệnh → GI/GR → CO | Tiêu hao sai BOM, chi phí sai cost object, WIP/variance lệch | BOM/production version, reservation, confirmation và order checks | Material doc 261/101, order cost, costing/variance | PP + CO |
| C07 | QM/warehouse → IM | UD không post stock, EWM task chỉ chuyển bin, queue lỗi | Stock-category mapping, posting rule, interface validation | QM lot/UD, warehouse stock, material doc, interface monitor | QM + WM/EWM + MM |
| C08 | Transfer / intercompany | Sai company code hoặc thiếu chứng từ đối ứng | Partner plant/company mapping, kiểm movement và quy tắc pricing/tax | GI/GR, in-transit, intercompany billing và FI balancing | MM/SD + FI |
| C09 | Mọi posting → G/L/CO | Ghi nhầm tài khoản, kỳ, profit center, currency | Account determination, period controls, derivation và validation/substitution được duyệt | FI/CO line, trial balance, reconciliation reports | FI/CO |
| C10 | Interface nguồn → SAP | Giao dịch mất, post trùng, sai mapping | Unique event ID, idempotency, mandatory fields, contract kiểm dữ liệu | IDoc/API/queue log, unmatched refs, retry audit | Integration + process owner |
| C11 | Cuối kỳ → báo cáo | Phát sinh muộn, GR/IR và giao hàng chưa billing | Quy tắc cutoff, owner sign-off, khóa kỳ phù hợp | Aging, exception queue, stock–G/L, subledger–G/L | FI controller + các phân hệ |

**Điểm kiểm soát phải có bốn thuộc tính:** **trigger** (khi nào chạy), **điều kiện pass/fail**, **bằng chứng lưu được** và **hành động nếu fail**. Một hàng “kiểm tra thủ công định kỳ” nhưng không có chủ sở hữu hoặc không phân biệt mức độ nghiêm trọng chưa phải thiết kế kiểm soát hoàn chỉnh.

## 5. Luồng mua hàng: PO → GR → IR → FI-AP

### 5.1. Nơi sai lệch thường đi qua

```mermaid
flowchart LR
    PO["Purchase order<br/>100 chiếc, đơn giá"] --> GR["GR / material document<br/>90 chiếc đã nhận"]
    GR --> ST["IM và G/L tồn kho<br/>đúng valuation area"]
    GR --> IR["GR/IR clearing<br/>tài khoản trung gian"]
    PO --> IV["Supplier invoice<br/>số lượng, giá, thuế"]
    IR --> IV
    IV --> AP["FI-AP / khoản phải trả<br/>và thuế đầu vào nếu áp dụng"]
    AP --> PAY["Thanh toán / clearing"]
```

Ở **PO**, kiểm supplier, material, giá, purchase unit, company code/plant, tax và account assignment trước khi phát hành. PO chưa phải là chứng từ ghi nhận nợ phải trả trong luồng mua hàng hóa thông thường; tuy nhiên có thể có **commitment** trong CO theo cấu hình.

Tại **GR**, kiểm số lượng và giá trị nhập trên material document, loại hàng (valuated/non-valuated, special stock), plant/valuation area, posting date. Với hàng nhập có định giá, ví dụ thường gặp là **Nợ tồn kho / Có GR/IR** theo account determination; không coi một movement không định giá là phải sinh bút toán giống vậy.

Tại **invoice verification**, đối chiếu **PO–GR–supplier invoice** theo item, cùng price unit, currency, quantity, tax; kiểm **GR-based invoice verification** nếu quy trình dùng. Một invoice vượt dung sai có thể tạo **payment block** hoặc cách xử lý khác tùy thiết lập; **payment blocked** không đồng nghĩa “chưa post kế toán”. Đọc trạng thái hóa đơn và accounting document thực tế.

Các tài khoản trung gian như **GR/IR** phải được theo dõi aging; không kết luận chênh lệch GR/IR là thất thoát nếu GR và invoice nằm ở các kỳ khác nhau, nhưng cần định danh owner và xử lý các item quá hạn.

### 5.2. Ví dụ tính và điểm kiểm soát

Giả định PO **4500100010/item 10** đặt **100 chiếc** với **200.000 VND/chiếc**, hàng tồn kho định giá theo giá PO trong ví dụ, VAT đầu vào giả định **10%**, không cước, giảm giá, chênh lệch tỷ giá hoặc các khoản khác.

Ngày 10/12 doanh nghiệp **nhận và post GR 90 chiếc**, tương ứng giá trị **18.000.000 VND**. Đối chiếu **GR quantity 90**, **PO open quantity 10** và bút toán giả định **Nợ tồn kho 18.000.000 / Có GR/IR 18.000.000**.

Nếu nhà cung cấp gửi hóa đơn **100 chiếc** cùng đơn giá, số tiền trước thuế là **20.000.000 VND**, VAT giả định **2.000.000 VND**, tổng phải trả **22.000.000 VND**. Lượng invoice vượt lượng đã GR là **10 chiếc**, tương đương **2.000.000 VND trước thuế** và **200.000 VND thuế** theo giả định.

**Điểm kiểm soát C03** phải phát hiện sự chênh này; tùy GR-based IV, tolerances và thiết lập, hệ thống có thể chặn, tạo chênh lệch/khóa thanh toán hoặc cho qua theo chính sách. Vì vậy bài toán không cho phép kết luận mặc định rằng “invoice 100 đã tạo AP” hay “invoice bị từ chối”; chỉ có thể kết luận **chưa khớp đủ chứng từ nhận hàng**. Trước khi thanh toán cần kiểm lịch sử PO/GR, invoice status và dòng GR/IR/AP thực tế.

Nếu invoice sửa về **90 chiếc**, số trước thuế **18.000.000 VND**, VAT giả định **1.800.000 VND**, tổng AP **19.800.000 VND**. Trong mô hình đơn giản, giá trị GR/IR cho 90 chiếc được clearing qua invoice verification. **PO còn 10 chiếc** không tự động có nghĩa phải ghi AP thêm **2.200.000 VND**; nghĩa vụ theo hàng còn lại phụ thuộc receipt/invoice và các điều khoản hợp đồng.

**Ngăn lan sai lệch:** cần đối chiếu tại từng bước, phân định rõ việc điều chỉnh invoice do nhà cung cấp, nhận thêm hàng thực tế hay xử lý ngoại lệ được duyệt; không tạo GR ảo để “khớp đủ 100”.

## 6. Luồng bán hàng: Sales order → delivery/PGI → billing → FI-AR

Tại **SO**, kiểm sold-to, ship-to, sales area, mã hàng, quantity, pricing, tax, credit/delivery blocks và reference kênh. Đây thường là điểm chặn sai từ trước khi logistics phát sinh.

Tại **delivery/PGI**, xác minh **số thực xuất**, plant/SLoc, batch/serial và movement; PGI thường làm giảm tồn kho và ghi **giá vốn (COGS)** nếu hàng thuộc giao dịch có định giá. Warehouse picking hoặc EWM warehouse task chưa hoàn tất PGI **không đủ** để xác nhận tồn IM đã giảm.

Tại **billing**, kiểm reference theo item, số được billing, tax base, giá, currency, loại invoice/credit memo/cancellation và **trạng thái chuyển accounting**. Billing document có thể tồn tại nhưng lỗi posting sang FI; cần tìm accounting document và customer line item trước khi kết luận doanh thu/công nợ đã được ghi nhận.

### Ví dụ: phải khớp quantity trước khi phát hành invoice

Một SO đặt **100 sản phẩm**. Doanh nghiệp đã thực xuất **80 sản phẩm** và lập invoice theo delivery cho đúng **80**, đơn giá chưa VAT **500.000 VND/sản phẩm**, VAT giả định **10%**, giá vốn giả định **300.000 VND/sản phẩm**, không khuyến mại.

| Điểm kiểm | Số liệu | Kết luận |
| --- | ---: | --- |
| SO ordered | 100 sản phẩm | Nhu cầu khách đặt; còn **20 chưa xuất** |
| PGI valid | 80 sản phẩm | Giảm tồn **80**; COGS giả định **24.000.000 VND** |
| Invoice net hợp lệ | 80 × 500.000 = **40.000.000 VND** | Cơ sở doanh thu theo giả định |
| VAT đầu ra giả định | **4.000.000 VND** | Thuế tính trên invoice hợp lệ |
| Customer AR | **44.000.000 VND** | Nợ phải thu khi billing post FI |
| Doanh thu trừ giá vốn | 40.000.000 − 24.000.000 = **16.000.000 VND** | Chênh lệch gộp giả định, trước chi phí khác |

Bút toán minh họa: khi PGI, **Nợ COGS 24.000.000 / Có tồn kho 24.000.000**; khi billing post FI, **Nợ AR 44.000.000 / Có doanh thu 40.000.000 / Có VAT đầu ra 4.000.000**. Thực tế có thể dùng tài khoản trung gian, condition types, chính sách ghi nhận doanh thu hoặc revenue accounting khác.

Nếu nhân viên hoặc interface tạo invoice **100 sản phẩm** khi chỉ có PGI 80, trong **quy trình giả định yêu cầu delivery-based billing theo lượng đã xuất**, số billing bị vượt **20 sản phẩm**, tương đương **10.000.000 VND doanh thu chưa VAT**, **1.000.000 VND VAT** và **11.000.000 VND AR** cần điều tra. Đây là **C05 fail**; giải quyết qua kiểm soát reference/quantity và xử lý sai invoice có dấu vết hợp lệ. **Không post PGI 20 sản phẩm chưa thực xuất** để cho phép hóa đơn trông hợp lý.

Trong quy trình khác có **order-related billing, milestone billing hoặc thanh toán trước**, invoice trước PGI có thể hợp lệ. Do đó điều kiện kiểm soát phải ghi rõ **business process và billing relevance** thay vì dùng quy tắc “mọi invoice phải có PGI” cho toàn công ty.

### Các nhánh hủy, trả hàng và hoàn tiền

- **Hủy lượng chưa giao:** xác nhận rejection/cancellation ở phần còn mở, tránh để warehouse vẫn giao; nếu khách đã trả trước, phải đối chiếu khoản phải hoàn.
- **Đảo PGI do ghi sai:** chỉ dùng reversal khi đúng bản chất logistics; nếu hàng giao thật rồi trả về, dùng **return flow** và chứng từ nhập trả.
- **Credit memo:** giảm doanh thu/AR theo nghiệp vụ được duyệt; **credit memo không tự chứng minh tiền đã trả ra khách**.
- **Refund:** cần chứng từ chi tiền/PSP settlement và đối chiếu số dư phải thu/ghi Có; không dùng trạng thái ứng dụng “refund requested” để kết luận hoàn tất.

## 7. Luồng sản xuất, chất lượng và kho: PP/QM/WM/EWM → MM/FI/CO

### 7.1. Kiểm soát ở production order

Quy trình phổ biến: **production order được release → xuất nguyên vật liệu (thường 261) → ghi nhận công đoạn/hoạt động → nhập thành phẩm (thường 101) → theo dõi WIP/variance và settlement theo kỳ**.

Bốn điểm cần kiểm:

1. **BOM, UoM, scrap, production version:** lượng dự kiến và thực tế cho vật tư; BOM sai có thể làm tăng nhu cầu/chi phí trước khi kế toán biết.
2. **Consumption posting:** material document 261, batch, plant/SLoc, đối tượng production order; hạn chế post trùng hoặc xuất âm không đúng chính sách.
3. **Activity confirmation/CO:** work center, activity type, cost center, thời gian; báo cáo sản lượng đúng không đảm bảo chi phí hoạt động đã đúng.
4. **Goods receipt, costing và settlement:** quantity thành phẩm đã nhập, valuation/cost object, WIP/variance; kiểm thời điểm GR và kỳ xử lý CO. Không khẳng định một bút toán WIP/variance xuất hiện tức thì sau mỗi GR.

Ví dụ một order cần **100 kg nguyên liệu**, thực tế **105 kg** được issue, định mức có scrap cho phép **3 kg**. Nếu không có biến thể hợp lệ khác, chênh lệch so với mức cho phép **105 − 103 = 2 kg** cần giải thích bằng chứng từ 261, BOM/quantity, scrap và order confirmation **trước khi** coi đó là chênh lệch giá thành bình thường. Nếu giá nguyên liệu là **50.000 VND/kg** theo giả định, phần **2 kg** tương ứng **100.000 VND** giá trị nguyên liệu ước tính; tác động WIP/variance thực tế còn phụ thuộc valuation và cách tính giá thành.

### 7.2. Kiểm soát QM: quality decision khác stock posting

Trong QM, việc tạo **inspection lot**, ghi inspection results và **usage decision (UD)** là các bước có ý nghĩa khác nhau. Một UD “Accepted” không đảm bảo số lượng đã chuyển hết khỏi **quality inspection stock**; phải kiểm chứng từ stock posting sang unrestricted/blocked/scrap và trạng thái quantity trên lot.

Ví dụ nhận 100 đơn vị vào QI stock, kết quả duyệt **92** unrestricted và **8** blocked. Nếu chứng từ chuyển loại thực tế chỉ có **90 + 8**, còn **2** ở QI, báo cáo “100 đã release” là sai. Control cần so **lot quantity, posted quantity và balance**; đối chiếu FI khi movement/định giá yêu cầu.

### 7.3. Kiểm soát warehouse: dịch chuyển vật lý không luôn là goods movement

Trong **WM/EWM**, việc confirm transfer order/warehouse task có thể chỉ di chuyển từ bin A sang staging. Tồn IM chưa giảm nếu **PGI** chưa post. Với **decentralized EWM**, cần kiểm chứng **ERP/EWM interface queue**, reference, message success và material document ERP trước khi cho rằng hàng đã giảm ở sổ.

Điểm kiểm soát phù hợp gồm **mapping plant–storage location–warehouse, stock type, HU/batch, posting trigger, queue retries và idempotency**. Nếu EWM đã GI 10 đơn vị nhưng ERP chưa có material document vì queue lỗi, đó là **ngoại lệ đồng bộ**; không tự ghi thêm GI tay trong ERP mà chưa xác minh message và cơ chế phục hồi, vì có nguy cơ duplicate khi queue được xử lý lại.

## 8. Khóa truy vết và quy tắc đối chiếu không làm sai số

### 8.1. Khóa tối thiểu xuyên phân hệ

Không chỉ nối chứng từ bằng **ngày gần nhau và số tiền giống nhau**. Một bộ khóa phù hợp để điều tra thường có:

```text
Source system + client / logical system
+ event ID / correlation ID (nếu giao tiếp)
+ source document type, number, item
+ target document type, number, item
+ company code, fiscal year, posting date
+ material, plant, storage location, batch nếu có
+ partner / customer / supplier và cost object
+ quantity, base unit, currency, tax code, amount
+ reversal/reference/clearing/settlement document
```

**FI accounting document number** cần ghép với **company code và fiscal year**; số billing hoặc material document không tự suy ra toàn bộ định danh FI. Một PO có nhiều GR/IR; một SO có nhiều delivery/billing; và một accounting document có thể có nhiều line items. Khi join nguồn 1-n với nhiều đích 1-n, số tiền có thể bị nhân lên. **Tổng hợp độc lập theo grain trước**, rồi nối bằng reference quan hệ đã được xác minh.

### 8.2. Phân biệt ba loại lệch

| Loại lệch | Biểu hiện | Cách xác minh |
| --- | --- | --- |
| **Lệch số lượng** | GR khác PO/invoice, PGI khác delivery/billing, kiểm kê khác IM | Đồng nhất UoM, document item, movement/reversal, stock type và thời điểm |
| **Lệch giá trị** | Quantity đúng nhưng inventory/COGS/AR/AP/GR-IR sai số | Đọc price unit, currency, valuation, exchange rate, tax và FI lines |
| **Lệch thời điểm/trạng thái** | Vận hành đã xong nhưng FI chưa post, hai bên ở hai kỳ | So event time, posting date, queue status, FI period, reversal và cutoff |

Tài khoản **GR/IR**, **inventory**, **COGS**, **revenue**, **tax**, **AR/AP** và các **clearing accounts** cần được kiểm tra theo **đúng pháp nhân, ledger, currency và kỳ**. Hai bút toán ở hai công ty khác nhau không được bù đơn giản khi làm báo cáo theo company code.

### 8.3. Ví dụ cân bằng định lượng

Với một vật tư và phạm vi kho cố định, không có nghiệp vụ đặc biệt:

**Tồn cuối = tồn đầu + GR hợp lệ + nhập trả/điều chỉnh tăng − GI/PGI hợp lệ − scrap/điều chỉnh giảm ± chuyển loại/chuyển kho thuộc phạm vi.**

Với doanh nghiệp mua bán thông thường, tại cùng kỳ và cùng currency/đối tượng:

- **PO ordered quantity − cumulative accepted GR quantity = open receipt quantity** (phải xét returns/reversals, overdelivery và trạng thái đóng PO thực tế).
- **GR/IR outstanding** được xác định qua **FI line items và clearing**; tổng PO − tổng invoice **không phải** một công thức thay thế đúng cho mọi item.
- **AR outstanding** phải đọc theo invoice, credit memo, receipts, clearing và khoản trả lại; invoice net không tự bằng dư AR.
- **PP production costs** cần đối chiếu order postings, confirmations, receipts, WIP, variance và settlement; không tự lấy lượng GR × giá vật tư để kết luận tổng chi phí sản xuất.

## 9. Thiết kế một kiểm soát hoàn chỉnh: từ trigger đến ngoại lệ

Mỗi kiểm soát quan trọng nên được viết như một quy tắc có thể kiểm tra được:

| Thành phần | Ví dụ C05 — PGI → billing |
| --- | --- |
| **Mục tiêu** | Không xuất invoice theo delivery cho lượng vượt quá lượng có PGI hợp lệ |
| **Trigger** | Trước billing posting và khi chạy batch billing |
| **Phạm vi** | Sales org, company code, billing types dựa delivery, plant/SLoc, item và UoM |
| **Nguồn đầu vào** | Delivery item, PGI/movement & reversals, billed quantities, price/tax, reference |
| **Quy tắc pass** | Lượng billing tích lũy theo reference không vượt lượng PGI có hiệu lực chưa billing, sau quy đổi UoM và điều chỉnh hợp lệ |
| **Quy tắc fail** | Không đủ PGI/reference, billing trùng hoặc value/tax không hợp lệ |
| **Phản ứng** | Chặn billing hoặc route vào exception workflow đúng quyền; không tự tạo chứng từ GI |
| **Bằng chứng** | SO → delivery → PGI → billing + FI doc; log trạng thái, số chênh, reviewer |
| **Owner** | SD Billing; kho xử lý PGI; FI-AR xác minh hạch toán |
| **Đóng ngoại lệ** | Chứng từ điều chỉnh hợp lệ, đối chiếu lại quantity và FI/AR, xác nhận không duplicate |

Quy tắc này chỉ áp dụng **billing dựa delivery** trong phạm vi xác định. Tạo **control catalog** với mã, mục tiêu, tần suất, hệ thống chạy, severity, tolerance, ngoại lệ được phê duyệt và lịch sử test. Tolerance phải có lý do và đối tượng phê duyệt; “cho phép sai một ít” mà không có quy định là rủi ro kiểm soát.

### 9.1. Thiết kế phòng ngừa giao dịch trùng

Ở hệ thống kết nối kênh/OMS/WMS/PSP, kiểm soát truyền tin cần bao gồm:

- **Source event ID hoặc business key duy nhất** theo nguồn và loại nghiệp vụ; ghi dấu đã xử lý và số chứng từ SAP sinh ra.
- **Idempotent processing:** cùng sự kiện retry không tạo thêm GR, GI, SO, billing hay FI posting ngoài ý muốn.
- **Đối chiếu message count và số lượng:** số message nhận, post thành công, pending, failed và rejected; kiểm bằng reference hai chiều.
- **Reversal/cancellation:** nếu source rút lại, phải tạo/cập nhật chứng từ đối ứng đúng nghiệp vụ; không xóa lịch sử để giả vờ chưa từng ghi nhận.
- **Retry có kiểm soát:** sau lỗi cần biết hệ thống đích **đã post hay chưa**; “timeout” không chứng minh posting thất bại.

### 9.2. Phân quyền và phân nhiệm

Các vai trò như **tạo/sửa supplier bank**, **post invoice**, **duyệt thanh toán**, **sửa account determination**, **post stock adjustment**, **hủy billing** và **mở kỳ FI** nên được phân quyền theo nguyên tắc kiểm soát nội bộ. Người tạo dữ liệu nhạy cảm không nên là người duy nhất phê duyệt giao dịch dẫn đến tiền đi ra; các đặc quyền cấp cứu cần audit log và review theo quy định công ty.

Kiểm soát **phân nhiệm (SoD)** và log phê duyệt giúp ngăn sửa cùng lúc nghiệp vụ lẫn kế toán để che sai lệch. Tuy nhiên SoD chỉ hỗ trợ phòng ngừa; vẫn cần đối chiếu số liệu thực tế và xử lý các quyền được cấp ngoại lệ.

## 10. Xử lý ngoại lệ mà không làm mất dấu vết kiểm toán

Nếu kiểm soát phát hiện chênh lệch, quy trình xử lý nên đi qua các bước sau:

1. **Đóng băng định nghĩa phạm vi:** company code, material/plant, partner, document item, UoM/currency, kỳ và cut-off. Lưu kết quả báo cáo ban đầu.
2. **Phân loại sai lệch:** master data, nghiệp vụ, timing, integration, account assignment, valuation, tax hoặc kỳ. Kiểm xem có reversal/partial posting hay document bị giữ.
3. **Tìm điểm bắt đầu sai:** lần chứng từ đầu tiên khác ý định nghiệp vụ; không chỉ nhìn dòng G/L cuối.
4. **Chọn biện pháp có quyền:** điều chỉnh dữ liệu chủ cho giao dịch tương lai; đảo/cancel/repost hoặc lập chứng từ điều chỉnh theo quy định cho giao dịch đã ghi sổ.
5. **Kiểm tác động dây chuyền:** stock, GR/IR, AP, AR, revenue, COGS, CO object, tax, clearing và kỳ báo cáo; tránh “sửa MM xong” nhưng FI vẫn sai.
6. **Đối chiếu lại và ký xác nhận:** chứng từ cũ–mới, reference reversal, saldo sau xử lý, người thực hiện, người duyệt và ngày đóng ngoại lệ.
7. **Bổ sung kiểm soát gốc:** nếu lỗi lặp do master/config/interface, sửa rule/gate tương ứng rồi test kịch bản fail để ngăn tái phát.

**Không tự ý sửa trực tiếp bảng FI/CO hay ghi journal thủ công để bù một chứng từ logistics sai khi chưa xác định nguyên nhân.** Trong một số tình huống adjustment FI là cần thiết và đúng chuẩn, nhưng phải được phê duyệt, có liên kết với chứng từ nguồn, quy tắc thuế và kỳ kế toán; không thay cho xử lý một interface còn pending.

### Ma trận ra quyết định nhanh

| Dấu hiệu | Điểm kiểm trước tiên | Hướng xử lý phù hợp về nguyên tắc |
| --- | --- | --- |
| GR đủ lượng nhưng FI thiếu tồn kho | Material doc, valuation/accounting relevance, posting status | Kiểm loại movement, valuation và kế toán phát sinh trước khi điều chỉnh |
| GR/IR aging tăng | PO history, GR/IR lines, invoice status | Kiểm thiếu invoice, lệch lượng/giá, reversal và clearing |
| Billing có nhưng AR không có | Billing accounting status, company code, FI errors | Sửa nguyên nhân chuyển FI rồi post lại theo quy trình |
| AR có nhưng kênh báo “chưa phát hóa đơn” | Integration acknowledgment và reference | Sửa đồng bộ trạng thái, không tạo invoice trùng |
| PGI đã có, revenue chưa ghi | Billing due/blocked, account determination | Kiểm thiếu billing hoặc FI posting; cảnh báo cutoff |
| Hàng ở QI sau UD | QM lot quantity, stock posting, material document | Hoàn tất stock disposition hợp lệ |
| EWM GI thành công, ERP chưa giảm tồn | Queue, ERP material doc, delivery reference | Xử lý message và xác nhận không duplicate |
| Production variance bất thường | BOM, goods issues, confirmation, order costing | Tìm lỗi quantity/rate/order trước settlement |
| G/L và subledger không khớp | Fiscal period, company code, reconciliation accounts | Kiểm direct posting, posting status và reconciliation |
| Chênh đúng bằng khoản đảo | Reversal/cancellation docs và ngày ghi sổ | Net theo cặp chứng từ trong đúng kỳ và phạm vi |

## 11. Tình huống thực hành: xác định nơi đặt kiểm soát

### 11.1. Đề bài

Một công ty dùng SAP để mua nguyên liệu và bán thành phẩm. Có **hai ca độc lập**; không cộng số liệu của ca A và ca B vào nhau.

**Ca A — MM → FI-AP:** PO đặt **100 đơn vị** nguyên liệu, giá **200.000 VND/đơn vị**, VAT giả định **10%**. Kho thực nhận và post GR **90 đơn vị**. Supplier invoice đề nghị thanh toán **100 đơn vị**; giá và VAT tính theo đơn giá trên. Không có receipt khác, sai giá, chênh tỷ giá hay giảm giá.

**Ca B — SD → FI-AR:** SO đặt **100 thành phẩm**, giá bán trước VAT **500.000 VND/đơn vị**, VAT giả định **10%**, giá vốn **300.000 VND/đơn vị**. Có bằng chứng PGI hợp lệ **80 đơn vị**. Quy trình công ty yêu cầu **delivery-related billing chỉ theo lượng đã PGI**; không có down payment, partial cancellation hoặc ngoại lệ được phê duyệt. Một interface vừa gửi yêu cầu billing **100 đơn vị**.

Yêu cầu:

1. Với **ca A**, tính lượng invoice chưa có GR đối ứng và số giá trị trước thuế/VAT tương ứng; điểm kiểm soát nào phải phát hiện?
2. Với **ca B**, tính lượng billing vượt PGI và tác động doanh thu/thuế/AR sẽ bị ghi tăng nếu invoice 100 được post so với invoice đúng 80.
3. Mỗi ca cần **ba chứng từ/nguồn bằng chứng** nào? Bên nào chịu trách nhiệm phát hiện và bên nào chịu trách nhiệm sửa?
4. Một người đề nghị tạo GR thêm 10 đơn vị ở ca A và PGI thêm 20 đơn vị ở ca B để “cho đủ số đối chiếu”, trong khi hàng chưa thực nhận/xuất. Có nên làm vậy không?
5. Nếu interface báo timeout khi post invoice, vì sao cần kiểm **reference ở hệ thống đích** trước khi retry?

### 11.2. Đáp án tự đối chiếu

| Ca | Lượng sai | Giá trị sai theo giả định | Điểm kiểm soát cần áp dụng |
| --- | ---: | ---: | --- |
| **A** | Invoice vượt GR **100 − 90 = 10 đơn vị** | Net **10 × 200.000 = 2.000.000 VND**; VAT giả định **200.000 VND**; tổng **2.200.000 VND** | **C03:** PO–GR–invoice match và xử lý invoice vượt dung sai |
| **B** | Billing vượt PGI **100 − 80 = 20 đơn vị** | Revenue net **20 × 500.000 = 10.000.000 VND**; VAT **1.000.000 VND**; AR **11.000.000 VND** | **C05:** kiểm billing reference/quantity trước chuyển FI |

**Ca A:** đối chiếu PO history/item, GR material document và supplier invoice status/accounting document. Người mua/kho xác minh hàng thực nhận; AP/MM xử lý invoice hoặc chênh lệch có phê duyệt. Không suy rằng invoice đã post chỉ từ việc nhà cung cấp gửi hóa đơn.

**Ca B:** đối chiếu SO/delivery item, PGI/material document và billing document/accounting status. SD/billing cùng kho xác định lượng thực xuất; FI-AR kiểm bút toán và xử lý sai lệch sau khi chứng từ được sửa hợp lệ.

**Câu 4:** **không tạo GR/PGI khống**. Hai giao dịch sẽ làm sai cả tồn kho lẫn hạch toán tiếp theo. Cần sửa từ chứng từ/nhu cầu nguồn hoặc ghi nhận sự kiện thực tế mới đúng thời điểm.

**Câu 5:** timeout là **trạng thái thông tin không chắc chắn**, không chứng minh hệ thống đích chưa post. Kiểm business key/event ID, số chứng từ SAP và message status trước khi retry; có cơ chế idempotency để không tạo invoice lần hai.

## 12. Checklist triển khai và dấu hiệu hoàn thành

Trước khi chấp thuận một luồng tích hợp sản xuất, kho, mua hoặc bán sang FI/CO, cần trả lời được:

- **Điểm tạo rủi ro:** bước nào sinh nghĩa vụ, doanh thu, chi phí, giá vốn, hàng tồn hoặc khoản clearing? Bước nào chỉ là kế hoạch/thao tác?
- **Dữ liệu nền:** master, valuation, account determination, UoM, currency, tax, company code, cost object đã được duyệt và có kiểm đổi chưa?
- **Cổng trước posting:** thông tin, ngưỡng, block/warning/exception và hành vi khi fail đã được thử chưa?
- **Chứng từ đối ứng:** truy hai chiều theo item từ PO/GR/IR hoặc SO/PGI/billing hoặc PP/QM/WM/EWM đến accounting document được không?
- **Kiểm đúng phạm vi:** hệ thống/client, pháp nhân, kỳ, material/plant, partner, quantity/UoM, currency, stock status và reversal có được xét đúng chưa?
- **Tích hợp:** timeout/retry có idempotency không; queue còn failed/pending, event trùng và source–target unmatched có dashboard và owner không?
- **Đóng kỳ:** GR/IR, unbilled deliveries, AR/AP open items, stock–G/L, WIP/variance và các exception có reconciled hoặc kế hoạch xử lý không?
- **Khả năng kiểm toán:** có log ai nhập, duyệt, post, đảo, sửa master, xử lý lỗi và đối chiếu lại, cùng chứng từ gốc và timestamp không?

**Tiêu chí đạt bài học:** người học có thể chọn một giao dịch vận hành, **vẽ được nguồn → chứng từ → bút toán**, chỉ rõ **mỗi điểm kiểm soát phải ngăn/phát hiện điều gì**, tính được lượng/giá trị ảnh hưởng trong phạm vi giả định, và mô tả được cách sửa có bằng chứng trước khi sai lệch đi vào sổ kế toán hoặc báo cáo kỳ.

