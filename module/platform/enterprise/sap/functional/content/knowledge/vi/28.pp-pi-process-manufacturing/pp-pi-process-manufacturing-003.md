# Gắn công đoạn và pha với nguồn lực rồi tính nhu cầu theo cỡ mẻ

## 1. Mục tiêu và giới hạn bài học

Trong **SAP PP-PI (Production Planning for Process Industries)**, một **công thức sản xuất (master recipe)** chỉ có ý nghĩa vận hành khi xác định được **công đoạn (operation)**, các **pha (phase)** thực hiện, **nguồn lực (resource)** sử dụng và **lượng nguyên liệu cần thiết theo cỡ mẻ**. Nếu chỉ nhân mọi lượng từ công thức gốc lên mà không kiểm tra **nồng độ hoạt chất, dung tích bồn, hiệu lực công thức, tình trạng lô nguyên liệu và công suất của resource**, lệnh có thể có số lượng trên giấy đúng tỷ lệ nhưng không thể sản xuất hoặc không đạt chất lượng.

Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI** trong **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **master data → process order → cấp phát/confirmation → QM → thành phẩm/đồng sản phẩm/phụ phẩm → CO/FI** để xác định sai lệch. Trọng tâm của bài là **gắn công đoạn/pha với nguồn lực** và **tính nhu cầu nguyên liệu theo cỡ mẻ, hàm lượng thực tế**; các bước chất lượng và giá thành chỉ được dùng để xác minh các kết quả phụ thuộc.

Sau bài học, người học có thể:

1. Phân biệt **master recipe, operation, phase, primary/secondary resource, capacity requirement, production version** và **process order**.
2. Kiểm chứng cấu hình công đoạn/pha dùng đúng resource và công thức tính thời gian theo số lượng; không tính trùng công suất giữa operation và phase.
3. Tính lượng nguyên liệu từ **base quantity**, cỡ mẻ đích, nồng độ và đơn vị đo; kiểm tra mass balance cùng **giới hạn bồn**.
4. Chọn đúng **phiên bản công thức và lô nguyên liệu hợp lệ** theo ngày sản xuất, tình trạng QM và hạn sử dụng.
5. Đối chiếu các quantity từ **recipe/BOM, process order, phiếu cân, goods issue, yield/co-products/by-product, loss** và chứng từ liên phân hệ.
6. Thiết kế ca kiểm thử **đúng và sai (positive/negative UAT)**, phân tích nguyên nhân khi một pha không được gắn tài nguyên hoặc số nguyên liệu sau hiệu chỉnh sai.

### Ngữ cảnh thực hành và nguyên tắc sử dụng

Sử dụng **PRACTICE_CONTEXT_ID = nha-may**, bộ tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**. Chỉ lấy dữ liệu liên quan **“Mẻ phối trộn ME-20”** từ nội dung **sau YAML front matter**. Dữ liệu giả lập tại **nhà máy NM01, tháng 06/2026, giờ Việt Nam**, bỏ qua thuế, mọi mã là định danh thực hành. Các nhánh lắp ráp, sản xuất theo đơn, lập lịch hữu hạn và bảo trì trong cùng hồ sơ là **những nhánh độc lập**: không cộng nguyên liệu hay chi phí của chúng vào mẻ ME-20.

**Cảnh báo về phạm vi dữ kiện:** Hồ sơ có **cỡ mẻ, công thức, giới hạn bồn, lô và kết quả sản xuất**, nhưng **không cung cấp ID resource của từng pha, thời gian pha, setup/cleaning times, shift calendar, công suất theo giờ hoặc danh mục pha thực tế trong SAP**. Bài sẽ xây dựng **mẫu cấu hình operation–phase–resource** có ghi rõ *minh họa*, và chỉ khẳng định phép tính số lượng từ những dữ kiện đã có. Không biến ví dụ cấu hình thành số liệu chính thức của ME-20.

## 2. Operation, phase và resource trong PP-PI

### 2.1. Các đối tượng và chức năng

| Đối tượng | Vai trò | Ví dụ trong bối cảnh ME-20 | Điều cần kiểm |
| --- | --- | --- | --- |
| **Master recipe** | Quy định cách sản xuất theo mẻ, cấu trúc operations/phases, resource, control keys, công thức thời gian | **CT-02** có hiệu lực từ **18/06/2026** | Recipe được chọn theo ngày, trạng thái và production version |
| **Operation** | Bước xử lý chính; bao gồm một hoặc nhiều phases | Định lượng, phối trộn, xả sản phẩm (mô hình minh họa) | Trình tự, resource, thời gian và logic xác nhận |
| **Phase** | Hoạt động chi tiết thuộc operation, có thể là đơn vị xác nhận/process instruction | Cân, nạp, khuấy, xả (các tên pha minh họa) | Phase parent, control key, status, dependency và confirmation |
| **Resource** | Thiết bị/nhân lực/công suất được dùng thực hiện operation/phase | **Bồn phối trộn giới hạn 1.000 kg**; không có ID resource cụ thể trong hồ sơ | Khả năng chứa mẻ, ca, downtime, khả năng chạy song song |
| **Primary/secondary resource** | Resource chính và các nguồn lực bổ trợ theo cấu hình recipe | Bồn chính, cân/phối liệu nếu có (minh họa) | Không đặt hai công đoạn trùng giờ trên nguồn lực hữu hạn |
| **Process order** | Lệnh thực hiện recipe theo ngày/lượng/lot và tạo phát sinh | **ME-20**, ngày **20/06/2026** | Dữ liệu recipe được sao chép/định hướng vào lệnh đúng phiên bản |
| **Material/BOM components** | Nguyên liệu được lập nhu cầu và cấp vào order | NL-40 và nước | Base quantity, nồng độ, UoM, batch determination và posting |
| **PI sheet / process instruction / process message** | Truyền, nhận thông tin thực hiện và xác nhận theo thiết kế | Phiếu cân **250.000 g**, đối chiếu actual **250 kg** | Không ghi confirmation hoặc GI hai lần vì interface gửi lặp |
| **Capacity requirement** | Yêu cầu thời lượng/công suất theo resource và quantity | Chỉ tính được khi recipe có công thức thời gian | Fixed time, variable time, lot size, setup/cleanup và calendar |

Tùy cấu hình SAP PP-PI, **primary resource** thường gắn ở cấp operation và các phases thể hiện bước vận hành cùng resource hoặc các resource phù hợp; nơi khai báo resource cho từng activity/phase và cách tạo capacity requirements phụ thuộc master recipe, control key và bản SAP. **Không coi mọi phase đều tự động được cấp resource riêng**, và cũng không coi operation có resource là đủ để mọi phase được xác nhận/scheduled đúng.

### 2.2. Cấu trúc phân rã để người học hình dung

~~~mermaid
flowchart TD
    PV["Production version: chọn BOM + recipe hiệu lực"] --> R["Master recipe CT-02"]
    R --> O10["Operation minh họa: Chuẩn bị phối liệu"]
    R --> O20["Operation minh họa: Phối trộn"]
    R --> O30["Operation minh họa: Xả và phân loại đầu ra"]
    O10 --> P11["Phase minh họa: Cân NL-40 và nước"]
    O10 --> P12["Phase minh họa: Nạp nguyên liệu"]
    O20 --> P21["Phase minh họa: Khuấy/phối trộn"]
    O30 --> P31["Phase minh họa: Xả và ghi nhận sản lượng"]
    P11 -.-> C["Resource cân/định lượng nếu đã cấu hình"]
    P12 -.-> T["Resource bồn phối trộn, giới hạn 1.000 kg"]
    P21 -.-> T
    P31 -.-> T
    R --> PO["Process order ME-20, 20/06/2026"]
~~~

Sơ đồ trên là **ví dụ cấu trúc kiểm tra**, không phải bản trích trực tiếp operation/phase IDs của CT-02. Thực tế doanh nghiệp có thể gộp một số pha, thêm các pha CIP, kiểm tra chất lượng hoặc phân bổ tài nguyên khác. Bồn có thể được dùng nối tiếp ở nhiều pha; **không cộng 1.000 kg cho mỗi pha** như thể có nhiều bồn riêng.

### 2.3. Phân biệt liên kết kỹ thuật với quan hệ thời gian

Mọi phase phải có **operation cha** hợp lệ, và các operation/phases cần quan hệ **sequence/dependency** nhất quán: pha cân/nạp trước khi hoàn tất phối trộn, rồi mới ghi nhận xả nếu đúng công nghệ. Nhưng **liên kết cha–con không tự bảo đảm thời gian**:

- **Operation/phase assignment:** xác định bước công nghệ thuộc phần nào của recipe.
- **Resource assignment:** xác định tài nguyên cần chiếm dụng để làm bước đó.
- **Precedence/relationship:** xác định bước nào cần xong trước bước khác, có cho overlap hay không.
- **Capacity requirement:** xác định cần bao nhiêu thời gian và đơn vị công suất.
- **Scheduling calendar:** xác định resource sẵn sàng lúc nào và có downtime nào.

Một operation có nhiều phases chạy **tuần tự trên cùng một bồn** phải được lập lịch sao cho capacity không bị nhân đôi hoặc chồng lấn không hợp lệ. Trái lại, nếu có cân ngoài bồn được cấp resource riêng và cho phép chạy song song một phần, phải có bằng chứng công nghệ và capacity cho phép; không tự cho overlap chỉ để rút lịch.

## 3. Dữ liệu bắt buộc của mẻ ME-20

### 3.1. Bảng nguồn duy nhất cho phép tính

| Thuộc tính | Giá trị | Cách dùng |
| --- | --- | --- |
| Nhà máy/mẻ/ngày | **NM01 / ME-20 / 20/06/2026** | Chọn master data và kỳ thực hiện |
| Master recipe | **CT-02**, hiệu lực từ **18/06/2026** | Kiểm validity, status, production version |
| Cỡ mẻ mục tiêu | **1.000 kg** | Tổng khối lượng phối liệu |
| Giới hạn bồn | **1.000 kg** | Mẻ gốc vừa đầy bồn theo giới hạn khối lượng |
| Công thức chuẩn 1.000 kg | **200 kg nguyên liệu 50% + 800 kg nước** | Nguồn tỷ lệ gốc |
| Hoạt chất cần giữ | **100 kg** | 200 × 50% = 100 kg |
| Nguyên liệu thực tế | Lô **NL-40**, nồng độ **40%** | Phải điều chỉnh lượng theo potency |
| NL-40 | Đã đạt kiểm nghiệm, còn hạn đến **30/06/2026** | Được xem xét sử dụng ngày 20/06 |
| NL-39 | Hết hạn **19/06/2026** | **Không sử dụng** cho mẻ ngày 20/06 |
| NL-41 | Chưa được duyệt | **Không sử dụng** trước QM release |
| Phiếu cân | **250.000 g nguyên liệu** | Tương đương **250 kg**; đối chiếu UoM |
| Đầu ra sản xuất | SP-A **600 kg**; SP-B **300 kg**; PP-20 **60 kg**; hao hụt **40 kg** | Kiểm mass balance theo actual output |
| Trạng thái SP-A | A1 đạt **400 kg**; A2 chờ kiểm **200 kg** | Phân biệt produced quantity và unrestricted stock |
| Trạng thái SP-B | B1 đạt **300 kg** | Đã đạt kiểm |

### 3.2. Phân biệt “mẻ”, “lệnh”, “lô” và “phiếu cân”

- **ME-20**: định danh mẻ/lệnh process trong dữ kiện thực hành; không tự coi là batch number của vật tư SP-A hay NL-40.
- **CT-02**: công thức/recipe phải chọn theo **ngày hiệu lực**, không phải một lô nguyên liệu.
- **NL-40**: **lô nguyên liệu** có thuộc tính nồng độ 40% và trạng thái QM.
- **250.000 g**: lượng **trên phiếu cân** sau hiệu chỉnh; đó là **250 kg**, không phải 250.000 kg.
- **A1, A2, B1**: **lô đầu ra**; chỉ A1 và B1 được phép coi là đạt trong dữ kiện trước khi QM giải phóng A2.
- **PP-20**: **phụ phẩm** 60 kg, không phải lượng tiêu hao bổ sung; **hao hụt 40 kg** không đưa vào tồn kho.

Không lấy khối lượng SP-A/SP-B đầu ra làm cỡ mẻ “đầu vào” khác 1.000 kg. Dữ kiện mô tả **1.000 kg phối liệu đầu vào**, sau quá trình có các luồng đầu ra và hao hụt riêng.

## 4. Tính nhu cầu nguyên liệu theo cỡ mẻ và nồng độ

### 4.1. Nhân tỷ lệ theo cỡ mẻ: trường hợp chưa đổi nồng độ

Với một master recipe có **base quantity Q₀ = 1.000 kg**, lượng nguyên liệu chuẩn:

~~~text
M_50%(Q) = 200 kg × Q / 1.000 kg
Water_standard(Q) = 800 kg × Q / 1.000 kg
Target_active(Q) = 100 kg × Q / 1.000 kg
~~~

Ví dụ nếu **chỉ minh họa cách scale trên bản sao** với mẻ 500 kg, cùng nguyên liệu **50%** thì nhu cầu chuẩn là **100 kg nguyên liệu 50% + 400 kg nước**, tạo **50 kg hoạt chất**. Đây **không phải kết quả cân thực tế của ME-20**, mà là ví dụ để kiểm thử quy tắc scaling.

**Chú ý:** Trong PP-PI, công thức nguyên liệu có thể phụ thuộc **base quantity, alternative BOM, recipe formula, variable lot-size ranges, yield/scrap allowances và quy tắc batch-specific potency adjustment**. Công thức tuyến tính ở đây chỉ áp dụng khi không có hao hụt đầu vào bổ sung, shrinkage hoặc ràng buộc phi tuyến khác đã được định nghĩa. Master recipe không tự suy được nồng độ thực tế nếu lô chưa có dữ liệu QM/assay hợp lệ.

### 4.2. Hiệu chỉnh potency từ 50% sang 40%

Mục tiêu bài là **giữ 100 kg hoạt chất trong mẻ 1.000 kg**. Lô NL-40 chỉ chứa **40% hoạt chất theo khối lượng**. Tính lượng phải cân:

~~~text
Hoạt chất cần có = 200 kg × 0,50 = 100 kg
Khối lượng NL-40 thực tế = 100 kg / 0,40 = 250 kg
Khối lượng nước giữ tổng mẻ = 1.000 kg - 250 kg = 750 kg
Kiểm tra hoạt chất = 250 kg × 0,40 = 100 kg
Kiểm tra tổng phối liệu = 250 kg + 750 kg = 1.000 kg
~~~

| Chỉ tiêu | Công thức chuẩn 50% | Hiệu chỉnh cho NL-40 40% | Thay đổi |
| --- | ---: | ---: | ---: |
| Nguyên liệu chứa hoạt chất | **200 kg** | **250 kg** | **+50 kg** |
| Nước | **800 kg** | **750 kg** | **−50 kg** |
| Tổng mẻ | **1.000 kg** | **1.000 kg** | **0 kg** |
| Hoạt chất mục tiêu | **100 kg** | **100 kg** | **0 kg** |
| Mức nạp so với giới hạn bồn 1.000 kg | **100%** | **100%** | Không quá giới hạn |

**Sai lầm phải tránh:** Tự cộng thêm 50 kg NL-40 vào 200 kg chuẩn **mà không giảm nước** khiến tổng là **1.050 kg**, vượt giới hạn bồn 1.000 kg. Ngược lại, chỉ scale 200 kg theo potency mà quên 100 kg hoạt chất mục tiêu có thể làm lệch nồng độ thành phẩm. Cần kiểm tra cả **bảo toàn hoạt chất** và **tổng khối lượng**.

### 4.3. Kiểm đơn vị đo và số làm tròn

Phiếu cân của tình huống ghi **250.000 g**, phải tương đương:

~~~text
250.000 g / 1.000 (g/kg) = 250 kg
250 kg × 1.000 (g/kg) = 250.000 g
~~~

Không nhân 250.000 g thành 250.000 kg; cũng không đọc dấu chấm trong **250.000 g** theo nghĩa số thập phân của tiếng Anh. Trước khi phát hành mẻ, kiểm tra **base UoM, alternate UoM, conversion factor, decimal places/rounding rule** và dung sai cân được phê duyệt. Nếu conversion trong material master không phù hợp, **dừng xác nhận** chứ không nhập số thủ công để che lỗi.

### 4.4. Công thức tổng quát khi cỡ mẻ và nồng độ đều thay đổi

Với giả định **không mất hoạt chất trước khi phối trộn**, nước là phần cân bù khối lượng, và tỷ lệ hoạt chất mục tiêu vẫn là **10% khối lượng mẻ**:

~~~text
Q = cỡ mẻ mong muốn (kg)
c = phần nồng độ hoạt chất của lô nguyên liệu (0 < c <= 1)
Target active = 0,10 × Q (kg)
Active ingredient material = (0,10 × Q) / c (kg)
Water = Q - Active ingredient material (kg)
Feasibility: Water >= 0, Q <= 1.000 kg cho một lần nạp bồn theo bài
~~~

Chẳng hạn một **bản sao thử nghiệm 500 kg** dùng chính nồng độ **40%** sẽ cần **125 kg NL-40 + 375 kg nước**, cho **50 kg hoạt chất**. Không cộng lần cân mẫu này vào **ME-20 1.000 kg**.

Đặc biệt, **Q = 1.200 kg** không được đưa vào một lần chạy của **bồn tối đa 1.000 kg**. Phải **tách thành các mẻ đủ điều kiện** (và có thể thêm setup/cleaning, ca và resource khác theo phê duyệt), hoặc chọn bồn thay thế đã kiểm chứng. **Lý thuyết chia 1.000 + 200 kg** chỉ là phân bổ khối lượng, chưa xác nhận bồn có **minimum fill level**, mức khuấy tối thiểu, độ ổn định recipe hoặc khối lượng đầu ra tương ứng.

## 5. Thiết kế và kiểm chứng công đoạn–pha–nguồn lực

### 5.1. Mẫu bảng assignment để cấu hình CT-02

Để kiểm tra cách cấu hình, giả sử nhóm Functional muốn chia quy trình thành **ba operation và bốn pha**. Các mã **0100/0110/0120/0200/0210/0300/0310**, tên công đoạn và resource mô tả ở bảng dưới **chỉ là khung đề xuất kiểm thử**: **hồ sơ nha-may không cung cấp chúng**; khi thực hành phải thay bằng **IDs và cấu hình thực của CT-02**.

| Operation minh họa | Phase con minh họa | Loại nguồn lực cần kiểm | Quantity/điều kiện đầu vào | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| **0100 – Chuẩn bị phối liệu** | **0110 – Cân NL-40** | Resource cân/định lượng, nếu có | **250 kg** từ lô NL-40 đã được QM cho phép | Cân đúng, UoM đúng, hồ sơ lô/assay có tham chiếu |
| **0100 – Chuẩn bị phối liệu** | **0120 – Cân nước** | Nguồn cấp/cân nước nếu được khai báo | **750 kg** | Tổng cân đúng 1.000 kg |
| **0200 – Phối trộn** | **0210 – Nạp và khuấy** | **Bồn phối trộn tối đa 1.000 kg** | 250 kg NL-40 + 750 kg nước; kiểm nguyên liệu đã đủ | Ghi xác nhận pha và các thông số công nghệ được phê duyệt |
| **0300 – Xả/phân loại** | **0310 – Ghi nhận đầu ra** | Resource xả/đóng gói tùy routing thực | SP-A, SP-B, PP-20 và hao hụt theo chứng từ sản xuất | Output và QM/GR khớp lệnh |

**Những điều chưa được biết từ đề:** thời lượng pha, năng lực cân theo giờ, thời gian nạp/khuấy/xả, setup/cleaning, cấu hình phase control key, resource ID thật, ngày bắt đầu/hoàn tất từng pha. Do đó **không thể tính chính xác lịch thời gian** của ME-20 từ riêng bảng này. Mọi kết luận về *bao lâu*, *khi nào hoàn thành* hoặc *có thể chạy song song* phải dựa trên recipe/resource thực tế, không suy từ cỡ mẻ 1.000 kg.

### 5.2. Liên kết nào phải đúng trong SAP?

Với một master recipe PP-PI, kiểm tra theo thứ tự:

1. **Recipe header:** material sản phẩm/quy trình, plant, group/counter, status, lot-size interval, validity và ngày hiệu lực; **CT-02 áp dụng từ 18/06/2026**.
2. **Operation structure:** mỗi operation có control key, resource được cấu hình, sequence và quan hệ với các operation khác.
3. **Phase structure:** từng phase thuộc operation cha đúng; có action/confirmation behavior, process instruction hoặc PP-PI control key theo thiết kế. **Không tự gán phase con sang một operation khác chỉ để lấy resource**.
4. **Resource assignment:** resource phù hợp công nghệ (bồn, cân, đóng gói) và năng lực; primary/secondary resource hoặc capacity categories nếu có, **tránh ghi nhận trùng nhu cầu**.
5. **Standard values và scheduling formulas:** cần biết quantity basis, fixed setup, processing time, cleanup, công thức xác định duration và unit conversion; check record của cả operation lẫn phase.
6. **Component allocation:** nguyên liệu phải có quy tắc xuất/định lượng về đúng phase/operation theo thiết kế; allocation sai có thể gây staging/withdrawal sai thời điểm.
7. **Production version:** link đúng **BOM + master recipe**, lot-size range và validity; một recipe còn hiệu lực không có nghĩa order luôn chọn được nếu production version bị khóa hoặc không hỗ trợ cỡ mẻ.
8. **Order copy/selection:** khi tạo **ME-20**, kiểm các resource, phases, components và quantities được **exploded/copied** vào process order đúng thời điểm.

Trên nhiều hệ thống SAP, người dùng có thể xem/duy trì master recipe qua nhóm transaction **C201/C202/C203** hoặc ứng dụng tương đương; resource master và process order có nhóm giao dịch/app riêng (ví dụ **COR1/COR2/COR3** nếu hỗ trợ). Tên đường dẫn, quyền và cơ chế tính capacity cần xác minh theo release/cấu hình. **Không coi mã transaction là bằng chứng dữ liệu đúng**; kiểm document/line thực tế sau khi lưu.

### 5.3. Các ràng buộc resource cần kiểm trước khi tính thời gian

| Kiểm tra | Vì sao quan trọng | Đối chiếu ca ME-20 |
| --- | --- | --- |
| **Batch capacity** | Giới hạn khối lượng nạp vào một bồn/lần | Bồn **1.000 kg**, mẻ đã hiệu chỉnh **1.000 kg** |
| **Minimum fill / working volume** nếu có | Mẻ nhỏ hơn mức tối thiểu có thể không khuấy được | Không có dữ kiện; cần đọc resource/process engineering |
| **Finite capacity và parallelism** | Nhiều lệnh/pha có được chạy cùng lúc không? | Không tự mượn lịch MX-01 của nhánh PP/DS khác |
| **Setup/changeover/cleaning** | Có thể dùng resource ngoài processing time | Đề không cho số phút; phải kiểm master thực |
| **Operation/phase overlap** | Cân ngoài bồn có thể tách khỏi pha khuấy nếu thiết kế cho phép | Không tự cho chạy song song nếu thiếu resource/time evidence |
| **Lot-size interval** | Recipe chỉ đúng trong khoảng cỡ mẻ được phê duyệt | 1.000 kg cần nằm trong range CT-02/production version |
| **Resource qualification** | Bồn/phụ trợ có phù hợp sản phẩm hoặc vệ sinh không? | Kiểm GMP/QA nếu quy trình có yêu cầu; chưa có data chứng minh |
| **Calendar/downtime** | Resource có thời gian vận hành thực tế | Không có lịch ca cho ME-20; không dùng dữ kiện MX-01 làm lịch bồn |

**Dung tích bồn 1.000 kg là ràng buộc khối lượng theo đề**, khác với **capacity requirement tính bằng giờ của resource**. Một mẻ vừa bồn **không có nghĩa** hoạt động không quá tải thời gian; và bồn có đủ giờ trống **không có nghĩa** được nạp 1.050 kg.

### 5.4. Phân biệt định mức vật tư với định mức công suất

| Loại định mức | Công thức khái quát | Cần nguồn dữ liệu |
| --- | --- | --- |
| **Material requirement** | Số lượng component theo base quantity, potency, scrap và UoM | BOM/recipe, batch assay, planned output quantity |
| **Fixed setup time** | Thời lượng không đổi theo Q trong phạm vi được cấu hình | Resource/recipe standard values |
| **Variable processing time** | Phụ thuộc Q, base lot hoặc công thức tốc độ sản xuất | Formula key, base quantity, machine rate |
| **Cleaning/teardown** | Có thể cố định hoặc phụ thuộc sản phẩm, số mẻ, sequence | Setup matrix/recipe và policy |
| **Resource load** | Số phút/giờ resource bị chiếm trong calendar và capacity mode | Scheduling formula, resource availability |

Nếu operation đã đại diện tổng capacity requirement của phase, **không cộng thêm lần nữa** khi roll up báo cáo theo cả operation và phase. Ngược lại, nếu một operation chỉ làm parent summary mà capacity nằm ở các phases, đừng bỏ thiếu phase khi tính tải máy.

## 6. Ví dụ tính thời lượng theo cỡ mẻ — chỉ để minh họa kỹ thuật

Hồ sơ **không cho duration** nên phần này là **ví dụ giả định độc lập** để hiểu công thức resource. Không ghi các giá trị thời gian giả định sau vào lệnh thực ME-20.

Giả sử một pha phối trộn trên bồn có:

- **Fixed setup = 30 phút** cho mỗi mẻ.
- **Variable mixing time tại base quantity 1.000 kg = 120 phút**.
- Không có thời gian cleanup trong công thức ví dụ (không có nghĩa thực tế không cần cleanup).
- Một bồn chỉ xử lý **một mẻ tại một thời điểm**, không có overlap.

Khi hệ thống được cấu hình theo **tuyến tính theo cỡ mẻ**, thời lượng tính minh họa:

~~~text
T(Q) = T_setup_fixed + T_run_at_base × Q / Q_base
     = 30 + 120 × Q / 1.000       (phút)

Nếu Q = 500 kg:  T = 30 + 60  = 90 phút/mẻ
Nếu Q = 1.000 kg: T = 30 + 120 = 150 phút/mẻ
Nếu sản xuất 2 mẻ riêng, mỗi mẻ 500 kg:
    T_total = (30 + 60) × 2 = 180 phút, chưa kể cleanup/changeover bổ sung
~~~

| Kịch bản giả định | Số mẻ | Cỡ mỗi mẻ | Thời gian theo công thức minh họa |
| --- | ---: | ---: | ---: |
| Mẻ 500 kg | 1 | 500 kg | **90 phút** |
| Mẻ 1.000 kg | 1 | 1.000 kg | **150 phút** |
| Hai mẻ 500 kg | 2 | 500 kg + 500 kg | **180 phút** |
| Một mẻ 1.200 kg trên bồn này | 1 | 1.200 kg | **Không được phép vì vượt giới hạn 1.000 kg**, dù công thức thời gian tính ra giá trị |

Ví dụ chứng minh **chia mẻ có thể làm tăng tổng setup time**, khác hoàn toàn phép chia nguyên liệu. Nếu doanh nghiệp quy định minimum fill, một mẻ 200 kg cũng có thể không được phê duyệt dù **200 ≤ 1.000**. Trong SAP, thời gian thực có thể dùng **một standard value key hoặc scheduling formula khác**, không nhất thiết tuyến tính và không nhất thiết lấy toàn bộ setup theo mỗi lần như ví dụ.

### 6.1. Số liệu nào người học phải đọc, không đoán?

Từ master recipe/resource process order thật cần thu thập: **base quantity**, phase standard values, setup/process/teardown time, formula selection, unit, capacity category, calendar, start–finish scheduling, resource capacity requirements, lot-size min/max và phase overlaps. Nếu thiếu một trường quan trọng, đánh dấu **BLOCKED FOR TIME-CAPACITY CALCULATION** nhưng **không dừng** phép kiểm material requirement **250 kg + 750 kg** đã đủ dữ kiện.

### 6.2. Bài kiểm nhanh kết hợp vật tư và máy

Giả sử bản sao kiểm thử dùng cỡ mẻ **500 kg**, vẫn lô NL-40 nồng độ 40% và target hoạt chất 10%, khi đó:

- Nhu cầu nguyên liệu **125 kg NL-40 + 375 kg nước** (theo dữ kiện hóa học).
- Nếu dùng **công thức thời gian minh họa** bên trên: **90 phút** (theo giả định kỹ thuật).
- Bồn **1.000 kg** không bị vượt, nhưng còn phải kiểm **minimum fill**, lịch máy và các điều kiện khác.

Đây là **ba phép kiểm khác nhau**: vật tư, capacity theo khối lượng, capacity theo thời gian. Không suy **90 phút là duration thực của ME-20** và không ghi số lượng 500 kg vào lệnh ME-20 vốn có cỡ mẻ 1.000 kg.

## 7. Recipe CT-02, lô nguyên liệu và quyền phát hành

### 7.1. Chọn recipe theo ngày thực hiện

**ME-20 thực hiện ngày 20/06/2026**, còn **CT-02 hiệu lực từ 18/06/2026**. Do đó CT-02 **đáp ứng điều kiện ngày bắt đầu hiệu lực** theo bộ tình huống. Tuy nhiên khi cấu hình thực, còn cần xác nhận:

- Recipe status đã **released/usable** theo policy, không bị khóa hoặc bị supersede trong context.
- **Validity end date** nếu có phải bao trùm 20/06/2026; đề không nêu một ngày kết thúc.
- **Lot-size range** hỗ trợ 1.000 kg; đúng material, plant, alternative BOM và production version.
- Các operation/phase/control keys/resource đang được cho phép lập order.
- **Định mức 50%** được hiệu chỉnh bằng **potency của NL-40** theo cơ chế được duyệt; không mặc định SAP tự đổi 200 thành 250 nếu batch determination không cung cấp assay.

Nếu production version không hợp lệ với 1.000 kg, **không thể kết luận đủ điều kiện tạo order** chỉ dựa trên ngày CT-02; cần chỉnh cấu hình/phiên bản dưới quyền thay đổi được phê duyệt.

### 7.2. Quy tắc chọn lô trên ngày 20/06

| Lô nguyên liệu | Trạng thái trong đề | Kết luận |
| --- | --- | --- |
| **NL-39** | Hết hạn **19/06/2026** | **Loại**, vì ngày sản xuất 20/06 đã quá hạn |
| **NL-40** | **40% hoạt chất**, đạt kiểm nghiệm, hết hạn **30/06/2026** | **Được chọn** cho cân 250 kg nếu tồn khả dụng đủ và điều kiện khác hợp lệ |
| **NL-41** | **Chưa được duyệt** | **Không chọn** trước quyết định QM release |

Việc chọn đúng NL-40 **không chứng minh tồn khả dụng >=250 kg**, bởi hồ sơ chỉ cho **nồng độ, hạn và trạng thái** chứ **không có số lượng tồn kho**. Trước khi post goods issue, cần kiểm **batch stock, unrestricted/quality/blocked stock, batch status và reservations** trên hệ thống test. Nếu tồn không đủ, không tự bù NL-39 hết hạn hoặc NL-41 đang chờ duyệt.

### 7.3. Cơ chế hiệu chỉnh potency

Khi material/batch có kết quả kiểm nghiệm nồng độ, doanh nghiệp có thể thiết kế việc xử lý **batch-specific unit of measure, active ingredient management, batch-specific material quantity calculation hoặc công thức/PI instruction** theo tính năng đã triển khai. Mục tiêu nghiệp vụ bất biến của bài là:

~~~text
Target potency mass = 100 kg
Selected batch = NL-40, assay 40%
Planned physical withdrawal = 250 kg NL-40
Water to fill gross recipe quantity = 750 kg
Total planned charge = 1.000 kg, within tank limit
~~~

Điều quan trọng không phải màn hình nào dùng để nhập 40%, mà là **tính nhất quán giữa batch characteristic/assay đã duyệt, order component quantity, phiếu cân, material GI và actual batch record**. Nếu nhân viên nhập nhầm **200 kg NL-40 + 800 kg nước**, tổng mẻ vẫn 1.000 kg nhưng **hoạt chất chỉ 80 kg**, thấp hơn mục tiêu **20 kg**. Tình huống này là **sai chất lượng/nồng độ**, không được chấp nhận chỉ vì mass balance tổng đúng.

### 7.4. Chặn thay đổi recipe và chứng từ khi đang sản xuất

Sau khi process order được tạo và phát hành, việc chỉnh master recipe hoặc thay lô phải chịu **change control**, vì một số thay đổi master **không tự cập nhật** các operation/phase/component đã copied vào order. Nếu đã cân/nạp thực tế, việc đổi quantity phải giữ **audit trail: planned vs actual, người chỉnh, thời gian, reason, phase, batch, PI sheet/process message**. Không làm mất traceability bằng cách sửa lịch sử cho trùng kết quả mong muốn.

## 8. Quy trình thực hành PP-PI từ master recipe đến xác nhận mẻ

### Bước 1 — Khóa dữ liệu đầu vào của bài thực hành

Chọn **NM01**, mẻ **ME-20**, ngày **20/06/2026**, recipe **CT-02 hiệu lực từ 18/06/2026**, lượng mục tiêu **1.000 kg**, nồng độ target **10% hoạt chất theo khối lượng mẻ** và lô **NL-40/40%** đã đạt kiểm nghiệm. Ghi **input source, item/component, base quantity, alternate UoM, công thức và người duyệt** vào hồ sơ. Không dùng số tồn hoặc ngày từ các nhánh khác của nha-may.

### Bước 2 — Xác minh recipe operations/phases/resource

Mở **master recipe CT-02** ở công cụ phù hợp. Ghi **operation ID, phase ID, parent operation, primary/secondary resource, control key, standard values, formulas, sequence và component allocation**. Dùng bảng sau làm phiếu kiểm:

| Đối tượng cần đọc | Kết quả phải xác minh | Ghi chú trong ca |
| --- | --- | --- |
| Recipe/version | CT-02 hiệu lực cho ngày 20/06 và mẻ 1.000 kg | Ngày bắt đầu đã biết; status/range cần đọc thật |
| Operation ↔ phase | Mỗi pha đúng operation cha, không orphan | ID pha không có trong hồ sơ |
| Phase ↔ resource | Resource phù hợp công nghệ và phase sử dụng thực tế | Bồn có giới hạn **1.000 kg**; resource ID cần đọc thật |
| Capacity formulas | Có setup/run/cleanup hoặc standard values theo thiết kế | **Không có duration trong hồ sơ** |
| Component allocation | NL-40 và nước gắn đúng bước cân/nạp | Phải đối chiếu 250/750 |
| Co-/by-product posting | Output rules và batch controls hỗ trợ SP-A, SP-B, PP-20 | Phân biệt sản phẩm và hao hụt |
| Process instruction/PI sheet | Có hướng dẫn kiểm batch, potency và actual weighing | Đối chiếu 250.000 g |

### Bước 3 — Lập kế hoạch nguyên liệu và xác nhận cỡ mẻ

Từ base recipe 1.000 kg, xác định **target active = 100 kg** rồi dùng nồng độ lô **40%** để tính **250 kg NL-40 + 750 kg nước**. Kiểm **bồn không quá 1.000 kg**. Nếu mô hình tính quantity trong SAP chưa hỗ trợ potency adjustment tự động, cần **phương pháp điều chỉnh approved** ở order/process instructions, không tự sửa master recipe chuẩn từ 50% thành 40% cho mọi lô.

### Bước 4 — Kiểm nguyên liệu trước khi phát hành process order

Kiểm ngày **20/06** với lot status/hạn dùng: **NL-39 loại** vì hết hạn 19/06; **NL-41 loại** vì chưa phê duyệt; **NL-40 đủ điều kiện về chất lượng và hạn**. Kiểm tồn available **250 kg** riêng; nếu thiếu tồn, đặt trạng thái không đủ vật tư và trình phương án hợp lệ, không đổi sang lô không đủ điều kiện. Ghi rõ chứng cứ **QM usage decision, batch characteristics, expiry và stock segment**.

### Bước 5 — Tạo, kiểm và phát hành ME-20

Tạo process order ME-20 hoặc kiểm dữ liệu lệnh đã tạo trong môi trường thực hành. Xác minh **recipe operations/phases/resources**, order quantity, component requirements và **reservation/batch assignment**. Kiểm process order operation/phase duration và capacity theo công thức thực tế trước khi release, thay vì tự gán duration giả định ở mục 6. Lưu trạng thái lệnh **trước–sau release** cùng lịch trình/resource assignment.

### Bước 6 — Cân và ghi nhận thực hiện đúng pha

Trước pha nạp, cân **250.000 g NL-40** theo phiếu và **750 kg nước** theo tiêu chuẩn bài. Phần đối chiếu:

~~~text
Planned component (after approved assay adjustment): NL-40 = 250 kg
Actual weighing sheet: 250.000 g = 250 kg
Difference: 0 kg
Water planned: 750 kg
Total physical charge: 1.000 kg
Active mass: 250 × 40% = 100 kg
~~~

Quy trình thực có thể sử dụng **PI sheet, shop-floor/mobile weighing, process messages, confirmation hoặc tích hợp MES**; không coi phiếu cân tự nó là chứng từ **goods issue** nếu hệ thống chưa post. Cần so **weighing record → component GI → order actual consumption** theo reference. Nếu một xác nhận từ MES được gửi lặp, kiểm **message ID/transaction reference** để tránh ghi **250 kg GI hai lần**.

### Bước 7 — Thực thi operation/phases theo resource đã duyệt

Xác nhận **phase cân hoàn tất trước khi nạp** nếu công nghệ yêu cầu; pha phối trộn cần resource bồn phù hợp và không chồng lấn trái phép. Đối chiếu:

- **Planned start/end** với **actual start/end** khi có dữ liệu; nếu không có timestamp, đánh dấu *not provided* chứ không bịa giờ.
- Resource **được gán ở recipe** và **được sử dụng/ghi nhận tại order** có đúng cùng đối tượng không.
- **Consumed resource capacity** có dùng đúng formula theo Q; fixed setup không bị chia tỷ lệ như variable processing nếu cấu hình không cho.
- Process parameters, sample/QM checks, confirmation yield/scrap và batch traceability liên kết đúng phase.

### Bước 8 — Ghi nhận kết quả mẻ và đối chiếu QM

Dữ kiện ME-20 cho phép kiểm **sản lượng thực tế** sau quá trình:

| Luồng đầu ra | Khối lượng (kg) | Trạng thái |
| --- | ---: | --- |
| **SP-A**, lô A1 | **400** | Đạt |
| **SP-A**, lô A2 | **200** | Chờ kiểm tại thời điểm mô tả |
| **SP-B**, lô B1 | **300** | Đạt |
| **Phụ phẩm PP-20** | **60** | Cần chứng từ nhập riêng |
| **Hao hụt** | **40** | Theo dõi loss; không post như finished-goods receipt |
| **Tổng đầu ra/hao hụt giải thích được** | **1.000** | Khớp tổng phối liệu 1.000 kg |

**Mass balance:**

~~~text
Input  = 250 kg NL-40 + 750 kg nước = 1.000 kg
Output = 600 kg SP-A + 300 kg SP-B + 60 kg PP-20 + 40 kg loss
       = 1.000 kg
Mass difference = 1.000 - 1.000 = 0 kg
~~~

Đây là **cân bằng khối lượng tổng của dữ kiện bài**, không khẳng định hàm lượng hoạt chất trong mỗi đồng sản phẩm, tốc độ pha, tỷ lệ thu hồi hoặc chất lượng cuối cùng có thể suy từ mass balance. Việc **A2 đang chờ QM** không làm mất khối lượng đã sản xuất, nhưng **chưa được coi là unrestricted-use stock** trước khi được giải phóng.

### Bước 9 — Kết nối MM/QM và số lượng có thể sử dụng

Trước khi QM giải phóng A2:

~~~text
SP-A đạt: A1 = 400 kg
SP-B đạt: B1 = 300 kg
Đồng sản phẩm khả dụng = 400 + 300 = 700 kg
SP-A chờ kiểm: A2 = 200 kg
Tổng đồng sản phẩm đã tạo ra: 600 + 300 = 900 kg
~~~

Sau khi **A2 được QM phê duyệt**, đồng sản phẩm khả dụng tăng thành **900 kg**, nếu không có điều kiện kiểm soát tồn khác. **PP-20 = 60 kg là phụ phẩm riêng**, không đưa vào chỉ tiêu **đồng sản phẩm khả dụng 700/900 kg**. Nếu có kiểm tra lô phát sinh trước/phụ phẩm riêng, đánh giá theo chính loại lô và tồn thực tế, không tự cộng vào SP-A.

### Bước 10 — Đối chiếu tài liệu và đóng vòng mẻ

So theo cùng **process order ME-20**, ngày 20/06/2026, batch IDs và các operation/phase references:

1. **Master recipe CT-02 → process order:** operations, phases, resources và formula đúng ngày hiệu lực.
2. **Order components → batch selection → weighing → GI:** NL-40 **250 kg**, nước **750 kg**, đúng nồng độ và UoM.
3. **Process confirmation → output/GR:** SP-A **600 kg**, SP-B **300 kg**, PP-20 **60 kg**, loss **40 kg**, không duplicate.
4. **QM usage decision → stock status:** A1/B1 đạt; A2 chưa released cho đến lúc có quyết định.
5. **Cost postings** (nếu phạm vi kiểm): credit by-product, phân bổ co-product và chứng từ FI/CO theo quy tắc riêng ở mục 10; không dùng chi phí để sửa lượng nguyên liệu đã cân.

## 9. Bảng đối chiếu requirement, actual và status

| Kiểm soát | Planned/expected | Actual theo tình huống | Đánh giá |
| --- | --- | --- | --- |
| Recipe hiệu lực | CT-02 có hiệu lực ngày 20/06 | Hiệu lực từ 18/06 | **Đạt điều kiện ngày bắt đầu**; cần check thêm status/range |
| Base batch size | 1.000 kg | 1.000 kg | **Khớp** |
| Target active | 100 kg | 250 × 40% = **100 kg** | **Khớp** |
| Lượng NL-40 | 250 kg | 250.000 g = **250 kg** | **Khớp UoM** |
| Nước | 750 kg | Theo công thức hiệu chỉnh **750 kg** | **Khớp planned requirement**; GI thực tế cần chứng từ |
| Tank load | ≤1.000 kg | **1.000 kg** | **Không vượt giới hạn** |
| NL-39 | Không được dùng | Hết hạn 19/06 | **Không chọn** |
| NL-41 | Chưa được phép dùng | Chưa duyệt | **Không chọn** |
| NL-40 | Đã QM release, còn hạn ngày 20/06 | 40%, hết hạn 30/06 | **Hợp lệ về assay/hạn/QM**; kiểm tồn riêng |
| Resource ID ở operation/phase | Resource phải đúng theo recipe | Không cung cấp ID | **Cần kiểm trên hệ thống** |
| Phase duration/capacity theo giờ | Tính theo formula của recipe | Không có standard values | **Chưa đủ dữ kiện để khẳng định số giờ** |
| SP-A sản xuất | Theo output thực tế | **600 kg** | A1 400 đạt, A2 200 chờ kiểm |
| SP-B sản xuất | Theo output thực tế | **300 kg** | B1 đạt |
| PP-20 phụ phẩm | **60 kg** | **60 kg** theo dữ liệu | Phải có chứng từ ghi nhận để cân đủ |
| Loss | **40 kg** | **40 kg** | Không nhập kho |
| Mass balance | 1.000 kg | 600+300+60+40 = **1.000 kg** | **Khớp tổng khối lượng** |

**Phân biệt ba mức kết luận:** (1) số liệu lý thuyết tính được từ hồ sơ; (2) lệnh và công thức **được cấu hình đúng**; (3) nghiệp vụ đã **thực sự post và QM release**. Không đánh **PASS toàn bộ hệ thống** chỉ vì phép tính 250 + 750 = 1.000 chính xác.

## 10. Đồng sản phẩm, phụ phẩm và tác động chi phí cần tách riêng

### 10.1. Không lấy phân bổ giá thành thay cho tính nhu cầu vật tư

Trong bối cảnh PP-PI, **co-products** là nhiều sản phẩm chính có thể nhận phần chi phí sản xuất theo **apportionment structure/equivalence numbers** hoặc cơ chế được cấu hình. **By-product** thường có cách ghi nhận giá trị khác với co-product và có thể ghi giảm chi phí cần phân bổ. Khi đối chiếu **ME-20**, dữ kiện đã cho một **quy tắc kế toán minh họa cụ thể**:

- Chi phí chung của mẻ **12.600.000 đồng**.
- Phụ phẩm **PP-20 = 60 kg × 10.000 đồng/kg = 600.000 đồng** giá trị thu hồi.
- **Chi phí ròng phân bổ cho SP-A và SP-B = 12.600.000 − 600.000 = 12.000.000 đồng**.
- Tỷ trọng được duyệt **3 phần cho A : 1 phần cho B**.
- Phân bổ trên **số lượng đã sản xuất**, kể cả phần **A2 = 200 kg đang chờ QM** theo giả định ca.

| Chỉ tiêu | Cách tính | Kết quả |
| --- | --- | ---: |
| Chi phí trước ghi giảm phụ phẩm | Theo đề | **12.600.000 đồng** |
| Giá trị PP-20 | 60 × 10.000 | **600.000 đồng** |
| Chi phí sau ghi giảm | 12.600.000 − 600.000 | **12.000.000 đồng** |
| SP-A nhận chi phí | 12.000.000 × 3/4 | **9.000.000 đồng** |
| Chi phí đơn vị SP-A | 9.000.000 / 600 kg | **15.000 đồng/kg** |
| SP-B nhận chi phí | 12.000.000 × 1/4 | **3.000.000 đồng** |
| Chi phí đơn vị SP-B | 3.000.000 / 300 kg | **10.000 đồng/kg** |
| Kiểm tra tổng phân bổ | 9.000.000 + 3.000.000 | **12.000.000 đồng** |

**Không cộng chi phí PP-20 600.000 đồng thêm lần nữa vào 12 triệu**: đây là khoản đã ghi giảm từ tổng 12,6 triệu theo đúng giả định. **Không lấy 700 kg đồng sản phẩm đã QM đạt làm mẫu số phân bổ**, vì hồ sơ yêu cầu dùng **số lượng sản xuất** 600 + 300 = **900 kg**, bất kể A2 chưa được giải phóng.

### 10.2. Nhánh thử thay tỷ trọng 2:1 — không cộng vào ca chính

Để kiểm tra cấu hình **apportionment/equivalence numbers**, nhánh thực hành đổi tỷ trọng sang **2 phần A : 1 phần B**, nhưng **không đổi** input 1.000 kg, output 600/300/60/40 hoặc chi phí ròng 12 triệu:

| Kịch bản | SP-A nhận | SP-B nhận | Tổng |
| --- | ---: | ---: | ---: |
| **Tỷ trọng 3:1 chính** | **9.000.000** | **3.000.000** | **12.000.000** |
| **Tỷ trọng 2:1 trên bản sao** | **8.000.000** | **4.000.000** | **12.000.000** |

Tỷ trọng 2:1 có thể dẫn đến đơn giá A **8.000.000/600 ≈ 13.333,33 đồng/kg**, B **4.000.000/300 ≈ 13.333,33 đồng/kg** khi chỉ tính theo mẫu. Đây **không phải thay đổi năng suất resource, sản lượng hoặc nguyên liệu cần nạp**, mà là một phép thử **phân bổ chi phí** riêng. Trong SAP thực tế, kết quả FI/CO và giá tồn còn tùy material valuation, settlement rules, actual costing và posting period; không coi bảng tính đơn giản là bút toán tự sinh tiêu chuẩn.

### 10.3. Thiếu chứng từ phụ phẩm PP-20

Nếu bỏ **phiếu nhập PP-20 60 kg**, khi đó người kiểm tra chỉ có thể giải thích:

~~~text
SP-A 600 kg + SP-B 300 kg + loss 40 kg = 940 kg
Input 1.000 kg - accounted 940 kg = missing 60 kg
Expected PP-20 receipt = 60 kg
Expected by-product recovery = 60 × 10.000 = 600.000 đồng
~~~

**Hai thiếu sót khác nhau:** (1) thiếu bằng chứng nhận **60 kg phụ phẩm**, khiến mass balance thiếu 60 kg; (2) thiếu ghi nhận khoản **giảm chi phí 600.000 đồng** theo quy tắc ca. Chữa đúng bằng cách **xác nhận và post phiếu phụ phẩm** hợp lệ theo truy vết, rồi kiểm lại CO/FI nếu scope yêu cầu. Không thêm 60 kg vào SP-A hoặc SP-B để khớp khối lượng; không ghi một journal tay 600.000 đồng để che việc thiếu material document.

### 10.4. Lô A2 chờ kiểm và phép trộn lại sau đó

Tại mốc sản xuất, **A2 200 kg** vẫn chờ kiểm, nên **không tự đưa vào unrestricted-use stock**, mặc dù đã nằm trong **600 kg sản lượng SP-A** để tính mass balance và phân bổ chi phí theo giả định.

Một nhánh truy xuất **sau khi A2 được QM giải phóng** trong hồ sơ có việc phối **50 kg từ A1 + 30 kg từ A2 → 80 kg A3**. Đây là **chuyển/trộn các lô đầu ra đã có**, không phải nhập thêm 80 kg sản lượng mới từ ME-20:

~~~text
A1 còn = 400 - 50 = 350 kg
A2 còn = 200 - 30 = 170 kg
A3 tạo do trộn = 50 + 30 = 80 kg
Tổng SP-A vẫn = 350 + 170 + 80 = 600 kg
~~~

Phải lưu **genealogy/trace** cả hai lô cha A1/A2; nếu phase hoặc resource trộn lại là quy trình tiếp theo, phải có **một bộ operation/phase/resource và chứng từ riêng theo thiết kế**, không tự gán khối lượng A3 vào original batch **ME-20** như một output bổ sung.

## 11. Những nguyên nhân làm sai operation–phase assignment và batch-size requirements

| Triệu chứng | Nguồn cần kiểm | Cách khắc phục/kiểm chứng |
| --- | --- | --- |
| ME-20 không có phase cân hoặc thiếu pha phối trộn | CT-02 recipe structure, phase parent, validity, release/copy status | Sửa recipe/order bằng change control, tạo lại bản thử và so operation/phase list |
| Phase gán nhầm resource hoặc resource không tồn tại | Operation/resource assignment, resource plant, status, control key | Xác minh resource có quyền/công suất và phù hợp công nghệ |
| Một bồn bị tính capacity hai lần | Operation và phase cùng phát sinh capacity requirement hoặc báo cáo cộng trùng | Kiểm cấp phát sinh capacity và aggregation grain, không nhân đôi |
| Recipe 1.000 kg được chọn nhưng production version không hợp lệ | Lot-size interval, material, BOM/recipe validity, production version status | Sửa production version/range nếu có phê duyệt |
| Order lấy recipe trước ngày 18/06 | Ngày tạo/order selection, status/validity, BOM recipe version | Kiểm ngày hiệu lực; không coi CT-02 hợp lệ trước 18/06 chỉ vì người dùng chọn |
| Thấy planned NL-40 = 200 kg dù assay 40% | Potency adjustment không chạy hoặc chưa được duyệt | Tính lại target active; expected **250 kg**, kiểm nguồn assay và procedure |
| Planned 250 NL-40 nhưng nước vẫn 800 kg | Điều chỉnh một component mà không cân bù | Tổng **1.050 kg** vượt bồn; expected nước **750 kg** |
| Phiếu cân 250.000 g bị nhận là 250.000 kg | UoM/conversion/locale sai | Kiểm 1 kg = 1.000 g, đúng số **250 kg**, chặn post sai |
| Lô NL-39 được chọn ngày 20/06 | Shelf-life/batch selection kiểm thiếu | Chặn vì đã hết hạn **19/06** |
| Lô NL-41 được chọn dù chưa duyệt | QM stock status/usage decision không được tôn trọng | Chặn xuất hoặc xác minh quyền override chính thức; không dùng lô chưa duyệt |
| NL-40 đạt QM nhưng không có đủ 250 kg | Available batch stock/reservation chưa đạt | Không đổi sang lô sai; bổ sung/điều chuyển hợp lệ hoặc chờ vật tư |
| Bồn 1.000 kg bị nạp 1.050 kg | Capacity theo khối lượng/mass balance không được kiểm | Chặn charge; kiểm giới hạn recipe, balance và quá trình cân |
| Một mẻ 1.200 kg được xếp vào một bồn 1.000 kg | Maximum batch size/min fill/alternative resource không được xem | Chia mẻ hoặc chọn resource phù hợp có phê duyệt |
| Thời lượng phase không thay khi Q thay | Fixed/variable formula sai hoặc Q/base lot không được truyền | Kiểm scheduling formula và standard values; không dùng ví dụ giả định làm standard thực |
| Setup time bị nhân tỷ lệ theo Q dù được định nghĩa cố định | Định nghĩa formula sai | Kiểm fixed + variable logic ở từng phase/operation |
| Phase khuấy chạy “đúng giờ” nhưng resource quá tải | Finite capacity/calendar/overlap không có kiểm soát | Xem resource load theo phút và các lệnh khác; không chỉ nhìn một order |
| GI thực tế 500 kg NL-40 thay vì 250 kg | Duplicate message hoặc backflush cộng thêm GI | Truy weighing record, posting ref/message ID, reversal và material documents |
| Sản lượng co-products bị cộng sai thành 960/1.060 kg | PP-20 bị xem là co-product hoặc A3 tính trùng | Tách SP-A/SP-B/PP-20/loss và genealogy; mass balance **1.000 kg** |
| A2 chưa QM đạt nhưng vẫn được chọn cho xuất kho | Stock status/batch QM release chưa áp dụng | Kiểm batch stock, quality lot và usage decision |
| Sản lượng đã đúng 1.000 kg nhưng hoạt chất sai | Batch assay hoặc potency compensation sai | Kiểm **100 kg active**, không chỉ tổng khối lượng |
| Missing receipt PP-20 | GR/by-product confirmation hoặc message lỗi | Khắc phục **60 kg** phiếu nhập và credit **600.000 đồng** có chứng cứ |
| Giá thành co-products không theo tỷ lệ 3:1 | Apportionment structure/equivalence numbers khác hoặc PP-20 credit thiếu | Đối chiếu chi phí ròng 12 triệu và phân bổ 9/3 triệu trên bản test |

### 11.1. Cách khoanh vùng theo ba lớp

- **Lỗi recipe/resource:** CT-02 không có phase/resource đúng, công thức giờ sai, không đủ capacity hoặc lot-size range không hợp lệ.
- **Lỗi batch/material:** số NL-40/nước sai, assay, UoM, lô hết hạn/chưa duyệt hoặc thiếu available stock.
- **Lỗi thực hiện/đối chiếu:** confirmation/PI message không post, GI/GR trùng, QM status, by-product receipt hoặc phân bổ CO/FI sai.

**Không dùng cách sửa ở một lớp để che lỗi lớp khác:** Không sửa giá thành để bù 50 kg vật tư, không tăng tank limit để hợp thức 1.050 kg không được duyệt, không gỡ QM block để “đủ stock”, và không làm một phase biến mất chỉ để báo cáo capacity đẹp hơn.

## 12. Mẫu bộ bằng chứng và trách nhiệm xử lý

### 12.1. Phiếu truy vết từ master đến actual

~~~text
PRACTICE_CONTEXT_ID: nha-may
SCENARIO: Mẻ phối trộn ME-20, nhà máy NM01
DATE / TIME_ZONE: 20/06/2026 / Việt Nam
RECIPE: CT-02, valid from 18/06/2026
PRODUCTION_VERSION / BOM: <ID và tính hợp lệ trên hệ thống>
ORDER: ME-20, batch size 1.000 kg
OPERATION / PHASE IDS: <đọc từ actual master recipe/process order>
RESOURCE IDS / CAPACITY FORMULAS: <đọc từ resource và recipe>
RESOURCE_MAX_CHARGE: 1.000 kg
TARGET_ACTIVE: 100 kg
INPUT_BATCH: NL-40, 40%, QA released, expiry 30/06/2026
OTHER_BATCHES: NL-39 expired 19/06, NL-41 not approved
PLANNED_COMPONENTS: NL-40 250 kg, water 750 kg
WEIGHING_RECORD: 250.000 g NL-40 = 250 kg
GI_DOCUMENTS: <reference/source/time, actual qty, reversal>
PHASE_CONFIRMATIONS: <phase, status, actual times, process message ID>
CO_PRODUCTS: SP-A 600 kg (A1 400 accepted, A2 200 on hold);
             SP-B 300 kg (B1 accepted)
BY_PRODUCT: PP-20 60 kg
LOSS: 40 kg
MASS_BALANCE: input 1.000 kg = output+loss 1.000 kg
QM_RELEASE: <usage decision, before/after status of A2>
COST_CROSSCHECK: cost 12.600.000; byproduct credit 600.000;
                 net 12.000.000; main split A 9.000.000/B 3.000.000
ACTUAL_VS_EXPECTED / RESULT: <PASS, FAIL hoặc BLOCKED>
EVIDENCE / ROOT_CAUSE / OWNER / APPROVER: <document IDs và kết luận>
~~~

Những trường giữa dấu **<...>** là **dữ liệu thật cần tra ở SAP**; hồ sơ thực hành không cung cấp nên **không được tự gán giá trị**. Đặc biệt không dùng timestamps của bài PP/DS trên **MX-01 ngày 22/06** để điền phase timestamps của mẻ **ME-20 ngày 20/06**.

### 12.2. Ma trận trách nhiệm

| Vai trò | Việc cần xác minh | Bằng chứng |
| --- | --- | --- |
| **PP-PI Functional/Process engineer** | CT-02, operation/phase, resource, formulas, batch-size range | Recipe version, phase structure, standard values |
| **Production planner** | Process order ME-20, component scaling, release và lịch resource | Order snapshot, planned quantities/capacity |
| **QM** | Assay của NL-40, trạng thái NL-39/NL-41, usage decision A1/A2/B1 | QM lot/result, batch status, validity |
| **Warehouse/MM** | Batch stock, reservation, GI/GR, UoM, by-product receipt | Material documents, postings, reversal |
| **Shop floor/MES** | Weighing, process parameters, phase confirmations, chống lặp message | Phiếu cân, actual batch record, message log |
| **CO/FI** | Thu hồi PP-20, phân bổ 3:1, chi phí đã post | Cost reports, price/variance và journal reference |
| **Process owner/QA approver** | Duyệt đổi công thức, lot substitution, deviation hoặc recipe version | Change request, approval, retest |

Chỉ **người có quyền** mới được sửa recipe, thay lô chưa duyệt hoặc xác nhận adjustment. Nếu quy trình sản xuất chịu yêu cầu kiểm soát chất lượng nghiêm ngặt, phải lưu **audit trail và chữ ký/xác nhận theo quy định của hệ thống**; việc một ô được nhập thành công không đồng nghĩa là phê duyệt nghiệp vụ hợp lệ.

## 13. Bài thực hành độc lập

### 13.1. Đề bài: phát hành mẻ đúng potency và nguồn lực

Tại **NM01 ngày 20/06/2026**, nhóm kiểm thử chuẩn bị mẻ **ME-20** theo master recipe **CT-02** có hiệu lực từ **18/06/2026**. Công thức chuẩn cho **1.000 kg** dùng **200 kg nguyên liệu 50%** và **800 kg nước**, tức **100 kg hoạt chất**. Bồn chỉ chứa **tối đa 1.000 kg**. Lô duy nhất được xem là đạt điều kiện assay/hạn và trạng thái kiểm tra trong bài là **NL-40**, hàm lượng **40%**, hạn dùng đến **30/06/2026**. **NL-39** hết hạn **19/06**, **NL-41** chưa được duyệt. Phiếu cân nguyên liệu ghi **250.000 g**. Đầu ra sau sản xuất gồm **SP-A 600 kg**, **SP-B 300 kg**, **PP-20 60 kg**, **hao hụt 40 kg**. Trong SP-A, lô **A1 400 kg đạt**, lô **A2 200 kg chờ kiểm**; SP-B lô **B1 300 kg đạt**.

Để kiểm chứng chủ đề operation/phase/resource, hãy dùng **master recipe thật trên hệ thống thực hành** để điền operation IDs, phase IDs, resource IDs và công thức tính capacity; **không có số liệu này trong đề bài**. Phần tính nguyên liệu phải dùng đúng dữ kiện trên, không phụ thuộc việc hệ thống có sẵn một resource name minh họa trong bài lý thuyết.

**Yêu cầu:**

1. Tính chính xác **kg NL-40**, **kg nước**, **kg hoạt chất** và **khối lượng nạp bồn**. Giải thích vì sao giữ nguyên 200 kg nguyên liệu chuẩn là sai khi lô có 40% hoạt chất.
2. Quy đổi **250.000 g** thành kg và cho biết phiếu cân có khớp planned quantity đã hiệu chỉnh không.
3. Chọn lô nguyên liệu hợp lệ trong ba lô NL-39/NL-40/NL-41; nêu thêm thông tin nào cần kiểm trước khi post **GI**.
4. Lập bảng **operation–phase–resource** với các IDs thực đọc được từ CT-02/process order, chỉ ra nơi nào cần kiểm **resource tối đa 1.000 kg, phase duration, sequence và formula**.
5. Tính **mass balance** và **lượng đồng sản phẩm khả dụng trước khi QM giải phóng A2**, phân biệt phụ phẩm và hao hụt.
6. Nếu thiếu chứng từ PP-20, còn thiếu bao nhiêu **kg trong mass balance** và thiếu khoản **ghi giảm chi phí** bao nhiêu, với giá trị thu hồi 10.000 đồng/kg theo hồ sơ?
7. Với tổng chi phí mẻ **12.600.000 đồng**, phụ phẩm thu hồi theo đề, tỷ trọng phân bổ A:B **3:1**, tính chi phí ròng, chi phí SP-A và SP-B. Không lấy lượng QM đã đạt làm mẫu số thay lượng sản xuất.

### 13.2. Đáp án tự đối chiếu

| Câu | Phép tính hoặc điều kiện | Kết quả |
| --- | --- | --- |
| 1 — hoạt chất chuẩn | 200 kg × 50% | **100 kg** |
| 1 — NL-40 cần dùng | 100 / 40% | **250 kg** |
| 1 — nước cân bù | 1.000 − 250 | **750 kg** |
| 1 — tổng mẻ | 250 + 750 | **1.000 kg**, không vượt bồn |
| 1 — nếu sai dùng 200 kg NL-40 | 200 × 40% | **80 kg hoạt chất**, thiếu **20 kg** |
| 2 — phiếu cân | 250.000 g / 1.000 | **250 kg**, khớp planned |
| 3 — batch được xét | NL-40 đã đạt QC, còn hạn 30/06 | **Chọn NL-40**; kiểm stock và reservation ≥250 kg |
| 3 — batch phải loại | NL-39 hết hạn 19/06; NL-41 chưa release | **Không chọn** |
| 4 — resource & phase | Đọc dữ liệu kỹ thuật tại CT-02 và order ME-20 | **Không đủ dữ kiện để tự ghi ID hoặc duration** |
| 5 — mass balance | 600 + 300 + 60 + 40 | **1.000 kg**, khớp input |
| 5 — co-products khả dụng trước A2 release | A1 400 + B1 300 | **700 kg** |
| 5 — co-products đã sản xuất | SP-A 600 + SP-B 300 | **900 kg**, trong đó A2 200 chờ |
| 6 — thiếu PP-20 | 1.000 − (600+300+40) | **60 kg** |
| 6 — thiếu giá trị thu hồi | 60 × 10.000 | **600.000 đồng** |
| 7 — chi phí ròng | 12.600.000 − 600.000 | **12.000.000 đồng** |
| 7 — A nhận 3 phần | 12.000.000 × 3/4 | **9.000.000 đồng**, **15.000 đồng/kg** |
| 7 — B nhận 1 phần | 12.000.000 × 1/4 | **3.000.000 đồng**, **10.000 đồng/kg** |

Kết quả **resource/phase assignment** chỉ được đánh **PASS** khi có bằng chứng đọc đúng **IDs, standard values, quantity basis, capacity formula và calendar**. Những dòng **không có dữ kiện** không thể được thay bằng số ước lượng mà vẫn coi là bài test SAP thực tế thành công.

### 13.3. Bài tập mở rộng tách biệt: cỡ mẻ 500 kg

Chỉ trên **bản sao kịch bản**, lập kế hoạch một mẻ giả định **500 kg** với cùng target active fraction **10%**, NL-40 **40%**. Hãy xác định nguyên liệu và nước, đồng thời kiểm bồn. Không dùng output actual của **ME-20** để tự xác nhận mẻ 500 kg này sẽ tạo bao nhiêu SP-A/B/PP-20; hiệu suất thực tế có thể phụ thuộc quy trình, cỡ mẻ và kiểm nghiệm.

**Đáp án:** hoạt chất **50 kg**; NL-40 **50/0,4 = 125 kg**; nước **500 − 125 = 375 kg**; tổng **500 kg** không vượt mức tối đa **1.000 kg**. **Chưa thể khẳng định có thể chạy mẻ này** cho đến khi kiểm **minimum fill, lot-size interval, resource availability, duration và quy trình phê duyệt**. Không cộng 500 kg của bản sao với 1.000 kg ME-20.

## 14. Bộ kiểm thử nghiệp vụ/UAT

Mỗi UAT cần ghi **source data, expected result, actual result, process order, recipe version, operation/phase/resource, component quantity, batch, UoM, QM status, documents và reviewer**. Với negative UAT, hệ thống **chặn hoặc đánh dấu cần xử lý** đúng có thể là kết quả PASS; không nhất thiết mọi ca đều phải post thành công.

| Mã UAT | Dữ liệu/động tác | Kết quả mong đợi |
| --- | --- | --- |
| **PPI-01** | Chọn CT-02 cho ME-20 ngày 20/06/2026 | Recipe đáp ứng ngày hiệu lực từ 18/06; status, material, plant và production version còn phải hợp lệ |
| **PPI-02** | Thử dùng CT-02 trước 18/06 trên bản sao | Không hợp thức hóa recipe khi chưa có hiệu lực; xử lý version đúng |
| **PPI-03** | Kiểm master recipe operation/phase hierarchy | Các phases thuộc đúng operation, không có phase orphan/sai cha |
| **PPI-04** | Kiểm resource assignment ở operation/phase | Resource phù hợp, có ID đúng và không dùng nhầm bồn của quy trình khác |
| **PPI-05** | Kiểm gắn NL-40, nước tới bước cân/nạp | Component allocation, process instructions và reservation rõ ràng |
| **PPI-06** | Mẻ 1.000 kg dùng bồn tối đa 1.000 kg | Khối lượng 250+750 = 1.000 kg, không vượt capacity |
| **PPI-07** | Lệnh thử yêu cầu nạp 1.050 kg | Chặn hoặc flag vi phạm giới hạn bồn; không phát hành như mẻ 1.000 kg hợp lệ |
| **PPI-08** | Lệnh thử 1.200 kg trên cùng bồn | Không chạy một mẻ 1.200 kg; phải split/change resource được duyệt |
| **PPI-09** | Recipe chuẩn 50%, cỡ mẻ 1.000 kg | Kết quả chuẩn 200 kg nguyên liệu + 800 kg nước, active 100 kg |
| **PPI-10** | Lô 40% NL-40, giữ target active 100 kg | Planned NL-40 **250 kg**, nước **750 kg** |
| **PPI-11** | Chỉ tăng nguyên liệu thành 250 kg, nước còn 800 kg | Phát hiện tổng **1.050 kg** và đề nghị bù nước |
| **PPI-12** | Giữ 200 kg NL-40 40% và 800 kg nước | Phát hiện hoạt chất chỉ **80 kg**, không đạt target 100 kg |
| **PPI-13** | Nhập phiếu cân **250.000 g** | Hệ thống/kiểm toán hiểu đúng **250 kg**, không 250.000 kg |
| **PPI-14** | Thử lô NL-39 ngày 20/06 | Không cấp lô đã hết hạn **19/06** |
| **PPI-15** | Thử lô NL-41 đang chưa duyệt | Không cấp lô bị QM kiểm soát chưa release |
| **PPI-16** | Chọn NL-40 đã QA đạt, expiry 30/06 | Cho phép lựa chọn theo chất lượng/hạn; kiểm tồn **≥250 kg** trước GI |
| **PPI-17** | NL-40 hợp lệ nhưng available stock ít hơn 250 kg | Hệ thống/kiểm soát phát hiện thiếu vật tư, không dùng lô sai để bù |
| **PPI-18** | Bản sao mẻ 500 kg, NL-40 40% | **125 kg NL-40 + 375 kg nước**, active 50 kg; min fill phải kiểm |
| **PPI-19** | Công thức thời gian giả định fixed 30 + variable 120 phút/1.000 kg | Mẻ 500 kg là **90 phút** trong bài công thức, không coi là duration thật ME-20 |
| **PPI-20** | Hai mẻ giả định 500 kg với setup riêng mỗi mẻ | **180 phút** theo mô hình thời gian minh họa, không tính trùng phase/resource |
| **PPI-21** | Resource có overlap không hợp lệ giữa hai process orders | Finite capacity hoặc check độc lập phát hiện xung đột, không schedule bừa |
| **PPI-22** | Phiếu cân đã ghi nhưng chưa có goods issue | Không coi order GI hoàn tất chỉ từ cân; kiểm material document và reference |
| **PPI-23** | Process message/confirmation được gửi lặp | Idempotency/dedup/reconciliation bảo vệ không nhân đôi 250 kg NL-40 |
| **PPI-24** | Confirm SP-A 600, SP-B 300, PP-20 60 và loss 40 | **Mass balance = 1.000 kg**, không post loss thành finished goods |
| **PPI-25** | Bỏ phiếu nhập PP-20 | Phát hiện còn thiếu **60 kg** và giá trị thu hồi **600.000 đồng** |
| **PPI-26** | A2 200 kg chưa QM release | Không xuất như unrestricted stock; co-products khả dụng chỉ **700 kg** |
| **PPI-27** | QM giải phóng A2, không có giao dịch khác | Co-products khả dụng tăng thành **900 kg** |
| **PPI-28** | Chi phí mẻ 12,6 triệu, PP-20 credit 0,6 triệu, ratio A:B 3:1 | Net 12 triệu; A **9 triệu**, B **3 triệu**, không phân bổ theo 700 kg |
| **PPI-29** | Bản sao đổi ratio A:B thành 2:1 | Net vẫn **12 triệu**, A **8 triệu**, B **4 triệu**; không đổi nguyên liệu hoặc sản lượng |
| **PPI-30** | Sau QM release A2, trộn 50 kg A1 + 30 kg A2 thành A3 | A1 còn **350**, A2 còn **170**, A3 **80**; SP-A tổng vẫn **600 kg**, có genealogy |

**Tiêu chí nghiệm thu:** (1) resource/operation/phase có quan hệ đúng và đủ khả năng sản xuất; (2) nhu cầu nguyên liệu tính theo **cỡ mẻ và assay thực tế**, không chỉ nhân từ recipe chuẩn; (3) không vượt bồn; (4) lô sử dụng hợp lệ về **ngày, QM và stock**; (5) cân, GI, confirmation và GR không trùng; (6) output/loss cân khối lượng; (7) output chờ QM không bị xem là available; (8) ảnh hưởng by-product và co-product costing có tham chiếu và chỉ tính một lần.

## 15. Checklist đóng bài thực hành

- [ ] Đã giữ đúng **PRACTICE_CONTEXT_ID = nha-may** và nhánh **ME-20**, không gộp nhánh lắp ráp/lập lịch/bảo trì.
- [ ] Đã xác định **plant NM01**, ngày **20/06/2026**, **recipe CT-02 hiệu lực từ 18/06**; kiểm thêm trạng thái, lot-size range và production version.
- [ ] Đã truy đúng **operation IDs, phase IDs, parent operation, control keys và resource IDs** từ recipe/order thật.
- [ ] Đã kiểm **primary/secondary resource, capacity category, công thức thời gian, fixed/variable standard values, setup/cleaning và calendar**, không cộng trùng capacity.
- [ ] Đã xác minh **giới hạn bồn 1.000 kg** và biết rằng giới hạn khối lượng khác với giờ khả dụng của resource.
- [ ] Đã kiểm hoạt chất mục tiêu **100 kg**, NL-40 40% cần **250 kg**, nước **750 kg**, charge tổng **1.000 kg**.
- [ ] Đã quy đổi phiếu cân **250.000 g = 250 kg**, đúng UoM và kiểm rounding/dung sai.
- [ ] Đã không chọn **NL-39 hết hạn 19/06** hoặc **NL-41 chưa duyệt**; đã kiểm NL-40 còn hạn **30/06**, QM đạt và tồn cấp phát.
- [ ] Đã đối chiếu **planned component → actual weighing → GI document**, kiểm không post trùng từ process message/MES.
- [ ] Đã ghi đủ **SP-A 600 kg (A1 400 đạt, A2 200 chờ QM), SP-B 300 kg (B1 đạt), PP-20 60 kg và loss 40 kg**.
- [ ] Đã kiểm **600 + 300 + 60 + 40 = 1.000 kg** và không nhập loss vào kho.
- [ ] Trước khi giải phóng A2, đồng sản phẩm khả dụng **700 kg**; sau khi giải phóng **900 kg**, nếu không có chặn khác.
- [ ] Nếu thiếu PP-20, đã phân loại **thiếu 60 kg mass balance** và **600.000 đồng giảm chi phí**, không tự tăng output A/B.
- [ ] Đã giữ tách biệt phân bổ chính **3:1 (A 9 triệu/B 3 triệu)** và thử **2:1 (A 8 triệu/B 4 triệu)**; không cộng hai kết quả.
- [ ] Không tự ghi duration, resource ID hoặc ca sản xuất ME-20 từ dữ kiện không có trong hồ sơ; đánh dấu **cần đọc cấu hình thực**.
- [ ] Có **before/after master/order, source documents, batch/QM, UAT logs, người duyệt và root cause** nếu có sai lệch.

**Nguyên tắc cốt lõi:** Một mẻ PP-PI chỉ đáng tin cậy khi **operation và phase được gắn đúng resource**, resource đủ khả năng thực hiện và **material requirements được tính lại theo cỡ mẻ cùng hàm lượng thực tế của lô**. Với **ME-20**, từ công thức 1.000 kg chứa 100 kg hoạt chất, lô **NL-40/40%** đòi hỏi **250 kg nguyên liệu + 750 kg nước**, vừa giới hạn bồn **1.000 kg**. Sau đó mới đối chiếu **cân → cấp phát → xác nhận pha → sản lượng SP-A/SP-B, phụ phẩm PP-20, hao hụt → QM và chi phí**, không dùng phép tính mẻ đúng để che một resource gán sai, lô chưa duyệt hoặc chứng từ thực tế thiếu.




