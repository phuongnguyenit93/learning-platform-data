# Dự phòng cho thay đổi phạm vi, chậm dữ liệu và kéo dài kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dự phòng **ngân sách**, **tiến độ** và **năng lực nguồn lực** trong một dự án triển khai ERP.
2. Nhận diện tác nhân, dấu hiệu cảnh báo và tác động dây chuyền của ba rủi ro: thay đổi phạm vi, dữ liệu chậm, kiểm thử kéo dài.
3. Ước lượng dự phòng từ danh mục rủi ro, tác động chi phí, xác suất và phụ thuộc trên đường găng.
4. Thiết lập điều kiện sử dụng, thẩm quyền phê duyệt, báo cáo dự báo hoàn tất và cơ chế điều chỉnh kế hoạch.
5. Xử lý tình huống dự báo vượt dự phòng nhưng vẫn phải bảo vệ tiêu chí nghiệm thu và an toàn khi go-live.

Trong **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit-gap) đến nghiệm thu và hỗ trợ vận hành; đồng thời tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Các công việc này phụ thuộc lẫn nhau: dữ liệu chưa đạt có thể làm chậm SIT/UAT; lỗi UAT có thể dẫn đến thay đổi cấu hình; thay đổi quy trình có thể tác động đến tích hợp, phân quyền và tài liệu đào tạo. Vì vậy, dự phòng phải gắn với **rủi ro có thể kiểm chứng** và ảnh hưởng qua các giai đoạn, không chỉ là một khoản phần trăm cộng vào tổng ngân sách.

## 1. Vì sao phải có dự phòng trong kế hoạch ERP?

Kế hoạch lý tưởng giả định yêu cầu được thống nhất sớm, dữ liệu đã chuẩn, người dùng có thời gian tham gia và kiểm thử hoàn thành đúng lần đầu. Trong thực tế, một quy tắc chiết khấu chưa được mô tả, mã khách hàng trùng, số dư công nợ không khớp hoặc lỗi ở bước giao tiếp giữa kho và kế toán đều có thể phát sinh thêm công việc.

Hậu quả cần tính đủ ba chiều:

- **Chi phí:** thiết kế/cấu hình lại, phát triển tích hợp, xử lý dữ liệu, chạy thử lại, giữ môi trường kiểm thử, thuê hỗ trợ và đào tạo bổ sung.
- **Tiến độ:** chờ quyết định nghiệp vụ, làm sạch dữ liệu, tái chạy migration, sửa lỗi, kiểm thử hồi quy và điều chỉnh cửa sổ cutover.
- **Nguồn lực:** cần thêm thời lượng của data owner, key user, chuyên gia IT, tư vấn đối tác, người phê duyệt và bộ phận vận hành.

Một dự án còn tiền không nhất thiết còn lịch và người. Nếu chỉ dự phòng ngân sách mà thiếu key user để chạy UAT, tư vấn bên ngoài cũng không thể tự xác nhận quy trình vận hành thay doanh nghiệp. Dự phòng phải đi kèm **điều kiện kích hoạt, quyền phê duyệt và cách đo mức tiêu thụ**.

## 2. Phân biệt các loại dự phòng và đường cơ sở

| Khoản mục | Mục đích | Nguyên tắc quản lý |
|---|---|---|
| **Chi phí công việc đã biết** | Thực hiện phạm vi đã duyệt, theo WBS, hợp đồng, đơn giá và kế hoạch nguồn lực. | Ước tính theo gói công việc, tránh trùng với khoản rủi ro. |
| **Dự phòng rủi ro (contingency reserve)** | Ứng phó các rủi ro **đã nhận diện nhưng chưa chắc xảy ra**, như thêm vòng chuyển đổi hoặc UAT. | Liên kết với risk register và tiêu chí giải ngân; thông lệ quản lý dự án thường đưa vào **cost baseline**. |
| **Dự trữ quản lý (management reserve)** | Nguồn cho công việc phát sinh **chưa dự kiến cụ thể**, do cấp quản lý có thẩm quyền quyết định. | Thông thường ở **ngoài cost baseline**; PM không được mặc nhiên tự sử dụng. |
| **Dự phòng tiến độ (schedule buffer)** | Bảo vệ mốc hoàn thành khi có biến động từ các công việc phụ thuộc. | Bố trí dựa trên đường găng, lịch cửa sổ triển khai và khả năng làm song song. |
| **Dự phòng năng lực** | Đảm bảo người và kỹ năng cần thiết khi phải tăng tốc hay làm thêm vòng. | Cam kết thời lượng key user/data owner, người thay thế, lịch huy động IT và đối tác. |

Ví dụ: Ước tính chi phí công việc là **8,0 tỷ đồng**, dự phòng rủi ro được duyệt **0,6 tỷ đồng** thì **cost baseline = 8,6 tỷ đồng**. Nếu tổ chức phê duyệt thêm **0,2 tỷ đồng dự trữ quản lý** ngoài baseline, tổng kinh phí dự kiến cần đảm bảo là **8,8 tỷ đồng**. Đây là mức nguồn có thể được cấp theo quy định, không đồng nghĩa phải chi đủ 8,8 tỷ đồng.

**Ba nguyên tắc phân biệt quan trọng:**

1. Không dùng dự phòng để che một khoản công việc đã biết nhưng bị bỏ sót khi lập giá thành; cần điều chỉnh ước tính và phê duyệt thích hợp.
2. Không tự động dùng dự phòng rủi ro cho mọi yêu cầu thay đổi phạm vi. Nếu yêu cầu vượt phạm vi được duyệt, phải kiểm tra hợp đồng, phạm vi công việc (SOW), quyền thay đổi baseline và nguồn tài trợ.
3. Dự phòng tiền, lịch và người **không thay thế cho nhau**. Phải báo cáo riêng từng chiều và quan hệ giữa chúng.

## 3. Dự phòng cho thay đổi phạm vi

### 3.1. Nguồn rủi ro thường gặp

Sau fit-gap, doanh nghiệp có thể phát hiện tính năng chuẩn ERP chưa đáp ứng một chính sách giá, cách phê duyệt đơn hàng, một báo cáo pháp định hoặc luồng tích hợp hiện hữu. Khi chạy prototype, key user đôi khi đề xuất thêm màn hình, trường dữ liệu hoặc quy tắc chưa nằm trong thiết kế đã duyệt.

Cần xác định yêu cầu thuộc loại nào:

- **Lỗi:** hệ thống không thực hiện đúng phạm vi/thiết kế đã duyệt. Đội thực hiện phải sửa theo trách nhiệm hợp đồng, không mặc nhiên coi đó là thay đổi có phí.
- **Thay đổi phạm vi:** bổ sung hoặc sửa quy tắc, tính năng, dữ liệu, tích hợp hay quy trình ngoài cơ sở đã duyệt; phải có change request (CR).
- **Tranh chấp chưa rõ:** cần truy vết SOW, tài liệu fit-gap, quyết định thiết kế, bản nghiệm thu và phạm vi bàn giao; không phân loại chỉ bằng lời nói.

### 3.2. Ước lượng tác động

Phân rã mỗi CR theo các nhóm: phân tích và thiết kế; cấu hình/phát triển; sửa tích hợp và dữ liệu; cập nhật phân quyền; SIT/UAT và kiểm thử hồi quy; tài liệu, đào tạo, hỗ trợ sau go-live. Chi phí tăng thêm là tổng các phần phát sinh **trừ phần tiết kiệm được hoặc đã có trong hợp đồng**.

Ví dụ, thêm bước phê duyệt chiết khấu có thể cần 70 triệu đồng cấu hình, 35 triệu điều chỉnh giao diện tích hợp, 25 triệu UAT và 20 triệu hướng dẫn/đào tạo: **tác động trực tiếp dự kiến 150 triệu đồng**. Nếu hạng mục chỉ cần 1 tuần thực hiện nhưng có thể làm song song với công việc khác, không mặc nhiên kết luận go-live lùi 1 tuần; phải kiểm tra đường găng và các mốc kiểm soát.

### 3.3. Cách giảm nhu cầu dùng dự phòng

Thống nhất nguyên tắc ưu tiên tính năng chuẩn; chốt quy trình to-be, các quyết định fit-gap và mốc đóng băng yêu cầu; kiểm soát phiên bản cấu hình. Một CR phải chỉ rõ giá trị kinh doanh, mức độ cấp thiết, phương án không làm/hoãn sang giai đoạn sau, tác động chi phí, lịch, dữ liệu, quyền, kiểm thử và người phê duyệt. Không cho triển khai chỉ bằng trao đổi miệng giữa key user và đối tác.

**Tín hiệu kích hoạt:** yêu cầu ngoài thiết kế đã duyệt, phát sinh tích hợp mới, thay đổi quy tắc kiểm soát hoặc dự báo tăng công sức của một gói việc vượt ngưỡng được quy định. Ngưỡng tiền và cấp duyệt phụ thuộc điều lệ dự án, quy chế tài chính và hợp đồng, không có mức chung cho mọi dự án.

## 4. Dự phòng cho dữ liệu chậm và đối soát không đạt

### 4.1. “Dữ liệu chậm” có nhiều nguyên nhân

Dữ liệu có thể nộp đúng ngày nhưng **chưa sẵn sàng sử dụng**: mã khách hàng hoặc vật tư trùng, đơn vị tính không nhất quán, thiếu mã thuế, thiếu chủ dữ liệu phê duyệt mapping, số dư mở không đối chiếu với hệ thống nguồn, hoặc dữ liệu thay đổi sau thời điểm chốt sổ.

Chuỗi công việc dữ liệu thường gồm **kiểm kê → làm sạch → chốt mapping → chạy thử migration → đối soát → xử lý sai lệch → phê duyệt → nạp chính thức**. Trễ một mắt xích có thể chặn SIT, UAT hoặc cutover. Việc một job nạp chạy thành công chỉ là bằng chứng kỹ thuật, **không thay** xác nhận chất lượng dữ liệu của data owner.

### 4.2. Các khoản phải dự phòng

| Đầu việc | Người tham gia chính | Chi phí/độ trễ có thể phát sinh |
|---|---|---|
| Kiểm kê, xác định nguồn tin cậy, định nghĩa trường | Data owner, key user | Họp quyết định dữ liệu chuẩn, bổ sung người làm dữ liệu |
| Làm sạch, gộp mã, chuẩn hóa | Data steward, bộ phận nghiệp vụ | Giờ sửa nguồn, duyệt ngoại lệ, xử lý bản ghi lịch sử |
| Mapping và công cụ chuyển đổi | IT, chuyên gia dữ liệu, đối tác | Chỉnh quy tắc ETL, chạy lại mock migration |
| Đối soát nguồn–đích | Data owner, kế toán/kho, IT | So sánh tổng và chi tiết, truy vết sai lệch |
| Chốt dữ liệu và cutover | Nghiệp vụ, IT, đối tác | Ngừng giao dịch, sao lưu, nạp chính thức, kiểm tra và khôi phục nếu cần |

**Dự phòng tiến độ hợp lý** cần chứa thời gian cho ít nhất một số vòng chạy thử có chủ đích, xử lý sai lệch và duyệt lại. Với các miền dữ liệu quan trọng, xác định ngày phải sẵn sàng để SIT/UAT sử dụng, tỷ lệ lỗi và ngoại lệ được phép theo chính sách dự án, mẫu đối chiếu bắt buộc, thời điểm chốt số dư. Tránh chỉ ghi “dữ liệu cơ bản xong”.

**Ví dụ kiểm soát:** Data owner công nợ quy định phải đối soát số lượng chứng từ mở, tổng giá trị phải thu và các nhóm tuổi nợ tại cùng thời điểm chốt sổ. Nếu tổng tiền lệch hoặc chứng từ thiếu, data owner quyết định xử lý hoặc trình chấp nhận ngoại lệ đúng thẩm quyền; IT/đối tác kiểm tra mapping và nhật ký nạp.

**Tín hiệu kích hoạt:** quá hạn mốc chuẩn bị dữ liệu, lỗi dữ liệu không giảm qua các đợt chạy thử, thiếu người ký xác nhận, hoặc sai lệch đối soát vượt tiêu chí đã duyệt. PM phải cập nhật tác động đến SIT, UAT, cutover ngay khi xuất hiện, thay vì chờ đến sát go-live.

## 5. Dự phòng cho kiểm thử kéo dài

### 5.1. Nguyên nhân

Kiểm thử kéo dài thường do thiếu kịch bản xuyên phòng ban, người dùng không được giải phóng thời lượng, môi trường kiểm thử không ổn định, lỗi tích hợp/phân quyền, dữ liệu chưa đúng hoặc sửa lỗi tạo ảnh hưởng đến chức năng đã chạy đạt.

**SIT (System Integration Testing)** kiểm tra khả năng hoạt động và trao đổi dữ liệu giữa các thành phần theo thiết kế. **UAT (User Acceptance Testing)** kiểm chứng quy trình thực tế, ngoại lệ, đầu ra và kiểm soát theo tiêu chí chấp nhận nghiệp vụ. SIT pass không thay UAT, và các test case UAT đã chạy không đương nhiên đồng nghĩa quy trình đã được process owner nghiệm thu.

### 5.2. Ước lượng theo vòng kiểm thử

Kế hoạch nên xác định:

1. **Số và loại test case:** quy trình trọng yếu, ngoại lệ, báo cáo đối soát, phân quyền, tích hợp.
2. **Năng suất thực hiện:** thời gian chuẩn bị dữ liệu, chạy ca thử, ghi bằng chứng, xác nhận lỗi.
3. **Vòng sửa – thử lại:** phân tích nguyên nhân, sửa, triển khai bản mới, retest và regression test.
4. **Năng lực thật của key user:** mức phân bổ thời gian, lịch đóng sổ, người thay thế và người có quyền duyệt.
5. **Chi phí kéo dài:** tư vấn đối tác, IT, môi trường thử nghiệm, thay thế công việc thường ngày, đào tạo lại, hỗ trợ cutover.

Ví dụ, UAT kéo dài **2 tuần** với **5 key user**, mỗi người dành **50% thời gian**, thì năng lực nghiệp vụ cần bố trí thêm: **5 × 0,5 × 2 = 5 người-tuần**. Đây là **nhu cầu nhân sự**, không tự động là chi phí tiền mặt phát sinh 5 người-tuần; chỉ cộng thêm chi phí làm thêm giờ, thuê thay thế hoặc nguồn lực mới thực sự phải chi.

**Tín hiệu kích hoạt:** test case trọng yếu bị chặn nhiều ngày, lỗi nghiêm trọng còn mở sát mốc quyết định, tốc độ sửa lỗi thấp hơn tốc độ phát hiện lỗi, hoặc phòng ban không cung cấp đủ người dùng theo lịch. Mức nghiêm trọng và tiêu chí UAT phải thống nhất từ trước, không tự bỏ kiểm thử để giữ lịch.

## 6. Cách xác định dự phòng dựa trên rủi ro

### Bước 1 — Ghi danh mục rủi ro

Mỗi dòng trong **risk register** có mã, nguyên nhân, sự kiện, hậu quả, xác suất, tác động tiền, số ngày/tuần tác động lịch, người sở hữu, hành động ngăn ngừa, tín hiệu kích hoạt và phương án ứng phó. Tách rõ **rủi ro chưa xảy ra** khỏi **issue đã xảy ra**; mỗi loại có cách dự báo và sử dụng nguồn lực khác nhau.

### Bước 2 — Ước lượng tác động ròng

Dùng WBS, hợp đồng, công suất nhân sự và các lần chạy thử dự kiến. Với điểm chưa chắc, lập kịch bản ít ảnh hưởng – khả dĩ – nghiêm trọng. Ước lượng tác động ròng sau khi loại công việc đã có trong giá gói hoặc khoản giảm trừ. Phân tích cả việc rủi ro này có thể tạo ra hoặc làm tăng rủi ro khác.

### Bước 3 — Dùng giá trị kỳ vọng làm một phép tham chiếu

Với một rủi ro có xác suất \(P_i\) và chi phí phát sinh nếu xảy ra \(C_i\):

\[
\operatorname{EMV}_i=P_i\times C_i,\qquad
\operatorname{EMV}_{\text{tổng}}=\sum_iP_iC_i.
\]

**EMV (Expected Monetary Value)** thể hiện tác động tiền bình quân theo giả định xác suất, **không phải mức trần chi phí và không tự chứng minh dự phòng đủ**. Nếu nhiều rủi ro đồng thời hoặc phụ thuộc, cần dùng cây kịch bản, phân tích độ nhạy hay mô phỏng phù hợp để đánh giá khả năng vượt mức dự phòng; không giả định các rủi ro luôn độc lập.

### Bước 4 — Đặt mức dự phòng và cơ chế huy động

PM, finance, các owner và đối tác thảo luận kịch bản, khả năng giảm nhẹ, mức chấp nhận rủi ro và nguồn có thể bảo đảm. Quyết định riêng khoản **contingency**, **management reserve**, **schedule buffer** và **capacity dự phòng**. Không có tỷ lệ cố định kiểu “ERP luôn phải dự phòng 10%” phù hợp mọi dự án.

### Bước 5 — Cập nhật theo thực tế

Theo dõi ít nhất ba nhóm tiền: **đã chi**, **đã phê duyệt/cam kết nhưng chưa chi**, **mới dự báo hoặc đề nghị chưa được duyệt**. Phần dự phòng chưa cam kết được tính bằng:

\[
\text{Dự phòng chưa cam kết}
=\text{Dự phòng đã duyệt}
-\text{Đã sử dụng}
-\text{Đã cam kết chưa chi}.
\]

Báo cáo đồng thời **ETC (Estimate to Complete)**, tức chi phí ước tính để làm xong phần còn lại, và **EAC (Estimate at Completion)**, tức dự báo tổng chi phí khi hoàn tất. Xem riêng buffer tiến độ còn lại, công việc trên đường găng và nguồn nhân lực có thể huy động. Rủi ro đã hết hiệu lực thì đóng và giải phóng phần dự phòng chưa dùng theo quy định tài chính.

## 7. Ví dụ xuyên suốt: lập và sử dụng dự phòng

### 7.1. Giả định đầu vào

Một doanh nghiệp triển khai ERP cho mua hàng, bán hàng, kho và kế toán. Chi phí công việc đã biết được ước tính là **8.000 triệu đồng**; kế hoạch điều hành hướng đến go-live cuối **tuần 24**. Trong hội thảo rủi ro, nhóm dự án ghi:

| Mã | Sự kiện | Xác suất | Chi phí nếu xảy ra | Độ trễ tiềm năng trên chuỗi việc liên quan |
|---|---|---:|---:|---:|
| R1 | Thay đổi nghiệp vụ/tích hợp sau fit-gap | 35% | 400 triệu đồng | 2 tuần |
| R2 | Dữ liệu chưa đạt, phải làm sạch và chạy lại | 50% | 250 triệu đồng | 3 tuần |
| R3 | UAT kéo dài và phải kiểm thử hồi quy | 40% | 300 triệu đồng | 2 tuần |

*Tất cả dữ kiện và xác suất trong ví dụ là giả định phục vụ học tập, không phải chuẩn dự toán áp dụng chung. Độ trễ là hậu quả giả định nếu sự kiện xảy ra, chưa phải mức trễ chắc chắn của cả dự án.*

### 7.2. Tính EMV và xác định nguồn

| Rủi ro | Phép tính | EMV |
|---|---|---:|
| R1 | 35% × 400 | 140 triệu đồng |
| R2 | 50% × 250 | 125 triệu đồng |
| R3 | 40% × 300 | 120 triệu đồng |
| **Tổng EMV** | **140 + 125 + 120** | **385 triệu đồng** |

EMV bằng **385 triệu đồng**, khoảng **4,81%** chi phí công việc dự kiến 8.000 triệu. Nếu cả ba sự kiện xảy ra, tác động chi phí đơn lẻ cộng lại là **950 triệu đồng** theo giả định; dự án không thể lấy EMV làm mức trần. Ngược lại, không bắt buộc phải dự phòng 950 triệu nếu có phòng ngừa, kịch bản phụ thuộc và năng lực ứng phó phù hợp.

Giả sử sau đánh giá kịch bản, cấp có thẩm quyền **chọn dự phòng rủi ro 600 triệu đồng** và **dự trữ quản lý 200 triệu đồng**. Mức 600 triệu là **quyết định giả định**, không phải phân vị thống kê được tính từ bảng trên.

| Khoản tiền | Giá trị |
|---|---:|
| Chi phí phạm vi đã biết | 8.000 triệu đồng |
| Contingency reserve được duyệt | 600 triệu đồng |
| **Cost baseline** | **8.600 triệu đồng** |
| Management reserve, ngoài baseline | 200 triệu đồng |
| **Tổng kinh phí dự kiến** | **8.800 triệu đồng** |

Về lịch, dự án đặt **mục tiêu điều hành go-live cuối tuần 24** và, giả định được phê duyệt, giữ **3 tuần dự phòng** để bảo vệ **mốc cam kết cuối tuần 27**. Không cộng cơ học 2 + 3 + 2 tuần thành lịch chắc chắn: các rủi ro có thể không xảy ra, phát sinh chồng lấn hoặc nối tiếp trên đường găng. Khi R2 và R3 xảy ra nối tiếp toàn bộ, độ trễ có thể là **5 tuần**, vượt buffer 3 tuần. Vì thế phải lập và cập nhật mạng công việc phụ thuộc.

### 7.3. Tình huống tiêu thụ dự phòng

Tại một kỳ báo cáo, PM có ba thông tin giả định:

| Hạng mục | Trạng thái | Chi phí tăng thêm |
|---|---|---:|
| CR nghiệp vụ R1 | Đã phê duyệt và chi | 300 triệu đồng |
| Dữ liệu R2 cần chạy lại | Đã phê duyệt và chi | 200 triệu đồng |
| Thêm vòng UAT R3 | **Mới dự báo**, chưa được duyệt | 250 triệu đồng |

**Bước 1.** Contingency 600 triệu đã dùng \(300+200=500\) triệu; còn **100 triệu chưa cam kết**.

**Bước 2.** Nếu đề xuất UAT 250 triệu được phê duyệt, nhu cầu phát sinh lũy kế sẽ là \(300+200+250=750\) triệu; **vượt contingency 150 triệu**.

**Bước 3.** PM phải trình cấp có thẩm quyền phương án cấp thêm 150 triệu từ management reserve, tìm cách giảm nhu cầu hoặc xem lại phạm vi/lịch có kiểm soát. **Không được tự động lấy 150 triệu từ dự trữ quản lý**. Nếu phương án cấp thêm được duyệt, tổng dự báo chi trở thành \(8.000+750=\mathbf{8.750}\) triệu đồng; so với tổng nguồn 8.800 triệu còn 50 triệu. Nếu chưa được duyệt, 8.750 triệu chỉ là **dự báo nhu cầu**, chưa phải ngân sách chi được phép.

**Bước 4.** Xét tiến độ độc lập: giả sử xử lý R2 đã làm trễ đường găng **2 tuần**, R3 tiếp tục gây thêm **2 tuần nối tiếp**, còn R1 không ảnh hưởng đường găng. Tổng trễ ròng là **4 tuần**, vượt buffer 3 tuần **1 tuần**. Mốc cam kết cuối tuần 27 có nguy cơ chuyển thành **cuối tuần 28**, ngay cả nếu kinh phí bổ sung được phê duyệt.

**Nhận xét:** Cùng một sự kiện, dự án có thể còn đủ tổng nguồn tài trợ nhưng **không đủ lịch**, hoặc có lịch nhưng **không có key user để kiểm thử**. Phải giải quyết riêng từng nút thắt; không lấy khoản tiền còn dư làm bằng chứng dự án sẵn sàng go-live.

## 8. Quy trình phê duyệt và giám sát việc dùng dự phòng

### 8.1. Từ tín hiệu đến quyết định

Một luồng xử lý thực tế nên gồm:

1. **Ghi nhận:** mã risk/issue/CR, nguyên nhân, bằng chứng, mức ưu tiên, người sở hữu và mốc bị tác động.
2. **Đánh giá tác động:** chi phí tăng thêm, công việc trên đường găng, năng lực nhân sự, chất lượng dữ liệu, tích hợp, phân quyền, kiểm thử, hợp đồng và phương án khác.
3. **Xác định nguồn và thẩm quyền:** khoản nào trong contingency đã duyệt, khoản nào cần đổi baseline hoặc xin management reserve; ai có quyền duyệt theo điều lệ/hợp đồng.
4. **Quyết định:** chấp thuận, từ chối, hoãn sang giai đoạn sau hoặc yêu cầu phương án thay thế. Ghi điều kiện và người chấp nhận rủi ro còn lại.
5. **Thực hiện và kiểm chứng:** sửa thiết kế/cấu hình/dữ liệu, retest, đối soát, cập nhật tài liệu và biên bản nghiệm thu đúng chủ sở hữu.
6. **Cập nhật dự báo:** ghi thực chi, cam kết, forecast, buffer tiến độ còn lại và tác động tới các mốc; công bố thông tin cho các bên liên quan.

| Trường hồ sơ đề nghị dùng dự phòng | Nội dung tối thiểu |
|---|---|
| Mã truy vết | Risk ID, issue/CR, gói WBS và hợp đồng/SOW liên quan |
| Bằng chứng | Sự kiện đã xảy ra, dữ liệu/log/biên bản, giả định và phương án đã thử |
| Tác động | Phát sinh chi phí, đổi ngày, kỹ năng cần huy động, ảnh hưởng kiểm soát |
| Lựa chọn | Thực hiện ngay, giảm phạm vi có duyệt, hoãn, hoặc khắc phục khác |
| Phê duyệt | Người sở hữu nghiệp vụ/kỹ thuật/dữ liệu, người có quyền giải ngân/đổi baseline |
| Theo dõi | Tiền đã chi, đã cam kết, forecast chưa duyệt, hạn, kết quả và rủi ro còn lại |

### 8.2. Phân công trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| **PM/PMO** | Duy trì risk register, lịch và ngân sách cơ sở, tổng hợp tác động, trình quyết định, cập nhật EAC và buffer. |
| **Process owner** | Xác nhận giá trị và mức ưu tiên thay đổi nghiệp vụ; đánh giá nghiệm thu và rủi ro vận hành. |
| **Data owner** | Duyệt quy tắc làm sạch, mapping và báo cáo đối soát; nêu tác động khi dữ liệu chưa đạt. |
| **Key user/UAT lead** | Dự toán ca thử, năng lực thực hiện, ghi nhận lỗi, retest và yêu cầu hỗ trợ nghiệp vụ. |
| **IT** | Dự toán tích hợp, quyền, hệ thống, SIT, migration, cutover, phục hồi và hỗ trợ vận hành. |
| **Đối tác ERP** | Cung cấp phương án, ước lượng công sức và đơn giá, lịch thực hiện, bằng chứng bàn giao theo hợp đồng. |
| **Finance/Procurement** | Kiểm soát nguồn tiền, cam kết mua sắm/hợp đồng, thanh toán, dự báo dòng tiền và tránh tính trùng. |
| **Sponsor/ban chỉ đạo** | Phê duyệt các trường hợp vượt thẩm quyền được ủy quyền, chấp nhận thay đổi mốc/chi phí hoặc rủi ro doanh nghiệp. |

Người được quyền phê duyệt từng loại thay đổi phải được **chỉ định cụ thể** trong điều lệ dự án, quy chế tài chính và hợp đồng. Đối tác đề nghị thêm công sức không đồng nghĩa doanh nghiệp đã chấp thuận thanh toán; key user xác nhận ca UAT pass cũng không tự có quyền duyệt sử dụng management reserve.

### 8.3. Cảnh báo và phản ứng sớm

- **CR tăng sau mốc đóng băng thiết kế:** tạm dừng triển khai phần liên quan để phân tích ảnh hưởng, xem lựa chọn dùng chuẩn hoặc hoãn sau go-live.
- **Dữ liệu chậm mốc sẵn sàng:** điều phối data owner và người làm sạch nguồn; ưu tiên miền dữ liệu trên đường găng, bố trí thêm mock migration và đối soát.
- **Tốc độ đóng lỗi UAT không theo kế hoạch:** phân nhóm blocker/critical, tăng khả năng sửa và retest, đảm bảo giờ tham gia của bộ phận nghiệp vụ.
- **Dự báo vượt contingency hoặc buffer:** PM trình kịch bản cùng chi phí, mốc, chất lượng, nguồn lực và tác động kinh doanh lên cấp có thẩm quyền trước khi đổi cam kết.

Báo cáo định kỳ cần thể hiện **ngân sách gốc – dự phòng duyệt – đã chi – đã cam kết – dự báo chưa duyệt – dự phòng khả dụng – EAC – buffer thời gian còn – điểm nghẽn nhân lực – quyết định đang chờ**. Không được báo “còn 100 triệu dự phòng” mà bỏ qua một yêu cầu phát sinh 250 triệu đang cần quyết định.

## 9. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Thực hành thay thế |
|---|---|---|
| Áp một tỷ lệ % dự phòng cho mọi dự án | Không phản ánh dữ liệu, tích hợp, tùy biến và nguồn lực thực tế | Lập danh mục rủi ro, kịch bản và ước lượng tác động riêng |
| Cộng mọi độ trễ như thể đều nối tiếp | Sai mốc tổng thể và mức buffer cần có | Xem công việc trên đường găng, phụ thuộc, khả năng song song |
| Dùng contingency để nhận mọi yêu cầu mới | Mất kiểm soát phạm vi và ngân sách | Thực hiện quy trình CR và quyết định nguồn kinh phí |
| Chỉ dự phòng tiền, không cam kết giờ key user | Có tiền nhưng không thể nghiệm thu UAT | Lập lịch phân bổ và người thay thế cho mỗi bộ phận |
| Để dữ liệu đến sát cutover mới đối soát | Chậm phát hiện lỗi và thiếu vòng chạy lại | Tổ chức mock migration, readiness gate và xác nhận từng miền |
| Gộp thực chi với khoản mới dự báo | Hiểu sai số dư và thẩm quyền sử dụng | Tách đã chi, đã cam kết và chưa duyệt |
| Rút bớt kiểm thử để giữ ngày go-live | Rủi ro giao dịch, công nợ, tồn kho, phân quyền | Bảo vệ tiêu chí nghiệm thu, chuyển cấp quyết định đổi lịch khi cần |

## 10. Bài tập vận dụng

### Bài tập 1 — Tính và diễn giải EMV

Một hạng mục có chi phí công việc là **2.500 triệu đồng**. Có ba rủi ro: CR mới xác suất **20%**, tác động **300 triệu**; làm sạch lại master data xác suất **40%**, tác động **150 triệu**; thêm vòng kiểm thử xác suất **30%**, tác động **200 triệu**.

**Yêu cầu:** Tính EMV tổng. Nếu dự phòng rủi ro được duyệt là **250 triệu đồng**, có thể khẳng định luôn đủ không?

**Tự đối chiếu:** EMV = \(0{,}2\times300 + 0{,}4\times150 + 0{,}3\times200 = 60+60+60 = \mathbf{180}\) triệu đồng. Dự phòng 250 triệu cao hơn EMV 70 triệu nhưng **không bảo đảm đủ** nếu nhiều sự kiện đồng thời hoặc tác động nặng hơn ước tính. Cần phân tích phụ thuộc và cách ứng phó khi vượt mức.

### Bài tập 2 — Có ngân sách nhưng thiếu người

UAT cần thêm **2 tuần**; dự phòng tiền còn **120 triệu đồng**, đối tác có thể cung cấp tư vấn, nhưng ba key user kế toán phải đóng sổ và không thể chạy test trong khoảng đó.

**Yêu cầu:** Có nên chi toàn bộ 120 triệu rồi tuyên bố giữ được lịch? Ai cần tham gia quyết định?

**Tự đối chiếu:** Chưa đủ cơ sở. Tư vấn không thay quyền xác nhận nghiệp vụ. PM, trưởng bộ phận và process owner xem việc giải phóng giờ, bổ sung người thay thế đủ năng lực hoặc điều chỉnh lịch; IT/đối tác nêu phương án hỗ trợ, UAT lead nêu phạm vi chưa kiểm thử. Cấp có thẩm quyền phê duyệt thay đổi chi phí/mốc; không bỏ ca thử trọng yếu để giữ lịch.

### Bài tập 3 — Vượt buffer đường găng

Mục tiêu điều hành go-live **cuối tuần 20**, buffer tiến độ **2 tuần** và mốc cam kết **cuối tuần 22**. Làm sạch dữ liệu trễ **1 tuần**, sau đó UAT trễ thêm **2 tuần nối tiếp trên đường găng**; giả định không thể thực hiện song song hay thu hồi thời gian.

**Yêu cầu:** Mốc dự báo là tuần nào và vượt cam kết bao lâu? PM cần làm gì trước khi thay mốc?

**Tự đối chiếu:** Độ trễ ròng = **1 + 2 = 3 tuần**. Dự báo go-live **cuối tuần 23**, vượt mốc cam kết 1 tuần. PM kiểm tra lại lịch, đề xuất cách khắc phục khả thi và tác động chi phí/nguồn lực/rủi ro, tham vấn process owner, data owner, IT và đối tác rồi trình cấp có quyền duyệt thay đổi mốc. Không tự sửa baseline hoặc bỏ qua UAT.

## Ghi nhớ

Dự phòng ERP là cơ chế quản trị rủi ro gồm **tiền, thời gian và năng lực con người**. Cần xác định những gì có thể thay đổi, ước lượng tác động ròng, đặt tín hiệu cảnh báo, bố trí người chịu trách nhiệm và kiểm soát quyết định giải ngân. Dự phòng có ích khi dự án biết rõ **khi nào cần dùng, ai có quyền duyệt, số dư thực còn bao nhiêu và khi nào phải chuyển cấp**, đồng thời vẫn bảo vệ việc đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và sẵn sàng vận hành.
