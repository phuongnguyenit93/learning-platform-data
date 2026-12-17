# Lập kế hoạch cho đơn sản xuất riêng gắn với đơn bán hoặc WBS khi ngày giao bị đẩy sớm

## 1. Bài toán nghiệp vụ: khách kéo ngày giao lên nhưng vật tư chưa về

Trong sản xuất theo đơn (*Make-to-Order – MTO*) hoặc sản xuất phục vụ một dự án, thành phẩm có thể được **gắn riêng với dòng đơn bán** hoặc **đối tượng dự án WBS (Work Breakdown Structure)**. Khi khách đẩy ngày giao lên sớm, người lập kế hoạch không thể chỉ đổi ngày trên sales order rồi coi lịch sản xuất đã khả thi: cần kiểm tra **liên kết nhu cầu–cung ứng**, vật tư, năng lực sản xuất, tồn riêng, trạng thái lệnh và cả hậu quả giao hàng–giá vốn.

Bài thuộc chương **Hoạch định sản xuất** của dịch vụ **SAP_FUNCTIONAL**, trong phạm vi cấu hình và kiểm chứng các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất, logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm không chỉ là chọn một ngày sản xuất mới, mà còn là **chứng minh kế hoạch giao hàng có thể thực thi, không dùng sai tồn được dành riêng và đối chiếu được kết quả kinh doanh**.

Bài sử dụng **PRACTICE_CONTEXT_ID = nha-may**, tình huống **NM-06 – Lệnh sản xuất, chất lượng và chi phí nhà máy**, riêng nhánh **“Lắp ráp theo đơn bán”**. Những nhánh MO-06 (lắp ráp và làm lại), ME-20 (phối trộn), MX-01 (lập lịch bảo trì) và thu hồi chất lượng trong cùng bộ thực hành là **các tình huống độc lập**: không cộng vật tư, chi phí, tồn hoặc công suất của các nhánh ấy vào SO-M6.

### Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **individual customer requirement**, **sales-order stock** và **project/WBS stock**, cùng cách truy từ demand đến planned/production order.
2. Đánh giá yêu cầu rút ngắn ngày giao bằng **availability, procurement lead time, capacity, BOM/order components và trạng thái xác nhận đơn**.
3. Lập lịch giao **từng phần** khi một vật tư thiếu không thể về kịp ngày khách mong muốn.
4. Kiểm tra không **lấy tồn riêng của dòng đơn khác** để hoàn thành một dòng đang thiếu hàng.
5. Đối soát sản lượng–giao hàng–doanh thu–giá vốn theo từng dòng SO-M6, tránh đếm trùng chi phí.
6. Thiết kế test case và bằng chứng SD–PP–MM–FI/CO cho tình huống đẩy sớm ngày giao.

> **Giới hạn kỹ thuật:** SAP ERP/ECC, SAP S/4HANA, PP/DS và các cấu hình MTO, project stock, CO-PA/Margin Analysis có các mô hình tài khoản, valuation và trạng thái khác nhau. Các transaction code được nhắc đến chỉ là điểm định hướng khi hệ thống hỗ trợ. Dữ liệu bài tập là giả lập; mọi thay đổi kế hoạch, kỳ, giá trị và quyền phát hành phải được chủ nghiệp vụ phê duyệt trên hệ thống thật.

## 2. Nhu cầu riêng là gì, và tại sao không được lấy tồn của đơn khác?

### 2.1. Nhu cầu độc lập và nhu cầu gắn riêng

Với sản xuất cho kho (*Make-to-Stock – MTS*), doanh nghiệp thường lập kế hoạch từ dự báo hoặc tổng nhu cầu; hàng hoàn thành có thể trở thành tồn chung theo điều kiện sử dụng. Với **MTO**, nhu cầu từ một **sales order item** có thể tạo phân đoạn lập kế hoạch riêng: thành phẩm, yêu cầu vật tư, planned order và production order được tham chiếu đến **đúng đối tượng cầu**.

Đối với **sản xuất theo dự án**, nhu cầu có thể gắn với **WBS element** và stock/chi phí theo dự án. Việc một công việc có tên “project” không tự có nghĩa mọi tồn đều được gắn WBS: cần xác nhận thiết kế account assignment, special stock, phạm vi valuation và cách phân bổ chi phí thực tế.

| Cách tổ chức | Nguồn cầu điển hình | Đối tượng giữ liên kết | Điều cần bảo vệ |
|---|---|---|---|
| **MTS / tồn chung** | Forecast, PIR hoặc tổng nhu cầu bán | Material/plant/MRP area, stock chung | Tổng cầu–cung, ATP và ưu tiên phân bổ |
| **MTO / sales-order-related** | Sales order và **item** cụ thể | Sales order item; **special stock E** nếu cấu hình sales-order stock | Không tự lấy phần tồn chỉ được phép cho dòng đơn khác |
| **Project / WBS-related** | Project demand/WBS element | WBS element; **special stock Q** nếu dùng project stock | Không tự tiêu dùng tồn của WBS khác hoặc đưa chi phí sai đối tượng |

**E** và **Q** là những special stock indicators thường gặp trong SAP cho sales-order stock và project stock. Tuy nhiên, điều kiện tích hợp và cách định giá có thể dùng tồn **valuated hoặc non-valuated**, hoặc thiết kế đối tượng chi phí khác. Không kết luận bằng duy nhất ký tự E/Q trên một báo cáo mà chưa kiểm tra loại yêu cầu, account assignment, vật tư, plant và chứng từ thực tế.

### 2.2. Phân biệt *peg* với *đặt lịch*

- **Demand pegging/assignment:** biết một nguồn cung, lệnh hoặc lượng tồn được đáp ứng cho **dòng đơn/WBS nào**.
- **Material availability:** linh kiện cần thiết có đủ đúng ngày được yêu cầu hay không.
- **Capacity feasibility:** máy, nhân công, work center, ca, thời gian setup và thứ tự công đoạn có đủ hay không.
- **Schedule commitment:** doanh nghiệp đã có căn cứ nào để **xác nhận ngày và số lượng giao với khách**.

Một planned order được hệ thống gợi ý giao ngày 24/06 **không phải bằng chứng** cả vật tư và năng lực đều có. Tương tự, trong một hệ thống PP/DS có kiểm tra hữu hạn, có lịch khả thi trên máy **chưa đủ** nếu thiếu linh kiện X hoặc thiếu quyền xuất tồn riêng.

### 2.3. Nối chứng từ theo đúng cấp item

~~~mermaid
flowchart TD
    A["SO-M6: dòng 10 / nhu cầu 10 bộ"] --> B["MRP segment hoặc demand reference của dòng 10"]
    B --> C["MO-M10: component X và kế hoạch 6 + 4"]
    C --> D["GR thành phẩm vào tồn riêng của dòng 10"]
    D --> E["Delivery / PGI 6 ngày 24 và 4 ngày 25"]
    E --> F["Billing, FI revenue và COGS theo dòng 10"]
    G["SO-M6: dòng 20 / nhu cầu 5 bộ"] --> H["MO-M20 và tồn riêng của dòng 20"]
    H --> I["Delivery / PGI 5 ngày 25"]
    I --> J["Billing, FI revenue và COGS theo dòng 20"]
    H -. "Không tự cấp bù tồn sang dòng 10" .-> D
~~~

Sơ đồ diễn tả **logic kiểm soát mong muốn** của tình huống, không phải cam kết rằng mọi hệ thống đều có một production order cho mỗi item hay mọi mũi tên đều sinh FI posting. Việc truy vết phải dựa trên **sales order/item, production order, special stock/stock segment, material document, delivery item và FI accounting document**.

## 3. Dữ liệu thực hành NM-06, nhánh SO-M6

### 3.1. Bối cảnh và các giả định phải giữ nguyên

Trong nhà máy giả lập **NM01**, dữ liệu thuộc **tháng 06/2026, giờ Việt Nam**. **SO-M6** của khách **KH-M** có hai dòng; **mỗi dòng gắn với một lệnh sản xuất và một phần tồn riêng**. Bài không tính thuế; mọi số tiền dưới đây là **đồng**. Số lượng được dùng là **sản lượng đạt**, không có phế hoặc chênh lệch giá khác. Giá vốn mẫu bằng **chi phí của số đã giao**. **Ghi doanh thu khi giao và lập hóa đơn cùng ngày** theo giả định riêng của ca.

| Dòng SO-M6 | Lệnh sản xuất | Nhu cầu (bộ) | Giá bán mỗi bộ | Chi phí dự kiến ban đầu mỗi bộ | Chi phí cuối mỗi bộ |
|---|---|---:|---:|---:|---:|
| **10** | **MO-M10** | **10** | **150.000** | **90.000** | **100.000** |
| **20** | **MO-M20** | **5** | **140.000** | **80.000** | **80.000** |

**Thay đổi được phê duyệt sau khi phát hành lệnh:** khách bổ sung **một linh kiện X giá 10.000 đồng cho mỗi bộ của dòng 10**, giá bán dòng 10 **không đổi**. Cần **10 X** để làm 10 bộ; đã có **6 X**, **4 X còn thiếu chỉ về ngày 25/06**.

**Yêu cầu rút lịch:** khách muốn đổi hạn giao đủ hàng từ **26/06 lên 24/06**. Hai bên **đã chấp thuận phương án giao tách**: dòng 10 giao **6 bộ ngày 24/06** và **4 bộ ngày 25/06**. Dòng 20 đã hoàn thành **5 bộ từ 23/06**, giao đủ **ngày 25/06**. Bài kiểm thử cố lấy **4 bộ tồn riêng của dòng 20** để hoàn tất yêu cầu của dòng 10 vào 24/06 phải **bị từ chối**; lưu bằng chứng về dòng đơn và loại tồn được phép xuất.

Không tự thêm nguồn X khác, tăng ca, chuyển hàng giữa các dòng, thay giá bán hoặc mượn chi phí từ nhánh MO-06/MX-01. Nếu thử các phương án đó, phải **gắn nhãn giả định mới** và so riêng với kế hoạch đã được khách phê duyệt.

### 3.2. Các số lượng không được trộn

| Mốc hoặc đối tượng | Lượng | Ý nghĩa |
|---|---:|---|
| Cầu dòng 10 | 10 bộ | Chỉ đáp ứng bằng nguồn cung gắn dòng 10 theo thiết kế |
| Linh kiện X cần cho dòng 10 | 10 cái | 1 X cho 1 bộ; áp dụng cho cả 10 bộ |
| X có sẵn trước 25/06 | 6 cái | Vật tư đủ cho tối đa 6 bộ dòng 10 nếu các điều kiện sản xuất khác đạt |
| X còn thiếu | 4 cái | Chỉ về **25/06**, không thể xem là available trước ngày này |
| Dòng 10 đã giao hết 24/06 | 6 bộ | Còn phải sản xuất/giao 4 theo dữ liệu ca |
| Dòng 10 giao ngày 25/06 | 4 bộ | Lũy kế giao 10, remaining 0 |
| Dòng 20 đã hoàn thành từ 23/06 | 5 bộ | Tồn **riêng dòng 20**, không phải nguồn chung cho dòng 10 |
| Dòng 20 giao ngày 25/06 | 5 bộ | Lũy kế giao 5, remaining 0 |

**Đọc đúng câu “khách muốn giao đủ 24/06”:** đó là **ngày đề nghị**, không phải khả năng thực thi đã được kiểm chứng. Với chỉ 6 X hiện có, **không đủ vật tư để làm đủ 10 bộ trước ngày 24/06** theo dữ kiện đã cho. Kết quả được hai bên chấp thuận là giao **hai đợt 24 và 25**, không phải tự ý coi đề nghị 24 đã đạt đủ.

## 4. Quy trình phân tích ngày giao mới

### Bước 1 — Khóa phiên bản nhu cầu và thỏa thuận khách

Ghi bản trước/sau cho **SO-M6/10** và **SO-M6/20**: requested delivery date, confirmed dates, confirmed quantities, sales order quantity, material, price, customer, ship-to và revision. Lưu phê duyệt bổ sung X và chấp thuận giao tách.

Nếu tình huống thực tế có nhiều schedule lines trong cùng sales order item, kiểm tra **từng schedule line** thay vì chỉ sửa một ngày ở header. Ngày xác nhận phải căn cứ availability/capacity, không mặc định requested = confirmed.

### Bước 2 — Tách phần thiếu thành nhu cầu phụ thuộc

Từ yêu cầu kỹ thuật của dòng 10:

~~~text
Nhu cầu dòng 10:             10 bộ
X/bộ sau thay đổi:            1 cái
Tổng X cần:                  10 cái
X sẵn sàng trước 25/06:      6 cái
Thiếu X:                      4 cái
Ngày 4 X còn lại về:        25/06
~~~

Phải kiểm tra **component list thực tế của MO-M10** sau thay đổi đã được phê duyệt, không chỉ kiểm tra BOM master. Một order đã release có thể giữ dữ liệu component đã nổ trước khi BOM master thay đổi; việc cập nhật order, reservation và cost estimate theo change process phải được xác nhận. Không tự suy ra cập nhật BOM sẽ tự sửa MO-M10 đã phát hành.

### Bước 3 — Kiểm tra phần cung ứng 4 X

Truy **stock thực có thể sử dụng**, purchase requisition/PO hoặc nguồn cung tương ứng, supplier confirmation và planned receipt date. Chỉ đưa **4 X** vào available từ **25/06** theo ca; PO hứa hẹn nhưng chưa nhận không đồng nghĩa unrestricted stock đã có. Với kiểm thử ngày 25, cần bằng chứng **goods receipt và trạng thái stock** cho X trước khi material issue hoặc confirmation phụ thuộc.

Nếu 4 X nằm trong quality inspection/blocked stock tại ngày nhận, phải đánh giá lại ngày có thể sử dụng; dữ kiện thực hành không bổ sung trạng thái đó nên **không tự tạo một sự chậm trễ mới**, chỉ xác định đây là checkpoint của dự án thật.

### Bước 4 — Kiểm tra capacity, routing và thời gian thực thi

Xác định work center, routing/operation, capacity calendar, setup, queue, move time, confirmation và khả năng hoàn tất:

- **6 bộ** phải đủ vật tư và các công đoạn để **GR/được phép giao ngày 24/06**.
- **4 bộ** còn lại cần vật tư X vào **25/06** và đủ công suất để hoàn tất, kiểm tra nếu có, nhập và giao **cùng ngày 25/06** theo cam kết.
- **5 bộ dòng 20** đã hoàn thành **23/06**, nên cần giữ đúng phần tồn riêng đến khi giao **25/06**.

Tình huống SO-M6 **không cung cấp giờ chạy máy, thời gian setup, routing, năng lực work center hay thời gian vận chuyển**. Vì vậy, người kiểm thử không thể tự dựng một lịch từng giờ được bảo đảm đúng. Việc giao 4 bộ ngày 25 được **giả định là kết quả chấp thuận/đạt theo bộ dữ liệu**, nhưng triển khai SAP thật phải **kiểm chứng finite-capacity và execution lead time** trước khi xác nhận.

### Bước 5 — Chọn và công bố phương án

| Phương án | Căn cứ vật tư | Đánh giá | Cách xử lý |
|---|---|---|---|
| Giao đủ 10 bộ ngày 24/06 | Chỉ có 6 X trước 25 | **Không khả thi theo vật tư đã biết** | Không xác nhận thiếu căn cứ |
| **Giao 6 bộ ngày 24 + 4 bộ ngày 25** | 6 X có, 4 X đến 25 | **Phương án được chấp thuận trong ca** | Kiểm tra capacity và giữ cam kết từng đợt |
| Giao muộn toàn bộ 10 bộ ngày 25/06 | Có thể đợi đủ X | Không phải phương án khách đã chấp thuận trong ca | Chỉ đổi nếu có thỏa thuận lại |
| Mua gấp 4 X để về trước 24/06 | Không có nguồn được xác nhận | **Giả định ngoài dữ liệu ca** | Chỉ lập scenario riêng nếu có bằng chứng cung ứng mới |
| Lấy 4 bộ từ tồn của dòng 20 để giao dòng 10 | Tồn bị phân đoạn riêng | **Phải bị từ chối trong bài kiểm thử** | Không bypass account assignment/special stock |

### Bước 6 — Cập nhật nhu cầu và lệnh theo trạng thái

Không có một thao tác “đẩy ngày lên” an toàn trong mọi hệ thống. Nếu planned order chưa chuyển production order, có thể xem xét điều độ lại theo MRP/PP và nguồn cầu; nếu production order đã release, phải kiểm tra **reschedule, component reservation, operation dates, order status, costing và khả năng partial confirmation/GR**. Sau đó xem lại **SD schedule lines/ATP** và giao hàng từng phần.

**Thay đổi sau release** phải có change log, người duyệt và đối soát. Không xóa lệnh cũ hoặc tự tạo lệnh mới nếu sẽ tạo double reservations/receipt hoặc mất đường truy vết chi phí.

## 5. Sản xuất riêng theo sales order: cách thiết kế và truy vết

### 5.1. Các lớp cấu hình cần xác nhận

| Lớp | Quyết định thiết kế | Phải kiểm chứng |
|---|---|---|
| **SD requirements** | Sales order item có chuyển nhu cầu sang MRP theo strategy/requirement type hay không | Yêu cầu riêng của dòng 10 và 20 tồn tại đúng ngày, lượng |
| **Requirements class / strategy** | Nhóm strategy, individual/collective requirements, cách gán chi phí và valuation | Không gom hai dòng vào một yêu cầu chung nếu case đòi tồn riêng |
| **MRP / planning segment** | Demand–supply assignment, planned order và dependent requirements | Cung ứng MO-M10 không peg sai sang dòng 20 |
| **PP order** | Production order tham chiếu sales order/item; BOM/routing/operations | MO-M10 có X 1/bộ, MO-M20 không tự bị thay đổi |
| **Stock account assignment** | Sales-order-related special stock và cách định giá thực tế | GR và PGI giữ đúng sales order/item hoặc stock segment |
| **Availability/capacity** | Material check, ATP, finite/infinite scheduling, calendars | Đề nghị 24/06 không vượt khả năng vật tư/công suất |
| **Costing & FI/CO** | Product/order cost, sales-order stock valuation, COGS và profitability object | 100.000/bộ dòng 10, 80.000/bộ dòng 20 theo ca |
| **Delivery/billing** | Partial delivery, schedule lines, billing/accounting | 6 + 4 cho dòng 10; 5 cho dòng 20, revenue đúng thời điểm |

Không mặc định **strategy group 20** hoặc một requirements class cụ thể phù hợp mọi mô hình: SAP thường có chiến lược MTO tiêu chuẩn, nhưng khi triển khai cần xác nhận **strategy, requirement type, valuation của sales-order stock, product costing và account assignment** theo mục tiêu kinh doanh.

### 5.2. Theo dõi chứng từ nguồn–đích

| Sự kiện | Khóa kiểm tra | Bằng chứng cần có |
|---|---|---|
| SO-M6/10 | Sales order + **item 10**, schedule line | Requested vs confirmed dates, lượng 10, giá 150.000 |
| MO-M10 | Production order + sales order item reference | Lệnh gắn đúng dòng, order quantity, status và components |
| X reservation/issue | Reservation item, material document/year/item nếu đã issue | 10 X cần, 6 có trước 25 và 4 có từ 25; không issue vượt |
| Confirmation của MO-M10 | Order/operation/confirmation number | 6 bộ hoàn tất cho đợt đầu; 4 còn lại sau vật tư về |
| GR thành phẩm | Material document/year/item, sales-order stock segment | Tồn riêng dòng 10 tăng theo goods receipt thực tế |
| Delivery/PGI | Delivery/item, reference SO item, movement | Giao 6 ngày 24 và 4 ngày 25; giảm tồn **dòng 10** |
| Billing/FI | Billing document/item, FI accounting document | Doanh thu và giá vốn theo giả định ghi nhận của ca |
| SO-M6/20 & MO-M20 | Sales order/item **20**, production order | 5 bộ hoàn thành 23, vẫn là tồn riêng dòng 20 đến giao 25 |

Các ví dụ transaction code nếu hệ thống dùng SAP GUI: **VA03** xem sales order và schedule lines, **MD04** xem stock/requirements, **CO03** xem production order, **COOIS** hoặc danh sách PP tương ứng, **MIGO**/chứng từ material, **VL03N** xem delivery, **VF03** xem billing, **FB03** xem accounting document. Trong S/4HANA có thể dùng ứng dụng Fiori tương đương. **Không dùng transaction code như bằng chứng đã post**: phải đọc số chứng từ, trạng thái và tham chiếu thực.

### 5.3. Khi một order cần giao nhiều đợt

SO-M6/10 có **một lệnh MO-M10** theo dữ liệu ca. Có thể hoàn thành và GR theo **nhiều phần** của cùng lệnh, rồi xuất giao theo hai delivery; hoặc dự án có thể phê duyệt cơ chế chia order/planned order khác. Không tự thêm mã lệnh MO-M10A/MO-M10B như thể đã có trong case. Trọng tâm là tổng:

~~~text
MO-M10 expected good output = 10 bộ
Delivered on 24/06        =  6 bộ
Delivered on 25/06        =  4 bộ
Cumulative delivery       = 10 bộ
Remaining SO-M6/10        =  0 bộ
~~~

Tại cuối ngày **24/06**, còn **4 bộ phải sản xuất** theo dữ liệu thực hành; không được giả định 4 bộ đã có trong kho nhưng chỉ đang chờ giao.

## 6. Khi nhu cầu gắn với WBS thay vì sales order

### 6.1. Thiết kế tương đương về nguyên lý, khác đối tượng gốc

Nếu một hợp đồng được triển khai theo dự án SAP PS, lệnh sản xuất có thể được thiết kế phục vụ **một WBS element**. Khi cấu hình dùng **project stock (special stock Q)**, vật tư/thành phẩm và một số luồng chi phí được liên kết với đúng dự án/WBS. Điều đó tạo một vùng tồn riêng tương tự về mục tiêu kiểm soát, nhưng **không thể coi WBS là sales order item đổi tên**.

| Điểm so sánh | SO-related MTO trong SO-M6 | WBS-related manufacturing |
|---|---|---|
| Nguồn cầu | SO-M6/10 hoặc SO-M6/20 | WBS element và nhu cầu dự án đã được phê duyệt |
| Đơn vị truy vết | Sales order number + item | Project/WBS key, assignment của production/procurement |
| Tồn riêng khả dĩ | Special stock **E** nếu thiết kế | Special stock **Q** nếu thiết kế |
| Chi phí | Production/sales order cost object, FI/CO/CO-PA tùy mô hình | Production/project cost object, WBS cost/budget và settlement theo thiết kế |
| Thay đổi deadline | Customer requested/confirmed dates và delivery schedule | Project milestone/need date, network/activities và commitment |
| Ngăn dùng sai tồn | Không rút tồn dòng 20 cho dòng 10 | Không rút tồn từ WBS khác mà không có movement/approval hợp lệ |
| Đối soát cuối | Delivered quantity, billed revenue, COGS theo SO item | Project stock, WBS actual/commitment, supply–demand và báo cáo dự án |

**Lưu ý bắt buộc về PRACTICE_CONTEXT:** tệp *nha-may*, nhánh SO-M6 **không cấp một mã WBS, lượng tồn dự án hay số chi phí WBS**. Vì vậy phần này trình bày **cách xử lý nếu doanh nghiệp chọn kiến trúc WBS** chứ không bịa một WBS cho SO-M6, không chuyển số MO-M10/MO-M20 thành project-stock figures và không cộng các nhánh độc lập.

### 6.2. Những điểm phải xác nhận trước khi “đổi một order sang WBS”

1. WBS có đúng project, status và account assignment được phép nhận chi phí/stock không?
2. Sales order item vẫn có nghĩa vụ giao và invoicing riêng, hay project milestone là đối tượng cầu chính?
3. Production order, planned order, purchase components, reservation, GR và FI/CO sẽ reference **SO item hay WBS**? Có phát sinh **hai dòng cầu** nếu không xử lý chồng lặp?
4. Tồn riêng Q được định giá thế nào? Quyền chuyển tồn giữa hai WBS hoặc từ E sang Q có được hỗ trợ và phê duyệt không?
5. Khi ngày milestone bị đẩy sớm, vật tư về kịp nhưng **network/work center** có đủ công suất không?
6. Chi phí/settlement, revenue recognition và budget của dự án có thay đổi khi chia giao từng đợt không?

Không sửa thủ công account assignment trên một **production order đã phát sinh goods movements hoặc settlement** nếu chưa phân tích tác động. Một thay đổi có thể cần quy trình chuyển tồn, điều chỉnh chứng từ hoặc tạo nguồn cung mới được kiểm soát.

## 7. Lập lịch lùi và lịch tiến cho ngày giao mới

### 7.1. Lập lịch lùi (*backward scheduling*)

Từ ngày cần giao, xác định các mốc lùi: thời gian giao vận, picking/packing, goods receipt từ sản xuất, QM release nếu có, hoàn thành công đoạn cuối, setup, start order và ngày linh kiện sẵn sàng.

Với đề nghị giao đủ **10 bộ dòng 10 vào 24/06**, tại chốt **component X** kết quả là **thiếu 4 X trước 25/06**. Do đó kế hoạch giao đủ 10 vào 24 **không hợp lệ**, ngay cả khi lý thuyết về năng lực máy cho phép. Người lập kế hoạch phải tạo **exception**, không ghi đè requested date thành một confirmed date chưa được chứng minh.

### 7.2. Lập lịch tiến (*forward scheduling*)

Giữ các constraint đã biết, tìm ngày hoàn thành sớm nhất khả thi cho phần bị thiếu:

- 6 X có sẵn phục vụ đợt **6 bộ vào 24/06** khi điều kiện khác đủ.
- 4 X chỉ sẵn sàng từ **25/06**, nên đợt **4 bộ ngày 25/06** là kế hoạch được các bên chấp thuận.
- 5 bộ dòng 20 hoàn thành **23/06** và dành riêng cho giao ngày **25/06**; không tham gia cân bằng thiếu X của dòng 10.

Trên hệ thống thực, **ngày receipt của X ≠ ngày finished goods chắc chắn available**. Cần có thời điểm GR, quality status, staging, operation finish, goods receipt và ATP. Ca đã cho **kết quả hoàn tất và giao 25/06**; không tự bổ sung thời gian máy để chứng minh một lịch giờ giả định.

### 7.3. Checklist năng lực hữu hạn

| Constraint | Câu hỏi kiểm chứng | Nếu không đạt |
|---|---|---|
| Work center calendar | Có ca làm cho 24 và 25/06 không? | Chuyển ca/nguồn lực hoặc thương lượng lịch |
| Routing duration | Operation cần bao lâu cho từng batch 6/4? | Tính lại earliest finish, không giao trước khi xong |
| Setup/changeover | Có thời gian đổi sản phẩm hoặc vệ sinh máy không? | Dành slot, tránh chồng lấn |
| Component availability | 6 X và 4 X được phép issue từ ngày nào? | Chờ, mua gấp có chứng cứ hoặc giao tách |
| Labor/tool/capacity | Có đủ nhân công, đồ gá, công cụ? | Lập phương án tăng ca/thuê ngoài nếu được duyệt |
| QM hoặc kiểm tra cuối | Thành phẩm có phải được release trước delivery? | Không đưa stock chưa đủ điều kiện vào unrestricted |
| Logistics cutoff | Picking, loading, vận chuyển kịp ngày đã chốt? | Cập nhật ngày confirmed/delivery plan |

Thứ tự ưu tiên thường là **không vi phạm chất lượng và phân đoạn tồn**, sau đó mới tối ưu độ trễ và sử dụng công suất. Một lịch tốt về mặt máy nhưng xuất sai tồn của một đơn khác là **lịch không được chấp nhận**.

## 8. Tính toán kế hoạch và chênh lệch chi phí của MO-M10

### 8.1. Tác động của bổ sung X sau khi lệnh phát hành

Giá bán không đổi nhưng chi phí mỗi bộ dòng 10 tăng từ **90.000** lên **100.000 đồng** vì 1 X giá **10.000 đồng/bộ**:

~~~text
MO-M10 initial unit cost              =  90.000 đồng/bộ
Additional component X                =  10.000 đồng/bộ
MO-M10 final unit cost                = 100.000 đồng/bộ

Quantity                              = 10 bộ
Total initial cost                    =    900.000 đồng
Additional X cost                     =    100.000 đồng
Total final cost                      =  1.000.000 đồng

Sales price remains                   = 150.000 đồng/bộ
Revenue for 10 delivered             = 1.500.000 đồng
Gross profit under initial estimate  =   600.000 đồng
Gross profit after change            =   500.000 đồng
Reduction in expected gross profit   =   100.000 đồng
~~~

**Nguyên tắc một lần:** 100.000 đồng bổ sung X đã nằm trong **1.000.000 đồng chi phí cuối**. Khi đối chiếu giá vốn và biên lợi nhuận, **không cộng thêm 100.000 đồng lần nữa** vào COGS.

### 8.2. Hai đợt giao dòng 10

| Mốc | Giao trong ngày | Doanh thu ngày | Giá vốn ngày | Lãi gộp ngày | Lũy kế giao dòng 10 |
|---|---:|---:|---:|---:|---:|
| **24/06** | 6 bộ | **900.000** | **600.000** | **300.000** | **6/10** |
| **25/06** | 4 bộ | **600.000** | **400.000** | **200.000** | **10/10** |
| **Cộng** | **10 bộ** | **1.500.000** | **1.000.000** | **500.000** | **10/10** |

Đến **cuối 24/06**, bốn bộ của MO-M10 **còn phải sản xuất** theo dữ kiện. Không được gọi bốn bộ đó là finished goods inventory đã sẵn có. Khi 4 X về ngày 25 và quá trình còn lại hoàn tất như ca thực hành, bốn bộ được giao trong ngày 25.

### 8.3. Dòng 20 tách riêng

| Thuộc tính SO-M6/20 | Giá trị |
|---|---:|
| MO-M20 completed good output | **5 bộ** từ 23/06 |
| Ngày giao | **25/06** |
| Unit sales price | **140.000 đồng/bộ** |
| Unit cost | **80.000 đồng/bộ** |
| Doanh thu ngày 25 | **700.000 đồng** |
| Giá vốn ngày 25 | **400.000 đồng** |
| Lãi gộp | **300.000 đồng** |

**Cuối 24/06**, tồn dành riêng cho dòng 20 vẫn là **5 bộ**, giá trị **400.000 đồng**. Đừng chuyển số này vào doanh thu hoặc giá vốn tháng/ngày 24 vì chưa giao theo dữ kiện. Không chuyển 4 bộ tồn của MO-M20 vào dòng 10, bất kể cách giải thích “cũng là bộ thành phẩm”.

## 9. Đối soát cuối ngày và đối soát toàn đơn

### 9.1. Đến hết 24/06

| Chỉ tiêu | SO-M6/10 | SO-M6/20 | Ghi chú |
|---|---:|---:|---|
| Nhu cầu ban đầu | 10 bộ | 5 bộ | Dòng riêng |
| Lũy kế giao | **6 bộ** | **0 bộ** | Chỉ dòng 10 đã có giao/billing |
| Còn phải giao | **4 bộ** | **5 bộ** | Không cộng vào doanh thu |
| Còn phải sản xuất | **4 bộ** | **0 bộ** | Dòng 20 đã hoàn thành từ 23 |
| Tồn riêng thành phẩm | Không giả định có 4 bộ còn lại | **5 bộ**, **400.000 đồng** | Dòng 10 còn thiếu X cho phần còn lại |
| Revenue đã ghi theo ca | **900.000 đồng** | **0 đồng** | Billing cùng ngày giao |
| Giá vốn tương ứng đã giao | **600.000 đồng** | **0 đồng** | Không ghi 400.000 dòng 20 vào COGS sớm |
| Lãi gộp đã giao | **300.000 đồng** | **0 đồng** | Chưa phải lợi nhuận cả đơn |

Số liệu dòng 10 “tồn riêng thành phẩm” ở bảng này **không giả định** có finished goods còn lại chưa giao; theo dữ liệu cuối 24, **4 bộ còn phải sản xuất**. Nếu hệ thống thực tế có quantity đã GR nhưng chưa giao, đó là một tập sự kiện khác và phải kiểm tra chứng từ trước khi điền tồn.

### 9.2. Đến hết 25/06

| Chỉ tiêu | SO-M6/10 | SO-M6/20 | Toàn SO-M6 |
|---|---:|---:|---:|
| Số bộ được giao | **10** | **5** | **15** |
| Doanh thu | **1.500.000** | **700.000** | **2.200.000** |
| Giá vốn | **1.000.000** | **400.000** | **1.400.000** |
| Lãi gộp | **500.000** | **300.000** | **800.000** |
| Còn phải giao | **0** | **0** | **0** |
| Tồn riêng thành phẩm còn lại | **0 bộ** | **0 bộ** | **0 bộ** |

Công thức kiểm tra:

~~~text
Revenue SO-M6 = 10 x 150.000 + 5 x 140.000
              = 1.500.000 + 700.000 = 2.200.000 đồng
COGS SO-M6    = 10 x 100.000 + 5 x 80.000
              = 1.000.000 + 400.000 = 1.400.000 đồng
Gross profit  = 2.200.000 - 1.400.000 = 800.000 đồng
~~~

So với dự toán **trước** khi thêm X: tổng giá vốn dự kiến cũ là **900.000 + 400.000 = 1.300.000 đồng**, lợi nhuận gộp cũ **900.000 đồng**. Sau thay đổi, giá bán vẫn **2.200.000**, giá vốn **1.400.000**, lợi nhuận **800.000**: mức giảm **100.000 đồng** chính là 10 linh kiện X × 10.000 đồng. Không gán mức giảm này cho MO-M20.

### 9.3. Cách kiểm chứng FI/CO mà không nhân đôi chi phí

1. **PP order costing:** theo MO-M10 và MO-M20, kiểm tra chi phí thực/cost estimate và đối tượng nhận chi phí, phân loại component X.
2. **MM goods movements:** đối soát 10 X được issue thực tế cho MO-M10 theo chứng từ; không suy ra issue chỉ vì reservation đã tồn tại.
3. **Stock valuation:** xác định sales-order stock E hoặc cấu hình tương đương có **valuated/non-valuated** hay không; tùy thiết kế, thời điểm FI ghi COGS và cách settlement khác nhau.
4. **SD PGI/delivery:** số lượng đã giao từng ngày và sales order item reference; không lấy goods receipt nội bộ làm doanh thu.
5. **Billing/FI revenue:** theo giả định bài, giao và invoice cùng ngày; xác nhận FI accounting document được post, không chỉ billing đã tạo.
6. **CO-PA/Margin Analysis:** tổng revenue/COGS/margin của hai dòng phải giải thích bằng cùng định nghĩa; không cộng một khoản cost settlement **lần nữa** nếu đã chuyển vào COGS.

Trong bài, **giá vốn của số đã giao bằng chi phí cuối trên mỗi bộ** là **quy tắc dữ liệu thực hành**. Không suy ra mọi hệ thống SAP MTO đều hạch toán COGS ngay bằng cách nhân standard unit cost × PGI quantity; thực tế có cost flow theo sales-order stock, valuated/non-valuated E stock, costing variant, production variance và settlement.

## 10. Khi ngày giao sớm gây nhu cầu thay đổi nguồn cung

### 10.1. Các lựa chọn hợp lệ nhưng không được giả định tự động

| Hướng ứng phó | Điều cần xác nhận | Ảnh hưởng có thể phát sinh |
|---|---|---|
| **Expedite component X** | Supplier thực sự giao trước 24 được không, QM/inbound có kịp? | Giá mua, premium freight, cập nhật PO/MRP, cost estimate |
| **Chia delivery 6 + 4** | Khách đồng ý và hệ thống cho partial delivery theo item | Schedule line, production/GR/PGI, billing hai đợt |
| **Tăng ca hoặc đổi work center** | Calendar, operator, setup, chất lượng, authority | Capacity, routing, overtime cost |
| **Reallocate stock chung** | Có thật là stock chung không, quyền phân bổ ra sao? | ATP và ưu tiên khách; không được áp dụng cho tồn riêng khác khi cấm |
| **Transfer giữa special stocks** | Có movement được hỗ trợ và phê duyệt, vật tư tương thích, valuation/tax/cost impact | Thay đổi ownership/account assignment và audit trail; **không có trong ca SO-M6** |
| **Re-negotiate requested date** | Customer acceptance, SLA và hợp đồng | Confirmed delivery update và ngoại lệ phục vụ |

Với dữ liệu **nha-may**, chỉ **giao 6 ngày 24, 4 ngày 25** là phương án đã được hai bên chấp thuận. Các cách khác là **scenario phân tích**, không được thay thế câu trả lời của ca nếu không công bố dữ liệu giả định mới.

### 10.2. Quy tắc xử lý ngoại lệ giao hàng

~~~mermaid
flowchart TD
    A["Khách muốn ngày giao sớm hơn"] --> B["Đọc SO/item, tồn riêng, lệnh và reservation"]
    B --> C{"Component đủ trước ngày mới?"}
    C -->|Không| D["Xác định lượng có thể hoàn tất trước ngày mới"]
    C -->|Có| E["Kiểm tra routing/capacity, QM, logistics"]
    D --> F{"Có được giao tách và khách duyệt?"}
    F -->|Có| G["Ghi confirmed quantity/date từng đợt"]
    F -->|Không| H["Escalate: cung ứng khác hoặc thương lượng lại"]
    G --> E
    E --> I{"Lịch thi công và kiểm soát tồn khả thi?"}
    I -->|Có| J["Cập nhật kế hoạch có dấu vết, thực thi và đối soát"]
    I -->|Không| H
    J --> K["Kiểm chứng delivery, billing, cost, remaining quantity"]
~~~

Không “giải” thiếu X bằng cách kéo dài lệnh/dự báo trên giấy, cũng không chọn hành động xuất tồn sai account assignment chỉ vì một tín hiệu ATP tổng đang cho thấy có vật tư trong plant.

## 11. Mẫu hồ sơ quyết định cho thay đổi ngày giao

Một quyết định lập kế hoạch tốt phải ghi **bản cũ, bản mới, điều kiện, chấp thuận và bằng chứng**.

| Trường hồ sơ | Giá trị áp dụng SO-M6 |
|---|---|
| Case/branch | **nha-may / NM-06 / Lắp ráp theo đơn bán** |
| Source demand | **SO-M6**, items **10** và **20**, khách **KH-M** |
| Production link | **MO-M10 → item 10**, **MO-M20 → item 20** |
| Customer request | Đẩy hạn giao đủ **26/06 → 24/06** |
| Approved design change | Thêm **1 X/bộ** cho item 10, giữ nguyên giá bán |
| Supply constraint | Cần **10 X**, có **6**, thêm **4 ngày 25/06** |
| Baseline plan | Ngày đề nghị giao đủ 24/06 không đạt theo vật tư đã biết |
| Approved delivery plan | Item 10 **6 bộ 24/06 + 4 bộ 25/06**; item 20 **5 bộ 25/06** |
| Restricted alternative | Không xuất **4 bộ item 20** cho item 10 |
| Cost impact | Item 10 **90.000 → 100.000 đồng/bộ**, tăng 100.000 đồng toàn item |
| Evidence needed | Sales order schedule, MRP stock/requirements, production order components, X receipts, stock segment, delivery/PGI, billing, FI/CO |
| Owner/sign-off | Sales, production planning, purchasing, warehouse và FI/CO theo quyền dự án |

Đối với WBS, dùng **mẫu tương tự** nhưng thay root demand bằng **project/WBS element, milestone và project stock/cost assignment** được phê duyệt; phải ghi **một phương án nghiệp vụ khác**, không âm thầm chuyển mã SO-M6 sang WBS.

## 12. Ma trận kiểm thử SIT/UAT theo sự kiện và chứng từ

Các test bên dưới là **kịch bản cần chạy**, không phải bằng chứng đã được tạo trên SAP. Từng test phải có dataset cô lập hoặc trạng thái được reset rõ ràng, user/role và mốc thời gian.

| TC | Điều kiện đầu vào | Expected result và bằng chứng |
|---|---|---|
| **PL01 – Demand link** | SO-M6 có item 10 và 20 | MO-M10 tham chiếu item 10; MO-M20 item 20; không peg nhầm |
| **PL02 – Initial cost** | Item 10 chưa thêm X | Unit cost 90.000; planned 10 bộ = 900.000 theo baseline |
| **PL03 – Change approved** | Sau release, khách duyệt thêm 1 X/bộ item 10 | Order component/reservation được cập nhật **có dấu vết**, need 10 X |
| **PL04 – Component gap** | Trước 25/06 chỉ có 6 X | Shortage 4 X, không confirm 10 bộ đủ vật tư cho 24/06 |
| **PL05 – Requested vs confirmed** | Khách đề nghị 26/06 → 24/06 đủ 10 | Không đánh dấu full 10 confirmed 24 thiếu căn cứ |
| **PL06 – Partial plan** | Khách duyệt giao tách | Item 10 schedule/plan: **6 ngày 24**, **4 ngày 25** |
| **PL07 – Capacity check** | Chưa có routing/capacity chi tiết | Yêu cầu xác minh capacity trước cam kết thực tế; không dựng giờ máy giả |
| **PL08 – Item 20 ready** | MO-M20 đủ 5 bộ ngày 23/06 | Cả 5 nằm ở **tồn riêng item 20** đến ngày giao |
| **PL09 – Item 10 first delivery** | 6 bộ dòng 10 hoàn tất/được phép xuất ngày 24 | PGI 6 theo item 10, billed revenue 900.000, COGS 600.000 theo ca |
| **PL10 – Inventory 24/06** | Sau khi giao 6 dòng 10 | Item 20 vẫn tồn 5 bộ, giá trị **400.000**; không tự tạo 4 thành phẩm dòng 10 |
| **PL11 – X replenishment** | 4 X về 25/06 | Material document/available stock chứng minh 4 X đủ điều kiện trước khi issue |
| **PL12 – Item 10 finish** | 4 X bổ sung, công suất đạt theo ca | Có thể hoàn tất/GR 4 dòng 10, không phát sinh duplicate output |
| **PL13 – Item 10 second delivery** | Ngày 25 giao 4 dòng 10 | Revenue tăng 600.000, COGS tăng 400.000, item 10 còn giao 0 |
| **PL14 – Item 20 delivery** | Giao 5 dòng 20 ngày 25 | Revenue 700.000, COGS 400.000; stock item 20 về 0 |
| **PL15 – No cross-use** | Thử lấy 4 bộ **item 20** cho yêu cầu **item 10** | **Bị từ chối**; chứng từ không post trái account assignment/stock segment |
| **PL16 – Cost increase** | X 10 cái × 10.000 | MO-M10 unit cost 100.000, total 1.000.000; không cộng X hai lần |
| **PL17 – Final finance** | Hai dòng giao/billing xong 25/06 | Total revenue **2.200.000**, COGS **1.400.000**, margin **800.000** |
| **PL18 – Missing X late** | 4 X không available ngay 25 trong test lỗi riêng | Không cho issue/confirm/ship 4 bộ thiếu tiền đề; nêu lại ngày cam kết |
| **PL19 – Partial posting retry** | Gửi lặp xác nhận/GR/delivery theo interface nếu có | Không tăng số lượng gấp đôi; lưu original–retry reference |
| **PL20 – Reversal/return** | Đảo nhầm PGI trong test cô lập | Net delivery/stock/COGS đúng, có chứng từ đảo và kỳ hợp lệ |
| **PL21 – WBS variant** | Dự án test riêng đã cấu hình WBS/project stock Q | Truy demand/production/stock/cost đúng WBS; không xuất stock WBS khác |
| **PL22 – Authorization** | Role không được phép reassign/special-stock transfer | Không post được, không có side effects kho/kế toán |
| **PL23 – Wrong stock report** | Báo cáo plant cộng E/Q/stock chung | Không coi tổng plant là ATP available cho item 10 nếu stock dành riêng |
| **PL24 – Cross-period/reporting** | Revenue/billing và PGI có thể khác kỳ trong hệ thống thật | So posting date, FI/CO và policy; không suy ngày từ sales order header |

**PL21 là test design cho một kiến trúc WBS độc lập**: không có WBS ID trong dữ liệu SO-M6 nên **không báo PASS/FAIL từ số liệu ca**. Test WBS chỉ thực thi khi dự án cung cấp WBS master, project stock và cost object thật.

### 12.1. Negative test trọng yếu: xuất nhầm tồn riêng

~~~gherkin
Feature: Bảo vệ tồn riêng của các dòng SO-M6
  # Tình huống kiểm thử được xây dựng từ PRACTICE_CONTEXT nha-may.

  Scenario: Cấm dùng bốn bộ của dòng 20 để giao dòng 10
    Given SO-M6 item 10 còn thiếu 4 bộ vào hết ngày 24/06
      And stock của SO-M6 item 20 có 5 bộ đã hoàn thành từ 23/06
      And không có quyền/chứng từ chuyển tồn giữa hai dòng
    When người dùng cố cấp 4 bộ thuộc item 20 cho delivery của item 10
    Then hành động phải bị từ chối theo thiết kế tồn riêng
      And không có material document / PGI hợp lệ lấy 4 bộ item 20 cho item 10
      And tồn riêng item 20 vẫn là 5 bộ, trị giá 400000 đồng
      And item 10 vẫn còn nhu cầu sản xuất/giao 4 bộ

  Scenario: Cho phép giao phần có đủ linh kiện X
    Given item 10 có đủ X và năng lực để hoàn tất 6 bộ ngày 24/06
      And khách đã chấp thuận giao tách 6 cộng 4
    When hoàn tất GR, delivery, PGI và billing 6 bộ item 10
    Then lũy kế giao item 10 bằng 6 bộ
      And doanh thu tương ứng là 900000 đồng
      And giá vốn tương ứng là 600000 đồng
      And remaining item 10 bằng 4 bộ
~~~

## 13. Cách lưu bằng chứng đủ để kết luận

| Evidence ID | Mục tiêu | Chứng từ/giá trị cần đọc |
|---|---|---|
| **EV01** | Nhu cầu trước/sau | SO-M6 items, ngày 26 → đề nghị 24, confirmed 24/25, approval khách |
| **EV02** | Sản xuất gắn đúng item | MO-M10, MO-M20, requirements/stock segmentation |
| **EV03** | Thay đổi kỹ thuật | Duyệt 1 X/bộ, 10 X cần, reservation/component list sau release |
| **EV04** | Availability X | Tồn 6 X trước 25; 4 X receipt 25, stock status |
| **EV05** | Kế hoạch và thực thi 24 | Confirmation/GR 6 dòng 10, delivery/PGI 6, billing |
| **EV06** | Không xuất sai tồn | Negative test log, source/target stock before/after, không có material movement |
| **EV07** | Giữ tồn dòng 20 | Báo cáo stock của item 20 cuối 24, **5 bộ/400.000 đồng** |
| **EV08** | Thực thi 25 | Confirmation/GR/PGI 4 dòng 10 và PGI 5 dòng 20; references |
| **EV09** | Tài chính theo item | FI revenue/COGS, production costs và cost object/stock valuation |
| **EV10** | Đối soát toàn đơn | 2.200.000 doanh thu, 1.400.000 COGS, 800.000 margin, remaining 0 |
| **EV11** | WBS khi có dự án thật | WBS/project stock Q, order/stock/cost references và auth |
| **EV12** | Quyết định & audit | Change/approval, timestamp, defect, retest và người sign-off |

Bằng chứng **chưa được thu thập** không thể được thay bằng cột Expected. Khi chạy SIT/UAT, ghi số chứng từ **thực tế** và trạng thái **NOT RUN / PASS / FAIL / BLOCKED**, cùng user role, ngày giờ, company code/plant, fiscal period, currency và các bộ lọc báo cáo. Nếu số liệu tài chính không đúng nhưng quantity đúng, phải điều tra **costing/valuation/settlement và FI account determination** trước khi báo lỗi điều độ.

### 13.1. Checklist dữ liệu cần bảo toàn theo từng item

- **SO-M6/10:** order reference, X đã issue, good output, quantity giao 6 + 4, COGS 600.000 + 400.000, revenue 900.000 + 600.000.
- **SO-M6/20:** order MO-M20, good output 5 từ 23/06, stock riêng 5 cuối 24/06, delivery 5 ngày 25, COGS 400.000, revenue 700.000.
- **Tổng:** các giá trị financial chỉ cộng ở cùng tiền tệ **đồng**, cùng phạm vi kỳ và sự kiện đã ghi; không trộn cost WBS hoặc nhánh NM-06 khác.
- **Stock:** luôn so với **sales order number + item** hoặc **WBS** và special-stock indicator/stock type, không chỉ material + plant.
- **Audit:** phân biệt requested date, confirmed date, planned production date và actual posting date.

## 14. Sai lệch hay gặp khi rút ngắn ngày giao

| Hiện tượng | Nguyên nhân khả dĩ | Bước kiểm tra đầu tiên |
|---|---|---|
| Sales order xác nhận đủ 10 ngày 24 nhưng X mới có 6 | ATP/CTP, availability hoặc confirmed dates chưa được cập nhật | Component requirement và 4 X receipt date |
| MRP tạo đề xuất nhưng không thể release sản xuất | Planned order chưa có capacity/material đủ, lỗi master/routing | Planned order → production order, missing parts và work center |
| Cập nhật BOM X nhưng MO-M10 không có X | Order đã release giữ component snapshot cũ | Production order components, change history, reservation |
| Line 10 giao thừa, line 20 thiếu 4 | Lấy sai sales-order stock/pegging | SO item reference trên GI/stock segment |
| SO-M6/20 tồn 5 nhưng hệ thống báo available cho item 10 | Báo cáo tổng plant không lọc special stock E | Material/plant/SO item/special stock, movement quyền |
| X đủ vào ngày 25 nhưng vẫn chưa thể giao 4 | Receipt chưa available, QM status, capacity/logistics chưa đạt | Actual GR X, GI/confirmation/finished GR và delivery |
| Doanh thu dòng 10 1,5 triệu nhưng giá vốn chỉ 900.000 | Chưa phản ánh X 100.000 hoặc báo cáo đang lấy cost estimate cũ | Component issue, cost object, COGS valuation/settlement |
| Giá vốn dòng 10 bị 1,1 triệu | Cộng X 100.000 lần nữa lên cost 1 triệu đã bao gồm X | Order cost + posting/settlement reference |
| Dòng 20 ghi doanh thu 24/06 dù giao 25 | Lệch date basis hoặc billing sai ngày | Delivery/PGI, billing FI posting date |
| FI/CO margin khác 800.000 | Khác valuation, price variances, cost settlement, account mapping hoặc cutoff | Cost object, FI journal, profitability report cùng kỳ/ledger |
| WBS stock bị lấy cho sales order khác | Special stock/account assignment hoặc quyền chuyển sai | WBS element, special stock Q, movement/reference |
| Replan lặp tạo hai lần reserved X | Một event xử lý lại tạo thêm order/reservation | Requirement ID, planned/production order link, retry history |

Phân tích chênh lệch phải theo từng **mốc thời gian**. Chỉ cần so báo cáo chụp 24/06 với báo cáo cuối 25/06 mà không nêu “as-of” đã có thể tạo sai kết luận về hàng còn phải giao.

## 15. Bài tập tự kiểm tra

### Đề bài – chỉ dùng dữ liệu NM-06, nhánh SO-M6

**Câu 1.** Vì sao yêu cầu giao đủ 10 bộ dòng 10 ngày 24/06 không được xác nhận là khả thi chỉ từ dữ liệu vật tư? Lượng nào thiếu và ngày nào mới về?

**Câu 2.** Lập bảng confirmed delivery cho hai dòng SO-M6 sau khi khách chấp thuận giao tách. Dòng 20 hoàn thành trước có được giao thay cho dòng 10 không?

**Câu 3.** Tính tổng chi phí trước và sau thay đổi thêm X cho MO-M10, mức tăng chi phí và mức giảm lãi gộp nếu giá bán giữ nguyên.

**Câu 4.** Cuối 24/06, tính revenue, COGS và gross profit của dòng 10 đã giao; xác định remaining quantity của dòng 10 và tồn riêng của dòng 20.

**Câu 5.** Đến hết 25/06, tính doanh thu, COGS, lãi gộp của từng dòng và toàn SO-M6. Số dư tồn riêng và lượng còn phải giao là bao nhiêu?

**Câu 6.** Một nhân viên lấy 4 bộ đã hoàn thành của MO-M20 để giao SO-M6/10. Phải kiểm tra những tham chiếu nào, và expected trong dữ liệu thực hành là gì?

**Câu 7.** Giả sử dự án thực dùng WBS/project stock thay cho sales order stock: nêu ít nhất bốn khác biệt về đối tượng demand/stock/cost và bằng chứng cần kiểm chứng. Có được coi SO-M6 đã có WBS không?

**Câu 8.** Vì sao dù 4 X được nhận ngày 25, chỉ từ thông tin này chưa thể suy ra một lịch sản xuất từng giờ chắc chắn hoàn tất trước giờ xe rời kho?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. MO-M10 cần **10 X**, trước 25/06 chỉ có **6 X**, thiếu **4 X** và bốn X chỉ về **25/06**. Kế hoạch giao đủ 10 vào **24/06** không khả thi theo material availability hiện biết.
2. Dòng **10: 6 bộ ngày 24/06, 4 bộ ngày 25/06**. Dòng **20: 5 bộ ngày 25/06**, hoàn thành từ 23/06. **Không** được lấy tồn riêng của dòng 20 để giao dòng 10 theo kiểm soát của ca.
3. Trước: **10 × 90.000 = 900.000 đồng**. Sau: **10 × 100.000 = 1.000.000 đồng**. Tăng **100.000 đồng**, mức giảm lợi nhuận gộp dòng 10 cũng **100.000 đồng** vì doanh thu không đổi.
4. Cuối 24/06, item 10 giao 6 bộ: **revenue 900.000**, **COGS 600.000**, **gross profit 300.000 đồng**; còn **4 bộ phải sản xuất/giao**. Item 20 vẫn có **5 bộ tồn riêng**, giá trị **400.000 đồng**.
5. Dòng 10: **1.500.000 / 1.000.000 / 500.000 đồng**. Dòng 20: **700.000 / 400.000 / 300.000 đồng**. Tổng: **2.200.000 / 1.400.000 / 800.000 đồng**. Cả hai dòng **không còn tồn riêng thành phẩm hoặc lượng phải giao** theo ca.
6. Kiểm tra sales order/item, production order, special stock/stock segment, material document/PGI, delivery item, quantity before/after và quyền movement. **Expected: từ chối** xuất 4 bộ của dòng 20 cho dòng 10; tồn dòng 20 vẫn **5 bộ/400.000 đồng** tại hết 24/06.
7. WBS là **đối tượng dự án**; project stock có thể mang special stock **Q**, cost/budget gắn WBS và cần kiểm tra network/milestone/settlement. Sales-order-related MTO gắn SO item và có thể dùng special stock **E**. **Không**, nhánh SO-M6 không cung cấp mã WBS nên không được bịa số dự án.
8. Cần routing/operation durations, finite work-center calendar, setup, staging, QM release (nếu có), goods receipt, picking/loading và cutoff vận chuyển. Đầu vào X tới ngày 25 chỉ giải quyết **một điều kiện**; kế hoạch được chấp thuận trong ca vẫn phải kiểm tra thực thi thực tế.

</details>

## 16. Checklist nghiệm thu kế hoạch khi khách đẩy ngày giao sớm

- [ ] Ghi đúng **PRACTICE_CONTEXT nha-may, NM-06, nhánh SO-M6**; không gộp số với các nhánh độc lập.
- [ ] Có bản **requested 26/06 → đề nghị 24/06** và bản **confirmed delivery 6+4 ngày 24/25** được khách duyệt.
- [ ] SO-M6/10 và SO-M6/20 đều có **production order, demand/stock segment và tham chiếu riêng** đúng cấu hình.
- [ ] MO-M10 đã phản ánh **1 X/bộ × 10**, có 6 X trước 25, thiếu 4 X và dữ liệu receipt từ 25/06.
- [ ] Có kiểm tra **routing, finite capacity, setup, quality và logistics cutoff**; không đoán lịch giờ từ dữ liệu thiếu.
- [ ] Không lấy **tồn riêng 5 bộ/400.000 đồng** của dòng 20 để giao dòng 10; đã chạy negative test và giữ bằng chứng.
- [ ] Từng lần confirmation, goods receipt, delivery/PGI và billing có **document references**, quantity và posting dates.
- [ ] Hết 24/06 item 10 đã giao **6**, còn phải sản xuất/giao **4**; item 20 vẫn **5 bộ** tồn riêng.
- [ ] Hết 25/06 item 10 giao đủ **10**, item 20 giao đủ **5**, cả hai không còn phải giao.
- [ ] Tài chính từng item đúng: **item 10 1.500.000/1.000.000/500.000**, **item 20 700.000/400.000/300.000** (revenue/COGS/margin).
- [ ] Tổng đúng **2.200.000 doanh thu, 1.400.000 giá vốn, 800.000 lãi gộp**; chi phí X **100.000** chỉ được tính một lần.
- [ ] Nếu ứng dụng WBS, có **WBS ID và project stock/cost evidence độc lập**; không gán số SO-M6 sang WBS khi dữ liệu không cung cấp.
- [ ] Người có thẩm quyền đã ký **phương án giao tách, ngoại lệ, chi phí tăng, kiểm thử và đối soát**.

**Kết luận nghiệp vụ:** khi hạn giao bị kéo sớm, lệnh sản xuất dành riêng cho đơn bán hoặc WBS phải được lập kế hoạch từ **cầu có định danh → khả dụng vật tư → năng lực thực thi → nguồn cung/stock được phép → ngày giao đã cam kết → chứng từ và chi phí thực tế**. Với SO-M6, giải pháp đúng là **bảo vệ hai dòng đơn khỏi dùng tồn lẫn nhau**, giao dòng 10 theo **6 bộ ngày 24 và 4 bộ ngày 25**, giữ 5 bộ dòng 20 để giao ngày 25, rồi đối soát **2.200.000 doanh thu, 1.400.000 giá vốn và 800.000 lãi gộp**. Đây là kết quả của **tình huống được phê duyệt**, không phải quyền tự động bỏ qua kiểm tra năng lực hoặc quy tắc tồn riêng trong một hệ thống SAP thực.
