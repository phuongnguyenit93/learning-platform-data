# Điều chỉnh trình tự trên bảng lập lịch và kiểm tra ràng buộc của công đoạn kế tiếp

## 1. Mục tiêu và vị trí nghiệp vụ

Trong chương **Lập lịch chi tiết SAP PP/DS**, điều chỉnh trình tự (*resequencing*) không chỉ là kéo thả hai thanh công đoạn trên bảng lập lịch. Thay đổi thứ tự một lệnh trên máy có thể làm phát sinh thời gian đổi sản phẩm (*sequence-dependent setup*), thay đổi giờ hoàn tất, làm trễ một công đoạn kế tiếp ở máy khác hoặc phá vỡ ràng buộc đã được cố định. Một lịch trông “đủ ô trống” nhưng đặt công đoạn vào giờ bảo trì, cho chạy song song trên máy chỉ có một công suất hoặc bỏ qua thời gian chuyển đổi vẫn **không khả thi**.

Trong phạm vi **SAP_FUNCTIONAL**, người học cần vừa hiểu lập lịch hữu hạn (*finite scheduling*) trên SAP PP/DS, vừa biết đối chiếu dữ liệu nguồn từ lệnh sản xuất, master data, lịch tài nguyên và lệnh bảo trì; kiểm tra ảnh hưởng tới PP, MM, CO/FI và logistics trước khi phát hành lịch mới. **Chủ đề trực tiếp** của bài là: **điều chỉnh trình tự trên bảng lập lịch và kiểm tra ràng buộc của công đoạn kế tiếp**.

Sau bài này, người đọc có thể:

1. Phân biệt **trình tự các lệnh trên cùng resource** với **quan hệ trước–sau giữa các operation/activity trong routing hoặc production process model**.
2. Đọc đúng calendar, shift, break, downtime, setup time, resource capacity, fixed/firmed activity và order due date trên PP/DS planning board.
3. Tính lịch khả thi của một máy không được chạy song song, thử đảo trình tự và lượng hóa tác động tới hạn giao.
4. Kiểm tra ảnh hưởng dây chuyền tới operation kế tiếp trên một resource khác: start condition, offset, overlap, queue/transport, availability và pegging.
5. Xử lý dừng máy ngoài kế hoạch, lệnh gấp và lịch đã cố định mà **không ghi đè dữ liệu hoặc hứa ngày giao khi chưa có công suất**.
6. Thu bằng chứng trước/sau thay đổi, chạy kiểm tra cảnh báo, xác minh các điều kiện đã duyệt và thông báo kết quả cho các bên liên quan.

**Ngữ cảnh thực hành:** dữ liệu **nha-may**, tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhánh **Lập lịch hữu hạn và bảo trì**, thời điểm **22/06/2026, giờ Việt Nam**. Các số của A, B, MX-01, thời gian bảo trì, thời gian đổi sản phẩm và hạn hoàn tất dưới đây giữ đúng tình huống; những ví dụ bổ sung về công đoạn kế tiếp sẽ được ghi rõ là **minh họa độc lập**, không cộng vào công suất MX-01 của bài thực hành.

**Phụ thuộc phiên bản:** Tên bảng lập lịch, thao tác drag-and-drop, mode lập lịch, heuristics, optimizer, phạm vi PP/DS embedded trong SAP S/4HANA hoặc SAP APO và khả năng trao đổi trạng thái với ERP phụ thuộc release, cấu hình và quyền. Đây là hướng dẫn kiểm chứng chức năng, không khẳng định có một nút/lệnh duy nhất dùng được trên mọi hệ thống.

## 2. Hai loại “kế tiếp” phải phân biệt

Trong lời nói hằng ngày, “chuyển A lên trước B” và “kiểm tra công đoạn kế tiếp của A” thường bị coi là cùng một việc. Với PP/DS, chúng có hai ý nghĩa khác nhau:

| Kiểu quan hệ | Đối tượng | Ví dụ | Ràng buộc chính |
|---|---|---|---|
| **Trình tự trên cùng resource** | Hai activity/lệnh tranh cùng máy | A chạy trước B trên **MX-01** | Một máy không chạy song song; giữa hai sản phẩm có **setup 1 giờ liên tục** |
| **Quan hệ công nghệ trước–sau** | Operation/activity 10 và 20 của cùng lệnh hoặc luồng sản xuất | Gia công trên máy 1 xong mới đóng gói ở máy 2 | Operation sau không được bắt đầu trái với precedence, offset, overlap/transfer và calendar |
| **Quan hệ cung ứng/nhu cầu** | Đơn cung ứng, component, demand và đơn liên quan qua pegging | Thành phẩm B phục vụ đơn bán có hạn giao | Xem material availability, pegging và date/quantity alerts |
| **Quan hệ vận hành cố định** | Resource downtime, lệnh đã release/started/confirmed, fixed activity | A đã cố định 08:00–12:00 | Không tùy ý dời mà chưa kiểm tra trạng thái và phê duyệt |

**B trong bài thực hành là lệnh tiếp theo trên máy MX-01**, chưa có dữ liệu khẳng định B là operation công nghệ kế tiếp *của A*. Khi kiểm tra “công đoạn kế tiếp” theo nghĩa routing, phải mở **operation network/order structure** thực tế; không tự suy B phụ thuộc A như hai operation của một lệnh.

### 2.1. Từ một lần kéo thả tới nhiều tác động

~~~mermaid
flowchart TD
    A[Người dùng thay sequence trên planning board] --> B[Resource availability và fixed activities]
    B --> C[Setup time / sequence-dependent setup]
    C --> D[Operation start-end và capacity overlap]
    D --> E[Due date, float, lateness]
    D --> F[Predecessor-successor / queue / transport / overlap]
    F --> G[Downstream resource calendar và sản lượng]
    G --> H[Pegging, component availability, delivery commitments]
    E --> I{Tất cả ràng buộc chấp nhận được?}
    H --> I
    I -->|Có| J[Review, approve, save/publish theo quy trình]
    I -->|Không| K[Re-sequence / alternative resource / overtime / renegotiate]
    K --> B
~~~

Đây là sơ đồ **logic kiểm chứng**, không phải mô tả thuật toán cố định của PP/DS. Một số ràng buộc được hệ thống kiểm cứng, một số chỉ tạo cảnh báo hoặc có thể vi phạm tùy strategy/profile. Người triển khai phải xác nhận điều đó trên dữ liệu và customizing của dự án.

## 3. Các đối tượng PP/DS cần xem trước khi kéo thả

### 3.1. Bảng thuật ngữ vận hành

| Thuật ngữ | Cách hiểu trong bài | Câu hỏi cần hỏi |
|---|---|---|
| **Resource/work center** | MX-01 – máy hoặc năng lực được PP/DS lập lịch | Resource có capacity, shift, calendar và factory calendar đúng chưa? |
| **Operation/activity** | Phần công việc có duration, thời điểm bắt đầu/kết thúc | Activity có thuộc đúng order, product, operation number và phase không? |
| **Finite capacity** | Tổng tải không được vượt năng lực khả dụng khi áp dụng quy tắc hữu hạn | Bảng có thật sự đang lập lịch finite hay chỉ hiển thị quá tải? |
| **Sequence** | Thứ tự công việc trên resource | Có thay toàn bộ order hay chỉ một activity? |
| **Setup activity** | Khoảng chuyển đổi sản phẩm hoặc chuẩn bị | Setup mất bao lâu, trước/sau activity nào, có tính như resource load không? |
| **Setup matrix/group** | Quy tắc xác định đổi sản phẩm theo cặp trước–sau | Thời gian A→B và B→A có giống nhau không, đã bảo trì dữ liệu chưa? |
| **Calendar/shift** | Cửa sổ khả dụng | Ca 08:00–17:00 có break, downtime, timezone gì? |
| **Downtime** | Cửa sổ resource không thể xử lý | Lệnh PM hay downtime đã được phản ánh ở PP/DS chưa? |
| **Fixed/firmed activity** | Activity không được dời tùy tiện trong chiến lược lập lịch | Có được người chịu trách nhiệm xác nhận không, đã bắt đầu thực tế chưa? |
| **Predecessor/successor** | Quan hệ công nghệ giữa các operation | Có minimum lag, overlap, transfer hoặc finish-start không? |
| **Pegging relationship** | Quan hệ cung ứng–nhu cầu phục vụ kế hoạch | Thay ngày lệnh có làm trễ nhu cầu hoặc thiếu component không? |
| **Alerts/exception** | Cảnh báo chậm hạn, thiếu vật tư, quá công suất hoặc vi phạm logic | Cảnh báo nào là ngăn chặn, cảnh báo nào cần phê duyệt ngoại lệ? |

**Lưu ý chuyên môn:** SAP PP/DS có thể lập lịch operation và các activity (processing, setup, teardown hoặc subactivity) theo mô hình dữ liệu. Không phải mọi operation đều có activity setup riêng trên board. Phải kiểm tra **PP/DS master data và cách thể hiện lịch thực tế**, không tự cộng một giờ setup khi hệ thống đã tính nó vào duration khác.

### 3.2. Dữ liệu chủ liên quan

| Lớp dữ liệu | Cần đối chiếu | Dấu hiệu thiếu/sai |
|---|---|---|
| **Material/product** | Product master, planning parameters và planning-relevant fields | Order bị lập lịch vào resource không phù hợp |
| **PDS/PPM hoặc production version/routing** | Đúng nguồn operation, durations, resource selection và precedence | Lệnh có một hoạt động bị thiếu hoặc thứ tự công đoạn khác bản phê duyệt |
| **Resource capacity/calendar** | Số capacity, shift, break, holiday, timezone, downtime | Bảng cho chạy trong giờ dừng hoặc cho chạy hai việc cùng lúc |
| **Setup profile/matrix** | Setup group, setup key, thời gian theo chuỗi nếu cấu hình | Đảo A/B mà hệ thống không thêm giờ đổi sản phẩm |
| **Order/operation dates** | Earliest start, latest finish, due date, release status, fixed indicators | Lệnh hoàn tất nhưng vẫn được kéo dời như planned activity |
| **Material availability** | Component staging, pegging, stock/receipt dates | Lịch máy đúng nhưng vật tư chưa sẵn sàng |
| **Maintenance/integration** | Downtime approved, PM notification/order, resource mapping | PM dừng máy mà PP/DS vẫn coi MX-01 khả dụng |

Trong SAP S/4HANA, nguồn tạo lịch PP/DS có thể dựa vào PDS chuyển đổi từ dữ liệu sản xuất phù hợp; không mặc định mọi tham số của routing, work center hoặc production version sẽ tự phản ánh trong mọi phiên lập lịch nếu việc tích hợp/chuyển đổi chưa hoàn tất.

## 4. Ngữ cảnh nha-may: lịch và điều kiện bắt buộc của MX-01

### 4.1. Dữ kiện được giữ nguyên

**Ngày thực hành: 22/06/2026, giờ Việt Nam**. Máy **MX-01** có **một ca 08:00–17:00**, dừng bảo trì **12:00–13:00**, **không được chạy song song**. Hai lệnh sẵn sàng ở đầu ca và mỗi công đoạn **phải chạy liên tục**.

| Đối tượng | Thời lượng xử lý | Hạn hoàn tất | Điều kiện |
|---|---:|---|---|
| **Lệnh A** | **4 giờ** | **12:00 ngày 22/06** | Sẵn sàng từ đầu ca, không ngắt công đoạn |
| **Lệnh B** | **3 giờ** | **17:00 ngày 22/06** | Sẵn sàng từ đầu ca, không ngắt công đoạn |
| **Đổi sản phẩm A↔B** | **1 giờ liên tục** | Phải kết thúc trước lệnh đứng sau | Cần MX-01; không đặt vào downtime |
| **Bảo trì MX-01** | **12:00–13:00** | Khung dừng đã duyệt | Máy không khả dụng trong khoảng này |

Các ràng buộc này dùng để kiểm tra tính khả thi; **không thay đổi số của tình huống** để tạo ra một lịch đẹp hơn. Bài toán là lập lịch **hữu hạn trên một resource**. Không cộng thêm hoạt động lắp ráp MO-06, phối trộn ME-20, bảo trì chi phí hoặc lệnh Make-to-Order từ các nhánh khác vào ca máy MX-01 này.

### 4.2. Tính công suất khả dụng

~~~text
Tổng thời gian ca           = 17:00 - 08:00 = 9 giờ
Thời gian dừng bảo trì     = 13:00 - 12:00 = 1 giờ
Khả dụng thực tế           = 9 - 1 = 8 giờ

Tải xử lý A                = 4 giờ
Tải xử lý B                = 3 giờ
Setup A -> B               = 1 giờ
Tổng tải bắt buộc          = 4 + 3 + 1 = 8 giờ
Slack theo tổng công suất  = 8 - 8 = 0 giờ
~~~

**Đủ tổng 8 giờ mới là điều kiện cần, chưa đủ để lịch hợp lệ.** Các khoảng trống phải phù hợp với **công đoạn liên tục**, downtime và thứ tự. Không thể chia A làm 2 giờ trước bảo trì và 2 giờ sau nếu điều kiện bài toán yêu cầu xử lý liên tục.

### 4.3. Tách rõ ba loại thời gian

| Loại thời gian | Có được chạy song song trên MX-01? | Có được cắt qua 12:00–13:00? |
|---|---|---|
| A/B processing | **Không** | **Không**, vì mỗi công đoạn liên tục và máy dừng |
| Setup đổi sản phẩm | **Không** | **Không**, vì setup liên tục và dùng MX-01 |
| PM downtime | Máy **không khả dụng** | Chính là khoảng 12:00–13:00 |

Việc một activity được trình bày bằng màu khác trên board không làm mất nghĩa **resource load** của nó. Khi setup không biểu diễn như activity riêng, vẫn phải kiểm tra kết quả scheduling có tính đủ 1 giờ.

## 5. Lịch chuẩn hữu hạn: A trước B

### 5.1. Lịch đúng theo dữ kiện thực hành

| Thứ tự | Công việc / trạng thái MX-01 | Bắt đầu | Kết thúc | Thời lượng |
|---:|---|---|---|---:|
| 1 | **Xử lý lệnh A** | **08:00** | **12:00** | **4 giờ** |
| — | **Bảo trì, máy ngừng** | **12:00** | **13:00** | **1 giờ** |
| 2 | **Đổi sản phẩm A→B** | **13:00** | **14:00** | **1 giờ** |
| 3 | **Xử lý lệnh B** | **14:00** | **17:00** | **3 giờ** |

~~~text
MX-01 · 22/06/2026 · Asia/Ho_Chi_Minh
08:00           12:00   13:00   14:00           17:00
|===============|-------|=======|===============|
       A         PM STOP  SETUP         B
      4 h         1 h     1 h          3 h

A finish = 12:00  | due A = 12:00 | tardiness A = 0
B finish = 17:00  | due B = 17:00 | tardiness B = 0
Processing + setup = 8h, usable capacity = 8h
~~~

Đây là **lịch đạt**: không có resource overlap, không có processing/setup trong downtime, A hoàn tất đúng 12:00, B hoàn tất đúng 17:00 và setup **liên tục**.

### 5.2. Kiểm tra điều kiện từng activity

| Check | A | Setup A→B | B |
|---|---|---|---|
| Nằm trong giờ khả dụng | 08:00–12:00 | 13:00–14:00 | 14:00–17:00 |
| Không song song với hoạt động khác | Đúng | Đúng | Đúng |
| Độ dài liên tục | 4 giờ | 1 giờ | 3 giờ |
| Thứ tự | Đứng trước setup | Sau A và trước B | Đứng sau setup |
| Hạn hoàn tất | 12:00 đúng hạn | Không có hạn riêng trong bài | 17:00 đúng hạn |
| Sau bảo trì | A dừng ngay trước 12:00 | Bắt đầu sau 13:00 | Chạy sau setup |

**Kiểm tra trên board:** không chỉ đọc hình thanh công đoạn. Mở thuộc tính hoạt động để lấy **resource, order/activity key, start/end, duration, status, setup relation, fixed marker và unit/timezone**; đối chiếu việc SAP có lưu đúng mốc giờ sau khi chạy scheduling/saving.

## 6. Đảo trình tự B trước A: vì sao A trễ?

### 6.1. Xếp lịch khả thi sớm nhất với B đứng đầu

Giả định thời gian đổi sản phẩm vẫn **1 giờ liên tục khi đi B→A** theo dữ kiện ca thực hành. Nếu xét B trước A và ưu tiên **bắt đầu sớm nhất tại 08:00**:

| Thứ tự | Hoạt động | Bắt đầu | Kết thúc | Kết quả |
|---:|---|---|---|---|
| 1 | **B** | **08:00** | **11:00** | B trước hạn 17:00 |
| 2 | **Setup B→A** | **11:00** | **12:00** | Đủ 1 giờ liên tục |
| — | **PM downtime** | **12:00** | **13:00** | Không dùng máy |
| 3 | **A** | **13:00** | **17:00** | A hoàn tất sau hạn 12:00 |

~~~text
08:00        11:00   12:00   13:00             17:00
|============|=======|-------|=================|
      B        SETUP    PM            A
     3 h        1 h     1 h           4 h

A tardiness = max(0, A finish - A due)
            = 17:00 - 12:00 = 5 giờ
B tardiness = max(0, 11:00 - 17:00) = 0
~~~

**Đảo thứ tự làm A trễ 5 giờ**, dù không có quá tải vật lý trong ca. Nếu chỉ xem “tổng tải 8 giờ khớp 8 giờ khả dụng”, sẽ bỏ sót ràng buộc **due date A = 12:00**.

**Phân biệt tính khả thi:** lịch B→A này là **khả thi về capacity/calendar** nhưng **không đạt hạn A**. Due date có thể tạo alert hoặc trở thành mục tiêu/giới hạn cứng tùy scheduling strategy và chính sách, không mặc định hệ thống luôn từ chối lưu lịch chậm hạn.

### 6.2. Vì sao không thể “đẩy A sang 11:00”?

A cần **4 giờ liên tục**, nên nếu bắt đầu 11:00 phải xử lý đến 15:00, cắt qua **bảo trì 12:00–13:00**. Điều này vi phạm hai điều kiện: máy dừng và công đoạn không ngắt. Nếu đặt A từ 13:00 thì hoàn tất 17:00, vẫn trễ 5 giờ. Nếu muốn A đúng hạn 12:00, A phải chạy từ **08:00–12:00** và đứng trước B.

### 6.3. Ý nghĩa của setup matrix

Trong nhiều mô hình thực, thời gian đổi A→B có thể **khác B→A**. Tình huống nha-may quy định **đổi sản phẩm mất 1 giờ liên tục**, do đó bài kiểm thử lấy **1 giờ cho thứ tự đang xét**. Khi làm việc với dữ liệu dự án, phải đọc **setup matrix, setup group, product sequence và mode lập lịch**; không sao chép số 1 giờ cho mọi cặp sản phẩm nếu master data thực tế khác.

## 7. Biến động: dừng thêm 30 phút sau 13:00

### 7.1. Dữ kiện nhánh kiểm thử

Khôi phục lịch chuẩn A→B ở mục 5 trước khi thử. Giả định **máy dừng thêm 30 phút ngay sau mốc 13:00**, tức khoảng **13:00–13:30**, ngoài khung bảo trì ban đầu **12:00–13:00**. Các điều kiện khác giữ nguyên: A cố định 08:00–12:00, setup 1 giờ liên tục, B cần 3 giờ liên tục, không song song.

~~~text
Maintenance originally      = 12:00–13:00
Additional stop             = 13:00–13:30
Next usable resource time   = 13:30
Setup A->B                  = 13:30–14:30 (1 hour continuous)
B processing                = 14:30–17:30 (3 hours continuous)
B due                       = 17:00
Earliest B finish           = 17:30
B delay                     = 30 minutes
~~~

Lưu ý: đây là **nhánh riêng của tình huống dừng thêm 30 phút**, không cộng lịch B→A ở mục 6 vào nhánh này.

### 7.2. Hai quyết định vận hành

| Điều kiện | Phương án | Kết quả/kiểm soát |
|---|---|---|
| **Được duyệt tăng ca đến tối thiểu 17:30** và resource có capacity hợp lệ | Kéo dài giờ khả dụng của MX-01 theo quy trình, setup 13:30–14:30, B 14:30–17:30 | **Kết thúc sớm nhất 17:30**, trễ hạn B **30 phút**; phải ghi cảnh báo và thông báo ngày giao, không coi tăng ca tự làm hết trễ |
| **Không được duyệt tăng ca** | Không ép B chạy đến 17:30 ngoài lịch; chuyển B sang **ca khả dụng tiếp theo** hoặc nguồn lực khác đã được xác minh | Ngày/giờ hoàn tất mới phụ thuộc lịch ca kế tiếp; **không bịa mốc cụ thể** khi chưa biết calendar |

Tăng ca có thể tăng khả năng hoàn tất **trong ngày** nhưng không thay đổi hạn **17:00** của B. Chỉ khi kế hoạch giao hàng được bên liên quan chấp thuận sửa hạn thì đánh giá đúng hạn theo mốc mới; không được xóa alert bằng cách sửa due date vô căn cứ.

### 7.3. Nếu không cho chia nhỏ hoạt động

Không thể chạy **2,5 giờ B từ 14:30 đến 17:00**, rồi 0,5 giờ ở ca sau nếu ca quy định **B chạy liên tục**. Scheduling tool có thể cho tách theo logic khác, nhưng đối với bài tập, một kết quả tự động chia B vẫn là **FAIL với ràng buộc được phê duyệt**. Phải sửa mode/rule hoặc báo cần quyết định nghiệp vụ.

## 8. Lệnh A đã cố định: kiểm tra đề nghị chen lệnh gấp 60 phút

### 8.1. Ràng buộc firm/fix

Tình huống **nha-may** nêu rõ: **nếu A đã cố định, không được chèn một lệnh gấp 60 phút vào 08:00–12:00**. Trong lịch chuẩn:

- A chiếm **08:00–12:00**, đã được cố định theo giả định.
- MX-01 dừng **12:00–13:00**, không cho xử lý.
- Setup dùng **13:00–14:00**.
- B chiếm **14:00–17:00**.
- **Không còn giờ khả dụng chưa dùng** trong ca.

~~~text
Free usable capacity = 8h - (4h A + 1h setup + 3h B) = 0h
Urgent processing demand = 1h
Uncovered demand         = 1h
~~~

Không chèn lệnh gấp vào A và không tự dịch A, bởi A đã được cố định. Cũng không dùng **12:00–13:00** để lấp chỗ trống vì đó là downtime.

### 8.2. Các phương án cần trình phê duyệt

| Phương án | Điều kiện bắt buộc | Điều phải đánh giá |
|---|---|---|
| **Tăng ca/cấp thêm giờ khả dụng** | Có phê duyệt và đủ nhân sự/vật tư | Setup bổ sung, due date B và lệnh gấp, pháp lý/ca làm |
| **Resource thay thế** | Resource đủ capability, tooling, qualification, calendar, transfer/setup | Routing/PDS alternative mode, chất lượng, chi phí và năng lực thực |
| **Dời B hoặc lệnh gấp sang ca sau** | Có ca hợp lệ, không vi phạm operation continuity | Tác động đến hạn giao và operation kế tiếp |
| **Thương lượng lại hạn** | Business/sales/planning chấp thuận mốc mới | Delivery promise, pegging, độ ưu tiên đơn hàng |
| **Thay đổi ràng buộc A** | Chỉ nếu A *thực sự* được phép unfix và có quyết định được duyệt | Không làm sai các xác nhận hoặc giao dịch đã xảy ra |

**Không giả định cần thêm đúng một giờ là đủ** khi đưa thêm lệnh gấp có sản phẩm khác: có thể phát sinh **setup mới**. Vì bài tập không cung cấp nhóm setup và khả năng chuyển sản phẩm cho lệnh gấp, chỉ kết luận chắc chắn rằng **lịch chuẩn hiện tại không có chỗ trống** và phải tính lại setup/compatibility trước khi chọn phương án.

## 9. Kiểm tra “công đoạn kế tiếp” theo routing, không chỉ theo hàng chờ máy

### 9.1. Quan hệ công nghệ trước–sau

Với một lệnh sản xuất có operation 10 và 20, PP/DS có thể áp dụng quan hệ:

- **Finish-to-start:** operation 20 chỉ được bắt đầu sau khi operation 10 hoàn tất và mọi độ trễ tối thiểu đã đáp ứng.
- **Transport/move time:** thêm thời gian chuyển bán thành phẩm tới công đoạn tiếp theo.
- **Queue/wait time:** thời gian chờ trước/sau operation theo master data hoặc ràng buộc nghiệp vụ.
- **Overlap/split:** một số routing cho phép công đoạn sau bắt đầu trước khi công đoạn trước hoàn tất hoàn toàn; **chỉ dùng khi có thiết kế và điều kiện hỗ trợ**, không áp mặc định.
- **Calendar của resource kế tiếp:** operation 20 có thể không chạy ngay dù operation 10 đã hoàn tất.
- **Material/quality release:** bán thành phẩm, batch, kiểm tra chất lượng hoặc xác nhận công đoạn trước có thể quyết định được phép chuyển tiếp.

**Không nhầm** relation 10→20 với A→B trên MX-01 của bài nha-may. A và B là hai lệnh cạnh tranh capacity; không có dữ liệu chỉ ra chúng là operation 10 và 20 của cùng một routing.

### 9.2. Các phép kiểm chứng trước khi chấp nhận thay trình tự

| Nhóm | Câu hỏi | Phương pháp |
|---|---|---|
| **Predecessor status** | Công đoạn trước đã started/confirmed/finished chưa? | Truy operation, confirmation và actual dates |
| **Technical precedence** | Operation sau có được chạy sớm hơn công đoạn trước không? | Kiểm relationship và scheduling result |
| **Minimum offset** | Có thời gian chờ/vận chuyển tối thiểu? | So earliest feasible successor start |
| **Overlap allowed?** | Có cho phép chồng công đoạn và mức chuyển giao tối thiểu không? | Routing/PDS overlap parameters và quantity transfer |
| **Downstream capacity** | Máy sau có shift, downtime hoặc lệnh đã fixed? | Board tài nguyên kế tiếp và capacity alert |
| **Material/QM** | Bán thành phẩm/lô đã được cấp hoặc giải phóng? | Material availability, stock type, inspection/UD |
| **Due date/pegging** | Ngày của công đoạn sau và nhu cầu cuối có bị trễ? | Pegging/requirements, shortage/delay alerts |
| **Integration** | Có sản lượng, GI/GR, confirmation hoặc FI/CO đã ghi? | SAP production order và logistics document flow |

### 9.3. Công thức cho quan hệ finish-to-start

Khi không cho overlap và có độ trễ tối thiểu:

~~~text
Earliest technical start of successor
  = predecessor actual/planned finish + minimum transfer/wait lag

Earliest feasible successor start
  = first time >= earliest technical start
    that fits successor resource calendar and constraints

Successor finish
  = feasible start + required uninterrupted processing duration
    (subject to resource shift/calendar and setup if defined)
~~~

Đây là công thức **khái niệm**, không thay thế thuật toán chi tiết khi có multi-capacity, alternate modes, parallel sequences hoặc overlap. Quan hệ dựa trên thời gian *actual* có thể mang ý nghĩa khác quan hệ dựa trên *planned*; phải dùng đúng dữ liệu xác nhận.

## 10. Ví dụ độc lập về operation kế tiếp ở máy khác

**Đây là ví dụ minh họa riêng, KHÔNG phải dữ kiện bổ sung của nha-may/MX-01.** Không cộng thời lượng hoặc tài nguyên này vào lịch A/B.

Một lệnh đào tạo **DEMO-01** có:

- Operation **O10** trên resource **R-01**, xử lý **09:00–11:00**.
- Sau O10 cần **15 phút chuyển bán thành phẩm**, không cho overlap.
- Operation **O20** trên resource **R-02** cần **60 phút liên tục**.
- R-02 khả dụng **11:30–13:00**, không có setup/downtime khác trong ví dụ.

Lịch hợp lệ:

~~~text
O10 finish                 = 11:00
Minimum transfer end       = 11:15
R-02 first available       = 11:30
O20 earliest start         = max(11:15, 11:30) = 11:30
O20 finish                 = 12:30
R-02 availability end      = 13:00
Remaining window slack     = 30 minutes
~~~

Nếu trên board O10 bị đẩy trễ **45 phút** và kết thúc **11:45**, successor cần:

~~~text
Earliest technical O20 start = 11:45 + 00:15 = 12:00
Earliest O20 finish          = 12:00 + 01:00 = 13:00
=> Vừa hết cửa sổ R-02, có thể đạt nếu các kiểm tra khác PASS
~~~

Nếu O10 trễ **60 phút**, kết thúc **12:00**, O20 sớm nhất **12:15–13:15**, vượt khung R-02 **15 phút**. **Không được để O20 vẫn ở 11:30–12:30** vì như vậy vi phạm quan hệ trước–sau. Cần chọn scheduling strategy cho phép xử lý propagation, tìm thời gian khác, capacity khác hoặc điều chỉnh deadline có phê duyệt.

**Ý nghĩa:** Bảng chỉ hiển thị R-01 có thể trông hợp lệ, nhưng sau khi dời O10 phải kiểm tra **R-02 và các operation liên quan**. Không coi thời gian trống 11:30 trên R-02 là bằng chứng O20 có thể bắt đầu khi hàng chưa chuyển đến.

## 11. Quy trình thao tác trên bảng lập lịch chi tiết

### 11.1. Xác định đúng môi trường và đối tượng

Các triển khai có thể sử dụng bảng lập lịch chi tiết kiểu **Detailed Scheduling Planning Board** trong PP/DS hoặc ứng dụng Fiori như **Production Scheduling Board** khi được hỗ trợ; tên transaction/app, tính năng mô phỏng và cách ghi phụ thuộc phiên bản. Một ví dụ SAP GUI từng được sử dụng trong các cấu hình PP/DS là **/SAPAPO/CDPS0**; phải xác nhận giao diện thực của hệ thống đang triển khai, không lấy tên này làm điều kiện bắt buộc.

Trước khi đổi lịch, ghi:

1. SAP system/tenant/client, plant **NM01** theo dữ liệu nhà máy và resource **MX-01**. Nếu plant code trên SAP khác tên nhà máy NM01, cần xác nhận mapping; **không tự gán plant code mới**.
2. Planning version, planning horizon, ngày **22/06/2026** và time zone **Asia/Ho_Chi_Minh**.
3. Các order/activity A và B, production order/planned order reference, resource assignment, mode scheduling.
4. Shift 08:00–17:00, PM downtime 12:00–13:00, setup rule 1 giờ liên tục, không song song.
5. Durations A 4 giờ, B 3 giờ, due times A 12:00, B 17:00.
6. Fixed indicators, order status và cảnh báo đang tồn tại **trước thao tác**.

**Tạo ảnh chụp cơ sở trước thay đổi** (baseline) kèm mốc giờ và filters; nếu có môi trường mô phỏng hoặc planning version được cấp quyền, dùng nó trước khi commit sang kế hoạch vận hành.

### 11.2. Chuỗi thao tác có kiểm soát

| Bước | Hành động | Kết quả phải kiểm tra ngay |
|---:|---|---|
| 1 | Mở board, lọc đúng resource/ngày/order | Không lẫn lịch resource khác, horizon khác hoặc time zone khác |
| 2 | Hiển thị capacity, downtime, setup và fixed activities | Thấy đúng khoảng 12:00–13:00 không khả dụng |
| 3 | Chụp baseline với thứ tự A→B | Có start/end, setup, due, operation keys |
| 4 | Chọn planning/scheduling strategy phù hợp | Biết board dùng **finite hay infinite**, có propagation setup/successor không |
| 5 | Thử đảo B→A trong phạm vi mô phỏng/được phê duyệt | Tính ra B 08–11, setup 11–12, A 13–17; A trễ |
| 6 | Kiểm tra result và alerts | A tardiness 5 giờ; không chấp nhận như lịch đạt nếu hạn A bắt buộc |
| 7 | Khôi phục A→B, xác nhận 08–12 / 13–14 / 14–17 | Không có overlap hoặc violation của MX-01 |
| 8 | Thử downtime bổ sung ở nhánh tách riêng | B kết thúc 17:30 khi có công suất tăng ca; nếu không thì dời sang ca sau |
| 9 | Mở quan hệ predecessor/successor của các hoạt động thực nếu có | Không để downstream operation bắt đầu sai hoặc quá capacity |
| 10 | Đối chiếu material/pegging/order status, xin duyệt | Kết luận rõ lịch nào được phát hành và lịch nào chỉ để thử |
| 11 | Save/publish theo quy trình | Re-read sau ghi, kiểm bản lịch thực và các cảnh báo còn lại |

**Không kéo thả trên production khi chưa biết chế độ lưu.** Có bảng cho thao tác mô phỏng, có tác vụ ghi kế hoạch trực tiếp hoặc trigger rescheduling theo strategy; quyền và quy trình phê duyệt phải được xác định trước.

### 11.3. Chiến lược scheduling có thể làm kết quả khác nhau

| Chế độ/thiết lập | Hệ quả cần theo dõi |
|---|---|
| **Finite scheduling** | Resource không được quá tải theo nguyên tắc cấu hình; thứ tự và downtime chi phối lịch |
| **Infinite scheduling** | Có thể xếp chồng/overload để báo nhu cầu công suất; **không chấp nhận** làm lịch vận hành hợp lệ của MX-01 |
| **Insert/shift neighboring activities** | Có thể dời công việc khác, tạo tác động dây chuyền ngoài đoạn đang nhìn |
| **Sequence-dependent setup** | Lịch đổi thứ tự làm thay setup group/time; cần nhìn tính toán sau thay đổi |
| **Fix/firm operation** | Giới hạn rescheduling một số activity; tự unfix có thể phá lịch đã xác nhận |
| **Heuristic/optimizer** | Có thể chọn phương án thỏa hoặc tối ưu theo objective nhưng không bảo đảm mọi KPI bắt buộc nếu constraints khác nhau |
| **Propagation to successor** | Nếu đang tắt/giới hạn, board có thể không tự dời các operation liên quan; phải kiểm thủ công |

**Kết luận bằng số thời gian thực sau scheduling**, không coi việc thanh lịch đã di chuyển trên giao diện là bằng chứng hệ thống đã cập nhật đúng setup, successor và pegging.

## 12. Ràng buộc cứng, ràng buộc mềm và cảnh báo

### 12.1. Phân loại theo mục đích nghiệp vụ

| Điều kiện | Trong bài nha-may | Phân loại kiểm tra |
|---|---|---|
| MX-01 không chạy song song | Bắt buộc | **Cứng theo yêu cầu bài tập** |
| Dừng 12:00–13:00 | Bắt buộc | **Cứng**; calendar downtime |
| A liên tục 4 giờ | Bắt buộc | **Cứng**; không chia qua bảo trì |
| B liên tục 3 giờ | Bắt buộc | **Cứng**; không chia qua cuối ca |
| Setup 1 giờ liên tục | Bắt buộc | **Cứng**; không trùng downtime |
| A hoàn tất trước/đúng 12:00 | Hạn được giao | **KPI chấp nhận**; PP/DS có thể chỉ cảnh báo tùy rule |
| B hoàn tất trước/đúng 17:00 | Hạn được giao | **KPI chấp nhận**; trễ phải được báo/phê duyệt |
| A fixed | Có trong nhánh thử lệnh gấp | Không tự dời nếu không được duyệt |
| O10→O20 theo routing thật | Chỉ khi có relation được cấu hình | Phải kiểm predecessor/successor theo master và order thực |

Thuật ngữ **cứng/mềm** trong bảng phản ánh **yêu cầu nghiệm thu tình huống**; không tuyên bố một ràng buộc luôn là hard constraint ở mọi scheduling strategy của SAP. Một plan vẫn có thể được hệ thống lưu kèm alert trễ hạn nhưng bị business reviewer đánh **FAIL**.

### 12.2. Cách ghi độ trễ và slack

~~~text
Completion lateness = actual scheduled finish - required due time
Tardiness           = max(0, lateness)
Earliness           = max(0, required due time - finish)

Resource capacity slack
  = available finite resource time - processing/setup load
~~~

Không dùng tổng capacity slack để thay cho kiểm tra **liên tục**. MX-01 có 0 giờ slack, nhưng một lịch đảo thứ tự B→A vẫn chiếm đúng 8 giờ và làm A trễ 5 giờ.

## 13. Bảo trì: kiểm tra thời điểm thiết bị và sự kiện lịch

Nhánh **Lập lịch hữu hạn và bảo trì** trong nha-may có thiết bị **EQ-01**, vị trí chức năng **FL-01**, ngưỡng bảo dưỡng **2.000 giờ**. Số đo trước là **1.995**; số đo mới **2.001** lúc **16:00 ngày 21/06/2026** được nhập bù lúc **08:00 ngày 22/06/2026**. Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995, lượt **08:15 ngày 22/06** thấy đã tới hạn. Kế hoạch bảo trì được bố trí trong khung dừng đã duyệt **12:00–13:00 ngày 22/06**.

Đối với bài PP/DS, dữ kiện này dùng để kiểm tra **tính nhất quán giữa yêu cầu bảo trì và thời gian resource không khả dụng**:

| Mốc | Ý nghĩa | Tác động kiểm chứng |
|---|---|---|
| 21/06 16:00 | **Thời điểm đo** 2.001 giờ, vượt ngưỡng 2.000 | Giải thích nguồn kích hoạt bảo dưỡng |
| 22/06 08:00 | **Thời điểm nhập** số đo bù | Không được nhầm với thời gian đo thực tế |
| 22/06 08:15 | Lượt kiểm tra phát hiện đến hạn | Kiểm notification/order và quyết định PM |
| 22/06 12:00–13:00 | **Khung ngừng máy được duyệt** | Resource liên quan phải không khả dụng trong lịch PP/DS |

**Quan trọng:** nha-may không cung cấp một bảng ánh xạ kỹ thuật giữa **EQ-01** và **resource MX-01**. Vì vậy chỉ liên kết downtime PM này với MX-01 khi **equipment/work center/resource mapping thực** và phê duyệt bảo trì xác nhận; không tự coi mọi equipment trong nhà máy tương đương một PP/DS resource. Khung dừng **12:00–13:00 của MX-01** là dữ kiện độc lập đã có trong bài toán lịch.

Nếu PM đổi khung dừng hoặc phát sinh dừng thêm 30 phút, phải:

1. Xác minh thời điểm bảo trì **thực và dự kiến**; tránh double booking do cả calendar và maintenance event cùng giảm công suất hai lần.
2. Cập nhật availability qua quy trình phù hợp, có chủ sở hữu PP/DS/PM.
3. Lập lịch lại phạm vi bị ảnh hưởng theo horizon và strategy được duyệt.
4. So A/B, setup, successor operations, due dates và alerts.
5. Chỉ phát hành lịch mới sau khi xác nhận năng lực và người chịu trách nhiệm sản xuất.

Chi phí quyết toán lệnh bảo trì **không được cộng tự động vào thời lượng A/B hoặc giá thành lệnh sản xuất** khi không có quy tắc phân bổ được duyệt. Bài này kiểm chứng **ràng buộc thời gian máy**, không tính lại cost settlement của nhánh bảo trì.

## 14. Kiểm tra tích hợp PP/DS – PP – MM – CO/FI khi đổi lịch

### 14.1. Tại sao cùng lệnh có nhiều mốc thời gian?

PP/DS planned start/end có thể khác thời điểm **thực sự xác nhận công đoạn**, thời điểm **backflush/GI**, **goods receipt thành phẩm** và thời điểm dữ liệu ghi vào FI/CO. Thay lịch kế hoạch **không tự chứng minh** các chứng từ kinh tế trước đó đã được đảo hoặc cập nhật.

| Lớp | Điều cần xác minh | Sai lệch thường gặp |
|---|---|---|
| **PP/DS scheduling** | Planned activity dates, sequence, resource, setup, alerts, fixed status | Lịch mới đặt A/B vào giờ máy dừng |
| **PP order** | Production order status, release, operation confirmations, actual start/end | Dời một công đoạn đã thực hiện thực tế |
| **MM component availability** | Material staging, reserved/available stock, inbound receipt dates | Máy có chỗ nhưng linh kiện chưa tới |
| **MM goods movements** | GI, backflush, GR, posting date, material documents | Lập lịch thay đổi nhưng GI/GR đã post ở kỳ khác |
| **QM** | Inspection status, batch/quality release khi sản phẩm phải qua kiểm tra | Công đoạn kế tiếp tưởng được phép nhưng lô còn bị chặn |
| **CO/FI** | Order actual costs, activity confirmations, valuation, settlement nếu phát sinh | Không thể “sửa giá thành” bằng việc chỉ dời thanh lịch |
| **SD/logistics** | Demand/delivery date, pegging, promised shipment và transport | B trễ 30 phút nhưng lịch giao vẫn giữ 17:00 chưa duyệt |
| **PM/EAM** | Maintenance downtime window và equipment availability | Resource hiển thị rảnh trong khung PM |

Không phát sinh bút toán FI/CO chỉ bởi thao tác kéo thả nếu nghiệp vụ/thiết kế không tạo posting; cần kiểm tra **document flow** khi có tác động sang confirmation, GI/GR, costs hoặc settlement.

### 14.2. Một chuỗi xác minh sau rescheduling

~~~text
PP/DS planning board result
  -> Detailed order/operation dates and resource assignments
  -> Predecessor/successor network and alerts
  -> Component availability + pegging
  -> PP order status and actual confirmations
  -> MM goods movements if already posted
  -> CO/FI actual postings if relevant
  -> Manufacturing/sales commitments and approved plan version
~~~

Với nha-may, bằng chứng tối thiểu là **MX-01, ngày 22/06/2026, resource calendar, hai lệnh A/B, setup 1 giờ, hạn A/B, downtime 12–13 và phương án xử lý khi thay đổi**. Không yêu cầu trích các con số cost của MO-06/ME-20 vào bài lịch hữu hạn này.

## 15. Chẩn đoán khi bảng lập lịch cho kết quả ngoài dự kiến

| Hiện tượng | Nguyên nhân cần phân biệt | Bằng chứng đầu tiên |
|---|---|---|
| A và B chồng thời gian trên MX-01 | Infinite scheduling, capacity >1, resource assignment khác, activity không được tính load | Scheduling strategy, resource capacity, activity/resource keys |
| Setup A→B biến mất | Chưa cấu hình setup group/matrix, setup đã gộp duration, không phát sinh đổi nhóm | Product/setup profile, before/after activity |
| Setup nằm trong 12:00–13:00 | Downtime chưa đưa vào resource calendar, heuristic cho đặt ngoài khả dụng | Resource availability và saved setup start/end |
| Đảo B→A không báo A trễ | Due date không được kiểm như hard constraint, alert/filter chưa bật | A scheduled finish 17:00 vs due 12:00 |
| Lịch nguyên bản bất ngờ có B bắt đầu trước 14:00 | Setup duration/continuity, downtime bị thiếu hoặc timezone sai | Timeline 12–13, setup 13–14, start of B |
| B bị cắt ra 2 đoạn để khớp 17:00 | Scheduling mode cho phép split/interrupt | Operation continuity rule và actual activity segments |
| Dừng thêm 30 phút nhưng B vẫn kết thúc 17:00 | Extra downtime chưa được ghi, overlap, setup thiếu hoặc resource calendar sai | Downtime 13–13:30 và setup/B start-end |
| Cố định A nhưng A bị dời | Fixed/firmed marker không hiệu lực, heuristic override, user thay trạng thái | Before/after fixed status, scheduling log |
| Công đoạn O20 đứng trước O10 | Không có precedence/offset, propagation không chạy | Routing/PDS relations, successor operation dates |
| Một order trễ dù máy đủ tải tổng | Processing phải liên tục, setup/downtime chia capacity thành cửa sổ không đủ | Resource calendar theo phút, operation duration |
| B được hoàn tất nhưng giao hàng vẫn thiếu | Pegging/demand, material availability, confirmation/stock/QM | Supply-demand alerts, GR/stock status |
| Board đã thay đổi nhưng PP order không như dự kiến | Save/publish/integration/scheduling version khác, order bị fixed hoặc không đồng bộ | Planning version, integration status, target order readback |
| Lệnh gấp 60 phút “chen được” dù tải đủ 8 giờ | Có hoạt động bị đẩy ra ngoài ca, setup mới bị bỏ, overload hoặc A unfix | Toàn bộ horizon, changed activities, overtime authorization |

**Thứ tự khoanh vùng:** **scope/resource và thời gian → calendar/downtime → finite capacity → setup → operation continuity → due/fixed dates → successor/pegging → execution/integration**. Không thay đổi đồng thời setup, calendar, due date và fixed flag nếu chưa xác định nguyên nhân.

## 16. Bộ ca kiểm thử chức năng

Mỗi test dùng một **bản sao/lần mô phỏng độc lập**, khôi phục baseline A→B trước ca khác; không cộng dồn các lỗi. Kết quả được xác nhận trong môi trường thử nghiệm có dữ liệu **nha-may**, không thao tác phá dữ liệu lịch sản xuất thực.

| Test ID | Kịch bản | Kỳ vọng PASS |
|---|---|---|
| **TC01** | Xem calendar MX-01 ngày 22/06/2026 | Ca 08:00–17:00, dừng 12:00–13:00 đúng giờ Việt Nam |
| **TC02** | Kiểm finite resource một máy | Không có 2 processing activities song song trên MX-01 |
| **TC03** | A 4 giờ, due 12:00 | A **08:00–12:00**, đúng hạn |
| **TC04** | Setup A→B 1 giờ liên tục | Setup **13:00–14:00**, không chạm downtime |
| **TC05** | B 3 giờ, due 17:00 | B **14:00–17:00**, đúng hạn |
| **TC06** | Kiểm tổng tải | A+B+setup = **8 giờ** = usable **8 giờ** |
| **TC07** | Đảo trình tự B→A | B 08–11, setup 11–12, A 13–17; **A trễ 5 giờ** |
| **TC08** | B→A với lịch chỉ kiểm capacity | Phân biệt capacity feasible với **A due date FAIL** |
| **TC09** | Thử chạy A qua downtime 12–13 | Không chấp nhận vì A yêu cầu liên tục và máy dừng |
| **TC10** | Thử đặt setup vào 12–13 | Không chấp nhận vì setup liên tục dùng MX-01 |
| **TC11** | Thêm dừng 13:00–13:30, giữ A trước B | Setup 13:30–14:30, B 14:30–17:30 sớm nhất nếu có overtime |
| **TC12** | TC11, được duyệt tăng ca đủ tới 17:30 | B có thể kết thúc 17:30; cảnh báo **trễ 30 phút** không bị xóa |
| **TC13** | TC11, **không** được duyệt tăng ca | Không cho B vượt 17:00; dời sang ca khả dụng kế tiếp/đề xuất khác và báo ngày giao |
| **TC14** | B phải liên tục nhưng hệ thống tách B qua ca khác | Xác định **FAIL** với điều kiện bài tập |
| **TC15** | A fixed 08–12, lệnh gấp 60 phút | Không chèn vào 08–12, không đẩy A nếu chưa duyệt |
| **TC16** | Tính tải khi A fixed và không có overtime | Usable slack **0 giờ**, không thể thêm 60 phút |
| **TC17** | Kiểm resource khác cho lệnh gấp | Xác minh alternative resource/tooling/setup/calendar trước khi chọn |
| **TC18** | User thay strategy từ finite sang infinite | Phát hiện overload hoặc scheduling violation, không chấp nhận làm lịch vận hành |
| **TC19** | Setup matrix khác theo sản phẩm ở một bộ test độc lập | Kiểm tra duration theo rule hiện hành thay vì hard-code 1 giờ |
| **TC20** | Công đoạn đã confirmed thực tế nhưng bị kéo dời | Phát hiện status/actual dates, không ghi đè xác nhận |
| **TC21** | DEMO-01 O10 09–11, transfer 15 phút, R-02 từ 11:30 | O20 11:30–12:30 và precedence đúng |
| **TC22** | DEMO-01 O10 trễ 45 phút | O20 12:00–13:00, vừa khung R-02 |
| **TC23** | DEMO-01 O10 trễ 60 phút | O20 sớm nhất 12:15–13:15, quá khung 15 phút |
| **TC24** | Xem pegging/component của operation kế tiếp | Không kết luận OK chỉ vì resource rảnh khi component chưa available |
| **TC25** | Số đo EQ-01 là 2.001 lúc 21/06 16:00, nhập 22/06 08:00 | Phân biệt **measurement timestamp** với **entry timestamp** |
| **TC26** | Lượt kiểm tra 08:15 ngày 22/06 | Xác định đã vượt ngưỡng bảo dưỡng 2.000 giờ so với 1.995 trước đó |
| **TC27** | Kiểm PM 12:00–13:00 và PP/DS MX-01 | Xác minh mapping equipment–resource và downtime được phản ánh đúng, không giảm capacity hai lần |
| **TC28** | Dời thứ tự làm operation kế tiếp bị trễ | Có document/network dates, successor capacity alert và phương án phê duyệt |
| **TC29** | Save kết quả từ simulation sang kế hoạch thật | Re-read cùng planning version/resource, đối chiếu start/end và fixed flags |
| **TC30** | Đề nghị xóa due date B để hết đỏ alert | Không coi hết cảnh báo là PASS nếu không có duyệt thay yêu cầu giao hàng |

### 16.1. Mẫu bằng chứng thực thi

~~~text
Test ID / Planning version / Scenario ID:
Date/timezone: 22-06-2026 / Asia/Ho_Chi_Minh
System/client / PP-DS release / app/board:
Resource: MX-01
Calendar: 08:00-17:00, PM 12:00-13:00
Order A / activity key / duration / due / fixed status:
Order B / activity key / duration / due / fixed status:
Setup pair/group, duration and origin:
Before sequence, start-end and screenshot/trace:
Changed variable (one per test):
After sequence, start-end and capacity load:
Predecessor/successor rules and downstream resource:
Material availability / pegging / PP order actual status:
Due-date/tardiness result:
Warnings/errors and violated hard/soft controls:
Approved overtime/alternative capacity (if any):
Expected vs actual / PASS-FAIL:
Change approval / saved-plan readback / reviewer:
~~~

## 17. Bài thực hành theo ngữ cảnh nha-may

**Các nhánh A–D đều bắt đầu từ cùng bộ dữ kiện MX-01, ngày 22/06/2026 và được xét độc lập.** Mỗi khi thử một nhánh, khôi phục lịch gốc để tránh cộng dồn các thay đổi khác. Bài E là ví dụ độc lập DEMO-01, không làm phát sinh tải trên MX-01.

### Đề A – Xếp lịch A và B đúng hạn

MX-01 có ca **08:00–17:00**, dừng **12:00–13:00**, không song song; A **4 giờ**, hạn **12:00**; B **3 giờ**, hạn **17:00**; đổi sản phẩm **1 giờ liên tục**. Hai lệnh sẵn sàng ngay đầu ca, các công đoạn liên tục.

**Yêu cầu:** tính usable capacity, tổng tải cần và xác định start/end của A, setup, B khi phải đạt cả hai hạn. Kiểm tra số phút trễ của từng lệnh.

### Đề B – Đảo thứ tự

Giữ nguyên dữ kiện đề A nhưng đặt **B trước A** và bắt đầu B từ **08:00**.

**Yêu cầu:** lập lịch khả thi theo capacity và downtime, tính thời gian hoàn tất A và số giờ A trễ hạn; giải thích vì sao lịch có thể không quá tải nhưng không đạt nghiệm thu.

### Đề C – Dừng thêm 30 phút

Khôi phục lịch **A→B**. Ngay sau bảo trì 12:00–13:00, máy dừng thêm **30 phút từ 13:00 tới 13:30**. Hai operation và setup vẫn phải chạy liên tục. Xét riêng trường hợp **được duyệt tăng ca** và **không được duyệt tăng ca**.

**Yêu cầu:** tìm thời gian kết thúc B sớm nhất trong phương án được duyệt tăng ca, mức trễ hạn 17:00, và quyết định khi không được duyệt. Có được ghi B chạy 14:30–17:00 rồi hoàn tất 30 phút ở ca khác không?

### Đề D – Lệnh gấp và hoạt động fixed

Khôi phục lịch gốc, đánh dấu **A fixed 08:00–12:00**; nhận thêm lệnh gấp cần **60 phút** trên MX-01. Không biết nhóm setup của lệnh gấp, không có ca bổ sung nào đã được duyệt.

**Yêu cầu:** tính tổng thời gian máy còn rảnh, nêu vì sao không được chèn lệnh gấp vào A, và liệt kê các thông tin/phương án phải lấy trước khi hứa giao.

### Đề E – Kiểm operation kế tiếp (ví dụ độc lập)

Trong **DEMO-01** (không liên quan MX-01), operation O10 kết thúc **11:00**, lag chuyển **15 phút**, operation O20 cần **1 giờ liên tục** trên R-02 có cửa sổ **11:30–13:00**. Kiểm tra O20 nếu O10 kết thúc nguyên lịch, trễ **45 phút**, rồi trễ **60 phút**.

**Yêu cầu:** xác định start/end sớm nhất của O20 và nêu ca nào vượt cửa sổ R-02.

### Đề F – Sự kiện bảo trì đến trễ

Thiết bị **EQ-01/FL-01** có ngưỡng **2.000 giờ**; số đo trước **1.995**, đo **2.001 lúc 16:00 21/06**, nhập hệ thống **08:00 22/06**; kiểm tra đến hạn lúc **08:15 22/06**. Khung bảo trì dự kiến 12:00–13:00 trong ngày 22/06.

**Yêu cầu:** phân biệt mốc đo và mốc nhập, giải thích vì sao lần kiểm tra cuối 21/06 chưa thấy đến hạn trong hệ thống, và nêu kiểm tra cần có trước khi coi downtime đã được phản ánh đúng trên MX-01.

## 18. Đáp án và tự đối chiếu

| Đề | Kết quả đúng | Giải thích |
|---|---|---|
| **A – capacity** | **9 giờ ca − 1 giờ downtime = 8 giờ**; tải **4+1+3=8 giờ**, slack **0** | Lịch vừa đủ, cần kiểm vị trí các block |
| **A – lịch** | A **08:00–12:00**, PM 12:00–13:00, setup **13:00–14:00**, B **14:00–17:00** | A/B đều trễ **0 phút** |
| **B – đảo** | B **08:00–11:00**, setup 11:00–12:00, PM 12:00–13:00, A **13:00–17:00** | Capacity đủ nhưng A trễ **5 giờ** so hạn 12:00 |
| **C – dừng thêm** | PM 12–13, extra stop 13:00–13:30, setup 13:30–14:30, B **14:30–17:30** | Nếu overtime được duyệt đủ, B trễ **30 phút** |
| **C – không tăng ca** | Không thể hoàn tất B trong cửa sổ ca 08–17 theo điều kiện liên tục | Dời B tới **ca khả dụng kế tiếp** hoặc phương án đủ điều kiện, báo mốc giao lại; không khẳng định giờ nếu thiếu calendar |
| **C – chia B** | **Không được** theo dữ kiện | Processing B phải liên tục 3 giờ |
| **D – lệnh gấp** | **0 giờ** slack, thiếu tối thiểu **60 phút processing**, chưa tính setup có thể thêm | Giữ A fixed; xem overtime, alternate resource, khả năng dời B hoặc thương lượng hạn |
| **E – O10 kết thúc 11:00** | O20 **11:30–12:30** | Lag 15 phút đủ từ 11:15; R-02 chỉ rảnh từ 11:30 |
| **E – O10 trễ 45 phút** | O20 **12:00–13:00** | Vừa kết thúc khi hết cửa sổ |
| **E – O10 trễ 60 phút** | O20 sớm nhất **12:15–13:15** về logic, vượt cửa sổ **15 phút** | Cần lịch/resource mới; không lưu như lịch hữu hạn hợp lệ |
| **F – PM** | Đo 2.001 lúc 21/06 16:00, nhập 22/06 08:00, kiểm tra 22/06 08:15 | Đã vượt ngưỡng 2.000; cần xác minh mapping EQ-01→resource và downtime calendar; không coi thời điểm nhập là thời điểm đo |

**Đối chiếu đạt** phải có **lịch, cảnh báo và điều kiện công đoạn kế tiếp**. Đáp án số học một mình chưa đủ nếu activity bị fixed, resource khác đã kín hoặc chưa kiểm tính sẵn sàng vật tư.

## 19. Quy trình nghiệm thu và bàn giao lịch

### 19.1. Hồ sơ quyết định trước khi lưu

| Điều kiện | Bằng chứng đạt |
|---|---|
| Đúng dữ liệu thực hành | MX-01, ngày 22/06/2026 giờ Việt Nam, A 4h, B 3h, setup 1h, PM 12–13 |
| Đúng capacity | Finite one-machine, không chồng tải, không tạo work trong downtime |
| Đúng liên tục | A, B, setup không bị chia không hợp lệ |
| Đúng thứ tự | A trước B khi cần đạt cả hai hạn |
| Đúng thời điểm | A kết thúc 12:00, B kết thúc 17:00 theo baseline |
| Fixed/firmed | Không dời A đã cố định khi chưa có duyệt |
| Successor constraints | Operation sau hợp lệ về precedence, lag, resource, material và QM nếu áp dụng |
| Maintenance alignment | Cửa sổ ngừng máy đã được kiểm với nguồn PM và mapping thiết bị/resource khi có |
| Alert review | Cảnh báo chậm hạn/overload được đọc và xử lý; không chỉ “không có màu đỏ” |
| Tác động liên phân hệ | PP order status, confirmation, MM, CO/FI và delivery/pegging đã được đánh giá |
| Change governance | Có người duyệt overtime, thay lịch và thông báo hạn giao |
| Readback | Save/publish đúng planning version, mở lại board và kiểm start/end |

### 19.2. Mẫu biên bản quyết định

~~~text
Schedule Review ID:
Practice context: nha-may / NM-06 / PP-DS sequence check
System / client / planning version / scheduling profile:
Resource / date / timezone: MX-01 / 22-06-2026 / Asia/Ho_Chi_Minh
Resource shift: 08:00–17:00
Approved PM downtime: 12:00–13:00
Order A duration/due: 4h / 12:00
Order B duration/due: 3h / 17:00
Setup: 1h uninterrupted
No-overlap, no-interruption: CONFIRMED
Before sequence and exact start-end:
Changed variable / reason:
After sequence and exact start-end:
Resource capacity utilization / overlaps:
Due-date lateness A/B:
Fixed activities:
Downstream predecessor/successor and pegging check:
Material / quality / execution constraints:
Maintenance window and EQ-01/resource mapping if applicable:
Approved overtime or alternative resource:
PP/DS alerts and unresolved exceptions:
Business and production sign-off:
Saved plan and readback evidence:
Communication of revised completion/delivery dates:
~~~

## 20. Ghi nhớ khi điều chỉnh sequence trong SAP PP/DS

- **Kéo lệnh lên trước không có nghĩa chỉ đổi vị trí hình vẽ**: phải tính lại setup, downtime, finite capacity, due date, fixed activity và propagation tới operation kế tiếp.
- Với dữ liệu **nha-may**, **MX-01 có 8 giờ khả dụng**, tải A 4h + setup 1h + B 3h = **8h**. Lịch đạt là **A 08–12 → bảo trì 12–13 → setup 13–14 → B 14–17**.
- **Đảo B lên trước A** vẫn vừa tải nhưng làm **A trễ 5 giờ**. Đừng chỉ nghiệm thu tổng công suất.
- **Dừng thêm 30 phút từ 13:00** khiến **B sớm nhất kết thúc 17:30** nếu được phép tăng ca; nếu không được duyệt phải dời B sang ca khả dụng và báo lại hạn. Không chia B khi bài yêu cầu chạy liên tục.
- **A fixed** không được tự dịch hoặc chèn lệnh gấp 60 phút vào 08–12; lịch chuẩn **không có slack** và setup của lệnh gấp còn cần xác minh.
- **Lệnh đứng sau trên cùng máy** không đồng nghĩa **operation kế tiếp theo routing**. Với routing thực, kiểm predecessor/successor, transfer lag, overlap, resource calendar và quality/material release.
- **Bảo trì thực và lịch kế hoạch phải khớp**; phân biệt giờ đo thiết bị, giờ nhập hệ thống và giờ PP/DS coi resource không khả dụng.
- Với **SAP_FUNCTIONAL**, bằng chứng tốt phải nối được **resource/calendar → activity/order → sequence/setup → successor/pegging → PP/MM/CO-FI liên quan**, cùng phép tính đúng và phê duyệt thay đổi.
