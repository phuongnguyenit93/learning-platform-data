# Đối chiếu thời điểm bắt đầu và kết thúc sau khi chuyển lịch sang thực thi

## 1. Tại sao phải đối chiếu thời điểm sau khi lập lịch PP/DS?

Một kế hoạch **SAP Production Planning and Detailed Scheduling (PP/DS)** có thể hoàn toàn khả thi trên bảng lập lịch nhưng không còn được bảo toàn khi nó chuyển sang **lệnh sản xuất**, được **phát hành cho xưởng**, được nhận vào **MES** hoặc khi máy thực sự vận hành. Các chênh lệch thường gặp:

- Trên PP/DS, công đoạn A bắt đầu lúc 08:00; lệnh thực thi lại có **scheduled start** 08:30 do lịch làm việc/routing khác nhau.
- PP/DS tính dừng máy từ 12:00 đến 13:00, nhưng hệ thống thực thi chưa nhận **capacity block** nên tự sắp công đoạn xuyên qua giờ bảo trì.
- Người vận hành xác nhận lúc 14:20 cho việc đã xảy ra lúc 14:00; người xem nhầm **giờ nhập hệ thống** thành **giờ bắt đầu thực tế**.
- Máy nghỉ thêm 30 phút nhưng màn hình vẫn giữ kết thúc B 17:00; nếu không có tăng công suất hoặc giảm duration hợp lệ, đây là một lịch **không khả thi**.
- Một lệnh ưu tiên được kéo vào khoảng đã cố định cho lệnh khác, dẫn tới **resource conflict** và sai cam kết giao hàng.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS** của mô-đun **SAP_FUNCTIONAL**. Người học cần kiểm chứng nghiệp vụ giữa **PP/DS – SAP PP/PP-PI – MES – PM/EAM – MM/FI/CO** ở mức liên kết phù hợp, đối chiếu dữ liệu chủ, lệnh, xác nhận và chứng từ để chẩn đoán sai lệch. **Đích trực tiếp của bài này là đối chiếu thời điểm bắt đầu/kết thúc**, không phải tính lại toàn bộ giá thành nhà máy.

### Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt **thời điểm kế hoạch trên PP/DS**, **thời điểm dự kiến tại lệnh thực thi** và **thời điểm thực tế từ xác nhận**.
2. Đọc đúng **ngày, giờ, time zone, lịch ca, capacity availability, setup, sequence, downtime, firming status và trạng thái lệnh**.
3. Truy một **PP/DS operation/activity** sang **production/process order operation/phase** và nguồn xác nhận MES nếu có.
4. Kiểm tra lịch có vi phạm **tính liên tục, giới hạn tài nguyên đơn máy, khoảng bảo trì và hạn giao** sau khi chuyển lịch hay không.
5. Phân biệt **thay đổi lịch thật** với **độ trễ truyền thông điệp, nhập bù hoặc xác nhận lặp**.
6. Tính và giải thích **độ lệch giữa hai bản lịch**, **độ trễ thực thi**, **tác động tới ngày giao** và bước phối hợp khi công suất không còn đủ.

> **Dữ liệu thực hành:** bài dùng tình huống `nha-may`, nhà máy `NM01`, tháng 06/2026, giờ Việt Nam. Dữ liệu về lập lịch máy `MX-01` và bảo trì `EQ-01` là **nhánh riêng**; không cộng các số lượng, chi phí của nhánh lắp ráp `MO-06`, MTO hay mẻ `ME-20` vào kế hoạch máy này. Các tên ứng dụng SAP và khả năng tích hợp được kiểm theo release/cấu hình của môi trường; không giả định mọi hệ thống đều dùng MES hoặc APO phân tán.

## 2. Bối cảnh thực hành: đúng dữ kiện nhà máy NM01

Tình huống gốc quy định **ngày 22/06/2026**, thiết bị thực hiện công việc trên máy **`MX-01`**, một ca **08:00–17:00**, dừng bảo trì đã duyệt **12:00–13:00**. Máy **không chạy song song**, mỗi công đoạn phải chạy **liên tục**; đổi sản phẩm cần **1 giờ liên tục**.

| Đối tượng / ràng buộc | Dữ liệu gốc | Ý nghĩa với lịch |
|---|---|---|
| Nhà máy | `NM01`, ngày 22/06/2026 | Cùng nhà máy và cùng ngày làm việc. |
| Máy/resource | `MX-01` | Một công việc chiếm máy tại một thời điểm. |
| Ca làm việc | 08:00–17:00 (giờ Việt Nam) | Khoảng ca tổng 9 giờ. |
| Dừng máy có kế hoạch | **12:00–13:00** | Trừ 1 giờ khả dụng; không chạy sản xuất/setup trên máy trong khoảng này. |
| Lệnh **A** | **4 giờ liên tục**, hạn **12:00** | Phải hoàn tất A không muộn hơn 12:00 để đúng hạn. |
| Lệnh **B** | **3 giờ liên tục**, hạn **17:00** | Phải hoàn tất B không muộn hơn 17:00 để đúng hạn. |
| Chuyển sản phẩm giữa A và B | **1 giờ liên tục** | Chiếm máy theo giả định; không chẻ qua giờ bảo trì. |
| Khả năng xử lý đồng thời | **Không** | Không có chồng lấn A, B, setup hay downtime trên cùng máy. |
| Lệnh A đã cố định | Có trong tình huống kiểm tra lệnh gấp | Không được chen lệnh gấp vào 08:00–12:00. |
| Tăng thời gian dừng máy | Thêm **30 phút sau 13:00** trong nhánh kiểm thử | B sớm nhất kết thúc **17:30** khi tăng ca được duyệt. |
| Lệnh gấp bổ sung | Cần **60 phút** trong nhánh kiểm tra riêng | Không có giờ trống trong lịch cơ sở. |

**Thông tin bảo trì gắn với ca:**

- Thiết bị **`EQ-01`** tại vị trí chức năng **`FL-01`**, ngưỡng bảo dưỡng **2.000 giờ**.
- Số đo trước đó **1.995 giờ**; số đo **2.001 giờ** mang **giờ đo 16:00 ngày 21/06**, nhưng chỉ được **nhập bù 08:00 ngày 22/06**.
- Lượt kiểm tra cuối 21/06 mới thấy 1.995, còn lượt **08:15 ngày 22/06** đã thấy đủ điều kiện tới hạn.
- Việc bảo trì được bố trí trong **khoảng dừng 12:00–13:00 ngày 22/06**.

**Không suy thêm từ dữ liệu gốc:** bối cảnh **không cung cấp** production order numbers SAP, actual MES start/end, approval của tăng ca, lịch ca tiếp theo, work center ID hay quan hệ kỹ thuật tự động giữa `EQ-01` và `MX-01`. Khi thực hành trên tenant, lấy những thuộc tính này từ master/ordernumber thực và đánh dấu *chưa xác minh* cho đến khi có bằng chứng. Không được tự biến giờ **kế hoạch** 14:00 thành giờ **actual** 14:00.

## 3. Ba lớp thời gian cần so sánh

### 3.1. Không trộn ba lớp trong một cột

| Lớp thời gian | Ví dụ dữ liệu | Thuộc hệ thống/đối tượng | Kết luận cho phép |
|---|---|---|---|
| **L0 – lịch PP/DS đã duyệt** | A 08:00–12:00; setup 13:00–14:00; B 14:00–17:00 | PP/DS planned/production order activities trên resource MX-01, planning version và horizon | **Dự kiến** sử dụng công suất. |
| **L1 – kế hoạch thực thi** | Scheduled start/finish của operations trên production/process order, MES dispatch | SAP PP/PP-PI, shop floor/MES | Lịch **đã được chuyển hoặc lập lại** để hướng dẫn thực hiện. |
| **L2 – thực tế thực thi** | Event time: máy bắt đầu/chạy xong A, setup, B; time confirmation | MES, shop floor confirmations, time tickets, PP confirmations | Thời điểm đã xảy ra **khi bằng chứng đủ tin cậy**. |

Tầng L1 **không mặc nhiên bằng** L0: khi chuyển planned order thành production order, hệ thống có thể thực hiện scheduling lại theo routing, work center capacity, scheduling type, floats/margins, calendar hoặc đặc tả integration. Một lệnh đã được release chưa chắc đã được MES nhận đúng bản lịch; ngược lại, MES nhận đúng lịch không chứng minh máy đã chạy.

Tầng L2 cũng không phải thời điểm người dùng **nhấn Save** hay khi IDoc/API **đến hệ thống**. Phải tách **event timestamp** của máy/xưởng khỏi **posting/receipt timestamp**.

### 3.2. Các trường/ngữ nghĩa dễ nhầm

| Tên thường gặp | Ý nghĩa | Cách dùng khi đối chiếu |
|---|---|---|
| **Basic start/finish** của order | Khoảng ngày kế hoạch ở header lệnh; có thể gồm scheduling margins | Chỉ dùng làm **bối cảnh**; có thể không trùng operation detail. |
| **Scheduled start/finish** của operation | Thời điểm điều độ theo work center/routing/capacity | Dùng để so sát L0 và lập L1 cho từng công đoạn. |
| **Actual start/finish** | Thời điểm thực tế được ghi từ confirmations/time events | Chỉ so với lịch khi xác minh nguồn, timezone và trạng thái. |
| **Dispatch/fixed/firmed status** | Hoạt động/lệnh được cố định hoặc đưa xuống xưởng | Kiểm có quyền và lý do đổi lịch sau khi đã giữ chỗ. |
| **Order start/end** tại header | Tổng hợp thời gian lệnh, đôi khi theo first/last confirmed operation | Không thế chỗ start/end của resource activity cần đối chiếu. |
| **Confirmation posting date/time** | Thời điểm chứng từ xác nhận được hạch toán/nhập | Có thể **muộn hơn event time**. |
| **Due date** | Hạn cam kết công việc, ví dụ 12:00/17:00 | So với **end of relevant operation/order** theo yêu cầu giao hàng. |
| **MES planned vs MES actual** | Kế hoạch nhận từ ERP và đo thực tế ở xưởng | Phải lưu riêng hai field và **message version**. |

### 3.3. Bảng khóa đối chiếu

Không ghép hai dòng chỉ vì cùng tên resource. Cần khóa nhất quán:

```text
PlanningScope =
  Plant + PPDSPlanningVersion + PlanningDate/TimeZone +
  Product + Planned/ProductionOrderReference +
  PPDSOperation/Activity + Resource

ExecutionScope =
  Plant + Production/ProcessOrderNumber +
  Operation/Phase + WorkCenter +
  OrderStatus + SchedulingSnapshot

MES/ActualScope =
  Site + Order/Operation + MachineOrEquipment +
  EventType + EventTimestamp + EventId

ReconciliationKey =
  Mapping(PlanningScope.Operation, ExecutionScope.Operation, MES/ActualScope.Operation)
```

Nếu một activity PP/DS “setup” không có operation riêng ở PP, hãy map vào **setup segment/duration** của operation thực thi. Không tự tạo một order giả chỉ để đủ số dòng. Nhiều trường hợp setup time nằm ở **hoạt động trong operation** hoặc sequence-dependent setup của PP/DS; định danh cần xác nhận trong thiết kế PDS/routing và MES.

## 4. Năng lực máy và bài toán lịch hữu hạn

### 4.1. Đếm giờ đúng từ lịch ca

Ca 08:00–17:00 có **9 giờ theo đồng hồ**, nhưng đã dừng máy 12:00–13:00 nên chỉ còn:

```text
Available windows:
  W1 = 08:00–12:00 = 4 giờ
  W2 = 13:00–17:00 = 4 giờ
Total finite capacity = 4 + 4 = 8 giờ

Required exclusive occupancy:
  A production = 4 giờ
  Product-change setup = 1 giờ
  B production = 3 giờ
  Total required = 4 + 1 + 3 = 8 giờ

Remaining slack = 8 - 8 = 0 giờ
```

Vì `MX-01` không cho chạy song song và mỗi activity liên tục, một lịch chỉ khả thi khi từng công đoạn nằm **hoàn toàn trong một khoảng resource available**. Tổng thời lượng vừa bằng công suất **chưa đủ** để bảo đảm có thể sắp lịch theo bất kỳ thứ tự nào: **A phải kết thúc trước hoặc lúc 12:00**, setup và B phải hoàn tất trước hoặc lúc 17:00.

### 4.2. Lịch cơ sở đã được chấp thuận

| Thành phần | Start 22/06 | Finish 22/06 | Duration | Kết quả |
|---|---|---|---|---|
| **A** | **08:00** | **12:00** | **4 giờ** | Đúng hạn 12:00; không chồng bảo trì. |
| **Dừng bảo trì** | **12:00** | **13:00** | 1 giờ | Capacity bằng 0. |
| **Đổi sản phẩm A → B** | **13:00** | **14:00** | **1 giờ** | Liên tục trong ca khả dụng. |
| **B** | **14:00** | **17:00** | **3 giờ** | Đúng hạn 17:00. |

```text
Giờ VN, ngày 22/06/2026
08:00           12:00   13:00  14:00           17:00
 |---------------|-------|------|---------------|
 | A 4h          | PM 1h |Setup | B 3h          |
 | RUN MX-01     | DOWN  | 1h   | RUN MX-01     |
                 ^không khả dụng^
```

Bảo trì là **downtime**, không tính như 1 giờ công suất sản xuất còn trống. Setup cũng **chiếm máy**, không thể dùng cùng giờ để chạy lệnh gấp. Khi test SAP, cần chứng minh capacity view đã loại khoảng downtime và setup đúng cách; không chỉ nhìn text “maintenance planned”.

### 4.3. Vì sao đảo thứ tự có thể sai hạn

Nếu ưu tiên B trước A trong cùng điều kiện ca:

| Thành phần | Start | Finish | Ghi chú |
|---|---|---|---|
| B | 08:00 | 11:00 | 3 giờ liên tục. |
| Setup B → A | 11:00 | 12:00 | 1 giờ liên tục. |
| Dừng bảo trì | 12:00 | 13:00 | Không chạy máy. |
| A | 13:00 | 17:00 | 4 giờ liên tục, nhưng hạn A là 12:00. |

A chậm **5 giờ so với hạn 12:00**, dù khối lượng và tổng capacity vẫn vừa 8 giờ. Đó là lỗi **sequencing/due-date feasibility**, không phải thiếu tổng giờ máy.

## 5. Liên kết các thực thể SAP trước khi kiểm giờ

### 5.1. PP/DS planning objects

Để lập và kiểm lịch, chuyên viên cần xác nhận:

- **Plant/location**, product master được PP/DS planning phù hợp và **production data structure (PDS)**, hoặc dữ liệu công nghệ tương đương theo triển khai.
- **PP/DS resource** `MX-01` (mã bài tập), loại resource có khả năng **finite scheduling**, calendars, capacity availability, setup relationships và activity duration.
- **Operation/activity** của A, setup chuyển sản phẩm và B; đúng resource, thứ tự, constraint, setup matrix/sequence-dependent setup nếu có.
- **Planning version, scheduling horizon, strategy profile, scheduling direction, dispatching/firming settings**; cùng một order có thể khác thời điểm giữa plan versions.
- **Quy tắc dừng máy**: maintenance interval thực sự được biểu diễn thành **non-working time, capacity reduction/block hoặc resource downtime** thích hợp tại PP/DS.
- **Hiệu lực master**: recipe/routing/production version, calendar/time zone và những thay đổi sau lần tạo order.

Trong SAP GUI, môi trường triển khai có thể có **Detailed Scheduling Planning Board** (ví dụ `/SAPAPO/CDPS0` ở các hệ hỗ trợ), **Product View** (ví dụ `/SAPAPO/RRP3`), resource/master views và các ứng dụng Fiori **PP/DS** tương ứng. Tên transaction và số field khác theo phiên bản; xác định công cụ đang dùng thay vì tự giả định user có quyền `/SAPAPO/*`.

### 5.2. SAP PP/PP-PI execution objects

Ở hệ thực thi, với lệnh sản xuất theo tuyến công nghệ có thể kiểm:

- **Production order**: `CO03` để hiển thị, `CO02` nếu được phép thay đổi; với **process order** có giao dịch tương đương `COR3/COR2`. Bài không giả định A/B là process orders.
- **Operation details**: work center, control key, scheduling/actual dates, setup/processing durations, capacity requirements, confirmation status.
- **Order status**: created, released, partially confirmed, finally confirmed, technically completed... tùy thực tế.
- **Operation confirmations**: ví dụ `CO11N`, `CO15` hoặc MES integration; trên process order là phase/confirmation công cụ tương ứng. Phải kiểm **reversal/cancellation** và event IDs.
- **MES dispatch**: bản lịch từ ERP/PP-DS đã nhận phiên bản nào, có ACK hay pending, có được reschedule thủ công ở xưởng hay không.
- **Actual goods movements**: 261, 101 và consumption/backflush nếu cần chứng minh việc thực thi, nhưng **số lượng xuất/nhập không tự cho biết thời điểm máy chạy**.

**Nhận diện độ lệch:** PP/DS activity có time stamps mức phút/giây; PP order header có thể chỉ hiển thị ngày hoặc ca ở một view. So sánh **operation-level schedule** với activity-level PP/DS, không so thời gian 08:00 của máy với “basic start date 22/06” rồi kết luận khớp.

### 5.3. PM/EAM và mối liên kết tài nguyên

Bối cảnh có thiết bị **`EQ-01`** tại **`FL-01`** và dừng máy đã duyệt 12:00–13:00. Trên SAP PM/EAM kiểm **measuring document**, **maintenance notification/order**, người/phòng ban đã duyệt và thời điểm dừng thực tế.

**Quan trọng:** quan hệ giữa **equipment EQ-01**, **functional location FL-01**, **PP work center** và **PP/DS resource MX-01** phải được kiểm chứng từ master/integration thiết kế. Việc có measurement 2.001 và maintenance order **không tự động chứng minh** PP/DS đã khóa capacity đúng 12:00–13:00. Nếu tích hợp PM→capacity chưa cấu hình, planner phải ghi downtime vào resource calendar/availability đúng nghiệp vụ theo thẩm quyền.

## 6. Kiểm tra trước lúc chuyển lịch

### 6.1. Lưu snapshot L0 bất biến để đối chiếu

Trước khi dispatcher gửi lịch xuống sản xuất:

1. Chọn **planning version và ngày 22/06/2026**; xác nhận time zone **Asia/Ho_Chi_Minh (UTC+07:00)** tại màn hình/định dạng export.
2. Xác nhận `MX-01` là tài nguyên **hữu hạn một máy**, không song song. Kiểm capacity quantity, calendar, holiday, shift và downtime **12:00–13:00**.
3. Mở timeline ở **activity granularity**: A **08:00–12:00**, setup **13:00–14:00**, B **14:00–17:00**. Đọc duration và thứ tự từ dữ liệu thực, không suy từ chiều dài thanh Gantt khi zoom khác.
4. Kiểm **due** của A **12:00**, B **17:00**; tính delay = 0 cho cả hai theo lịch cơ sở.
5. Kiểm **firming/dispatch** và tình trạng fixed A; đảm bảo planning heuristic/optimization khác không đang giữ bản chưa commit.
6. Lưu **order activity ID / operation mapping, resource, planned start/finish, version, change timestamp và lịch capacity** trong bằng chứng.
7. Kiểm **overlaps, sequence-dependent setup, finite scheduling alerts, exception messages**; kết luận kế hoạch **feasible** chỉ nếu tất cả ràng buộc pass.
8. Nếu SAP xuất timeline theo UTC, chuẩn hóa múi giờ khi tạo snapshot; **08:00 ICT = 01:00 UTC** cùng ngày, không coi đây là lệch 7 giờ của planner.

**Sản phẩm của bước này:** bảng **L0 approved schedule** có người duyệt/thời điểm và revision, để sau đó không so lịch thực thi với một bản PP/DS đã bị thay đổi.

### 6.2. Khóa phân biệt plan/version

Nếu planner chạy một heuristic tạo **phương án B-before-A** để so sánh, nhưng phương án này chưa được phê duyệt, tuyệt đối không dùng nó làm **baseline** cho MES. Cần phân biệt **simulation plan**, **committed plan**, **dispatched plan** và **latest plan**; thông tin “mới nhất” chưa chắc là lịch đã chuyển xuống xưởng.

## 7. Chuyển sang thực thi: kiểm truyền đúng đối tượng và thời điểm

### 7.1. Cách chuyển phụ thuộc kiến trúc

Hai mô hình thường gặp:

- **SAP S/4HANA embedded PP/DS**: PP/DS và production execution nằm trong hệ S/4HANA tích hợp; conversion/planned-to-production order hoặc thay đổi lệnh tạo dữ liệu thực thi qua các chức năng tiêu chuẩn. Không mặc định cần CIF giữa hai server cho mọi trường hợp embedded.
- **Decentralized SAP APO PP/DS / kết nối hệ ERP**: có thể đồng bộ qua **CIF, qRFC** và các cơ chế integration liên quan; queue/message status có thể khiến lịch PP/DS và ERP tạm thời khác nhau.

**Không suy rằng mọi PP/DS order là “đã chuyển xuống MES” ngay khi sản phẩm được finite scheduled.** Cần xác nhận **order conversion, release, dispatch hoặc scheduling transfer event thực tế** theo quy trình của tenant.

### 7.2. Checklist chuyển giao L0 → L1

| Thứ tự | Kiểm tra | Bằng chứng cần có |
|---:|---|---|
| 1 | Planned/production order ở PP/DS gắn đúng plant, product, quantity và ngày 22/06 | PP/DS order/activity IDs. |
| 2 | Lệnh thực thi được tạo/định danh đúng | Production/process order number và operation/phase IDs. |
| 3 | Work center ↔ PP/DS resource được map đúng | MX-01 + work center và tài nguyên liên quan trong master. |
| 4 | Operation sequencing và setup duration không bị mất | A → setup 1h → B; không nhân đôi setup. |
| 5 | Scheduled start/finish của A đúng L0 | A 08:00–12:00 nếu không có thay đổi được duyệt. |
| 6 | Scheduled start/finish setup và B đúng L0 | Setup 13:00–14:00, B 14:00–17:00. |
| 7 | Downtime PM được nhận và bảo vệ | MX-01 unavailable 12:00–13:00. |
| 8 | Order status / firming / release đúng quy trình | Chưa release ngoài approval; fixed A không bị tự kéo. |
| 9 | MES dispatch nhận đúng revision nếu có | Message/job IDs, ACK, last-update time, operation mapping. |
| 10 | Không có scheduled dates mới không giải thích | Diff L0/L1 = 0 hoặc có approved change reference. |

Sau chuyển, một **production order có thể được schedule lại trong ERP**. Nếu L1 khác L0, trước tiên kiểm **scheduling parameters, routing/work center available capacity, factory calendar, floats, setup treatment, unit/time base, date format/time zone và order status**. Chỉ khi có evidence mới gọi đó là lỗi integration.

### 7.3. Không dùng header dates để che mất lệch operation

Một lệnh có **basic start 22/06** và **basic finish 22/06** vẫn có thể chứa operation B kết thúc **17:30** thay vì **17:00**, hoặc hoạt động setup chồng vào maintenance. Vì thế nghiệm thu phải nằm ở **minute-level activity/operation timestamps** theo resource, ngoài kiểm header dates.

## 8. Đối chiếu L0, L1 và L2 có hệ thống

### 8.1. Bộ công thức thống nhất

Với activity `i`, đặt:

- `P_start(i), P_finish(i)`: giờ kế hoạch PP/DS **đã duyệt** (L0).
- `E_start(i), E_finish(i)`: giờ **scheduled** ở hệ thực thi (L1).
- `A_start(i), A_finish(i)`: giờ **actual event** (L2) khi có xác nhận hợp lệ.
- `D(i)`: giờ hạn của activity/order cần xét.

```text
Transfer start drift  = E_start(i)  - P_start(i)
Transfer finish drift = E_finish(i) - P_finish(i)

Execution start drift  = A_start(i)  - E_start(i)
Execution finish drift = A_finish(i) - E_finish(i)

Actual lateness = max(0, A_finish(i) - D(i))
  Chỉ tính được khi actual finish đã xác minh.

Plan lateness = max(0, E_finish(i) - D(i))
  Dùng cho lịch thực thi chưa có actual.
```

**Đơn vị:** phút, có thể âm/dương. Giữ nguyên event date/time zone và mức chính xác của hệ thống nguồn. Khi field actual thiếu, ghi **N/A – chưa nhận confirmation**, không gán bằng scheduled finish và báo **PASS**.

### 8.2. Ma trận đối chiếu chính

| Activity | L0 PP/DS approved (22/06) | L1 execution *kỳ vọng khi chuyển đúng* | L2 actual | Điều kiện PASS |
|---|---|---|---|---|
| **A** | 08:00–12:00 | **08:00–12:00** | Chưa cung cấp trong dữ liệu gốc | L1−L0 = 0 phút; L2 kiểm riêng sau confirmation. |
| **PM downtime** | 12:00–13:00 | **12:00–13:00** ở capacity/dispatch | PM actual downtime cần log | Không có activity chạy trên MX-01 trong khoảng đó. |
| **Setup A→B** | 13:00–14:00 | **13:00–14:00** | Chưa cung cấp | 1 giờ liên tục; không chồng downtime. |
| **B** | 14:00–17:00 | **14:00–17:00** | Chưa cung cấp | L1−L0 = 0; L1 kết thúc đúng hạn 17:00. |

**L1 là kỳ vọng, không phải kết quả đã quan sát.** Khi làm bài trên tenant, điền cột L1 bằng dữ liệu thật. Nếu chưa có MES/production confirmation, **không ghi giả** L2 để tạo kết quả đẹp.

### 8.3. So đúng mức chi tiết

Nếu production order chỉ có một operation B mang **setup 1h + processing 3h**, trong ERP có thể thấy scheduled start **13:00** và finish **17:00** cho **cả operation B**, còn PP/DS tách setup và processing:

| Mức | Thời gian | Cách quy đổi |
|---|---|---|
| PP/DS B setup activity | 13:00–14:00 | 60 phút setup. |
| PP/DS B processing activity | 14:00–17:00 | 180 phút processing. |
| ERP operation B bao cả setup | 13:00–17:00 | **240 phút tổng operation**, không phải “B chạy sản phẩm 4 giờ”. |

Nếu so chỉ **ERP operation start 13:00** với **PP/DS processing B start 14:00**, sẽ tạo sai lệch giả **−60 phút**. Cần map cùng **activity/component time**. Tương tự, không trừ thêm 1 giờ setup nếu duration operation thực thi đã tính cả setup.

## 9. Tình huống 1 — lịch cơ sở sau chuyển

### 9.1. Đề thực hành

PP/DS có lịch đã duyệt:

- A 08:00–12:00, liên tục.
- MX-01 dừng bảo trì 12:00–13:00.
- Setup chuyển sản phẩm 13:00–14:00, liên tục.
- B 14:00–17:00, liên tục.

Giả sử người học có production order/operation và MES dispatch trên tenant. Hãy:

1. Truy bản PP/DS đã duyệt theo planning version/scheduling horizon.
2. Điền **L1 scheduled start/finish** theo source thực, không tự điền giờ L0.
3. Kiểm resource/work center, setup và downtime.
4. Khi MES/PP có confirmations, điền **L2 actual event start/finish**, đối chiếu field time zone và entered/received time.
5. Xác định mức độ bảo toàn lịch khi L0 và L1 khớp toàn bộ.
6. Xác định **điều kiện bổ sung** để tuyên bố thực thi đúng lịch: L2 phải có event thật, duration hợp lệ, không overlap, không vượt hạn.

### 9.2. Đáp án kỳ vọng

- Khoảng máy khả dụng: **08:00–12:00 và 13:00–17:00**, tổng **8 giờ**.
- Tải chiếm máy: A **4 giờ**, setup **1 giờ**, B **3 giờ**, tổng **8 giờ**.
- **A finish 12:00**, đúng hạn 12:00; **B finish 17:00**, đúng hạn 17:00. **Slack = 0**.
- Nếu **L1 chính xác bằng L0** ở đúng activity level, **transfer time drift = 0 phút** cho các điểm bắt đầu/kết thúc. Đây là **PASS cho đồng bộ lịch**, chưa phải PASS cho thực hiện xong.
- Nếu L2 chưa có, trạng thái **Execution Actual Check = PENDING**, không được kết luận A và B đã vận hành đúng giờ.
- Nếu có MES confirmations được xác minh khớp đúng các mốc L1 thì mới có căn cứ **Execution Timing PASS**; phải đối chiếu thời gian máy và event IDs.

**Một kiểm thử hợp lệ có thể có “TRANSFER PASS / EXECUTION PENDING”**. Đó không phải lỗi: hai lớp dữ liệu phục vụ hai mục tiêu khác nhau.

## 10. Tình huống 2 — bảo trì kéo dài thêm 30 phút sau 13:00

### 10.1. Đề thực hành

Giữ nguyên A **08:00–12:00**. Trong nhánh kiểm thử riêng, MX-01 tiếp tục **dừng thêm 30 phút sau 13:00**. Mỗi bước vẫn phải chạy liên tục: setup 1 giờ và B 3 giờ. Máy không song song. Hãy tính:

1. Khoảng máy khả dụng của buổi chiều còn bao nhiêu trong ca 13:00–17:00?
2. Setup sớm nhất bắt đầu/kết thúc lúc nào?
3. B sớm nhất bắt đầu/kết thúc lúc nào nếu được phép **tăng ca**?
4. Nếu **không phê duyệt tăng ca**, có được tiếp tục show B scheduled finish 17:00 không?
5. Sau khi reschedule PP/DS và chuyển xuống thực thi, điểm so sánh L0/L1 phải dùng **bản lịch nào**?

### 10.2. Đáp án kiểm chứng

Trong nhánh này, downtime mới là **12:00–13:30**, không phải giữ nguyên 12:00–13:00:

| Thành phần | Start | Finish | Duration |
|---|---|---|---|
| A | 08:00 | 12:00 | 4 giờ |
| PM downtime kéo dài | **12:00** | **13:30** | 1,5 giờ |
| Setup A→B | **13:30** | **14:30** | 1 giờ |
| B (nếu tăng ca được duyệt) | **14:30** | **17:30** | 3 giờ |

```text
Chiều máy khả dụng trong ca:
  13:30–17:00 = 3 giờ 30 phút

Công việc còn lại:
  Setup 1 giờ + B 3 giờ = 4 giờ

Thiếu công suất trong ca = 4 giờ - 3 giờ 30 phút = 30 phút

Earliest B finish with approved overtime = 17:30
B due = 17:00
Planned lateness = 30 phút
```

**Nếu được duyệt tăng ca tới 17:30:** lập lịch lại setup và B như bảng; **B kết thúc trễ hạn 30 phút** nên phải báo tác động ngày/giờ giao, chứ không báo “đúng hạn” chỉ vì sản xuất hoàn thành cùng ngày.

**Nếu không được duyệt tăng ca:** B 14:30–17:30 **không khả thi trong ca**, cần chuyển nguyên **công đoạn B liên tục** sang **ca khả dụng tiếp theo**. Bối cảnh không cung cấp ngày/giờ của ca tiếp theo, nên **không tự tạo một ngày kết thúc cụ thể**. Planner cần mở calendar thực và thông báo lại hạn giao.

**Về baseline phiên bản:** lưu lịch ban đầu 08–12/13–14/14–17 là **revision R0**. Nếu có approved change thì rescheduled plan là **revision R1**; chỉ chuyển và so L1 với **R1 approved**. Đồng thời giữ R0 để giải thích vì sao kết thúc B thay đổi **+30 phút** hoặc bị chuyển ca. Không “ghi đè lịch gốc” rồi làm mất lịch sử sai lệch.

## 11. Tình huống 3 — chèn lệnh gấp 60 phút khi A đã cố định

### 11.1. Đề thực hành

A đã được **firmed/fixed** trong 08:00–12:00. Lịch cơ sở dành 13:00–14:00 cho setup A→B và 14:00–17:00 cho B; bảo trì đã chiếm 12:00–13:00. Một lệnh mới cần **60 phút** trên cùng `MX-01`, không được chạy song song. Có thể chen vào lịch mà giữ cả A, B, setup và mọi hạn không?

### 11.2. Đáp án và cách xử lý

**Không.** Tải nguồn lực hiện có **8 giờ** đã dùng trọn **8 giờ khả dụng**. Phần **08:00–12:00** lại cố định cho A nên không được tách A để chen lệnh gấp. Việc điền thêm lệnh gấp vào 12:00–13:00 sẽ **đè lên downtime**, điền vào 13:00–14:00 sẽ **đè lên setup**, và điền vào 14:00–17:00 sẽ **đè lên B**.

Lựa chọn hợp lệ:

- Xin thêm công suất/ca tăng ca **nếu có phê duyệt, nhân lực và điều kiện máy**, rồi cập nhật availability và lập lịch lại.
- Điều độ sang **resource thay thế** nếu master/product/routing cho phép và có đủ công suất; bối cảnh không chứng minh có máy thay thế.
- Thương lượng lại hạn giao hoặc thứ tự ưu tiên, được process owner chấp thuận; sửa lịch và chuyển bản được duyệt xuống thực thi.
- Nếu cần giải phóng A khỏi firming, phải có **quyền, lý do và tác động đến hạn A**; không bỏ fixed flag chỉ để lập lịch không báo lỗi.

**Không thể biến 60 phút thành “free slot” bằng cách đếm bảo trì/setup như giờ sản xuất.**

## 12. Đối chiếu bảo trì và dữ liệu đo có thời gian nhập trễ

### 12.1. Hai thời điểm của measurement khác nhau

Bối cảnh `EQ-01`/`FL-01`:

| Sự kiện | Time | Ý nghĩa |
|---|---|---|
| Measurement trước | **1.995 giờ** | Dưới mốc bảo dưỡng 2.000 giờ. |
| Event máy đo mới | **16:00 21/06/2026**, chỉ số **2.001 giờ** | Đã vượt mốc theo thời điểm thực tế. |
| Nhập bù vào hệ thống | **08:00 22/06/2026** | SAP chỉ bắt đầu thấy record mới từ lần này. |
| Check cuối ngày 21/06 | Thấy **1.995** | Chưa thấy record mới nên chưa xác định đến hạn ở check đó. |
| Check 08:15 ngày 22/06 | Thấy **2.001** | Điều kiện bảo dưỡng đã đạt/vượt. |
| Approved PM window | **12:00–13:00 ngày 22/06** | Cần được phản ánh ở resource capacity để lập lịch khả thi. |

**Điểm chẩn đoán:** nếu planner kiểm ngày 21/06 và thấy máy chưa tới hạn, chưa thể kết luận số đo 2.001 không hợp lệ; có thể nó đã xảy ra nhưng **chưa được nhập**. Ngày 22/06 08:15 phải nhận biết máy đã tới hạn, nhưng **đạt ngưỡng không đồng nghĩa máy buộc dừng ngay 08:15**. Bối cảnh cho lịch bảo trì được duyệt **12:00–13:00**; hệ thống nghiệp vụ cần phân biệt **due status** và **scheduled shutdown**.

### 12.2. Cách kiểm trong SAP PM và PP/DS

1. Truy **measuring point/document** của `EQ-01`: đọc giá trị 1.995/2.001, **measurement date/time** và **entry timestamp**. Trong hệ SAP GUI có các màn hình ví dụ `IK17` để xem danh sách chứng từ đo, tùy quyền.
2. Xác nhận ngưỡng **2.000 giờ**, lượt check trước/sau và maintenance requirement phát sinh hoặc được nhận biết lúc nào.
3. Tìm **maintenance notification/order** gắn `EQ-01`/`FL-01`; nếu bài tập/tenant gán mã như `BT-22` hoặc `PM-22` theo dữ liệu nhà máy thì đối chiếu đúng reference, không tự tạo thêm lệnh bảo trì.
4. Xác nhận lịch bảo trì phê duyệt **12:00–13:00**, người chịu trách nhiệm và trạng thái thực hiện trong PM.
5. Kiểm **resource `MX-01` trong PP/DS**: đã chặn capacity khoảng 12:00–13:00 chưa? Đúng time zone chưa? Có xung đột operation không?
6. Kiểm **MES dispatch**: downtime có được đồng bộ hay ghi nhận trên màn hình xưởng không; nếu PM có downtime mới nhưng MES chưa có, không ghi nhận lịch PP/DS là đã bảo vệ đầy đủ.
7. Sau bảo trì, ghi **actual downtime** và điều chỉnh lịch chỉ khi thời gian thực tế thay đổi so với approved window; lưu change version.

**Không cộng chi phí bảo trì PM vào tải giờ sản xuất A/B**, và không lấy mốc đo **16:00 21/06** làm thời điểm bắt đầu downtime của máy ngày 22/06. Đó là **mốc đo counter** chứ không phải máy đã tạm ngừng.

## 13. Kiểm ngày giờ thực tế từ MES/confirmation

### 13.1. Cấu trúc một event cần đối chiếu

| Thuộc tính | Ví dụ kiểu dữ liệu | Kiểm chứng |
|---|---|---|
| Site / machine | `NM01 / MX-01` | Đúng nguồn đo và work center/resource mapping. |
| Order / operation | Thực tế do tenant cấp | Không gộp hai lệnh A/B vì cùng máy. |
| Event ID / correlation ID | Khóa duy nhất của lần xác nhận | Dùng chống ghi nhận lặp. |
| Event type | Start/Stop/SetupStart/SetupEnd/Confirmation | Chỉ so cặp event cùng activity. |
| **Occurred at** | Thời điểm máy thực tế bắt đầu/kết thúc | Cột **Actual** của L2. |
| **Sent at / received at** | Thời điểm giao diện gửi/nhận | Xác định độ trễ tích hợp, **không thay Actual**. |
| SAP document/posting | Confirmation number, counter, reversal status | Đối chiếu đã hạch toán hay chờ lỗi. |
| Quantity / duration | Good/scrap, actual setup/processing time | Chỉ đối chiếu khi thuộc activity phù hợp. |
| Time zone / precision | ICT hoặc UTC, phút/giây | Chuẩn hóa trước khi tính drift. |

Bối cảnh `nha-may` cũng có ví dụ **riêng** ở lệnh lắp ráp `MO-06`: xác nhận làm lại `CF-16` của ngày 16/06 **xảy ra 14:00**, đến ERP lúc **14:20** và có lần gửi lặp **14:25**. Ví dụ này **không thuộc lịch MX-01 ngày 22/06** và **không được cộng vào tải máy A/B**; nó chỉ minh họa nguyên tắc: *event time 14:00 ≠ ERP receive time 14:20* và duplicate không tạo một lần thực hiện mới.

### 13.2. Cách kiểm khi thực thi trễ hơn lịch

Giả sử trong một **bài kiểm thử giả lập riêng**, L1 đã nhận đúng B **14:00–17:00** nhưng MES trả event **B start 14:10**. Không tự ghi B actual finish = 17:00:

- Nếu phải chạy **đủ 3 giờ liên tục** trên MX-01, thì **earliest physical finish là 17:10**, trừ khi có thay đổi duration/công suất được duyệt.
- Finish 17:10 cần **ngoài ca 10 phút**; nếu không có tăng ca hay resource exception, đây là **conflict**, không phải lịch hợp lệ.
- Nếu MES gửi **actual finish 17:00** đồng thời khẳng định chạy đủ 3 giờ từ 14:10, điều tra **duration, timestamp synchronization, event missing hoặc overlap**; không chỉ chỉnh đồng hồ tùy tiện.
- Nếu có **chứng cứ máy thật bắt đầu 14:00 nhưng event tới ERP 14:10**, Actual Start vẫn là **14:00**; đó là **integration lag 10 phút**, không phải execution start delay 10 phút.

**Dữ liệu giờ 14:10/17:10 ở đoạn này chỉ là phép thử phụ được đặt rõ**, không phải sự kiện được cung cấp trong case nhà máy.

### 13.3. Tránh ghi lặp và ghi sai kỳ

- Một event MES có thể được gửi lại sau timeout. Kiểm **message/event ID, confirmation counter, reversal chain, original reference** trước khi post hoặc reprocess.
- Nếu confirmation đến trễ, xem **actual start/finish, posting date, entry time và interface status**. Không kéo start theo thời điểm hệ thống nhận.
- Kiểm **time sync, UTC/local conversion, daylight saving nếu nguồn ở quốc gia khác**; trường hợp này tất cả giờ nghiệp vụ của `NM01` theo Việt Nam.
- Nếu MES có event thật nhưng SAP PP order còn “not confirmed”, phải phân biệt **unprocessed message** với **operation never performed**.
- Với rework và backflush, duration/quantity confirmation không tự động đồng nghĩa **nguyên vật liệu đã xuất đúng một lần**; kiểm chứng MM/CO riêng khi cần đóng vòng thực thi.

## 14. Ma trận phân biệt các kiểu sai lệch

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng trước khi sửa |
|---|---|---|
| PP/DS A 08:00–12:00, PP operation A 08:30–12:30 | ERP rescheduling, calendar khác, scheduling margins, mapping duration; có thể vượt PM | So planning revision, scheduling log, operation times và capacity. |
| PP/DS B 14:00–17:00, MES dispatch B 13:00–17:00 | MES operation bao **setup + processing**, không hẳn sai | So activity mapping; 13:00 có thể là setup start, processing 14:00. |
| MES hiển thị giờ UTC thấp hơn ICT 7 giờ | Time zone/format conversion | So raw UTC và local timestamp, offset +07:00. |
| B kết thúc 17:00 dù downtime kéo đến 13:30 | Resource availability/actual duration chưa cập nhật hoặc xưởng có ngoại lệ | Kiểm approved overtime, setup 1h, B 3h, PM logs. |
| Không thấy downtime trên PP/DS nhưng PM order đã có | Tích hợp PM–resource capacity chưa thiết lập hoặc chưa ghi block | Kiểm capacity calendar và ánh xạ EQ-01 → MX-01. |
| Operation đã chạy nhưng SAP chưa có actual | MES/PP confirmation pending/failed | Check event ID, received time, app/interface logs. |
| Confirmation hiển thị 14:20 thay vì event 14:00 | Nhầm posting/entry timestamp với actual occurred-at | Đọc event payload, actual time field và time zone. |
| A bị đẩy khỏi 08:00–12:00 | Fixed/firming bị bỏ, scheduling run khác hoặc manual drag | Kiểm order firming status, user/change log, dispatch version. |
| Lịch có overlap A và lệnh gấp | Finite scheduling không được tôn trọng, resource capacity sai hoặc khác planning version | Check MX-01 capacity = một máy, no-overlap và scenario selection. |
| A/B có cùng header date nhưng khác operation hour | So nhầm basic dates với scheduled operation dates | Đối chiếu operation-/activity-level, không chỉ order header. |
| B thực tế đã đủ 3 giờ nhưng quantity không như kỳ vọng | Yield/scrap/confirmation/machine log khác kế hoạch | Phân biệt duration, produced quantity, scrap và MM goods receipts. |
| Giờ sau chuyển thay đổi dù người lập lịch không sửa | Re-scheduling ở ERP, thay đổi routing/calendar, automatic heuristic, integration delay | Đối chiếu snapshot L0, L1, change timestamp và configuration. |

**Nguyên tắc root cause:** một **diff timestamp** là tín hiệu, chưa phải chẩn đoán. Tìm **đối tượng cùng nghĩa và cùng phiên bản** trước; sau đó mới đánh giá rule scheduling/integration có lỗi.

## 15. Quy trình điều tra trên một tenant SAP

### Bước 1 — Tiếp nhận và cố định dữ liệu

Ghi service ticket/test case ID, ngày 22/06/2026, plant `NM01`, resource `MX-01`, A/B, setup, PM downtime, due times, timezone và trạng thái hệ thống (DEV/QAS/PRD). Yêu cầu người dùng cung cấp PP/DS order/production order IDs nếu hệ thống thực đã cấp; không lấy mã lệnh tự bịa làm bằng chứng.

### Bước 2 — Xuất PP/DS scheduling snapshot

Trong PP/DS planning board/Product View:

- Chọn đúng **planning version** và **planning date 22/06**.
- Hiển thị A, setup, B và capacity blocks trên resource.
- Ghi start/end, duration, dispatch/firming, downtime, overload/late alerts, last changed by/at.
- Xuất Gantt/resource load và một bảng **activity IDs** để so bằng số, không dựa vào màu sắc.

### Bước 3 — Kiểm order conversion/release và dispatch

Truy production/process order, operations và work center; kiểm scheduling parameters và **trạng thái giao MES** nếu có. Lưu **E_start/E_finish** và thời điểm gửi/ACK. Nếu có hệ APO phân tán, chỉ kiểm CIF/qRFC khi kiến trúc có dùng; không bắt đầu bằng xóa queue.

### Bước 4 — Kiểm tài nguyên và PM

Kiểm resource MX-01, calendar 08–17, downtime 12–13, setup1h, single-machine finite capacity. Trong PM, tra EQ-01/FL-01, measurement 2.001 và approved downtime. Nếu maintenance extended, cập nhật bản lịch nguồn **có approval** trước khi phát hành lại.

### Bước 5 — Kiểm thực tế sau thực hiện

Xem MES timestamps hoặc production order operation confirmations. Phân biệt actual event timestamp, entry/receipt time, duplicate/reversal, time zone, setup vs processing. Trường hợp thiếu confirmation, ghi **actual pending**, không điền giá trị kế hoạch thay thế.

### Bước 6 — Phân tích drift và nghiệm thu

Tính transfer drift, execution drift, due-date lateness, overlap và feasibility. Kiểm một công đoạn có thể **không đạt** hạn dù vẫn chạy đủ duration. Ghi **expected/actual**, bằng chứng, nguyên nhân, owner, hành động và thời gian xử lý.

### Bước 7 — Thay đổi và phát hành lại có kiểm soát

Nếu lỗi master/availability, phối hợp PP/DS, PP, MES, PM owner sửa đúng nguồn, kiểm regression rồi chỉ **republish lịch được duyệt**. Chú ý lệnh đã **released/started** có thể không cho reschedule tùy tình trạng và chính sách; không xóa confirmations hoặc đẩy một lệnh đang chạy ra ngoài thực tế. Kiểm status/ACK của bản lịch mới và so lại L0-revised → L1.

## 16. Hồ sơ kiểm chứng trước–sau trên ba tầng

### 16.1. Bảng trích xuất chuẩn

| Trường | Giá trị cần ghi | Gợi ý kiểm |
|---|---|---|
| Case ID | `NM01-PPDS-010` (ký hiệu worksheet, không phải SAP order number) | Liên kết issue/test run. |
| Resource | `MX-01` | Map tới work center/order operation. |
| Local time zone | `Asia/Ho_Chi_Minh` | Giờ VN, UTC+07:00. |
| Planned version | R0/R1 (ký hiệu hồ sơ) | Không nhầm với SAP planning version thực. |
| A start/finish L0 | 08:00/12:00 | Lịch cơ sở. |
| Setup start/finish L0 | 13:00/14:00 | Lịch cơ sở. |
| B start/finish L0 | 14:00/17:00 | Lịch cơ sở. |
| PM block | 12:00/13:00 | PM approved; capacity blocked. |
| L1 scheduled dates | **Lấy từ order/MES dispatch thực tế** | So mapping/duration. |
| L2 actual dates | **Lấy từ confirmations/events** | Chưa có → N/A. |
| Due A/B | 12:00/17:00 | Tính lateness. |
| Message/job IDs | Theo tenant | Đối chiếu sent/received/ACK. |
| Reconciliation result | Transfer PASS/FAIL, Execution PASS/PENDING/FAIL | Không gộp hai trạng thái. |

### 16.2. Quy tắc nghiệm thu

- **Schedule transfer PASS** khi đúng **order/operation mapping**, setup và downtime được giữ, thời gian L1 **khớp approved L0** hoặc có **change reference được phê duyệt**, và không có overload/overlap.
- **Actual execution PASS** chỉ khi confirmations/events thật đã được kiểm và actual start/end/duration phù hợp, không chạy qua downtime không được phép, không tạo duplicate và đạt các giới hạn được chấp nhận. **Với dữ liệu ca gốc, chưa được cấp actual event nên chỉ có thể đánh PENDING cho lớp này.**
- **Delivery feasibility PASS** nếu A hoàn tất không trễ 12:00 và B không trễ 17:00 theo dữ liệu relevant; với nhánh downtime +30 phút, B 17:30 **không đạt deadline**, ngay cả khi tăng ca hợp lệ.
- **Cross-system integrity PASS** khi trạng thái order, dispatch, MES confirmation, PM downtime và tài liệu nguồn không mâu thuẫn.

### 16.3. Mẫu log sai lệch

```text
Case:                  NM01-PPDS-010
Business date/timezone:22/06/2026 / Asia/Ho_Chi_Minh
Plant / resource:      NM01 / MX-01
PPDS order / version:  <id / version>
ERP execution order:   <number / operation>
MES dispatch / ACK:    <message / revision / timestamp>
PM equipment / order:  EQ-01 / <real reference>
Operation:             A | Setup | B
L0 planned start/end:  <dd/MM/yyyy HH:mm>
L1 scheduled start/end:<dd/MM/yyyy HH:mm>
L2 actual start/end:   <event time or N/A>
Received timestamp:    <timestamp, if MES>
Time zone confirmed:   <yes/no>
Transfer drift (min):  <start/finish difference>
Execution drift (min): <start/finish difference or N/A>
Resource conflict:     <yes/no, interval>
Due-date lateness:     <minutes or N/A>
Root cause:            <proven cause, not suspicion>
Corrective action:     <approved action + owner>
Validation:            <PASS/FAIL/PENDING + evidence>
```

## 17. Các câu hỏi kiểm tra chuyên môn

1. Vì sao lịch 08:00–17:00 có **9 giờ theo đồng hồ** nhưng chỉ có **8 giờ công suất**?
2. Tại sao A 08:00–12:00 và B 14:00–17:00 là lịch hợp lệ trong khi đảo B lên trước A có thể làm A trễ?
3. Setup 13:00–14:00 có được coi là giờ rảnh để chen lệnh gấp 60 phút không?
4. Nếu production order operation B ở ERP hiển thị 13:00–17:00 nhưng PP/DS processing activity B hiển thị 14:00–17:00, liệu chắc chắn transfer bị sai 1 giờ không?
5. Khi trên PP/DS có lịch chính xác nhưng MES chưa có actual confirmation, có được khẳng định máy đã chạy đúng giờ không?
6. Bảo trì kéo dài tới **13:30**, vì sao B chỉ có thể kết thúc sớm nhất **17:30** nếu đủ điều kiện tăng ca?
7. Không có tăng ca, bối cảnh có đủ dữ kiện để chỉ ra **ngày/giờ chính xác của ca tiếp theo** cho B không?
8. Đo EQ-01 **2.001 giờ lúc 16:00 ngày 21/06** nhưng nhập hệ thống **08:00 ngày 22/06**; tại sao hai lượt kiểm tra điều kiện có thể cho kết quả khác nhau?
9. Event bắt đầu lúc 14:00 nhưng tới ERP lúc 14:20. Thời điểm nào được dùng làm **actual start**?
10. Vì sao chỉ so **basic start/end dates** của production order không đủ để nghiệm thu lịch chi tiết?
11. Khi A đã cố định 08:00–12:00, có được tự bỏ firming để chèn lệnh gấp không?
12. Nếu PP/DS đã cập nhật resource downtime mà MES vẫn nhận lịch cũ, bước phối hợp nào cần có trước khi xác nhận lịch mới đã hiệu lực?

### Đáp án tóm tắt

1. 12:00–13:00 không khả dụng, công suất còn 4 + 4 = **8 giờ**.
2. A cần **4 giờ liên tục** và hạn 12:00; đảo B trước dẫn tới A chạy 13:00–17:00, trễ **5 giờ**.
3. Không; setup liên tục 1 giờ chiếm cùng resource.
4. Không. ERP operation có thể bao **setup 13:00–14:00 + processing 14:00–17:00**; phải map cùng component.
5. Không; **schedule transfer PASS** và **execution actual PENDING** là hai kết luận khác nhau.
6. Dừng tới 13:30 → setup 13:30–14:30 → B đủ 3 giờ tới **17:30**, trễ **30 phút**.
7. Không; phải xem **lịch ca tiếp theo** và chấp thuận điều độ.
8. Lượt check trước chưa nhìn thấy số đo nhập trễ; check 08:15 ngày 22/06 đã thấy giá trị vượt mốc.
9. **14:00 event time**, nếu được xác minh; 14:20 chỉ là received time.
10. Header dates có thể cùng 22/06 nhưng operation chạy sai giờ, chồng PM hoặc vượt hạn.
11. Không; cần owner/approval và phân tích ảnh hưởng.
12. Kiểm dispatch revision/ACK, trạng thái release/firming, mapping và event thực tế; không coi PP/DS đổi màn hình là đủ.

## 18. Tài liệu SAP gợi ý tra cứu trên đúng release

Để thao tác với tenant thực, hãy tra trong **SAP Help Portal** hoặc **SAP Learning** theo tên chức năng sau, chọn đúng sản phẩm/version/deployment:

- [SAP Help Portal – SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE): tìm **Production Planning and Detailed Scheduling (PP/DS)**, **Detailed Scheduling Planning Board**, **Resource Availability**, **Finite Scheduling** và **Setup Times**.
- [SAP Help Portal – SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD): tìm **Production Orders**, **Operations**, **Confirmations**, **Scheduling** và **Manufacturing Execution**.
- [SAP Learning](https://learning.sap.com): học phần **Detailed Scheduling in SAP S/4HANA**, **Production Orders**, **Capacity Planning** và **Maintenance Planning**.
- Trong SAP thực tế, các công cụ như **Detailed Scheduling Planning Board**, **Product View**, **Display Production Order**, **Display Maintenance Order**, **Display Measurement Documents**, **Display Confirmations** và **MES monitoring** cho phép thu thập bằng chứng theo **L0/L1/L2** khi được cấp quyền.

**Điểm kết luận quan trọng:** một lịch PP/DS hữu hạn chỉ thực sự “đã chuyển sang thực thi đúng” khi **tài nguyên, thứ tự, khoảng dừng, setup và thời điểm kế hoạch** đến đúng lệnh/operation/MES; việc thực tế bắt đầu/kết thúc đúng giờ lại cần **bằng chứng xác nhận** riêng. Với `MX-01` ngày 22/06/2026, lịch cơ sở không có slack. Do đó mọi thay đổi thời lượng/downtime phải được reschedule và phê duyệt, không được tự giữ nguyên B 17:00 khi năng lực máy không còn đáp ứng.
