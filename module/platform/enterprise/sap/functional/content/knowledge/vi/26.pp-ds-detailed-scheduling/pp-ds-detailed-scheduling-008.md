# Giữ nguyên lệnh đã cố định khi đưa đơn gấp vào phần thời gian còn trống

## 1. Mục tiêu và bối cảnh SAP PP/DS

Trong **SAP Production Planning and Detailed Scheduling (PP/DS)**, một đơn hàng gấp không đương nhiên được xếp lên đầu lịch. Nếu một lệnh hoặc một operation đã **được cố định (fixed/firmed)**, việc lập lịch lại phải tôn trọng phần đã khóa và chỉ tìm **cửa sổ công suất còn khả dụng**. Khi không đủ chỗ, kết quả đúng về mặt nghiệp vụ là **báo không khả thi và đề xuất phương án có phê duyệt**, không phải dịch chuyển âm thầm lệnh đã được chốt hoặc ghi đè thời gian bảo trì.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS** của dịch vụ **SAP_FUNCTIONAL**. Nội dung kết hợp việc cấu hình và kiểm chứng kế hoạch sản xuất, nguồn lực máy, thời gian bảo trì, trạng thái lệnh, nhu cầu giao hàng và tác động liên phân hệ từ PP/DS sang PP, MM và quy trình thực tế. Trọng tâm là **giữ nguyên lịch đã cố định khi thử chen đơn gấp**, đồng thời lưu dấu vết cho quyết định thay đổi công suất hoặc thương lượng hạn giao.

### Kết quả học tập

Người học có thể:

1. Phân biệt **fixed operation/activity**, **firmed order**, **planning time fence** và trạng thái **released/confirmed**; biết chúng không thay thế nhau.
2. Xác định **phần thời gian khả dụng** trên một resource có lịch ca, thời gian ngừng máy, setup và finite capacity.
3. Tính một lịch khả thi theo **ràng buộc công suất, thứ tự, độ dài công đoạn liên tục và deadline**.
4. Thử chèn một **rush order** bằng PP/DS mà **không thay đổi các operation đã cố định**.
5. Phân tích kết quả khi không còn khoảng trống: tăng ca được duyệt, nguồn lực thay thế, chuyển sang ca sau hoặc thương lượng ngày giao.
6. Thiết kế **positive/negative UAT**, đối chiếu lịch trước–sau, kiểm tra alert và ghi nhận sự đồng ý của bộ phận sản xuất/bảo trì/kinh doanh.

### Ngữ cảnh thực hành được giao

Bài sử dụng **PRACTICE_CONTEXT id = nha-may**, tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**; phần liên quan trực tiếp là **“Lập lịch hữu hạn và bảo trì”**. Dữ liệu nhà máy giả lập **NM01, tháng 06/2026, múi giờ Việt Nam**. Nhánh lập lịch này **độc lập** với các nhánh lắp ráp, phối trộn, chất lượng và bảo trì chi phí trong cùng bộ tình huống; không cộng các số lượng hoặc chi phí của những nhánh đó vào lịch MX-01.

**Giới hạn triển khai:** SAP S/4HANA embedded PP/DS và các môi trường SAP APO PP/DS có điểm khác về đối tượng, tích hợp và giao diện. Tên thao tác, trạng thái fix, planning strategy và cách heuristic/optimizer xử lý fixed activities phụ thuộc **release, resource model và cấu hình**. Bài tập yêu cầu **kiểm chứng kết quả trên hệ thống thực**, không giả định chỉ cần đặt một checkbox là tất cả thuật toán sẽ bất biến.

## 2. Bốn loại “đã chốt” không được đánh đồng

| Khái niệm | Ý nghĩa lập lịch | Phạm vi kiểm chứng | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Fixed activity/operation trong PP/DS** | Hoạt động cụ thể được bảo vệ khỏi thay đổi thời điểm hoặc vị trí theo phạm vi fix được dùng | Resource, start/end, sequence, fixed indicator và chiến lược lập lịch | Một order có thể gồm nhiều activities; fix một activity không đồng nghĩa mọi activity của order đều bất biến |
| **Firmed planned order hoặc đối tượng kế hoạch** | Bảo vệ đề xuất cung ứng khỏi thay đổi hoặc xóa tự động trong phạm vi lập kế hoạch được thiết kế | Firming indicator, planning horizon, master data và MRP/PP/DS behavior | Firmed supply **không đảm bảo** operation đã được fix trên từng resource/time slot |
| **Released production order** | Lệnh đã được cho phép thực thi công đoạn theo quy trình PP | Order status, operation status, shop-floor execution | “REL” là trạng thái thực hiện, không tự chứng minh vị trí chi tiết đã được cố định theo PP/DS |
| **Confirmed/partially confirmed activity** | Có kết quả sản xuất thực tế được ghi nhận | Actual start/end, confirmed yield, duration và remaining activity | Không được di chuyển phần thực tế đã xảy ra để làm đẹp lịch giả định; xem remaining work độc lập |

Trong bài thực hành, câu **“Nếu A đã cố định”** có nghĩa **cửa sổ chạy A từ 08:00 đến 12:00 trên MX-01 là ràng buộc bất khả xâm phạm cho ca kiểm thử**. Không tự khẳng định lệnh B cũng đã fixed; B có thời lượng và hạn giao riêng. Nếu hệ thống cho phép dời B thì vẫn phải xét **hạn 17:00** và **phê duyệt thay đổi kế hoạch**, không tự đổi deadline chỉ vì phát sinh đơn gấp.

### 2.1. Quy tắc bảo vệ một lệnh đã fixed

Khi đánh giá các phương án:

- Giữ **resource MX-01**, **start 08:00**, **end 12:00**, thứ tự và duration **4 giờ** của A; không rút ngắn A, không ngắt A thành nhiều đoạn và không gán A chạy song song với một operation khác.
- Không đặt operation mới vào **12:00–13:00**, là cửa sổ bảo trì đã duyệt. Khoảng trống về đồ họa trên bảng lịch **không đồng nghĩa** công suất sẵn sàng nếu resource calendar đang khóa.
- Không xem một operation đã firmed hoặc fixed chỉ vì có **màu trên DS Planning Board**; phải kiểm tra đúng flag/status, strategy và kết quả rescheduling.
- Một thay đổi vào fixed activity, hạn giao hoặc downtime chỉ được cân nhắc như **kịch bản được cấp phép riêng**; không dùng làm lời giải “chen vào thời gian trống”.

## 3. Dữ liệu chính thức của nhánh lập lịch nha-may

### 3.1. Đầu vào

| Trường | Giá trị của ca NM-06 | Ý nghĩa |
| --- | --- | --- |
| Nhà máy | **NM01** | Nơi đặt resource và tổ chức lịch |
| Resource/máy | **MX-01** | Máy hữu hạn, **không chạy song song** |
| Ngày/khu vực thời gian | **22/06/2026, giờ Việt Nam** | Ngày lập lịch duy nhất đã cho |
| Ca làm việc | **08:00–17:00** | 9 giờ đồng hồ, trước khi trừ bảo trì |
| Dừng bảo trì | **12:00–13:00** | 1 giờ, resource không khả dụng |
| Lệnh A | **4 giờ**, hạn **12:00** | Trong nhánh này **đã cố định 08:00–12:00** |
| Lệnh B | **3 giờ**, hạn **17:00** | Phải hoàn thành trong ngày nếu giữ cam kết |
| Đổi sản phẩm A → B | **1 giờ liên tục** | Cần giữa A và B, không được ngắt bởi bảo trì |
| Đặc tính operations | Mỗi công đoạn chạy **liên tục** | Không chia nhỏ trong ca kiểm thử |
| Trạng thái sẵn sàng | Máy sẵn sàng cho cả hai lúc đầu | Không cộng setup đầu ca ngoài dữ kiện |
| Yêu cầu gấp bổ sung | **60 phút** | Thử xếp vào phần công suất còn trống, **không dời A** |
| Kịch bản suy giảm công suất | **Dừng thêm 30 phút sau 13:00** | Nếu duyệt tăng ca, B sớm nhất 17:30 |

Các mã A/B, MX-01 và thời gian trong bảng là dữ kiện **bắt buộc giữ nguyên**. Không tự gán thêm số đơn bán, định mức vật tư, chi phí bảo trì hoặc kỳ kế toán cho ca scheduling. Thời hạn thực tế của **đơn gấp** chưa được tình huống cung cấp, nên khi kết luận cần tách **năng lực xếp lịch** khỏi **cam kết giao hàng** của chính đơn đó.

### 3.2. Tính công suất hữu hạn trước khi kéo thả

~~~text
Thời gian ca theo đồng hồ = 17:00 - 08:00 = 9 giờ = 540 phút
Thời gian dừng bảo trì = 13:00 - 12:00 = 1 giờ = 60 phút
Công suất MX-01 khả dụng = 540 - 60 = 480 phút = 8 giờ

Lệnh A = 4 giờ = 240 phút
Đổi sản phẩm A → B = 1 giờ liên tục = 60 phút
Lệnh B = 3 giờ = 180 phút
Tổng thời lượng cần máy = 240 + 60 + 180 = 480 phút

Slack còn lại = 480 - 480 = 0 phút
Đơn gấp cần 60 phút > 0 phút còn trống → không khả thi trong ca hiện tại.
~~~

**Đây là chứng minh công suất cần, chưa đủ để chứng minh một lịch khả thi:** còn phải kiểm tra **thời điểm sẵn sàng, thứ tự A–B, thời gian đổi sản phẩm liên tục, cửa sổ bảo trì và hạn hoàn thành**. Trong ca NM-06, ta có lịch thỏa các điều kiện ấy ở mục 4. Nếu xuất hiện setup bổ sung để chạy đơn gấp (chưa được nêu trong dữ liệu), nhu cầu công suất chỉ tăng thêm; **không thể** dùng giả định “không phải setup” để lách giới hạn 0 phút slack.

## 4. Lịch nền hợp lệ trước khi thêm đơn gấp

### 4.1. Biểu diễn thời gian theo resource

| Cửa sổ | Đối tượng | Dùng công suất MX-01 | Trạng thái khi nghiệm thu |
| --- | --- | --- | --- |
| **08:00–12:00** | Lệnh **A** | **240 phút** | **Fixed**, không di chuyển |
| **12:00–13:00** | Bảo trì đã duyệt | Resource unavailable **60 phút** | Không thể chèn sản xuất |
| **13:00–14:00** | **Đổi sản phẩm A → B** | **60 phút liên tục** | Không chia qua downtime |
| **14:00–17:00** | Lệnh **B** | **180 phút** | Kết thúc đúng hạn **17:00** |

~~~mermaid
gantt
    title MX-01 — NM01 — 22/06/2026 (giờ Việt Nam)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section MX-01
    A đã cố định          :crit, 2026-06-22 08:00, 4h
    Bảo trì không khả dụng :crit, 2026-06-22 12:00, 1h
    Đổi sản phẩm A → B    :2026-06-22 13:00, 1h
    B hoàn thành đúng hạn :2026-06-22 14:00, 3h
~~~

**Lịch đạt** vì A chạy trọn 4 giờ và xong trước hoặc đúng hạn 12:00; setup A → B dùng một giờ liên tục **sau bảo trì**, không bị ngắt; B chạy trọn 3 giờ từ 14:00 và xong **17:00**. Không có phần công suất dư trước, giữa hoặc sau các hoạt động trong ca.

### 4.2. Vì sao đảo thứ tự không phải phương án cứu lịch?

Giả sử dùng resource MX-01 chạy B trước A. B cần 3 giờ và giữa B–A cần đổi sản phẩm liên tục theo ràng buộc đổi sản phẩm của ca; lệnh A vẫn phải xong **12:00**. Quan trọng hơn, **A đã fixed 08:00–12:00** trong nhánh đang kiểm thử, nên việc đưa B lên trước A **vi phạm ràng buộc fix ngay từ đầu**, không cần thử kéo thả thực tế. Ngay cả khi tạo scenario riêng để thử thứ tự B–A, kết quả của tình huống cho biết A sẽ trễ, nên cũng không là phương án chấp nhận giữ cả hai deadline.

### 4.3. Ba phép kiểm tra độc lập

| Điều kiện | Phép kiểm | Kết quả ca gốc |
| --- | --- | --- |
| **Không chồng lấn** | Không có hai hoạt động cùng chiếm resource MX-01 trong một phút | **PASS** |
| **Không dùng thời gian bảo trì** | Không operation/setup nào chồng [12:00, 13:00) | **PASS** |
| **Đúng hạn** | A end ≤12:00 và B end ≤17:00 | **PASS** |

Khi thao tác trên hệ thống, kiểm tra các giá trị **timestamp thực tế**, không chỉ nhìn trực quan thấy các thanh hình chữ nhật không chồng lên nhau. Time zone, bucket hiển thị, setup trước/sau, resource capacity utilization và các hoạt động phụ có thể khiến biểu đồ đánh lừa nếu mức zoom chưa phù hợp.

## 5. Đưa đơn gấp 60 phút vào lịch mà không động đến A

### 5.1. Luôn kiểm tra khả năng chèn trước khi tái tối ưu

Đơn gấp của nhánh NM-06 cần **60 phút công suất MX-01**. Trình tự xem xét đúng:

1. Xác nhận hoạt động **A đang fixed 08:00–12:00**, không cho heuristic/optimizer thay đổi.
2. Xác nhận downtime **12:00–13:00** đã nằm trong capacity calendar; không coi đây là thời gian trống.
3. Xác nhận setup A → B liên tục **13:00–14:00** và B **14:00–17:00** theo lịch nền.
4. Tìm **một khoảng trống liền mạch ≥60 phút** trên MX-01, đồng thời kiểm tra setup trước/sau, ngày sẵn sàng vật tư, resource qualification và thời hạn đơn gấp nếu được cung cấp sau.
5. Nếu **không có khoảng trống**, trả về **unscheduled / capacity conflict / lateness exception theo thiết lập hệ thống**, chứ không tự kéo A, cắt B hoặc phá downtime để tạo vẻ khả thi.

**Kết quả của dữ kiện gốc: không có cửa sổ trống.** Ngay cả khi giả định đơn gấp **không cần setup bổ sung** và đã đủ vật tư, ca vẫn thiếu **60 phút công suất**:

~~~text
Available = 480 phút
Committed A + setup A-B + B = 480 phút
Remaining = 0 phút
Rush order needs at least 60 phút
Shortfall >= 60 phút
~~~

Nếu đơn gấp yêu cầu thay đổi sản phẩm, còn phải tính **setup bổ sung** theo setup matrix/sequence; dữ liệu tình huống không cung cấp mặt hàng của đơn gấp, do đó **không được tự khẳng định setup bằng 0 hoặc một giờ**. Chênh công suất tối thiểu 60 phút là kết luận chắc chắn từ bộ dữ kiện.

### 5.2. Những vị trí thử chèn và lý do bị từ chối

| Cửa sổ đề xuất | Có đủ 60 phút liên tục? | Vi phạm gì? | Kết luận |
| --- | --- | --- | --- |
| **08:00–09:00** | Có về thời lượng đồng hồ | Chồng lên **A fixed 08:00–12:00** | **REJECT** |
| **11:00–12:00** | Có về thời lượng đồng hồ | Chồng lên A fixed | **REJECT** |
| **12:00–13:00** | Có về thời lượng đồng hồ | Downtime/bảo trì, **capacity = 0** | **REJECT** |
| **13:00–14:00** | Có về thời lượng đồng hồ | Chiếm setup A → B liên tục | **REJECT** nếu vẫn giữ lịch A/B đúng hạn |
| **14:00–15:00** | Có về thời lượng đồng hồ | Chồng lên B; dời B làm mất cam kết 17:00 nếu không có biện pháp bổ sung | **REJECT** theo ràng buộc hiện tại |
| **16:00–17:00** | Có về thời lượng đồng hồ | Chồng lên B | **REJECT** |
| **17:00–18:00** | Nằm **ngoài ca gốc** | Không có công suất được duyệt sau 17:00; setup của rush cũng chưa rõ | Chỉ là **đề xuất tăng ca cần kiểm chứng/phê duyệt**, không phải lịch hợp lệ hiện có |

Người lập lịch phải biết sự khác nhau giữa **“đang có khoảng trắng trên màn hình”** và **“đang có năng lực khả dụng và không vi phạm các operation khác”**. Chỉ nhìn thời lượng slot mà bỏ qua **resource availability, fixed flags, setup, capacity requirement và due date** sẽ gây hứa giao sai.

### 5.3. Không tự sửa dữ kiện để đạt kết quả

| Cách làm sai | Vì sao sai |
| --- | --- |
| Bỏ fix của A rồi chuyển A sang 09:00–13:00 | Vi phạm cam kết A và đụng khoảng bảo trì |
| Đặt rush chạy song song trên MX-01 với A hoặc B | Resource **không chạy song song** |
| Dời bảo trì 12:00–13:00 sang sau ca mà chưa duyệt | Downtime được quản lý theo kế hoạch bảo trì; không phải gap tự do |
| Chia B thành 2 giờ + 1 giờ để lách slot | Công đoạn phải **liên tục** |
| Cắt setup A → B thành hai đoạn 30 phút quanh downtime | Setup **1 giờ liên tục** |
| Giảm duration B từ 3 giờ xuống 2 giờ | Không có bằng chứng thay đổi tốc độ/năng suất |
| Thay hạn giao B 17:00 thành 18:00 rồi ghi PASS | Đã đổi yêu cầu nghiệp vụ, chưa có phê duyệt |
| Ghi rush vào resource MX-02 không được cung cấp rồi tuyên bố đủ công suất | Chưa xác nhận resource thay thế, routing, qualification và calendar |

### 5.4. Thứ tự quyết định khi không xếp được

Nếu hệ thống báo không tìm được slot, người lập lịch phải **giữ A cố định** và chuyển quyết định lên người sở hữu nguồn lực/đơn hàng. Có thể đánh giá lần lượt:

1. **Tăng công suất:** đề xuất tăng ca sau 17:00, chỉ xếp khi trưởng sản xuất phê duyệt calendar, người vận hành, setup bổ sung và hạn giao thực tế.
2. **Máy/resource thay thế:** chỉ khi được xác nhận có khả năng kỹ thuật, production version/routing và vật tư tương thích, capacity calendar còn chỗ, và quyền chuyển lệnh được duyệt.
3. **Đổi thứ tự các hoạt động chưa cố định:** có thể tạo scenario, nhưng phải kiểm soát B end ≤17:00, thời gian setup và A không đổi; với dữ liệu gốc không có 60 phút dư để xếp thêm.
4. **Tách/giao một phần đơn gấp:** chỉ nếu nghiệp vụ/đơn bán cho phép, định mức công đoạn đủ điều kiện chia và khách hàng chấp nhận; không áp dụng tự động vì tình huống chưa nêu khả năng chia.
5. **Chuyển ca và thương lượng ngày giao:** tìm ca khả dụng tiếp theo dựa trên calendar thực; thông báo lịch giao mới theo quy trình phê duyệt.

**Quan trọng:** Tình huống không cung cấp ca tiếp theo, thời hạn của rush order, resource khác hoặc quyền tăng ca. Vì thế **không thể kết luận chính xác ngày giờ hoàn thành rush**. Kết luận được bảo đảm chỉ là **không thể chèn rush 60 phút trong ca 08:00–17:00 hiện tại nếu giữ các cam kết**.

## 6. Chuẩn bị master data và các ràng buộc trước khi chạy PP/DS

### 6.1. Resource và capacity calendar

Đối với **MX-01**, cần xác minh:

| Đối tượng | Giá trị cần có trong ca kiểm thử | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Resource ID** | MX-01, thuộc phạm vi NM01 | Chọn nhầm máy và thấy capacity giả |
| **Resource category/capacity model** | Finite, **không song song** trong ca này | Xếp A và rush vào cùng giờ |
| **Working time** | 22/06/2026 **08:00–17:00** | Cho phép giờ ngoài ca |
| **Downtime** | **12:00–13:00** đã được duyệt | Lầm downtime thành available capacity |
| **Calendar/time zone** | Giờ Việt Nam, ngày/ca được ánh xạ đúng | Lệch 1 giờ hoặc khác ngày |
| **Activity duration** | A 4h, B 3h, mỗi hoạt động liên tục | Heuristic chia nhỏ hoặc giảm thời lượng |
| **Setup requirement** | **1h liên tục** để chuyển A → B | B bắt đầu trước khi setup kết thúc |
| **Fixing state** | A chiếm **08:00–12:00** và được bảo vệ | Heuristic di chuyển A |
| **Planning horizon** | Bao trùm ngày 22/06 và các ca được phép đánh giá | Kết quả “không có slot” do horizon quá hẹp |

**Không thay actual resource calendar của production chỉ để thử nghiệm.** Dùng môi trường/simulation version được cho phép, lưu ảnh chụp before/after của resource, ngày và các operation trước khi thay đổi kế hoạch.

### 6.2. Order/activity, nguồn vật tư và thời hạn

PP/DS có thể nhận order từ quy trình PP/MRP, dùng **production data structure (PDS)** hoặc mô hình nguồn cung tương ứng, routing/recipe, resource allocation, mode, quantity và lead times. Khi test, cần xác minh:

- A/B có **duration đúng 240/180 phút**, start/end và sequence chính xác, không phải chỉ có due date đúng.
- Setup A → B đã mô hình hóa bằng **setup group, setup key/matrix hoặc điều kiện tương ứng** tùy hệ thống; một giờ setup **chiếm công suất resource**.
- Fixed indicator/order constraints thật sự được **heuristic/optimizer đang dùng** tôn trọng; không chỉ có status REL bên ERP.
- Rush order, nếu được tạo, có **số lượng, vật tư, thời điểm sẵn sàng, due date và routing/resource eligibility** được người dùng cung cấp. Khi chưa có các dữ kiện này, chỉ kiểm tra được **thời lượng tối thiểu 60 phút**.
- Availability check/pegging component và receipt dates cần được kiểm riêng. Một slot trống **không bảo đảm** vật tư sẵn sàng hoặc giao hàng khả thi.

### 6.3. Phối hợp downtime với bảo trì

Trong hồ sơ **nha-may**, thiết bị **EQ-01 tại FL-01** có mốc bảo dưỡng **2.000 giờ**: số đo trước đó **1.995**, số đo **2.001 lúc 16:00 ngày 21/06/2026** được nhập bù **08:00 ngày 22/06**, và lượt kiểm tra **08:15 ngày 22/06** mới nhận diện đã đến hạn. Công việc bảo trì được bố trí vào **khoảng dừng đã duyệt 12:00–13:00 ngày 22/06**.

Khi tích hợp với PP/DS, cần phân biệt **đồng hồ/maintenance order trong EAM/PM** với **resource và downtime trên lịch PP/DS**. Chỉ khẳng định EQ-01 là MX-01 nếu master/integration mapping thực tế chứng minh; bài tập không cho phép suy diễn hai mã này là một object. Trong nhánh lập lịch, **12:00–13:00 đã là downtime của MX-01 theo đề**, nên người lập lịch phải tôn trọng dù thông tin đo được nhập trễ. Phân biệt **ngày giờ đo**, **ngày giờ nhập đo**, **thời điểm monitor chạy** và **khoảng bảo trì thực tế đã được phê duyệt**.

Không cộng chi phí phụ tùng hoặc quyết toán lệnh PM vào công suất sản xuất; bài này kiểm tra **khả dụng resource**, không tính lại cost settlement của ca bảo trì.

## 7. Quy trình thao tác kiểm thử trên PP/DS

### Bước 1 — Lưu lịch gốc và trạng thái fixed

Trên **Detailed Scheduling Planning Board (DS Planning Board)** hoặc ứng dụng lập lịch chi tiết tương đương trong landscape, lọc **plant NM01, resource MX-01, ngày 22/06/2026**. Ghi A 08:00–12:00, downtime 12:00–13:00, setup 13:00–14:00, B 14:00–17:00. Kiểm tra operation/activity ID, order, trạng thái fixed và version/scenario, kèm **timestamp chính xác**, không chỉ screenshot.

### Bước 2 — Xác nhận rule bảo vệ A

Kiểm tra **fix indicator** hoặc cơ chế tương đương ở cấp phù hợp và strategy dùng trong lần chạy heuristic/optimizer. Có thể cần **fix activity** trên DS board theo chức năng release, khác với firming của planned order. Nếu A được khai báo fixed nhưng engine vẫn di chuyển A, đó là **FAIL của thiết lập/rule đang kiểm** và phải khoanh vùng; không tiếp tục publish lịch sai.

### Bước 3 — Xác nhận finite capacity và downtime

Đọc capacity load và working times của MX-01. Bảo đảm capacity tại **12:00–13:00 = 0** và resource không cho xếp hai hoạt động cùng thời điểm. Xem setup là operation hoặc setup time nằm trong khoảng **13:00–14:00** theo representation của hệ thống. Kiểm tra **time zone = Việt Nam** và không có ca chồng dự kiến ngoài giờ.

### Bước 4 — Tạo rush order ở bản sao thử nghiệm

Nhập yêu cầu **60 phút** cho hoạt động gấp và các thuộc tính khác **nếu hệ thống cần** theo nguồn người dùng cung cấp. Không tự bịa thời hạn hoặc loại sản phẩm; nếu thiếu dữ liệu bắt buộc của order, dùng bản sao mô phỏng có giả định **ghi nhãn rõ** hoặc đánh dấu **BLOCKED** cho bước tạo chứng từ hoàn chỉnh. Mục tiêu kiểm thử chính là **khả năng xếp 60 phút lên MX-01 trong ca mà không đổi A/B/downtime**.

### Bước 5 — Chạy finite scheduling có chiến lược giữ fixed

Sử dụng thao tác tìm slot/scheduling heuristic/optimizer có hỗ trợ trong hệ thống, đặt phạm vi resource/horizon và chiến lược **respect fixed activities**, không cấp quyền phá fixed để giải bài. Trước khi xác nhận, review **proposed start/end, resource, setup, overlaps, due-date alerts và unscheduled operations**. Nếu engine tìm được slot có vẻ phù hợp, kiểm tra từng phút liệu slot thuộc ngoài ca, downtime hoặc một order khác.

### Bước 6 — Đọc kết quả, không ghi đè lịch gốc

Đối với ca gốc, expected result là **không thể xếp trọn rush 60 phút vào ca 08:00–17:00 trên MX-01 mà giữ A/B/setup và downtime**. Các hệ thống có thể biểu thị bằng **unscheduled activity**, một **alert quá tải/trễ hạn**, hoặc đề xuất đẩy operation ra ngoài horizon theo strategy; việc không thấy một alert riêng **không chứng minh đủ công suất** nếu alert profile chưa cấu hình.

### Bước 7 — Chỉ xuất bản phương án đã được duyệt

Nếu cần thay đổi công suất hoặc hạn giao, dựng **scenario riêng**, lưu so sánh trước–sau và lấy phê duyệt từ **production planner, supervisor, maintenance owner và sales/customer service** khi có tác động. Khi publish/release lịch, xác minh A vẫn fixed và **không có operation chồng**. Nếu không có phương án được duyệt, giữ bản lịch gốc và tình trạng rush là **chưa thể xếp trong ca**, không gửi cam kết giao hàng sai.

### Bước 8 — Đối chiếu lịch PP/DS với PP và thực tế

Sau khi có lịch được chấp thuận, kiểm tra thời gian/đối tượng lệnh hiển thị nhất quán tại PP/DS và nguồn PP liên quan; ghi lại status, rescheduling logs và production version. Khi shop floor xác nhận sản xuất, không tự dùng một kết quả simulation làm **actual confirmation** hoặc xuất kho vật tư. **Scheduling ≠ released production ≠ actual confirmation ≠ financial posting**.

## 8. Nhánh độc lập: dừng thêm 30 phút sau 13:00

### 8.1. Giữ nguyên A, không trộn với đơn gấp

Phần **nha-may** cung cấp một thử nghiệm **riêng**: MX-01 dừng thêm **30 phút sau 13:00** trong ngày **22/06/2026**. Tính **thời điểm kết thúc sớm nhất của B** với A vẫn fixed. Nhánh này **không tự động cộng đơn gấp 60 phút** vào lịch; hai sự kiện chưa được giao để xảy ra đồng thời.

Để đạt trường hợp sớm nhất, đặt **30 phút dừng bổ sung ngay 13:00–13:30**, sau thời gian bảo trì cố định **12:00–13:00**. Setup **A → B** vẫn phải chạy **một giờ liên tục**, nên không thể coi 30 phút setup trước dừng và 30 phút sau dừng là đã hoàn thành.

| Cửa sổ | Hoạt động | Trạng thái |
| --- | --- | --- |
| **08:00–12:00** | A | Fixed, không đổi |
| **12:00–13:00** | Bảo trì định kỳ | Resource unavailable |
| **13:00–13:30** | Dừng thêm 30 phút | Resource unavailable |
| **13:30–14:30** | Setup A → B | 60 phút liên tục |
| **14:30–17:30** | B | 180 phút liên tục, **trễ hạn 30 phút** |

~~~text
Available inside original shift = 480 - 30 = 450 phút
A + setup + B = 240 + 60 + 180 = 480 phút
Capacity shortfall = 480 - 450 = 30 phút

Earliest B finish (nếu duyệt chạy quá 17:00)
  = 13:30 + 60 phút setup + 180 phút B
  = 17:30
Lateness relative to B due at 17:00 = 30 phút
~~~

**Hai kết luận khác nhau:**

- **Có phê duyệt tăng ca và các điều kiện nguồn lực phù hợp:** Có thể lập lịch B **14:30–17:30**, nhưng hệ thống phải thể hiện thời gian làm thêm **17:00–17:30** hợp lệ; B **vẫn trễ hạn gốc 17:00 nếu chưa có cam kết giao mới**. Phê duyệt tăng ca giải quyết **công suất**, không tự sửa **due date**.
- **Không được duyệt tăng ca:** Không được ghi nhận B chạy sau 17:00; phải **chuyển B sang ca khả dụng tiếp theo theo calendar thực tế** và thông báo lại ngày/giờ giao, không bịa ra ca mới. A 08:00–12:00 vẫn giữ nguyên.

Nếu thêm downtime vào giữa một lần setup đã bắt đầu, việc setup cần thực hiện lại hay bảo lưu một phần phụ thuộc quy trình và tính liên tục; **không tự coi 17:30 là thời điểm đảm bảo** khi chi tiết dừng/setup thực tế khác. Trong bài chỉ kết luận **sớm nhất 17:30** với bố trí hợp lệ nêu trên.

### 8.2. So hai nhánh mà không cộng dồn

| Biến thể | Công suất 08:00–17:00 | Cam kết A | B sớm nhất theo dữ kiện | Xử lý |
| --- | ---: | --- | --- | --- |
| **Lịch nền** | **480 phút** | 08:00–12:00 | **17:00** | PASS nếu không có đơn gấp |
| **Rush thêm 60 phút, downtime gốc** | **480 phút**, nhu cầu tối thiểu **540 phút** | Giữ fixed | B 17:00 nếu không xếp rush | Rush không có slot; đề xuất công suất/đổi hạn |
| **Dừng thêm 30 phút, không tính rush** | **450 phút**, nhu cầu 480 phút | Giữ fixed | **17:30 với overtime** | Duyệt tăng ca hoặc chuyển B sang ca khác |

Các con số **540 phút** của rush và **450 phút** công suất của dừng bổ sung chỉ để so **những nhánh tách biệt**, không phải phép tính cho một tình huống đồng thời. Nếu có yêu cầu mô phỏng cả hai, phải khai báo **một scenario mới**, đầy đủ setup/downtime/approval và chạy lại finite scheduling, chứ không ghép kết luận từ hai phép thử.

## 9. Chẩn đoán khi hệ thống vẫn cố chen rush vào lịch

| Triệu chứng trong PP/DS | Nguyên nhân cần khảo sát | Hướng kiểm chứng |
| --- | --- | --- |
| A tự chuyển sang 09:00–13:00 khi chạy heuristic | A chưa thực sự fixed ở đúng cấp activity hoặc strategy không bảo vệ fixed | So fixed flag trước–sau, activity ID, scheduling strategy và run log |
| Hai activities cùng chiếm MX-01 | Resource không đặt finite/non-parallel, capacity model sai | Kiểm resource capacity, alternate modes và time bucket |
| Đơn gấp nằm trong 12:00–13:00 | Downtime bảo trì chưa phản ánh vào resource calendar hoặc cache/plan chưa cập nhật | So EAM downtime, approved calendar, PP/DS availability và thời điểm đồng bộ |
| Setup bị bỏ qua giữa A và B | Setup group/matrix không được áp hoặc routing/sequence sai | Kiểm mode, setup keys, planned setup vs actual sequence |
| Setup bị chia qua 12:00–13:00 | Cho phép ngắt setup sai giả định hoặc scheduling engine xử lý hoạt động khác | Kiểm continuous setup requirement và detailed scheduling parameters |
| B kết thúc 18:00 nhưng vẫn hiện “on time” | Due date/alert threshold, time zone hoặc order date khác bài | So due timestamp **17:00**, pegging và alert profile |
| Rush có vẻ được xếp trong ca dù slack 0 | Chưa chọn đủ operations/setup, resource filter khác, thời lượng sai | Cộng tổng load resource theo từng phút, kiểm operation IDs |
| “Không có slot” nhưng thực ra còn công suất trên máy khác | Alternate resource/mode chưa xem hoặc resource eligibility khác | Kiểm PDS/routing, qualification, calendar và điều kiện cho phép chuyển |
| Heuristic đặt rush ngoài ca mà không cảnh báo | Chọn strategy không giới hạn working time hoặc không cấu hình alert | Kiểm start/end, capacity availability và exception handling |
| Sau publish DS board đúng nhưng PP order khác | Đồng bộ hóa/lệnh nguồn, planning version hoặc refresh chưa hoàn tất | So cùng object/order ID và source-target timestamps |
| Operation B bị rút còn 2 giờ | Lot size, quantity, mode hoặc processing time/master data thay đổi | So dữ liệu order gốc 3h và ràng buộc thời gian |
| Sau dừng thêm 30 phút vẫn ghi B 14:00–17:00 | Downtime chưa đưa vào resource hoặc setup bị xếp chồng | So timeline 13:00–14:30 và cumulative load |
| Đổi hướng heuristic thành backward scheduling làm A bị dời | Strategy conflict với fixed constraints | Khôi phục bản sao, reapply fix rule và retest |

**Điểm kiểm soát:** Việc lập lịch không được coi là hợp lệ chỉ vì công cụ **đã trả một lịch**. Kết quả phải được kiểm độc lập về **resource, operation, timestamp, fixed status, downtime, setup, deadline, source order và business approval**.

## 10. Quy trình phê duyệt phương án xử lý đơn gấp

### 10.1. Ai quyết định điều gì?

| Vai trò | Trách nhiệm | Không tự được phép |
| --- | --- | --- |
| **PP/DS planner** | Phân tích tải máy, tạo scenario, chạy finite scheduling và phát hiện conflict | Gỡ fixed A hoặc phê duyệt tăng ca thay người vận hành |
| **Production supervisor** | Xác nhận năng lực thực thi, lịch nhân sự, overtime, khả năng đổi trình tự | Tự thay điều khoản giao khách hàng |
| **Maintenance owner (EAM/PM)** | Xác nhận downtime 12:00–13:00 và thay đổi bảo trì được cho phép | Để PP/DS xếp sản xuất vào cửa sổ bảo trì chưa hủy |
| **Sales/customer service** | Đàm phán hạn giao rush/B và xác nhận tác động tới khách | Dùng một simulation chưa duyệt để hứa lịch |
| **Material planner/MM** | Kiểm vật tư, ngày sẵn có, component pegging và khả năng cấp phát | Coi có công suất máy là đã đủ nguyên vật liệu |
| **Planning process owner** | Phê duyệt phá ràng buộc hoặc cập nhật planning policy nếu có | Thay đổi hậu kiểm mà không lưu nguồn và quyết định |

### 10.2. Cây quyết định xử lý

~~~mermaid
flowchart TD
    A["Đơn gấp cần MX-01 60 phút"] --> B["Giữ A fixed 08:00–12:00 và downtime 12:00–13:00"]
    B --> C{"Có slot hữu hạn liên tục >=60 phút và hợp lệ?"}
    C -->|"Có"| D["Kiểm setup, vật tư, hạn và quyền rồi đề xuất slot"]
    C -->|"Không, ca NM-06"| E["Ghi capacity shortfall >=60 phút"]
    E --> F{"Được duyệt tăng ca/nguồn lực thay thế?"}
    F -->|"Có"| G["Tạo scenario mới; kiểm ca, setup, B due và risk"]
    F -->|"Không"| H["Chuyển ca phù hợp hoặc đàm phán hạn giao"]
    D --> I["Kiểm A không đổi; xác minh toàn lịch"]
    G --> I
    H --> J["Không publish cam kết chưa duyệt; thông báo ngoại lệ"]
    I --> K{"Các owner phê duyệt và UAT PASS?"}
    K -->|"Có"| L["Publish/release lịch, lưu snapshot và audit"]
    K -->|"Không"| J
~~~

Trong ca gốc, **nhánh “Không có slot” là nhánh đúng**. Nếu đề xuất một phương án mới, report phải nêu rõ **phương án đó không còn là “chèn vào phần thời gian còn trống trong ca gốc”**, vì ca gốc **không có thời gian trống**.

### 10.3. Mẫu thông báo tác động

> Lịch MX-01 ngày 22/06/2026 đã phân bổ A cố định 08:00–12:00, bảo trì 12:00–13:00, đổi sản phẩm 13:00–14:00 và B 14:00–17:00. Công suất khả dụng 480 phút đã được sử dụng đủ 480 phút. Đơn gấp cần tối thiểu 60 phút nên không thể chen trong ca hiện có mà vẫn giữ các cam kết. Đề nghị duyệt nguồn lực bổ sung hoặc xác nhận ca/ngày giao mới; hiện chưa có lịch khả thi được phê duyệt cho đơn gấp.

Thông báo không đoán ngày hoàn thành của đơn gấp. Nếu có downtime thêm 30 phút trong **nhánh riêng**, ghi rõ B sớm nhất 17:30 **chỉ khi được duyệt tăng ca**; nếu không, phải chuyển sang ca tiếp theo và thông báo ngày giao theo calendar thật.

## 11. Bài thực hành độc lập và tự đối chiếu

### 11.1. Đề bài: giữ A cố định khi nhận đơn gấp

Tại nhà máy **NM01**, ngày **22/06/2026**, máy hữu hạn **MX-01** chạy ca **08:00–17:00**, dừng bảo trì **12:00–13:00**. Máy không sản xuất hai hoạt động đồng thời. **Lệnh A đã fixed 08:00–12:00**, thời lượng 4 giờ, hạn **12:00**. Lệnh **B** có thời lượng 3 giờ, hạn **17:00**. Đổi sản phẩm từ A sang B cần **1 giờ liên tục**; các công đoạn chạy liên tục. Máy sẵn sàng đầu ca.

Bộ phận kinh doanh đưa một yêu cầu **rush 60 phút** muốn dùng **công suất còn trống trong ca**, không thay đổi lệnh A. Chưa có thông tin nào cho phép dùng máy dự phòng, tăng ca, thay đổi hạn B hoặc làm rush song song.

**Yêu cầu người học:**

1. Tính thời gian ca, downtime, công suất khả dụng và tổng tải công suất của A, setup và B.
2. Vẽ timeline khả thi của lịch gốc, ghi start/end và hạn của A/B.
3. Tìm một cửa sổ **liên tục 60 phút** để chèn rush mà không dịch A, không đụng bảo trì, không làm B trễ hạn và không bỏ setup.
4. Chứng minh việc kéo rush vào **08:00–09:00**, **12:00–13:00** hoặc **13:00–14:00** có hợp lệ không.
5. Nêu những phương án xử lý và **bằng chứng/phê duyệt** cần có trước khi publish lịch mới.

### 11.2. Đáp án tự đối chiếu

| Bước | Tính toán và kết quả |
| --- | --- |
| Thời gian ca theo đồng hồ | **9 giờ = 540 phút** |
| Downtime bảo trì | **1 giờ = 60 phút** |
| Công suất khả dụng | **480 phút** |
| A fixed | **08:00–12:00, 240 phút** |
| Setup A → B | **13:00–14:00, 60 phút liên tục** |
| B | **14:00–17:00, 180 phút**, đúng hạn 17:00 |
| Tổng tải A + setup + B | **240 + 60 + 180 = 480 phút** |
| Slack | **480 − 480 = 0 phút** |
| Rush mới | Cần **≥60 phút** bổ sung, không có slot trong ca hiện tại |
| Kết luận | **Không khả thi** nếu giữ toàn bộ điều kiện; đề xuất tăng capacity hoặc thương lượng lại hạn/ca |

Các cửa sổ **08:00–09:00** và **11:00–12:00** chồng A fixed; **12:00–13:00** là bảo trì; **13:00–14:00** đã chiếm bởi setup; **14:00–17:00** đã dùng cho B. Người học không được chèn rush vào một đoạn chỉ vì nó “có đủ 60 phút trên đồng hồ”. **17:00–18:00** là **ngoài ca**, phải có phê duyệt mới được xem như một phương án; còn phải kiểm tra setup và due date của rush.

**Tiêu chí quan trọng nhất:** Bài giải **không thay đổi A 08:00–12:00** để tạo slot. Khi không có khả năng tăng công suất hoặc đổi cam kết, việc **giữ rush chưa xếp** và thông báo thiếu công suất là kết quả nghiệp vụ đúng.

### 11.3. Đề bài phụ: dừng bổ sung 30 phút, không thêm rush

Khôi phục **lịch gốc**, không dùng kết quả của phần rush; giờ đây chỉ có thêm **30 phút downtime sau 13:00**, setup A → B vẫn một giờ liên tục và B vẫn cần 3 giờ. Hãy tính:

1. Công suất ca còn lại.
2. Thời gian sớm nhất setup có thể chạy nếu dừng bổ sung ngay **13:00–13:30**.
3. Thời điểm B sớm nhất kết thúc và độ trễ so với 17:00.
4. Phương án nếu **được duyệt tăng ca**, và nếu **không được duyệt**.

### 11.4. Đáp án bài phụ

~~~text
Available = 480 - 30 = 450 phút
Load required A + setup + B = 480 phút
Shortfall = 30 phút

A:             08:00–12:00 (fixed)
Maintenance:   12:00–13:00
Extra stop:    13:00–13:30
Setup A → B:   13:30–14:30 (continuous)
B:             14:30–17:30 (continuous)
Delay vs due:  30 phút
~~~

- Nếu **tăng ca 17:00–17:30 được duyệt**, B có thể kết thúc sớm nhất **17:30** trong cách bố trí này, nhưng phải báo tác động đến **hạn gốc 17:00** và xử lý cam kết giao.
- Nếu **không được duyệt**, không ghi B đã hoàn thành trong ca 08:00–17:00; chuyển phần việc theo **lịch ca khả dụng kế tiếp** và báo lại thời gian giao sau khi kiểm calendar.
- Không chạy setup 12:30–13:30, vì **12:30–13:00** đang nằm trong bảo trì. Không xé setup qua các khoảng dừng.

**Không cộng đơn gấp 60 phút vào bài phụ:** đây là bài tính **dừng thêm 30 phút** độc lập. Nếu cần mô phỏng đồng thời, phải lập đề mới với trạng thái và setup của rush đầy đủ.

## 12. Bộ kiểm thử chức năng/UAT cho PP/DS

Mỗi ca phải ghi rõ **test scenario ID, planning version, resource MX-01, ngày 22/06/2026 giờ Việt Nam, order/activity IDs, fixed flags, resource calendar, heuristic/strategy, start/end actual trong bản thử, alerts, decision và người duyệt**. Khi thử phương án xung đột, sử dụng **simulation/copy** để không làm thay đổi lịch đã được chốt.

| Mã UAT | Tình huống | Kết quả nghiệm thu |
| --- | --- | --- |
| **DS-01** | Nạp resource MX-01 ca 08:00–17:00, downtime 12:00–13:00 | Available capacity **480 phút**; downtime không xuất hiện như slot sản xuất |
| **DS-02** | Xếp A 4h với due 12:00 | A **08:00–12:00**, không trễ |
| **DS-03** | Fix A ở đúng cấp activity/operation | Fixed flag/status và timestamps trước–sau được lưu |
| **DS-04** | Chạy heuristic respect fixed với lịch gốc | A giữ **08:00–12:00**; không bị dời |
| **DS-05** | Xếp setup A → B | Setup **13:00–14:00 liên tục**, không chồng bảo trì |
| **DS-06** | Xếp B 3h, due 17:00 | B **14:00–17:00**, kết thúc đúng hạn |
| **DS-07** | Kiểm finite capacity trong ca | Không có operation trùng thời gian trên MX-01 |
| **DS-08** | Nhập rush 60 phút và thử chèn 08:00–09:00 | Bị từ chối vì chồng A fixed; A không đổi |
| **DS-09** | Thử chèn rush 12:00–13:00 | Bị từ chối vì resource downtime |
| **DS-10** | Thử chèn rush 13:00–14:00 | Không cho lấy mất một giờ setup đang cần để B đúng hạn |
| **DS-11** | Thử chèn rush 14:00–15:00 | Không chồng B; nếu dời B trễ phải nêu alert và không tự duyệt |
| **DS-12** | Tìm 60 phút trống trong ca gốc qua finite scheduling | **Không có slot**; shortfall tối thiểu **60 phút** |
| **DS-13** | Heuristic ưu tiên rush cao hơn A/B | Vẫn **không di chuyển A fixed**; priority không ghi đè fixed rule |
| **DS-14** | Tắt/missing fixed protection trong một bản sao thử nghiệm | Tái hiện rủi ro A bị dời; đánh **FAIL** cho cấu hình bảo vệ đang kiểm, không publish |
| **DS-15** | Dùng strategy backward/forward khác nhau | Không tạo lịch vi phạm fixed, continuity, downtime và due dates |
| **DS-16** | Thử kéo rush vào 17:00–18:00 khi chưa có overtime | Không coi là capacity khả dụng; phương án cần phê duyệt |
| **DS-17** | Được phê duyệt thêm resource capacity sau 17:00 trong scenario riêng | Kiểm calendar, setup, nhân lực và due date trước khi xếp; không tự coi rush hoàn thành 18:00 |
| **DS-18** | Đề xuất máy thay thế không có trong dữ liệu gốc | Chỉ xếp khi xác minh eligibility/PDS/mode/calendar và phê duyệt |
| **DS-19** | Dừng thêm 30 phút ngay sau 13:00, không tính rush | Setup **13:30–14:30**, B sớm nhất **17:30** với overtime; A không đổi |
| **DS-20** | Không duyệt overtime trong ca dừng bổ sung | Không xếp B quá 17:00 như một lịch đã duyệt; chuyển ca và báo ngày giao |
| **DS-21** | Kiểm setup liên tục qua cửa sổ dừng máy | Không chấp nhận chia setup thành hai đoạn quanh downtime |
| **DS-22** | Thông tin bảo trì được ghi nhận trễ | Resource downtime 12:00–13:00 vẫn phải được tính theo lịch đã duyệt; log đo và log nhập phân biệt |
| **DS-23** | PP/DS plan khác trạng thái order PP/ERP | Phát hiện sai order ID/version/timestamps, kiểm đồng bộ trước khi release |
| **DS-24** | Thử đưa simulation chưa duyệt sang kế hoạch thực thi | Không publish khi chưa duyệt; lưu lịch gốc và audit |
| **DS-25** | Xếp rush vào slot có capacity nhưng thiếu vật tư/pegging | Không công bố cam kết sản xuất/giao hàng nếu nguồn vật tư chưa khả dụng |
| **DS-26** | Sau chạy heuristic so resource capacity load và order details | Công suất đã dùng không vượt available; fixed A, B due và downtime đúng |
| **DS-27** | Alert profile không phát sinh cảnh báo dù giờ B trễ | Phát hiện trễ bằng **timestamps độc lập**, không dựa một mình vào số alert |
| **DS-28** | Tạo hai scenario song song: rush hoặc downtime +30 | Không cộng dữ kiện/công suất hai ca; mỗi scenario có baseline và kết quả riêng |

**Tiêu chí nghiệm thu toàn bài:**

1. Lịch trước/sau thể hiện **A vẫn 08:00–12:00** khi đã fixed.
2. Không có phút nào sản xuất hoặc setup dùng **12:00–13:00**; resource **không có overlap**.
3. Setup A → B **liên tục 60 phút**, B đủ **180 phút** và đúng hạn khi dùng lịch gốc.
4. Một rush **60 phút** **không được chen vào ca gốc**, vì available **480 phút = tải nền 480 phút**.
5. Kịch bản downtime bổ sung tách biệt: B sớm nhất **17:30 nếu được tăng ca**, hoặc chuyển ca nếu không được duyệt.
6. Những giải pháp thay đổi capacity/due date hoặc sử dụng alternate resource phải có **phê duyệt, điều kiện đầy đủ và nhật ký**.

## 13. Mẫu hồ sơ đối chiếu lịch trước–sau

~~~text
CASE_ID: DS-12
PRACTICE_CONTEXT: nha-may / NM-06
PLANT / RESOURCE: NM01 / MX-01
DATE / TIME_ZONE: 22/06/2026 / Việt Nam
SCENARIO: Rush 60 phút trên lịch gốc, không sửa fixed A
PLANNING_VERSION: <version/simulation được duyệt>
BASELINE_A: fixed 08:00–12:00, duration 240 phút, due 12:00
MAINTENANCE: 12:00–13:00, resource unavailable
BASELINE_SETUP: 13:00–14:00, continuous 60 phút
BASELINE_B: 14:00–17:00, duration 180 phút, due 17:00
CAPACITY_AVAILABLE: 480 phút
BASELINE_LOAD: 480 phút
RUSH_MINIMUM_LOAD: 60 phút
RESULT: Không có valid slot trong ca; thiếu tối thiểu 60 phút
ORDER/ACTIVITY_IDS: <mã kỹ thuật trên hệ thống>
FIX_FLAG_BEFORE/AFTER: <trạng thái thực của A>
SCHEDULING_STRATEGY / RUN_ID: <mã và thông số được dùng>
ALERTS / UNSCHEDULED_STATUS: <kết quả và giải thích>
PROPOSED_ACTION: <overtime/alternate resource/renegotiation>
OWNER / APPROVER / DECISION: <người và nội dung phê duyệt>
EVIDENCE: <before/after timestamps, calendar, capacity load, logs>
UAT_STATUS: PASS / FAIL / BLOCKED
~~~

**Báo cáo nguyên nhân không nên chỉ ghi “không đủ máy”.** Đủ bằng chứng nghĩa là có thể tính lại **540 phút ca − 60 phút downtime = 480 phút khả dụng**; xác định **240 + 60 + 180 = 480 phút đã chiếm**, **0 phút slack**; đồng thời chứng minh A đã fixed và các cửa sổ bị loại vì overlap, bảo trì hoặc setup.

## 14. Checklist cuối bài

- [ ] Đã xác nhận **nha-may / NM-06**, ngày **22/06/2026**, plant **NM01**, máy **MX-01**, múi giờ Việt Nam.
- [ ] Có dữ liệu đúng về **ca 08:00–17:00**, dừng bảo trì **12:00–13:00**, finite capacity không song song.
- [ ] A đúng **4 giờ**, due **12:00**, đã fixed tại **08:00–12:00**, sau heuristic vẫn không đổi.
- [ ] B đúng **3 giờ**, due **17:00**, lịch gốc **14:00–17:00**.
- [ ] Setup đổi sản phẩm **1 giờ liên tục** nằm **13:00–14:00** trên lịch gốc.
- [ ] Công suất khả dụng **480 phút**, tải nền **480 phút**, slack **0 phút**.
- [ ] Rush 60 phút chưa được xếp trái phép vào A, bảo trì, setup, B hoặc ngoài ca chưa được duyệt.
- [ ] Đã phân biệt **fixed activity**, **firmed order**, **released order**, **actual confirmation**.
- [ ] Đã kiểm **calendar, planning strategy, scheduling horizon, setup rules, material readiness, due dates và alert handling**.
- [ ] Với nhánh dừng thêm 30 phút, đã tính **B sớm nhất 17:30 với overtime được duyệt** và có phương án chuyển ca nếu không được duyệt.
- [ ] Không ghép nhánh rush với nhánh downtime +30 khi chưa tạo scenario mới có đủ dữ kiện.
- [ ] Không tự nhận **EQ-01** là **MX-01** nếu master/integration chưa xác minh.
- [ ] Có phê duyệt cho overtime, alternate resource hoặc thay đổi hạn giao; không sửa dữ liệu thực tế âm thầm.
- [ ] Lưu before/after operation IDs, fixed flags, start/end, capacity, alerts, strategy logs, owner, quyết định và UAT status.

**Nguyên tắc cốt lõi:** **Lệnh đã cố định không phải khoảng thời gian có thể mượn để chèn đơn gấp.** Trong ca **MX-01 ngày 22/06/2026**, **A 08:00–12:00** phải giữ nguyên, bảo trì **12:00–13:00** không có capacity, đổi sản phẩm **13:00–14:00** cần liên tục và B **14:00–17:00** dùng hết phần ca còn lại. **Không có slot 60 phút cho rush**; PP/DS phải chỉ ra thiếu công suất, giúp đánh giá tăng ca/resource thay thế/đổi cam kết **có phê duyệt**, và tuyệt đối không phát hành một lịch vi phạm fixed order chỉ để làm đẹp chỉ số đúng hạn.



