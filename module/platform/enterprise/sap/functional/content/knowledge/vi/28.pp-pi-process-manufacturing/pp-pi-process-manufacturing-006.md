# Đối chiếu xuất vật tư, xác nhận pha và nhập nhiều lô từ cùng một mẻ

## 1. Mục tiêu, phạm vi và câu hỏi nghiệp vụ

Trong **SAP PP-PI (Production Planning for Process Industries)**, một mẻ sản xuất có thể dùng nhiều nguyên liệu và công đoạn phối trộn, rồi cho ra **nhiều đồng sản phẩm, phụ phẩm, nhiều lô thành phẩm và hao hụt**. Việc process order báo hoàn thành không bảo đảm rằng **vật tư đã xuất đủ, xác nhận pha đã ghi một lần, các lô đã nhập đúng, trạng thái chất lượng đã được kiểm soát và giá trị FI/CO đã đối chiếu**.

Đây là bài thuộc chương **Sản xuất theo mẻ SAP PP-PI**, dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán liên phân hệ** để nhận diện sai lệch. Trọng tâm bài là **một process order ME-20 tại nhà máy NM01**, chứ không phải các lệnh lắp ráp, đơn sản xuất theo đơn bán hay công việc bảo trì độc lập trong bộ tình huống.

Sau khi học, người học cần làm được:

1. Truy chuỗi **master recipe/production version → process order → xuất nguyên liệu → xác nhận phase/process message → nhập đồng sản phẩm/phụ phẩm theo batch → QM → FI/CO**.
2. Kiểm tra phiên bản công thức, **potency/nồng độ, UoM conversion, batch validity, QM status và dung tích bồn** trước khi xuất vật tư.
3. Phân biệt **process/phase confirmation**, **goods issue** và **goods receipt**; không dùng một xác nhận pha làm bằng chứng tự động rằng tất cả chứng từ kho đã post.
4. Lập **cân bằng khối lượng 1.000 kg**, nhận diện phần phụ phẩm 60 kg hay hao hụt 40 kg bị bỏ sót, kể cả khi có nhiều lot/batch.
5. Phân biệt **sản lượng đã sản xuất, hàng còn chờ kiểm và tồn có thể dùng** khi SP-A được tách thành A1/A2.
6. Đối chiếu **giá trị 12.600.000 đồng của mẻ**, khoản ghi giảm từ phụ phẩm và phân bổ chi phí đồng sản phẩm; kiểm tra material documents, FI documents và CO order actuals.
7. Thiết kế phép thử lỗi **thiếu phiếu nhập PP-20**, **nhập nhầm A2 vào A1**, **lặp confirmation/process message**, và mô hình truy xuất khi phối lô A3.

> **Dữ liệu nguồn:** PRACTICE_CONTEXT_ID=nha-may, phần nội dung sau YAML front matter của ca **“NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy”**; nhà máy **NM01**, **tháng 06/2026**, giờ Việt Nam. Tất cả mã là mã học tập, số tiền là **đồng Việt Nam**, **bỏ qua thuế**. Các nhánh **MO-06, SO-M6, MX-01/EQ-01** là độc lập và **không được cộng chi phí, vật tư, sản lượng hoặc chứng từ vào ME-20**.

> **Giới hạn SAP:** Transaction/app, loại chứng từ movement, co-product settlement, batch classification, process instruction/PI sheet, MES interface, QM inspection lot và cách tự động hạch toán phụ thuộc **S/4HANA release/edition, PP-PI customizing và tích hợp thực tế**. Mã movement type **261/262, 101/102, 531/532** bên dưới chỉ là các ví dụ thường gặp ở cấu hình hỗ trợ; phải tra đúng movement/transaction key trên hệ thống trước khi sửa hoặc kiểm thử. Ví dụ giá trị không thay thế các phương pháp Material Ledger/Actual Costing hoặc chuẩn kế toán của doanh nghiệp.

## 2. Chọn đúng đối tượng: một mẻ, nhiều chứng từ

### 2.1. Khái niệm và khóa đối chiếu

| Khái niệm | Vai trò | Điều phải truy được |
|---|---|---|
| **Master recipe / production version** | Công thức, phase, tài nguyên, định mức và phiên bản hợp lệ | CT-02 ngày hiệu lực 18/06/2026, order tham chiếu đúng |
| **Process order** | Đối tượng điều khiển phối trộn và tập hợp actual cost | **ME-20**, status, plant, ngày, material quantities |
| **Component goods issue** | Xuất NL-40, nước khỏi tồn đến mẻ theo nghiệp vụ | Material document/year/item, batch, quantity, UoM, order reference |
| **Phase confirmation** | Ghi nhận đã thực hiện công đoạn, lượng, thời gian, yield/scrap nếu cấu hình | Phase/operation, confirmation ID, status, actual measured quantity |
| **Process message / PI sheet / MES event** | Truyền dữ liệu sản xuất từ nhà máy vào ERP nếu có | Message key, event time, processing status, linked documents |
| **Co-product receipt** | Nhập SP-A và SP-B được sản xuất từ cùng một mẻ | Material, quantity, batch A1/A2/B1, storage location, order |
| **By-product receipt** | Nhập PP-20 là phụ phẩm có giá trị thu hồi | 60 kg, reference ME-20, kho/tài khoản valuation đúng |
| **QM inspection** | Xác định lô nào đủ điều kiện xuất dùng | A1/B1 đạt; A2 chờ; inspection lot/usage decision khi có |
| **FI/CO posting** | Giá trị tồn, chênh, giá thành theo ME-20 | G/L line, CO actual, FI document linked material posting |
| **Batch genealogy** | Nguồn–đích khi trộn/tách hoặc chuyển lô | Parent batches A1/A2 → A3 trong nhánh thử riêng |

**Không lấy mỗi số process order làm khóa duy nhất của mọi dòng.** ME-20 có thể có **hai lần goods issue**, nhiều **goods receipt items** và nhiều **confirmations**. Khóa chứng từ vật tư cần đủ **material document + year + item**, batch, movement/reversal reference và process order. Một process message có thể sinh các chứng từ riêng hoặc chỉ ghi dữ liệu quá trình, tùy thiết kế.

### 2.2. Ranh giới PP, MM, QM, CO và FI

```mermaid
flowchart TD
    A["Recipe CT-02 + production version"] --> B["Process order ME-20"]
    B --> C["Batch selection: NL-40; nước"]
    C --> D["MM Goods Issue đến ME-20"]
    B --> E["Pha / phase confirmation hoặc process message"]
    D --> F["Cân bằng thực tế của mẻ"]
    E --> F
    F --> G["Goods receipts: SP-A A1/A2; SP-B B1; PP-20"]
    G --> H["QM: A1/B1 đạt, A2 chờ"]
    G --> I["MM/FI: tồn kho và valuation"]
    D --> J["CO: actual cost của ME-20"]
    E --> J
    I --> K["Đối chiếu FI/CO: cost split / settlement"]
    J --> K
    H --> L["Available stock và genealogy"]
    K --> M["Close khi số lượng / giá trị / chứng từ đều khớp"]
    L --> M
```

**Cốt lõi:** “Pha đã xong” là **sự kiện thực thi**, “xuất nguyên liệu” là **biến động kho**, “nhập thành phẩm” là **biến động kho sản phẩm**, “QM release” là **quyết định chất lượng**, còn “chi phí mẻ đã được phân bổ” là **kết quả CO/FI**. Có thể các bước liên kết tự động, nhưng người đối chiếu phải **đọc từng chứng từ/line thực tế**, không suy chứng từ từ một status khác.

### 2.3. Cấp hạt dữ liệu tránh cộng trùng

| Thước đo | Đơn vị hạt | Không được cộng nhầm |
|---|---|---|
| Lượng nguyên liệu đã xuất | Material movement item theo batch và order | Xuất 250 kg và process message báo đã cân 250 kg thành 500 kg |
| Lượng đã xác nhận pha | Phase confirmation/event ID và order | Message được gửi lặp thành hai lượt sản xuất |
| Lượng đồng sản phẩm đã nhận | Goods receipt item theo material **và batch** | Hai lô A1/A2 thành hai process orders khác |
| Lượng tồn khả dụng | Material/batch/plant/stock status tại cùng thời điểm | Hàng trong quality inspection như unrestricted stock |
| Chi phí ME-20 | Cost line và cost object, accounting period | Nguyên liệu đã nằm trong 12,6 triệu lại cộng thêm lần hai |
| Sản lượng sau blend A3 | Chuyển đổi lô có source batch reference | Tính A3 như **80 kg sản xuất mới** ngoài 600 kg SP-A |

## 3. Dữ liệu đầu bài ME-20: kiểm tra trước khi post

### 3.1. Công thức và nguyên liệu

| Tham số | Công thức chuẩn | Dữ liệu thực cho ME-20 |
|---|---:|---:|
| Quy mô mẻ | **1.000 kg** | **1.000 kg** |
| Nguyên liệu hoạt tính | **200 kg** nồng độ **50%** | **250 kg** lô **NL-40**, nồng độ **40%** |
| Nước | **800 kg** | **750 kg** |
| Lượng hoạt chất mục tiêu | **100 kg** | **100 kg** |
| Dung tích/giới hạn bồn | **1.000 kg** | Không được vượt **1.000 kg** |
| Công thức cần dùng | Theo phiên bản hợp lệ | **CT-02**, hiệu lực từ **18/06/2026** |
| Ngày mẻ | — | **20/06/2026** |
| Phiếu cân | — | **250.000 g = 250 kg** NL-40 |

**Tính hoạt chất:**

\[
m_{\text{hoạt chất chuẩn}}=200\times 50\%=100\ \text{kg}.
\]

\[
m_{\text{NL-40 thực cần}}=\frac{100}{40\%}=250\ \text{kg};
\quad m_{\text{nước}}=1.000-250=750\ \text{kg}.
\]

\[
m_{\text{hoạt chất thực}}=250\times40\%=100\ \text{kg}.
\]

**Kết luận:** Dùng **250 kg NL-40 + 750 kg nước** vừa giữ **100 kg hoạt chất**, vừa không vượt bồn **1.000 kg**. Nếu lấy **200 kg NL-40 40% + 800 kg nước** như định mức 50% cũ, chỉ đạt **80 kg hoạt chất**; đó là lỗi **potency/recipe adjustment**, không thể khắc phục bằng một journal FI.

### 3.2. Chọn lô nguyên liệu hợp lệ

| Lô nguyên liệu | Trạng thái nguồn | Quyết định cho ME-20 ngày 20/06 |
|---|---|---|
| **NL-40** | Nồng độ thực **40%**, hết hạn **30/06**, **đã đạt kiểm nghiệm** | **Dùng 250 kg** nếu stock/batch đáp ứng |
| **NL-39** | Hết hạn **19/06** | **Loại**, không cấp cho mẻ ngày 20/06 |
| **NL-41** | **Chưa được duyệt** | **Không cấp**, dù có lượng tồn |

Lô tồn vật lý và lô **được phép dùng** không đồng nghĩa. Khi chọn batch, cần kiểm tra **shelf life/expiry, quality inspection/stock status, batch classification potency, plant/SLoc và authorization**. Một vật tư đã qua kiểm nhưng chưa được hệ thống cho phép xuất có thể cần kiểm tra QM usage decision/stock posting, không được ép status để vượt kiểm soát.

**Không tự đưa lô NL-39 hoặc NL-41 vào phép tính dự phòng.** Ca đã chỉ định NL-40 hợp lệ. Nếu material master/lot master không phản ánh đúng, phân loại MASTER_DATA/QM rồi xử lý theo phê duyệt trước khi GI.

### 3.3. Kết quả pha và output đã được quan sát

| Loại đầu ra | Material và batch | Lượng | Chất lượng tại mốc trước khi release A2 |
|---|---|---:|---|
| Đồng sản phẩm | **SP-A / A1** | **400 kg** | Đạt |
| Đồng sản phẩm | **SP-A / A2** | **200 kg** | **Chờ kiểm**, chưa khả dụng |
| Đồng sản phẩm | **SP-B / B1** | **300 kg** | Đạt |
| Phụ phẩm | **PP-20** | **60 kg** | Có giá trị thu hồi 10.000 đồng/kg; không tự suy trạng thái QM |
| Hao hụt | Không là material receipt | **40 kg** | Ghi riêng, không nhập kho |
| **Tổng mẻ** | | **1.000 kg** | 900 kg đồng sản phẩm + 60 kg phụ phẩm + 40 kg hao hụt |

**Đồng sản phẩm** SP-A và SP-B là hai material output của cùng process order, không phải hai mẻ khác nhau. **A1 và A2** là **hai batch của cùng SP-A**; không tạo vật tư SP-A hai lần trên báo cáo và không nhập **600 kg SP-A** ở một dòng tổng *cộng thêm* 400/200 kg đã receipt.

**Phụ phẩm PP-20** là output có thể nhập và có **giá trị thu hồi**; **hao hụt 40 kg** không phải PP-20, không được post như hàng tồn có giá trị.

## 4. Bộ số kiểm soát độc lập: khối lượng, chất lượng và giá trị

### 4.1. Cân bằng khối lượng

\[
\text{Input}=250\ \text{kg NL-40}+750\ \text{kg nước}
=\boxed{1.000\ \text{kg}}.
\]

\[
\text{Output/hao hụt}=400\ \text{A1}+200\ \text{A2}
+300\ \text{B1}+60\ \text{PP-20}+40\ \text{hao hụt}
=\boxed{1.000\ \text{kg}}.
\]

\[
\Delta_{\text{mass}}
=\text{Input}-\left(\text{co-products}+\text{by-product}+\text{loss}\right)
=1.000-1.000=\boxed{0\ \text{kg}}.
\]

Đây là **cân bằng khối lượng của bài giả định**, không phải mặc định mọi quy trình hóa học đều bảo toàn khối lượng theo các dòng sổ ở độ chính xác này. Trong hệ thống thực có thể có chuyển pha, bay hơi, thay đổi đơn vị, density, measurement tolerance và thành phần phụ cần quy đổi; phải theo **approved mass-balance boundary**.

### 4.2. Ba mẫu số sản lượng khác nhau

| Chỉ tiêu | Giá trị | Ý nghĩa |
|---|---:|---|
| SP-A đã sản xuất | **600 kg** | A1 400 + A2 200, **kể cả A2 đang chờ QM** |
| SP-B đã sản xuất | **300 kg** | B1 đạt |
| Tổng **đồng sản phẩm** | **900 kg** | 600 A + 300 B |
| Phụ phẩm | **60 kg** | Không phải đồng sản phẩm A/B |
| Hao hụt | **40 kg** | Không nhập kho |
| Đồng sản phẩm **khả dụng trước khi A2 đạt** | **700 kg** | A1 400 + B1 300 |
| Đồng sản phẩm **khả dụng sau khi A2 đạt** | **900 kg** | A1 400 + A2 200 + B1 300 |

Trong ví dụ, **tỷ lệ thu hồi tính cả phụ phẩm** theo khối lượng = \((900+60)/1.000=96\%\); **hao hụt** = \(40/1.000=4\%\). Nếu KPI chỉ tính **đồng sản phẩm**, yield = \(900/1.000=90\%\). Phải công bố định nghĩa KPI, **không dùng hai tỷ lệ này thay nhau**.

**Không cộng 60 kg PP-20 vào chỉ tiêu “đồng sản phẩm khả dụng 700/900 kg”**. Phụ phẩm có một dòng tồn riêng và trạng thái chất lượng riêng nếu nghiệp vụ yêu cầu.

### 4.3. Cơ sở giá trị không được cộng lần hai

Nguồn thực hành cho:

- **Tổng chi phí mẻ trước khoản giảm phụ phẩm:** **12.600.000 đồng**.
- **Giá trị thu hồi phụ phẩm PP-20:** **60 kg × 10.000 đồng/kg = 600.000 đồng**.
- **Chi phí còn phân bổ cho hai đồng sản phẩm:** **12.600.000 − 600.000 = 12.000.000 đồng**.
- **Trọng số được duyệt:** 3 phần cho **SP-A**, 1 phần cho **SP-B**, tính trên **tổng chi phí còn lại của hai dòng sản phẩm** trong case.

Không có danh mục chi tiết tách riêng **giá NL-40, giá nước, nhân công, năng lượng, giá theo standard price hay lot valuation** trong dữ kiện ME-20. Vì vậy **không tự sáng tạo các thành phần chi phí** để cộng thêm vào 12.600.000. Cần đối chiếu con số tổng với CO actual cost trong một môi trường thực tế, nhưng phép tính bài học chỉ sử dụng số đã cho.

### 4.4. Kết quả chi phí mong đợi

\[
C_{\text{net}}=12.600.000-60\times10.000=12.000.000\ \text{đồng}.
\]

\[
C_{\text{SP-A}}=12.000.000\times\frac{3}{3+1}
=\boxed{9.000.000\ \text{đồng}}.
\]

\[
C_{\text{SP-B}}=12.000.000\times\frac{1}{3+1}
=\boxed{3.000.000\ \text{đồng}}.
\]

| Đồng sản phẩm | Tổng sản lượng | Chi phí phân bổ | Đơn giá bình quân theo case |
|---|---:|---:|---:|
| **SP-A (A1+A2)** | 600 kg | **9.000.000 đồng** | **15.000 đồng/kg** |
| **SP-B (B1)** | 300 kg | **3.000.000 đồng** | **10.000 đồng/kg** |
| **Tổng** | **900 kg** | **12.000.000 đồng** | Không có một đơn giá bắt buộc cho hai material khác nhau |

Số **15.000 đồng/kg** được tính trên **đủ 600 kg SP-A đã sản xuất**, dù **A2 200 kg chưa được QM release**. Đó là **giả định rõ ràng của bộ tình huống**, không phải quy tắc mặc định rằng SAP cho phép dùng hàng chưa qua kiểm.

Nếu chỉ cần **kiểm soát phân bổ nội bộ theo cùng đơn giá/kg** của SP-A, có thể tính \(400\times15.000=6.000.000\) cho A1 và \(200\times15.000=3.000.000\) cho A2; nhưng **không tự coi đây là các material/FI document values đã post** nếu price control và co-product settlement thực tế dùng phương pháp khác. Trong kế toán sản xuất SAP, **goods receipt valuation, joint product apportionment, settlement/variance và Material Ledger/Actual Costing** có thể tạo chênh lệch giữa giá nhập ban đầu với giá cuối cùng.

## 5. Kiểm tra master recipe, process order và quyền tác nghiệp

### 5.1. CT-02 phải hợp lệ tại ngày mẻ

Mẻ **ME-20 ngày 20/06/2026** phải tham chiếu **CT-02**, công thức có hiệu lực từ **18/06/2026** theo dữ liệu thực hành. Trước khi xác nhận đã dùng CT-02, hãy kiểm tra:

| Đối tượng | Bằng chứng tối thiểu | Lỗi có thể gặp |
|---|---|---|
| **Production version / master recipe** | Version được chọn, valid-from date, material/plant, recipe group/counter | Process order dùng công thức cũ hoặc sai plant |
| **BOM/material list** | Thành phần NL-40, nước, alternative và quantity basis | Sai số lượng khi dùng thành phần potency khác |
| **Phase/operation sequence** | Các phase phối/kiểm/đóng, control key, resource và quan hệ | Xác nhận sai phase hoặc không có điểm ghi thực cân |
| **Batch determination** | NL-40 đúng status, expiry, potency | Dùng NL-39 quá hạn hoặc NL-41 chưa release |
| **Process order ME-20** | Order number, status, release, component list, target yield | Xác nhận sản xuất khi order chưa hợp lệ |
| **Batch management** | SP-A/SP-B/PP-20 có chính sách batch, batch number và classification | Nhập A2 vào A1 hoặc thiếu truy xuất |
| **Goods movements/backflush** | Chức năng nào post GI/GR, tự động hay thủ công | Hai luồng cùng post 250 kg GI |
| **QM inspection setup** | Inspection type, quality stock, usage decision, batch status | A2 bị coi là unrestricted trước khi đạt |
| **Cost allocation structure** | Co-product flags, apportionment structure, equivalence ratios và settlement rule | Cost split sai 3:1 hoặc ghi giảm PP-20 hai lần |

**Không đồng nhất thay công thức do nồng độ với sửa master recipe vĩnh viễn.** Trong ca học tập, cần lưu **bản tính 250 kg NL-40 + 750 kg nước đã được duyệt cho mẻ này**, nguồn assay 40% và reference CT-02. Nếu bản recipe vẫn hiển thị định mức chuẩn 200/800, phải có **cơ chế điều chỉnh batch quantity/recipe hoặc process order** theo quy trình thiết kế, với approval trước GI; không tự ghi rằng CT-02 gốc đã thay đổi.

### 5.2. Kiểm soát authorization và segregation of duties

Một người vận hành có thể nhập thông số cân nhưng không được phép:

- Chọn lô nguyên liệu **quá hạn hoặc đang quality inspection** để xuất.
- Sửa **potency** mà không có kết quả kiểm nghiệm và approval.
- Tự chuyển **A2 từ quality stock sang unrestricted** thay người quyết định QM.
- Đổi **equivalence factors/settlement rule** mà không có FI/CO owner duyệt.
- Xóa/repost material document đã ghi chỉ để làm số báo cáo đẹp.

Phân công tối thiểu: **Production/PP-PI owner** chịu trách nhiệm trình tự và xác nhận mẻ; **MM/warehouse** đối chiếu xuất nhập; **QM** quyết định chất lượng; **CO/FI** xác nhận valuation/cost allocation; **integration/MES owner** giải quyết message lặp hoặc thất bại. Kết quả thực hành trên QAS **không đồng nghĩa** được phép thay cấu hình hay post production.

### 5.3. Baseline phải được lưu trước thao tác

Ghi snapshot: ME-20/status, CT-02/effective date, tài liệu potency NL-40, batch status NL-39/40/41, quantity 250/750, output plan 600/300/60/40, QM status A1/A2/B1, các material documents đang có, cost totals và thời điểm chụp. **Không khởi chạy nhập bù khi chưa biết material/financial documents đã post thực tế**.

## 6. Luồng thao tác: xuất vật tư, xác nhận pha, nhập lô

### 6.1. Tách ba bước ghi nhận

```mermaid
flowchart TD
    A["ME-20 released, CT-02 valid"] --> B["Chọn NL-40 đủ hạn/QM"]
    B --> C["Tính 250 kg NL-40 + 750 kg nước"]
    C --> D["Weighing: 250.000 g NL-40"]
    D --> E["Xuất vật tư / goods issue"]
    E --> F["Xác nhận phase: thực cân/pha"]
    F --> G{"Có auto goods movement?"}
    G -->|Có| H["Kiểm tra material docs do confirmation/message sinh"]
    G -->|Không| I["Post và kiểm tra từng GI/GR theo quy trình"]
    H --> J["Kết quả vật lý 1.000 kg"]
    I --> J
    J --> K["GR SP-A: A1=400; A2=200"]
    J --> L["GR SP-B: B1=300"]
    J --> M["GR by-product PP-20=60"]
    J --> N["Record process loss=40"]
    K --> O["QM: A1 đạt, A2 hold"]
    L --> P["QM: B1 đạt"]
    M --> Q["CO/FI: reduce batch cost 600.000"]
    N --> R["Mass balance + FI/CO reconciliation"]
    O --> R
    P --> R
    Q --> R
```

Đường đi có thể thay đổi theo mức tự động hóa. Ví dụ, **process messages** có thể kích hoạt goods movements; **phase confirmation** có thể tự backflush component hoặc sinh goods receipt nếu được cấu hình. Vì vậy **một hoạt động thực tế không được tự động biến thành hai lần post**: xác định **chủ sở hữu mỗi goods movement** và liên kết theo reference.

### 6.2. Checkpoint I0–I7

| Checkpoint | Dữ liệu cần đối chiếu | Tiêu chí |
|---|---|---|
| **I0 — Order** | ME-20, CT-02, ngày 20/06, status | Đúng production version/recipe đã duyệt |
| **I1 — Batch/quality** | NL-40 nồng độ 40%, hết hạn 30/06, đã kiểm | Không dùng NL-39/NL-41 |
| **I2 — Weighing** | Phiếu cân 250.000 g, nước 750 kg | UoM quy đổi và potency đúng |
| **I3 — Goods issue** | GI NL-40 250 kg, nước 750 kg nếu quản lý tồn | Material/order/batch, amount và reversal status đúng |
| **I4 — Phase confirmation** | ME-20/phase, actual quantities, user/time/message | Không trùng confirmation, không tạo GI thứ hai |
| **I5 — Output receipts** | A1=400, A2=200, B1=300, PP-20=60 | Đúng material + batch + movement reference |
| **I6 — QM & loss** | A1/B1 đạt, A2 hold 200; loss 40 | Available co-product 700 kg trước QM release |
| **I7 — CO/FI/close** | Total 12,6m, by-product 0,6m, net 12m split 3:1 | Reconcile cost và material quantity, exceptions đã xử lý |

**Lưu ý I3:** Nước có thể là material stock-managed hoặc được xử lý qua consumption/measurement khác, tùy cấu hình. Đầu bài cho biết **750 kg nước đã dùng**, không cung cấp **stock location, material ID, GI document hoặc giá của nước**. Do đó khi làm lab thực tế, ghi nước là **đầu vào vật lý bắt buộc**, nhưng chỉ kết luận **có GI vật tư nước** sau khi kiểm tra thiết kế tồn kho và chứng từ thực tế.

## 7. Xuất vật tư cho ME-20: truy lô và lượng thực

### 7.1. Tái lập số lượng trước post

| Component | Batch | Planned baseline | Thực tế cần dùng | Quyết định |
|---|---|---:|---:|---|
| Nguyên liệu nồng độ 50% theo công thức chuẩn | Không chỉ định | 200 kg | **Không sử dụng như nguyên liệu thực của ca** | Dùng làm điểm so sánh potency |
| Nguyên liệu **NL-40**, potency **40%** | **NL-40** | Phải điều chỉnh từ baseline | **250 kg** | Cho phép theo quality/expiry được xác nhận |
| Nước | Theo cấu hình thực tế | 800 kg trong chuẩn | **750 kg** | Không vượt bồn |
| **Tổng** | | **1.000 kg** | **1.000 kg** | Input mass balance |

Kiểm chứng conversion: **250.000 g / 1.000 = 250 kg**. Không ghi **250.000 kg** vì đọc nhầm gram thành kilogram, và không post 200 kg theo formula chuẩn rồi thêm 250 kg nữa như hai lô nguyên liệu. Phải có **một bộ actual consumption** đúng.

### 7.2. Goods issue trong hệ thống

Trong deployment hỗ trợ SAP GUI, việc xuất component theo process order có thể thực hiện bằng **goods movement**, ví dụ movement **261**, và đảo bằng **262**, hoặc bằng confirmation/backflush hay process message. Với SAP Fiori, dùng các ứng dụng được cấp quyền tương ứng. Trước khi post:

1. Chọn đúng **process order ME-20**, plant và storage location.
2. Chọn **NL-40** với material ID tương ứng và batch đã QM release, tránh NL-39/NL-41.
3. Chọn **250 kg** sau conversion/approval; nếu price/stock UoM khác thì kiểm tra conversion master.
4. Nếu nước được quản lý theo material issue, ghi **750 kg** theo setup; nếu không, lưu evidence cân/sử dụng trong process message hoặc hồ sơ kỹ thuật.
5. Kiểm tra status **reservation, backflush flag, previously posted GI** và open quantity trước khi post.
6. Sau post, đọc lại **material document + accounting document** (nếu movement có valuation) và order actual consumption.

**Không assume mọi goods issue phát sinh cùng lúc với phase confirmation.** Một material có thể đã được xuất thủ công trước, rồi confirmation từ MES đến muộn và kích hoạt backflush. Nếu hai luồng không có chặn trùng, actual issue có thể tăng gấp đôi; phải đối chiếu theo **reference của phase, weighing ticket, reservation/material document và process order**.

### 7.3. Đối chiếu lượng GI theo công thức

\[
\text{NL-40 issued net}
=\sum \text{GI 250 kg}-\sum\text{return/reversal (nếu có)}
=250\ \text{kg}.
\]

Trong case không có GI reversal hoặc giao dịch khác; vì vậy số thực mong đợi là **250 kg**, không phải 500 kg. Một phiếu cân có thể được gửi nhiều lần qua interface nhưng **physical consumption vẫn chỉ 250 kg**.

**Các số vật tư 5.000.000, 1.030.000 hoặc 206 vòng G1** thuộc **lệnh lắp ráp MO-06** của case, **không liên quan** vật tư NL-40/nước của ME-20. Không dùng chúng để định giá input mẻ phối trộn.

### 7.4. Đọc bút toán và CO actual

Một GI có valuation thường giảm giá trị tồn nguyên liệu và ghi chi phí/tài khoản liên quan đến process order theo **account determination** của MM–FI/CO; ví dụ logic **Có inventory / Nợ production order consumption**. Tuy nhiên source case **không cho giá nguyên liệu/nước**, nên **không tính được FI amount của từng GI** chỉ từ 250/750 kg. Người kiểm thử phải:

- Đọc **material movement** để xác nhận quantity/batch.
- Đọc **FI document** nếu movement có financial impact để lấy actual amount/G/L/ledger.
- Đọc **CO actual line items** của ME-20 để xác nhận order receiver/cost element.
- Đối chiếu tổng cost mẻ **12.600.000 đồng** theo nguồn case, **không cộng lại FI GI vào con số này** như chi phí bổ sung nếu nó đã nằm trong tổng.

## 8. Xác nhận pha: vật lý, MES/process message và SAP confirmation

### 8.1. Confirmation chứng minh điều gì?

Trong PP-PI, **phase confirmation** thường ghi nhận hoạt động đã thực hiện, thời gian, yield/scrap hoặc dữ liệu nghiệp vụ được thiết kế. Nếu dùng **PI sheet/XSteps/process instructions**, các kết quả cân/pha có thể được gửi qua **process messages**, middleware hoặc MES. Một confirmation có thể tự kích hoạt goods movements **chỉ khi được cấu hình**.

Đối với ME-20, cần liên kết ít nhất:

| Nhóm | Bằng chứng |
|---|---|
| Order/phase | ME-20, phase đúng, resource/bồn theo recipe nếu có |
| Version | CT-02 hiệu lực từ 18/06, ngày thực hiện 20/06 |
| Cân nguyên liệu | 250.000 g NL-40 = 250 kg; phiếu cân có ID duy nhất |
| Tính công thức | 40% potency, 100 kg hoạt chất, 750 kg nước |
| Sự kiện xác nhận | Confirmation/process message ID, event time, receipt/processing time, user/system |
| Result | Batch/output confirmations và chứng từ GR nếu được kích hoạt |
| Material handling | GI 250/750 đã post chưa, có error hay duplicate? |

**Không cần invent mã confirmation hoặc timestamp riêng cho ME-20**: nguồn chỉ cho ngày 20/06 và số phiếu cân theo khối lượng. Các ID/time phải lấy từ hệ thống khi lab vận hành, không tự tạo làm dữ liệu chứng minh.

### 8.2. Thời điểm sản xuất, truyền và ghi sổ có thể khác nhau

Một MES có thể ghi **event time** khi hoàn tất cân/pha và gửi message vào ERP trễ. Hệ thống phải giữ được:

- **Thời điểm thực tế:** Khi đã cân hoặc pha.
- **Thời điểm nhận/xử lý:** Khi ERP nhận message.
- **Posting date/period:** Ngày kế toán của GI/GR theo rule.
- **Business idempotency key:** Khóa để tránh **xử lý sự kiện lặp thành số lượng hay chi phí lặp**.

Nếu chỉ biết message đã nhận thành công nhưng không thấy material document, kiểm tra **status xử lý và mối liên hệ giữa message và goods movement**. Nếu message gửi lại, xác minh **đã tồn tại target confirmation/GI/GR** trước khi retry.

### 8.3. Ngăn trùng theo reference chứ không theo số tiền

Một khóa nghiệp vụ nên được định nghĩa theo triển khai, ví dụ **source system + process order + phase + weighing ticket/event ID + message type**, có xét partial confirmation và event version. Không dùng quy tắc “cùng 250 kg là duplicate” vì **hai lần cân hợp lệ có thể trùng lượng**; cũng không dùng “timestamp khác là sự kiện mới” khi một message được retry.

**Một event đã được chấp nhận chỉ tạo các chứng từ downstream theo thiết kế một lần.** Nếu event được gửi lại, ghi log **duplicate/reprocessed** và liên kết về target cũ. Khi interface lặp nhưng trước đó có partial failure, cần phân loại **đã tạo confirmation nhưng chưa GI**, **đã GI nhưng chưa confirmation** hoặc **đã post đầy đủ** để xử lý đúng phần thiếu.

### 8.4. Nếu xác nhận pha có yield/scrap

Trong case, **900 kg đồng sản phẩm + 60 kg phụ phẩm + 40 kg hao hụt** là một phân rã sản lượng từ **cùng mẻ**, nhưng chưa có định nghĩa field yield/scrap của từng phase. Vì vậy không post **900 kg yield của phase** rồi lại post **900 kg yield của từng co-product** như hai production receipts độc lập nếu thiết kế không yêu cầu.

Thực hành đúng là đọc **phase confirmation fields, process message semantics và material movement mapping** để xem:

1. Giá trị nào là **measurement** hoặc **cân bằng kỹ thuật**.
2. Giá trị nào sinh **material document**.
3. Giá trị nào ghi **scrap/loss** không có tồn.
4. Giá trị nào là **co-product/by-product** thực nhận.

Với hai đồng sản phẩm, **SP-A 600 kg** không thể được đồng nhất với toàn bộ **process-order yield** nếu order có nhiều outputs và valuation/cost apportionment được thiết kế theo từng material.

## 9. Nhập nhiều lô từ cùng mẻ: co-products, by-product và QM

### 9.1. Trên chứng từ đích phải có những dòng nào?

| Loại nhập | Material | Batch | Quantity | Cùng source process order |
|---|---|---|---:|---|
| Goods receipt đồng sản phẩm | **SP-A** | **A1** | **400 kg** | **ME-20** |
| Goods receipt đồng sản phẩm | **SP-A** | **A2** | **200 kg** | **ME-20** |
| Goods receipt đồng sản phẩm | **SP-B** | **B1** | **300 kg** | **ME-20** |
| Goods receipt phụ phẩm | **PP-20** | Theo thiết kế batch thực tế, **không tự đặt mã** | **60 kg** | **ME-20** |
| Hao hụt | Không là hàng nhập | Không | **40 kg** | Ghi nhận riêng trên cân bằng/confirmation |

**Cùng ME-20** là thông tin liên kết nguồn. Một mẻ có **ít nhất bốn dòng receipt về mặt nghiệp vụ** và **ba batch được đặt tên cho đồng sản phẩm**. Hệ thống có thể tách hoặc gộp các dòng vào một/nhiều material documents tùy quy trình; do đó **không bắt buộc phải có đúng bốn số chứng từ vật tư**, nhưng số lượng ròng và truy xuất của từng material/batch phải khớp.

Trong SAP S/4HANA, **goods receipt for order** thường có thể dùng movement **101**, reverse **102**. Với **by-product** được mô hình bằng component âm, một số cấu hình sử dụng **531** khi ghi nhận phụ phẩm và **532** để đảo; cấu hình khác có cơ chế tương ứng. Không viết rule cứng “PP-20 bắt buộc 531” cho mọi plant: phải kiểm tra **material list/co-product indicator, item category, movement configuration và actual document**.

### 9.2. Cần xác minh gì trước khi post GR?

1. **Order reference:** ME-20, không nhầm MO-06 hoặc một lệnh khác.
2. **Material:** SP-A hay SP-B; **material khác nhau** không thể gộp thành một item.
3. **Batch number:** A1/A2/B1; số batch phải được kiểm tra **duy nhất theo phạm vi batch-level** của SAP, không chỉ theo tên hiển thị.
4. **Quantity và UoM:** 400/200/300 kg; nếu cân ở gram, quy đổi và rounding theo material master.
5. **Stock type:** A2 phải đi vào **quality inspection/blocked hoặc status ngăn sử dụng** theo thiết kế; không nhận A2 như hàng đủ điều kiện xuất.
6. **Valuation:** account assignment và cost/stock value theo co-product/by-product customizing; không tự định khoản từ bài này nếu chưa rõ price control.
7. **Document/duplicate:** kiểm tra reference source, existing receipt và reversed items trước khi post/bổ sung.

**Một dòng “SP-A 600 kg” trong report tổng không phải chứng từ vật tư bổ sung.** Người kiểm thử phải drill vào **A1 400 + A2 200** rồi roll-up lại 600; nếu vừa có A1/A2 và một dòng receipt tổng 600 được post độc lập, kết quả **SP-A 1.200 kg** là tín hiệu double posting.

### 9.3. Trạng thái QM làm thay đổi lượng được phép dùng, không làm thay đổi lượng đã sản xuất

| Mốc | SP-A/A1 | SP-A/A2 | SP-B/B1 | Co-product đã sản xuất | Co-product khả dụng |
|---|---:|---:|---:|---:|---:|
| **Trước QM release A2** | 400 kg đạt | **200 kg hold** | 300 kg đạt | **900 kg** | **700 kg** |
| **Sau QM release A2** | 400 kg đạt | **200 kg đạt** | 300 kg đạt | **900 kg** | **900 kg** |

Đối với **material managed by QM**, nguồn kiểm chứng có thể là inspection lot, result recording, **usage decision** và stock posting vào unrestricted-use. Đối với workflow khác, có thể có **batch status management**, QA approval và stock type phù hợp. Phải xác định **cả quyết định chất lượng và trạng thái tồn** đã được cập nhật theo quy trình; chỉ đổi “đạt” trên Excel hoặc đọc result recording không đủ để khẳng định hàng đã khả dụng trong ERP.

Trong dữ kiện nguồn: **A1 và B1 đã đạt**, **A2 chờ kiểm 200 kg**. Không gán thêm một kết quả kiểm nghiệm cho PP-20 khi nguồn chưa cung cấp.

### 9.4. Vì sao cost split vẫn dùng 600 kg A ngay khi A2 đang chờ?

Case quy định **“dùng số lượng đã sản xuất để phân bổ ngay cả khi A2 còn chờ kiểm”**. Vì vậy:

- **Khối lượng sản xuất để phân bổ:** SP-A **600 kg**, SP-B **300 kg**.
- **Khối lượng được phép sử dụng trước QM release:** A1 **400** + B1 **300** = **700 kg** đồng sản phẩm.
- **Giá trị phân bổ SP-A** vẫn **9.000.000 đồng**, không điều chỉnh xuống tỷ lệ 400/600 hoặc **chuyển chi phí A2 sang B1**.

**Quality stock** và **production yield/cost basis** là hai góc nhìn khác nhau. Nếu hệ thống tính chi phí theo phương pháp khác với giả định, phải ghi rõ **variance so với bài học** và xin CO owner giải thích; không giả định có thể đổi giá trị theo status QM mà không có chứng từ kế toán.

## 10. Phụ phẩm PP-20: lỗ hổng 60 kg và 600.000 đồng

### 10.1. Nhánh lỗi do bỏ phiếu nhập phụ phẩm

Một test trong PRACTICE_CONTEXT yêu cầu **cố ý bỏ phiếu nhập PP-20** để tạo lỗi. Về thực tế sản xuất, dòng PP-20 vẫn là **60 kg output** và có **giá trị 600.000 đồng**, nhưng hệ thống chưa có receipt được liên kết với ME-20.

| Kiểm soát | Khi đầy đủ | Khi thiếu PP-20 receipt |
|---|---:|---:|
| A1 + A2 | 600 kg | 600 kg |
| B1 | 300 kg | 300 kg |
| PP-20 | **60 kg** | **0 kg được ghi nhận** |
| Hao hụt đã ghi | 40 kg | 40 kg |
| **Khối lượng giải thích được** | **1.000 kg** | **940 kg** |
| **Khối lượng chưa giải thích** | **0 kg** | **60 kg** |
| Giá trị ghi giảm từ phụ phẩm | **600.000 đồng** | **Thiếu 600.000 đồng** |

\[
\text{Missing output quantity}
=1.000-(600+300+0+40)
=\boxed{60\ \text{kg}}.
\]

\[
\text{Missing by-product credit}
=60\times10.000
=\boxed{600.000\ \text{đồng}}.
\]

**Kết luận:** Lỗi ở đây là **goods receipt/valuation chưa ghi** của PP-20, không phải mất 60 kg thực tế, không phải tạo thêm 60 kg SP-A hoặc SP-B. Tính thiếu và truy chứng từ trước khi chọn thao tác sửa.

### 10.2. Vì sao không được chỉ tăng hao hụt lên 100 kg?

Nếu báo cáo thiếu 60 kg PP-20 và người dùng sửa **loss từ 40 thành 100 kg**, phép tính số học sẽ tròn \(900+100=1.000\). Nhưng business outcome bị sai:

1. PP-20 đã được **thu hồi vật lý**; không thể tự coi 60 kg thu hồi là mất mát.
2. **Inventory PP-20 thiếu 60 kg**.
3. **Cost credit 600.000 đồng** chưa được ghi.
4. Yield/loss KPI sai và có thể che sự cố hạch toán.

Sửa đúng là **xác minh PP-20 receipt chưa tồn tại**, sau đó **nạp bù đúng phiếu** theo mechanism thực tế, reference ME-20, đúng 60 kg, price/valuation rule và approval. Nếu một message vẫn đang queue hoặc đã sinh target document thì xử lý **idempotent retry** theo thiết kế; không post thêm khi target đã có.

### 10.3. Nếu thiếu phiếu nhưng FI đã ghi giảm thì sao?

Không khẳng định cứ thiếu material receipt là **cả quantity và cost credit đều chưa có**, vì có thể một accounting/interface document đã post độc lập hoặc xử lý partial. Hãy kiểm tra:

- Material receipt **PP-20 60 kg** có tồn tại ở movement history không?
- FI/CO có **credit/reduction 600.000 đồng** gắn cùng process order chưa?
- Một **journal điều chỉnh thủ công** đã được post trước đó không?
- Có reversal, parked document hoặc message đang xử lý không?

Kết quả mong đợi của **nhánh test đơn giản** là thiếu cả phiếu và khoản giảm, nhưng trước khi khắc phục trên SAP phải **đọc thực trạng** để không ghi giảm 600.000 hai lần. Nếu discrepancy là **chỉ thiếu quantity** hoặc **chỉ thiếu valuation**, cần owner FI/MM xác định đúng bước sửa.

### 10.4. Reconciliation sau khi nạp bù

Sau correction:

\[
\text{Mass balance}=600+300+60+40=1.000\ \text{kg}.
\]

\[
\text{Net co-product cost}=12.600.000-600.000=12.000.000\ \text{đồng}.
\]

Acceptance cần đủ **PP-20 material/batch/quantity/reference**, **FI/CO cost effect theo thiết kế**, tổng 600/300 co-products **không đổi**, A1/A2/B1 không sinh thêm receipts và mất cân bằng **60 kg/600.000 đồng** đã được giải thích. Không coi message status “Success” là đủ nếu chưa đọc target material và FI documents.

## 11. Phân bổ chi phí đồng sản phẩm và đối chiếu FI/CO

### 11.1. Phân biệt thu hồi phụ phẩm và chia chi phí đồng sản phẩm

Trong case:

1. Tập hợp **12.600.000 đồng** chi phí mẻ ME-20 theo actual/cost model.
2. Ghi nhận PP-20 **60 kg × 10.000 đồng/kg = 600.000 đồng** làm khoản **giảm chi phí cần phân bổ** theo thiết kế.
3. **12.000.000 đồng** còn lại được phân bổ **3 phần cho SP-A, 1 phần cho SP-B**.

**Không áp tỷ lệ 3:1 trên tổng 12,6 triệu rồi trừ thêm 600.000 từ SP-A hoặc SP-B.** Tỷ lệ áp dụng trên **net 12 triệu**. Không cộng phụ phẩm vào 900 kg co-product để tính **cost per kg** của SP-A/SP-B như thể chúng là cùng material.

### 11.2. Bảng đối chiếu cost

| Thành phần | Dấu trong mô hình cost case | Giá trị |
|---|---|---:|
| Chi phí mẻ ME-20 trước reduction | + | **12.600.000 đồng** |
| Ghi giảm từ phụ phẩm PP-20 | − | **600.000 đồng** |
| Chi phí ròng còn phải chia | = | **12.000.000 đồng** |
| SP-A nhận 3/4 | Allocated out | **9.000.000 đồng** |
| SP-B nhận 1/4 | Allocated out | **3.000.000 đồng** |
| Chênh lệch phân bổ | 12.000.000 − 9.000.000 − 3.000.000 | **0 đồng** |

Một mô hình bút toán quản trị **minh họa bản chất**:

| Sự kiện | Nợ/Có hoặc tác động kinh tế | Lưu ý |
|---|---|---|
| Xuất nguyên liệu + hoạt động sản xuất | **Ghi nhận chi phí vào ME-20** theo FI/CO | Không có chi tiết price để viết amounts từng GI |
| Nhập phụ phẩm PP-20 | **Tăng tồn phụ phẩm và ghi giảm chi phí có thể phân bổ** | Ghi nhận 600.000 theo rule case |
| Nhập SP-A/SP-B | **Tăng tồn co-products**, các dòng cost được phân bổ theo thiết kế | GR có thể ở standard cost, điều chỉnh khi settlement |
| Phân bổ/settlement | **9m cho SP-A, 3m cho SP-B** theo case | Kiểm tra structure/receiver/ledger |

**Không xem bốn hàng trên là một FI journal bắt buộc**: SAP có thể hạch toán GR trước tại standard price rồi phân bổ variance khi settle; joint production có thể cần **apportionment structure và equivalence numbers** ở từng accounting period. Cần kiểm tra order settlement rule, co-product master flags và material/valuation settings trước khi so FI actual với ví dụ.

### 11.3. Thử thay trọng số sang 2:1

Đây là **nhánh giả lập độc lập** của cùng mẻ, không post song song với nhánh 3:1:

\[
C_A'=12.000.000\times\frac{2}{3}
=\boxed{8.000.000\ \text{đồng}};
\quad
C_B'=12.000.000\times\frac{1}{3}
=\boxed{4.000.000\ \text{đồng}}.
\]

| Phương án | SP-A | SP-B | Tổng | Có thay physical output? |
|---|---:|---:|---:|---|
| **3:1 được duyệt** | **9.000.000** | **3.000.000** | **12.000.000** | Không |
| **2:1 thử nghiệm** | **8.000.000** | **4.000.000** | **12.000.000** | Không |
| **Chênh A/B** | **−1.000.000** | **+1.000.000** | **0** | Không |

Đơn giá tính toán nếu cần: A \(8.000.000/600\approx13.333{,}33\) đồng/kg; B \(4.000.000/300\approx13.333{,}33\) đồng/kg. **Tổng chi phí 12 triệu không đổi**, chỉ thay cách phân chia. Không đổi **định lượng 600/300/60/40**, batch status QM hay giá trị phụ phẩm vì thay apportionment ratio.

Một thay đổi trọng số thực tế phải có **approval CO/FI** và kiểm soát version/simulation; **không thay allocation structure trên production** chỉ để thử bài tập.

### 11.4. Điểm đọc theo từng phân hệ

| Phân hệ | Bằng chứng | Câu hỏi |
|---|---|---|
| **PP-PI** | ME-20, status, recipe CT-02, phase confirmations | Mẻ có đúng 1.000 kg input/output và phase đúng? |
| **MM Inventory** | GI 250/750 nếu quản lý tồn; GR A1/A2/B1/PP-20 | Quantity, UoM, batch, stock type, reversal, movement refs đúng? |
| **QM** | Assay NL-40, inspection status A2 | Có dùng nguyên liệu đủ điều kiện? 200 kg A2 còn hold không? |
| **CO** | Actual cost mẻ và cost allocation result | Total 12,6m, reduction 0,6m, split 9m/3m đúng? |
| **FI** | G/L line items của material movements, settlement và valuation | Có credit PP-20? Debits/credits cân? Đúng ledger/period? |
| **Integration/MES** | Phase/event IDs, message/queue, target docs | Có lặp/late message hoặc missing downstream post? |

**Báo cáo tổng đúng không đủ**: ví dụ SP-A total 600 kg vẫn có thể sai truy xuất nếu toàn bộ đã bị nhập vào A1, và FI 12 triệu vẫn có thể không khớp **tồn PP-20**. Phải kiểm tra **theo batch và theo từng document reference**.

## 12. Nhánh sau kiểm nghiệm: phối A1 và A2 thành A3, giữ truy xuất

### 12.1. Dữ kiện và điều kiện tiên quyết

Nguồn thực hành yêu cầu một **nhánh phối lô**: sau khi **A2 200 kg đạt kiểm tra**, lấy **50 kg từ SP-A/A1** và **30 kg từ SP-A/A2** để phối thành **80 kg SP-A/A3**. Phải ghi rõ **hai lô cha A1 và A2** trong hồ sơ batch genealogy.

| Batch SP-A | Trước phối | Chuyển vào A3 | Sau phối |
|---|---:|---:|---:|
| **A1** | 400 kg | **−50 kg** | **350 kg** |
| **A2** | 200 kg | **−30 kg** | **170 kg** |
| **A3** | 0 kg | **+80 kg** | **80 kg** |
| **Tổng SP-A** | **600 kg** | **0 kg ròng** | **600 kg** |

**Không tiến hành lấy 30 kg A2 nếu A2 vẫn chờ QM**. Dòng 12.1 là nhánh **sau khi A2 đạt/được phép dùng**, không phải điều chỉnh kết quả khi A2 còn hold. Trạng thái khả dụng của A3 sau phối phải dựa trên **quy trình QM và batch release của A3** nếu có; source không nêu quyết định QM riêng cho A3 nên **không tự khẳng định A3 đã unrestricted**.

### 12.2. Batch genealogy và cân bằng khối lượng

```mermaid
flowchart LR
    P["Process order ME-20"] --> A1["SP-A / A1: 400 kg"]
    P --> A2["SP-A / A2: 200 kg"]
    P --> B1["SP-B / B1: 300 kg"]
    A1 -->|"50 kg"| A3["SP-A / A3: 80 kg"]
    A2 -->|"30 kg"| A3
    A1 --> A1R["A1 còn 350 kg"]
    A2 --> A2R["A2 còn 170 kg"]
```

\[
\text{A3}=50_{\mathrm{A1}}+30_{\mathrm{A2}}
=80\ \text{kg}.
\]

\[
\text{SP-A sau phối}=350_{\mathrm{A1}}+170_{\mathrm{A2}}
+80_{\mathrm{A3}}=\boxed{600\ \text{kg}}.
\]

Lô A3 **không phải 80 kg sản lượng ME-20 mới phát sinh**; nó được tạo từ **80 kg SP-A đã tồn tại**. Trong hệ thống, hoạt động này có thể được mô hình hóa bằng **batch-to-batch transfer, rework/blending order, repacking process hoặc process order riêng** tùy thiết kế/traceability. Nhưng ở mọi mô hình, **nguồn A1 và A2 phải giảm ròng 50/30 và batch A3 tăng 80**, có thể truy ra hai parent và **không tăng tổng SP-A**.

### 12.3. Giá trị khi phối A3

Theo **đơn giá tính toán nội bộ 15.000 đồng/kg SP-A** của nhánh 3:1:

| Batch | Lượng sau phối | Giá trị minh họa khi dùng 15.000 đồng/kg |
|---|---:|---:|
| A1 | 350 kg | **5.250.000 đồng** |
| A2 | 170 kg | **2.550.000 đồng** |
| A3 | 80 kg | **1.200.000 đồng** |
| **SP-A tổng** | **600 kg** | **9.000.000 đồng** |

Giá trị **1.200.000 đồng A3** tương ứng **750.000 đồng lấy từ A1 + 450.000 đồng lấy từ A2** theo phép tính học tập. Đây là **chuyển giá trị giữa các batch**, **không phải thêm 1,2 triệu chi phí sản xuất mới**. Nếu giao dịch phối có chi phí bổ sung hoặc valuation khác trên SAP thực tế, phải lấy từ chứng từ/CO và giải thích độc lập; nguồn case không cấp con số đó.

### 12.4. Tiêu chí truy xuất

1. A3 có batch record phù hợp, nguồn A1/A2 và material SP-A.
2. Source movements giảm A1 **50 kg**, A2 **30 kg** đúng mốc và status.
3. Target tăng A3 **80 kg**, không tạo tiếp một receipt mới từ ME-20 cho cùng 80 kg.
4. Các source documents liên kết với A3; khi điều tra **batch quality issue**, có thể tìm ngược cả A1 và A2.
5. Sau posting, SP-A tổng **600 kg**; nếu A2 đã được QM release, stock quantities A1/A2/A3 được phân loại theo status thực tế.

**Không dùng A3 để “bù” 60 kg PP-20 bị thiếu**. Đây là hai sự kiện khác bản chất: một bên là **biến đổi batch trong SP-A**, một bên là **by-product output của ME-20**.

## 13. Nhánh lỗi nhập sai batch: 200 kg A2 bị ghi vào A1

### 13.1. Dấu hiệu và chênh lệch

Nguồn mô tả **một phép thử độc lập**: nhập nhầm **200 kg vốn thuộc A2** vào **A1**. Khi đó một trường hợp sổ sai có thể là:

| Batch SP-A | Đúng theo mẻ | Sai khi gộp A2 vào A1 | Chênh |
|---|---:|---:|---:|
| **A1** | **400 kg** | **600 kg** | **+200 kg** |
| **A2** | **200 kg** | **0 kg** | **−200 kg** |
| **Tổng SP-A** | **600 kg** | **600 kg** | **0 kg** |

**Grand total SP-A vẫn bằng 600 kg**, nhưng genealogy và QM hoàn toàn sai. Nếu A1 là lô đạt và A2 chờ kiểm, một báo cáo chỉ nhìn material-level có thể hiển thị **600 kg SP-A đã sẵn sàng** dù đúng ra trước QM release chỉ có **400 kg SP-A** và **300 kg SP-B**, tức **700 kg đồng sản phẩm**.

### 13.2. Sửa theo chứng từ nguồn và phê duyệt

Quy trình bài học yêu cầu **đảo đúng phiếu sai trước khi ghi lại vào A2**, không post thêm 200 kg ngay:

1. Tìm **material document/year/item** đã post sai **SP-A/A1 +200 kg**, cùng process order ME-20 và thời điểm.
2. Kiểm tra liệu batch A1 có **stock movement downstream**, consumption hoặc delivery ảnh hưởng 200 kg sai hay không. Nếu đã có downstream, cần kế hoạch sửa chain theo batch tracing và approvals; không tự đảo mù.
3. **Reverse/cancel đúng receipt sai** bằng transaction/app/movement được hệ thống cho phép, giữ link original–reversal và trạng thái kế toán.
4. **Post lại receipt SP-A/A2 200 kg** theo batch/material/order đúng, vào trạng thái **chờ kiểm**, cùng nguồn sản xuất thực.
5. Đọc lại **stock per batch, QM inspection lot/status, FI material postings, process order GR history** để đảm bảo chỉ đúng 600 kg SP-A.
6. Đối chiếu **A1 400, A2 200, B1 300**; **A2 chưa được xuất dùng** trước QM release.

**Không dùng một stock adjustment tùy tiện chỉ để cuối ngày cân tổng.** Một số quy trình có thể dùng **batch-to-batch transfer** khi bản chất nghiệp vụ thật là chuyển batch; nhưng ca này mô tả **receipt ban đầu hạch toán sai batch**, nên phải làm đúng workflow reverse/repost mà source yêu cầu, để giữ audit trail.

### 13.3. Hai hậu quả của cách sửa sai

- **Post thêm A2 200 mà chưa reverse A1 200 sai:** SP-A thành **800 kg**, mass balance bị vượt +200 kg, inventory/valuation có thể bị ghi trùng.
- **Đổi tên batch trên report mà không sửa material document/QM:** Tổng SP-A có thể trông đúng nhưng **stock status, truy xuất nguồn, kiểm nghiệm và FI/CO references** vẫn sai.

**Đóng lỗi chỉ khi hai chiều đều đúng:** **số lượng tổng** và **nhận dạng batch**. Nếu có chênh lệch FI do reverse/repost ở kỳ khác hoặc giá định khoản khác, phải có đối chiếu cùng period/ledger và FI approval.

## 14. Runbook điều tra end-to-end cho ME-20

### 14.1. Quy tắc đọc trước, sửa sau

Trình tự dưới đây dành cho **SAP Functional trên môi trường được cấp quyền**. Với các deployment hỗ trợ SAP GUI, có thể gặp các ứng dụng/transaction như **COR3** (display process order), **COR6N** (confirm process order), **MIGO** (goods movements), **MB51/Material Documents** (movement history), **MSC3N** (display batch), **QA32** (inspection/usage decision), **KOB1/CO actual reports** và **FI journal display**. Tên ứng dụng, khả năng post/co-product handling và quyền ở SAP Fiori/Cloud khác nhau: phải dùng chức năng được dự án phê duyệt.

| Bước | Đọc gì? | Bằng chứng kết luận |
|---|---|---|
| **R0 — Scope** | Process order ME-20, plant NM01, ngày 20/06, source IDs | Không lẫn MO-06/SO-M6 hoặc chi phí bảo trì |
| **R1 — Recipe** | CT-02 effective 18/06, formula/production version | Phù hợp mẻ 1.000 kg và potency adjustment |
| **R2 — Input QC** | NL-40 40%, expiry 30/06, QM passed; NL-39/41 excluded | Không dùng expired/unapproved lots |
| **R3 — Weigh & GI** | Ticket 250.000 g, water 750 kg, GI docs/quantities | Actual 250 kg NL-40, 750 kg nước, no duplicate |
| **R4 — Confirmation** | Phase ID, result, message IDs, retries/logs | Một event thực = một tập posting hợp lệ |
| **R5 — GR batches** | A1 400, A2 200, B1 300, PP-20 60 | Đúng material, batch, stock type/order reference |
| **R6 — QM & loss** | A2 hold 200, A1/B1 passed, loss 40 | Co-product usable 700 trước release, 900 sau |
| **R7 — Cost & FI** | Order actual 12,6m, PP-20 0,6m, net 12m, ratio 3:1 | SP-A 9m, SP-B 3m theo case, FI/CO consistent |
| **R8 — Exceptions** | Missing PP-20, wrong batch, pending queue, reversal | Có root cause, owner, action và retest |
| **R9 — Close** | Material docs + confirmations + QM + CO/FI readback | Mass variance 0 và không có unresolved exception |

### 14.2. Không suy trạng thái từ một màn hình

- **Order confirmation complete** không bảo đảm **material receipts complete**: thiếu PP-20 vẫn có thể làm 60 kg không được phản ánh.
- **Inventory quantity của SP-A khớp 600** không bảo đảm **batch split đúng**: lỗi A1/A2 có thể che trong tổng.
- **Goods receipt đủ 900 co-products** không bảo đảm **QM release đủ 900**: A2 vẫn chờ.
- **FI/CO net 12m** không bảo đảm mass balance 1.000 kg: có thể cost đã chỉnh thủ công còn PP-20 chưa receipt.
- **A3 stock tăng 80** không chứng minh sản lượng mới: phải có source batch issues 50/30.

Để chẩn đoán chính xác, đối chiếu **theo cùng source/process order + material + batch + movement + time + fiscal period**.

### 14.3. Mẫu incident và chứng cứ thay đổi

| Field | Ví dụ nếu thiếu PP-20 |
|---|---|
| Case ID | **NM06-ME20-BYP-001** (mã giả định của bản thực hành) |
| Plant / Process order | **NM01 / ME-20** |
| Production date | **20/06/2026** |
| Expected output | 600 A + 300 B + 60 PP-20 + 40 loss |
| Actual output recorded | 600 A + 300 B + 0 PP-20 + 40 loss |
| Missing quantity | **60 kg** |
| Missing cost credit | **600.000 đồng** theo giá trị nguồn |
| Root cause candidate | Thiếu by-product material receipt; cần xác minh target chưa tồn tại |
| Before evidence | Material movement history, order report, process messages, FI/CO |
| Action | Nạp bù **đúng phiếu PP-20** theo authorization và reference |
| After evidence | PP-20 material/financial documents, total mass 1.000 kg, net co-product 12m |
| Owner / Approval | PP-PI + MM + FI/CO owner và workflow được duyệt |
| Status | Chỉ PASS sau readback, không dựa vào thông báo “posted” |

Nếu báo cáo nguyên nhân chưa xác định được, ghi **ROOT_CAUSE_UNDETERMINED**, không sửa customizing hay master tùy tiện. Với trường hợp nhầm A1/A2, incident phải ghi **batch-level discrepancies + QM risk**, dù total SP-A không lệch.

### 14.4. Gắn loại nguyên nhân với hành động đúng

| Nhóm nguyên nhân | Ví dụ ở ME-20 | Phương án điều tra |
|---|---|---|
| **CONFIG** | By-product movement mapping không chạy, batch/QM setting không đúng design | Control key, movement mapping, account determination, QM inspection |
| **MASTER_DATA** | CT-02/production version, assay, NL-40 expiry, batch status hoặc UoM conversion sai | Recipe/material/batch master validity, change control |
| **TRANSACTION** | Xuất 200 kg thay 250 kg; nhập nhầm A2 vào A1; bỏ PP-20 receipt | Material/confirmation docs, reverse/repost đúng nghiệp vụ |
| **INTERFACE/MES** | Message lặp hoặc đến muộn, confirmation có nhưng GI/GR thiếu | Correlation IDs, message status, target documents, idempotent retry |
| **QM** | A2 bị đưa ra unrestricted trước usage decision | Inspection lot, status, stock posting, approval |
| **FI/CO** | Không ghi reduction PP-20 hoặc sai apportionment 3:1 | Order cost lines, by-product value, settlement rule, G/L |
| **REPORTING** | Cộng sản lượng A3 như mới; lấy A2 hold như available | Scope, batch/stock type, movement sign, report grain |
| **AUTHORIZATION** | Không được phép thay batch status/cost allocation | Roles, approval và segregation of duties |

**Không “chữa” thiếu PP-20 bằng cách tăng quantity SP-A hoặc posting FI journal không có material receipt**. Không “chữa” A2 chờ kiểm bằng cách đổi available-stock filter để cả 900 kg hiện như đã đạt. Mỗi correction cần đúng lớp nguồn.

## 15. Bộ test chức năng và tiêu chí nghiệm thu

### 15.1. UAT theo input, process, output, QM và cost

| Test ID | Điều kiện thử | Kết quả kỳ vọng |
|---|---|---|
| **T01 – Đúng recipe** | Process order ME-20 ngày 20/06/2026 | Chọn **CT-02** hiệu lực 18/06 |
| **T02 – Potency** | 1.000 kg mẻ, NL-40 **40%** | **250 kg NL-40 + 750 kg nước** = 100 kg hoạt chất |
| **T03 – Scale/UoM** | Phiếu cân **250.000 g** | ERP nhận **250 kg**, không 250.000 kg |
| **T04 – Giới hạn bồn** | Thử giữ 250 NL-40 nhưng dùng 800 nước | **1.050 kg** vượt mức 1.000, phải bị phát hiện |
| **T05 – Batch hết hạn** | NL-39 hết hạn 19/06, mẻ 20/06 | **Không cấp** NL-39 |
| **T06 – Batch chưa duyệt** | NL-41 chưa QM release | **Không cấp** NL-41 |
| **T07 – Batch hợp lệ** | NL-40 hết hạn 30/06, đã đạt QM | Có thể cấp **250 kg** nếu stock và phân quyền đủ |
| **T08 – Goods issue** | Xuất vật tư cho ME-20 | Net issue NL-40 **250 kg**, nước **750 kg vật lý**, không double posting |
| **T09 – Confirmation** | Phase/process message của ME-20 | Đúng source event/phase; confirmation chỉ tạo movements theo config |
| **T10 – Duplicate message** | Gửi lại cùng event sau khi target đã post | Không tăng thêm GI/GR, confirmation/cost |
| **T11 – Multiple co-product lots** | GR A1 400 + A2 200 + B1 300 | SP-A **600**, SP-B **300**, đúng batch/reference |
| **T12 – By-product receipt** | Nhập **PP-20 60 kg** | Quantity 60, cost reduction **600.000 đồng** theo case |
| **T13 – Mass balance** | Cộng outputs và loss | 600 + 300 + 60 + 40 = **1.000 kg** |
| **T14 – A2 on hold** | Trước kiểm nghiệm A2 | Available co-products **700 kg**, không xuất A2 |
| **T15 – A2 released** | QM đã duyệt và stock chuyển hợp lệ | Available co-products **900 kg** |
| **T16 – Cost split** | Chi phí 12,6m, by-product 0,6m, ratio 3:1 | SP-A **9m**, SP-B **3m**, balance 0 |
| **T17 – Alternative ratio** | Giả lập **2:1** độc lập | SP-A **8m**, SP-B **4m**, total không đổi |
| **T18 – Missing PP-20** | Bỏ phiếu receipt của PP-20 | 940 kg giải thích được, thiếu 60 kg và 600.000 đồng |
| **T19 – Wrong batch** | Ghi 200 kg A2 vào A1 | Reverse đúng phiếu sai rồi repost A2, tổng SP-A 600 |
| **T20 – A3 blending** | A2 đã release; 50 A1 + 30 A2 | A3 **80**, A1 **350**, A2 **170**, total SP-A 600 |
| **T21 – FI/CO readback** | Sau material movements/settlement | Theo cùng ledger/period, không double credit/cost |
| **T22 – Scope isolation** | Có dữ liệu MO-06, SO-M6, PM-22 trong practice | Không đưa vào chi phí/sản lượng ME-20 |

**Đây là tiêu chí nghiệp vụ**, không phải cam kết mọi trường hợp lỗi được SAP chặn mặc định bằng một popup. Với negative tests như nhập quá dung tích, batch expired hoặc message duplicate, cần kiểm tra **validation, custom logic hoặc quy trình kiểm soát** đã được cấu hình trong môi trường thử nghiệm; **không cố ý xuất lô bị cấm trong production**.

### 15.2. Ma trận cân đối trước và sau xử lý

| Chỉ số | Dữ liệu đúng | Khi thiếu PP-20 | Sau correction đúng |
|---|---:|---:|---:|
| Input NL-40 | 250 kg | 250 kg | 250 kg |
| Input nước | 750 kg | 750 kg | 750 kg |
| SP-A A1+A2 | 600 kg | 600 kg | 600 kg |
| SP-B B1 | 300 kg | 300 kg | 300 kg |
| By-product PP-20 | **60 kg** | **0 kg được ghi sổ** | **60 kg** |
| Hao hụt | 40 kg | 40 kg | 40 kg |
| Output/loss giải thích | **1.000 kg** | **940 kg** | **1.000 kg** |
| Missing mass | **0 kg** | **60 kg** | **0 kg** |
| By-product credit | **600.000 đồng** | **0 đồng theo nhánh lỗi** | **600.000 đồng** |
| Net co-product cost | **12.000.000 đồng** | **Chưa đạt trạng thái cost close hợp lệ** | **12.000.000 đồng** |
| SP-A allocated / SP-B allocated | **9m / 3m** | Không được duyệt close | **9m / 3m** |

**Cẩn trọng về số tiền khi thiếu phiếu:** Nếu chỉ nhìn toán học và tạm bỏ reduction, còn **12,6 triệu chi phí chưa giảm**. Không tự kết luận đã được **phân bổ 12,6 triệu cho A/B** theo một cấu hình chưa biết; trạng thái đúng phải là **đang cần đối chiếu/correction trước cost close**, không ghi 12,6 triệu thành cơ sở phân bổ hợp lệ rồi cố bù sau.

### 15.3. Acceptance theo từng chiều

Một process order ME-20 chỉ được coi đạt khi:

1. **Master đúng:** CT-02 hiệu lực, batch NL-40 hợp lệ, potency adjustment và phiếu cân lưu vết.
2. **Input đúng:** net 250 kg NL-40 + 750 kg nước, không vượt bồn, không double GI.
3. **Confirmation đúng:** phase/event phản ánh đúng một lần hoạt động thực; document/status tham chiếu được.
4. **Output đúng:** SP-A/A1 400, SP-A/A2 200, SP-B/B1 300, PP-20 60; loss 40 không nhập kho.
5. **QM đúng:** A1/B1 đạt, A2 hold trước release; không vượt quyền dùng batch.
6. **Mass đúng:** input 1.000 = output co-products 900 + by-product 60 + loss 40.
7. **Cost đúng:** tổng 12,6m, reduction 0,6m, net 12m, split 3:1 = A9m/B3m theo case, giải thích được FI/CO postings.
8. **Traceability đúng:** khi phối A3, nguồn A1/A2 và quantity được lưu; tổng SP-A không nhân.
9. **Controls đúng:** missing/wrong receipts được sửa có reversal reference, user approval, no duplicate, evidence đầy đủ.

### 15.4. Mẫu checklist và biên bản nghiệm thu

| Field | Giá trị mẫu |
|---|---|
| Case / Practice ID | **NM-06 / nha-may** |
| Process order | **ME-20** |
| Plant / date | **NM01 / 20/06/2026** |
| Master recipe | **CT-02**, valid from 18/06 |
| Material assay | **NL-40 40%**, QA passed, expiry 30/06 |
| Planned conversion | **250.000 g = 250 kg**, water 750 kg |
| Input mass | **1.000 kg** |
| Co-products | SP-A A1 400 + A2 200; SP-B B1 300 |
| By-product / loss | PP-20 60 kg / loss 40 kg |
| Stock quality | A1/B1 đạt, A2 200 chờ QM |
| Available co-products | 700 kg trước release A2, 900 kg sau |
| Cost and apportionment | 12,6m − 0,6m = 12m; A 9m, B 3m |
| Confirmation / material / FI IDs | Điền **số chứng từ thực tế**, không bịa |
| Missing receipts / duplicates | Không, hoặc issue ID và owner |
| Approval | PP-PI/MM/QM/CO/FI được phân công |
| Readback status | PASS chỉ khi có chứng từ và đối chiếu thực tế |

## 16. Bài tập thực hành

Mỗi ca dưới đây là **một phép thử độc lập**. Với bài thay đổi tỷ lệ cost hoặc thử lỗi, phải **khôi phục trạng thái ME-20 chuẩn trước ca tiếp theo**, không cộng các sai lệch giả định thành sự kiện cùng xảy ra.

### Đề A — Potency và giới hạn bồn

Công thức chuẩn mẻ 1.000 kg cần 200 kg nguyên liệu **50%** và 800 kg nước. Khi dùng NL-40 nồng độ **40%**, cần bao nhiêu NL-40 và nước để giữ **100 kg hoạt chất**? Nếu người vận hành vẫn thêm đủ 800 kg nước sau khi đã cân NL-40 đúng, kết quả về bồn ra sao?

### Đề B — Chọn lô nguyên liệu

Ngày **20/06/2026**: NL-39 hết hạn 19/06, NL-40 nồng độ 40% và đã đạt kiểm nghiệm, hết hạn 30/06; NL-41 chưa được duyệt. Chọn lô được phép cấp, nêu ít nhất hai kiểm tra phải làm trong MM/QM.

### Đề C — Quy đổi khối lượng

Phiếu cân ghi **250.000 g** NL-40, nhưng material document hiện ghi **250.000 kg**. Tính lượng đúng và loại nguyên nhân cần điều tra. Có thể sửa bằng cách giảm 249.750 kg trong một journal FI không?

### Đề D — Cân bằng mẻ

Input 250 NL-40 + 750 nước. Output co-products A1=400, A2=200, B1=300; phụ phẩm PP-20=60; loss=40. Tính mass variance, co-product yield và total recovered-product yield khi tính cả phụ phẩm.

### Đề E — Kiểm soát QM trước release

A1 400 kg đạt, B1 300 kg đạt, A2 200 kg chờ kiểm. Tính co-products đã sản xuất, lượng khả dụng và lượng chưa khả dụng. Có được tính A2 vào chi phí phân bổ SP-A theo **giả định case** không? Có được xuất A2 cho sản xuất/khách lúc đang hold không?

### Đề F — Thiếu phiếu PP-20

Xóa phiếu nhập **PP-20 60 kg** trong một bản sao kiểm thử độc lập, không làm thay đổi sản lượng vật lý. Tổng khối lượng có thể giải thích qua stock receipts và loss là bao nhiêu? Thiếu chi phí ghi giảm bao nhiêu? Nêu trình tự xử lý an toàn.

### Đề G — Co-product allocation

Total cost ME-20 **12.600.000 đồng**, by-product **60 kg × 10.000 đồng/kg**. Phân bổ net cost theo tỷ lệ **3:1** cho SP-A 600 kg và SP-B 300 kg. Tính total cost và cost/kg từng co-product.

### Đề H — Đổi tỷ lệ sang 2:1

Giữ nguyên physical output/cost và chỉ mô phỏng đổi trọng số phân bổ từ **3:1 sang 2:1**. Tính giá trị mới nhận cho A/B và so với phương án gốc. Có tăng tổng chi phí mẻ không?

### Đề I — Nhập nhầm batch

Lô A1 đúng ra 400 kg, A2 200 kg nhưng 200 kg của A2 bị nhập nhầm vào A1. Report SP-A vẫn là 600 kg. Vì sao không thể nghiệm thu? Điều gì xảy ra nếu post thêm A2 200 kg mà không reverse phiếu sai?

### Đề J — Phối A3 từ hai batch đã đạt

Sau khi QM release A2, phối **50 kg A1 + 30 kg A2 → 80 kg A3**. Tính A1/A2 còn lại, SP-A tổng sau phối, giá trị A3 theo đơn giá case **15.000 đồng/kg**, và yêu cầu truy xuất.

### Đề K — Message xác nhận đến lặp

Trong một bản sao kiểm thử, process message của cùng phiếu cân NL-40 **250 kg** đến ERP hai lần. Lượt đầu đã tạo GI thành công. Cần làm gì ở lượt thứ hai, và vì sao không được cộng hai message thành **500 kg actual consumption**?

### Đề L — Đóng mẻ khi chỉ xem tổng tiền

FI/CO report hiển thị **12.000.000 đồng net cost đã phân bổ** nhưng MM chưa có receipt PP-20 và report SP-A tổng 600 kg chỉ hiển thị **A1 600, A2 0**. Có thể nghiệm thu ME-20 không? Nêu bốn bằng chứng còn thiếu hoặc sai.

## 17. Đáp án tự đối chiếu

**A — Potency/recipe:** Nguyên liệu **250 kg NL-40** vì \(100/0{,}40=250\) kg; nước **750 kg** để tổng mẻ **1.000 kg** và active content 100 kg. Nếu lấy **250+800=1.050 kg**, **vượt bồn 50 kg**. Không tăng công suất bồn bằng thao tác ERP; phải giữ đúng 250/750 theo phê duyệt.

**B — Batch selection:** Chọn **NL-40**, đã đạt kiểm nghiệm, còn hạn đến **30/06/2026** tại ngày mẻ **20/06/2026**; xác nhận **40% potency** và available stock/status. **NL-39** hết hạn **19/06**, **NL-41** chưa được duyệt — không dùng. Kiểm tra QM usage decision/stock type, expiry và batch material/plant, không chỉ nhìn batch ID.

**C — UoM:** **250.000 g ÷ 1.000 = 250 kg**. Material document ghi 250.000 kg là sai nghiêm trọng ở lớp **quantity/UoM conversion hoặc thao tác nhập liệu/interface**; chênh lượng **249.750 kg** nếu hiểu đúng đơn vị. Phải kiểm tra phiếu cân và material movement, sau đó xử lý **reverse/correction goods issue** có approval; **journal FI không sửa tồn kho vật lý/batch consumption**.

**D — Mass balance:** Input **1.000 kg**; output/loss **400+200+300+60+40=1.000 kg**; variance **0 kg**. Co-product yield \(900/1.000=90\%\). Recovered product yield gồm co-products và by-product \((900+60)/1.000=96\%\). Loss \(40/1.000=4\%\). Không cộng hao hụt vào inventory.

**E — Quality hold:** Co-products sản xuất **900 kg**; trước QM release **700 kg khả dụng** (A1 400 + B1 300); **200 kg A2 chưa khả dụng**. Case **vẫn phân bổ chi phí SP-A theo đủ 600 kg** vì dùng output sản xuất, nhưng **không được xuất A2** khi chờ kiểm. Chỉ sau usage decision và stock update phù hợp, available co-products thành **900 kg**.

**F — By-product receipt missing:** Số đã giải thích là **600+300+40=940 kg**, thiếu **60 kg**. Khoản giảm chi phí bị thiếu là \(60\times10.000=\mathbf{600.000}\) đồng theo nhánh lỗi. Trước khi sửa: tìm PP-20 material/FI target, log, reversal và trạng thái queue. Nếu thật sự chưa post thì **nạp bù đúng phiếu PP-20** theo ME-20 và phê duyệt, đọc lại total **1.000 kg** và net co-product cost **12.000.000 đồng**; không tăng SP-A/SP-B hay loss.

**G — Split 3:1:** By-product credit **600.000 đồng**; net cost **12.000.000 đồng**. SP-A nhận \(12.000.000\times3/4=\mathbf{9.000.000}\) đồng; cost/kg **15.000 đồng/kg** trên **600 kg**. SP-B nhận \(12.000.000\times1/4=\mathbf{3.000.000}\) đồng; cost/kg **10.000 đồng/kg** trên **300 kg**. Tổng **12 triệu** đúng.

**H — Split 2:1:** SP-A nhận \(12.000.000\times2/3=\mathbf{8.000.000}\) đồng, thấp hơn case gốc **1.000.000**; SP-B nhận \(12.000.000\times1/3=\mathbf{4.000.000}\) đồng, cao hơn case gốc **1.000.000**. Tổng **12.000.000 đồng** và physical output **không đổi**. Không chạy cả hai ratio cùng lúc trên một accounting result.

**I — Wrong batch:** Ghi sai thành **A1 600/A2 0** thay vì **A1 400/A2 200**, dù SP-A total vẫn **600**. Không nghiệm thu vì **truy xuất và QM của 200 kg A2 sai**, có nguy cơ cho phép dùng hàng chưa kiểm. Cần **reverse đúng receipt 200 kg A1 sai**, rồi post đúng **A2 200 kg** vào quality status theo nguồn. Nếu chỉ thêm A2 mà không đảo A1, tổng SP-A thành **800 kg**, ghi trùng **200 kg** và có thể trùng valuation.

**J — A3 blend:** Sau khi lấy 50 kg từ A1 và 30 kg từ A2: **A1 còn 350 kg**, **A2 còn 170 kg**, **A3 = 80 kg**; SP-A tổng **350+170+80=600 kg**. Giá trị A3 minh họa \(80\times15.000=\mathbf{1.200.000}\) đồng, được **chuyển** từ A1 **750.000** và A2 **450.000** theo unit-cost case, không tạo doanh thu/chi phí mới. Ghi **hai lô cha** vào genealogy; status QM của A3 tùy quy trình, không tự gán unrestricted.

**K — Duplicate message:** Dùng **event/correlation ID và target material/confirmation docs** để xác minh lượt đầu đã post. Lượt lặp phải **được nhận diện và không post GI lần hai**; ghi log duplicate/retry theo hệ thống. Physical consumption chỉ **250 kg NL-40**; hai message không chứng minh có hai lần cân/pha. Nếu lượt đầu partial success, sửa riêng phần target còn thiếu với idempotency.

**L — Không nghiệm thu:** Ít nhất **(1) PP-20 receipt 60 kg thiếu**, **(2) cần kiểm chứng giá trị ghi giảm PP-20 600.000 đồng chứ không chỉ net cost report**, **(3) batch A1 bị ghi sai +200**, **(4) batch A2 thiếu 200 và QM hold không thể hiện**, **(5) mass balance/traceability sai**. Phải có material/FI document correction theo reference, status QM và CO actual reconciliation; **tổng SP-A 600** hay **FI net 12m** riêng lẻ không đủ.

## 18. Tài liệu chức năng và điểm tra cứu khi triển khai

Khi làm việc trên môi trường SAP cụ thể, nên đối chiếu **SAP Help Portal đúng S/4HANA release/edition** và cấu hình nội bộ đã duyệt ở các nhóm chủ đề:

- **SAP PP-PI — Process Orders, Master Recipes and Production Versions:** chọn recipe có hiệu lực, phase/control key, process order status và component assignment.
- **SAP PP-PI — Process Management, PI Sheets/XSteps and Process Messages:** mô hình thực cân, process confirmations, trigger goods movements, message status và retry.
- **SAP MM — Goods Issue/Goods Receipt for Process Orders:** GI theo order, co-product/by-product receipts, material document, reversal, batch/stock type và movement semantics.
- **SAP Batch Management — Batch Determination and Batch Genealogy:** chọn NL-40 hợp lệ, hết hạn, nồng độ, parent/child batch trace và batch-level stock.
- **SAP Quality Management — Inspection Lots and Usage Decisions:** inspection stock, quyết định chất lượng và release A2 đúng quyền.
- **SAP Controlling / Product Cost Controlling — Joint Production, Co-Products and By-Products:** apportionment structure, equivalence numbers, by-product credits, variance, settlement và price differences.
- **SAP Financial Accounting / Universal Journal:** FI amounts và G/L được sinh từ material/settlement postings; company code, fiscal period, ledger và currency.
- **SAP Integration / MES Interfaces:** process-message correlation, idempotent posting, duplicate events và backlog/monitoring.

Các tài liệu SAP giải thích **chức năng có thể cấu hình**, không chứng minh hệ thống của người học đã cấu hình đúng như case. Ví dụ movement types và transaction codes chỉ dùng sau khi **Functional owner** xác nhận.

### Thuật ngữ cần nhớ

| Thuật ngữ | Nghĩa |
|---|---|
| **PP-PI** | Production Planning for Process Industries — sản xuất theo quy trình/mẻ |
| **Process order** | Lệnh sản xuất theo mẻ, đối tượng tập hợp lượng và chi phí |
| **Master recipe** | Công thức và trình tự phase sản xuất theo quy trình |
| **Potency** | Nồng độ hoạt chất, quyết định lượng nguyên liệu cần dùng |
| **Phase confirmation** | Xác nhận thực thi một phase/operation trong process order |
| **PI sheet / process message** | Phiếu/luồng dữ liệu thực hiện quá trình sang ERP |
| **Goods issue (GI)** | Xuất vật tư và ghi biến động giảm tồn theo nghiệp vụ |
| **Goods receipt (GR)** | Nhập thành phẩm/đồng sản phẩm/phụ phẩm và ghi tồn |
| **Co-product** | Đồng sản phẩm được tạo ra từ một quá trình chung |
| **By-product** | Phụ phẩm có thể được thu hồi và ghi giá trị |
| **Process loss/scrap** | Hao hụt/phế liệu theo định nghĩa sản xuất, không mặc định là stock receipt |
| **Batch** | Lô vật tư/thành phẩm để quản lý chất lượng và truy xuất |
| **QM hold/release** | Trạng thái chờ/được phép sử dụng theo kiểm soát chất lượng |
| **Batch genealogy** | Dòng truy xuất từ các lô nguyên liệu/cha tới lô thành phẩm/con |
| **Apportionment structure** | Quy tắc phân chia chi phí chung cho đồng sản phẩm |
| **FI/CO** | Kế toán tài chính / kiểm soát chi phí và đối tượng nhận giá trị |
| **Idempotency** | Xử lý lặp cùng sự kiện nhưng không ghi nghiệp vụ hai lần |
| **Readback/reconciliation** | Đọc lại chứng từ đích và đối chiếu với source, số lượng/giá trị |

## 19. Kết luận và quy tắc quyết định

Với **ME-20** của nhà máy **NM01** ngày **20/06/2026**, một kết quả đúng phải đồng thời có:

1. **CT-02 hợp lệ** và bản tính potency 40%: **250 kg NL-40 đạt kiểm nghiệm + 750 kg nước = 1.000 kg**, đúng phiếu cân 250.000 g và giới hạn bồn.
2. **Một tập GI/confirmation hợp lệ**, không xuất NL-40 hai lần khi process message/MES event đến lặp.
3. **Nhiều receipts theo material/batch**: SP-A **A1 400 + A2 200**, SP-B **B1 300**, phụ phẩm **PP-20 60**, hao hụt **40 kg** ghi riêng.
4. **QM độc lập với sản lượng:** trước khi release A2, đồng sản phẩm đã sản xuất **900 kg** nhưng chỉ **700 kg khả dụng**; sau khi A2 đạt mới lên **900 kg**.
5. **Khối lượng cân bằng** 1.000 = 900 + 60 + 40; **giá trị cân bằng** 12.600.000 − 600.000 = 12.000.000, chia **SP-A 9 triệu / SP-B 3 triệu** theo tỷ lệ 3:1.
6. **Ngoại lệ được sửa ở đúng chứng từ:** thiếu PP-20 thì bổ sung 60 kg và cost credit có kiểm soát; nhầm A1/A2 thì reverse receipt sai và repost batch đúng, không tạo sản lượng ảo.
7. **Truy xuất sau phối không tăng sản lượng:** A3 80 kg lấy từ A1 50 và A2 30; A1 còn 350, A2 còn 170; tổng SP-A vẫn 600 kg.

**Một mẻ chỉ được nghiệm thu khi đối chiếu được cả ba mặt: lượng vật lý, trạng thái chất lượng và giá trị kế toán**, xuyên suốt **PP-PI → MM/QM → CO/FI**, kèm chứng từ nguồn–đích, approvals và kết quả đọc lại. Không dùng một confirmation “Success”, một dòng SP-A tổng 600 kg hoặc một net cost 12 triệu để thay thế các phép kiểm chứng theo batch và chứng từ.
