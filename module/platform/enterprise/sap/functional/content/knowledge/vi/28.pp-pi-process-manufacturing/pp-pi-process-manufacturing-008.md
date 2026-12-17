# Phân biệt đồng sản phẩm cần phân bổ chi phí với phụ phẩm được ghi giảm chi phí lệnh

## 1. Vấn đề nghiệp vụ của sản xuất theo mẻ

Trong sản xuất theo mẻ (SAP PP-PI), một lần chạy **process order** có thể tạo nhiều vật tư đầu ra. Không phải tất cả đầu ra đều cần một tỷ lệ phân bổ chi phí giống nhau:

- **Đồng sản phẩm (*co-product*)** là đầu ra quan trọng được sản xuất chung; trong mô hình **joint production** SAP tạo **order item riêng cho từng đồng sản phẩm** và cần phân bổ chi phí chung để xác định phần chi phí, WIP/variance, settlement cho từng sản phẩm.
- **Phụ phẩm (*by-product*)** là đầu ra phát sinh kèm, được thu hồi/định giá theo cơ chế vật tư. Giá trị nhập kho phụ phẩm thường **ghi Có giảm chi phí mẻ/lệnh**, sau đó phần chi phí còn lại mới được phân bổ cho đồng sản phẩm. Phụ phẩm **không có order item và tỷ trọng phân bổ như đồng sản phẩm thông thường**.
- **Hao hụt (*loss*)** là phần khối lượng không trở thành đầu ra nhập kho; nó phải có số lượng và lý do giải trình, nhưng **không tự động trở thành một vật tư phụ phẩm có giá thu hồi**.

Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI** của mô-đun **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, sản xuất và logistics; đối chiếu master data, chứng từ kho, dữ liệu chất lượng và bút toán giữa **PP-PI, MM, QM, CO-PC và FI**.

Bối cảnh dùng nguyên văn **nhánh “Mẻ phối trộn ME-20”** của tình huống thực hành `nha-may`: nhà máy `NM01`, ngày **20/06/2026**, giờ Việt Nam. Những nhánh lắp ráp `MO-06`, bán hàng theo đơn, lập lịch `MX-01` hoặc bảo trì `PM-22` là **độc lập**; tuyệt đối không cộng khối lượng hay chi phí của chúng vào `ME-20`. **Bỏ qua thuế** như dữ liệu thực hành.

### Mục tiêu

Sau bài, người học có thể:

1. Nhận diện `SP-A`, `SP-B` là **đồng sản phẩm**, `PP-20` là **phụ phẩm**, còn **40 kg** là hao hụt.
2. Kiểm tra master recipe `CT-02`, định mức và nguyên liệu `NL-40` trước khi phát hành process order.
3. Diễn giải **co-product indicator**, BOM/material-list item số lượng âm, **apportionment structure** và **equivalence numbers**, tránh cấu hình nhầm phụ phẩm thành đồng sản phẩm.
4. Kiểm chứng chứng từ **101** nhập đồng sản phẩm và **531** nhập phụ phẩm (dù thao tác 531 có thể xuất hiện trong luồng Goods Issue), cùng các bút toán MM–FI/CO liên quan.
5. Giải bài toán **12.600.000 đồng chi phí mẻ − 600.000 đồng giá trị phụ phẩm = 12.000.000 đồng** cần phân bổ theo tỷ trọng **3:1**, và phân tích biến thể **2:1**.
6. Khoanh vùng phiếu nhập phụ phẩm bị thiếu, tránh ghi nhận lượng/giá trị hai lần và xác minh tồn theo trạng thái QM.
7. Lập bảng đối chiếu **khối lượng, giá trị, chi phí, order items, chứng từ kho và kỳ hạch toán** trước khi kết thúc/quyết toán lệnh.

**Lưu ý áp dụng SAP:** SAP ERP và SAP S/4HANA có các mô hình **period-based** và **event-based production accounting**; bước, ứng dụng và thời điểm phân bổ/settlement khác nhau theo release. Tỷ trọng **3:1**, giá trị/đơn giá trong bài là **giả định tình huống**, không phải quy tắc bắt buộc cho mọi nhà máy.

## 2. Vì sao không gộp đồng sản phẩm với phụ phẩm?

| Tiêu chí | Đồng sản phẩm `SP-A`/`SP-B` | Phụ phẩm `PP-20` | Hao hụt 40 kg |
|---|---|---|---|
| Vai trò | Đầu ra kinh tế chính được sản xuất đồng thời | Đầu ra đi kèm có giá trị thu hồi | Phần không còn là sản phẩm nhập kho |
| Process order | Có **order item riêng** trong joint production | Thường là **material-list/BOM component số lượng âm**, không tạo order item cùng kiểu | Ghi quantity loss/scrap theo quy trình, không tạo receipt |
| Chi phí chung | Được **phân bổ** theo tỷ lệ/quy tắc phê duyệt | Giá trị ghi nhận **giảm chi phí** trước khi phân bổ | Tác động tới cost/yield; không thu hồi 10.000 đồng/kg |
| Dấu hiệu master | Co-product indicator và apportionment/settlement đúng | **Không** bật co-product indicator; BOM item âm | Không phải BOM by-product thu hồi |
| Nhập kho | Receipt cho co-product/order item, thường movement **101** | **531** receipt by-product có reference process order/reservation | Không có GR tồn kho |
| Tính giá trị trong bài | A 9.000.000, B 3.000.000 đồng | 60 × 10.000 = **600.000 đồng** | Không được gán 40 × 10.000 |
| Kiểm toán | Cost share, allocation weights, item-level WIP/variance/settlement | Inventory quantity/value và credit order/order item theo model | Mass balance và báo cáo hao hụt |

**Một lỗi rất thường gặp:** cho `PP-20` vào cơ cấu tỷ trọng **3:1** thành tỷ trọng ba sản phẩm, rồi lại trừ thêm 600.000 đồng. Khi đó giá trị phụ phẩm được xử lý **hai lần**. Trong ca này, **chỉ A/B tham gia cost apportionment**, và `PP-20` chỉ là khoản credit giá trị thu hồi.

**Không nhầm giá thành với giá bán.** `SP-A` 15.000 đồng/kg và `SP-B` 10.000 đồng/kg trong lời giải là **chi phí phân bổ trên một kg được sản xuất**, không phải giá bán. `PP-20` 10.000 đồng/kg là **giá trị thu hồi/giá nhập theo giả định** và cần được kiểm tra bằng material valuation theo mô hình SAP.

## 3. Toàn bộ dữ kiện bắt buộc của nhánh ME-20

### 3.1. Dữ liệu phối liệu và kiểm soát chất lượng đầu vào

Công thức chuẩn cho **1.000 kg**:

- **200 kg** nguyên liệu nồng độ **50%**, tương đương **100 kg hoạt chất**.
- **800 kg nước**, tổng nguyên liệu **1.000 kg**.

Tại thời điểm thực hành, nguyên liệu có thể sử dụng là **lô `NL-40` nồng độ 40%**, không phải nguyên liệu chuẩn 50%. Để giữ đúng **100 kg hoạt chất**:

```text
Hoạt chất cần = 200 kg × 50% = 100 kg

Khối lượng NL-40 cần dùng = 100 kg ÷ 40% = 250 kg
Khối lượng nước = 1.000 kg - 250 kg = 750 kg

Kiểm tổng = 250 + 750 = 1.000 kg
Phiếu cân = 250.000 g ÷ 1.000 = 250 kg
```

**Điều kiện lô/recipe:**

| Đối tượng | Dữ kiện | Kết luận thực hành |
|---|---|---|
| `NL-40` | Nồng độ **40%**; hạn **30/06/2026**; đã đạt kiểm nghiệm ngày **20/06** | Được chọn cho mẻ, dùng **250 kg**. |
| `NL-39` | Hết hạn **19/06/2026** | **Không được chọn** ngày 20/06. |
| `NL-41` | Chưa được duyệt | **Không được chọn** khi chưa có quyết định QM. |
| `CT-02` | Công thức/master recipe có hiệu lực từ **18/06/2026** | Dùng phiên bản phù hợp khi tạo process order. |
| Bồn | Giới hạn **1.000 kg** | Không tăng tổng mẻ khi thay nguyên liệu 50% bằng 40%. |
| Phiếu cân | **250.000 g** nguyên liệu nồng độ 40% | Phải quy đổi ra **250 kg**, không nhầm thành 250.000 kg. |

**Chặn lỗi trước khi post:** nếu chọn `NL-39` hoặc `NL-41`, hoặc vẫn cân 200 kg nguyên liệu `NL-40`, sẽ không đáp ứng điều kiện đầu vào của ca. Tính lại hoạt chất **200 × 40% = 80 kg**, thiếu **20 kg** so với yêu cầu; không chuyển phần thiếu thành lỗi cost apportionment.

### 3.2. Sản lượng đúng và trạng thái lô

| Thành phần đầu ra | Số lượng | Lô / trạng thái QM | Vai trò tính chi phí |
|---|---:|---|---|
| Đồng sản phẩm **`SP-A`** | **600 kg** | `A1` đạt **400 kg**, `A2` chờ kiểm **200 kg** | **Co-product** nhận cost share. |
| Đồng sản phẩm **`SP-B`** | **300 kg** | `B1` đạt **300 kg** | **Co-product** nhận cost share. |
| Phụ phẩm **`PP-20`** | **60 kg** | Tồn phụ phẩm theo phiếu nhập riêng, trạng thái sử dụng theo cấu hình | Ghi **giảm chi phí mẻ**. |
| Hao hụt | **40 kg** | Không nhập kho | Giải trình loss. |
| **Tổng** | **1.000 kg** | | Đối chiếu cân bằng khối lượng. |

```text
Mass input  = 250 kg NL-40 + 750 kg nước = 1.000 kg
Mass output = 600 kg A + 300 kg B + 60 kg phụ phẩm + 40 kg hao hụt
            = 1.000 kg

Mass difference = 1.000 - 1.000 = 0 kg
```

**Tồn khả dụng QM của hai đồng sản phẩm chưa đồng nghĩa số đã sản xuất:**

- Trước khi QM giải phóng `A2`: **A1 400 + B1 300 = 700 kg** đồng sản phẩm khả dụng; `A2` 200 kg còn chờ kiểm.
- Sau khi `A2` đạt kiểm tra: **600 + 300 = 900 kg** đồng sản phẩm khả dụng.
- **60 kg phụ phẩm** không được cộng vào chỉ tiêu **“đồng sản phẩm khả dụng” 900 kg**; nó là một vật tư riêng có thể có trạng thái QM/tồn riêng.
- **40 kg hao hụt** không được ghi thành một lot hoặc stock quantity.

## 4. Sơ đồ PP-PI → MM/QM → CO/FI của mẻ ME-20

```mermaid
flowchart TD
    M["Master: CT-02, NL-40, SP-A/SP-B, PP-20"]
    PO["Process order ME-20, 1.000 kg"]
    IN["Issue 250kg NL-40 + 750kg nước"]
    OUT["Material movements cho 600kg A, 300kg B, 60kg PP-20"]
    QA["QM A1 400 đạt, A2 200 chờ, B1 300 đạt"]
    LOSS["Hao hụt 40kg - không GR"]
    COST["CO actual incurred: 12.600.000đ"]
    BY["531 by-product PP-20: 60kg x 10.000 = 600.000đ"]
    NET["Chi phí ròng cần phân bổ = 12.000.000đ"]
    SPLIT["Apportionment A:B = 3:1"]
    A["Order item SP-A: 9.000.000đ"]
    B["Order item SP-B: 3.000.000đ"]
    FI["Đối chiếu PP/MM/QM/CO/FI và settlement"]
    M --> PO --> IN
    PO --> OUT --> QA
    OUT --> LOSS
    IN --> COST
    PO --> BY --> NET
    COST --> NET --> SPLIT
    SPLIT --> A --> FI
    SPLIT --> B --> FI
    QA --> FI
```

**Hai lớp kiểm thử khác nhau:**

1. **Lớp sản lượng và tồn kho:** mỗi material document chứng minh đã nhập/vận chuyển số lượng; QM xác định phần đã được giải phóng. Điều này không tự chứng minh **cost allocation** đúng.
2. **Lớp chi phí:** actual costs ở process order, credit phụ phẩm, apportionment 3:1 và settlement. Chi phí 9 triệu/3 triệu không tự chứng minh `A2` đã được QM chấp thuận.

## 5. Thiết lập master data cho hai đồng sản phẩm

### 5.1. Joint production và Co-product indicator

Theo chức năng tiêu chuẩn SAP, joint production có thể sử dụng **main/leading co-product** hoặc **process material** làm material của order header. Trong nhánh `ME-20`, **không có mã material header cụ thể được cung cấp**; khi thực hành trên tenant phải xác nhận master hợp lệ, không tự khẳng định `SP-A` luôn là header material.

Một cấu hình phổ biến cần:

1. Material master của **main product/leading co-product** bật **Co-product indicator** tại view được release hỗ trợ.
2. Material master của **`SP-A`/`SP-B`** được xác định là sản phẩm tham gia joint production theo thiết kế; co-product indicator phải nhất quán.
3. Nếu co-product được khai báo trong **BOM/material list** của main product, item thường có **số lượng âm** (đầu ra) và **Co-product indicator** ở BOM item.
4. Master recipe/process version **`CT-02`** và production version liên kết đúng material list/resource/recipe có hiệu lực.
5. Process order được tạo có thể có **Multi-Items indicator** và **order item riêng cho các co-products**.
6. Không bật **Co-product indicator** trên `PP-20`; nếu làm vậy, vật tư phụ phẩm có thể bị diễn giải thành một đối tượng phân bổ chi phí chính.

**Điểm cần kiểm:** sự hiện diện của `SP-A` và `SP-B` trên material list và order items, tên header material, việc ghi số lượng ra ± theo UI và movement logic. Không kết luận co-product chỉ vì vật tư có receipt 101; một sản phẩm thường cũng có receipt 101.

### 5.2. Apportionment structure và equivalence numbers

Trong SAP Product Cost Controlling, chi phí chung thu thập trên **order header** rồi được chia cho **order items** của các co-products thông qua **apportionment structure** / settlement rules. Cấu trúc có thể được duy trì ở **material master, production version hoặc order** theo release và lựa chọn cấu hình. Một số mô hình dùng **source structure** để áp tỷ trọng khác nhau cho các nhóm cost elements.

Trong ca `ME-20`, tỷ trọng được duyệt **3 phần cho A, 1 phần cho B**; khi đặt equivalence numbers minh họa:

| Order item | Equivalence number | Tỷ lệ | Đối tượng nhận |
|---|---:|---:|---|
| `SP-A` | **3** | 3 / (3 + 1) = **75%** | Cost share cho A. |
| `SP-B` | **1** | 1 / (3 + 1) = **25%** | Cost share cho B. |
| `PP-20` | **Không** có equivalence trong nhóm A/B | **Không tham gia** | Được nhận diện bằng credit by-product riêng. |

**Không nhân tỷ trọng 3 với 600 kg rồi tỷ trọng 1 với 300 kg lần thứ hai.** Trong bài, **3:1 là tỷ lệ tổng chi phí ròng được duyệt**, không phải tỷ số giá trên một kg. Nếu một tenant cấu hình equivalence trên cơ sở khác (ví dụ theo unit/quantity), cần quy đổi thành **shares** và xác minh tổng actual percentage thực tế trước khi nghiệm thu.

### 5.3. Order-level cost distribution và settlement

Cơ chế chuẩn có thể gồm:

- **Process order header:** thu thập tổng actual costs.
- **Order items:** nhận chi phí phân bổ cho các co-products theo apportionment structure.
- **Receipt co-product:** nhập stock A/B theo giá định giá tương ứng của material; FI/MM thường tạo stock debit và credit đối tượng order item theo cấu hình.
- **Cost distribution / preliminary settlement:** trong mô hình **period-based**, cần phân bổ chi phí thực từ header sang co-product order items **trước** WIP/variance/settlement ở item level.
- **Event-based production accounting:** có thể phân bổ theo sự kiện hoặc thực hiện manual settlement theo setting; kiểm ứng dụng/settlement option trên tenant.

**Đặc biệt:** `9.000.000` và `3.000.000` là **actual common cost shares được tính từ giả định của ca**, **không tự bằng** giá trị FI goods receipt ban đầu của `SP-A` và `SP-B`. Nếu hai material nhập kho theo **standard price**, giá trị GR và chi phí thực phân bổ có thể khác; phần variance/settlement/Material Ledger phải được giải thích riêng. Không dùng bài này để giả định tồn kho luôn có giá ghi sổ 15.000/10.000 đồng/kg ngay sau movement 101.

## 6. Thiết lập phụ phẩm: số lượng âm và movement 531

### 6.1. Mô hình phụ phẩm trong PP-PI

Theo SAP tiêu chuẩn, **by-product** có thể được mô hình hóa như một **BOM/material-list component với số lượng âm** (vì vật tư được sinh ra, không phải bị tiêu hao). Nó **không tạo order item để phân bổ chi phí như co-product**. Giá trị vật tư phụ phẩm dựa trên **material valuation/price control**, thường làm **giảm tổng chi phí ròng** còn lại của lệnh.

Với `PP-20`:

| Dữ liệu | Giá trị |
|---|---|
| Material | **`PP-20`** |
| Loại | **By-product** |
| Số lượng đầu ra | **60 kg** |
| Giá trị thu hồi một kg (giả định) | **10.000 đồng/kg** |
| **Tổng credit cần ghi** | **600.000 đồng** |
| Representation trong material list | Component **−60 kg** theo nguyên tắc xuất âm/receipt |
| Co-product indicator | **Không bật** |
| Goods movement phổ biến | **531 – Goods receipt of by-product from order** |
| Reverse nếu đúng đối tượng và được phép | **532** / cancellation of material document |

**Nuance rất quan trọng trong SAP GUI:** khi xử lý order/reservation, movement **531 có thể nằm trong luồng “Goods Issue” vì hệ thống xử lý component âm**, nhưng **tác động kho vẫn là Goods Receipt by-product**. Không suy từ tên menu “Goods Issue” rằng phải **trừ** 60 kg khỏi kho phụ phẩm.

### 6.2. Bút toán kinh tế điển hình

Giả sử material `PP-20` được quản lý giá trị tồn và **60 kg × 10.000 đồng/kg** là giá trị thực sự được dùng cho posting trong ca:

| Nghiệp vụ | Debit | Credit | Amount |
|---|---|---|---:|
| Nhập by-product `PP-20` qua 531 | Inventory by-product | Process-order credit/cost offset theo cấu hình | **600.000 đồng** |

Có thể diễn giải quy tắc đối chiếu ở mức CO:

```text
Actual incurred costs of ME-20     12.600.000 đồng
By-product value / cost credit        600.000 đồng
Net joint costs to be apportioned  12.000.000 đồng
```

Thực tế SAP có thể đặt credit ở **order header/order item và các cost elements** khác nhau theo production accounting; điều cần nghiệm thu là **giá trị by-product không bị tính hai lần và cost-to-distribute ròng 12 triệu theo ca**, không phải bắt buộc một tài khoản G/L có cùng số hiệu giả định.

### 6.3. Ba lỗi cần loại bỏ

1. **Không nhập `PP-20` nhưng vẫn trừ 600.000:** làm sai tồn, không có material document/FI proof; nếu thực hiện manual CO credit riêng sẽ tách khỏi hiện vật, cần approval và reconciliations.
2. **Nhập `PP-20` 60 kg và lại trừ thêm 600.000 bằng journal khác:** double credit làm giảm cost pool hai lần.
3. **Cho `PP-20` vào apportionment 3:1:** biến phụ phẩm thành co-product hoặc một recipient không được phê duyệt, khiến shares của A/B sai.

Nếu material `PP-20` không được định giá (hoặc price khác 10.000), không thể khẳng định posting tạo credit 600.000 chỉ dựa trên vật lý 60 kg; phải kiểm **material master price control, valuation class, accounting document** và chuẩn bài tập.

## 7. Tính chi phí đúng cho hai đồng sản phẩm

### 7.1. Cost pool sau khi trừ phụ phẩm

Bài thực hành cung cấp **chi phí chung mẻ `ME-20` = 12.600.000 đồng**. Đây là **cost incurred đã được cung cấp đầy đủ cho phép tính**; không tự cộng thêm giá nguyên liệu `NL-40`, nước, nhân công hay overhead khác vì bối cảnh không có định mức tiền tách biệt.

```text
Tổng chi phí chung của mẻ = 12.600.000 đồng

Phụ phẩm PP-20:
  Quantity = 60 kg
  Recovery price = 10.000 đồng/kg
  By-product credit = 60 × 10.000 = 600.000 đồng

Chi phí ròng cho co-products:
  12.600.000 - 600.000 = 12.000.000 đồng
```

Không cộng 600.000 vào cost pool như thêm một chi phí sản xuất; nó là **giá trị thu hồi đã được ghi giảm**.

### 7.2. Phân bổ chuẩn theo tỷ trọng A:B = 3:1

```text
Approved equivalence shares:
  SP-A = 3 / (3+1) = 75%
  SP-B = 1 / (3+1) = 25%

SP-A cost = 12.000.000 × 75% = 9.000.000 đồng
SP-B cost = 12.000.000 × 25% = 3.000.000 đồng

Allocated total = 9.000.000 + 3.000.000 = 12.000.000 đồng
Full reconciliation = 9.000.000 + 3.000.000 + 600.000
                    = 12.600.000 đồng
```

| Đồng sản phẩm | Khối lượng được sản xuất | Tỷ trọng chi phí | Giá trị phân bổ | Chi phí phân bổ trên kg |
|---|---:|---:|---:|---:|
| **`SP-A`** | **600 kg** | **75%** | **9.000.000 đồng** | **15.000 đồng/kg** |
| **`SP-B`** | **300 kg** | **25%** | **3.000.000 đồng** | **10.000 đồng/kg** |
| **Tổng A+B** | **900 kg** | **100%** | **12.000.000 đồng** | Không dùng bình quân nếu cần item-cost riêng. |

**Trạng thái QM của `A2` không làm chi phí của A chỉ tính trên 400 kg.** Theo giả định tình huống, dùng đủ **600 kg SP-A đã sản xuất** để phân bổ ngay dù `A2` 200 kg còn chờ kiểm. Chi phí cho `A` là **9.000.000 / 600 = 15.000 đồng/kg**; không lấy 9 triệu chia cho **400 kg A1 đạt** rồi cho rằng cost/kg của A tăng thành 22.500 đồng.

### 7.3. Phân biệt lượng đã sản xuất, lượng nhập và lượng khả dụng

| Khía cạnh | SP-A | SP-B | Tổng |
|---|---:|---:|---:|
| Sản lượng vật lý | 600 kg | 300 kg | **900 kg** |
| Đã đạt/khả dụng trước release A2 | 400 kg | 300 kg | **700 kg** |
| Chờ kiểm | 200 kg | 0 | **200 kg** |
| Dùng làm mẫu số chi phí theo giả định | **600 kg** | **300 kg** | **900 kg** |
| Giá trị actual cost share | **9.000.000** | **3.000.000** | **12.000.000** |

Cần kiểm movement stock type và quality inspection; **QC hold** ngăn sử dụng theo policy nhưng không đồng nghĩa sản lượng 200 kg chưa từng được tạo. Trong SAP QM, kiểm **inspection lot, usage decision, stock posting** ở hệ thống thật; không release bằng cách thay cost allocation.

## 8. Biến thể thử nghiệm riêng: đổi trọng số từ 3:1 sang 2:1

Đây là một **nhánh kiểm tra độc lập** để chứng minh **apportionment structure** tác động tới cost shares nhưng **không thay đổi sản lượng vật lý, định giá phụ phẩm hay tổng chi phí ròng**. Không cộng kết quả hai lần, không sửa hồi tố bút toán đã settle nếu chưa reverse theo quy trình.

```text
Chi phí mẻ:          12.600.000 đồng
Phụ phẩm:               600.000 đồng
Chi phí ròng:        12.000.000 đồng

Test equivalences:
  SP-A = 2 / (2+1) = 2/3
  SP-B = 1 / (2+1) = 1/3

SP-A cost = 12.000.000 × 2/3 = 8.000.000 đồng
SP-B cost = 12.000.000 × 1/3 = 4.000.000 đồng
Total     = 8.000.000 + 4.000.000 = 12.000.000 đồng
```

| Thành phần | Phân bổ **3:1** được duyệt | Biến thể **2:1** | Chênh lệch |
|---|---:|---:|---:|
| **SP-A** | 9.000.000 | **8.000.000** | **−1.000.000** |
| **SP-B** | 3.000.000 | **4.000.000** | **+1.000.000** |
| **Tổng đồng sản phẩm** | 12.000.000 | **12.000.000** | **0** |
| Giá trị phụ phẩm `PP-20` | 600.000 | **600.000** | **0** |
| Tổng chi phí mẻ | 12.600.000 | **12.600.000** | **0** |

Cost share trên một kg của biến thể: **A = 8.000.000 / 600 ≈ 13.333,33 đồng/kg**; **B = 4.000.000 / 300 ≈ 13.333,33 đồng/kg** (hiển thị đã làm tròn). Không ép **600 × 13.333,33** bằng chính xác 8 triệu nếu đã làm tròn đơn giá; đối chiếu theo **total allocated value** và quy tắc rounding/valuation của hệ thống.

**Giải thích:** thay trọng số từ 3:1 sang 2:1 **không làm tăng chi phí nhà máy**, mà phân phối lại **1 triệu đồng từ A sang B**. Nếu actual tổng chi phí sau đổi thành 13,2 triệu hoặc by-product credit thay đổi, hãy kiểm người chạy có post thêm 531/actual cost hoặc so nhầm bản snapshot/period không.

## 9. Nghiệp vụ thực thi của process order ME-20

### 9.1. Trước phát hành lệnh

Trong hệ SAP PP-PI thường có các công cụ như **`COR1` tạo process order, `COR2` thay đổi, `COR3` hiển thị**, **Master Recipe** (ví dụ `C203` hiển thị master recipe) và màn hình material list. Tùy release, Fiori có ứng dụng tương ứng.

Kiểm theo thứ tự:

1. Process order `ME-20` có **material header/process material, plant `NM01`, ngày 20/06/2026, batch size 1.000 kg, recipe `CT-02` có hiệu lực từ 18/06**.
2. Xác minh planned input đúng **250 kg `NL-40` nồng độ 40% + 750 kg nước**, không chọn nhầm lô `NL-39` hết hạn hoặc `NL-41` chưa được QM duyệt.
3. Danh sách vật tư có **`SP-A` và `SP-B`** dưới logic co-product, được nhận diện order items phù hợp. Không cần có một process order riêng cho A và một process order riêng cho B trong cùng mẻ.
4. `PP-20` được khai báo là **by-product** với **component quantity âm −60 kg** theo thiết kế, không có Co-product indicator.
5. Apportionment structure **3:1** đúng đối tượng nhận và hiệu lực; cost center/settlement profile/valuation policies đầy đủ theo môi trường.
6. Quy trình QM cho `A1`, `A2`, `B1` đã sẵn; việc tạm giữ `A2` không bị vô tình thay bằng loại bỏ khỏi production quantity.
7. Chụp/bảo quản **baseline recipe, planned material list, equivalence numbers, order status và approval** trước khi post.

### 9.2. Ghi nhận nguyên liệu và sản xuất

Ghi issued/consumed ingredients theo operation/phase và phương thức backflush/actual confirmation của tenant. Cần đối chiếu:

- **NL-40**: đúng **250 kg**, lot/date/QM.
- **Nước**: đúng **750 kg** theo dữ kiện mẻ, nếu SAP quản lý material movement cho nước thì kiểm material document; nếu đo bằng process parameter, kiểm PI sheet/MES process message thay vì bắt buộc có GI material doc.
- **Tổng nhập vật chất**: **1.000 kg**, không quá tải bồn.
- **Công đoạn thực hiện**: phê duyệt các confirmations/phase, actual quantities, activity và các lỗi chưa xử lý; không ghi chi phí định lượng lần hai nếu đã backflush.
- **Tổng incurred cost** cho tình huống: **12.600.000 đồng**; đối chiếu phân loại actual costs trên CO đúng order và kỳ (các loại giá trị cụ thể không được case phân rã).

**Chú ý về movement:** `261` là một ví dụ phổ biến cho GI vật tư phục vụ order, nhưng nguồn nước hoặc nguồn nguyên liệu có thể dùng phương thức ghi nhận khác. Không suy rằng mọi kg đã cân sẽ tạo một chứng từ `261` riêng nếu hệ thống có batch/PI-sheet integration được cấu hình khác.

### 9.3. Nhập đồng sản phẩm

Trong màn hình goods movement (ví dụ `MIGO` hoặc app phù hợp), đối với co-products trong joint production, **goods receipt order item** thường đề xuất các sản phẩm đầu ra:

- **`SP-A`**: **600 kg**, trong đó `A1` **400 kg** và `A2` **200 kg** theo lot/stock type.
- **`SP-B`**: **300 kg**, lot `B1`.
- Lưu **material document number/year/item**, batch, posting date, movement type, quantity/UoM và FI document liên quan.

`101` là movement type thường gặp cho goods receipt từ manufacturing order; xác minh **movement thực tế** theo tenant. Nếu `A2` chờ kiểm, **không tự coi nó là unrestricted stock**. Stock in quality inspection có thể được quản lý tự động qua material QM inspection settings.

**Co-product GR thường ghi stock debit/order-item credit theo valuation price**, sau đó cost allocation/variance/settlement xử lý khoản chênh giữa actual share và GR value. Không tự khẳng định mọi 101 GR A có trị giá chính xác 9 triệu và B 3 triệu trong tất cả hệ thống.

### 9.4. Nhập phụ phẩm đúng một lần

Đối với `PP-20`:

1. Đọc material list/reservation tìm component số lượng âm và document status.
2. Kiểm xem đã có **receipt 531 cho 60 kg** hay chưa, kể cả receipt tự động bởi confirmation.
3. Nếu chưa post và dữ liệu vật lý xác nhận có phụ phẩm, thực hiện nghiệp vụ chuẩn **by-product receipt** với reference đúng process order/reservation, movement **531** theo cấu hình.
4. Kiểm material document: **PP-20, 60 kg, đúng plant/batch/stock type và posting date**.
5. Kiểm valuation: **60 × 10.000 = 600.000 đồng** vào inventory và **credit cost object** phù hợp.
6. Nếu receipt bị gửi hai lần, **không cho tồn tăng lên 120 kg**; kiểm reference/event ID, material documents và nếu đã post thừa phải đảo đúng document qua luồng được phép.
7. Sau khi post, tính lại net cost pool: **12,6 − 0,6 = 12 triệu**; khi điều chỉnh quantity phải rà lại valuation.

**Cảnh báo:** trên giao diện SAP 531 có thể được chọn qua nghiệp vụ component/Goods Issue, nhưng ý nghĩa vật lý và inventory balance là **nhập phụ phẩm**, không phải sử dụng phụ phẩm làm nguyên liệu.

## 10. Đối chiếu PP–MM–QM–CO–FI theo từng bước

| Lớp | Chứng từ/bằng chứng | Expected của ME-20 | Điều kiện PASS |
|---|---|---|---|
| **PP-PI master/order** | CT-02, material list, COR3, co-product order items | A 600, B 300, PP-20 âm 60; recipe hợp lệ | Tỷ lệ/công thức/đầu ra và phiên bản đúng. |
| **MM nguyên liệu** | Batch NL-40, goods movements/PI sheet | NL-40 250, nước 750 | Đúng lô, nguồn, lượng; không chọn NL-39/NL-41. |
| **MM đồng sản phẩm** | Receipts/order items, material document/FI docs | A 600, B 300 kg | Đúng UoM/lot, không duplicate. |
| **MM phụ phẩm** | Movement 531 / reservation, material doc + FI | **PP-20 60 kg, 600.000 đồng** | Tồn tăng đúng một lần; cost credit đúng. |
| **Mass balance** | Phiếu cân và báo cáo production/yield | 1000 = 600+300+60+40 | Chênh 0 kg. |
| **QM** | Inspection lots và usage decision | A1 400 đạt, A2 200 chờ, B1 300 đạt | Khả dụng co-products = 700 trước release A2. |
| **CO incurred** | Actual cost line items theo order/kỳ | 12.600.000 đồng | Không double count actual cost hoặc ngược dấu. |
| **CO by-product credit** | Cost offset theo 531 | **600.000 đồng** | Chỉ một credit hợp lệ. |
| **CO apportionment** | Order header → A/B order items | **9 triệu/3 triệu** | Equivalence 3:1; tổng 12 triệu. |
| **CO settlement/WIP/variance** | Distribution/settlement logs và item balances | Theo policy tenant | Phân biệt share cost với stock receipt/variance. |
| **FI** | Accounting docs từ MM/CO posting | Stock/cost offset khớp từng nguồn | Đúng company/ledger/currency/period, không post FI thủ công trùng. |

Có thể dùng **Material Document List (`MB51`), Display Material Document, `MIGO`, Stock Overview (`MMBE`), `COR3`, QM `QA32`/`QA11`, Display Journal Entries, Process Order Cost Analysis** hoặc app tương ứng theo quyền. Khi nguồn dữ liệu về actual costs trong S/4HANA thuộc **Universal Journal**, lấy đúng ledger và fiscal period; không cộng entry view với G/L view.

## 11. Case lỗi: bỏ phiếu nhập PP-20

### 11.1. Dữ liệu lỗi theo nhánh thực hành

Trong một bản sao kiểm thử của **chính ME-20**, cố ý không post phiếu nhập `PP-20` nhưng vẫn có đủ sản lượng vật lý:

| Khoản | Giá trị thực tế/đã có | Trên hồ sơ SAP khi thiếu 531 |
|---|---:|---:|
| SP-A | 600 kg | 600 kg co-product receipt |
| SP-B | 300 kg | 300 kg co-product receipt |
| PP-20 | **60 kg vật lý** | **0 kg được nhập kho** |
| Hao hụt | 40 kg | 40 kg giải trình |
| Tổng có thể giải thích trên hồ sơ kho/production | **1.000 kg vật lý** | **940 kg** (600+300+40) |
| Order cost incurred | 12.600.000 đồng | 12.600.000 đồng |
| By-product credit | **600.000 đồng** | **0 đồng** |
| Chi phí ròng phải phân bổ đúng | 12.000.000 đồng | **12.600.000 đồng nếu bỏ qua lỗi** |

```text
Thiếu khối lượng được ghi trên hồ sơ = 1.000 - (600+300+40)
                                   = 60 kg

Thiếu order credit = 60 × 10.000 = 600.000 đồng
```

**940 kg là “lượng đang giải trình được trên chứng từ”**, không phải khối lượng vật chất của một mẻ đã mất 60 kg ngoài thực tế; người học phải kết luận **thiếu phiếu phụ phẩm**, không tự điều chỉnh tăng hao hụt từ 40 lên 100 kg.

Nếu vội phân bổ **12,6 triệu** theo **3:1** trước khi sửa, số sai có thể thành **A 9.450.000** và **B 3.150.000 đồng** (lần lượt thừa **450.000** và **150.000** so với chuẩn). Những số này **chỉ dùng để mô tả hậu quả của việc bỏ credit**, **không phải đáp án chấp nhận**. Không dùng chúng làm actual approved cost.

### 11.2. Quy trình điều tra và sửa đúng

1. Xác minh mẻ `ME-20` có **60 kg PP-20 thực tế được tạo**, được cân/ghi nhận tại xưởng.
2. Trong `COR3`, kiểm item `PP-20` số lượng âm và reservation; xác minh nó là **by-product**, không phải co-product.
3. Tra material documents theo **order, material, posting date, batch, movement 531/532**; kiểm đã có 531 nhưng người xem lọc sai hay chưa.
4. Kiểm status/queues của confirmation/PI sheet nếu có tự động receipt; nếu message chưa xử lý, **không post 531 thủ công song song** trước khi xử lý idempotency.
5. Khi chứng minh chưa có document, thực hiện **một** receipt đúng `PP-20`, **60 kg** với reference đúng order, ở kỳ được phép và sau phê duyệt nếu cần.
6. Đọc lại MM material document và FI document: tồn phụ phẩm **+60 kg**, giá trị inventory **+600.000 đồng**, order cost offset **−600.000 đồng**.
7. Chạy lại CO cost analysis: incurred 12,6 triệu, by-product credit 0,6 triệu, net 12 triệu.
8. Thực hiện/kiểm **apportionment 3:1** theo production accounting đang dùng; kết quả A9/B3 triệu.
9. Đối chiếu mass balance bằng zero, lot/stock status và không có duplicate.
10. Nếu order đã prelim-settled/settled, làm theo **reversal/recalculation rules** và change approval của hệ thống; không tự post credit ở kỳ đã đóng để che sai lệch.

### 11.3. Phân biệt sửa thiếu GR với “bù” chi phí thủ công

| Cách làm | Có sửa đúng hiện vật không? | Có chứng minh cost credit không? | Kết luận |
|---|---|---|---|
| **Một receipt 531 hợp lệ cho 60 kg** | Có | Có, nếu valuation/FI đúng | **Đúng** trong case khi xác minh không tồn tại trước đó. |
| Ghi FI credit 600.000 mà không nhập kho | Không | Có thể có số CO nhưng mất stock link | **Không đủ**; không đáp ứng reconciliation. |
| Tăng hao hụt từ 40 lên 100 kg | Không đúng thực tế | Không giải thích inventory PP-20 | **Sai**. |
| Tăng `SP-A` 60 kg hoặc `SP-B` 60 kg | Tăng sai co-product quantity | Lệch cost/kg và lot | **Sai**. |
| Ghi 531 lần hai khi đã có | Tạo stock 120 kg | Double credit 1,2 triệu | **Sai**; cần điều tra duplicate. |

## 12. QM: sản xuất đủ nhưng một phần chưa khả dụng

### 12.1. Trước usage decision cho A2

Theo nhánh `ME-20`:

| Lot | Material | Sản lượng | Trạng thái | Có được tính là co-product produced? | Có khả dụng? |
|---|---|---:|---|---|---|
| `A1` | SP-A | **400 kg** | Đạt | Có | Có. |
| `A2` | SP-A | **200 kg** | Chờ kiểm | Có | **Chưa**. |
| `B1` | SP-B | **300 kg** | Đạt | Có | Có. |
| **Tổng** | | **900 kg** | | **900 kg produced** | **700 kg usable**. |

**Cost apportionment của ca** dùng tổng đã sản xuất **600 A + 300 B**. Không chờ `A2` hoàn tất kiểm nghiệm mới tính `200 kg` vào quantity A khi lập worksheet cost allocation. Tuy nhiên **không cho xuất dùng 200 kg `A2`** khi QM chưa ra quyết định.

### 12.2. Sau khi QM giải phóng A2

Giữ nguyên quantity produced và cost allocations; chỉ thay đổi phần được phép sử dụng:

```text
Usable before A2 release = 400 A1 + 300 B1 = 700 kg
A2 moved to usable       = 200 kg
Usable after A2 release  = 900 kg
Produced A + B           = 900 kg (unchanged)
By-product PP-20         = separate 60kg, not co-product usable
```

Nếu `A2` được chuyển từ inspection sang unrestricted, kiểm QM **usage decision, stock posting, material document, batch status**. Trên môi trường có quản lý chất lượng, không đơn giản sử dụng manual transfer bypass QM chỉ để báo cáo tồn khả dụng đạt 900.

### 12.3. Phối lô thử nghiệm A3

Sau khi phần `A2` được phép sử dụng theo dữ liệu nhánh:

- Trích **50 kg** từ `A1`.
- Trích **30 kg** từ `A2`.
- Ghi **80 kg** lô `A3` với traceability tới **cả hai lô cha**.

```text
A1 remaining = 400 - 50 = 350 kg
A2 remaining = 200 - 30 = 170 kg
A3 created = 50 + 30 = 80 kg

Total SP-A after blending = 350 + 170 + 80 = 600 kg
```

**Đây là thao tác pha/trộn/chuyển lô phụ trong tình huống**, không phải một lần sản xuất thêm **80 kg SP-A mới** khiến tổng A thành 680 kg. Nếu phát sinh thêm chi phí pha lô trong môi trường thực, phải theo dõi cost object tương ứng; case không cung cấp chi phí mới nên **không cộng** vào chi phí ME-20.

### 12.4. Ghi nhầm 200 kg vào lot A1 thay vì A2

Trong nhánh kiểm thử độc lập, nếu receipt của 200 kg SP-A bị ghi vào `A1` thay `A2`:

1. Tìm **material document/item gốc** đã ghi nhầm cùng order, quantity, plant, batch và stock type.
2. Kiểm có downstream posting/stock/QM decision chưa; nếu có, phối hợp QM/MM tìm đường đảo hợp lệ.
3. **Đảo đúng chứng từ/đúng item đã ghi sai** theo cơ chế cancellation (ví dụ 102 cho receipt 101, nếu phù hợp), không sửa material document trực tiếp.
4. Ghi lại receipt **200 kg vào `A2`**; kiểm inspection lot/status và trace đúng với nguyên liệu/lô sản xuất.
5. Xác minh net `SP-A` vẫn **600 kg** (A1 400, A2 200) trước nhánh A3, không thành 800 kg hoặc chỉ 400 kg.
6. Kiểm cả FI/CO reversal/receipt để không tạo double stock valuation hoặc sai giá thành.

Không điều chỉnh tỷ trọng 3:1 để “bù” lỗi batch master/receipt. Đây là **lỗi định danh lô và material movement**, không phải thay đổi công thức chia chi phí.

## 13. Đối chiếu định lượng và giá trị theo một reconciliation bridge

### 13.1. Bốn phép cân chính phải đồng thời đúng

| Cầu nối | Phép tính của ME-20 | Kỳ vọng |
|---|---|---|
| **Hoạt chất** | 250 × 40% = 100 kg | Đúng như 200 × 50%. |
| **Tổng khối lượng** | 250 + 750 = 600 + 300 + 60 + 40 | **1.000 = 1.000 kg**. |
| **Giá trị phụ phẩm** | 60 × 10.000 | **600.000 đồng**. |
| **Chi phí** | 12.600.000 = 600.000 + 9.000.000 + 3.000.000 | **Đúng 12,6 triệu**. |

**Cách sử dụng bridge:** nếu khối lượng đã cân nhưng cost chưa cân, kiểm valuation/credit/settlement. Nếu cost đã cân nhưng khối lượng thiếu 60 kg, kiểm material document và batch/lot: một **journal thủ công** có thể che được cost nhưng không sửa mass balance.

### 13.2. Các bằng chứng bắt buộc theo nguồn

| Đối tượng | Khóa truy | Trường cần lưu |
|---|---|---|
| Process order | Số order `ME-20` của bài và số SAP thật nếu khác | Plant, recipe, material list, order item, start/finish, status, period. |
| Material movement | Material document + year + item | Material, batch, movement (101/531/532), quantity/UoM, posting date. |
| Inventory | Material + plant + storage + batch + stock type | Co-product A1/A2/B1 và by-product PP-20 tách riêng. |
| QM | Inspection lot/usage decision | A1/B1 đạt, A2 chờ rồi được giải phóng. |
| CO actuals | Order number + cost element/G/L + period | Total 12.600.000, credit 600.000, net 12.000.000. |
| Apportionment | Structure + order items + equivalence numbers | A 3 / B 1; shares và split theo scope. |
| FI | Accounting document + company code + fiscal year + ledger | Inventory receipts, cost offsets, settlement; không double count. |
| Chỉnh sửa/đảo | Reversal document + reference | By-product 531/532, co-product 101/102 nếu áp dụng; lý do và approval. |

### 13.3. Kết thúc cost settlement theo đúng model

Trong model **period-based**, một process order joint production thường cần phân bổ actual costs header → items **trước** xử lý WIP, variance và settlement từng co-product. Trong model **event-based**, một số phân bổ xảy ra theo event và có lựa chọn settlement khác; không cứng nhắc chạy một transaction/manual distribution cho mọi tenant.

Ở mức nghiệm thu cho ca:

- Có bằng chứng **incurred cost = 12.600.000**.
- By-product stock receipt đúng **60 kg, 600.000**; credit được phản ánh một lần ở cost pool.
- **Net joint cost** cần phân bổ **12.000.000**.
- Equivalence 3:1 tạo cost shares **SP-A 9.000.000**, **SP-B 3.000.000**.
- Receipt valuation, WIP, variance và item settlement được đối chiếu theo **price control và configured accounting model**, không tự định nghĩa tất cả bằng zero.
- Không có **unprocessed goods movement, chưa xác minh data QM hoặc unapproved cost difference** khiến báo cáo đóng mẻ thiếu bằng chứng.

**Không lấy riêng “order balance = 0” làm bằng chứng** rằng cost apportionment đúng. Có thể một lỗi ghi 531 hai lần và một lỗi định giá khác bù nhau về số tổng; cần đối chiếu đúng từng source/receiver.

## 14. Bộ test case thực hành

### Test PPPI-ME20-01 — Phân biệt loại đầu ra

**Đề:** Mẻ có A 600 kg, B 300 kg, PP-20 60 kg, hao hụt 40 kg. Hãy nêu vật tư nào cần apportionment structure, vật tư nào ghi giảm cost, vật tư nào chỉ giải trình hao hụt.

**Tiêu chí PASS:** A/B nhận **9/3 triệu** khi phân bổ 3:1 từ net 12 triệu; PP-20 là **by-product** với receipt 60 kg và credit 600.000; 40 kg là loss, không tạo co-product order item. Không gán equivalence 3:1 cho PP-20.

### Test PPPI-ME20-02 — Chọn nguyên liệu và recipe

**Đề:** Nguyên liệu chuẩn 200 kg @50%; chỉ có NL-40 40% đã đạt và hết hạn 30/06; NL-39 hết hạn 19/06, NL-41 chưa duyệt; recipe CT-02 hiệu lực từ 18/06. Chọn input để có 100 kg hoạt chất trong bồn 1.000 kg.

**Đáp án:** `NL-40` **250 kg**, nước **750 kg**, phiếu cân **250.000 g**, tổng 1.000 kg. Bỏ `NL-39`/`NL-41`. Không dùng 200 kg NL-40 vì chỉ đạt 80 kg hoạt chất.

### Test PPPI-ME20-03 — Tính và ghi giảm giá trị phụ phẩm

**Đề:** Có 60 kg PP-20, giá trị 10.000 đồng/kg; incurred cost là 12.600.000 đồng. Sau receipt 531 đúng một lần, còn bao nhiêu để chia A/B?

**Đáp án:** Inventory phụ phẩm +**600.000**, cost offset/credit mẻ **600.000**; net joint cost = **12.000.000**. Kiểm material document/FI source và stock. Không nhập PP-20 bằng một extra co-product line 101 hoặc credit thêm journal thủ công.

### Test PPPI-ME20-04 — Phân bổ 3:1 và 2:1

**Đề:** Dùng 12.000.000 đồng net joint costs, A600kg B300kg. Phân bổ hai phương án **3:1 được duyệt** và **2:1 thử nghiệm riêng**; tính cost/kg. Không cộng hai scenarios.

**Đáp án:**

| Phương án | A cost | B cost | A cost/kg | B cost/kg |
|---|---:|---:|---:|---:|
| **3:1** | **9.000.000** | **3.000.000** | **15.000** | **10.000** |
| **2:1** | **8.000.000** | **4.000.000** | ≈**13.333,33** | ≈**13.333,33** |

Cả hai tổng **12 triệu**, khác về distribution; **600.000 đồng phụ phẩm không đổi**. Khi thực hiện trong SAP, làm trên **bản sao/test variant** có kiểm soát chứ không đổi tỷ trọng của lệnh đã settlement khi chưa được phê duyệt.

### Test PPPI-ME20-05 — Thiếu receipt PP-20

**Đề:** Xóa/không post phiếu nhập PP-20 trong bản sao kiểm thử. Bao nhiêu kg hiện được giải thích và phần cost nào còn lệch? Nêu cách phục hồi.

**Đáp án:** **940 kg** được giải thích (600+300+40), thiếu **60 kg** trên chứng từ; chưa có credit **600.000**, nên pool bị để ở 12,6 triệu thay vì 12 triệu. Tra 531 existing/pending, xác nhận chưa post, nạp **một** phiếu 531 60kg với reference ME-20, kiểm tồn/FI/CO, rồi phân bổ 9m/3m. Không tăng quantity A/B hoặc hao hụt.

### Test PPPI-ME20-06 — QM hold và truy lô

**Đề:** A1 400 đạt, A2 200 chờ, B1 300 đạt. Tính lượng co-product usable; sau khi A2 đạt, phối 50 A1 + 30 A2 → A3, còn gì?

**Đáp án:** Trước release **700 kg** usable; sau release **900 kg**. Sau phối A3, A1 **350**, A2 **170**, A3 **80**; total A vẫn **600**. Tỷ lệ chi phí A/B của mẻ không đổi vì case không cung cấp chi phí phối mới.

### Test PPPI-ME20-07 — Ghi nhầm lot và đảo phiếu

**Đề:** 200 kg A2 bị ghi nhầm thành A1. Có nên thêm một phiếu A2 200 kg rồi giữ phiếu sai?

**Đáp án:** **Không.** Đảo đúng phiếu/line đã sai theo quyền và QM flow, sau đó ghi receipt mới đúng A2. Trước nhánh phối A3, A1 **400**, A2 **200**, B1 **300**; không tăng tổng A lên 800 hoặc nhân đôi stock/cost.

## 15. Các lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân cần điều tra | Kiểm chứng và hành động |
|---|---|---|
| A/B đã nhập nhưng không có cost shares | Missing/incorrect apportionment structure hoặc chưa chạy phân bổ theo model | Kiểm co-product flag, multi-items, equivalence/settlement rules, production accounting status. |
| Chi phí bị chia cho PP-20 như A/B | PP-20 bị cấu hình là co-product | Kiểm material master/BOM item flags và approved design. |
| Tổng cost ròng = 12,6 triệu | Thiếu receipt/credit PP-20 | Tra 531 và FI credit, không gán A9.45/B3.15 là đúng. |
| Tổng cost ròng = 11,4 triệu | Có thể credit PP-20 **hai lần** | Tra movement 531 duplicate/manual FI credit; tổng 12,6−1,2=11,4. |
| Tồn PP-20 chưa có dù hóa đơn/CO đã giảm | Receipt thiếu, posting không cập nhật kho hoặc cost manual credit không có vật lý | Đối chiếu material docs/FI link/CO cost object. |
| Co-product total 900 nhưng usable 700 | A2 đang QM inspection | Kiểm usage decision và stock type; không đổi equivalence numbers. |
| Stock SP-A thành 800 kg | A2 bị nhập chồng hoặc A3 tạo thêm không trừ lot cha | Truy material document/reversal và lot genealogy. |
| Tổng khối lượng chỉ 940 kg | PP-20 chưa được ghi trên hồ sơ kho | Tìm receipt 60 kg; không đổi hao hụt 40. |
| Tổng khối lượng >1.000 kg | Duplicate receipt hoặc UoM conversion lỗi | Kiểm 250.000g ↔ 250kg và các material docs. |
| Cost/kg A sai nhưng total A+B đúng | Equivalence 2:1 thay vì 3:1 hoặc dùng wrong denominator | Xem approved structure và produced qty A600/B300. |
| A/B GR value khác 9m/3m nhưng cost split đúng | Standard price, GR valuation, variance/settlement | Tách MM initial GR from CO actual apportionment. |
| NL-39/NL-41 được cấp phát | Hết hạn/chưa release nhưng chọn sai lot | Dừng xử lý lô, phối hợp QM và PP-PI, xử lý chứng từ đã post theo policy. |
| Hai item co-products xuất hiện trên order nhưng thiếu PP-20 | By-product BOM negative component không copy hoặc bị delete | Kiểm recipe/BOM/material list version, reservation. |
| Order balance về zero nhưng phân bổ sai | Bù trừ accounting, sai equivalence, valuation/manual journal | Xem order-item shares, material valuation và FI original references. |

## 16. Mẫu hồ sơ nghiệm thu và quyền xử lý

### 16.1. Mẫu reconciliation worksheet

```text
Case:                          nha-may / ME-20
Plant / Process order:         NM01 / ME-20
Date / currency:              20/06/2026 / VND
Master recipe:                CT-02 (valid from 18/06)
Input raw material/batch:     NL-40 / 250 kg @40%
Input water:                  750 kg
Active ingredient:            100 kg
Batch capacity:               1.000 kg

Produced co-product A:        600 kg (A1 400, A2 200)
Produced co-product B:        300 kg (B1 300)
By-product PP-20:             60 kg, 10.000 VND/kg
Loss:                         40 kg
Mass input / output:          1.000 / 1.000 kg
Usable A+B before QM A2 UD:   700 kg
Usable A+B after QM A2 UD:    900 kg

Total incurred actual cost:   12.600.000 VND
By-product receipt (531):       600.000 VND (one document)
Net cost pool:                12.000.000 VND
Approved A:B ratio:           3:1
SP-A share:                    9.000.000 VND
SP-B share:                    3.000.000 VND
Check: 9m + 3m + 0.6m:       12.600.000 VND

Material doc IDs:             <real numbers/year/items>
CO distributions:             <run/doc/order item numbers>
FI journal IDs:               <company code/document/year/ledger>
QM decisions:                 <inspection lot/usage decision>
Exception log / owner:        <links/names>
Final status:                 <PASS/FAIL/PENDING>
```

### 16.2. Phân công và phê duyệt

| Vai trò | Trách nhiệm |
|---|---|
| **PP-PI functional** | Recipe/material list, order items, by-product component và confirmations. |
| **Master Data** | Co-product indicators, BOM item flags/negative quantities, valuation class/price control. |
| **QM** | NL-40 release, A1/A2/B1 inspection và usage decision, batch genealogy. |
| **Warehouse/MM** | 101/531/532, tồn lô và quantity ledger, tránh duplicate. |
| **CO-PC/Controlling** | Apportionment 3:1, source structure, distribution, WIP/variance/settlement. |
| **FI** | G/L inventory/offset, accounting period/currency, chứng từ giá trị và audit. |
| **Process owner** | Phê duyệt thay đổi ratio, cách xử lý missing/duplicate receipt, kỳ và đóng mẻ. |

Chỉ đóng bài khi **đúng bốn lớp**: nguyên liệu/hàm lượng, mass balance, quantity/QM và cost/ledger. Một chữ **“settled”** trên order status không thay thế kiểm chứng từng lớp.

## 17. Câu hỏi kiểm tra chuyên môn

1. Đồng sản phẩm khác phụ phẩm ở **order item**, **cách định giá** và **apportionment** thế nào?
2. Trong ME-20, tại sao `PP-20` 60 kg × 10.000 đồng/kg **không được nhận 1 phần chi phí theo tỷ lệ 3:1**?
3. Vì sao movement **531** là **receipt by-product** dù có thể được thao tác từ luồng Goods Issue?
4. Công thức chuẩn 200 kg @50% hoạt chất cần thay bằng bao nhiêu kg `NL-40` @40%, và nước bao nhiêu để không quá bồn 1.000 kg?
5. Mẻ đã tạo SP-A600, SP-B300, PP-20 60 và hao hụt40, tại sao tổng mass 1.000? Nếu thiếu receipt PP-20, tại sao hệ thống chỉ giải thích được 940?
6. Vì sao cost pool 12,6 triệu phải trừ 600.000 **trước** khi phân bổ?
7. Tỷ trọng 3:1 cho 12 triệu net cost cho ra A/B bao nhiêu và cost/kg?
8. Đổi tỷ trọng 2:1 làm tổng chi phí mẻ tăng hay không? Chi phí chênh giữa A và B thế nào?
9. `A2` 200 kg chờ QM có bị loại khỏi mẫu số cost allocation A600kg trong case không?
10. Khi có 60 kg PP-20 đã post 531 nhưng user gửi lại message, có được post lần nữa không?
11. Khi 200 kg A2 bị ghi nhầm vào A1, cần điều chỉnh apportionment hay material document/batch?
12. Tại sao initial inventory value tại GR 101 có thể khác cost shares 9m/3m?
13. Trong period-based production accounting, vì sao preliminary settlement cho co-products nên được xem xét trước WIP/variance?
14. Những bằng chứng nào cần có để khẳng định **by-product credit đã thực sự vào CO/FI**?

### Đáp án tóm tắt

1. Co-product là order item có phần actual cost được phân bổ; by-product thường là âm component, không có item chia cost và ghi giảm mẻ bằng giá trị nhập.
2. 3:1 là tỷ trọng **A:B**, còn PP-20 **credit 600.000 riêng**.
3. 531 có ý nghĩa **goods receipt by-product** trên stock dù giao diện reference component nằm trong Goods Issue.
4. **250 kg NL-40 + 750 kg nước**; 250.000 g = 250 kg.
5. 600+300+60+40=1.000; thiếu chứng từ 531 60 kg thì mới có 940 được giải trình trên hồ sơ.
6. Vì 600.000 là **giá trị thu hồi**; net=12 triệu.
7. **A9 triệu/600 = 15.000/kg; B3 triệu/300 = 10.000/kg**.
8. Tổng vẫn **12 triệu A+B**, A giảm 1 triệu còn 8 triệu, B tăng 1 triệu lên 4 triệu; cost/kg mỗi bên xấp xỉ 13.333,33.
9. **Không**, ca quy định dùng lượng đã sản xuất A600/B300; usable là vấn đề QM khác.
10. **Không**, kiểm event ID/material document và reversal khi có duplicate.
11. Sửa/chuyển chứng từ nhận theo approval và quy trình QM; giữ A1=400, A2=200.
12. GR định giá theo material price control; actual apportionment và variance/settlement là bước riêng.
13. Vì WIP/variance/settlement có thể tính ở **co-product order item level** sau khi phân bổ.
14. Material doc 531, FI accounting doc/valuation, CO order credit, net cost 12m và không double count.

## 18. Tài liệu SAP chính thức để đối chiếu

Chọn đúng **SAP product/release và mô hình event-based/period-based** của tenant trước khi thao tác:

- [SAP Help – Joint Production](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/753b77a7bb224b5dac3c80ebc0f57b13.html): phân biệt main/co-product/by-product, co-product indicator, order item, apportionment và luồng credit/stock.
- [SAP Help – Co- and By-Products](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/af04b753128eb44ce10000000a174cb4.html): co-products có order items, by-product định giá theo material master.
- [SAP Help – Co-Products: Costs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/b504b753128eb44ce10000000a174cb4.html): apportionment structure/equivalence numbers, settlement rules.
- [SAP Help – Special Requirements in Joint Production](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/8bef4453a10ae344e10000000a423f68.html): PP-PI joint production, cost object controlling, order header và item-level settlement.
- [SAP Help – Preliminary Settlement for Co-Products](https://help.sap.com/docs/sap_s4hana_on-premise/5e23dc8fe9be4fd496f8ab556667ea05/3ed10653c511bc0ce10000000a4450e5-2243.html): period-based cost distribution trước WIP/variance.
- [SAP Help – Goods Movement Type (531 – by-product receipt)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/8b7b5fe73ef54063a2bfcfbe83cebd38.html): ý nghĩa vật lý của 531.
- [SAP Help – Goods Receipt of By-Products](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/fd63bd534f22b44ce10000000a174cb4.html): planned/unplanned by-product và receipt qua order/reservation.

**Kết luận:** `ME-20` tạo **600 kg SP-A và 300 kg SP-B** cần chia chi phí chung; `PP-20` là **60 kg phụ phẩm giá trị 600.000 đồng ghi giảm mẻ**, còn **40 kg** là hao hụt. Bằng chứng đúng phải giải thích đồng thời **1.000 kg vật chất** và **12.600.000 đồng giá trị**, trong đó **12.000.000 đồng được phân bổ A:B=3:1 thành 9.000.000 và 3.000.000 đồng**. Nếu thiếu material document 531, phải khôi phục đúng phiếu và kiểm lặp trước khi kết thúc/settle mẻ, chứ không đổi tỷ lệ để che thiếu cost credit.
