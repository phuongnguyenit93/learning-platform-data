# Thiết lập điểm đi, điểm đến, tuyến và lịch nhận hàng để kiểm tra khả năng giao đúng hẹn

## 1. Kết quả cần đạt và giới hạn của bài

Một tuyến nối được kho với khách hàng chưa chứng minh rằng xe có thể giao đúng hẹn. Kết luận ấy chỉ có giá trị khi điểm giao đúng, lịch còn hiệu lực, hoạt động bốc dỡ nằm trong giờ làm việc, thời gian hành trình có căn cứ và phương tiện còn khả dụng.

Trong phạm vi SAP Functional, người cấu hình phải làm rõ dữ liệu nào là dữ liệu chủ, dữ liệu nào thuộc nhu cầu vận tải và dữ liệu nào là sự kiện thực tế. Người kiểm thử phải truy được từ đơn bán, delivery và freight order đến mốc hẹn mà khách đã chấp thuận. Không thay thời điểm khách nhận hàng bằng thời điểm ERP nhận thông điệp.

Sau bài này, người học có thể:

- Lập bảng ánh xạ điểm đi và điểm đến từ quy trình nghiệp vụ sang location của TM.
- Kiểm tra hướng tuyến, hiệu lực, thời gian hành trình và lịch làm việc liên quan.
- Tách lịch hoạt động của địa điểm, lịch dịch vụ vận tải và hẹn nhận của một chuyến.
- Đối chiếu hẹn gốc, hẹn đã duyệt, giờ nhận thực tế và giờ ghi nhận hệ thống.
- Xác định vì sao một phương án có kết nối nhưng chưa đủ điều kiện cam kết giao hàng.

Bài dùng tình huống giả lập **TM-08** của công ty TM01, kho K01, tháng 06/2026. Mọi giờ trong dữ kiện gốc là giờ Việt Nam, UTC+07:00. Đây là hướng dẫn thiết kế và kiểm thử trong môi trường thử; không xác nhận đã cấu hình hay chạy SAP.

Tên ứng dụng, trường và cơ chế tích hợp tùy phiên bản, cách triển khai và quyền được cấp. Không lấy một đường dẫn cấu hình của SAP TM độc lập làm bằng chứng rằng hệ thống S/4HANA đang dùng có cùng giao diện.

## 2. Mô hình dữ liệu: bắt đầu từ nơi hàng thực sự được giao nhận

### 2.1. Điểm đi và điểm đến không chỉ là hai chuỗi địa chỉ

Với một chuyến giao hàng, ít nhất phải xác định:

| Câu hỏi | Bằng chứng cần có | Sai sót cần ngăn |
|---|---|---|
| Hàng rời đâu? | Kho hoặc điểm xuất thực tế, location nguồn, địa chỉ và múi giờ | Dùng địa chỉ trụ sở thay kho xuất |
| Hàng giao cho ai và ở đâu? | Đối tác nhận, địa chỉ giao được chọn trên chứng từ, location đích | Dùng bên thanh toán thay điểm nhận |
| Có điểm trung chuyển không? | Trình tự điểm dừng được quy trình hỗ trợ | Tự thêm trung chuyển để hợp thức hóa giờ |
| Hoạt động nào diễn ra tại mỗi điểm? | Bốc, dỡ, chờ, xuất phát hoặc nhận hàng | So sánh giờ đến cổng với hạn hoàn tất dỡ |
| Mốc thời gian thuộc múi giờ nào? | Múi giờ địa điểm và quy tắc hiển thị | Đọc giờ UTC thành giờ Việt Nam |

Trong bài, K01 là kho xuất của TM01. Khách KH-08 có điểm nhận được chọn cho SO-08. Nếu bài thực hành cần mã location riêng, người học ghi rõ mã do môi trường thử cung cấp; **K01 và KH-08 trong tình huống không tự động trở thành mã location kỹ thuật của SAP**.

SAP cung cấp đối tượng transportation location với thông tin như loại địa điểm, đối tác, địa chỉ, múi giờ, tọa độ và tài nguyên lịch đầu vào/đầu ra. Các thuộc tính này giúp kiểm tra ánh xạ; không nên chỉ so tên mô tả. [SAP Help: Transportation Location](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/3a51823b0bbf4236995cfd1b6dcb128f.html?locale=en-US&state=PRODUCTION&version=2025.001)

### 2.2. Phân biệt cấp địa điểm với cấp tồn kho

A01 và A02 trong TM-08 là vị trí kho. HU-81, HU-82 và HU-RT08 là các kiện hàng. Chúng giúp đối chiếu lấy hàng và hàng trả; không vì thế mà mỗi vị trí hoặc mỗi kiện phải trở thành một location giao nhận độc lập trong TM.

Ví dụ:

- DL-81 lấy 50 chiếc từ A01, giao bằng FO-81.
- DL-82 lấy 25 chiếc từ A02, giao bằng FO-82.
- Cả hai vẫn có thể cùng xuất từ điểm vận tải đại diện cho K01.
- HU-RT08 xuất hiện khi khách trả hàng ngày 12/06. Không dùng kiện trả này để viết lại nguồn hàng của chuyến đã xuất ngày 11/06.

Nếu nhà kho có nhiều cổng với giờ phục vụ khác nhau, phải ghi cách môi trường thử biểu diễn cổng hoặc điểm bốc dỡ. Không tự kết luận một cổng là một location, cũng không gộp mọi cổng chỉ vì chúng cùng thuộc K01.

### 2.3. Bảng ánh xạ trước cấu hình

Lập bảng sau bằng dữ liệu thật của môi trường thử, không tự tạo địa chỉ hoặc tọa độ thực:

| Vai trò nghiệp vụ | Định danh tình huống | Giá trị kỹ thuật cần xác minh |
|---|---|---|
| Bên xuất hàng | TM01 | Tổ chức và đối tượng nguồn được tích hợp |
| Kho xuất | K01 | Location nguồn và quan hệ với điểm xuất |
| Bên nhận hàng | KH-08 | Ship-to và địa chỉ giao được chọn |
| Điểm nhận | Theo địa chỉ đã duyệt của KH-08 | Location đích, múi giờ, lịch nhận |
| Chứng từ giao thứ nhất | DL-81 | Nguồn/đích trên nhu cầu TM và FO-81 |
| Chứng từ giao thứ hai | DL-82 | Nguồn/đích trên nhu cầu TM và FO-82 |

Tiêu chí đạt không phải là “đã nhập đủ trường”. Đó là cùng một cặp nguồn–đích xuất hiện nhất quán trên nhu cầu vận tải, điểm dừng của chuyến và hồ sơ nhận hàng tương ứng.

## 3. Tuyến, thời gian hành trình và thứ tự xác định

### 3.1. Tuyến có thể đi được khác với chuyến giao đã được chấp nhận

Trong bài này, dùng “tuyến” theo nghĩa đường đi phục vụ nhu cầu vận tải. Nó có thể được xác định qua một hoặc nhiều thành phần mà hệ thống thử hỗ trợ: default route, transportation lane, dữ liệu khoảng cách/thời lượng hoặc mạng điểm trung chuyển.

Không đánh đồng:

- Route trên chứng từ SD với mọi đối tượng tuyến trong TM.
- Một đường vẽ trên bản đồ với dịch vụ vận tải đã được nhận.
- Thời gian ước tính từ tọa độ với thời gian hành trình đã được doanh nghiệp phê duyệt.
- Có kết nối giữa hai điểm với đủ công suất xe và chỗ nhận hàng.

SAP mô tả các phương pháp routing có thể chạy theo trình tự trong profile. Một kết quả đã được phương pháp trước xác định không mặc nhiên bị phương pháp sau thay thế; LDDD cũng có thể dùng ước tính đường thẳng làm phương án dự phòng theo cấu hình chuẩn được tài liệu mô tả. Vì vậy, khi kết quả “có tuyến” gây bất ngờ, cần xem phương pháp thực sự tạo kết quả. [SAP Help: Routing Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/1c53592e48544b028196f90feff7fd12.html?locale=en-US&state=PRODUCTION&version=2023.latest)

### 3.2. Bộ kiểm tra tối thiểu cho tuyến K01 đến KH-08

Ghi lại các mục sau trước khi tính giờ:

1. **Nguồn và đích:** đúng cặp location, đúng chiều giao hàng.
2. **Phạm vi áp dụng:** đúng phương thức hoặc phương tiện được phép dùng.
3. **Hiệu lực:** bao phủ ngày cần lập kế hoạch, không chỉ ngày tạo dữ liệu chủ.
4. **Căn cứ thời lượng:** giá trị do cấu hình, dịch vụ định tuyến hoặc quy tắc đã duyệt cung cấp.
5. **Đơn vị:** phút, giờ hoặc ngày; không chuyển “một ngày” thành 24 giờ nếu lịch vận hành quy định khác.
6. **Các điểm dừng:** thứ tự có căn cứ, không thiếu trung chuyển bắt buộc.
7. **Lịch liên quan:** nguồn có thể xuất, đích có thể nhận, dịch vụ có thể khởi hành.
8. **Dấu vết xác định:** profile, phương pháp và dữ liệu được chọn.

Khi kiểm thử chiều ngược KH-08 về K01, không mặc nhiên tái sử dụng điều kiện của chiều giao. Chỉ dùng dữ liệu đã được định nghĩa cho quy trình trả hàng. Việc một tuyến thuận được chấp nhận không phải chứng cứ về tuyến ngược.

### 3.3. Không suy chuẩn hành trình từ một lần giao

Từ dữ kiện TM-08, có thể tính:

- FO-81: từ xuất kho 08:00 đến khách nhận 09:50 cùng ngày là 1 giờ 50 phút.
- FO-82: từ xuất kho 08:30 đến khách nhận 11:20 cùng ngày là 2 giờ 50 phút.

Đây là **thời gian giữa hai sự kiện đã cho**, có thể bao gồm chờ hoặc hoạt động khác giữa chúng. Không đủ thông tin để khẳng định đó là thời gian chạy xe thuần, cũng không đủ để gán 110 phút hay 170 phút thành chuẩn tuyến.

Muốn dùng một thời lượng để cam kết chuyến tương lai, cần có căn cứ riêng: điều kiện tuyến, loại phương tiện, khung giờ, chờ, bốc dỡ và người phê duyệt. Sửa chuẩn tuyến chỉ để khiến một chuyến quá khứ “đạt” làm mất khả năng phát hiện sai lệch.

## 4. Ba lớp lịch phải được kiểm tra riêng

### 4.1. Lịch hoạt động của location

Kho có hàng không có nghĩa là kho đang phục vụ bốc hàng. Khách đã đồng ý ngày giao không có nghĩa là điểm nhận mở suốt ngày.

SAP TM dùng operating times để biểu diễn khi hoạt động tại địa điểm có thể diễn ra. Trong tài liệu SAP TM 9.6 FPS02, calendar resource được gán cho đầu vào hoặc đầu ra của location; một tài nguyên lịch có thể được nhiều location sử dụng. Khi áp dụng kiến thức này cho bản triển khai khác, phải xác minh mô hình tương ứng. [SAP Help: Operating Times](https://help.sap.com/docs/SAP_TRANSPORTATION_MANAGEMENT/54cf405c9d9e4c96bf091967ea29d6a7/3a44a581910645cf8189954ac031c580.html)

Với K01, cần kiểm tra lịch xuất; với điểm KH-08, cần kiểm tra lịch nhận. Nếu có thời gian bốc dỡ, phải xét cả khoảng thực hiện hoạt động, không chỉ thời điểm bắt đầu.

### 4.2. Lịch dịch vụ hoặc chuyến định kỳ

Lịch dịch vụ vận tải trả lời khi nào một dịch vụ có thể khởi hành hoặc tới các điểm dừng. Nó không phải lịch làm việc của kho và cũng không tự thay hẹn của khách.

Tình huống TM-08 chỉ cho hai freight order cụ thể FO-81 và FO-82. Không có dữ liệu chứng minh công ty dùng carrier schedule hoặc gateway schedule. Vì vậy:

- Không tự tạo dịch vụ chạy mỗi ngày để giải thích hai chuyến.
- Không ghi FO-81 và FO-82 thành hai dòng lịch định kỳ nếu môi trường chưa có mô hình đó.
- Nếu bài thử có schedule master, ghi rõ nó là dữ liệu bổ sung của nhánh thử và kiểm tra hiệu lực, điểm dừng, giờ khởi hành theo bản triển khai.

SAP có chức năng tạo carrier schedules và gateway schedules phục vụ lập kế hoạch. Việc có chức năng này không có nghĩa mọi chuyến đường bộ đều phải lập bằng schedule master. [SAP Help: Creating Schedules](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/00b07051d6022066e10000000a441470.html)

### 4.3. Hẹn nhận của từng chuyến

Hẹn nhận là ràng buộc nghiệp vụ gắn với chuyến hoặc giao hàng cụ thể. Cần giữ:

- Mốc hẹn ban đầu.
- Mốc đề nghị thay đổi.
- Thời điểm khách duyệt và bằng chứng duyệt.
- Mốc hẹn có hiệu lực dùng để đo.
- Giờ nhận thực tế.

Trong TM-08, khách duyệt dời FO-82 vào **09:00 ngày 10/06**. Hẹn có hiệu lực chuyển từ 10/06 11:00 sang **11/06 11:00**. Dời lịch nhận không có nghĩa là đổi ngày xuất thực tế hoặc xóa lịch cũ.

Không thay lịch hoạt động chung của KH-08 chỉ để phản ánh một cuộc hẹn riêng. Nếu cửa sổ nhận của địa điểm thay đổi lâu dài, đó là một thay đổi dữ liệu chủ khác, cần căn cứ và phạm vi áp dụng riêng.

## 5. Kiểm tra khả thi trước khi hứa giờ giao

### 5.1. Thứ tự đối chiếu

Một vòng kiểm tra nên đi theo chuỗi:

```text
Đúng nguồn/đích
    → đúng đường đi và căn cứ thời lượng
    → hoạt động nguồn nằm trong lịch xuất
    → hành trình đáp ứng ràng buộc vận hành
    → hoạt động đích nằm trong lịch nhận
    → khớp hẹn khách đã duyệt
    → phương tiện và nguồn lực đủ điều kiện
```

Kết quả của bước trước không thay thế kết quả của bước sau. Chẳng hạn, đúng địa chỉ không giải quyết việc khách đóng cửa; nhận được một giờ đến dự kiến không chứng minh xe đã được nhà vận tải nhận chạy.

SAP phân biệt routing để xác định đường đi và scheduling để xác định ngày giờ bốc, đi và dỡ. Trong TRS, profile quyết định cách xét thời lượng, lịch, ca và giới hạn thời gian liên quan. Backward scheduling dùng mốc giao yêu cầu, còn forward scheduling dùng mốc bốc yêu cầu. Cần ghi profile được dùng và đầu vào của lần thử thay vì chỉ ghi giờ kết quả. [SAP Help: Routing and Scheduling of Transportation Requirements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/267b4f225fc146c185cf869d211c4fe8.html?locale=en-US)

### 5.2. Phân biệt ba loại kết luận

| Loại kết luận | Điều đã biết | Điều không được suy thêm |
|---|---|---|
| Có kết nối | Tìm được đường đi theo dữ liệu/profile | Chưa đảm bảo đủ giờ hoặc đủ xe |
| Khả thi về lịch | Các hoạt động thỏa ràng buộc thời gian đã kiểm tra | Chưa đảm bảo nhà vận tải chấp nhận |
| Sẵn sàng cam kết | Có bằng chứng về lịch, công suất, nguồn hàng và chấp thuận liên quan | Không phải bảo đảm tuyệt đối về sự kiện tương lai |

Trong báo cáo, ghi “khả thi theo giả định và dữ liệu kiểm thử” khi chưa có xác nhận nguồn lực. Không dùng chữ “đã giao đúng hẹn” cho một mô phỏng.

### 5.3. Nhánh số học độc lập để tập lập lịch

Đây là **bộ dữ liệu bổ sung giả lập**, không phải dữ kiện còn thiếu được điền vào FO-81 hoặc FO-82. Đặt lại sau khi thử.

Giả sử một chuyến mẫu từ K01 đến điểm thử có:

- Kho cho bốc hàng từ 08:00 đến 10:00.
- Bốc cần 30 phút liên tục; hàng sẵn sàng lúc 08:00.
- Hành trình chuẩn thử là 120 phút, không có chờ trung gian.
- Điểm thử nhận từ 10:30 đến 11:00, dỡ mất 20 phút liên tục.
- Khách yêu cầu hoàn tất dỡ không muộn hơn 11:00.
- Xe và người đã được dành riêng, không có xung đột trong nhánh này.

Lập lịch lùi theo điều kiện của nhánh:

```text
Hoàn tất dỡ muộn nhất : 11:00
Bắt đầu dỡ muộn nhất  : 10:40
Khởi hành muộn nhất  : 08:40
Bắt đầu bốc muộn nhất: 08:10
```

Bốc 08:10–08:40, chạy 08:40–10:40 và dỡ 10:40–11:00 là một phương án đạt các điều kiện mẫu. Nếu bốc ngay 08:00, xe tới 10:30 và hoàn tất 10:50, cũng đạt.

Nếu hàng chỉ sẵn sàng lúc 08:30, phương án sớm nhất là bốc tới 09:00, tới 11:00 và hoàn tất 11:20. Có giờ đến nằm sát mép lịch không có nghĩa hoàn tất hoạt động đúng hạn. Phải báo không đáp ứng hẹn hiện tại, không tự thu ngắn thời gian dỡ.

Các phép tính này là số học theo giả định của bài, không phải bằng chứng đã chạy bộ lập lịch SAP.

## 6. Ca chính TM-08: đối chiếu hai chuyến mà không thay dữ kiện

### 6.1. Bộ chứng từ và khối lượng

SO-08 bán 75 chiếc HH-08 cho KH-08. Mỗi chiếc nặng 1 kg; xe chở tối đa 50 kg.

| Giao hàng | Nguồn lấy hàng | Số chiếc | Khối lượng mẫu | Chuyến |
|---|---|---:|---:|---|
| DL-81 | A01 thuộc K01 | 50 | 50 kg | FO-81 |
| DL-82 | A02 thuộc K01 | 25 | 25 kg | FO-82 |
| Tổng | K01 | 75 | 75 kg | Hai chuyến đã cho |

FO-81 giao ngày 10/06; FO-82 giao ngày 11/06 do dời lịch nhận một ngày. Không gom 75 kg lên một xe 50 kg chỉ vì cùng khách hoặc cùng tuyến.

Lần máy quét gửi lại tác vụ lấy 25 chiếc của DL-82 phải giữ tham chiếu cũ, không sinh thêm lượng, chuyến hoặc giờ giao mới. Bài này tập trung vào tuyến và thời gian, nhưng vẫn phải giữ đúng quan hệ chứng từ để đo trên đúng chuyến.

### 6.2. Bảng thời gian gốc

Tất cả các mốc sau thuộc tháng 06/2026, UTC+07:00.

| Chuyến | Xuất kho | Hẹn ban đầu | Hẹn đã được duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Quy tắc của bài: lấy giờ khách nhận thực tế trừ giờ hẹn đã duyệt gần nhất. Số dương là trễ, số âm là sớm. Đây là quy tắc đo của tình huống, không phải khẳng định mọi khách hàng đều chấp nhận giao sớm.

Mốc “khách nhận” là sự kiện được bộ dữ liệu cung cấp. Khi áp dụng thật phải thống nhất nó là tới cổng, bắt đầu dỡ, kết thúc dỡ hay ký nhận. Không tự đổi nghĩa để so sánh với một mốc hẹn khác loại.

### 6.3. Bốn cột thời gian cần giữ trong hồ sơ

```text
agreed_appointment : mốc khách đã duyệt
actual_event       : thời điểm sự kiện nghiệp vụ thực sự xảy ra
message_received   : thời điểm hệ thống nhận thông điệp
baseline_original  : mốc hẹn gốc để giải thích thay đổi
```

Đây là tên cột minh họa cho bảng kiểm, không phải tên trường chuẩn bắt buộc của SAP.

Với FO-82, DL-82 xuất thực ngày 11/06 nhưng phiếu từ kho thuê ngoài tới ERP ngày 12/06. Khóa đối chiếu vẫn là DL-82 gắn FO-82. Không đổi ngày xuất thành ngày nhận phiếu và không tạo thêm một chuyến ngày 12/06.

### 6.4. Quan hệ với luồng hóa đơn và hàng trả

Ngày 12/06, AR-08 được lập lúc 08:00 sau khi nhận đủ phiếu xuất; RT-08 được nhận lúc 10:00. Hai sự kiện này không thay giờ khách nhận chuyến FO-82 ngày 11/06.

Giữ riêng ba câu hỏi:

1. Chuyến đã đến theo hẹn nào?
2. Phiếu xuất được ghi nhận muộn bao lâu?
3. Hóa đơn và hàng trả được xử lý khi nào?

Không lấy giờ lập AR-08 để tính độ trễ vận tải. Cũng không trừ 5 chiếc trả lại khỏi khối lượng thực giao của FO-82 để tính lại tải chuyến quá khứ. Khối lượng giao đã cho là 25 kg; hàng trả là một sự kiện sau đó.

## 7. Trình tự thiết lập và nghiệm thu trong môi trường thử

### Bước 1: Ghi phiên bản và chốt phạm vi

Ghi hệ thống, phiên bản, mô hình TM được dùng, quyền thử và cách SD/EWM chuyển nhu cầu. Chỉ tiếp tục trong môi trường được phép.

Chọn đúng cặp nguồn–đích của bài. Nếu hệ thống không có khả năng lập lịch cần kiểm tra, ghi phần nào chỉ đối chiếu theo tài liệu; không giả tạo ảnh chụp hoặc số chứng từ.

### Bước 2: Kiểm tra location và ánh xạ chứng từ

Mở dữ liệu location theo ứng dụng của phiên bản đang dùng. Đối chiếu mã, vai trò, địa chỉ, múi giờ, quan hệ với kho/ship-to và các lịch có liên quan.

Đọc lại sau lưu trong nhánh thử được cho phép. Trên nhu cầu của DL-81 và DL-82, kiểm tra hệ thống sử dụng đúng nguồn/đích, không chỉ dữ liệu chủ đã nhập.

Nếu hệ thống tự tạo location từ đối tượng nguồn, kiểm tra kết quả của cơ chế đó; không tạo bản thứ hai chỉ vì mã khác dự đoán.

### Bước 3: Kiểm tra tuyến và cách hệ thống xác định thời lượng

Xác nhận dữ liệu tuyến có hiệu lực vào ngày cần thử. Ghi cách tìm tuyến và thời lượng thực sự được chọn, kể cả khi kết quả đến từ một phương án dự phòng.

Chạy nhánh mô phỏng hoặc công cụ kiểm tra có sẵn ở bản triển khai nếu được cấp quyền. Không xem việc lưu thành công một tuyến là đã nghiệm thu toàn bộ việc xác định đường đi.

### Bước 4: Kiểm tra lịch và ngữ nghĩa mốc hẹn

Đối chiếu lịch xuất K01, lịch nhận tại khách, thời lượng bốc/dỡ và cửa sổ của chuyến. Định nghĩa rõ mốc được so: giờ đến hay giờ hoàn tất hoạt động.

Với FO-82, giữ bằng chứng khách duyệt ngày 10/06 lúc 09:00. Chỉ cập nhật trường hợp lệ theo quy trình thử, lưu cả hẹn cũ và hẹn mới trong hồ sơ kiểm tra.

### Bước 5: Đối chiếu khả thi và xung đột nguồn lực

Kiểm tra riêng tải xe, sự sẵn sàng của hàng, lịch và chấp nhận của nhà vận tải. Nếu một kiểm tra nằm ngoài chức năng routing được chạy, ghi nó là bước kiểm soát bổ sung.

Ví dụ hai đơn độc lập cùng tuyến có tải 30 và 25 kg: tổng 55 kg không vừa xe 50 kg. Một đường đi hợp lệ không giải quyết được phần vượt 5 kg.

### Bước 6: Đưa sự kiện thực tế vào đúng chuyến

Dùng khóa delivery và freight order để khớp sự kiện. Lưu thời điểm nghiệp vụ và thời điểm tiếp nhận thông điệp riêng.

Với DL-82 đến ERP muộn, kiểm tra sự kiện được cập nhật cho FO-82 hiện hữu, không sinh đối tượng vận tải mới. Nếu thông điệp lặp, kết quả cuối không tăng số chuyến hoặc lượng giao.

### Bước 7: Lưu hồ sơ bằng chứng

Bộ hồ sơ tối thiểu gồm:

- Bảng nguồn–đích và đối tượng kỹ thuật đã xác minh.
- Cấu hình/profile hoặc bản mô tả được dùng để xác định tuyến và lịch.
- Hiệu lực và giờ phục vụ liên quan.
- Bằng chứng chấp thuận đổi hẹn FO-82.
- Bảng giờ có đủ múi giờ và loại sự kiện.
- Tham chiếu DL-81/FO-81, DL-82/FO-82 và kết quả kiểm tra lặp.
- Kết luận có giới hạn: đã mô phỏng, đã đối chiếu hồ sơ hay mới đọc tài liệu.

## 8. Đề thực hành

### Bài A: Lập bảng cấu hình cần xác minh

Từ TM-08, lập bảng cho K01 và điểm nhận KH-08. Chia mỗi mục thành:

1. Đã có dữ kiện từ tình huống.
2. Cần lấy từ môi trường thử.
3. Không được tự suy đoán.

Tối thiểu có location nguồn/đích, địa chỉ, múi giờ, lịch bốc/dỡ, dữ liệu tuyến, thời lượng và bằng chứng đổi hẹn. Không ghi một địa chỉ thực do người học tự tìm vào dữ liệu giả lập.

### Bài B: Tính sai lệch theo hai chuẩn so sánh

Dùng bảng thời gian gốc để tính:

- Sai lệch FO-81 theo hẹn đã duyệt.
- Sai lệch FO-82 theo hẹn đã duyệt.
- Sai lệch FO-82 nếu vẫn dùng hẹn ban đầu.
- Độ trễ ERP nhận phiếu xuất của DL-81 và DL-82.

Nêu rõ vì sao hai kết quả liên quan FO-82 không mâu thuẫn và chỉ số nào dùng cho câu hỏi “giao đúng hẹn đã duyệt”.

### Bài C: Kiểm tra lịch bằng nhánh số học độc lập

Dùng bộ giả định ở mục 5.3:

1. Lập phương án bốc sớm nhất khi hàng sẵn sàng 08:00.
2. Lập phương án bốc muộn nhất vẫn hoàn tất dỡ trước hạn.
3. Thay giờ sẵn sàng thành 08:30 và kết luận.
4. Giải thích vì sao “đến trước hoặc đúng 11:00” chưa đủ nếu phải dỡ xong trước 11:00.

Không ghi các kết quả này trở lại FO-81/FO-82.

### Bài D: Nhánh lỗi có kiểm soát

Đặt lại dữ liệu sau từng phép thử:

| Biến thể | Việc cần quan sát |
|---|---|
| Dùng location trụ sở KH-08 thay điểm nhận đã chọn | So nguồn/đích ở nhu cầu, tuyến và điểm dừng |
| Múi giờ trên bảng xuất dữ liệu không được ghi | Dừng kết luận giờ cho đến khi chuẩn hóa |
| Bỏ bằng chứng duyệt dời FO-82 | Không tự coi hẹn mới là đã được chấp thuận |
| Đóng lịch nhận tại giờ dự kiến | Kiểm tra thông báo xung đột hoặc lịch được đẩy sang mốc khác |
| Tuyến không cung cấp thời lượng, nhưng profile vẫn ra kết quả | Xem phương pháp dự phòng và căn cứ ước tính |
| Nhà vận tải từ chối chuyến thứ hai | Giữ 25 kg chờ phân công, cập nhật dự kiến; không ghi đã xuất |
| Gửi lại sự kiện DL-82 | Kiểm tra số chuyến, lượng và giờ nghiệp vụ không bị nhân đôi |

Trong kiểm thử giao diện cụ thể, hành vi cảnh báo, từ chối hay tự lập lịch lại phụ thuộc cấu hình. Ghi hành vi quan sát được và so với thiết kế đã duyệt; không bịa một thông báo lỗi SAP chuẩn cho mọi trường hợp.

## 9. Tự đối chiếu sau khi làm bài

### 9.1. Bài A

Đã biết từ tình huống: TM01, K01, KH-08, hai delivery, hai freight order, tải xe 50 kg, các mốc giờ và việc dời hẹn được khách duyệt lúc 09:00 ngày 10/06.

Chưa được cung cấp: mã location kỹ thuật, địa chỉ cụ thể, lịch làm việc chi tiết, profile, chuẩn thời lượng tuyến và thời lượng bốc/dỡ của hai chuyến. Cần lấy chúng từ môi trường thử hoặc ghi là chưa đủ bằng chứng. Không được lấy khoảng thời gian xuất–nhận làm chuẩn cấu hình.

Nếu chưa có những đầu vào này, vẫn tính được sai lệch quá khứ theo bảng giờ, nhưng chưa thể chứng minh toàn bộ cấu hình lập lịch đã đúng.

### 9.2. Bài B

Quy ước: giá trị dương là trễ so với mốc so sánh.

| Phép đo | Tính toán | Kết quả | Ý nghĩa |
|---|---|---:|---|
| FO-81 theo hẹn đã duyệt | 10/06 09:50 − 10/06 10:00 | −10 phút | Sớm 10 phút |
| FO-82 theo hẹn đã duyệt | 11/06 11:20 − 11/06 11:00 | +20 phút | Trễ 20 phút theo hẹn mới |
| FO-82 theo hẹn gốc | 11/06 11:20 − 10/06 11:00 | +24 giờ 20 phút | Sai lệch với kế hoạch ban đầu |
| ERP nhận DL-81 | 10/06 08:05 − 10/06 08:00 | 5 phút | Độ trễ ghi nhận phiếu |
| ERP nhận DL-82 | 12/06 07:30 − 11/06 08:30 | 23 giờ | Độ trễ ghi nhận của kho thuê ngoài |

FO-82 trễ 20 phút theo hẹn đã duyệt; chênh 24 giờ 20 phút theo hẹn gốc giải thích tác động đổi kế hoạch. Con số 23 giờ đo luồng thông tin, không đo thời gian giao hàng trễ.

FO-81 sớm 10 phút theo quy tắc bài. Nếu đánh giá trên một cửa sổ nhận nghiêm ngặt trong thực tế, cần biết cửa sổ ấy cho phép đến sớm hay không trước khi kết luận đạt.

### 9.3. Bài C

- Bốc 08:00–08:30, hành trình 08:30–10:30, dỡ 10:30–10:50: đạt.
- Bốc muộn nhất 08:10–08:40, hành trình tới 10:40, dỡ tới 11:00: đạt sát hạn.
- Hàng sẵn 08:30 dẫn đến hoàn tất sớm nhất 11:20: không đạt hẹn hiện tại.
- Nếu chỉ kiểm tra giờ tới 11:00, sẽ bỏ qua 20 phút dỡ và kết luận sai.

Đây là một nhánh độc lập có đủ đầu vào số học, khác với ca chính vốn không cho chuẩn hành trình và bốc/dỡ.

### 9.4. Bài D

Các biến thể không chỉ kiểm tra “có lưu được không”:

- Sai location phải bị nhận diện trong đối chiếu, dù hệ thống vẫn tìm được một tuyến.
- Thiếu múi giờ hoặc thiếu phê duyệt là thiếu bằng chứng, không được giải quyết bằng giả định có lợi.
- Lịch đóng có thể dẫn đến phương án khác hoặc lỗi theo thiết kế; tuyệt đối không bỏ ràng buộc chỉ để có giờ kết quả.
- Kết quả từ ước tính dự phòng phải được ghi đúng nguồn, không trình bày như chuẩn hành trình đã duyệt.
- Nhà vận tải từ chối không làm 25 kg biến mất; phần chưa có phương án vẫn phải được quản lý.
- Sự kiện lặp không tạo thêm delivery, freight order, khối lượng hoặc một lần giao mới.

## 10. Chẩn đoán nhanh khi kết quả không như dự kiến

| Hiện tượng | Kiểm tra trước | Không nên làm |
|---|---|---|
| Lịch cho giờ đến quá sớm | Nguồn thời lượng, đơn vị, múi giờ, phương pháp dự phòng | Giảm thời gian để khớp mong muốn |
| Không tìm được phương án dù có tuyến | Hiệu lực, lịch nguồn/đích, điểm dừng và profile | Khẳng định phần mềm lỗi chỉ vì bản đồ có nối |
| Hẹn đổi nhưng báo cáo vẫn trễ một ngày | Bảng đang dùng hẹn gốc hay hẹn đã duyệt | Xóa hẹn gốc khỏi lịch sử |
| Giao đúng ngày nhưng ERP báo muộn | Phân biệt actual event và message received | Đổi giờ thực thành giờ nhận thông điệp |
| Một khách hiện ra hai địa điểm | Vai trò đối tác, địa chỉ giao và cơ chế tạo location | Gộp hoặc xóa bản ghi khi chưa rõ vai trò |
| Có giờ dự kiến nhưng không có xe | Công suất và chấp thuận của nhà vận tải | Gọi kết quả routing là cam kết hoàn chỉnh |
| Lặp DL-82 xuất hiện như chuyến mới | Khóa tham chiếu và xử lý thông điệp lặp | Chấp nhận số chuyến tăng rồi bù tay |

Khi có lỗi, lưu đầu vào, dữ liệu/profile và kết quả của đúng lần thử. Chỉ thay một yếu tố ở mỗi nhánh độc lập để biết nguyên nhân. Không chỉnh hẹn, lịch và thời lượng cùng lúc rồi kết luận đã sửa đúng vấn đề.

## 11. Tiêu chí hoàn tất bài

Bài được coi là đã hiểu khi người học trình bày được cả cấu hình và bằng chứng:

- Nguồn K01 và điểm nhận KH-08 được ánh xạ đúng, không nhầm với vị trí A01/A02 hoặc kiện HU.
- Tuyến có căn cứ, đúng hiệu lực và phương pháp xác định thời lượng được ghi rõ.
- Lịch hoạt động, lịch dịch vụ nếu có và hẹn chuyến được phân biệt.
- FO-82 giữ hẹn gốc, lần duyệt và hẹn mới; không mất lịch sử.
- Sai lệch FO-81 là −10 phút, FO-82 là +20 phút theo hẹn đã duyệt.
- Chênh FO-82 với hẹn gốc là +24 giờ 20 phút; ERP nhận DL-82 muộn 23 giờ là chỉ số khác.
- Không gom 75 kg lên một xe 50 kg, không tạo chuyến mới vì thông điệp lặp.
- Phần đã chạy thử được tách khỏi phần mới đối chiếu tài liệu hoặc tính toán mẫu.

**Nguyên tắc cốt lõi:** giao đúng hẹn phải được đo bằng đúng sự kiện, đúng mốc đã được chấp thuận và đúng chuyến. Một cấu hình có tuyến nhưng thiếu lịch, thiếu công suất hoặc thiếu chứng cứ phê duyệt vẫn chưa đủ để cam kết.
