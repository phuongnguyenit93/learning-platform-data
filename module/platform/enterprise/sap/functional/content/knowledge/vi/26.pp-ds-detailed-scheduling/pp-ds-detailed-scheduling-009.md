# Đánh giá cảnh báo trễ sau khi một máy dừng bảo trì ngoài kế hoạch

> **Chương:** Lập lịch chi tiết SAP PP/DS  
> **Học phần:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Tình huống thực hành:** **nha-may**, ca **NM-06 – Lệnh sản xuất, chất lượng và chi phí nhà máy**; chỉ dùng nhánh **lập lịch hữu hạn và bảo trì**, với các dữ kiện về MX-01, EQ-01, FL-01, BT-22, PM-22, CC-01.  
> **Dữ liệu:** Nhà máy **NM01**, tháng **06/2026**, múi giờ Việt Nam **UTC+07:00**. Mọi mã là định danh giả lập cho bài tập. Giữ các nhánh nhà máy khác độc lập, không cộng số lượng hay chi phí từ các lệnh sản xuất, mẻ phối trộn và lệnh bán khác vào bài này.

## 1. Mục tiêu và kết quả đầu ra

Sau bài học, người học có thể:

1. Phân biệt **lịch năng lực đã duyệt**, **thời gian máy thật không khả dụng**, **thời điểm sự cố được ghi nhận**, và **thời điểm cảnh báo PP/DS được tính lại**.
2. Tính được **công suất hữu hạn**, vị trí công đoạn, thời gian đổi sản phẩm, **dự báo hoàn tất**, **độ trễ so hạn**, mức thiếu công suất và ảnh hưởng tới ngày giao.
3. Biết khi nào PP/DS có thể hiện **resource overload**, **date/time alert**, **relationship alert** hoặc **scheduling conflict**; không đồng nhất một điều kiện trễ do người học tính được với một alert chắc chắn đã hiển thị.
4. So sánh hai phương án **tăng ca được phê duyệt** và **dời sang ca khả dụng tiếp theo**, không tự kéo lịch qua giờ làm hay ngắt công đoạn liên tục.
5. Xác minh liên kết **SAP EAM/PM → resource downtime/availability → PP/DS scheduling → production execution → thông báo lịch giao** theo đúng khả năng tích hợp đang triển khai.
6. Tạo bằng chứng UAT gồm lịch trước/sau, alert profile, log lập lịch, nguyên nhân, phê duyệt, tác động MM–PP–SD và kiểm soát kế toán PM/CO nếu có.

**Kết luận cần đạt cho bài tập:** lịch cơ sở hoàn tất B đúng **17:00 ngày 22/06/2026**; khi thêm dừng máy **13:00–13:30**, thời điểm B hoàn thành **sớm nhất 17:30** nếu có **30 phút tăng ca được duyệt**. B khi đó **trễ 30 phút so hạn 17:00** dù lịch công suất có thể thực thi. Nếu **không** được duyệt tăng ca, phải **chuyển B sang ca khả dụng tiếp theo**, kiểm tra lại setup và báo lịch giao; đề bài **không cung cấp lịch ca kế tiếp**, nên không thể tự kết luận ngày/giờ hoàn tất chính xác.

## 2. Đọc đúng bài toán hữu hạn từ PRACTICE_CONTEXT nha-may

### 2.1. Dữ kiện gốc phải giữ nguyên

| Thuộc tính | Giá trị từ ca NM-06 | Ý nghĩa khi kiểm PP/DS |
|---|---|---|
| Ngày phân tích | **22/06/2026** | Tất cả giờ trong bảng thuộc ngày này nếu không ghi khác |
| Nhà máy | **NM01** | Phạm vi lập lịch và đối chiếu |
| Máy / nguồn lực | **MX-01** | Nguồn lực hữu hạn, không xử lý song song |
| Khung ca | **08:00–17:00** | 9 giờ đồng hồ, không phải 9 giờ công suất liên tục |
| Dừng bảo trì dự kiến | **12:00–13:00** | 1 giờ không khả dụng đã nằm trong lịch cơ sở |
| Lệnh **A** | Cần **4 giờ** liên tục, hạn **12:00** | Đã được cố định theo nhánh lập lịch |
| Lệnh **B** | Cần **3 giờ** liên tục, hạn **17:00** | Bị ảnh hưởng bởi dừng máy phát sinh |
| Đổi sản phẩm | **1 giờ liên tục** giữa A và B | Chiếm công suất MX-01 |
| Tính chất công việc | Máy không chạy song song; mỗi công đoạn chạy liên tục | Không chồng việc hoặc chia B qua giờ đóng ca |
| Trạng thái đầu ca | Máy sẵn sàng cho cả hai lệnh lúc đầu | Không tự thêm chờ vật tư/setup đầu ca |
| Lịch cơ sở được chốt | A **08:00–12:00**; đổi sản phẩm **13:00–14:00**; B **14:00–17:00** | Đạt cả hai hạn |
| Sự cố giả định | Dừng máy **thêm 30 phút ngay sau 13:00** | Cửa sổ mất công suất thêm: **13:00–13:30** |
| Phương án có tăng ca | Chỉ khi được duyệt | B hoàn tất sớm nhất **17:30** |
| Phương án không tăng ca | Không vượt cuối ca 17:00 | Dời B sang **ca khả dụng tiếp theo** |
| Ràng buộc bổ sung | A đã cố định, không chèn lệnh gấp 60 phút vào **08:00–12:00** | Không tự thay lịch A hoặc thêm capacity vô căn cứ |

**Không tự thêm** số lượng của A/B, vật tư tiêu hao, năng suất, ngày giao sản phẩm tại kho, thời gian vận chuyển, năng lực máy dự phòng, ngày/giờ ca tiếp theo hoặc một lệnh gấp thực tế. Nếu bài học đề xuất kiểm soát một trong các dữ liệu đó thì phải nêu là **cần xác minh thêm**, không gán thành dữ kiện đã có.

### 2.2. Bối cảnh bảo trì của cùng nhánh

Thông tin gốc liên quan: thiết bị **EQ-01** tại **FL-01** có mốc bảo dưỡng **2.000 giờ**; lần đo trước **1.995 giờ**. Số đo **2.001** thực hiện **16:00 ngày 21/06** được nhập bù vào hệ thống lúc **08:00 ngày 22/06**. Lượt kiểm tra cuối **21/06** chỉ thấy 1.995; đến lượt **08:15 ngày 22/06** hệ thống thấy đã đến hạn. Thông báo **BT-22** và lệnh bảo trì **PM-22** được dùng để bố trí công việc vào **12:00–13:00 ngày 22/06**, khoảng dừng đã được duyệt.

**Tách rõ hai sự kiện thời gian:** 

- **Dừng 12:00–13:00** là **planned downtime** đã có trong lịch cơ sở, gắn với kế hoạch bảo trì được duyệt.
- **Dừng thêm 13:00–13:30** là **unexpected/extra downtime** trong nhánh giả định riêng để đánh giá lại cảnh báo trễ. Không suy ra rằng đo được 2.001 giờ **tự gây thêm** 30 phút dừng máy, và không cộng thêm một lần nữa khoảng bảo trì 12:00–13:00 khi tính thiếu năng lực.

Các số đo và ngày nhập bù cũng chứng minh một vấn đề cần kiểm thử: **event time khác posting time**. Cần lưu **giờ thực đo 16:00 21/06**, **giờ nhập 08:00 22/06** và **giờ lần kiểm tra 08:15 22/06**; nếu chỉ dùng giờ nhập, báo cáo lịch bảo trì có thể diễn giải sai thời điểm thiết bị đã đến hạn.

## 3. Nền tảng SAP PP/DS liên quan đến cảnh báo trễ

### 3.1. Sắp xếp chi tiết là một bài toán ràng buộc

Trong SAP S/4HANA **Production Planning and Detailed Scheduling (PP/DS)**, detailed scheduling dùng các thuộc tính nguồn lực và lịch khả dụng để **dispatch/reschedule/deallocate operations**. Bài học giả định MX-01 là **finite resource**: một đơn vị công suất chỉ dành cho một hoạt động tại một thời điểm, không có chạy song song.

| Khái niệm | Cách hiểu | Kiểm tra ở ca MX-01 |
|---|---|---|
| **Resource** | Nguồn lực có năng lực và lịch khả dụng | MX-01, capacity một máy |
| **Shift calendar / availability** | Khung ca và khoảng nghỉ/bảo trì | 08–17, dừng 12–13, thêm 13–13:30 |
| **Operation/activity** | Công đoạn sử dụng tài nguyên trong thời lượng cụ thể | A 4h, B 3h; đổi sản phẩm 1h |
| **Setup/changeover** | Hoạt động đổi sản phẩm trước khi chạy lệnh tiếp theo | A → B cần 1h liên tục |
| **Finite scheduling** | Không vượt capacity hợp lệ của nguồn lực | B không thể chen vào 14:30–17:00 khi cần 3h |
| **Fixing/firming** | Bảo vệ lệnh/công đoạn đã chốt, hạn chế tự dịch chuyển | A giữ 08–12, không di chuyển vì lệnh gấp |
| **Requirement/due time** | Mốc cần đáp ứng để tính trễ | A 12:00, B 17:00 |
| **Alert profile** | Quy định loại cảnh báo, phạm vi và ngưỡng tạo/hiển thị | Phải cấu hình để thấy cảnh báo liên quan B/MX-01 |
| **Planning horizon / propagation range** | Khoảng thời gian và đối tượng thuật toán được phép xử lý | Phải bao gồm 22/06 và B/MX-01 |
| **Scheduling strategy** | Quy tắc tìm chỗ, giới hạn, hướng và phản ứng khi quá tải | Kiểm tra mode finite, setup, cố định lệnh |

Một lệnh sản xuất **được phát hành** trong PP/S/4HANA không đồng nghĩa mọi operation có thể di chuyển tự do trong PP/DS; kiểm tra **fixed indicator, firming status, operation confirmations và actual start**. Với A có lịch **cố định 08:00–12:00**, không được thay đổi đoạn này chỉ để tính lại một lịch “đẹp”. Muốn xác nhận A thực sự đã hoàn tất lúc 12:00, phải kiểm thêm execution/confirmation; dữ kiện bài chỉ bảo đảm **lịch đã cố định**.

### 3.2. Có vấn đề lập lịch không đồng nghĩa Alert Monitor chắc chắn hiển thị

SAP PP/DS hỗ trợ **Alert Monitor** với các loại cảnh báo theo quan hệ supply–demand, resource và operation. Tuy nhiên, việc **có phát cảnh báo, loại nào và ưu tiên nào** phụ thuộc **alert profile**, đối tượng/horizon chọn, các ngưỡng tolerance, resource settings và kết quả của lần scheduling/refresh. Theo SAP Help, finite resource có thể phát **resource overload alert** khi điều kiện/ngưỡng được cấu hình; **date/time alerts** có thể dựa trên pegging/requirements và ngưỡng chênh lệch cho phép.

Vì vậy cần phân biệt:

- **Tính toán nghiệp vụ:** B dự kiến 17:30 so hạn 17:00 ⇒ trễ **30 phút** (không phụ thuộc giao diện).
- **Cảnh báo hệ thống:** Ví dụ một date/time alert hoặc overload alert **có thể** được tạo khi hồ sơ cảnh báo và tình huống dữ liệu thỏa điều kiện. Không được coi “PP/DS không có cảnh báo” là đạt nếu alert profile chưa bật hoặc bộ lọc không bao gồm B.
- **Nghĩa vụ giao hàng:** Kết thúc công đoạn B 17:30 **chưa chứng minh** khách nhận hàng lúc 17:30; cần kiểm tra các bước tiếp theo, lịch giao hàng và cam kết với bộ phận bán hàng.

### 3.3. Alert khác với Scheduling Log

**Alert Monitor** giúp phát hiện những trạng thái rủi ro cần chú ý. **Scheduling Log** ghi các thông điệp khi thao tác lập lịch trên DS planning board hoặc khi production planning run thực thi. Cần lưu **cả lịch trước/sau, cảnh báo hiện tại, chiến lược lập lịch, log chạy, thời điểm chạy và người thao tác**. Một dòng “scheduling executed” trong log không đủ chứng minh B vẫn đạt hạn.

## 4. Tính công suất và xác minh lịch ban đầu

### 4.1. Tính bằng giờ đồng hồ và giờ khả dụng

Khung ca **08:00–17:00** dài **9 giờ đồng hồ**. Trừ **planned maintenance 12:00–13:00 (1 giờ)**, năng lực hữu dụng ngày 22/06 trước sự cố:

~~~text
Shift elapsed hours          = 17:00 - 08:00 = 9,0 h
Planned downtime            = 13:00 - 12:00 = 1,0 h
Baseline available capacity = 9,0 - 1,0 = 8,0 h
Operation A processing      = 4,0 h
A-to-B changeover           = 1,0 h
Operation B processing      = 3,0 h
Baseline capacity required  = 4,0 + 1,0 + 3,0 = 8,0 h
Baseline free capacity      = 8,0 - 8,0 = 0,0 h
Baseline load               = 8,0 / 8,0 = 100%
~~~

**Kết luận:** Lịch cơ sở không có slack công suất trong ca; một gián đoạn bất kỳ ở thời điểm đang cần máy sẽ buộc phải có **giải pháp bù năng lực, đổi lịch hoặc thay đổi cam kết**. Không mô tả ca 08–17 là có “9 giờ sản xuất” và bỏ qua giờ bảo trì.

### 4.2. Timeline đúng trước khi phát sinh dừng ngoài kế hoạch

| Khoảng giờ 22/06/2026 | Hoạt động MX-01 | Công suất dùng cho sản xuất? | Ý nghĩa |
|---|---|---|---|
| **08:00–12:00** | **A**, xử lý 4h liên tục | **4h** | Kết thúc đúng hạn A 12:00; đoạn này được cố định |
| **12:00–13:00** | **Planned maintenance PM-22** | **0h** | Máy không khả dụng |
| **13:00–14:00** | **Changeover A → B** | **1h** | Setup liên tục, không chạy B cùng lúc |
| **14:00–17:00** | **B**, xử lý 3h liên tục | **3h** | Kết thúc đúng hạn B 17:00 |

~~~mermaid
gantt
    title MX-01, 22/06/2026 - lich co so
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section MX-01
    A (fixed)              :done, a1, 2026-06-22 08:00, 4h
    PM-22 planned stop     :crit, m1, 2026-06-22 12:00, 1h
    Setup A to B           :s1, 2026-06-22 13:00, 1h
    B                      :b1, 2026-06-22 14:00, 3h
~~~

**Biểu đồ chỉ diễn đạt logic của bài**; không phải ảnh chụp planning board, không biểu thị trạng thái PM order thật trong hệ thống. Mốc due A 12:00 và due B 17:00 phải được đối chiếu với yêu cầu sản xuất và schedule dates của order.

### 4.3. Vì sao không đảo thứ tự B trước A?

Ví dụ thử đảo thứ tự trong cùng điều kiện lịch cơ sở: B **08:00–11:00**, đổi sản phẩm **11:00–12:00**, bảo trì **12:00–13:00**, A chỉ có thể chạy **13:00–17:00**. A cần 4h liên tục nên kết thúc **17:00**, **trễ 5 giờ so hạn 12:00**. Hơn nữa, nhánh bài cho biết **A đã cố định**, vì vậy phương án này còn vi phạm điều kiện firming. Một heuristic “ưu tiên ngắn hơn” không phải lý do hợp lệ để phá lệnh đã chốt.

## 5. Đánh giá sau khi máy dừng thêm 30 phút

### 5.1. Sự kiện cần ghi trong hệ thống

Lập thông tin sự cố giả định **MX-01 additional stop 13:00–13:30, 22/06/2026**. Nếu EAM/PM phát sinh thông báo/lệnh xử lý tiếp theo, dùng reference riêng được phê duyệt; **không tự đặt số PM thứ hai** hoặc coi bản thân PM-22 là chứng cứ tự động cho khoảng dừng bổ sung.

Các thuộc tính cần thu thập: equipment/resource mapping, **actual downtime start/end**, reported timestamp, cause classification (nếu biết), planned/unplanned flag, production shift, approver, link đến maintenance notification/order, trạng thái máy được phép vận hành lại. Cần đánh dấu downtime vào **resource availability/scheduling object đúng kỹ thuật triển khai** và bảo đảm quá trình tích hợp PP/DS đã tiếp nhận.

**Đặc biệt:** Khoảng dừng bổ sung **13:00–13:30** nối ngay sau bảo trì dự kiến **12:00–13:00**; kết hợp là một cửa sổ máy không khả dụng liên tục **12:00–13:30**, nhưng trong báo cáo vẫn giữ **1 giờ dự kiến + 30 phút phát sinh** để phân tích nguyên nhân. Không tạo hai bản ghi downtime chồng nhau khiến công suất bị trừ hai lần.

### 5.2. Công suất sau sự cố nếu không có tăng ca

~~~text
Shift capacity before stoppages     = 9,0 h
Scheduled maintenance downtime      = 1,0 h
Additional unexpected downtime      = 0,5 h
Remaining finite available capacity = 9,0 - 1,0 - 0,5 = 7,5 h
Required A + setup + B              = 4,0 + 1,0 + 3,0 = 8,0 h
Capacity gap                        = 8,0 - 7,5 = 0,5 h = 30 min
Required-to-available ratio         = 8,0 / 7,5 = 106,67%
~~~

**106,67%** là phép tính **yêu cầu công suất / công suất khả dụng trong ca** của bài, không phải lời khẳng định hệ thống PP/DS sẽ nhất thiết hiển thị đúng nhãn “106,67% overload alert”. Điều kiện cảnh báo tài nguyên phụ thuộc cấu hình **finite/infinite, alert profile, thresholds, period aggregation và cách trình bày capacity load**.

### 5.3. Đường găng sau 13:00

Theo lịch cố định, A **dự kiến kết thúc 12:00** và bảo trì dự kiến tới **13:00**. Máy tiếp tục dừng ngoài dự kiến tới **13:30**. Vì đổi sản phẩm phải chạy **1 giờ liên tục** trước B:

~~~text
Earliest setup start  = 13:30
Setup duration        = 01:00
Earliest setup finish = 14:30
Earliest B start      = 14:30
B uninterrupted time = 03:00
Earliest B finish     = 17:30
B contractual/planned due = 17:00
B tardiness (if completed 17:30) = 00:30
~~~

Đây là kết quả **sớm nhất có thể đạt** khi **tăng ca đã được duyệt đến 17:30**, resource và vận hành được mở rộng thích hợp, không có thiếu vật tư/nhân lực/quality gate khác. Nếu **không có tăng ca**, không thể gán B hoàn thành 17:30 rồi coi đó là lịch công suất hợp lệ; thời gian đó nằm ngoài ca 08:00–17:00.

### 5.4. Timeline so sánh

| Mốc | Lịch cơ sở | Sự cố + tăng ca **đã duyệt** | Sự cố + **không tăng ca** |
|---|---|---|---|
| A | 08:00–12:00 | **Giữ nguyên 08:00–12:00** | **Giữ nguyên 08:00–12:00** |
| Bảo trì dự kiến | 12:00–13:00 | 12:00–13:00 | 12:00–13:00 |
| Dừng thêm | Không có | **13:00–13:30** | **13:00–13:30** |
| Đổi sản phẩm | 13:00–14:00 | **13:30–14:30** | Có thể thực hiện **13:30–14:30**, nhưng tính hiệu lực setup nếu chờ ca sau |
| B | 14:00–17:00 | **14:30–17:30** | **Dời sang ca khả dụng kế tiếp**, không ngắt 2,5h + 0,5h |
| Công suất bổ sung | 0 | **0,5h tăng ca** | Không thêm |
| Trạng thái hạn B 17:00 | Đúng hạn | **Trễ 30 phút**, phải đánh giá ảnh hưởng cam kết | **Không thể đạt hạn 17:00**, phải xin lịch giao mới |

Nếu setup đã làm từ 13:30–14:30 nhưng B chờ ca tiếp theo, phải xác nhận với quy tắc công nghệ **setup retention**, vật liệu và ca đầu giờ sau; không tự giữ hiệu lực setup vô hạn. Nếu cần làm setup lại, phải cộng thời gian ấy vào lịch ca sau **sau khi** biết ca khả dụng thực tế.

### 5.5. Cảnh báo nào nên kỳ vọng?

| Tình huống | Rủi ro cần kiểm | Loại alert/kết quả có thể liên quan | Không suy ra |
|---|---|---|---|
| Workload 8h, capacity 7,5h | **Thiếu 30 phút công suất** trong ca | Resource overload/capacity issue nếu alert profile/ngưỡng phù hợp | Máy được phép chạy ngoài lịch |
| B có projected finish 17:30, due 17:00 | **Trễ 30 phút** | Date/time alert nếu requirement–receipt/pegging/tolerance và loại alert phù hợp | Tự động đổi ngày giao đã cam kết |
| B bị dời sau ngày 22/06 | Không đáp ứng kế hoạch đã duyệt | Requirement/receipt delay, rescheduling exception, affected order | Biết được giờ ca sau khi không có calendar |
| A có fixed status 08–12 | Có nguy cơ bị heuristic đẩy | Constraint/firming, scheduling log | Được tự ý unfix để tối ưu B |
| Setup bị chèn vào downtime hoặc bị ngắt | Vi phạm sequence hoặc continuous processing | Scheduling error/operation alert/log | Có thể chia setup tùy ý |
| PP/DS chưa nhận downtime thực tế | Lịch 14–17 nhìn vẫn xanh nhưng **không còn khả thi** | Data integration/configuration gap | “Không alert” = “không có sự cố” |

**Độ ưu tiên:** Theo người lập lịch và doanh nghiệp, B trễ 30 phút có thể là cảnh báo **warning**, **error** hoặc không vượt tolerance được thiết lập; không tự khẳng định ngưỡng severity chuẩn cho mọi hệ thống. UAT cần kiểm **rule đã cấu hình**, còn kết luận nghiệp vụ của bài vẫn là **B trễ 30 phút hoặc không khả thi trong ca**.

## 6. Quy trình tác nghiệp trên PP/DS sau khi phát sinh sự cố

### 6.1. Chuẩn bị thông tin và chốt baseline

1. Mở **Detailed Scheduling Planning Board / Production Scheduling Board** hoặc màn hình scheduling được hệ thống triển khai hỗ trợ.
2. Chọn resource **MX-01**, plant **NM01**, date **22/06/2026**; xác nhận múi giờ giờ Việt Nam và **thời gian hiển thị** trên GUI.
3. Kiểm lịch ca **08:00–17:00**, downtime planned **12:00–13:00**, finite capacity 1, setup A→B **1h**.
4. Xác nhận A **fixed** ở **08:00–12:00**, B **14:00–17:00**, due dates A 12/B17. Lưu screenshot/plan version và snapshot; kiểm B có pegging/requirement date nào để alert.
5. Xem alert profile hiện hành: resource, object, period, loại cảnh báo và ngưỡng. Kiểm cả **display filters**, vì có alert nhưng không thuộc selection sẽ không hiện.

### 6.2. Nạp/cập nhật downtime theo thiết kế đã được phê duyệt

1. PM xác nhận máy thực sự không khả dụng **13:00–13:30**; ghi nguồn sự cố và người xác nhận.
2. Nếu có tích hợp EAM/PM order downtime **đúng với khả năng của hệ thống**, kiểm maintenance object đã cập nhật thông tin work center/resource và hệ thống PP/DS đã nhận downtime.
3. Nếu hệ thống **không** tự nhận additional downtime từ PM, áp dụng **cơ chế nhập downtime/resource calendar adjustment đã được phê duyệt**, tránh thêm hai bản downtime cho cùng 30 phút.
4. Refresh resource load và scheduling horizon, đọc **system status, application log, interface message hoặc task run**. Cập nhật xong UI không đủ nếu PP/DS vẫn dùng dữ liệu năng lực cũ.
5. Chỉ **lập lịch lại** sau khi xác nhận downtime 13:00–13:30 đã được phản ánh đúng.

### 6.3. Re-schedule với ràng buộc finite và firming

1. Giữ A fixed; không dùng heuristic tối ưu toàn máy rồi vô tình kéo A khỏi **08:00–12:00**.
2. Trong scope B và setup, dùng **chức năng rescheduling/drag-and-drop/heuristic** được phép và strategy phù hợp. Kiểm mode là finite, thời gian setup có tính.
3. Không kéo B “đè” lên setup hoặc vào khoảng downtime, không chia operation B thành nhiều đoạn vì bài cho **continuous processing**.
4. Với **overtime approved**: tạo/lưu khả dụng MX-01 tới **17:30**, sau đó chạy lại và xác nhận setup 13:30–14:30, B 14:30–17:30; ghi late **30 phút** và business approval.
5. **Không approved overtime**: buộc B sang ca khả dụng tiếp theo. Thu thập thông tin lịch ca, material/tool, crew, setup retention và downstream schedule; **không phát hành một giờ giả định** khi ca tiếp chưa được cung cấp.
6. Xem **Scheduling Log** và **Alert Monitor** sau recalculation. Không chỉ xem thanh Gantt; đọc message lý do không dispatch/overload/missing capacity và các đối tượng downstream bị đổi ngày.
7. Ghi nhận bản kế hoạch được planner chọn, timestamp, người duyệt, điều chỉnh cam kết với sales/logistics nếu có.

### 6.4. Tại sao tự động reschedule có thể không giải quyết được?

Một scheduling heuristic có thể **không thay đổi fixed operation**, không tìm được khoảng 3h liên tục trong planning horizon, hoặc chọn một mode khác tùy strategy/cấu hình. Một số chức năng **reschedule operations** chỉ di chuyển đối tượng bị ảnh hưởng bởi scheduling problem và **không tự đổi mode**; muốn thay resource/mode có thể cần cách thao tác khác hoặc master data phù hợp.

**Thực hành đúng:** Đọc log và ràng buộc thực tế; không tăng số máy của MX-01 từ 1 lên 2, đổi setup thành 0, đặt B “đã hoàn thành” hoặc tự unfix A chỉ để làm biến mất biểu tượng cảnh báo.

## 7. Liên kết EAM/PM với PP/DS và đối chiếu timestamp

### 7.1. PM-22 là lệnh bảo trì; downtime là tác động tới resource

Trong ca, **BT-22 → PM-22** dùng để tổ chức bảo trì **EQ-01 / FL-01**. Để SAP PP/DS tính năng lực, cần kiểm **equipment/functional location** được liên kết đúng tới work center/resource **MX-01** và dữ liệu bảo trì đủ điều kiện truyền/biểu diễn **resource downtime**. Chỉ có PM order ở EAM **không bảo đảm** PP/DS đã trừ công suất: cần xem integration scope, system condition và trạng thái/hoạt động cụ thể.

SAP Help mô tả khả năng tích hợp **maintenance orders** để PP/DS thấy component requirements và **resource downtimes** khi cấu hình phù hợp. **Maintenance orders là đối tượng fixed trong PP/DS**: không dùng PP/DS để tự tạo, sửa hoặc đổi lịch PM order thay cho EAM. Nếu muốn thay thời gian/thuộc tính PM order, thay từ phân hệ bảo trì theo quyền rồi kiểm được transfer.

### 7.2. Mốc thời gian kiểm soát đối với EQ-01

| Mốc | Giá trị trong ca | Ý nghĩa |
|---|---|---|
| Lần đo trước | **1.995 giờ** | Chưa tới ngưỡng 2.000 |
| Lần đo thực tế | **2.001 giờ, 16:00 21/06/2026** | Đã vượt mốc 2.000 tại thời điểm thực đo |
| Lúc nhập bù | **08:00 22/06/2026** | Thời điểm hệ thống nhận số đo mới |
| Lượt kiểm cuối 21/06 | Chỉ thấy **1.995** | Đúng với dữ liệu có tại lúc kiểm |
| Lượt kiểm 08:15 22/06 | Đã thấy **2.001**, đến hạn | Cần mở/kiểm yêu cầu bảo trì tương ứng |
| Dừng được duyệt | **12:00–13:00 22/06** | Không tính là sự cố dừng bổ sung |
| Dừng thêm mô phỏng | **13:00–13:30 22/06** | Dẫn tới cần replan B; không tự quy về chi phí PM-22 |

Nếu hệ thống lập lịch PP/DS chỉ cập nhật downtime theo giờ lệnh PM được save/release, cần ghi lại **last transfer** và **last planning run**. Một cảnh báo xuất hiện muộn không luôn do PP/DS tính sai; có thể nguồn đo thiết bị nhập bù hoặc thời gian truyền dữ liệu chậm.

### 7.3. Kiểm chứng số tiền bảo trì nhưng không gộp chi phí sản xuất

Thông tin PM-22 trong thực hành: **xuất 2 phụ tùng giá 150.000 đồng/chiếc rồi trả lại 1**, **1,5 giờ công nội bộ × 200.000 đồng/giờ** (bao gồm **30 phút chuẩn bị ngoài thời gian máy dừng**), **dịch vụ 250.000 đồng** được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ. Đối tượng nhận cuối là **CC-01**.

| Nhóm chi phí | Phép tính theo ca | Giá trị thuần (VND) |
|---|---|---:|
| Phụ tùng | (2 − 1) × 150.000 | **150.000** |
| Công bảo trì | 1,5h × 200.000 | **300.000** |
| Dịch vụ | Theo nghiệm thu | **250.000** |
| **Tổng quyết toán PM-22 tới CC-01** | 150.000 + 300.000 + 250.000 | **700.000** |

**Cảnh báo đối soát:** 1,5h công bảo trì **không đồng nghĩa** 1,5h MX-01 dừng máy, vì **0,5h là chuẩn bị ngoài thời gian dừng**. Không cộng **30 phút dừng máy bổ sung** vào chi phí PM-22 vì ca không cung cấp giờ công/parts/service phát sinh từ sự cố đó. Chi phí bảo trì **không được cộng vào lệnh A hoặc B** và không được tính thành production order variance.

Nếu chi phí dịch vụ đã ghi khi nghiệm thu, **supplier invoice khớp** không được ghi thêm chi phí **250.000 lần hai**; kiểm GR/IR/service receipt/AP hoặc cơ chế tích hợp theo cấu hình. Đây là kiểm soát FI/CO liên phân hệ, **không phải điều kiện để sinh alert trễ PP/DS**.

## 8. Đánh giá lựa chọn xử lý: công suất, cam kết giao và an toàn

### 8.1. Ma trận quyết định

| Lựa chọn | Có khả thi với dữ kiện đề? | Tác động lịch A/B | Điều kiện chấp thuận |
|---|---|---|---|
| Giữ nguyên B 14:00–17:00 | **Không** sau khi ghi downtime mới | Setup trùng dừng máy 13–13:30 hoặc B thiếu setup | Không được chọn vì lịch không khả thi |
| Cho B chạy song song với setup | **Không** | Vi phạm MX-01 capacity 1 và thứ tự hoạt động | Không được chọn |
| Chia B thành 2,5h trước 17:00 và 0,5h sau ca | **Không** | Vi phạm giả định **mỗi công đoạn liên tục**; đoạn sau còn cần công suất | Không được chọn |
| Mở tăng ca 17:00–17:30 | **Có, nếu được duyệt** | A giữ 08–12; setup 13:30–14:30; B 14:30–17:30 | Approval của nhân sự/công suất, an toàn, lịch nguồn lực, thông báo trễ |
| Không tăng ca, dời B sang ca sau | **Có theo hướng giải quyết của ca** | A giữ nguyên; B chuyển sang khung khả dụng kế tiếp | Biết shift calendar và quy tắc setup; thông báo lại ngày giao |
| Mở thêm máy/thuê ngoài/chuyển mode | **Chưa đủ dữ kiện** | Có thể thay đổi đường găng | Chỉ xem xét nếu có resource thay thế thực và được business chấp thuận |
| Đảo B trước A | **Không theo bài** | A trễ và vi phạm A fixed | Không tự ý unfix A |
| Chèn lệnh gấp 60 phút vào A 08–12 | **Không** | Phá đoạn A đã cố định; không còn thời gian trống | Cần công suất khác hoặc thương lượng lại hạn |

### 8.2. Đánh giá trễ theo ba lớp

1. **Late operation:** B có projected end **17:30** so due **17:00**, lệch **+30 phút** khi tăng ca.
2. **Late production order:** Cần xem B là operation cuối của order hay còn công đoạn sau; bài không cung cấp order routing đầy đủ nên **không tự suy ra ngày hoàn tất đơn hàng thành phẩm**.
3. **Late customer delivery:** Cần thông tin **confirmed delivery date, transportation, picking/packing, stock release, ship-to** nếu có. Bị trễ công đoạn không có nghĩa mặc nhiên khách nhận hàng trễ đúng 30 phút; phải thông báo **rủi ro và lịch dự kiến** cho sales/ATP/logistics.

Nếu không duyệt tăng ca, B được dời sang ca sau; ở thời điểm chưa biết lịch ca, chỉ có thể xác nhận **không đạt hạn 22/06 lúc 17:00**. Ghi nhận một **ETA chưa xác định**, kèm người sở hữu cập nhật, thay vì tạo timestamp không có chứng cứ.

### 8.3. Ranh giới an toàn và phê duyệt

Thực hành không cho phép điều hành vượt ràng buộc an toàn. Trước khi đưa máy vào hoạt động, **bộ phận bảo trì và vận hành** phải xác nhận equipment ready và điều kiện an toàn theo quy trình cơ sở; lịch PP/DS có thể tính được không thay thế việc **đóng bảo trì kỹ thuật, cấp phép vận hành và xác nhận công nhân/thiết bị sẵn sàng**.

Không tự bỏ khoảng dừng PM-22, không ghi giả “machine available” trong thời gian bảo trì, không mở tăng ca khi chưa có duyệt hoặc điều khiển máy vật lý dựa trên dữ liệu kế hoạch còn lỗi. Với cam kết khách hàng, planner cần báo cấp có quyền trước khi sửa due date.

## 9. Phân tích nguyên nhân khi PP/DS không phát cảnh báo đúng kỳ vọng

### 9.1. Cây kiểm tra năm lớp

~~~mermaid
flowchart TD
    A["B chạy muộn / thiếu 30 phút<br/>nhưng Alert Monitor không hiển thị?"] --> B{"Downtime 13:00–13:30<br/>đã nằm trên MX-01?"}
    B -- "Chưa" --> C["EAM/PM → PP/DS mapping,<br/>calendar, last transfer, timestamp"]
    B -- "Rồi" --> D{"Finite resource,<br/>setup 1h, no overlap đúng?"}
    D -- "Chưa" --> E["Resource data, PDS/modes,<br/>strategy & setup conditions"]
    D -- "Rồi" --> F{"B, MX-01, horizon<br/>được chọn trong alert profile?"}
    F -- "Chưa" --> G["Alert types, thresholds,<br/>filters và propagation range"]
    F -- "Rồi" --> H{"Đã reschedule/recalculate<br/>và refresh alert?"}
    H -- "Chưa" --> I["Run DS với scope đúng,<br/>kiểm Scheduling Log"]
    H -- "Rồi" --> J["So B projected finish,<br/>due và pegging/tolerance"]
    J --> K["Phân loại kết quả và tạo defect<br/>nếu lệch cấu hình kỳ vọng"]
~~~

**Lớp 1 — Dữ liệu sự cố:** Nếu calendar PP/DS vẫn là dừng **12:00–13:00** mà không có **13:00–13:30**, thuật toán thấy lịch cơ sở còn hợp lệ. Đây là **thiếu/cập nhật trễ thông tin resource**, không nhất thiết là bug của PP/DS.

**Lớp 2 — Dữ liệu nguồn lực và setup:** Nếu tài nguyên bị cấu hình **infinite** trong scheduling strategy, hệ thống có thể đặt operations vượt công suất hoặc thời gian. Nếu setup được thiết lập 0 phút do thiếu sequence-dependent setup matrix hoặc PDS, B có thể bị đặt trước 17:00 một cách **không phản ánh điều kiện thực tế**.

**Lớp 3 — Alert profile và phạm vi:** Alert Monitor phụ thuộc **hồ sơ cảnh báo, loại alert, đối tượng, ngưỡng và selection**. Tình huống đã có trễ nhưng yêu cầu ẩn quá hạn hoặc ngưỡng 60 phút không được chạm tới thì không hiện “late order” là có thể đúng với cấu hình.

**Lớp 4 — Trạng thái tính toán:** Một cảnh báo được xác định ở kế hoạch đã tính; nếu sự cố xảy ra nhưng **không chạy lại planning** hoặc chưa refresh, màn hình hiển thị lịch cũ. So last resource update và last scheduling job/run timestamps.

**Lớp 5 — Business meaning:** Có thể B kết thúc **17:30**, nhưng không có receipt–requirement pegging phù hợp để tạo loại **date/time alert** được chọn. Người kiểm thử vẫn ghi **B tardiness 30 phút** và xác định alert type nào cần cấu hình/bật theo requirement monitoring. Không khẳng định có loại alert cố định tên “B trễ 30 phút” cho mọi hệ thống.

### 9.2. Trả lời ba câu hỏi chẩn đoán

| Triệu chứng | Khả năng cần ưu tiên kiểm | Bằng chứng bắt buộc |
|---|---|---|
| PP/DS vẫn hiển thị B 14:00–17:00 sau khi dừng 13:00–13:30 | Chưa nhận downtime; chưa chạy lại; calendar bị override | Resource capacity chart, PM change reference, last transfer/run |
| PP/DS cho setup 13:30–14:30 nhưng B vẫn 14:00–17:00 | Overlap do finite flag/strategy/mode hoặc lịch chưa cập nhật đồng nhất | Operation/activity start/end, capacity load, scheduling log |
| B 14:30–17:30 đã cập nhật nhưng Alert Monitor trống | Hồ sơ alert/horizon/tolerance hoặc không đủ pegging/requirement date | Alert profile, selection, due 17:00, pegging, log |
| Planner kéo A ra 07:30 để bù 30 phút | Vi phạm cố định và có thể nằm ngoài shift | Fixed status, planning interval, start/end và quyền approval |
| Chuyển B qua cuối ca mà không có overtime | Kế hoạch không hợp lệ với lịch nguồn lực | Shift calendar, 17:00 end, OT approval và resource availability |
| Đếm thêm 700.000 VND vào lệnh B | Nhầm chi phí bảo trì với chi phí sản xuất | PM-22 CO line items, CC-01, order accounting và document reference |

## 10. Cách đo tác động của sự cố và chất lượng cảnh báo

### 10.1. KPI từ dữ kiện chính

| Chỉ tiêu | Công thức | Kết quả |
|---|---|---:|
| Thời gian ca | 17:00 − 08:00 | **9 giờ** |
| Downtime planned | 13:00 − 12:00 | **60 phút** |
| Downtime unexpected thêm | 13:30 − 13:00 | **30 phút** |
| Tổng không khả dụng trong ca, nếu cộng không trùng | 60 + 30 | **90 phút** |
| Capacity ban đầu | 9 − 1 | **8 giờ** |
| Capacity sau sự cố, không OT | 9 − 1 − 0,5 | **7,5 giờ** |
| Tải A + setup + B | 4 + 1 + 3 | **8 giờ** |
| Khoảng thiếu công suất | 8 − 7,5 | **0,5 giờ / 30 phút** |
| Tỷ lệ yêu cầu so công suất mới | 8 / 7,5 × 100 | **106,67%** |
| Mức giảm capacity so baseline | 0,5 / 8 × 100 | **6,25%** |
| Tăng ca tối thiểu để giữ toàn bộ workload trong ngày | 8 − 7,5 | **30 phút** |
| Capacity nếu approved OT 17:00–17:30 | (9 + 0,5) − 1 − 0,5 | **8 giờ** |
| Late time của B với approved OT | 17:30 − 17:00 | **30 phút** |
| Late time của A | 12:00 − 12:00 | **0 phút** |

**Không đồng nhất ba đại lượng:** 30 phút **downtime thêm** = thời gian mất năng lực; 30 phút **capacity gap** = thiếu năng lực trong ca; 30 phút **tardiness của B** = chênh so hạn tại phương án tăng ca. Ở một lịch khác có slack, ba đại lượng này có thể không bằng nhau.

### 10.2. KPI alert quality phải đo từ event nguồn

Một dashboard PP/DS hữu ích không chỉ đếm “có bao nhiêu alert”; nó phải đo có phát hiện đúng sự kiện đã ghi nhận hay không.

| Chỉ số | Định nghĩa | Trong bài NM-06 |
|---|---|---|
| **Event capture delay** | Giờ data downtime có hiệu lực trong PP/DS − giờ actual downtime được ghi | **Không tính được** khi chưa có timestamp đồng bộ ngoài 13:00–13:30 |
| **Alert detection lead/lag** | Giờ alert xuất hiện − giờ dữ liệu resource/plan đủ điều kiện | **Chưa có** log thực tế; cần thu thập |
| **Affected operation count** | Số operations bị tác động bởi sự cố trên cùng resource/horizon | Ít nhất **B** trong bài; không suy rộng sang lệnh khác chưa cung cấp |
| **Late operations** | Số operations có projected end sau due | **B = 1** với phương án overtime; **A = 0** |
| **Tardiness magnitude** | Max(0, projected finish − due) trên operation có projected finish | **B = 30 phút** với overtime |
| **Capacity feasibility** | Các hoạt động có nằm toàn bộ trong thời gian resource khả dụng, không chồng? | **PASS** nếu overtime được duyệt và nhập vào calendar |
| **On-time completion** | Mọi operation critical có finish ≤ due? | **FAIL** do B kết thúc 17:30 |
| **Alert relevance** | Số alert thực liên quan / tổng alert phát theo selection | Chưa thể tính khi chưa chạy hệ thống |
| **Unresolved critical alert ageing** | Thời gian từ lúc alert đủ điều kiện tới khi có phương án được duyệt | Chưa có timestamp xử lý |

Một alert ghi **Error** chỉ vì resource calendar không cập nhật có thể mang nguyên nhân **tích hợp EAM/PM**; một alert **Warning** nhưng ngày giao cho khách không thể đáp ứng có thể yêu cầu escalation cao. **Business priority** và **SAP alert severity** cần được đối chiếu, không sử dụng đồng nhất.

### 10.3. Ba mốc giám sát cần lưu

Đối với mỗi alert hoặc vấn đề:

1. **Physical event**: thực tế mất công suất **13:00–13:30**; ghi tách giờ bắt đầu và kết thúc.
2. **System awareness**: lúc PM/MES/EAM ghi nhận và lúc PP/DS resource availability được cập nhật; thời gian này **không có trong ca**, phải lấy từ log chạy test.
3. **Planner action**: lúc mở planning board, chạy lại lịch, xuất hiện alert, ghi quyết định overtime/next shift, báo sale và được duyệt. Đây là evidence cần bổ sung; không gán thời gian giả lập như dữ liệu gốc.

## 11. Ghi nhận và đối soát liên phân hệ sau thay đổi lịch

### 11.1. Từ kế hoạch đến thực thi sản xuất

Sau khi PP/DS chọn phương án, đối chiếu:

- **PP/DS → production order:** start/finish của A/B được chuyển hoặc đồng bộ đúng cơ chế triển khai; A fixed không bị đổi; resource/work center đúng.
- **Production execution/confirmation:** thực tế B bắt đầu/kết thúc có khớp phương án đã được phép; sự kiện **13:00–13:30** được ghi như downtime, không coi là thời gian sản xuất.
- **MM inventory/component availability:** các vật tư/công cụ phục vụ B sẵn sàng ở thời điểm mới. Không tự khẳng định thiếu nguyên liệu khi ca không cung cấp BOM/stock của B.
- **SD/ATP/delivery:** điều chỉnh availability promise/date khi bị ảnh hưởng. B chạy xong trễ 30 phút không mặc nhiên đổi invoice/PGI hoặc giao hàng thành công.
- **EAM/PM:** planned PM-22 và unexpected downtime được truy qua thiết bị/work center, mốc ghi nhận, order status và approval.
- **CO/FI:** chứng từ bảo trì và bút toán liên quan theo PM-22/CC-01; không biến cảnh báo PP/DS thành một bút toán FI.

**Lập lịch chưa phải ghi nhận tài chính.** PP/DS reschedule, tạo alert hoặc thay planning order date **không tự động ghi Nợ/Có G/L**. Bút toán sản xuất, vật tư, lao động, dịch vụ bảo trì phát sinh theo **goods movements, confirmations, service receipts, invoice postings và CO allocations** tương ứng. Vì vậy đối soát phải tách kết quả **lịch máy** và **sổ kế toán**.

### 11.2. Checklist bút toán PM-22 độc lập

| Chặng kiểm tra | Kỳ vọng trong ca | Bằng chứng |
|---|---|---|
| Phiếu cấp spare parts | Xuất **2 phụ tùng** | Material documents và order reference |
| Phiếu trả spare parts | Trả **1 phụ tùng** | Reversal/return movement phù hợp, không ghi trùng |
| Phụ tùng tiêu hao ròng | **1 × 150.000 = 150.000 VND** | MM→PM/CO line items |
| Xác nhận công bảo trì | **1,5h × 200.000 = 300.000 VND** | Time confirmation, CO postings nếu có |
| Nghiệm thu dịch vụ | **250.000 VND** | Service receipt/entry sheet, FI/MM-IV theo thiết kế |
| Tổng PM-22 | **700.000 VND** | PM order actual/settlement |
| Đối tượng nhận cuối | **CC-01** | Settlement rule, journal/CO receiver |
| Supplier invoice dịch vụ | Không tăng chi phí 250.000 lần hai nếu đã book khi nghiệm thu | GR/IR/AP/invoice lines, double-count check |

**Không nhầm:** Số PM-22 **700.000 VND** là chi phí bảo trì cho nhánh đã nêu; **không phải** chi phí tăng ca B hoặc giá trị gián đoạn 30 phút. Ca không cung cấp rate tăng ca hay giá trị tổn thất nên **không được tự tạo một KPI chi phí thiệt hại bằng tiền** cho sự cố.

### 11.3. Quy trình báo cho bộ phận liên quan

| Vai trò | Thông tin cần nhận | Người xác nhận |
|---|---|---|
| **Maintenance/EAM** | Khoảng dừng thực, lý do, xác nhận MX-01 được vận hành lại | Trưởng bảo trì / người được ủy quyền |
| **PP/DS planner** | A fixed, B affected, finite capacity, hai phương án và alert/log | Planner/production scheduler |
| **Production supervisor** | Thay đổi setup/B, crew, material readiness, overtime/no OT | Trưởng ca |
| **Sales/ATP/Customer service** | Rủi ro trễ so 17:00, cam kết giao mới khi cần | Chủ cam kết đơn hàng |
| **FI/CO** | Hạch toán PM-22 theo CC-01, không cộng vào lệnh sản xuất | CO/FI owner |
| **IT/integration** | Nếu thiếu downtime hoặc alert không đồng bộ, xác minh mapping/interface | Integration owner |

### 11.4. Không tạo cam kết giao giả

Mẫu thông điệp nghiệp vụ có thể ghi:

> **MX-01 / 22/06/2026:** Máy dừng thêm 13:00–13:30 sau bảo trì dự kiến 12:00–13:00. Lệnh A có lịch cố định 08:00–12:00 (cần xác minh confirmation thực tế). Lệnh B hạn 17:00 không thể hoàn thành trong ca nếu không tăng công suất. Phương án tăng ca 30 phút, nếu được duyệt, cho phép B kết thúc sớm nhất 17:30; vẫn chậm 30 phút so hạn. Nếu không tăng ca, cần xác nhận ca khả dụng kế tiếp để thông báo lịch giao mới. Chờ phê duyệt phương án và xác nhận an toàn vận hành.

Đoạn trên **không xác nhận** đã được duyệt tăng ca hoặc đã gửi thông báo cho khách. Phải lưu **người duyệt, timestamp, kế hoạch được chọn và kênh gửi** trên hệ thống kiểm soát thực tế.

## 12. Bộ ca kiểm thử UAT cho cảnh báo trễ và tích hợp EAM/PM

Mỗi ca cần chạy **trên dữ liệu mô phỏng/bản sao theo quy định**, không tác động lên lệnh sản xuất đang chạy thật. Số lượng assertions độc lập và phép tính theo kịch bản được mô tả rõ, không ghép các nhánh không liên quan của hồ sơ nha-may.

| ID | Given — điều kiện | When — hành động | Then — kỳ vọng và bằng chứng |
|---|---|---|---|
| **DS-AL-01** | MX-01 một ca 08–17, PM planned 12–13 | Hiển thị resource/calendar | Capacity **8h**, không 9h; máy không sẵn sàng 12–13 |
| **DS-AL-02** | A 4h due12, B 3h due17, setup1h | Lập lịch finite A→B | A08–12, setup13–14, B14–17, **0 phút trễ** |
| **DS-AL-03** | Baseline đạt, A fixed | Kiểm status và thử heuristic reschedule | A08–12 **không dịch**, log ghi nếu bị constraint |
| **DS-AL-04** | Baseline, không thêm downtime | Thử đảo B→A trong bản sao | Nếu B08–11/setup11–12/A13–17, A **trễ 5h**; vi phạm điều kiện A fixed |
| **DS-AL-05** | Nhập dừng thêm 13–13:30 | Cập nhật resource availability | PP/DS nhận đúng **30 phút** thêm, không chồng/nhân đôi PM 12–13 |
| **DS-AL-06** | No OT, capacity 7,5h | Tính workload8h | Thiếu **0,5h**, ratio **106,67%** theo công thức |
| **DS-AL-07** | Downtime mới, có duyệt OT tới 17:30 | Replan B finite | Setup13:30–14:30, B14:30–17:30; không overlap, không chia công đoạn |
| **DS-AL-08** | Lịch overtime của ca 07 | So B projected finish với due17 | B trễ **30 phút**, A trễ **0 phút**, alert nếu profile/tolerance phù hợp |
| **DS-AL-09** | Downtime mới, **không duyệt** OT | Replan B trong resource calendar | Không cho B vượt 17:00; chuyển sang **ca khả dụng tiếp theo**, không tự tạo ngày giờ ca sau |
| **DS-AL-10** | A fixed08–12 | Chèn lệnh gấp 60 phút trong khoảng này | **FAIL/blocked**; không đẩy A hoặc chồng trên MX-01 |
| **DS-AL-11** | PP/DS vẫn hiện B14–17 sau stop | Kiểm last resource transfer và scheduler | Phát hiện nguồn downtime chưa vào hoặc lịch chưa recalculate |
| **DS-AL-12** | B17:30, alert profile không chứa resource/loại cần xem | Mở Alert Monitor | Không coi “no alert” là lịch đạt; xác định profile/selection gap |
| **DS-AL-13** | Alert profile được thiết lập chứa B, MX-01 và loại relevant | Refresh/monitor đúng horizon | Alert/log phản ánh cấu hình ngưỡng; kết quả UAT ghi **type/severity/timestamp** |
| **DS-AL-14** | Setup một giờ liên tục | Thử đặt setup trùng 13:00–13:30 | Scheduling finite từ chối/di chuyển setup; không ghi là khả thi |
| **DS-AL-15** | Thiết bị EQ-01 đo 2.001 lúc 16:00 21/06, nhập 08:00 22/06 | Kiểm condition-based maintenance lúc 08:15 | Nhận diện **đến hạn**, phân biệt event time và entry time |
| **DS-AL-16** | PM-22 planned 12–13, unexpectedly stopped thêm 30 phút | Đối chiếu PM downtime với PP/DS | 60 phút planned + 30 phút extra, không coi 90 phút đều là planned |
| **DS-AL-17** | PM-22 parts2 return1, labor1,5h, service250k | Đối chiếu PM/CO và FI | Net parts150k + labor300k + service250k = **700k** đến CC-01 |
| **DS-AL-18** | Dịch vụ 250k đã book khi nghiệm thu | Post supplier invoice theo luồng | Không ghi trùng expense250k; kiểm GR/IR/AP |
| **DS-AL-19** | Một lần refresh được chạy trước khi downtime vào PP/DS | Chạy lại scheduler sau khi dữ liệu tới | New schedule/log thể hiện ảnh hưởng; lưu before/after |
| **DS-AL-20** | Có phương án B chuyển ca sau | Gửi thông tin cho sales/production | Có phê duyệt và thông báo hạn mới; **không tự đoán** ca sau |
| **DS-AL-21** | Alert trễ đã biến mất do thay due date mà không có approval | Audit schedule/requirement changes | **FAIL** governance; không che chậm tiến độ bằng đổi hạn |
| **DS-AL-22** | Planner nhìn thấy “success” ở planning run | Kiểm business feasibility và B due | Tách **run success** khỏi **on-time delivery** |
| **DS-AL-23** | PM-22 bị thay đổi lịch trong EAM | Kiểm transfer tới PP/DS | Trạng thái maintenance order là fixed ở PP/DS; chỉnh tại source theo quyền |
| **DS-AL-24** | B đã được replan và máy sẵn sàng vận hành | Thực hiện kiểm thử sign-off | Có lịch khả thi/approval, báo sales, log EAM+PP/DS và khóa dữ liệu trong cùng snapshot |

**Không bắt buộc mọi ca đều có alert hiển thị với cùng tên.** Các ca DS-AL-12/13 kiểm **khả năng cấu hình/hồ sơ alert và dữ liệu**: nếu setup cố ý không có loại date alert, kết quả kỳ vọng phải ghi **manual risk identified + configuration acceptance**, hoặc defect nếu requirement đã yêu cầu cảnh báo đó.

### 12.1. Bộ bằng chứng để nghiệm thu một ca

| Nhóm | Trường/bằng chứng tối thiểu |
|---|---|
| Scope | Plant NM01, resource MX-01, **22/06/2026**, timezone **UTC+07**, planning horizon |
| Resource | Shift 08–17, downtime 12–13 và 13–13:30, finite flag, setup1h, capacity |
| Orders | A/B, operation IDs thực tế nếu có, durations, due12/due17, firming status của A |
| PM | EQ-01, FL-01, measurement event, BT-22, PM-22, approved planned downtime và additional-stop reference nếu có |
| Alerts | Profile ID, types, threshold, selection, alert code/severity và timestamp |
| Scheduling | Strategy/profile, run ID, scheduling log messages, before/after board, projected finish |
| Approval | OT yes/no, bảo trì xác nhận máy hoạt động lại, sales/production acceptance |
| Accounting | PM-22 parts/return/labor/service, settlement CC-01, chứng từ tránh ghi trùng |
| Result | Expected vs actual, defect ID, người xử lý, retest, snapshot và người ký duyệt |

### 12.2. Quy tắc PASS/FAIL cho bài

- **PASS scheduling feasibility** khi **A cố định đúng**, mỗi đoạn không chồng resource, không chạy trong downtime và B nằm trong giờ **được phép**; nếu có overtime phải có approval.
- **PASS on-time service** khi hoạt động hoàn tất **không sau due**. Trong nhánh có dừng thêm 30 phút, **B không đạt on-time** nếu vẫn giữ due17.
- **PASS alert monitoring** khi hệ thống phản ánh rủi ro đúng **loại alert/threshold đã duyệt** và dữ liệu được đồng bộ; không đánh lỗi hệ thống chỉ dựa trên mong muốn không được cấu hình.
- **PASS cross-module integration** khi downtime thực sự tác động PP/DS và log/reference đầy đủ; PM costs được đối soát **riêng** và không ghi trùng.
- **PASS communication** khi thời gian bị ảnh hưởng được thông báo đúng người có trách nhiệm và có dấu vết phê duyệt cam kết mới.

Một ca có thể **PASS khả thi nhưng FAIL đúng hạn**. Trường hợp B14:30–17:30 với approved OT là ví dụ minh họa trực tiếp.

## 13. Mẫu defect log và phương án phản ứng

| Defect/issue | Triệu chứng | Nguồn phân tích | Xử lý theo quy trình |
|---|---|---|---|
| **PPDS-01** | 30 phút downtime không thấy trên resource | PM order/system condition, transfer time, calendar | Sửa mapping/transfer hoặc nhập downtime được duyệt; rerun |
| **PPDS-02** | B chồng lên setup hoặc chạy 17:00–17:30 khi chưa duyệt | Resource finiteness, DS strategy, OT calendar | Chọn finite strategy, điều chỉnh capacity/slot, phê duyệt |
| **PPDS-03** | Alert Monitor không có B dù forecast 17:30 | Profile/horizon/pegging/tolerance/refresh | Sửa selection hoặc rules theo yêu cầu rồi kiểm lại |
| **PPDS-04** | A bị heuristic dịch khỏi 08–12 | Fixed status/propagation range | Khôi phục A, thực thi fixing đúng điều kiện và retest |
| **PPDS-05** | Không tìm thấy 3h liên tục cho B trong ca | Shift 17:00, setup 1h, downtime đến13:30 | Duyệt OT hoặc chọn ca tiếp theo; không chia B |
| **PPDS-06** | Sổ CO ghi chi phí bảo trì hai lần | PM-22 service receipt và invoice FI/AP | Tìm posting trùng, xử lý reversal/adjustment đúng quyền |
| **PPDS-07** | KPI “đã giao đúng giờ” dù B kết thúc 17:30 | Sai cách nối production operation với outbound delivery | Xác minh output/downstream events và sửa report logic |
| **PPDS-08** | Alert được đóng chỉ bằng cách đổi due time | Không có phê duyệt cam kết | Restore/change control, thông báo sales và duyệt lại |

**Mẫu bản ghi đề nghị:**

~~~text
Case ID                : NM-06 / nha-may / PPDS-09
Plant / resource       : NM01 / MX-01
Date / timezone        : 2026-06-22 / Asia/Ho_Chi_Minh
Original schedule      : A 08:00-12:00; PM 12:00-13:00;
                         setup 13:00-14:00; B 14:00-17:00
Unexpected downtime    : 13:00-13:30 (additional 30 minutes)
Baseline due           : A 12:00; B 17:00
Projected with OT      : setup 13:30-14:30; B 14:30-17:30
Tardiness if OT        : B +00:30; A +00:00
Without approved OT    : B to next available shift, exact ETA pending
Primary business impact: B misses due 17:00
Evidence required      : PM resource downtime, DS board, alerts,
                         scheduling log, OT approval, sales notification
Financial check        : PM-22 net cost 700,000 VND -> CC-01;
                         no invented extra stop cost, no double expense
Closure condition      : Approved feasible schedule, correctly classified
                         alert, downstream coordination and retest
~~~

Không dùng đoạn trên như một incident đã tồn tại trong SAP; đó là **template kiểm thử**. Thêm document IDs thực tế, screenshot và log khi chạy hệ thống.

## 14. Bài thực hành tự kiểm tra

### Phần A — Tính năng lực và trễ

Chỉ dùng đúng dữ kiện ca NM-06, không giả định ca sau:

1. MX-01 có bao nhiêu giờ ca theo đồng hồ? Sau dừng dự kiến 12–13 còn bao nhiêu giờ năng lực?
2. Workload của A, đổi sản phẩm và B là bao nhiêu? Lịch cơ sở còn slack không?
3. Nếu dừng thêm **13:00–13:30**, năng lực còn lại trong ca khi **không OT** là bao nhiêu? Tỷ lệ workload/capacity mới là bao nhiêu?
4. Giữ A 08–12. Đổi sản phẩm và B bắt đầu/hoàn tất **sớm nhất** lúc nào sau dừng thêm?
5. Nếu duyệt OT 30 phút, B hoàn tất lúc mấy giờ, trễ bao nhiêu so hạn? Lịch đó **khả thi** và **đúng hạn** có là một khái niệm không?
6. Nếu không duyệt OT, có thể để B chạy 14:30–17 rồi tiếp tục 30 phút đầu ca sau không? Vì sao?
7. Vì sao không thể xác định chính xác ETA của B ở ca sau từ phần dữ kiện đã có?

### Phần B — Đọc alert và phân biệt nguyên nhân

1. PP/DS vẫn hiển thị B 14–17 mặc dù máy đã dừng thêm 30 phút. Hãy nêu **ba lớp nguyên nhân** cần kiểm tra trước khi gọi là lỗi thuật toán.
2. B được replan 14:30–17:30, nhưng Alert Monitor không thấy cảnh báo trễ. Có đủ căn cứ kết luận “không trễ” không? Những tham số nào cần kiểm?
3. Người dùng xóa khoảng downtime 13–13:30 để đưa B về hạn 17. Đây có phải cách remediation hợp lệ không?
4. Có thể chèn lệnh gấp 60 phút vào A 08–12 khi A fixed không? Nếu muốn thực hiện lệnh gấp, hướng giải pháp thuộc nhóm nào?
5. Việc đo **2.001 giờ** lúc 16:00 ngày 21/06, nhập bù **08:00 ngày 22/06** ảnh hưởng cách giải thích alert đến hạn bảo trì thế nào?

### Phần C — Liên phân hệ PM/CO

1. PM-22 đã xuất 2 phụ tùng 150.000 đồng/chiếc và trả 1, công 1,5h giá 200.000, dịch vụ 250.000. Tổng chi phí về CC-01 là bao nhiêu?
2. Công bảo trì 1,5h có nghĩa MX-01 dừng 1,5h không? Phân biệt khoảng dừng 12–13 và công chuẩn bị 0,5h.
3. Có thể tính “chi phí dừng thêm 30 phút” bằng cách cộng thẳng **0,5 × 200.000 = 100.000 VND** vào PM-22 không? Vì sao?
4. Sau khi đã ghi chi phí dịch vụ 250.000 ở thời điểm nghiệm thu, invoice tương ứng xuất hiện. Điều gì cần kiểm để tránh hạch toán trùng?

<details>
<summary><strong>Đáp án và lập luận tự đối chiếu</strong></summary>

**Phần A**

1. Ca 08–17 **9 giờ đồng hồ**; planned downtime 1h ⇒ **8 giờ khả dụng**.
2. 4 + 1 + 3 = **8 giờ**, slack **0**.
3. 9 − 1 − 0,5 = **7,5h**; workload/capacity = 8/7,5 = **106,67%**; thiếu 0,5h.
4. A giữ 08–12; stop tới13:30; setup **13:30–14:30**; B **14:30–17:30** nếu đủ điều kiện.
5. B **17:30**, trễ **30 phút**; nếu approved OT và an toàn thì **lịch khả thi**, nhưng **vẫn không đúng hạn**.
6. **Không**, vì B cần **3 giờ liên tục**. Tách thành 2,5h và 0,5h vi phạm giả định; cũng không được chạy ngoài ca không có approval.
7. Không biết lịch shift/calendar, khả năng giữ setup, availability máy/công nhân và các điều kiện ca tiếp ⇒ **ETA chính xác chưa xác định**.

**Phần B**

1. Kiểm (i) downtime **đã vào đúng resource MX-01** chưa, (ii) PP/DS **finite + setup1h** có đúng không, (iii) đã **reschedule/refresh** sau resource update chưa; mở thêm profile/horizon nếu cần.
2. **Không.** Trễ tính tay **30 phút** so hạn. Kiểm PP/DS alert profile, loại alert, tolerance thresholds, pegging/receipt–requirement relationships, planning horizon/filters và last calculation.
3. **Không**, vì xóa dữ kiện dừng thực để “đúng hạn” làm kế hoạch không khả thi và sai audit trail. Chỉ sửa bản ghi downtime khi có bằng chứng ghi sai thực tế, qua change/approval.
4. **Không**. Cần tăng công suất thực được duyệt, tìm nguồn lực/ca khả dụng hoặc thương lượng lại hạn, giữ A cố định.
5. Dữ liệu ngưỡng đã bị vượt tại **thời điểm thực đo 16:00 21/06**, nhưng kiểm tra cuối ngày 21/06 chưa biết vì chỉ có số 1.995. Số mới nhập 08:00 22/06 và hệ thống phát hiện đến hạn 08:15; phải phân biệt **đo, ghi hệ thống, kiểm tra đến hạn**.

**Phần C**

1. Phụ tùng thuần **(2−1) ×150.000 =150.000**, công **1,5×200.000=300.000**, dịch vụ **250.000**, tổng **700.000 VND** tới CC-01.
2. **Không.** 1,5h công có **0,5h chuẩn bị ngoài thời gian máy dừng**, nên planned downtime của MX-01 trong ca vẫn **12–13 = 1h**; extra stop khác **13–13:30**.
3. **Không.** Ca không cho biết extra stop 30 phút phát sinh nhân công/chi phí mới; mức 200.000 đồng/h là rate của công PM-22 đã ghi, không phải đơn giá tổn thất hoặc rate OT.
4. Kiểm **service receipt/entry, GR/IR hoặc cơ chế tích hợp AP/FI** để invoice không ghi thêm chi phí 250.000 lần hai; kiểm lại total PM-22 **700.000** và clearing đúng.

</details>

## 15. Checklist nghiệm thu của SAP Functional

Trước khi xác nhận ca kiểm thử đạt yêu cầu, phải có:

- [ ] **Đúng dữ liệu bối cảnh:** nha-may / NM-06 / NM01 / MX-01 / 22/06/2026 / giờ Việt Nam; không trộn nhánh khác.
- [ ] **Lịch cơ sở:** A08–12, PM12–13, setup13–14, B14–17; resource một máy và hoạt động không ngắt.
- [ ] **Đúng bất biến:** A fixed 08–12; không chèn 60 phút gấp và không tự dời A.
- [ ] **Dữ liệu dừng mới:** 13–13:30 xuất hiện một lần ở resource; giữ riêng planned 60 phút và unexpected 30 phút.
- [ ] **Tính công suất:** baseline8h; sau stop7,5h; workload8h; thiếu0,5h; tính ratio106,67%.
- [ ] **Có quyết định phương án:** approved OT tới17:30 **hoặc** chuyển B sang ca khả dụng tiếp; không đồng thời giả định cả hai được thực thi.
- [ ] **Dự báo đúng:** với OT, setup13:30–14:30/B14:30–17:30; B trễ30 phút so due17.
- [ ] **Đúng alert logic:** profile/types/selection/tolerance, pegging, scheduling log và last refresh được kiểm; không coi “0 alert” là 0 rủi ro.
- [ ] **Đúng capacity feasibility:** không setup/B overlap downtime, không split B, không cho operation chạy ngoài ca nếu chưa duyệt.
- [ ] **EAM/PM integration:** EQ-01, FL-01, BT-22/PM-22, meter 1.995→2.001, thời gian event/entry/inspection và downtime mapping có dấu vết.
- [ ] **CO/FI độc lập:** parts150k + labor300k + service250k = **700k tới CC-01**, không tính trùng dịch vụ và không cộng chi phí bảo trì vào lệnh A/B.
- [ ] **Downstream coordination:** production, maintenance, sales/ATP/logistics được thông báo; không gán cam kết giao giả hoặc tự đổi due date.
- [ ] **Evidence:** before/after schedule, job/run ID, alert status, OT approval, defect log, retest và người có thẩm quyền phê duyệt.

**Chốt nghiệp vụ:** Một kế hoạch **có thể chạy được** không nhất thiết **đúng hạn**. Với MX-01 bị dừng thêm 30 phút, PP/DS Functional phải chứng minh rõ công suất bị thiếu, cảnh báo đúng cấu hình, A được bảo vệ, B được bố trí hợp lệ, và tác động đến sản xuất–bảo trì–giao hàng được quản lý có dấu vết.

## 16. Tài liệu SAP chính thức tham khảo

Các liên kết này hỗ trợ **khái niệm và cơ chế SAP chuẩn**; khi áp dụng phải xác nhận đúng **SAP S/4HANA edition/release, planning strategy, alert profiles và tích hợp EAM/PM** trong dự án:

1. [SAP Help — Detailed Scheduling, SAP S/4HANA PP/DS](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4c6af71b832821d1e10000000a42189c.html): dispatch, reschedule, deallocate, DS planning board, Scheduling Log và alerts.
2. [SAP Help — Monitoring of PP/DS Alerts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4fb3e1b35882209de10000000a42189d.html): alert profile, date/time alerts, resource overload và operation alerts.
3. [SAP Help — Call Up the Alert Monitor](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/0f4ec95360267614e10000000a174cb4.html): gọi Alert Monitor từ DS planning board và selection các đối tượng.
4. [SAP Help — Display of Alerts in Interactive Planning](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/7a71c050363b2409e10000000a445394.html): các mức info/warning/error và yêu cầu hồ sơ alert.
5. [SAP Help — Rescheduling Operations and Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/974dc95360267614e10000000a174cb4.html): điều kiện hoạt động bị ảnh hưởng và phạm vi reschedule.
6. [SAP Help — Fixing Operations, Orders, and Time Intervals](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/124ec95360267614e10000000a174cb4.html): fixed operations và fixing intervals, hậu quả đối với reschedule.
7. [SAP Help — Integration of Maintenance Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/480dd1bbb35c4aa5e10000000a421937.html): bảo trì ảnh hưởng resource downtime và maintenance orders fixed trong PP/DS.
8. [SAP Help — Recommendations for Maintenance Order Handling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4a2bc95360267614e10000000a174cb4.html): work center/equipment, system condition và dữ liệu cần thiết cho downtime integration.
9. [SAP Learning — Exploring Concepts and Principles of Detailed Scheduling](https://learning.sap.com/courses/exploring-advanced-production-planning-with-sap-s-4hana-pp-ds/exploring-concepts-and-principles-of-detailed-scheduling): finite scheduling, strategy và resource overloading.
10. [SAP Help — PP/DS Process](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/f52ec95360267614e10000000a42189c.html): lập kế hoạch, công đoạn thực thi và kết nối với sản xuất S/4HANA.

> **Ghi chú chuyên môn:** Sơ đồ Gantt, mẫu defect log, KPI, phương án xử lý và ca UAT trong bài là **diễn giải cho tình huống nha-may**, không phải dữ liệu hay screenshot lấy từ môi trường SAP thật. Các bước hạch toán bảo trì chỉ trình bày để kiểm **tính nhất quán giữa PP/DS, EAM/PM, MM và CO/FI**; điều kiện mở/đóng lệnh, hạch toán và phê duyệt vẫn phải theo cấu hình và quy trình có hiệu lực của doanh nghiệp.
