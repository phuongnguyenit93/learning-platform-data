# Đối chiếu số đo cuối với ngưỡng bảo dưỡng và lịch dừng máy đã được sản xuất phê duyệt

## 1. Mục tiêu và phạm vi

Trong SAP EAM/PM, xác định thiết bị đến hạn bảo dưỡng và bố trí lúc nào được dừng máy là hai quyết định khác nhau. Số đo có thể chứng minh đã đến hạn nhưng không tự thay thế phê duyệt dừng máy; ngược lại, có một khoảng dừng trống không chứng minh thiết bị đã đến hạn.

Bài này thuộc **SAP_FUNCTIONAL**, tập trung vào cấu hình và kiểm chứng quan hệ giữa dữ liệu chủ thiết bị, chứng từ số đo, kế hoạch bảo trì, thông báo, lệnh và lịch sản xuất. Sau bài học, người học có thể:

- Chọn đúng số đo hợp lệ mà hệ thống đã biết tại một thời điểm kiểm tra.
- Phân biệt thời điểm đo, thời điểm nhập hệ thống và thời điểm chạy kiểm tra điều kiện gọi lệnh.
- Đối chiếu số giờ vận hành với mốc bảo dưỡng mà không nhầm giờ lịch với giờ máy.
- Giải thích vì sao kết quả kiểm tra cuối ngày và sáng hôm sau khác nhau khi có dữ liệu nhập bù.
- Đặt phần công việc cần dừng máy vào đúng cửa sổ sản xuất đã duyệt, không chiếm công suất hai lần.
- Lưu chuỗi bằng chứng từ số đo đến quyết định lập lịch và phát hiện việc gọi lệnh trùng.

Chỉ dùng môi trường học hoặc bản sao kiểm thử. Các mã NM01, EQ-01, FL-01, MX-01, BT-22 và PM-22 là định danh giả lập. Bài không yêu cầu truy cập hay thay đổi hệ thống SAP đang vận hành.

## 2. Các khái niệm phải tách biệt

| Khái niệm | Ý nghĩa trong bài | Không được suy diễn thành |
|---|---|---|
| Thiết bị | EQ-01, đối tượng cần bảo dưỡng | Mọi máy có tên gần giống đều dùng chung số đo |
| Vị trí chức năng | FL-01, nơi lắp đặt thiết bị theo dữ kiện | Một bộ đếm có thể gán tùy ý cho mọi thiết bị tại vị trí này |
| Bộ đếm giờ vận hành | Giá trị tích lũy theo giờ máy | Thời gian trôi qua trên đồng hồ |
| Chứng từ số đo | Bằng chứng giá trị được đo và thời điểm đo | Lệnh bảo trì đã được tạo hoặc đã phát hành |
| Mốc đến hạn | Mốc đang kiểm tra là 2.000 giờ | Khoảng chênh 2.000 giờ tính thêm từ mọi số đo mới |
| Kế hoạch bảo trì | Quy định chu kỳ và cách lập lịch/gọi công việc | Bảng duyệt dừng máy của sản xuất |
| Thông báo, lệnh | BT-22 mô tả nhu cầu; PM-22 tổ chức công việc | Hai lần bảo dưỡng độc lập cần thực hiện hai lần |
| Cửa sổ dừng máy | 12:00–13:00 ngày 22/06/2026 đã được duyệt | Giấy phép vận hành máy vượt mọi giới hạn an toàn |
| Giờ công bảo trì | Tổng nỗ lực lao động cần xác nhận | Toàn bộ thời gian máy phải ngừng |

Trong SAP, counter là dạng đặc biệt của measuring point, gắn với đối tượng kỹ thuật và có đặc tính cùng đơn vị đo. Cần kiểm tra bộ đếm là giờ vận hành, không phải đại lượng như nhiệt độ. [SAP Learning: Creating and Maintaining a Counter for a Technical Object](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/creating-and-maintaining-a-counter-for-a-technical-object_de3287f2-aab5-4e90-8a24-2e7470aab874).

### Ba câu hỏi cho một kết luận đầy đủ

1. **Đến hạn chưa?** So số đo hợp lệ với mốc bảo dưỡng của đúng thiết bị, đúng chu kỳ.
2. **Hệ thống đã gọi công việc chưa?** Xem kết quả lập lịch, lịch sử lần gọi và thông báo/lệnh liên quan.
3. **Được thực hiện lúc nào?** Đối chiếu cửa sổ dừng đã duyệt, công suất và mức sẵn sàng của đội bảo trì.

Chỉ trả lời câu thứ nhất là chưa đủ để khẳng định “lệnh sẽ chạy lúc 12:00”.

## 3. Chuẩn bị dữ liệu chủ và bằng chứng

Trước khi so số, lập bảng đối chiếu sau trên bản sao kiểm thử hoặc biểu mẫu học tập.

| Nhóm kiểm tra | Nội dung phải xác minh | Dấu hiệu sai lệch |
|---|---|---|
| Đối tượng kỹ thuật | EQ-01 tại FL-01, đúng nhà máy/phạm vi được giao | Đọc bộ đếm của thiết bị khác |
| Bộ đếm | Đơn vị giờ, tính tích lũy, trạng thái sử dụng | Đổi phút thành giờ sai, nhầm số đo tức thời |
| Lịch sử | Chứng từ trước có giá trị 1.995; chứng từ mới có giá trị 2.001 | Chọn theo số chứng từ lớn nhất thay vì hiểu thời điểm đo |
| Tính hợp lệ | Kiểm tra chứng từ bị hủy, bản ghi sửa sai, thay bộ đếm hoặc quay vòng nếu có | Tự cho rằng mọi số tăng đều hợp lệ |
| Mốc bảo dưỡng | Mốc đến hạn hiện tại là 2.000 giờ; biết nguồn xác định mốc | Tự đặt mốc thành 3.995 hoặc tự suy chu kỳ tiếp theo |
| Kế hoạch và lần gọi | Đúng kế hoạch/hạng mục nếu có; lịch sử gọi và đối tượng đã sinh | Tạo thêm lệnh vì chưa tìm lệnh có sẵn |
| Lịch dừng | Ngày, giờ bắt đầu/kết thúc, phạm vi, người/bộ phận duyệt | Chỉ có nội dung “dừng trưa”, không có giờ và phạm vi |
| Nguồn lực | Công việc cần dừng máy, việc chuẩn bị, đội thợ, phụ tùng, dịch vụ | Có khoảng dừng nhưng thiếu người hoặc vật tư |
| Liên kết sản xuất | Xác minh thiết bị và công suất sản xuất bị ảnh hưởng | Coi EQ-01 và MX-01 là cùng một khóa dữ liệu |

**Không mặc định EQ-01 chính là mã máy MX-01 trong SAP.** EQ-01/FL-01 là đối tượng bảo trì; MX-01 là máy dùng trong bảng lịch giả lập. Khi triển khai, phải chứng minh mối liên hệ giữa đối tượng kỹ thuật, nơi thực hiện bảo trì và tài nguyên sản xuất chịu ảnh hưởng. Bài yêu cầu phối hợp vào cùng khoảng dừng đã duyệt, không cung cấp cấu hình liên kết tự động giữa các mã.

Nếu có thay bộ đếm hoặc quay vòng, không áp dụng trực tiếp phép so hai số hiển thị chưa được chuẩn hóa. Ghi nhận ngoại lệ và đối chiếu lịch sử theo cấu hình hệ thống trước khi kết luận. Nhánh NM-06 trong bài không có dữ kiện về các sự kiện này.

## 4. “Số đo cuối” phải gắn với thời điểm kiểm tra

### 4.1. Ba thời điểm khác nhau

- **Thời điểm đo:** lúc người vận hành đọc được giá trị thực tế trên bộ đếm.
- **Thời điểm ghi hệ thống:** lúc dữ liệu được nhập và có thể được xử lý trong hệ thống.
- **Thời điểm kiểm tra:** lúc báo cáo, tác vụ lập lịch hoặc người phụ trách đánh giá điều kiện đến hạn.

Chứng từ số đo SAP chứa thời điểm đo và giá trị đo; dữ liệu quản trị cũng cho phép nhận diện người tạo và người sửa. Để kiểm chứng nhập bù, cần đối chiếu thêm dấu vết ghi nhận hệ thống phù hợp với phiên bản và kênh nhập. Không thay giờ đo bằng giờ nhập. [SAP Help: Measurement Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/21aead0c98bd4755abdacd91c99e3393/726cb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

Trong bài, tất cả thời gian dùng giờ Việt Nam. Khi xuất báo cáo từ nguồn khác, ghi rõ quy ước múi giờ trước khi so sánh; không dịch giờ một cách ngầm định.

### 4.2. Hai cách nhìn không được trộn

**Nhìn tại thời điểm đang kiểm tra:** sử dụng dữ liệu hợp lệ đã có trong hệ thống lúc đó.

**Nhìn lại sau khi có dữ liệu nhập bù:** có thể xác định rằng một giá trị đã được đo trước đó, nhưng đến muộn. Cách nhìn này giải thích lại diễn biến thực tế, không được dùng để viết lại lịch sử rằng hệ thống đã biết dữ liệu ngay từ đầu.

Ví dụ, đến sáng 22/06 mới có chứng từ đo lúc 16:00 ngày 21/06. Báo cáo hiện tại có thể hiển thị số đo theo ngày 21/06; ảnh chụp kết quả kiểm tra cuối ngày 21/06 vẫn chỉ có dữ liệu đã biết tại thời điểm chạy.

Một bản xuất hiện tại không đủ để chứng minh chính xác “hệ thống đã thấy gì hôm qua” nếu không có nhật ký hoặc ảnh chụp dữ liệu tương ứng.

### 4.3. Quy tắc kiểm thử chọn số đo

Đối với phép kiểm tra học tập tại thời điểm T:

1. Lọc đúng EQ-01 và đúng bộ đếm giờ.
2. Chỉ xét chứng từ hợp lệ, đã có hiệu lực trong hệ thống ở thời điểm T.
3. Không dùng số đo có thời điểm đo sau T.
4. Trong tập còn lại, xác định bản ghi phù hợp mới nhất theo thời điểm đo; kiểm tra lịch sử sửa/hủy.
5. Nếu không có dữ liệu tin cậy, kết quả là “chưa đủ dữ liệu”, không phải “chưa đến hạn”.
6. Đối chiếu giá trị tích lũy đã xác minh với mốc đang đến hạn.

Đây là quy tắc kiểm chứng nghiệp vụ và tái dựng dữ liệu tại thời điểm kiểm tra, **không phải mô tả một thuật toán chuẩn duy nhất của mọi kế hoạch bảo trì SAP**. Chức năng chọn chứng từ và cách xử lý nhập bù phải được xác minh trên loại kế hoạch, phiên bản và cấu hình thực tế.

Không dùng riêng thứ tự tạo chứng từ: một số đo cũ nhập muộn không đương nhiên thay thế số đo mới hơn về thời điểm đo.

## 5. Từ đối chiếu ngưỡng đến lần gọi bảo trì

### 5.1. Phép so trong bài

Gọi R là số giờ tích lũy hợp lệ đã chọn, H là mốc đến hạn hiện tại:

~~~text
Nếu R < H:
    Chưa đạt mốc theo số đo đã biết; còn H - R giờ vận hành.
Nếu R = H:
    Đã đến mốc; phần vượt mốc bằng 0.
Nếu R > H:
    Đã vượt mốc; phần vượt bằng R - H giờ vận hành.
~~~

Không cộng R với số đo trước. Chênh lệch giữa hai số đo tích lũy cho biết mức tăng trong khoảng giữa hai lần đo, còn bản thân R là giá trị dùng để đối chiếu với mốc tích lũy hiện tại.

### 5.2. Không thay thế cơ chế lập lịch của SAP bằng một câu “lớn hơn là sinh lệnh”

Với kế hoạch theo hiệu suất, ngày dự kiến có thể dựa trên sản lượng vận hành ước tính và được cập nhật bằng chứng từ số đo. Call horizon là tham số ảnh hưởng thời điểm sinh đối tượng gọi, có thể sớm hơn ngày bảo dưỡng dự kiến. Vì vậy cần xem riêng ngày dự kiến, thời điểm gọi và lịch sử đối tượng đã tạo. [SAP Learning: Scheduling a Performance-Based Maintenance Strategy Plan](https://learning.sap.com/courses/exploring-preventive-maintenance-in-sap-s-4hana-asset-management/scheduling-a-performance-based-maintenance-strategy-plan_f24f6060-9aa8-4fed-b509-aa1eeca6acdf).

Khi kiểm thử chức năng, ghi nhận tối thiểu:

- Loại kế hoạch, đối tượng gọi và cách chạy lập lịch đang dùng.
- Mốc/chu kỳ áp dụng và căn cứ khởi đầu, không chỉ một con số trên báo cáo.
- Tham số liên quan như call horizon, khoảng thời gian lập lịch và yêu cầu hoàn tất lần gọi trước nếu được cấu hình.
- Lần chạy gần nhất, lần gọi đã có và thông báo/lệnh liên quan.
- Nhập số đo xong có tự chạy lập lịch không, hay phải chờ tác vụ/được chạy lại theo quy trình.

Không đặt giả định “lưu chứng từ lúc 08:00 thì SAP chắc chắn tạo PM-22 ngay lúc 08:00”. Theo dữ kiện bài, lần kiểm tra lúc 08:15 mới thấy đã đến hạn. Phải lưu kết quả của chính lượt kiểm tra này.

### 5.3. Xử lý khi đã có công việc tương ứng

Trước khi tạo mới, tra chuỗi tham chiếu thiết bị, kế hoạch/lần gọi nếu có, BT-22 và PM-22. Nếu công việc cho cùng nhu cầu đã tồn tại, cập nhật trạng thái đánh giá và lịch phù hợp thay vì tạo một lệnh thứ hai.

Không coi BT-22 và PM-22 là hai lần gọi riêng chỉ vì có hai mã. Trong nhánh bài tập, PM-22 được lập từ BT-22. Nếu môi trường học dùng kế hoạch tự sinh lệnh, phải chỉ rõ cách liên kết với chuỗi này; không tự nhận BT-22 là một đối tượng đã được kế hoạch sinh ra khi chưa có bằng chứng.

## 6. Đề thực hành NM-06: dữ liệu cần dùng

Chỉ sử dụng nhánh lập lịch hữu hạn và bảo trì dưới đây, độc lập với các lệnh sản xuất và ca thu hồi khác. Không cộng chi phí bảo trì vào lệnh sản xuất đã chốt giá thành.

### 6.1. Thiết bị và số đo

| Dữ kiện | Giá trị |
|---|---|
| Nhà máy, kỳ học tập | NM01, tháng 06/2026 |
| Thiết bị, vị trí | EQ-01 tại FL-01 |
| Mốc bảo dưỡng đang đối chiếu | 2.000 giờ vận hành |
| Số đo trước | 1.995 giờ |
| Số đo mới | 2.001 giờ |
| Thời điểm đo mới | 16:00 ngày 21/06/2026 |
| Thời điểm nhập bù | 08:00 ngày 22/06/2026 |
| Lượt kiểm tra cuối ngày 21/06 | Chỉ nhìn thấy 1.995 giờ |
| Lượt kiểm tra tiếp theo | 08:15 ngày 22/06 |
| Công việc liên quan | Từ thông báo BT-22 lập lệnh PM-22 |
| Khoảng dừng đã duyệt | 12:00–13:00 ngày 22/06 |
| Công nội bộ | 1,5 giờ, gồm 30 phút chuẩn bị ngoài giờ dừng máy |

Không có dữ kiện về thời điểm của số đo 1.995, mức vận hành bình quân, lần hoàn tất bảo dưỡng trước hay chu kỳ tiếp theo. Không tự dựng các dữ kiện đó.

### 6.2. Ràng buộc sản xuất ngày 22/06

Máy MX-01 có một ca 08:00–17:00, không chạy song song.

| Hạng mục | Thời lượng | Ràng buộc |
|---|---:|---|
| Lệnh A | 4 giờ | Hạn 12:00; công đoạn phải liên tục |
| Lệnh B | 3 giờ | Hạn 17:00; công đoạn phải liên tục |
| Đổi sản phẩm | 1 giờ | Phải liên tục, giữa A và B |
| Dừng bảo trì | 1 giờ | 12:00–13:00 đã được duyệt |

Các phép thử bổ sung:

- Đảo thứ tự B rồi A.
- Dừng thêm 30 phút sau 13:00, xét riêng trường hợp có và không có duyệt tăng ca.
- A đã cố định; có đề nghị chèn lệnh gấp 60 phút vào 08:00–12:00.

### 6.3. Yêu cầu người học

1. Lập bảng hai lượt kiểm tra với số đo nhìn thấy, phần còn thiếu/vượt ngưỡng và kết luận.
2. Chỉ rõ lúc nào hệ thống biết số đo 2.001 và lúc nào số đó được đo.
3. Giải thích vì sao không thể tính chính xác thời điểm EQ-01 chạm 2.000 giờ.
4. Đề xuất lịch A, bảo trì, đổi sản phẩm và B, bảo đảm tính liên tục.
5. Tách 30 phút chuẩn bị khỏi phần cần dừng máy; nêu bằng chứng còn phải kiểm tra.
6. Xác định cách xử lý ba phép thử bổ sung mà không sửa ngầm hạn giao.
7. Lập chuỗi hồ sơ chứng minh chỉ có một nhu cầu bảo dưỡng tương ứng được xử lý.

**Hãy hoàn thành bảng và lịch trước khi đọc phần tự đối chiếu.**

## 7. Tự đối chiếu: kết quả về số đo

### 7.1. Hai lượt kiểm tra

| Lượt kiểm tra | Số đo hợp lệ hệ thống nhìn thấy theo đề | Tính toán | Kết luận theo dữ liệu lúc đó |
|---|---:|---|---|
| Cuối ngày 21/06 | 1.995 giờ | 2.000 − 1.995 = 5 giờ | Chưa đạt mốc theo số đo đã biết |
| 08:15 ngày 22/06 | 2.001 giờ, đã nhập lúc 08:00 | 2.001 − 2.000 = 1 giờ | Đã đến và vượt mốc 1 giờ vận hành |

Lượt kiểm tra cuối ngày không chứng minh thiết bị thực tế còn dưới mốc. Số đo 2.001 đã được đọc lúc 16:00 nhưng chưa vào hệ thống. Kết luận đúng phải có giới hạn: **“chưa đạt mốc theo dữ liệu đã biết lúc kiểm tra”**.

Từ dữ liệu đến muộn, ta biết tại 16:00 ngày 21/06 thiết bị đã vượt mốc. Không có đủ chuỗi số đo để xác định chính xác thời điểm chạm 2.000 giờ. Cũng không có cơ sở xác nhận thiết bị được phép tiếp tục chạy đến trưa 22/06; quyết định an toàn và quyền vận hành phải theo quy trình tại nhà máy.

### 7.2. Ba chênh lệch không cùng đơn vị ý nghĩa

~~~text
Tăng bộ đếm giữa hai số đo:       2.001 - 1.995 = 6 giờ vận hành
Độ trễ nhập số đo mới:           21/06 16:00 → 22/06 08:00 = 16 giờ lịch
Từ nhập đến lượt kiểm tra sau:   22/06 08:00 → 22/06 08:15 = 15 phút lịch
~~~

Không suy ra máy đã chạy 16 giờ. Không suy ra 6 giờ vận hành xảy ra trọn trong khoảng 16 giờ trễ nhập vì thời điểm của số đo 1.995 chưa được cho. Không lấy 16 giờ lịch cộng vào bộ đếm thành 2.017 giờ.

Mốc 2.000 là mốc tích lũy đang kiểm tra, không phải chỉ dẫn cộng thêm 2.000 vào 1.995. Không tự xác định mốc bảo dưỡng kế tiếp là 4.000: cần biết chu kỳ, cách khởi đầu và quy tắc hoàn tất của kế hoạch.

## 8. Tự đối chiếu: lịch dừng và công suất

### 8.1. Lịch đáp ứng đầy đủ dữ kiện

| Khoảng ngày 22/06 | Công việc trên MX-01 | Đối chiếu |
|---|---|---|
| 08:00–12:00 | Lệnh A | Liên tục 4 giờ, đúng hạn |
| 12:00–13:00 | Dừng bảo trì theo khoảng đã duyệt | Không xếp sản xuất hoặc đổi sản phẩm vào đây |
| 13:00–14:00 | Đổi sản phẩm | Liên tục 1 giờ |
| 14:00–17:00 | Lệnh B | Liên tục 3 giờ, đúng hạn |

Tổng thời gian ca là 9 giờ lịch: 4 giờ A + 1 giờ dừng + 1 giờ đổi sản phẩm + 3 giờ B. Sau khi trừ dừng bảo trì, 8 giờ khả dụng đã dùng hết cho sản xuất và đổi sản phẩm.

Không trừ thêm 1 giờ bảo trì lần nữa để báo chỉ còn 7 giờ. Không coi 12:00–13:00 là giờ trống cho sản xuất chỉ vì trên bảng lệnh sản xuất chưa có A hoặc B.

### 8.2. Vì sao 1,5 giờ công không buộc máy dừng 1,5 giờ?

Theo đề, trong 1,5 giờ công có 30 phút chuẩn bị ngoài giờ dừng máy. Vì vậy không được kéo cửa sổ dừng 12:00–13:00 thành 12:00–13:30 chỉ bằng cách sao chép tổng giờ công.

Phải tách:

- Phần chuẩn bị 30 phút không đòi hỏi chiếm dụng máy.
- Phần công việc cần dừng máy được bố trí trong 12:00–13:00.
- Thời điểm bàn giao, kiểm tra và cho phép chạy lại phải khớp quy trình đã duyệt.

Một phương án minh họa là chuẩn bị 11:30–12:00, nhưng đây **không phải giờ chuẩn bị đã được đề cho hoặc đã được phê duyệt**. Chỉ chấp nhận phương án này nếu có người sẵn sàng và xác nhận việc chuẩn bị không ảnh hưởng lệnh A. Nếu cần thao tác trực tiếp trên máy, không được ngầm gọi đó là “chuẩn bị ngoài giờ dừng” để lách lịch.

Số giờ công không luôn bằng thời lượng công đoạn khi có nhiều người. Trong kiểm thử phải xem cả số người, thời lượng và nhu cầu dừng; không suy quan hệ đó từ tổng chi phí nhân công.

### 8.3. Ba phép thử xung đột

**Đảo thứ tự B rồi A:** A không thể hoàn tất trước 12:00 vì riêng B và A đã cần 7 giờ, chưa tính đổi sản phẩm và khoảng dừng. Phương án bị loại theo hạn A; không sửa hạn để làm lịch “đạt”.

**Dừng thêm 30 phút sau 13:00:** đổi sản phẩm sớm nhất 13:30–14:30; B chạy 14:30–17:30 nếu được duyệt tăng ca. Không có duyệt thì chuyển toàn bộ công đoạn B sang ca khả dụng tiếp theo, kiểm tra đủ 3 giờ liên tục và báo lại ngày giao. Đề không cho ca tiếp theo nên không tự gán một ngày/giờ cụ thể.

**Chèn lệnh gấp 60 phút vào 08:00–12:00 khi A đã cố định:** từ chối phương án chèn vào chính máy này. Không chạy song song, không cắt A và không dùng giờ dừng bảo trì. Cần xin thêm công suất hoặc thương lượng lại hạn; lịch chỉ được cập nhật sau quyết định có thẩm quyền.

## 9. Quy trình kiểm chứng trên môi trường SAP thử

Các bước dưới đây mô tả nhiệm vụ nghiệp vụ, không giả định mọi hệ thống có cùng ứng dụng, tên nút hay cơ chế phê duyệt. Ghi rõ phiên bản và công cụ thực tế được dùng.

### Bước 1: Chụp trạng thái trước kiểm tra

Lưu EQ-01/FL-01, bộ đếm và đơn vị, số đo đang nhìn thấy, mốc 2.000, thời điểm chạy và kết quả. Với lượt cuối ngày 21/06, phải thể hiện 1.995 và việc số đo nhập bù chưa có tại lượt đó.

Không dùng ảnh hiện tại có số đo 2.001 rồi gắn nhãn “cuối ngày 21/06”.

### Bước 2: Xác minh chứng từ nhập bù

Đối chiếu giá trị 2.001, giờ đo 16:00 ngày 21/06 và dấu vết nhập lúc 08:00 ngày 22/06. Kiểm tra đúng thiết bị/bộ đếm, đơn vị, trạng thái chứng từ và tham chiếu nguồn.

Nếu có bản ghi đến muộn khác, phải xem thời điểm đo và lịch sử xử lý thay vì lấy bản ghi vừa nhập làm “số đo cuối” một cách máy móc.

### Bước 3: Kiểm tra điều kiện gọi lúc 08:15

Chạy hoặc xem kết quả lượt kiểm tra được phép trong bản sao. Kết quả mong đợi của phép đối chiếu ngưỡng là đã vượt 1 giờ. Sau đó xem riêng lịch sử kế hoạch và đối tượng đã có.

Nếu chưa có lệnh như mong đợi, kiểm tra nguồn dữ liệu và cơ chế chạy lập lịch trước. Không tạo hàng loạt lệnh thủ công để che việc tác vụ chưa chạy.

### Bước 4: Đối chiếu BT-22 và PM-22

Xác minh đúng nhu cầu, đúng đối tượng kỹ thuật và chỉ một chuỗi xử lý. Nếu đã có PM-22, ghi nhận tham chiếu và trạng thái thay vì sinh thêm lệnh cho cùng lần bảo dưỡng.

Giữ nguyên số đo gốc. Khi phát hiện nhập sai, sửa/hủy theo chức năng được hỗ trợ và lưu dấu vết; không sửa dữ liệu nguồn chỉ để đưa giá trị về dưới 2.000.

### Bước 5: Chốt khoảng thực hiện

Đối chiếu phê duyệt dừng 12:00–13:00 ngày 22/06, danh sách công việc cần dừng và phần chuẩn bị. Kiểm tra người, phụ tùng và dịch vụ sẵn sàng đúng giờ, cùng điều kiện bàn giao.

SAP S/4HANA Cloud Public Edition có cơ chế chuẩn bị và lập lịch công việc; planning buckets có thể hỗ trợ gom công việc theo cửa sổ bảo trì thống nhất với sản xuất. Chỉ sử dụng chức năng thực sự được triển khai trong hệ thống học, không coi việc thuộc một bucket là bằng chứng mọi thao tác đã được duyệt dừng. [SAP Learning: Preparing and Scheduling Maintenance](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-asset-management/preparing-and-scheduling-maintenance_d3f8d22b-951d-422e-bca6-abb3f2e60026).

### Bước 6: Đối chiếu ảnh hưởng lên lịch sản xuất

Xem đồng thời cửa sổ dừng, A, thời gian đổi sản phẩm và B. Chứng minh lịch cuối không chồng lấn trên MX-01 và không vượt hạn.

Không giả định chỉ tạo PM-22 là SAP tự động chặn mọi lệnh sản xuất. Cần kiểm thử cấu hình tích hợp và quy trình đang dùng. Nếu môi trường chưa có liên kết công suất, phải ghi rõ kiểm tra thủ công và bằng chứng hai bộ phận cùng dùng một lịch.

### Bước 7: Kiểm tra sau thay đổi và bàn giao

Khi có dừng kéo dài hoặc đổi thứ tự, chạy lại kiểm tra công suất và hạn giao. Lưu lịch trước/sau, người duyệt thay đổi, điều kiện tăng ca nếu có và tác động đến B.

Không đóng kết quả “đạt” chỉ vì lệnh bảo trì tồn tại. Kết quả phải đồng thời đáp ứng dữ liệu số đo, một chuỗi công việc phù hợp và lịch được phê duyệt.

## 10. Ma trận kiểm thử và tiêu chí chấp nhận

Các trường hợp ngoài dữ liệu gốc dưới đây là biến thể kiểm thử độc lập. Khôi phục trạng thái trước mỗi biến thể; không gộp các thay đổi thành lịch chính.

| Mã kiểm thử | Đầu vào hoặc thao tác | Kết quả cần kiểm chứng |
|---|---|---|
| KT-01 | Xem lượt cuối ngày 21/06 | Chỉ thấy 1.995; kết luận có giới hạn theo dữ liệu đã biết |
| KT-02 | Xem lượt 08:15 ngày 22/06 sau nhập bù | Thấy 2.001; vượt mốc 1 giờ; lưu giờ đo và giờ nhập riêng |
| KT-03 | Biến thể R đúng bằng 2.000 | Đã đến hạn, không dùng điều kiện chỉ chấp nhận R lớn hơn H |
| KT-04 | Số đo cũ được nhập sau một số đo mới hơn | Không chọn riêng theo giờ nhập; kiểm tra lịch sử và quy tắc hệ thống |
| KT-05 | Bộ đếm/đơn vị không khớp | Không kết luận cho EQ-01; nêu lỗi dữ liệu cần xử lý |
| KT-06 | Chứng từ không hợp lệ hoặc bị hủy | Không dùng như bằng chứng số đo hợp lệ; đối chiếu bản sửa nếu có |
| KT-07 | Chạy lại kiểm tra cùng số đo và cùng nhu cầu | Không tạo thêm công việc trùng; lưu tham chiếu BT-22/PM-22 có sẵn |
| KT-08 | Lịch A → bảo trì → đổi sản phẩm → B | Hoàn tất A 12:00, B 17:00; không chồng lấn |
| KT-09 | Đổi thứ tự B → A | Không đạt hạn A, không tự sửa hạn |
| KT-10 | Dừng thêm 30 phút, có duyệt tăng ca | B sớm nhất xong 17:30; lưu phê duyệt và lịch mới |
| KT-11 | Dừng thêm 30 phút, không duyệt tăng ca | Chuyển B sang ca phù hợp tiếp theo; chưa đủ dữ kiện để ghi ngày cụ thể |
| KT-12 | Chèn lệnh gấp vào đoạn A đã cố định | Phương án bị từ chối, có lý do và hướng xin công suất/đổi hạn |
| KT-13 | Đưa toàn bộ 1,5 giờ công vào thời gian dừng | Phát hiện nhầm giờ công với dừng máy; tách phần chuẩn bị theo đề |

“Không tạo trùng”, “từ chối lịch chồng” và “chỉ dùng giờ dừng đã duyệt” là **tiêu chí chấp nhận cần kiểm chứng**, không phải lời khẳng định mọi cài đặt SAP mặc định đều tự chặn. Nếu chưa có kiểm soát tự động, ghi rõ điểm kiểm soát thủ công và người chịu trách nhiệm.

## 11. Bộ bằng chứng tối thiểu và cách báo sai lệch

Một hồ sơ kiểm thử hoàn chỉnh nên truy được theo chuỗi:

~~~text
EQ-01 tại FL-01
  → bộ đếm giờ và chứng từ số đo
  → mốc đang đến hạn + kết quả lượt kiểm tra
  → kế hoạch/lần gọi nếu có
  → BT-22 → PM-22
  → phê duyệt dừng 12:00–13:00
  → lịch MX-01: A / bảo trì / đổi sản phẩm / B
  → xác nhận thực hiện và bàn giao theo quy trình
~~~

Không có một màn hình duy nhất thay thế toàn bộ chuỗi bằng chứng. Với mỗi sai lệch, ghi:

| Trường | Nội dung nên có |
|---|---|
| Sai lệch | Ví dụ: lượt kiểm tra vẫn dùng 1.995 sau khi chứng từ 2.001 đã được nhập |
| Thời điểm và phạm vi | Lượt 08:15 ngày 22/06, đúng đối tượng/bộ đếm |
| Kỳ vọng | Phép đối chiếu ngưỡng nhận diện đã vượt 1 giờ |
| Thực tế | Giá trị, bộ lọc, trạng thái hoặc lịch sử đang thấy |
| Bằng chứng | Chứng từ số đo, nhật ký nhập, kết quả lượt kiểm tra, tham chiếu lệnh |
| Bước điều tra | Kiểm tra bộ lọc thời điểm, dữ liệu hợp lệ, lần chạy và cấu hình |
| Tác động | Có thể bỏ sót nhu cầu hoặc đặt lịch sai; chưa khẳng định nguyên nhân khi chưa xác minh |

Không quy mọi sai lệch cho “SAP không tự động”. Cần phân loại: nhập bù, sai đối tượng/đơn vị, chưa chạy lập lịch, tham số kế hoạch, lệnh đã tồn tại hoặc lịch sản xuất chưa cập nhật.

### Liên hệ kiểm soát chi phí, không mở rộng phạm vi

Tách giờ công và giờ dừng không có nghĩa bỏ 30 phút chuẩn bị khỏi công bảo trì. Trong nhánh PM-22, toàn bộ 1,5 giờ × 200.000 đồng là 300.000 đồng công. Vật tư ròng 150.000 đồng và dịch vụ 250.000 đồng đưa tổng chi phí về 700.000 đồng, quyết toán cho CC-01 theo dữ kiện.

Chỉ dùng các số này để phát hiện hệ quả của việc bỏ sót hoặc ghi hai lần công việc. Không cộng chúng vào MO-06 đã chốt giá thành. Nếu chi phí dịch vụ đã ghi khi nghiệm thu, hóa đơn khớp không được làm tăng chi phí lần nữa. Bài này không thực hiện quy trình hạch toán hoặc quyết toán trên hệ thống thật.

## 12. Checklist hoàn thành bài

- [ ] Đúng EQ-01, FL-01 và đúng bộ đếm giờ; không đồng nhất mã với MX-01 khi chưa xác minh liên kết.
- [ ] Mốc đang đối chiếu là 2.000 giờ; không tự dựng chu kỳ hoặc mốc kế tiếp.
- [ ] Có đủ ba thời điểm: đo, ghi hệ thống và kiểm tra.
- [ ] Hai lượt kiểm tra được giải thích bằng dữ liệu có sẵn tại từng thời điểm.
- [ ] Kết quả là còn 5 giờ theo dữ liệu cũ, sau đó vượt 1 giờ theo số đo mới.
- [ ] Không nhầm 16 giờ trễ nhập với 16 giờ máy; không tính chính xác thời điểm chạm ngưỡng khi thiếu dữ liệu.
- [ ] Đã kiểm tra lịch sử gọi và BT-22/PM-22 để tránh xử lý trùng.
- [ ] Phần cần dừng nằm trong 12:00–13:00 đã duyệt; 30 phút chuẩn bị được kiểm tra riêng.
- [ ] Lịch chính giữ A 08:00–12:00, đổi sản phẩm 13:00–14:00, B 14:00–17:00.
- [ ] Biến thể kéo dài dừng phân biệt rõ có/không duyệt tăng ca; không chèn lệnh gấp vào A.
- [ ] Có bằng chứng lịch trước/sau và các phê duyệt liên quan, không chỉ có mã lệnh.

**Điểm nhớ:** số đo cho biết mức vận hành đã ghi nhận; thời điểm nhập quyết định lúc hệ thống có thể biết; cơ chế lập lịch quyết định lần gọi; phê duyệt và công suất quyết định khi nào thực hiện. Kiểm chứng đúng phải nối được cả bốn lớp này.

