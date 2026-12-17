# Kiểm tra phạm vi PP-PI, phiên bản sản xuất, master recipe và danh sách vật tư có hiệu lực

## 1. Mục tiêu và bối cảnh

Trong chương **Sản xuất theo mẻ SAP PP-PI**, một mẻ có thể được lập và phát hành với đúng sản phẩm nhưng **sai phiên bản sản xuất, sai master recipe, sai thành phần hoặc sai lô nguyên liệu**. Hệ quả không chỉ là lệch định mức: nguyên liệu có thể hết hạn, hoạt chất không đạt, lượng cân vượt sức chứa bồn, đồng sản phẩm được ghi nhầm trạng thái chất lượng, và bút toán MM/CO/FI không còn khớp với sản xuất thực tế.

Với **SAP_FUNCTIONAL**, mục tiêu là cấu hình và kiểm chứng nghiệp vụ SAP xuyên tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Bài học hướng dẫn cách **xác định phạm vi PP-PI**, **kiểm tra production version, master recipe và danh sách vật tư có hiệu lực**, rồi truy từ dữ liệu chủ tới **process order, batch, goods movement và dữ liệu kế toán liên quan** để chẩn đoán sai lệch.

Người học cần làm được:

1. Nhận diện quy trình nào thuộc **PP-PI/process manufacturing**, phân biệt với PP discrete, PP/DS và quản lý chất lượng.
2. Giải thích mối liên hệ **plant – material – production version – alternative BOM – master recipe – operation/phase – process order**.
3. Xác minh **ngày hiệu lực, lot-size range, trạng thái, alternative, change number và cách SAP chọn phiên bản** khi tạo process order.
4. Kiểm tra định mức nguyên liệu, **hàm lượng hoạt chất, UoM, batch status, shelf life, QM release** trước khi phát hành hoặc cân mẻ.
5. Đối chiếu **đầu vào, đồng sản phẩm, phụ phẩm và hao hụt**, đồng thời nhận ra giới hạn giữa công thức mô phỏng với bút toán thực tế.
6. Thiết kế phép thử để phát hiện **chọn sai công thức có hiệu lực, BOM cũ, lô hết hạn, formula không đạt, output bị thiếu hoặc chứng từ đã ghi trùng**.

**Ngữ cảnh thực hành được phép sử dụng:** id **nha-may**, tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhánh **Mẻ phối trộn ME-20** tại **NM01**, tháng **06/2026**, giờ Việt Nam, **bỏ qua thuế**. Các nhánh lắp ráp, PP/DS và bảo trì của cùng tình huống là **những ca độc lập**; tuyệt đối không cộng chi phí hoặc lượng của chúng vào ME-20. Các mã CT-02, NL-39, NL-40, NL-41, ME-20, SP-A, SP-B, PP-20, A1, A2, B1 lấy nguyên văn từ dữ liệu thực hành.

**Giới hạn áp dụng:** tên transaction, màn hình, cơ chế production-version selection, recipe selection, master-data validity, batch determination, process instructions/PI sheet và postings phụ thuộc SAP ERP, SAP S/4HANA (cloud/on-premise), customizing, đối tượng sản xuất và quyền. Chỉ các số **được ghi rõ** của tình huống là dữ kiện xác định; tên production version hoặc alternative BOM kỹ thuật của SAP **chưa được cấp** và phải được tra trong hệ thống, không tự gán.

## 2. Xác định đúng phạm vi PP-PI

### 2.1. PP-PI là gì?

**Production Planning for Process Industries (PP-PI)** hỗ trợ sản xuất theo **quy trình/mẻ** như hóa chất, đồ uống, dược phẩm hoặc phối trộn. Trọng tâm là **process order**, **master recipe** và những operation/phase có thể gắn tài nguyên, hướng dẫn quy trình và xác nhận sản lượng/tiêu hao. Khác biệt không nằm ở việc “lệnh tên ME” mà ở **mô hình nghiệp vụ và dữ liệu chủ được SAP sử dụng**.

| Nội dung | PP-PI/process manufacturing | PP discrete thường gặp | Điều kiểm chứng trong bài |
|---|---|---|---|
| **Lệnh thực hiện** | Process order | Production order | ME-20 có phải đối tượng process order đúng loại/order type ở SAP không? |
| **Mô tả công nghệ** | Master recipe: operations/phases, resource, process instructions tùy thiết kế | Routing/operations | Có đúng master recipe/phases được phê duyệt không? |
| **Định mức nguyên liệu** | BOM và material assignments; có thể dùng nguyên liệu phụ thuộc mẻ/công thức | BOM và component allocations | Đủ NL-40, nước và các thành phần cần thiết? |
| **Lô/batch và QM** | Rất quan trọng với potency, hạn dùng, trạng thái kiểm nghiệm, traceability | Có thể cũng dùng batch/QM | Có được dùng NL-40, có loại NL-39/NL-41? |
| **Đầu ra** | Có thể có main product, co-products, by-products, hao hụt | Tùy thiết kế cũng có kết quả khác | SP-A, SP-B, PP-20 và loss được khai báo đúng? |
| **Xác nhận và chứng từ** | Phase confirmation, process messages/PI sheets hoặc giao diện MES khi được triển khai | Operation confirmation, goods movements | Tránh xác nhận/tiêu hao/nhập kho trùng |
| **Chi phí** | Costing/order settlement, co-/by-product treatment tùy cấu hình | Costing/settlement | Giá trị thu hồi và allocation có khớp quy tắc giả định? |

**Không suy rằng mọi trường “mẻ” đều phải dùng PP-PI.** Công ty có thể dùng production order với batch-managed material hoặc process order với mức tự động hóa đơn giản; xác định **loại lệnh, plant, master data và quy trình thực sự** trước khi kiểm tra.

### 2.2. Phân ranh với các phân hệ liên quan

- **PP/DS** quyết định ngày/giờ và năng lực lập lịch chi tiết khi được tích hợp; không thay thế việc xác nhận **recipe/BOM** đúng.
- **QM** kiểm nghiệm và điều khiển trạng thái lô/nguyên liệu, đồng sản phẩm; có recipe hợp lệ chưa đồng nghĩa batch được phép tiêu hao.
- **MM** giữ material/batch master, tồn kho, đơn vị và chứng từ cấp phát/nhập kho.
- **CO/FI** nhận chi phí hoạt động, xuất vật tư, nhập sản phẩm và chênh lệch theo cấu hình; **master recipe đúng** chưa chứng minh accounting document đúng.
- **PM/EAM** cung cấp điều kiện thiết bị và downtime khi có tương tác; không tự gộp chi phí bảo trì vào process order.

## 3. Chuỗi dữ liệu chủ và chứng từ cần truy

~~~mermaid
flowchart TD
    A[Material master + plant + UoM + batch management] --> B[Production version được chọn]
    C[BOM usage + alternative + validity + components] --> B
    D[Master recipe group/counter + status + validity] --> B
    B --> E[Process order ME-20]
    C --> E
    D --> F[Operations, phases, resource, process instructions]
    F --> E
    E --> G[Component reservation / batch determination / QM eligibility]
    G --> H[Goods issue hoặc actual material consumption]
    E --> I[Confirmations và process messages]
    E --> J[Goods receipt: SP-A, SP-B, PP-20]
    H --> K[Material documents + inventory valuation]
    J --> K
    I --> L[CO actuals / FI posting theo cấu hình]
    K --> L
    L --> M[Mass balance + cost reconciliation + sign-off]
~~~

**Ý nghĩa:** production version giúp SAP định vị tổ hợp **recipe và BOM** phù hợp trong mô hình có dùng production version, nhưng **không tự chứng minh** đã chọn đúng **batch NL-40** hay rằng actual goods movements bằng đúng định mức. Những bước đó có các điều kiện/đối tượng riêng.

### 3.1. Những khóa phải ghi trong biên bản

| Khóa/thuộc tính | Cần xác định | Rủi ro nếu bỏ qua |
|---|---|---|
| **Product/material** | Mã material thành phẩm hoặc đối tượng đầu ra chính của process order | Kiểm PV/BOM cho sai material |
| **Plant** | Plant được sử dụng ở nhà máy NM01; cần tra mapping thật | Recipe có tại plant khác nhưng không áp dụng ở plant hiện tại |
| **Order type** | Process order và control settings liên quan | Nhầm với discrete production order |
| **Production version ID** | Version SAP thực tế và dữ liệu validity/lot size | Tự suy từ mã CT-02 là PV |
| **Master recipe** | Group/counter, operation/phase, resource, status, usage và hiệu lực | Chọn recipe đã hết hiệu lực, bị khóa hoặc không phù hợp |
| **BOM** | Usage, alternative, plant, base quantity, component items, validity, change number | Nạp sai NL-40/nước hoặc bỏ một output/co-product |
| **Ngày chọn dữ liệu chủ** | BOM explosion/selection date, recipe date và order scheduling date | Dùng nhầm phiên bản do thời điểm khác nhau |
| **Lot size** | Planned process order quantity **1.000 kg** và ngưỡng PV/recipe | PV hợp lệ theo ngày nhưng không hợp lệ theo lượng |
| **Batch** | NL-39/40/41, status, SLED, QM inspection, đặc tính nồng độ | Lấy lô hết hạn/chưa release hoặc sai hoạt chất |
| **Actual documents** | Reservation, GI, phase confirmation, GR, material/FI documents | Master đúng nhưng thực tế ghi sai hoặc trùng |

## 4. Production version: điều kiện hợp lệ và điều không được suy đoán

### 4.1. Production version liên kết những gì?

Theo thiết kế PP-PI/SAP phù hợp, **production version (PV)** có thể xác định **alternative BOM** và **master recipe group/counter** cho một material/plant, trong khoảng ngày và lượng được cho phép. Kiểm tra **trong material master hoặc ứng dụng quản lý production versions** tùy release, đồng thời xem chỉ báo **consistency/check status** nếu hệ thống hỗ trợ.

Điều kiện kiểm tổng quát:

~~~text
PV applicable for a specific process order
  = correct material and plant
  AND approved version is selectable/usable
  AND relevant date within PV validity interval
  AND order quantity within supported lot-size range
  AND referenced master recipe exists and is usable
  AND referenced BOM alternative/usage exists and is usable
  AND selection/configuration rules actually choose that PV
~~~

Thỏa mãn các điều kiện này là **điều kiện cần về dữ liệu**, không bảo đảm order có thể được release: còn phụ thuộc resources, components, QM, authorization, period, account determination và trạng thái nghiệp vụ.

### 4.2. Chứng cứ cần đọc

| Trường/điều kiện | Câu hỏi | Bằng chứng |
|---|---|---|
| Material / plant | PV thuộc đúng đối tượng của mẻ? | Material/plant và version entry |
| Valid-from/to | Ngày chọn phù hợp? | Khoảng hiệu lực thực tế |
| Lot-size from/to | Mẻ **1.000 kg** nằm trong khoảng? | Quantity range và UoM |
| BOM usage/alternative | Đúng cấu trúc thành phần và output? | BOM header/items, material assignment |
| Master recipe group/counter | Đúng công thức đã duyệt và phases? | Recipe header, operation/phase details |
| Recipe status/usage | Cho phép dùng ở giai đoạn tạo/phát hành process order? | Status profile và usage data thực tế |
| Consistency | Có thông báo sai BOM/recipe/reference? | Check result, application message |
| Selection logic | Order chọn tự động hay người dùng chỉ định? | Order creation parameters, header/master-data reference |

### 4.3. Không nhầm CT-02 với mã production version kỹ thuật

Trong **nha-may**, thông tin chắc chắn là **“Dùng công thức CT-02 có hiệu lực từ 18/06”**. Tình huống **không** cấp SAP PV ID, BOM alternative, master recipe group/counter, material number của product header, hoặc lot-size range thực. Do đó phải:

1. Xác nhận **CT-02 đại diện công thức/quy tắc nghiệp vụ được duyệt** như thế nào trong hệ thống SAP.
2. Truy **PV thực tế** và các tham chiếu đến **master recipe + alternative BOM** tương ứng, nếu hệ thống dùng PV cho lựa chọn nguồn sản xuất.
3. Xác minh việc tạo ME-20 ngày **20/06/2026** có sử dụng **bộ master data phù hợp CT-02**.
4. Không tự ghi “PV CT-02” hay “master recipe CT-02” như một sự thật kỹ thuật khi chưa đọc đối tượng SAP.

Đây là kỹ năng đặc biệt quan trọng: **mã công thức kinh doanh** không nhất thiết trùng mã **production version**, **recipe group**, **BOM alternative** hoặc **change number**.

## 5. Master recipe: operations, phases và hiệu lực

### 5.1. Nội dung cần kiểm tra

**Master recipe** trong PP-PI mô tả cách sản xuất: operations, phases, resource requirements, control keys, standard values, process instructions/phase confirmations theo triển khai. Nó không phải chỉ một bảng tỷ lệ nguyên liệu; các thành phần định mức thường nằm ở **BOM** và được **phân bổ** vào operation/phase có liên quan.

| Hạng mục | Kiểm tra trong mẻ ME-20 |
|---|---|
| Recipe identity | Recipe group/counter tương ứng công thức CT-02 theo mapping được duyệt |
| Validity | Có hiệu lực cho ngày/order selection đã dùng? |
| Status và usage | Cho phép chọn/phát hành process order theo policy? |
| Base quantity / lot size | Phù hợp mẻ **1.000 kg**, factor scale nhất quán |
| Operations/phases | Có bước nhận/cân phối trộn, xác nhận đầu ra hoặc kiểm tra khi quy trình yêu cầu? |
| Resource | Bồn/công suất **1.000 kg** được ràng buộc theo data thật? |
| Material assignments | NL-40/nước được cấp ở phase thích hợp, không bỏ reservation cần thiết? |
| Process parameters | Nồng độ nguyên liệu, định mức và thông tin cân có đường truy? |
| Change management | Hiệu lực từ **18/06** có được phản ánh qua cấu hình/ECM cần thiết? |

**Không mặc định** recipe dùng để quản lý potency sẽ tự động thay đổi số lượng thành phần dựa trên batch characteristic. Điều đó cần có **cơ chế variable components, active ingredient management, batch-specific UoM, formula calculations hoặc tích hợp cân/MES** phù hợp và được kiểm thử. Một master recipe chỉ lưu 200 kg nguyên liệu chuẩn vẫn có thể tạo đề xuất **200 kg** nếu không thiết kế logic nồng độ thực tế.

### 5.2. Recipe hợp lệ nhưng order vẫn sai

Các tình huống khác nhau:

- Recipe group/counter **đúng** nhưng BOM item dùng nguyên liệu sai.
- BOM đúng nhưng order chứa **component snapshot cũ**, vì order tạo trước lần đổi và chưa được xử lý re-read master data theo quy trình.
- Order dùng đúng recipe nhưng **batch determination** trả NL-39 (hết hạn) thay vì NL-40.
- Phase confirmation đã ghi số cân 250 kg, nhưng **MM goods issue** vẫn ghi 200 kg hoặc ghi hai lần.
- Recipe được phép cho mẻ 1.000 kg nhưng **resource/bồn** thực tế chỉ được phép xử lý dưới lượng đó do trạng thái thiết bị hoặc điều kiện vận hành.

Khi sửa, phải xác định sai lệch ở **recipe, BOM, PV selection, process order copy, batch hoặc actual posting**; không thay cả năm lớp cùng lúc.

## 6. BOM có hiệu lực: usage, alternative, ngày và quantity

### 6.1. Kiểm tra BOM đúng đối tượng

**Bill of Materials (BOM)** xác định nguyên liệu và có thể cả co-/by-product entries/indicators tùy mô hình. Trong PP-PI, phải so BOM được chọn theo **material/plant/BOM usage/alternative/date/lot size** với **danh sách nguyên liệu được phê duyệt theo công thức**.

| Điều kiện | Ý nghĩa kiểm chứng |
|---|---|
| **Material/plant** | Danh sách thành phần dùng cho đúng đối tượng và nhà máy |
| **BOM usage** | Phù hợp mục đích sản xuất; không lấy BOM của mục đích khác |
| **Alternative BOM** | Đúng lựa chọn mà PV tham chiếu hoặc selection logic cho phép |
| **Validity date** | Item/header đã có hiệu lực tại ngày BOM explosion/selection? |
| **Change number/ECM** | Có phiên bản và ngày hiệu lực của thay đổi công thức không? |
| **Base quantity** | Bản định mức đại diện bao nhiêu kg sản phẩm/mẻ? |
| **Component item** | Material number, item category, quantity, UoM, scrap và phase allocation |
| **Co-product/by-product treatment** | Các dòng output và dấu quantity nếu cấu hình yêu cầu đã đúng? |
| **Status/approval** | Component hoặc BOM bị ngừng/suspended có được chọn không? |

Ngày quan trọng không nhất thiết chỉ là **posting date**: ngày được dùng để explosion hoặc đọc recipe có thể phụ thuộc **order dates, production version và thiết lập selection**. Cần ghi ngày thực được hệ thống sử dụng, không lấy ngày hiện tại làm đại diện khi đối chiếu một order đã tạo.

### 6.2. Kiểm tra hiệu lực của CT-02

Theo dữ liệu nha-may:

- Công thức **CT-02 có hiệu lực từ 18/06/2026**.
- Mẻ **ME-20** thực hiện **ngày 20/06/2026**.
- Với giả định logic chọn theo ngày mẻ **20/06**, CT-02 **đã qua ngày bắt đầu hiệu lực**.

Tuy nhiên, thông tin này **chưa đủ** để kết luận SAP order tự chọn CT-02: vẫn phải kiểm **valid-to, recipe/BOM status, PV lot-size, ngày explosion thực tế và lựa chọn được ghi ở order**.

| Tình huống thử | Nhận xét có căn cứ |
|---|---|
| Chọn CT-02 cho ngày **20/06** | Đáp ứng **mốc bắt đầu hiệu lực** được cấp; cần kiểm các điều kiện còn lại |
| Ép CT-02 vào một ngày tham chiếu **17/06** | **Chưa hợp lệ theo ngày bắt đầu** của CT-02; không tự suy tên công thức trước đó |
| Order lập trước 18/06, thực hiện 20/06 | Phải kiểm **master-data selection date** và order snapshot thực, không tự coi recipe đã đổi |
| SAP PV có validity đến trước 20/06 | Có xung đột về hiệu lực cần giải quyết, dù CT-02 nghiệp vụ bắt đầu từ 18/06 |
| PV thiếu/không phù hợp mẻ 1.000 kg | Không tự sửa lot size/force PV; cần master-data approval và scenario hợp lệ |

**Không tự tạo BOM ID hoặc ngày valid-to** chưa có trong tình huống. Khi gặp thiếu dữ liệu, ghi **“cần xác minh trên SAP”**.

## 7. Công thức chuẩn và điều chỉnh theo hàm lượng thực

### 7.1. Công thức chuẩn của ME-20

Dữ kiện theo nha-may cho **mẻ phối trộn 1.000 kg**:

| Thành phần | Lượng công thức chuẩn | Hàm lượng | Khối lượng hoạt chất |
|---|---:|---:|---:|
| Nguyên liệu chuẩn | **200 kg** | **50%** | **100 kg** |
| Nước | **800 kg** | 0% hoạt chất theo giả định | 0 kg |
| **Tổng đầu vào** | **1.000 kg** | | **100 kg hoạt chất** |

~~~text
Target active ingredient = 200 kg × 50% = 100 kg
Target total mass         = 200 kg + 800 kg = 1.000 kg
~~~

Đây là **công thức chuẩn dùng để so**, không tự chứng minh BOM SAP có line items đúng 200/800 tại mọi ngày hiệu lực. Trước khi dùng trên hệ thống, phải đọc **BOM alternative và master recipe gắn với order** để xem đúng quantity/UoM, scrap factor và phương pháp potency adaptation.

### 7.2. Lô nguyên liệu thực tế NL-40

Ngày **20/06/2026**, nguyên liệu thực tế **NL-40 chỉ có hàm lượng 40%** và đã đạt kiểm nghiệm, còn hạn dùng đến **30/06/2026**. Để giữ **100 kg hoạt chất**:

~~~text
Required NL-40 mass  = 100 kg active / 40%
                      = 250 kg raw material
Water                = 1.000 - 250
                      = 750 kg

Check active mass    = 250 × 40% = 100 kg
Check total mass     = 250 + 750 = 1.000 kg
Tank capacity        = 1.000 kg
Headroom             = 1.000 - 1.000 = 0 kg
~~~

| Cấu phần | Công thức chuẩn | Kế hoạch thực tế với NL-40 | Chênh lượng |
|---|---:|---:|---:|
| Nguyên liệu hoạt chất | 200 kg @50% | **250 kg @40%** | **+50 kg** |
| Nước | 800 kg | **750 kg** | **−50 kg** |
| **Tổng nạp bồn** | **1.000 kg** | **1.000 kg** | **0 kg** |
| **Hoạt chất** | **100 kg** | **100 kg** | **0 kg** |

Điểm kiểm tra không chỉ là “NL-40 có tồn kho”: phải xác định **số lượng đã được duyệt 250 kg**, lô có batch/QM release, cách thức ghi actual consumption và liệu **process order/BOM reservations** cần điều chỉnh theo thủ tục phê duyệt hay không.

### 7.3. Hai cách nạp sai phải phát hiện

**Sai 1 – Giữ 200 kg nguyên liệu nhưng dùng NL-40 40%:**

~~~text
Actual active = 200 × 40% = 80 kg
Active shortfall = 100 - 80 = 20 kg
If water remains 800 kg, total is still 1.000 kg.
=> Mass balance PASS; potency requirement FAIL.
~~~

**Sai 2 – Sửa nguyên liệu lên 250 kg nhưng quên giảm nước:**

~~~text
Actual tank input = 250 + 800 = 1.050 kg
Tank maximum      = 1.000 kg
Overfill          = 50 kg
=> Potency may be correct, but mass and tank constraint FAIL.
~~~

Đây là lý do phải kiểm **hai điều kiện độc lập**: (a) hoạt chất mục tiêu, (b) tổng khối lượng/giới hạn bồn. Chỉ so tổng kg hoặc chỉ so hàm lượng đều thiếu.

### 7.4. Quy đổi đơn vị của phiếu cân

Phiếu cân trong tình huống ghi **250.000 g**, tương đương **250 kg**:

~~~text
250.000 g ÷ 1.000 g/kg = 250 kg
250 kg × 1.000 g/kg    = 250.000 g
~~~

Trong dữ liệu Việt Nam, dấu chấm có thể là phân cách hàng nghìn. Phải xác nhận **định dạng locale và đơn vị** trên thiết bị cân, MES/staging và SAP; không coi **250.000 g** là “250 phẩy 000 g” do lỗi parse, và không ghi **250.000 kg** vào order. Cần bảo đảm material UoM/conversion factors hỗ trợ mức chính xác thực.

## 8. Phân biệt công thức nghiệp vụ, BOM kế hoạch và actual postings

| Cấp dữ liệu | Giá trị có thể xuất hiện | Đọc như thế nào |
|---|---|---|
| **Reference formula** | 200 kg nguyên liệu 50% + 800 kg nước | Chuẩn cho mục tiêu 100 kg hoạt chất, cần xem hiệu lực |
| **Adjusted manufacturing instruction** | 250 kg NL-40 40% + 750 kg nước | Phương án được tính từ lô thực tế, phải được duyệt trước cân |
| **Process order planned components** | Số SAP đề xuất theo PV/BOM hoặc điều chỉnh đã duyệt | Cần đọc ngay trên ME-20, **không tự coi đã là 250/750** |
| **Batch assignment** | NL-40/stock và trạng thái thực | Phụ thuộc batch determination/QM/availability |
| **Actual weighed values** | 250.000 g NL-40 và lượng nước đã cân | Đối chiếu cân thật với mẻ và đúng reference |
| **MM actual goods issue** | Số kg và batch đã xuất trên material document | Có thể khác proposed/planned; cần reconciled |
| **Phase confirmation / process message** | Quantity, time, measurements và trạng thái | Không tự tạo GI trùng nếu đã có postings riêng |

**Điểm SAP Functional cần kết luận:** công thức CT-02 có hiệu lực không đồng nghĩa **material master và recipe sẽ tự điều chỉnh từ 200 kg/50% thành 250 kg/40%**. Cách thực hiện đúng phụ thuộc mô hình potency: batch classification, active ingredient proportion, recipe formula, process instruction, MES logic hoặc **manual approved quantity adjustment**. Phải ghi rõ tầng nào là *source of truth* và đường kiểm toán.

## 9. Lô nguyên liệu: trạng thái QM và hạn dùng trước khi release

### 9.1. Ba lô được cấp trong thực hành

| Lô | Thông tin ngày 20/06/2026 | Kết luận thực hành |
|---|---|---|
| **NL-39** | Hết hạn **19/06/2026** | **Loại**, không chọn để nạp mẻ |
| **NL-40** | Hàm lượng **40%**, đã đạt kiểm nghiệm, còn hạn đến **30/06/2026** | **Ứng viên được phép**, phải chọn 250 kg và kiểm tồn/điều kiện bổ sung |
| **NL-41** | **Chưa được duyệt** | **Loại**, chưa được cấp cho mẻ |

Trong hệ thống thực tế, cần xem thêm stock type, batch status, inspection lot, usage decision, shelf-life rules, available stock, required remaining shelf life và quyền phát hành. Dữ kiện nha-may khẳng định **NL-40 đạt kiểm nghiệm và còn hạn ngày 20/06**; nó **không xác nhận số lượng tồn thực có** hoặc mọi quy tắc batch determination/FEFO cụ thể. Không tự viết “đủ tồn 250 kg” nếu chưa tra nguồn.

### 9.2. Các điểm kiểm chứng về batch determination

1. **Batch management active?** Material nguyên liệu được kiểm batch phù hợp trong plant/level tương ứng không?
2. **Characteristics:** Hàm lượng **40%** được lưu/được kiểm định ở batch classification hoặc nguồn chất lượng nào?
3. **Selection criteria:** Shelf-life expiration date, status/QM release và các điều kiện chất lượng có loại NL-39/NL-41 không?
4. **Date basis:** Lấy hạn dùng so với ngày tiêu hao **20/06**, không so với ngày nhập báo cáo khác không có căn cứ.
5. **Availability:** Tồn có thể cấp của NL-40 **ít nhất 250 kg** theo đúng plant/sloc/stock type/chính sách không?
6. **Traceability:** Process order ME-20, reservation/GI và phiếu cân cùng tham chiếu batch **NL-40** không?
7. **Post-selection check:** Người dùng có thể thay batch bằng tay không; nếu có, validation/phê duyệt có còn bảo vệ điều kiện?

**Không sửa trạng thái QM của NL-41 hoặc ngày hết hạn NL-39 chỉ để cho phép chạy thử.** Nếu test negative cần dùng dữ liệu kiểm thử, đối chiếu chính sách và chụp lỗi mà không phá integrity.

## 10. Kiểm sức chứa và cân bằng vật chất ngay ở master data

### 10.1. Phân biệt planned input và completed output

**ME-20** có bồn giới hạn **1.000 kg**. Mẻ thực tế theo phương án NL-40 phải có **250 kg nguyên liệu + 750 kg nước**, tổng **1.000 kg**. Sau sản xuất, nhánh thực hành ghi đầu ra:

| Dòng output | Số lượng | Ghi chú |
|---|---:|---|
| **SP-A** | **600 kg** | Đồng sản phẩm; A1 đạt **400 kg**, A2 chờ kiểm **200 kg** |
| **SP-B** | **300 kg** | Đồng sản phẩm; lô B1 đạt **300 kg** |
| **PP-20** | **60 kg** | Phụ phẩm có giá trị thu hồi |
| **Hao hụt** | **40 kg** | Theo dõi riêng; **không nhập kho** |
| **Tổng giải thích khối lượng** | **1.000 kg** | 600 + 300 + 60 + 40 |

~~~text
Physical input      = 250 + 750 = 1.000 kg
Produced co-products= 600 + 300 =   900 kg
By-product          = 60 kg
Process loss        = 40 kg
Mass balance delta  = (600+300+60+40) - 1.000 = 0 kg
~~~

**Định nghĩa rõ:** 900 kg là **tổng lượng đồng sản phẩm đã sản xuất**; không phải “900 kg thành phẩm khả dụng” tại thời điểm A2 vẫn bị giữ kiểm tra.

### 10.2. Kiểm tính khả dụng theo chất lượng

Trước khi lô **A2** được QM giải phóng:

~~~text
SP-A available = A1 400 kg + A2 0 kg = 400 kg
SP-B available = B1 300 kg
Available co-products total = 400 + 300 = 700 kg
SP-A pending quality        = 200 kg
~~~

Sau khi **A2 đạt kiểm tra** và được chuyển sang trạng thái khả dụng đúng quy trình:

~~~text
Available SP-A = A1 400 + A2 200 = 600 kg
Available SP-B = B1 300 = 300 kg
Available co-products total = 900 kg
~~~

Không biến **200 kg A2 chờ kiểm** thành available chỉ vì recipe/BOM đã hợp lệ hoặc process order đã nhận quantity. Phải tách **production quantity**, **GR quantity**, **stock type** và **QM release**.

### 10.3. Phụ phẩm và hao hụt có cách ghi khác nhau

**PP-20 = 60 kg** là phụ phẩm có giá trị thu hồi **10.000 đồng/kg**. **Hao hụt 40 kg** là biến động cân bằng vật chất và **không tạo goods receipt như một sản phẩm** trong tình huống này. SAP có nhiều cách biểu diễn by-product, co-product và scrap tùy master data/movement/accounting design; vì thế cần đối chiếu **BOM item category, dấu quantity theo cấu hình, movement type, process order goods movements và valuation** thay vì suy từ một danh sách raw materials đơn giản.

## 11. Master-data check không được bỏ qua output co-/by-products

Một cấu hình recipe/BOM “nhập 250+750 kg” vẫn có thể sai nếu khai báo output:

| Đối tượng | Điều kiện đúng theo dữ liệu | Rủi ro nếu sai |
|---|---|---|
| **SP-A** | Đồng sản phẩm **600 kg** | Bỏ lượng hoặc nhập nhầm vào SP-B |
| **SP-B** | Đồng sản phẩm **300 kg** | Báo cáo sản lượng/cost allocation lệch |
| **PP-20** | Phụ phẩm **60 kg**, giá thu hồi 10.000 đ/kg theo bài | Thiếu GR, mất khoản giảm chi phí |
| **Loss** | **40 kg** không nhập kho | Nếu ghi GR thành material sẽ phóng đại tồn |
| **A1** | 400 kg SP-A đạt | Có thể dùng khi được phép |
| **A2** | 200 kg SP-A chờ kiểm | Không cấp từ unrestricted trước khi release |
| **B1** | 300 kg SP-B đạt | Kết quả hợp lệ theo giả định |

Khi nhìn master recipe, xác định **các output có được thể hiện bằng material assignments hoặc đồng sản phẩm tại process order theo thiết kế không**; có thể không hiển thị tất cả trên đúng một màn hình “BOM display”. Không kết luận hệ thống thiếu output chỉ vì đang xem một loại danh sách BOM không bao gồm transaction results.

**Đặc biệt:** số sản lượng thực tế 600/300/60/40 **không tự động là các định mức target** của recipe CT-02; dữ liệu bài tập là **kết quả sản xuất ME-20**. Nếu muốn kiểm planned outputs theo recipe, phải tra bản thiết kế/định mức được phê duyệt trên SAP, không lấy actual thay cho master data một cách ngầm định.

## 12. Giá trị và chi phí: hệ quả của recipe và chứng từ

Mục tiêu trực tiếp vẫn là chọn **PV/master recipe/BOM đúng**, nhưng kiểm chứng chức năng phải phát hiện lỗi đầu ra và tác động tới CO/FI.

### 12.1. Bộ số chi phí được cấp

Tình huống **nha-may/ME-20** quy định:

- **Tổng chi phí mẻ trước thu hồi phụ phẩm: 12.600.000 đồng**.
- **PP-20 = 60 kg × 10.000 đồng/kg = 600.000 đồng** giá trị thu hồi, ghi giảm chi phí.
- **Giá trị còn phân bổ cho SP-A và SP-B: 12.000.000 đồng**.
- Trọng số phân bổ được duyệt **3 phần A : 1 phần B**.

~~~text
Recoverable by-product value = 60 × 10.000 = 600.000 đồng
Cost for co-products         = 12.600.000 - 600.000
                             = 12.000.000 đồng
Allocation ratio A:B         = 3:1
SP-A cost                    = 12.000.000 × 3/4 = 9.000.000 đồng
SP-B cost                    = 12.000.000 × 1/4 = 3.000.000 đồng
Unit SP-A cost               = 9.000.000 / 600 = 15.000 đồng/kg
Unit SP-B cost               = 3.000.000 / 300 = 10.000 đồng/kg
~~~

Đây là **quy tắc chi phí giả định được phê duyệt trong case**, không phải automatic SAP default. Trong hệ thống cần xác minh **co-product apportionment structure, costing/settlement, by-product treatment, valuations và actual postings**. Không ghi nhầm rằng chi phí 12,6 triệu là giá của nguyên liệu 250 kg hoặc xác định nó từ nồng độ nếu case không cấp đơn giá NL-40/nước.

### 12.2. Phép thử thay trọng số độc lập

Trong **một nhánh thử riêng**, đổi trọng số sang **2 phần A : 1 phần B** (giữ nguyên cost pool 12 triệu), kết quả:

~~~text
SP-A cost = 12.000.000 × 2/3 = 8.000.000 đồng
SP-B cost = 12.000.000 × 1/3 = 4.000.000 đồng
Total     = 12.000.000 đồng
~~~

**Không cộng thêm** 8 và 4 triệu vào kết quả 9 và 3 triệu của nhánh chuẩn. Phân bổ mới là một kết quả **thay thế** phục vụ kiểm thử quy tắc, không phải giao dịch phát sinh thêm.

### 12.3. Phát hiện bỏ sót phụ phẩm

Khi **bỏ phiếu nhập PP-20** trong nhánh lỗi:

~~~text
Mass explained without PP-20 = 600 + 300 + 40 = 940 kg
Missing mass explanation     = 1.000 - 940 = 60 kg
Missing by-product recovery  = 60 × 10.000 = 600.000 đồng
~~~

Nếu chưa có bút toán/ghi nhận phụ phẩm, hệ thống có thể còn **thiếu khoản giảm chi phí 600.000 đồng**, tùy cách ghi/costing thực tế. Giải pháp đúng là truy **process order, material document và valuation** rồi nạp bù đúng PP-20 theo luồng được duyệt, **không tăng SP-A hoặc SP-B** để ép total lên 1.000 kg.

## 13. Kiểm chứng từ master data đến process order ME-20

### 13.1. Trình tự kiểm soát chức năng

| Bước | Công việc | Kết quả phải lưu |
|---:|---|---|
| **1** | Xác minh **material/plant** của mẻ và order category | Đúng quy trình PP-PI, không nhầm sản xuất lắp ráp |
| **2** | Xem **danh sách PV** hợp lệ tại ngày/quantity lựa chọn | PV ID thật, status, validity, 1.000 kg trong lot-size range |
| **3** | Xem **master recipe** mà PV tham chiếu | Group/counter, phase/resource, usage/status và hiệu lực |
| **4** | Xem **BOM usage/alternative** mà PV tham chiếu | Các components và output liên quan, validity/change status |
| **5** | So với công thức nghiệp vụ **CT-02 từ 18/06** | Ngày **20/06** không lấy công thức chưa hiệu lực hoặc sai loại |
| **6** | Kiểm batch candidates NL-39/40/41 | Chỉ NL-40 đáp ứng dữ kiện chất lượng/hạn dùng |
| **7** | Kiểm quy đổi hoạt chất và đơn vị cân | 250 kg NL-40 = 250.000 g, nước 750 kg, hoạt chất 100 kg |
| **8** | Kiểm resource/bồn khả dụng | Tổng nạp 1.000 kg, không vượt bồn 1.000 kg |
| **9** | Xem chính process order **ME-20** | Header selection, components, batches, quantities, phases và status |
| **10** | Nếu đã post, truy GI/GR, QM, CO/FI | Actual input, output, stock type, by-product và chi phí |
| **11** | Đối chiếu hai phía và ký bằng chứng | Recipe/BOM/order/batch docs cùng source, số liệu và người duyệt |

**Quy trình an toàn:** kiểm tra trước bằng **display/read-only** hoặc bản sao **QA**. Nếu cần thay quantity, recipe hay batch, phải có quyết định nghiệp vụ và thực hiện qua giao diện/process-order change được hỗ trợ, không chỉnh trực tiếp database hoặc sửa master data đã dùng trong lệnh khác tùy tiện.

### 13.2. Công cụ SAP thường dùng để định vị dữ liệu

| Mục đích | Ví dụ SAP GUI hoặc ứng dụng tương ứng | Chú ý |
|---|---|---|
| Xem process order | **COR3**; thay đổi/tạo theo quyền có thể liên quan **COR2/COR1** | Xem order header, material list, operations/phases, status, document links |
| Xem master recipe | Ví dụ **C203**; thay đổi/tạo có thể liên quan **C202/C201** | Kiểm group/counter, validity, status, phases |
| Xem BOM | **CS03** hoặc ứng dụng BOM tương ứng | Chọn đúng plant, usage, alternative, key date |
| Xem production version | Material master/production version maintenance, ví dụ **C223** hoặc app được triển khai | Phải xác nhận PV và BOM/recipe liên kết thực |
| Xem batch/stock/QM | Batch master/display, **MMBE**, **QA32** hoặc ứng dụng tương đương | SLED, batch characteristics, usage decision và stock type |
| Xem material documents | Ví dụ **MB51** hoặc document flow trong process order | Đọc posted GI/GR, movement, batch và UoM |
| Xem FI/CO từ lệnh | Accounting document, order cost reporting và ứng dụng tương ứng | So định giá, cost bucket và allocation |

Không áp transaction SAP GUI truyền thống như điều kiện bắt buộc cho SAP S/4HANA Cloud; truy công cụ tương đương được phép dùng ở hệ thống cụ thể.

### 13.3. Kiểm dữ liệu “copy lúc tạo order”

Khi process order được tạo, SAP có thể **sao chép dữ liệu master được chọn** vào các thành phần của order. Sau khi master recipe/BOM được sửa hoặc chuyển hiệu lực, order cũ **không nhất thiết tự đổi** components/operation list:

~~~text
Approved master effective date
       != automatically refreshed order component snapshot

Verify:
  order creation timestamp and relevant selection dates
  production version chosen at creation
  actual BOM/recipe references copied into order
  approved changes after creation
  actual goods issues and phase confirmations
~~~

Không tự re-explode một order đã phát hành/chạy thật mà chưa kiểm tác động tới reservation, goods issue, batch, confirmations và FI/CO. Nếu cần thay, dùng change process có version/approval và bằng chứng before/after.

## 14. Kiểm tra dữ liệu có hiệu lực theo ngày và thay đổi kỹ thuật

### 14.1. Mốc thực hành

| Mốc | Ý nghĩa | Kết luận |
|---|---|---|
| **18/06/2026** | Bắt đầu hiệu lực công thức **CT-02** | Mốc valid-from nghiệp vụ được cung cấp |
| **19/06/2026** | Lô **NL-39** hết hạn | Ngày 20/06 không chọn NL-39 |
| **20/06/2026** | Ngày mẻ **ME-20**, NL-40 40% đã đạt kiểm nghiệm | Chọn CT-02 theo scope giả định đúng ngày; nguyên liệu thực tế 250/750 |
| **30/06/2026** | Hạn dùng **NL-40** | NL-40 còn hạn tại ngày mẻ, nhưng vẫn phải kiểm tồn và chính sách shelf life |
| **NL-41** | Chưa được duyệt | Không chọn đến khi có release hợp lệ |

**Không đọc giá trị 18/06 thành ngày mọi object SAP cùng có hiệu lực.** Trên hệ thống cần kiểm riêng **PV validity, BOM validity, item changes, master recipe status/date, process order selection date và batch availability**. Bộ dữ kiện nha-may không có valid-to của CT-02, nên chỉ nói “có hiệu lực từ”, không tự xác nhận nó vẫn là lựa chọn được phép cho mọi thời điểm sau này.

### 14.2. Ví dụ lỗi do thay đổi master data chưa lan tới order

Một tình huống kiểm thử **giả lập** (không khẳng định đã xảy ra với ME-20): recipe nghiệp vụ CT-02 được phê duyệt từ 18/06 nhưng process order tạo trước ngày đó vẫn mang snapshot phiên bản trước. Khi mở ngày 20/06, người dùng thấy định mức không giống CT-02.

**Các giả thuyết cần tách:**

1. Order chọn sai ngày hiệu lực do selection parameters.
2. PV đúng nhưng tham chiếu BOM/recipe sai hoặc chưa nhất quán.
3. Master BOM item đã được sửa nhưng order chưa được xử lý thay đổi.
4. CT-02 là bản công thức nghiệp vụ chưa được cập nhật vào SAP.
5. Thông số hàm lượng thực tế chỉ được xử lý ở process instruction, không nằm ở BOM planned quantity.

**Chứng cứ phân biệt:** ngày tạo order, PV ID, BOM alternative/explosion date, recipe group/counter, order material list, approval/change history và các GI đã xảy ra. Không tùy ý kết luận “SAP tự chọn BOM cũ” chỉ vì thấy 200 kg khi nguyên liệu thực tế 40%.

## 15. Đối chiếu chứng từ sản xuất, chất lượng và kho

### 15.1. Luồng truy dấu ME-20

~~~mermaid
flowchart TD
    A[CT-02 approved + SAP PV / BOM / master recipe validity] --> B[ME-20 process order]
    B --> C[NL-40 batch 40 percent / QM release / SLED]
    C --> D[Approved mixing: 250 kg NL-40 + 750 kg water]
    D --> E[Weighing 250000 g / phase confirmation]
    E --> F[Actual goods issue and material docs]
    B --> G[Co-products SP-A 600 kg and SP-B 300 kg]
    B --> H[By-product PP-20 60 kg]
    B --> I[Loss 40 kg no goods receipt]
    G --> J[QM: A1 400 pass / A2 200 pending / B1 300 pass]
    H --> K[Value recovery 600000 VND]
    F --> L[MM stock and CO/FI actual postings]
    J --> L
    K --> L
    I --> M[Mass balance: 1000 kg]
    L --> N[Business and finance reconciliation]
    M --> N
~~~

**Điểm tách:** *planned formula* ở master recipe/BOM, *actual consumption* ở GI/phiếu cân, *quantity produced* ở confirmation/GR, *available stock* ở MM/QM và *actual cost* ở CO/FI là **các thực thể khác nhau**, phải so từng cặp theo đúng mốc.

### 15.2. Bảng đối chiếu các dòng cần có

| Dòng dữ liệu | Kỳ vọng theo ngữ cảnh | Nguồn SAP cần xem |
|---|---|---|
| NL-40 | **250 kg** từ batch có hàm lượng **40%** | Batch/QM, order component, phiếu cân, goods issue |
| Nước | **750 kg** | Formula, material/process instruction, actual consumption nếu được ghi thành material |
| Hoạt chất | **100 kg** | Approved calculation và measurement/QM result tương ứng |
| Tank input | **1.000 kg** | Resource capacity, process instruction, recorded charges |
| SP-A | **600 kg** | Process order output, GR/stock, co-product records |
| SP-B | **300 kg** | Process order output, GR/stock |
| PP-20 | **60 kg** | Goods receipt/by-product value treatment |
| Hao hụt | **40 kg** | Yield/loss record; **không** có GR kho cho hao hụt |
| A1/A2/B1 | 400 đạt / 200 chờ kiểm / 300 đạt | Batch master, QM results/UD, stock type |

**Không tự tạo chứng từ gián tiếp** chỉ để cân tổng. Ví dụ nếu MES gửi confirmation và MM đã post GI bằng một tham chiếu riêng, cần kiểm duplication/idempotency. Master data đúng không đảm bảo dòng actual chỉ được hạch toán một lần.

### 15.3. Sau QM release và thao tác phối lại (kiểm tra traceability bổ sung)

Nhánh nha-may quy định **chỉ sau khi A2 đạt kiểm tra**, một phép thử phối lại lấy **50 kg A1 + 30 kg A2 → 80 kg A3**, giữ quan hệ hai lô cha:

~~~text
Before blend:
  A1 = 400 kg
  A2 = 200 kg (after approved QM release)

Blend into A3:
  Use A1 50 kg + A2 30 kg = A3 80 kg
Remaining A1 = 400 - 50 = 350 kg
Remaining A2 = 200 - 30 = 170 kg
~~~

Đây là **nhánh truy vết lô sau sản xuất**, không phải thành phần nạp ban đầu của ME-20. Không đưa A1/A2 vào raw-material BOM NL-40/nước. Nếu nhập nhầm **200 kg vào A1 thay vì A2**, xử lý theo quy trình **đảo đúng chứng từ sai rồi ghi lại đúng lô A2** và đối chiếu **SP-A tổng 600 kg**; không cộng thêm 200 kg hoặc sửa tay số dư không có dấu vết.

## 16. Chẩn đoán sai lệch và xử lý đúng tầng

| Triệu chứng | Có thể do | Kiểm tra trước khi sửa |
|---|---|---|
| ME-20 chọn recipe trước ngày 18/06 | Sai selection date/PV/master-data copy | Validity CT-02, order creation/explosion date, selected PV/recipe |
| Order có PV nhưng recipe bị từ chối | Recipe status/usage/group-counter sai | PV reference, recipe validity/status, log selection |
| PV hợp ngày nhưng không nhận mẻ 1.000 kg | Lot-size range hoặc base quantity/config selection | Material/PV lot-size from/to, UoM, order quantity |
| BOM material không giống CT-02 | Alternative/usage sai, change number chưa hiệu lực | BOM alternative, item validity, approvals, master-data selection date |
| Đề xuất NL-39 ngày 20/06 | Batch determination bỏ shelf-life/QM rule | Batch expiry 19/06, status, selection criteria |
| Đề xuất NL-41 | Chưa QM release hoặc stock type không phù hợp | Inspection status, usage decision, batch/stock |
| Chọn NL-40 nhưng planned GI 200 kg | Potency 40% chưa được đưa vào công thức/điều chỉnh | Recipe/BOM planned qty, approved active ingredient calculation |
| Phiếu cân 250.000 g thành 250.000 kg | Locale, conversion g/kg hoặc scale interface | Unit metadata, raw message, UoM mapping |
| NL-40 250 kg nhưng nước vẫn 800 kg | Chưa bù lượng nước | Actual charge 1.050 kg > bồn 1.000 kg |
| Tổng nạp đúng 1.000 kg nhưng hoạt chất thiếu | Dùng 200 kg @40% | So active mass 80 kg với mục tiêu 100 kg |
| Có 900 kg co-products nhưng hệ thống chỉ giải thích 940 kg đầu ra/loss | PP-20 60 kg chưa ghi | Material document PP-20, mass balance |
| Cost pool vẫn 12,6 triệu khi kỳ vọng còn 12 triệu để phân bổ | Chưa nhận giá trị thu hồi PP-20 | PP-20 60 × 10.000 = 600.000; CO/FI doc |
| SP-A đúng 600 kg nhưng 200 kg A2 được tự do cấp phát | QM stock status sai | A1/A2 batch, usage decision, stock type |
| 200 kg xuất hiện hai lần trong A1 và A2 | Duplicate/wrong batch GR | Original/reversal material documents, batch IDs |
| Giải phóng A2 nhưng vẫn không thấy 900 kg co-products khả dụng | QM stock posting pending hoặc dữ liệu chưa cập nhật | UD, transfer posting, SAP stock snapshot |
| Chi phí phân bổ A/B không bằng 9m/3m | Ratio sai hoặc cost pool sai | Approved 3:1, PP-20 recovery, apportionment/settlement |

**Quy trình khoanh vùng:** **nghiệp vụ CT-02 → PV/BOM/recipe validity → order snapshot → batch/QM → công thức potency & cân → GI/confirmation/GR → cost allocation**. Thay đổi đơn giá hoặc hạch toán FI không giải quyết lỗi batch hết hạn; đổi BOM không tự xóa chứng từ actual đã post.

## 17. Bộ ca kiểm thử chức năng

Mọi ca được thực hiện trên **bản sao kiểm thử/QA hoặc bằng display evidence**; các nhánh lỗi cần khôi phục baseline. **Không cộng dồn** các ca và không ghi thêm GI/GR thật trên PROD. Kết quả dựa đúng dữ liệu **nha-may/ME-20**, trừ chỗ ghi rõ là negative/giả lập.

| ID | Điều kiện | Kết quả kiểm chứng mong đợi |
|---|---|---|
| **TC01** | Xác định loại lệnh ME-20 | Xem object/order type: xác nhận process order trong scope PP-PI theo hệ thống test |
| **TC02** | Kiểm sản phẩm/plant của mẻ | Truy được đúng material/plant; không tự gán SAP code từ tên NM01 |
| **TC03** | Tra PV tại ngày 20/06, lot 1.000 kg | Lấy được version ID thật và validity/lot size, chưa tự suy từ CT-02 |
| **TC04** | PV tham chiếu master recipe | Group/counter/status/usage và reference hợp lệ, có evidence |
| **TC05** | PV tham chiếu BOM | BOM usage/alternative/component validity phù hợp |
| **TC06** | CT-02 valid-from 18/06 và mẻ 20/06 | CT-02 đã có hiệu lực theo ngày mẻ; xác minh selection date thật của SAP |
| **TC07** | Kiểm CT-02 với ngày tham chiếu 17/06 | Chưa qua valid-from của CT-02; không tự chỉ định recipe thay thế không được cấp |
| **TC08** | Giả lập PV lot-size range không chứa 1.000 kg | Phát hiện không phù hợp, không ép chọn khi thiếu phê duyệt |
| **TC09** | Order được tạo trước đổi master | Phát hiện snapshot components/recipe cần review, không tự re-explode |
| **TC10** | Công thức chuẩn 200 kg @50% + 800 kg nước | Hoạt chất 100 kg, tổng 1.000 kg |
| **TC11** | NL-40 nồng độ 40%, mục tiêu 100 kg hoạt chất | Tính nguyên liệu 250 kg và nước 750 kg |
| **TC12** | NL-40 250 kg + nước 750 kg | Tổng bằng bồn tối đa 1.000 kg, không vượt |
| **TC13** | Sai: giữ 200 kg NL-40 @40% | Chỉ 80 kg hoạt chất, thiếu 20 kg dù total mass 1.000 |
| **TC14** | Sai: 250 kg NL-40 + 800 kg nước | Total 1.050 kg, vượt bồn 50 kg |
| **TC15** | Phiếu cân 250.000 g | Quy đổi đúng 250 kg, lưu raw scale UoM/locale |
| **TC16** | Batch NL-39 hết hạn 19/06, dùng ngày 20/06 | Loại khỏi candidate selection, kiểm báo lỗi nếu cố chọn |
| **TC17** | Batch NL-41 chưa được duyệt | Không cấp phát vào mẻ, giữ QM status đúng |
| **TC18** | Batch NL-40 đạt QM, còn hạn đến 30/06 | Là candidate hợp lệ trong case; kiểm tồn 250 kg và rules thật |
| **TC19** | Actual GI NL-40 khác planned 250 kg | Có chứng từ/material doc và giải thích variance, không coi planned là actual |
| **TC20** | ME-20 sản xuất SP-A 600 + SP-B 300 + PP-20 60 + loss 40 | Tổng giải thích **1.000 kg** |
| **TC21** | Không nhận phiếu PP-20 trong bản sao lỗi | Chỉ giải thích 940 kg, thiếu 60 kg và recovery 600.000 đồng |
| **TC22** | Cost mẻ 12.600.000, byproduct recovery 600.000 | Cost pool co-products **12.000.000 đồng** theo giả định |
| **TC23** | Approved allocation A:B = 3:1 | A 9.000.000/600 = 15.000/kg; B 3.000.000/300 = 10.000/kg |
| **TC24** | Nhánh thay weight 2:1 độc lập | A 8.000.000; B 4.000.000; tổng vẫn 12.000.000 |
| **TC25** | A1 400 đạt, A2 200 chờ, B1 300 đạt | Co-products khả dụng **700 kg** trước release |
| **TC26** | A2 được QM giải phóng theo quy trình | Co-products khả dụng tăng lên **900 kg** |
| **TC27** | Sau A2 release, phối 50 kg A1 + 30 kg A2 | A3 80 kg, A1 còn 350, A2 còn 170; giữ 2 lô cha |
| **TC28** | Ghi sai 200 kg SP-A vào A1 thay vì A2 | Phải đảo chứng từ sai rồi post đúng A2; SP-A vẫn tổng 600 kg |
| **TC29** | Hai lần cùng process message/GI reference | Không tạo duplicate actual consumption hoặc GR; kiểm source ID và documents |
| **TC30** | So SAP order master selection với FI/MM/CO docs | Có lineage PV/recipe/BOM → order → batch/GI → GR/QM → cost, không lấy planned làm posted |

### 17.1. Mẫu ghi bằng chứng kiểm thử

~~~text
Test ID / Scenario / Practice ID: nha-may
System / Client / Plant / Timezone: NM01, June 2026, Viet Nam
ME-20 process order number / order type / status:
Material and production quantity / UoM: 1.000 kg
CT-02 business formula effective-from: 18-06-2026
SAP production version ID / validity / lot-size range:
SAP master recipe group/counter / validity / status:
SAP BOM usage/alternative / explosion date / change number:
Order planned component snapshot:
Batch selected / QM status / SLED / potency value:
NL-40 weighed 250.000 g = 250 kg / water 750 kg:
Process instruction/confirmation and material document references:
Tank/resource capacity and actual charge:
SP-A / SP-B / PP-20 / loss quantities:
A1 / A2 / B1 stock status and QM release:
Co-product/by-product treatment and FI/CO references:
Expected vs actual; discrepancy bucket and signed delta:
Approval/version/change evidence; PASS / FAIL / BLOCKED:
~~~

## 18. Bài thực hành tự giải

Tất cả đề dùng ngữ cảnh **nha-may**, nhưng **mỗi nhánh sai lệch là một phép thử độc lập**; không cộng thiếu hụt hoạt chất của một đề vào cost hoặc tồn của đề khác. Chỉ dùng thông tin đã cấp và nêu **cần xác minh** đối với các dữ liệu kỹ thuật SAP chưa biết.

### Đề A – Công thức chuẩn và nguyên liệu thực

Mẻ **ME-20** ngày **20/06/2026** có tổng 1.000 kg, mục tiêu **100 kg hoạt chất**. Chuẩn là **200 kg nguyên liệu 50% + 800 kg nước**. Thực tế chỉ có lô **NL-40 nồng độ 40%**, đã đạt QM và còn hạn đến **30/06**. Bồn tối đa 1.000 kg; phiếu cân ghi **250.000 g** nguyên liệu.

**Yêu cầu:** tính NL-40 (kg), nước (kg), hoạt chất, tổng nạp bồn; giải thích ý nghĩa 250.000 g và các bản ghi SAP cần đối chiếu trước release.

### Đề B – Lô không được phép

Tại ngày 20/06, **NL-39 hết hạn 19/06**, **NL-40 đạt kiểm nghiệm và còn hạn đến 30/06**, **NL-41 chưa được duyệt**. Người dùng nhìn thấy cả ba batch trong màn hình tìm kiếm.

**Yêu cầu:** lô nào hợp lệ theo điều kiện học tập? Cần kiểm gì ngoài ngày hết hạn/chất lượng trước khi GI 250 kg? Có được sửa hạn dùng NL-39 để qua kiểm tra không?

### Đề C – Hiệu lực của CT-02 và production version

Công thức kinh doanh **CT-02 có hiệu lực từ 18/06**; process order dự kiến chạy ngày **20/06/2026** cho **1.000 kg**. Trong ticket, người dùng viết: “PV CT-02 chắc chắn được SAP chọn, alternative BOM B2 chắc chắn có hiệu lực tới hết tháng”.

**Yêu cầu:** chỉ ra những kết luận chưa được dữ liệu chứng minh; lập danh sách ít nhất sáu trường cần đọc từ SAP để kết luận production version/master recipe/BOM đúng.

### Đề D – Một mẻ có hai lỗi tính độc lập

**Nhánh D1:** cân **200 kg NL-40 40%** và **800 kg nước**. **Nhánh D2 độc lập:** cân **250 kg NL-40 40%** nhưng giữ **800 kg nước**.

**Yêu cầu:** với D1 tính chênh hoạt chất; với D2 tính chênh khối lượng và mức vượt bồn; kết luận vì sao không chỉ so một KPI.

### Đề E – Đầu ra và trạng thái chất lượng

ME-20 cho **SP-A 600 kg** (A1 400 kg đạt, A2 200 kg chờ), **SP-B 300 kg** (B1 đạt), **PP-20 60 kg**, hao hụt **40 kg**. Trước khi giải phóng A2, hệ thống báo 900 kg đồng sản phẩm khả dụng.

**Yêu cầu:** đối chiếu mass balance, lượng đồng sản phẩm thực khả dụng trước/sau QM release; giải thích tại sao 900 kg có thể là tổng sản xuất nhưng không phải toàn bộ khả dụng trước release.

### Đề F – Phụ phẩm và kiểm tra chi phí

Mẻ có **12.600.000 đồng** tổng chi phí; PP-20 **60 kg**, giá thu hồi **10.000 đồng/kg**; co-product allocation chuẩn A:B = **3:1** với A 600 kg và B 300 kg. Trong một bản sao, thiếu phiếu nhập PP-20.

**Yêu cầu:** tính cost pool, cost A/B, unit cost, khối lượng chưa giải thích và khoản giá trị thu hồi thiếu; nên xử lý thiếu bằng cách tăng A thêm 60 kg không?

## 19. Đáp án đối chiếu và lý do

| Đề | Kết quả | Lý do |
|---|---|---|
| **A** | **250 kg NL-40**, **750 kg nước**; hoạt chất **250×40%=100 kg**; bồn **1.000 kg** | **250.000 g = 250 kg**; so recipe/BOM/order, phiếu cân, batch/QM, GI và resource |
| **B** | **NL-40** đáp ứng thông tin chất lượng/hạn dùng được cấp; **NL-39/NL-41 bị loại** | Còn kiểm tồn có thể cấp, plant/sloc, shelf-life policy, batch status và quyền; **không sửa hạn dùng giả** |
| **C** | CT-02 **có ngày bắt đầu hiệu lực** 18/06 và ME-20 ở 20/06; **không xác định SAP PV ID hoặc BOM B2** | Cần material, plant, PV ID, validity/lot size, BOM usage/alt/date, recipe group/counter/status và order snapshot |
| **D1** | 200×40%=**80 kg hoạt chất**, thiếu **20 kg**; tổng vẫn 1.000 kg | Mass balance đúng nhưng potency FAIL |
| **D2** | 250+800=**1.050 kg**, vượt **50 kg**; hoạt chất 100 kg | Potency đạt nhưng tank limit FAIL |
| **E – mass** | 600+300+60+40=**1.000 kg** | Mass delta = 0 |
| **E – quality** | Trước A2 release **700 kg** (A1 400 + B1 300); sau release **900 kg** | 200 kg A2 chờ kiểm không khả dụng trước UD/stock posting |
| **F – cost pool** | 60×10.000 = **600.000 đồng** recovery; **12.600.000−600.000=12.000.000 đồng** | PP-20 thiếu làm mất mass 60 kg và thiếu khoản giảm 600.000 đồng |
| **F – phân bổ** | A **9.000.000 đồng / 600 = 15.000 đồng/kg**; B **3.000.000 / 300 = 10.000 đồng/kg** | Phân bổ 3:1 theo giả định, không phải định giá mặc định của SAP |
| **F – xử lý** | **Không tăng SP-A hoặc SP-B** 60 kg | Phải kiểm và ghi đúng by-product PP-20 theo chứng từ hợp lệ |

**Điểm chấm theo chức năng:** Câu trả lời chỉ đúng số nhưng không nói **mã lô, thời điểm hiệu lực, bản ghi SAP hoặc chứng từ cần kiểm** thì chưa đủ để kết luận hệ thống đúng. Ngược lại, nếu dữ kiện SAP thiếu, người học phải ghi **“chưa có bằng chứng về PV/BOM/recipe ID, cần đọc master data thật”**, không bịa mã kỹ thuật.

## 20. Checklist nghiệm thu trước phát hành mẻ

| Câu hỏi | Điều kiện PASS |
|---|---|
| Mẻ thuộc đúng PP-PI? | Có process order/plant/order type và business flow được xác nhận |
| Version sản xuất hợp lệ? | PV thật, đúng material/plant, ngày, lot-size và trạng thái |
| Master recipe hợp lệ? | Đúng group/counter/status, operation/phase, resource và thời gian hiệu lực |
| BOM áp dụng đúng? | Đúng usage/alternative/date, base quantity, component items và allocations |
| CT-02 được kiểm đúng? | Có hiệu lực từ 18/06; ME-20 ngày 20/06 đối chiếu order selection thật |
| Batch NL-40 có được dùng? | 40%, QM đạt, còn hạn tới 30/06 ngày 20/06, tồn/availability và policy đạt |
| Batch NL-39/NL-41 có bị chặn? | Hết hạn hoặc chưa duyệt, không chọn để cấp mẻ |
| Potency đạt? | 250 kg NL-40 × 40% = 100 kg hoạt chất |
| Tank đủ? | 250 + 750 = 1.000 kg không vượt bồn |
| Phiếu cân chính xác? | 250.000 g = 250 kg, đúng UoM/locale và source reference |
| Order planned so với actual? | Đọc component snapshot, confirmation/GI và sai lệch được duyệt |
| Mass balance đạt? | 600 + 300 + 60 + 40 = 1.000 kg, phân biệt loss với GR |
| QM output đạt? | Trước A2 release chỉ 700 kg co-products khả dụng; sau release 900 kg |
| Chi phí và phụ phẩm đúng? | Recovery 600.000; pool 12 triệu; allocation 3:1 theo bài |
| Không trùng tài liệu? | Không GI/GR hoặc confirmation lặp và không ghi sai A1/A2 |
| Audit trail đầy đủ? | PV/recipe/BOM → ME-20 → NL-40/QM → GI/GR → CO/FI có evidence |

## 21. Ghi nhớ cho SAP Functional

- **PP-PI không chỉ là định mức nguyên liệu:** production version chọn tổ hợp nguồn sản xuất; master recipe định nghĩa quy trình/phases; BOM quản lý thành phần; batch/QM xác nhận vật tư thực tế được phép dùng.
- **CT-02 là mã công thức trong ngữ cảnh**, có hiệu lực từ **18/06/2026**; **không tự nhận nó là SAP PV ID hoặc BOM alternative**. Phải đọc đúng quan hệ master data của ME-20.
- Mẻ **ME-20 ngày 20/06** cần **100 kg hoạt chất**, nên với **NL-40 nồng độ 40%** phải cân **250 kg NL-40 + 750 kg nước**, **không vượt bồn 1.000 kg**; **250.000 g = 250 kg**.
- **NL-39 hết hạn 19/06** và **NL-41 chưa được duyệt** không được thay cho NL-40 chỉ vì màn hình vẫn tìm thấy mã batch.
- **Mass balance** là **600 SP-A + 300 SP-B + 60 PP-20 + 40 hao hụt = 1.000 kg**. **Quality availability** ban đầu chỉ **700 kg co-products** vì A2 200 kg chờ kiểm.
- Phụ phẩm **PP-20 trị giá 600.000 đồng** làm giảm cost pool từ **12.600.000** xuống **12.000.000 đồng** trong giả định; allocation **3:1** cho A 9 triệu và B 3 triệu, không tự suy là SAP mặc định.
- **Master data hợp lệ không thay thế actual postings.** Hãy đối chiếu **production version → master recipe/BOM → process order → batch/QM → cân/GI/confirmation → GR/co-/by-products → CO/FI** và lưu chứng cứ có thể tái hiện.
