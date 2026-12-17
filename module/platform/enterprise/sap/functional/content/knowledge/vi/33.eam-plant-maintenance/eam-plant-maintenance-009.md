# So sánh thời gian dừng thiết bị với thời gian nhân viên thực hiện công việc

## 1. Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, phân tích bảo trì không dừng ở việc lệnh đã hoàn tất hay chưa. Người làm chức năng phải đối chiếu trạng thái thiết bị, xác nhận công, chứng từ vật tư và chi phí để trả lời đúng hai câu hỏi khác nhau:

- **Thiết bị mất khả năng phục vụ trong bao lâu?** Đây là câu hỏi về dừng thiết bị và tác động đến sản xuất.
- **Nhân viên đã dành bao nhiêu công sức cho công việc?** Đây là câu hỏi về sử dụng lao động và chi phí bảo trì.

Sau bài này, người học có thể phân biệt giờ dừng, khoảng thực hiện công việc và giờ-người; xác định dữ liệu cần lấy từ thông báo và lệnh bảo trì; kiểm tra sai lệch giữa PM, lịch sản xuất và CO. Bài tập dùng nhánh bảo trì của tình huống NM-06, không cộng chi phí bảo trì vào lệnh sản xuất đã chốt giá thành.

## 2. Ba đại lượng không được dùng thay nhau

| Đại lượng | Ý nghĩa | Đơn vị nên ghi rõ | Ví dụ độc lập |
|---|---|---|---|
| Thời gian dừng thiết bị | Khoảng thiết bị không sẵn sàng theo phạm vi đã định nghĩa | Giờ thiết bị hoặc phút dừng | Thiết bị dừng 12:00–13:00: 1 giờ |
| Khoảng thời gian thực hiện công việc | Thời gian trôi qua từ đầu đến cuối một công việc; có thể gồm khoảng chờ | Giờ hoặc phút theo đồng hồ | Công việc từ 11:30 đến 13:00: khoảng bao 1,5 giờ |
| Khối lượng công lao động | Tổng thời gian làm việc được ghi nhận của từng người cho công việc | Giờ-người; trường hệ thống có thể chỉ hiển thị H | Hai người cùng làm 1 giờ: 2 giờ-người |

**Giờ-người là cách diễn giải nghiệp vụ, không phải yêu cầu tự tạo đơn vị mới trong SAP.** Nếu hệ thống dùng H cho công, báo cáo cần đặt tên cột rõ để người đọc không nhầm với giờ dừng thiết bị.

Ví dụ trên là minh họa riêng, chưa phải nhật ký thực tế của NM-06. Một nhân viên có thể chuẩn bị dụng cụ khi máy vẫn chạy. Ngược lại, thiết bị có thể chờ phụ tùng mà không có người làm việc liên tục. Vì vậy:

- Công lao động có thể lớn hơn thời gian dừng khi có chuẩn bị ngoài lúc dừng hoặc nhiều người cùng làm.
- Công lao động có thể nhỏ hơn thời gian dừng khi có thời gian chờ.
- Hai giá trị bằng nhau cũng không chứng minh dữ liệu đúng; vẫn phải kiểm tra thiết bị, lệnh và các mốc thời gian.

### 2.1. Công thức cơ bản

```text
Công lao động = tổng công hợp lệ của từng người/từng xác nhận
Chi phí công mẫu = tổng (công hợp lệ × đơn giá hoạt động tương ứng)

Thời gian dừng một khoảng = mốc sẵn sàng trở lại − mốc bắt đầu dừng
Thời gian dừng trong kỳ = độ dài hợp các khoảng dừng thuộc kỳ đó
```

Công thức dừng ở đây là quy tắc đối chiếu thời gian của bài học. Khi đối chiếu báo cáo SAP, phải kiểm tra định nghĩa chỉ tiêu, đơn vị và cách hệ thống tính khoảng dừng. Không mặc định mọi báo cáo đều loại giờ ngoài ca hay tự hợp nhất các thông báo trùng thời gian.

### 2.2. Khi nào được dùng công = thời lượng × số người?

Chỉ dùng quan hệ giản lược này khi số người không đổi, cùng làm trọn khoảng thời gian và không có phần nghỉ hoặc chờ bị tính nhầm. Trong lập kế hoạch operation, SAP phân biệt Work, Duration và Capacities; Calculation Key điều khiển quan hệ giữa các trường. Vì vậy cần đọc cấu hình đã áp dụng, không suy ngược mọi số giờ công từ cặp giờ bắt đầu/kết thúc. [SAP Learning: Creating Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/creating-orders_ed9d6206-5dcd-440a-a0d5-9252217d16d9)

## 3. Dữ liệu SAP cần đối chiếu

### 3.1. Thông báo và tình trạng thiết bị

Với dữ liệu breakdown trong thông báo, tài liệu SAP mô tả việc ghi mốc bắt đầu, kết thúc và dấu Breakdown để thể hiện mất chức năng. Hệ thống có thể tính thời lượng theo các mốc và đổi đơn vị; sửa mốc có thể làm thời lượng được tính lại. Phải kiểm tra thiết lập của hệ thống thử trước khi kết luận một trường thời lượng là số nhập tay hay số được tính. [SAP Help: Entering Breakdown Data and Duration](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/df84c1536ca9b54ce10000000a174cb4.html)

Không đánh dấu mọi công việc bảo trì dự phòng thành một sự cố hỏng máy. Với khoảng dừng có kế hoạch, cần dùng cách ghi nhận và phân loại đã được doanh nghiệp duyệt. Nếu báo cáo dùng dữ liệu thông báo để tổng hợp dừng, phải giải thích rõ loại dừng nào được đưa vào chỉ tiêu.

### 3.2. Lệnh, operation và xác nhận công

SAP phân biệt time confirmation cho thời gian công việc của operation và technical confirmation cho thông tin kỹ thuật. Khi ghi nhận công có phân bổ hoạt động nội bộ, chi phí được ghi vào lệnh và ghi có cho trung tâm chi phí của work center thực hiện. Xác nhận sai có thể được đảo. Các giao dịch SAP GUI được SAP liệt kê gồm IW41 để xác nhận riêng và IW47 để xem danh sách; khả dụng thực tế tùy phiên bản và quyền. [SAP Learning: Confirming Notifications and Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/confirming-notifications-and-orders_a770ddba-efe8-4cec-8153-085703160e68)

Đừng lấy ngày tạo lệnh, ngày đóng thông báo hoặc ngày hoàn tất kỹ thuật làm mốc máy chạy lại nếu không có bằng chứng vận hành. Tương tự, tổng khoảng bao từ xác nhận sớm nhất đến xác nhận muộn nhất không nhất thiết bằng tổng công lao động.

### 3.3. Bảng ánh xạ phục vụ kiểm thử

Bảng sau là thiết kế đối chiếu nghiệp vụ, không phải danh sách tên trường kỹ thuật cố định cho mọi hệ thống:

| Nhóm dữ liệu | Bằng chứng cần giữ | Mục đích |
|---|---|---|
| Đối tượng kỹ thuật | Equipment, functional location, liên kết thông báo–lệnh | Không cộng thời gian của thiết bị khác vào cùng sự kiện |
| Khoảng dừng | Mốc kế hoạch, mốc thực tế, lý do, phân loại, xác nhận sẵn sàng | Tách mất công suất thực tế khỏi cửa sổ dự kiến |
| Công lao động | Operation, người/nhóm thực hiện, công, đơn vị, ngày thực hiện, tham chiếu xác nhận | Tính công hợp lệ và truy sai lệch |
| Nhật ký nhập liệu | Thời điểm ghi hệ thống, trạng thái đảo, khóa tham chiếu nguồn | Nhận diện nhập bù, bản lặp và điều chỉnh |
| CO và vật tư | Chi phí công, xuất/trả phụ tùng, dịch vụ, đối tượng nhận quyết toán | Kiểm chứng công thành tiền và chi phí toàn lệnh |

Trước khi dùng màn hình hoặc báo cáo, ghi lại phiên bản SAP, ứng dụng được hỗ trợ, múi giờ, đơn vị và bộ lọc. Không áp đặt giao dịch SAP GUI lên hệ thống chỉ cung cấp ứng dụng Fiori tương ứng.

## 4. Quy tắc tính thời gian đáng tin cậy

### 4.1. Tách kế hoạch khỏi thực tế

Một cửa sổ bảo trì 12:00–13:00 chứng minh đã dành một giờ trong lịch. Nó **chưa chứng minh** máy thực tế dừng đúng một giờ. Báo cáo nên có cột riêng:

- Dừng kế hoạch.
- Dừng thực tế đã có bằng chứng.
- Chênh lệch thực tế trừ kế hoạch, chỉ tính khi đủ hai số.
- Trạng thái thiếu dữ liệu nếu chưa có mốc thực tế.

Không dùng 0 để thay cho “chưa biết”. Số 0 khẳng định không có thời gian dừng, khác hoàn toàn với chưa nhận nhật ký.

### 4.2. Không cộng lặp khoảng chồng nhau

Ví dụ độc lập: cùng một thiết bị có hai ghi nhận dừng 12:00–12:40 và 12:20–13:00. Cộng thẳng sẽ ra 80 phút, nhưng hợp hai khoảng chỉ dài 60 phút. Trước hết xác định chúng là hai phần của cùng sự kiện, hai nguyên nhân đồng thời hay một bản trùng cần xử lý.

Tại cấp phân tích thiết bị, tính độ dài hợp khoảng để tránh đếm lặp. Khi phân tích theo nguyên nhân, có thể cần quy tắc phân bổ riêng; không tự nhân đôi thời gian mất công suất vì có hai nguyên nhân. Nếu tổng hợp nhiều máy, phải gọi đúng là giờ-thiết bị, không biến tổng đó thành thời gian dừng của cả dây chuyền.

### 4.3. Công được cộng theo người, không hợp khoảng theo máy

Hai kỹ thuật viên cùng làm 12:00–13:00 tạo ra 2 giờ-người nếu cả hai đều có công hợp lệ. Không hợp hai khoảng đó thành 1 giờ công. Ngược lại, hai xác nhận của cùng người chồng thời gian cần được giải thích; đừng tự coi đó là hai nguồn lực độc lập.

Nếu một nhóm đã xác nhận tổng công, không cộng lại xác nhận chi tiết từng thành viên cho cùng phần công. Quy tắc chọn nguồn chuẩn phải được ghi trước khi tổng hợp.

### 4.4. Tách thời điểm sự kiện và thời điểm nhập

Giờ đo bộ đếm, giờ ghi chứng từ vào hệ thống, thời điểm chạy kiểm tra điều kiện và giờ thiết bị dừng là bốn mốc khác nhau. Nhập muộn không được biến thành kéo dài downtime. Với ca qua ngày hoặc các đơn vị ở múi giờ khác nhau, chuẩn hóa ngày–giờ trước khi trừ; bài NM-06 dùng giờ Việt Nam.

## 5. Đề thực hành: EQ-01 và PM-22 tại NM01

### 5.1. Dữ kiện được cung cấp

Tháng 06/2026, thiết bị **EQ-01** tại **FL-01** có ngưỡng bảo dưỡng 2.000 giờ. Số đo trước là 1.995. Số đo 2.001 được thực hiện lúc **16:00 ngày 21/06**, nhưng đến **08:00 ngày 22/06** mới được nhập bù.

- Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995.
- Lượt kiểm tra lúc 08:15 ngày 22/06 thấy đã đến hạn.
- Công việc được bố trí vào khoảng dừng đã duyệt **12:00–13:00 ngày 22/06**.
- Từ thông báo **BT-22**, lệnh **PM-22** đặt trước và xuất 2 phụ tùng, giá 150.000 đồng/chiếc, sau đó trả 1.
- Công nội bộ được ghi nhận là **1,5 giờ × 200.000 đồng/giờ**, trong đó **30 phút chuẩn bị nằm ngoài giờ dừng máy**.
- Dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ. Nếu đã ghi chi phí khi nghiệm thu thì hóa đơn khớp không làm tăng chi phí lần nữa.
- Đối tượng nhận quyết toán là **CC-01**. Bỏ qua thuế. Không chuyển chi phí này vào MO-06 đã chốt giá thành.

Dữ kiện không cho mốc thực tế máy dừng/chạy lại, số kỹ thuật viên hoặc giờ bắt đầu phần chuẩn bị. Không tự bổ sung các giá trị đó như thể là nhật ký gốc.

### 5.2. Yêu cầu người học

1. Lập bảng riêng cho giờ đo, giờ nhập, giờ kiểm tra điều kiện, cửa sổ dừng kế hoạch và công lao động.
2. Tính dừng kế hoạch, công chuẩn bị, công còn lại và chi phí công. Giải thích đại lượng nào chưa tính được chắc chắn.
3. Đề xuất cách tách công chuẩn bị và công thực hiện chính ở operation hoặc chi tiết xác nhận để kiểm tra được 1,5 giờ công, nhưng không ghi công hai lần.
4. Nêu bằng chứng cần có để xác nhận downtime thực tế, kể cả trường hợp máy được bàn giao sớm hoặc muộn hơn kế hoạch.
5. Đối chiếu vật tư ròng, công, dịch vụ và tổng chi phí quyết toán về CC-01.
6. Kiểm tra một báo cáo đang ghi “thiết bị dừng 1,5 giờ vì tổng công là 1,5 giờ”. Chỉ ra lỗi và cách sửa mà không sửa mất dữ liệu công đúng.

Chỉ thực hiện trên dữ liệu giả lập hoặc môi trường thử được phép. Bài học không yêu cầu ghi nhận lên SAP đang vận hành.

## 6. Tự đối chiếu kết quả

### 6.1. Bảng thời gian đúng

| Nội dung | Kết quả từ đề | Điều không được suy ra |
|---|---|---|
| Giờ đo 2.001 | 16:00 ngày 21/06 | Không phải giờ máy bắt đầu dừng |
| Giờ nhập số đo | 08:00 ngày 22/06 | Không phải một khoảng downtime kéo dài qua đêm |
| Kiểm tra cuối 21/06 | Chỉ thấy 1.995 | Không kết luận dữ liệu 2.001 đã có trong hệ thống lúc đó |
| Kiểm tra 08:15 ngày 22/06 | Thấy đã đến hạn | Không mặc định đó là giờ bắt đầu bảo trì |
| Dừng kế hoạch | 12:00–13:00 ngày 22/06 = 1 giờ | Chưa đủ chứng minh dừng thực tế đúng 1 giờ |
| Công nội bộ | 1,5 giờ công | Không đổi thành 1,5 giờ dừng |
| Phần chuẩn bị ngoài giờ dừng | 30 phút = 0,5 giờ công | Không tự đặt giờ bắt đầu là 11:30 |
| Phần công còn lại | 1,5 − 0,5 = 1,0 giờ công | Không tự khẳng định số người hay thời lượng theo đồng hồ |
| Dừng thực tế và chênh lệch với kế hoạch | Chưa đủ mốc thực tế để tính | Không điền 0 hoặc sao chép từ tổng công |

Việc lượt kiểm tra cuối ngày 21/06 chưa thấy số đo mới được giải thích bởi nhập bù. Không được “sửa” nhật ký kiểm tra quá khứ thành đã thấy 2.001. Báo cáo cần giữ được cả thời gian đo và thời gian hệ thống nhận dữ liệu.

### 6.2. Tách công để giải thích chênh lệch

Một phương án thiết kế kiểm thử là tách hai nhóm công trong cùng PM-22:

| Nhóm công | Công cần đối chiếu | Chi phí mẫu | Ảnh hưởng đến số giờ dừng |
|---|---:|---:|---|
| Chuẩn bị ngoài giờ dừng | 0,5 giờ | 100.000 đồng | Không cộng vào giờ thiết bị dừng chỉ vì có công |
| Phần công còn lại | 1,0 giờ | 200.000 đồng | Phải đối chiếu với nhật ký thiết bị, không quy đổi tự động |
| Tổng | 1,5 giờ | 300.000 đồng | Không dùng tổng này thay downtime |

Đây là cách phân tích 1,5 giờ đã cho, không phải yêu cầu ghi thêm 1,5 giờ vào một tổng đã có. Khi tách operation hoặc xác nhận trong bản sao thử, phải loại tác động trùng của bản tổng cũ bằng quy trình điều chỉnh được hỗ trợ và lưu tham chiếu.

**Biến thể kiểm thử có giả định bổ sung:** nếu có nhật ký vận hành xác nhận thực tế dừng đúng 12:00–13:00, downtime thực tế là 1 giờ, chênh lệch với cửa sổ kế hoạch bằng 0. Công vẫn là 1,5 giờ và chi phí công vẫn là 300.000 đồng. Chênh 0,5 giờ giữa công và dừng được giải thích bằng phần chuẩn bị; không có lý do giảm công xuống 1 giờ chỉ để hai cột bằng nhau. Kết luận này chỉ áp dụng khi bổ sung được bằng chứng thực tế nêu trên.

### 6.3. Đối chiếu tiền và chứng từ liên quan

| Khoản mục | Cách tính | Chi phí ròng |
|---|---|---:|
| Phụ tùng | 2 × 150.000 − 1 × 150.000 | 150.000 đồng |
| Công nội bộ | 1,5 × 200.000 | 300.000 đồng |
| Dịch vụ | Một khoản được ghi nhận hợp lệ | 250.000 đồng |
| Tổng quyết toán về CC-01 | 150.000 + 300.000 + 250.000 | **700.000 đồng** |

Nếu báo cáo lấy 1 giờ dừng nhân 200.000, chi phí công chỉ còn 200.000 đồng và thiếu 100.000 đồng chuẩn bị. Ngược lại, ghi công 1,5 giờ rồi ghi thêm 0,5 giờ chuẩn bị sẽ làm chi phí công thành 400.000 đồng và tổng lệnh thành 800.000 đồng. Cả hai đều sai với đề.

Theo giả định mẫu, hóa đơn dịch vụ khớp với phần đã ghi khi nghiệm thu không tạo thêm 250.000 đồng chi phí. Dòng chi phí dịch vụ phải được đối chiếu theo tham chiếu và cơ chế hạch toán đã cấu hình, không cộng tổng mù giữa hai danh sách chứng từ. Quyết toán là chuyển chi phí đến đối tượng nhận, không phải phát sinh thêm một lần chi phí bảo trì cho cùng nghiệp vụ.

## 7. Quy trình kiểm chứng chức năng trong môi trường thử

### Bước 1: Chốt định nghĩa chỉ tiêu

Ghi rõ đang đo dừng kế hoạch hay thực tế, dừng theo thời gian liên tục hay chỉ trong giờ sản xuất, cấp thiết bị hay dây chuyền, và có đưa bảo trì có kế hoạch vào chỉ tiêu hay không. Đừng gọi tỷ lệ công/downtime là năng suất nếu chưa xác định đầu ra và nguồn lực.

### Bước 2: Kiểm tra liên kết và dữ liệu nền

Đối chiếu BT-22 → PM-22 → EQ-01 → FL-01. Kiểm tra work center thực hiện, đơn vị công, loại hoạt động, đơn giá áp dụng cho kỳ và quy tắc quyết toán về CC-01. Giữ riêng trung tâm chi phí cung cấp hoạt động và đối tượng nhận quyết toán; chúng là hai vai trò khác nhau, không tự giả định cùng mã.

### Bước 3: Đối chiếu ba dòng thời gian

```text
Dòng thiết bị: kế hoạch dừng → thực tế dừng → thực tế sẵn sàng
Dòng nhân lực: chuẩn bị → công chính → công sau bảo trì, nếu có
Dòng hệ thống: ghi nhận/nhập bù → điều chỉnh/đảo → thời điểm báo cáo
```

Mỗi dòng phải có nguồn và đơn vị. Mốc chưa có bằng chứng được để trạng thái thiếu dữ liệu. Chuẩn bị có thể kết thúc trước lúc dừng; công sau bảo trì có thể diễn ra sau khi máy đã chạy. Không kéo dài khoảng dừng chỉ để bao hết các xác nhận.

### Bước 4: Lọc xác nhận hợp lệ

Giữ khóa xác nhận và tham chiếu nguồn; loại khỏi tổng phần đã đảo và tránh nhập lại cùng công khi đồng bộ lặp. Nếu đã ghi nhận nhầm lệnh hoặc nhầm số giờ, dùng quy trình đảo/điều chỉnh được hệ thống thử hỗ trợ, rồi đối chiếu ảnh hưởng CO. Không chỉ sửa con số trong báo cáo để che sai chứng từ gốc.

### Bước 5: Đối chiếu với lịch sản xuất

Cửa sổ 12:00–13:00 đã được dành cho bảo trì. Phần chuẩn bị ngoài cửa sổ này có thể chiếm nhân lực nhưng không tự động chiếm thêm công suất máy. Nếu thực tế dừng kéo dài, phải đưa khoảng kéo dài có bằng chứng vào đánh giá lịch và hạn giao; không dùng ngày nhận hóa đơn dịch vụ để suy ra ngày máy sẵn sàng.

### Bước 6: Chốt bằng chứng và khoản còn thiếu

Lưu bảng so sánh, tham chiếu thông báo/lệnh, xác nhận công, nhật ký sẵn sàng, chứng từ xuất–trả, dịch vụ và kết quả CO. Phân biệt “đối chiếu công và chi phí đã đạt” với “downtime thực tế chưa xác minh”. Một phần báo cáo đã khớp không cho phép kết luận toàn bộ dữ liệu đã hoàn chỉnh.

## 8. Các ca kiểm thử nên có

Các biến thể dưới đây chạy riêng trên bản sao, không cộng dồn vào chi phí PM-22 của đề gốc.

| Ca | Đầu vào/hiện tượng | Kết quả mong đợi |
|---|---|---|
| Tách kế hoạch–thực tế | Chỉ có cửa sổ 12:00–13:00, chưa có nhật ký thực tế | Hiện 1 giờ kế hoạch; thực tế và chênh lệch ở trạng thái chưa đủ dữ liệu |
| Chuẩn bị ngoài dừng | Có bằng chứng thực tế dừng 1 giờ; tổng công 1,5 giờ gồm 0,5 giờ chuẩn bị | Downtime 1 giờ, công 1,5 giờ, công thành tiền 300.000 đồng |
| Hai người cùng làm | Ví dụ riêng: hai người, mỗi người làm 1 giờ trong một khoảng dừng 1 giờ | 2 giờ-người, không phải 2 giờ dừng |
| Máy chờ phụ tùng | Ví dụ riêng: dừng 2 giờ, chỉ có 0,5 giờ công hợp lệ | Giữ đúng hai đại lượng; phần chờ có lý do, không tự thêm 1,5 giờ công |
| Thông báo chồng khoảng | Hai khoảng 12:00–12:40 và 12:20–13:00 trên cùng thiết bị | Đối chiếu hợp khoảng là 60 phút, không cộng thành 80 phút mất công suất |
| Nhập bù số đo | Đo 16:00 ngày 21/06, nhập 08:00 ngày 22/06 | Giữ hai mốc; không tạo downtime qua đêm và không sửa kết quả kiểm tra cũ |
| Nhận lại cùng bản xác nhận | Cùng tham chiếu nguồn được gửi lần nữa | Không tăng công hoặc chi phí; đối chiếu trên cơ chế chống trùng đã thiết kế |
| Điều chỉnh xác nhận sai | Xác nhận sai đã đảo và có bản đúng thay thế | Tổng công và CO chỉ phản ánh tác động ròng hợp lệ, còn truy được lịch sử |
| Dịch vụ ghi nhận một lần | Đã ghi chi phí 250.000 khi nghiệm thu, hóa đơn khớp | Không nhân đôi khoản dịch vụ; tổng mẫu vẫn 700.000 đồng |

## 9. Lỗi thường gặp và cách giải thích

**“Lệnh mở từ sáng đến chiều nên máy dừng cả ngày.”** Ngày giờ quản trị lệnh bao gồm lập kế hoạch, chờ xử lý và hoàn tất hồ sơ. Hỏi nhật ký dừng/chạy lại của thiết bị, không lấy độ tuổi lệnh thay cho downtime.

**“Máy chỉ dừng một giờ, không thể xác nhận 1,5 giờ công.”** Kiểm tra chuẩn bị ngoài dừng, số người và phần công sau bàn giao. Với PM-22, đề đã cho 0,5 giờ chuẩn bị ngoài giờ dừng.

**“Công lớn hơn downtime là năng suất thấp.”** Không có cơ sở kết luận từ hai số đo khác loại. Trước tiên cần số người, công việc, kết quả thực hiện và định mức phù hợp.

**“Công đã hoàn tất thì máy chắc chắn đã sẵn sàng.”** Phải kiểm tra bàn giao và trạng thái vận hành. Hoàn tất công của kỹ thuật viên, hoàn tất kỹ thuật của lệnh và máy có thể phục vụ lại không phải một mốc mặc định.

**“Trừ giờ chuẩn bị khỏi công để báo cáo khớp.”** Làm vậy mất chi phí công có thật. Sửa cách đặt tên cột và ánh xạ nguồn dữ liệu; chỉ điều chỉnh xác nhận khi chính xác nhận đó sai.

**“Quyết toán PM-22 thì cộng thêm 700.000 vào MO-06.”** Sai phạm vi: bài này quyết toán về CC-01, còn MO-06 đã chốt giá thành. Không cộng dồn các nhánh độc lập.

## 10. Tiêu chí hoàn thành bài học

Người học hoàn thành khi trình bày được kết luận sau cùng với bằng chứng tương ứng:

- Cửa sổ dừng đã duyệt là **1 giờ kế hoạch**; downtime thực tế chỉ được chốt khi có mốc vận hành thực tế.
- Công nội bộ là **1,5 giờ**, bao gồm **0,5 giờ chuẩn bị ngoài giờ dừng**, tạo ra **300.000 đồng** chi phí công theo đơn giá mẫu.
- Số đo 2.001, giờ nhập bù và giờ kiểm tra điều kiện không phải là mốc bắt đầu/kết thúc downtime.
- Vật tư ròng **150.000 đồng**, dịch vụ **250.000 đồng**, tổng chi phí quyết toán PM-22 về CC-01 là **700.000 đồng**, không tính trùng.
- Báo cáo giữ riêng dữ liệu kế hoạch, thực tế, công lao động và thời điểm ghi hệ thống; mọi chênh lệch được giải thích thay vì ép các số bằng nhau.
