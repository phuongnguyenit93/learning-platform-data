# Phân biệt production order và process order theo cách tổ chức sản xuất của nhà máy

## 1. Mục tiêu và tình huống nghiệp vụ

Nhà máy có thể vận hành đồng thời **dây chuyền lắp ráp từng sản phẩm** và **quy trình phối trộn theo mẻ**. Cả hai đều cần kế hoạch, nguyên vật liệu, năng lực thiết bị, xác nhận sản lượng, kiểm tra chất lượng và hạch toán giá thành, nhưng cách tổ chức công việc và mô hình dữ liệu SAP không hoàn toàn giống nhau. Việc chọn sai loại lệnh có thể khiến người dùng không quản lý được **công đoạn/phase, công thức, lô nguyên liệu, đồng sản phẩm, phụ phẩm hoặc số lượng sản xuất dở dang** theo cách đã duyệt.

Trong **SAP_FUNCTIONAL**, người triển khai phải cấu hình và kiểm chứng quy trình sản xuất trên SAP, đồng thời truy vết **dữ liệu chủ → lệnh sản xuất → cấp phát vật tư → xác nhận → nhập kho/QM → chi phí CO → bút toán FI**. Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI**, tập trung vào câu hỏi: **khi nào sử dụng production order, khi nào sử dụng process order theo cách tổ chức sản xuất của nhà máy?**

Sau bài học, người học có thể:

1. Phân biệt **production order (lệnh sản xuất rời rạc)** với **process order (lệnh sản xuất quy trình/mẻ)** theo hoạt động thực tế, thay vì chỉ dựa vào tên vật tư.
2. Nhận diện vai trò của **BOM/routing/work center** và **BOM/master recipe/resources/phases**, cùng production version, validity và order type.
3. Giải thích vì sao **lắp ráp MO-06** nên được mô hình hóa theo production order trong bài tập, còn **phối trộn ME-20** là ứng viên phù hợp cho process order.
4. Đối chiếu **số lượng cấp phát, phế phẩm, làm lại, đồng/phụ sản phẩm, chất lượng và cân bằng khối lượng**.
5. Kiểm tra **giá thành lệnh, nhập kho, variance/settlement và document flow FI/CO/MM/QM** mà không đếm chi phí hai lần.
6. Thiết kế UAT phân biệt đúng hai loại lệnh và xử lý lỗi master, xác nhận, batch hoặc receipt.

> **Phạm vi dữ liệu thực hành:** tình huống `nha-may` (NM-06), nhà máy giả lập **NM01**, tháng **06/2026**, giờ Việt Nam, **bỏ qua thuế**. Các nhánh lắp ráp, phối trộn, lập lịch, bảo trì và theo đơn bán được kiểm tra **độc lập**. Trong bài này chỉ lấy nhánh **MO-06/MO-07** và **mẻ ME-20** để làm rõ loại lệnh; không cộng chi phí bảo trì, thu hồi hay các đơn bán độc lập vào giá thành các lệnh này. Mã MO-06 và ME-20 là **định danh của bộ bài tập**, không tự khẳng định loại SAP order type đã được thiết lập ở hệ thống thật.

## 2. Production order và process order: giống và khác

### 2.1. Bản chất của hai mô hình

**Production order** thường thích hợp cho **discrete manufacturing**: lắp ráp thành từng bộ, sản xuất chi tiết cơ khí, thiết bị, hàng thành phẩm đếm theo chiếc. Trình tự phổ biến là **công đoạn (operations)** trên **routing/work centers**, BOM mô tả linh kiện cần tiêu hao, rồi xác nhận số lượng đạt/phế và nhập kho thành phẩm.

**Process order** thường thích hợp cho **process manufacturing (PP-PI)**: phối trộn, phản ứng, gia công theo mẻ, sản xuất hóa chất, dược phẩm, thực phẩm hoặc các công thức định lượng có **phases**, **tài nguyên/bồn**, hàm lượng/nồng độ, lô nguyên liệu và có thể có **nhiều đầu ra**. Mô hình thường dùng **master recipe/resources**, BOM hoặc thành phần công thức, cùng điều kiện kiểm soát và xác nhận pha.

| Khía cạnh | **Production order – PP** | **Process order – PP-PI** |
| --- | --- | --- |
| Cách tổ chức công việc | Công đoạn lắp ráp/chế tạo có thứ tự, sản phẩm rời | Quy trình/phases phối trộn, phản ứng, đóng gói theo mẻ |
| Đầu vào chính | BOM linh kiện, routing, work center, production version | BOM/thành phần, master recipe, resources/phases, production version |
| Cách mô tả công nghệ | Operation và mối quan hệ công đoạn | Operation/phase và resource, thông số/quy tắc quy trình |
| Điểm kiểm soát | Số bộ, số chiếc đạt, scrap, rework, serial/batch khi áp dụng | Lượng/kg/lít, tỷ lệ phối trộn, batch, yield/loss và thông số quá trình |
| Xác nhận | Operation/order confirmations, material GI, GR | Phase/process confirmations, material GI, GR và process messages tùy thiết kế |
| Batch & truy xuất | **Có thể dùng batch** cho linh kiện/thành phẩm | Thường đặc biệt quan trọng cho nguyên liệu, bán thành phẩm, đồng sản phẩm |
| Đồng/phụ sản phẩm | Có thể được hỗ trợ tùy cấu hình và quy trình | Thường là yêu cầu thiết kế nổi bật khi một mẻ cho nhiều đầu ra |
| Chất lượng | QM inspection/usage decision theo vật tư và loại nghiệp vụ | QM inspection/usage decision, kiểm nghiệm nồng độ/lô/quy trình |
| Năng lực | Work center/capacity theo operations | Process resources và phases, ràng buộc bồn/mẻ/campaign |
| Giá thành | Chi phí vật tư, hoạt động, overhead, WIP, variance, settlement | Tương tự, thêm yêu cầu phân chia chi phí co-products/by-products khi có |
| Dữ liệu thực thi | Xác nhận trên SAP/MES theo thiết kế | Có thể sử dụng PI sheet/process instructions/PI messages/MES tùy hệ thống |
| Mục tiêu nghiệm thu | Bộ/chiếc đúng phiên bản, công đoạn, kho và chi phí | Cân bằng nguyên liệu/đầu ra, công thức, chất lượng lô và phân bổ chi phí |

**Không tuyệt đối hóa:** production order **cũng có thể theo dõi batch, kiểm tra QM, đồng/phụ sản phẩm** nếu hệ thống thiết kế như vậy; process order **không phải** chỉ dùng khi sản phẩm là chất lỏng. Sự lựa chọn phụ thuộc **cách doanh nghiệp điều khiển hoạt động và dữ liệu cần chứng minh**, cùng khả năng cấu hình thật.

### 2.2. Những yếu tố không thể dùng một mình để phân loại

- **Tên lệnh bắt đầu bằng “MO” hoặc “ME”**: chỉ là mã bài tập, không phải bằng chứng SAP order category.
- **Có batch number**: cả discrete và process manufacturing đều có thể batch-managed.
- **Có BOM**: process order vẫn có thành phần vật tư/BOM; BOM không chỉ thuộc production order.
- **Có một hay nhiều đầu ra**: đồng/phụ sản phẩm không độc quyền PP-PI.
- **Có rework hoặc phế phẩm**: cả hai có thể phát sinh; quan trọng là hệ thống phải quản lý đúng.
- **Có MES**: giải pháp tích hợp MES có thể cấp dữ liệu cho cả hai loại lệnh.
- **Lượng là EA hay kg**: định lượng là dấu hiệu, không thay thế phân tích quy trình.

## 3. Cách quyết định loại lệnh theo cách nhà máy làm việc

### 3.1. Bộ câu hỏi khảo sát

| Câu hỏi nghiệp vụ | Nếu câu trả lời nghiêng về production order | Nếu nghiêng về process order |
| --- | --- | --- |
| Công việc được điều hành theo gì? | Từng operation lắp ráp/chế tạo | Các phases của công thức/quy trình |
| Vật liệu được xác định thế nào? | BOM linh kiện theo số bộ/chiếc | Công thức nguyên liệu, hàm lượng, batch và quy tắc cân |
| Thiết bị đặc trưng? | Trạm lắp ráp, máy gia công, dây chuyền | Bồn trộn, thiết bị phản ứng, resource dùng theo mẻ |
| Cần chứng minh đầu ra nào? | Số thành phẩm tốt, lỗi, scrap, rework | Đồng sản phẩm, phụ phẩm, hao hụt, yield theo mẻ |
| Thông số thực tế cần ghi? | Thời gian, số lượng, hoạt động | Nhiệt độ/nồng độ/khối lượng, batch genealogy, phase data nếu yêu cầu |
| Kiểm nghiệm ảnh hưởng xuất kho? | QC theo thành phẩm/lô khi cần | QC theo nguyên liệu và từng lô đồng sản phẩm rất quan trọng |
| Phân bổ chi phí? | Theo một thành phẩm hoặc định giá/settlement phù hợp | Có thể phải chia chi phí một mẻ cho nhiều co-products |
| Kiểu chứng từ nguồn? | Production order, confirmations, material documents | Process order, phase/process confirmations, material/process documents |

Nếu một nhà máy có **cả lắp ráp và phối trộn**, không nên buộc mọi công việc vào cùng một loại lệnh để “đồng nhất”. Có thể tổ chức hai quy trình với **master data, order type, quy tắc xác nhận và báo cáo khác nhau**, nhưng vẫn đối chiếu về một mô hình MM–QM–CO–FI thống nhất.

### 3.2. Quyết định minh họa cho `nha-may`

- **Nhánh lắp ráp `MO-06`:** sản xuất **100 bộ V6**, mỗi bộ có thân và vòng, BOM B1/B2 phụ thuộc hiệu lực, có làm lại/scrap, nhập kho bộ đạt. Thiết kế **production order** với BOM, routing/operations và confirmations là lựa chọn dễ giải thích.
- **Nhánh phối trộn `ME-20`:** mẻ **1.000 kg**, cần giữ **100 kg hoạt chất**, thay tỷ lệ nguyên liệu theo độ tinh khiết, bồn tối đa **1.000 kg**, có **SP-A, SP-B, phụ phẩm PP-20 và hao hụt**, có batch/QM và phân bổ chi phí theo trọng số. Thiết kế **process order** theo master recipe/phases/resources và co-/by-product handling là lựa chọn phù hợp.

Đây là **đề xuất thiết kế SAP Functional** dựa trên nghiệp vụ, không phải kết luận rằng dữ liệu SAP cho hai lệnh đã tồn tại. Cần kiểm **order category/type, production version, BOM/recipe và tài nguyên** trong môi trường được kiểm thử để xác nhận.

## 4. Dữ liệu chủ cần thiết cho từng mô hình

### 4.1. Production order trong lắp ráp V6

Những thành phần điển hình:

1. **Material master:** thành phẩm `V6`, vật tư thân, vòng `G1`, `G2`, base UoM, plant, procurement/MRP, valuation và QM views.
2. **BOM theo hiệu lực:** B1 dùng **1 thân + 2 vòng G1** mỗi bộ; B2 thay **2 vòng G1 bằng 2 vòng G2**.
3. **Routing/operations:** ví dụ các bước lắp ráp, kiểm tra, rework được mô hình hóa theo quy trình được duyệt; **không tự đặt thời gian công đoạn** vì tình huống không cung cấp.
4. **Work center/capacity:** nơi thực hiện các operations, scheduling/costing và activity rates khi áp dụng.
5. **Production version/selection:** bảo đảm BOM/routing được chọn theo **ngày, validity, trạng thái và dữ liệu order được chốt**.
6. **Order type và quy tắc xử lý:** release, goods issue, confirmations, goods receipt, QM, WIP/variance/settlement.
7. **Batch/traceability:** theo dõi vòng đã cấp từ **G-14** và **G-16**, cũng như nhóm thành phẩm đạt lần đầu và sau rework nếu thực hiện truy xuất.

**Điểm rất quan trọng:** thay đổi BOM ngày **15/06/2026** không có nghĩa lệnh đã phát hành ngày **14/06/2026** phải tự đổi linh kiện.

### 4.2. Process order trong phối trộn ME-20

Những thành phần điển hình:

1. **Material master và batch management:** nguyên liệu `NL-40`, `NL-39`, `NL-41`; đồng sản phẩm `SP-A`, `SP-B`; phụ phẩm `PP-20`; UoM và kiểm tra batch.
2. **Công thức/recipe:** tình huống dùng **công thức `CT-02`, hiệu lực từ 18/06**; khi thiết kế SAP cần liên hệ đúng master recipe/production version/BOM theo phiên bản thực tế, không mặc định `CT-02` tự là mã SAP master recipe.
3. **Resource/bồn:** sức chứa **1.000 kg**, không được lập hoặc xác nhận phối trộn vượt giới hạn khi không có phương án được duyệt.
4. **Operations/phases:** xác nhận các bước cân/định lượng, phối trộn, kiểm nghiệm, lấy mẫu hoặc đóng gói **nếu các bước đó thực sự thuộc quy trình doanh nghiệp**; tình huống không cung cấp thời lượng từng phase.
5. **Thành phần theo hàm lượng:** 200 kg nguyên liệu 50% trong công thức chuẩn được thay bằng lượng phù hợp của `NL-40` nồng độ **40%**.
6. **Co-/by-products và loss:** mô hình hóa riêng đồng sản phẩm `SP-A`, `SP-B`, phụ phẩm `PP-20`, hao hụt không nhập kho và cách phân bổ giá thành.
7. **QM và batch genealogy:** chỉ cho phép sử dụng lô đã kiểm tra/được duyệt; phân biệt **lô đang kiểm**, **lô đạt** và **lô không đạt/hết hạn**.
8. **Process messages/PI sheet/MES:** cân nhắc nếu cần phản ánh số thực cân, trạng thái phase hoặc kiểm soát thiết bị; chỉ triển khai khi giải pháp cho phép.

### 4.3. Bảng đối chiếu master trước khi tạo lệnh

| Kiểm tra | Lắp ráp `MO-06` | Phối trộn `ME-20` |
| --- | --- | --- |
| Ngày hiệu lực | BOM B1 tại 14/06; B2 chỉ cho lệnh mới từ 15/06 | CT-02 có hiệu lực từ 18/06; mẻ ngày 20/06 |
| Thành phần | 1 thân + 2 vòng G1/bộ | 250 kg NL-40 (40%) + 750 kg nước |
| Đơn vị | Bộ/EA, vòng/EA | kg/g, hàm lượng % |
| Kiểm năng lực | Work center/routing được duyệt | Bồn 1.000 kg và resource/phases tương ứng |
| Kiểm vật tư | Dự trữ thân/vòng, lô G-14/G-16 | Lô NL-40 đạt; NL-39 hết hạn, NL-41 chưa duyệt |
| Chất lượng | 90 đạt đầu, 6 làm lại, 4 loại; tái kiểm | A1 đạt, A2 chờ QM, B1 đạt |
| Đầu ra | 95 bộ nhập kho sau tái kiểm | SP-A 600 kg; SP-B 300 kg; PP-20 60 kg; loss 40 kg |
| Kế toán | Chi phí lệnh, nhập kho tiêu chuẩn, variance | Giá trị phụ phẩm, phân chia chi phí A/B theo trọng số |
| Khóa truy vết | Order, BOM version, GI/GR, confirmation, batches | Process order, recipe, batch, cân, GI/GR, QM, co-/by-products |

## 5. Vòng đời chứng từ production order và process order

```mermaid
flowchart TD
    D["Nhu cầu / kế hoạch, material & plant"] --> K{"Chọn cách tổ chức sản xuất"}
    K -->|"Lắp ráp rời rạc"| P["Production order: BOM + routing + work center"]
    K -->|"Phối trộn theo mẻ"| R["Process order: BOM/recipe + phases + resource"]
    P --> I["Kiểm hiệu lực/nguồn, release, reservations"]
    R --> I
    I --> G["Cấp nguyên liệu, xác nhận thực hiện và GI"]
    G --> Q["Kiểm quantity/yield/scrap/rework và batch"]
    Q --> T["GR thành phẩm/đồng-phụ sản phẩm, QM inspection"]
    T --> C["Đối chiếu MM stock + CO actual + FI journal"]
    C --> S["WIP / variance / settlement theo thiết kế"]
```

Sơ đồ là **luồng khái niệm**, không khẳng định một bước luôn xảy ra trước bước còn lại trong mọi triển khai. Với backflush, posting thực tế có thể tạo GI khi confirmation; với QM, inspection lot và stock type có thể hình thành tại GR hoặc theo cơ chế khác. **Production order và process order cùng tham gia MM, QM, CO, FI**, chỉ khác cách điều khiển nguồn sản xuất.

### 5.1. Những tài liệu phải đối chiếu

| Mắt xích | Production order | Process order |
| --- | --- | --- |
| Dữ liệu gốc | BOM/version, routing/work center, production order | Formula/recipe, BOM/production version, resources/phases, process order |
| Cấp phát | Material document + reservations + batch | Material document + batch, thực cân/định lượng |
| Xác nhận | Operation confirmations, yield/scrap, activity postings, rework | Phase/process confirmations, yield/loss, parameters/messages khi áp dụng |
| Nhập kho | Goods receipt thành phẩm tốt, stock type | Goods receipt đồng/phụ sản phẩm, stock types/lot |
| Kiểm tra | QM result/usage decision, quyết định tái kiểm | QM nguyên liệu/lô sản phẩm, kiểm nồng độ và giải phóng |
| Giá thành | Actual cost, standard receipt, WIP, variance, settlement | Actual cost, by-product credit, co-product apportionment, variance/settlement |
| Báo cáo | Order balance ↔ MM/FI/CO | Batch mass balance ↔ material docs ↔ cost allocation |

Các đầu mối kỹ thuật thường có order header/item, reservations, confirmations, material documents và Universal Journal. Tùy bản SAP có thể gặp `AUFK`, `AFKO/AFPO`, `RESB`, `AFRU`, `MATDOC` hoặc dữ liệu FI/CO tương đương; **không dùng việc tồn tại một bảng làm căn cứ phân biệt order type** mà chưa đọc loại đơn và document flow thật. Không chỉnh trực tiếp các bảng để “cân” một lệnh.

## 6. Đề bài thực hành A: lắp ráp `MO-06` theo production order

### 6.1. Đầu vào đúng từ tình huống `nha-may`

Nhà máy **NM01**, tất cả mốc trong **tháng 06/2026**. `MO-06` phát hành **14/06** cho **100 bộ V6**. Công thức lắp ráp trong BOM **B1** (hợp lệ **đến hết 14/06**) dùng mỗi bộ **1 thân + 2 vòng G1**. BOM **B2** áp dụng cho lệnh mới từ **15/06**: mỗi bộ **1 thân + 2 vòng G2**. **EC-06** đã ký **13/06**, chấp thuận `MO-06` giữ B1. `MO-07` là **lệnh đối chứng độc lập** phát hành 15/06 cho **10 bộ** dùng B2, cần **10 thân + 20 vòng G2**; không cấp phát từ kho của MO-06.

Dự trữ ban đầu của **nhánh MO-06**:

- **105 thân**, giá **50.000 đồng/thân**.
- **220 vòng G1**, giá **5.000 đồng/vòng**.
- Không có giao dịch khác trong nhánh.

Dòng sự kiện:

| Ngày | Nghiệp vụ trên `MO-06` |
| --- | --- |
| **14/06** | Cấp **100 thân**, **200 vòng G1 lô G-14**; nhân công **1.000.000 đồng** và chi phí chung **500.000 đồng** |
| **15/06** | **90 bộ đạt**, **6 bộ chờ làm lại**, **4 bộ loại**; tất cả **100 bộ đã qua công đoạn lắp ráp** |
| **16/06** | Thay **6 vòng G1** bằng **6 vòng G1 lô G-16** cho 6 bộ làm lại; nhân công làm lại **120.000 đồng** |
| **17/06** | Tái kiểm: **5 bộ đạt**, **1 bộ loại**; tổng **95 bộ tốt nhập kho**, xuất **30 bộ đạt lần đầu** theo `PX-06` |

Tình huống cho **giá nhập tiêu chuẩn 75.000 đồng/bộ** và hướng dẫn phân tích WIP/variance riêng. Không tự suy giờ làm việc, công suất work center hoặc đơn giá gia công khác nếu chưa có dữ liệu.

### 6.2. Nhiệm vụ cho người học

1. Chọn **production order** và giải thích vì sao BOM/routing/operations phù hợp.
2. Xác minh `MO-06` tiếp tục dùng **B1** tại ngày phát hành, không tự chuyển G1 thành G2 khi B2 bắt đầu hiệu lực ngày 15/06.
3. Tính số thân và vòng cần cấp ban đầu, số bổ sung cho làm lại, lượng vật tư còn.
4. Tách **yield**, **rework**, **scrap**, **WIP** và **GR**; không tính 6 bộ làm lại như 6 bộ thành phẩm mới ngoài 100 bộ.
5. Tính chi phí lệnh, giá trị nhập tiêu chuẩn, variance và tồn thành phẩm sau xuất kho.
6. Xác định cách kiểm soát message MES gửi lặp và phiếu cấp vòng đã có.
7. Nêu bằng chứng FI/CO/MM/QM tối thiểu để đánh dấu lệnh đạt.

**Hãy tự tính trước khi xem phần đối chiếu ở mục 7.**

## 7. Tự đối chiếu A: lượng, trạng thái và giá thành `MO-06`

### 7.1. Nhu cầu vật tư và lượng còn kho

Ban đầu cho **100 bộ B1**:

`Thân: 100 × 1 = 100 thân`.

`Vòng G1: 100 × 2 = 200 vòng`.

Làm lại **6 bộ**, mỗi bộ thay **1 vòng**:

`Vòng G1 bổ sung = 6 × 1 = 6 vòng`.

Tổng vòng đã xuất **200 + 6 = 206 vòng**.

| Vật tư | Dự trữ ban đầu | Xuất cho MO-06 | Cuối nhánh |
| --- | ---: | ---: | ---: |
| **Thân** | **105** | **100** | **5 thân** |
| **Vòng G1** | **220** | **206** | **14 vòng** |

Tổng vòng đã xuất phải giải thích được theo truy vết thành phẩm/phế:

- **190 vòng** nằm trong **95 bộ tốt × 2 vòng/bộ**.
- **10 vòng** nằm trong **5 bộ bị loại × 2 vòng/bộ**.
- **6 vòng** đã bị **tháo bỏ khi làm lại**.
- Kiểm tổng: `190 + 10 + 6 = 206 vòng`.

Không nhầm **206 vòng xuất** thành **206 bộ thành phẩm**, cũng không nạp lần hai 6 vòng nếu phiếu cấp đã được ghi trước khi nhận xác nhận làm lại.

### 7.2. Sản lượng theo trạng thái và sự kiện

Tại **15/06**:

`90 bộ đạt + 6 bộ chờ làm lại + 4 bộ loại = 100 bộ đã qua lắp ráp`.

**6 bộ đang làm lại** được xem là dở dang trong cách mô tả của tình huống; **90 bộ đã hoàn tất đang chờ nhập kho** phải theo dõi riêng. Giá trị WIP giản lược thử nghiệm:

`6 × 60.000 = 360.000 đồng`.

Đây **chỉ là giả định kiểm thử của bài**, không phải công thức WIP mặc định của SAP và **không được cộng lại 360.000 vào tổng actual costs của order**.

Tại **17/06**:

`90 bộ đạt lần đầu + 5 bộ đạt sau tái kiểm = 95 bộ tốt`.

`4 bộ loại lần đầu + 1 bộ loại sau tái kiểm = 5 bộ phế`.

`95 tốt + 5 phế = 100 bộ đầu vào đã lắp ráp`.

Sau khi nhập toàn bộ **95 bộ tốt**: **WIP còn 0** trong giả định kết thúc nhánh. Xuất **30 bộ** từ nhóm đạt lần đầu, nên **tồn thành phẩm cuối = 95 − 30 = 65 bộ**.

### 7.3. Actual cost và variance

Chi phí `MO-06` theo dữ liệu gốc:

| Khoản chi phí | Phép tính | Giá trị (đồng) |
| --- | --- | ---: |
| Vật tư thân | `100 × 50.000` | **5.000.000** |
| Vật tư vòng G1 | `206 × 5.000` | **1.030.000** |
| Nhân công lắp ráp | Theo ghi nhận 14/06 | **1.000.000** |
| Chi phí chung | Theo ghi nhận 14/06 | **500.000** |
| Nhân công làm lại | Theo ghi nhận 16/06 | **120.000** |
| **Tổng chi phí lệnh** | | **7.650.000** |

Giá nhập thành phẩm theo **75.000 đồng/bộ**:

`95 × 75.000 = 7.125.000 đồng`.

Chênh lệch trước quyết toán:

`7.650.000 − 7.125.000 = 525.000 đồng bất lợi`.

Trong **bài thử quyết toán**, chuyển đủ **525.000 đồng** sang đối tượng nhận chênh lệch **đã duyệt** để số dư `MO-06` về **0**. **Không tự phân bổ** 525.000 sang giá vốn đã bán nếu tình huống/chính sách chưa yêu cầu.

| Chỉ tiêu | Số lượng | Giá chuẩn | Giá trị |
| --- | ---: | ---: | ---: |
| Nhập kho thành phẩm tốt | **95 bộ** | 75.000 | **7.125.000 đồng** |
| Xuất theo `PX-06` | **30 bộ** | 75.000 | **2.250.000 đồng** |
| Tồn thành phẩm cuối | **65 bộ** | 75.000 | **4.875.000 đồng** |

Kiểm tra: `2.250.000 + 4.875.000 = 7.125.000 đồng`.

Phải phân biệt **actual order costs** với **giá trị hàng nhập kho theo giá chuẩn** và **variance/settlement**. Nếu cộng `7.650.000 + 7.125.000` thành “tổng chi phí sản xuất” sẽ **đếm trùng một phần dòng giá trị**, do nhập kho thành phẩm là bút toán ghi nhận sản lượng/giá trị đối ứng lệnh, không phải một khoản chi phí mới cộng thêm.

### 7.4. Kiểm soát trùng xác nhận MES

`CF-16` của `MO-06`:

- Sự kiện MES ghi **14:00 ngày 16/06**.
- ERP nhận **14:20**.
- Cùng xác nhận được gửi lặp **14:25**.

Expected result: **chỉ ghi nhận một lần** việc làm lại **6 bộ**, thay **6 vòng** và nhân công **120.000 đồng**. Phiếu cấp **6 vòng G-16 đã ghi riêng** phải được đối chiếu bằng tham chiếu; việc xử lý `CF-16` **không tự tạo thêm goods issue 6 vòng**.

**Đừng gộp rework yield vào goods receipt:** sáu bộ làm lại còn **chờ tái kiểm tới 17/06**, không có thêm 6 bộ tốt nhập kho ngày 16/06. Đây là kiểm soát idempotency và trạng thái lệnh, áp dụng tương tự cho các xác nhận phase của process order.

### 7.5. Bản sao kiểm thử thiếu vật tư — không cộng vào ca chính

Tình huống có **một bản sao độc lập**, ban đầu chỉ **190 vòng G1** khi phát hành `MO-06`: thiếu **10 vòng** cho nhu cầu 200 ban đầu. Để đủ cả 200 vòng ban đầu và 6 vòng làm lại, phải bổ sung **16 vòng** trước cấp phát.

`190 + 16 − 206 = 0 vòng cuối nhánh thử`.

Đây **không** phải số dư của nhánh chính (nhánh chính cuối còn **14 vòng**), và không tự động cộng 16 vòng vào kho của `MO-07` hoặc vào `ME-20`.

## 8. Đề bài thực hành B: phối trộn `ME-20` theo process order

### 8.1. Đầu vào nguyên liệu và công thức

Nhà máy NM01 có mẻ **ME-20 ngày 20/06/2026**, **bồn giới hạn 1.000 kg**. Công thức chuẩn cho **1.000 kg**:

- **200 kg nguyên liệu nồng độ 50%**;
- **800 kg nước**;
- hàm lượng hoạt chất cần giữ: **100 kg**.

Thực tế có lô **`NL-40` nồng độ 40%**, đã **đạt kiểm nghiệm**, còn hạn đến **30/06**. Lô `NL-39` hết hạn **19/06**, lô `NL-41` **chưa được duyệt**; không chọn hai lô này để cấp mẻ. Công thức **`CT-02` hiệu lực từ 18/06** được sử dụng theo tình huống. Phiếu cân ghi **250.000 g** nguyên liệu.

Đầu ra mẻ được ghi trong bài:

| Đầu ra | Số lượng | Trạng thái/chú ý |
| --- | ---: | --- |
| **Đồng sản phẩm SP-A** | **600 kg** | Lô **A1 400 kg đạt**; lô **A2 200 kg chờ kiểm** |
| **Đồng sản phẩm SP-B** | **300 kg** | Lô **B1 300 kg đạt** |
| **Phụ phẩm PP-20** | **60 kg** | Giá trị thu hồi **10.000 đồng/kg** |
| **Hao hụt** | **40 kg** | Ghi nhận riêng; không nhập kho |

Giá thành giả lập:

- **Tổng chi phí mẻ 12.600.000 đồng**.
- **Ghi giảm 600.000 đồng** nhờ phụ phẩm.
- **12.000.000 đồng còn lại** phân bổ **3 phần cho A, 1 phần cho B** theo phương án được duyệt.
- Dùng **lượng đã sản xuất** cho phép tính phân bổ, kể cả khi A2 đang chờ kiểm.
- Có nhánh thử đổi **trọng số 2:1**, nhưng là **phương án độc lập**, không cộng với phân bổ 3:1.

### 8.2. Nhiệm vụ cho người học

1. Giải thích vì sao công thức, nồng độ, giới hạn bồn, lô nguyên liệu và nhiều đầu ra khiến **process order** là lựa chọn phù hợp.
2. Tính lại lượng `NL-40` và nước để vẫn có **100 kg hoạt chất**.
3. Đổi phiếu cân **250.000 g** về kg và kiểm giới hạn 1.000 kg.
4. Cân bằng khối lượng giữa đầu vào, SP-A, SP-B, PP-20 và hao hụt.
5. Phân biệt **co-products** và **by-product** về số lượng/giá trị, tính chi phí A/B.
6. Xác định lượng **khả dụng trước và sau QM release A2**.
7. Điều tra nhánh bỏ phiếu PP-20 và nhánh nhập nhầm lô A2 thành A1.
8. Nêu yêu cầu truy xuất khi trộn một phần lô A1 và A2 thành A3.

**Hãy tự lập phép tính trước khi xem phần đối chiếu ở mục 9.**

## 9. Tự đối chiếu B: công thức, khối lượng, sản lượng và phân bổ

### 9.1. Chuẩn hóa hoạt chất và UoM

Lượng hoạt chất mục tiêu:

`200 kg × 50% = 100 kg hoạt chất`.

Với `NL-40` chỉ **40%**:

`Lượng NL-40 = 100 / 0,40 = 250 kg`.

Nước bổ sung để giữ mẻ **1.000 kg**:

`1.000 − 250 = 750 kg nước`.

Kiểm UoM:

`250.000 g ÷ 1.000 = 250 kg`.

Kiểm hoạt chất:

`250 kg × 40% = 100 kg`.

Kiểm sức chứa:

`250 + 750 = 1.000 kg`, **không vượt giới hạn bồn 1.000 kg**.

Không dùng **200 kg nguyên liệu 40% + 800 kg nước** chỉ vì đó là lượng trong công thức chuẩn: phương án này chỉ chứa `200 × 40% = 80 kg` hoạt chất, **thiếu 20 kg** so với mục tiêu. Không cộng thêm 50 kg NL-40 vào **1.000 kg** đã cân vì sẽ vượt bồn; phải đồng thời **giảm nước** 50 kg.

### 9.2. Mass balance của mẻ

| Dòng | Số lượng |
| --- | ---: |
| **Nguyên liệu NL-40** | **250 kg** |
| **Nước** | **750 kg** |
| **Tổng đầu vào** | **1.000 kg** |
| SP-A | 600 kg |
| SP-B | 300 kg |
| PP-20 | 60 kg |
| Hao hụt | 40 kg |
| **Tổng giải thích đầu ra** | **1.000 kg** |
| **Chênh lệch khối lượng** | **0 kg** |

`600 + 300 + 60 + 40 = 1.000 kg`.

**Hao hụt 40 kg không nhập kho.** Đó là lượng phải giải thích trong cân bằng, không phải một dòng sản phẩm được tạo để “lấp” 40 kg. Việc ghi nhận yield/loss trên SAP tùy thiết kế process order, confirmation và material movements.

### 9.3. Phân biệt đồng sản phẩm và phụ phẩm trong bài

- **SP-A và SP-B** là **đồng sản phẩm**: hai đầu ra chính cùng thu được từ một mẻ, đều nhận phần chi phí theo **trọng số phân bổ** đã được duyệt.
- **PP-20** là **phụ phẩm**: 60 kg có giá trị thu hồi **10.000 đồng/kg**; trong giả định bài, giá trị này **ghi giảm chi phí chung mẻ 600.000 đồng** trước khi phân bổ cho A/B.
- **Hao hụt** 40 kg là mất mát có theo dõi, không trở thành hàng tồn.
- **Đồng sản phẩm đang chờ QM** vẫn có **lượng đã sản xuất** theo dữ liệu mẻ; nhưng **không đồng nghĩa là lượng có thể xuất bán/sử dụng**.

Trong SAP, cách cấu hình co-/by-products, tài khoản và phương pháp settlement **phải được xác nhận**; một by-product có thể được mô hình hóa thông qua cấu phần/quantity sign hoặc cách nhận phụ phẩm phù hợp. Không mặc định bất kỳ material document nào cũng tự phát sinh đúng credit 600.000 đồng nếu chưa cấu hình valuation/account determination.

### 9.4. Phân bổ chi phí phương án 3:1

Tổng chi phí mẻ: **12.600.000 đồng**.

Thu hồi phụ phẩm:

`60 × 10.000 = 600.000 đồng`.

Phần chi phí phân bổ:

`12.600.000 − 600.000 = 12.000.000 đồng`.

Theo trọng số **3 phần A : 1 phần B**:

`SP-A = 12.000.000 × 3/4 = 9.000.000 đồng`.

`SP-B = 12.000.000 × 1/4 = 3.000.000 đồng`.

Chi phí đơn vị dựa trên **lượng sản xuất**, không chỉ lượng đã QM release:

`SP-A = 9.000.000 / 600 = 15.000 đồng/kg`.

`SP-B = 3.000.000 / 300 = 10.000 đồng/kg`.

| Dòng giá trị | Số lượng | Tổng giá trị (đồng) | Chi phí đơn vị |
| --- | ---: | ---: | ---: |
| **SP-A** | **600 kg** | **9.000.000** | **15.000 đồng/kg** |
| **SP-B** | **300 kg** | **3.000.000** | **10.000 đồng/kg** |
| **PP-20 thu hồi** | **60 kg** | **600.000** | **10.000 đồng/kg** |
| **Tổng được giải thích** | | **12.600.000** | Không cộng đơn giá khác UoM/nhóm |

**Không cộng 600.000 đồng vào 12.000.000 như một khoản chi phí mới**: đó là khoản giá trị thu hồi phân chia chi phí mẻ trong mô hình bài. Việc nhận PP-20 và định giá SP-A/SP-B phải được kiểm tra qua FI/CO/MM theo cách hệ thống được cấu hình.

### 9.5. Nhánh thử thay trọng số 2:1

Giữ **nguyên tổng chi phí trước/sau thu hồi** và cùng lượng sản phẩm, chỉ thay tỷ lệ phân bổ thử:

`SP-A = 12.000.000 × 2/3 = 8.000.000 đồng`.

`SP-B = 12.000.000 × 1/3 = 4.000.000 đồng`.

**Tổng vẫn bằng 12.000.000 đồng**. Không cộng thêm `8.000.000 + 4.000.000` vào giá trị của phương án **3:1**; hai phương án dùng để so ảnh hưởng của quy tắc, không phải hai đợt sản xuất khác nhau.

Nếu cần hiển thị đơn giá cho 2:1, phải xác nhận precision và currency rounding: `8.000.000 / 600` và `4.000.000 / 300` đều xấp xỉ **13.333,33 đồng/kg**, nhưng **không tự lấy đơn giá đã làm tròn nhân lại** rồi kết luận tổng không khớp nếu hệ thống lưu amount ở cấp tổng/dòng khác.

### 9.6. QM release và khả dụng theo lô

Trước khi lô **A2** được giải phóng:

- `SP-A/A1` đạt: **400 kg**.
- `SP-A/A2` đang chờ: **200 kg**, chưa được coi là **available unrestricted stock**.
- `SP-B/B1` đạt: **300 kg**.
- **Đồng sản phẩm khả dụng:** `400 + 300 = 700 kg`.

Khi **A2 đạt kiểm tra**:

- A1 đạt 400 kg, A2 đạt 200 kg, B1 đạt 300 kg;
- **Đồng sản phẩm khả dụng = 400 + 200 + 300 = 900 kg**.

Lưu ý **PP-20 60 kg là phụ phẩm**, không cộng vào chỉ tiêu **đồng sản phẩm khả dụng** của bài. Việc nhận kho PP-20 và trạng thái chất lượng của nó phải được kiểm tra theo luồng riêng nếu hệ thống yêu cầu. **Lượng đã sản xuất** và **lượng được phép xuất** là hai KPI khác nhau.

### 9.7. Nhánh bỏ phiếu nhập phụ phẩm PP-20

Nếu bỏ chứng từ nhận **60 kg PP-20** khỏi luồng:

`600 SP-A + 300 SP-B + 40 hao hụt = 940 kg`.

Khối lượng còn thiếu được giải thích:

`1.000 − 940 = 60 kg`.

Giá trị thu hồi chưa ghi:

`60 × 10.000 = 600.000 đồng`.

**Cần nạp/ghi bù đúng phiếu PP-20 được phê duyệt**, không tăng 60 kg vào SP-A hoặc SP-B chỉ để cân mass balance. Kiểm cả **lượng** lẫn **credit 600.000 đồng** ở cost reconciliation. Nếu lập chứng từ bổ sung, kiểm tình trạng đã post để không nạp trùng.

### 9.8. Truy lô A1/A2 → A3 sau kiểm nghiệm

Sau khi A2 được QM giải phóng, nhánh thử **phối 50 kg A1 và 30 kg A2** thành **80 kg A3**, giữ liên kết **cả hai lô cha**.

- A1 còn `400 − 50 = 350 kg`.
- A2 còn `200 − 30 = 170 kg`.
- A3 mới **80 kg**.
- Tổng SP-A `350 + 170 + 80 = 600 kg` (**không tăng sản lượng mẻ**).

**Không trộn A2 khi vẫn đang chờ kiểm**, trừ khi có quy trình sử dụng stock đặc biệt được duyệt và phản ánh đúng trên SAP; ca này yêu cầu thử sau khi A2 đạt. Nếu nhập nhầm **200 kg vào A1 thay A2**, cần **đảo đúng material document sai rồi ghi lại đúng lô A2**, sao cho tổng `SP-A = 600 kg` và batch genealogy không bị hỏng. Không chỉ đổi tên lô trên báo cáo hoặc tăng thêm 200 kg.

## 10. Khác biệt về xác nhận, MES và kiểm tra chất lượng

### 10.1. Xác nhận production order

Với `MO-06`, xác nhận thể hiện **công đoạn**, số lượng đạt, làm lại, phế, thời gian/hoạt động khi có. Tại 15/06, **100 bộ đã qua lắp ráp**, nhưng chỉ **90 đạt**, **6 chờ làm lại**, **4 loại**. Vì vậy một chỉ số “operation completed quantity” có thể khác “finished goods receipt quantity” tại thời điểm này mà không sai.

**Thông điệp MES trùng** (`CF-16` 14:20 và 14:25 ngày 16/06) phải được chống ghi trùng bằng event/reference key, trạng thái xử lý hoặc cơ chế idempotency được thiết kế. Đừng để duplicate confirmation sinh thêm **6 vòng GI** hay **120.000 đồng** công.

### 10.2. Xác nhận process order

Với `ME-20`, nơi kiểm soát trọng tâm là **số nguyên liệu thực cân, nồng độ, mẻ/phases, lượng đầu ra, loss, lô SP-A/SP-B và phụ phẩm**. Nếu dùng PI sheet/process instructions, cần xác minh điều gì được nhập thủ công, điều gì từ thiết bị/MES và thời điểm tạo posting. Không coi mọi **process message** là một **FI accounting document**: có thể chỉ là dữ liệu xác nhận/kiểm tra, rồi hệ thống mới tạo GI/GR theo cấu hình.

**Chống trùng** cũng quan trọng trong process order: hai bản ghi cân cùng event có thể khiến `NL-40` bị tiêu hao hai lần, trong khi cân vật lý chỉ ghi **250 kg**. Thiết kế expected result phải phân biệt **số thực cân**, **số đã post**, **số bị đảo/điều chỉnh**.

### 10.3. Sự khác nhau giữa QM status và giá trị tồn kho

| Tình huống | Quantity đã sản xuất | Quantity khả dụng | Bằng chứng |
| --- | ---: | ---: | --- |
| MO-06 ngày 15/06 | 90 đạt lần đầu, 6 rework, 4 scrap | Không mặc định 90 đã GR/available | Order confirmation và GR/QM status |
| MO-06 sau 17/06 | 95 tốt nhập kho, 5 loại | 95 trước khi xuất 30; còn 65 theo tình huống | GR thành phẩm, stock status, GI 30 |
| ME-20 trước giải phóng A2 | A600+B300 = 900 kg co-products | **700 kg** | GR theo batch, inspection/usage decision |
| ME-20 sau giải phóng A2 | Không đổi 900 kg sản xuất | **900 kg** | QM release/chuyển stock type |
| ME-20 sau tạo A3 | Không tăng total SP-A 600 kg | Theo trạng thái A1/A2/A3 | 50+30 GI, 80 A3 GR, genealogy |

Số lượng **hàng có mặt** có thể nằm trong **quality inspection stock**, blocked stock hoặc unrestricted stock. Không dùng tổng goods receipt như số chắc chắn đã có thể bán, cũng không tự đặt tồn chờ kiểm bằng 0 chỉ vì chưa unrestricted.

## 11. Đối chiếu liên phân hệ và bút toán theo đúng bản chất

### 11.1. Từ lệnh đến FI/CO

| Sự kiện | Nguồn nghiệp vụ | Kiểm tra FI/CO/MM |
| --- | --- | --- |
| Release production/process order | PP hoặc PP-PI | Lệnh tồn tại và hợp lệ; **release tự nó không mặc định tạo chi phí thực tế** |
| Cấp nguyên vật liệu | MM goods issue, reservations/backflush | Giảm tồn nguyên vật liệu, ghi **actual material cost** cho order khi có định giá |
| Xác nhận công việc | PP operations hoặc PP-PI phases/MES | Yield/scrap, activity/overhead postings theo cấu hình, không double count |
| GR thành phẩm/đồng sản phẩm | MM goods receipt | Tăng tồn theo stock type/value, đối ứng chi phí/order theo định giá |
| GR phụ phẩm | MM và PP/PP-PI tùy thiết kế | Giá trị thu hồi/credit order nếu được cấu hình; tránh ghi một lần nữa |
| QM inspection/usage decision | QM | Quyết định khả dụng/stock posting, không mặc định tạo lại quantity sản xuất |
| WIP/variance/settlement | CO/FI theo closing process | Kiểm residual balance, chênh lệch và receiver đã duyệt |
| Giao bán | SD delivery/PGI/billing | COGS, AR, revenue theo quy trình; không lẫn vào actual production cost khi đã được chuyển |

**Không yêu cầu cùng một mẫu bút toán cho mọi nhà máy.** Tài khoản inventory, consumption, activity allocation, co-product credit, variance và settlement phụ thuộc **price control, valuation class, account determination, order type/costing và Material Ledger** nếu sử dụng. Trước khi đối chiếu, cố định **company/plant, posting period, currency type, order, G/L và status**.

### 11.2. Kiểm chứng kết quả của MO-06

Bộ kiểm tra phải chứng minh:

- Vật tư **đã tiêu hao:** 100 thân/206 G1, gồm GI bổ sung 6 G1.
- **Actual order cost:** 7.650.000 đồng, gồm nhân công làm lại một lần.
- **GR:** 95 bộ × 75.000 = 7.125.000 đồng.
- **Variance trước settlement:** 525.000 đồng bất lợi.
- **Sau settlement theo bài:** transfer 525.000 sang receiver được duyệt, **order balance 0**.
- **Tồn 65 bộ:** 4.875.000 đồng ở giá chuẩn; **GI xuất 30 bộ:** 2.250.000 đồng ở giá chuẩn.
- **Không phân bổ lại 525.000 vào COGS** nếu chưa có quy tắc tiếp theo được duyệt.

Đặc biệt, giá trị 360.000 đồng của **6 bộ WIP** ở mốc 15/06 là **kết quả định giá giả lập theo riêng thời điểm**, không phải dòng chi phí mới.

### 11.3. Kiểm chứng kết quả của ME-20

Bộ kiểm tra phải chứng minh:

- **250 kg NL-40 + 750 kg nước = 1.000 kg đầu vào**, hoạt chất 100 kg.
- **600 kg SP-A + 300 kg SP-B + 60 kg PP-20 + 40 kg loss = 1.000 kg**, không nạp loss vào kho.
- **12.600.000 đồng chi phí mẻ**; phụ phẩm **60 × 10.000 = 600.000 đồng** thu hồi; net phân bổ A/B = **12.000.000 đồng**.
- Quy tắc **3:1** đưa A **9.000.000**, B **3.000.000**; không nạp đồng thời phương án thử **2:1**.
- **A2 200 kg chờ kiểm** không được tính vào lượng khả dụng trước QM release, dù số lượng sản xuất/chi phí theo giả định vẫn có thể ghi nhận.
- Lô NL-39 hết hạn và NL-41 chưa duyệt **không được dùng**; phải truy được `NL-40 → ME-20 → A1/A2/B1/PP-20`.
- Chứng từ thiếu PP-20 tạo sai cả mass balance **60 kg** và recovery credit **600.000 đồng**; không chữa bằng tăng SP-A/SP-B.

### 11.4. Không cộng hai nhánh độc lập thành một order cost

`MO-06` có **7.650.000 đồng** actual costs của lắp ráp. `ME-20` có **12.600.000 đồng** chi phí mẻ phối trộn. Bộ bài tập ghi rõ các nhánh **được kiểm tra riêng**. Không cộng hai số rồi gọi đó là **chi phí cùng một lệnh** hoặc đưa phụ phẩm của ME-20 vào vật tư G1 của MO-06.

Tương tự, số liệu bảo trì PM, thu hồi khách hàng, MTO và lập lịch MX-01 thuộc **bài toán riêng**; chỉ liên kết nếu tồn tại document flow hoặc quy tắc nghiệp vụ được nêu và phê duyệt. Trong tình huống này không có bằng chứng để gộp.

## 12. Quy trình SAP Functional để chọn và kiểm chứng order type

### Bước 1 — Khảo sát cách vận hành thực tế

Phỏng vấn planner, sản xuất, kho, QM và kế toán giá thành: lệnh tổ chức theo **assembly operations** hay **batch recipe/phases**? Đầu ra một hay nhiều sản phẩm? Có kiểm nồng độ, process parameters, traceability, rework/quality stock, by-product hay không?

**Đầu ra:** bảng quyết định với lý do nghiệp vụ và owner; tránh bắt đầu bằng cách sao chép một order type đã có.

### Bước 2 — Khóa dữ liệu chủ và phiên bản

- Với MO-06: B1 hiệu lực ngày 14/06, B2 dùng cho lệnh mới từ 15/06, EC-06 duyệt giữ B1; kiểm production version và order component list.
- Với ME-20: CT-02 hiệu lực từ 18/06; ngày 20/06 dùng NL-40 đã đạt QM còn hạn tới 30/06; kiểm recipe, resource/bồn và base UoM.
- Kiểm material master, order type, BOM/routing/recipe validity, status và account determination cho mỗi luồng.

**Đầu ra:** master-data acceptance matrix, lưu thời điểm và phiên bản.

### Bước 3 — Thử tạo và release loại lệnh tương ứng

Kiểm tra SAP có cho tạo **production order** gắn BOM/routing hoặc **process order** gắn master recipe/resources như thiết kế không. Xác nhận khối lượng/số lượng đầu vào, order item/operations/phases và reservations. Không release khi yêu cầu master hoặc batch chưa hợp lệ.

**Đầu ra:** order display, component list, phase/operation list, messages và trạng thái.

### Bước 4 — Đối chiếu material issues và quantity/UoM

Dùng số liệu thực tế theo **batch**, đồng thời giữ **source UoM** và **base UoM**. MO-06 là **thân/vòng theo chiếc**; ME-20 là **kg**, phiếu cân **250.000 g = 250 kg**. Kiểm vật tư đúng lô, đúng quantity, không lặp khi MES gửi cùng event hoặc khi backflush đã tạo posting.

**Đầu ra:** material document references, order actual material costs và số kho còn.

### Bước 5 — Thử xác nhận và QM

MO-06: tách 90 good, 6 rework, 4 scrap; tái kiểm 5 good, 1 scrap; GR 95 sau quy trình. ME-20: ghi đồng sản phẩm, phụ phẩm, loss; QM giữ A2 200 kg trước release. Thử nhận trùng message, sai batch và tự động hóa stock posting theo rules thực tế.

**Đầu ra:** confirmations/phase postings, inspection lots, usage decisions, batch genealogy.

### Bước 6 — Đối chiếu CO/FI và kết chuyển

- MO-06: 7.650.000 actual, 7.125.000 GR, 525.000 variance, settlement hợp lệ, tồn 65/giá vốn 30 theo giá chuẩn.
- ME-20: 12.600.000 gross, 600.000 recovery, 12.000.000 co-product allocation theo 3:1.
- Kiểm account assignment, G/L, stock value, order balance, ledger/currency, receiver và chứng từ điều chỉnh khi có.

**Đầu ra:** bảng reconciliation source → postings → FI/CO → report, có giải thích mọi khoản lệch.

### Bước 7 — Chạy negative tests và phân tích sai lệch

Thử BOM sai hiệu lực, lô hết hạn/chưa đạt, phiếu phụ phẩm thiếu, xác nhận lặp, nhập sai batch, số lượng làm lại hai lần, bước QM bị bỏ qua hoặc thay trọng số cost không được duyệt. Với từng ca, xác định **lỗi bị chặn**, **được post nhưng sai cần đảo** hay **cảnh báo chờ phê duyệt** theo config.

### Bước 8 — Nghiệm thu và bảo vệ dữ liệu

Lưu bằng chứng theo order, source document, item, batch, date, UoM, cost, tax/currency nếu có, status, reviewer và audit trail. Không tùy ý sửa posting FI/CO hoặc material documents trong production; dùng **reversal/correction** và workflow hợp lệ.

## 13. Ma trận lỗi điển hình: production order so với process order

| Triệu chứng | Nghi vấn ở mô hình/nguồn | Bằng chứng cần đọc |
| --- | --- | --- |
| MO-06 chuyển G1 thành G2 ngày 15/06 | Tự re-explode BOM sau thay hiệu lực, bỏ EC-06 | Order component snapshot, B1/B2 validity, approval |
| MO-07 dùng G1 thay G2 | Chọn nhầm BOM/production version cho lệnh mới | BOM version tại 15/06, component list, order source |
| G1 cuối kho không phải 14 vòng | Lặp GI 6 vòng, thiếu return/reversal hoặc dùng số liệu bản sao test | GI history G-14/G-16, original 220, issued 206 |
| 101 bộ được báo hoàn thành từ MO-06 | Đếm 6 rework thành sản lượng mới | Confirmation yield/scrap/rework vs 100 bộ đầu |
| 6 bộ rework đã thành GR từ 16/06 | Bỏ qua QM/tái kiểm 17/06 | Inspection/usage decision, GR movement/status |
| Chi phí MO-06 vượt 7.650.000 | Duplicate CF-16, nhân công/6 G1 ghi lặp | MES event log, confirmations, GI, order cost items |
| Không có variance 525.000 | Giá nhập, amount actual, settlement hoặc giá chuẩn khác | 7.650.000 actual, 7.125.000 GR, settlement |
| Số dư MO-06 không về 0 sau quyết toán | Chưa settle đủ/receiver sai | Variance lines, settlement document, receiver |
| ME-20 chỉ có 80 kg hoạt chất | Dùng 200 kg nguyên liệu 40% như công thức 50% | Nồng độ batch NL-40, cân thực tế, recipe |
| Bồn được nạp 1.050 kg | Tăng NL-40 mà quên giảm nước | Phiếu cân NL-40 và nước; capacity/resource |
| NL-39 hoặc NL-41 được cấp | Không kiểm hạn dùng hoặc release QM | Batch master, expiry, QM status, GI |
| Phiếu cân 250.000 bị đọc thành 250.000 kg | Thiếu chuyển đổi g → kg | Source UoM, base UoM, quantity conversion |
| Mass balance ME-20 còn thiếu 60 kg | Bỏ receipt PP-20 | Co-/byproduct GR và scrap/loss 40kg |
| Chi phí mẻ chưa giảm 600.000 | Phụ phẩm không được post/định giá | PP-20 quantity, price, material/FI/CO documents |
| A/B được chia 8m/4m trong test 3:1 | Dùng sai apportionment structure/phiên bản trọng số | Cost rule 3:1 và chứng từ phân bổ |
| A2 đang chờ QM nhưng báo khả dụng 900kg | Bỏ stock type/usage decision | A1 400 đạt, A2 200 QI, B1 300 đạt |
| Trộn A2 trước khi QM release | Không kiểm block/stock eligibility | Quality status, GI của lô A2 |
| A1 thành 600, A2 = 0 khi nguồn yêu cầu 400/200 | GR nhầm batch | Material doc, reversal và GR đúng lô |
| Sau tạo A3 tổng A lên 680kg | Đã GR 80 A3 nhưng quên GI 50 A1 + 30 A2 | Batch genealogy và stock movements |
| Cộng cost PP-PI với PM/MO-06 | Nhầm đối tượng và nhánh thực hành | Order IDs, cost objects và reconciliation theo từng nhánh |

**Chẩn đoán theo thứ tự:** thiết kế loại lệnh → hiệu lực master/recipe/BOM → quantity/UoM và batch → confirmation/GI/GR → QM status → CO/FI postings → settlement/report. Không sửa báo cáo để che một posting thiếu hoặc một receipt trùng.

## 14. Bộ kịch bản UAT để phân biệt và nghiệm thu hai luồng

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **T01 – Nhận diện mô hình** | MO-06 lắp ráp, ME-20 phối trộn | Production order cho luồng rời rạc; process order phù hợp cho mẻ/phases theo thiết kế |
| **T02 – Không suy order từ prefix** | Mã MO/ME trong bài tập | Xác nhận SAP order category/type thật, không dựa vào tên |
| **T03 – BOM B1** | MO-06 phát hành 14/06 | 100 thân + 200 G1 theo B1 |
| **T04 – Hiệu lực B2** | Lệnh MO-07 phát hành 15/06 cho 10 bộ | Dùng B2, cần 10 thân + 20 G2, không cấp từ kho MO-06 |
| **T05 – Giữ order version** | BOM đổi sau khi MO-06 đã duyệt EC-06 | MO-06 không tự đổi G1 thành G2 |
| **T06 – Vật tư gốc MO-06** | Kho đầu 105 thân, 220 G1 | Sau xuất 100 thân/200 G1 còn 5 thân/20 G1 trước rework |
| **T07 – Rework material** | 6 G1 lô G-16 thay 6 vòng cũ | Total GI G1 = 206; cuối còn 14 G1 |
| **T08 – Rework scrap reconciliation** | 95 tốt, 5 scrap, 6 vòng tháo | `190 + 10 + 6 = 206` vòng giải thích |
| **T09 – Sản lượng 15/06** | 90 đạt, 6 rework, 4 loại | 100 bộ đã lắp ráp; 6 vẫn dở dang, không tính GR mới |
| **T10 – Tái kiểm 17/06** | Rework 6, sau đó 5 đạt/1 loại | 95 GR, 5 scrap, WIP cuối 0 |
| **T11 – WIP giả lập** | Mốc 15/06, 6 × 60.000 | WIP 360.000 theo bài, không cộng vào actual order 7.650.000 |
| **T12 – Actual cost MO-06** | Material/labor/overhead/rework theo case | Tổng 7.650.000 đồng, chỉ ghi rework một lần |
| **T13 – Giá nhập và variance** | 95 GR ×75.000 | GR 7.125.000; variance 525.000 bất lợi |
| **T14 – Settlement** | Quyết toán 525.000 theo receiver duyệt | Số dư MO-06 về 0; không tự dồn vào COGS |
| **T15 – Kho sau xuất** | Xuất 30/95 bộ theo PX-06 | Còn 65 bộ; chuẩn 4.875.000; GI value 2.250.000 |
| **T16 – MES CF-16** | Ghi 14:00, ERP 14:20, lặp 14:25 | 1 confirmation cho 6 bộ, GI 6 G1 không lặp, labor 120.000 một lần |
| **T17 – Bản sao shortage** | Có 190 G1 tại release | Thiếu 10 cho BOM; bổ sung 16 cho cả rework; cuối 0 G1, không gộp ca chính |
| **T18 – Recipe validity** | ME-20 ngày 20/06, CT-02 từ 18/06 | Công thức hợp lệ, master recipe/production version được chọn đúng |
| **T19 – Batch nguyên liệu** | NL-40 40% đạt/QM, hết hạn 30/06 | Cho phép theo điều kiện case; không chọn NL-39 hoặc NL-41 |
| **T20 – Nồng độ phối trộn** | Mục tiêu 100kg hoạt chất | NL-40 250 kg ×40%; nước 750 kg |
| **T21 – UoM cân** | Phiếu 250.000 g | Đổi thành 250 kg, không đọc sai 1.000 lần |
| **T22 – Giới hạn bồn** | 250 kg NL-40 + 750 kg nước | Tổng 1.000 kg, không vượt bồn |
| **T23 – Co-products** | SP-A 600kg, SP-B 300kg | GR/production report đúng lượng và từng lot |
| **T24 – By-product/loss** | PP-20 60kg và hao hụt 40kg | Tổng mass balance 1.000kg; loss không vào kho |
| **T25 – Chi phí mẻ** | Gross 12.600.000, PP-20 60×10.000 | Recovery 600.000; net 12.000.000 |
| **T26 – Phân bổ 3:1** | Net 12m | A 9m/15.000đ/kg; B 3m/10.000đ/kg |
| **T27 – Thử trọng số 2:1** | Chỉ đổi ratio, giữ mẻ gốc | A 8m, B 4m; tổng 12m; không cộng hai phương án |
| **T28 – QM A2 chờ** | A1 400 đạt, A2 200 QI, B1 300 đạt | Co-products available 700kg, không 900kg |
| **T29 – QM A2 release** | A2 200kg đạt kiểm | Co-products available tăng từ 700 lên 900kg |
| **T30 – Thiếu PP-20** | Bỏ goods receipt 60kg | Mass balance còn 940kg, thiếu recovery 600.000; xử lý phiếu đúng |
| **T31 – Truy lô A3** | Sau QM, trộn A1 50kg + A2 30kg | A3 80kg; A1 350, A2 170; total SP-A vẫn 600kg |
| **T32 – GR nhầm batch** | 200kg A2 ghi vào A1 | Reverse material document sai rồi GR đúng A2, không làm tăng tổng |
| **T33 – PP-PI traceability** | NL-40 → ME-20 → A1/A2/B1/PP-20 | Có batch genealogy và liên kết GI/GR/QM |
| **T34 – FI/CO integration** | So material, activity, GR, recovery, settlement | Đúng account determination, currency, order costs; không đếm trùng |
| **T35 – Regression phân nhánh** | Chạy MO-06, MO-07, ME-20 theo các bản sao độc lập | Không trộn stock, revenue hay maintenance cost vào cùng lệnh |

**Bằng chứng UAT tối thiểu:** SAP order ID/type, plant/material, BOM/recipe/production version, ngày hiệu lực, operation/phase và resource, GI/GR material document/item/batch/UoM, confirmation/reference event, inspection lot/usage decision, actual cost/credit, FI/CO document và kết quả reconciliation. Với case thực hành, ghi rõ **nhánh chính** hay **bản sao negative test** trước khi so số lượng.

## 15. Checklist lựa chọn loại lệnh và nghiệm thu cuối bài

- [ ] Đã khảo sát hoạt động thực tế, xác định lắp ráp theo **operations** hay phối trộn theo **recipe/phases**.
- [ ] Đã phân biệt **production order** và **process order** bằng cách tổ chức nghiệp vụ và order type thật; không theo prefix.
- [ ] BOM/routing/recipe, production version và ngày hiệu lực được chọn đúng; EC-06 bảo vệ B1 cho MO-06.
- [ ] MO-07 trên bản sao dùng B2, không trừ vật tư vào nhánh MO-06.
- [ ] MO-06 tiêu hao **100 thân, 206 G1**; kho còn **5 thân, 14 G1** ở nhánh chính.
- [ ] MO-06 có **95 bộ đạt, 5 bộ loại, 0 WIP cuối**, nhập kho 95 và xuất 30 còn 65.
- [ ] Chi phí MO-06 **7.650.000**, GR **7.125.000**, variance **525.000**, settlement theo receiver được duyệt, không duplicate.
- [ ] MES CF-16 được xử lý **một lần**, không sinh thêm vật tư/nhân công hoặc nhập kho khi còn chờ tái kiểm.
- [ ] ME-20 dùng **CT-02** hiệu lực từ 18/06 và lô **NL-40** phù hợp tại ngày 20/06; NL-39/NL-41 không được cấp.
- [ ] Phối **250 kg NL-40 + 750 kg nước**, đảm bảo **100 kg hoạt chất** và bồn **1.000 kg**.
- [ ] Mass balance `600 A + 300 B + 60 phụ phẩm + 40 loss = 1.000 kg` được kiểm trên chứng từ.
- [ ] ME-20 ghi **12.600.000** chi phí, **600.000** recovery, phân bổ **9.000.000 A/3.000.000 B** theo trọng số duyệt.
- [ ] A2 **200 kg** trước QM release không bị coi là unrestricted; lượng co-products khả dụng là **700 → 900 kg**.
- [ ] Nhánh mất PP-20 hoặc sai batch có **reverse/correct document** phù hợp, không chỉnh tay số để cân.
- [ ] Lô A3 giữ genealogy **A1/A2**, tổng SP-A sau trộn không tăng.
- [ ] Mỗi chi phí và số lượng được đối chiếu **theo từng lệnh/nhánh**, không gộp PM, SO-M6, thu hồi hay tài sản khác.
- [ ] Kết quả được kiểm tra bằng document flow **PP/PP-PI → MM → QM → CO/FI** và lưu UAT/approval.

**Câu hỏi tự kiểm tra:**

1. Vì sao dây chuyền lắp ráp 100 bộ V6 thường hợp với production order hơn mô hình process order của mẻ phối trộn?
2. Nếu cả hai loại lệnh đều hỗ trợ batch và QM, những yêu cầu nào thực sự giúp quyết định chọn PP-PI?
3. Tại sao thay BOM B1 bằng B2 từ ngày 15/06 không tự làm `MO-06` đã phát hành ngày 14/06 đổi 200 G1 thành G2?
4. Vì sao 6 bộ làm lại của MO-06 không tạo thêm 6 bộ sản lượng ngoài 100 bộ lắp ráp ban đầu?
5. Nếu nguyên liệu giảm từ 50% xuống 40% hàm lượng, vì sao phải tăng lên 250 kg và giảm nước xuống 750 kg?
6. Tại sao `SP-A=600`, `SP-B=300` chưa đủ giải thích toàn bộ mẻ 1.000 kg nếu bỏ PP-20 và hao hụt?
7. Vì sao 200 kg A2 có thể được tính vào lượng sản xuất và cơ sở phân bổ chi phí nhưng chưa được xuất kho như hàng khả dụng?
8. Trong bài, recovery phụ phẩm 600.000 làm giảm chi phí cần phân bổ theo cách nào?
9. Tại sao chuyển 50 kg A1 + 30 kg A2 thành 80 kg A3 không được tăng tổng SP-A từ 600 lên 680 kg?
10. Phép đối chiếu FI/CO nào ngăn việc nạp cùng chi phí sản xuất hai lần khi confirmation, goods issue và settlement đều tồn tại?

**Điểm cốt lõi:** **production order** và **process order** đều có thể ghi vật tư, sản lượng, chất lượng và chi phí, nhưng được thiết kế để điều hành **hai kiểu tổ chức sản xuất khác nhau**. Trong `nha-may`, lắp ráp `MO-06` cần BOM đúng hiệu lực, yield/rework/scrap và giá thành theo bộ; phối trộn `ME-20` cần công thức theo hàm lượng, bồn/mẻ, lot/QM, co-/by-products và cân bằng khối lượng–chi phí. Người làm SAP_FUNCTIONAL phải chọn loại lệnh dựa vào nghiệp vụ, rồi **chứng minh đúng dữ liệu chủ, chứng từ, lượng, lô và bút toán**, thay vì chỉ tạo được một order trên màn hình.
