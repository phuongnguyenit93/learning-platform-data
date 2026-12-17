# Kiểm chứng cơ sở phân bổ chi phí giữa các đầu ra và đối chiếu số dư trên lệnh

## 1. Mục tiêu: biết vì sao mỗi đầu ra gánh một phần chi phí

Trong **SAP PP-PI (Process Manufacturing)**, một mẻ có thể cùng lúc tạo ra **nhiều đồng sản phẩm (co-products)**, **phụ phẩm (by-products)** và một phần **hao hụt**. Nếu chỉ xem một con số tổng trên process order, người dùng không biết chi phí được phân bổ đúng cho từng đầu ra chưa, khoản thu hồi phụ phẩm có được ghi giảm chi phí hay không, và số dư còn lại trên lệnh là **chi phí chưa được đối ứng**, **WIP**, **variance** hay chỉ do chứng từ hàng hóa chưa post.

Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI** của năng lực **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics trên SAP; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ. Trọng tâm ở đây là **kiểm chứng cơ sở phân bổ chi phí giữa các đầu ra và đối chiếu số dư process order** — không phải chỉ nhập một tỷ lệ vào cấu hình rồi coi kết quả là đúng.

Sau bài học, người học có thể:

1. Nhận diện **co-product, by-product, hao hụt và tồn chờ kiểm** trong cùng một mẻ; tránh đếm lặp sản lượng.
2. Phân biệt **chi phí phát sinh trên lệnh**, **giá trị thu hồi phụ phẩm**, **chi phí ròng cần phân bổ**, **giá trị hàng nhập kho** và **số dư/variance của lệnh**.
3. Kiểm chứng **apportionment structure, equivalence numbers hoặc cơ sở chia chi phí đã duyệt** theo đúng kiểu trọng số, cấp sản phẩm, kỳ và phạm vi.
4. Tính lại phân bổ 3:1 và phương án thử 2:1 bằng số liệu mẻ **ME-20** của tình huống **nha-may**, không thay đổi tổng chi phí của mẻ.
5. Truy process order → nguyên liệu/phiếu cân → xác nhận pha → GR sản phẩm/phụ phẩm → QM → CO/FI, nhận biết thiếu chứng từ, gán nhầm lô và số dư bất thường.
6. Thiết kế SIT/UAT có bằng chứng từ **cấu hình, master data, tài liệu nguồn, giá trị phân bổ và reconciliation**.

> **Nguồn dữ liệu học tập:** Ca **nha-may / NM-06**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Trong bài này chỉ dùng **nhánh phối trộn ME-20**; các nhánh lắp ráp MO-06, bán theo đơn, kho thành phẩm, bảo trì và lịch hữu hạn là **những tình huống độc lập**. Không cộng chi phí, số lượng hoặc phế phẩm của những nhánh đó vào ME-20. Mọi mã và số tiền trong ca là giả lập; **bỏ qua thuế**.

## 2. Phân biệt đầu ra và lớp giá trị kế toán

### 2.1. Đồng sản phẩm, phụ phẩm và hao hụt có bản chất khác nhau

| Nhóm | Cách hiểu trong mẻ | Ý nghĩa khi kiểm tra giá thành |
|---|---|---|
| **Co-product / đồng sản phẩm** | Nhiều đầu ra có giá trị kinh tế chính, được sản xuất đồng thời từ một quá trình chung | Chi phí chung được **phân bổ theo cơ sở đã duyệt** cho từng đồng sản phẩm |
| **By-product / phụ phẩm** | Đầu ra thứ yếu phát sinh cùng quá trình, có thể thu hồi giá trị theo chính sách | Trong mô hình bài, **giá trị thu hồi được ghi giảm** chi phí chung trước khi chia cho co-products |
| **Loss / hao hụt** | Lượng nguyên liệu không trở thành một đầu ra lưu kho | Cần có lượng giải thích/báo cáo; **không tạo thêm một material receipt giả** |
| **Stock chờ QM** | Sản phẩm đã hình thành nhưng chưa được phép sử dụng theo trạng thái chất lượng | Có thể vẫn **nằm trong lượng sản xuất và cơ sở phân bổ**, dù chưa là *available stock* |
| **Stock đạt/khả dụng** | Lượng đã thỏa điều kiện chất lượng và vị trí tồn cho mục đích sử dụng | Phục vụ planning/giao hàng; **không mặc nhiên bằng tổng produced quantity** |

Trong ca ME-20, **SP-A** và **SP-B** là hai đồng sản phẩm; **PP-20** là phụ phẩm có giá trị thu hồi; **40 kg hao hụt** không nhập kho. Hai lô SP-A được phân biệt theo chất lượng: **A1 đạt 400 kg**, **A2 chờ kiểm 200 kg**; **B1 đạt 300 kg**. Trạng thái A2 không làm SP-A biến thành một loại đồng sản phẩm khác.

Một số thiết kế SAP cho by-product sử dụng dòng **số lượng âm trong BOM/recipe hoặc cơ chế ghi giảm chi phí**; các hệ thống khác triển khai cách posting/valuation riêng. Không kết luận phương án đang dùng chỉ từ tên material hoặc dấu âm trên một bảng mà chưa đọc **cấu hình và chứng từ**.

### 2.2. Năm con số tuyệt đối không trộn vào một

| Tên | Câu hỏi nó giải đáp | Ví dụ ME-20 |
|---|---|---|
| **Gross actual/common batch cost** | Đã phát sinh bao nhiêu chi phí trong phạm vi của mẻ? | **12.600.000 đồng** |
| **By-product recovery credit** | Bao nhiêu giá trị phụ phẩm được ghi giảm theo cơ chế đã chọn? | **60 kg × 10.000 = 600.000 đồng** |
| **Net joint cost for allocation** | Sau khi ghi giảm phụ phẩm, bao nhiêu chi phí cần chia cho đồng sản phẩm? | **12.000.000 đồng** |
| **Allocated co-product cost** | SP-A/SP-B nhận mỗi phần bao nhiêu theo tỷ trọng được duyệt? | SP-A **9.000.000**, SP-B **3.000.000 đồng** |
| **Process-order residual** | Còn bao nhiêu trên lệnh sau các debit, credit, WIP, variance, settlement postings thực tế? | **Phải đọc chứng từ và giai đoạn xử lý**, không lấy 12 triệu làm residual mặc định |

**Giá thành phân bổ để phân tích** chưa chắc bằng **giá trị đã hạch toán ngay khi GR**. Nhiều cấu hình nhập đồng sản phẩm theo **giá tiêu chuẩn/giá định giá**, sau đó xử lý chênh lệch tại period-end và settlement; vì vậy **phân bổ đúng 9/3 triệu** không tự chứng minh lệnh đã có số dư bằng 0.

### 2.3. Tại sao không chia chi phí ngay theo số kg?

Phân bổ tỷ lệ **3 phần cho SP-A, 1 phần cho SP-B** trong ca là **tỷ trọng của tổng chi phí ròng giữa hai nhóm sản phẩm**, không phải chỉ báo rằng **mỗi kg SP-A nặng 3 đơn vị trọng số còn mỗi kg SP-B nặng 1 đơn vị**. Hai cách diễn giải tạo kết quả khác nhau:

~~~text
ĐÚNG theo dữ kiện: share của cả nhóm A : cả nhóm B = 3 : 1
  => A nhận 3/4 của 12.000.000
  => B nhận 1/4 của 12.000.000

SAI nếu tự thay thành "weight 3/kg A và 1/kg B":
  600 kg A × 3 = 1.800 weighted kg
  300 kg B × 1 =   300 weighted kg
  => tỷ lệ nhóm thành 6:1, KHÔNG còn 3:1
~~~

Nếu cấu hình thực tế dùng **equivalence numbers ở cấp material/unit**, cần tính tổng \(\text{sản lượng}_i\times\text{hệ số}_i\) và chứng minh tỷ trọng **tổng** đúng 3:1. Với 600 kg A và 300 kg B, một ví dụ tương đương theo đơn vị **3 cho A, 2 cho B** sẽ tạo 1.800:600 = **3:1**; đây chỉ là phép minh họa công thức, **không phải hệ số đã được cung cấp hoặc phê duyệt trong ca**. Không tự nhập 3 và 2 làm master data khi chưa có thiết kế.

## 3. Chụp ngữ cảnh và dữ liệu của mẻ ME-20

### 3.1. Phân biệt recipe chuẩn và lượng thực cân

Trong ca **NM-06**, ngày **20/06/2026**, mẻ **ME-20** được phối theo **công thức CT-02**, có hiệu lực từ **18/06**. Mục tiêu giữ **100 kg hoạt chất** trong mẻ **1.000 kg**; bồn có giới hạn **1.000 kg**.

| Yếu tố | Công thức chuẩn tham chiếu | Lô thực tế được chấp thuận |
|---|---:|---:|
| Nồng độ nguyên liệu | **50%** | **NL-40: 40%** |
| Lượng nguyên liệu mang hoạt chất | **200 kg** | **250 kg** |
| Lượng hoạt chất tính ra | 200 × 50% = **100 kg** | 250 × 40% = **100 kg** |
| Lượng nước | **800 kg** | **750 kg** |
| **Tổng đầu vào** | **1.000 kg** | **1.000 kg** |
| Sức chứa bồn | **1.000 kg** | **1.000 kg** |

Như vậy thay nguyên liệu 50% bằng **NL-40 40%** đòi điều chỉnh **tăng 50 kg nguyên liệu cô đặc, giảm 50 kg nước** để giữ cùng lượng hoạt chất và cùng tổng mẻ. Không dùng 200 kg của công thức chuẩn với NL-40, vì 200 × 40% chỉ có **80 kg hoạt chất**, thấp hơn mục tiêu.

Kiểm tra lô:

- **NL-40:** nồng độ 40%, còn hạn đến **30/06/2026**, đã đạt kiểm nghiệm tại ngày phối **20/06**; đây là lô được phép sử dụng.
- **NL-39:** hết hạn **19/06/2026**, không chọn cho lần phối ngày 20/06.
- **NL-41:** chưa được duyệt chất lượng, không chọn dù có thể còn số lượng.
- Phiếu cân thực tế **250.000 g** phải đổi đúng thành **250 kg**; cần lưu cả **đơn vị trên phiếu cân và đơn vị nhập trong process order/phase confirmation**.

Các kiểm tra nguyên liệu và lô là điều kiện quan trọng của **chi phí**: một thay đổi quantity, UoM, nồng độ hoặc batch có thể thay đổi actual consumption/cost. Không có đơn giá NL-40 và nước trong practice nên **không tự suy tổng cost 12,6 triệu từ giá nguyên liệu**. Giá trị 12,6 triệu là **chi phí chung của mẻ đã được đưa ra** để phân bổ.

### 3.2. Khóa đầu ra của cùng mẻ

| Nhóm | Material/lô | Sản lượng ghi nhận | Trạng thái tại mốc đầu | Vai trò trong đối soát |
|---|---|---:|---|---|
| Đồng sản phẩm | **SP-A / A1** | **400 kg** | Đạt | Một phần SP-A 600 kg |
| Đồng sản phẩm | **SP-A / A2** | **200 kg** | **Chờ kiểm nghiệm** | Vẫn thuộc **lượng sản xuất SP-A** cho phân bổ trong mẫu |
| Đồng sản phẩm | **SP-B / B1** | **300 kg** | Đạt | Nhóm SP-B để phân bổ |
| Phụ phẩm | **PP-20** | **60 kg** | Có giá trị thu hồi | Credit **600.000 đồng** trong mô hình |
| Hao hụt | **Loss** | **40 kg** | Không nhập kho | Giải thích chênh khối lượng, không phải một co-product |
| **Tổng khối lượng đầu ra/hao hụt** | | **1.000 kg** | | Bằng tổng vật tư đầu vào |

Kiểm tra độc lập:

\[
600\text{ kg SP-A}+300\text{ kg SP-B}+60\text{ kg PP-20}
+40\text{ kg hao hụt}=1.000\text{ kg}.
\]

Hao hụt 40 kg **không phải stock** và không được nhận thêm 40 kg “sản phẩm khác” cho đẹp phương trình. SP-A 600 kg **bao gồm A2 200 kg** trước khi QM giải phóng; không ghi SP-A là 400 kg trong phần tính cost allocation của ca chỉ vì A2 đang chờ kiểm.

### 3.3. Gắn đúng phạm vi và không cộng nhầm nhánh độc lập

Tất cả quantity và cost trong bài liên quan **ME-20 tại NM01, tháng 06/2026, CT-02**. Không cộng chi phí vật tư/vòng G1, nhân công làm lại của **MO-06** vào mẻ; không cộng giá bán/giá vốn từ **SO-M6**, hoặc vật tư/nhân công bảo trì **PM-22** vào tổng 12,6 triệu. Nhánh lịch máy MX-01 không cung cấp quantity/cost production của ME-20 và không được dùng để tự tính overhead.

## 4. Cấu hình và dữ liệu chủ điều khiển cơ sở phân bổ

### 4.1. Các đối tượng PP-PI/CO phải truy được

| Lớp | Dữ liệu quan trọng | Bằng chứng cần lấy |
|---|---|---|
| **Process order** | Order number ME-20, plant NM01, material/output list, status, quantity, dates | Process order header, operations/phases, costing/settlement views |
| **Master recipe / production version** | Formula CT-02, effective date 18/06, operation/phase, BOM/material list | Recipe được chọn, valid-from/to, phê duyệt thay công thức |
| **Nguyên liệu và batch** | NL-40 40%, expiry, QM release, 250 kg; nước 750 kg | Batch master, usage decision, batch determination, goods issue/phiếu cân |
| **Co-product master** | SP-A, SP-B; co-product relevance, valuation/price, cost collector/object | Material data, quantity structure, account/valuation attributes |
| **By-product master** | PP-20; recovery valuation 10.000 đồng/kg trong bài | By-product indicator/movement hoặc valuation rule theo thiết kế |
| **Apportionment structure/rule** | Receiver products, weights 3:1, cấp áp dụng và hiệu lực | Structure/rule ID, version, configuration và approval |
| **Costing & CO** | Cost components/cost elements, actual cost 12,6 triệu, credits, variance, settlement rule | Process order cost line items, calculation/settlement logs |
| **FI/MM** | Material documents GI/GR, stock type, valuation area, G/L, ledger, fiscal period | Accounting document/reference, inventory valuation và GL lines |
| **QM** | Inspection lots/usage decision SP-A A1/A2 và SP-B B1 | Trạng thái available vs under inspection, quyết định release |

Trong SAP PP-PI, các cơ chế **co-product cost apportionment** có thể dùng **apportionment structure/equivalence numbers** và **settlement rules**, gắn với material/production structure/process order tùy phiên bản, kết cấu và cách triển khai. Trên S/4HANA có thể dùng báo cáo/ứng dụng khác với SAP GUI cổ điển. Người kiểm thử không đoán tên màn hình cấu hình chung cho mọi tenant; phải tìm đúng **rule đã được phê duyệt và rule mà lệnh ME-20 thực sự đang áp dụng**.

### 4.2. Cấp trọng số và thời điểm áp dụng

Trước khi ký PASS, cần trả lời:

1. **3:1 là tỷ trọng tổng cost của hai nhóm sản phẩm hay equivalence numbers trên từng kg?** Với ca này là **tỷ trọng nhóm 3:1**.
2. **Mẫu số gồm những đầu ra nào?** Chỉ **SP-A và SP-B**, sau credit PP-20; **không** đưa by-product và hao hụt vào mẫu số 3+1.
3. **Số lượng dùng chia đơn giá từng sản phẩm** là số đã sản xuất hay số được QM release? Ca quy định **600 kg SP-A, 300 kg SP-B**, kể cả A2 chờ kiểm.
4. **Rule có hiệu lực tại kỳ nào?** Phải đối chiếu effective date, costing version/period và snapshot trên lệnh.
5. **Cost 12,6 triệu gồm những khoản nào?** Chỉ chi phí đã đưa cho **mẻ ME-20**; không cộng chi phí bảo trì hoặc doanh thu thu hồi một lần nữa.
6. **GR được định giá ở mức nào?** Giá tiêu chuẩn, giá thực tế hoặc giá khác theo valuation method; cần tách phần **calculated allocation** khỏi **posted credits**.

### 4.3. Thứ tự hoạt động có ảnh hưởng đến số dư

~~~mermaid
flowchart TD
    A[CT-02/ME-20 + duyệt NL-40] --> B[GI 250kg NL-40 + 750kg nước]
    B --> C[Thực hiện pha / confirmation / costs]
    C --> D[Chốt output: A600 B300 PP60 loss40]
    D --> E[GR từng co-product và by-product]
    E --> F[Credit thu hồi PP-20: 600.000]
    F --> G[Net joint cost: 12.000.000]
    G --> H[Phân bổ group A:B = 3:1]
    H --> I[Cost target A 9m / B 3m]
    I --> J[Đối chiếu posted receipts, QM, CO/FI]
    J --> K{Order residual được giải thích?}
    K -->|Có| L[Đóng kiểm tra / settle theo policy]
    K -->|Không| M[Truy missing GR, valuation, WIP/variance]
~~~

Sơ đồ là **logic kiểm soát số liệu**; không khẳng định chương trình SAP chạy **đúng một chuỗi giao diện hoặc bút toán theo thứ tự này**. Tùy hệ thống, cost apportionment và settlement có thể được thực hiện ở cuối kỳ, trong khi goods receipts đã được định giá trước đó.

## 5. Tính lại chi phí ròng và trọng số 3:1

### 5.1. Tách credit phụ phẩm trước khi phân bổ

Ca ME-20 cung cấp:

- Chi phí chung **12.600.000 đồng**.
- Phụ phẩm **PP-20: 60 kg**, giá thu hồi **10.000 đồng/kg**.
- Hai nhóm nhận chi phí chung ròng **SP-A** và **SP-B**.

\[
\begin{aligned}
\text{Recovery PP-20}&=60\times10.000=600.000\text{ đồng},\\
\text{Net joint cost}&=12.600.000-600.000=12.000.000\text{ đồng}.
\end{aligned}
\]

Không chia ngay **12.600.000** thành A/B rồi trừ thêm **600.000** khỏi một sản phẩm tùy ý. Nếu by-product credit chưa post, kết quả **12 triệu là expected theo bài**, chưa phải bằng chứng actual cost đã được giảm trong CO.

### 5.2. Chia theo tỷ trọng nhóm 3 phần : 1 phần

Tổng trọng số được duyệt: \(3+1=4\). Mỗi phần có giá trị:

\[
12.000.000/4=3.000.000\text{ đồng/phần}.
\]

| Đồng sản phẩm | Trọng số nhóm | Tỷ lệ cost | Chi phí phân bổ | Sản lượng dùng tính đơn giá | Giá thành phân bổ/kg |
|---|---:|---:|---:|---:|---:|
| **SP-A** | **3** | **75%** | **9.000.000 đồng** | **600 kg** | **15.000 đồng/kg** |
| **SP-B** | **1** | **25%** | **3.000.000 đồng** | **300 kg** | **10.000 đồng/kg** |
| **Tổng** | **4** | **100%** | **12.000.000 đồng** | **900 kg co-products** | Không dùng một đơn giá chung mặc định |

Kiểm tra đảo:

~~~text
SP-A: 600 kg × 15.000 đồng/kg = 9.000.000 đồng
SP-B: 300 kg × 10.000 đồng/kg = 3.000.000 đồng
Tổng giá trị đồng sản phẩm    = 12.000.000 đồng
Giá trị thu hồi PP-20          =    600.000 đồng
Tổng đã giải thích theo cost  = 12.600.000 đồng
~~~

**Không áp 15.000 đồng/kg của SP-A cho SP-B** chỉ vì cùng một mẻ; khác trọng số và sản lượng nên đơn giá phân bổ khác. Không dùng **1.000 kg tổng khối lượng** làm mẫu số cho SP-A+SP-B: 60 kg by-product được ghi giảm bằng recovery credit, 40 kg loss không phải co-product có receipt.

### 5.3. Chi phí cho A2 vẫn nằm trong SP-A

SP-A gồm **A1 400 kg đạt** và **A2 200 kg chờ kiểm**. Với quy tắc phân bổ theo lượng đã sản xuất của ca, phép tính **phân tích**:

| Thành phần SP-A | Khối lượng | Cost phân tích ở 15.000 đồng/kg |
|---|---:|---:|
| **A1** | **400 kg** | **6.000.000 đồng** |
| **A2** | **200 kg** | **3.000.000 đồng** |
| **SP-A tổng** | **600 kg** | **9.000.000 đồng** |

Bảng này **phân rã phần cost SP-A theo kg** để kiểm tra, không phải chỉ đạo post riêng một bút toán **3 triệu** cho lô A2 khi lô đang chờ QM. Giá trị ghi sổ/stock type của A2 phụ thuộc cơ chế GR, quality inspection stock và valuation trong hệ thống. Khi QM release A2, **không được cộng thêm 200 kg vào produced SP-A hoặc ghi lại 3 triệu chi phí chung**.

## 6. Kiểm thử thay đổi trọng số 2:1 mà không làm đổi tổng cost

Ca **nha-may** cho phép một **phương án thử độc lập**: thay tỷ trọng nhóm SP-A:SP-B từ **3:1** thành **2:1**, còn **tổng chi phí mẻ 12,6 triệu, giá trị phụ phẩm 600 nghìn, net joint cost 12 triệu và quantity của A/B không đổi**. Đây là **kiểm thử sensitivity**, không phải một sự kiện phát sinh mới trên ME-20 chính.

### 6.1. Phép tính nhóm sau đổi

Tổng số phần \(2+1=3\), giá trị mỗi phần \(12.000.000/3=4.000.000\) đồng:

| Chỉ tiêu | Phương án được duyệt **3:1** | Phương án thử **2:1** | Chênh lệch mới trừ cũ |
|---|---:|---:|---:|
| SP-A share | 75% | **66,666…%** | −8,333… điểm % |
| **SP-A cost** | 9.000.000 | **8.000.000** | **−1.000.000** |
| SP-B share | 25% | **33,333…%** | +8,333… điểm % |
| **SP-B cost** | 3.000.000 | **4.000.000** | **+1.000.000** |
| **Tổng co-products** | **12.000.000** | **12.000.000** | **0** |
| PP-20 recovery | 600.000 | 600.000 | 0 |
| Original common cost | 12.600.000 | 12.600.000 | 0 |

Đơn giá tính từ cost phân bổ và lượng **đã sản xuất**:

\[
\begin{aligned}
\text{SP-A unit cost (test 2:1)}&=8.000.000/600=13.333{,}333\ldots\text{ đồng/kg},\\
\text{SP-B unit cost (test 2:1)}&=4.000.000/300=13.333{,}333\ldots\text{ đồng/kg}.
\end{aligned}
\]

Sự bằng nhau của đơn giá trong **kịch bản 2:1** là kết quả của **lượng A 600 kg, B 300 kg và tỷ trọng tổng A:B đúng 2:1**, **không có nghĩa mọi lần sản xuất co-product trong PP-PI đều có đơn giá bằng nhau**.

### 6.2. Cảnh báo về làm tròn

Nếu giao diện báo cáo hiển thị **13.333,33 đồng/kg**, nhân ngược với 600 và 300 kg sẽ có chênh lệch nhỏ so với 8 triệu và 4 triệu vì làm tròn ở cấp unit cost. **Bằng chứng gốc để đối soát** vẫn là allocated total **8.000.000 + 4.000.000 = 12.000.000 đồng** trước khi trình bày đơn giá.

Không post thêm **8 triệu và 4 triệu** bên cạnh bút toán của phương án 3:1 trên cùng lệnh thật. Để UAT so hai phương án, dùng **test run/simulation hoặc bản sao dữ liệu riêng**, lưu **rule version, effective date và report** cho từng phương án, rồi kiểm soát tác động tới inventory valuation, co-product receipts và settlement nếu thực sự thay đổi rule.

### 6.3. Phân biệt ba cơ sở phân bổ thường gặp

| Cơ sở | Cách chia | Mức phù hợp với ca ME-20 |
|---|---|---|
| **Tỷ lệ tổng nhóm** | A:B theo tỷ lệ phê duyệt 3:1 | **Đúng giả định chính**, cho 9m/3m |
| **Lượng vật lý** | 12m × 600/900 cho A, 12m × 300/900 cho B | Cho **8m/4m**, trùng kết quả của **nhánh thử 2:1**, **không phải** rule chính 3:1 |
| **Hệ số tương đương × lượng** | Phân bổ theo \(\text{quantity}_i\times\text{factor}_i\) | Chỉ dùng khi factor được khai báo/phê duyệt, và phải kiểm tỷ trọng nhóm thu được |
| **Giá trị doanh thu/giá trị có thể thực hiện** | Chia theo giá trị các đầu ra, có xét chính sách kế toán | **Không đủ dữ liệu giá** để tự tính trong ca |

Đặc biệt, **tỷ lệ 2:1 bằng tỷ lệ khối lượng 600:300** trong ví dụ; nếu chỉ nhìn kết quả **8m/4m**, người kiểm thử chưa thể biết hệ thống thực sự dùng **cấu hình 2:1** hay đã **vô tình dùng physical-weight allocation**. Phải đọc **rule source/config evidence**, không chỉ so con số.

## 7. Số dư process order: kiểm tra theo debit, credit và thời điểm

### 7.1. Luồng ghi nhận giá trị

Trong một mô hình PP-PI thông dụng, process order có thể tập hợp **actual debits** từ material consumption, hoạt động, overhead và dịch vụ; nhận **credits** từ goods receipts của đồng sản phẩm, phụ phẩm hoặc các khoản đối ứng khác; sau đó xử lý **WIP, variance và settlement** theo phương pháp kế toán đã cấu hình.

Một sơ đồ đối soát tối thiểu:

\[
\text{Order balance before period-end adjustments}
=\text{Actual debits}-\text{Posted credits}.
\]

Số dư đó **không phải mặc nhiên là variance**. Có thể còn **chi phí dở dang, GR chưa post, by-product credit thiếu, giá trị nhập kho theo standard khác actual**, hoặc những khoản đang chờ xử lý. Cần đọc **cost element/G/L, document type, posting date, quantity, order ID, settlement rule, accounting principle** và trạng thái order.

### 7.2. Bảng đối soát số học nếu các credits đúng bằng giá trị phân bổ

Để minh họa trường hợp **toàn bộ credit đã post đúng bằng giá trị mục tiêu phân bổ**, giả sử hệ thống ghi trên cùng process order **ME-20**:

| Dòng giá trị của mẻ (mô hình minh họa) | Debit order (đồng) | Credit order (đồng) |
|---|---:|---:|
| Tổng actual/common process cost | **12.600.000** | — |
| By-product receipt/recovery **PP-20** | — | **600.000** |
| Đối ứng đồng sản phẩm **SP-A** | — | **9.000.000** |
| Đối ứng đồng sản phẩm **SP-B** | — | **3.000.000** |
| **Tổng** | **12.600.000** | **12.600.000** |
| **Residual theo mô hình này** | | **0** |

Kiểm chứng:

~~~text
Order residual (trong giả định minh họa):
  = 12.600.000 - (600.000 + 9.000.000 + 3.000.000)
  = 0 đồng
~~~

**Đây là điều kiện số học, không phải lời khẳng định rằng hệ thống đã tự post GR SP-A/SP-B với 9m/3m**. Trong nhiều triển khai, GR theo **standard price** nên dòng credit từ GR **khác** giá trị cost allocation sau tính actual; xử lý variance/settlement có thể diễn ra sau đó.

### 7.3. Nếu GR được định giá theo giá tiêu chuẩn khác cost thực

Một **giả định phụ riêng để học đọc số dư**, **không phải dữ kiện của ca nha-may**: tổng actual debit trên ME-20 vẫn **12.600.000 đồng**, PP-20 recovery đã post **600.000 đồng**, nhưng **co-product GR credits theo standard** là:

- SP-A credit **8.400.000 đồng**.
- SP-B credit **2.700.000 đồng**.

Khi đó:

\[
12.600.000-(600.000+8.400.000+2.700.000)
=900.000\text{ đồng residual debit}.
\]

Bộ đối soát nhận ra **giá trị phân bổ mục tiêu 12 triệu** khác **credits từ GR mới 11,1 triệu**. Nhưng **900.000 đồng không được tự hạch toán thẳng vào một G/L bất kỳ hoặc chia 75/25 như một bút toán bắt buộc**. Phải tìm:

1. Order và co-product statuses, lượng GR và giá trị định giá thực tế.
2. Costing/variance calculation method, giá tiêu chuẩn, kỳ và currency.
3. Cấu hình WIP/results analysis hoặc **event-based processing** nếu đang dùng.
4. Settlement rule và receivers, xác định những khoản chi phí chênh được xử lý theo loại nào.
5. Chứng từ FI/CO/Universal Journal thực sự phát sinh sau settlement/correction.

**Một residual khác 0 trước khi hoàn tất period-end không nhất thiết là lỗi**. Ngược lại, nếu tổng residual bằng 0 chỉ nhờ **bù trừ sai giữa SP-A và SP-B**, vẫn có thể là **lỗi phân bổ**; phải so theo co-product.

### 7.4. Phương trình đối soát sau tất cả postings

Trong một phạm vi được kiểm chứng, nếu các khoản WIP/settlement đã được ghi bằng document có dấu thích hợp:

~~~text
Residual có thể giải thích
  = Actual debits
    - Co-product GR credits
    - By-product recovery credits
    +/- Các posting hợp lệ khác trên order
    +/- WIP/variance/settlement postings theo cấu hình

Reconciliation delta
  = Actual ending order balance
    - Expected ending balance theo chính sách và trạng thái order
~~~

**Không phải mọi order phải luôn có closing balance bằng 0.** Order chưa hoàn tất có thể còn WIP hoặc chi phí chưa quyết toán; order hoàn tất và settle đầy đủ theo một chính sách cụ thể có thể được kỳ vọng residual 0. Cần xác định **phạm vi eligible cost** và không suy từ một trạng thái TECO/DLV/CNF đơn lẻ rằng toàn bộ accounting period-end đã xong.

### 7.5. Không đếm trùng qua PP, MM, CO và FI

- Material GI đã tạo **cost debit trên order** thì không được lấy **giá trị GI** cộng một lần nữa vào **actual cost report**.
- Co-product GR có thể tạo **inventory debit và order credit**: báo cáo inventory và báo cáo order là **hai góc của cùng posting**, không phải hai khoản cost độc lập.
- By-product recovery **600.000 đồng** là **credit giảm net cost** trong mô hình bài. Nếu đã trừ khỏi 12,6 triệu, không tiếp tục ghi giảm 600 nghìn **lần nữa** ở bảng allocation.
- QM release A2 chỉ thay **trạng thái/tồn khả dụng** theo nghiệp vụ, không được biến thành **một lần GR sản phẩm mới 200 kg**.
- Settlement/variance posting chuyển hoặc phân loại lại giá trị sau cùng; không thể vừa cộng **actual cost 12,6 triệu** vừa cộng **12 triệu allocated cost** thành 24,6 triệu chi phí mẻ.

## 8. Chất lượng, phụ phẩm và khối lượng phải khớp số dư

### 8.1. Sản lượng đã sản xuất khác sản lượng khả dụng

Ở thời điểm **A2 còn chờ kiểm**:

| Co-product/lô | Sản lượng đã có | Khả dụng theo nhánh dữ liệu | Còn chờ QM |
|---|---:|---:|---:|
| SP-A / A1 | 400 kg | **400 kg** | 0 |
| SP-A / A2 | 200 kg | **0** | **200 kg** |
| SP-B / B1 | 300 kg | **300 kg** | 0 |
| **Tổng đồng sản phẩm** | **900 kg** | **700 kg** | **200 kg** |

Sau khi **A2 đạt kiểm tra và được release**, lượng đồng sản phẩm khả dụng tăng từ **700 kg lên 900 kg**; **tổng sản lượng vẫn là 900 kg**. Giá trị phân bổ chính **SP-A 9 triệu, SP-B 3 triệu** không thay đổi vì chỉ có **trạng thái QM** của 200 kg biến đổi.

**60 kg PP-20** là **phụ phẩm riêng**; không cộng vào chỉ tiêu **“đồng sản phẩm khả dụng” 700/900 kg**. PP-20 có thể được theo dõi tồn/quality riêng theo thiết kế, nhưng ca không cho thông tin đủ để kết luận nó luôn là unrestricted stock.

### 8.2. Không có phiếu nhập phụ phẩm: hai kiểm tra cùng thất bại

Trong nhánh tạo lỗi của ca, phiếu nhập **PP-20 60 kg** bị bỏ sót.

**Khối lượng:** nếu xét hai co-products 900 kg và hao hụt 40 kg, hệ thống/bảng đối soát mới giải thích được:

\[
600+300+40=940\text{ kg}.
\]

So với tổng đầu vào **1.000 kg**, còn **thiếu 60 kg đầu ra phụ phẩm** trong dấu vết chứng từ. Đây là **lượng thiếu bằng chứng**, không có nghĩa vật lý đã “mất thêm 60 kg nguyên liệu” ngoài hao hụt 40 kg đã ghi.

**Giá trị:** nếu by-product GR/recovery credit **chưa post**, dòng credit **600.000 đồng** chưa có bằng chứng trong order:

~~~text
Expected by-product recovery     = 60 × 10.000 = 600.000 đồng
Actual posted recovery nếu bỏ phiếu = 0 đồng (theo nhánh lỗi)
Missing recovery credit          = 600.000 đồng
~~~

Khối lượng và credit đều phải được truy bằng **cùng PP-20 document reference**. Nếu lấy gross cost **12,6 triệu** chia thẳng 3:1 vì thiếu phiếu, hệ thống/bảng tính có thể tạm hiện **SP-A 9.450.000, SP-B 3.150.000 đồng**, cao hơn expected **450.000/150.000 đồng**; đó là **kết quả sai do thiếu credit**, không phải rule mới được duyệt.

**Khắc phục:** kiểm tra status, xác minh PP-20 receipt **thật sự chưa post**, rồi **ghi bù đúng phiếu nhập PP-20** theo workflow/phân quyền; không tăng SP-A, SP-B hoặc sửa hao hụt. Sau ghi bù, kiểm lại **1.000 kg được giải thích, recovery 600.000, net cost 12 triệu, allocation A9/B3 triệu**, và đọc chứng từ order.

### 8.3. Ghi sai A2 vào A1: sửa theo đúng material/batch document

Ca có nhánh kiểm tra ghi **200 kg SP-A** vào **A1** thay vì **A2**. Kết quả tổng SP-A vẫn có thể **600 kg**, nhưng genealogy, QM status và số lượng của từng lô sai:

| Lô SP-A | Kỳ vọng | Nếu nhập nhầm 200 kg từ A2 vào A1 |
|---|---:|---:|
| A1 | **400 kg đạt** | **600 kg** (có 200 kg bị gán sai) |
| A2 | **200 kg chờ QM** | **0 kg** |
| Tổng SP-A | **600 kg** | **600 kg** |

Đây là ví dụ **“đúng tổng nhưng sai chi tiết”**. Không tạo thêm GR 200 kg vào A2 mà để nguyên posting sai A1 vì sẽ làm tổng SP-A thành **800 kg**. Cần **đảo đúng material document sai**, xử lý các ràng buộc downstream liên quan, sau đó **ghi lại 200 kg vào A2**, rồi đọc lại quantity theo batch và trạng thái inspection. Nếu chứng từ đã làm phát sinh accounting/valuation, kiểm tra **FI references** và dấu reverse; không hủy dữ liệu lịch sử ngoài chức năng chuẩn.

### 8.4. Trộn lô sau khi A2 được QM release

Khi **A2 đã đạt và được giải phóng**, ca thử **phối 50 kg A1 và 30 kg A2 thành 80 kg A3**, có đủ **hai lô cha**:

| Trước trộn | Trừ lượng đưa vào A3 | Sau trộn |
|---|---:|---:|
| A1: **400 kg** | **50 kg** | **350 kg** |
| A2: **200 kg** | **30 kg** | **170 kg** |
| A3: **0 kg** | Nhận **80 kg** | **80 kg** |
| **SP-A tổng** | **50 + 30 = 80 kg chuyển nguồn** | **350 + 170 + 80 = 600 kg** |

Việc tạo A3 là **chuyển hoặc pha trộn lại giữa các lô SP-A** theo thiết kế, **không phải tạo thêm 80 kg co-product mới từ ME-20**. Cần đối chiếu material/production/transfer documents tương ứng và genealogy hai lô cha; nếu nghiệp vụ pha trộn có phát sinh cost riêng thì phải có **bằng chứng mới**, nhưng ca này **không cho chi phí pha trộn bổ sung** nên không tự cộng vào chi phí ME-20.

**Không xử lý A2 như unrestricted-use stock khi nó còn chờ QM.** Việc trộn theo bài chỉ diễn ra **sau** khi A2 đạt kiểm tra. Nếu UAT cố dùng A2 trước release, kết quả bị chặn hoặc chỉ được phép theo chính sách stock status đã phê duyệt.

## 9. Từ sai lệch khối lượng đến sai lệch chi phí

### 9.1. Ma trận dấu hiệu và nguyên nhân

| Dấu hiệu quan sát | Rủi ro chính | Truy vết bắt buộc |
|---|---|---|
| Tổng sản lượng ghi **940 kg** kể cả loss thay vì 1.000 kg | Thiếu PP-20 receipt 60 kg | Material document PP-20, GR status, by-product recovery |
| Tổng co-product chỉ **700 kg** lúc A2 còn QM | Nhầm available quantity với produced quantity | Production confirmation, GR, QM stock type/inspection |
| Cost net phân bổ là **12,6 triệu** | Quên credit phụ phẩm 600 nghìn | PP-20 60 kg × 10.000, CO order credit |
| A/B cost là **8m/4m** trong khi rule chính **3:1** | Sai ratio hoặc dùng physical-weight allocation | Rule/effective version, apportionment basis, test vs actual |
| A/B cost **9m/3m** nhưng GR/FI khác | Credit receipts dùng standard, khác thời điểm, thiếu settlement | Actual order cost, standard valuations, WIP/variance/settlement |
| SP-A tổng 600 nhưng A1=600/A2=0 | Sai batch, QM status bị che | Batch genealogy, receipt document, inspection lot |
| A3 làm tổng SP-A lên **680 kg** | Cộng trùng lượng chuyển từ A1/A2 | Phiếu xuất hai lô cha, A3 receipt, stock roll-forward |
| Process order còn debit 600 nghìn không rõ lý do | Có thể thiếu by-product credit | GR PP-20, account determination, order line items |
| Order residual 0 nhưng SP-B nhận quá ít | Các đối tượng bù trừ nhau ở cấp tổng | Kiểm **per-product allocation**, không chỉ tổng order |
| Cost đầu vào nhiều hơn 12,6 triệu | Cộng chi phí nhánh khác hoặc GI/CO duplicate | Cost element, source document, order number, posting period |
| Tồn PP-20 đúng 60 kg nhưng recovery credit chưa có | Quantity đã nhận nhưng FI/CO posting chưa hoàn tất hoặc valuation khác | MM material doc, valuation, accounting status, CO/FI reference |
| Không thấy đủ debit/credit ở cùng kỳ | Posting dates/periods khác, interface/settlement chưa hoàn tất | Cut-off, job status, ledger/currency, document reversals |

### 9.2. Đúng thứ tự sửa

1. **Khóa mốc và identity:** ME-20, NM01, 20/06/2026, SP-A/SP-B/PP-20, batch A1/A2/B1/NL-40, company/controlling area/currency theo hệ thống.
2. **Lấy chứng từ nguồn và kiểm số lượng**: GI NL-40/nước; GR SP-A/SP-B/PP-20; loss/phase confirmation, QM status, reversal.
3. **So điều kiện định giá và rule**: recovery PP-20, apportionment version 3:1, quantity used as denominator, cost scope 12,6 triệu.
4. **Đọc CO/FI line items thực**: gross debits, co-product GR credits, PP-20 credit, WIP/variance/settlement, sign convention.
5. **Chọn đúng correction**: thiếu GR → post receipt hợp lệ; sai batch → reverse/repost chính xác; sai rule → sửa có approval và kiểm lại postings downstream; không “bù” bằng giá trị không có reference.
6. **Đối soát sau sửa**: mass 1.000, co-products 900, by-product 60, loss40; net cost12 triệu, A9/B3, QM available đúng mốc và residual order có giải thích.

Nếu hệ thống đã có **settlement hoặc khóa kỳ**, phải đánh giá khả năng **reversal/correction/period adjustment** trước khi động vào chứng từ. Không giả định thay đổi master/config sẽ tự tính lại cost và valuation của các FI documents đã post.

## 10. Quy trình SAP Functional để kiểm chứng cost apportionment

### 10.1. Trước khi chạy calculation/report

1. **Xác nhận phạm vi:** process order **ME-20**, plant **NM01**, kỳ **06/2026**, controlling area/company code, fiscal year, ledger và currency thực tế của môi trường thử. Dữ kiện ca dùng **đồng**; không tự quy về USD/EUR.
2. **Chốt version và nguồn dữ liệu:** recipe **CT-02**, hiệu lực **18/06**, batch nguyên liệu **NL-40**, trạng thái QM release và phiếu cân **250.000 g**.
3. **Đọc output list của process order:** SP-A **600 kg** (A1 400 + A2 200), SP-B **300 kg**, by-product PP-20 **60 kg**, loss **40 kg**. Mọi dòng phải có material/batch/UoM/status.
4. **Chụp cost summary trước phân bổ:** actual debits theo G/L/cost element, kỳ và chứng từ nguồn. Trong ca expected common cost **12.600.000 đồng**; nếu báo cáo khác, truy nguyên nhân trước khi dùng làm mẫu số.
5. **Xác minh PP-20 recovery:** không chỉ thấy master value 10.000 đồng/kg; phải có **receipt/cost credit thực tế** nếu đang đối soát actual order.
6. **Kiểm tra rule đang áp dụng:** nhóm đồng sản phẩm được nhận cost, shares **3:1**, valid-from/version, policy xử lý by-product, rounding và nơi ghi variance.
7. **Đặt expected worksheet độc lập:** net joint cost **12.000.000**, A **9.000.000**, B **3.000.000**; share **75%/25%**; unit cost **15.000/10.000 đồng/kg** theo giả định ca.

Chỉ sau đó mới chạy **calculation/simulation hoặc period-end processing** theo quy trình được phê duyệt. Không giả định một báo cáo tổng hợp “costing completed” có nghĩa tất cả material documents/settlement đã post.

### 10.2. Khi kiểm tra sau chạy

| Bước | Expected / assertion | Bằng chứng cần lấy |
|---|---|---|
| **M1 — Material input** | NL-40 **250 kg**, nước **750 kg**, batch đủ điều kiện; bồn **1.000 kg** | Phiếu cân, GI material doc, batch/QM status, order reference |
| **M2 — Physical output** | SP-A **600**, SP-B **300**, PP-20 **60**, loss **40 kg** | Phase confirmations, goods movements và loss report |
| **M3 — By-product** | PP-20 **600.000 đồng** recovery, chỉ **một lần** | Receipt PP-20 và FI/CO valuation/cost credit |
| **M4 — Actual debits** | Gross process cost **12.600.000 đồng** theo ca | Order cost line items, document numbers, period |
| **M5 — Net allocation base** | 12,6m − 0,6m = **12m** | Approved rule + independent calculation |
| **M6 — Group allocation** | SP-A **9m**, SP-B **3m** | Cost apportionment calculation/result theo material |
| **M7 — Valuation posting** | GR values và account determination đúng **thiết kế thực tế** | MM material documents + accounting docs |
| **M8 — Order residual** | Phân loại đầy đủ pre-settlement, WIP/variance và post-settlement; không có unexplained balance | CO/Universal Journal, calculation/settlement logs |
| **M9 — Quality status** | A2 chờ QM: co-product available **700 kg**; sau release **900 kg** | QM lot/decision, stock type before/after |
| **M10 — Genealogy** | A3 80kg từ A1 50kg + A2 30kg, total SP-A vẫn 600kg | Transfer/mixing document và batch genealogy |

**Số lượng, cost và FI là ba phép xác minh độc lập.** Một process order có thể có **đủ 1.000 kg khối lượng vật lý** nhưng thiếu credit PP-20; hoặc cân cost ở cấp order nhưng ghi nhầm A1/A2; hoặc phân bổ đúng 9m/3m nhưng **standard valuation của GR** làm order còn residual cần period-end processing.

### 10.3. Bộ câu hỏi khi review cost allocation

Người phê duyệt cần có thể hỏi:

- **12,6 triệu có thuộc đúng ME-20 và kỳ này không?** Có chi phí overhead/manual activity nào đã nằm trong actual order report nhưng lại được nhập thêm vào bảng tính?
- **600 nghìn phụ phẩm đã giảm cost ở đâu?** Có material document PP-20, FI/CO reference và đúng amount, không chỉ giá lý thuyết?
- **Tỷ lệ 3:1 được đặt ở cấp nào?** Có bằng chứng từ cấu hình/version và effective date?
- **A2 200 kg có nằm trong 600 kg của SP-A không?** Có bằng chứng phase/GR/QM mà không tạo double quantity?
- **Order đang ở trạng thái nào?** Outstanding balance là chênh lệch valuation, WIP chưa xử lý, thiếu GR, settlement chưa chạy hay lỗi đã có chứng từ?
- **Bút toán GL có đủ không?** Accounting references, kỳ và valuation có nhất quán với MM và order cost report?

### 10.4. Điều gì KHÔNG phải bằng chứng đủ để chốt?

| Dấu hiệu trên một màn hình | Vì sao chưa đủ? |
|---|---|
| “Order status completed” | Có thể còn posting lỗi, thiếu PP-20 GR hoặc chưa settle |
| “Total SP-A = 600 kg” | Không biết A1/A2 có bị gán nhầm hay QM status sai |
| “Rule shows 3 and 1” | Chưa biết là **per-group shares** hay **per-unit equivalence factors** |
| “Co-product output value = 12m” | Chưa chứng minh đã trừ PP-20 đúng một lần hoặc đã ghi vào FI |
| “Order closing balance = 0” | Có thể sai phân bổ giữa A/B nhưng tổng bù trừ |
| “A2 released” | Không có nghĩa process order được sản xuất thêm 200kg hoặc phát sinh cost chung mới |

## 11. Đối soát end-to-end và bằng chứng số dư lệnh

### 11.1. Document flow phải lần được từ thực tế tới FI/CO

~~~mermaid
flowchart LR
    A[CT-02 / NL-40 40% / phiếu cân] --> B[ME-20 process order]
    B --> C[GI 250kg NL-40 + 750kg nước]
    B --> D[Phase confirmation / 1000kg processed]
    D --> E[GR SP-A 600 / SP-B 300 / PP-20 60]
    D --> F[Hao hụt 40kg]
    E --> G[QM A1 400 / A2 200 / B1 300]
    C --> H[CO actual debits]
    E --> I[MM/FI inventory values + order credits]
    H --> J[Cost apportionment / order balance]
    I --> J
    J --> K[WIP/variance/settlement theo cấu hình]
    K --> L[FI/CO và reconciliation được ký]
~~~

Đây là **document lineage cần kiểm chứng**. Số material document, confirmation ID/counter, accounting document/company/year và settlement job ID phải được đọc từ môi trường SAP thật, vì **ca nha-may không cung cấp số chứng từ SAP thực tế**. Không điền ID giả vào báo cáo nghiệm thu.

### 11.2. Một bảng reconciliation có thể kiểm toán

| Kiểm soát | Expected theo ca chính | Cách lấy actual | Delta |
|---|---:|---|---|
| **Active substance** | 250 × 40% = **100 kg** | Batch assay + weighing record | Actual − 100 |
| **Input total** | 250 + 750 = **1.000 kg** | GI/phase input logs | Actual − 1.000 |
| **Output mass** | 600 + 300 + 60 + 40 = **1.000 kg** | Output goods movements + loss report | Actual − 1.000 |
| **Co-products quantity** | SP-A **600**, SP-B **300 kg** | GR/production item by material | Delta per product |
| **By-product quantity** | PP-20 **60 kg** | Material document PP-20 | Actual − 60 |
| **By-product credit** | **600.000 đồng** | FI/CO order credit, material valuation | Actual − 600.000 |
| **Gross common cost** | **12.600.000 đồng** | Actual order debit line items | Actual − 12.600.000 |
| **Net joint cost** | **12.000.000 đồng** | Gross debit less PP-20 credit | Actual − 12.000.000 |
| **Allocated SP-A** | **9.000.000 đồng** | Cost allocation/result A | Actual − 9.000.000 |
| **Allocated SP-B** | **3.000.000 đồng** | Cost allocation/result B | Actual − 3.000.000 |
| **Produced SP-A awaiting QM** | **200 kg**, ban đầu | QM stock/inspection A2 | Actual − 200 |
| **Available co-products** | **700 kg** trước release; **900 kg** sau | Stock report và QM decision | Theo đúng timestamp |
| **Process-order residual** | Theo **posted credits + WIP/variance/settlement policy** | CO/FI order balance & job log | Actual − documented expected |

Không tự ghi **0 đồng** vào ô expected residual của mọi hệ thống; chỉ được ghi **0** khi trạng thái và cơ chế accounting của ca kiểm thử đã xác nhận **mọi chi phí đủ điều kiện được credit/settle hết**. Nếu một report tập hợp cost theo **khác ledger/currency hoặc valuation area**, phải đối chiếu cùng một scope trước khi kết luận delta.

### 11.3. Phân tích thiếu PP-20 ở hai tầng khác nhau

Để phân biệt nguyên nhân, xét **hai tình huống giả định lỗi** — không cộng dồn chúng lên ca chính:

**Tình huống E1: thiếu PP-20 receipt, còn SP-A/SP-B GR credits đúng 9m/3m trong mô hình minh họa ở mục 7.2.**

~~~text
Actual debit                          = 12.600.000
Co-product GR credits                 =  9.000.000 + 3.000.000
By-product credit posted              =          0
Residual debit                        =    600.000 đồng

Root cause cần xác nhận: thiếu PP-20 recovery 600.000
Sau receipt đúng: residual = 12.600.000 - 9.000.000 - 3.000.000 - 600.000
                  = 0 đồng trong mô hình này.
~~~

**Tình huống E2: thiếu PP-20 receipt và báo cáo lại chia nhầm gross 12,6 triệu theo 3:1.** Khi đó **A 9.450.000 / B 3.150.000** có thể làm **tổng credits “trông đủ”** nhưng cost theo từng co-product **sai** so expected 9m/3m. Một báo cáo “order residual = 0” trong điều kiện đó **không chứng minh PASS**; cần phát hiện missing by-product document và sửa allocation base/correction theo thẩm quyền.

**Không chạy E1 và E2 như hai postings độc lập trên mẻ chính.** Đây là hai cách lỗi có thể biểu hiện, được dùng để hiểu vì sao phải so **quantity, by-product credit, allocation groups và order residual cùng lúc**.

### 11.4. Đúng kỳ và đúng thời điểm

Ngày **20/06/2026** của phối trộn, thời điểm material movements, QM usage decision, accounting posting date và lúc chạy period-end costing/settlement có thể khác nhau. Một báo cáo stock/QM **trước khi A2 release** không được đem so “phải có 900 kg unrestricted” của **sau release**. Tương tự, số dư process order **trước GR PP-20** có thể khác **sau GR** và **sau settlement**.

Một bộ bằng chứng cần ghi:

~~~text
Scenario/practice: nha-may / NM-06 / ME-20
System, client, process order and costing version
Company code, controlling area, plant, ledger, period, currency
Date-time of source weighing, GI/GR, QM decision and cost run
Material/batch/UoM with 250.000 g = 250 kg
Actual cost debits, PP-20 recovery credit, co-product credits
Apportionment rule 3:1, approved source, calculated A/B amounts
WIP/variance/settlement status and related document references
Expected, actual, delta for every reconciliation line
Tester, reviewer, decision, defect/correction references
~~~

Không đưa hình ảnh người dùng, dữ liệu cá nhân, tài khoản ngân hàng hoặc quyền quản trị vào test evidence nếu không cần thiết. Lưu bằng chứng theo quy trình phân quyền và retention của tổ chức.

## 12. Bộ tình huống SIT/UAT cho mẻ có đồng sản phẩm và phụ phẩm

Các ca dưới đây dùng **dữ liệu mẻ ME-20 của nha-may** làm chuẩn, nhưng những ca thay tỷ lệ, bỏ phiếu hoặc nhập sai lô phải chạy trên **bản sao độc lập/reset dữ liệu giữa các ca**. Không cộng dồn kết quả của ca lỗi vào số chính rồi lại dùng làm expected. UAT thực tế phải điền **process order/material/FI document numbers được cấp thật**, cấu hình đang áp dụng và người ký nghiệm thu.

| ID | Thiết lập/hành động | Kết quả dự kiến | Bằng chứng cần giữ |
|---|---|---|---|
| **PI-01** | Chọn công thức CT-02 có hiệu lực 18/06 cho mẻ 20/06 | Recipe hợp lệ, không chọn version sai kỳ | Recipe/version history, ME-20 và ngày hiệu lực |
| **PI-02** | Tính nguyên liệu từ lô **NL-40 40%** để giữ 100 kg hoạt chất | **250 kg NL-40 + 750 kg nước = 1.000 kg** | Calculation, weigh sheet, order components |
| **PI-03** | Thử chọn **NL-39** đã hết hạn 19/06 | Bị loại khỏi lựa chọn dùng mẻ 20/06 theo quy tắc ca | Batch expiry, date, message/status |
| **PI-04** | Thử chọn **NL-41** chưa QM release | Không được dùng khi chưa có quyết định cho phép | Inspection status, batch determination, log |
| **PI-05** | Đọc phiếu cân **250.000 g** | Quy đổi đúng **250 kg**, tổng không vượt bồn 1.000 kg | Source weighing, UoM conversion và phase confirmation |
| **PI-06** | Ghi các đầu ra đúng nhánh | **SP-A 600, SP-B 300, PP-20 60, loss 40 kg** | Order outputs, goods movements và loss |
| **PI-07** | Kiểm tra gross process cost | Tổng **12.600.000 đồng** đúng ME-20 | Cost elements, actual postings, source documents |
| **PI-08** | Kiểm tra PP-20 recovery | **60 × 10.000 = 600.000 đồng**, không ghi 2 lần | By-product GR, valuation và order credit |
| **PI-09** | Dùng approved share **A:B=3:1** | Net **12m**, SP-A **9m**, SP-B **3m** | Apportionment rule và independent worksheet |
| **PI-10** | So unit cost sau phân bổ chính | **SP-A 15.000**, **SP-B 10.000 đồng/kg** | Allocated amounts, produced quantity 600/300 |
| **PI-11** | A2 **200 kg** chưa QM release | Co-products produced **900**, available **700 kg** | A1/A2/B1 GR, inspection status, stock type |
| **PI-12** | QM release A2 đạt 200 kg | Available **900 kg**, **không phát sinh thêm 200 kg produced** | QM decision, stock transfer/status, quantity roll-forward |
| **PI-13** | Bỏ chứng từ PP-20 ở bản sao lỗi | Mass trace chỉ **940 kg**; thiếu recovery **600.000** | Exception report, GR/CO evidence, correction |
| **PI-14** | Test alternative share **2:1** trên bản sao | A **8m**, B **4m**, tổng vẫn **12m** | Rule version, simulation, per-product values |
| **PI-15** | Nhập nhầm A2 **200 kg** vào A1 | A1 bị lệch; phải **đảo phiếu sai rồi post vào A2**, SP-A tổng **600 kg** | Original/reversal/repost docs, batch and QM references |
| **PI-16** | Sau A2 release, trộn **50kg A1 +30kg A2 → A3** | A1 **350**, A2 **170**, A3 **80**, tổng SP-A **600 kg** | Genealogy 2 lô cha, transfer/mixing docs |
| **PI-17** | GR co-products theo standard price khác allocated actual | Có thể có order residual trước WIP/variance/settlement; phải giải thích được | GR valuation, order debits/credits và settlement logs |
| **PI-18** | Kiểm tra hết kỳ/re-run có kiểm soát | Không double GR, PP-20 credit hoặc allocation/settlement; residual đúng chính sách | Run IDs, reversals, period, accounting/CO line items |

### 12.1. Mẫu tiêu chí PASS/FAIL

Một test không được PASS chỉ vì **total allocated value bằng 12 triệu**. Các điều kiện cần:

1. **Quantity và UoM đúng:** 250 kg NL-40, 750 kg nước, output/loss 1.000 kg, co-product quantities đúng batch.
2. **Cơ sở chia đúng:** by-product credit **600.000** đã có chứng từ khi kiểm actual; net **12 triệu**; cấu hình **3 phần A, 1 phần B** là tỷ trọng nhóm.
3. **Chi tiết đúng:** A **9 triệu**, B **3 triệu** và unit cost tương ứng, QM status của A2 không làm đổi cost tổng của SP-A.
4. **Ledger/order đúng:** các debits/credits/WIP/variance/settlement được đối chiếu theo kỳ và currency; chênh lệch có lý do hoặc defect.
5. **Traceability đầy đủ:** từ business rule/recipe, master/batch đến material docs, CO/FI references; test lỗi có chứng từ đảo/sửa và readback.

**FAIL** khi kết quả trái expected theo thiết kế đã duyệt, kể cả order net bằng 0 nhờ chia sai. **BLOCKED** khi chưa thể chạy do thiếu môi trường/dữ liệu/quyền và chưa có kết quả nghiệp vụ, có owner khắc phục. Khi cấu hình khác phương pháp minh họa (chẳng hạn receipt dùng standard values), UAT phải so **expected của phương pháp đó**, không ép hệ thống phải có posted values 9m/3m ngay lúc GR.

### 12.2. Quản lý sai lệch và retest

Ví dụ defect “**PI-13 thiếu PP-20 recovery**” cần có **đúng phạm vi ME-20**, 60 kg missing material document, expected recovery 600.000, actual order credit, timestamp, rule hiện hành và impact tới A/B/report. Sau fix:

- Xác minh **không có receipt PP-20 trước đó** để tránh post trùng.
- Post đúng receipt với **60 kg**, sau đó kiểm MM stock/valuation và FI/CO credit.
- Chạy lại calculation/settlement **theo cách được phép**, ghi run history; không mặc nhiên tạo thêm 600.000 credit bằng journal rời.
- Đối soát lại **SP-A9m/SP-B3m, mass balance1.000 kg, order postings** và báo cáo theo cùng kỳ.
- Retest riêng lỗi batch A2/A1 nếu được sửa cùng transport hoặc thay đổi cấu hình ảnh hưởng.

## 13. Bài thực hành tự đối chiếu: ME-20 và cơ sở chia chi phí

### 13.1. Đề bài

Xét **một mẻ ME-20** trong ca **nha-may / NM-06** ngày **20/06/2026**. Công thức **CT-02** có hiệu lực từ 18/06. Mục tiêu **1.000 kg** với **100 kg hoạt chất**. Nguyên liệu **NL-40 đạt kiểm nghiệm, nồng độ 40%, còn hạn tới 30/06**, phối cùng nước; lô NL-39 hết hạn 19/06, NL-41 chưa release. Phiếu cân nguyên liệu là **250.000 g**. Mẻ ghi nhận:

| Đầu ra | Lượng | Chất lượng |
|---|---:|---|
| **SP-A** | **600 kg** | **A1 400 kg đạt**, **A2 200 kg chờ QM** |
| **SP-B** | **300 kg** | **B1 300 kg đạt** |
| **PP-20** | **60 kg** | Phụ phẩm, recovery **10.000 đồng/kg** |
| **Hao hụt** | **40 kg** | Không nhập kho |

Chi phí chung mẻ **12.600.000 đồng**, **không có chi phí hoặc quantity từ nhánh độc lập khác**. Quy tắc chính đã duyệt **tỷ trọng tổng SP-A:SP-B = 3:1** sau khi ghi giảm giá trị phụ phẩm. Phương án thử thay tỷ trọng thành **2:1** chỉ để so sánh; không phát sinh mẻ/chi phí mới. Bỏ qua thuế và mọi chi phí khác không được cho.

**Yêu cầu:**

1. Tính lượng NL-40 và nước cần dùng; xác minh hoạt chất, sức chứa bồn 1.000 kg và việc đổi **250.000 g** sang kg. Có được dùng NL-39 hoặc NL-41 không?
2. Lập **mass balance** bằng SP-A, SP-B, PP-20 và loss; giải thích khác biệt giữa lượng co-products đã sản xuất **và** khả dụng trước QM release A2.
3. Tính recovery credit của PP-20, net joint cost, khoản nhận chi phí SP-A/SP-B theo **3:1**, và đơn giá phân bổ trên mỗi kg sản phẩm.
4. Nếu đổi **2:1** trong bản sao kiểm thử, tính lại cost và đơn giá SP-A/SP-B. Tổng cost có được thay đổi không?
5. Nếu thiếu phiếu PP-20, bao nhiêu kg không được giải thích trong mẻ và thiếu bao nhiêu credit? Tại sao không cộng thêm quantity A/B hoặc nhập thẳng phần thiếu vào expense để che chênh?
6. Sau A2 đạt kiểm nghiệm, trộn **50 kg A1 + 30 kg A2 → 80 kg A3**. Tính tồn mỗi lô và tổng SP-A; số cost chung phải tăng bao nhiêu do **chỉ có thay đổi lô trong phạm vi đề**?
7. Nếu order báo **gross actual debit 12,6 triệu** nhưng receipts co-products được ghi theo giá tiêu chuẩn và tổng credit chưa biết, có đủ dữ liệu để kết luận **order residual = 0** chưa? Nếu giả định thêm credit A9m, B3m và PP0,6m cùng kỳ, residual số học là bao nhiêu?

<details>
<summary>Đáp án và phép kiểm chứng</summary>

**1. Công thức thực cân:** Cần **100/40% = 250 kg NL-40**; nước **1.000 − 250 = 750 kg**. Hoạt chất **250 × 40% = 100 kg**. Tổng 250 + 750 = **1.000 kg**, bằng dung tích giới hạn. **250.000 g = 250 kg**. NL-39 hết hạn trước 20/06 và NL-41 chưa được QM release nên không được dùng theo điều kiện bài.

**2. Khối lượng:** SP-A **600** + SP-B **300** + PP-20 **60** + loss **40** = **1.000 kg**. Co-products đã sản xuất **900 kg**. Trước khi A2 đạt kiểm, available co-products là **A1 400 + B1 300 = 700 kg**; A2 **200 kg** vẫn thuộc sản lượng SP-A nhưng chưa khả dụng. Sau release A2, available **900 kg**, không phát sinh sản xuất thêm 200 kg.

**3. Rule chính:** PP-20 recovery = **60 × 10.000 = 600.000 đồng**; net cost = **12.600.000 − 600.000 = 12.000.000 đồng**. A nhận **12m × 3/4 = 9m**; B nhận **12m × 1/4 = 3m**. Giá thành A **9m/600 = 15.000 đồng/kg**; B **3m/300 = 10.000 đồng/kg**. Kiểm lại 9m+3m+0,6m = **12,6m**.

**4. Rule thử:** A nhận **12m × 2/3 = 8m**, B nhận **12m × 1/3 = 4m**. Giá thành mỗi kg lần lượt **8m/600 ≈ 13.333,33 đồng/kg**, **4m/300 ≈ 13.333,33 đồng/kg** (số hiển thị làm tròn). Tổng vẫn **12m**, chênh A −1m và B +1m, không cộng thêm 12m hoặc sửa dữ liệu chính 3:1.

**5. Thiếu phụ phẩm:** Nếu bỏ PP-20 receipt, khối lượng mới giải thích được **600 + 300 + 40 = 940 kg**, thiếu dấu vết **60 kg**. Đồng thời thiếu **600.000 đồng recovery credit**. Không chỉnh A/B hoặc loss vì không đúng luồng vật lý; phải xác minh thiếu chứng từ rồi ghi bù **PP-20 60 kg** và kiểm FI/CO order credits.

**6. Trộn lô sau release:** A1 còn **400 − 50 = 350 kg**, A2 còn **200 − 30 = 170 kg**, A3 **80 kg**. Tổng **350 + 170 + 80 = 600 kg SP-A**; theo điều kiện không có chi phí mới, **chi phí chung ME-20 không tăng**, SP-A vẫn nhận **9m** của rule chính. Không tính thêm 80 kg thành sản lượng co-product mới.

**7. Order residual:** Chỉ có actual debit **12,6m** và chi phí phân bổ mục tiêu **không đủ chứng minh số dư order thực**; còn cần **posted credits, valuation method, WIP/variance/settlement và kỳ**. Nếu **giả định bổ sung** các credits đúng **A9m + B3m + PP0,6m**, residual theo mô hình số học là **12,6m − (9m + 3m + 0,6m) = 0 đồng**. Không suy từ phép tính này rằng SAP đã tự post những credits đó.

</details>

### 13.2. Bảng mẫu để người học tự điền khi có môi trường SAP

| Assertion | Expected theo case | Actual từ SAP | Document reference | Kết quả |
|---|---|---|---|---|
| Recipe/lô | CT-02 hiệu lực, NL-40 đủ điều kiện | [chưa có] | Recipe + batch/QM | [chưa đánh giá] |
| Input cân | NL-40 250kg, nước 750kg | [chưa có] | Weigh/GI | [chưa đánh giá] |
| Output/loss | A600/B300/PP60/loss40 | [chưa có] | Confirmation + GR | [chưa đánh giá] |
| Cost gross | 12.600.000 | [chưa có] | Order actual debit lines | [chưa đánh giá] |
| PP recovery | 600.000 | [chưa có] | PP-20 GR + accounting | [chưa đánh giá] |
| Net cost | 12.000.000 | [chưa có] | Reconciliation | [chưa đánh giá] |
| SP-A / SP-B cost | 9.000.000 / 3.000.000 | [chưa có] | Rule + allocation output | [chưa đánh giá] |
| QM co-product available | 700kg → 900kg sau A2 release | [chưa có] | A1/A2/B1 QM/stock | [chưa đánh giá] |
| Process order ending balance | Theo posting/settlement policy | [chưa có] | Cost/variance/settlement docs | [chưa đánh giá] |

Các ô actual để trống là **cố ý**; bài học không tuyên bố đã kết nối đến SAP hay đã thực hiện bút toán. Chỉ khi người kiểm thử có IDs và posting thực trong đúng môi trường mới được đánh dấu PASS.

## 14. Checklist cuối: từ cơ sở chia chi phí đến số dư process order

- [ ] Đã chốt đúng **ME-20, NM01, 20/06/2026, CT-02**, không cộng dữ liệu các nhánh khác của ca nha-may.
- [ ] Có chứng cứ **NL-40 40%, đủ hạn/đã đạt QM**, không dùng NL-39 hết hạn hoặc NL-41 chưa duyệt.
- [ ] Đổi **250.000 g = 250 kg**, thêm **750 kg nước**, giữ **100 kg hoạt chất** và tổng mẻ đúng **1.000 kg**.
- [ ] Mass balance khớp **SP-A 600 + SP-B 300 + PP-20 60 + loss 40 = 1.000 kg**.
- [ ] Co-products đã sản xuất **900 kg**, nhưng A2 chờ kiểm nên available trước release chỉ **700 kg**.
- [ ] PP-20 **60 kg × 10.000 đồng/kg = 600.000 đồng** đã được xử lý bằng chứng từ, không ghi hai lần.
- [ ] Gross cost thuộc mẻ **12.600.000 đồng**, net cost sau recovery **12.000.000 đồng**; không tự tính chi phí từ đơn giá nguyên liệu chưa cho.
- [ ] Approved **3:1 là tỷ trọng của hai nhóm SP-A/SP-B**, không phải nhân 3/kg và 1/kg.
- [ ] Main allocation: **SP-A 9.000.000 (15.000/kg)**; **SP-B 3.000.000 (10.000/kg)**; tổng 12 triệu.
- [ ] Nhánh thử **2:1** cho **8m/4m**, tổng không đổi; dữ liệu thử tách khỏi postings chính.
- [ ] A2 được QM release **không làm tăng số kg sản xuất hoặc ghi lại cost**; SP-A 600kg vẫn có đủ batch lineage.
- [ ] Trộn sau release **A1 50kg + A2 30kg → A3 80kg** giữ SP-A tổng **600kg**, không tự tạo joint cost mới.
- [ ] Thiếu PP-20 phải truy **missing 60kg receipt và missing 600k credit**, không chỉnh hao hụt/co-product để bù.
- [ ] Nhập sai 200kg vào A1 phải **đảo chứng từ gốc, ghi đúng A2 và kiểm QM/valuation**, không tạo thêm 200kg production.
- [ ] Process-order balance được tính từ **actual debits và posted credits**, có xét WIP/variance/settlement/cut-off, không mặc nhiên bằng 0.
- [ ] Nếu co-product GR theo **standard price**, đã phân biệt **allocated actual cost** với giá trị GR và chứng từ settlement.
- [ ] Có evidence từ **recipe/batch → GI/confirmation → GR PP-20, SP-A/SP-B → QM → CO/FI**; mọi ID SAP thực lấy từ hệ thống test.
- [ ] Chỉ nghiệm thu khi **từng material, từng batch, từng co-product, cost base, account và order residual** đều khớp hoặc có ngoại lệ được duyệt.

**Kết luận:** Đối chiếu PP-PI đúng không chỉ là kiểm tổng mẻ **12,6 triệu đồng**. Với **ME-20**, cần chứng minh **60 kg PP-20 tạo 600.000 đồng recovery**, **12 triệu đồng còn lại được chia SP-A/SP-B đúng 3:1 thành 9 triệu/3 triệu**, đồng thời **1.000 kg vật chất được giải thích đầy đủ** và **A2 chờ QM không bị loại khỏi 600 kg đã sản xuất**. Số dư process order chỉ được xác nhận sau khi ghép đúng **các dòng debit/credit đã post, giá trị nhập kho, trạng thái chất lượng, WIP/variance và settlement** của cùng kỳ và cùng đối tượng.
