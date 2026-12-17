# Thực hành truy từ mẻ ME-20 về chứng từ vật tư, kết quả kiểm tra và chi phí từng đầu ra

## 1. Bối cảnh, phạm vi và kết quả học tập

Trong **SAP Production Planning for Process Industries (PP-PI)**, một **process order** không chỉ sản xuất một thành phẩm. Cùng một mẻ phối trộn có thể tiêu thụ nhiều lô nguyên liệu, sinh ra **đồng sản phẩm (co-products)**, **phụ phẩm (by-products)**, lượng **hao hụt**, và các lô đầu ra có **trạng thái kiểm tra chất lượng khác nhau**. Nhân viên SAP Functional phải lần được một kết quả từ **công thức → lệnh mẻ → phiếu cân/xuất → chứng từ nhập từng đầu ra → lô kiểm nghiệm → chi phí và bút toán**.

Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI** của **SAP_FUNCTIONAL**, dịch vụ về cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch.

**Tình huống thực hành:** **PRACTICE_CONTEXT_ID = nha-may**, phần **“Mẻ phối trộn ME-20”** thuộc bộ dữ liệu **NM-06**, nhà máy **NM01**, tháng **06/2026**, thời gian Việt Nam. **Bỏ qua thuế**. Các mã như **ME-20, CT-02, NL-40, A1, A2, B1, PP-20, A3** là mã giả lập của ca học; không tự thay bằng số chứng từ SAP tưởng tượng.

**Giới hạn phạm vi:** những nhánh **MO-06/MO-07, SO-M6, MX-01, EQ-01/PM-22** trong bộ tình huống là **ca riêng**, không cộng nguyên liệu, sản lượng hoặc chi phí bảo trì của chúng vào mẻ **ME-20**. Bài chỉ sử dụng nhánh ME-20 và các biến thể đã được mô tả cho nhánh này. Trường hợp nêu thêm để giải thích tính năng SAP sẽ được đánh dấu là **ví dụ độc lập**, không sửa dữ kiện nguồn.

Sau bài này, bạn có thể:

1. Truy **ME-20 → công thức CT-02 → lô NL-40 → chứng từ GI nguyên liệu → GR của SP-A/SP-B/PP-20 → QM → FI/CO** theo đúng khóa tham chiếu.
2. Tính lại lượng **hoạt chất 100 kg**, lượng cân **250 kg nguyên liệu 40% + 750 kg nước**, và cân bằng **1.000 kg đầu vào = 1.000 kg đầu ra kể cả hao hụt**.
3. Phân biệt **600 kg SP-A đã sản xuất** với **400 kg A1 khả dụng + 200 kg A2 còn chờ kiểm**, rồi tính lượng khả dụng khi A2 được giải phóng.
4. Kiểm vai trò của **60 kg phụ phẩm PP-20, giá trị thu hồi 600.000 đồng**, và phân bổ **12.000.000 đồng** còn lại giữa hai đồng sản phẩm theo tỷ lệ **3:1**.
5. Phát hiện các lỗi **bỏ GR phụ phẩm**, **nhập nhầm 200 kg A2 vào A1**, **dùng lô không hợp lệ**, và **truy xuất sau phối lô A3**; chọn cách sửa có tham chiếu, không post tăng trùng.
6. Tạo bảng đối chiếu **số lượng – trạng thái QM – giá trị – chứng từ** và thực hiện bộ kiểm thử UAT trên hệ thống QA.

> **Nguyên tắc kiểm chứng:** SAP PP-PI có nhiều biến thể về master recipe, PI sheet/process message, goods movements, cost distribution, actual costing và event-based accounting. Các movement types và giao dịch nêu trong bài là **công cụ thường gặp**, không phải khẳng định hệ thống nào cũng đã bật tự động. Chỉ đánh PASS khi đã xem **chứng từ và cấu hình thực tế**.

## 2. Bản đồ các lớp dữ liệu cần lần theo

~~~mermaid
flowchart TD
    A["CT-02: công thức hiệu lực từ 18/06"] --> B["Process order ME-20, ngày 20/06"]
    C["Batch NL-40: 40%, kiểm nghiệm đạt, hạn 30/06"] --> B
    X["NL-39 hết hạn; NL-41 chưa duyệt"] -. "Không được chọn" .-> B
    B --> D["Phiếu cân: NL-40 250.000 g = 250 kg; nước 750 kg"]
    D --> E["Goods issue nguyên liệu / Process message / FI-CO"]
    E --> F["Mẻ 1.000 kg, kiểm tra process và mass balance"]
    F --> G["Co-product SP-A 600 kg"]
    F --> H["Co-product SP-B 300 kg"]
    F --> I["By-product PP-20 60 kg"]
    F --> J["Hao hụt 40 kg: không GR thành phẩm"]
    G --> G1["A1: 400 kg đạt"]
    G --> G2["A2: 200 kg chờ QM"]
    H --> H1["B1: 300 kg đạt"]
    G2 --> Q["QM results/usage decision/stock status"]
    I --> K["GR phụ phẩm + credit 600.000 đồng"]
    E --> L["Cost pool ME-20: 12.600.000 đồng"]
    K --> M["Chi phí còn phân bổ: 12.000.000 đồng"]
    L --> M
    M --> N["SP-A: 9.000.000 đồng theo 3 phần"]
    M --> O["SP-B: 3.000.000 đồng theo 1 phần"]
~~~

Sơ đồ mô tả **liên kết nghiệp vụ mong đợi**; một process order có thể có **nhiều material documents, inspection lots, confirmations, process messages và accounting documents**. **Một số chứng từ chưa được cung cấp số ID** trong dữ liệu bài học, nên khi thực hành phải lấy **số thật do hệ thống QA tạo**, không dùng tên batch như thể đó là số material document.

### 2.1. Bảy lớp bằng chứng

| Lớp | Đối tượng trong bài | Câu hỏi kiểm tra |
|---|---|---|
| **Master data / công thức** | **CT-02**, công thức chuẩn 1.000 kg, nguyên liệu 40%, lô đạt | Công thức nào có hiệu lực, nồng độ thực và lượng cân nào được chấp thuận? |
| **Process order** | **ME-20**, phase/operation, nguyên vật liệu và đầu ra | Lệnh lấy đúng phiên bản recipe, có khai đồng sản phẩm/phụ phẩm và nguồn chi phí? |
| **Actual process / phiếu cân** | **250.000 g NL-40**, **750 kg nước** | Lượng thực cân và nguồn batch có khớp lệnh, có trùng process message không? |
| **MM / Batch Management** | GI đầu vào; GR **A1, A2, B1, PP-20** | Có material document theo từng sản phẩm/lô, movement type, quantity và posting date? |
| **QM** | **NL-40 đạt**; **A1, B1 đạt**, **A2 chờ kiểm** | Có inspection lot/results/usage decision và stock type tương ứng? |
| **CO-PC / FI** | Cost pool **12.600.000**, by-product credit **600.000**, co-product split **9.000.000/3.000.000** | Đã phân bổ giá trị đúng, có bị thiếu credit hoặc ghi đôi chi phí? |
| **Genealogy / correction** | A3 từ **50 kg A1 + 30 kg A2**; nhánh nhập sai 200 kg | Truy được lô cha, phiếu đảo và phiếu nhập sửa mà không nhân sản lượng? |

### 2.2. Các khóa tham chiếu cần lưu

Một dòng kiểm soát không nên chỉ có “ME-20, A1, 400 kg”. Hãy ghi thêm **plant, material, batch, process order, phase, material document + fiscal year + item, posting date/time, UoM, stock type, inspection lot ID (nếu có), CO order item và FI accounting document**. Nếu dữ liệu đi qua PI sheet hoặc MES, ghi **process message ID/correlation ID** để tránh xử lý trùng.

**Lưu ý:** **Batch A1** là lô của **SP-A**, còn **B1** là lô của **SP-B**; hai tên giống kiểu chữ cái–số không biến chúng thành cùng material. **PP-20** là **phụ phẩm**, không phải lệnh PM hay process order khác.

## 3. Khóa dữ kiện ME-20 trước khi làm bất kỳ phép tính nào

### 3.1. Đầu vào và điều kiện phát hành

| Thuộc tính | Dữ liệu gốc | Cách dùng |
|---|---|---|
| Nhà máy, ngày mẻ | **NM01**, **20/06/2026** | Lấy đúng plant, posting/cutoff và recipe effectivity. |
| Công thức được phép dùng | **CT-02**, có hiệu lực **từ 18/06/2026** | Kiểm recipe trên lệnh **ME-20**, không lấy công thức cũ khi phát hành. |
| Công thức chuẩn 1.000 kg | **200 kg nguyên liệu 50% + 800 kg nước** | Là điểm so về **100 kg hoạt chất**, không phải lượng cân thực của NL-40. |
| Nguyên liệu thực tế | **NL-40**, nồng độ **40%**, đã đạt kiểm nghiệm | Phải chỉnh khối lượng dùng để giữ hoạt chất. |
| Hạn NL-40 | **30/06/2026** | Ngày mẻ 20/06 nằm trong hạn theo dữ kiện. |
| Lô NL-39 | **Hết hạn 19/06/2026** | Không dùng ngày 20/06. |
| Lô NL-41 | **Chưa được duyệt** | Không dùng thay NL-40 khi chưa qua QM/phê duyệt. |
| Bồn phối trộn | Tối đa **1.000 kg** | Tổng lượng thực nạp không được vượt 1.000 kg. |
| Phiếu cân nguyên liệu | **250.000 g** | Tương đương **250 kg**, không phải 250.000 kg. |
| Thuế | **Bỏ qua** | Không cộng VAT vào cost pool hoặc các GR minh họa. |

### 3.2. Đầu ra, trạng thái và chi phí được giao

| Đối tượng | Lượng sản xuất | Phân lô/trạng thái theo tình huống | Giá trị/ý nghĩa |
|---|---:|---|---|
| **SP-A** – co-product | **600 kg** | **A1: 400 kg đạt**; **A2: 200 kg chờ kiểm** | Nhận **9.000.000 đồng** với tỷ lệ phân bổ 3:1. |
| **SP-B** – co-product | **300 kg** | **B1: 300 kg đạt** | Nhận **3.000.000 đồng** với tỷ lệ phân bổ 3:1. |
| **PP-20** – by-product | **60 kg** | Có phiếu nhập riêng cần kiểm | **10.000 đồng/kg**, ghi giảm chi phí **600.000 đồng**. |
| **Hao hụt** | **40 kg** | Ghi riêng; **không nhập kho** | Nằm trong cân bằng khối lượng, không tự tạo GR. |
| **Chi phí chung của mẻ** | Không phải sản lượng | **ME-20 cost pool** | **12.600.000 đồng trước credit phụ phẩm**. |
| **Còn phân bổ A/B** | Không phải sản lượng | Sau credit 600.000 đồng | **12.000.000 đồng**, chia **3 phần A : 1 phần B**. |

**Tách quantity khỏi accounting amount:** 60 kg phụ phẩm không được cộng như **một đồng sản phẩm thứ ba** trong tỷ lệ phân bổ **3:1**. **40 kg hao hụt** không được gán là một lô thành phẩm. **A2 chưa được phép sử dụng** không có nghĩa 200 kg đó **chưa được sản xuất hoặc chưa phát sinh chi phí**.

## 4. Kiểm định công thức CT-02, nồng độ và phiếu cân

### 4.1. Từ công thức chuẩn sang mẻ thực

Công thức chuẩn:

~~~text
Nguyên liệu chuẩn    = 200 kg × 50% = 100 kg hoạt chất
Nước chuẩn           = 800 kg
Khối lượng toàn mẻ   = 200 + 800 = 1.000 kg
~~~

Trong thực tế lô **NL-40 chỉ có 40%**. Để giữ **100 kg hoạt chất**:

\[
Q_{\mathrm{NL40}} = \frac{100\ \mathrm{kg\ hoạt\ chất}}{0{,}40} = 250\ \mathrm{kg}.
\]

\[
Q_{\mathrm{nước}} = 1.000 - 250 = 750\ \mathrm{kg}.
\]

~~~text
NL-40 thực dùng       = 250 kg × 40% = 100 kg hoạt chất
Nước thực dùng        = 750 kg
Tổng lượng phối trộn  = 250 + 750 = 1.000 kg
Giới hạn bồn          = 1.000 kg → vừa đủ, không vượt
Phiếu cân              = 250.000 g ÷ 1.000 = 250 kg
~~~

**Hai lỗi thử nghiệm cần bắt**:

1. **Giữ 200 kg nhưng dùng NL-40 40%:** chỉ thu được **80 kg hoạt chất** (200 × 0,40), thiếu **20 kg hoạt chất** so yêu cầu; không đạt nồng độ. Không chỉ sửa field concentration sau khi đã cân.
2. **Dùng 250 kg NL-40 nhưng giữ 800 kg nước:** tổng **1.050 kg**, vượt giới hạn bồn **50 kg**. Phải giảm nước còn **750 kg** theo CT-02 và hướng dẫn phối trộn được duyệt.

Không suy rằng SAP tự động tính lại cả BOM/master recipe cho mỗi batch concentration nếu hệ thống chưa cấu hình **batch-specific UoM, active ingredient management, recipe adjustment, batch determination/characteristics hoặc chức năng tương đương**. Trong ca thực hành, lượng **250/750 đã là phép tính được phê duyệt**; người kiểm thử phải so kế hoạch với **phiếu cân thực tế**, xác nhận người có quyền duyệt điều chỉnh rồi mới phát hành/ghi nhận.

### 4.2. Xác minh batch nào được chọn

| Lô đầu vào | Nồng độ/trạng thái | Ngày mẻ 20/06 | Quyết định |
|---|---|---|---|
| **NL-40** | **40%**, đã đạt QM, hạn **30/06** | Trong hạn và được duyệt | **Được chọn**, lượng 250 kg. |
| **NL-39** | Hết hạn **19/06** | Đã quá hạn **1 ngày** | **Không dùng**. |
| **NL-41** | Chưa được duyệt | Chưa có bằng chứng quality release | **Không dùng**. |

Trong hệ thống thật, xem **batch master/classification**, **shelf-life expiration date**, **stock status** và **QM decision** nếu áp dụng. Hệ thống có thể dùng date determination/tolerance đặc thù; bài này sử dụng **quyết định đúng theo dữ kiện ca**. Không tự chuyển batch chưa đạt sang unrestricted hoặc đổi hạn để vượt chặn.

### 4.3. Bằng chứng tại công đoạn cân

Giữ các cặp dữ liệu:

~~~text
ME-20 | CT-02 | 20/06/2026 | NL-40 | 40% | 250.000 g | 250 kg
ME-20 | CT-02 | 20/06/2026 | Nước  |        |          | 750 kg
Reference: phiếu cân thực, time/user/phê duyệt, process message ID nếu có
~~~

Đây là **khung trường đối chiếu**, không phải dữ liệu import thực thi hay một file được tạo. Một lỗi đơn vị **g ↔ kg** có thể khiến phần mềm đọc **250.000 g thành 250.000 kg**, vượt công suất mẻ rất lớn. Cần chuẩn hóa theo **base UoM** và đọc chỉ báo dấu phân cách hàng nghìn/thập phân của nguồn cân trước khi post.

## 5. Truy từ mẻ ME-20 đến từng chứng từ vật tư

### 5.1. Đọc process order trước khi xem material documents

Trong môi trường SAP GUI hỗ trợ PP-PI, **COR3 – Display Process Order** là điểm xuất phát thông dụng. Tìm **ME-20** (mã order của ca giả lập được ánh xạ sang order number thực của QA), rồi kiểm:

1. **Order header:** plant, loại lệnh, status, ngày tạo/release, ngày chạy dự kiến/thực tế, người chịu trách nhiệm.
2. **Master recipe / production version:** đúng **CT-02 hiệu lực 18/06**, quantity target **1.000 kg**, các operations/phases và resources.
3. **Material list/reservations:** **NL-40 250 kg**, **nước 750 kg** theo phê duyệt; dấu co-product/by-product, order item và đơn vị UoM.
4. **Batch assignments:** batch nguồn NL-40 hợp lệ, các batch đầu ra SP-A **A1/A2** và SP-B **B1** nếu đã được tạo/ghi vào order hoặc GR.
5. **Costs/settlement data:** cost pool thực, co-product indicators, apportionment structure/equivalence numbers hoặc phương pháp phân bổ được thiết kế.
6. **Document flow:** goods movements, confirmation, process messages, inspection lots, FI/CO và settlement references.

**Đừng kết luận “đã tiêu thụ 250 kg” chỉ vì material list dự kiến 250 kg.** Phải xem **goods issue thật** hoặc process message đã post đến MM, không chỉ reservation; tương tự **planned co-product 600 kg** chưa có nghĩa đã GR vào kho.

### 5.2. Chuỗi bước và chứng từ mong đợi

| Bước | Bằng chứng nghiệp vụ | Loại record/chứng từ cần tìm | Điều kiện PASS |
|---|---|---|---|
| **P1 – Recipe** | CT-02, ngày hiệu lực, phép tính hoạt chất | Master recipe, process order component list, approval | ME-20 giữ target 100 kg hoạt chất và tổng cân 1.000 kg. |
| **P2 – Batch release** | NL-40 còn hạn, đạt kiểm nghiệm; NL-39/NL-41 loại | Batch master/classification, QM status/inspection | Chỉ batch được duyệt có quyền cấp. |
| **P3 – Weighing** | Phiếu cân 250.000 g NL-40 và nước 750 kg | PI sheet, weigh slip, MES/scale event và process message nếu có | Source event đúng mẻ/batch/UoM/time, không trùng. |
| **P4 – Goods issue** | NL-40 250 kg và nước 750 kg được ghi nhận như thực tế | Material document GI thường là **261** nếu là stock issue cho process order; hoặc dữ liệu tiêu hao quy trình đã cấu hình | Không cấp sai batch, sai lượng hoặc tạo GI hai lần. |
| **P5 – Phase confirmation** | Sản xuất thực 1.000 kg và các thông số | Process-order phase confirmation/PI sheet/process messages | Yield, phase status và actual không bị ghi trùng. |
| **P6 – Co-product receipt** | SP-A **A1 400**, **A2 200**; SP-B **B1 300** | Material documents GR thường **101** cho mỗi item/batch, order item references | Tổng 600/300, đúng batch/stock type và status QM. |
| **P7 – By-product receipt** | **PP-20 60 kg** | Reservation âm/by-product receipt, movement thường **531**, hoặc luồng riêng theo cấu hình | Có **receipt riêng 60 kg**, không cộng vào SP-A/B. |
| **P8 – Loss record** | Hao hụt **40 kg** | Batch/process mass balance, confirmation/loss reason/report | Ghi đủ 40 kg vào cân bằng, **không tự GR 40 kg**. |
| **P9 – QM** | A1 đạt, A2 chờ, B1 đạt | Inspection lot, results, usage decision, stock posting/batch status | A2 không được xuất dùng khi chưa đạt điều kiện release. |
| **P10 – CO/FI** | Debit cost pool, credit PP-20 và cost split A/B | Cost analysis, order items, FI/CO journal and settlement | Cost pool 12,6 triệu, by-product 0,6 triệu, A/B 9/3 triệu theo giả định. |

**Nguồn nguyên liệu nước có thể khác quản lý kho theo từng công ty.** Nếu nước được đo bằng thiết bị/bồn và ghi tiêu hao qua process control thay vì vật tư quản lý stock, **không tự chế một material document 261 cho nước**. SOP phải ghi **nguồn dữ liệu 750 kg** thật sự và cách hệ thống đưa nó vào order/mass balance.

### 5.3. Phân biệt record kế hoạch và record đã post

| Trường đọc trong SAP | Chứng minh được gì? | Chưa chứng minh được gì? |
|---|---|---|
| **Order component planned quantity** | Theo recipe/BOM cần nguyên liệu bao nhiêu. | Nguyên liệu đã rời kho hoặc cân đúng batch. |
| **Batch reservation** | Hàng được chỉ định dự kiến. | Lô đó thật sự đã GI và còn đủ điều kiện QM. |
| **Process message status = created/sent** | Message có trong hệ thống/tới một mức xử lý. | Destination MM/FI đã post chứng từ thành công. |
| **Confirmation completed** | Phase/order được xác nhận theo dữ liệu nguồn. | Tất cả auto goods movements đã post, không còn lỗi follow-up. |
| **Material document 101/531** | Giao dịch tăng stock cho product/batch đã được post. | Product đã qua QM để được dùng; giá thành cuối đã quyết toán. |
| **Inspection result đạt** | Các đặc tính đã đo đạt theo kết quả. | Lô đã có **usage decision** và chuyển sang unrestricted. |
| **Actual cost report** | Chi phí được ghi vào order/order items theo measure đang xem. | FI stock values bằng hệt allocation nếu material dùng standard price. |

Với mỗi material movement nên ghi **movement type, quantity, base UoM, material/batch, plant, stock type, posting date, material document + fiscal year, order reference, reversal reference nếu có**. Không đếm số lượng theo tổng material documents mà bỏ qua **reversal**.

### 5.4. Từ process message/PI sheet sang chứng từ thực

SAP PP-PI có thể truyền **control recipe** đến **PI sheet** hoặc hệ thống điều khiển/MES và nhận **process messages** chứa lượng cân, phase confirmation hoặc yêu cầu post goods movement. Trong hệ thống có chức năng phù hợp, **Process Message Monitor** giúp đọc **message category, originator, sending/processing status, destination, processing log**. Không có nghĩa mọi môi trường đều dùng PI sheet hay process messages; một số quy trình nhập manual confirmations/MM goods movements.

Nếu phiếu cân 250.000 g được gửi **hai lần**:

~~~text
Source weigh event: ME-20 / NL-40 / 250.000 g / event ID gốc
Message 1: đã ghi receipt/consumption tương ứng trong ERP
Message 2: retry cùng event ID (hoặc cùng business key)

Expected net consumption = 250 kg (không phải 500 kg)
~~~

Người kiểm thử phải phân biệt **duplicate message** với **hai lượt cân có thật**. Kiểm business key, material document, order/phase và thời điểm. Nếu message đã xử lý nhưng acknowledgment lỗi, **retry không được ghi tăng lần thứ hai**. Không tạo thêm GI tay trước khi xác định ERP đã post gì.

## 6. Đối chiếu cân bằng khối lượng đầu vào và đầu ra

### 6.1. Bài toán mass balance ME-20

**Tất cả đơn vị dưới đây là kg** trong cùng một mẻ. Phân biệt **sản lượng vật lý**, **GR đã ghi**, **stock đạt QM** và **hao hụt ghi nhận**.

| Đầu vào | Kg | Đầu ra/số lượng giải thích | Kg |
|---|---:|---|---:|
| **NL-40 (40%)** | **250** | **SP-A** | **600** |
| **Nước** | **750** | **SP-B** | **300** |
| | | **PP-20 phụ phẩm** | **60** |
| | | **Hao hụt không nhập kho** | **40** |
| **Tổng đầu vào** | **1.000** | **Tổng đầu ra gồm hao hụt** | **1.000** |

~~~text
Khối lượng nạp bồn      = 250 + 750 = 1.000 kg
Tổng đồng sản phẩm      = 600 + 300 = 900 kg
Phụ phẩm                = 60 kg
Hao hụt                 = 40 kg
Tổng giải thích         = 900 + 60 + 40 = 1.000 kg
Mass difference         = 1.000 − 1.000 = 0 kg

Tổng lượng hàng có GR theo nghiệp vụ = 600 + 300 + 60 = 960 kg
Hao hụt không GR                       = 40 kg
~~~

Trong ví dụ, **hao hụt 40 kg không được nhân với đơn giá phụ phẩm 10.000 đồng/kg**. Đó là **hai đối tượng khác nhau**: PP-20 là một by-product có thu hồi, còn hao hụt là lượng vật chất thất thoát/không thu hồi được. Nếu muốn đánh giá chi phí của hao hụt, phải theo **costing policy** và các định mức/variance được duyệt, không tạo chứng từ stock cho lượng không tồn tại.

### 6.2. Cân bằng khối lượng khác lượng được phép sử dụng

Ở trạng thái **trước khi QM giải phóng A2**:

~~~text
SP-A đã sản xuất  = 400 (A1) + 200 (A2) = 600 kg
SP-B đã sản xuất  = 300 (B1)             = 300 kg
Co-products produced = 900 kg

SP-A được phép dùng = 400 kg từ A1
SP-B được phép dùng = 300 kg từ B1
Co-products usable  = 400 + 300 = 700 kg

SP-A còn chờ QM      = 200 kg từ A2
~~~

**700 kg khả dụng không phải “tổng sản lượng”**. Công thức mass balance vẫn dùng **600 kg SP-A + 300 kg SP-B**, kể cả khi 200 kg A2 chưa được phép cấp cho sản xuất/giao hàng. Cũng không cộng **60 kg PP-20** vào chỉ số **đồng sản phẩm khả dụng** được đề bài yêu cầu; nếu tổ chức muốn theo dõi hàng phụ phẩm có thể bán, phải định nghĩa một KPI khác.

Sau khi **QM ra quyết định A2 đạt và thực hiện stock posting phù hợp**:

~~~text
SP-A usable = A1 400 + A2 200 = 600 kg
SP-B usable = B1 300          = 300 kg
Co-products usable            = 900 kg
Tăng usable do release A2     = 900 − 700 = 200 kg
~~~

Lượng **produced 900 kg không tăng** tại thời điểm release; chỉ trạng thái sử dụng của **200 kg A2** chuyển từ chờ kiểm sang đủ điều kiện, nếu đúng cấu hình stock/QM. Một **usage decision** không tự tạo thêm **200 kg process output**.

### 6.3. Lỗi bỏ phiếu GR PP-20

Tình huống đã chỉ rõ một biến thể kiểm thử: **bỏ phiếu nhập 60 kg phụ phẩm PP-20** để tạo lỗi. Nếu các chứng từ khác đều đã phản ánh đúng:

~~~text
Đồng sản phẩm đã GR    = 600 + 300 = 900 kg
Hao hụt giải thích     = 40 kg
Tổng giải thích được   = 900 + 40 = 940 kg
Đầu vào                = 1.000 kg
Khoảng thiếu truy vết  = 1.000 − 940 = 60 kg
~~~

**Không được tăng SP-A từ 600 lên 660 hoặc SP-B từ 300 lên 360 kg** để “khớp 1.000 kg”; hàng vật lý PP-20 là **phụ phẩm riêng**. Phải kiểm **ME-20 order material list/reservation, process message, material document 531 tương ứng, số lượng 60 kg, batch/stock type và FI/CO credit**. Nếu thật sự **chưa có phiếu**, thực hiện **nạp bù đúng phiếu PP-20** theo quyền và cut-off, không post trùng nếu phiếu đã có nhưng báo cáo chưa cập nhật.

Khi PP-20 được ghi nhận đủ **60 kg**:

~~~text
Total explained = 600 + 300 + 60 + 40 = 1.000 kg
Mass difference = 0
~~~

**Lưu ý lịch sử:** việc nạp bù sau cutoff có thể ảnh hưởng **posting period và cost period**. Đừng tự backdate sang kỳ đã đóng. Nếu PI sheet/MES tạo message nhưng ERP material document chưa tồn tại, xử lý **integration status** trước khi post bổ sung thủ công.

### 6.4. Kiểm tra không đếm hai lần

Ví dụ một receipt **SP-A/A1 400 kg** có thể xuất hiện đồng thời trong **process-order display, material document list, batch where-used và stock overview**. Chúng là **bốn góc nhìn của một nghiệp vụ**, không phải bốn lần nhập hàng.

Quy tắc đối chiếu:

- Tính **net posted movements** dựa trên **material document/item/movement/reversal**.
- Nếu record bị đảo, tính cả **reversal**, không xóa nó khỏi lịch sử.
- Dùng **batch master/QM lot** để kiểm chất lượng, không tự cộng nó thành một receipt mới.
- Với một số hệ thống, **co-product GR** đã được phản ánh ở order item; không cộng lại theo order header.
- So **stock theo plant/SLoc/batch/stock type** nếu mục tiêu là usability; số order goods receipt không đồng nhất với stock còn lại sau transfer.

## 7. Lần từ từng đầu ra đến kết quả kiểm tra chất lượng

### 7.1. Phân lô sau mẻ

| Material | Batch | Kg | Tình trạng tại checkpoint đầu | Quyết định vận hành |
|---|---|---:|---|---|
| **SP-A** | **A1** | **400** | Đã **đạt** kiểm tra | Được tính vào lượng đồng sản phẩm khả dụng nếu stock type phù hợp. |
| **SP-A** | **A2** | **200** | **Chờ kiểm** | Không đưa vào usable stock cho đến khi đủ điều kiện release QM. |
| **SP-B** | **B1** | **300** | Đã **đạt** kiểm tra | Được tính vào lượng đồng sản phẩm khả dụng nếu stock type phù hợp. |
| **PP-20** | Batch ID chưa nêu trong ca | **60** | Không có dữ kiện về kiểm nghiệm riêng | Kiểm batch/QM theo cấu hình thực tế; **không tự tuyên bố đã đạt QM**. |

Điểm quan trọng: **batch status**, **inspection lot result**, **usage decision** và **stock type** là những trường khác nhau. Trong SAP, lot có thể đã record kết quả nhưng chưa có **usage decision**, hoặc usage decision đã được tạo nhưng stock posting vẫn cần theo dõi. Với batch management và inspection type đúng, GR từ process order có thể tạo inspection lot và chuyển vào **quality inspection stock**; điều này **phụ thuộc cấu hình**.

### 7.2. Chuỗi chứng từ QM cho A2

~~~mermaid
flowchart TD
    A["ME-20 GR SP-A/A2: 200 kg"] --> B["Inspection lot theo QM settings"]
    B --> C["Kết quả đặc tính/defect records"]
    C --> D{"Usage Decision của A2?"}
    D -->|"Chưa / bị giữ"| E["A2 chưa được tính là usable: 200 kg"]
    D -->|"Đạt và stock posting hoàn tất"| F["200 kg A2 chuyển sang usable stock"]
    F --> G["Co-product usable: 700 → 900 kg"]
    D -->|"Không đạt"| H["Blocked / rework / scrap theo quyết định được duyệt"]
~~~

Trong dữ kiện chính của **nha-may**, chỉ có hai trạng thái cần tính: **A2 đang chờ kiểm**, sau đó **A2 đạt**. Nhánh **A2 không đạt** trong sơ đồ là **đường nghiệp vụ tham khảo**, không phải dữ kiện đầu ra của bài. Không dùng giả định đó để tự thay 200 kg bằng scrap.

### 7.3. Chỗ nào phải chặn sử dụng A2?

Trước khi A2 được giải phóng, người kiểm thử phải xác minh:

1. **Batch A2** có chứng từ GR đúng **200 kg SP-A**.
2. Inspection lot/QM status hoặc quy tắc quản lý batch **chưa cho phép sử dụng**.
3. Stock overview, batch determination và kiểm soát warehouse **không cho cấp A2 vào lệnh tiếp theo** khi chưa đủ điều kiện.
4. Không chuyển **QI/blocked stock sang unrestricted** bằng thao tác thủ công trái quyền.
5. Khi có usage decision **đạt**, số usable tăng **đúng 200 kg**, không sinh thêm GR 200 kg.

**Chỉ báo PASS gồm cả dữ liệu và hành vi:** trước release hệ thống/kiểm soát phải **ngăn sử dụng A2**, sau release mới cho dùng theo quy trình. Việc một báo cáo hiển thị “QM completed” nhưng stock vẫn blocked/QI là một ngoại lệ phải kiểm.

## 8. Truy chi phí mẻ về PP-20, SP-A và SP-B

### 8.1. Điểm xuất phát: một cost pool của ME-20

Trong ca NM-06, **“chi phí chung của mẻ” 12.600.000 đồng** là **tổng cost pool được cho để phân bổ**, không phải khoản overhead cần cộng thêm một lần vào một bảng nguyên vật liệu khác. Tình huống không cung cấp chi tiết account/cost element, planned costs, actual cost line items hoặc standard price của SP-A/SP-B. Vì vậy:

~~~text
Tổng chi phí chung ME-20 trước by-product = 12.600.000 đồng
By-product PP-20 = 60 kg × 10.000 đồng/kg = 600.000 đồng
Chi phí còn phân bổ cho co-products        = 12.600.000 − 600.000
                                           = 12.000.000 đồng
~~~

**Phụ phẩm PP-20 không được nhận 1/4 chi phí còn lại.** Đây là **by-product được thu hồi với giá trị 600.000** để ghi giảm cost pool, khác với **hai co-products** cần chia phần chi phí sản xuất còn lại.

### 8.2. Tỷ trọng 3 phần SP-A : 1 phần SP-B

Theo quy tắc riêng của bài tập, **12.000.000 đồng** được chia thành **bốn phần bằng nhau**:

\[
\text{Một phần} = \frac{12.000.000}{3+1}=3.000.000\ \text{đồng}.
\]

| Đầu ra | Trọng số **phân bổ tổng** | Tổng kg sản xuất | Chi phí được phân bổ | Chi phí bình quân/kg |
|---|---:|---:|---:|---:|
| **SP-A** | **3/4 = 75%** | **600** | **9.000.000 đồng** | **15.000 đồng/kg** |
| **SP-B** | **1/4 = 25%** | **300** | **3.000.000 đồng** | **10.000 đồng/kg** |
| **Tổng co-products** | **100%** | **900** | **12.000.000 đồng** | Không cộng đơn giá hai sản phẩm |

~~~text
SP-A allocation = 12.000.000 × 3 / (3+1) = 9.000.000 đồng
SP-B allocation = 12.000.000 × 1 / (3+1) = 3.000.000 đồng

SP-A unit cost = 9.000.000 / 600 = 15.000 đồng/kg
SP-B unit cost = 3.000.000 / 300 = 10.000 đồng/kg
Reconcile: 9.000.000 + 3.000.000 + 600.000 = 12.600.000 đồng
~~~

**Chú ý khi cấu hình SAP:** “3:1” trong bài là **tỷ trọng tổng chi phí của hai co-products**, không phải một khẳng định rằng mọi trường equivalence number của SAP được tính bằng cách nhân thẳng **3 với 600 kg** và **1 với 300 kg**. Trong mô hình joint production, phải xác nhận **apportionment structure, equivalence numbers/percentage, source structure và order item settlement rules** thực sự cho ra **75%/25%** ở level phù hợp. Không suy ra phân bổ từ tỷ lệ khối lượng **600:300 = 2:1**.

### 8.3. Giá trị phân tích tới từng batch đạt/chờ QM

Nếu bài kiểm soát yêu cầu phân bổ **đơn giá thực tế mẫu** của SP-A cho các batch theo cùng một tỷ lệ, với **15.000 đồng/kg**:

| Material/batch | Sản lượng | Mức giá phân tích | Giá trị phân tích | QM status |
|---|---:|---:|---:|---|
| **SP-A/A1** | **400 kg** | **15.000 đồng/kg** | **6.000.000 đồng** | Đạt |
| **SP-A/A2** | **200 kg** | **15.000 đồng/kg** | **3.000.000 đồng** | Chờ kiểm |
| **SP-B/B1** | **300 kg** | **10.000 đồng/kg** | **3.000.000 đồng** | Đạt |
| **PP-20** | **60 kg** | **10.000 đồng/kg** | **600.000 đồng** | By-product credit; QM chưa được mô tả |
| **Tổng giá trị được giải thích** | | | **12.600.000 đồng** | Theo giả định phân bổ |

**Những con số A1 = 6 triệu, A2 = 3 triệu là giá trị phân tích theo đơn giá bình quân của bài**, không phải dữ kiện độc lập rằng FI tồn kho SAP chắc chắn đã ghi đúng các con số này. Nếu material master dùng **standard price**, GR có thể ghi theo giá chuẩn, còn **actual cost apportionment/variance/material ledger** giải thích chênh ở kỳ hoặc lúc settlement. Muốn đối chiếu FI phải xem **actual postings, valuation method, order item and settlement documents**.

Quan trọng: **A2 chờ QM vẫn thuộc 600 kg output và phần phân bổ 9 triệu của SP-A** trong tình huống; không loại 3 triệu khỏi tính chi phí chỉ vì hàng chưa usable. Trạng thái kiểm nghiệm ảnh hưởng **khả năng sử dụng/stock type**, không tự làm giảm chi phí đã phát sinh.

### 8.4. Biến thể trọng số 2:1, không thay đổi tổng mẻ

Tình huống yêu cầu thử thay **trọng số phân bổ tổng** từ **3:1** sang **2:1**, giữ nguyên cost pool, giá trị by-product và sản lượng:

~~~text
Cost to allocate = 12.000.000 đồng
Weight A:B        = 2:1

SP-A = 12.000.000 × 2/3 = 8.000.000 đồng
SP-B = 12.000.000 × 1/3 = 4.000.000 đồng

Total A+B          = 12.000.000 đồng (không đổi)
PP-20 by-product   =    600.000 đồng (không đổi)
Total explained    = 12.600.000 đồng (không đổi)
~~~

| Chỉ tiêu | **Tỷ trọng 3:1 (gốc)** | **Tỷ trọng 2:1 (thử)** | Chênh (thử − gốc) |
|---|---:|---:|---:|
| **SP-A tổng** | 9.000.000 | 8.000.000 | **−1.000.000** |
| **SP-B tổng** | 3.000.000 | 4.000.000 | **+1.000.000** |
| **Tổng A + B** | **12.000.000** | **12.000.000** | **0** |
| **PP-20 credit** | 600.000 | 600.000 | 0 |
| **Cost pool** | **12.600.000** | **12.600.000** | **0** |

Nếu muốn tính **đơn giá lý thuyết** của biến thể:

\[
\text{SP-A} = \frac{8.000.000}{600}=13.333{,}\overline{3}\ \text{đồng/kg},\qquad
\text{SP-B} = \frac{4.000.000}{300}=13.333{,}\overline{3}\ \text{đồng/kg}.
\]

**Đừng** lấy đơn giá đã làm tròn đến đồng rồi nhân ngược để yêu cầu tổng bằng chính xác nếu không có **rounding/distribution rule** được phê duyệt. Trong SAP, kiểm **tổng phân bổ theo order item** trước, sau đó mới kiểm **unit price, currency decimals và variance**.

### 8.5. Một phương trình đối chiếu chi phí

~~~text
Debits cost pool ME-20                                   +12.600.000
Credit attributed to PP-20                               −   600.000
Cost left for co-products                                 12.000.000

Cost assigned SP-A (order item)                            9.000.000
Cost assigned SP-B (order item)                            3.000.000
Residual after theoretical allocation = 12.000.000 − (9.000.000 + 3.000.000)
                                      = 0 đồng
~~~

**Residual lý thuyết = 0 không khẳng định process order FI/CO đã được quyết toán thực tế**. Theo kiểu settlement và valuation, có thể có **preliminary settlement, WIP, variance, stock credit at standard price và actual costing adjustments**. Giá trị thực nằm ở **CO line items, posting documents và settlement/period-end logs**. Bài chỉ cho số **cost allocation đích** chứ không cung cấp giá chuẩn của SP-A/SP-B để tính variance; **không tự bịa ra variance**.

## 9. Phân biệt cost allocation, goods receipt và FI posting

### 9.1. Co-product và by-product trong SAP

| Đặc điểm | **Co-product SP-A/SP-B** | **By-product PP-20** |
|---|---|---|
| Vai trò | Hai sản phẩm chính **cùng phát sinh trong một mẻ**. | Phụ phẩm thu hồi từ cùng mẻ. |
| Quantity | **600 kg A**, **300 kg B**. | **60 kg**. |
| Stock posting thông dụng | Receipt order/material **101** theo item/batch và valuation. | Có thể là **531** (by-product receipt từ order); planned by-product thường được biểu diễn như component **số lượng âm**. |
| Costing model của ca | Phân chia chi phí còn lại **12 triệu** theo 3:1. | Ghi giá trị thu hồi **600.000** giảm cost pool. |
| Kế toán thực | Theo **order item settlement**, apportionment structure và material valuation. | Ghi credit order/cost pool theo cấu hình, stock tăng theo giá trị có thể xác minh. |
| Quality | A1/A2 và B1 có trạng thái khác nhau. | Không có dữ kiện QM riêng; phải kiểm chính sách. |

Trong hệ thống SAP, movement **531** có thể được hiển thị trong **luồng Goods Issue cho production/process order** nhưng nghiệp vụ thực chất là **receipt by-product** vì by-product được định nghĩa như **negative component**. Đọc **movement type + quantity direction + material stock effect**, không suy chỉ từ tên menu.

### 9.2. Sắp xếp thứ tự kiểm chứng chi phí

1. Mở **ME-20 order cost analysis** và xác nhận **actual cost pool 12.600.000 đồng** theo kỳ/ledger/currency thực của test. Nếu hệ thống chưa có số này thì bài tập chỉ thể hiện **expected**, không báo actual PASS.
2. Mở **PP-20 531/material document** hoặc document tương ứng; kiểm **60 kg, 10.000 đồng/kg, credit 600.000 đồng** theo giả định về giá.
3. Mở **apportionment structure** và **co-product indicators/order items**: SP-A, SP-B có đúng đối tượng phân bổ, tỷ trọng tổng **75/25**.
4. Chạy/kiểm **preliminary settlement cho co-products** khi quy trình period-based yêu cầu hoặc đối chiếu **event-based allocation** nếu doanh nghiệp sử dụng.
5. So từng **order item/cost element/currency**: SP-A **9.000.000**, SP-B **3.000.000**, kiểm không bị nhân đôi credit phụ phẩm.
6. Kiểm **material GR 101 và FI stock valuation** theo **price control**, sau đó mới giải thích **variance/material ledger/settlement**.
7. Ký xác nhận chi phí **sau** khi quantity/QM và traceability đều khớp.

**Không lấy toàn bộ 12.600.000 chia ngay cho 900 kg đồng sản phẩm** (kết quả 14.000 đồng/kg) rồi áp cho cả A/B; cách đó **bỏ qua 600.000 by-product credit** và **bỏ qua trọng số 3:1**.

### 9.3. Nếu không thấy 600.000 credit phụ phẩm

Khi receipt PP-20 **chưa được post**, người kiểm thử có thể nhìn thấy **12.600.000 đồng cost pool** nhưng **chưa có khoản ghi giảm 600.000**. Nếu vội phân bổ toàn bộ cost pool theo 3:1, sẽ tính sai:

~~~text
Sai khi chưa credit PP-20:
SP-A = 12.600.000 × 3/4 = 9.450.000
SP-B = 12.600.000 × 1/4 = 3.150.000

Expected khi đã ghi PP-20:
SP-A = 9.000.000
SP-B = 3.000.000

Giá trị phân bổ thừa giả định = 9.450.000 − 9.000.000
                             + 3.150.000 − 3.000.000
                             = 600.000 đồng
~~~

Các số **9.450.000/3.150.000** chỉ là **sai lệch tính toán giả định** khi cố tình bỏ credit, không khẳng định SAP tự động phân bổ như thế trong mọi kỳ. **Root cause trước tiên phải kiểm PP-20 GR/message và FI credit**, không sửa tỷ lệ A/B để che khoản bị thiếu.

## 10. Truy nguyên lô sau khi phối 50 kg A1 và 30 kg A2 thành A3

### 10.1. Điều kiện trước khi phối

Tình huống nêu: **sau khi A2 đạt kiểm tra**, thử phối **50 kg A1 + 30 kg A2 thành 80 kg A3**, ghi **cả hai lô cha**. Vì A2 ban đầu đang chờ QM, bước phối chỉ được thực hiện **sau khi có usage decision/stock release hợp lệ**; không đổi trạng thái A2 bằng suy đoán.

~~~mermaid
flowchart LR
    A1["SP-A batch A1: 400 kg usable"] -->|"Cấp 50 kg"| M["Thao tác phối/truy xuất 80 kg"]
    A2["SP-A batch A2: 200 kg usable sau QM"] -->|"Cấp 30 kg"| M
    M --> A3["SP-A batch A3: 80 kg"]
    A1 --> R1["A1 còn 350 kg"]
    A2 --> R2["A2 còn 170 kg"]
~~~

### 10.2. Cân bằng sau phối lô

| Batch SP-A | Trước phối sau release QM | Xuất vào A3 | Nhập từ phối | Cuối cùng |
|---|---:|---:|---:|---:|
| **A1** | 400 kg | **−50 kg** | 0 | **350 kg** |
| **A2** | 200 kg | **−30 kg** | 0 | **170 kg** |
| **A3** | 0 kg | 0 | **+80 kg** | **80 kg** |
| **Tổng SP-A** | **600 kg** | **−80 kg** | **+80 kg** | **600 kg** |

~~~text
A1 remaining = 400 − 50 = 350 kg
A2 remaining = 200 − 30 = 170 kg
A3 receipt   =  50 + 30 =  80 kg

Total SP-A = 350 + 170 + 80 = 600 kg (không tăng)
SP-B B1 vẫn = 300 kg
Co-products usable sau QM và phối = 600 + 300 = 900 kg
~~~

**A3 không phải “80 kg sản lượng mới của mẻ ME-20”**. Đây là **phép thử phối/truy xuất sau sản xuất** từ hai lô cha, không được cộng thêm 80 vào sản lượng ME-20 khiến tổng SP-A thành 680 kg.

### 10.3. Chứng từ và quan hệ batch lineage

Tùy thiết kế quy trình, A3 có thể được tạo bằng **stock transfer/reclassification có kiểm soát**, một **production/process order phối lại**, hoặc nghiệp vụ batch combination được hỗ trợ. Không tự chọn movement type **309/311/101** khi chưa biết hàng chuyển trong cùng material, batch, plant, stock type và transaction nào được duyệt.

Bằng chứng cần có:

1. **Document issue/consumption A1 50 kg**, ghi đúng **SP-A/A1**.
2. **Document issue/consumption A2 30 kg**, ghi đúng **SP-A/A2** và quyết định QM đã release.
3. **Receipt A3 80 kg**, material/batch, plant/SLoc/stock type, order/transfer reference.
4. **Batch where-used hoặc traceability record** biểu diễn cả hai cạnh **A1 → A3** và **A2 → A3**.
5. Kiểm **không double count**: tổng SP-A là **600 kg**, giá trị tồn phải theo **valuation/transfer process thực**, không tự tạo lại cost pool 12.600.000 của ME-20.

**Nếu chỉ còn một cạnh A1 → A3**, người dùng có thể không truy ngược được **30 kg từ A2** khi có vấn đề chất lượng. Một số batch where-used list dựa trên **goods movements và order references**, nên cần chắc chắn cả hai source batches đã có **movement thực**, không chỉ được nhập trong một ghi chú tự do.

## 11. Nhánh lỗi: nhập nhầm 200 kg SP-A vào A1 thay vì A2

Đây là **nhánh kiểm thử riêng**, khởi động lại trạng thái trước nhầm batch. Dữ kiện nguồn yêu cầu **đảo đúng phiếu sai trước khi ghi lại vào A2**, sau đó **đối chiếu tổng SP-A 600 kg**.

### 11.1. Trạng thái lỗi

Giả sử chứng từ cho **400 kg A1 đúng** đã post. Người dùng đáng lẽ nhập **200 kg SP-A/A2 (chờ QM)** nhưng lại nhập tiếp **200 kg vào A1**. Tại thời điểm trước correction, tổng về số lượng là **600 kg** nhưng **phân bố batch và trạng thái QM bị sai**:

| Batch | Expected theo ca | Actual ngay sau phiếu sai | Delta (actual − expected) |
|---|---:|---:|---:|
| **SP-A/A1** | **400 kg** | **600 kg** | **+200 kg** |
| **SP-A/A2** | **200 kg** | **0 kg** | **−200 kg** |
| **Tổng SP-A** | **600 kg** | **600 kg** | **0 kg** |

**Tổng 600 kg đúng nhưng batch sai 200 kg.** Đây là một trong những lỗi nguy hiểm nhất của đối chiếu theo tổng: vì A1 là batch đã đạt, **200 kg nhập nhầm có thể bị coi là usable**, còn A2 đúng ra phải chờ kiểm. Ngay khi phát hiện, cần giữ hold và đánh giá khả năng vật tư đã được dùng/sold trước khi correction.

### 11.2. Quy trình sửa có tham chiếu

1. Từ **ME-20 → material documents**, tìm **phiếu GR sai 200 kg A1**, phân biệt với **phiếu đúng 400 kg A1**. Ghi document number + year + item, không đảo nhầm cả 400.
2. Kiểm đã có **consumption/transfer/delivery/QM event downstream** trên lượng sai hay chưa; không tự đảo nếu gây âm stock hoặc làm sai audit trail.
3. Theo quyền/process owner, **cancel/reverse đúng material document/item sai 200 kg** bằng nghiệp vụ hỗ trợ, thường có movement đối ứng **102** cho GR **101**, nhưng cách đảo có thể bị ràng buộc bởi QM/valuation.
4. Kiểm **A1 còn 400 kg**, receipt sai có **reversal reference**, FI/CO credit được đối ứng theo nguyên tắc valuation.
5. **Post lại 200 kg SP-A/A2** vào đúng batch/stock type và để **QM xử lý** theo inspection type.
6. Đối chiếu **A1 400 + A2 200 = 600 kg**, A2 chưa usable trước UD, không tạo thêm sản lượng/cost pool 200 kg.
7. Chỉ sau khi đánh giá downstream và tất cả stock/QM/FI/CO đều khớp mới đóng ticket.

~~~text
Trước sửa: A1 600, A2 0, tổng A 600
Đảo phiếu sai: A1 600 − 200 = 400, A2 0
Post đúng: A1 400, A2 0 + 200 = 200
Sau sửa: A1 400 + A2 200 = 600 kg
~~~

**Không** post mới 200 kg A2 trước khi xử lý phiếu A1 sai rồi để tổng SP-A thành **800 kg**. Không dùng một **FI-only posting** để sửa stock batch của material document, và không coi stock transfer đơn giản là tương đương cancellation nếu cần **hủy nhận sai lô, kiểm QM lot và hoàn nguyên valuation**. Trường hợp batch đã tiêu thụ hoặc kỳ đã đóng cần phương án khác được phê duyệt.

### 11.3. Ba loại đối chiếu phải cùng PASS

| Loại kiểm | Expected | Không đạt khi |
|---|---|---|
| **Quantity** | A1 400, A2 200, SP-A tổng 600 | Chỉ tổng 600 khớp nhưng A1/A2 sai. |
| **QM/traceability** | A1 đạt; A2 chờ kiểm trước UD; batch lineage đúng | A2 bị hiển thị đạt sẵn hoặc nhập vào A1 để tránh QM. |
| **Costing/FI** | Reversal và repost không nhân 600 kg A, không làm phát sinh **cost pool mẻ mới** | Có duplicate GR/value hoặc CO order item bị credit hai lần ngoài cơ chế. |

## 12. Lập báo cáo đối chiếu ME-20: từ nguồn sang chứng từ và giá trị

### 12.1. Bảng nguồn–đích tối thiểu

Đây là **bảng Expected** của ca học; cột **Actual SAP** phải lấy từ QA khi chạy thử. Không đánh PASS bằng cách chép expected sang actual nếu không có chứng từ thực.

| Đối tượng | Expected nguồn ME-20 | Actual SAP cần thu thập | Điểm kiểm |
|---|---|---|---|
| **CT-02** | Hiệu lực 18/06, mẻ chạy 20/06 | Process-order recipe/version, change records | Không dùng recipe không hiệu lực. |
| **NL-40** | 40%, đã QM đạt, hạn 30/06 | Batch classification, SLED, QM, GI material doc | Không chọn NL-39/NL-41. |
| **Cân NL-40** | **250.000 g = 250 kg** | Weigh slip/PI sheet/process message, actual GI | Lượng/currency không bị nhầm đơn vị. |
| **Nước** | **750 kg** | Weigh/process record hoặc stock GI nếu có quản lý kho | Tổng nạp bồn 1.000 kg. |
| **SP-A/A1** | **400 kg**, đạt | GR document, batch, QM stock/UD | Usable 400 kg ban đầu. |
| **SP-A/A2** | **200 kg**, chờ QM rồi đạt | GR document, inspection lot, UD, stock postings | Không dùng sớm; usable +200 sau release. |
| **SP-B/B1** | **300 kg**, đạt | GR document, batch, QM | Usable 300 kg. |
| **PP-20** | **60 kg**, giá trị **600.000** | 531/receipt theo cấu hình, FI credit/order cost | Không bỏ thiếu phiếu. |
| **Hao hụt** | **40 kg** | Mass balance/loss record | Không tạo vật tư tồn kho 40 kg. |
| **Co-products cost** | **A 9 triệu / B 3 triệu** | CO order item allocation, settlement log | Tỷ trọng tổng 3:1. |
| **Total explained** | **1.000 kg** đầu vào và đầu ra kể cả loss | Tổng material postings/process log và loss | Delta mass = 0. |

### 12.2. Ba phép tính delta khác nhau

~~~text
Delta lượng đầu vào:
    Actual GI NL-40 − Expected 250 kg
    Actual water recorded − Expected 750 kg

Delta đầu ra:
    Net GR SP-A (A1 + A2) − Expected 600 kg
    Net GR SP-B (B1) − Expected 300 kg
    Net receipt PP-20 − Expected 60 kg
    Process loss recorded − Expected 40 kg

Delta chi phí:
    Actual ME-20 cost pool − Expected 12.600.000 đồng
    Actual PP-20 credit − Expected 600.000 đồng
    Actual cost split SP-A − Expected 9.000.000 đồng
    Actual cost split SP-B − Expected 3.000.000 đồng
~~~

Trong cả ba phép so, dùng **same plant/order/item/base UoM/posting period/currency/valuation view**, và **net of reversals**. Có thể đặt **tolerance = 0** cho lượng giả định ME-20 ở QA; nếu thực tế doanh nghiệp có giới hạn hao hụt, rounding hoặc tỷ lệ moisture thì ngưỡng phải được **business owner phê duyệt**, không tự mặc định.

### 12.3. Đối chiếu nhiều chiều thay vì một tổng duy nhất

| Nhóm đối chiếu | Trường khóa | Lỗi có thể bị che nếu chỉ dùng tổng |
|---|---|---|
| **Material quantity** | Order + material + batch + movement + plant/SLoc/stock type | SP-A 600 đúng tổng nhưng A1/A2 bị nhập sai 200 kg. |
| **Mass balance** | Order + input/output type + batch + unit | Bỏ PP-20 60 kg, thiếu giải thích khối lượng. |
| **Quality** | Material + batch + inspection lot + UD + stock posting | A2 hiện unrestricted khi chưa QM release. |
| **Process control** | PI sheet + source event/process message + destination document | Cùng event cân 250 kg bị post hai lần. |
| **Cost** | Order header + co-product item + cost element + currency + fiscal period | 600.000 by-product credit bị thiếu hoặc SP-A/B phân bổ sai. |
| **Batch genealogy** | Parent batch(es) + resulting batch + movement/transfer ref | A3 chỉ lưu một trong hai nguồn A1/A2. |
| **FI/CO** | Accounting document + G/L + cost object + order item + valuation | Stock amount khác chi phí phân bổ do standard price/variance chưa đối chiếu. |

**Tiêu chí hoàn thành:** không chỉ “chi phí tổng hợp bằng 12,6 triệu”; phải chứng minh **khối lượng đủ, status QM đúng, phân bổ đúng và dấu vết chứng từ truy ngược được**. Một batch sai có thể làm giá trị tổng không đổi nhưng phá hỏng khả năng thu hồi sản phẩm.

### 12.4. Mẫu record chi tiết cho một đầu ra

~~~text
Practice: nha-may / NM-06
Plant: NM01                   Process Order: ME-20
Material: SP-A                Batch: A2
Expected Produced Qty: 200 kg
Expected Initial Status: QM pending (not usable)
Expected Cost per KG (training): 15.000 đồng/kg
Expected Analysis Value: 3.000.000 đồng
Source Recipe: CT-02          Production Date: 20/06/2026
GR Material Document + Year + Item: <lấy từ QA>
Actual Base UoM / Quantity:   <lấy từ material document>
Inspection Lot / Result / UD: <lấy từ QM>
Stock Type Before/After UD:   <lấy từ stock report>
Cost Order Item / FI Document: <lấy từ CO/FI>
Delta Qty / Delta Value / PASS-FAIL: <tính từ actual>
Exception / Owner / Reference: <nếu có>
~~~

Những phần **trong dấu ngoặc góc ở khối mẫu** là **ô trống phải điền khi làm test**, không phải mã chứng từ đã tồn tại. Khi đưa vào hệ thống báo cáo, có thể dùng cột riêng cho **document link, captured timestamp, user và source-event ID**.

## 13. Lỗi thường gặp và cây quyết định xử lý

### 13.1. Ma trận triệu chứng → nguồn kiểm → hành động

| Triệu chứng | Nguyên nhân có thể | Xác minh trước khi xử lý | Hướng giải quyết |
|---|---|---|---|
| **250.000 g** bị hiển thị như **250.000 kg** | Nhầm UoM hoặc dấu phân cách | Phiếu cân, base UoM, conversion factor, process message payload | Dừng post/đảo theo quy trình nếu đã post; xử lý đúng source UoM. |
| Dùng **200 kg NL-40** theo recipe cũ | Không điều chỉnh nồng độ 50%→40% | Active ingredient 80 kg so target 100 kg, CT-02 approval | Khôi phục lượng đúng 250 kg, nước 750 kg bằng quy trình được duyệt. |
| **NL-39 được chọn** | Không kiểm expiry hoặc batch determination | SLED 19/06, ngày sản xuất 20/06, GI line | Hold/quarantine và xử lý lô theo QM; không chuyển batch tên khác chỉ trên giấy. |
| **NL-41 được chọn** | Thiếu quality release/batch status | QM results/UD và stock type | Chặn sử dụng, xin quyết định QM. |
| **1.050 kg nạp bồn** | Dùng 250 kg nguyên liệu mới nhưng vẫn giữ 800 kg nước | Tank cap 1.000 kg, weighing log | Không phát hành mẻ, lập lại phiếu cân theo 250+750. |
| Tổng đầu ra được giải thích **940 kg** | Thiếu GR PP-20 60 kg | Process loss 40, co-products 900, message/material 531 | Xác nhận PP-20 chưa post và nạp bù **đúng 60 kg**. |
| SP-A thành **660 kg** | Tăng A để bù lỗi thiếu PP-20 | Batch A1/A2, order output list, by-product 531 | Đảo GR tăng sai; post phụ phẩm đúng, không đổi co-products. |
| SP-A tổng 600 nhưng batch **A1 600/A2 0** | 200 kg bị nhập nhầm A1 | GR item, batch, QM & stock types | Reverse **chỉ phiếu sai 200 A1**; re-post 200 A2, kiểm QM. |
| A2 200 kg vẫn chưa usable | QM pending hoặc stock posting/UD chưa xong | Inspection lot, result, usage decision, stock report | Đợi/xử lý QM theo quyền; không tạo GR thứ hai. |
| A2 200 kg bị dùng trước UD | Batch determination/stock type không chặn hoặc user bypass | Material document cấp phát, stock type, QM status | Hold downstream, điều tra và chỉnh kiểm soát được duyệt. |
| PP-20 có 60 kg nhưng không thấy **600.000 credit** | Material valuation/account determination/process message chưa post đúng | 531 document, FI posting, order cost, period | Xác định valuation/accounting gap; không sửa tỷ lệ co-product để bù. |
| SP-A/SP-B cost split thành 6:1 | Nhầm per-unit quantity weighting với tỷ trọng 3:1 | Apportionment structure/order item/settlement log | Cấu hình/điều chỉnh tỷ lệ **tổng cost 75/25** theo thiết kế. |
| Giá trị FI inventory khác bảng cost phân tích | Standard price/actual costing, period-end variance | Material valuation, FI doc, CO settlement/material ledger | Giải thích variance; không ép FI equals calculated actual cost nếu policy khác. |
| A3 nhập 80 kg nhưng A1/A2 không giảm | Chỉ có GR A3, thiếu issue nguồn | Stock movement, batch where-used, transfer/order reference | Sửa chứng từ theo đúng luồng phối; tránh sản lượng ảo +80. |
| A3 truy được A1 nhưng thiếu A2 | Thiếu goods movement/lineage cho 30 kg A2 | Source batch lines, where-used list, posting reference | Khôi phục batch genealogy trước khi cho A3 vào lưu thông. |
| Message từ PI sheet/MES bị lặp | Retry tạo double GI/GR/confirmation | Message ID, destination doc, order/phase and timestamp | Kiểm đã post; xử lý idempotency, không retry mù. |
| Lệnh đã TECO nhưng chưa có cost split | Period-end/preliminary settlement chưa chạy hoặc bị chặn | Order status, settlement rule, cost log, open items | Theo quy trình closing; không tự kết luận zero variance. |

### 13.2. Cây điều tra tổng hợp

~~~mermaid
flowchart TD
    A["ME-20 không khớp lượng, QM hoặc chi phí"] --> B{"Recipe CT-02 và NL-40 hợp lệ?"}
    B -->|"Không"| C["Dừng/hold batch, kiểm master recipe và QM"]
    B -->|"Có"| D{"Phiếu cân 250 kg + 750 kg; GI đúng?"}
    D -->|"Không"| E["Truy weigh event, process message và material docs"]
    D -->|"Có"| F{"A 600 + B 300 + PP-20 60 + loss 40?"}
    F -->|"Không"| G["Truy GR 101, by-product 531, loss report và reversal"]
    F -->|"Có"| H{"Batch A1 400, A2 200, B1 300 đúng status?"}
    H -->|"Không"| I["Truy QM lot, UD, stock type và batch reversal"]
    H -->|"Có"| J{"12,6 triệu − 0,6 triệu = 12 triệu; split 9/3?"}
    J -->|"Không"| K["Truy cost pool, PP-20 FI credit, apportionment/settlement"]
    J -->|"Có"| L["Kiểm lineage A3 nếu đã phối, FI/CO và sign-off"]
~~~

**Không sửa nhiều lớp cùng lúc**. Ví dụ khi PP-20 chưa GR, trước hết xác định **có chứng từ 531 hay chỉ thiếu trong report**, sau đó thực hiện correction đúng nguồn, đọc lại mass balance và FI/CO. Nếu đồng thời sửa cost split và quantity, sẽ khó xác định sửa nào đã giải quyết sai lệch.

## 14. Bộ kiểm thử UAT cho process order ME-20

Các test dưới đây dùng **cùng mô hình**, nhưng mỗi lỗi/biến thể phải chạy trên **bản sao độc lập hoặc khôi phục trạng thái gốc trước test**. Không ghép thử **thiếu PP-20**, **sai A1/A2** và **phối A3** trong một bảng cuối nếu chưa quy định rõ thứ tự và dữ liệu đầu kỳ.

| Test ID | Input / hành vi | Expected và bằng chứng |
|---|---|---|
| **U01 – Master recipe CT-02** | ME-20 ngày 20/06, CT-02 hiệu lực từ 18/06. | Order dùng đúng recipe/version; có approval/effectivity evidence. |
| **U02 – Công thức chuẩn** | 200 kg @50% + 800 kg nước. | 100 kg hoạt chất, tổng 1.000 kg. |
| **U03 – Lô NL-40** | 250 kg @40% + 750 kg nước. | Hoạt chất 100 kg, tổng 1.000 kg đúng bồn. |
| **U04 – Dùng sai 200 kg NL-40** | Cố áp lượng chuẩn cũ lên lô 40%. | Chỉ có 80 kg hoạt chất; control gate FAIL. |
| **U05 – Giữ nước 800 kg** | 250 kg NL-40 + 800 kg nước. | 1.050 kg, vượt bồn 50 kg; phải chặn. |
| **U06 – Đơn vị cân** | Phiếu 250.000 g. | Hệ thống quy thành **250 kg**, không phải 250.000 kg. |
| **U07 – NL-39 hết hạn** | Chọn NL-39 ngày 20/06, expiry 19/06. | Bị chặn theo SOP/điều kiện batch của ca; không dùng. |
| **U08 – NL-41 chưa duyệt** | Thử cấp NL-41. | Không được dùng; kiểm QM release. |
| **U09 – NL-40 đủ điều kiện** | NL-40 đạt QM, expiry 30/06. | Được cấp đúng 250 kg theo recipe đã duyệt. |
| **U10 – GI đúng một lần** | Cấp NL-40 theo weigh slip. | Net GI 250 kg, không lặp message/consumption. |
| **U11 – SP-A receipts** | GR A1 400 và A2 200. | Tổng SP-A = 600 kg, batch chính xác. |
| **U12 – SP-B receipt** | GR B1 300 kg. | SP-B 300 kg, QM đạt theo dữ kiện. |
| **U13 – PP-20 by-product** | GR 60 kg PP-20 đúng luồng. | Net PP-20 = 60 kg, giá trị thu hồi 600.000 đồng. |
| **U14 – Hao hụt không stock** | Phát sinh 40 kg loss. | Mass balance đủ, **không GR 40 kg**. |
| **U15 – Mass balance chuẩn** | A 600, B 300, PP-20 60, loss 40. | Tổng **1.000 kg**, delta mass = 0. |
| **U16 – Bỏ phiếu PP-20** | File/message thiếu GR phụ phẩm 60 kg. | Chỉ giải thích 940 kg, thiếu 60 kg và thiếu credit 600.000. |
| **U17 – Nạp bù PP-20 đúng** | Xác minh chưa có 531 rồi post 60 kg. | Mass difference 0, cost credit xuất hiện đúng một lần. |
| **U18 – PP-20 đã post nhưng report thiếu** | Chứng từ 531 tồn tại, query/filter chưa đúng. | Không post thêm; sửa selection/report và audit. |
| **U19 – QM A2 pending** | A1 400 đạt, A2 200 chờ, B1 300 đạt. | Co-products usable = **700 kg**, produced = 900. |
| **U20 – QM A2 release** | A2 được UD đạt và stock posting hợp lệ. | Co-products usable = **900 kg**; produced vẫn 900. |
| **U21 – A2 sử dụng quá sớm** | Thử chọn 30 kg A2 trước QM release. | Bị chặn theo policy, không có GI trái phép. |
| **U22 – Cost pool** | Tổng chi phí ME-20 12.600.000. | Đọc CO/FI cost pool đúng, không cộng từ ca khác. |
| **U23 – PP-20 credit** | 60 kg × 10.000 đồng. | Giảm 600.000, cost còn phân bổ 12.000.000. |
| **U24 – Split 3:1** | Cost phân bổ A/B theo tỷ trọng gốc. | A 9.000.000/600 = 15.000/kg; B 3.000.000/300 = 10.000/kg. |
| **U25 – Split 2:1** | Biến thể trọng số, không đổi tổng. | A 8.000.000, B 4.000.000, tổng 12.000.000. |
| **U26 – Sai batch 200 kg** | Nhập 200 kg vào A1 thay A2. | A1 600/A2 0 → FAIL batch-level dù tổng A 600. |
| **U27 – Sửa batch đúng** | Reverse phiếu 200 kg A1 sai, rồi post 200 A2. | A1 400, A2 200, total 600; QM/valuation đúng. |
| **U28 – Phối A3** | Sau QM, cấp 50 A1 + 30 A2 tạo A3 80. | A1 350, A2 170, A3 80; tổng SP-A 600, trace hai cha. |
| **U29 – Truy A3 thiếu một lô** | Chỉ có lineage A1→A3, thiếu A2 30 kg. | Traceability FAIL, không đóng hồ sơ. |
| **U30 – Đối chiếu end-to-end** | Recipe→GI→GR→QM→Cost→FI. | Amount/quantity/status từng khóa và document reference đủ; sign-off. |

**UAT negative PASS** khi hệ thống hoặc thủ tục nghiệp vụ **chặn đúng** một hoạt động không hợp lệ, ví dụ NL-39 hết hạn, NL-41 chưa đạt hoặc dùng A2 quá sớm. Không yêu cầu mọi test đều có material document post thành công.

### 14.1. Mẫu test record

~~~text
Test ID / Practice Context: nha-may
Process Order: ME-20
Plant: NM01 | Date: 20/06/2026 | Time Zone: Viet Nam
Recipe/version: CT-02 | Effective From: 18/06/2026
Input Batch: NL-40 | Assay: 40% | Expiration: 30/06/2026
Input Source: Weigh Slip 250.000 g / 250 kg + Water 750 kg
Event ID / Process Message / PI Sheet Reference:
Material Document GI + Fiscal Year + Item:
Output SP-A/A1 400, SP-A/A2 200, SP-B/B1 300 kg:
Output PP-20 60 kg / Loss 40 kg:
GR/By-Product Material Document(s) + Item:
Inspection Lot / Results / Usage Decision / Stock Type:
Order Header Actual Cost / PP-20 Credit:
Co-Product Apportionment Structure / Order Item Cost:
Material Valuation / FI Journal / Settlement Evidence:
Actual vs Expected / Quantity Delta / Cost Delta:
Error Log / Root Cause / Reversal or Corrective Document:
PASS / FAIL / Blocked As Expected / Tester / Date / Approver:
~~~

## 15. Bài thực hành có đáp án

### 15.1. Bài A – Công thức CT-02, cân bồn và batch đầu vào

**Đề bài:** Mẻ **ME-20** ngày **20/06/2026** tại NM01 dùng **CT-02 hiệu lực từ 18/06**. Công thức chuẩn là **200 kg nguyên liệu 50% + 800 kg nước** cho **1.000 kg**. Thực tế lô **NL-40** đạt kiểm nghiệm, **40% hoạt chất**, hạn **30/06**. Có phiếu cân **250.000 g**. Lô **NL-39** hết hạn **19/06**, lô **NL-41** chưa được duyệt, bồn có sức chứa **1.000 kg**.

1. Tính lượng hoạt chất chuẩn và lượng **NL-40/nước** phải dùng để giữ nguyên hoạt chất với bồn 1.000 kg.
2. Đổi **250.000 g** thành kg. Nếu nhầm nhập 250 kg NL-40 cùng **800 kg nước**, vượt bao nhiêu kg?
3. Chọn batch nào được phép cấp ngày 20/06; nêu bằng chứng trên SAP.
4. Đề xuất ba liên kết từ **recipe** đến **phiếu cân/GI** cần lưu trong test evidence.

**Tự đối chiếu:**

~~~text
Hoạt chất chuẩn      = 200 × 50% = 100 kg
Lượng NL-40 thực     = 100 ÷ 40% = 250 kg
Nước thực           = 1.000 − 250 = 750 kg
Tổng nạp bồn        = 1.000 kg (không vượt)
Phiếu cân           = 250.000 g ÷ 1.000 = 250 kg

Nếu dùng 250 + 800  = 1.050 kg → vượt bồn 50 kg
Nếu dùng 200 kg @40%= 80 kg hoạt chất → thiếu 20 kg
~~~

**Batch:** NL-40 được phép theo dữ kiện; NL-39 hết hạn từ 19/06, NL-41 chưa được phê duyệt. **Bằng chứng:** (i) **CT-02 recipe/order component list và approval**, (ii) **batch master/QM/expiration**, (iii) **phiếu cân/source event và material GI document reference**. Chưa có số material document trong tình huống nên phải lấy từ QA.

### 15.2. Bài B – Mass balance, quality và giá trị từng đầu ra

**Đề bài:** Sau mẻ ME-20 có **SP-A 600 kg**, chia **A1 400 kg đạt** và **A2 200 kg chờ kiểm**; **SP-B/B1 300 kg đạt**; **PP-20 60 kg** thu hồi **10.000 đồng/kg**; **hao hụt 40 kg**, không nhập kho. Cost pool mẻ **12.600.000 đồng**, tỷ trọng chia **SP-A:SP-B = 3:1** sau khi ghi giảm phụ phẩm.

1. Chứng minh cân bằng khối lượng 1.000 kg.
2. Tính lượng **co-products usable trước khi release A2**, và sau khi QM xác nhận A2 đạt.
3. Tính credit PP-20, cost còn phân bổ, tổng cost SP-A và SP-B và unit cost của từng sản phẩm.
4. Nếu muốn kiểm giá trị theo batch A1/A2 ở đơn giá phân tích của bài, tính giá trị tương ứng. Có được xem đó là FI stock amount mặc định không?

**Tự đối chiếu:**

~~~text
Mass explained       = 600 + 300 + 60 + 40 = 1.000 kg
Mass difference      = 0

Usable trước UD A2   = A1 400 + B1 300 = 700 kg
Usable sau UD A2     = A1 400 + A2 200 + B1 300 = 900 kg
Produced co-products = 600 + 300 = 900 kg ở cả hai mốc

PP-20 credit         = 60 × 10.000 = 600.000 đồng
Cost còn phân bổ     = 12.600.000 − 600.000 = 12.000.000 đồng
SP-A share           = 12.000.000 × 3/4 = 9.000.000 đồng
SP-B share           = 12.000.000 × 1/4 = 3.000.000 đồng

SP-A unit cost       = 9.000.000 ÷ 600 = 15.000 đồng/kg
SP-B unit cost       = 3.000.000 ÷ 300 = 10.000 đồng/kg

A1 analysis value    = 400 × 15.000 = 6.000.000 đồng
A2 analysis value    = 200 × 15.000 = 3.000.000 đồng
B1 analysis value    = 300 × 10.000 = 3.000.000 đồng
~~~

**Cảnh báo:** **6/3/3 triệu** của A1/A2/B1 là số phân tích theo giá bình quân ca học. FI stock amounts thực tế có thể dùng **standard price/price difference/actual costing**. Đối chiếu order item allocation và material valuation trước khi xác nhận.

### 15.3. Bài C – Thiếu phụ phẩm và thay trọng số

**Đề bài:** Đây là **nhánh độc lập**, bắt đầu từ ME-20 trước khi đủ tất cả các phiếu đầu ra. Giả sử chỉ có chứng từ của **SP-A 600**, **SP-B 300** và record **hao hụt 40 kg**; **không có phiếu nhập PP-20 60 kg**. Cost pool vẫn **12.600.000 đồng**. Sau khi sửa lỗi bằng phiếu hợp lệ, người kiểm thử chạy biến thể **phân bổ 2:1** thay cho 3:1, giữ nguyên tất cả sản lượng và by-product value.

1. Ban đầu giải thích được bao nhiêu kg, thiếu bao nhiêu và thiếu khoản credit bao nhiêu đồng?
2. Hướng sửa đúng là tăng SP-A/B hay bổ sung PP-20? Nêu lý do.
3. Khi PP-20 đã có, tính số tiền chia A/B theo **2:1** và chênh so với **3:1**, xác minh tổng cost pool vẫn được giải thích.
4. Giải thích vì sao không được lấy tỷ trọng **2:1** của khối lượng SP-A/SP-B để tự suy rằng tỷ trọng **chi phí** cũng phải 2:1 trong ca chính.

**Tự đối chiếu:**

~~~text
Đã giải thích (thiếu PP-20) = 600 + 300 + 40 = 940 kg
Còn thiếu                  = 1.000 − 940 = 60 kg
Credit phụ phẩm thiếu       = 60 × 10.000 = 600.000 đồng

Phải post/reconcile PP-20 60 kg, không tăng SP-A hoặc SP-B.
Cost pool sau by-product   = 12.600.000 − 600.000 = 12.000.000 đồng

Trọng số chính 3:1 → A 9.000.000; B 3.000.000
Trọng số thử  2:1 → A 8.000.000; B 4.000.000
Chênh phân bổ     → A −1.000.000; B +1.000.000
Tổng A+B               = 12.000.000 đồng ở cả hai tỷ trọng
Tổng cost giải thích   = 12.000.000 + 600.000 = 12.600.000
~~~

Tỷ trọng chi phí là **quy tắc đã duyệt**. Trong ca chính **3:1 theo tổng chi phí** được nêu rõ, dù **600:300 kg = 2:1** về số lượng. Không được đổi costing rule chỉ vì nhìn vào sản lượng.

### 15.4. Bài D – Sửa GR sai batch và truy A3

**Đề bài:** Chạy hai bước **liên tiếp trong nhánh sửa batch riêng**. Ban đầu hệ thống đã có một GR đúng **400 kg SP-A/A1**. Người dùng nhập nhầm thêm **200 kg** vào A1 thay vì batch **A2** chờ kiểm. Sau khi được phê duyệt và đã sửa chứng từ đúng, QM release A2, đơn vị phối **50 kg A1 + 30 kg A2 → 80 kg A3**. Không có receipt hay consumption SP-A nào khác.

1. Tính lượng ở A1/A2 ngay khi nhập sai và chứng minh vì sao total SP-A vẫn đúng nhưng dữ liệu không thể PASS.
2. Trình bày thứ tự **cancel/reversal và post lại** theo đúng số lượng; tính số sau sửa.
3. Tính A1/A2/A3 sau phối; tổng SP-A và co-products usable kể cả B1.
4. Nêu tối thiểu hai dòng batch genealogy phải có để truy A3.

**Tự đối chiếu:**

~~~text
Ngay sau nhập sai:
  A1 = 400 + 200 = 600 kg
  A2 =   0 kg
  Tổng A = 600 kg nhưng batch allocation và QM SAI

Sửa:
  Reverse đúng phiếu sai 200 kg A1 → A1 còn 400 kg
  Post đúng 200 kg A2             → A2 = 200 kg chờ QM
  Tổng A = 400 + 200 = 600 kg

Sau QM release A2 và phối A3:
  A1 còn = 400 − 50 = 350 kg
  A2 còn = 200 − 30 = 170 kg
  A3 mới = 50 + 30  = 80 kg
  SP-A total = 350 + 170 + 80 = 600 kg
  Co-products usable = SP-A 600 + B1 300 = 900 kg
~~~

**Genealogy tối thiểu** gồm **SP-A/A1 → A3 (50 kg)** và **SP-A/A2 → A3 (30 kg)**, cùng references tới material movements/transfer/order và ngày tạo. Không cộng 80 kg A3 thành sản lượng mới của ME-20; không mở lại chi phí mẻ ME-20 để cộng thêm một lần 80 kg.

## 16. Bản đồ thao tác SAP và checklist bàn giao cho nghiệp vụ

### 16.1. Giao dịch và ứng dụng thường gặp

| Phân hệ | Chức năng/giao dịch có thể gặp | Phép thử cần làm |
|---|---|---|
| **PP-PI** | **COR3** Display Process Order; các app quản lý process order/phase confirmations | Kiểm order header, CT-02, material list, co-product item, status và refs. |
| **Process Management** | **PI Sheet Worklist, Process Message Monitor**, control recipe monitor, CO54XT ở màn hình có hỗ trợ | Ghi source message, số lần xử lý, destination và processing log cho weigh/GI/GR. |
| **MM-IM** | **MIGO**, **MB51**, **MMBE**, Display Material Document / Material Documents Overview | GI/GR, **261/101/531** nếu quy trình dùng, net quantities và reversals. |
| **Batch Management** | **Batch Information Cockpit (BMBC)**, batch where-used list, batch master | NL-40 validity, A1/A2/B1, A3 trace hai lô cha. |
| **QM** | **QA32/QA03**, **QA11** hoặc Fiori inspection/usage-decision apps | A1/B1 đạt, A2 pending→released và stock postings. |
| **CO-PC** | Order Cost Analysis, **Preliminary Settlement for Co-Products** / ứng dụng tương ứng | Cost pool 12,6 triệu, PP-20 credit 0,6 triệu và cost split 9/3 triệu. |
| **FI** | Display Journal Entry/Accounting Document, FI line items | Stock valuation, by-product credit, accounting document và kỳ/currency. |
| **Integration** | Application log/message queue/IDoc/API monitor tùy thiết kế | Message sent/posted/failed, duplicate và deferred goods movement. |

Mỗi hệ thống có danh sách app, authorization, movement types, event-based/period-based settlement khác nhau. Người dùng thực hành **chỉ đọc và test trên QA** theo quyền; không tự thay batch status, cost allocation hay post hàng lên production.

### 16.2. Ma trận trách nhiệm

| Vai trò | Chịu trách nhiệm xác nhận |
|---|---|
| **PP-PI Process Owner** | Công thức CT-02, mẻ ME-20, phase/production quantity, hao hụt, order closure. |
| **Process/Weighing Operator** | Phiếu cân **250.000 g**, nguồn NL-40, lượng nước 750 kg và event IDs. |
| **Warehouse/IM** | GI NL-40, GR A1/A2/B1/PP-20, stock type và reversal khi cần. |
| **QM** | NL-40 đủ điều kiện, A1/B1 đạt, A2 release, đánh giá chất lượng lô A3 nếu cần. |
| **Product Cost Controller** | Cost pool, by-product credit, tỷ trọng 3:1, cost per output và settlement evidence. |
| **SAP Functional/Integration** | Mapping process message, recipe/version, order item, FI/CO posting, lỗi duplicate. |
| **Approving Manager** | Phê duyệt ngoại lệ, thời điểm post/reverse, quyết định đóng test/cutover. |

### 16.3. Checklist PASS cuối cùng

| Control Gate | Điều kiện PASS |
|---|---|
| **C1 – Recipe/Batch** | CT-02 hiệu lực 18/06, ngày mẻ 20/06; chỉ NL-40 40%/QM đạt/hạn 30/06. |
| **C2 – Input/Capacity** | NL-40 **250 kg**, nước **750 kg**, phiếu **250.000 g**, bồn **1.000 kg** không vượt. |
| **C3 – Mass** | SP-A **600** + SP-B **300** + PP-20 **60** + hao hụt **40** = **1.000 kg**. |
| **C4 – By-product** | Có **phiếu PP-20 60 kg** và credit **600.000 đồng** đúng một lần. |
| **C5 – Co-products** | A1 **400**, A2 **200**, B1 **300**, không sai batch hoặc GR trùng. |
| **C6 – QM** | A1/B1 đạt; A2 chưa usable trước decision, tăng usable từ **700 lên 900 kg** sau khi được giải phóng. |
| **C7 – Costs** | Cost pool **12.600.000**, còn chia **12.000.000**, A **9.000.000**, B **3.000.000**; ratio variant 2:1 giữ tổng. |
| **C8 – Genealogy** | Khi phối A3: A1 **350**, A2 **170**, A3 **80**, tổng SP-A **600** và có cả hai parent lines. |
| **C9 – Corrections** | Nếu sai batch 200 kg, có reversal reference và repost đúng A2; không bị nhân lượng/chi phí. |
| **C10 – FI/CO + Audit** | Chứng từ và posting references có thực; giải thích chênh valuation/settlement; owner ký xác nhận. |

### 16.4. Kết luận nghiệp vụ mẫu

> Trong mẻ **ME-20** thuộc nhà máy **NM01**, công thức **CT-02** được kiểm theo ngày hiệu lực **18/06/2026**. Phiếu cân thực ngày **20/06** dùng **NL-40 250 kg ở nồng độ 40%** và **750 kg nước**, đạt **100 kg hoạt chất** trong mẻ 1.000 kg. Đầu ra được giải thích bằng **SP-A 600 kg** (A1 400 đạt, A2 200 chờ kiểm), **SP-B 300 kg** (B1 đạt), **PP-20 60 kg** và **hao hụt 40 kg**. Chi phí 12.600.000 đồng được giảm **600.000 đồng** theo phụ phẩm, còn **12.000.000 đồng** chia **SP-A 9.000.000** và **SP-B 3.000.000** theo tỷ trọng 3:1. Đầu ra chỉ được xác nhận đạt SAP khi có **material documents, QM decisions/stock statuses và FI/CO actual/settlement records** khớp với các số trên.

Đây là **kết luận expected của bài học**, không phải xác nhận đã truy cập hoặc kiểm chứng một hệ thống SAP thật. Khi làm UAT, thay từng mệnh đề expected bằng **actual evidence** và ghi rõ PASS/FAIL/exception.

## 17. Tài liệu SAP chính thức để tra cứu

Các nguồn bên dưới được sử dụng để xác minh mô hình PP-PI, co-products, by-products, inspection và traceability. Mở phiên bản tương ứng **SAP ECC/ERP, S/4HANA on-premise/private cloud hoặc SAP S/4HANA Cloud**, vì chức năng GUI/Fiori và logic costing/stock có thể khác:

1. [SAP Help – Process Order Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/21aead0c98bd4755abdacd91c99e3393/0986bf53f106b44ce10000000a174cb4.html): vòng đời process order, master recipe, control recipes, goods movements, confirmations, QM và settlement.
2. [SAP Help – Display Process Order (COR3)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/1c9478a673e84ce3bc8bc634308eb354.html): đọc thông tin order theo số lệnh.
3. [SAP Help – How to Post a Goods Receipt in PP-PI](https://help.sap.com/docs/SAP_ERP/698b19fa88b846359bc611f11184c810/9987bf53f106b44ce10000000a174cb4.html): goods receipt với process order, quantity, stock/batch, tham chiếu movement 101.
4. [SAP Help – Goods Receipt of By-Products](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/fd63bd534f22b44ce10000000a174cb4.html): phụ phẩm planned/unplanned, negative material list item, movement 531.
5. [SAP Help – Goods Receipt Posting for By-Products](https://help.sap.com/docs/PRODUCT_ID/4560a9d24fef480fa127472cca3733b8/f487bf53f106b44ce10000000a174cb4.html): material list âm và xử lý process message để post by-product receipt.
6. [SAP Help – Co-Products: Costs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/b504b753128eb44ce10000000a174cb4.html): cost pool/order items và phân bổ theo apportionment structure.
7. [SAP Learning – Performing Preliminary Settlement Using Co-Production](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/performing-preliminary-settlement-using-co-production): chia actual costs từ order header sang co-product order items.
8. [SAP Help – Joint Production](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/753b77a7bb224b5dac3c80ebc0f57b13.html): order item, settlement rule, event-based/period-based postings và movement 531.
9. [SAP Help – Process Message Monitoring](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/21aead0c98bd4755abdacd91c99e3393/1dd5bd53e3acb64ce10000000a174cb4.html): log và trạng thái của process messages.
10. [SAP Help – PI Sheet Worklist](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/21aead0c98bd4755abdacd91c99e3393/107aa72e7f404018917a0df251243c62.html): tra control recipes, process messages và order từ PI sheet.
11. [SAP Learning – Quality Inspection at Goods Receipt for Production](https://learning.sap.com/courses/performing-quality-management-in-production/processing-of-inspection-lots-for-the-goods-receipt-for-the-production-order_df917051-61e8-48a4-b0c9-9e5eb5678406): inspection lot, kết quả, usage decision và stock posting.
12. [SAP Learning – Using the Inspection Lot](https://learning.sap.com/courses/applying-sap-s-4hana-quality-management/using-the-inspection-lot_e117d3a1-e7ce-4aad-9246-c0f176f8e388): kiểm defects, usage decision và stock release.
13. [SAP Help – Batch Where-Used List](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/64feb753128eb44ce10000000a174cb4.html): từ batch nguồn tới batch đầu ra, giới hạn dữ liệu dựa trên posted movements.
14. [SAP Help – Batch Information Cockpit](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/ab71572cd4064fa3b3641e7eb22167d2.html): truy xuất batch top-down/bottom-up, stock và material documents.
15. [SAP Help – Supported Movement Types](https://help.sap.com/docs/IRPA_S4HANA/18862e3cddb74ce7ac751f49e568c1e0/a99a1bcb969f4939957469ea7d251e78.html): tham khảo movement 101/102, 261/262, 531/532 và bản chất stock effects.

> **Lưu ý cuối:** Bài này lấy **đúng dữ liệu ME-20 sau YAML front matter** của tình huống **nha-may**. Các số liệu biến thể 2:1, thiếu PP-20, nhập sai A1 và phối A3 được kiểm **theo các nhánh mà tình huống đã định nghĩa**, không cộng dồn tùy ý. Kết quả lý thuyết không thay thế **chứng từ SAP thực tế, quyết định QM, chính sách costing/valuation và quyền phê duyệt của nhà máy**.
