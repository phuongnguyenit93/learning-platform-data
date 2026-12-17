# So sánh lịch hữu hạn và vô hạn khi hai công đoạn tranh cùng một nguồn lực

> **Học phần:** **SAP_FUNCTIONAL** — **Lập lịch chi tiết SAP PP/DS**. Bài học hướng dẫn cấu hình, mô phỏng và kiểm chứng khác biệt giữa **lập lịch vô hạn (infinite scheduling)** và **lập lịch hữu hạn (finite scheduling)** khi hai công đoạn dùng chung một máy. Bối cảnh thực hành lấy từ tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy** (mã bối cảnh **nha-may**): nhà máy **NM01**, tháng **06/2026**, giờ **Việt Nam**, nguồn lực **MX-01**, lịch ngày **22/06/2026**. Các nhánh lắp ráp, phối trộn, MTO và bảo trì của tình huống gốc được xem xét **độc lập**; bài này chỉ tính và đối chiếu **nhánh lập lịch hữu hạn và thời gian bảo trì**, không cộng chi phí, lượng vật tư hoặc sản lượng từ các nhánh khác.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Giải thích sự khác nhau giữa **lịch đặt công đoạn theo nhu cầu ngày hạn không giới hạn năng lực** và **lịch chỉ đặt công đoạn vào khoảng nguồn lực thực sự còn khả dụng**.
2. Phân biệt **thời lượng gia công, thời lượng chuyển đổi sản phẩm (setup), thời gian máy dừng bảo trì, lịch ca và thời hạn giao**.
3. Lập và đọc bảng Gantt để chứng minh hai công đoạn có **overlap/capacity overload** hay không; biết khi nào hai hạn giao tuy hiển thị đạt nhưng lịch **không thể thực thi**.
4. Tính lịch hữu hạn đúng cho MX-01: **A 08:00–12:00 → bảo trì 12:00–13:00 → đổi sản phẩm 13:00–14:00 → B 14:00–17:00**.
5. Chỉ ra vì sao **đảo thứ tự B → A** làm A trễ hạn, vì sao **dừng thêm 30 phút sau 13:00** làm B sớm nhất kết thúc **17:30 khi được duyệt tăng ca**, và vì sao không thể chèn một lệnh gấp **60 phút** vào A đã cố định.
6. Kiểm tra các dữ liệu/cấu hình PP/DS: **resource calendar, capacity, PDS/production version, operation/activity, setup matrix, thứ tự ưu tiên, firming và scheduling strategy**.
7. Liên hệ lịch máy với dữ liệu bảo trì **EQ-01 / FL-01 / BT-22 / PM-22** mà không nhầm **giờ đo đồng hồ, giờ ghi nhận ERP, thời điểm chạy kiểm tra và lịch ngừng máy**.
8. Thiết kế UAT cho lịch thường, trùng nguồn lực, đảo thứ tự, khóa công đoạn, ngừng bổ sung, thêm lệnh khẩn, đồng bộ PP/DS–PP/PM và kiểm chứng tác động tới logistics.

**Giới hạn:** thời gian và định danh thuộc dữ liệu thực hành đã giao; không phải lịch sản xuất thật. Mức độ tự động xếp lịch và thuật ngữ màn hình phụ thuộc **SAP APO PP/DS, S/4HANA embedded PP/DS, bản phát hành, cấu hình resource và giấy phép/ứng dụng khả dụng**.

## 2. Đề bài NM-06: đủ dữ kiện để tính lịch

### 2.1. Dữ kiện của nhánh lập lịch

| Trường | Giá trị dùng trong bài | Vai trò |
| --- | --- | --- |
| Nhà máy giả lập | **NM01** | Bối cảnh nghiệp vụ |
| Ngày kiểm tra | **22/06/2026** | Ngày của lịch nguồn lực |
| Múi giờ | **Giờ Việt Nam** | Dùng nhất quán khi đối chiếu time stamp |
| Resource | **MX-01** | Máy dùng chung, **không chạy đồng thời hai công đoạn** |
| Ca làm việc | **08:00–17:00** | Chín giờ theo đồng hồ, gồm giờ dừng |
| Khoảng dừng bảo trì đã duyệt | **12:00–13:00** | Một giờ **không khả dụng cho gia công hoặc setup** |
| Công đoạn/lệnh **A** | **4 giờ liên tục** | Sẵn sàng từ đầu ca, hạn **12:00** |
| Công đoạn/lệnh **B** | **3 giờ liên tục** | Sẵn sàng từ đầu ca, hạn **17:00** |
| Chuyển sản phẩm khi đổi A ↔ B | **1 giờ liên tục** | Cần chiếm nguồn lực, không được chồng lên A/B hoặc downtime |
| Khả năng song song | **Không có** | Tại mỗi thời điểm MX-01 chỉ xử lý một activity |
| Tính liên tục | **Mỗi công đoạn phải chạy liên tục** | Không được tách A hoặc B thành hai đoạn để lách cửa sổ 12–13 |
| Kịch bản bổ sung | Dừng thêm **30 phút sau 13:00**, lệnh gấp **60 phút** | Chạy các test riêng có cùng baseline |

**Lưu ý:** “A” và “B” là tên lệnh/công đoạn theo tình huống, không tự gán thêm mã production order hay nguyên vật liệu. Hạn **12:00 của A** và **17:00 của B** là mốc kết thúc cần đạt; không phải ngày bắt đầu.

### 2.2. Tính công suất sẵn có trước khi xếp lệnh

```text
Độ dài ca theo đồng hồ = 17:00 − 08:00 = 9 giờ
Downtime bảo trì đã duyệt = 12:00–13:00 = 1 giờ
Thời gian máy có thể thực hiện hoạt động = 9 − 1 = 8 giờ

Cửa sổ khả dụng:
  W1 = [08:00, 12:00) = 4 giờ
  W2 = [13:00, 17:00) = 4 giờ

Gia công A = 4 giờ
Gia công B = 3 giờ
Đổi sản phẩm A → B = 1 giờ
Tổng thời gian chiếm MX-01 = 4 + 3 + 1 = 8 giờ

Độ dư công suất trong các cửa sổ cho lịch A → B:
  8 giờ khả dụng − 8 giờ cần dùng = 0 giờ
```

**Hai phép trừ phải rõ phạm vi:** bảo trì **1 giờ** đã được loại khỏi **8 giờ khả dụng**, nên **không trừ bảo trì lần thứ hai** khi so tổng tải. Ngược lại, khi dùng ca danh nghĩa **9 giờ**, phải tính cả **1 giờ bảo trì** và **1 giờ setup**, không so riêng 4 + 3 = 7 rồi kết luận còn hai giờ trống.

## 3. “Vô hạn” và “hữu hạn” nghĩa là gì trong bài này?

| Câu hỏi | Lịch vô hạn (infinite) | Lịch hữu hạn (finite) |
| --- | --- | --- |
| Công suất cùng thời điểm | Có thể đề xuất nhiều công đoạn trên cùng một resource/time slot vì chưa ràng buộc capacity | Không xếp vượt capacity nếu resource và activity được đặt finite đúng |
| Hạn giao | Dễ hiển thị cả hai lệnh kịp hạn khi overlap | Kiểm tra hạn **sau** khi loại overlap, setup và downtime |
| Bảo trì | Có thể vẫn thấy tải chồng lên break hoặc trùng giữa hai lệnh tùy loại chạy/thiết lập | Khoảng maintenance đã gán là unavailable thì không được chiếm |
| Setup | Nếu chưa áp sequence/setup constraints, dễ bị bỏ khỏi ước lượng | Phải dành đủ **1 giờ liên tục** giữa A và B theo giả định |
| Kết quả chính | **Lịch yêu cầu/năng lực cần**, hữu ích để nhìn overload | **Lịch có khả năng thực hiện** trên máy thực |
| Lỗi thường gặp | “Hai lệnh đều xanh” dù cùng chiếm máy | “Không tìm thấy giờ” khi thực tế thiếu lịch ca, setup hoặc resource data |
| Cần kiểm tra | Overlap, load profile, resource demand, due-date feasibility | Start/end, setup position, maintenance, priority, order status, alerts |

**Không đồng nhất** “infinite scheduling” với một nút cố định có hành vi giống hệt ở mọi SAP. Một strategy có thể vẫn tôn trọng một số quan hệ trước–sau trong order nhưng **không tuân giới hạn capacity**; một strategy khác có thể bỏ qua setup matrix. Vì vậy bài dùng **hai mô hình đối chứng rõ giả định**: vô hạn để bộc lộ tranh chấp nguồn lực; hữu hạn để đạt tất cả ràng buộc thực thi.

### 3.1. Ràng buộc toán học tối thiểu

Gọi A, B là các khoảng thời gian liên tục; khi cả hai chạy trên MX-01, tại mọi thời điểm ngoài bảo trì:

```text
capacity(MX-01) = 1 công đoạn tại một thời điểm

Với mọi thời điểm t:
  usage_A(t) + usage_B(t) + usage_setup(t) ≤ 1

usage_maintenance(t) = 1 trong [12:00, 13:00)
Khi maintenance chiếm nguồn lực:
  usage_A(t) = usage_B(t) = usage_setup(t) = 0

duration(A) = 4 giờ liên tục
duration(B) = 3 giờ liên tục
duration(setup A → B) = 1 giờ liên tục

Finish(A) ≤ 12:00
Finish(B) ≤ 17:00
```

Ký hiệu khoảng **[start, finish)** là quy ước phân tích: công đoạn A kết thúc lúc **12:00** không trùng khoảng bảo trì **bắt đầu 12:00**. Khi đối chiếu giao diện SAP thực tế, phải đọc độ chính xác thời gian và rounding/calendar rule của hệ.

## 4. Lịch vô hạn minh họa: hai lệnh cùng tranh MX-01

Giả sử một lần lập lịch **ưu tiên ngày hạn sớm** và chỉ đặt hai hoạt động theo ngày sẵn sàng **08:00**, **chưa dùng capacity constraint và chưa áp quan hệ setup giữa hai lệnh**. Phương án đối chứng:

| Hoạt động | Start | Finish | Deadline | Trạng thái nhìn theo ngày hạn |
| --- | --- | --- | --- | --- |
| A, 4 giờ | **08:00** | **12:00** | 12:00 | Đúng hạn |
| B, 3 giờ | **08:00** | **11:00** | 17:00 | Đúng hạn |
| Maintenance | 12:00 | 13:00 | Cửa sổ cố định | Không khả dụng cho sản xuất |
| Setup A → B | Chưa có slot hợp lệ | Chưa có | 1 giờ bắt buộc khi chạy tuần tự | Chưa kiểm chứng |

```text
Thời gian:   08  09  10  11  12  13  14  15  16  17
A vô hạn:    [ A | A | A | A ]
B vô hạn:    [ B | B | B ]
Bảo trì:                    [PM]
Dấu hiệu:   [overlap A+B trong 08:00–11:00]
```

Trong **08:00–11:00**, hai lệnh cùng đòi MX-01. Máy có capacity **1**, còn demand **2**, tức **200% công suất tại thời điểm tranh chấp**. Phần tải vượt một đơn vị capacity kéo dài **3 giờ**, tương đương **3 giờ-máy overload** trong đoạn này.

```text
Overlap = 11:00 − 08:00 = 3 giờ
Nhu cầu tại mỗi thời điểm overlap = 2 máy-tương-đương
Cung ứng = 1 máy-tương-đương
Excess load theo thời gian = (2 − 1) × 3 = 3 giờ-máy
```

**Kết luận:** một báo cáo “A và B đều kịp hạn” **không chứng minh khả thi** nếu cùng đòi một resource vật lý. Mô hình vô hạn cho thấy **demand và overload**, không phải lịch cam kết chạy sản xuất. Mức overload trên có ý nghĩa cho **minh họa sắp xếp đồng thời này**, không phải khẳng định PP/DS luôn cho ra chính xác hai thanh thời gian đó.

### 4.1. Vì sao không thể “sửa” bằng cách thêm setup lên overlap?

Setup **phải nằm giữa hai công đoạn được xử lý tuần tự** và chiếm máy **1 giờ liên tục**. Nếu chưa chọn thứ tự, khoảng setup không được xác định về mặt thực thi; thêm một dòng setup nhưng vẫn cho A và B cùng chạy **08:00–11:00** không làm lịch hợp lệ.

Người học phải kết luận: lịch vô hạn **có nhu cầu đúng** (4 giờ A, 3 giờ B), nhưng **không tuân hai điều kiện** là **không chạy song song** và **đổi sản phẩm 1 giờ liên tục**. Nếu công cụ có capacity alert/overload visualization, lưu kết quả kèm selection và timestamp thay vì chỉ chụp hai thanh “đúng hạn”.

## 5. Lịch hữu hạn chuẩn cho NM-06

Theo dữ kiện thực hành, lịch đáp ứng đủ điều kiện là:

| Thứ tự | Khoảng thời gian 22/06/2026 | Activity | Resource | Thời lượng | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| 1 | **08:00–12:00** | **A** | MX-01 | **4 giờ** | Kết thúc đúng hạn **12:00** |
| 2 | **12:00–13:00** | **Bảo trì** | MX-01 unavailable | **1 giờ** | Không được chạy A/B/setup |
| 3 | **13:00–14:00** | **Đổi sản phẩm A → B** | MX-01 | **1 giờ** | Setup liên tục sau khi máy sẵn sàng |
| 4 | **14:00–17:00** | **B** | MX-01 | **3 giờ** | Kết thúc đúng hạn **17:00** |

```text
22/06/2026       08   09   10   11   12   13   14   15   16   17
MX-01            | A  | A  | A  | A  | PM | SU | B  | B  | B  |
                 08:00               12:00               17:00

A      = [08:00, 12:00)  => 4 giờ, due 12:00, lateness 0
PM     = [12:00, 13:00)  => 1 giờ downtime
Setup  = [13:00, 14:00)  => 1 giờ liên tục
B      = [14:00, 17:00)  => 3 giờ, due 17:00, lateness 0
```

### 5.1. Năm điều kiện kiểm chứng PASS

1. **Không overlap:** tại không thời điểm nào có hai hoạt động production/setup chiếm MX-01.
2. **Không xâm phạm downtime:** các khoảng A, B và setup **không giao nhau** với **[12:00, 13:00)**.
3. **Không cắt công đoạn:** A chạy một đoạn 4 giờ, B chạy một đoạn 3 giờ; setup một đoạn 1 giờ.
4. **Đúng thứ tự có setup:** kết thúc A rồi setup, sau đó mới B; việc bảo trì giữa A và setup được phép theo bối cảnh. Không đặt setup vào PM.
5. **Đúng hạn:** **finish A = 12:00**, **finish B = 17:00**; không giả định có buffer hoặc overtime trong kịch bản chính.

### 5.2. Capacity utilization

Có **8 giờ khả dụng** ngoài maintenance, và **8 giờ bị chiếm** bởi gia công và setup.

```text
Production processing load = 4 + 3 = 7 giờ
Setup load = 1 giờ
Total occupied available capacity = 7 + 1 = 8 giờ

Utilization so với available capacity (gồm setup)
= 8 / 8 = 100%

Tỷ phần thời gian trực tiếp gia công
= 7 / 8 = 87,5% của giờ khả dụng

Tỷ phần setup
= 1 / 8 = 12,5% của giờ khả dụng
```

**Cẩn thận khi gọi KPI:** “Utilization 100%” ở đây là **machine occupancy gồm setup**, không phải OEE hoặc productive processing rate 100%. Máy chỉ gia công thực sự **7 giờ**, setup 1 giờ và downtime 1 giờ trên ca 9 giờ. Lịch không có **slack capacity**; bất kỳ lỗi/dừng thêm nào đòi hỏi điều chỉnh lịch hoặc tăng ca.

## 6. Đảo thứ tự B → A: đủ giờ nhưng vẫn trễ hạn

Giữ nguyên **tám giờ khả dụng**, nhưng đặt **B trước A**. Một phương án sớm nhất không vi phạm khả năng liên tục và downtime là:

| Hoạt động | Start | Finish | Thời lượng |
| --- | --- | --- | --- |
| B | **08:00** | **11:00** | 3 giờ |
| Setup B → A | **11:00** | **12:00** | 1 giờ |
| Bảo trì | **12:00** | **13:00** | 1 giờ unavailable |
| A | **13:00** | **17:00** | 4 giờ |

Tổng giờ nguồn lực vẫn đủ, không có overlap và không tách A/B; **nhưng A kết thúc lúc 17:00**, tức trễ hạn **12:00** tới **5 giờ**. B vẫn sớm hơn hạn 17:00.

```text
Lateness(A) = finish(A) − due(A)
            = 17:00 − 12:00
            = +5 giờ

Lateness(B) = max(0, finish(B) − due(B))
            = max(0, 11:00 − 17:00)
            = 0 giờ

Ca đảo thứ tự: capacity feasible nhưng due-date infeasible cho A.
```

**Vì sao A không thể chạy 11:00–15:00?** A bắt buộc **4 giờ liên tục** nhưng khoảng **12:00–13:00** là dừng bảo trì, nên không được cắt A thành **11:00–12:00 + 13:00–16:00**. Đặt setup từ 11–12 giúp A sớm nhất bắt đầu 13:00; vẫn trễ.

**Thông điệp khi duyệt lịch:** *finite* không có nghĩa mọi deadline tự đạt. Nó bảo vệ capacity constraints. Còn lựa chọn sequence cần **priority/due date rules** phù hợp; trong NM-06 phải ưu tiên A trước B để đạt cả hai hạn.

## 7. Dừng thêm 30 phút sau 13:00: lượng việc không đổi nhưng thiếu công suất

Đây là **nhánh thử riêng** bắt đầu từ lịch hữu hạn chuẩn, không cộng dồn với tình huống đảo B → A. Giả định có **30 phút ngừng MX-01 ngay sau 13:00** và được phép tiếp tục sau đó. Giữ **A đã làm 08:00–12:00** và bảo trì chuẩn 12:00–13:00.

### 7.1. Nếu tăng ca được phê duyệt

| Activity | Start | Finish | Giải thích |
| --- | --- | --- | --- |
| A | 08:00 | 12:00 | Không đổi |
| Bảo trì theo kế hoạch | 12:00 | 13:00 | Không đổi |
| Dừng thêm | **13:00** | **13:30** | 30 phút downtime mới |
| Setup A → B | **13:30** | **14:30** | Một giờ liên tục, không trùng downtime |
| B | **14:30** | **17:30** | Ba giờ liên tục, cần 30 phút overtime |

```text
Available capacity trong ca thông thường:
  Ca gốc 9 giờ − PM 1 giờ − downtime mới 0,5 giờ = 7,5 giờ

Workload không đổi:
  A 4 + setup 1 + B 3 = 8 giờ

Thiếu capacity trước 17:00:
  8 − 7,5 = 0,5 giờ = 30 phút

Finish earliest của B trong lịch giữ A:
  Setup sau downtime = [13:30,14:30)
  B = [14:30,17:30)
  B lateness so với due17:00 = 30 phút
```

**17:30 là thời điểm hoàn tất sớm nhất dưới giả định đã duyệt tăng ca đến 17:30.** Không thể đưa setup vào 13:00–13:30 vì máy đang dừng, và không thể cắt B ra hai đoạn nếu kịch bản yêu cầu liên tục.

### 7.2. Nếu không được duyệt tăng ca

- **Không xác nhận B hoàn tất 17:30** như một lịch sản xuất hợp lệ, vì 17:00 là cuối ca được phép.
- **Không ép B chạy 14:30–17:00** rồi ghi “hoàn tất 3 giờ”: đoạn này chỉ có **2,5 giờ**.
- Với ràng buộc B chạy **liên tục 3 giờ**, phải tìm **ca khả dụng tiếp theo đủ 3 giờ**, hoặc thay nguồn lực đủ điều kiện/được duyệt, hoặc thương lượng lại hạn giao.
- Dữ liệu thực hành **không nêu ca kế tiếp**, nên **không tự tạo giờ/ngày B kết thúc**. Người hoạch định phải lấy factory/resource calendar thực tế trước khi hứa ngày mới.

**Kết quả đánh giá:** khi thiếu 0,5 giờ và không overtime, trong ca 22/06 **không có lịch khả thi hoàn tất cả A và B**, bất kể kết quả infinite có thể vẫn hiển thị cả hai đúng hạn.

## 8. A đã cố định: không thể chèn lệnh gấp 60 phút vào 08:00–12:00

Trong nhánh riêng của bối cảnh, **A đã cố định (firmed/fixed)**; người điều độ nhận yêu cầu thêm lệnh khẩn cần **60 phút nguồn lực MX-01**.

```text
Cửa sổ 08:00–12:00: A chiếm trọn 4 giờ
Cửa sổ 12:00–13:00: maintenance, available 0 giờ
Cửa sổ 13:00–14:00: setup A → B chiếm 1 giờ
Cửa sổ 14:00–17:00: B chiếm trọn 3 giờ

Available spare capacity trong lịch chuẩn = 0 phút
Lệnh gấp cần = 60 phút

Không có slot 60 phút liên tục trong lịch đã cố định.
```

**Không hợp lệ:** chèn lệnh gấp 09:00–10:00 và đẩy A dừng một giờ rồi chạy lại, vì A **phải liên tục** và đã được firmed. Cũng không được tự xóa bảo trì hoặc rút setup xuống 0 để “giải phóng” máy.

**Lựa chọn hợp lệ để thảo luận với chủ quy trình** gồm: xin thêm công suất/tăng ca, sử dụng **resource thay thế đã được phê duyệt và đủ năng lực công nghệ**, hoặc thương lượng lại hạn/ưu tiên rồi chạy scheduling lại với thông báo ảnh hưởng. Bối cảnh không cung cấp calendar/resource thay thế hay giờ overtime cho lệnh gấp, nên **không kết luận trước giờ hoàn tất**.

## 9. Bảo trì EQ-01 và tính đúng lúc của dữ liệu nguồn lực

Bối cảnh thực hành có thêm một luồng **PM/EAM** để chứng minh lịch máy có thể thay đổi theo dữ liệu đến muộn:

| Sự kiện liên quan EQ-01 tại FL-01 | Mốc thời gian | Giá trị hoặc nghĩa |
| --- | --- | --- |
| Mốc bảo dưỡng | Khi đồng hồ đạt **2.000 giờ** | Điều kiện kích hoạt kiểm tra |
| Lần đo trước | Trước phép đo mới | **1.995 giờ** |
| Đo thực tế đạt 2.001 giờ | **21/06/2026 lúc 16:00** | Đồng hồ **2.001**, vượt mốc |
| Ghi bù số đo vào hệ thống | **22/06/2026 lúc 08:00** | Dữ liệu đến ERP sau thời điểm đo |
| Kiểm tra cuối ngày 21/06 | Sau khi đo nhưng **trước khi nhập bù** | Hệ thống vẫn thấy **1.995**, chưa phát hiện vượt mốc |
| Kiểm tra ngày 22/06 | **08:15** | Thấy đã đến hạn theo bản ghi **2.001** |
| Cửa sổ bảo trì đã duyệt | **22/06/2026, 12:00–13:00** | Khoảng MX-01 unavailable trong bài lập lịch |

**Phân biệt bốn loại thời gian:**

1. **Measurement time**: 16:00 ngày 21/06 là lúc đồng hồ thực tế hiển thị 2.001.
2. **System entry time**: 08:00 ngày 22/06 là lúc thông tin được nhập bù.
3. **Evaluation/check time**: cuối ngày 21/06 chưa biết thông tin mới; **08:15 ngày 22/06** đã biết vượt mốc.
4. **Maintenance execution window**: **12:00–13:00 ngày 22/06** là khung không khả dụng đã phê duyệt trên lịch.

Vì EQ-01 và MX-01 có **hai mã định danh khác nhau**, khi đưa bảo trì vào SAP PP/DS phải xác minh **equipment EQ-01/functional location FL-01 và work center/resource MX-01 có mapping hoặc quyết định điều độ hợp lệ**. Bài thực hành **không tự khẳng định hệ thống luôn tự đồng bộ lệnh PM với PP/DS downtime**; lịch MX-01 đã có khung dừng 12–13 theo dữ kiện, nhưng việc **tạo capacity unavailability tương ứng** còn tùy tích hợp PM–PP/DS và quy trình tổ chức.

### 9.1. Điều chỉnh lịch khi meter reading đến muộn

- Nếu planner đã lấy lịch trước **08:00 ngày 22/06** và chưa ghi nhận cửa sổ downtime vào resource calendar, có thể xuất hiện lịch **thiếu PM constraint**.
- Sau khi có dữ liệu/approval, phải **đặt hoặc xác nhận maintenance downtime [12:00,13:00)** trước khi coi lịch finite là khả thi.
- Nếu một order đã được firmed chồng vào 12–13, không xóa meter reading hoặc PM order để giữ lịch cũ; cần xử lý **capacity conflict**, re-schedule phần chưa cố định và thông báo business owner.
- Việc **bảo trì có thông báo BT-22/lệnh PM-22** không đồng nghĩa tự động có FI/CO production posting. Chi phí PM là luồng nghiệp vụ **riêng**, không được cộng vào thời lượng A/B hoặc chi phí lệnh sản xuất trong bài lập lịch.

## 10. Cấu hình PP/DS cần kiểm chứng trước khi thử finite/infinite

Không có một nút “hữu hạn” áp cho mọi trường hợp. Cần kiểm tra chuỗi dữ liệu và rules từ sản phẩm/lệnh đến resource.

| Đối tượng SAP | Thông tin cần kiểm tra | Hậu quả nếu sai |
| --- | --- | --- |
| **Resource MX-01** | Resource master, kiểu nguồn lực một máy, capacity và khả năng chạy song song | Resource có capacity lớn hơn 1 làm hai hoạt động có thể cùng chạy |
| **Shift/factory calendar/time stream** | Ca 22/06 08–17, break/downtime 12–13, timezone, holiday/exception | Scheduler có thể đặt hoạt động vào giờ đóng máy |
| **Finite-scheduling relevance** | Resource/activity được cấu hình và chiến lược scheduling có xét finite capacity | Vẫn overlap dù người dùng nghĩ đã finite |
| **Production Data Structure (PDS)** | Operation/activity, durations, resource requirements, relationships, production version | A/B không phát sinh capacity requirements hoặc thời lượng sai |
| **Setup group/key/matrix** | Chuyển sản phẩm A→B cần **1 giờ liên tục** trong trường hợp này | Scheduler không dành setup hoặc tính thiếu tải |
| **Activity continuity/splitting** | Quy tắc không được split công đoạn A, B và setup | A có thể bị kéo xuyên break 12–13 một cách không hợp lệ |
| **Scheduling direction/strategy** | Forward/backward, priority/due-date, handling of conflict và alerts | B được đặt trước A, làm A trễ 5 giờ |
| **Firming/fixed activities** | A đã cố định trong nhánh lệnh gấp; xác định mức khóa | Optimizer có thể dời A trái yêu cầu |
| **Maintenance integration** | Unavailability được phản ánh vào calendar hoặc downtime object, có owner | PM tồn tại nhưng PP/DS vẫn dùng 12–13 |
| **Order/operation dates** | Basic dates, setup/processing durations, ready date, due date | So deadline theo trường không đúng ý nghĩa |
| **Availability of alternate resource** | Có hay không, machine qualification, routing/PDS hợp lệ | Gợi ý chuyển máy không thực thi được |
| **Horizon and plan version** | Planning horizon, detailed scheduling horizon, version/scenario | Lịch QA khác PROD hoặc bị heuristic thay đổi ngoài ý muốn |

**Trong S/4HANA embedded PP/DS**, material/product cần thuộc phạm vi advanced planning và được cung cấp dữ liệu PDS/resource đúng. Với **SAP APO PP/DS**, có thêm yêu cầu đồng bộ dữ liệu theo kiến trúc triển khai. Đừng dùng tên giao dịch của phiên bản này để khẳng định mọi phiên bản đều có đúng nút đó.

### 10.1. Setup 1 giờ có thể biểu diễn bằng nhiều cách

Đối với bài NM-06, chỉ yêu cầu **một lần chuyển sản phẩm A→B, thời lượng liên tục 1 giờ**. Trong hệ thực có thể mô hình hóa qua:

- Một **setup activity** chiếm resource và thời gian.
- **Sequence-dependent setup** từ setup group của A sang setup group của B, lấy thời lượng qua setup matrix.
- Thiết kế routing/PDS có setup duration gắn trước operation B, có điều kiện sequence.

Cần chắc chắn cấu hình **chỉ tính một lần**, không cộng vừa setup matrix **1 giờ** vừa setup activity độc lập **1 giờ** nếu hai đối tượng diễn tả cùng công việc. Với mô hình nào, expected vẫn là **A4 + setup1 + B3 = 8 giờ trên MX-01**, chưa kể maintenance nằm ngoài capacity.

## 11. Quy trình chạy lab có thể tái tạo trên QA

### 11.1. W0 — Chụp baseline và khóa phạm vi

1. Xác nhận **NM01**, resource **MX-01**, ngày **22/06/2026**, múi giờ Việt Nam, ca **08:00–17:00** và break **12:00–13:00**.
2. Mở lịch/resource view hoặc bản xuất tương đương; chụp **calendar, available capacity, downtime, resource master, setup logic và time stream**.
3. Xác định A/B có **4 giờ/3 giờ chạy liên tục**, cả hai ready từ đầu ca, due **12:00/17:00**, và setup transition **1 giờ**.
4. Xác định có hay không **activity/order firming**, maintenance records và scheduling horizon; với ca gốc không đặt thêm lệnh thứ ba.
5. Lưu **baseline ID/version**, người chạy, timestamp, hệ/client và strategy parameter. Không chỉnh lịch hoặc PDS production cho khớp bài.

### 11.2. W1 — Chạy đối chứng vô hạn

1. Trên bản sao/version test được phép, áp phương pháp sắp theo **ready/due dates mà không cưỡng chế resource capacity**.
2. Đọc start/finish A/B, **resource load graph** và khoảng có hai tải cùng MX-01.
3. Nếu kết quả giống minh họa **A08–12, B08–11**, đánh dấu overlap **08–11**, excess load **3 giờ-máy**, setup chưa có slot; kết luận **not executable**.
4. Nếu ứng dụng ra times khác, **không sửa kết quả để giống mẫu**: ghi lại resource constraints/strategy và phân tích xem có **overlap/capacity violation** hay không. Chỉ so khi giả định thực sự giống.
5. Lưu screenshot/báo cáo có **resource name, date, time scale và strategy**; screenshot chỉ có tên lệnh xanh là chưa đủ.

### 11.3. W2 — Chạy hữu hạn

1. Khôi phục **baseline**, bật chiến lược **finite scheduling** cho resource/activities đang xét theo môi trường.
2. Bảo đảm máy **capacity=1**, có unavailable window **12–13**, processing durations đúng và **setup1 giờ liên tục**.
3. Sắp **A trước B** do due A sớm hơn; dùng planning board, heuristic hoặc scheduling tool phù hợp.
4. Đọc các activity segments và xác minh đúng **A08–12 / PM12–13 / setup13–14 / B14–17**.
5. So **resource load** không vượt capacity, **0 giờ overlap**, **0 giờ due lateness** trong ca chuẩn.
6. Lưu schedule version/report, trước–sau, alerts và reviewer confirmation.

### 11.4. W3 — Phân nhánh kiểm thử riêng, không cộng dồn

- **Nhánh đảo thứ tự:** phục hồi baseline gốc, ưu tiên B trước; mô phỏng **B08–11, setup11–12, PM12–13, A13–17**, ghi A late **5 giờ**.
- **Nhánh downtime thêm:** phục hồi lịch A→B chuẩn, thêm downtime **13–13:30**; nếu OT được duyệt tới **17:30**, expected B **14:30–17:30**. Nếu không OT, lịch **không đủ năng lực** trong ca và phải tìm ca sau, không bịa giờ mới.
- **Nhánh lệnh gấp:** phục hồi baseline, **firm A08–12**, thử chèn một lệnh 60 phút vào 08–12; expected **từ chối chèn vào A**, phân tích phương án công suất/hạn.
- **Nhánh meter đến muộn:** ghi nhận đúng mốc EQ-01 **1.995→2.001**, measured **21/06 16:00**, entered **22/06 08:00**, evaluated **08:15**, bảo trì duyệt 12–13; kiểm tra resource unavailability có được phản ánh vào scheduling run.

**Không cộng** downtime 30 phút với ca đảo thứ tự nếu đang kiểm chứng các expected riêng; không cộng lệnh gấp vào ca A→B chuẩn rồi tuyên bố expected vẫn kết thúc 17:00.

## 12. Bảng đối chiếu 5 phương án bắt buộc

| Phương án | Lịch/tác động | A so với hạn 12:00 | B so với hạn 17:00 | Kết luận |
| --- | --- | --- | --- | --- |
| **Infinite minh họa** | A **08–12**, B **08–11**, overlap 3h; setup chưa hợp lệ | Trên giấy đúng hạn | Trên giấy đúng hạn | **Không khả thi về capacity** |
| **Finite A→B chuẩn** | A **08–12**, PM **12–13**, setup **13–14**, B **14–17** | Đúng hạn | Đúng hạn | **Khả thi** |
| **Finite B→A** | B **08–11**, setup **11–12**, PM **12–13**, A **13–17** | **Trễ 5 giờ** | Đúng hạn | Capacity khả thi, **due infeasible cho A** |
| **Finite + downtime 30 phút** | A **08–12**, PM **12–13**, downtime **13–13:30**, setup **13:30–14:30**, B **14:30–17:30** | Đúng hạn | **Trễ 30 phút** | Chỉ hoàn tất trong ngày nếu **OT được duyệt** |
| **A firmed + lệnh gấp 60 phút** | A giữ **08–12**; PM/setup/B chiếm phần còn lại | A không được dời | B không được xóa không duyệt | **Không còn slot 60 phút** |

Không lấy riêng cột “B đúng hạn” để kết luận phương án B→A hợp lệ cho toàn kế hoạch. Điều kiện thành công của NM-06 là **cả hai due dates đạt đồng thời** và **tất cả resource/setup/maintenance constraints** được tôn trọng.

## 13. Chỉ số nên tính và sự khác nhau giữa capacity, due-date và stability

| KPI | Cách tính/ngữ nghĩa | Kết quả ca chuẩn |
| --- | --- | --- |
| **Available hours** | Ca 9 giờ − PM 1 giờ | **8 giờ** |
| **Processing hours** | A4 + B3 | **7 giờ** |
| **Setup hours** | Chuyển A→B | **1 giờ** |
| **Occupied hours** | Processing + setup | **8 giờ** |
| **Available capacity slack** | 8 − 8 | **0 giờ** |
| **Overlap/overcapacity hours** | Thời gian nhu cầu vượt capacity | **0 giờ** finite, **3 giờ-máy** ở mô hình infinite minh họa |
| **A completion lateness** | max(0, finishA − 12:00) | **0** chuẩn; **5 giờ** nếu đảo thứ tự |
| **B completion lateness** | max(0, finishB − 17:00) | **0** chuẩn; **30 phút** với downtime mới và OT |
| **On-time orders** | Đếm lệnh không trễ hạn trong lịch capacity-feasible | **2/2** ở ca chuẩn |
| **Rescheduling impact** | Số hoạt động bị đổi start/finish, số lệnh bị trễ do sự cố | Phải ghi theo nhánh, không tự suy theo % |

“2/2 on-time” trong lịch infinite có thể chỉ là **ảo giác do chồng nguồn lực**. Nên tính KPI đúng hạn **trên lịch đã kiểm tra tính khả thi**, hoặc hiển thị trạng thái **capacity conflict** kèm KPI để không khiến planner phê duyệt lịch sai.

## 14. Các lỗi cấu hình khiến finite vẫn có overlap hoặc lịch không khả thi

| Triệu chứng | Giả thuyết chức năng/kỹ thuật | Cách kiểm tra |
| --- | --- | --- |
| A và B vẫn chạy chồng trên MX-01 | Resource capacity không finite, resource có capacity >1, hoạt động gắn hai resource khác nhau hoặc strategy ignore capacity | Resource master, operation-resource assignment, strategy parameters, load view |
| Công đoạn chạy qua 12–13 | PM downtime chưa thành unavailability trong resource calendar hoặc activity bị split ngoài giả định | Time stream, calendar exceptions, activity segments, PM link |
| Setup không xuất hiện | Thiếu setup group/matrix, PDS không có setup, sequence không xác định | PDS, setup keys, activity/setup durations |
| Setup xuất hiện 2 giờ | Cộng setup activity 1h và setup matrix 1h hai lần | So design/config với activity graph |
| B đặt trước A và A trễ | Priority/dispatch strategy không xét due A, hoặc A chưa được firmed | Strategy/sequence, order priority và due dates |
| A chạy 08–10 + 13–15 | Activity cho phép split hoặc calendar xử lý khác yêu cầu | Processing-time continuity rule, activity graph |
| Máy có lịch đúng nhưng SAP cho B chạy sau 17 | Overtime/shift extension vô tình được bật | Resource calendar, overtime approvals, capacity exceptions |
| B không chạy dù giờ còn trống | Thiếu dữ liệu PDS/resource, status/order release, scheduling horizon hoặc setup/availability constraint ẩn | Alerts, master data, planning horizon, order status |
| EQ-01 vượt ngưỡng nhưng PP/DS không đóng 12–13 | PM schedule không được chuyển/đăng ký vào MX-01; mapping EQ/resource chưa được xác nhận | PM measurement point, notification/order, capacity calendar |
| Kế hoạch khác nhau giữa hai lần chạy | Firming, planning version, heuristics, order priorities hoặc dữ liệu bảo trì thay đổi | Version/snapshot, input differences, change logs |
| Một operation hiển thị đúng giờ nhưng giao hàng vẫn trễ | Thiếu thời gian vận chuyển, transfer, QA, GI hoặc quan hệ dependent operations | End-to-end production/logistics flow, milestones/pegging |

**Chỉ gọi lỗi phần mềm sau khi** dữ liệu đầu vào, cấu hình và strategy được xác minh. Ví dụ finite vẫn overlap có thể do resource được định nghĩa **multi-capacity** có chủ đích cho dây chuyền nhiều máy; nếu vậy **giả định “MX-01 không chạy song song” đang bị model sai** và cần sửa thiết kế/cấu hình theo phê duyệt, không vội đổ lỗi PP/DS.

## 15. Phối hợp PP/DS với PP, PM và logistics trong điều độ

### 15.1. PP/DS không thay chứng từ thực thi

Một lịch trên PP/DS là **kế hoạch**. Lịch A08–12, B14–17 **không tự tạo goods issue, confirmation, goods receipt, FI inventory hay giá thành**. Khi thực thi, các giao dịch trong PP/MM/CO tạo chứng từ theo luồng, còn PP/DS dùng dữ liệu xác nhận/năng lực để điều độ lại. Vì vậy:

- Với A hoặc B đã **confirmed**, thay đổi lịch phải xét actual execution và firming, không chỉ kéo thanh trên planning board.
- Nếu **component material chưa sẵn**, capacity-feasible về máy **chưa chắc material-feasible**; kiểm tra pegging, material availability hoặc ATP theo thiết kế.
- Nếu quality inspection/rework hoặc MES confirmations đến trễ, **reported operation status** và actual start/finish có thể thay đổi; phải dùng actuals đúng nguồn và thời gian.
- Nếu bảo trì chiếm máy, **PM/EAM capacity downtime** cần được phản ánh vào PP/DS resource theo cách được doanh nghiệp duyệt.

### 15.2. Bảo trì và chi phí không được trộn nhánh

Tình huống NM-06 còn mô tả **BT-22, PM-22** và chi phí quyết toán bảo trì. Bài lập lịch chỉ cần **khung 12:00–13:00 unavailable và tính đúng lúc của meter reading**. **Không cộng chi phí PM-22** vào thời lượng setup, tải của A/B, hoặc giá thành các lệnh sản xuất trong các nhánh khác. Chi phí bảo trì thuộc chứng từ CO/FI của luồng PM riêng và được đối chiếu theo tiêu chí của nhánh PM.

### 15.3. Mẫu liên kết lịch với các sự kiện thực thi

```text
Schedule case ID: NM-06 / nha-may / PPDS-MX01-20260622
Resource: MX-01
Calendar: 22/06/2026, Asia/Ho_Chi_Minh
Planned A: 08:00–12:00, no split
Planned PM unavailability: 12:00–13:00
Planned setup A→B: 13:00–14:00, no split
Planned B: 14:00–17:00, no split

PM reference: EQ-01 / FL-01 / BT-22 / PM-22
Meter actual: 21/06/2026 16:00, 2.001h
Meter entered: 22/06/2026 08:00
Evaluation: 22/06/2026 08:15
Evidence of calendar linkage: <ID từ hệ thống thực tế>

Production order IDs/activity IDs: <lấy thực tế khi chạy QA>
Actual start/finish: <chỉ điền khi thực thi>
Confirmation/material docs/FI references: <nếu có phát sinh, ghi riêng>
```

Ở phần thực hành, **không tự đặt số production order hoặc SAP document ID** cho A/B vì bối cảnh gốc không cung cấp. Các trường trống dùng để người học điền theo chứng từ được cấp khi chạy môi trường QA.

## 16. Ma trận kiểm thử SIT/UAT theo bối cảnh nha-may

Các ca dưới đây có thể dùng làm mẫu yêu cầu kiểm thử. **Mỗi ca phải khởi tạo lại baseline riêng** trừ khi mô tả rõ phụ thuộc, vì thay đổi strategy/downtime/firming ở một ca có thể làm sai expected của ca khác.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **TC01** | Đọc ca MX-01 ngày 22/06 | 08–17 = 9h theo đồng hồ, PM12–13, available 8h |
| **TC02** | A/B cùng sẵn sàng từ 08 | A cần 4h liên tục due12, B3h liên tục due17 |
| **TC03** | Mô phỏng infinite cùng start08 | A08–12/B08–11 minh họa overlap 3h, capacity infeasible |
| **TC04** | Infinite hiển thị hai lệnh đúng hạn | Không đánh dấu schedule executable khi load >1 |
| **TC05** | Chạy finite có capacity1 | Không overlap A/B/setup ở cùng resource |
| **TC06** | Finite chuẩn ưu tiên A trước | A08–12, không trễ hạn |
| **TC07** | Bảo trì 12–13 trong finite | Không có processing/setup chồng PM |
| **TC08** | Setup A→B một giờ liên tục | Setup13–14, không cắt ngắn hoặc nhân đôi |
| **TC09** | B finite sau setup | B14–17, đúng hạn 17:00 |
| **TC10** | Tính tổng công suất | Processing7 + setup1 = 8h, slack0 |
| **TC11** | Mô hình thiết lập capacity MX-01 thành 2 không đúng design | Detect mismatch với business rule no-parallel; không duyệt overlap |
| **TC12** | Tắt/thiếu PM downtime trên resource | Phát hiện calendar/config gap trước sign-off finite |
| **TC13** | Dùng strategy đảo B→A | B08–11, setup11–12, PM12–13, A13–17 |
| **TC14** | Xác nhận due khi đảo | A trễ **5h**, B không trễ |
| **TC15** | Thử split A qua PM | Bị loại theo ràng buộc A liên tục |
| **TC16** | Dừng thêm 30 phút 13–13:30 | Available 7,5h trong ca, thiếu 0,5h |
| **TC17** | Được duyệt OT 30 phút | Setup13:30–14:30, B14:30–17:30 |
| **TC18** | Không được duyệt OT | Không đặt B 3h liên tục kết thúc trong ca; yêu cầu ca sau/đổi hạn |
| **TC19** | A firmed 08–12, thêm lệnh gấp 60 phút vào khung đó | Không chèn hoặc chia A; có shortage/escalation |
| **TC20** | Đặt lệnh gấp trong PM12–13 | Không sử dụng thời gian maintenance làm productive slot |
| **TC21** | Đặt lệnh gấp vào setup13–14 hoặc B14–17 | Không overlap; giữ schedule constraints |
| **TC22** | Bỏ setup matrix dù business rule còn 1h | Cảnh báo missing setup; không chấp nhận lịch “còn 1h trống” giả |
| **TC23** | Setup bị cộng hai lần ở PDS + matrix | Phát hiện 2h sai và điều chỉnh design có phê duyệt |
| **TC24** | EQ-01 đo 2.001h lúc 21/06 16:00 nhưng nhập bù hôm sau | Lưu phân biệt actual measurement vs system entry |
| **TC25** | Kiểm tra cuối ngày 21/06 khi hệ còn 1.995h | Chưa hiển thị vượt mốc trong lần kiểm tra đó |
| **TC26** | Kiểm tra 22/06 08:15 sau nhập bù 08:00 | Đã nhận diện tới hạn 2.000h, dùng khung PM 12–13 được duyệt |
| **TC27** | EQ-01/FL-01 không liên kết resource MX-01 | Không tự coi downtime đã áp dụng; kiểm chứng mapping/operational handoff |
| **TC28** | Planning board hiển thị lệnh đủ hạn nhưng cùng resource | Kiểm tra load/overlap và setup trước approve |
| **TC29** | Một operation đã firmed, chạy optimizer | Không di chuyển trái quyền/điều kiện firming |
| **TC30** | Resource calendar dùng múi giờ hoặc ngày khác | Phát hiện lệch ngày/giờ, không phê duyệt sai cửa sổ |
| **TC31** | Scheduling direction backward không cho lịch đáp ứng A/B | Giải thích constraint/priority, thử rule phù hợp có evidence |
| **TC32** | Resource thiếu PDS/capacity requirements | Không xác nhận finite “đã đúng”; sửa data/model và retest |
| **TC33** | Không có ca khả dụng tiếp theo khi B trễ | Không đoán giờ finish mới; yêu cầu lịch thực tế |
| **TC34** | Lệnh gấp có resource thay thế đề xuất nhưng không có PDS/qualification | Không tự chuyển; cần validation/approval |
| **TC35** | Planner nhấn schedule lại sau cập nhật PM, A/B đổi giờ | Lưu before/after, impacted dates và stakeholder approval |
| **TC36** | Lịch đã duyệt nhưng actual MES/PP confirm đến trễ | Phân biệt planned và actual, không ghi sai FI/CO chỉ để khớp lịch |
| **TC37** | Một ca đẩy lịch mà chưa kiểm tra vật tư | Không coi capacity-feasible là material-feasible |
| **TC38** | Cửa sổ PM đúng nhưng chi phí PM-22 được cộng vào A/B | Phát hiện double/misallocation; chi phí bảo trì thuộc nhánh độc lập |
| **TC39** | Cần giải trình với sales/customer về B sau downtime | Thông báo B17:30 chỉ khi OT duyệt; không OT thì báo chưa xác định lịch mới |
| **TC40** | Kết thúc UAT lịch chuẩn | Có schedule, resource calendar, due dates, Gantt và 0 overlap/0 lateness |

**Các expected này phải gắn với trạng thái cấu hình được duyệt.** Đặc biệt TC03 là **mô phỏng infinite với start times giả định rõ**, không phải yêu cầu mọi heuristic vô hạn trả về y hệt lịch trùng giờ. TC33 không được điền một giờ/ca tiếp theo vì dữ kiện tình huống không có thông tin ấy.

## 17. Bằng chứng và biên bản đối chiếu PP/DS

### 17.1. Mẫu working paper

```text
CASE_ID: NM-06
PRACTICE_CONTEXT_ID: nha-may
TEST_ID: PPDS-FINITE-INFINITE-MX01-005

Plant/site: NM01
Resource: MX-01
Date: 22/06/2026
Time zone: Asia/Ho_Chi_Minh
Shift: 08:00–17:00
Unavailable PM: 12:00–13:00
Resource parallel capacity: 1
Contiguous operations: true
Setup A→B: 1 hour, continuous

Order/activity A: duration 4h, ready08, due12
Order/activity B: duration 3h, ready08, due17

INFINITE DEMONSTRATION
A: 08–12
B: 08–11
Overlap: 3h
Assessment: not executable on MX-01

FINITE APPROVED BASELINE
A: 08–12
PM: 12–13
Setup: 13–14
B: 14–17
Occupied available hours: 8/8
Finish lateness A/B: 0/0

VARIANT_1 (B first):
B08–11/setup11–12/PM12–13/A13–17
A late: 5h

VARIANT_2 (extra 30m downtime, overtime approved):
PM12–13 + new downtime13–13:30
Setup13:30–14:30
B14:30–17:30
B late: 30m; OT needed: 30m

VARIANT_3 (A fixed, urgent 60m):
No free continuous 60m slot in approved base schedule
Decision: capacity addition / alternative qualified resource /
          business-approved due-date renegotiation

EVIDENCE
Resource/calendar screenshot and selection: <actual link>
PDS/activity and setup strategy: <actual reference>
Planning board strategy/run ID: <actual reference>
PM downtime and EQ-01 linkage: <actual reference>
Reviewer/approval/time: <actual values>
```

### 17.2. Người soát xét cần thấy

- Resource/time zone/date và **capacity=1**, maintenance được phản ánh đúng.
- Bản đối chứng infinite và **chứng cứ overload**, không chỉ danh sách hai due dates.
- Bản finite có **thanh A/B/setup liên tục**, maintenance unavailability và capacity graph.
- Bảng tính **8h available / 8h occupied**, không cộng sai setup hoặc PM.
- Test **đảo B→A** và **downtime thêm 30 phút** có chứng cứ thời gian, điều kiện OT.
- Bằng chứng **firming A** và chặn lệnh khẩn trong slot 08–12.
- Nếu đưa EQ-01 vào scheduling, có **mapping/hand-off PM→resource** và mốc đo/nhập/kiểm tra phù hợp.
- Reviewer và business owner xác nhận **khả thi công suất và khả thi hạn giao** theo từng biến thể; tài liệu chưa có next-shift calendar không được trình bày như lịch đã xác nhận.

## 18. Bài luyện ngắn và đáp án tự đối chiếu

Các câu dưới đây đều sử dụng **bối cảnh NM-06**; mỗi câu phân tích **một nhánh độc lập** và không cộng số liệu với nhánh khác.

### 18.1. Đề bài

1. Ca 22/06 của MX-01 kéo dài bao nhiêu giờ theo đồng hồ, có bao nhiêu giờ khả dụng, và A+B+setup có chiếm hết không?
2. Trong lịch infinite minh họa A08–12/B08–11, thời gian **hai lệnh cùng đòi máy** là bao nhiêu? Có thể kết luận cả hai cùng đạt hạn không?
3. Với lịch finite chuẩn, hãy xác định start–finish của **A**, **setup**, **B**, và thời điểm bảo trì.
4. Nếu xếp **B trước A**, A kết thúc sớm nhất lúc nào trong mô hình đã cho? A trễ bao lâu?
5. Nếu dừng thêm **30 phút ngay sau 13:00**, B có thể hoàn tất trong ca thường không? Khi duyệt tăng ca, B kết thúc sớm nhất lúc nào?
6. Nếu A đã firmed 08–12, có thể đặt lệnh gấp **60 phút** vào cùng khoảng này không?
7. Khi đồng hồ EQ-01 thực đo **2.001 giờ ngày 21/06 lúc16:00** nhưng tới **08:00 ngày22/06** mới nhập bù, vì sao lượt kiểm tra cuối 21/06 và lượt 08:15 ngày22/06 cho trạng thái khác nhau?

### 18.2. Đáp án tóm tắt

| Câu | Đáp án có thể kiểm chứng |
| --- | --- |
| **1** | Ca danh nghĩa **9h**, PM **1h**, khả dụng **8h**; A4 + B3 + setup1 = **8h**, slack **0** |
| **2** | A và B overlap **08–11 = 3h**, **không thể thực thi** với capacity1 dù trên giấy A/B đúng hạn |
| **3** | **A08–12, PM12–13, setup13–14, B14–17**, không overlap, cả hai đúng hạn |
| **4** | B08–11/setup11–12/PM12–13/A13–17; A finish **17:00**, trễ **5h** |
| **5** | Ca thường chỉ còn **7,5h** capacity so tải **8h**; nếu OT được duyệt, B **14:30–17:30**; không OT phải tìm ca khác |
| **6** | **Không**, A chiếm trọn slot 08–12 và không được split/dời trái ràng buộc |
| **7** | Hệ trước lúc nhập bù vẫn thấy **1.995h**, sau nhập **2.001h** đã tới hạn; thời điểm đo khác thời điểm ghi nhận/đánh giá |

**Thang tự kiểm tra:** người học phải nêu cả **tính khả thi capacity** và **deadline**, không chỉ liệt kê giờ. Câu 5 không được hứa ngày/giờ ở ca tiếp theo khi chưa có calendar; câu 7 không được đổi actual measurement thành 22/06 chỉ vì nhập dữ liệu lúc đó.

## 19. Tiêu chí nghiệm thu nghiệp vụ của lịch hữu hạn

Bài học đạt yêu cầu khi nhóm Functional và người duyệt kế hoạch chứng minh được:

1. Tồn tại bản lịch finite **đúng dữ kiện NM-06**: MX-01, 22/06/2026, 08–17, PM12–13, A4h/B3h/setup1h **liên tục và không chạy song song**.
2. **A08–12, setup13–14, B14–17**, cả A và B không trễ so với hạn 12/17; bảo trì không bị lấn.
3. **8 giờ available** và **8 giờ occupied** tính đúng; load graph không vượt **capacity1** trong lịch duyệt.
4. Lịch infinite minh họa có overlap được xác định là **capacity-infeasible**, dù trên giấy A/B kịp hạn.
5. Đảo thứ tự được chứng minh **A trễ 5 giờ**, không đổi dữ kiện A/B để che trễ.
6. Khi dừng thêm 30 phút, lịch **B kết thúc 17:30 chỉ khi OT được duyệt**; nếu không, có cảnh báo và phương án lấy ca sau hoặc thương lượng hạn, **không bịa ngày mới**.
7. Khi A cố định, lệnh gấp 60 phút không thể chen vào 08–12; mọi phương án khác cần **chấp thuận thay đổi công suất/hạn và dữ liệu nguồn lực**.
8. Các mốc **EQ-01/FL-01** và cửa sổ bảo trì **12–13** được truy vết, không nhập nhằng giờ đo 21/06, giờ nhập bù và giờ đánh giá 22/06.
9. Hồ sơ lưu rõ **baseline, strategy, resource/PDS, calendar, setup logic, planning board, timestamps, người thực hiện, owner và sign-off**.
10. Không tạo hoặc trộn chứng từ chi phí, vật tư, FI/CO của những nhánh khác vào bài lập lịch; sau khi scheduling cần xác nhận quá trình **thực thi PP/MM/CO** riêng nếu được yêu cầu.

**Kết luận:** **Lịch vô hạn** giúp thấy yêu cầu và điểm tranh chấp công suất; **lịch hữu hạn** chỉ có giá trị khi thực sự tôn trọng **resource capacity, ca làm việc, bảo trì, setup liên tục và thứ tự ưu tiên**. Trong NM-06, thứ tự **A → B** là điều kiện then chốt để hai hạn giao cùng đạt. Bản lịch đã duyệt phải kèm chứng cứ rằng **không có overload**, và khi năng lực giảm thì **hạn giao, overtime hoặc thứ tự công việc** phải được thương lượng minh bạch, không được làm sai dữ liệu nguồn lực để có một lịch đẹp trên màn hình.
