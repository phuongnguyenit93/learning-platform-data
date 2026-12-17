# Liên kết inspection lot với nhận hàng, sản xuất và dữ liệu kiểm tra

## 1. Bối cảnh và kết quả học tập

Trong SAP Quality Management (SAP QM), **inspection lot** (lô kiểm tra) là đối tượng tập hợp và theo dõi một hoạt động kiểm tra chất lượng: kiểm tra cái gì, với số lượng nào, tại nhà máy nào, theo đặc tính và quy trình nào, đã ghi nhận kết quả ra sao và cuối cùng đã ra quyết định sử dụng (*usage decision*, UD) hay chưa. Một inspection lot có thể xuất hiện trong chuỗi nhận hàng mua, trong quá trình sản xuất hoặc khi nhập kho thành phẩm. **Inspection lot không đồng nghĩa với lô vật tư (*batch*)**, không phải purchase order, production order hay phiếu nhập kho.

Bài thuộc chủ đề **Quản lý chất lượng SAP QM** trong mô-đun **SAP_FUNCTIONAL**. Theo phạm vi nghiệp vụ của mô-đun, người học cần cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch. Vì vậy, bài tập trung truy vết **MM/PP → QM → tồn kho và chứng từ kế tiếp**, đồng thời phân biệt sự kiện chất lượng với thay đổi số lượng, giá trị và chi phí.

Sau khi học, bạn có thể:

1. Phân biệt inspection lot được kích hoạt từ **goods receipt mua hàng**, **kiểm tra trong sản xuất** và **goods receipt sản xuất**.
2. Nêu các khóa tham chiếu để truy vết inspection lot tới purchase order, material document, production order, operation, material, plant và batch.
3. Giải thích đường đi từ đặc tính kiểm tra (*inspection characteristic*) và mẫu (*sample*) đến kết quả, lỗi chất lượng, UD và *stock posting*.
4. Đối soát số lượng nhận, số lượng lot, lượng hàng ở quality inspection stock, chuyển kho sau UD và chứng từ thực tế.
5. Tìm nguyên nhân khi thiếu lot, lot không có đặc tính, kết quả chưa hoàn tất, UD chưa được ghi nhận hoặc hàng tồn vẫn chưa ra khỏi khu vực kiểm tra.

> **Giới hạn áp dụng:** Các inspection origin/type, thời điểm tạo lot, chức năng quản lý tồn kho và màn hình SAP phụ thuộc cấu hình, phiên bản SAP ERP/S/4HANA và tích hợp thực tế. Bài nêu các đường đi thường gặp và số liệu minh họa; không coi mọi nghiệp vụ nhận hàng hay sản xuất đều mặc nhiên tạo inspection lot.

## 2. Phân biệt đối tượng và mối liên hệ

| Đối tượng | Ý nghĩa nghiệp vụ | Khóa/trường cần đối chiếu |
|---|---|---|
| **Purchase order (PO)** | Cam kết mua vật tư từ nhà cung cấp | PO number, item, supplier, material, plant, ordered quantity |
| **Material document** | Ghi nhận sự kiện chuyển động hàng hóa (ví dụ goods receipt hoặc reversal) | Material document number, year, item, movement type, posting date, quantity |
| **Production order** | Giao việc sản xuất, chứa operation và yêu cầu vật tư | Production order ID, material, plant, routing/operations, quantity, status |
| **Inspection lot** | Đối tượng QM quản lý quy trình kiểm tra phát sinh từ nguồn được cấu hình | Inspection lot number, origin/type, reference object, material, plant, batch, lot quantity, status |
| **Batch** | Định danh lô vật tư để truy xuất nguồn gốc nếu quản lý theo batch | Material, batch number, plant/valuation context theo thiết kế |
| **Inspection characteristic** | Tiêu chí kiểm: kích thước, khối lượng, độ cứng, lỗi ngoại quan… | Characteristic ID, specification, unit, target/tolerance, result status |
| **Sample / inspection point** | Phần mẫu hoặc điểm ghi kết quả theo thời điểm, công đoạn, đơn vị sản xuất | Sampling procedure, sample size, operation, inspection point ID |
| **Usage decision (UD)** | Quyết định xử lý/chấp nhận kết quả kiểm tra của lot | UD code, code group/catalog nếu áp dụng, người quyết định, thời điểm |
| **Stock posting** | Chuyển số lượng giữa các loại tồn kho theo quyết định hợp lệ | Stock type trước/sau, quantity, material document phát sinh |
| **Quality notification** | Theo dõi sai lỗi, hành động khắc phục và trách nhiệm nếu quy trình sử dụng | Notification ID, loại thông báo, reference lot/material/order |

**Ba phân biệt bắt buộc:**

- **Batch ≠ inspection lot:** cùng một batch có thể được kiểm tra qua nhiều đợt nhận, nhiều lần kiểm tra hoặc nhiều origin; một lot có thể tham chiếu batch, nhưng không được dùng mã batch thay cho inspection lot number.
- **Inspection lot ≠ material document:** lot chứa dữ liệu kiểm tra; material document phản ánh chuyển động hàng hóa. Cần đối chiếu liên kết và quan hệ số lượng thay vì mặc định hai mã là một.
- **UD ≠ kết quả đặc tính ≠ chuyển kho:** có kết quả đo chưa chắc đã ra UD; đã có UD chưa chắc các stock postings bắt buộc đã được hoàn thành; việc chuyển tồn cần được xác minh bằng chứng từ kho.

### 2.1. Sơ đồ đường đi nghiệp vụ

~~~mermaid
flowchart TD
    A["MM: PO / Goods receipt mua hàng"] --> B{"Inspection type phù hợp có hiệu lực?"}
    C["PP: Production order / Operation"] --> D{"Kiểm tra trong sản xuất?"}
    E["PP: Goods receipt thành phẩm"] --> F{"Kiểm tra GR sản xuất?"}
    B -->|Có, kịch bản hỗ trợ| G["Inspection lot: origin 01 thường gặp"]
    D -->|Có, kịch bản hỗ trợ| H["Inspection lot: origin 03 thường gặp"]
    F -->|Có, kịch bản hỗ trợ| I["Inspection lot: origin 04 thường gặp"]
    G --> J["Kế hoạch kiểm tra / characteristics / sampling"]
    H --> J
    I --> J
    J --> K["Result recording / defects"]
    K --> L["Usage decision"]
    L --> M{"Lot liên quan stock posting?"}
    M -->|Có| N["Chuyển kho phù hợp và material documents"]
    M -->|Không| O["Đóng quy trình QM theo cấu hình"]
    N --> P["Đối chiếu lot, stock, batch, order và chứng từ"]
    O --> P
~~~

Nhánh **01**, **03**, **04** trong sơ đồ là **inspection lot origin phổ biến** cho các kịch bản tương ứng. Nguồn lot thực tế phải được xác định từ thiết lập inspection type, dữ liệu chủ và chính lot đang xem. Không sử dụng sơ đồ để suy ra rằng một production order sẽ luôn tạo cả lot 03 và lot 04.

## 3. Điều kiện tạo inspection lot: cần kiểm tra trước tiên

### 3.1. Inspection type trong material master

Inspection setup của material tại **plant** quyết định liệu loại kiểm tra tương ứng có được kích hoạt hay không; ví dụ có thể xem trong material master bằng chức năng **MM03** ở môi trường hỗ trợ. Kiểm tra:

- Material, plant, đơn vị cơ sở, trạng thái sử dụng và hiệu lực của dữ liệu chủ.
- Inspection type cần dùng có được **active** hay không; liên hệ với inspection lot origin phù hợp.
- Cấu hình **post to inspection stock** khi nghiệp vụ dùng kiểm tra liên quan tồn kho; không suy đoán mọi lot đều quản lý lượng stock.
- Cách xác định inspection plan, lựa chọn đặc tính và điều kiện đủ để lot có thể ghi kết quả/ra UD.
- Quy tắc lấy mẫu, *dynamic modification* nếu có, mức kiểm tra và trường hợp bỏ kiểm tra theo điều kiện được cấu hình.
- Chính sách tạo hoặc gộp lot cho từng lần nhập, phần nhận, batch hoặc nguồn tham chiếu; kiểm tra bằng dữ liệu thực tế.

Các thiết lập bổ sung có thể nằm ở **customizing QM**, material master, inspection plan/routing, liên kết với MM procurement hoặc PP. Một inspection type đang active **không tự đảm bảo** lot có đủ characteristic để ghi kết quả; tùy kịch bản có thể cần *task list assignment*, inspection plan phù hợp và master inspection characteristics.

### 3.2. Kế hoạch kiểm tra và đặc tính

Với kiểm tra nhận hàng, **inspection plan** định nghĩa operation kiểm tra và characteristics; với kiểm tra trong sản xuất, characteristics có thể liên quan đến **routing/operation**. Khi tạo lot, hệ thống có thể chọn và gán task list theo material/plant, usage, status, validity, lot size và các tiêu chí đã cấu hình.

| Dữ liệu | Ví dụ | Bằng chứng cần xem |
|---|---|---|
| Inspection operation | 0010 – Đo kích thước | Operation và work center thực hiện kiểm |
| Characteristic định lượng | Đường kính 10,00 ± 0,10 mm | Target, lower/upper limit, UoM, số mẫu |
| Characteristic định tính | Ngoại quan: PASS/FAIL | Bộ mã giá trị cho phép, cách ghi lỗi |
| Sampling procedure | Chọn 20 đơn vị từ 500 đơn vị nhận | Sample size và quy tắc đánh giá mẫu |
| Inspection point | Điểm kiểm theo thời gian hoặc công đoạn trong sản xuất | ID điểm kiểm, operation, số lượng/timestamp nếu được cấu hình |
| Quy tắc đánh giá | Chấp nhận khi số đơn vị không đạt không vượt ngưỡng | Tiêu chí được phê duyệt, không tự suy ra từ tỷ lệ lỗi |

Đối với từng kết quả, phải biết **unit**, chuẩn so sánh, phương pháp đo, độ chính xác, trạng thái đã hoàn tất/chưa hoàn tất, người ghi và thời điểm ghi. Một kết quả 9,95 không có đơn vị và tiêu chí giới hạn sẽ không đủ để kết luận đạt.

## 4. Luồng A — Inspection lot liên kết với nhận hàng mua (MM → QM)

### 4.1. Chuỗi sự kiện

1. Bộ phận mua hàng tạo PO cho vật tư/nhà cung cấp. Người kiểm tra xác nhận material–plant có cấu hình kiểm tra nhận hàng phù hợp.
2. Kho ghi **goods receipt** tham chiếu PO, thường qua **MIGO** hoặc ứng dụng tương ứng. Trong trường hợp chuẩn có sử dụng movement type **101**, hệ thống tạo material document; tùy thiết lập QM, sự kiện có thể kích hoạt inspection lot nguồn **01**.
3. Inspection lot giữ tham chiếu nguồn nhận hàng, material, plant, batch nếu có và số lượng kiểm tra. Nếu lô liên quan stock, số lượng nhận có thể nằm ở **quality inspection stock** chờ xử lý.
4. Nhân viên QM ghi kết quả kiểm tra theo plan, mẫu và đặc tính; phát hiện lỗi nếu có và dùng quality notification khi quy trình yêu cầu.
5. Người có thẩm quyền ghi **usage decision**, tiếp tục stock posting khi cấu hình yêu cầu. Kho kiểm chứng tồn đã chuyển theo kết quả quyết định và tài liệu thực tế.
6. Nếu có trả hàng nhà cung cấp hoặc bù hàng, phải theo dõi **chứng từ MM riêng**, không coi UD là bằng chứng đã phát sinh return delivery.

### 4.2. Bộ khóa cần truy vết

| Từ nguồn | Đến đích | Vì sao quan trọng |
|---|---|---|
| PO number + item | Goods receipt document + item | Xác định chính xác lần nhận nào thuộc dòng PO |
| Material document + year + item | Inspection lot / lot origin | Truy nguyên sự kiện logistics đã làm phát sinh kiểm tra |
| Material + plant + batch | Lot material/batch | Xác nhận đúng hàng được kiểm; tránh nối các lô chỉ theo ngày |
| Inspection lot number | Characteristic results, defects, UD | Biết kết quả và quyết định của đúng lot |
| UD + stock posting references | Material documents sau kiểm tra | Xác nhận ảnh hưởng tồn kho thực tế |
| PO + supplier + quality notification nếu có | Xử lý nhà cung cấp | Tách kiểm tra chất lượng khỏi khiếu nại/đổi trả |

Quan hệ **goods receipt ↔ inspection lot** cần đọc theo tham chiếu lưu trong SAP. Đừng mặc định một PO item chỉ có một GR, một GR luôn có một lot hoặc lot number đủ để xác định duy nhất một material document trong mọi trường hợp. Có thể tồn tại nhận từng phần, nhiều batch, đảo nhận, thay đổi trạng thái lot hoặc cách tạo/gộp lot theo thiết lập.

### 4.3. Tình huống thực hành A — Hàng mua không đạt

Giả sử dữ liệu minh họa của một nhà máy, **không phải dữ liệu SAP thực**:

| Thành phần | Giá trị |
|---|---|
| Nhà máy, vật tư | VN01, **RM-100** |
| PO | **4500001001**, item **10** |
| Nhà cung cấp | **V-SUP01** |
| Goods receipt | 12/01/2027, material document **5000003210 / 2027 / 001** |
| Movement type minh họa | 101 (nhận hàng tham chiếu PO trong kịch bản này) |
| Số lượng nhận | **500 EA**; cùng batch **B27-01** |
| Inspection type/origin | Inspection type theo cấu hình GR purchase, origin **01** |
| Inspection lot | **L-RCV-001** (mã mẫu dùng trong bài) |
| Kiểm tra mẫu | **20 EA**, phương pháp không phá hủy, 2 đơn vị không đạt |
| Quy tắc chấp nhận giả định | **c = 0**, nghĩa là mẫu phải không có đơn vị không đạt |

Với quy tắc giả định c = 0, mẫu có 2 đơn vị không đạt → **không chấp nhận lô**. Kết quả cần được ghi nhận ở characteristic/defect tương ứng. Người có quyền ra UD chọn mã **REJECT** theo quy trình doanh nghiệp, sau đó xử lý tồn theo hướng **chuyển 500 EA sang blocked stock** nếu đây là phương án được phê duyệt và hệ thống hỗ trợ. Tên mã UD **REJECT** là ký hiệu minh họa; code group/code thực tế được cấu hình riêng.

~~~text
PO 4500001001 / 10: 500 EA
       |
Goods receipt 5000003210 / 2027 / 001: +500 EA
       |
Inspection lot L-RCV-001 (origin 01, batch B27-01): 500 EA
       |
Sample size = 20 EA; nonconforming units = 2; accept number = 0
       |
Recorded result: fail the stated acceptance rule
       |
Usage decision: REJECT (example code)
       |
Authorized stock posting: 500 EA from quality inspection stock
                          to blocked stock, if configured
~~~

**Kiểm soát số lượng:** nếu trước quyết định, 500 EA ở quality inspection stock và không có chuyển động khác, sau stock posting thành công theo giả định thì **quality inspection giảm 500 EA, blocked tăng 500 EA**. Tổng 500 EA không tự biến mất. Mẫu 20 EA **không bị tự động trừ khỏi tồn** vì bài giả định kiểm tra không phá hủy. Nếu kiểm tra phá hủy, lấy mẫu ra kho, scrap hoặc nhiều chuyển động khác, phải ghi thêm các chứng từ thật và đối soát lượng còn lại.

**Kiểm soát chứng từ:** phải có tài liệu chuyển kho (khi posting) để chứng minh thay đổi tồn. Một UD REJECT **không tự chứng minh** đã tạo return delivery cho nhà cung cấp, không tự ghi nhận hàng đã bị tiêu hủy và không tự tạo mọi loại bút toán FI/CO. Những sự kiện đó phải được kiểm tra riêng theo quy trình MM, kho và kế toán.

### 4.4. Nếu goods receipt bị đảo thì sao?

Khi receipt gốc cần hủy/đảo (ví dụ movement 102 trong kịch bản 101), hãy truy vết **material document gốc và chứng từ đảo**, tình trạng inspection lot, kết quả đã ghi, UD và stock postings. Không suy luận rằng đảo GR sẽ luôn tự xóa lot hoặc tự đảo UD, vì hành vi phụ thuộc trạng thái, tính năng và cấu hình. Quy trình sửa phải đảm bảo không còn số lượng stock bị tính hai lần, không còn lot mở sai trạng thái và có lý do/audit trail.

## 5. Luồng B — Inspection lot trong quá trình sản xuất (PP → QM)

### 5.1. Kiểm tra trong sản xuất: origin 03

Inspection lot origin **03** thường gắn với **in-process inspection** trong sản xuất khi đã kích hoạt inspection type và thiết lập liên quan. Tùy cấu hình, lot có thể phát sinh theo trạng thái production order, ví dụ trong quá trình release, rồi kết nối với **operations/inspection characteristics** trong routing hoặc dữ liệu công đoạn của order.

Ví dụ tại plant VN01:

- Production order **PP-200** sản xuất **300 EA** thành phẩm **FG-200**.
- Operation **0010** gia công, operation **0020** đo kiểm kích thước tại work center **WC-QA01**.
- Inspection lot minh họa **L-IP-002**, origin 03, tham chiếu PP-200 và các operation có kiểm tra.
- Công đoạn 0020 có thể ghi kết quả theo **inspection points** ở ba lần chuyển 100 EA, nếu routing/thiết lập hỗ trợ và mô hình yêu cầu ghi nhận như vậy.

Ở luồng này, cần chứng minh mỗi kết quả thuộc **lot, operation, characteristic và inspection point** nào; mẫu/giới hạn áp dụng có đúng không; còn điểm kiểm hoặc kết quả chưa hoàn tất hay không; kết quả sai hỏng đã dẫn đến rework/hold/scrap theo quy trình nào. **In-process inspection không mặc nhiên đại diện cho goods receipt thành phẩm** và cũng không có nghĩa mọi điểm kiểm làm phát sinh chuyển tồn kho.

### 5.2. Không nhầm kết quả kiểm tra với production confirmation

Trong PP, **production confirmation** thường ghi sản lượng, thời gian, scrap và tiến độ operation; còn **QM result recording** ghi giá trị đo/đánh giá đặc tính chất lượng. Có thể có tích hợp giữa hai quy trình theo cấu hình, nhưng đây là **hai tập dữ liệu có ý nghĩa khác nhau**.

| Sự kiện | Chứng minh được gì? | Chưa chứng minh được gì? |
|---|---|---|
| Operation có confirmation 300 EA | PP đã ghi nhận sản lượng/tiến độ theo xác nhận | Mọi đặc tính QM đều đạt |
| QM result ghi PASS trên mẫu | Đặc tính/điểm kiểm đã được đánh giá theo tiêu chí | Production order đã hoàn tất hoặc GR thành phẩm đã được ghi |
| In-process lot được UD/đóng theo quy trình | Hoàn tất bước quyết định của inspection lot tương ứng | Tồn thành phẩm đã chuyển sang unrestricted-use stock |
| PP ghi goods receipt thành phẩm | Sự kiện nhập kho đã được ghi | Lô kiểm tra nhận thành phẩm (nếu có) đã được chấp nhận |

Nếu hệ thống dùng *inspection point completion* để hỗ trợ cập nhật số lượng hoặc confirmation, phải xác định chính xác cơ chế cấu hình và đối chiếu chứng từ đầu ra. Không giả định mọi ghi nhận kết quả tạo ra goods movement.

## 6. Luồng C — Inspection lot sau goods receipt từ sản xuất

### 6.1. Kiểm tra khi nhập kho thành phẩm: origin 04

Khi production order tạo goods receipt cho thành phẩm, cấu hình QM có thể tạo **inspection lot origin 04**. Lot này tập trung kiểm tra sản phẩm tại bước nhập kho, khác về nguồn kích hoạt và mục tiêu so với origin 03. Tùy thiết lập quản lý tồn kho, hàng có thể chờ ở quality inspection stock trước khi được chuyển tới unrestricted-use hoặc blocked stock.

Với cùng production order **PP-200** ở ví dụ trên, giả sử:

| Dữ kiện | Giá trị minh họa |
|---|---|
| Finished material | **FG-200** |
| Production order cho thành phẩm | **PP-200**, sản xuất **300 EA FG-200** |
| Goods receipt production | **5000003211 / 2027 / 001**, 300 EA |
| Inspection lot từ GR | **L-FG-003**, origin 04, 300 EA |
| Kiểm tra | 10 EA mẫu không phá hủy, tất cả đáp ứng tiêu chí được duyệt |
| Quyết định | UD **ACCEPT** minh họa, sau đó stock posting nếu áp dụng |

Trong ví dụ này, **L-IP-002** (origin 03) và **L-FG-003** (origin 04) cùng tham chiếu production order **PP-200**, nhưng **là hai inspection lot khác nhau** phát sinh ở hai mốc nghiệp vụ. Không cộng 300 EA hai lần: một bên là kiểm tra công đoạn trước nhập, bên kia là kiểm tra hàng đã nhận từ sản xuất. Cần đối chiếu kết quả theo từng lot và tham chiếu goods receipt thật để chứng minh chuỗi sản xuất.

Với PP-200, nhân viên QA tìm lot 04 từ **goods receipt** và đối chiếu material, plant, batch nếu có, production order, lot quantity, inspection characteristics, UD và stock postings. Nếu 300 EA được nhập vào quality inspection stock và sau khi được chấp nhận chuyển toàn bộ sang unrestricted-use stock, thì đối chiếu lý tưởng trong giả định không có chuyển động khác là:

~~~text
Goods receipt sản xuất:                +300 EA vào quality inspection
Inspection lot L-FG-003:                300 EA cần kiểm theo cấu hình
Result:                                10/10 EA mẫu đạt
Usage decision:                        ACCEPT (mã minh họa)
Stock posting được ghi nhận:           -300 EA quality inspection
                                       +300 EA unrestricted-use
Kết quả sau kiểm trong phạm vi ví dụ:   0 EA quality inspection, 300 EA unrestricted-use
~~~

**Không kết luận “10 mẫu đạt = 300 sản phẩm đã được đo từng chiếc”.** Việc giải phóng cả lô dựa vào kế hoạch lấy mẫu, tiêu chí chấp nhận, thẩm quyền UD và quy định chất lượng. Không áp dụng quyết định của lot 03 sang lot 04 nếu không có quy tắc liên kết được cấu hình và chứng từ chứng minh.

## 7. Dữ liệu kiểm tra: từ characteristic đến UD

### 7.1. Các lớp dữ liệu cần lưu dấu

| Cấp dữ liệu | Nội dung | Kiểm tra tính nhất quán |
|---|---|---|
| Inspection lot header | Lot number, material, plant, origin/type, inspection quantity, batch, nguồn tham chiếu, trạng thái | Nguồn khởi tạo đúng, không nhầm origin và material |
| Task list / inspection plan | Operation, work center kiểm, sample, đặc tính và tiêu chí | Plan hợp lệ theo ngày và lot size; đúng revision |
| Characteristic | MIC hoặc đặc tính trong kế hoạch, định lượng/định tính, UoM, giới hạn | Giá trị có nghĩa đúng đơn vị, đúng phương pháp |
| Result | Giá trị đo, mã đánh giá, trạng thái xử lý, người ghi, ngày giờ | Đủ mẫu, đủ điểm kiểm, không bỏ sót đặc tính bắt buộc |
| Defect | Loại lỗi, số lượng/mức độ, đối tượng và vị trí | Không nhầm defect count với số lượng stock cần loại |
| Quality notification | Sai lỗi, nguyên nhân, hành động khắc phục/phòng ngừa và owner | Tham chiếu lot và nguồn, không nhân bản notification |
| Usage decision | Mã quyết định, trạng thái, thời điểm, người ra quyết định | Có thẩm quyền và thỏa điều kiện đóng kiểm |
| Stock posting / document | Tồn trước-sau, lượng chuyển, movement record | Bảo toàn số lượng theo tất cả movement thực có |

Có thể xem lot qua **QA03**, danh sách/worklist qua **QA32/QA33**, ghi kết quả qua **QE51N** hoặc giao diện phù hợp, và ghi UD qua **QA11** hay chức năng Fiori tương ứng ở hệ thống hỗ trợ. Những transaction này là ví dụ phục vụ định hướng, không thay thế việc kiểm tra quyền truy cập, màn hình và luồng phê duyệt riêng của doanh nghiệp.

### 7.2. Kết quả định lượng và định tính

**Định lượng:** đặc tính đường kính có target 10,00 mm và giới hạn 9,90–10,10 mm. Kết quả đo 9,95 mm đạt **nếu** đúng đơn vị, quy tắc so sánh và không có điều kiện đánh giá bổ sung. Kết quả 10,14 mm vượt upper limit và cần đánh giá theo quy tắc của characteristic; không tự gán cả inspection lot là REJECT chỉ từ một giá trị khi chưa xem sampling plan, quy tắc chấp nhận và thẩm quyền UD.

**Định tính:** characteristic ngoại quan có thể lưu kết quả qua catalog/selected set được cấu hình, ví dụ mã PASS hoặc SCRATCH. Những mã này không giống UD code cho toàn lot; cùng một lot có thể có nhiều characteristic khác nhau và lỗi ở một đặc tính cần được xử lý theo quy tắc đánh giá phù hợp.

**Inspection points:** trong sản xuất, mỗi lần kiểm có thể gắn thời điểm/operation/đơn vị cụ thể. Khi đối soát, không chỉ đếm ba dòng kết quả mà phải biết ba dòng có thuộc đúng ba inspection points mong đợi và đã được đánh giá đầy đủ hay chưa.

### 7.3. Quyết định sử dụng và tồn kho là hai lớp

~~~mermaid
flowchart LR
    A["Inspection result"] --> B{"Đủ điều kiện ra UD?"}
    B -->|Không| C["Bổ sung kiểm tra / xử lý ngoại lệ"]
    B -->|Có| D["UD theo code được cấu hình"]
    D --> E{"Stock relevant?"}
    E -->|Có| F["Kiểm tra stock posting cần thực hiện"]
    E -->|Không| G["Theo dõi kết thúc QM"]
    F --> H["Post / xác minh material document"]
    H --> I["Đối soát stock type và quantity"]
~~~

Tùy quy trình, UD có thể được ghi khi các characteristic chưa hoàn tất hoặc lot được bỏ kiểm theo cơ chế được phép; đó là vấn đề **quy tắc kiểm soát của triển khai**, không phải lý do tự động coi dữ liệu thiếu là hợp lệ. Quyền ra UD, quy tắc chặn khi thiếu kết quả và yêu cầu ghi chứng từ tồn phải được kiểm chứng với người phụ trách QM.

Nếu cần đăng ký **quality notification**, phải theo dõi trạng thái notification riêng. **Đóng notification không đồng nghĩa đóng inspection lot**, cũng như hoàn tất UD không bảo đảm các hành động khắc phục đã hoàn tất.

## 8. Đối soát xuyên MM, PP, QM và kế toán

### 8.1. Hợp đồng đối soát tối thiểu

Một bảng đối soát nên giữ ít nhất:

| Nhóm khóa | Trường đối chiếu | Lỗi cần phát hiện |
|---|---|---|
| Nhận hàng mua | PO, item, supplier, material document/year/item, movement type | Lot gắn GR khác hoặc GR đã đảo |
| Sản xuất | Production order, operation, scheduled/actual dates, confirmation ID nếu có | Kết quả 03 gắn sai operation/order |
| Hàng và tổ chức | Material, plant, storage location nếu áp dụng, batch, base UoM | Khác material–plant hoặc cộng nhầm đơn vị |
| QM | Lot number, origin, inspection type, lot status, characteristic/result | Thiếu hoặc trùng lot, sai inspection type |
| Quyết định | UD code, người duyệt, timestamp, exception | Thiếu phê duyệt hoặc UD thuộc lot khác |
| Kho | Inspection stock, unrestricted, blocked, scrap/return và material documents | Chuyển tồn thiếu, trùng hoặc không đúng loại |
| Tài chính/CO | Accounting document khi có, giá trị hàng tồn, phân bổ chi phí, cost object | Nhầm thay đổi tồn số lượng với bút toán chi phí |

Với SAP S/4HANA/ERP, nguồn tra cứu phù hợp có thể gồm **ME23N** cho PO, **MIGO** và danh sách chứng từ vật tư cho goods movement, **CO03** cho production order, màn hình **QA03/QA32/QA33** cho inspection lot, công cụ QM result/UD và báo cáo tồn kho. Việc kiểm tra bút toán FI/CO cần dựa vào **material/accounting documents thật** và cấu hình định giá; một bản ghi QM result không tự làm phát sinh bút toán tài chính.

### 8.2. Công thức bảo toàn số lượng theo trạng thái tồn

Với một phạm vi **material + plant + batch + khoảng thời gian** thống nhất và không có sự kiện ẩn, có thể dùng:

\[
\text{Tồn cuối} = \text{Tồn đầu} + \text{Tổng lượng nhập} - \text{Tổng lượng xuất} \pm \text{Điều chỉnh khác}
\]

Muốn giải thích tồn theo trạng thái, theo dõi từng “ngăn”:

~~~text
Quality inspection stock cuối kỳ
  = quality inspection stock đầu kỳ
  + lượng nhập được post vào quality inspection
  - lượng chuyển khỏi quality inspection
  +/- điều chỉnh, đảo chứng từ và chuyển động khác (nếu có)
~~~

Trong **tình huống A**, giả sử ban đầu không có tồn và không có chuyển động nào ngoài các giao dịch đã nêu, sau nhận 500 EA rồi chuyển hết 500 EA sang blocked, tổng tồn còn **500 EA**, nhưng ở **blocked stock**, không còn ở quality inspection stock. Trong **tình huống C**, 300 EA được chuyển từ quality inspection sang unrestricted-use. **Đây là hai ca độc lập, không cộng tồn của RM-100 với FG-200.**

Phải đối chiếu theo đơn vị cơ sở và các chuyển động thực tế. Nếu một lot bị chia xử lý, phần được chấp nhận và phần bị chặn cần cộng lại theo **số lượng stock đã post**, không suy ra trực tiếp từ số mẫu lỗi. Thời điểm kiểm tra tồn cũng quan trọng: báo cáo trước và sau stock posting sẽ khác nhau dù cùng một lot và UD.

### 8.3. Ảnh hưởng kế toán: cần chứng từ, không suy đoán

- **GR mua hàng** có thể ghi giá trị hàng tồn và khoản đối ứng như GR/IR tùy vật tư, định giá và cấu hình; cần xem material document và accounting document liên quan.
- **GR từ sản xuất** có thể ảnh hưởng hàng tồn và đối tượng chi phí production order; kiểm chứng theo định giá, movement, order settlement và tài liệu kế toán thực tế.
- **Chuyển giữa quality inspection, unrestricted-use và blocked stock** trong cùng phạm vi định giá có thể chỉ đổi loại tồn; không mặc định phát sinh lãi/lỗ hay bút toán FI cho mọi chuyển loại.
- **Scrap, return, rework hoặc write-off** có thể có tác động MM, PP, CO và FI khác nhau; phải truy đúng giao dịch sau UD và tài khoản/cost object của chứng từ tương ứng.

Do đó, báo cáo “lot REJECT” chỉ là một điểm xuất phát để kiểm tra rủi ro chất lượng, không thay thế bằng chứng kế toán về tổn thất.

## 9. Quy trình điều tra sai lệch thường gặp

| Hiện tượng | Giả thuyết có thể kiểm tra | Bước xác minh tiếp theo |
|---|---|---|
| GR đã ghi nhưng không thấy inspection lot | Inspection type không active, inspection origin không áp dụng, stock/inspection rule khác mong đợi | Xem material–plant inspection setup, GR reference, customizing và chứng từ |
| Lot có header nhưng không có characteristic | Inspection plan/routing chưa chọn được, master/validity/lot size không khớp | Xem task list assignment, inspection specifications, log xác định plan |
| Một PO item có nhiều inspection lot | Nhận từng phần, nhiều batch, nhiều GR hoặc quy tắc phân tách lot | Đối chiếu material document/year/item và batch, không loại “trùng” chỉ theo PO |
| Production order có lot 03 nhưng không có lot 04 | Chỉ bật kiểm tra trong quá trình; GR finished product chưa diễn ra hoặc type 04 không active | Xem order status, GR material document, material master và trigger |
| Kết quả đo có nhưng lot chưa hoàn tất | Chưa đánh giá characteristic, còn inspection point/operation, chưa UD | Xem status ở lot/char/point, quyền và điều kiện UD |
| Lot đã UD ACCEPT nhưng stock còn ở quality inspection | Chưa post stock, posting lỗi, partial posting, lệch phạm vi material–plant–batch | Xem stock posting status và material documents sau UD |
| UD REJECT nhưng hàng đã rời nhà cung cấp chưa? | Thực tế chưa có return delivery hoặc chỉ chuyển blocked stock | Tìm chứng từ return/transfer cụ thể, đối chiếu số lượng |
| Tồn kho trên QM và MM khác nhau | Sai thời điểm chụp, UoM, batch, reversal, scrap, split posting | Chuẩn hóa kỳ, khóa và toàn bộ lịch sử movement |
| Kết quả 03 khác kiểm tra 04 | Khác công đoạn, thời điểm, tiêu chuẩn, phép lấy mẫu hoặc sản phẩm bị biến đổi | So inspection plan, characteristic, operation, batch và lot origin |
| Bút toán chi phí không khớp số hàng lỗi | QM defect count không phải số lượng scrap; cost posting chưa/không phát sinh | Đối chiếu movement, confirmation, order cost và accounting document |

**Cách truy nguyên:** bắt đầu từ sự kiện nguồn được người dùng báo (GR hoặc production order), đi tới lot theo reference, xác minh characteristic và UD, sau đó tra stock posting và chứng từ cuối. Không bỏ qua dấu vết reversal, partial receipt, batch split hoặc thay đổi đơn vị.

## 10. Ma trận kiểm thử tích hợp

| Test | Đầu vào hoặc sự kiện | Kết quả mong đợi |
|---|---|---|
| **T01 – GR có QM** | RM-100, VN01, inspection type phù hợp active, GR 500 EA | Có lot origin 01 nếu cấu hình luồng này; lot tham chiếu đúng GR |
| **T02 – GR không yêu cầu QM** | Material–plant không có inspection type áp dụng | Không tự báo lỗi chỉ vì không có lot; xác minh thiết kế |
| **T03 – Nhận từng phần** | PO 500 EA, hai lần GR 200 và 300 EA | Truy vết đủ các GR và lot liên quan theo quy tắc tạo lot thực tế |
| **T04 – Thiếu inspection plan** | Lot phát sinh nhưng không chọn được plan | Phát hiện thiếu characteristic/specification và chặn hoặc xử lý theo luồng được duyệt |
| **T05 – Kết quả không đạt** | 20 mẫu, 2 không đạt, c = 0 | Đánh giá mẫu không đạt, có quyết định/hành động phù hợp thẩm quyền |
| **T06 – Stock posting reject** | 500 EA ở quality inspection, quyết định chuyển blocked toàn bộ | Có posting chứng minh -500 EA quality, +500 EA blocked, không mất 500 EA |
| **T07 – Kiểm tra trong sản xuất** | PP-200 có inspection origin 03/operation được cấu hình | Lot gắn đúng order/operation, kết quả theo đúng characteristic/point |
| **T08 – GR sản xuất** | PP-200 GR 300 EA FG-200, type 04 có hiệu lực | Lot origin 04 gắn đúng GR/order, khác lot 03 kiểm tra công đoạn của cùng production order |
| **T09 – UD chưa chuyển kho** | Lot có UD nhưng chưa có stock posting cần thiết | Phát hiện lượng còn ở quality inspection, không báo đã chuyển thành công |
| **T10 – GR reversal** | Đảo một lần nhận đã tạo lot | Kiểm tra lot status, chứng từ gốc/đảo và lượng tồn sau xử lý |
| **T11 – Nhầm batch** | Hai receipt cùng material nhưng batch khác | Không gộp lot/stock khi chưa có quy tắc; báo mismatch tham chiếu |
| **T12 – FI/CO reconciliation** | Lot REJECT nhưng không tìm thấy chứng từ scrap hoặc giá trị mất | Không tự suy ra tổn thất kế toán từ UD; tra đúng material/accounting documents |

## 11. Bài thực hành và tự đối chiếu

### Đề bài

**Câu 1.** Kho ghi GR 500 EA vật tư RM-100 tại VN01, hệ thống sinh inspection lot origin 01. Trong mẫu không phá hủy 20 EA có 2 EA không đạt và quy tắc chấp nhận là c = 0. Dữ liệu nào chứng minh lot này liên hệ đúng GR, và có đủ căn cứ chấp nhận mẫu hay không?

**Câu 2.** Lot đã có UD REJECT, nhân viên kho nói “500 EA đã trả về nhà cung cấp”. Chỉ nhìn UD có đủ chứng minh không? Cần chứng từ nào?

**Câu 3.** Production order có inspection lot 03 và đã ghi đầy đủ kết quả kiểm tra công đoạn, nhưng khi GR thành phẩm lại có lot 04 đang mở. Có mâu thuẫn không?

**Câu 4.** Trong tình huống A, sau khi chuyển 500 EA từ quality inspection sang blocked stock, tổng tồn theo giả định không có movement khác thay đổi ra sao?

**Câu 5.** Một lot có đặc tính đo đường kính 10,14 mm, giới hạn 9,90–10,10 mm. Có thể dùng ngay con số này để kết luận 500 EA phải scrap và phát sinh bút toán chi phí không?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Cần inspection lot number, origin, material/plant/batch, tham chiếu material document number + year + item và PO item khi có. Mẫu **không đạt** theo quy tắc c = 0 vì có 2 đơn vị không đạt; UD do người có thẩm quyền thực hiện.
2. **Không.** Cần material document cho stock posting/return delivery đúng quantity, chứng từ vận chuyển nếu quy trình yêu cầu và tham chiếu PO/supplier. UD REJECT có thể mới dừng ở quyết định hoặc chuyển blocked stock.
3. **Không nhất thiết.** Lot 03 phục vụ kiểm tra trong sản xuất, lot 04 phục vụ kiểm tra GR từ sản xuất. Chúng là hai đối tượng khác nguồn khởi tạo; cần đối chiếu đúng production order và material document.
4. Tổng tồn không đổi **500 EA** trong phạm vi ví dụ; quality inspection stock giảm 500 EA và blocked stock tăng 500 EA, nếu posting đã thành công.
5. **Không.** Giá trị vượt upper limit theo tiêu chí đã cho, nhưng đánh giá cả lot, quyết định scrap và chứng từ kế toán phụ thuộc sampling rule, các kết quả khác, UD, chuyển động thực tế và cấu hình tài chính/CO.

</details>

## 12. Checklist kiểm chứng trước khi đóng vấn đề QM

- [ ] Xác nhận đúng **inspection lot origin/type** và nguồn sự kiện (GR mua, operation sản xuất hoặc GR sản xuất).
- [ ] Kiểm tra material, plant, batch, unit, quantity và ngày tham chiếu; không nối bản ghi chỉ bằng tên vật tư.
- [ ] Truy được **PO + item / material document + year + item / production order + operation** tùy loại lot.
- [ ] Kiểm tra inspection plan/routing, characteristic, specification, sampling và inspection point phù hợp.
- [ ] Phân biệt result, defect, notification, UD và stock posting; không gộp chúng thành một trạng thái “đạt”.
- [ ] Đối soát các trạng thái và số lượng stock trước/sau với **material documents**, kể cả partial posting và reversal.
- [ ] Xác định bước nào có thể làm thay đổi FI/CO qua chứng từ thực tế; không tự suy ra bút toán từ kết quả kiểm.
- [ ] Lưu trace gồm lot number, nguồn tham chiếu, ngày giờ, người thao tác, UD, chứng từ kho và ngoại lệ cần xử lý.

Một quy trình QM được kiểm chứng đầy đủ khi có thể trả lời **hàng nào, đến từ sự kiện nào, đã kiểm tra những gì, ai quyết định, số lượng chuyển đi đâu và chứng từ nào chứng minh điều đó**. Chuỗi kiểm chứng này giúp SAP Functional phát hiện sai lệch giữa mua hàng, sản xuất, chất lượng, tồn kho và kế toán ngay tại đối tượng nguồn thay vì chỉ so sánh các số tổng cuối kỳ.
