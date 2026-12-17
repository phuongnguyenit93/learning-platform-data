# Kiểm tra lịch ca, công suất, khoảng dừng máy và thời gian chuyển đổi giữa hai sản phẩm

## 1. Vấn đề nghiệp vụ và kết quả cần đạt

Một lịch sản xuất có thể có **đủ tổng số giờ trong ngày** nhưng vẫn **không thực thi được** vì hoạt động không được cắt ngang, máy phải dừng bảo trì ở giữa ca hoặc phải dành thời gian đổi sản phẩm. Một lịch khác có thể không trùng công việc trên biểu đồ nhưng lại bỏ qua **thời gian setup**, khiến công suất thực tế bị tính cao hơn khả năng máy.

Trong SAP PP/DS (*Production Planning and Detailed Scheduling*), việc kiểm chứng không dừng ở nhìn các thanh màu trên planning board. Người làm **SAP_FUNCTIONAL** phải xác định đúng **lịch ca, công suất hữu hạn, ràng buộc công đoạn, trạng thái lệnh, thời gian setup, downtime và hạn giao**, rồi đối chiếu **master data, dữ liệu lập lịch, xác nhận sản xuất, trạng thái máy và chứng từ liên phân hệ**. Khi kế hoạch thay đổi, phải chỉ ra **lệnh nào trễ, vì sao, ai phê duyệt tăng ca hoặc đổi hạn**.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS**, dùng tình huống thực hành **nha-may / NM-06** của nhà máy **NM01**. Nhánh lập lịch chính diễn ra ngày **22/06/2026**, giờ Việt Nam, tại máy **MX-01**. Các nhánh lắp ráp, phối trộn, tính chi phí và bảo trì trong cùng bộ thực hành phải được **kiểm tra riêng**, không cộng dồn các số liệu không liên quan vào bài toán công suất.

Kết thúc bài, người học có thể:

1. Phân biệt **giờ ca danh nghĩa**, **giờ máy có thể dùng**, **giờ gia công**, **thời gian setup** và **downtime**.
2. Kiểm tra một lịch chi tiết theo **resource capacity**, lịch ca, ràng buộc không chạy song song, không gián đoạn và hạn hoàn thành.
3. Truy cách PP/DS chọn **resource, activity, PDS, setup group/setting, setup matrix và thời điểm bắt đầu/kết thúc**.
4. Giải thích vì sao lịch **A 08:00–12:00, setup 13:00–14:00, B 14:00–17:00** khả thi, còn đảo thứ tự hoặc chèn lệnh gấp có rủi ro.
5. Phân tích dừng thêm 30 phút và lựa chọn **tăng ca được duyệt** hay **đẩy B sang ca sau**.
6. Ghi hồ sơ kiểm thử và đối chiếu với **SAP EAM/PM**, PP order/confirmation, MM goods movement và các bằng chứng vận hành khi phù hợp.

> **Nguyên tắc:** Trong lịch hữu hạn, **thời gian setup sử dụng công suất thật**; khoảng bảo trì không được âm thầm dùng để sản xuất hay đổi sản phẩm nếu chưa có quy tắc và phê duyệt cho phép. Tổng giờ vừa đủ **không tạo ra một giờ trống** để nhận thêm lệnh gấp.

## 2. Bốn lớp dữ liệu của một lịch PP/DS có thể kiểm chứng

| Lớp | Thông tin cần biết | Điều kiện kiểm tra |
|---|---|---|
| **Tổ chức và nguồn lực** | Nhà máy, resource MX-01, ánh xạ work center/resource, công suất, calendar, time zone | Lệnh dùng đúng máy có thể sản xuất hai sản phẩm; resource không bị tính năng lực song song giả |
| **Nhu cầu và lệnh** | Lệnh A/B, ngày sẵn sàng, hạn hoàn thành, khối lượng, trạng thái release/fix, các ràng buộc ưu tiên | Không xếp trước khi lệnh sẵn sàng; không tự thay due date khi tối ưu |
| **Công nghệ và trình tự** | PDS/production version, operation/activity, thời gian gia công, setup group, setup matrix | Thời lượng 4h/3h và 1h setup theo đúng version; operation không bị ngắt nếu bài toán cấm |
| **Khả dụng và thực hiện** | Ca làm việc, maintenance downtime, trạng thái resource, xác nhận công đoạn, thay đổi công suất | Không có đoạn lịch nằm trong downtime; không trùng công việc; actuals được phản ánh khi replan |

Trong SAP, **resource của PP/DS** là đối tượng lập lịch; **work center** trong sản xuất và **equipment/functional location** trong bảo trì là các đối tượng nghiệp vụ liên quan nhưng **không mặc nhiên là cùng một mã hay cùng một bản ghi**. Cần xác minh cấu hình và quan hệ tích hợp thực tế giữa MX-01, work center và thiết bị bảo trì.

### 2.1. Hệ thống nào tạo lịch?

- Ở các triển khai SAP có **embedded PP/DS** trong SAP S/4HANA, dữ liệu sản phẩm, nguồn lực và cấu trúc sản xuất có thể được lập kế hoạch trên các đối tượng PP/DS tương ứng.
- Ở kiến trúc **SAP APO PP/DS** hoặc tích hợp khác, cách truyền master, maintenance và order data có thể dùng cơ chế khác.
- Lệnh sản xuất/process order trong ERP, planned order trong PP/DS, operation và actual confirmation không phải lúc nào cũng có trạng thái hoặc thời điểm đồng bộ ngay lập tức.
- **Product Data Structure (PDS)** hoặc cấu trúc dữ liệu sản xuất được PP/DS sử dụng phải đại diện đúng BOM/routing/production version có hiệu lực; không gán cứng một transaction cho mọi release.

Kiểm chứng theo **đường dữ liệu được hệ thống triển khai hỗ trợ**, không khẳng định sửa một lịch ca ở work center sẽ tự động thay đổi mọi PP/DS resource hay mọi lệnh đã cố định.

## 3. Công suất danh nghĩa, công suất khả dụng và tải sử dụng

### 3.1. Công thức tính công suất của một resource đơn

Trong bài NM-06, **MX-01 chỉ xử lý một hoạt động tại một thời điểm**. Ngày **22/06/2026**, ca được duyệt là **08:00–17:00** và có khoảng **dừng bảo trì 12:00–13:00**. Không có khả năng chạy song song.

~~~text
Giờ ca danh nghĩa             = 17:00 - 08:00 = 9 giờ
Khoảng dừng bảo trì            = 13:00 - 12:00 = 1 giờ
Thời gian resource khả dụng    = 9 - 1          = 8 giờ

Gia công A                     = 4 giờ
Gia công B                     = 3 giờ
Đổi sản phẩm A → B             = 1 giờ liên tục
Tổng tải phải chiếm resource   = 4 + 3 + 1 = 8 giờ

Số giờ trống trong ca          = 8 - 8 = 0 giờ
Mức tải so công suất khả dụng  = 8 / 8 = 100%
~~~

**100% ở đây chỉ là mức lấp đầy các giờ khả dụng của một ngày**, chưa tính xác suất hỏng, thời gian chờ nhân lực, chất lượng, vật tư thiếu hoặc OEE. Không kết luận rằng năng lực nhà máy nói chung đã đạt 100%.

Nếu máy thực sự cho phép nhiều hoạt động đồng thời, phải dùng đúng **số đơn vị công suất/capacity category** và quy tắc sử dụng. **Không** lấy lịch của MX-01 trong bài để tự suy ra resource có capacity 2.

### 3.2. Biểu diễn khoảng thời gian không chồng nhau

Để kiểm tra, xem mỗi hoạt động là khoảng **[bắt đầu, kết thúc)** theo giờ Việt Nam; ký hiệu này giúp phân biệt hai hoạt động chạm mốc mà không cùng sử dụng tài nguyên tại một thời điểm.

~~~text
Ca danh nghĩa:  [08:00 ------------------------------------- 17:00)
Khả dụng:      [08:00 ------ 12:00) [13:00 ----------- 17:00)
Bảo trì:                         [12:00 -- 13:00)

Gia công A:     [08:00 -- 12:00)
Setup A→B:                        [13:00 -- 14:00)
Gia công B:                                  [14:00 -- 17:00)
~~~

Cả ba hoạt động chiếm MX-01 đều nằm trong **cửa sổ khả dụng**. Không có giờ sản xuất hoặc setup trong **12:00–13:00**. Hai operations và setup không đè nhau.

### 3.3. Khi nào phép tính tổng giờ là chưa đủ?

Xét một hoạt động cần **4 giờ liên tục** và tài nguyên trống **11:00–12:00** cùng **13:00–16:00**. Tổng hai khoảng là **4 giờ** nhưng **không có một khoảng liên tục 4 giờ**. Nếu nghiệp vụ cấm chia operation, hoạt động này **không thể được đặt vào hai đoạn** chỉ bằng cách cộng tổng.

Tương tự, một setup **1 giờ liên tục** không được “trải” 30 phút trước và 30 phút sau dừng máy nếu rule yêu cầu setup không ngắt. **Tính khả thi theo từng khoảng** quan trọng hơn tổng available hours.

## 4. Dữ liệu đầu vào cần khóa trước khi thử lịch

Để so sánh expected và actual trong SAP, cần một **test data manifest**:

| Thuộc tính | Giá trị của nhánh NM-06 | Vai trò trong bài toán |
|---|---|---|
| Practice context | **nha-may / NM-06** | Phân biệt nhánh lập lịch với các nhánh khác |
| Plant | **NM01** | Phạm vi lập kế hoạch |
| Ngày, múi giờ | **22/06/2026**, giờ Việt Nam | Tránh đổi ngày/giờ khi hiển thị lịch |
| Resource | **MX-01** | Nguồn lực hữu hạn, không chạy song song |
| Ca | **08:00–17:00** | Khung công suất danh nghĩa 9 giờ |
| Khoảng dừng đã duyệt | **12:00–13:00** | Trừ 1 giờ resource capacity |
| Lệnh A | **4 giờ liên tục; hạn 12:00** | Ưu tiên hạn hoàn thành sớm |
| Lệnh B | **3 giờ liên tục; hạn 17:00** | Hoàn thành trong ca khi bố trí đúng |
| Setup đổi sản phẩm | **1 giờ liên tục** | Chiếm resource; không được chẻ qua maintenance |
| Sẵn sàng | **Cả A và B sẵn sàng lúc đầu ca** | Không có chờ nguyên vật liệu được nêu trong nhánh này |
| Chính sách xếp lịch | **Finite; 1 activity tại một thời điểm** | Không cho phép overlap hoặc đẩy qua downtime |
| Phương án khi dừng thêm | **Xin tăng ca nếu muốn xong B lúc 17:30** | Không tự giả định overtime đã được duyệt |

Những giá trị này là dữ kiện kiểm thử, **không phải thiết lập mặc định của mọi PP/DS resource**. Một hệ thống thật có thể có ca nhiều ngày, setup matrix bất đối xứng, nhiều activity modes, nghỉ giữa giờ, sequence constraints và lịch bảo trì phức tạp hơn.

### 4.1. Chuẩn hóa đơn vị, thời điểm và trạng thái

- Tất cả thời gian trong nhánh **lập lịch** dùng **giờ/phút**, cùng múi giờ; không dùng các giá trị tiền đồng trong nhánh giá thành để tính capacity.
- Dùng **ngày thực hiện 22/06/2026**, phân biệt với **ngày phát lệnh** hoặc **ngày giao**, nếu sau này được thêm vào test.
- Bài toán cho phép A và B **sẵn sàng lúc đầu ca**; nếu dữ liệu thực tế có material shortage, trạng thái QA hold hoặc setup crew chưa sẵn sàng, phải mở một **scenario khác** hoặc bổ sung giả định.
- Lệnh đã **fixed/frozen** trong PP/DS không được tự ý dịch chuyển khi thử tối ưu hóa; phải kiểm tra trạng thái cố định và thẩm quyền thay đổi.

## 5. Thiết lập resource/calendar và kiểm tra trên SAP PP/DS

### 5.1. Công suất phải là công suất hữu hạn đúng resource

Kiểm tra trên resource **MX-01**:

1. Resource type và khả năng xử lý: **một hoạt động chính tại một thời điểm**.
2. **Capacity calendar** dùng ca 08:00–17:00 ngày 22/06/2026; lịch ngày lễ/ngoại lệ nếu có phải không làm thay đổi dữ kiện mẫu.
3. Khoảng **resource downtime 12:00–13:00** được gắn đúng ngày và trạng thái hiệu lực.
4. **Time zone và đơn vị thời gian** được hiển thị đúng; tránh đổi 12:00 giờ Việt Nam thành giờ server khác.
5. Setup nằm trên chính MX-01 và **có tiêu hao capacity**, không chỉ là ghi chú về thay đổi sản phẩm.
6. Chế độ **finite scheduling** đang được dùng trong phép thử; nếu chạy heuristic cho lịch vô hạn thì phải kiểm chứng bước ràng buộc finite riêng.

Một planning board hiển thị các thanh không chồng nhau **chưa đủ** chứng minh downtime đã được áp vào capacity calculation. Cần xem capacity profile, available intervals và lịch chi tiết sau khi resolve các ngoại lệ calendar.

### 5.2. Cấu trúc dữ liệu sản xuất phải cho ra đúng thời lượng

Trong PP/DS, tùy thiết kế, durations có thể xuất phát từ công đoạn trong **routing/PDS**, resource mode, công thức thời gian, lot size và quantity. Bài giả định **A = 4 giờ**, **B = 3 giờ** trên một MX-01, không có thao tác song song.

| Kiểm tra | Vì sao cần thiết |
|---|---|
| Product–location và production version/PDS | Xác định cấu trúc sản xuất đúng plant và ngày |
| Operation/activity và mode | Đúng resource MX-01 thay vì máy khác |
| Processing time, fixed/variable duration | Thời lượng A/B đúng **4h/3h** ở quantity được chọn |
| Operation relationship | Không cho một công đoạn bắt đầu trước khi điều kiện liên quan được đáp ứng |
| Order availability/release/fixed flag | Không lập lịch trước khi ready hoặc di chuyển lệnh bị khóa |
| Setup group/key | Nhận diện trạng thái sản phẩm trước và sau đổi |

Nếu hệ thống tính B thành **2 giờ 45 phút** vì formula hoặc base quantity khác, cần điều tra **master/calculation logic**, không ép thanh lịch về 3 giờ bằng cách sửa start time thủ công mà không giải thích.

### 5.3. Setup time giữa A và B

PP/DS có thể sử dụng **setup group/keys** và **setup matrix** để tính thời gian hoặc chi phí chuyển đổi tùy trình tự sản phẩm. Ở NM-06, quy tắc cho trước là **chuyển giữa hai sản phẩm cần 1 giờ liên tục**, chiếm MX-01.

| Chuyển đổi (minh họa) | Thời gian setup trong bài | Lưu ý |
|---|---:|---|
| Trạng thái sẵn sàng đầu ca → A | **0 giờ bổ sung theo giả định đã sẵn sàng** | Không tự cộng setup đầu ca khi đề bài không nêu |
| **A → B** | **1 giờ** | Phải nằm trọn trong một khoảng resource khả dụng |
| **B → A** | **1 giờ** khi dùng giả định đổi sản phẩm như nhau | Nếu cấu hình thực có setup matrix bất đối xứng, phải dùng số liệu thật |
| Cùng sản phẩm → cùng sản phẩm | Không có tình huống cần tính ở NM-06 | Không suy diễn rule mặc định của hệ thống |

Trong hệ thống thật, có thể có **setup time** và **setup cost** riêng, phụ thuộc loại máy, setup key và thứ tự. Không nhầm **setup cost** với **số giờ máy**; nếu thiếu một dòng trong setup matrix, kết quả có thể là fallback, warning hoặc lỗi theo thiết kế, không mặc định bằng 0.

## 6. Kiểm chứng lịch khả thi A trước, B sau

### 6.1. Tính từng khoảng theo ràng buộc

**Bước 1: A phải xong trước hoặc đúng 12:00.** A cần 4 giờ liên tục, máy sẵn sàng từ **08:00**; buổi sáng chỉ có một đoạn liên tục **08:00–12:00** dài đúng 4 giờ. Do đó:

~~~text
A start  = 08:00
A end    = 12:00
A due    = 12:00
A late   = max(0, end - due) = 0 phút
~~~

**Bước 2: không dùng khoảng 12:00–13:00.** MX-01 dừng bảo trì theo lịch đã duyệt, không thực hiện A, B hoặc setup trong giờ này.

**Bước 3: setup A→B là 1 giờ liên tục.** Khoảng khả dụng sớm nhất sau bảo trì là **13:00–14:00**.

**Bước 4: B cần 3 giờ liên tục.** B chạy **14:00–17:00**, kết thúc đúng hạn:

~~~text
B start  = 14:00
B end    = 17:00
B due    = 17:00
B late   = 0 phút
~~~

### 6.2. Bảng lịch nghiệm thu

| Hoạt động | Bắt đầu 22/06/2026 | Kết thúc | Thời lượng | Trạng thái capacity |
|---|---|---|---:|---|
| **A – gia công sản phẩm A** | **08:00** | **12:00** | **4 giờ** | Occupied MX-01 |
| **Bảo trì MX-01** | **12:00** | **13:00** | **1 giờ** | Unavailable MX-01 |
| **Setup A → B** | **13:00** | **14:00** | **1 giờ** | Occupied MX-01 |
| **B – gia công sản phẩm B** | **14:00** | **17:00** | **3 giờ** | Occupied MX-01 |

~~~mermaid
gantt
    title NM01 / MX-01 — lịch khả thi ngày 22/06/2026 (giờ Việt Nam)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section MX-01
    Sản xuất A          :a, 2026-06-22 08:00, 4h
    Dừng bảo trì        :crit, maint, 2026-06-22 12:00, 1h
    Setup A sang B      :setup, 2026-06-22 13:00, 1h
    Sản xuất B          :b, 2026-06-22 14:00, 3h
~~~

**Kết luận về lịch chuẩn:** A xong đúng **12:00**, B xong đúng **17:00**, không có overlap, không cắt operation, không sử dụng downtime và **không còn slack** trong ca đã trừ bảo trì. Đây là **lịch đạt điều kiện** của nhánh NM-06.

### 6.3. Đừng đếm downtime như setup

Hai khoảng **12:00–13:00 bảo trì** và **13:00–14:00 setup** là **hai mục đích riêng**. Nếu báo cáo planning board tự tính 12:00–13:00 vừa là maintenance vừa là setup thì đã **dùng cùng một giờ cho hai yêu cầu**, trái giả định của bài. Có thể thực tế một số bước vệ sinh/đổi khuôn diễn ra trong thời gian ngừng sản xuất nếu được phép, nhưng **không có giả định đó ở NM-06**.

## 7. Chứng minh tại sao đảo thứ tự B → A không đạt hạn

Nếu cho B chạy trước, B có thể sử dụng **08:00–11:00** (3 giờ), sau đó cần **1 giờ đổi sang A**. Với giả định setup hai chiều là 1 giờ và không phải dừng:

| Hoạt động sau đảo thứ tự | Khung thời gian có thể xếp | Hạn liên quan |
|---|---|---|
| B | **08:00–11:00** | B hoàn thành trước hạn 17:00 |
| Setup B → A | **11:00–12:00** | Setup liên tục, không overlap bảo trì |
| Bảo trì | **12:00–13:00** | MX-01 không khả dụng |
| A | **13:00–17:00** | **A trễ so với hạn 12:00** |

~~~text
A earliest finish khi B trước = 17:00
A due                          = 12:00
A tardiness                    = 5 giờ
~~~

Đây là một lịch **không trùng capacity** nhưng **không đạt hạn A**. Nếu setup B→A trong hệ thống thực tế có thời gian khác, cần thay tính toán; song **A vẫn không thể hoàn thành đúng 12:00 khi B chiếm 08:00–11:00 và A cần 4 giờ liên tục trước hạn**. Trong bài tập, đảo thứ tự là **phương án bị loại về mặt mục tiêu giao đúng hạn**, không phải lỗi arithmetic.

### 7.1. Lập lịch hữu hạn không bảo đảm tất cả lệnh đúng hạn

Một solver hoặc heuristic có thể tìm **một lịch không overload** nhưng vẫn giao trễ nếu không tồn tại lịch đáp ứng tất cả due dates. Vì vậy cần kiểm tra đồng thời:

- **Capacity feasibility:** không overlap, không dùng ngày nghỉ/downtime, đúng processing/setup durations.
- **Material/process feasibility:** lệnh sẵn sàng, relationships/PDS phù hợp.
- **Due-date feasibility:** completion time của **từng lệnh** không muộn hơn due date.
- **Business approval:** nếu chỉ có lịch trễ, phải có xác nhận của planning/sales và thông báo ảnh hưởng giao hàng.

Tô thanh lịch thành màu “không overload” **không phải bằng chứng A đã đúng hạn**.

## 8. Dừng thêm 30 phút: thiếu công suất như thế nào?

Nhánh NM-06 cho một thay đổi: **dừng máy thêm 30 phút ngay sau 13:00**. Để khớp dữ kiện bài, xem downtime bổ sung là **13:00–13:30**, sau khoảng bảo trì cũ 12:00–13:00. A vẫn cố định **08:00–12:00**.

### 8.1. Công suất còn lại và thời điểm sớm nhất

~~~text
Khả dụng ban đầu sau bảo trì: 13:00–17:00 = 4 giờ
Dừng thêm:                   13:00–13:30 = 0,5 giờ
Khả dụng còn lại tới 17:00:  13:30–17:00 = 3,5 giờ

Nhu cầu sau A: setup 1 giờ + B 3 giờ = 4 giờ
Thiếu công suất trước 17:00          = 4 - 3,5 = 0,5 giờ
~~~

Giữ yêu cầu **setup liên tục trước khi B chạy liên tục**:

| Hoạt động | Sau dừng thêm 30 phút | Thời lượng |
|---|---|---:|
| A | 08:00–12:00 | 4h |
| Dừng bảo trì theo kế hoạch | 12:00–13:00 | 1h |
| **Dừng bổ sung** | **13:00–13:30** | **0,5h** |
| Setup A→B | **13:30–14:30** | **1h** |
| B | **14:30–17:30** | **3h** |

B kết thúc sớm nhất **17:30** nếu được **duyệt kéo dài khả dụng máy/ca làm đến 17:30** và các điều kiện lao động, nguyên vật liệu, operator và bảo trì đáp ứng. **Không được tự động coi 17:30 là lịch hợp lệ trong ca gốc**, vì ca được duyệt trước đó kết thúc lúc 17:00.

### 8.2. Hai nhánh quyết định

| Tình huống | Phương án xử lý | Kết quả và trách nhiệm |
|---|---|---|
| **Tăng ca 30 phút được duyệt** | Mở thêm capacity hợp lệ đến 17:30, giữ A 08:00–12:00, setup 13:30–14:30, B 14:30–17:30 | B **trễ hạn gốc 30 phút** nếu hạn vẫn 17:00; xác nhận điều chỉnh/khách chấp thuận nếu cần |
| **Không có phê duyệt tăng ca** | Không kéo B qua 17:00 nếu yêu cầu activity 3 giờ liên tục; chuyển B sang **ca khả dụng tiếp theo** | B không hoàn thành trong ca 22/06; planner cần **báo lại ngày giao**, không tự đặt giờ ca kế tiếp khi đề bài chưa cho |

**Chi tiết quan trọng:** Một hoạt động B cần **3 giờ liên tục**; đoạn **14:30–17:00 chỉ dài 2,5 giờ**. Nếu hệ thống xếp B 14:30–17:00 rồi “nối 30 phút” sang ca sau, lịch đó **không đạt giả định không cắt operation**. Chỉ khi process thực tế cho phép interruption/resume và test case được đổi chính thức mới có thể xem xét lịch như vậy.

### 8.3. Phân biệt lỗi lịch với quyết định kinh doanh

Nếu software đề xuất kết thúc **17:30** sau downtime bổ sung, nó có thể là **gợi ý dự báo**; không tự động có quyền mở capacity overtime. Phải kiểm tra **calendar version đã được thay, approval tăng ca, thông báo due-date deviation và log rescheduling**. Việc “optimizer ra một phương án” **không tương đương business đã đồng ý lịch trễ**.

## 9. Lệnh gấp 60 phút: vì sao không thể chèn vào buổi sáng?

Trong nhánh thực hành, **A đã cố định** chạy **08:00–12:00**. Xuất hiện một lệnh gấp **60 phút** và có đề xuất chèn lệnh này vào chính khoảng **08:00–12:00**.

Giả sử lệnh gấp cũng cần MX-01 và không được chạy song song với A. Khi đó:

~~~text
Capacity buổi sáng 08:00–12:00 = 4 giờ
A cố định                     = 4 giờ
Capacity còn trống             = 0 giờ
Lệnh gấp cần                   = 1 giờ
=> Không có khe 60 phút để chèn.
~~~

Trong cả ca không có dừng bổ sung, nhu cầu tải khi thêm lệnh gấp là:

~~~text
A 4h + setup A→B 1h + B 3h + urgent 1h = 9h
Available capacity trong ca           = 8h
Thiếu tối thiểu                        = 1h
~~~

Con số **9 giờ** chưa tính setup khác có thể phát sinh do lệnh gấp chuyển thêm sản phẩm. Nếu lệnh gấp là **một sản phẩm thứ ba** có thêm setup riêng, yêu cầu công suất có thể **cao hơn 9 giờ**; đề bài chưa cho nên **không tự bịa thời gian setup mới**.

Các phương án xử lý cần được đánh giá và phê duyệt:

1. **Tăng công suất thực:** tăng ca, huy động một resource khác có **PDS/mode và qualification** phù hợp, hoặc chuyển lệnh sang ca khác.
2. **Đổi ưu tiên/đổi hạn:** chỉ khi nghiệp vụ chấp nhận A hoặc B trễ, và người có thẩm quyền duyệt.
3. **Chuyển lệnh gấp sang lịch khác:** cần kiểm tra material, routing, setup, machine compatibility và due date.
4. **Thương lượng lại ngày giao** khi không có năng lực thay thế.

**Không** đặt lệnh gấp chồng lên A, gỡ fixed flag của A khi chưa được phép, rút thời gian A từ 4 xuống 3 giờ không có bằng chứng hoặc giả định setup “miễn phí”.

## 10. Liên kết với bảo trì: trạng thái PM không tự là downtime PP/DS

Trong nhánh bảo trì của bộ thực hành **nha-may**, thiết bị **EQ-01** đặt tại **FL-01** có ngưỡng bảo dưỡng **2.000 giờ**. Lần đo trước là **1.995 giờ**. Số đo thực tế **2.001 giờ tại 16:00 ngày 21/06** được **nhập bù lúc 08:00 ngày 22/06**; lượt kiểm tra **cuối ngày 21/06** chỉ thấy 1.995, còn lượt kiểm tra **08:15 ngày 22/06** thấy thiết bị đã đến hạn. Khoảng bảo trì được duyệt cho ngày 22/06 là **12:00–13:00**.

| Dữ liệu thời gian | Mốc | Ý nghĩa |
|---|---|---|
| **Measurement timestamp** | **16:00, 21/06/2026** | Thời điểm thiết bị thực sự đạt số đo 2.001 |
| **Entry/system posting timestamp** | **08:00, 22/06/2026** | Thời điểm số đo mới có trong hệ thống theo dữ kiện |
| **Condition/evaluation time** | **08:15, 22/06/2026** | Lượt kiểm tra thấy vượt ngưỡng 2.000 |
| **Approved maintenance window** | **12:00–13:00, 22/06/2026** | Khoảng dừng máy phải được bảo vệ trong lịch |

### 10.1. Ba câu hỏi tích hợp cần được trả lời

1. **Thiết bị EQ-01 có thực sự là thiết bị làm MX-01 ngừng sản xuất không?** Xác minh liên kết equipment–functional location–work center/resource; **không suy ra chỉ từ tên mã**.
2. **PM notification/order có tạo một downtime PP/DS có hiệu lực không?** Một thông báo đến hạn không mặc định tự đóng capacity; cách truyền maintenance downtime phụ thuộc thiết kế EAM/PM–PP/DS và trạng thái phê duyệt.
3. **Resource calendar/planning board đã phản ánh đúng 12:00–13:00 chưa?** Cần thấy unavailable interval thực sự trên MX-01 và kết quả re-schedule phù hợp.

Nếu PP/DS chưa nhận khoảng dừng dù PM đã có lệnh, lỗi có thể nằm ở **master-data linkage, setup tích hợp, trạng thái order, scheduling handover hoặc thao tác cập nhật calendar**, không nên gán ngay là lỗi thuật toán xếp lịch.

### 10.2. Dữ liệu đến trễ cần được kiểm soát

Ở lượt kiểm tra **cuối 21/06**, hệ thống còn thấy **1.995 giờ**; đây là số đã ghi trong hệ thống tại thời điểm kiểm tra, không chứng minh máy chưa vượt ngưỡng về mặt vật lý. Lượt **08:15 ngày 22/06** nhìn thấy **2.001 giờ** và phải kiểm tra trạng thái lịch bảo trì.

Nếu một kế hoạch PP/DS được tạo trước khi số đo được nhập bù, cần:

- Xác định kế hoạch đã có **downtime 12:00–13:00** từ nguồn phê duyệt khác chưa.
- Nếu chưa có, cập nhật lịch resource hoặc đồng bộ bảo trì **qua cơ chế chính thức**, sau đó chạy **re-scheduling** và so ảnh chụp trước/sau.
- Đánh giá lệnh đang chạy lúc 08:00–08:15 và những lệnh fixed; không tự gián đoạn A vì một timestamp đến trễ nếu bảo trì đã được chốt trưa.
- Ghi **measurement time, entry time, evaluation time** riêng trong audit log.

**Giới hạn phạm vi:** Nhánh bảo trì có thể có phiếu BT-22, lệnh PM-22 và chi phí riêng. Chi phí bảo trì **không được cộng vào tải giờ A/B hay chi phí lệnh sản xuất khác** chỉ để so lịch MX-01. Với bài này, chỉ lấy **trạng thái downtime đã phê duyệt và mốc nhận diện** làm bằng chứng kiểm tra capacity.

## 11. Kiểm tra cấu hình và kết quả trong SAP

Một quy trình kiểm chứng nên được thiết kế theo **môi trường/release thực tế**, sử dụng màn hình PP/DS resource, detailed scheduling planning board, order details và logs/alerts có sẵn. Trong các hệ thống SAP có thể gặp **DS Planning Board**, **Product View**, các thao tác heuristic/optimizer, master của **resource/PDS**, ứng dụng Fiori liên quan hoặc giao diện tương đương. Không giả định tên t-code giống nhau trong SAP APO PP/DS và embedded PP/DS.

### Bước 1. Xác định resource và lịch ca

Mở resource MX-01 tại plant NM01 cho **22/06/2026**:

- Kiểm tra **calendar interval 08:00–17:00** và đúng time zone.
- Kiểm tra **downtime 12:00–13:00** thực sự làm capacity = 0.
- Kiểm tra **resource capacity = 1** cho loại hoạt động được lịch hóa.
- Kiểm tra các exception: holiday, overtime, shift substitution, resource-down periods.
- Ghi **calendar/version/source** để so sau khi có thay đổi.

### Bước 2. Xác định activity của A và B

Mở planned/production orders và cấu trúc liên quan:

- A: activity **4 giờ**, due **12:00**, ready từ đầu ca, resource **MX-01**.
- B: activity **3 giờ**, due **17:00**, ready từ đầu ca, resource **MX-01**.
- Operation/activity phải **chạy liên tục**, không có split; kiểm tra PDS/mode và quan hệ.
- Xác định **fixed flag**, scheduling status và những thao tác planner được phép.

**Không dùng chỉ một số “giờ công” trên order làm bằng chứng** nếu công thức time calculation trong resource đang tạo duration khác. Cần so exact start/end/processing time của activity thực tế.

### Bước 3. Kiểm tra setup selection

Xem **setup group/key** trước A và sau A, setup matrix hoặc quy tắc tương đương. Tại transition **A→B**, expected là **1 giờ setup** chiếm resource. Nếu planning board cho B bắt đầu **13:00**, kiểm tra có phải hệ thống **bỏ setup**, cho setup chồng lên maintenance, hoặc dùng alternative mode khác không.

Nếu setup được hệ thống tính **11:00–12:00** khi A đang 08:00–12:00, đó cũng là overlap trong bài toán một resource. Thay đổi setup logic cần regression tests cho thứ tự B→A và các sản phẩm khác liên quan.

### Bước 4. Chạy hoặc kiểm tra finite scheduling

Với lịch dự kiến, kiểm tra:

| Ràng buộc | Expected | Bằng chứng |
|---|---|---|
| A đủ 4 giờ liên tục | **08:00–12:00** | Order/activity detail |
| Bảo trì không bị sử dụng | **12:00–13:00** | Resource capacity profile/downtime |
| Setup 1 giờ liên tục | **13:00–14:00** | Setup activity and sequence |
| B đủ 3 giờ liên tục | **14:00–17:00** | Order/activity detail |
| Không overlap trên MX-01 | **0 phút overlap** | Planning board/capacity evaluation |
| Due dates | A ≤ 12:00; B ≤ 17:00 | Tardiness/alert report |
| Capacity utilization | **8/8 giờ khả dụng = 100%** | Tổng tải và capacity after downtime |

Chỉ khi tất cả đạt mới công nhận lịch **feasible and on-time** theo dữ kiện bài.

### Bước 5. Kiểm tra thay đổi tình huống

Chạy ba bản sao kiểm thử riêng:

1. **Đảo thứ tự B→A:** đảm bảo thấy cảnh báo **A trễ**, không chỉ kiểm capacity.
2. **Dừng thêm 13:00–13:30:** nếu overtime được duyệt, thấy **setup 13:30–14:30, B 14:30–17:30**; nếu không, B chuyển ca hợp lệ tiếp theo và cần xử lý due date.
3. **Lệnh gấp 60 phút:** A vẫn cố định 08:00–12:00; phát hiện **không có chỗ** để chèn cùng resource mà không đổi điều kiện.

Không chạy ba thử nghiệm trên **cùng một bản lệnh** rồi cộng dồn downtime, setup hay số giờ của các nhánh; phải khôi phục baseline giữa các test.

### Bước 6. Đối chiếu với PP, PM, MM và thực hiện

| Nguồn | Khóa/bằng chứng | Nội dung đối chiếu |
|---|---|---|
| **PP/DS** | Resource MX-01, order/activity, calendar, setup, schedule version | Start/end, finite load, downtime, tardiness |
| **PP/ERP** | Production order, operation, status, confirmations | Order mà PP/DS lên lịch có đúng đối tượng đã release/fixed và actual start/end? |
| **PM/EAM** | EQ-01, FL-01, measurement, BT-22/PM-22 khi liên quan, maintenance window | Vì sao dừng 12:00–13:00, khi nào phát hiện đến hạn, đã phê duyệt chưa? |
| **MM/Inventory** | Material availability và goods movements nếu luồng sử dụng | Có thật sự đủ nguyên vật liệu để bắt đầu; không quy lỗi shortage thành capacity overload |
| **Business/SD** | Due date, order priority, delivery commitment | B có trễ hạn 30 phút hay phải dời ca; ai chấp nhận? |

Đối chiếu **lịch dự kiến** với **thời điểm xác nhận thực tế** khi ca kết thúc, nhưng không suy rằng planned activities tự động tạo goods issue, goods receipt hoặc chi phí FI. Các chứng từ MM/FI/CO phụ thuộc nghiệp vụ confirmation, GI/GR và cấu hình đã triển khai.

## 12. Phân loại sai lệch khi lịch trên hệ thống khác kỳ vọng

| Triệu chứng | Nguyên nhân cần xét | Kiểm chứng trước khi sửa |
|---|---|---|
| PP/DS xếp B **13:00–16:00** sau A | Bỏ qua setup, setup chuyển vào giờ bảo trì hoặc rule chọn sai | Setup matrix/key, activity, downtime, finite settings |
| Máy hiển thị khả dụng **12:00–13:00** | Khoảng bảo trì chưa cập nhật vào calendar/resource | Resource downtime, PM→PP/DS linkage, snapshot/version |
| A và B cùng chạy **10:00–11:00** | Resource capacity khai báo >1, infinite scheduling hoặc mode dùng máy khác | Capacity category, finite flag, modes/resources |
| A được chia **08:00–10:00 + 13:00–15:00** | Hệ thống cho phép interruptible operation hoặc quy tắc scheduling khác bài | Activity scheduling settings, operation relationships |
| B bắt đầu 14:00 nhưng kết thúc **16:30** | Processing duration khác 3h do formula, UoM/quantity hoặc mode | PDS, operation quantity/duration, calendar |
| B tự chạy tới **17:30** khi chưa xin tăng ca | Planner/optimizer cho overtime hoặc không giới hạn cuối ca | Overtime/capacity variant, authorization, alerts |
| Có maintenance notification nhưng PP/DS không chặn giờ máy | Chưa truyền hiệu lực downtime hoặc equipment không gắn đúng resource | PM object linkage, window approval, integration status |
| Lệnh gấp được chèn vào 08:00–12:00 khi A fixed | Fixed flag không được tôn trọng, capacity bị đếm song song hoặc change đã được phép | Order fixing, resource constraint, audit changes |
| B bị đẩy sang ngày sau dù không có downtime mới | Priority, alternative setup, resource outage hoặc finite heuristic choice | Capacity profile, order priorities, rescheduling logs |
| Planning board đúng nhưng thực tế trễ | Vật tư, operator, QM, sự cố máy, confirmation đến muộn | Actual confirmations, stock, production/maintenance execution |
| Giờ hiển thị lệch 7 tiếng | Múi giờ server/user/calendar không nhất quán | Time zone metadata, planning board settings, timestamp conversion |
| Sau sửa calendar, order không đổi | Fixed order, scheduling horizon, task chưa chạy hoặc dữ liệu chưa đồng bộ | Order status, rescheduling log, planning version |

**Cấu hình không nhất thiết là nguyên nhân duy nhất.** Nếu B thiếu vật tư dù MX-01 rảnh, đây là **material readiness problem**; nếu production order chưa release, đây có thể là **sequence/status**; nếu PM downtime chưa sang PP/DS thì cần xét **integration**. Ghi rõ triệu chứng, giả thuyết và bằng chứng thực tế.

## 13. Mẫu thuật toán kiểm tra ràng buộc và nghiệm thu

Mục tiêu không phải viết một bộ optimizer mới mà là có **logic độc lập để bắt lỗi mô hình hoặc thao tác lập lịch**.

~~~text
Input:
  date = 2026-06-22, timezone = Asia/Ho_Chi_Minh
  MX-01 available = [08:00,12:00), [13:00,17:00)
  MX-01 capacity = 1
  A duration = 4h, due = 12:00, continuous
  B duration = 3h, due = 17:00, continuous
  Setup(A,B) = 1h, continuous
  A and B initially ready

Validation for any proposed sequence:
  1. Every activity is inside an available interval.
  2. No two activities occupy MX-01 at the same time.
  3. Operation durations and setup durations are exact.
  4. Continuous operations/setups are not split.
  5. Setup occurs after predecessor and before successor.
  6. Fixed orders are not moved without approval.
  7. Due date/tardiness is recorded for each order.

Expected baseline:
  A [08:00,12:00)
  Maintenance [12:00,13:00)
  Setup [13:00,14:00)
  B [14:00,17:00)
  Overlap = 0; A late = 0; B late = 0
  Occupied available hours = 8; Free hours = 0
~~~

Các bước trên là **pseudocode kiểm thử**, không phải câu lệnh SAP. Một hệ thống có nhiều resource, calendars, secondary capacities hoặc alternate modes sẽ cần **thêm ràng buộc và business rules tương ứng**.

### 13.1. Bộ chỉ tiêu so với kỳ vọng

| Chỉ tiêu | Công thức | Baseline NM-06 |
|---|---|---:|
| Ca danh nghĩa | End of shift − start of shift | **9 giờ** |
| Downtime | Tổng khoảng không thể dùng máy trong ca | **1 giờ** |
| Available machine hours | 9 − 1 | **8 giờ** |
| Processing hours | A + B = 4 + 3 | **7 giờ** |
| Setup hours | A→B = 1 | **1 giờ** |
| Required finite load | 7 + 1 | **8 giờ** |
| Free capacity | 8 − 8 | **0 giờ** |
| Utilization | 8 / 8 | **100%** |
| A tardiness | max(0, 12:00 − 12:00) | **0 phút** |
| B tardiness | max(0, 17:00 − 17:00) | **0 phút** |

Khi dừng thêm **30 phút**, available hours **7,5**, required finite load **8**, thiếu **0,5 giờ** trước 17:00. Không gọi **utilization 8/7,5 = 106,67%** là một lịch khả thi: đó là **dấu hiệu overload** nếu cố gắng nhét toàn bộ tải vào ca gốc.

## 14. Bộ kiểm thử dương, âm và kiểm thử thay đổi lịch

| ID | Tình huống | Kỳ vọng quan sát | Kết quả theo dữ kiện |
|---|---|---|---|
| **SCH-P01** | A trước, setup sau bảo trì, B sau setup | Không overlap; đúng 4h/1h/3h, A≤12, B≤17 | **PASS** |
| **SCH-N01** | B trước, A sau | A không thể hoàn thành trước 12:00 | **FAIL về hạn A** |
| **SCH-N02** | Cố đặt setup vào 12:00–13:00 | Downtime không được dùng làm setup | **REJECT** theo quy tắc |
| **SCH-N03** | B bắt đầu 13:00 ngay sau bảo trì, không có setup | Thiếu 1 giờ chuyển đổi | **REJECT** |
| **SCH-N04** | Lập lịch A/B chạy song song | Vi phạm capacity = 1 | **REJECT** |
| **SCH-C01** | Dừng thêm 13:00–13:30, có phê duyệt tăng ca đến 17:30 | Setup 13:30–14:30, B 14:30–17:30; ghi B trễ 30 phút so với hạn gốc | **CONDITIONAL** |
| **SCH-C02** | Dừng thêm 13:00–13:30, không cho tăng ca | B sang ca khả dụng tiếp, báo lại ngày giao | **REPLAN** |
| **SCH-U01** | Chèn lệnh gấp 60 phút vào 08:00–12:00 khi A fixed | Không được chiếm chỗ của A | **REJECT** |
| **SCH-I01** | PM đến hạn được phát hiện 08:15 ngày 22/06 | Downtime đã duyệt 12:00–13:00 được áp trên resource thực sự liên quan | **CẦN VERIFY LINKAGE** |

**Quy ước PASS/FAIL:** Một *negative test* bị hệ thống chặn đúng như yêu cầu là **PASS đối với kiểm soát**. Tên **REJECT** trong bảng là expected behavior của lịch đề xuất, không có nghĩa phần mềm SAP bị lỗi.

### 14.1. Chỉ thay một biến khi tái lập sai lệch

- Chạy **SCH-P01** làm baseline; lưu order IDs, resource calendar, PDS/setup rule và timestamp.
- Tách các bản sao kiểm thử cho **SCH-N01**, **SCH-C01**, **SCH-C02**, **SCH-U01**; tránh làm bẩn baseline bằng các thay đổi liên tiếp.
- Khi thay downtime hoặc ca làm, ghi **before/after version** và người duyệt.
- Khi hệ thống đã có actual confirmations, không tự sửa lại lịch quá khứ như một lệnh chưa bắt đầu; thực hiện **rescheduling từ trạng thái thực tế** theo quy trình.
- Không nhân đôi một lệnh sản xuất khi muốn xem lịch thay thế; dùng công cụ simulation/versioning hoặc bản sao được phép.

## 15. Bài thực hành: kiểm tra lịch MX-01 và quyết định xử lý chậm

### Đề bài

Sử dụng nhánh **“Lập lịch hữu hạn và bảo trì”** trong **PRACTICE_CONTEXT_ID=nha-may, NM-06**, tại nhà máy **NM01**, ngày **22/06/2026**, giờ Việt Nam. Các nhánh lắp ráp MO-06, mẻ ME-20 và chi phí bảo trì được kiểm tra riêng, **không dùng số lượng hoặc chi phí của chúng** để tính tải máy ở bài này.

Một máy **MX-01** có ca **08:00–17:00**, dừng bảo trì được duyệt **12:00–13:00**, không chạy hai công việc song song. Lệnh **A** cần **4 giờ liên tục**, hạn **12:00**; lệnh **B** cần **3 giờ liên tục**, hạn **17:00**. **Đổi giữa hai sản phẩm cần 1 giờ liên tục**, sử dụng MX-01. Máy sẵn cho cả hai lệnh từ đầu ca. Giả định không có setup ban đầu cần thêm và không có gián đoạn ngoài các tình huống nêu.

Trong nhánh kiểm tra bảo trì, thiết bị **EQ-01** ở **FL-01** có ngưỡng **2.000 giờ**, số đo cũ **1.995**; số đo **2.001 tại 16:00 ngày 21/06** được nhập **08:00 ngày 22/06**, lượt kiểm tra **08:15 ngày 22/06** thấy đã đến hạn. Phải xác minh liên kết bảo trì tới downtime của resource MX-01, **không mặc định thiết bị và resource là một đối tượng**.

**Yêu cầu:**

1. Tính số giờ ca danh nghĩa, giờ downtime, giờ capacity khả dụng, processing và setup. Mức sử dụng công suất dự kiến là bao nhiêu?
2. Lập lịch **A → B** có start/end cho A, maintenance, setup, B; chứng minh không overlap và đạt cả hai hạn.
3. Nếu đảo thứ tự **B → A** và dùng 1 giờ setup như bài, hãy lập một lịch finite không overlap và tính **A trễ bao nhiêu giờ**.
4. Giả sử dừng bổ sung **13:00–13:30**, A vẫn giữ 08:00–12:00. Tính thời điểm sớm nhất B hoàn tất nếu có phê duyệt tăng ca; nếu **không** được tăng ca thì xử lý thế nào?
5. Có lệnh gấp **60 phút** cần MX-01. Nếu A đã cố định 08:00–12:00, có thể chen lệnh vào sáng đó không? Cần cân nhắc phương án nào?
6. Phân biệt **measurement time**, **entry time** và **evaluation time** của EQ-01; giải thích tại sao PM đã đến hạn chưa đủ chứng minh downtime tự xuất hiện trên PP/DS.
7. Đề xuất **ít nhất sáu bằng chứng SAP** để người kiểm thử ký nghiệm thu lịch chuẩn và phương án có dừng bổ sung.

<details>
<summary><strong>Đáp án tự đối chiếu — NM-06</strong></summary>

**1. Công suất:** Ca 08:00–17:00 = **9h**; bảo trì = **1h**; resource khả dụng **8h**. Gia công **4+3=7h**, setup **1h**, tổng tải **8h**; mức tải **8/8=100%**, giờ trống **0h**.

**2. Lịch đạt:** A **08:00–12:00**, bảo trì **12:00–13:00**, setup A→B **13:00–14:00**, B **14:00–17:00**. A xong đúng hạn **12:00**, B xong đúng hạn **17:00**; không overlap, setup liên tục, downtime được bảo vệ.

**3. B trước:** B **08:00–11:00**, setup B→A **11:00–12:00**, dừng bảo trì **12:00–13:00**, A **13:00–17:00**. A kết thúc **17:00**, muộn **5 giờ** so với hạn **12:00**. Đây là lịch không trùng resource nhưng **không đạt due date**.

**4. Dừng thêm 30 phút:** Available còn **7,5h**, thiếu **0,5h** so với 8h cần. Setup **13:30–14:30**, B **14:30–17:30** nếu **tăng ca đến 17:30 được duyệt**, nhưng B vẫn trễ hạn gốc **30 phút**, cần ghi ảnh hưởng giao hàng. Nếu không duyệt tăng ca, **không cắt B 2,5h+0,5h** vì activity liên tục; chuyển B sang **ca khả dụng tiếp theo** và báo lại ngày giao. Không tự tạo giờ ca sau từ dữ liệu chưa cho.

**5. Lệnh gấp:** A đã chiếm toàn bộ **08:00–12:00**, không thể chèn lệnh gấp **1h** trong cùng resource. Tổng tải trong ca tối thiểu **9h > 8h available** (chưa tính setup phát sinh thêm). Cần tăng ca/công suất, resource thay thế hợp lệ hoặc thương lượng lại ưu tiên/hạn.

**6. PM:** Measurement **16:00 21/06/2026** với 2.001h; entry **08:00 22/06**; evaluation **08:15 22/06**. Kiểm tra ngày 21/06 trước cập nhật còn thấy 1.995. Muốn downtime có hiệu lực trên MX-01 cần xác nhận **liên kết EQ-01/FL-01 tới resource**, maintenance approval và cách đồng bộ/cập nhật calendar PP/DS; PM notification **không mặc định** tự giảm capacity.

**7. Bằng chứng:** (i) resource MX-01/capacity=1; (ii) calendar 08–17 và downtime 12–13; (iii) PDS/operations A 4h, B 3h, continuous; (iv) setup keys/matrix A→B 1h; (v) planning board/time stamps của lịch A/setup/B; (vi) due-date/tardiness report; (vii) lệnh PM/downtime approval, measurement/entry/evaluation logs; (viii) schedule version/owner và tăng ca có duyệt nếu dùng; (ix) kết quả alternative stop 13–13:30; (x) PP order status/confirmations sau ca nếu đã thực hiện.

</details>

## 16. Checklist nghiệm thu và bàn giao cho planner

- [ ] Đã khóa **PRACTICE_CONTEXT_ID=nha-may**, plant **NM01**, resource **MX-01**, ngày **22/06/2026**, múi giờ Việt Nam.
- [ ] Resource có **một đơn vị công suất**, tính finite; ca **08:00–17:00** và downtime **12:00–13:00** đúng version.
- [ ] Cả A/B được kiểm tra **ready at start**, hoạt động liên tục, due dates A=12:00 và B=17:00 không bị sửa tùy ý.
- [ ] **PDS/routing/operation/mode** cho đúng **A 4h**, **B 3h** trên resource thực tế.
- [ ] **Setup A→B = 1h liên tục** chiếm resource; không bị nạp vào giờ bảo trì hoặc chạy song song.
- [ ] Lịch baseline: **A 08–12, dừng 12–13, setup 13–14, B 14–17**, không overlap, không trễ.
- [ ] Capacity tính đúng: ca 9h, downtime 1h, available **8h**, demand **8h**, slack **0h**.
- [ ] Đảo thứ tự đã được kiểm chứng làm **A trễ**, không chỉ so utilization.
- [ ] Dừng thêm 13:00–13:30 dẫn tới **B 17:30** nếu có tăng ca hợp lệ; nếu không thì **B chuyển ca sau** và cập nhật cam kết giao.
- [ ] Lệnh gấp 60 phút **không được chèn vào 08–12** khi A fixed, không có resource song song.
- [ ] Đã truy **PM EQ-01/FL-01** theo measurement 21/06, nhập 22/06, evaluation 08:15 và xác minh downtime áp đúng MX-01.
- [ ] Thử các nhánh trên **bản sao/phiên bản riêng**, không cộng số liệu hay thay đổi baseline lẫn nhau.
- [ ] Đã lưu **planning board, capacity evaluation, setup details, downtime/calendar version, due-date alerts, order IDs và approval**.
- [ ] Thời điểm xác nhận thực tế, nếu có, được đối chiếu riêng với planned schedule; chứng từ MM/CO không bị suy ra chỉ từ biểu đồ.

**Kết luận nghiệp vụ:** Kiểm tra lịch chi tiết SAP PP/DS phải chứng minh cùng lúc **đúng ca, đúng công suất hữu hạn, đúng thời lượng không gián đoạn, đúng thời gian setup và đúng hạn**. Trong NM-06, MX-01 có **8 giờ khả dụng** sau bảo trì; A **4 giờ**, setup **1 giờ**, B **3 giờ** vừa lấp đầy 100% công suất với lịch **08–12 / 13–14 / 14–17**. Đảo thứ tự khiến A trễ; dừng thêm 30 phút buộc **B 17:30 khi có tăng ca được duyệt** hoặc **chuyển ca sau**; lệnh gấp 60 phút không có chỗ nếu A đã cố định. Người làm SAP Functional phải đối chiếu resource/calendar, setup/PDS, downtime PM, order status và business approval trước khi công nhận một lịch là khả thi.
