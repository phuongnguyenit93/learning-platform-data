# Thiết lập freight agreement, calculation sheet, rate table và phụ phí để kiểm chứng kết quả tính cước

## 1. Mục tiêu và ranh giới của bài

Một tổng cước đúng chưa đủ chứng minh cấu hình đúng. Người kiểm thử phải giải thích được: hợp đồng nào được chọn, đơn giá có hiệu lực vào ngày nào, khối lượng nào làm căn cứ, phụ phí được tính ở cấp nào và vì sao không lặp khi thông tin chứng từ được cập nhật.

Sau bài này, người học có thể:

- Phân biệt vai trò của freight agreement, calculation sheet và rate table.
- Biểu diễn một biểu cước gồm khoản cố định, khoản theo kg và phụ phí một lần cho mỗi chuyến.
- Đọc kết quả đến từng dòng cước thay vì chỉ so tổng tiền.
- Phát hiện lỗi đơn vị giá, cộng phụ phí nhiều lần, dùng sai lượng giao và dùng sai ngày tính.
- Lập bằng chứng để chỉ chấp nhận phần cước có căn cứ, giữ phần sai lệch chờ xử lý.

Bài thuộc phạm vi SAP Functional: chuyển điều khoản nghiệp vụ thành cấu hình có thể kiểm chứng và đối chiếu chứng từ giữa vận tải, kho và kế toán. Nội dung dùng tình huống giả lập TM-08; không cung cấp hoặc yêu cầu kết nối SAP sản xuất, gửi yêu cầu cho nhà vận tải hay thực hiện thanh toán.

Tên ứng dụng và trường có thể khác giữa SAP S/4HANA Cloud Public Edition, Private Edition và on-premise. Khi thực hành trên hệ thống thử, ghi rõ phiên bản, phạm vi TM và ứng dụng thực sự có quyền sử dụng. Các tên cấu hình minh họa trong bài không phải mã chuẩn SAP.

## 2. Bốn lớp cần tách biệt

### 2.1. Hợp đồng: ai mua dịch vụ của ai?

Freight agreement thể hiện thỏa thuận dịch vụ vận tải với nhà vận tải. Calculation sheet sắp xếp các dòng cước; từng dòng có thể dùng mức tiền cố định hoặc bảng giá. Rate table giữ mức giá theo những chiều lựa chọn và kỳ hiệu lực. SAP cũng phân biệt bảng giá dùng chung với bảng giá cục bộ trong agreement. Đây là mô hình nền tảng của bài. [SAP Learning: Managing Freight Agreements and Rate Tables](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/managing-freight-agreements_fb697953-939f-4074-936a-eee8a2873676)

Trong TM-08, đối tác cần đối chiếu cước giao hàng là **VC-02**. Không nhầm với:

| Đối tượng | Vai trò trong tình huống | Không dùng thay cho |
|---|---|---|
| NCC-08 | Bán hàng HH-08 | Nhà vận tải VC-02 |
| VC-01 | Cước mua hàng IN-08 | Cước giao cho KH-08 |
| VC-02 | Dịch vụ vận chuyển giao khách | Nhà cung cấp hàng hóa |
| KH-08 | Khách mua HH-08 | Bên cung cấp vận tải |

PO-08 mua 100 chiếc HH-08 với giá hàng hóa 10.000.000 đồng, không tự trở thành freight agreement trả cước cho VC-02.

Mã tổ chức mua dịch vụ vận tải chưa được đề bài cung cấp. Người học phải lấy mã được phê duyệt từ môi trường thử và ghi vào bằng chứng; không tự suy từ TM01, K01 hoặc mã tổ chức mua của quy trình khác.

### 2.2. Công thức: tính những khoản nào?

Đặt tên dễ đọc cho ba dòng cước trong thiết kế bài thử:

| Nhãn minh họa | Ý nghĩa nghiệp vụ | Căn cứ |
|---|---|---|
| Cố định chuyến | Khoản mở chuyến | 200.000 đồng/chuyến |
| Theo khối lượng | Cước theo hàng thực giao | 8.000 đồng/kg |
| Phụ phí chuyến | Khoản bổ sung một lần | 50.000 đồng/chuyến |

Đây là nhãn giải thích, không yêu cầu tạo đúng ba charge type mang những tên này trong hệ thống thật. Khi triển khai sandbox, lập bảng ánh xạ sang charge type được người phụ trách cấu hình cho phép.

Không tạo thêm dòng “cước trọn gói 650.000” rồi vẫn cộng ba thành phần của FO-81 vào tổng. Một dòng tổng chỉ dùng để tổng hợp các dòng con, không đại diện cho dịch vụ mới.

### 2.3. Giá: lấy mức nào và theo đơn vị nào?

Biểu cước mẫu có một đơn giá 8.000 đồng cho **1 kg**, không có chiết khấu bậc thang, cước tối thiểu, trần cước, tỷ lệ phần trăm hoặc chỉ số nhiên liệu.

Một bảng giá chọn được ô 8.000 nhưng khai đơn vị giá 100 kg vẫn sai. “Chọn đúng ô giá” và “nhân đúng căn cứ với đơn vị giá” là hai phép kiểm khác nhau.

### 2.4. Chứng từ: đã tính, đã chấp nhận hay đã chi?

Phải tách các mức bằng chứng:

1. Tính tay từ điều khoản và dữ liệu giao hàng.
2. Cấu hình và tính thử trong sandbox.
3. So kết quả với yêu cầu thu cước của VC-02.
4. Chấp nhận phần hợp lệ theo quy trình duyệt.
5. Ghi nhận công nợ hoặc thanh toán theo quy trình kế toán riêng.

Đạt bước 2 không tự chứng minh bước 4 hoặc 5 đã xảy ra. Trong dữ liệu mẫu, cước VC-02 sau điều chỉnh **chưa được chi**.

## 3. Dữ kiện cần dùng của TM-08

### 3.1. Hai chuyến giao hàng

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Hàng HH-08 tính theo chiếc; mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

| Chuyến | Delivery | Ngày giao theo tình huống | Số chiếc giao ra | Khối lượng dùng cho bài |
|---|---|---|---:|---:|
| FO-81 | DL-81 | 10/06 | 50 | 50 kg |
| FO-82 | DL-82 | 11/06 | 25 | 25 kg |

FO-82 giao ngày 11/06 vì lịch nhận đã được dời một ngày. Phiếu xuất DL-82 tới ERP ngày 12/06, dùng ngày xuất thực 11/06 và khóa liên kết DL-82 để khớp FO-82, không tạo thêm chuyến.

Biểu cước mỗi chuyến:

```text
Cước trước phụ phí = 200.000 + 8.000 × khối lượng thực giao (kg)
Phụ phí            = 50.000, đúng một lần cho mỗi chuyến
Tổng cước chuyến   = cước trước phụ phí + phụ phí
```

Ca chính dùng VND, giả định tiền thuế, chiết khấu và chênh lệch tỷ giá bằng 0.

Đề bài không cung cấp trọng lượng bao bì. Vì vậy bảng 50/25 kg là khối lượng kiểm soát từ số chiếc và hệ số 1 kg/chiếc đã cho. Không tự thêm trọng lượng HU, chọn trọng lượng quy đổi theo thể tích hoặc giả định rằng mọi trường gross weight trong hệ thống đều đã khớp bảng này.

### 3.2. Những thay đổi không làm giảm cước của hai chuyến

Ngày 12/06, khách trả 5 chiếc từ DL-82 theo RT-08. Gửi lại RT-08 không tạo một lần trả hàng mới.

Lượng bán thuần là 70 chiếc, nhưng hai chuyến giao ra vẫn chở **75 chiếc, tương ứng 75 kg**. Đề bài không quy định hoàn cước giao ban đầu hoặc cước dịch vụ thu hồi. Vì vậy:

- Không giảm FO-82 từ 25 kg xuống 20 kg để tính lại cước giao.
- Không tự thêm một freight order hoặc cước chiều về.
- Không lấy tồn cuối 30 chiếc làm khối lượng tính cước.
- Không coi yêu cầu quét lại khi lấy hàng là chuyến vận tải thứ ba.

### 3.3. Yêu cầu thu cước cần kiểm tra

VC-02 đòi 1.150.000 đồng do lặp một phụ phí. Người học phải chỉ ra khoản lặp 50.000 đồng và chỉ chấp nhận **1.100.000 đồng sau điều chỉnh**.

Đề bài chưa cho biết phụ phí bị lặp nằm trên FO-81 hay FO-82. Không tự kết luận vị trí; phải truy dòng chi tiết của yêu cầu thu cước. Chênh lệch tổng chỉ giúp xác định số tiền cần giải thích, không thay thế bằng chứng dòng.

## 4. Thiết kế bộ cấu hình kiểm thử

### 4.1. Hồ sơ quyết định trước khi cấu hình

Chuẩn bị một bản thiết kế được duyệt trong môi trường thử:

| Mục quyết định | Giá trị hoặc yêu cầu của ca chính |
|---|---|
| Nhà vận tải | VC-02 |
| Bên mua dịch vụ | Tổ chức mua vận tải hợp lệ của sandbox, phải ghi rõ |
| Đồng tiền | VND |
| Phạm vi biểu cước | Hai chuyến đường bộ FO-81, FO-82 của tình huống |
| Khoản theo lượng | 8.000 cho 1 kg thực giao |
| Khoản cố định | 200.000 cho mỗi chuyến |
| Phụ phí | 50.000 đúng một lần mỗi chuyến |
| Ngày tính | Chọn và ghi rõ quy tắc ngày tính được duyệt |
| Hiệu lực | Bao phủ ngày tính của cả FO-81 và FO-82 |
| Thuế, chiết khấu, tỷ giá | Không phát sinh trong ca chính |

Không bịa mã điểm đến, tuyến, shipping type hoặc mã cấu hình từ mã chứng từ. Nếu màn hình bắt buộc những thuộc tính này, dùng dữ liệu sandbox đã phê duyệt và lưu ánh xạ.

Khi thiếu cấu hình cần thiết, ghi “chưa đủ dữ kiện để chạy sandbox”, không thay bằng ảnh mô phỏng rồi báo đã chạy SAP.

### 4.2. Căn cứ số lượng khác với cấp phân giải dòng cước

Có hai câu hỏi riêng:

- **Calculation base:** lấy giá trị gì, chẳng hạn khối lượng?
- **Resolution base:** tính dòng cước ở cấp nào, chẳng hạn đầu freight order hay từng stage?

SAP mô tả các mức phân giải như root, stage và product; lựa chọn mức này làm thay đổi số lần dòng cước được tính. Ngày tính do calculation profile chi phối việc xét hiệu lực. Chi tiết dòng cước là nơi kiểm tra rate, currency và amount. [SAP Learning: Configuring Charge Management and Explaining the Charge Calculation Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/configuring-charge-management-and-explaining-the-charge-calculation-process_d2c3b050-5874-4439-a88e-8dcfa231311c)

Áp dụng vào thiết kế TM-08:

| Dòng | Phạm vi đếm mong muốn | Dữ liệu đầu vào | Lỗi cần ngăn |
|---|---|---|---|
| Cố định | Một lần trên mỗi FO | Một chuyến hợp lệ | Nhân theo số sản phẩm hoặc số HU |
| Theo kg | Tổng kg hợp lệ của FO | 50 hoặc 25 | Cộng trùng khối lượng ở root và product |
| Phụ phí | Một lần trên mỗi FO | Điều kiện phụ phí của ca | Lặp theo stage, dòng hàng hoặc lần nhận thông điệp |

Thiết kế đầu FO phù hợp với điều khoản “mỗi chuyến” của ca này. Khi ánh xạ sang hệ thống, phải kiểm tra cấu trúc FO và khả năng cấu hình thực tế, không chỉ gõ chữ ROOT vào tài liệu rồi coi là hoàn thành.

Hai HU hoặc nhiều dòng sản phẩm trong cùng một FO không tự tạo hai khoản mở chuyến. Ngược lại, hai FO riêng là hai chuyến, nên có hai khoản 200.000 và hai khoản 50.000 trong tổng ca chính.

### 4.3. Calculation sheet minh họa

Bảng dưới là đặc tả chức năng để ánh xạ sang màn hình được hỗ trợ, không phải dữ liệu import:

| Thứ tự minh họa | Vai trò | Cách tính | Góp vào tổng |
|---:|---|---|---|
| 10 | Cố định chuyến | 200.000 VND cho mỗi FO | Có |
| 20 | Theo khối lượng | Kg tính cước × 8.000 VND/1 kg | Có |
| 30 | Cộng trước phụ phí | Tổng dòng 10 và 20 | Chỉ làm tổng trung gian |
| 40 | Phụ phí chuyến | 50.000 VND cho mỗi FO | Có |
| 50 | Tổng cuối | Dòng 10 + 20 + 40 | Chỉ làm tổng cuối |

Nếu hệ thống không cần hoặc không hỗ trợ dòng trung gian theo cách trình bày này, giữ ba dòng tiền thực và xem tổng ở kết quả chuẩn. Không tạo dòng tính tiền bổ sung để bắt chước hình thức bảng.

Cần chứng minh mỗi dòng thực góp vào tổng đúng một lần. Đặc biệt, không cộng cả dòng 30 và các dòng 10/20 vào dòng 50.

### 4.4. Rate table, scale và price unit

Mức 8.000 đồng/kg có thể được biểu diễn bằng bảng giá phù hợp với hệ thống thử. Vì ca chính không có nhiều mức giá, không cần tự thêm bậc 25 kg và 50 kg với giá khác nhau.

Nếu bài thực hành bắt buộc dùng rate table, lập đặc tả:

| Thành phần | Cách ghi trong thiết kế bài |
|---|---|
| Đơn giá | 8.000 VND |
| Đơn vị giá | 1 kg |
| Đại lượng nhân | Kg tính cước đã đối chiếu của FO |
| Điều kiện tìm giá | Thuộc tính sandbox hợp lệ, phải ghi lại |
| Dải lượng | Bao phủ 25 và 50 kg, không để khoảng trống hoặc chồng lấn ngoài ý muốn |
| Phương pháp | Phù hợp công thức tuyến tính, không tự dùng clipping/breakweight |
| Kỳ hiệu lực | Phù hợp ngày tính đã chọn |

Không nhầm scale dùng để **tìm mức giá** với calculation rule dùng để **tính số tiền**. Có trường hợp cùng một mức giá được tìm theo tuyến nhưng số tiền lại nhân theo kg. [SAP Help: Rate Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/8d29b052a21ffb27e10000000a44176d.html)

Ví dụ sai đơn vị giá:

```text
Đúng: 8.000 VND / 1 kg × 25 kg   = 200.000 VND
Sai:  8.000 VND / 100 kg × 25 kg =   2.000 VND
```

Ví dụ này giả định phép nhân tỷ lệ trực tiếp để chỉ ra sai đơn vị, không mô tả mọi quy tắc làm tròn hoặc mức tối thiểu của SAP.

### 4.5. Hiệu lực, trạng thái và ngày tính

Đối chiếu ít nhất ba lớp: hiệu lực agreement, hiệu lực dòng/bảng giá liên quan và ngày tính trên chứng từ. Một agreement hợp lệ nhưng rate table không có mức dùng được vẫn chưa đủ.

SAP xác định agreement/calculation sheet theo các thuộc tính của chứng từ; cấu hình determination có thể tác động đến kết quả lựa chọn. Vì vậy cần đọc agreement thực tế được tìm thấy thay vì suy rằng hệ thống luôn chọn bản rẻ nhất hoặc bản tạo mới nhất. [SAP Help: Agreement and Calculation Sheet Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9f52e452eb13ec2de10000000a423f68.html)

Trong ca chính, cả FO-81 và FO-82 dùng cùng biểu cước đã cho. Người học cần ghi rõ ngày tính thực tế của từng FO và kỳ giá bao phủ nó.

DL-82 xuất thực 11/06 nhưng ERP nhận dữ liệu 12/06. Mốc nhận thông điệp không tự trở thành ngày tính giá. Nếu cấu hình chọn ngày hệ thống thay vì ngày nghiệp vụ được duyệt, phải giải thích và kiểm thử tác động, không âm thầm đổi ngày để “ra đúng tổng”.

Không sửa thỏa thuận đã dùng cho chứng từ khác chỉ để chữa một kết quả sai. Dùng bản sao hoặc quy trình thay đổi có kiểm soát trong sandbox.

## 5. Trình tự thực hành trên môi trường thử

### Bước 1: Khóa phạm vi và tính kỳ vọng độc lập

Lập bảng chỉ có FO-81 và FO-82. Đối chiếu delivery, số chiếc, đơn vị kg, nhà vận tải và ngày nghiệp vụ. Tính kỳ vọng bằng điều khoản trước khi xem kết quả SAP.

Giữ cả công thức và dữ liệu đầu vào. Một ảnh tổng 1.100.000 không cho biết người tính đã vô tình dùng 70 kg rồi bù sai ở dòng khác hay chưa.

### Bước 2: Đối chiếu đầu vào trên freight order

Với mỗi FO, ghi:

- Mã FO, delivery tham chiếu và trạng thái nghiệp vụ thích hợp cho bài thử.
- VC-02 và tổ chức mua dịch vụ được phép.
- Kg tính cước cùng nguồn lấy số lượng.
- Ngày tính, tiền tệ và phạm vi vận tải.
- Số phiên bản hoặc thời điểm thay đổi chứng từ nếu công cụ cung cấp.

Nếu FO-82 hiện 20 kg do dữ liệu trả hàng đã làm giảm nhầm lượng giao ban đầu, dừng xác nhận kết quả cước và truy nguyên dữ liệu. Không tăng đơn giá để bù chênh lệch.

### Bước 3: Chuẩn bị agreement và mức giá

Trong ứng dụng quản lý agreement được hệ thống hỗ trợ:

1. Chọn đúng nhà vận tải và tổ chức mua dịch vụ.
2. Kiểm tra VND và kỳ hiệu lực.
3. Gắn calculation sheet và các dòng cước đã thiết kế.
4. Duy trì hoặc tham chiếu mức 8.000 VND/1 kg.
5. Kiểm tra điều kiện áp dụng và phạm vi tính một lần.
6. Hoàn tất trạng thái sử dụng theo quy trình sandbox.

Lưu bằng chứng phần liên kết, không chỉ trang đầu agreement. Với bảng giá tham chiếu, lưu cả định danh và kỳ hiệu lực thực tế dùng được.

### Bước 4: Tính cước và đọc chi tiết

Kích hoạt chức năng tính cước mà ứng dụng thử cung cấp, rồi xem từng dòng. Khi không tính được, giữ thông báo và cấu hình liên quan; không nhập tay tổng đúng để biến lỗi cấu hình thành một ca đạt.

Với mỗi dòng, đối chiếu:

| Cột bằng chứng | Câu hỏi phải trả lời |
|---|---|
| Charge type và mô tả | Có đúng khoản nghiệp vụ không? |
| Agreement/calculation sheet | Có đúng nguồn điều khoản không? |
| Rate hoặc flat amount | Có đúng 200.000, 8.000/kg, 50.000 không? |
| Calculation base và quantity | Dùng đúng 50/25 kg không? |
| Resolution | Đếm đúng một lần mỗi chuyến không? |
| Currency và amount | Có đúng VND và số tiền dòng không? |
| Tổng cuối | Có cộng mỗi dòng thực đúng một lần không? |

Trường không hiện trên màn hình phải được giải thích bằng log hoặc tài liệu cấu hình được phép truy cập. Không điền kết quả suy đoán vào cột “quan sát thực tế”.

### Bước 5: So với yêu cầu của VC-02

Đặt ba cột cạnh nhau: kỳ vọng tính tay, kết quả cước hệ thống thử và yêu cầu của nhà vận tải.

Chênh lệch 50.000 phải được đối chiếu đến khoản phụ phí lặp. Không sửa đơn giá kg để hạ tổng từ 1.150.000 xuống 1.100.000; cách đó làm mất dấu lỗi và phá các lần tính tiếp theo.

### Bước 6: Kiểm tra cập nhật và tính lại

Sau khi đã có một kết quả gốc:

- Cho bản sao ca thử nhận lại cùng sự kiện DL-82.
- Kiểm tra không phát sinh FO thứ ba.
- Tính lại trên cùng FO với cùng căn cứ.
- Đối chiếu số dòng cước và tổng hiện hành.
- Ghi nhận cách hệ thống xử lý dòng tự động, dòng thủ công hoặc bản lịch sử, nếu có.

Không áp đặt rằng SAP luôn xóa mọi dòng cũ hoặc tự chống trùng mọi khoản nhập tay. Tiêu chí nghiệp vụ là **kết quả cước có hiệu lực không chứa khoản tính lặp**, cùng lịch sử giải thích được.

## 6. Bộ kiểm thử có chủ đích

Mỗi phép thử lỗi dùng bản sao độc lập và trả về dữ liệu gốc trước phép thử tiếp theo. Không cộng kết quả của các nhánh vào tổng ca chính.

| Mã ca | Thay đổi trong bản sao | Điều phải quan sát |
|---|---|---|
| TC-01 | Dữ liệu gốc hai FO | Mỗi FO có ba khoản thực, tổng khớp điều khoản |
| TC-02 | Nhận lại cùng dữ liệu DL-82 | Không thêm chuyến hay phụ phí có hiệu lực |
| TC-03 | Hai dòng hàng cùng tổng kg trên một FO | Khoản cố định và phụ phí không nhân đôi |
| TC-04 | Đổi price unit của mức 8.000 từ 1 kg thành 100 kg | Phát hiện sai đơn vị, không duyệt dù có rate |
| TC-05 | Đưa ngày tính ra ngoài kỳ dùng được | Không coi là hợp lệ chỉ vì đã nhập mức giá |
| TC-06 | Bỏ nhà vận tải hoặc dùng sai đối tác | Không kết luận “không có hợp đồng” khi chưa kiểm tra đầu vào |
| TC-07 | Thêm một phụ phí 50.000 vào một FO | Có chênh lệch 50.000, xác định được dòng bị lặp |
| TC-08 | Dùng 20 kg cho FO-82 sau RT-08 | Phát hiện dùng nhầm lượng bán thuần thay lượng giao |
| TC-09 | Gộp 75 kg vào một chuyến của xe 50 kg | Từ chối phương án quá tải, không lấy giá rẻ làm tiêu chí duy nhất |
| TC-10 | Cập nhật thông điệp DL-82 ngày 12/06 | Ngày nhận dữ liệu không tự đổi quy tắc ngày tính được duyệt |

TC-09 minh họa sự cần thiết của kiểm tra chéo logistics: một phép tính cước đúng công thức vẫn có thể dựa trên phương án vận tải không khả thi. Bài này không yêu cầu thay cấu hình lập kế hoạch hoặc thực hiện booking.

Với TC-05 và TC-06, tên trạng thái/thông báo có thể khác theo bản SAP. Ghi đúng thông báo đã quan sát, không coi một mã thông báo giả định là điều kiện bắt buộc của mọi hệ thống.

## 7. Bài tập: tự lập bảng nghiệm thu

**Dừng trước phần tự đối chiếu để làm bài.**

Dùng duy nhất dữ liệu ở mục 3 và các quyết định cấu hình ở mục 4. Chưa dùng kết quả SAP làm đáp án tính tay.

### Yêu cầu A: Phân rã cước

Điền bảng:

| Chỉ tiêu | FO-81 | FO-82 | Cộng hai chuyến |
|---|---:|---:|---:|
| Kg giao thực tế | … | … | … |
| Khoản cố định | … | … | … |
| Cước theo kg | … | … | … |
| Cước trước phụ phí | … | … | … |
| Phụ phí hợp lệ | … | … | … |
| Tổng chấp nhận | … | … | … |

Giải thích tại sao hai chuyến có hai khoản cố định, nhưng việc nhận lại cùng thông điệp không tạo khoản cố định thứ ba.

### Yêu cầu B: Chẩn đoán yêu cầu 1.150.000

1. Tính sai lệch so với điều khoản.
2. Nêu bằng chứng tối thiểu để xác định dòng phụ phí lặp.
3. Cho biết có thể kết luận phụ phí lặp ở FO nào chỉ từ tổng hay không.
4. Viết quyết định xử lý đủ rõ để không xóa lịch sử yêu cầu ban đầu.
5. Phân biệt “chấp nhận sau điều chỉnh” với “đã thanh toán”.

### Yêu cầu C: Phân biệt các căn cứ dễ nhầm

Giải thích vì sao không sử dụng:

- 70 kg sau khi trừ 5 chiếc khách trả.
- 30 kg hàng tồn cuối kỳ.
- 100 kg toàn bộ lô mua.
- Ngày 12/06 làm ngày giá chỉ vì ERP nhận DL-82 vào ngày đó.

### Yêu cầu D: Kiểm tra chức năng một lần

Trên bản sao ca thử, mô tả cách phát hiện phụ phí bị tính ở cấp product hoặc stage thay vì một lần mỗi chuyến. Giữ tổng kg không đổi để chỉ thay một biến cần kiểm tra.

Nếu không có quyền dùng sandbox, nộp thiết kế, công thức và kỳ vọng, đánh dấu rõ **chưa chạy thử SAP**. Không báo PASS thực thi.

## 8. Tự đối chiếu kết quả

### 8.1. Số kiểm soát ca chính

| Chỉ tiêu | FO-81 | FO-82 | Tổng |
|---|---:|---:|---:|
| Khối lượng | 50 kg | 25 kg | 75 kg |
| Cố định chuyến | 200.000 | 200.000 | 400.000 |
| Theo kg | 400.000 | 200.000 | 600.000 |
| Trước phụ phí | 600.000 | 400.000 | 1.000.000 |
| Phụ phí hợp lệ | 50.000 | 50.000 | 100.000 |
| Tổng cước | **650.000** | **450.000** | **1.100.000** |

Tất cả số tiền trong bảng là VND.

Hai phép kiểm độc lập:

```text
Theo từng chuyến:
650.000 + 450.000 = 1.100.000

Theo loại khoản:
2 × 200.000 + (50 + 25) × 8.000 + 2 × 50.000
= 400.000 + 600.000 + 100.000
= 1.100.000
```

“Phụ phí một lần” nghĩa là một lần trên **mỗi chuyến**, không phải một lần cho toàn bộ đơn bán SO-08. Nếu chỉ tính một khoản 50.000 cho cả hai chuyến thì ra 1.050.000, thiếu 50.000.

### 8.2. Chênh lệch yêu cầu thu cước

```text
Yêu cầu VC-02               1.150.000
Cước có căn cứ              1.100.000
Phần phải làm rõ/điều chỉnh     50.000
```

Nếu các khoản cố định và theo kg đã đúng, yêu cầu 1.150.000 tương ứng phụ phí tổng 150.000, tức ba lượt 50.000 trong khi chỉ có hai chuyến. Đây là dấu hiệu đối chiếu phù hợp với dữ kiện “lặp một phụ phí”.

Tuy vậy, vẫn cần truy chi tiết để tìm đúng dòng. Tổng tiền không cho biết khoản lặp nằm ở chứng từ nào, được đưa từ nguồn nào, hoặc một dòng được sao chép hay nhập tay.

Kết quả nghiệp vụ mong muốn:

- Giữ tham chiếu yêu cầu gốc 1.150.000 và lý do sai lệch.
- Có bằng chứng loại phần lặp 50.000 theo quy trình.
- Chỉ chấp nhận 1.100.000 sau điều chỉnh được duyệt.
- Không ghi nhận thêm dịch vụ hoặc thanh toán lần hai.
- Không xóa dấu vết sai lệch để làm báo cáo nhìn như chưa từng có lỗi.

Đây là yêu cầu kiểm soát của bài, không khẳng định một nút thao tác cụ thể tự thực hiện toàn bộ các bước trên.

### 8.3. Lỗi dùng lượng sau trả hàng

Nếu lấy 20 kg cho FO-82:

```text
Cước FO-82 sai = 200.000 + 20 × 8.000 + 50.000
              = 410.000
Tổng sai      = 650.000 + 410.000
              = 1.060.000
Thiếu         = 40.000
```

Chênh lệch 40.000 là 5 kg × 8.000. Việc khách trả hàng không làm cho khối lượng 25 kg đã giao trên FO-82 chưa từng được vận chuyển.

Không suy ra cước thu hồi bằng 40.000: dữ liệu không cung cấp điều khoản chiều về.

### 8.4. Lỗi gộp hai chuyến thành một

Nếu chỉ áp dụng một lần khoản cố định và phụ phí cho 75 kg:

```text
200.000 + 75 × 8.000 + 50.000 = 850.000
```

Con số này không phải cước đúng của ca chính. Nó bỏ mất một lần mở chuyến và một phụ phí, đồng thời dựa vào chuyến 75 kg vượt khả năng xe 50 kg.

Không “sửa” bằng cách tăng giá kg để biến 850.000 thành 1.100.000. Phải giữ cấu trúc hai chuyến thực tế.

## 9. Đối chiếu với kho và kế toán mà không cộng trùng

### 9.1. Tách cước mua với cước bán

IN-08 của VC-01 là cước mua 1.000.000 đồng, phân bổ cho 100 chiếc. Cước VC-02 là cước giao khách 1.100.000 đồng sau điều chỉnh.

Theo giả định riêng của tình huống:

| Khoản | Xử lý trong bài mẫu | Điều không được làm |
|---|---|---|
| IN-08, VC-01 | Phân bổ cước mua vào lô hàng | Gộp với cước FO-81/82 |
| FO-81/82, VC-02 | Chi phí bán hàng, chưa chi | Tăng giá nhập HH-08 |
| Khoản lặp 50.000 | Chờ xử lý, loại khỏi số chấp nhận sau điều chỉnh | Biến thành chi phí hợp lệ để khớp yêu cầu |

Đây là giả định hạch toán của TM-08, không phải hướng dẫn kế toán áp dụng cho mọi doanh nghiệp.

Số kiểm soát liên quan của ca mẫu: lãi gộp 3.500.000, trừ cước bán 1.100.000 còn 2.400.000. Nếu dùng yêu cầu chưa điều chỉnh 1.150.000 thì chỉ còn 2.350.000, sai 50.000 so với ca được duyệt.

### 9.2. Tính cước không đồng nghĩa sinh bút toán

Không cộng một lần chi phí khi tính FO, một lần khi lập chứng từ thanh toán cước và một lần khi nhận hóa đơn khớp.

Thiết kế kiểm thử kế toán cần truy tham chiếu xuyên suốt theo chức năng thực tế được triển khai, xác định thời điểm nào ghi nhận chi phí/công nợ và thời điểm nào chỉ là kết quả tính hoặc đối chiếu.

Bài này chỉ yêu cầu giải thích mối liên hệ và số kiểm soát; không yêu cầu tạo chứng từ tài chính thật.

### 9.3. Cước không thay thế kiểm tra tồn

Sau giao 75 và trả 5, tồn cuối của ca là 30 chiếc. Con số đó giúp đối chiếu chuỗi hàng hóa, không phải căn cứ thay khối lượng vận chuyển.

Hai đối chiếu cùng phải đúng:

- Dòng hàng: 100 nhập − 75 giao + 5 trả = 30 tồn.
- Dòng cước: hai chuyến 50/25 kg, tổng hợp lệ 1.100.000.

Một dòng đúng không bù được dòng kia sai.

## 10. Hồ sơ bằng chứng và tiêu chí hoàn tất

### 10.1. Bộ bằng chứng tối thiểu

| Bằng chứng | Nội dung phải giữ |
|---|---|
| Điều khoản mẫu | Ba thành phần cước và quy tắc một lần mỗi chuyến |
| FO-81/82 | Delivery, carrier, kg, ngày tính và tiền tệ |
| Agreement | Định danh, kỳ hiệu lực và bên liên quan |
| Calculation sheet | Dòng thực, nguồn giá và phạm vi tính |
| Rate table | Mức 8.000, đơn vị 1 kg và kỳ dùng được |
| Kết quả tính | Từng dòng và tổng từng FO |
| So yêu cầu VC-02 | 1.150.000, sai lệch 50.000 và số chấp nhận sau điều chỉnh |
| Ca nhận lại dữ liệu | Không phát sinh chuyến hoặc khoản phụ phí lặp có hiệu lực |
| Phạm vi thực hiện | Phần đã chạy sandbox, phần chỉ lập thiết kế |

Nếu không có màn hình hoặc quyền xem một lớp cấu hình, đánh dấu thiếu bằng chứng. Không điền giá trị mong muốn vào ô kết quả thực tế.

### 10.2. Checklist nghiệm thu chức năng

- [ ] Đúng đối tác VC-02, không lấy agreement của NCC-08 hoặc VC-01.
- [ ] Đơn vị giá được chứng minh là 8.000 VND/1 kg.
- [ ] Hai FO giữ đúng 50 và 25 kg đã vận chuyển.
- [ ] Khoản cố định và phụ phí tính đúng một lần trên mỗi chuyến.
- [ ] Không cộng lại dòng tổng trung gian như một khoản dịch vụ.
- [ ] Ngày tính và các kỳ hiệu lực được lưu trong bằng chứng.
- [ ] FO-81 khớp 650.000, FO-82 khớp 450.000.
- [ ] Yêu cầu 1.150.000 được làm rõ tới dòng lặp, không sửa đơn giá để ép khớp.
- [ ] Số chấp nhận sau điều chỉnh là 1.100.000, chưa tự kết luận đã chi.
- [ ] Các ca lỗi độc lập không làm thay đổi kết quả ca chính.
- [ ] Phần đã thực thi và phần chưa thực thi được phân biệt rõ.

## 11. Tài liệu tham khảo và giới hạn

Các nguồn dưới đây giải thích đối tượng, cơ chế lựa chọn và tính cước SAP; các mã chứng từ và số tiền TM-08 là dữ liệu giả lập của bài.

- [SAP Learning: Managing Freight Agreements and Rate Tables](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/managing-freight-agreements_fb697953-939f-4074-936a-eee8a2873676): đối chiếu cấu trúc agreement, calculation sheet và rate table với sản phẩm được học.
- [SAP Learning: Configuring Charge Management and Explaining the Charge Calculation Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/configuring-charge-management-and-explaining-the-charge-calculation-process_d2c3b050-5874-4439-a88e-8dcfa231311c): tra các khái niệm calculation profile, resolution base và chi tiết kết quả cước.
- [SAP Help: Rate Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/8d29b052a21ffb27e10000000a44176d.html): kiểm tra cách tìm mức giá trong tài liệu đúng phiên bản.
- [SAP Help: Agreement and Calculation Sheet Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9f52e452eb13ec2de10000000a423f68.html): kiểm tra điều kiện tìm agreement và calculation sheet.

Không suy từ tài liệu Public Edition rằng mọi màn hình, quy tắc xác định hoặc tính năng có sẵn y hệt trên các triển khai khác. Không dùng phụ phí cố định 50.000 của ca này như một cấu hình fuel surcharge theo chỉ số.

Kết luận của bài: đúng giá phải đi cùng đúng lượng, đúng ngày, đúng cấp tính và đúng số lần. Với TM-08, chuỗi bằng chứng phải giải thích được **hai chuyến, 75 kg, cước hợp lệ 1.100.000 và một khoản phụ phí lặp 50.000 bị loại sau điều chỉnh**.
