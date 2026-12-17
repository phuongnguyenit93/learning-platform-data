# Đối chiếu giờ xuất kho với mốc nhận hàng khi một điểm giao bị dời sang ngày sau

## 1. Kết quả cần đạt và phạm vi bài

Một chuyến hàng có thể rời kho đúng dữ kiện đã ghi, được khách chấp thuận nhận sang ngày hôm sau, nhưng vẫn giao muộn so với giờ hẹn mới. Đồng thời, phiếu xuất có thể tới ERP sau khi khách đã nhận hàng. Nếu trộn bốn chuyện này thành một cột “thời gian giao”, người vận hành sẽ báo sai cả mức trễ lẫn nơi cần xử lý.

Sau bài này, người học có thể:

- Ghép đúng delivery, freight order và điểm nhận trước khi tính chênh lệch.
- Giữ lịch hẹn ban đầu, lịch sửa đổi được duyệt và dấu vết duyệt thay vì ghi đè mất lịch sử.
- Tính độ lệch giao nhận bằng ngày giờ đầy đủ, không bỏ qua ngày khi chuyến được dời lịch.
- Phân biệt thời điểm sự kiện xảy ra với thời điểm ERP nhận thông điệp về sự kiện ấy.
- Giải thích cùng một chuyến có thể trễ 20 phút theo lịch hiện hành và trễ 24 giờ 20 phút theo lịch gốc mà không có mâu thuẫn.
- Lập bộ bằng chứng đủ để đối chiếu TM, chứng từ kho và dữ liệu nhận hàng, không tự tạo thêm giao dịch khi thông tin đến muộn.

Đây là bài thuộc phạm vi SAP Functional: cấu hình cách theo dõi và kiểm chứng quy trình bằng dữ liệu nghiệp vụ. Các thao tác dưới đây là hướng dẫn thực hành trong hệ thống thử; bài không khẳng định đã chạy trên một hệ thống SAP cụ thể. Không dùng tài khoản, giao dịch hay dữ liệu vận tải thật để làm bài.

## 2. Năm loại thời gian cần tách

### 2.1. Bảng định nghĩa nghiệp vụ

| Mốc | Câu hỏi được trả lời | Điều không thể tự suy ra |
|---|---|---|
| Giờ xuất kho thực tế | Theo bằng chứng nguồn, hàng rời kho lúc nào? | Chưa chứng minh khách đã nhận |
| Hẹn ban đầu | Cam kết đầu tiên là nhận khi nào? | Không nhất thiết là lịch còn hiệu lực sau phê duyệt |
| Hẹn đã được duyệt gần nhất | Hai bên đang dùng mốc nhận nào để đối chiếu? | Không được tự đổi thành giờ khách thực nhận |
| Giờ khách nhận thực tế | Bằng chứng tiếp nhận xác nhận sự kiện xảy ra khi nào? | Không phải giờ ERP nhận phiếu xuất |
| Giờ ERP nhận phiếu xuất | Thông tin xuất kho đến hệ thống lúc nào? | Không phải thời điểm hàng mới rời kho hoặc tới khách |

Ngoài ra có thể có ETA, tức giờ đến dự kiến cập nhật trong lúc vận chuyển. ETA giúp điều phối nhưng không tự thay thế giờ hẹn đã duyệt hoặc bằng chứng nhận hàng. Nếu nhà vận tải thông báo “dự kiến 11:20”, chưa được ghi khách đã nhận lúc 11:20 nếu chưa có xác nhận thực tế.

Trong tài liệu SAP, theo dõi thực thi cho phép so sánh sự kiện thực tế với sự kiện dự kiến. Có lựa chọn theo dõi trong TM hoặc tích hợp với một hệ thống quản lý sự kiện bên ngoài; không phải bài thử nào cũng bắt buộc có SAP Event Management. Cần xác định phương án thực tế của hệ thống trước khi chọn nơi nhập và kiểm tra sự kiện. [SAP Learning: Tracking and Tracing Transports](https://learning.sap.com/courses/applying-planning-and-execution-in-sap-s-4hana-cloud-private-edition-transportation-management/tracking-and-tracing-transports_c697104f-e137-4060-8063-ab956f139c17).

### 2.2. Không đồng nhất các sự kiện gần nhau

Ở một kho thực tế có thể có giờ hoàn tất lấy hàng, giờ xuất hàng trên chứng từ, giờ rời cổng và giờ nhà vận tải xác nhận khởi hành. Chúng có thể gần nhau nhưng không mặc nhiên giống nhau. Tại điểm nhận cũng cần phân biệt đến cổng, bắt đầu dỡ, kết thúc dỡ và khách ký nhận.

Trong dữ liệu TM-08 của bài, “xuất kho” và “khách nhận” là hai mốc nghiệp vụ đã cho để tính các khoảng tương ứng. Khi ánh xạ vào hệ thống thử, phải ghi rõ mỗi mốc tương ứng với loại sự kiện nào. Nếu chỉ có giờ hạch toán goods issue, không được đổi tên thành giờ rời cổng mà không có căn cứ.

Đề bài không cung cấp thời gian chạy xe thuần, thời gian nghỉ, chờ tại cổng hoặc dỡ hàng. Vì vậy, chênh lệch giữa xuất kho và khách nhận chỉ là khoảng thời gian giữa hai sự kiện, không phải số giờ lái xe.

## 3. Dữ liệu thực hành TM-08

### 3.1. Phạm vi và liên kết chứng từ

Công ty thương mại TM01, kho K01, tháng 06/2026. Tất cả ngày giờ trong bài là giờ Việt Nam, UTC+07:00. Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg. Ca chính có hai chuyến:

| Đơn bán | Delivery | Freight order | Số lượng giao ra | Khối lượng | Ngày vận chuyển |
|---|---|---|---:|---:|---|
| SO-08 | DL-81 | FO-81 | 50 chiếc | 50 kg | 10/06/2026 |
| SO-08 | DL-82 | FO-82 | 25 chiếc | 25 kg | 11/06/2026 |

Xe chở tối đa 50 kg. FO-82 chở DL-82 ngày 11/06 do lịch nhận đã được dời một ngày. Đây vẫn là FO-82 gắn với DL-82, không phải một chuyến thứ ba được tạo ra khi phiếu kho đến muộn.

Ngày 12/06, khách trả lại 5 chiếc từ DL-82 theo RT-08. Việc trả này là một luồng chứng từ riêng. Nó không làm cho số đã giao bằng FO-82 trong lịch sử giảm từ 25 xuống 20 khi tính khối lượng chuyến đã chạy.

### 3.2. Bảng thời điểm nguồn

| Chuyến | Xuất kho thực tế | Hẹn ban đầu | Hẹn đã duyệt | Khách nhận thực tế | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06/2026 08:00 | 10/06/2026 10:00 | 10/06/2026 10:00 | 10/06/2026 09:50 | 10/06/2026 08:05 |
| FO-82 | 11/06/2026 08:30 | 10/06/2026 11:00 | 11/06/2026 11:00 | 11/06/2026 11:20 | 12/06/2026 07:30 |

Khách phê duyệt việc dời lịch FO-82 lúc **09:00 ngày 10/06/2026**. Giữ bằng chứng phê duyệt này cùng lịch cũ và lịch mới. Dữ liệu đã cho không nêu nguyên nhân sâu xa của lần dời lịch, nên không tự kết luận khách, kho hay nhà vận tải là bên gây ra.

Đối với thông tin thương mại:

- Phiếu DL-82 từ kho thuê ngoài tới ERP ngày 12/06, trước khi nhận RT-08.
- AR-08 được lập lúc 08:00 ngày 12/06 cho hai lần giao, tổng tiền hàng 12.000.000 đồng.
- RT-08 được tiếp nhận lúc 10:00 ngày 12/06.
- Gửi lại tác vụ lấy 25 chiếc của DL-82 không được trừ hàng lần nữa.
- Gửi lại RT-08 không tạo kiện hàng trả hoặc phiếu giảm thứ hai.

Phần tài chính chỉ giúp kiểm tra thứ tự và liên kết chứng từ. Không dùng giờ hóa đơn để suy ra giờ khách nhận.

## 4. Chọn đúng chuẩn so sánh khi lịch bị đổi

### 4.1. Hai câu hỏi, hai chuẩn

Một báo cáo cần trả lời rõ câu hỏi trước khi tính:

1. **Có thực hiện đúng lịch được chấp thuận để vận hành hay không?**  
   So giờ khách nhận thực tế với giờ hẹn đã duyệt gần nhất có hiệu lực đối với lần giao đó.

2. **Lần giao lệch bao nhiêu so với cam kết đầu tiên?**  
   So giờ khách nhận thực tế với hẹn ban đầu.

Cả hai kết quả đều có ích. Chúng không thay thế nhau. Nếu chỉ báo theo lịch mới, người đọc mất thông tin về lần dời một ngày. Nếu chỉ báo theo lịch gốc, người đọc có thể nhầm toàn bộ 24 giờ 20 phút là phần nhà vận tải chậm thêm sau khi lịch mới đã được duyệt.

Trong ca chính, lịch mới của FO-82 được khách duyệt trước mốc hẹn gốc. Không có cơ sở xóa bản gốc hoặc giả vờ lịch chưa từng thay đổi.

### 4.2. Sổ thay đổi lịch tối thiểu

Dùng bảng sau làm mẫu thiết kế bằng chứng, không coi đây là một bảng SAP chuẩn đã có sẵn ở mọi phiên bản:

| Thuộc tính | Nội dung cần giữ cho FO-82 |
|---|---|
| Đối tượng | FO-82 và điểm giao liên quan tới DL-82 |
| Phiên bản trước | Hẹn 10/06/2026 11:00 |
| Phiên bản sau | Hẹn 11/06/2026 11:00 |
| Thời điểm duyệt | 10/06/2026 09:00 |
| Căn cứ | Xác nhận của khách theo hồ sơ bài thử |
| Người/cơ chế cập nhật | Ghi theo tài khoản và phân quyền thực tế trong hệ thống thử |
| Dấu vết | Lịch sử thay đổi hoặc tài liệu tham chiếu có thể đọc lại |

Không tự đặt một số phê duyệt như thể nó thuộc dữ liệu gốc. Nếu hệ thống thử sinh mã phê duyệt, lưu mã thực được sinh. Với bài làm trên giấy, ghi “chưa có mã hệ thống”.

### 4.3. ETA mới không tự trở thành cam kết mới

Giả sử sau khi khởi hành nhà vận tải dự báo đến 11:20. Nếu khách chưa duyệt một thay đổi mới, chuẩn so của ca chính vẫn là 11:00 ngày 11/06. Thay chuẩn bằng ETA 11:20 sẽ làm độ trễ biến thành 0 một cách không có căn cứ.

Tương tự, khi đã biết giờ nhận thực tế, không được sửa giờ hẹn thành chính giờ nhận để làm đẹp báo cáo. Quy trình sửa lịch phải giữ người duyệt, phạm vi hiệu lực và lý do; quy trình ghi nhận sự kiện phải giữ bằng chứng điều đã xảy ra.

## 5. Công thức và quy ước dấu

### 5.1. Ba phép đo khác nhau

~~~text
Độ lệch theo lịch duyệt
  = Thời điểm khách nhận thực tế − Thời điểm hẹn đã duyệt

Độ lệch theo lịch gốc
  = Thời điểm khách nhận thực tế − Thời điểm hẹn ban đầu

Độ trễ ghi nhận phiếu xuất
  = Thời điểm ERP nhận phiếu xuất − Thời điểm xuất kho thực tế
~~~

Quy ước của bài:

- Độ lệch giao nhận dương: nhận sau hẹn, tức trễ.
- Độ lệch giao nhận bằng 0: trùng mốc hẹn.
- Độ lệch giao nhận âm: nhận trước hẹn, tức sớm.
- Độ trễ ghi nhận là phép đo việc thông tin đến hệ thống, không phải đánh giá khách nhận đúng hẹn.

Không dùng một tên chung “delay” cho cả ba cột. Ít nhất phải ghi đơn vị phút hoặc giờ và chuẩn so tương ứng.

### 5.2. Không bỏ phần ngày

Đối với FO-82, phép trừ theo lịch gốc đi qua một ngày:

~~~text
11/06/2026 11:20 − 10/06/2026 11:00
= 24 giờ + 20 phút
= 1.460 phút
~~~

Nếu chỉ lấy 11:20 trừ 11:00, sẽ bỏ mất 1.440 phút. Còn phép so với lịch mới:

~~~text
11/06/2026 11:20 − 11/06/2026 11:00
= 20 phút
~~~

Lưu ngày đầy đủ cả năm, múi giờ và độ chính xác của nguồn. Bài dùng phút, không có dữ liệu giây nên không tạo thêm độ chính xác giả.

Có thể biểu diễn một mốc theo dạng không nhập nhằng như `2026-06-11T11:20:00+07:00`. Đây là cách trình bày dữ liệu bài tập, không phải khẳng định mọi màn hình SAP đều dùng chuỗi này.

### 5.3. Thiếu dữ liệu không phải bằng 0

Nếu thiếu giờ nhận thực tế, kết quả là “chưa xác định”, không phải “đúng hẹn”. Nếu chỉ có ngày nhận mà không có giờ, chưa đủ cơ sở kết luận trễ 20 phút. Nếu múi giờ không rõ, phải đánh dấu chờ chuẩn hóa trước khi tính.

Với hai địa điểm thuộc múi giờ khác nhau, cần quy đổi về cùng một cơ sở thời gian trước khi trừ, rồi trình bày giờ địa phương nếu cần. Trong ca TM-08, mọi địa điểm đều dùng giờ Việt Nam nên không phát sinh bước đổi múi giờ giữa hai bên.

## 6. Quy trình đối chiếu trên hệ thống thử

Tên ứng dụng, trường và khả năng ghi lịch sử phụ thuộc phiên bản SAP TM/S/4HANA, cấu hình và phân quyền. Các bước sau mô tả kết quả nghiệp vụ phải tìm được, không áp đặt một transaction code hay nhãn giao diện duy nhất.

### Bước 1. Xác định đúng đối tượng và điểm dừng

Mở đối tượng vận tải của FO-81 hoặc FO-82 trong phạm vi thử được phép. Kiểm tra tham chiếu SO-08, delivery tương ứng, điểm đi K01 và điểm nhận liên quan.

Không chỉ lọc theo “ngày 11/06” rồi lấy dòng đầu tiên. Một freight order có thể có nhiều điểm dừng hoặc nhiều loại sự kiện. Phép đo phải chỉ ra đang so sự kiện nhận nào ở điểm nào.

Đầu ra cần giữ:

- Mã freight order và delivery.
- Điểm nguồn và điểm đích đủ phân biệt.
- Đơn vị số lượng, khối lượng.
- Loại sự kiện được dùng làm xuất kho và nhận hàng.

### Bước 2. Kiểm tra lịch hẹn và phê duyệt

Đối với FO-82, đọc hẹn gốc 10/06 11:00 và hẹn được duyệt 11/06 11:00. Đối chiếu hồ sơ duyệt 10/06 09:00.

Nếu màn hình hiện tại chỉ còn giờ mới, tìm bằng chứng lịch sử theo khả năng hệ thống thử hoặc tài liệu kiểm soát được cấp. Không được “tái dựng” lịch sử bằng việc thay đổi qua lại các giờ để tạo hình ảnh minh họa.

Nếu thiếu chứng cứ duyệt, ghi riêng vấn đề thiếu bằng chứng. Có thể tính một phép so toán học với giờ đề bài cung cấp, nhưng chưa kết luận quy trình phê duyệt thực tế trên hệ thống đã đạt.

### Bước 3. Đọc các sự kiện thực tế

Lấy giờ xuất kho và giờ khách nhận từ đúng chứng từ hoặc sự kiện nguồn. Phân biệt thời gian nghiệp vụ với giờ người dùng nhập vào hệ thống.

Ví dụ FO-82:

- Xuất kho của DL-82: 11/06 08:30.
- Khách nhận của FO-82: 11/06 11:20.
- ERP nhận phiếu DL-82: 12/06 07:30.

Ba mốc không cần xuất hiện theo cùng thứ tự nhập liệu. Một sự kiện xảy ra trước có thể được nhập hoặc truyền tới hệ thống sau. Không đổi giờ nghiệp vụ thành giờ nhận thông điệp chỉ để làm các dòng trên màn hình “đúng thứ tự”.

### Bước 4. Chuẩn hóa, ghép và tính

Giữ nguyên dữ liệu nguồn, chuẩn hóa một bản đối chiếu theo cùng múi giờ. Khóa ghép tối thiểu phải đủ để phân biệt chuyến, delivery, điểm dừng và loại sự kiện.

Không ghép theo riêng số lượng 25 vì các delivery khác có thể cùng số lượng. Không ghép theo riêng “11:20” vì một ngày có nhiều sự kiện cùng phút.

Sau khi ghép đúng, tính ba chênh lệch ở mục 5. Ghi rõ chuẩn gốc hay chuẩn duyệt tại mỗi cột, giữ cả số phút có dấu và nhãn diễn giải.

### Bước 5. Kiểm tra tác động khi nhận tin muộn

Thông điệp xuất DL-82 đến ERP sau 23 giờ phải cập nhật hoặc đối chiếu với **DL-82/FO-82 hiện có** theo cơ chế tích hợp của hệ thống thử. Không tạo thêm một delivery, freight order hoặc lần xuất mới để “bù” cho dữ liệu đến trễ.

Giữ cả ngày xuất thực tế 11/06 và giờ nhận tin 12/06. Bài không đủ thông tin để chỉ định một posting date bắt buộc trên mọi hệ thống SAP. Nếu chính sách hạch toán và kỳ mở có ràng buộc khác, phải xử lý theo quy trình phê duyệt tương ứng; không âm thầm lùi ngày hạch toán.

Kiểm tra lại số lượng đã xuất sau khi tiếp nhận hoặc thử gửi lại: DL-82 vẫn là 25 chiếc, không thành 50 chiếc.

### Bước 6. Chốt kết quả và ngoại lệ

Ghi một kết luận vận tải và một kết luận chất lượng dữ liệu, không gộp thành một nguyên nhân:

- Vận tải: FO-82 nhận sau lịch mới 20 phút.
- Dữ liệu kho: phiếu DL-82 đến ERP sau giờ xuất thực tế 23 giờ.
- Lịch: FO-82 có một lần dời một ngày đã được khách duyệt.
- Bằng chứng còn thiếu nếu có: nêu cụ thể trường hoặc hồ sơ thiếu, không đánh dấu đạt mặc định.

Nếu cần điều chỉnh kế hoạch tiếp theo do một chuyến thực thi bị lệch giờ, phải kiểm tra ảnh hưởng tới các nguồn lực và kế hoạch liên quan. SAP có chức năng xem ảnh hưởng của sai lệch thời gian trong quá trình thực thi; bài này không giả định chỉ sửa một giờ sẽ tự giải quyết toàn bộ lịch vận tải. [SAP Help: Effects of Date/Time Deviations During Execution](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/08af42c5f7ad455d81500e5f1d5a9f82.html).

## 7. Sự kiện đến muộn, gửi lặp và sửa sai

### 7.1. Thiết kế hồ sơ đối chiếu

Bảng sau là gợi ý dữ liệu kiểm tra do bài xây dựng, không phải tên trường chuẩn trong một API SAP:

| Nhóm | Dữ liệu cần giữ |
|---|---|
| Định danh | FO, delivery, điểm dừng, loại sự kiện, định danh thông điệp nguồn |
| Thời gian nghiệp vụ | Thời điểm sự kiện xảy ra và múi giờ |
| Tiếp nhận kỹ thuật | Thời điểm hệ thống nhận thông điệp, kết quả xử lý |
| Lịch so sánh | Hẹn ban đầu, hẹn duyệt, tham chiếu phê duyệt |
| Bằng chứng | Phiếu xuất, xác nhận khách nhận, lịch sử sửa |
| Kết quả | Chênh lệch có dấu, chuẩn so, trạng thái thiếu dữ liệu hoặc ngoại lệ |

Nếu nguồn có một định danh duy nhất cho mỗi sự kiện, sử dụng nó trong cơ chế chống xử lý lặp được thiết kế. Nếu nguồn không cung cấp, phải thống nhất khóa nghiệp vụ đủ chặt và quy trình xử lý xung đột; không tự cho rằng tổ hợp vài trường bất kỳ luôn bảo đảm duy nhất.

### 7.2. Phân biệt ba trường hợp

| Trường hợp | Xử lý cần kiểm chứng |
|---|---|
| Cùng sự kiện, cùng dữ liệu được gửi lại | Không tăng số lần xuất, số lượng hoặc số chuyến; vẫn có dấu vết lần nhận lại nếu hệ thống hỗ trợ |
| Cùng định danh nhưng giờ nghiệp vụ khác | Gắn ngoại lệ hoặc xử lý hiệu chỉnh có kiểm soát, không âm thầm chọn bản mới nhất |
| Sự kiện khác ở cùng điểm dừng | Giữ riêng nếu nghiệp vụ khác, chẳng hạn đến cổng và hoàn tất nhận |

Không dùng giờ ERP nhận mới hơn để tự xác nhận rằng phiên bản nội dung mới hơn là đúng. Một bản gửi lại có thể vẫn mang dữ liệu cũ.

Các kiểm soát này là tiêu chí thiết kế và nghiệm thu của bài. Muốn khẳng định một interface SAP cụ thể thực hiện như vậy, phải kiểm tra cấu hình, định danh thông điệp và kết quả trên đúng hệ thống thử.

### 7.3. Không biến sửa sai thành lần giao mới

Nếu xác nhận khách nhận nhập sai giờ, giữ căn cứ và dấu vết hiệu chỉnh theo quy trình của hệ thống. Một lần sửa timestamp không tự tạo thêm chuyến giao. Tương tự, nhận lại phiếu xuất DL-82 không cho phép xuất kho lần thứ hai.

Trong nhánh gửi lặp của ca chính, dữ liệu được gửi lại không mang một giao dịch vật lý mới. Vì vậy, số chuyến vẫn là hai và tổng giao ra vẫn là 75 chiếc. RT-08 5 chiếc là nghiệp vụ trả về riêng, không phải bản sửa timestamp của FO-82.

## 8. Liên kết với kho và kế toán mà không suy quá dữ liệu

Trình tự nghiệp vụ của ngày 12/06 trong ca chính:

| Mốc | Sự kiện | Ý nghĩa kiểm tra |
|---|---|---|
| 07:30 | ERP nhận phiếu DL-82 | Có thông tin xuất của ngày trước để đối chiếu |
| 08:00 | Lập AR-08 | Hóa đơn 12.000.000 cho hai delivery |
| 10:00 | Nhận RT-08 | Bắt đầu ghi nhận 5 chiếc trả và chứng từ giảm theo ca chính |

FO-82 đã giao cho khách ngày 11/06. Giờ hóa đơn 08:00 ngày 12/06 không chứng minh hàng chỉ vừa tới khách sáng hôm đó. Cũng không được lấy 10:00, giờ nhận trả hàng, làm giờ hoàn thành chuyến giao ngày trước.

Số kiểm tra kho cuối ca chính là 30 chiếc lô L8: 10 ở A01 trong HU-81, 15 ở A02 trong HU-82 và 5 ở A02 trong HU-RT08. Đối chiếu này chỉ dùng làm hàng rào phát hiện xuất hoặc nhập lặp. Nó không tính ra độ trễ nhận hàng.

Cước hai chuyến được chấp nhận là 1.100.000 đồng sau điều chỉnh phụ phí trùng. Không có điều khoản phạt trễ trong dữ liệu. Vì thế, từ chênh lệch 20 phút không được tự tính một khoản phạt, giảm hóa đơn vận tải hoặc thay đổi giá nhập hàng. Muốn xử lý tiền bồi thường phải có hợp đồng và phê duyệt riêng, ngoài phạm vi bài này.

## 9. Bộ bằng chứng và điều kiện chấp nhận

Người học nên nộp một bảng đối chiếu cùng các bằng chứng có thể truy lại. Không chỉ nộp một ảnh chụp chữ “Completed”.

| Điều kiện | Bằng chứng cần thấy | Lỗi khiến chưa đạt |
|---|---|---|
| Đúng chuyến | FO-81→DL-81, FO-82→DL-82 | Ghép nhầm hoặc tạo chuyến thứ ba |
| Đúng chuẩn thời gian | Hai loại hẹn được phân biệt | Chỉ còn giờ mới, mất chuẩn gốc |
| Có duyệt thay đổi | Duyệt 10/06 09:00 cho FO-82 | Chỉ có ETA của nhà vận tải |
| Đúng sự kiện nhận | Bằng chứng nhận 11/06 11:20 | Dùng giờ ERP nhận phiếu |
| Tính qua ngày | Giữ đủ ngày giờ | Bỏ mất một ngày của lịch gốc |
| Phân biệt độ trễ tin | Cột ERP riêng | Gọi 23 giờ là giao trễ cho khách |
| Không xử lý lặp | Số lượng/chuyến không tăng khi gửi lại | DL-82 thành 50 hoặc có lần xuất mới |
| Trung thực trạng thái kiểm tra | Phân biệt suy luận trên giấy với đã chạy | Ghi “đã test SAP” khi chỉ đọc tài liệu |

Với bằng chứng thực thi của hệ thống, lưu thông tin phiên bản và cấu hình liên quan: phương án tracking, múi giờ, loại sự kiện và quy tắc cập nhật lịch. Các thông tin này giải thích vì sao hai hệ thống thử có thể trình bày khác nhau nhưng vẫn cần cho ra cùng kết luận nghiệp vụ của bài.

## 10. Bài thực hành tự làm

Không xem phần tự đối chiếu ở mục 11 trước khi hoàn thành các yêu cầu.

### Bài A. Bảng kết quả ca chính

Dùng nguyên bảng dữ kiện TM-08 để lập các cột:

1. Freight order, delivery và ngày vận chuyển.
2. Hẹn gốc và hẹn đã duyệt.
3. Khách nhận thực tế.
4. Độ lệch theo hẹn gốc, đơn vị phút có dấu.
5. Độ lệch theo hẹn duyệt, đơn vị phút có dấu.
6. Độ trễ ERP nhận phiếu xuất.
7. Khoảng từ xuất kho đến khách nhận và tên gọi không gây hiểu nhầm.
8. Kết luận riêng cho vận tải, đổi lịch và dữ liệu tích hợp.

Viết một câu giải thích tại sao FO-82 không thể chỉ có một con số “trễ” mà không nêu chuẩn.

### Bài B. Hồ sơ duyệt dời lịch

Thiết kế một bản ghi đối chiếu lịch FO-82, gồm giờ cũ, giờ mới, thời điểm duyệt và đối tượng chịu ảnh hưởng. Phân loại trường đã có dữ liệu và trường chưa có dữ liệu hệ thống thực.

Giải thích vì sao không được tạo một mã phê duyệt giả rồi ghi là dữ kiện gốc.

### Bài C. Bản tin xuất đến chậm

Đặt lại về dữ liệu ca chính. Mô phỏng nhận thông tin DL-82 vào ERP lúc 07:30 ngày 12/06, sau đó nhận lại cùng bản tin. Chỉ mô phỏng dữ liệu trong môi trường thử, không gửi tới hệ thống thật.

Chứng minh bằng khóa tham chiếu và số lượng rằng không phát sinh lần xuất hoặc freight order mới. Nêu rõ cả giờ nghiệp vụ và giờ nhận bản tin cần giữ.

### Bài D. Các nhánh âm độc lập

Mỗi nhánh bắt đầu lại từ ca chính; không cộng các thay đổi của nhánh trước vào nhánh sau:

| Nhánh | Thay đổi thử | Yêu cầu |
|---|---|---|
| D1 | Xóa giờ khách nhận FO-82 | Quyết định có được tính 0 phút hay không |
| D2 | Chỉ giữ “11:20” mà mất ngày nhận | Phát hiện thông tin nào không còn đủ |
| D3 | Thay hẹn mới bằng ETA 11:20 chưa duyệt | Kiểm tra chuẩn so có được đổi không |
| D4 | Gửi lại cùng phiếu DL-82 | Chứng minh lượng xuất vẫn không tăng |
| D5 | Cùng định danh sự kiện nhưng giờ nhận khác | Đề xuất kiểm soát hiệu chỉnh, không tự chọn giờ đẹp hơn |
| D6 | Dùng giờ 12/06 07:30 làm giờ nhận khách | Chỉ ra lỗi phân loại và kết quả bị sai |
| D7 | Đổi giao diện hiển thị nhưng không đổi sự kiện nguồn | Chứng minh phép tính không được tự thay đổi |

Với D3 và D5, không cần tạo thêm một mốc thời gian chính thức trong dữ liệu gốc. Đây là tình huống kiểm thử kiểm soát, không phải yêu cầu sửa lịch ca chính.

### Bài E. Báo cáo ngắn

Viết tối đa bốn câu cho điều phối viên. Báo cáo phải nêu:

- FO-81 sớm hay muộn.
- FO-82 lệch theo cả hai chuẩn.
- Phiếu DL-82 tới ERP chậm bao lâu.
- Điều gì cần điều tra tiếp mà dữ liệu hiện tại chưa kết luận được.

Không cáo buộc kho hoặc nhà vận tải gây ra toàn bộ sai lệch khi chưa có bằng chứng.

## 11. Tự đối chiếu kết quả

### 11.1. Kết quả số học

| Chuyến | Theo hẹn gốc | Theo hẹn đã duyệt | Độ trễ ERP nhận phiếu | Khoảng xuất kho→khách nhận |
|---|---:|---:|---:|---:|
| FO-81 | −10 phút | −10 phút | 5 phút | 1 giờ 50 phút |
| FO-82 | +1.460 phút | +20 phút | 23 giờ | 2 giờ 50 phút |

Diễn giải:

- FO-81 nhận sớm 10 phút. Bài không cung cấp cửa sổ nhận sớm hoặc SLA, nên chỉ kết luận sớm theo mốc hẹn, không tự khẳng định mọi điều kiện hợp đồng đều đạt.
- FO-82 có hẹn gốc 10/06 11:00, được duyệt sang 11/06 11:00 và nhận lúc 11/06 11:20.
- Độ lệch so cam kết đầu là 24 giờ 20 phút; phần lệch sau lịch mới là 20 phút.
- DL-82 xuất 11/06 08:30, tin đến ERP 12/06 07:30, chậm ghi nhận 23 giờ.
- Khoảng 2 giờ 50 phút từ xuất tới nhận không có nghĩa tài xế đã lái xe liên tục 2 giờ 50 phút.

Nếu muốn báo tỷ lệ “không nhận sau mốc hẹn” theo quy tắc của bài, có 1 trên 2 chuyến, tức 50%. Phải đặt đúng tên chỉ tiêu và mẫu số. Không tự gọi đây là tỷ lệ giao đủ/đúng hẹn theo hợp đồng vì chưa có quy tắc cửa sổ nhận, xử lý sớm hoặc SLA được thống nhất.

### 11.2. Kiểm tra chéo phép phân rã

Với FO-82:

~~~text
Lần dời lịch được duyệt:
11/06 11:00 − 10/06 11:00 = 24 giờ = 1.440 phút

Phần trễ sau lịch duyệt:
11/06 11:20 − 11/06 11:00 = 20 phút

Tổng độ lệch so lịch gốc:
1.440 + 20 = 1.460 phút
~~~

Phép phân rã này mô tả chênh lệch các mốc, không phải cách phân bổ trách nhiệm hay tiền phạt. Không cộng 23 giờ độ trễ bản tin vào 1.460 phút vì chúng là hai phép đo trên hai cặp sự kiện khác nhau.

### 11.3. Kết quả các nhánh âm

- **D1:** Đánh dấu chưa xác định độ lệch giao nhận của FO-82; không thay bằng 0.
- **D2:** Chưa thể tính độ lệch qua ngày với độ tin cậy đủ. Cần khôi phục ngày và múi giờ nguồn.
- **D3:** Giữ lịch duyệt 11:00 làm chuẩn. ETA 11:20 không tự làm lịch mới có hiệu lực.
- **D4:** DL-82 vẫn xuất 25 chiếc; số chuyến vẫn là hai và tổng giao ra 75 chiếc.
- **D5:** Gắn ngoại lệ khác nội dung, yêu cầu căn cứ hiệu chỉnh và giữ dấu vết; không tự ghi đè.
- **D6:** Đây là giờ ERP nhận phiếu xuất, không phải giờ khách nhận. Kết quả giao trễ tính bằng nó sẽ sai bản chất.
- **D7:** Chỉ đổi cách hiển thị không được làm đổi thời điểm nguồn hoặc chuẩn so. Nếu có quy đổi múi giờ thì hai biểu diễn phải cùng chỉ một thời điểm.

### 11.4. Ví dụ báo cáo ngắn đạt yêu cầu

> FO-81 nhận sớm 10 phút so với hẹn. FO-82 được khách duyệt dời sang 11/06 11:00 và nhận muộn 20 phút so với lịch này, tương đương lệch 24 giờ 20 phút so hẹn ban đầu. Phiếu xuất DL-82 đến ERP sau giờ xuất thực tế 23 giờ; đây là độ trễ thông tin riêng. Cần kiểm tra nguyên nhân dời lịch, trễ nhận 20 phút và trễ truyền phiếu từ các bằng chứng nguồn, chưa quy trách nhiệm chỉ từ bảng thời gian.

## 12. Tóm tắt và nguồn tham khảo

Cách đối chiếu đáng tin cậy bắt đầu bằng việc hỏi “sự kiện nào, ở đâu, theo chuẩn nào”. Giữ lịch gốc để thấy thay đổi cam kết, dùng lịch được duyệt để đánh giá lần giao theo quy tắc bài, và giữ giờ ERP nhận tin để đo chất lượng tích hợp. Không dùng một timestamp để thay cho cả ba việc.

Các nguồn chính thức dùng để định hướng chức năng SAP, không phải chứng nhận đã chạy bài trên hệ thống:

- [SAP Learning: Tracking and Tracing Transports](https://learning.sap.com/courses/applying-planning-and-execution-in-sap-s-4hana-cloud-private-edition-transportation-management/tracking-and-tracing-transports_c697104f-e137-4060-8063-ab956f139c17): phân biệt theo dõi thực thi, sự kiện dự kiến và sự kiện thực tế; đối chiếu với phương án tracking của hệ thống thử.
- [SAP Help: Dates/Times in Freight Order Management](https://help.sap.com/docs/SAP_TRANSPORTATION_MANAGEMENT/54cf405c9d9e4c96bf091967ea29d6a7/c46e615477e2053de10000000a441470.html): tham khảo các ngày giờ kế hoạch trong quản lý freight order, chọn đúng phiên bản khi sử dụng.
- [SAP Help: Effects of Date/Time Deviations During Execution](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/08af42c5f7ad455d81500e5f1d5a9f82.html): tham khảo việc kiểm tra ảnh hưởng của lệch giờ trong thực thi tới kế hoạch.

Các số liệu FO-81, FO-82, DL-81, DL-82 và RT-08 là dữ liệu giả lập của tình huống TM-08. Công thức, bảng kiểm và nhánh âm trong bài là thiết kế thực hành cho tình huống này; cần kiểm chứng cơ chế cụ thể trên phiên bản và cấu hình SAP được cấp trước khi áp dụng vào vận hành.
