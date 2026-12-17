# Cấu hình quy tắc tạo freight unit, dữ liệu tuyến và lựa chọn nhà vận tải để lập freight order hoặc booking

## 1. Mục tiêu và phạm vi bài học

Một kế hoạch vận tải có thể sai ngay từ lúc tạo nhu cầu: gộp hàng của hai ngày thành một chuyến, dùng sai đơn vị tải trọng, chọn nhà vận tải không còn hiệu lực hoặc coi một bảng xếp hạng là xác nhận nhận chuyến. Bài học xây dựng một cấu hình thử có thể truy ngược từ delivery đến freight unit và freight order, rồi kiểm tra từng điểm sai đó.

Sau bài này, người học có thể:

- Viết đặc tả quy tắc tạo freight unit, gồm điều kiện áp dụng, đơn vị và nguyên tắc tách/gộp.
- Lập bảng dữ liệu tuyến có hướng, điểm đi/đến, thời gian, hiệu lực và nhà vận tải được phép phục vụ.
- Tách kiểm tra khả thi khỏi xếp hạng nhà vận tải và khỏi bước giao thầu.
- Giải thích khi nào dùng freight order đường bộ, khi nào cần thiết kế một nhánh freight booking riêng.
- Đối chiếu số lượng, tải trọng, lịch hẹn và chứng từ sau khi thay đổi cấu hình.

Đây là thiết kế và bài thực hành trong môi trường thử của SAP Functional. Không yêu cầu gửi thầu, đặt chỗ hoặc truyền thông điệp ra nhà vận tải thật. Các tên quy tắc tự đặt bên dưới là nhãn cấu hình của bài, không phải đối tượng SAP được cung cấp sẵn.

Tên ứng dụng, đường dẫn cấu hình và tính năng có thể khác giữa SAP TM độc lập, TM nhúng trong SAP S/4HANA, các bản phát hành và phạm vi triển khai. Trước khi thao tác, ghi rõ sản phẩm, release, mô hình triển khai, quyền người dùng và chức năng được cấp trong môi trường học. Không dùng một đường dẫn IMG của phiên bản khác làm bằng chứng rằng hệ thống hiện tại đã được cấu hình đúng.

## 2. Bốn lớp quyết định cần tách riêng

| Lớp | Câu hỏi nghiệp vụ | Bằng chứng cần giữ |
|---|---|---|
| Nhu cầu nguồn và tích hợp | Đơn hoặc delivery nào tạo nhu cầu vận tải? | Khóa nguồn, dòng, lượng mở và mốc cập nhật |
| Freight unit building | Hàng nào có thể ở cùng một đơn vị lập kế hoạch? Khi nào phải tách? | Quy tắc thực sự được xác định, nhóm hàng và lượng từng FU |
| Tuyến và lập kế hoạch | Có thể chở hàng từ điểm đi đến điểm đến trong khung thời gian và tải cho phép không? | Điểm dừng, lịch, tài nguyên, tải và thông báo kiểm tra |
| Carrier selection và giao thầu | Đối tác nào phù hợp; đã chấp nhận chuyến chưa? | Danh sách ứng viên, lý do loại, xếp hạng, quyết định và phản hồi |

Một thay đổi ở lớp đầu có thể làm thay đổi các lớp sau. Tuy nhiên, không nên sửa cả bốn lớp cùng lúc rồi kết luận “hệ thống chạy được”. Khi kiểm thử, thay một điều kiện, giữ các điều kiện còn lại ổn định và so trước/sau.

Theo tài liệu SAP, freight unit được tạo từ chứng từ tiền nhiệm và freight unit building rule; quan hệ giữa nhu cầu nguồn và FU có thể là nhiều-nhiều. Vì vậy, không đặt quy tắc chung “mỗi delivery luôn có đúng một FU”. Trong bài này, số FU dự kiến chỉ có ý nghĩa dưới một cấu hình thử được công bố rõ. [SAP Learning: Creating Freight Units](https://learning.sap.com/courses/planning-and-execution-in-sap-s-4hana-transportation-management/creating-freight-units).

## 3. Dữ liệu thử TM-08 được sử dụng

### 3.1. Phần dữ liệu cần cho cấu hình vận tải

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg. Bài chỉ kiểm tra chiều giao cho KH-08; không lấy tuyến mua hàng làm chiều ngược mặc định.

- SO-08 bán 75 chiếc HH-08 cho KH-08.
- DL-81 giao 50 chiếc từ A01 ngày 10/06.
- DL-82 giao 25 chiếc từ A02 ngày 11/06, sau khi khách duyệt dời lịch nhận một ngày.
- FO-81 chở DL-81; FO-82 chở DL-82.
- Xe thử có tải tối đa 50 kg.
- Thời điểm khách duyệt đổi lịch FO-82 là 09:00 ngày 10/06.
- Phiếu xuất DL-82 tới ERP ngày 12/06, nhưng ngày xuất thực tế vẫn là 11/06. Cập nhật đến muộn không tạo thêm chuyến.

| Chuyến | Xuất kho thực tế | Hẹn ban đầu | Hẹn được duyệt gần nhất | Khách nhận thực tế | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Các mốc xuất và nhận thực tế là dữ liệu để đối chiếu sau thực hiện. Không nhập chúng như thông tin đã biết trước vào một lần thử lập kế hoạch tại thời điểm trước ngày giao.

### 3.2. Cước mẫu và ranh giới kế toán

Biểu cước của bài là 200.000 đồng/chuyến, cộng 8.000 đồng/kg thực giao, cộng phụ phí 50.000 đồng một lần cho mỗi chuyến. Tổng cước bán hợp lệ của hai chuyến là 1.100.000 đồng. Nhà vận tải VC-02 yêu cầu 1.150.000 đồng do tính lặp một phụ phí; chỉ chấp nhận 1.100.000 sau điều chỉnh.

Cước này thuộc chi phí bán hàng theo giả định dữ liệu. Không trộn với hóa đơn cước mua IN-08 của VC-01 là 1.000.000 đồng. Trong bài cấu hình, có thể dùng kết quả cước dự kiến làm một tiêu chí so sánh, nhưng chưa đủ căn cứ ghi nhận một khoản phải trả hoặc thanh toán.

### 3.3. Những dữ kiện chưa có

Bộ dữ liệu không cung cấp địa chỉ giao chi tiết, mã location SAP, quãng đường, thời gian vận chuyển chuẩn, lịch tài nguyên đầy đủ hoặc báo giá của nhà vận tải thứ hai.

Trong sandbox:

1. Ánh xạ K01 và điểm nhận KH-08 vào location thử đã được người quản lý môi trường phê duyệt.
2. Ghi lại mã ánh xạ thực tế trong biên bản, không thay mã nghiệp vụ của tình huống.
3. Khai báo lịch và thời gian chạy dưới dạng giả định kiểm thử riêng nếu bài cần chúng.
4. Không suy thời gian chuẩn bằng cách lấy giờ nhận thực tế trừ giờ xuất.
5. Khi dữ liệu chưa đủ để chứng minh khả thi, kết luận “chưa đủ dữ liệu”, không kết luận kế hoạch đạt.

## 4. Đặc tả freight unit building rule trước khi cấu hình

### 4.1. Viết bảng quyết định tối thiểu

Chọn một quy tắc thử có nhãn `LAB_TM08_ROAD`. Nhãn này chỉ dùng trong tài liệu và sandbox. Bảng dưới là thiết kế nghiệm thu của bài, không tuyên bố một bộ giá trị chuẩn áp dụng cho mọi hệ thống SAP.

| Thuộc tính | Thiết kế thử | Lý do |
|---|---|---|
| Phạm vi | Nhu cầu giao HH-08 từ K01 đến KH-08, đường bộ | Không lẫn với cước mua hoặc nhánh khác |
| Cách chia ở ca cơ sở | Giữ riêng từng delivery và khung giao đã duyệt | Hai chuyến ở hai ngày khác nhau |
| Lượng quan trọng | Trọng lượng, kg | So trực tiếp với tải xe |
| Giới hạn chia FU | 50 kg trong thiết kế thử | Không để một FU thử vượt tải của xe mẫu |
| Đơn vị hàng | Chiếc; 1 chiếc = 1 kg theo dữ liệu | Bảo toàn cả lượng hàng và trọng lượng |
| Nguyên tắc làm tròn | Không tạo phần lẻ chiếc | HH-08 là hàng đếm chiếc |
| Điều kiện không gộp | Khác điểm đến hoặc khung giao không tương thích | Tránh lập một FU không thể thực hiện như kế hoạch |
| Thay đổi nguồn | Theo chính sách thay đổi của môi trường và lưu dấu trước/sau | Không tạo lượng trùng khi nguồn được cập nhật |

Phải lưu bản cấu hình thực tế xác nhận thiết kế này được thực thi bằng cơ chế nào. Một nhãn hay bảng đặc tả không tự làm hệ thống tách FU theo delivery. Nếu chiến lược hoặc điều kiện đang dùng không đáp ứng thiết kế, dừng thử và điều chỉnh trong môi trường được phép.

### 4.2. Tìm quy tắc thực sự đã được hệ thống sử dụng

Đừng chỉ mở đối tượng quy tắc rồi thấy “50 kg”. Cần theo dấu từ nhu cầu đang thử đến kết quả xác định quy tắc:

1. Chọn đúng nguồn thử và mốc dữ liệu.
2. Xác định đường tích hợp đang tạo hoặc cập nhật nhu cầu vận tải.
3. Kiểm tra điều kiện xác định FUBR, quy tắc gán và trường hợp dự phòng của triển khai.
4. Ghi lại kết quả xác định thực tế, không chỉ tên mong muốn.
5. Đối chiếu kết quả FU với đặc tả.

SAP mô tả việc xác định FUBR trong logistics integration profile có thể đi qua điều kiện, giá trị quy tắc gán và thiết lập chuẩn. `Critical quantity`, `split quantity` và khả năng cho phép tách dòng là các yếu tố cần kiểm tra khi thiết kế giới hạn chia FU. [SAP Learning: Creating Freight Units](https://learning.sap.com/courses/planning-and-execution-in-sap-s-4hana-transportation-management/creating-freight-units).

### 4.3. Phân biệt giới hạn FU với tải xe

Một giới hạn chia FU có thể giúp tránh FU quá lớn, nhưng chưa chứng minh freight order đáp ứng tải xe. Ví dụ hai FU lần lượt 30 và 25 kg đều nhỏ hơn 50 kg. Khi gán cùng lên một xe 50 kg, tải tổng vẫn là 55 kg.

Do đó, bài thử cần hai phép kiểm độc lập:

- **Sau tạo FU:** tổng lượng và trọng lượng còn đúng với nhu cầu; từng FU phù hợp quy tắc chia.
- **Sau lập FO:** tổng tải của các FU hoặc phần lượng được gán lên tài nguyên không vượt tải cho phép.

Bổ sung kiểm tra thể tích, kích thước, thiết bị, hàng không tương thích hoặc ràng buộc xếp hàng nếu sandbox có dữ liệu tương ứng. Không tự gán thể tích bằng 0 rồi dùng đó để khẳng định xe đủ chỗ.

## 5. Dữ liệu tuyến: từ quan hệ địa lý đến một kế hoạch có thời gian

### 5.1. Kiểm tra tuyến có hướng và hiệu lực

Lập bảng ánh xạ:

| Dữ liệu | Cần xác minh | Lỗi phải bắt được |
|---|---|---|
| Điểm xuất | Location thử đại diện đúng K01 | Chọn location của kho khác |
| Điểm nhận | Location thử đúng nơi nhận KH-08 | Chọn nhầm đối tác hoặc địa điểm |
| Hướng tuyến | Từ K01 đến điểm nhận | Chỉ có tuyến ngược nhưng vẫn nhận là hợp lệ |
| Phương thức | Đường bộ trong ca cơ sở | Lẫn điều kiện của chặng biển/hàng không |
| Thời gian hiệu lực | Bao phủ ngày thử | Dùng dòng tuyến hết hiệu lực |
| Nhà vận tải | Có trong phạm vi tuyến theo dữ liệu thử | Đối tác tồn tại nhưng không được chọn cho tuyến |
| Lịch và múi giờ | Giờ Việt Nam; lịch đang được dùng | Chuyển ngày do đọc sai múi giờ |
| Tải tài nguyên | 50 kg theo ca thử | Nhầm kg với chiếc hoặc tấn |

SAP cho phép mô tả transportation lane theo location hoặc vùng, với phương tiện, nhà vận tải và phạm vi lập kế hoạch. Vì vậy, kiểm tra một lane phải bao gồm địa lý, chiều và hiệu lực, không chỉ kiểm tra tên tuyến. [SAP Help: Definition of Transportation Lanes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/e17beda3d08a4bff9bd80a8bf90dd3ea.html?locale=en-US&state=PRODUCTION&version=2025.002).

### 5.2. Bảo toàn lịch hẹn đã được duyệt

FO-82 phải mang hẹn mới 11/06 11:00 cho phép thử sau khi nhận phê duyệt đổi lịch. Đồng thời, hồ sơ vẫn giữ hẹn gốc 10/06 11:00 để giải thích thay đổi. Cần lưu:

- Giá trị cũ và mới.
- Thời điểm phê duyệt: 09:00 ngày 10/06.
- Đối tượng, dòng hoặc chuyến chịu ảnh hưởng.
- Ai phê duyệt theo vai trò giả lập.
- Các đối tượng kế hoạch cần cập nhật lại.
- Tình trạng phản hồi của nhà vận tải sau thay đổi, nếu phép thử đã đến bước đó.

Không viết đè ngày cũ mà mất lịch sử. Cũng không tiếp tục dùng ngày cũ cho kế hoạch hiện hành chỉ vì nó là giá trị đầu tiên được truyền sang TM.

Ở môi trường thử, thiết lập cảnh báo hay chặn kế hoạch khi cập nhật nguồn mâu thuẫn với phần đã cố định hoặc đã thực hiện phải theo chính sách được duyệt. Không tự “xây lại mọi FU” của một chuyến đã xuất để làm cho màn hình hết cảnh báo.

### 5.3. Không dùng số thực tế để hợp thức hóa kế hoạch

Nếu một phương án chạy vượt khung hẹn, bảng xếp hạng nhà vận tải không làm phương án đó trở nên khả thi. Nếu chưa có thời gian chạy chuẩn hoặc lịch tài nguyên, đánh dấu thiếu dữ liệu.

Ngược lại, việc FO-82 thực tế trễ 20 phút không tự chứng minh cấu hình tuyến sai. Cần phân biệt ít nhất ba khả năng:

1. Kế hoạch ban đầu đã không khả thi.
2. Kế hoạch khả thi nhưng thực hiện bị chậm.
3. Sự kiện được ghi nhận muộn hoặc dùng sai thời điểm.

Biên bản phải chỉ ra đang kiểm tra khả năng lập kế hoạch hay đang đánh giá thực hiện.

## 6. Thiết kế carrier selection có thể giải thích

### 6.1. Lọc ứng viên trước khi so sánh

Bảng lựa chọn cho ca thử cần tối thiểu:

| Câu hỏi | Đạt khi | Bằng chứng |
|---|---|---|
| Đúng tuyến và thời gian? | Đối tác có phạm vi phục vụ phù hợp ngày thử | Dữ liệu tuyến và hiệu lực |
| Đáp ứng tải và thiết bị? | Chuyến được bố trí tài nguyên phù hợp | Tải cần chở và cấu hình tài nguyên |
| Không vướng điều kiện loại? | Các kiểm tra được bật và kết quả đạt | Danh sách điều kiện, log hoặc thông báo |
| Còn năng lực theo thiết kế? | Allocation hoặc quy tắc năng lực thử chưa bị vượt | Đơn vị, kỳ hiệu lực và mức đã sử dụng |
| So sánh chi phí có đủ dữ liệu? | Có nguồn chi phí và tiền tệ tương thích | Bảng tính hoặc thiết lập charge có hiệu lực |
| Đã đồng ý nhận chuyến? | Có phản hồi theo quy trình thử | Phản hồi giao thầu hoặc xác nhận giả lập |

Theo SAP, carrier selection có thể gán thủ công hoặc tự động; thiết lập điều khiển việc xét chi phí, ưu tiên, allocation và các điều kiện khác. Danh sách xếp hạng là đầu ra lựa chọn, không phải bằng chứng hàng đã được vận chuyển. [SAP Learning: Carrier Selection](https://learning.sap.com/courses/planning-and-execution-in-sap-s-4hana-transportation-management/carrier-selection).

### 6.2. Chọn mục tiêu và hành động sau xếp hạng

Trong sandbox, công bố trước mục tiêu đang thử: ưu tiên, chi phí hoặc tổ hợp theo cấu hình. Không thay mục tiêu sau khi nhìn thấy kết quả để làm ứng viên mong muốn đứng đầu.

Bài cơ sở chỉ có dữ liệu cước và đối soát của VC-02, không có tập báo giá cạnh tranh đầy đủ. Vì vậy:

- Có thể kiểm tra VC-02 được đưa vào hoặc bị loại đúng theo dữ liệu đã khai báo.
- Có thể tính số kiểm soát cước theo biểu mẫu.
- Chưa thể kết luận VC-02 là “rẻ nhất thị trường” hoặc “tối ưu trong tất cả nhà vận tải”.
- Nếu cần thử xếp hạng nhiều ứng viên, tạo một bản sao tình huống với dữ liệu ứng viên giả lập được ghi riêng; không trộn vào ca chính.

Thiết kế an toàn cho bài thực hành là giữ kết quả xếp hạng để người học kiểm tra trước khi gán và mô phỏng giao thầu. Nếu môi trường tự gán sau lựa chọn, ghi rõ hành động đó và không coi tự gán là phản hồi chấp nhận của đối tác.

Khi kiểm thử cơ chế kiểm tra, phải ghi cả mức xử lý: chặn, cảnh báo hay cần người dùng xác nhận. Không mô tả một cảnh báo mặc định là chặn cứng nếu màn hình thực tế vẫn cho phép lưu. Điều kiện “không nghiệm thu kế hoạch quá tải” của bài là quy tắc nghiệm thu nghiệp vụ, phải được đối chiếu với hành vi hệ thống cụ thể.

## 7. Lập freight order hay freight booking?

Ca TM-08 dùng vận tải đường bộ nên đối tượng thực hiện được đối chiếu là FO-81 và FO-82. Không tạo thêm một booking chỉ để đáp ứng cách diễn đạt “FO hoặc booking” trong tiêu đề.

Một nhánh đường biển hoặc hàng không cần đặc tả riêng: chặng, cảng hoặc sân bay, lịch trình, thiết bị, sức chứa, bên vận tải và thông tin đặt chỗ. Dữ liệu TM-08 không có các trường đó nên không đủ để lập một booking có ý nghĩa nghiệp vụ.

SAP mô tả freight booking cho quy trình đặt năng lực vận tải, đặc biệt trong các kịch bản hàng không hoặc đường biển; một số quy trình cần đặt năng lực trước khi hoàn tất lập kế hoạch chi tiết. Chọn loại chứng từ theo quy trình và phương thức vận tải, không theo việc doanh nghiệp “đã đặt xe”. [SAP Help: Freight Booking](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bb8ae3ba0b00454fa1b797aeda9a4917.html?locale=en-US&state=PRODUCTION&version=2025.002).

Để kiểm thử thiết kế booking mà chưa có dữ liệu đầy đủ, người học có thể lập danh sách trường còn thiếu và điểm quyết định loại chứng từ. Đây là kết quả hợp lệ của phân tích phạm vi; không nên bịa số booking, lịch tàu hoặc phản hồi chấp nhận.

## 8. Trình tự cấu hình và kiểm thử trong sandbox

### Bước 1: Chốt bản đặc tả thử

Ghi phiên bản hệ thống, cách ánh xạ location, quy tắc chia FU, mục tiêu carrier selection và chính sách kiểm tra tải. Xác nhận dữ liệu hiện tại đang ở mốc trước thực hiện.

Tách ba loại thông tin trong biên bản:

- Dữ liệu gốc của TM-08.
- Giả định cấu hình bổ sung của môi trường học.
- Kết quả quan sát sau khi chạy thử.

### Bước 2: Chuẩn bị dữ liệu tuyến

Kiểm tra điểm đi/đến, chiều vận tải, hiệu lực, phương thức, lịch, tài nguyên và đối tác. Khi chưa có dữ liệu thời gian chạy, không ký xác nhận “giao đúng hẹn” chỉ dựa trên việc tuyến được tìm thấy.

### Bước 3: Áp dụng quy tắc FU cho phạm vi đã chọn

Sử dụng cơ chế cấu hình được hỗ trợ trong môi trường. Xác minh quy tắc thực tế được xác định cho DL-81 và DL-82. Không sửa một quy tắc dùng chung cho dữ liệu khác nếu phạm vi bài chỉ là HH-08.

Ghi lại tổng lượng nguồn, tổng lượng FU, lượng đã gán và lượng chưa gán. Nếu hệ thống có OTR và DTR, kiểm tra quan hệ cập nhật hoặc tiêu thụ nhu cầu theo triển khai, không cộng cả lượng đơn ban đầu và delivery thành hai nhu cầu độc lập. SAP có mô tả cơ chế DTR tiêu thụ FU liên quan OTR trong kịch bản tích hợp tương ứng; việc có cơ chế nào trong sandbox phải được xác minh. [SAP Help: Consumption of Order-Based Transportation Requirements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/fc5544db448c48719a359b92101b24fe.html).

### Bước 4: Lập và kiểm tra phương án FO

Trong cấu hình thử giữ riêng delivery, đối chiếu DL-81 vào FO-81 và DL-82 vào FO-82. Kiểm tra lượng, trọng lượng, điểm dừng, lịch hẹn và tải theo từng chuyến. Không gộp chúng chỉ vì cùng một khách hàng.

### Bước 5: Chạy lựa chọn nhà vận tải ở chế độ thử

Kiểm tra tập ứng viên, lý do loại, mục tiêu xếp hạng và hành động sau lựa chọn. Lưu kết quả trước khi mô phỏng phản hồi giao thầu.

### Bước 6: Thử thay đổi lịch và thông điệp lặp

Trên bản sao thử, cập nhật hẹn FO-82 đã được duyệt. Đối chiếu các đối tượng bị ảnh hưởng. Gửi lại cùng cập nhật hoặc cùng tham chiếu phiếu xuất không được làm xuất hiện thêm 25 chiếc nhu cầu, FO-82 thứ hai hoặc một khoản cước bán mới.

### Bước 7: Lưu bằng chứng và hoàn nguyên dữ liệu thử

Ghi số chứng từ thật do sandbox sinh, đối chiếu với mã nghiệp vụ FO-81/82 của tình huống. Khi thử nhánh âm, đặt lại trạng thái trước nhánh kế tiếp bằng quy trình của môi trường. Không xóa lịch sử chứng từ đã thực hiện để che sai lệch.

## 9. Đề thực hành

Phần này chỉ nêu nhiệm vụ. Tự làm bảng tính và lập luận trước khi đọc phần tự đối chiếu.

### Bài A: Ca cơ sở

Sử dụng SO-08, DL-81, DL-82 và thiết kế quy tắc `LAB_TM08_ROAD` ở trên.

1. Lập bảng đầu vào FU theo từng delivery, gồm chiếc, kg và hẹn được duyệt.
2. Nêu kết quả FU dự kiến với cấu hình giữ riêng delivery và không có nguyên nhân tách bổ sung.
3. Lập bảng phân bổ vào FO-81/82, lượng chưa gán và tỷ lệ sử dụng tải xe.
4. Tính cước theo biểu mẫu, tách phần trước phụ phí và phần phụ phí.
5. Xác định dữ liệu nào còn thiếu nếu muốn chứng minh nhà vận tải được chọn là tốt nhất.
6. Phân loại kết quả: đã mô phỏng trên giấy, đã kiểm tra cấu hình, hay đã chạy sandbox. Chỉ chọn mức có bằng chứng.

### Bài B: Hai nhu cầu độc lập cùng tuyến

Đặt lại dữ liệu. Dùng nhánh thử riêng: hai đơn có tải 30 và 25 kg, một xe tối đa 50 kg.

1. Chứng minh vì sao hai FU đều không vượt 50 kg vẫn chưa đủ để gộp lên một xe.
2. Nêu phương án không vượt tải và điều kiện để áp dụng.
3. Nếu nhà vận tải từ chối chuyến thứ hai, ghi trạng thái 25 kg và thông tin cần cập nhật.
4. Không sửa giảm trọng lượng của một nhu cầu để làm kế hoạch vừa xe.

### Bài C: Thay đổi và ghi nhận đến muộn

Trở về ca cơ sở, không sử dụng dữ liệu bài B.

1. So sánh hẹn ban đầu và hẹn đã duyệt của FO-82.
2. Tính độ lệch giao nhận theo cả hai lịch.
3. Tính độ trễ phiếu xuất DL-82 về ERP.
4. Giải thích tại sao phiếu đến ngày 12/06 không làm ngày xuất thực tế chuyển thành 12/06.
5. Đề xuất khóa đối chiếu để tránh tạo thêm một chuyến khi nhận lại thông điệp.

### Bài D: Kiểm thử cấu hình sai

Thử độc lập từng lỗi sau, đặt lại dữ liệu giữa các lần:

- Đổi đơn vị của ngưỡng chia FU nhưng không chuyển đổi giá trị.
- Chỉ duy trì tuyến theo chiều ngược.
- Để nhà vận tải hoặc tuyến hết hiệu lực vào ngày giao.
- Cho hai delivery khác hẹn bị gộp trái với đặc tả thử.
- Dùng hẹn cũ cho kế hoạch FO-82 dù đã có phê duyệt đổi.
- Coi chi phí thiếu dữ liệu là 0 rồi gán ứng viên “rẻ nhất”.
- Gửi lại tham chiếu DL-82 sau khi FO-82 đã có.

Với mỗi lỗi, ghi đầu vào, hành vi mong đợi, hành vi quan sát, mức chặn/cảnh báo và bằng chứng. Nếu chưa chạy sandbox, để trống cột quan sát; không điền “PASS” từ suy đoán.

## 10. Tự đối chiếu

### 10.1. Ca cơ sở dưới cấu hình thử đã công bố

| Nhu cầu | Chiếc | Trọng lượng | Hẹn dùng cho kế hoạch hiện hành | FO đối chiếu | Sử dụng tải 50 kg |
|---|---:|---:|---|---|---:|
| DL-81 | 50 | 50 kg | 10/06 10:00 | FO-81 | 100% |
| DL-82 | 25 | 25 kg | 11/06 11:00 | FO-82 | 50% |
| Tổng | 75 | 75 kg | Hai mốc riêng | Hai chuyến | Không cộng hai tỷ lệ thành tải một xe |

Với giả định giữ riêng delivery, mỗi lượng không vượt 50 kg và không có ràng buộc tách bổ sung, thiết kế dự kiến hai FU để đối chiếu hai chuyến. Đây là kết quả của cấu hình bài thử, không phải định luật về số FU trong SAP.

Bất biến cần đạt sau phân bổ đủ:

```text
Lượng nguồn hợp lệ = 75 chiếc
Tổng lượng FU không trùng = 75 chiếc
Tổng lượng đã gán vào FO = 75 chiếc
Lượng chưa gán = 0 chiếc
FO-81 = 50 kg <= 50 kg
FO-82 = 25 kg <= 50 kg
```

Không đọc tổng 75 kg rồi kết luận một xe 50 kg quá tải trong ca cơ sở: hai chuyến diễn ra ở hai ngày khác nhau. Cũng không lấy tải 50 kg của xe làm khối lượng mỗi chuyến khi chuyến thứ hai chỉ giao 25 kg.

### 10.2. Kiểm tra biểu cước

| Chuyến | Cố định | Theo kg | Trước phụ phí | Phụ phí một lần | Tổng |
|---|---:|---:|---:|---:|---:|
| FO-81 | 200.000 | 50 × 8.000 = 400.000 | 600.000 | 50.000 | 650.000 |
| FO-82 | 200.000 | 25 × 8.000 = 200.000 | 400.000 | 50.000 | 450.000 |
| Tổng | 400.000 | 600.000 | 1.000.000 | 100.000 | 1.100.000 |

Yêu cầu 1.150.000 chênh 50.000 do một phụ phí lặp. Không giải thích bằng một chuyến mới khi dữ liệu vận tải chỉ có FO-81 và FO-82. Nếu tính theo dữ liệu kế hoạch thay vì thực giao, ghi rõ cơ sở đó và so lại khi có dữ liệu thực hiện.

### 10.3. Nhánh 30 kg và 25 kg

Tải gộp là 55 kg, vượt 5 kg. Hai FU nhỏ hơn ngưỡng chia không đồng nghĩa một FO gộp đạt tải. Nếu giữ nguyên hai nhu cầu, có thể cần hai chuyến hoặc một phương án tài nguyên phù hợp được duyệt; không tự chia hàng nếu điều kiện giao không cho phép.

Khi chuyến thứ hai bị từ chối, 25 kg vẫn chờ phân công. Không đánh dấu đã giao, không ghi phản hồi chấp nhận thay đối tác, không tính nó vào lượng đã vận chuyển. Cập nhật giờ dự kiến và lưu lý do chưa có phương án được chấp nhận.

### 10.4. Mốc thời gian

- FO-81: 09:50 trừ 10:00 bằng âm 10 phút, nghĩa là sớm 10 phút.
- FO-82 theo lịch đã duyệt: 11/06 11:20 trừ 11/06 11:00 bằng dương 20 phút.
- FO-82 theo lịch gốc: 11/06 11:20 trừ 10/06 11:00 bằng 24 giờ 20 phút.
- Độ trễ ghi nhận DL-82: 12/06 07:30 trừ 11/06 08:30 bằng 23 giờ.

Bốn kết quả trả lời các câu hỏi khác nhau. Mốc ERP nhận phiếu không dùng thay mốc khách nhận khi đo trễ giao hàng.

Khóa nghiệp vụ để đối chiếu thông điệp phải đủ nhận ra cùng DL-82, cùng dòng hoặc lượng được xác nhận, cùng sự kiện và tham chiếu gốc. Cách ánh xạ kỹ thuật phụ thuộc tích hợp; không dùng một ngày nhận thông điệp mới làm lý do tạo chuyến mới.

## 11. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra trước | Không nên làm |
|---|---|---|
| Không sinh FU | Tính liên quan vận tải, nguồn, điều kiện xác định quy tắc | Tự tạo thêm nhu cầu không tham chiếu nguồn |
| FU có tổng lượng gấp đôi | Nguồn lặp, quan hệ đơn/delivery, lần cập nhật | Xóa một nửa FU mà không truy nguyên |
| FU bị chia khác thiết kế | Quy tắc thực tế, đơn vị, điều kiện không tương thích | Sửa số lượng hàng để ép kết quả |
| Lane không được dùng | Chiều, location/vùng, phương thức, hiệu lực | Nhận tuyến ngược là tương đương |
| Không có ứng viên | Dữ liệu tuyến, năng lực, hiệu lực, điều kiện loại | Bỏ mọi kiểm tra để xuất hiện một tên |
| Đứng đầu xếp hạng nhưng từ chối | Phản hồi giao thầu và phương án thay thế | Đánh dấu đã xác nhận từ bảng xếp hạng |
| Thay hẹn không tới kế hoạch | Quan hệ nguồn, quy tắc cập nhật, phần đã cố định | Ghi đè thủ công rồi bỏ lịch sử |
| Phiếu xuất muộn tạo thêm FO | Tham chiếu DL-82 và xử lý lặp | Hạch toán thêm cước cho FO trùng |

Khi thay đổi cấu hình, lưu giá trị trước/sau, phạm vi ảnh hưởng, người duyệt trong môi trường học và kết quả hồi quy ca cơ sở. Thử âm đạt không thay thế được việc kiểm tra lại ca cơ sở vẫn bảo toàn 75 chiếc.

## 12. Hồ sơ nghiệm thu tối thiểu

Một hồ sơ đủ để người khác kiểm tra lại cần có:

1. Phiên bản sản phẩm, phạm vi triển khai và thời điểm chụp dữ liệu.
2. Đặc tả quy tắc FU cùng kết quả xác định quy tắc cho nguồn thử.
3. Bảng ánh xạ location và dữ liệu tuyến có hướng, hiệu lực.
4. Bảng đối chiếu nguồn → FU → FO, gồm lượng đã gán và lượng còn mở.
5. Kiểm tra tải tài nguyên, lịch hẹn và thời gian theo từng chuyến.
6. Tập ứng viên, lý do loại, mục tiêu xếp hạng và phản hồi giả lập.
7. Bảng cước và giải thích khoản chênh 50.000.
8. Kết quả thử lịch đổi, nguồn đến muộn và thông điệp lặp.
9. Danh sách dữ liệu còn thiếu và phần chỉ suy luận trên giấy.
10. Bằng chứng đặt lại dữ liệu giữa các nhánh độc lập.

Kết luận chỉ nên xác nhận điều đã chứng minh. “Hai FO có mặt” chưa đủ chứng minh đúng lượng, đúng tải hoặc đúng hẹn. “Carrier được gán” chưa đủ chứng minh nhận chuyến. “Tổng cước khớp” chưa đủ chứng minh hạch toán đúng. Bài cấu hình hoàn thành khi các liên kết giữa quyết định, dữ liệu và kết quả đều có thể giải thích bằng cùng một bộ bằng chứng.
