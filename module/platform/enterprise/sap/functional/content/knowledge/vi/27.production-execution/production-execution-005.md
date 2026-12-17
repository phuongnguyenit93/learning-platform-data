# Confirmation về sản lượng, thời gian, scrap và hoạt động

## 1. Vai trò của confirmation trong thực hiện sản xuất

Trong SAP Production Planning (PP), một production order có thể được **phát hành (REL)**, vật tư đã được **cấp phát (goods issue, GI)** và công nhân đã thao tác ngoài xưởng, nhưng hệ thống vẫn chưa biết chính xác **đã sản xuất bao nhiêu, tốn bao nhiêu thời gian, có bao nhiêu scrap và hoạt động thực tế nào đã hoàn tất**. Bước **confirmation** (xác nhận thực hiện sản xuất) giúp ghi lại kết quả công đoạn hoặc của lệnh sản xuất, tạo dữ liệu cho theo dõi tiến độ, công suất, chi phí và các chuyển động hàng hóa liên quan khi được cấu hình.

Bài thuộc chương **Thực hiện sản xuất**, phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **phân biệt confirmation với goods movements và cost postings**, kiểm tra tính đúng đắn của yield/scrap/rework, thời gian, hoạt động, và xử lý dữ liệu từ MES đến ERP trễ hoặc gửi lặp.

Sau bài học, người học có thể:

1. Phân biệt **operation confirmation** với **order-level confirmation**, xác nhận từng phần với xác nhận cuối, cùng trạng thái order/operation.
2. Ghi và đối chiếu **yield, scrap, rework, thời gian chuẩn bị/gia công/nhân công, hoạt động thực tế** đúng đối tượng và đơn vị tính.
3. Xác định rõ khi nào confirmation kích hoạt **backflush GI**, **automatic GR**, tính hoạt động và **CO actual costs**, khi nào chỉ cập nhật tiến độ.
4. Giải thích được luồng **MES → SAP ERP** với các mốc thời gian khác nhau, chống xử lý lặp và truy document reference.
5. Tính lại sản lượng, tiêu hao và chi phí của ca **nha-may / NM-06**, đặc biệt MO-06 và confirmation **CF-16**, mà không nhân đôi số lượng làm lại hoặc cấp phát vật tư.

> **Ngữ cảnh thực hành:** Dữ liệu của ca **nha-may**, mã hồ sơ **NM-06**, dùng nhà máy **NM01**, tháng **06/2026**, múi giờ Việt Nam. Những nhánh lắp ráp, sản xuất theo đơn bán, phối trộn, lịch hữu hạn và bảo trì được xét **độc lập**; ở bài này chỉ khai thác nhánh **lắp ráp MO-06** và những đối chứng thực sự liên quan đến confirmation. Không cộng số lượng hay chi phí từ các nhánh khác vào MO-06. Các mã, chi phí, giá và phương pháp WIP là dữ liệu giả lập phục vụ học tập.

## 2. Confirmation không đồng nghĩa GI, GR hay hoàn tất lệnh

### 2.1. Các sự kiện liên quan nhưng khác nhau

| Sự kiện | Câu hỏi nghiệp vụ nó trả lời | Bằng chứng chính | Điều chưa được khẳng định chỉ từ sự kiện đó |
|---|---|---|---|
| **Release production order** | Lệnh đã được cho phép thực hiện chưa? | Order status, release history | Chưa chứng minh đã cấp vật tư, đã chạy máy hay đã có thành phẩm |
| **Goods issue (GI)** | Đã ghi tiêu hao vật tư nào, lượng bao nhiêu? | Material document, movement type, batch, reservation/reference | Không tự chứng minh đã xác nhận sản lượng tốt |
| **Operation confirmation** | Một công đoạn làm được gì, bao nhiêu và tốn hoạt động nào? | Confirmation number/counter, operation, yield/scrap/rework, actual activities, dates | Không mặc nhiên tạo GR hoặc tất cả goods movements |
| **Order confirmation** | Đã báo cáo kết quả ở mức lệnh theo quy trình được triển khai? | Order confirmation reference, quantity/activity data | Không thay thế đối chiếu từng công đoạn khi cần trace |
| **Goods receipt (GR)** | Bao nhiêu thành phẩm thực sự được nhập vào stock, loại stock nào? | Material document, movement, stock type, warehouse location | Không tự chứng minh tất cả công đoạn đã confirmation đúng |
| **Technical completion (TECO)** | Lệnh được kết thúc về mặt xử lý kỹ thuật theo quy trình? | Order status/time | Không tự bảo đảm variance, WIP hoặc settlement đã hoàn tất |
| **Settlement / period close** | Chi phí kết chuyển đến đối tượng nhận nào? | CO/FI postings, settlement result | Không phải bước ghi sản lượng/công đoạn mới |

Theo cấu hình, confirmation có thể kích hoạt tự động một số goods movements, vì thế **hai sự kiện có thể xảy ra trong cùng một thao tác**, nhưng vẫn phải truy ra **hai lớp chứng từ và trạng thái riêng**. Một màn hình thông báo “confirmation saved” không đủ chứng minh vật tư đã xuất hoặc thành phẩm đã nhập.

### 2.2. Mức chi tiết của confirmation

**Operation confirmation** ghi theo công đoạn/operation, thường gồm operation number, work center, yield, scrap, rework, thời gian và actual activity quantities. **Order-level confirmation** xử lý ở cấp lệnh, tùy loại sản xuất và cơ chế đã cấu hình. Với nhiều operation:

- Yield xác nhận **ở hai công đoạn kế tiếp** có thể cùng đi qua **một nhóm sản phẩm**. Không cộng tất cả yield công đoạn để ra thành phẩm.
- Rework confirmation có thể ghi **lượng sản phẩm được xử lý lại**; không được tự cộng vào planned order quantity hoặc thành phẩm mới.
- Scrap có thể xuất hiện ở nhiều điểm; cần theo **identity/lifecycle của từng đơn vị** để tránh ghi một sản phẩm loại hai lần.
- Final confirmation của một operation có thể đóng open work của operation đó, nhưng phải xem các bước khác và điều kiện **GR/quality** trước khi coi lệnh đã hoàn tất.

### 2.3. Trạng thái và lần xác nhận

Trong các hệ thống SAP PP thường gặp trạng thái như **PCNF (partially confirmed)** và **CNF (confirmed)**. Ý nghĩa cụ thể ở cấp order/operation phụ thuộc cấu hình và tổng thể confirmations; cũng có các trạng thái độc lập như **REL, PDLV/DLV, TECO**. Không suy **CNF = GR đã xong** hoặc **DLV = mọi hoạt động/time đã đúng**.

Mỗi confirmation có thể có **confirmation number** và **counter** hoặc định danh tương đương. Khi xử lý lỗi hoặc hủy, phải liên kết tới **confirmation gốc**; không nhập một lần mới tương tự để “đè” lần cũ. Ở SAP GUI có thể gặp **CO11N/CO14/CO13** cho xác nhận công đoạn, xem và hủy xác nhận, **CO15** cho xác nhận mức lệnh; hệ thống PP-PI hoặc Fiori có màn hình/chức năng khác. Tên giao dịch chỉ là gợi ý tìm kiếm, không thay quy trình được triển khai.

## 3. Những trường dữ liệu cần xác nhận

### 3.1. Sản lượng: yield, scrap, rework và open quantity

| Trường | Cách hiểu trong bài | Kiểm soát |
|---|---|---|
| **Planned order quantity** | Tổng lượng lệnh phải sản xuất theo kế hoạch | Không tự tăng khi một phần phải làm lại |
| **Processed quantity / operation output** | Lượng thực đi qua operation hoặc đã thao tác | Có thể khác final good quantity và khác lượng GR |
| **Yield / good quantity** | Lượng đạt tại công đoạn được xác nhận | Xác định đạt **tạm thời ở bước nào** hay đã đạt kiểm tra cuối |
| **Scrap quantity** | Lượng không đạt, phải loại theo trạng thái và nghiệp vụ | Truy sự kiện loại và không tính lại cùng đơn vị |
| **Rework quantity** | Lượng cần hoặc đã xử lý lại theo bước cụ thể | Không coi là lượng thành phẩm được tạo mới |
| **Open work / remaining quantity** | Lượng còn cần hoàn thành/confirmation theo operation/order | Không đánh đồng với open goods receipt hoặc WIP kế toán |

Một phép kiểm soát **dòng sản phẩm** ở cuối quá trình, khi không có lượng còn dở dang hoặc các luồng vật lý khác:

\[
\text{Lượng đầu vào của dòng thành phẩm}=
\text{Lượng tốt cuối cùng}+\text{Lượng loại cuối cùng}.
\]

Ở **một mốc trung gian**, có thể cần thêm **lượng đang rework, lượng chưa kết luận chất lượng, lượng dở dang**. Cần ghi đúng ngày cắt dữ liệu và trạng thái; không lấy một công thức cuối kỳ áp cho mọi công đoạn.

### 3.2. Đơn vị và dấu của số lượng

Một order có thể dùng base UoM và production UoM khác; operation có thể lưu **sản lượng EA**, thời gian **MIN/H**, hoặc hoạt động theo **đơn vị hoạt động CO** riêng. Khi tích hợp MES, kiểm tra conversion factor, decimal precision, rounding và định danh đối tượng. Số âm, correction/reversal và scrap reversal phải đọc đúng dấu theo loại chứng từ; tránh tự lấy trị tuyệt đối rồi cộng lặp.

### 3.3. Dữ liệu quản trị cần có trên một dòng xác nhận

~~~text
System / plant / order number / operation or phase
Material / production version / quantity & UoM
Confirmation ID + counter (hoặc external unique event ID)
Event timestamp (thời gian sản xuất thực tế) + timezone
Posting date / execution date / entry timestamp
Yield / scrap / rework, kèm lý do và bước chất lượng nếu cần
Actual setup / machine / labor activities, unit, work center/activity type
Final/partial indicator, status trước và sau
Related GI/GR/CO references, error messages, interface correlation ID
User/MES source, approval, cancellation/reversal reference nếu phát sinh
~~~

Không phải mọi trường luôn có trên cùng một màn hình; bằng chứng có thể ghép từ **confirmation, order detail, material documents, activity postings và message log**. Điều kiện là đủ thông tin để truy cùng **một lần thực hiện**, không phải số tổng không biết phát sinh từ đâu.

## 4. Điều kiện nền và cấu hình ảnh hưởng confirmation

| Cấu hình/dữ liệu | Vai trò với confirmation | Rủi ro nếu không kiểm tra |
|---|---|---|
| **Production order type / control parameters** | Cách thực thi, xác nhận operation/order, backflush và automatic GR | Sai đối tượng xác nhận, goods movements ngoài dự kiến |
| **BOM, production version, component reservation** | Xác định component và định mức cho order | MES gửi nhầm phiên bản, GI thừa/thiếu vật tư |
| **Routing, work center, control key** | Công đoạn nào được xác nhận, hoạt động/time và tự động xử lý | Sai operation, không ghi được hoạt động hoặc tính chi phí sai |
| **Standard values và formulas** | Chuyển thời gian/sản lượng thành planned/actual activities theo thiết kế | Nhầm thời gian trên đồng hồ với lượng activity phải phân bổ |
| **Activity type / cost center / rate** | Quy đổi lượng hoạt động sang chi phí CO khi cấu hình cho phép | Chi phí nhân công/máy thiếu hoặc nhân đôi |
| **Confirmation parameters, tolerance** | Cho phép partial/final, xử lý under-/overdelivery, scrap và error | Xác nhận lặp hoặc chấp nhận lượng sai mà không cảnh báo |
| **Backflush GI / automatic GR indicator** | Quyết định confirmation có kích hoạt movement hay không | Post GI/GR lần hai khi đã ghi thủ công |
| **QM inspection / quality status** | Quyết định hàng đạt, chờ tái kiểm và stock được phép nhập/xuất | Nhập 6 hàng chờ rework thành hàng tốt khi chưa kiểm |
| **MES integration mapping / event ID** | Ghép production event với order/operation/confirmation | Nhận nhầm ngày, mất sự kiện hoặc post lặp |
| **Posting period, account determination và CO objects** | Quyết định chứng từ/chi phí được ghi đúng kỳ và nơi nhận | Chi phí đúng lượng nhưng sai period hoặc G/L |

Thay đổi BOM/routing/master từ một ngày mới **không tự đảm bảo** các production orders đã phát hành trước đó phải dùng phiên bản mới. Bài thực hành có đúng tình huống **MO-06 giữ BOM B1**, còn **MO-07 dùng BOM B2**; không đọc material master hiện tại rồi thay ngầm components của MO-06.

## 5. Quy trình xác nhận chuẩn và kiểm chứng sau ghi

### 5.1. Các bước theo góc nhìn SAP Functional

1. **Xác minh order:** plant, material, order quantity, status, operations/phase, BOM được chốt, reservation, stock và work center.
2. **Lấy dữ liệu thực tế:** số tốt, số loại, rework, thời gian bắt đầu/kết thúc, thời gian chuẩn bị, giờ máy, giờ nhân công, lý do bất thường và người xác nhận.
3. **Chọn đúng loại/mức xác nhận:** operation hay order, partial hay final; dùng unique event ID khi từ MES và tránh nhập lại event đã xử lý.
4. **Mô phỏng/đối chiếu số lượng:** xem tổng đã xác nhận trước đó, remaining quantity, hàng chờ QC, sự kiện scrap và rework; xác định liệu confirmation có kéo theo GI/GR.
5. **Gửi/ghi confirmation:** thu confirmation number/counter, time posted, message class/number hoặc response status; với interface bất đồng bộ kiểm tra processing/acknowledgment ở server.
6. **Đọc lại từ SAP:** kiểm tra status order/operation, confirmation item, related material documents, stock/inspection status, activity quantities và CO actual cost.
7. **Tái cân bằng:** yield/scrap/rework theo dòng vật lý; net GI và net GR; actual vs expected activity; cost sender/receiver và order balance trong phạm vi.
8. **Lưu evidence:** order/operation, event source, confirmation ID, goods movement references, log khi lỗi, ngày và người kiểm; nếu lệch, tạo defect và không tự sửa số để ra PASS.

### 5.2. Sơ đồ từ xưởng đến sổ chi phí

~~~mermaid
flowchart TD
    A[MO-06 và operation / BOM B1] --> B[Thực tế xưởng: yield, scrap, rework, time]
    B --> C{MES hoặc người dùng gửi confirmation}
    C --> D[Kiểm tra ID, quantity, thời điểm và status]
    D --> E[Confirmation được lưu / processing result]
    E --> F[Order-operation status, PCNF/CNF]
    E --> G{Có backflush / automatic GR?}
    G -->|Có| H[Material documents, lỗi movement nếu có]
    G -->|Không| I[GI/GR được post trong bước riêng]
    E --> J[Actual activity / CO costs nếu được cấu hình]
    H --> K[Đối soát PP–MM–QM–CO/FI]
    I --> K
    J --> K
    F --> K
    K --> L{Quantity + values + references đúng?}
    L -->|Có| M[Evidence, review và hoàn tất bước]
    L -->|Không| N[Truy root cause / correction có kiểm soát]
~~~

**Điểm chặn:** Nếu confirmation đã lưu nhưng movement phát sinh lỗi, cần kiểm tra **confirmation document và error goods movements** riêng. Ở những môi trường SAP PP truyền thống có thể dùng danh sách hậu xử lý hàng hóa như **COGI**; không mặc định mọi lỗi đều giải quyết bằng cách ghi confirmation lần nữa.

## 6. Thời gian và hoạt động: đừng suy giờ từ số tiền

### 6.1. Ba mốc thời gian khác nhau

| Dữ liệu | Ý nghĩa | Cần kiểm chứng |
|---|---|---|
| **Actual execution time** | Thời điểm sự kiện thực sự diễn ra tại máy/công đoạn | MES timestamp, timezone, ca làm, operation |
| **Entry/arrival time** | Thời điểm người dùng nhập hoặc ERP nhận được message | Audit/interface log và user/event source |
| **Posting date / accounting period** | Kỳ mà các postings liên quan được ghi vào sổ khi áp dụng | Fiscal period, FI/CO documents, late confirmation policy |

Sự kiện xảy ra **trước** khi được ERP nhận không nhất thiết bị sai nghiệp vụ. Cần phân biệt trễ truyền dữ liệu với **xác nhận diễn ra ở ngày khác** hoặc **ghi sổ sai kỳ**. Nếu confirmation được gửi lại do timeout, ERP có thể đã xử lý lần đầu; dựa vào arrival time khác nhau để tạo hai confirmation là **sai**.

Trong ca **NM-06**, sự kiện làm lại **CF-16** được **MES ghi lúc 14:00 ngày 16/06/2026**, **ERP nhận lúc 14:20** và có một bản **gửi lặp lúc 14:25** (giờ Việt Nam). Đây là **một hoạt động làm lại**, không phải ba lần sản xuất. Ghi đủ cả ba timestamp trong log; chỉ **một lần** được tính vào actual confirmation/CO.

### 6.2. Thời gian thực hiện và activity quantity

Một operation có thể có các đại lượng khác nhau:

- **Setup time:** thời gian chuẩn bị, làm sạch hoặc đổi dụng cụ theo quy tắc công đoạn.
- **Machine/processing time:** thời gian máy chạy sản xuất; có thể tính từ runtime, counter hoặc công thức theo sản lượng.
- **Labor time:** lượng thời gian nhân công thực sử dụng, có thể nhiều người làm song song.
- **Queue/wait/downtime:** thời gian chờ, kiểm nghiệm hoặc máy dừng, không mặc định là thời gian activity được tính chi phí.
- **Actual start/end:** mốc bắt đầu và kết thúc thực tế; có thể dùng để đo tiến độ nhưng không đủ để suy mọi loại activity.

Nếu hệ thống tính theo work center và activity type, phép tính kiểm tra **khái quát**:

\[
\text{Actual activity cost}
= \sum_i \bigl(\text{Actual activity quantity}_i
\times \text{Rate}_i\bigr).
\]

Thí dụ, giờ máy và giờ lao động có thể được ghi bằng **hai activity types khác nhau**, mỗi loại có rate riêng. Cần biết **activity type, cost center, actual hours, version/rate, currency và kỳ**. Không mặc nhiên lấy **elapsed wall-clock duration** nhân mức lương giờ khi có thời gian chờ hoặc nhiều người cùng làm.

**Trong dữ liệu MO-06, không có số giờ thực tế hoặc đơn giá activity type được cung cấp.** Có thể xác nhận **chi phí nhân công ban đầu 1.000.000 đồng** và **chi phí nhân công làm lại 120.000 đồng**, nhưng **không thể suy ra số giờ nhân công từ hai số tiền này**. Không mượn định mức giờ hoặc đơn giá từ nhánh bảo trì/lập lịch độc lập của ca nha-may.

### 6.3. Khi nào thời gian tạo chi phí CO?

Tùy cấu hình, confirmation có thể cung cấp **actual activity quantities** để thực hiện **internal activity allocation** hoặc cost posting tương ứng. Một số chi phí được ghi từ nguồn khác (manual journal, payroll, overhead calculation); confirmation không được đồng nhất với mọi FI line. Đối chiếu nên tách:

| Nội dung | Chứng từ/bằng chứng |
|---|---|
| Giờ/setup/machine/labor thực đã báo | Confirmation, operation/work center |
| Activity type, rate và cost center gửi | Master/config, actual rate theo period |
| Số chi phí được phân bổ vào production order | CO/Universal Journal line, activity allocation references |
| Chi phí nhân công/overhead đã ghi ở nguồn khác | FI/CO documents và account assignment |
| Tổng actual order costs | Order cost report theo period, cost component/cost element, không cộng trùng |

Nếu confirmation được gửi hai lần, không được tự động ghi hai lần **actual activity amount**, kể cả hai message có nội dung trùng hoàn toàn. Nếu hệ thống đã nhận và post trùng, cần xác định **confirmation/cost document gốc và bản trùng** để hủy/đảo có tham chiếu đúng chức năng.

## 7. Tình huống thực hành nha-may: MO-06, từ thao tác đến sản lượng cuối

### 7.1. Dữ kiện và giới hạn nhánh

Nhà máy **NM01**, tháng **06/2026**, sản xuất **100 bộ V6** bằng lệnh **MO-06**, phát hành ngày **14/06/2026**. BOM **B1** có hiệu lực đến hết **14/06**, một bộ dùng **1 thân và 2 vòng G1**. Thay đổi **B2** từ **15/06** dùng **2 vòng G2** cho các lệnh mới; **MO-06 vẫn giữ B1** theo phê duyệt **EC-06 ký ngày 13/06**.

Lệnh đối chứng **MO-07** phát hành **15/06** cho **10 bộ mới** theo B2, cần **10 thân và 20 vòng G2**. MO-07 dùng **để thử phiên bản trên bản sao**, **không cấp phát từ kho của MO-06**. Không lấy bất kỳ lượng G2 hoặc xác nhận nào của MO-07 cộng vào MO-06.

Với MO-06, tồn vật tư ban đầu là **105 thân** và **220 vòng G1**; giá thân **50.000 đồng**, vòng G1 **5.000 đồng**. Không có giao dịch vật tư nào khác ngoài những giao dịch của nhánh được nêu. Các mốc thực hiện:

| Ngày | Nghiệp vụ trên MO-06 | Điều cần xác nhận |
|---|---|---|
| **14/06** | Cấp **100 thân**, **200 vòng G1 lô G-14**; chi phí nhân công **1.000.000 đồng** và chi phí chung **500.000 đồng** | GI độc lập, đúng reservation/batch; actual costs được ghi một lần |
| **15/06** | **90 bộ đạt**, **6 bộ chờ làm lại**, **4 bộ loại**; **100 bộ** đã qua công đoạn lắp ráp | Kết quả operation theo ba nhóm; 6 bộ chưa thể tính là FG |
| **16/06** | Cấp thêm **6 vòng G1 lô G-16** để thay 6 vòng cũ; nhân công làm lại **120.000 đồng** | CF-16 chỉ một lần rework 6 bộ; không GI lại 6 vòng khi nhận message |
| **17/06** | Tái kiểm **5 bộ đạt, 1 bộ loại**; nhập kho **toàn bộ 95 bộ tốt**; xuất **30 bộ** từ nhóm đạt lần đầu theo **PX-06** | Final good 95, final scrap 5; net GR 95, net issue 30, FG stock 65 |

### 7.2. Dòng sản lượng không đếm lặp

**Mốc 15/06**, 100 bộ qua lắp ráp nhưng chưa kết thúc phân loại:

\[
100 = 90\text{ đạt} + 6\text{ chờ làm lại} + 4\text{ loại}.
\]

**Mốc 17/06**, sáu bộ chờ làm lại được tái kiểm:

\[
6 = 5\text{ đạt sau làm lại}+1\text{ loại sau làm lại}.
\]

Kết quả cuối của **một** lệnh 100 bộ:

\[
\text{Good cuối}=90+5=95,\qquad
\text{Scrap cuối}=4+1=5,\qquad
95+5=100.
\]

| Chỉ tiêu | 15/06 | 17/06 kết thúc nhánh |
|---|---:|---:|
| Đã đi qua lắp ráp (không cộng thêm ở tái kiểm) | **100** | **100** |
| Bộ đạt lắp ráp ban đầu | 90 | 90 |
| Bộ chờ làm lại | **6** | **0** |
| Bộ đạt sau làm lại | 0 | **5** |
| **Tổng bộ tốt cuối** | Chưa chốt đủ | **95** |
| Bộ loại ban đầu | 4 | 4 |
| Bộ loại sau làm lại | 0 | 1 |
| **Scrap đã xác nhận tính đến mốc** | **4** | **5** |
| Lượng chưa kết luận/do rework | 6 | 0 |

Đến **15/06**, **90 bộ đạt đã hoàn tất công đoạn nhưng còn chờ nhập kho**, trong khi **6 bộ vẫn dở dang** theo giả định bài tập. **Không coi 90 bộ đã trở thành stock thành phẩm được post GR** trước khi có chứng từ nhập kho. Đến **17/06**, **95 bộ tốt mới được nhập kho** theo mốc dữ liệu cung cấp.

**Cạm bẫy thường gặp:**

~~~text
SAI: Finished output = 90 yield ban đầu + 6 rework + 5 yield tái kiểm = 101
ĐÚNG: 6 rework là số bộ trong 100 bộ ban đầu đang xử lý lại.
      Final good = 90 + 5 = 95; final scrap = 4 + 1 = 5.

SAI: Scrap cuối = 4 + 6 + 1 = 11
ĐÚNG: 6 là nhóm chờ rework, không phải scrap.
      Final scrap = 5.
~~~

Ở cấp **operation confirmation**, giá trị yield/scrap/rework có thể được biểu diễn bằng trường riêng tùy thiết kế. Bộ kiểm soát cần dựa vào **lịch sử từng bộ/nhóm** và kết quả quality/rework, không máy móc SUM tất cả yield của mọi operation thành lệnh.

### 7.3. Confirmation CF-16 và ba timestamp

Theo dữ kiện của ca **nha-may**:

| Dấu vết | Thời gian (giờ Việt Nam, 16/06/2026) | Kết luận |
|---|---|---|
| MES ghi **CF-16** cho MO-06 | **14:00** | Thời điểm sự kiện làm lại thực tế được ghi ở nguồn |
| ERP nhận confirmation | **14:20** | Trễ truyền **20 phút** so với event |
| MES gửi lại cùng CF-16 | **14:25** | Trùng sự kiện; phải ngăn post confirmation/chi phí/GI lần hai |

**Lượng và chi phí hợp lệ gắn CF-16:** **6 bộ được làm lại**, **6 vòng G1 thay thế** và **120.000 đồng nhân công làm lại**, ghi **một lần**. Vì **phiếu cấp 6 vòng G1 đã được ghi riêng**, việc nhận CF-16 **không phải lý do để tạo GI thêm 6 vòng**.

Nếu thấy ERP có **hai confirmation** cùng event CF-16, có hai dòng rework labor **120.000 đồng** hoặc hai GI **6 vòng**, phải coi là dấu hiệu **duplicate cần điều tra**, không coi đó là hai sự kiện chỉ vì khác giờ arrival.

### 7.4. Số lượng chờ GR, chất lượng và thành phẩm có sẵn

Kết thúc:

- **95 bộ tốt** được ghi **GR 95**, gồm **90 đạt ban đầu** và **5 đạt sau làm lại**.
- **5 bộ loại** không được cộng vào thành phẩm tốt hoặc stock khả dụng.
- **30 bộ** được xuất theo **PX-06** từ **nhóm đạt lần đầu**, không lấy từ 5 bộ mới đạt sau làm lại.
- Tồn thành phẩm cuối nhánh: **95 − 30 = 65 bộ**; lượng dở dang bằng **0**.

Nếu cần truy lô/nhóm để xử lý chất lượng, ca thực hành dùng **TP-14 cho 90 bộ đạt lần đầu** và **TP-16 cho 5 bộ đạt sau làm lại**. Sau PX-06, trong kho còn **60 bộ TP-14 + 5 bộ TP-16 = 65 bộ**. Nếu chỉ lô **G-16** bị nghi ngờ, phạm vi ban đầu là **5 bộ TP-16 còn trong kho** cùng hồ sơ **1 bộ đã loại** sau rework; không tự đưa **30 bộ đã xuất từ TP-14** vào phạm vi chỉ vì chúng cùng MO-06.

Những chi tiết truy lô hỗ trợ kiểm chứng **confirmation và nguồn gốc sản lượng**; chúng không phải lệnh phải triển khai nhánh thu hồi độc lập ở bài này.

## 8. Đối chiếu vật tư tiêu hao, tồn kho và chi phí của MO-06

### 8.1. Đối chiếu GI và tồn vật tư cuối

| Vật tư | Tồn ban đầu | GI 14/06 | GI thêm 16/06 | GI thuần | Tồn cuối |
|---|---:|---:|---:|---:|---:|
| **Thân** | 105 | 100 | 0 | **100** | **5** |
| **Vòng G1** | 220 | 200 lô G-14 | 6 lô G-16 | **206** | **14** |

Với vòng G1, phép cân bằng giữa tiêu hao thuần và thành phần của sản phẩm/loại bỏ:

\[
206=190\text{ trên 95 bộ tốt}
+10\text{ trên 5 bộ phế}
+6\text{ vòng tháo bỏ khi làm lại}.
\]

- **190 vòng trên sản phẩm tốt:** 95 bộ × 2 vòng/bộ.
- **10 vòng trên hàng phế:** 5 bộ × 2 vòng/bộ.
- **6 vòng tháo bỏ:** thay một vòng ở mỗi bộ trong 6 bộ làm lại; phần này **không đồng nghĩa có thêm 6 sản phẩm**.
- Vật tư mới đã xuất theo **phiếu riêng**: 6 vòng G-16; khi đối chiếu CF-16 phải lấy đúng material document **đã có**, không tự ghi movement bổ sung.

Đối chiếu với kho vật tư: **105 − 100 = 5 thân**, **220 − (200 + 6) = 14 vòng G1**. Nếu thấy 8 vòng G1 còn lại, đó có thể là dấu hiệu đã bị **GI lặp 6 vòng** (trong giả định không có movement khác); phải truy chứng từ trước khi điều chỉnh tồn.

### 8.2. Đối chiếu chi phí từ nguồn

| Thành phần chi phí của MO-06 | Tính hoặc số đã cho | Giá trị (đồng) |
|---|---|---:|
| **100 thân** | 100 × 50.000 | **5.000.000** |
| **206 vòng G1** | 206 × 5.000 | **1.030.000** |
| **Nhân công ban đầu** | Giá trị nguồn 14/06 | **1.000.000** |
| **Chi phí chung ban đầu** | Giá trị nguồn 14/06 | **500.000** |
| **Nhân công làm lại** | Giá trị CF-16 hợp lệ 16/06 | **120.000** |
| **Tổng actual cost** | Cộng đúng một lần các nguồn | **7.650.000** |

~~~text
Total actual cost
  = 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000
  = 7.650.000 đồng

Standard GR value (95 bộ × 75.000 đồng/bộ)
  = 7.125.000 đồng

Chênh lệch bất lợi trước settlement
  = 7.650.000 - 7.125.000
  = 525.000 đồng
~~~

Chi phí **120.000 đồng làm lại** chỉ ghi **một lần**. Nếu nhận lại CF-16 lúc 14:25 làm cộng thêm 120.000, actual cost sẽ tăng sai thành **7.770.000 đồng** *nếu không có gì khác thay đổi*. Nếu đồng thời GI thừa 6 vòng, chi phí còn bị cộng thêm **30.000 đồng**; người kiểm tra phải truy **hai loại nguồn lặp riêng**, không chỉ thấy total sai 150.000 rồi tạo một bút toán bù tổng.

Khi sử dụng dữ liệu practice, **chi phí chung 500.000 đồng và nhân công ban đầu 1.000.000 đồng là khoản đã phát sinh**, không được tự tính thêm lần nữa từ giờ công thiếu dữ liệu. Các bút toán/CO records trong SAP thực tế phải được truy theo **cost element, account assignment, order ID và kỳ**; công thức số học không thay bằng chứng đã post.

### 8.3. WIP tạm thời, GR, tồn thành phẩm và giá vốn

Ở **15/06**, ca thực hành nêu **6 bộ đang dở dang** được định giá giản lược theo vật tư đã cấp:

\[
\text{WIP tạm thời}=6\times60.000=360.000\text{ đồng}.
\]

Đây là **giả định kiểm thử riêng** của ca, **không phải quy tắc SAP Results Analysis mặc định**. Không cộng **360.000** vào **7.650.000** chi phí lệnh; WIP là **cách phân loại/đánh giá một phần chi phí đang dở**, không phải một lần phát sinh vật tư mới. Đặc biệt, 90 bộ tốt lúc 15/06 **đang chờ GR**, không tự xuất hiện thành 90 bộ tồn kho đã hạch toán.

Sau **17/06**, ca đã kết thúc rework, **WIP = 0**, tổng **95 bộ GR** với giá chuẩn **75.000 đồng/bộ**:

| Diễn giải | Số lượng | Giá trị theo giá chuẩn (đồng) |
|---|---:|---:|
| Tổng thành phẩm đã nhập kho | **95** | **7.125.000** |
| Xuất **PX-06** từ TP-14 | **30** | **2.250.000** |
| Tồn thành phẩm cuối | **65** | **4.875.000** |
| Kiểm tra phân bổ giá trị FG | **30 + 65 = 95** | **2.250.000 + 4.875.000 = 7.125.000** |

**525.000 đồng chênh lệch bất lợi chưa được phân bổ vào COGS** trong giả định. Ở bài thử quyết toán cuối kỳ của ca, chênh lệch **525.000** được chuyển **đủ đến đối tượng nhận variance đã được duyệt**, số dư lệnh về **0**. Đây là bước **sau confirmation/GR**, không phải việc confirmation tự động chuyển toàn bộ chênh lệch sang giá vốn 30 bộ đã xuất.

Không cộng chi phí bảo trì của nhánh độc lập vào MO-06; không cộng WIP 360.000 vào actual cost; không cộng một lần nữa số chi phí đã phân bổ hoặc settle khi đối soát với FI/CO.

## 9. MES gửi trễ hoặc gửi lặp: bảo vệ đúng một sự kiện thực tế

### 9.1. Vấn đề không chỉ là cùng quantity

MES có thể ghi một lần thao tác tại xưởng rồi gửi tới SAP muộn vì lỗi mạng, retry hoặc hàng đợi bất đồng bộ. Nếu người nhận **không phân biệt identity của sự kiện**, hai messages cùng payload có thể bị hiểu thành hai confirmations. Việc cùng order, cùng quantity **chưa đủ chứng minh hai events trùng** vì sản xuất thực tế cũng có thể có nhiều ca xác nhận từng phần giống nhau.

Vì vậy cần một **external event ID ổn định và duy nhất trong phạm vi hệ thống nguồn**, ví dụ mã **CF-16** của ca. Khi thiết kế giao tiếp, thường phải dùng các khóa:

~~~text
Source system = MES [định danh hệ thống thực]
Business event ID = CF-16
Plant = NM01
Production order = MO-06
Operation/phase = [đúng bước làm lại của order]
Event type = rework confirmation
Event time = 16/06/2026 14:00 (giờ Việt Nam)
Reported rework = 6 bộ
Related separate GI reference = [phiếu cấp 6 vòng G1 lô G-16]
Actual rework labor cost reference = [chứng từ 120.000 đồng nếu đã post]
Processing status in ERP = [accepted/posted/duplicate/error]
ERP confirmation ID/counter = [số thực tế khi được tạo]
~~~

Những trường trong ngoặc vuông **không có giá trị số trong practice** và phải được lấy từ hệ thống thử. Không bịa confirmation number, operation number hoặc material document để lấp chỗ trống.

### 9.2. Sơ đồ xử lý idempotency

~~~mermaid
flowchart TD
    A[MES phát event CF-16 lúc 14:00] --> B[ERP nhận lần đầu 14:20]
    B --> C{Source event ID đã xử lý thành công?}
    C -->|Chưa| D[Validate order, operation, status, quantity]
    D --> E[Post confirmation theo thiết kế]
    E --> F[Đọc confirmation, CO và GI references]
    F --> G[Ghi event ID ↔ SAP confirmation + status]
    C -->|Rồi| H[Không post lại, trả về kết quả gốc]
    G --> I[MES retry cùng CF-16 lúc 14:25]
    I --> C
    H --> J[Reconcile: chỉ 1 rework event]
~~~

Đây là **nguyên tắc thiết kế mong muốn**, **không khẳng định SAP chuẩn luôn tự khử trùng lặp mọi message MES**. Cơ chế idempotency có thể thuộc MES, middleware, API adapter hoặc chức năng tích hợp SAP đã được xây dựng. Quan trọng nhất là kiểm tra **server-side commit và unique reference** trước khi quyết định retry.

### 9.3. Trường hợp confirmation đã lưu nhưng GI/CO bị lỗi

Với CF-16, có thể gặp tình huống:

| Dấu hiệu | Cách kết luận | Cách xử lý đúng |
|---|---|---|
| MES nhận timeout, ERP đã có confirmation | Response mất, không phải chắc chắn post thất bại | Tra external event ID và SAP confirmation; **không gửi lại để tạo confirmation thứ hai** |
| ERP đã ghi confirmation, goods movement liên quan lỗi | Confirmation và material posting có trạng thái khác nhau | Tra material movement error/reference, hậu xử lý lỗi đúng bước; **không tái confirmation** |
| ERP ghi confirmation hai lần, mỗi lần 6 bộ rework | Duplicate đã thành nghiệp vụ | Truy hai confirmation/counters, đối chiếu effects và hủy/đảo bản sai theo chức năng chuẩn |
| GI vật tư G-16 đã có phiếu riêng, ERP lại backflush thêm 6 | Double goods issue | Truy từng material doc; điều chỉnh/reversal chứng từ sai đúng thẩm quyền, sửa mapping/backflush rule |
| CO có hai dòng nhân công rework 120.000 | Duplicate activity/cost posting hoặc nguồn được ghi hai lần | Đối chiếu cost elements và accounting references, reverse/correct khoản trùng |
| Rework quantity đúng nhưng 5 bộ được GR trước tái kiểm | Sai mốc chất lượng/GR | Kiểm tra stock type, inspection results, GR reference, quyết định quality phù hợp |
| Message đến sau khi period/order bị khóa | Cần xử lý late posting theo kiểm soát kỳ/trạng thái | Không ép posting date mới hoặc mở kỳ thiếu phê duyệt; lưu exception và chủ quản xử lý |

**Đối soát trạng thái xử lý:** bản tin đã nhận (**received**) khác bản tin đã **validated**, confirmation đã **committed**, goods movements đã **posted** và actual costs đã **recorded**. Nếu một bước chưa xong, kết quả test end-to-end chưa thể PASS.

### 9.4. Bảng kiểm soát “một lần”

| Dấu vết được kiểm sau xử lý | Kỳ vọng cho CF-16 |
|---|---|
| Unique MES event ID | **CF-16**, hai lần arrival nhưng **một sự kiện nguồn** |
| Actual event timestamp | **16/06/2026 14:00** |
| First ERP arrival | **14:20**, sau event **20 phút** |
| Retry arrival | **14:25**, không tạo bản nghiệp vụ thứ hai |
| Rework quantity recorded | **6 bộ**, **một lần** |
| Replacement rings consumed | **6 vòng G1** tổng cộng, từ **phiếu cấp riêng** |
| Rework labor posted | **120.000 đồng**, **một lần** |
| Rework awaiting reinspection | **6 bộ** cho tới mốc **17/06** |
| Outcome after reinspection | **5 đạt + 1 loại**, không tạo thêm order quantity |

Nếu hệ thống cho phép xử lý lặp an toàn ở tầng giao tiếp thì **hai messages có thể được ghi trong technical log** nhưng chỉ **một** được công nhận thành nghiệp vụ. Không xóa log gửi lặp; giữ nó làm evidence kiểm tra khả năng chống duplicate.

## 10. Đối chiếu PP, MM, QM, CO và FI theo cùng một order

### 10.1. Ma trận truy chứng từ

| Câu hỏi | Lớp dữ liệu/bằng chứng cần xem | Expected cho MO-06 |
|---|---|---|
| Lệnh dùng BOM nào? | Order BOM/components snapshot, production version, phê duyệt EC-06 | **B1**, vòng **G1**, không dùng G2 của MO-07 |
| Vật tư đã cấp đủ và đúng batch chưa? | Reservation, GI/material doc, batch G-14/G-16, quantity | **100 thân, 206 vòng G1** |
| Sản lượng công đoạn đã ghi đúng? | Confirmation từng operation/phase, yield/scrap/rework, ngày | 15/06: **90/4/6** theo loại tương ứng; 17/06: tái kiểm **5/1** |
| Có post rework trùng không? | CF-16 source ID, log 14:00/14:20/14:25, confirmation/counter | **Một** rework event 6 bộ |
| Thành phẩm có nhập đúng không? | GR material doc, quantity 95, stock type/QM status | **95 bộ tốt** sau 17/06 |
| Đã xuất đúng nhóm thành phẩm? | Delivery/GI PX-06 và TP-14/TP-16 khi triển khai trace | **30 bộ** từ nhóm đạt lần đầu |
| Tồn vật tư cuối? | MM stock theo material/batch/plant/SLoc | **5 thân; 14 vòng G1** |
| Tồn thành phẩm cuối? | FG stock, receipts/issues, location/stock type | **65 bộ** |
| Cost của rework? | CO/Universal Journal, labor activity/entry, source event | **120.000 đồng một lần** |
| Tổng chi phí order? | Order cost report và từng material/CO posting | **7.650.000 đồng** |
| Chênh lệch với GR tiêu chuẩn? | Actual order costs, FG receipt value, variance | **525.000 đồng bất lợi trước settlement** |

Trong SAP GUI có thể tìm lệnh bằng **CO03**, material documents bằng báo cáo/display goods movements thích hợp và chi phí lệnh qua order cost reports; trên Fiori dùng app được cấp quyền và có khả năng drill. **Transaction name không thay document reference**: muốn chứng minh một dòng expense thuộc MO-06 cần mở **đúng cost object/reference**.

### 10.2. Các phương trình đối soát có thể tái hiện

~~~text
Product flow:
  100 launched = 95 final good + 5 final scrap
  6 rework units belong to 100, not new output

Material flow:
  105 bodies - 100 GI = 5 bodies remaining
  220 G1 rings - 206 GI = 14 G1 rings remaining
  206 GI rings = 190 in good + 10 in scrap + 6 removed

Finished stock flow:
  Net GR 95 - net outbound 30 = 65 finished sets
  TP-14 in stock 60 + TP-16 in stock 5 = 65

Cost flow:
  Raw materials 6.030.000 + labor 1.120.000 + overhead 500.000
  = actual order cost 7.650.000 đồng

Standard output and variance:
  GR value = 95 × 75.000 = 7.125.000 đồng
  Unfavorable variance = 7.650.000 - 7.125.000 = 525.000 đồng
~~~

**Phạm vi kế toán:** Những phương trình trên phục vụ kiểm chứng số liệu của ca. Không khẳng định FI luôn có cùng một bút toán cho mỗi confirmation: material GI/GR, activity cost, overhead, WIP và variance có thể được ghi ở những thời điểm/kỹ thuật khác nhau. Cần so actual FI/CO postings với **cấu hình thật**; không cộng chồng order cost và cost of goods sold thành một khoản phát sinh mới.

### 10.3. Ngày ghi và thời điểm chốt khác nhau

Một kiểm tra tại cuối **15/06** không được dùng giá trị **GR 95** hoặc **tồn FG 65** của **17/06** để kết luận hệ thống sai. Tương tự, lúc **14:00 ngày 16/06** MES đã có CF-16 nhưng ERP chưa nhận đến **14:20**. Nếu báo cáo ERP chụp lúc 14:10, kết quả **chưa có confirmation** có thể phù hợp với trạng thái hàng đợi; cần ghi rõ **as-of timestamp**.

Không cộng tồn kho **trước và sau** như hai nguồn hàng, hoặc lấy **posted cost kỳ M** so với **MES event time** chưa chuyển sang kỳ kế toán tương ứng. Mỗi phép đối soát phải có cutoff và trạng thái data refresh.

## 11. Phát hiện và xử lý ngoại lệ

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra/đề xuất xử lý |
|---|---|---|
| Số bộ tốt hiển thị **101** | Cộng **6 rework** như yield thành phẩm mới | Truy operation, event lineage; good cuối phải **95**, sửa confirmation sai có tham chiếu |
| Scrap hiển thị **11** | Cộng 6 chờ làm lại vào 5 scrap cuối | Phân loại rework vs scrap; đối chiếu **4 + 1 = 5** |
| Hai confirmations CF-16 | Retry 14:25 được xử lý thành lần sản xuất mới | So external event ID/confirmation counters, hủy bản sai và chặn duplicate |
| Vòng G1 xuất **212** thay vì 206 | Backflush/giấy cấp đã ghi **6 vòng thêm lần nữa** | Truy material docs G-14/G-16 và movement references; reverse sai |
| Tồn vòng G1 còn **8** thay vì 14 | Phù hợp dấu hiệu GI thừa 6 nếu không có movement khác | Truy lịch sử MM và stock identity trước khi điều chỉnh |
| Labor rework là **240.000** thay 120.000 | Activity post trùng CF-16 hoặc chi phí nguồn nhập hai lần | Truy CO lines/source event, correction/reversal, readback |
| Chi phí order cao hơn **7.650.000** | GI/CO duplicate, cost khác luồng, sai scope hoặc kỳ | Tách material, labor, overhead; không bù FI tổng khi chưa biết nguồn |
| Thành phẩm GR **101** | 6 bộ rework bị GR như sản phẩm thêm | Đối chiếu document flow, QM result và net GR; xử lý GI/GR sai |
| GR 90 đã có vào **15/06** dù practice chờ nhập ngày 17 | Xác nhận nhầm vào auto GR hoặc ghi chứng từ sai mốc | Kiểm setting automatic GR, posting date, material doc và approval |
| 6 bộ chờ làm lại bị nhập unrestricted | Thiếu chặn chất lượng hoặc xác nhận sai trạng thái | Xem QM/stock type, kết quả tái kiểm và receipt |
| MO-06 tiêu hao vòng G2 | BOM/routing bị cập nhật ngầm từ B2 hoặc nhầm MO-07 | Truy order component snapshot và EC-06, reverse movement sai |
| Không có hoạt động/CO cost sau confirmation | Activity mapping/rate/period lỗi hoặc cost được ghi qua bước khác | Xem confirmation, work center, activity type và CO/FI source |
| Confirmation đã lưu nhưng GI lỗi | Goods movement failed trong backflush, stock/period thiếu | Kiểm failed movement queue/log; xử lý lỗi goods movement, không tạo confirmation lần nữa |
| Status CNF nhưng chưa có GR | Confirmation và GR độc lập theo config | Đọc order status, automatic GR rule, material docs và stock |
| G-16 nghi ngờ lỗi nhưng thu hồi cả PX-06 | Không giữ group genealogy, nhầm phạm vi truy lô | Xác minh TP-16 còn kho **5** và **1** scrap; PX-06 từ TP-14 |

### 11.1. Nguyên tắc sửa có audit trail

1. **Khóa phạm vi sự cố:** xác định MO-06, operation/confirmation ID, 16/06/2026, batch G-16, material doc và kỳ FI/CO.
2. **Đọc trạng thái server trước khi gửi lại:** xử lý response timeout, retry, cancellation, reverse và messages liên quan.
3. **Xác minh vật lý và nghiệp vụ:** thành phẩm, bộ chờ tái kiểm, scrap, vòng G1 thực đã dùng, thời gian/chi phí rework.
4. **Tách đúng loại posting sai:** confirmation, goods movement, CO activity/cost hoặc QM status; một correction không thay thế tất cả.
5. **Sử dụng chức năng cancellation/reversal được hệ thống hỗ trợ**, ghi reference chứng từ gốc và approval; không sửa trực tiếp bảng SAP hoặc xóa message log.
6. **Kiểm lại toàn bộ sau correction:** 95 good, 5 scrap, GI 206 G1, labor rework 120.000, order cost 7.650.000, FG 65 theo mốc 17/06.

Nếu đã quyết toán variance hoặc đóng kỳ, cần đánh giá ảnh hưởng **downstream settlement/CO/FI** trước khi đảo confirmation/GI; không tự mở kỳ hoặc ghi bù chi phí mà không có quyết định nghiệp vụ.

## 12. Bộ tình huống SIT/UAT về confirmation

Mỗi ca kiểm thử cần được chạy trên **môi trường test**, với order/confirmation/material document IDs **thực do hệ thống cấp**, dữ liệu và trạng thái nguồn được reset/hợp thức hóa giữa các lần chạy. Những nhánh gây lỗi, retry, thiếu vật tư và nghi ngờ chất lượng là **các bản sao kiểm thử độc lập**, không cộng số lượng hoặc chi phí của chúng vào ca MO-06 chính.

| ID | Điều kiện và hành động | Expected result | Bằng chứng bắt buộc |
|---|---|---|---|
| **CONF-01** | MO-06 giữ BOM B1 dù có B2 hiệu lực 15/06 | Component snapshot là **1 thân + 2 G1/bộ**, phê duyệt EC-06; không tự đổi sang G2 | Order components, change approval, dates |
| **CONF-02** | Phát hành và cấp vật tư 14/06 | GI **100 thân + 200 G1 lô G-14** một lần | Order/stock, material documents, reservation |
| **CONF-03** | Xác nhận lắp ráp 15/06 | **90 đạt, 6 chờ rework, 4 scrap**, tổng processed **100** | Operation confirmation, status, quantity |
| **CONF-04** | Kiểm cuối 15/06 trước GR | 90 tốt đang chờ nhập, 6 dở dang; **không suy GR 90 đã post** | Confirmation, QM/stock, goods movement list |
| **CONF-05** | MES ghi CF-16 lúc 14:00, ERP nhận 14:20 | Nhận đúng **một event** làm lại **6 bộ**, bảo toàn event time và arrival time | MES log, integration log, SAP confirmation |
| **CONF-06** | Retry CF-16 lúc 14:25 | Không ghi thêm confirmation, labor hoặc GI; technical log giữ retry | Correlation/unique ID, confirmation count, CO/material refs |
| **CONF-07** | Phiếu cấp G-16 có sẵn **6 G1** rồi MES xác nhận | Net GI G-16 vẫn **6 vòng**, không post thêm 6 vòng | Phiếu cấp riêng, GI doc, backflush/config |
| **CONF-08** | Ghi nhân công làm lại **120.000 đồng** | Ghi đúng **một lần**, không nhân đôi theo số messages | Source cost, CO order line items, event ID |
| **CONF-09** | Tái kiểm 17/06 | **5 đạt + 1 loại** từ nhóm 6 rework; final good **95**, scrap **5** | Inspection/rework status, confirmations |
| **CONF-10** | Nhập kho toàn bộ hàng tốt 17/06 | Net GR thành phẩm **95**; không nhập thêm 6 như hàng mới | FG material document, QM stock type, stock report |
| **CONF-11** | Xuất **PX-06** 30 bộ từ nhóm đạt đầu | FG cuối **65**, có **60 TP-14 + 5 TP-16** | Delivery/GI, batch/group trace, stock |
| **CONF-12** | Đối soát tiêu hao cả nhánh | Thân GI **100**, G1 GI **206**, tồn **5 thân/14 G1** | Material docs theo lô, stock before/after |
| **CONF-13** | Đối soát chi phí trước settlement | Total **7.650.000**, rework **120.000** đúng một lần, variance **525.000** | Order cost, CO/FI references, GR standard value |
| **CONF-14** | Kiểm tại 15/06, WIP giản lược của practice | **360.000 đồng** cho 6 bộ dở, không cộng thêm vào actual cost | Cutoff, WIP test calculation, order costs |
| **CONF-15** | Test bản sao MO-07 dùng B2 ngày 15/06 | **10 thân + 20 G2** cho lệnh mới, không dùng kho của MO-06 | MO-07 component snapshot, test environment isolation |
| **CONF-16** | Test bản sao lỗi G-16, kiểm nhóm liên quan | Khoanh **5 bộ TP-16 còn kho và 1 bộ loại**, không quy thành 30 bộ PX-06 | Component genealogy, TP-14/TP-16 trace |
| **CONF-17** | Test lỗi backflush sau khi confirmation đã commit | Không post rework lần nữa; phục hồi material movement theo document reference | Saved confirmation, movement error log và correction |
| **CONF-18** | Test cancel/reverse một confirmation bị trùng trên bản sao | Chỉ hiệu chỉnh bản sai và tác động liên quan; bản đúng còn nguyên | Original/cancellation ID, net confirmation/GI/CO after reversal |

**Tiêu chí PASS:** lượng, event time, status, stock, actual activities/costs và chứng từ tham chiếu **đồng thời đúng** tại mốc kiểm. Nếu test không phát sinh activity hours vì dữ liệu practice không cung cấp, mục kết luận phải ghi **“chưa có số giờ thực tế để đối chiếu định lượng”** thay vì tự gán 0 giờ hoặc suy từ chi phí. Với test âm, cần chứng minh **không phát sinh posting ngoài ý muốn**.

### 12.1. Mẫu bằng chứng cho mỗi test

~~~text
Requirement/test case/execution ID: [được cấp cho lần chạy]
Environment/system-client: [đúng môi trường test]
Practice context: nha-may / NM-06 / NM01 / 06-2026
Production order / operation / status: [số thực và giá trị]
Event/source ID: [CF-16 nếu test rework]
Event time / ERP arrival / retry: [nếu liên quan]
Expected yield/scrap/rework: [đúng mốc]
Actual yield/scrap/rework: [đọc từ confirmation]
Actual setup/machine/labor quantities: [nếu có, đúng unit]
GI refs and quantity: [material doc/year/item; lot]
GR refs and quantity: [material doc/year/item; stock type]
CO/FI refs and amount: [đúng cost object/period]
Expected vs actual / delta: [công thức và bằng chứng]
Messages / job / interface status: [ID, time, severity]
Tester / reviewer / result / defect ID: [theo quy trình]
~~~

Không ghi chứng từ “giả” vào biên bản chạy hệ thống. Dữ liệu case cung cấp **mã logic CF-16, MO-06, PX-06 và các lô**, nhưng không cung cấp số SAP material/accounting document thực; phần đó phải truy từ môi trường test.

## 13. Bài thực hành tự đối chiếu với ca nha-may

Xét đúng nhánh **MO-06 tại NM01**, mốc **15–17/06/2026** đã mô tả ở mục 7–8. Các bước cấp vật tư gốc và làm lại đã ghi trên chứng từ riêng; confirmation MES **CF-16** được gửi đúng sự kiện và retry. Câu hỏi dưới đây chỉ dùng dữ kiện của **cùng một lệnh**, không dùng các lượng ở nhánh MO-M10, ME-20 hoặc bảo trì.

1. **Tách yield/scrap/rework theo mốc:** Sau lắp ráp 100 bộ, mốc 15/06 ghi 90 đạt, 6 chờ làm lại và 4 loại; mốc 17/06 có 5/6 bộ làm lại đạt và 1 bị loại. Tính final good, final scrap, rework còn mở và tổng processed của lệnh. Vì sao không cộng 6 rework vào sản lượng tốt cuối?
2. **Tính đến ERP chậm:** CF-16 ghi tại MES 14:00, ERP nhận 14:20 và retry 14:25 ngày 16/06. Cho biết số event hợp lệ, độ trễ đến lần nhận đầu, số lượng rework được chấp nhận và bằng chứng cần có để ngăn post lần hai.
3. **Đối soát vòng G1:** Ban đầu 220 vòng, GI gốc 200 và phiếu cấp thêm 6 vòng lô G-16. Tính net GI, tồn cuối và lý giải cách phân bổ 206 vòng giữa sản phẩm tốt, hàng loại và vòng tháo bỏ.
4. **Đối soát nhân công và order cost:** Vật tư thân 5.000.000, vòng 1.030.000, nhân công ban đầu 1.000.000, overhead 500.000 và làm lại 120.000 đồng. Tính tổng actual cost; nếu ERP ghi **240.000 đồng** làm lại do CF-16 lặp, tổng sai thành bao nhiêu nếu các khoản khác giữ nguyên?
5. **Phân biệt thời gian với chi phí:** Với chỉ 120.000 đồng nhân công làm lại, có tính được chính xác số giờ labor của CF-16 không? Cần biết thêm thông số nào?
6. **Thành phẩm và WIP:** Tại 15/06, WIP giả định cho 6 bộ × 60.000 đồng/bộ; đến 17/06, GR 95 bộ giá chuẩn 75.000 đồng/bộ và xuất PX-06 30 bộ. Tính WIP tạm, tồn FG cuối theo số lượng và giá trị, giá vốn phần xuất theo giá chuẩn và variance trước settlement. Có được cộng WIP vào chi phí lệnh hoặc variance vào COGS PX-06 ngay không?
7. **Nguồn gốc chất lượng:** Nếu chỉ lô G-16 bị nghi lỗi sau sản xuất, cần truy nhóm thành phẩm nào trong kho? Có căn cứ khoanh cả 30 bộ đã xuất PX-06 không?

<details>
<summary>Đáp án và phép tự kiểm</summary>

**1.** Ở 15/06: **100 = 90 tốt + 6 chờ làm lại + 4 loại**. Ngày 17/06, nhóm 6 thành **5 tốt + 1 loại**. Kết thúc **good = 90 + 5 = 95**, **scrap = 4 + 1 = 5**, **rework còn mở = 0**, total processed unique units **100**. Sáu bộ làm lại đã nằm trong 100 bộ ban đầu; nó là **lần xử lý bổ sung**, không tạo sáu bộ mới.

**2.** Có **một event CF-16**, trễ **20 phút** khi ERP nhận đầu lúc 14:20; retry 14:25 không tạo event nghiệp vụ thứ hai. Kỳ vọng **6 bộ rework một lần**. Kiểm external event ID, integration log, SAP confirmation number/counter, CO labor và phiếu GI riêng; không quyết định retry chỉ từ timeout response.

**3.** Net GI vòng G1 = **200 + 6 = 206 vòng**, tồn cuối **220 − 206 = 14 vòng**. Phân loại **190 vòng trên 95 bộ tốt + 10 vòng trên 5 bộ loại + 6 vòng tháo bỏ = 206**. Phiếu cấp 6 G-16 đã được ghi, nên không xuất bổ sung khi xử lý CF-16.

**4.** Actual cost hợp lệ = **5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000 = 7.650.000 đồng**. Nếu riêng rework labor sai thành 240.000 thì tổng sẽ **7.770.000 đồng**; chênh do duplicate **120.000 đồng**. Nếu còn GI thừa 6 vòng phải tính/tra riêng ảnh hưởng **30.000 đồng**, không tự gộp trước khi có chứng từ.

**5.** **Không.** Chi phí labor không cho biết chính xác số giờ nếu thiếu **activity type, work center/cost center, rate theo kỳ, cách tính actual activity và nguồn time confirmation**. Các mốc 14:00/14:20/14:25 là event/arrival/retry, **không phải 20 hoặc 25 phút thời gian nhân công**.

**6.** WIP ngày 15 theo *giả định bài* = **6 × 60.000 = 360.000 đồng**, không cộng lại vào actual cost. Ngày 17: net GR **95 bộ**, net GI bán/xuất **30 bộ**, FG còn **65 bộ**. Giá trị GR chuẩn **95 × 75.000 = 7.125.000 đồng**; giá trị xuất PX-06 **30 × 75.000 = 2.250.000 đồng**, tồn **65 × 75.000 = 4.875.000 đồng**. Variance bất lợi trước settlement **7.650.000 − 7.125.000 = 525.000 đồng**; không tự gán variance đó vào COGS đã ghi 2.250.000.

**7.** Nếu chỉ **G-16** nghi lỗi, theo genealogy phải khoanh **5 bộ TP-16 còn trong kho** và truy hồ sơ **1 bộ loại** sau rework. PX-06 xuất **30 bộ từ TP-14** nên không có căn cứ tự động đưa số này vào nhóm TP-16. Muốn xác định phạm vi rộng hơn cần bằng chứng độc lập từ genealogy/quality, không suy chỉ từ cùng order MO-06.

</details>

## 14. Checklist kiểm chứng confirmation cuối cùng

- [ ] Đúng **plant NM01, MO-06, version/BOM B1 và operation**; không lấy MO-07 hoặc nhánh khác cộng vào.
- [ ] Sản lượng đã tách đúng **processed, good, scrap, rework, open quantity** theo mốc 15–17/06/2026.
- [ ] Số lượng cuối của **100 bộ** cân: **95 đạt + 5 loại**, **không cộng 6 rework thành output mới**.
- [ ] Event **CF-16** có identity, **14:00 thực tế, 14:20 ERP nhận, 14:25 retry** và chỉ một confirmation hợp lệ.
- [ ] Thời gian **event/entry/posting** được phân biệt với **actual setup/machine/labor hours**; không suy giờ từ số tiền khi thiếu rate.
- [ ] GI vật tư đã đối chiếu theo document: **100 thân, 206 G1**, trong đó **6 G-16** là phiếu cấp riêng, không backflush lần hai.
- [ ] Tồn vật tư cuối **5 thân, 14 vòng G1** theo cùng scope; 6 vòng tháo bỏ được giải thích.
- [ ] GR của **95 bộ tốt** có chứng từ; không tự nhập 90 bộ trước 17/06 hoặc 6 bộ chưa tái kiểm.
- [ ] Thành phẩm cuối sau **PX-06** là **65 bộ**, truy được **TP-14 60 bộ + TP-16 5 bộ**.
- [ ] Chi phí làm lại **120.000 đồng một lần**, actual order cost **7.650.000 đồng**; không nhân đôi labor hoặc cộng WIP 360.000.
- [ ] Giá nhập chuẩn **7.125.000**, COGS chuẩn PX-06 **2.250.000**, FG tồn chuẩn **4.875.000**, variance bất lợi trước settlement **525.000 đồng**.
- [ ] Chênh lệch PP–MM–QM–CO/FI truy được bằng **confirmation ID/counter, material documents, event logs và cost references**.
- [ ] Nếu confirmation commit nhưng GI/GR lỗi, xử lý movement theo tham chiếu; **không gửi lại confirmation như giao dịch mới**.
- [ ] Lỗi hoặc duplicate có **defect ID, chứng từ gốc/bị đảo, quyết định đúng quyền, retest và bằng chứng sau sửa**.
- [ ] Chỉ kết luận **PASS** khi dữ liệu thực tế, status, số lượng, giá trị, kỳ và bằng chứng đều phù hợp với thiết kế đã duyệt.

**Kết luận:** Confirmation là cầu nối giữa **hoạt động thực tế tại xưởng** với tiến độ sản xuất, dữ liệu MM và chi phí CO/FI. Với MO-06, việc xác nhận đúng không dừng ở số “100 bộ đã qua công đoạn”: cần chứng minh **90 đạt ban đầu, 6 làm lại một lần, 4 loại ban đầu, 5 đạt và 1 loại sau tái kiểm**, cùng **GI 206 vòng, GR 95 bộ, nhân công làm lại 120.000 đồng và chi phí lệnh 7.650.000 đồng**. Khi dữ liệu MES đến trễ hoặc gửi lặp, tính toàn vẹn chỉ được bảo đảm nếu lần theo được **event gốc, confirmation, goods movements và actual costs** đến đúng chứng từ.
