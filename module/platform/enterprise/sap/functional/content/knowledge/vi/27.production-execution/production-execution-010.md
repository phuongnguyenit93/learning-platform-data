# Đối chiếu PP, MM, CO và FI cho cùng một lệnh từ đầu đến cuối

## 1. Mục tiêu: một lệnh sản xuất, bốn góc nhìn phải khớp

Trong nhà máy, **PP** theo dõi lệnh, phiên bản định mức, công đoạn và số lượng xác nhận; **MM** lưu các chuyển động vật tư, thành phẩm và tồn theo lô; **CO** tập hợp chi phí thực tế của lệnh, ghi nhận giá trị nhập thành phẩm, dở dang/chênh lệch và quyết toán; **FI** phản ánh giá trị hạch toán trên sổ cái theo tài khoản, kỳ và tiền tệ. Bốn phân hệ mô tả những mặt khác nhau của **cùng một chuỗi sự kiện**, không phải bốn nguồn số để cộng lại.

Bài nằm trong chương **Thực hiện sản xuất** thuộc **SAP_FUNCTIONAL**. Công việc Functional ở đây là cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Một lệnh chỉ được coi là đối soát xong khi **số lượng, giá trị, trạng thái, kỳ, đối tượng nhận chi phí và chứng từ tham chiếu** đều có thể giải thích.

Sau bài học, người học có thể:

1. Lần từ **production order → BOM/component issue → confirmation/rework/scrap → goods receipt → delivery/goods issue → CO/FI postings → settlement**.
2. Phân biệt **sản lượng đã làm xong, lượng đang chờ tái kiểm, lượng đã GR, tồn thành phẩm và lượng đã giao**.
3. Đối chiếu tồn vật tư theo số lượng và giá trị, tránh ghi trùng material issue khi MES gửi confirmation lặp.
4. Tính đúng **chi phí thực tế, WIP giả định tại mốc giữa kỳ, giá nhập thành phẩm, chênh lệch trước settlement và số dư lệnh sau settlement**.
5. Kiểm chứng tồn lô và giá vốn xuất hàng mà **không tự động phân bổ chênh lệch vào COGS**.
6. Xây dựng test matrix PP–MM–CO–FI và hồ sơ bằng chứng đủ để một người khác tái lập.

### Dữ liệu thực hành được sử dụng

**PRACTICE_CONTEXT_ID: nha-may**; tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhà máy **NM01**, tháng **06/2026**, múi giờ Việt Nam. Bài lấy **nhánh lắp ráp và đối chiếu lô của lệnh MO-06**, kèm nhật ký kho thành phẩm ngày 17/06 và kiểm tra truy xuất lô liên quan trực tiếp.

Các nhánh **SO-M6**, **mẻ ME-20**, **MX-01/PM-22**, nhập vòng **IQ-06** và **thu hồi TH-14/INV-14** là những tình huống độc lập; **không cộng** số lượng, giá bán, chi phí bảo trì hoặc chứng từ của các nhánh đó vào sổ MO-06. Toàn bộ giá trị dưới đây là **đồng**, bỏ qua thuế, các mã trong tình huống là định danh bài tập.

> **Giới hạn SAP:** Movement type 261/101/601, đối tượng cost settlement, WIP calculation và FI account determination thường gặp nhưng còn tùy loại lệnh, valuation, price control, sản phẩm, SAP ERP/ECC hay S/4HANA, Material Ledger và cấu hình thực tế. Các định khoản sau đây trình bày **bản chất kế toán giả định** của ca, không phải kết luận mọi hệ thống có cùng tài khoản hoặc tự ghi cùng thời điểm.

## 2. Chốt phạm vi và bộ số liệu gốc của MO-06

| Thuộc tính | Dữ kiện đã được cấp |
|---|---|
| Production order | **MO-06**, phát hành **14/06/2026** |
| Thành phẩm | **V6**, mục tiêu **100 bộ** |
| BOM áp dụng cho MO-06 | **B1**: 1 thân và **2 vòng G1/bộ**; hiệu lực tới hết **14/06** |
| Phê duyệt giữ BOM | **EC-06**, ký **13/06**, cho phép MO-06 dùng B1 |
| BOM thay thế từ 15/06 | **B2** dùng **2 vòng G2/bộ** thay G1, áp dụng cho lệnh mới |
| Lệnh đối chứng | **MO-07**, phát hành 15/06, **10 bộ**, dùng B2 cần **10 thân và 20 G2**; chỉ kiểm tra phiên bản ở **bản sao**, không lấy hàng MO-06 |
| Giá vật tư | Thân **50.000 đồng/cái**; vòng G1 **5.000 đồng/cái** |
| Tồn vật tư ban đầu nhánh chính | **105 thân** và **220 vòng G1**; không có giao dịch khác |
| Cấp phát 14/06 | **100 thân**, **200 vòng G1 lô G-14** |
| Chi phí phát sinh 14/06 | Nhân công **1.000.000**, chi phí chung **500.000** |
| Kết quả 15/06 | **90 bộ đạt**, **6 bộ chờ làm lại**, **4 bộ loại**; cả **100 bộ** đã qua lắp ráp |
| Cấp phát làm lại 16/06 | **6 vòng G1 lô G-16**, thay 6 vòng cũ; nhân công làm lại **120.000** |
| Tái kiểm 17/06 | Trong 6 bộ làm lại: **5 đạt, 1 loại** |
| Nhập kho 17/06 | **95 bộ tốt**; giá chuẩn nhập **75.000 đồng/bộ** |
| Giao hàng 17/06 | Xuất **30 bộ** từ nhóm 90 đạt lần đầu cho **KH-06**, chứng từ giao **PX-06** |
| Settlement của bài thử | Chuyển đủ chênh lệch **525.000 đồng** tới **đối tượng nhận đã duyệt**; số dư lệnh về **0** |

**Quan trọng:** Tình huống gốc không cung cấp **giá bán hoặc invoice FI** cho PX-06 trong nhánh chính. Ta có thể tính **giá vốn theo giá chuẩn** nhưng **không được tự tính doanh thu hoặc AR** bằng giá bán của nhánh thu hồi độc lập.

## 3. Bản đồ chứng từ và dòng giá trị từ đầu đến cuối

~~~mermaid
flowchart TD
    A["EC-06 + BOM B1 / MO-06 phát hành 14/06"] --> B["PP: order components 100 thân, 200 G1"]
    B --> C["MM: cấp phát 100 thân + 200 G-14"]
    C --> D["CO: 6.000.000 chi phí vật tư ban đầu"]
    E["PP: xác nhận 90 đạt / 6 chờ làm lại / 4 loại ngày 15"] --> F["PP/MES: CF-16, 6 làm lại; chỉ nhận một lần"]
    F --> G["MM: cấp thêm 6 G-16; CO: vật tư + nhân công làm lại"]
    G --> H["QM/PP: 5 đạt + 1 loại ngày 17"]
    H --> I["MM: GR 95 bộ V6 theo giá chuẩn"]
    I --> J["FI/CO: 95 x 75.000 = 7.125.000"]
    I --> K["SD/LE: PX-06 / PGI 30 bộ từ nhóm đạt lần đầu"]
    K --> L["FI: COGS chuẩn 2.250.000; FG tồn 65 bộ"]
    D --> M["CO: Actual order cost 7.650.000"]
    G --> M
    N["Nhân công 1.000.000 + overhead 500.000"] --> M
    M --> O["CO: variance 525.000 trước settlement"]
    J --> O
    O --> P["Settlement 525.000 tới receiver được duyệt, order balance 0"]
~~~

Sơ đồ là **dòng đối soát logic**, không yêu cầu tất cả sự kiện đồng thời hay mỗi mũi tên tạo một chứng từ FI riêng. Chẳng hạn **picking PK-06** có thể là bước kho chưa làm giảm stock có giá trị, trong khi **PGI GI-06** mới là sự kiện xuất hàng cần kiểm chứng material/FI posting theo thiết kế.

### 3.1. Các lớp đối tượng phải giữ riêng

| Lớp | Đối tượng | Khóa truy xuất tối thiểu |
|---|---|---|
| **PP/master** | MO-06, BOM B1, EC-06, operations/reservations | Production order, component/operation item, version/change reference |
| **MES/confirmation** | CF-16 và confirmation các công đoạn | External event/correlation ID, order, operation, time, confirmation reference |
| **MM vật tư** | Material issue 100 thân, 200 G-14 và 6 G-16 | Material document/year/item, movement, material–plant–batch |
| **QM và yield** | Kết quả 90 + tái kiểm 5, scrap 4 + 1 | Inspection/confirmation reference, batch, yield/scrap, decision status |
| **MM thành phẩm** | GR 95 bộ, tồn lô, PGI 30 theo PX-06 | GR/PGI material document/year/item, finished material, batch, delivery |
| **CO** | Cost element/GL, order cost, receipt credit, variance, settlement | Production order, controlling object, cost element, fiscal period, settlement document |
| **FI** | Raw material/inventory/COGS/variance postings | Accounting document + company code + fiscal year + ledger/line item |

**Không nối bằng ngày 17/06 hay vật tư V6 đơn lẻ** rồi cộng số: một operation có nhiều confirmations, một material document có nhiều items, một lệnh có nhiều lần issue/GR/reversal. Quan hệ thường là **1:n** và cần **signed quantity** cùng original/reversal references.

## 4. Kiểm tra BOM, change control và điều kiện phát hành

### 4.1. MO-06 phải giữ B1 dù lịch chuyển BOM là 15/06

**B1** có hiệu lực tới hết **14/06** và MO-06 được phát hành **14/06**; **EC-06** đã được ký **13/06** để giữ B1 cho MO-06. **B2** từ **15/06** áp dụng lệnh mới, thay **2 G1** bằng **2 G2**. Việc BOM master đổi ngày hiệu lực **không phải bằng chứng** production order đã release tự thay components hoặc tự dùng B2.

| Đối tượng | Ngày | Cấu trúc được yêu cầu | Đánh giá |
|---|---|---|---|
| **MO-06** | Release 14/06 | **100 thân + 200 G1**, BOM **B1**, EC-06 | **Đúng nhánh chính** |
| **MO-07** | Release 15/06 | **10 thân + 20 G2**, BOM **B2** | **Chỉ lệnh đối chứng trên bản sao** |

Kiểm tra **order component list thực tế**, BOM usage/alternative, validity date, change number, order release status và reservation, không kết luận từ BOM master hiện tại. Trong hệ thống thực, nếu BOM, routing hoặc material data thay đổi sau khi order được tạo, cần xác định **thời điểm nổ BOM, chính sách reread master data và quyền thay đổi lệnh đã release**.

### 4.2. Preflight trước khi cấp phát

- MO-06 tồn tại, không bị hủy/technical closure và ở trạng thái cho phép material issue.
- Order quantity **100 bộ**; BOM/order component kế hoạch gồm **100 thân và 200 G1**, không có G2 trên MO-06.
- Vật tư đúng **material, plant, storage location và batch**; tồn trước cấp phát là **105 thân, 220 G1**.
- Các operation, hoạt động nhân công và overhead có thiết kế tập hợp chi phí vào **đúng order MO-06**.
- Kỳ posting, valuation/account determination và quyền của người giao dịch đáp ứng yêu cầu.

Không nên xóa/tạo lại order chỉ để đổi phiên bản BOM nếu đã có goods movements và cost postings: phải đánh giá impact, reversal/reference và phê duyệt.

## 5. Đối chiếu cấp phát vật tư: PP reservation → MM → CO/FI

### 5.1. Ngày 14/06: cấp phát theo B1

| Vật tư | Tồn đầu | Issue ngày 14 | Đơn giá | Giá trị issue | Tồn còn |
|---|---:|---:|---:|---:|---:|
| **Thân** | **105 cái** | **100 cái** | 50.000 | **5.000.000** | **5 cái** |
| **Vòng G1, lô G-14** | Tổng G1 ban đầu **220 vòng** | **200 vòng** | 5.000 | **1.000.000** | Tổng G1 **20 vòng** |

Lượng issue phải kiểm tra ở **material document đã post**, không lấy số reservation hoặc picking request làm số thực tế. Với lệnh sản xuất trong mô hình IM thông thường, movement **261** thường dùng cho goods issue tới order, nhưng phải đọc **movement type của chứng từ thực tế**; không mặc định mọi phương án backflush/EWM ghi 261 theo cùng đường đi.

Trong ca này, vật tư issue 14/06 tạo **6.000.000 đồng** giá trị vật tư được tập hợp vào order theo mô hình định giá được giả định. Kiểm tra FI inventory giảm và CO order debit tương ứng, nhưng **không cộng lại FI và CO** như hai khoản chi phí khác nhau.

### 5.2. Ngày 16/06: cấp thêm sáu vòng G-16 để làm lại

Mỗi bộ làm lại cần thay **một vòng cũ**. Sáu bộ làm lại dùng thêm **6 G1 lô G-16**:

~~~text
G1 issued 14/06 (G-14):       200 vòng x 5.000 = 1.000.000 đồng
G1 issued 16/06 (G-16):         6 vòng x 5.000 =    30.000 đồng
G1 issued total:              206 vòng           1.030.000 đồng

Initial G1 stock:             220 vòng
Minus all issued:             206 vòng
Ending G1 stock:               14 vòng
~~~

**Phiếu cấp 6 vòng đã ghi riêng** phải được kiểm tra theo material document/reference. Khi confirmation **CF-16** về hoặc bị gửi lặp, **không xuất lại sáu vòng lần nữa** chỉ vì một event MES được nhận thêm.

### 5.3. Đối soát toàn bộ tồn nguyên vật liệu

| Chỉ tiêu | Thân | Vòng G1 |
|---|---:|---:|
| Tồn ban đầu | **105** | **220** |
| Xuất ban đầu 14/06 | **100** | **200** |
| Xuất bổ sung 16/06 | **0** | **6** |
| **Tổng issue MO-06** | **100** | **206** |
| **Tồn cuối** | **5** | **14** |
| Giá trị issued | **5.000.000 đồng** | **1.030.000 đồng** |
| Giá trị tồn cuối | **250.000 đồng** | **70.000 đồng** |

Tổng **giá trị vật tư đầu kỳ** = 105 × 50.000 + 220 × 5.000 = **6.350.000 đồng**. Tổng **issue tới MO-06** = **6.030.000 đồng**. Tồn cuối vật tư = **320.000 đồng**. Phương trình kiểm tra **6.350.000 − 6.030.000 = 320.000 đồng** đúng với giả định không có giao dịch khác.

### 5.4. 206 vòng đã đi đâu?

Theo tình huống, **206 vòng G1 đã xuất** cần được giải thích như sau:

| Nơi kết thúc | Số vòng | Cách đối chiếu |
|---|---:|---|
| Nằm trên **95 bộ tốt** | **190** | 95 × 2 vòng |
| Nằm trên **5 bộ phế** | **10** | 5 × 2 vòng |
| **Sáu vòng cũ bị tháo bỏ** khi làm lại | **6** | Theo biên bản rework/tháo bỏ |
| **Tổng** | **206** | **190 + 10 + 6** |

Đây là **đối soát vật lý của case**. Nếu doanh nghiệp thực tế thu hồi sáu vòng tháo bỏ về stock có giá trị, cần chứng từ movement và một kịch bản khác; **không tự cộng sáu vòng tháo bỏ vào tồn khả dụng**. Cũng không ghi 206 vòng thành **206 vòng trên thành phẩm đạt** vì 6 đã bị tháo.

## 6. PP confirmation: sản lượng, rework, scrap và WIP

### 6.1. Ngày 15/06: 100 bộ qua lắp ráp, chưa phải 100 thành phẩm tốt

| Trạng thái sau lắp ráp 15/06 | Số bộ | Ý nghĩa |
|---|---:|---|
| **Đạt lần đầu** | **90** | Đã hoàn tất công đoạn, **đang chờ nhập kho** |
| **Chờ làm lại/tái kiểm** | **6** | Chưa được coi là thành phẩm đạt để nhập kho thêm |
| **Loại** | **4** | Scrap ở bước đánh giá đầu |
| **Tổng đã qua công đoạn** | **100** | 90 + 6 + 4; không phải 100 GR |

Điểm kiểm thử quan trọng: **PP confirmation quantity, inspection result và MM goods receipt không đồng nhất**. Nếu 90 bộ đã hoàn thành nhưng còn **chờ GR**, không được ghi chúng là **90 bộ tồn thành phẩm có giá trị đã nhập kho** khi chưa có material document. Cũng không dùng 6 bộ chờ làm lại để thổi phồng yield tốt.

### 6.2. WIP tại 15/06 chỉ là phép định giá giản lược của tình huống

Bài giả định giá vật tư đã cấp **60.000 đồng/bộ** theo BOM B1:

~~~text
Material unit cost by B1 = 1 thân x 50.000 + 2 G1 x 5.000
                         = 60.000 đồng/bộ

Rework pending 15/06     = 6 bộ
Simplified WIP valuation = 6 x 60.000 = 360.000 đồng
~~~

**360.000 đồng** này là **giá trị dở dang tại mốc kiểm thử**, thuộc phần chi phí vật tư **đã xuất**; **không cộng thêm 360.000** vào tổng chi phí lệnh 7.650.000 đồng. Phép tính không phải phương pháp WIP mặc định của SAP: WIP ở triển khai thật phụ thuộc **results analysis, status, cost-element mapping, period-end closing và ledger/accounting policy**.

90 bộ đạt lần đầu tại 15/06 là **hoàn tất chờ GR**; tình huống không cho phép kết luận FI đã nhận đủ thành phẩm ngay ngày 15. **WIP 6 bộ** cũng không tự phát sinh FI journal nếu chưa có job/bút toán dở dang tương ứng.

### 6.3. Ngày 16/06: làm lại sáu bộ, ghi nhận một lần

Lệnh **MO-06** có confirmation làm lại **CF-16**:

| Mốc giờ Việt Nam ngày 16/06 | Sự kiện | Kết quả được phép |
|---|---|---|
| **14:00** | MES ghi CF-16 tại nguồn | Một xác nhận **6 bộ làm lại** |
| **14:20** | CF-16 tới SAP ERP | Ghi nhận **một lần** và liên kết order/operation |
| **14:25** | Cùng CF-16 được gửi lại | **Không được nhân đôi** xác nhận, issue hoặc chi phí |

Thông tin kinh tế đúng là **sáu bộ được xử lý làm lại**, **sáu vòng G-16 thay thế đã có phiếu cấp riêng**, **120.000 đồng nhân công làm lại**. Tại hết ngày 16, sáu bộ vẫn **chờ tái kiểm tới ngày 17/06**; không được tự cộng sáu bộ vào GR thành phẩm trước kết quả chất lượng.

**Ba cơ chế chống trùng phải tách riêng:**

1. **Event idempotency:** CF-16 có khóa nguồn; hai lần truyền 14:20 và 14:25 chỉ sinh một business confirmation được chấp nhận.
2. **Material issue reference:** sáu vòng G-16 có **material document riêng**; nếu interface có backflush, phải nhận biết phần đã issue và không cấp thêm sáu vòng vì một confirmation lặp.
3. **Cost trace:** chi phí làm lại **120.000 đồng** chỉ phát sinh một lần; không nhân đôi activity/confirmation posting.

Trong triển khai thật, một cờ “message processed” không đủ nếu ERP đã commit nhưng phản hồi MES bị mất. Cần kiểm tra **target confirmation/document, source event ID, correlation key và lịch sử retry**.

### 6.4. Ngày 17/06: tái kiểm và kết quả cuối

Từ **6 bộ chờ làm lại**, tái kiểm **5 đạt, 1 loại**. Tổng cuối:

~~~text
Good first-pass                         90 bộ
Good after rework                        5 bộ
Total good output                       95 bộ

Scrap first-pass                         4 bộ
Scrap after rework                       1 bộ
Total scrap                              5 bộ

100 processed = 95 good + 5 scrap
Final pending rework / simplified WIP    0 bộ
~~~

**Không cộng “6 rework” thành 6 bộ sản xuất thêm**. Sáu bộ đó đã nằm trong **100 bộ qua lắp ráp ban đầu**; đây là một vòng xử lý bổ sung, kết quả là **5 đạt và 1 loại**, không phải 106 bộ sản xuất.

## 7. MM thành phẩm: GR, picking, PGI và tồn cuối

### 7.1. Chỉ nhập 95 bộ tốt sau kết quả tái kiểm

Theo dữ liệu, **toàn bộ 95 bộ tốt** được GR ngày **17/06**. Giá nhập chuẩn là **75.000 đồng/bộ**:

~~~text
Good output posted as FG GR     = 95 bộ
Standard receipt price         = 75.000 đồng/bộ
Finished goods GR value        = 95 x 75.000
                               = 7.125.000 đồng
~~~

Đối chiếu **PP good yield = 95** với **MM valuated FG receipt = 95** theo chứng từ thực. Không lấy 90 bộ đạt lần đầu đã chờ GR vào ngày 15 để tính thêm một lần **90 + 95**. Không nhập 5 bộ phế hoặc 6 bộ chờ làm lại thành hàng tốt.

### 7.2. Nhật ký kho thành phẩm ngày 17/06

Theo mốc của ca chính NM-06:

| Tác vụ | Khoảng thời gian, giờ Việt Nam | Lượng | Chức năng cần tách |
|---|---|---:|---|
| **IN-06** | **08:00–08:30** | **95 bộ** | Xác nhận nhập kho thành phẩm |
| **PK-06** | **09:00–09:15** | **30 bộ** | Picking cho PX-06 |
| **PK-06 lặp** | **09:16** | **Không tăng thêm** | Chống ghi nhận hai lần cùng picking |
| **GI-06** | **09:20–09:30** | **30 bộ** | Xuất hàng cho PX-06 |

Nếu cần kiểm tra tốc độ từng tác vụ từ dữ kiện này:

~~~text
IN-06: 95 bộ / 0,5 giờ      = 190 bộ/giờ
PK-06: 30 bộ / 0,25 giờ     = 120 bộ/giờ
GI-06: 30 bộ / (10/60 giờ)  = 180 bộ/giờ
~~~

**Không cộng 95 + 30 + 30 để thành 155 bộ sản xuất.** Một lượng 30 bộ trải qua **picking rồi PGI**, không phải hai lần xuất hàng. Chứng từ có giá trị giảm tồn phải lấy từ **goods issue được post**, không suy từ task/picking đã hoàn thành.

### 7.3. Tồn thành phẩm và giá vốn xuất kho

Lô xuất **PX-06** gồm **30 bộ từ 90 bộ đạt lần đầu**, không lấy từ 5 bộ đạt sau làm lại:

| Dòng đối soát | Lượng | Đơn giá chuẩn | Giá trị |
|---|---:|---:|---:|
| GR 17/06 | **95 bộ** | 75.000 | **7.125.000 đồng** |
| PGI theo PX-06 | **30 bộ** | 75.000 | **2.250.000 đồng COGS** |
| **Tồn thành phẩm cuối** | **65 bộ** | 75.000 | **4.875.000 đồng** |

Kiểm tra cả lượng và giá trị:

~~~text
Quantity: 95 - 30 = 65 bộ
Value:    7.125.000 - 2.250.000 = 4.875.000 đồng
~~~

Tình huống quy định **chưa phân bổ chênh lệch chi phí 525.000 vào COGS**. Vì vậy, khi kiểm tra giá vốn xuất 30 bộ, giữ **2.250.000 đồng theo giá nhập chuẩn**, không tùy ý tính lại COGS theo chi phí thực tế trung bình của lệnh.

### 7.4. Truy lô G-16 để không khoanh vùng sai hàng đã giao

Để kiểm tra khả năng truy xuất, có thể gắn **TP-14** cho 90 bộ đạt lần đầu và **TP-16** cho 5 bộ đạt sau làm lại. Khi PX-06 xuất 30 bộ **từ nhóm đạt lần đầu**:

| Phân đoạn thành phẩm | Đã xuất cho KH-06 | Còn trong kho |
|---|---:|---:|
| **TP-14, 90 bộ đạt lần đầu** | **30** | **60** |
| **TP-16, 5 bộ đạt sau làm lại** | **0** | **5** |
| **Tổng** | **30** | **65** |

Nếu chỉ **lô linh kiện G-16 lỗi**, phạm vi điều tra theo dữ kiện là **5 bộ tốt TP-16 đang ở kho và 1 bộ đã bị loại**, **không phải 30 bộ PX-06 đã xuất**. Đây là kiểm tra **traceability có điều kiện**; không kích hoạt nhánh thu hồi TH-14 hoặc các khoản credit memo của nhánh khác để sửa số trong bài.

## 8. CO: tập hợp đúng từng khoản chi phí lên MO-06

### 8.1. Actual cost không phải chỉ giá vật tư trên BOM

| Khoản mục | Nguồn nghiệp vụ | Phép tính | Chi phí MO-06 |
|---|---|---|---:|
| Thân cấp phát | MM material issue tới order | 100 × 50.000 | **5.000.000** |
| G1 lần đầu, lô G-14 | MM material issue 14/06 | 200 × 5.000 | **1.000.000** |
| G1 thay thế, lô G-16 | MM material issue 16/06 | 6 × 5.000 | **30.000** |
| Nhân công lắp ráp ban đầu | PP/CO activity/cost posting | Theo đề bài | **1.000.000** |
| Chi phí chung | CO overhead theo đề bài | Theo đề bài | **500.000** |
| Nhân công làm lại | PP/CO activity confirmation CF-16 | Theo đề bài | **120.000** |
| **Tổng actual debits** | **Chỉ chi phí của MO-06** | | **7.650.000** |

Giá trị đối soát theo nhóm:

~~~text
Direct materials = 5.000.000 + 1.000.000 + 30.000 = 6.030.000
Labor/activities = 1.000.000 +   120.000          = 1.120.000
Overhead         =   500.000
Actual order cost                              = 7.650.000 đồng
~~~

CO có thể tập hợp activity allocations từ cost center, overhead calculation hoặc actual goods movements theo cost element/GL. Đừng giả định **nhân công 1.120.000 đồng** luôn được post trực tiếp bằng một bút toán FI payroll ở cùng ngày. Cần phân biệt **CO receiver MO-06**, sender cost center và quy tắc phân bổ, tránh cộng lại chứng từ FI và CO của cùng chi phí.

### 8.2. Kiểm tra chi phí làm lại chỉ một lần

Nếu confirmation **CF-16 14:25** bị tính thêm một lần, một hoặc nhiều triệu chứng có thể xuất hiện:

- Rework quantity bị đếm **12** thay vì **6**.
- Chi phí activity bị tăng thêm **120.000** nếu posting trùng nhân công.
- Nếu backflush/issue bị lặp, vòng G1 tăng thêm **6 × 5.000 = 30.000**.
- Tổng chi phí order bị đội lên, variance và tồn vật tư không còn theo dữ liệu.

Tùy hệ thống, duplicate confirmation **không nhất thiết** tự tạo cả hai side effects; phải đọc actual confirmation, issue reference và CO line items để biết **đã lặp phần nào**, rồi xử lý đúng chứng từ trùng bằng reversal/correction được phép.

**Oracle ca chính:** chỉ **6** bộ làm lại, chỉ **6** vòng bổ sung có material document, chỉ **120.000** nhân công làm lại. Nếu bản sao kiểm thử cố tình nhận cùng CF-16 hai lần, actual sau retry phải **giữ đúng các số này**.

## 9. Từ tổng chi phí đến giá trị thành phẩm, variance và settlement

### 9.1. Cost bridge của MO-06 trước quyết toán

Lệnh có **7.650.000 đồng** actual costs. GR **95 bộ** ở **75.000 đồng/bộ** làm phát sinh giá trị nhập chuẩn **7.125.000 đồng**. Chênh lệch bất lợi:

~~~text
MO-06 actual production cost             7.650.000 đồng
Minus FG receipt credit                 -7.125.000 đồng
------------------------------------------------------
Unfavorable variance before settlement    525.000 đồng
~~~

Cách nhìn **CO order balance đơn giản hóa**:

| Loại dòng | Nợ (debit) order | Có (credit) order |
|---|---:|---:|
| Raw material issues | **6.030.000** | — |
| Labor/activity postings | **1.120.000** | — |
| Overhead | **500.000** | — |
| FG receipt 95 × 75.000 | — | **7.125.000** |
| **Trước settlement** | **7.650.000** | **7.125.000** |
| **Số dư cần xử lý** | **525.000 đồng bất lợi** | |

**525.000 đồng không phải toàn bộ COGS**, cũng không phải “giá trị scrap” được định giá tự động bằng một phương pháp chung. Nó là **chênh lệch tổng hợp** theo giả định định giá của ca; việc hệ thống SAP thật phân tách variance theo loại và chuyển tới tài khoản/đối tượng nào phụ thuộc costing variant, settlement rule, price control và close process.

### 9.2. Settlement và điều kiện kết thúc lệnh

Theo bài thử, chuyển đủ **525.000 đồng** đến **đối tượng nhận chênh lệch đã được duyệt** để số dư lệnh về **0**. Minh họa theo bản chất CO:

~~~text
Balance before settlement = 7.650.000 - 7.125.000
                          = 525.000 đồng

Settlement to approved receiver = 525.000 đồng
Order residual balance after settlement = 0 đồng
~~~

Chỉ có thể kết luận **order balance = 0** sau khi đã xác nhận settlement document, receiver, fiscal period, cost elements và rằng **chính 525.000** được chuyển một lần. Không tự gán receiver là **COGS**, **tồn thành phẩm** hay **bảo trì**: ca chỉ nêu **đối tượng nhận đã duyệt**.

**Không phân bổ lại 525.000 vào tồn 65 hoặc giá vốn 30** trong phép đối chiếu đã cho. Các số **4.875.000 tồn FG** và **2.250.000 giá vốn xuất** vẫn dựa trên **75.000 đồng/bộ** trước mọi báo cáo phân bổ khác. Nếu doanh nghiệp có actual costing/Material Ledger hay báo cáo quản trị sau phân bổ, cần một lớp đối soát **riêng**, không ghi đè kết quả của ca.

### 9.3. WIP giữa kỳ và variance cuối kỳ là hai thời điểm khác nhau

| Mốc | Kết quả giải thích | Tránh sai |
|---|---|---|
| **15/06** | 6 bộ chờ làm lại, **WIP minh họa 360.000 đồng** theo vật tư | Không cộng 360.000 vào order actual cost |
| **16/06** | 6 bộ đã làm lại nhưng **chờ tái kiểm** | Không coi rework confirmation là FG GR |
| **17/06** | 95 bộ tốt GR, 5 scrap, **0 bộ chờ làm lại** | Không giữ WIP 360.000 cuối kỳ |
| **Trước settlement** | **525.000 đồng** variance bất lợi | Không gọi variance này là WIP |
| **Sau settlement** | Chuyển đủ 525.000, **order balance 0** | Không settle lặp và không trộn receiver vào COGS nếu chưa được duyệt |

Phần tính WIP theo 6 × 60.000 là **đề bài giản lược**, không phải công thức kết chuyển WIP FI mặc định. Một doanh nghiệp có thể chạy period-end WIP/variance khác nhau tùy order status, Results Analysis và định giá; cần đối soát theo cấu hình thật.

## 10. FI: đối chiếu tài khoản và giá trị, không đếm hai lần

### 10.1. Bản chất kế toán cần kiểm chứng

Với giả định hàng tồn/GR được định giá và các sự kiện đã post đúng:

| Sự kiện | Tác động giá trị về bản chất | Phạm vi định khoản thực tế cần xác minh |
|---|---|---|
| **Issue 100 thân + 206 G1** | Giảm raw material inventory **6.030.000**; giá trị vật tư vào production order | GL inventory, cost element/CO order, material doc và accounting doc |
| **Activity labor 1.120.000** | Order nhận giá trị nhân công/hoạt động | CO allocation sender/receiver, GL nếu áp dụng, không nhân đôi chi phí |
| **Overhead 500.000** | Order nhận overhead theo quy tắc | Overhead cost element, period và calculation basis |
| **GR 95 bộ** | Tăng FG inventory theo chuẩn **7.125.000**; order nhận credit tương ứng | FG inventory/production order clearing hoặc offset theo design |
| **PGI 30 bộ PX-06** | Giảm FG inventory **2.250.000**, ghi giá vốn theo giá chuẩn ca | Delivery/material document, FI COGS và inventory GL |
| **Settlement variance 525.000** | Order được giải số dư, receiver nhận chênh lệch được duyệt | Settlement/FI or CO postings, ledger, receiver; tùy cấu hình |

**Không ghi một dòng “COG S 7.650.000” chỉ vì actual cost của lệnh bằng 7.650.000.** CO tập hợp toàn bộ chi phí tạo **95 bộ đạt** và **5 bộ phế**; trong thời điểm này chỉ **30 bộ** được PGI nên COGS theo case là **2.250.000 đồng**, các giá trị khác nằm ở inventory và chênh lệch/sổ chi phí theo mô hình.

### 10.2. Ba phương trình phải cùng đúng

**(A) Vật tư trực tiếp**

~~~text
Opening raw material value      6.350.000
Less raw material issue        -6.030.000
Closing raw material value        320.000 đồng
~~~

**(B) Thành phẩm ở giá chuẩn**

~~~text
Finished goods GR               7.125.000
Less PGI/COGS                   -2.250.000
Finished goods remaining        4.875.000 đồng
~~~

**(C) Đối tượng sản xuất**

~~~text
Order costs                     7.650.000
Less FG receipt                -7.125.000
Before settlement balance         525.000
Less settlement to receiver       -525.000
After settlement balance                0 đồng
~~~

Các phương trình cùng tồn tại nhưng **không được cộng tổng A + B + C** để ra “chi phí nhà máy”: A và B là cầu nối biến động inventory, C là cost-object bridge của chính các sự kiện. Một expense/credit có thể xuất hiện trong nhiều góc nhìn hệ thống.

### 10.3. Sổ FI khớp giá trị mà vẫn có thể sai tài khoản

Nếu **material document** đúng 100 thân nhưng **FI line item** vào nhầm GL hoặc profit center, sự kiện PP/MM có thể đúng trong khi accounting determination sai. Ngược lại, FI ghi đúng **6.030.000** inventory credit nhưng không nối được tới MO-06 hoặc thiếu batch của 6 G-16 thì không đủ chứng minh truy vết nguồn.

Checklist đối chiếu FI:

- **Company code, plant/valuation area, ledger, fiscal period, document currency/local currency** đúng.
- Material document number/year/item khớp accounting reference và movement.
- GL/khoản mục expense, inventory, COGS, price difference/variance được mapping theo design đã duyệt.
- Debit/credit sign và reversal được tính **ròng**; không đếm original và reversal như hai giao dịch độc lập.
- Không lấy **GR 95** rồi cộng với **GI 30** làm tăng 125 bộ thành phẩm.
- Nếu một job costing/settlement chạy lặp, dùng settlement references để bảo vệ khỏi ghi nhận **525.000** hai lần.

## 11. Hồ sơ kiểm chứng theo từng thời điểm

| Ngày / giờ Việt Nam | PP và chất lượng | MM stock/movement | CO/FI cần đối soát |
|---|---|---|---|
| **13/06** | EC-06 được phê duyệt | Chưa có issue từ EC-06 | Không nhận là chi phí thực tế chỉ vì duyệt change |
| **14/06** | MO-06 release, BOM B1 | Issue 100 thân, 200 G-14 | Vật tư **6.000.000**, activity **1.000.000**, overhead **500.000** |
| **15/06** | 90 đạt, 6 chờ làm lại, 4 loại | 90 đạt đang chờ GR, chưa khẳng định FG inventory | WIP minh họa **360.000** nằm trong chi phí đã cấp |
| **16/06 14:00** | MES tạo CF-16 | Phiếu 6 G-16 thuộc dòng issue riêng | Rework labor **120.000** một lần |
| **16/06 14:20** | ERP nhận confirmation CF-16 | Đối chiếu phiếu G-16 không cấp lặp | Chỉ một confirmation/cost |
| **16/06 14:25** | Event CF-16 gửi lặp | **Không** thêm 6 vòng | **Không** thêm 120.000 |
| **17/06 – tái kiểm** | 5 đạt, 1 loại; good 95, scrap 5 | Chỉ 95 bộ được nhập FG | Order actual **7.650.000** |
| **17/06 08:00–08:30** | Không phải xác nhận yield mới | IN-06 nhận **95** | FG receipt credit **7.125.000** |
| **17/06 09:00–09:16** | Không tạo output mới | PK-06 30 và retry không tăng | Không tạo COGS lần hai chỉ vì picking lặp |
| **17/06 09:20–09:30** | Không thay kết quả 95 bộ tốt | GI-06 xuất **30** theo PX-06 | COGS **2.250.000**, FG tồn **4.875.000** |
| **Quyết toán theo bài thử** | Order không còn dở dang | Tồn vật tư/FG không tự thay đổi | Variance **525.000** chuyển receiver được duyệt, balance **0** |

Ghi rõ ngày snapshot khi đối chiếu: **15/06** có thể báo còn WIP 6 bộ và không có FG GR 95; **17/06** sau goods receipt và PGI mới có tồn FG 65. So hai báo cáo khác mốc nhưng không giữ timestamp sẽ dẫn tới nghi ngờ sai dữ liệu giả.

## 12. Các tình huống lỗi điển hình và cách phân tích

| Triệu chứng | Nguyên nhân cần điều tra | Bằng chứng ưu tiên |
|---|---|---|
| MO-06 hiển thị G2 sau ngày 15/06 | BOM B2 được xác định lại lên lệnh cũ trái EC-06 | BOM B1/B2, change EC-06, release date và order component snapshot |
| Issue 100 thân nhưng FI có giá trị khác 5.000.000 | Giá/valuation/account determination hoặc posting khác | Material doc, quantity, price control, FI line items |
| G1 cuối kho không phải 14 | Double issue G-16, sai batch, missing reversal hoặc có movement ngoài case | Material documents G-14/G-16, 206 issued net |
| CO rework labor 240.000 | CF-16 gửi lặp, posting activity bị ghi hai lần | Event 14:00/14:20/14:25, confirmation và CO line items |
| MO-06 xuất 212 vòng G1 | Sáu vòng rework bị backflush thêm lần nữa | Original issue 6 G-16, confirmation/retry reference |
| 96 bộ tốt/4 scrap sau 17/06 | Đếm cả sáu rework là tốt hoặc bỏ một bộ loại | PP/QM results 90+5 tốt, 4+1 scrap |
| GR 90 ngày 15 và GR 95 ngày 17 | Nhập trùng 90 bộ đã hoàn tất chờ GR | Material docs original/reversal, 95 net total GR |
| Tồn FG 95 sau PX-06 | Picking/GI chưa post hoặc sai stock/batch | GI-06, PGI status, material document, FI COGS |
| Tồn FG 35 thay vì 65 | Giảm tồn hai lần theo picking và PGI | PK-06 retry, GI-06, stock movement signed qty |
| COGS vượt 2.250.000 | Đếm PX-06 hai lần hoặc phân bổ variance khi case chưa yêu cầu | PGI accounting doc, standard price, cost allocation |
| CO actual 7.680.000 | Lặp issue sáu vòng 30.000 | G-16 material documents, CO material costs |
| CO actual 7.770.000 | Lặp nhân công CF-16 120.000 | Confirmation ID, activity allocation line |
| CO còn dư 525.000 sau settlement | Chưa settle, receiver không hợp lệ hoặc job thất bại | Settlement document, order balance, receiver |
| CO dư âm 525.000 | Có thể settle lặp khi không có balance mới | Settlement reference, duplicate run/reversal |
| Báo cáo cho rằng WIP cuối 360.000 | Giữ kết quả snapshot 15/06 sang cuối 17/06 | Rework status, FG GR, WIP calculation/version |
| Nhân viên muốn tính doanh thu PX-06 bằng 110.000/bộ | Trộn nhánh thu hồi với nhánh chính | Kiểm tra phạm vi dữ liệu, invoice/billing **không được cung cấp** |

### 12.1. Không “chữa” lỗi bằng cách đổi thẳng sổ đã post

Nếu có issue/confirmation/GR/PGI lặp, ưu tiên xác định **chứng từ gốc, bản lặp, receiver và các bước downstream**. Dùng reverse/correction/reprocessing theo quyền, kỳ và quy trình được phê duyệt; không trực tiếp cập nhật bảng SAP để sửa số. Nếu bản sao được sửa, phải chạy lại **MM stock, PP yield, CO cost và FI balances** cùng một thời điểm.

Nếu đã nhập kho 95 rồi đã xuất 30, không thể cứ tùy tiện đảo GR 95 mà không xét **goods issue, tồn còn lại và truy xuất batch**. Đảo đúng chuỗi và ghi original–reversal reference mới bảo toàn lịch sử.

## 13. Ma trận SIT/UAT: một lệnh MO-06 với đủ chứng cứ

Các test sau là **thiết kế**, không phải kết quả đã thực thi trên SAP. Trừ khi ghi “bản sao độc lập”, mỗi kết quả dựa trên **ca chính** nêu ở trên; các test âm tính phải chạy trong dataset cô lập để không đổi số chốt.

| TC | Điều kiện/thao tác | Kết quả mong đợi |
|---|---|---|
| **EX01** | EC-06 ký ngày 13, MO-06 release ngày 14 | MO-06 dùng BOM **B1** và 100 thân + 200 G1 |
| **EX02** | MO-07 release 15 trên bản sao đối chứng | BOM **B2**, 10 thân + 20 G2; không issue kho MO-06 |
| **EX03** | Tồn đầu 105 thân và 220 G1 | Stock baseline theo material/plant/batch được lưu |
| **EX04** | Issue 14/06 theo MO-06 | 100 thân = 5.000.000; 200 G-14 = 1.000.000 |
| **EX05** | Confirmation 15/06 | 90 good waiting GR, 6 rework pending, 4 scrap; total 100 |
| **EX06** | WIP 15/06 theo giả định bài | 6 × 60.000 = **360.000**, không cộng thêm order cost |
| **EX07** | Issue G-16 cho rework | Đúng 6 vòng = 30.000, có material document riêng |
| **EX08** | CF-16 14:00 tới ERP 14:20 | Ghi nhận **một lần** 6 rework, labor 120.000 |
| **EX09** | Lặp CF-16 lúc 14:25 | Không nhân đôi rework qty, G-16 issue hoặc labor |
| **EX10** | Rework ngày 16 chưa tái kiểm | Không tự tăng FG GR lên 96 hoặc 101 |
| **EX11** | Tái kiểm ngày 17 | 5 từ rework đạt, 1 loại; good 95, scrap 5 |
| **EX12** | Phân rã vòng G1 | 190 trên good + 10 trên scrap + 6 tháo = 206 |
| **EX13** | Tồn nguyên liệu cuối ca | **5 thân và 14 G1**, giá trị tổng **320.000** |
| **EX14** | GR thành phẩm 95 ngày 17 | Net GR 95; giá trị **7.125.000** |
| **EX15** | IN-06 08:00–08:30 | 95 bộ nhập; tốc độ tác vụ **190 bộ/giờ**, không thêm output |
| **EX16** | PK-06 picking 30 và retry 09:16 | Chỉ 30 pick, không nhân đôi GI hoặc tồn giảm |
| **EX17** | GI-06/PX-06 ngày 17 | PGI **30** từ first-pass good, COGS **2.250.000** |
| **EX18** | Tồn thành phẩm sau PGI | **65 bộ × 75.000 = 4.875.000** |
| **EX19** | G-16 bị lỗi trong test truy xuất | Hold **5 bộ TP-16** ở kho, truy **1 scrap**, không suy recall PX-06 |
| **EX20** | Kiểm tổng CO actual | **7.650.000**, vật tư 6.030.000 + labor 1.120.000 + overhead 500.000 |
| **EX21** | Before settlement | Order debit 7.650.000, receipt credit 7.125.000, variance **525.000** |
| **EX22** | Settlement đúng receiver duyệt | Chuyển 525.000 một lần, order balance **0** |
| **EX23** | Kiểm valuation FI/CO | FG tồn **4.875.000**, COGS **2.250.000**, không bổ variance vào COGS ca |
| **EX24** | Không có billing amount PX-06 trong nhánh chính | Không tự ghi revenue/AR bằng số từ nhánh khác |
| **EX25** | Bản sao thiếu G1: ban đầu chỉ 190 | Thiếu **10** cho 200 G1 ban đầu; cần bổ sung **16** để đủ cả rework |
| **EX26** | Bản sao thiếu G1 sau bổ sung 16 | 190 + 16 − 206 = **0 G1 cuối**; độc lập với case 220 → 14 |
| **EX27** | Reverse một issue lặp trong test cô lập | Original/reversal references đúng, stock/cost ròng trở về baseline |
| **EX28** | Retry settlement có kiểm soát | Không chuyển 525.000 hai lần hoặc phát sinh receiver sai |
| **EX29** | Kiểm quyền issue/confirm/settle | Vai trò không được cấp không thể post trái quy trình; có audit |
| **EX30** | Báo cáo cùng kỳ và timestamp | PP–MM–CO–FI reconciled; không trộn ngày 15 với snapshot 17 |

**EX25–EX26 là một bản sao kiểm thử thiếu vật tư riêng**, trong đó G1 ban đầu **190** thay vì **220**; phép bổ sung **16** vòng bao gồm **10** thiếu cho BOM ban đầu và **6** làm lại. Không lấy stock cuối **0** của bản sao đó thay cho **14** vòng của ca chính.

## 14. Mẫu hồ sơ bằng chứng và đối chiếu ròng

| Evidence ID | Kiểm soát | Tập bằng chứng cần lưu |
|---|---|---|
| **EV01** | BOM/version | BOM B1/B2 validity, EC-06 approval, MO-06/MO-07 component snapshots |
| **EV02** | Production order | MO-06 status, order quantity, reservation, operations, dates |
| **EV03** | Goods issue | Material documents 100 thân, 200 G-14, 6 G-16, signed net movements |
| **EV04** | PP quantity | Confirmation 90/6/4 ngày 15 và reinspection 5/1 ngày 17 |
| **EV05** | MES idempotency | CF-16 source time 14:00, ERP 14:20, retry 14:25, target confirmation |
| **EV06** | Order costs | CO line items raw 6.030.000, labor 1.120.000, overhead 500.000 |
| **EV07** | WIP snapshot | 15/06 sáu bộ pending, 360.000 giá trị minh họa, không FI tự động |
| **EV08** | Finished goods GR | IN-06, material doc 95, valuation 75.000 và FI posting reference |
| **EV09** | Warehouse tasks | PK-06 picking, duplicate 09:16, GI-06/PX-06 30 |
| **EV10** | FG stock and COGS | 65 FG, 4.875.000 inventory, 2.250.000 COGS, ledger/currency |
| **EV11** | Batch trace | G-14/G-16, TP-14/TP-16, PX-06 first-pass only |
| **EV12** | Variance/settlement | Cost bridge 7.650.000 − 7.125.000, settlement 525.000, balance 0 |
| **EV13** | Exception tests | No duplicate issue/confirmation, reversal refs, before/after snapshots |
| **EV14** | Sign-off | Tester, PP/MM/CO/FI owners, approvals, defects, final reconciliation |

**Các dòng EV chỉ là danh mục bằng chứng cần lấy**, không phải bằng chứng đã thu thập. Trong bài SIT thật phải điền **số chứng từ được SAP sinh, user/role, posting date, company code, plant, currency, ledger, bộ lọc báo cáo, nguồn timestamp** và trạng thái **NOT RUN/PASS/FAIL/BLOCKED**. Không báo PASS chỉ vì phép tính trên tài liệu đã khớp.

### 14.1. Khóa tính lại từ chứng từ

~~~text
One-order reconciliation scope:
  Production order:   MO-06
  Factory:            NM01
  Period:             06/2026
  Component BOM:      B1 / EC-06
  Material issue:     100 bodies + 200 G-14 + 6 G-16
  Yield/scrap:        90 + 5 good; 4 + 1 scrap
  Finished goods GR:  95 V6
  Delivery PGI:       PX-06 / 30 first-pass
  Ending FG:          65 V6
  Actual cost:        7.650.000 dong
  FG standard value:  7.125.000 dong
  Settlement:         525.000 dong -> approved receiver
  Order balance:      0
~~~

Một người thứ hai phải có thể từ **MO-06** mở rộng tới chứng từ issue và confirmation, từ đó tới **stock movements/FI**, rồi trở về **CO order balance** bằng những phép đối chiếu đã nêu. Nếu không thể truy từ tổng số ra số chứng từ, hồ sơ chưa đủ khả năng kiểm toán.

## 15. Bài tập tự kiểm tra

### Đề bài (chỉ nhánh MO-06 của nha-may)

**Câu 1.** Vì sao MO-06 phát hành 14/06 phải dùng B1 dù ngày 15/06 có BOM B2? MO-07 có được lấy tồn vật tư từ nhánh MO-06 không?

**Câu 2.** Từ tồn đầu 105 thân và 220 G1, cấp 100 thân, 200 G-14 và 6 G-16, tính tồn cuối từng vật tư và tổng giá trị vật tư đã issue.

**Câu 3.** Ngày 15/06 có 90 bộ đạt, 6 chờ làm lại, 4 loại. Có được ghi **96 bộ good** hoặc **90 bộ đã nhập FG** khi chưa có material document GR không? Tính WIP giản lược tại mốc này.

**Câu 4.** CF-16 ghi 14:00, đến ERP 14:20 và lặp 14:25. Những số lượng/chi phí nào phải giữ nguyên, và bằng chứng nào chứng minh không double-post?

**Câu 5.** Tái kiểm 6 bộ làm lại cho 5 đạt, 1 loại. Tính số good, scrap và số vòng G1 được giải thích trên good/scrap/tháo bỏ.

**Câu 6.** Sau GR 95 bộ theo giá chuẩn 75.000 và PX-06 PGI 30, tính giá trị FG receipt, COGS và tồn FG. Có thể dùng 110.000 đồng/bộ trong nhánh thu hồi để tính doanh thu của ca này không?

**Câu 7.** Tính actual costs từ material, labor và overhead, variance trước settlement và order balance sau khi chuyển đủ variance tới receiver đã duyệt.

**Câu 8.** Nếu không có duplicate material issue nhưng hệ thống vẫn cộng 120.000 nhân công làm lại lần thứ hai, CO actual cost và variance (giả sử các dòng khác không đổi) sẽ là bao nhiêu?

**Câu 9.** Trong bản sao thiếu G1, đầu kỳ có 190 vòng. Cần nhập thêm bao nhiêu để đủ cả 200 vòng ban đầu và 6 vòng làm lại, và tồn cuối bản sao là bao nhiêu?

**Câu 10.** Ngày 17/06 có IN-06 95, PK-06 30 và GI-06 30. Vì sao cộng các lượng tác vụ thành 155 là sai? Tốc độ từng tác vụ tính ra bao nhiêu?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **B1** có hiệu lực đến hết 14/06; **EC-06** đã ký ngày 13 cho MO-06 giữ B1 khi release 14. **MO-07** là đối chứng B2 trên bản sao, 10 thân + 20 G2, **không** cấp phát từ kho MO-06.
2. Còn **5 thân** và **14 G1**. Material issued = **100 × 50.000 + 206 × 5.000 = 6.030.000 đồng**; tồn vật tư cuối theo giá cấp = **320.000 đồng**.
3. **Không.** Chỉ có 90 đạt lần đầu, 6 vẫn chờ làm lại/tái kiểm, 4 scrap; “đạt” chưa tự là GR đã post. **WIP minh họa = 6 × 60.000 = 360.000 đồng**, không cộng thêm vào order actual.
4. Ghi **6** bộ làm lại, **6 vòng G-16 issue một lần**, labor rework **120.000 đồng một lần**. Cần event ID/time, ERP confirmation, material issue reference và CO line items trước/sau retry.
5. Good = **90 + 5 = 95 bộ**; scrap = **4 + 1 = 5 bộ**; G1: **190** trên hàng tốt + **10** trên phế + **6** tháo bỏ = **206 vòng**.
6. GR = **95 × 75.000 = 7.125.000 đồng**; COGS = **30 × 75.000 = 2.250.000 đồng**; tồn FG = **65 bộ × 75.000 = 4.875.000 đồng**. **Không**, 110.000 thuộc nhánh thu hồi độc lập; ca này không có giá bán/billing amount của PX-06.
7. Material **6.030.000**, labor **1.120.000**, overhead **500.000** → actual **7.650.000 đồng**. Variance = **525.000 đồng bất lợi**; settle đủ 525.000 một lần → **order balance 0**.
8. Cost sẽ tăng lên **7.770.000 đồng**, variance thành **645.000 đồng** nếu receipt credit vẫn 7.125.000. Đây là **test lỗi độc lập**, không thay số chốt ca chính; phải xử lý confirmation/activity trùng trước quyết toán.
9. Cần bổ sung **16 G1** để 190 + 16 = 206, issue 200 + 6 = 206, cuối bản sao **0 G1**. Không lấy đáp án này làm stock cuối của ca 220 G1.
10. Picking và PGI là **hai tác vụ cho cùng 30 bộ**, không là hai lần sản xuất; sản lượng GR là **95**. Tốc độ: IN-06 **190**, PK-06 **120**, GI-06 **180 bộ/giờ**.

</details>

## 16. Checklist đối chiếu PP–MM–CO–FI trước khi đóng MO-06

- [ ] Có **MO-06, B1, EC-06** đúng ngày; MO-07/B2 chỉ là bản sao đối chứng, không ảnh hưởng tồn chính.
- [ ] PP order components thực tế khớp **100 thân + 200 G1**, không tự áp dụng B2/G2 sau ngày 15.
- [ ] MM issue ròng **100 thân + 206 G1**, trong đó **6 G-16** có chứng từ cấp riêng; không ghi trùng khi nhận CF-16.
- [ ] Tồn nguyên liệu chốt đúng **5 thân và 14 G1**, giá trị tồn vật tư **320.000 đồng**.
- [ ] PP xác nhận **90 đạt lần đầu, 6 chờ làm lại, 4 loại**, tái kiểm **5 đạt, 1 loại**; tổng good **95**, scrap **5**.
- [ ] WIP giả định **360.000 đồng ở 15/06** là phần của chi phí đã cấp; kết thúc không còn pending rework/WIP theo bài.
- [ ] MES event **CF-16** 14:00/14:20/14:25 tạo **một** confirmation, labor rework **120.000**, không tạo lại issue.
- [ ] MM GR cuối ngày 17 đúng **95 bộ**; không cộng 90 chờ GR ở 15 với 95 nhận ở 17.
- [ ] PK-06 retry không tăng picking/PGI; GI-06/PX-06 chỉ xuất **30 bộ thuộc nhóm đạt lần đầu**.
- [ ] Tồn FG **65 bộ/4.875.000 đồng**, COGS theo ca **2.250.000 đồng**, không bổ sung variance vào COGS khi chưa có chính sách được duyệt.
- [ ] CO actual **7.650.000** = vật tư **6.030.000** + labor **1.120.000** + overhead **500.000**.
- [ ] Order GR credit **7.125.000**, variance trước settlement **525.000**, settle đủ tới receiver được duyệt, balance **0**.
- [ ] FI được đối soát bằng accounting doc, GL, ledger, currency, posting date, company code, original/reversal refs; không đếm CO/FI của cùng nghiệp vụ hai lần.
- [ ] Không tự tính doanh thu/AR của KH-06 hoặc cộng chi phí bảo trì **PM-22**, nhánh SO-M6, ME-20, IQ-06, TH-14 vào MO-06.
- [ ] Có evidence PP, MM, CO, FI, material batches, MES event, kiểm thử negative/retry và sign-off theo đúng kỳ **06/2026**.

**Kết luận nghiệp vụ:** Để đối chiếu một lệnh từ đầu đến cuối, không chỉ kiểm **MO-06 đã đóng** mà phải tái dựng **vật tư được cấp → số lượng thực tế → nhập/xuất kho → chi phí và sổ kế toán**. Trong NM-06, **100 thân + 206 G1** tạo các dòng vật tư; **95 bộ đạt và 5 phế** là kết quả cuối; **GR 95, PGI 30, tồn 65** là cầu nối MM; **7.650.000 chi phí, 7.125.000 giá nhập và 525.000 chênh lệch** là cầu nối CO/FI. Khi chứng từ **CF-16** không bị ghi trùng, chênh lệch được quyết toán một lần và các số kho–giá vốn vẫn đúng giá chuẩn, toàn bộ chuỗi mới có thể được kiểm chứng có kiểm soát.
