# Truy mối liên hệ giữa lô nguyên liệu, mẻ phối trộn và lô thành phẩm đang chờ QM

> **Phạm vi bài học:** **SAP_FUNCTIONAL** — chương **Sản xuất theo mẻ SAP PP-PI**. Nội dung tập trung vào việc kiểm chứng **mối liên hệ giữa lô nguyên liệu đầu vào, mẻ phối trộn, các lô sản phẩm đầu ra và tình trạng kiểm tra chất lượng (QM)**, rồi đối chiếu khối lượng, định giá và chứng từ liên phân hệ PP-PI–MM–QM–CO/FI. **Bối cảnh thực hành:** `nha-may`, tình huống **NM-06**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam; sử dụng duy nhất **nhánh mẻ phối trộn ME-20** cho các phép tính chính. Thuế được bỏ qua theo dữ kiện thực hành. Các nhánh lắp ráp MO-06, MTO, lập lịch và bảo trì trong bối cảnh tổng thể **không được cộng dồn** vào số lượng, giá trị hoặc tình trạng QM của ME-20.

## 1. Mục tiêu học tập và sản phẩm nghiệm thu

Sau bài học, người làm SAP Functional có thể:

1. Xác định **batch genealogy**: lô nguyên liệu nào được xuất cho mẻ nào, lô sản phẩm/phụ phẩm nào được tạo từ mẻ đó, và những lô đầu ra nào vẫn **đang chờ QM**.
2. Phân biệt **batch status**, **inspection-lot status**, **usage decision**, **stock type** và **khả năng sử dụng thực tế**; không gộp “đã sản xuất”, “đã nhập kho” và “được phép xuất dùng” thành một.
3. Kiểm tra **công thức, hiệu lực recipe, batch characteristics, nồng độ hoạt chất, hạn dùng, trạng thái phê duyệt, số cân và đổi đơn vị** trước khi phát hành/gia công mẻ.
4. Lập **mass balance** cho đầu vào 1.000 kg và đầu ra **SP-A 600 kg, SP-B 300 kg, PP-20 60 kg, hao hụt 40 kg**.
5. Kiểm chứng **A1 400 kg đạt, A2 200 kg chờ kiểm, B1 300 kg đạt**; xác định lượng đồng sản phẩm khả dụng **700 kg trước khi giải phóng A2** và **900 kg sau khi A2 đạt**.
6. Đối chiếu giá trị phụ phẩm **600.000 đồng**, chi phí mẻ **12.600.000 đồng** và giá trị ròng phân bổ **12.000.000 đồng** cho SP-A/SP-B theo trọng số **3:1**, không ghi trùng chi phí.
7. Dò lỗi **thiếu phiếu nhập PP-20**, **nhập nhầm 200 kg vào A1 thay A2**, và dòng truy xuất hai lô cha khi phối lại thành **A3 80 kg**.
8. Thiết kế bằng chứng, kiểm thử UAT và quyết định khắc phục có thể tái hiện qua **process order, batch, material document, inspection lot, FI/CO**.

**Kết quả nghiệm thu:** từ mã **NL-40** phải tìm được mẻ **ME-20** và các lô **A1, A2, B1**, phụ phẩm **PP-20**; từ **A2** phải truy ngược mẻ và nguyên liệu, kiểm soát QM trước khi dùng, đồng thời xác nhận lượng và giá trị không bị nhân đôi.

## 2. Phân biệt các đối tượng nghiệp vụ PP-PI và QM

| Đối tượng | Vai trò trong chuỗi truy vết | Ví dụ của ME-20 |
| --- | --- | --- |
| **Raw-material batch** | Chỉ ra lô vật tư gốc, chất lượng, độ mạnh/nồng độ, hạn dùng | **NL-40** đạt 40%, còn hạn tới **30/06/2026** |
| **Master recipe / công thức** | Mô tả các phase, công thức, resource và quan hệ nguyên liệu | **CT-02** có hiệu lực từ **18/06/2026** |
| **Process order / mẻ** | Đối tượng điều hành tiêu hao, sản lượng, xác nhận và chi phí | Mã ngữ cảnh **ME-20**; process-order number thật điền theo hệ thống |
| **Phase/confirmation/process message** | Chứng minh cân, nạp, phối, xác nhận hoạt động thực tế | Bằng chứng cân **250.000 g** và lượng nước **750 kg** |
| **Material document GI** | Ghi xuất lô nguyên liệu vào mẻ, lượng thực tế và reference | **250 kg NL-40** và **750 kg nước** theo dữ kiện |
| **Material document GR** | Ghi nhận từng loại/lô thành phẩm và phụ phẩm | **A1 400, A2 200, B1 300, PP-20 60 kg** |
| **Inspection lot** | Đơn vị kiểm tra chất lượng, đặc tính, kết quả và quyết định sử dụng | **A2** đang chờ kết luận QM |
| **Batch / stock status** | Phân biệt lô được phép sử dụng và lô bị hạn chế, theo cấu hình | **A1/B1 đạt; A2 chưa được release** |
| **Material valuation & FI/CO** | Theo dõi giá trị hàng nhập, phụ phẩm, chi phí mẻ | Chi phí **12,6 triệu**, phụ phẩm **0,6 triệu**, đồng sản phẩm **12 triệu** |
| **Genealogy/where-used** | Liên kết nguồn gốc xuôi/ngược theo chứng từ | **NL-40 → ME-20 → A1/A2/B1/PP-20 → A3** nếu phối thêm |

**Không coi “một batch” luôn tương ứng “một inspection lot”** trong mọi thiết kế: nhiều inspection lots hoặc các stock postings khác nhau có thể phát sinh theo inspection type, movement và thời điểm. Khi thực hành phải lưu **batch number, material, plant, process-order reference, inspection-lot number và status thực tế**.

### 2.1. Truy vết quan hệ, không chỉ đối chiếu chuỗi tên

Việc đặt tên **A1, A2, B1, NL-40** giúp người học hiểu ca; để chứng minh trong SAP phải có **material documents, batch assignments, order components/receipts, process messages hoặc batch where-used records** phù hợp. Một lô thành phẩm có thể bắt nguồn từ nhiều lô nguyên liệu; nhiều lô đầu ra có thể cùng một mẻ. Không được suy **tỷ lệ nguyên liệu chính xác trong mỗi kg đầu ra** chỉ từ mối liên hệ nhiều-nhiều của process order nếu hệ thống không ghi hoặc không có quy tắc phân bổ truy xuất đã được phê duyệt.

## 3. Dữ kiện gốc của nhánh ME-20

### 3.1. Nguyên liệu, công thức và điều kiện sản xuất

| Trường | Giá trị tình huống NM-06 | Ý nghĩa kiểm thử |
| --- | --- | --- |
| Nhà máy | **NM01** | Phạm vi thực hành |
| Mẻ phối trộn | **ME-20**, ngày **20/06/2026** | Mốc thực hiện chính |
| Công thức chuẩn cho 1.000 kg | **200 kg nguyên liệu 50% + 800 kg nước** | Đối chứng giữ **100 kg hoạt chất** |
| Lô nguyên liệu thực tế | **NL-40**, nồng độ **40%** | Phải điều chỉnh lượng để không thiếu hoạt chất |
| Lượng NL-40 phải dùng | **250 kg** | Cung cấp đủ 100 kg hoạt chất |
| Lượng nước phải dùng | **750 kg** | Đảm bảo tổng nạp 1.000 kg |
| Dung tích/giới hạn bồn | **1.000 kg** | Không vượt ngưỡng |
| Trạng thái NL-40 | Đã đạt kiểm nghiệm, hạn đến **30/06/2026** | Hợp lệ tại **20/06/2026** |
| Lô **NL-39** | Hết hạn **19/06/2026** | Không thay NL-40 bằng lô hết hạn |
| Lô **NL-41** | Chưa được duyệt | Không nạp lô chưa release |
| Công thức áp dụng | **CT-02**, hiệu lực từ **18/06/2026** | Không dùng bản công thức không còn phù hợp |
| Phiếu cân đầu vào | **250.000 g NL-40** | Phải quy đổi đúng **250 kg** |
| Đơn vị mass balance | **kg** | Không cộng g và kg trực tiếp |

Bối cảnh nêu **công thức chuẩn 50%** và **lượng phối thực tế sau hiệu chỉnh nồng độ 40%**; không tự sửa dữ kiện thành “NL-40 đạt 50%” để dùng lượng nạp cũ. Khi làm trên SAP thật, cần xác nhận **CT-02/recipe và sự chấp thuận thay đổi tỷ lệ theo chất lượng lô** đã được quy định trong master recipe, process instruction hoặc quy trình điều chỉnh được duyệt.

### 3.2. Đầu ra theo từng vật tư/lô

| Nhóm | Material / lô | Lượng thực tế | QM tại mốc ban đầu |
| --- | --- | ---: | --- |
| Đồng sản phẩm | **SP-A / A1** | **400 kg** | Đạt; có thể sử dụng theo policy |
| Đồng sản phẩm | **SP-A / A2** | **200 kg** | **Chờ kiểm QM; chưa được tính vào lượng khả dụng** |
| Đồng sản phẩm | **SP-B / B1** | **300 kg** | Đạt; có thể sử dụng |
| Phụ phẩm | **PP-20** | **60 kg** | Có phiếu nhập phụ phẩm; tình huống không cấp batch con khác |
| Hao hụt | Không phải vật tư nhập kho | **40 kg** | Ghi nhận tổn hao, **không nhập kho** |

**Không tự gán mã batch cho phụ phẩm PP-20** ngoài mã đã có; nếu triển khai bắt buộc batch-managed byproduct, batch number thật phải được hệ thống cấp và ghi riêng.

### 3.3. Dữ kiện chi phí chỉ thuộc mẻ ME-20

- Chi phí mẻ dùng trong phép tính: **12.600.000 đồng**.
- Giá trị thu hồi của phụ phẩm **PP-20: 60 kg × 10.000 đồng/kg = 600.000 đồng**.
- Chi phí còn lại sau giảm trừ phụ phẩm: **12.000.000 đồng**.
- Trọng số phân bổ đã duyệt **SP-A : SP-B = 3 : 1**, trên **toàn bộ số lượng đồng sản phẩm đã sản xuất** kể cả A2 đang chờ kiểm.
- Nhánh thử đổi trọng số sang **2 : 1** là **một phương án đối chứng riêng**, không cộng hai lần vào cùng một kỳ.

Dữ kiện **không nêu giá trị nhập chi tiết của 250 kg NL-40 hoặc 750 kg nước**, nên không được tự dựng bút toán nguyên liệu theo đơn giá giả định. Phần giá trị bên dưới là **bài toán phân bổ chi phí mẻ đã cho**, không khẳng định mọi cấu hình FI/CO hạch toán y hệt.

## 4. Tính lại công thức trước khi lập lệnh và nạp lô

### 4.1. Bảo toàn hoạt chất khi đổi nồng độ

```text
Công thức chuẩn:
  200 kg nguyên liệu × 50% = 100 kg hoạt chất
  200 kg nguyên liệu + 800 kg nước = 1.000 kg tổng nạp

Lô thực tế NL-40 có nồng độ 40%:
  Lượng NL-40 để có 100 kg hoạt chất
    = 100 / 0,40
    = 250 kg

  Lượng nước cần bổ sung
    = 1.000 − 250
    = 750 kg

  Hoạt chất thực tế
    = 250 × 0,40
    = 100 kg

  Tổng lượng nạp
    = 250 + 750
    = 1.000 kg
```

**Cả ba ràng buộc đều đúng:** giữ **100 kg hoạt chất**, tổng nạp **1.000 kg**, không vượt bồn **1.000 kg**. Nếu dùng 200 kg NL-40 và 800 kg nước theo công thức cũ, hoạt chất chỉ **200 × 40% = 80 kg**, thiếu **20 kg**. Nếu nạp 250 kg NL-40 nhưng vẫn giữ 800 kg nước, tổng thành **1.050 kg**, vượt bồn **50 kg**.

### 4.2. Quy đổi đơn vị phiếu cân

```text
Phiếu cân NL-40 = 250.000 g
1 kg = 1.000 g
250.000 g / 1.000 = 250 kg

Expected process consumption = 250 kg NL-40
+ 750 kg nước = 1.000 kg
```

Đây là điểm kiểm tra **UoM conversion** ở giao diện cân/MES–SAP. Không được hiểu **250.000 g** là **250.000 kg**, cũng không được chỉ xác nhận “đã nhận cân” mà không kiểm tra lượng quy đổi trên chứng từ tiêu hao.

### 4.3. Chọn lô nguyên liệu theo chất lượng và hạn dùng

| Lô | Tình trạng tại 20/06/2026 | Kết quả kiểm thử |
| --- | --- | --- |
| **NL-40** | 40%, đã đạt QM, hạn **30/06** | **Được chọn** nếu vật tư/stock đúng và hệ thống cho phép |
| **NL-39** | Hết hạn **19/06** | **Không chọn**, báo expired batch theo policy |
| **NL-41** | Chưa được QM duyệt | **Không chọn**, không giả release |
| Lô không rõ batch/status | Thiếu bằng chứng nồng độ hoặc phê duyệt | Giữ blocked/investigating, không suy là lô hợp lệ |

Kiểm tra **hạn dùng, batch classification/potency, stock status, usage decision, production order batch assignment và quyền người xuất**. SAP có thể cấu hình các kiểu cảnh báo/chặn khác nhau; bài yêu cầu **không cấp NL-39/NL-41**, nhưng biểu hiện UI cụ thể phải dựa trên rule/authorization được phê duyệt.

## 5. Sơ đồ mối liên hệ nguyên liệu → mẻ → các lô đầu ra

```mermaid
flowchart TD
    R["NL-40 • 250 kg • 40% • QM đạt • hạn 30/06"] --> C["ME-20 • phối trộn ngày 20/06/2026 • CT-02"]
    W["Nước • 750 kg"] --> C
    C --> A["SP-A • 600 kg"]
    C --> B["SP-B • 300 kg"]
    C --> P["PP-20 • 60 kg phụ phẩm"]
    C --> L["Hao hụt • 40 kg, không nhập kho"]
    A --> A1["Lô A1 • 400 kg • QM đạt"]
    A --> A2["Lô A2 • 200 kg • chờ QM"]
    B --> B1["Lô B1 • 300 kg • QM đạt"]
    A1 --> X["Phối A3: dùng 50 kg A1"]
    A2 --> Y["Phối A3: dùng 30 kg A2 • sau khi được phép"]
    X --> A3["Lô A3 • 80 kg • truy được hai lô cha"]
    Y --> A3
```

**Ý nghĩa các mũi tên:** đây là quan hệ **genealogy theo chứng từ mẻ và lần phối sau**, không phải khẳng định 250 kg NL-40 được chia chính xác theo tỷ lệ vật lý cố định vào A1/A2/B1 nếu không có dữ liệu phân bổ đó. Muốn truy vết thực sự phải nối qua **goods issue batch → process order / phase → goods receipt output batch**, và với A3 qua **goods issues 50/30 → hoạt động/lệnh phối A3 → receipt A3**.

### 5.1. Hai chiều tìm kiếm phải đối xứng

- **Truy xuôi (forward trace):** bắt đầu ở **NL-40** → tìm chứng từ xuất 250 kg → mẻ **ME-20** → danh sách goods receipt các lô **A1, A2, B1**, phụ phẩm **PP-20** → nếu đã phối thêm, đi tiếp từ **A1 và A2 đến A3**. Dùng khi lô nguyên liệu có cảnh báo chất lượng.
- **Truy ngược (backward trace):** bắt đầu ở **A2** hoặc **A3** → xác định process-order/reference → từng lô nguyên liệu đã cấp, công thức/phiếu cân và lịch sử QM. Dùng khi một lô đầu ra không đạt kiểm nghiệm hoặc khiếu nại.

Đối với lô **A2**, điều cần khẳng định là **liên quan ME-20 và NL-40** đồng thời **chưa được QM giải phóng**. Chỉ có batch master mà không có chứng từ nguồn/đích chưa đủ bằng chứng.

## 6. Thiết lập SAP PP-PI trước khi kiểm tra trên QA

### 6.1. Checklist master và configuration

| Đối tượng | Cần kiểm tra | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Material master NL-40** | Batch management, base UoM, SLED, classification về assay/potency, QM status, stock type | Xuất lô hết hạn hoặc sai 40% |
| **Material SP-A, SP-B** | Batch-managed output, QM inspection type và stock posting, valuation/costing data | A1/A2/B1 không có batch hoặc A2 tự thành available |
| **PP-20** | Material/byproduct master và cơ chế goods receipt/value credit | Thiếu phiếu 60 kg và giá trị 600.000 |
| **Master recipe CT-02** | Hiệu lực từ **18/06**, phases, nguyên liệu/nước, control recipe/process instructions, resource | Lệnh dùng công thức sai ngày hoặc thiếu dữ liệu cân |
| **Production version / BOM** | Liên kết vật tư–master recipe/BOM đúng ngày và plant | Kéo sai lượng/nguyên liệu |
| **Process order ME-20** | Header, component reservations, actual goods issues, phases, confirmations và receipts | Không nối được NL-40 và A2 |
| **Batch determination** | Selection criteria, SLED, stock availability, restricted/QM status, potency | Chọn nhầm NL-39/NL-41 |
| **QM inspection plan/characteristics** | Assay, test results, lot creation, UD, authority, stock posting | Chưa có bằng chứng vì sao A2 chưa được phép |
| **Co-/by-product modeling** | Co-product apportionment, byproduct receipt, crediting logic và settlement | Chưa giảm phụ phẩm hoặc phân bổ chi phí hai lần |
| **FI/CO account determination** | Material movement, inventory/consumption, process-order actual costs, ledger, currency | Đúng quantity nhưng ghi sai giá trị/tài khoản |
| **Integration MES/PI** | Phiếu cân, process messages, unique reference, backflush, duplicate protection | Cấp 250 kg hai lần hoặc confirmation lặp |

**Giao dịch tham khảo** trong hệ ECC/S/4HANA on-premise nếu có quyền: **COR1/COR2/COR3** cho process orders, **MSC3N** cho batch master, **MB51/Material Document List** cho goods movements, **MMBE/Stock Overview** cho stock types, **QA32/QA03/QA11** cho inspection lot/usage decision và **MB56** cho batch where-used. Trong S/4HANA và các môi trường cloud, các ứng dụng Fiori, API và monitors thay thế có thể được sử dụng. Không giả định mọi transaction đều có hoặc mọi cài đặt PP-PI/QM có cùng cấu trúc.

### 6.2. Preflight riêng cho mẻ ME-20

1. Chụp **tình trạng nguyên liệu và batch classification** của NL-40, NL-39, NL-41 **tại ngày 20/06/2026**.
2. Xác nhận ngày hiệu lực **CT-02 từ 18/06/2026**, ghi phiên bản/approval liên quan.
3. Lưu bản tính **100 kg hoạt chất → 250 kg NL-40 40% + 750 kg nước** và quy đổi **250.000 g → 250 kg**.
4. Đọc **process-order/phase data**, batch input, planned/actual quantities và status trước thực thi.
5. Xác định inspection process nào sẽ giữ **A2 200 kg** chưa available sau receipt; nếu hệ thực dùng **QI stock** thì theo QI, nếu dùng **restricted batch/blocked status** thì theo cơ chế đó.
6. Xác nhận phép đo khối lượng, logic coproduct/byproduct, trạng thái closing/settlement và **không có giao dịch khác trong nhánh ca**.

Không tự chỉnh production master data hoặc ghi lại các goods movements của ME-20 nhiều lần khi chưa reset dataset. Khi test QA, ghi document IDs **do hệ thống thực tế sinh ra**; các mã ME-20/A1/A2 là định danh bài tập.

## 7. Lab 1 — chạy và lưu chuỗi chứng từ từ đầu vào đến mẻ

### 7.1. Bước 1: kiểm tra lô trước cấp phát

**Input:** ngày **20/06/2026**, NL-40 đã đạt kiểm nghiệm nồng độ **40%**, hạn **30/06**, CT-02 đã có hiệu lực. **Expected:** mẻ cho phép lựa chọn NL-40 theo rule, **không** dùng NL-39 hết hạn hoặc NL-41 chưa release.

**Bằng chứng:** batch master và classification potency, inspection result/UD của NL-40, stock status, SLED, công thức CT-02 và quyền người thao tác. Một batch “còn tồn” không mặc định **được phép sử dụng** nếu chưa đáp ứng chất lượng.

### 7.2. Bước 2: gắn vật tư vào mẻ và ghi nhận cân thực tế

**Input:** phiếu cân **250.000 g NL-40**, lượng nước **750 kg**. **Expected:** quantity được chuẩn hóa về **250 kg** NL-40 và **750 kg** nước, tổng **1.000 kg**. Trường/characteristic nồng độ của NL-40 phải thể hiện **40%**, không thay thành 50% chỉ vì recipe tiêu chuẩn.

**Bằng chứng:** process-order component lines, phiếu cân đã phê duyệt, PI sheet/process message nếu áp dụng, người cân, thời điểm, material/batch reference, UoM conversion. Đối với MES integration, đối chiếu số request/confirmation để không ghi lặp khi message retry.

### 7.3. Bước 3: hạch toán tiêu hao thực tế

Đối với hệ có automatic backflush, GI có thể được tạo tại một **confirmation/phase**; ở hệ khác được ghi thủ công qua goods movement. Dù bằng cơ chế nào, kiểm chứng trên **material document**:

| Thành phần | Input đã duyệt | Expected consumed | Batch/reference |
| --- | ---: | ---: | --- |
| Nguyên liệu 40% | **250 kg** | **250 kg** | **NL-40 → ME-20** |
| Nước | **750 kg** | **750 kg** | Tham chiếu ME-20; batch nếu material thực tế yêu cầu |
| **Tổng** | **1.000 kg** | **1.000 kg** | Không có lần cấp trùng |

Không tự suy movement type cố định cho mọi luồng PP-PI. Ví dụ **261** thường liên quan goods issue cho order và **262** reversal tương ứng trong các thiết kế thích hợp; cần xác minh movement/account assignment và chứng từ **thực tế**. Bút toán FI cho nguyên liệu **không tính ra số tiền** khi không có đơn giá và valuation method cụ thể từ bối cảnh.

### 7.4. Bước 4: xác nhận mẻ, nhập các đầu ra

Từ order/phase actuals, ghi nhận từng output batch và đúng product:

| Material / batch | Expected GR quantity | Yêu cầu kiểm soát |
| --- | ---: | --- |
| **SP-A / A1** | **400 kg** | Liên kết ME-20, trạng thái đạt |
| **SP-A / A2** | **200 kg** | Liên kết ME-20, **QM chưa hoàn tất** |
| **SP-B / B1** | **300 kg** | Liên kết ME-20, trạng thái đạt |
| **PP-20** | **60 kg** | Phiếu nhập phụ phẩm riêng/đúng thiết kế |
| **Process loss** | **40 kg** | Ghi hao hụt trong confirmation/mass-balance record, **không nhập kho** |

Không ghi **40 kg hao hụt** thành một batch thành phẩm để làm phép cộng ra 1.000. Đầu ra vật chất nhập kho là **960 kg** (900 đồng sản phẩm + 60 phụ phẩm), phần **40 kg** là hao hụt được giải thích bằng dữ liệu mẻ.

### 7.5. Bước 5: xác nhận trạng thái QM tại ngày 20/06

Sau khi tạo lô sản phẩm, kiểm tra inspection lot/quality state thực tế:

- **A1:** 400 kg SP-A đã đạt.
- **A2:** **200 kg SP-A đang chờ kiểm**, **không dùng để giao hàng hoặc sản xuất tiếp** theo control của ca.
- **B1:** 300 kg SP-B đã đạt.
- **PP-20:** 60 kg phụ phẩm được ghi nhận; không suy tình trạng QM hay thời điểm bán từ dữ kiện chưa có.

**Không đảo thứ tự:** “GR đã tạo” chỉ chứng minh mẻ có **received quantity**, không tự chứng minh **A2 có thể sử dụng**. Một số thiết kế có inspection lot nhưng không chuyển stock sang quality inspection stock; khi đó kiểm soát có thể qua **restricted batch status hoặc blocking control khác**. Bài yêu cầu phản ánh **không khả dụng**, còn cách biểu diễn trong SAP phải theo approved design.

## 8. Mass balance — kiểm soát lượng đầu vào và đầu ra

### 8.1. Đối chiếu tổng mẻ

```text
INPUT ME-20:
  NL-40 = 250 kg
  Nước = 750 kg
  --------------------------------
  Tổng nạp = 1.000 kg

OUTPUT ME-20:
  SP-A: A1 400 + A2 200 = 600 kg
  SP-B: B1 300 = 300 kg
  Phụ phẩm PP-20 = 60 kg
  Hao hụt = 40 kg
  --------------------------------
  Tổng giải thích = 600 + 300 + 60 + 40 = 1.000 kg

Mass balance difference
  = Tổng nạp − tổng giải thích
  = 1.000 − 1.000 = 0 kg
```

### 8.2. Ba số tổng khác nhau nhưng đều có ý nghĩa

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| **Tổng nạp / tổng được giải thích** | 250 + 750; hoặc 600 + 300 + 60 + 40 | **1.000 kg** |
| **Tổng hàng nhập kho** | 600 SP-A + 300 SP-B + 60 PP-20 | **960 kg** |
| **Tổng đồng sản phẩm sản xuất** | 600 SP-A + 300 SP-B | **900 kg** |
| **Lượng đồng sản phẩm khả dụng trước release A2** | A1 400 + B1 300 | **700 kg** |
| **Đồng sản phẩm chờ QM** | A2 | **200 kg** |
| **Hao hụt mẻ** | Không nhập kho | **40 kg** |

Không ghi **“thiếu kho 40 kg”** nếu hao hụt 40 kg đã được xác nhận trong giới hạn/approval của ca. Cũng không ghi **“tồn khả dụng 960 kg”**: số đó gồm phụ phẩm **PP-20** và **A2 chưa được QM release**. Đặc biệt, **mass balance khớp 0** không chứng minh **phân bổ batch A1/A2 đúng**; lỗi nhập nhầm batch có thể giữ tổng 600 SP-A nhưng phá truy xuất chất lượng.

### 8.3. Đối chiếu theo batch thay vì chỉ theo material

```text
SP-A total = 600 kg
  A1 released/pass = 400 kg
  A2 pending QM = 200 kg
  Check: 400 + 200 = 600 kg

SP-B total = 300 kg
  B1 released/pass = 300 kg
  Check: 300 = 300 kg

Co-products total = 600 + 300 = 900 kg
Before A2 QM release:
  Available = 400 + 300 = 700 kg
  Pending = 200 kg

After approved A2 QM release:
  Available = 400 + 200 + 300 = 900 kg
  Pending = 0 kg
```

Mục **khả dụng** ở đây chỉ tính **đồng sản phẩm** theo tình huống. Không cộng 60 kg phụ phẩm vào **700/900 kg** và không định nghĩa “hàng tốt” dựa trên giá trị kế toán thay vì QM status.

## 9. Dò theo SAP: từ batch nguyên liệu đến batch thành phẩm

### 9.1. Truy xuôi từ NL-40

1. Mở **batch master NL-40** với đúng material/plant/batch, xác minh **40%, SLED 30/06**, QM pass và stock source.
2. Tìm **goods issue 250 kg** của NL-40 trong material document list; ghi material document/year/item, posting date và process-order reference.
3. Theo reference đến **ME-20**, đọc components, process phases/confirmations và số liệu cân thực tế.
4. Tìm toàn bộ goods receipts liên quan ME-20, phân loại:
   - SP-A **A1 400 kg**.
   - SP-A **A2 200 kg**.
   - SP-B **B1 300 kg**.
   - PP-20 **60 kg**.
5. Mở **inspection lots/results/UD** cho A1, A2, B1 (khi được tạo theo thiết kế) và kiểm tra stock/batch status tại mốc kiểm thử.
6. Khi có phối tiếp A3, tìm **goods issue A1 50 + A2 30** và receipt **A3 80**, không giả định genealogy A3 đã có ngay trong ME-20.
7. Lưu **bảng join keys** và screenshot/report selection; không chỉ lưu chuỗi text “NL-40 liên quan A2”.

### 9.2. Truy ngược từ A2

1. Chọn **SP-A / batch A2** (cần cả material, plant, batch; batch number đơn lẻ có thể không đủ duy nhất theo design).
2. Đọc material document nhập **200 kg** và **process order / ME-20** liên quan.
3. Truy order consumption để tìm **NL-40 250 kg** và nước 750 kg là các input **cho mẻ**, không phân bổ tùy ý rằng A2 nhận đúng 200/600 của NL-40.
4. Xác minh CT-02, phiếu cân, công thức potency và hàng đầu vào NL-40 đã release.
5. Tìm inspection lot A2, status/quality results, user, date; chứng minh tại mốc đầu **chưa được sử dụng**.
6. Nếu có genealogy downstream A3, đọc các reference của **lần phối A3 riêng**, không nhầm nó là lô đầu ra trực tiếp của ME-20.

### 9.3. Mẫu bảng traceability

| Source material/batch | Quantity xuất | Process/mẻ | Target material/batch | Quantity nhập | QM và chứng từ cần lưu |
| --- | ---: | --- | --- | ---: | --- |
| **NL-40** | **250 kg** | **ME-20** | **SP-A / A1** | **400 kg** | Đạt; GI/GR và process order |
| **NL-40** | Đã tính ở **mẻ**, **không xuất lại** | **ME-20** | **SP-A / A2** | **200 kg** | Chờ QM; inspection lot/stock status |
| **NL-40** | Cùng input mẻ | **ME-20** | **SP-B / B1** | **300 kg** | Đạt; GR và QM evidence |
| **NL-40** | Cùng input mẻ | **ME-20** | **PP-20** | **60 kg** | GR phụ phẩm |
| **Nước** | **750 kg** | **ME-20** | Toàn mẻ | Gộp vào cân bằng khối lượng | UoM/consumption reference |

Các hàng lặp NL-40 chỉ nhằm mô tả **cùng một quan hệ mẻ → nhiều outputs**, không phải 4 lần goods issue 250 kg. Khi xuất báo cáo geneaology, phải dùng **distinct material document items** để tránh **nhân đôi lượng input theo số lô output**.

## 10. QM hold, inspection lot, usage decision và stock type

### 10.1. Bốn trạng thái không được đánh đồng

| Đối tượng | Câu hỏi | Ứng dụng cho A2 |
| --- | --- | --- |
| **Inspection lot** | Bài kiểm tra nào đang mở, có kết quả và UD chưa? | A2 đang chờ đánh giá/usage decision |
| **Stock type** | Quantity 200 kg hiện nằm ở QI/unrestricted/blocked/khác? | Cần đọc thực tế; nếu design QI thì QI 200 |
| **Batch status** | Batch A2 có restricted/unrestricted hoặc trạng thái custom không? | Không được tự suy “pass” vì đã có GR |
| **Availability / authorization** | Các bước SD, PP, transfer được phép lấy A2 chưa? | **Chưa**, cho đến khi QM release theo ca |

Tùy thiết kế, một **inspection lot** có thể quản lý stock-relevant hoặc không; hàng có thể bị giữ bằng QI stock, restricted batch, storage location block hoặc workflow. Nếu trên QA A2 vẫn unrestricted nhưng **policy cấm xuất** do QM chưa release, cần kiểm tra liệu control đang hoạt động; không khẳng định “unrestricted đồng nghĩa được phép” trong mọi hệ.

### 10.2. Baseline trước và sau QM release A2

| Lô | Tổng lượng đã tạo | Đạt & khả dụng trước release A2 | Đang chờ QM | Sau A2 pass/release |
| --- | ---: | ---: | ---: | ---: |
| **A1** | 400 kg | **400 kg** | 0 | 400 kg |
| **A2** | 200 kg | **0 kg** | **200 kg** | **200 kg** |
| **B1** | 300 kg | **300 kg** | 0 | 300 kg |
| **Tổng đồng sản phẩm** | **900 kg** | **700 kg** | **200 kg** | **900 kg khả dụng** |

Để chuyển A2 thành available, cần **kết quả kiểm, usage decision/stock posting và batch status** phù hợp; nếu QM không đạt, không tự release chỉ để làm đủ số. Bài tập quy định **khi A2 đạt kiểm tra** thì tổng đồng sản phẩm khả dụng tăng lên **900 kg**.

### 10.3. Lệnh kiểm tra âm tính (negative test)

- Thử cấp **A2 200 kg** cho một hoạt động có yêu cầu nguyên liệu **được phép sử dụng** khi A2 vẫn pending.
- Kỳ vọng không được hoàn tất nghiệp vụ trái policy, hoặc có một workflow/exception được duyệt đúng thiết kế; **không viết “SAP luôn chặn bằng mã lỗi X”** nếu chưa biết cấu hình.
- Sau QM release, kiểm tra quantity/material batch **A2 200 kg** được chuyển đúng trạng thái, có audit of decision và **không phát sinh sản lượng mới**. Việc release **không được cộng thêm 200 kg** vào total produced 900 kg.

## 11. Giá trị phụ phẩm và phân bổ chi phí đồng sản phẩm

### 11.1. Phân bổ theo trọng số 3:1 đã duyệt

```text
Chi phí mẻ (gross) = 12.600.000 đồng
Thu hồi phụ phẩm PP-20 = 60 kg × 10.000 = 600.000 đồng

Chi phí còn phân bổ cho hai đồng sản phẩm
  = 12.600.000 − 600.000
  = 12.000.000 đồng

Trọng số A:B = 3:1
Số phần = 3 + 1 = 4

SP-A nhận
  = 12.000.000 × 3/4
  = 9.000.000 đồng

SP-B nhận
  = 12.000.000 × 1/4
  = 3.000.000 đồng

Đơn giá phân bổ SP-A = 9.000.000 / 600 kg = 15.000 đồng/kg
Đơn giá phân bổ SP-B = 3.000.000 / 300 kg = 10.000 đồng/kg
```

| Material / lô | Lượng | Đơn giá bài tập | Giá trị phân bổ |
| --- | ---: | ---: | ---: |
| **SP-A / A1** | 400 kg | 15.000 đồng/kg | **6.000.000 đồng** |
| **SP-A / A2** | 200 kg | 15.000 đồng/kg | **3.000.000 đồng** |
| **SP-B / B1** | 300 kg | 10.000 đồng/kg | **3.000.000 đồng** |
| **Tổng đồng sản phẩm** | **900 kg** | Không có một unit price chung | **12.000.000 đồng** |
| **PP-20** | 60 kg | 10.000 đồng/kg | **600.000 đồng**, khoản thu hồi/giảm chi phí theo giả định |
| **Tổng giá trị giải thích** | — | — | **12.600.000 đồng** |

**Quan trọng:** A2 chưa release QM nhưng bài tập phân bổ chi phí theo **sản lượng đã sản xuất**, nên **200 kg A2 vẫn mang 3.000.000 đồng giá trị phân bổ** theo phép tính trên. **Trạng thái khả dụng và giá trị kế toán là hai trục khác nhau**; không biến A2 đang QI thành 0 đồng hay cộng 3 triệu lần nữa khi QM release.

Các dòng giá trị là **giá trị phân bổ phục vụ lab**. Trong SAP thực tế cần đọc **product costing, valuation, apportionment structure, settlement và FI documents** để xác nhận công thức ghi sổ; giá nhập kho có thể dùng standard price và variance xử lý cuối kỳ. Không tự đặt số tài khoản hoặc giả định tiền thuế.

### 11.2. Đối chứng thay trọng số sang 2:1

Đây là **nhánh thử độc lập**, không cộng với phân bổ 3:1:

```text
Chi phí ròng vẫn = 12.000.000 đồng

Trọng số A:B = 2:1
SP-A = 12.000.000 × 2/3 = 8.000.000 đồng
SP-B = 12.000.000 × 1/3 = 4.000.000 đồng
Check: 8.000.000 + 4.000.000 = 12.000.000 đồng

Đơn giá minh họa:
  A = 8.000.000 / 600 = 13.333,333... đồng/kg
  B = 4.000.000 / 300 = 13.333,333... đồng/kg
```

Nếu áp dụng trọng số 2:1, A1/A2 có thể mang giá trị tỷ lệ khác trong mô hình phân bổ; **không đồng thời ghi A 9 triệu/B 3 triệu và A 8 triệu/B 4 triệu**. Reviewer cần xem version/approval của apportionment rule và kiểm tra rounding theo currency/pricing unit; không áp đặt phép chia thập phân vô hạn vào chứng từ SAP không có rounding.

## 12. Lỗi thử 1 — thiếu phiếu nhập phụ phẩm PP-20

Bối cảnh chủ động **bỏ phiếu nhập PP-20** để tạo lỗi. Những output được hệ thống giải thích lúc đó chỉ còn:

```text
SP-A 600 kg + SP-B 300 kg + hao hụt 40 kg
= 940 kg

Tổng nạp = 1.000 kg
Khoản chưa giải thích = 1.000 − 940 = 60 kg

Phụ phẩm lẽ ra phải ghi nhận = PP-20 60 kg
Giá trị giảm chi phí lẽ ra có = 60 × 10.000
                             = 600.000 đồng
```

### 12.1. Hai hệ quả khác nhau phải kiểm tra

1. **Chênh khối lượng:** thiếu một **receipt item PP-20 60 kg**, nhưng **không có nghĩa thiếu 60 kg SP-A hoặc SP-B**. Tổng SP-A vẫn **600**, SP-B vẫn **300** nếu đã ghi đủ hai đồng sản phẩm.
2. **Chênh giá trị:** chưa có hoặc chưa xác nhận **khoản giảm 600.000 đồng** từ phụ phẩm. Khi chưa hạch toán khoản này, chưa thể chốt phân bổ ròng **12.000.000** như đã duyệt.

Nếu một phương pháp tính sai cứ phân bổ **12.600.000** toàn bộ cho A/B theo 3:1 mà không trừ phụ phẩm, số tính sai sẽ là **A 9.450.000, B 3.150.000** — cao hơn phương án đúng **450.000** và **150.000**, tổng **600.000**. Đây là **phép minh họa rủi ro phân bổ thiếu byproduct credit**, không phải khẳng định hệ thống SAP thực tế đã tạo hai dòng sai đó.

### 12.2. Các bước xử lý hợp lệ

1. Xác minh **physical/batch record PP-20 60 kg** và rằng chứng từ GR phụ phẩm **thật sự thiếu**, không chỉ thiếu trong report variant.
2. Tìm material document source/receipts khác cùng ME-20 để **loại nguy cơ đã ghi một lần** rồi retry thành hai lần.
3. Hoàn tất **đúng phiếu nhập PP-20** theo quy trình được phê duyệt, không tạo receipt SP-A/SP-B bổ sung và không thay quantity A1/A2/B1.
4. Đối chiếu lại: **600 + 300 + 60 + 40 = 1.000 kg**.
5. Kiểm tra giá trị phụ phẩm **600.000 đồng** đã được nhận diện theo costing design, và **12.600.000 − 600.000 = 12.000.000** còn để phân bổ.
6. Lưu before/after, GI/GR references, posting date, actual accounting/CO docs và reviewer sign-off.

**Không sử dụng journal FI thủ công 600.000 để thay cho phiếu nhập thiếu** nếu nghiệp vụ yêu cầu material receipt; làm vậy có thể khiến khối lượng 60 kg vẫn không giải thích được và gây lệch MM–FI.

## 13. Lỗi thử 2 — nhập nhầm 200 kg vào A1 thay A2

Lỗi này **độc lập** với thử thiếu PP-20, trừ khi có chỉ thị chạy tổ hợp đặc biệt. Giả định các GR output SP-A ban đầu bị ghi:

| Lô | Đúng theo ca | Bị nhập nhầm | Sai lệch |
| --- | ---: | ---: | ---: |
| **A1** | **400 kg** | **600 kg** | **+200 kg** |
| **A2** | **200 kg** | **0 kg** | **−200 kg** |
| **Tổng SP-A** | **600 kg** | **600 kg** | **0 kg** |

**Nguy cơ:** mass balance theo material **SP-A 600 kg vẫn bằng nhau**, nhưng 200 kg phải chờ QM lại nằm sai ở A1 **đã đạt**. Hệ thống có thể báo **tồn khả dụng 900 kg** thay vì **700 kg** nếu mặc nhiên cả A1 600 và B1 300 đều được phép dùng. Vì vậy QA không thể chỉ so **tổng SP-A** rồi cho Pass.

### 13.1. Sửa qua chứng từ, không sửa trực tiếp batch quantity

1. Xác định **GR document/year/item** đã đưa nhầm **200 kg vào A1** và **chưa có A2 đúng**.
2. Kiểm tra lô A1 đã bị **xuất hoặc sử dụng downstream** hay chưa. Nếu đã sử dụng, cần phân tích impact genealogy, blocking/quarantine và thứ tự correction.
3. Thực hiện **reversal/cancellation hợp lệ cho chính dòng sai 200 kg**, được phê duyệt và có reference. Không đảo cả receipt **A1 400 kg đúng**.
4. Ghi lại **200 kg SP-A vào batch A2**, tạo/ghép inspection lot và trạng thái **chờ QM** đúng thiết kế.
5. Recheck **A1 400 + A2 200 = SP-A 600 kg**, **B1 300**, PP-20 60, loss40; tổng mass balance 1.000.
6. Kiểm tra FI/CO value postings có **reversal/repost** tương ứng, không nhân đôi SP-A valuation hoặc cost allocation.
7. Reviewer xác minh **A2 không khả dụng trước usage decision**, genealogy A2 đã có mối liên hệ ME-20/NL-40, và các documents sai được giữ audit trail.

**Không tạo thêm 200 kg A2 khi vẫn để A1 600 kg.** Cách đó tạo **SP-A 800 kg**, output vật chất **1.160 kg** nếu PP-20 vẫn 60 và SP-B 300, và mass balance trở nên sai rõ rệt (**600 + 200 + 300 + 60 + 40 = 1.200 kg** khi tính A1 600/A2 200/B1 300/PP20 60/loss40). Phải đảo **đúng 200 kg sai**, rồi mới repost.

> **Kiểm tra số học:** nếu A1 bị ghi 600 và A2 được ghi thêm 200 mà không đảo, output và hao hụt cộng lại là **600 + 200 + 300 + 60 + 40 = 1.200 kg**, vượt input 1.000 kg **200 kg**. Do đó không dùng phép cộng 1.160 kg để đánh giá mass balance; **1.160 kg** chỉ là tổng **hàng nhập kho** 600+200+300+60, chưa cộng 40 kg hao hụt.

## 14. Phối tiếp lô A3 từ hai lô cha A1 và A2

Bối cảnh có nhánh thử **phối 50 kg A1 + 30 kg A2 thành A3 80 kg**, trong đó cả **hai lô cha** phải được ghi trong genealogy.

**Điều kiện an toàn để chạy nhánh này:** thực hiện **sau khi A2 đạt và được QM giải phóng**, hoặc theo một **quy trình rework có kiểm soát, được QM phê duyệt** và được thiết kế riêng. Không được rút 30 kg A2 từ tồn chờ QM cho một công đoạn sản xuất thông thường nếu chưa có thẩm quyền. Để không phải bổ sung dữ kiện ngoài tình huống, **bài lấy nhánh A3 sau khi A2 đã release**.

### 14.1. Đối chiếu lượng trước/sau phối A3

| Lô / vật tư | Trước phối | Xuất/nạp cho A3 | Nhập mới từ phối | Sau phối |
| --- | ---: | ---: | ---: | ---: |
| **SP-A / A1** | 400 kg | **−50 kg** | 0 | **350 kg** |
| **SP-A / A2** | 200 kg | **−30 kg** | 0 | **170 kg** |
| **SP-A / A3** | 0 kg | 0 | **+80 kg** | **80 kg** |
| **SP-B / B1** | 300 kg | 0 | 0 | **300 kg** |
| **Tổng đồng sản phẩm** | **900 kg** | **−80 kg** | **+80 kg** | **900 kg** |

```text
A3 output = 50 kg (A1) + 30 kg (A2) = 80 kg
A1 remaining = 400 − 50 = 350 kg
A2 remaining = 200 − 30 = 170 kg

SP-A quantity after re-mix
  = 350 + 170 + 80
  = 600 kg

Total co-products after re-mix
  = 600 SP-A + 300 SP-B
  = 900 kg
```

Lô **A3 80 kg** là **chuyển hóa/ghi nhận từ 80 kg đã có**, không phải **80 kg đồng sản phẩm sản xuất thêm từ ME-20**. Khi đo yield gốc ME-20, vẫn giữ **SP-A 600 + SP-B 300**. Không ghi **900 + 80 = 980 kg**.

### 14.2. Bằng chứng hai lô cha

- Goods issue/reference cho **A1 50 kg**.
- Goods issue/reference cho **A2 30 kg** với trạng thái được phép dùng tại thời điểm thực tế.
- Chứng từ hoạt động/lệnh phối **A3**, nếu được hệ thống thiết kế; không bịa mã order mới.
- Goods receipt **A3 80 kg**, cùng material/batch và plant theo thực tế.
- Genealogy query bắt đầu từ **A3** phải tìm được **cả A1 và A2**; query từ **NL-40** có thể đi qua ME-20 rồi tới A3 thông qua những lô cha.
- Stock report chứng minh **A1 350, A2 170, A3 80**, không double posting.

Nếu cần tính giá trị phân bổ để kiểm tra phụ trong ca **chỉ có chuyển lượng, không có hao hụt/chi phí phát sinh thêm**, đơn giá phân bổ SP-A là 15.000 đồng/kg, nên 50 kg A1 tương ứng **750.000 đồng**, 30 kg A2 **450.000 đồng**, cộng **1.200.000 đồng** chuyển sang A3. Đây là **giả định tính theo giá phân bổ của bài**, không phải chỉ thị ghi bút toán FI hay khẳng định SAP luôn định giá hoạt động phối lại bằng công thức này.

## 15. Chẩn đoán khi genealogy thiếu hoặc ghi sai lô

| Triệu chứng | Giả thuyết | Chứng cứ và cách phân biệt |
| --- | --- | --- |
| A2 200 kg có trong stock nhưng không hiện relation tới ME-20 | Output GR không nối process order hoặc genealogy report thiếu scope | Material document, order reference, batch where-used, filter plant/date |
| A1 có 600 kg, A2 không có | 200 kg bị ghi vào sai batch | GR items, batch determination, QM lot, reversal reference |
| NL-40 xuất 500 kg trên report | Query join một GI 250 kg tới hai outputs rồi cộng lặp | Đếm distinct material document items; đọc GI thực tế |
| A2 đã có inspection lot nhưng cho phép xuất dùng | Stock type/batch status hoặc authorization không chặn theo policy | Inspection lot status, UD, stock posting, movement/user |
| A2 chờ QM nhưng valuation 0 hoặc không khớp | Report chỉ lấy unrestricted, valuation scope/price khác | Stock by type, FI inventory, costing/apportionment |
| NL-39 được đề xuất dù hết hạn | SLED rule hoặc batch determination thiếu điều kiện | Batch master expiry, selection strategy, user decision |
| NL-41 được nạp khi chưa release | QM/batch status not enforced hoặc override không hợp lệ | Batch status, movement document, user/approval |
| Công thức vẫn dùng 200 kg NL-40 40% | Potency adjustment không được áp hoặc confirm theo planned cũ | CT-02, assay, PI sheet, 250.000g scale record |
| Phiếu cân 250.000g thành 250.000kg | Sai conversion/decimal separator giữa cân–MES–SAP | Payload UoM, conversion master, GI actual |
| PP-20 vật lý 60kg nhưng kho không có | GR phụ phẩm thiếu, interface lỗi, wrong plant/stock type | GR history, message/queue, inventory report |
| PP-20 receipt có nhưng credit 600k chưa phản ánh | Costing/config/settlement chưa đúng mốc hoặc report scope | Cost object, byproduct valuation, settlement status |
| A3 thấy A1 nhưng thiếu A2 | Chứng từ GI A2 không mang batch/reference hoặc query thiếu branch | Document flow 50+30, genealogy, batch where-used |
| A2 vừa release đã bị cộng thêm 200kg thành sản lượng mới | Nhầm stock-type transfer/UD với production GR | Inventory movement type, GR vs transfer, order yield |
| Co-product value A+B bị tổng lên 12,6m thay vì 12m | Không ghi credit phụ phẩm hoặc phân bổ sai rule | PP20 receipt, 600k credit, apportionment version |
| Mass balance 1.000kg khớp nhưng chất lượng vẫn sai | Total-only validation bỏ qua batch split/quality status | Kiểm A1 400/A2 200/B1 300, QM UD, trace keys |

Nếu lỗi do integration/MES, Functional cung cấp **batch, process-order reference, số cân, message ID/timestamp, expected 250 kg**, còn technical team kiểm tra message, mapping, process instruction và duplicate/idempotency. **Không reprocess mù** có thể làm xuất nguyên liệu hai lần hoặc tạo receipt bổ sung.

## 16. Đối chiếu PP-PI ↔ QM ↔ MM ↔ CO/FI

### 16.1. Ma trận chứng cứ theo phân hệ

| Phân hệ | Kết quả cần đối chiếu | Chứng cứ phù hợp |
| --- | --- | --- |
| **PP-PI** | CT-02 hiệu lực, mẻ ME-20, phases/confirmations, order components, yield 600/300, byproduct60, loss40 | Process order, master recipe, process instructions/messages |
| **MM-IM / batch management** | GI 250kg NL-40 và 750kg nước, GR A1/A2/B1/PP20, batch transfers/reversals | Material documents, batch master, stock reports |
| **QM** | NL-40 pass, NL-39 expired, NL-41 unapproved; A1/B1 pass, A2 pending rồi release khi đạt | Inspection lots, results, UD, stock posting/batch status |
| **Product Costing / CO** | Mẻ gross12,6m, byproduct credit0,6m, net12m, apportionment3:1 | Cost object line items, apportionment rule, settlement/variance reports |
| **FI** | Material/production postings đúng ledger/currency/kỳ theo valuation design; không đếm trùng byproduct | Accounting documents, inventory/byproduct/consumption accounts |
| **MES/PI integration** | 250.000g thành250kg, confirmations đúng một lần, batch references đầy đủ | Weighing record, message IDs, queue/log và timestamps |

Không dùng **một số total G/L** để kết luận batch genealogy đã đúng. G/L có thể khớp 12,6 triệu dù A2 bị nhập nhầm vào A1; đó là lý do kiểm thử phải bao gồm **material + batch + QM + FI/CO**, không chỉ số tiền.

### 16.2. Dòng chi phí minh họa theo chức năng

```text
Chi phí cần giải thích trong ME-20:
  Chi phí mẻ gộp (theo đề)                 12.600.000
  Trừ giá trị phụ phẩm PP-20                 −600.000
  -------------------------------------------------
  Giá trị ròng phân bổ SP-A/SP-B           12.000.000

Phân bổ theo 3:1:
  SP-A                                     9.000.000
  SP-B                                     3.000.000
  Tổng                                    12.000.000

Check total:
  9.000.000 + 3.000.000 + 600.000
  = 12.600.000
```

**Không quy định cụ thể Nợ/Có cho từng tài khoản trong phần này** khi chưa có valuation method, price control, ledger/CO-PA settlement và account determination của môi trường. Đọc **chứng từ hạch toán thực** và đối chiếu value bridge; công thức 3:1 là **giả định phân bổ đã phê duyệt của tình huống**, không phải một thiết lập SAP mặc định.

### 16.3. Giải thích chất lượng khác với hao hụt và phế phẩm

- **A2 200 kg pending QM:** vẫn là **đồng sản phẩm đã sản xuất**, không phải scrap 200 kg.
- **40 kg hao hụt:** được ghi riêng trong mass balance, không nhập stock; không tự tính là stock QI.
- **PP-20 60 kg:** là **phụ phẩm có giá trị thu hồi**, không được biến thành hao hụt 60 kg.
- **A1/B1:** đạt kiểm và khả dụng theo ca, không cần cộng thêm khi A2 được release.
- Nếu có **scrap/rework** trong các nhánh khác của NM-06, giữ độc lập; không mang số lượng của **MO-06** vào ME-20.

## 17. Mẫu working paper cho mẻ ME-20

```text
RECON_ID: NM-06-ME20-BATCH-GENEALOGY
PRACTICE_CONTEXT_ID: nha-may
Plant/site: NM01
Business date: 20/06/2026
Time zone: Asia/Ho_Chi_Minh
Process batch: ME-20
SAP process order number: <điền theo QA>
Master recipe: CT-02, valid since 18/06/2026

RAW MATERIALS
  NL-40: 250 kg, 40%, QC passed, expiry 30/06/2026
  Water: 750 kg
  Scale record: 250.000 g = 250 kg NL-40
  Rejected alternatives: NL-39 expired 19/06; NL-41 not approved
  Total input: 1.000 kg

MATERIAL OUTPUTS
  SP-A/A1: 400 kg, pass
  SP-A/A2: 200 kg, pending QM
  SP-B/B1: 300 kg, pass
  Byproduct PP-20: 60 kg, receipt required
  Process loss: 40 kg, no inventory receipt
  Total accounted: 1.000 kg
  Total co-products: 900 kg
  Co-products available before QM release: 700 kg
  Pending: 200 kg

COSTING BRIDGE
  Gross process cost: 12.600.000 VND
  Byproduct credit: 600.000 VND
  Co-product net: 12.000.000 VND
  Weight A:B = 3:1
  A = 9.000.000 VND / 600 kg
  B = 3.000.000 VND / 300 kg

BATCH TRACE LINKS
  NL-40 GI doc/year/item: <actual evidence>
  Water GI doc/year/item: <actual evidence>
  Process confirmation / process message: <actual evidence>
  A1 GR doc/year/item: <actual evidence>
  A2 GR doc/year/item: <actual evidence>
  B1 GR doc/year/item: <actual evidence>
  PP-20 GR doc/year/item: <actual evidence>
  QM A2 inspection lot + UD/stock status: <actual evidence>
  Accounting/CO evidence: <actual evidence>

CHECKS
  Input mass - accounted output: 0 kg
  SP-A batch sum: 400 + 200 = 600 kg
  A2 usable before release: 0 kg
  A2 usable after pass/release: 200 kg
  Byproduct receipt and value confirmed: Yes/No
  Wrong-batch or duplicate postings found: Yes/No
  Exception owner, correction and approval: <actual>
  Reviewer/date/sign-off: <actual>
```

**Bảng này là mẫu điền chứng cứ**, không phải báo cáo đã chạy trên SAP. Một dòng “đã pass” chỉ có giá trị khi có **document IDs, timestamp, filters, người thực hiện và trạng thái nghiệp vụ** thực tế kèm theo.

## 18. Ma trận kiểm thử UAT/SIT cho truy xuất lô ME-20

Mỗi ca phải được thực hiện trên **baseline/nhánh riêng hoặc reset bằng chứng từ hợp lệ**; không cộng lượng lỗi của một nhánh vào mẻ chính rồi so cùng expected. **Các mã batch, lượng và chi phí dưới đây giữ nguyên dữ kiện nha-may.**

| ID | Tình huống | Expected |
| --- | --- | --- |
| **TC01** | Xem recipe ngày20/06/2026 | **CT-02** hiệu lực từ **18/06**, đúng material/site |
| **TC02** | Công thức chuẩn 200kg 50% +800kg nước | 100kg hoạt chất, tổng1.000kg |
| **TC03** | Đổi thực tế sang NL-40 40% | **250kg NL-40 +750kg nước**, 100kg hoạt chất |
| **TC04** | Nạp 200kg NL-40 40% như công thức chuẩn | Chỉ có80kg hoạt chất; fail điều kiện potency |
| **TC05** | Nạp 250kg NL-40 +800kg nước | Tổng1.050kg, **vượt bồn50kg**; không chấp thuận |
| **TC06** | Phiếu cân 250.000g | Quy đổi đúng **250kg**, không thành250.000kg |
| **TC07** | Chọn NL-40 ngày20/06 | Lô đã đạt QM, chưa hết hạn 30/06 |
| **TC08** | Thử chọn NL-39 | Hết hạn19/06, không dùng theo rule |
| **TC09** | Thử chọn NL-41 | Chưa được duyệt, không dùng |
| **TC10** | Xuất nguyên liệu vào ME-20 | Có **một** GI 250kg NL-40 đúng batch/order |
| **TC11** | Xuất nước vào ME-20 | 750kg nước đúng reference/UoM |
| **TC12** | MES gửi lại cùng phiếu cân/process message | Không double GI/batch quantity; log idempotency |
| **TC13** | Tạo SP-A/A1 GR | **400kg** đúng batch và ME-20 |
| **TC14** | Tạo SP-A/A2 GR | **200kg** batch riêng A2, QM pending |
| **TC15** | Tạo SP-B/B1 GR | **300kg** và QM đạt |
| **TC16** | Tạo PP-20 receipt | **60kg** phụ phẩm có reference ME-20 |
| **TC17** | Ghi loss của mẻ | **40kg**, không phải GR vào kho |
| **TC18** | Mass balance full | 250+750 =600+300+60+40 =1.000kg |
| **TC19** | Đếm hàng thực nhập kho | 900 đồng sản phẩm +60 phụ phẩm =**960kg** |
| **TC20** | Đếm đồng sản phẩm available trước QM release | A1 400+B1 300 =**700kg**, A2 pending200 |
| **TC21** | Thử xuất A2 khi chờ QM | Không được dùng theo policy; phản ánh stock/batch control |
| **TC22** | A2 đạt kiểm/UD release | Available đồng sản phẩm tăng **700→900kg**, không tạo GR200 mới |
| **TC23** | A2 không đạt kiểm trong nhánh âm tính | Không auto release; giữ kiểm soát/chuyển xử lý theo policy |
| **TC24** | Truy xuôi NL-40 | Thấy GI NL-40→ME-20→A1/A2/B1/PP-20 |
| **TC25** | Truy ngược A2 | Thấy GR A2→ME-20→NL-40 250kg và nước750kg |
| **TC26** | Report lặp NL-40 theo từng output | Không cộng GI250 nhiều lần; check distinct document items |
| **TC27** | Chi phí mẻ và phụ phẩm | 12,6m − 0,6m =**12m** |
| **TC28** | Phân bổ chi phí trọng số3:1 | SP-A **9m**, SP-B **3m** |
| **TC29** | Kiểm tra đơn giá phân bổ | A **15.000đ/kg**, B **10.000đ/kg** |
| **TC30** | Đánh giá value của A2 pending | A2 **3m** trong mô hình phân bổ, không bị giảm về0 do QM |
| **TC31** | Thử thay trọng số thành2:1 trong nhánh riêng | A **8m**, B **4m**, net12m |
| **TC32** | Bỏ phiếu nhập PP-20 | Tổng giải thích **940kg**, thiếu **60kg** và credit **600k** |
| **TC33** | Bổ sung đúng receipt PP-20 thiếu | Mass balance0; không tăng A1/A2/B1 |
| **TC34** | Reprocess PP-20 receipt đã tồn tại | Kiểm soát duplicate; không ghi PP-20 thành120kg |
| **TC35** | Nhập nhầm200kg vào A1 | A1 **600**, A2 **0**, SP-A total600 nhưng batch/QM sai |
| **TC36** | Correction nhập nhầm200kg A1→A2 | Reverse đúng receipt200, repost A2; A1 400/A2 200 |
| **TC37** | Ghi thêm A2 200 mà không reverse A1 | Phát hiện SP-A thành800, mass balance vượt input **200kg** |
| **TC38** | Phối A3 trước khi A2 được release | Không dùng A2 pending cho hoạt động thường |
| **TC39** | Phối A3 sau khi A2 release | GI **50kg A1 +30kg A2**, GR **80kg A3** |
| **TC40** | Truy genealogy từ A3 | Phải có **cả A1 và A2** là lô cha |
| **TC41** | Đối chiếu tồn sau phối A3 | A1 **350**, A2 **170**, A3 **80**, B1 **300** |
| **TC42** | Cộng A3 như sản lượng mới ME-20 | Fail: tổng đồng sản phẩm vẫn **900kg** |
| **TC43** | A2 được release sau phân bổ chi phí | Không cộng lại **3m** vào gross/net cost |
| **TC44** | FI/CO value đúng nhưng batch A2 sai | Không cho Pass genealogy chỉ vì tổng12,6m khớp |
| **TC45** | Batch genealogy thiếu reference material doc | Yêu cầu bổ sung source/target links, không kết luận bằng tên lô |
| **TC46** | Đóng bài ME-20 | Có mass balance, batch trace, QM, costing, correction evidence và reviewer |

**Đối tượng kiểm thử của TC32/TC35/TC39 phải tách bản sao hoặc được khôi phục về trạng thái hợp lệ.** Ví dụ nếu đồng thời để **PP-20 thiếu**, **A1 sai** và **A3 đang phối**, kết quả mass balance/available của từng ca riêng không còn nguyên dạng; không được vô tình cộng dồn các ca độc lập.

### 18.1. Mẫu test case kiểm tra A2 chờ QM

```text
TEST_ID: TC14 + TC20 + TC21
PROCESS: ME-20, SP-A output batch A2
SITE / DATE: NM01 / 20/06/2026
PRECONDITION:
  Input consumed NL-40 250kg, water750kg
  A1 received400kg, A2 received200kg, B1 received300kg
  Inspection process A2 has not released stock

ACTION:
  1. Display batch A2 and its production/GR reference.
  2. Display associated inspection lot/UD and stock/batch status.
  3. Compare available co-product stock excluding A2.
  4. Try approved negative-test issue of A2 without QM release.

EXPECTED:
  A2 produced = 200kg
  A2 usable before QM release = 0kg
  Available co-products = A1 400 + B1 300 = 700kg
  Negative use case cannot bypass approved QM control
  A2 remains traceable to ME-20 and NL-40

EVIDENCE:
  Material doc/year/item, batch A2, inspection lot,
  status/usage decision, stock report selection, operator, timestamp
RESULT: <PASS / FAIL / BLOCKED, fill after actual execution>
```

### 18.2. Mẫu test case missing byproduct

```text
TEST_ID: TC32 + TC33
PRECONDITION:
  A1 400kg, A2 200kg, B1 300kg already recorded
  Process loss 40kg recorded
  Byproduct PP-20 GR intentionally omitted in test branch

EXPECTED BEFORE FIX:
  Accounted mass = 600 +300 +40 =940kg
  Missing receipt =60kg PP-20
  Missing byproduct credit =600.000đ

CORRECTIVE ACTION:
  Verify no existing PP-20 material receipt
  Create correct approved receipt 60kg, reference ME-20
  Do not increase A1, A2, B1

EXPECTED AFTER FIX:
  600 +300 +60 +40 =1.000kg
  PP-20 value =60×10.000=600.000đ
  Co-product net for 3:1 allocation =12.000.000đ
EVIDENCE: <material doc, order, value/CO report, reviewer>
```

## 19. Bài luyện độc lập theo dữ kiện ME-20

Đây là **ba câu hỏi riêng**, cùng dựa trên baseline **ME-20**; chỉ thực hiện từng biến thể khi baseline đúng và không gộp lỗi.

### 19.1. Đề bài

**Câu A — xác minh potency và giới hạn bồn:** Với mẻ 1.000 kg cần 100 kg hoạt chất, NL-40 thực tế 40%, hỏi lượng NL-40 và nước. Giải thích vì sao không dùng NL-39/NL-41 ngày20/06. Quy đổi phiếu cân 250.000g.

**Câu B — tình trạng QM và mass balance:** Từ A1 400kg pass, A2 200kg pending, B1 300kg pass, PP-20 60kg và hao hụt40kg, tính tổng mass balance, đồng sản phẩm available trước và sau khi QM release A2. Nếu chỉ thiếu receipt PP-20 thì báo thiếu lượng/giá trị bao nhiêu?

**Câu C — genealogy sau phối:** Chỉ khi A2 được phép dùng, phối 50kg A1 với30kg A2 thành80kg A3. Hỏi lượng còn ở A1/A2/A3, tổng SP-A và cách truy hai lô cha. Nếu trước đó 200kg đã bị nhập sai vào A1, nêu bước sửa trước khi chạy phối.

### 19.2. Đáp án tự đối chiếu

**A.** NL-40 **250kg** (250×40%=100kg hoạt chất); nước **750kg**; tổng **1.000kg** đúng sức chứa. Phiếu cân **250.000g =250kg**. NL-39 hết hạn **19/06** và NL-41 chưa duyệt, trong khi NL-40 còn hạn đến **30/06** và đã đạt QM tại **20/06**; CT-02 có hiệu lực từ **18/06**.

**B.** Sản lượng đồng sản phẩm **600+300=900kg**, cộng phụ phẩm **60kg** và hao hụt **40kg** thành **1.000kg**, khớp input. Trước A2 release: A1 400 + B1 300 = **700kg available** và A2 **200kg pending**. Sau A2 release: **900kg available**. Bỏ PP-20 receipt: chỉ giải thích **940kg**, thiếu **60kg phụ phẩm** và khoản giảm chi phí **600.000đ**.

**C.** Sau phối: **A1 350kg**, **A2 170kg**, **A3 80kg**, SP-A vẫn **600kg**; B1 vẫn300kg, tổng đồng sản phẩm vẫn900kg. A3 phải có **hai goods issue/batch references 50kg A1 và30kg A2**, kèm receipt80kg. Nếu A1 bị ghi thừa200 và A2 thiếu200, phải **reverse đúng receipt thừa200 của A1 rồi repost A2 200** theo thẩm quyền, xác nhận QM release trước khi phối.

## 20. Điều kiện nghiệm thu và bàn giao hồ sơ truy xuất

Một bộ hồ sơ SAP_FUNCTIONAL về ME-20 chỉ được đánh dấu **đạt** nếu:

1. **Đầu vào**: NL-40 **250kg 40%**, nước **750kg**, hoạt chất **100kg**, giới hạn bồn **1.000kg**; CT-02 hiệu lực từ **18/06**; NL-39/NL-41 không được sử dụng.
2. **Mass balance**: **A1 400 + A2 200 + B1 300 + PP-20 60 + loss40 =1.000kg** và từng dòng có source/target references; không tạo batch tồn kho cho 40kg hao hụt.
3. **Genealogy**: truy **NL-40 → ME-20 → A1/A2/B1/PP-20** và ngược từ **A2** về process order/input; không đếm GI250kg nhiều lần do nhiều output batches.
4. **QM**: A2 **200kg chờ kiểm** và available đồng sản phẩm **700kg** cho đến khi có kết quả/UD release; sau release available **900kg**, không nhân đôi GR hoặc giá trị.
5. **Costing**: phụ phẩm **600.000đ** được ghi nhận; chi phí ròng **12.000.000đ**, A **9.000.000đ** và B **3.000.000đ** theo 3:1, không lẫn với nhánh 2:1 và không cộng giá trị A2 hai lần.
6. **Thử sai**: phát hiện thiếu PP-20 receipt **60kg/600k**, sửa đúng phiếu; phát hiện A1 bị nhập thừa **200kg** và A2 thiếu **200kg**, đảo/chỉnh chứng từ có approval, không phá audit trail.
7. **Lô A3**: chỉ tạo sau khi A2 được phép sử dụng; truy đủ **50kg A1 +30kg A2 →80kg A3**, còn A1 **350kg**, A2 **170kg**, SP-A tổng **600kg**.
8. **Bằng chứng liên phân hệ**: lưu batch master, recipe/production version, process-order/phase, phiếu cân, material documents, inspection lot/UD, stock type, byproduct accounting/cost object, value reconciliation, ticket và sign-off.
9. **Quản trị quyền và version**: mọi correction/reversal có chứng từ, người duyệt, timestamp và recheck; không chỉnh trực tiếp database, không tự cho pass A2, không reprocess duplicate.
10. **Phạm vi nhất quán**: không cộng số liệu MO-06, lắp ráp MTO, PM hoặc PP/DS sang mẻ ME-20; báo cáo tính tại cùng **NM01/tháng06/2026**, đơn vị **kg/đồng**.

**Kết luận:** khả năng truy lô trong sản xuất theo mẻ không chỉ là biết “mẻ này nhập bao nhiêu thành phẩm”. Cần chứng minh **lô nguyên liệu nào được phép nạp, cân đúng hoạt chất, mẻ nào đã tiêu hao, từng lô đầu ra thuộc mẻ nào, lô nào đang chờ QM, giá trị phụ phẩm được hạch toán ra sao, và một lô phối sau có thể truy được tất cả lô cha**. Trường hợp ME-20 cho thấy **tổng khối lượng có thể khớp nhưng traceability vẫn sai** nếu 200kg A2 bị nhập nhầm A1; vì vậy **batch lineage và trạng thái QM phải được kiểm chứng độc lập với tổng lượng và tổng chi phí**.
