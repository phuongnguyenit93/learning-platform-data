# Ghi nhận giờ công nội bộ và đối chiếu dịch vụ thuê ngoài với biên bản nghiệm thu

## 1. Mục tiêu và phạm vi

Trong chương **Quản lý bảo trì SAP EAM/PM** của **SAP_FUNCTIONAL**, việc xác nhận hoàn thành không chỉ chứng minh máy đã được sửa. Người làm nghiệp vụ còn phải chứng minh đúng lượng công, đúng dịch vụ đã nhận và đúng chi phí trên lệnh.

Bài học nối EAM/PM với CO, mua hàng MM và kế toán FI: từ lệnh bảo trì, xác nhận công nội bộ, đơn mua dịch vụ và hồ sơ nghiệm thu đến hóa đơn và quyết toán. Sau bài học, người học có thể:

- Tách giờ công của người lao động khỏi thời gian dừng máy.
- Kiểm tra điều kiện tính giá cho công nội bộ và lần theo chứng từ phân bổ.
- Đối chiếu dịch vụ đặt mua, thực hiện, nghiệm thu và lập hóa đơn theo từng dòng.
- Phát hiện ghi trùng, thiếu chi phí hoặc hạch toán nhầm đối tượng.
- Chứng minh số tiền quyết toán mà không cộng chi phí lần thứ hai.

**Phạm vi thực hành:** dữ liệu giả lập NM01, tháng 06/2026, giờ Việt Nam, bỏ qua thuế. Chỉ sử dụng môi trường học tập hoặc bản sao kiểm thử. Tên ứng dụng, trường dữ liệu và bước phê duyệt phải được xác nhận theo phiên bản SAP và cấu hình đang dùng; không xem một luồng SAP GUI hoặc Fiori là bắt buộc cho mọi hệ thống.

## 2. Bốn loại bằng chứng không thay thế nhau

SAP dùng completion confirmation để ghi nhận tiến độ công đoạn, người thực hiện, nơi thực hiện và thời điểm làm việc. Vì vậy, chỉ thấy trạng thái hoàn tất chưa đủ để kết luận đã ghi đủ công và chi phí. [SAP Help: Completion Confirmation](https://help.sap.com/docs/SAP_ERP/b28a6b5d037849d0a5cdde6cf2d341e4/18f4b853dcfcb44ce10000000a174cb4.html)

| Bằng chứng | Trả lời câu hỏi | Không tự chứng minh |
|---|---|---|
| Xác nhận giờ công nội bộ | Ai làm, làm cho công đoạn nào, bao nhiêu giờ công? | Nhà cung cấp đã được nghiệm thu hay thanh toán |
| Biên bản nghiệm thu | Công việc thực tế có đúng phạm vi, khối lượng và chất lượng được chấp nhận không? | SAP đã ghi nhận chi phí hoặc công nợ |
| Phiếu ghi nhận dịch vụ, gọi tắt SES | Dịch vụ nào của dòng đơn mua đã được ghi nhận, đang ở trạng thái nào? | Hóa đơn đã được kiểm tra và trả tiền |
| Hóa đơn nhà cung cấp | Nhà cung cấp yêu cầu thanh toán bao nhiêu, tham chiếu nào? | Khối lượng chưa nghiệm thu đã trở thành hợp lệ |

Biên bản có thể là tài liệu đính kèm SES hoặc liên kết hồ sơ theo thiết kế doanh nghiệp. Tệp PDF có chữ ký và trạng thái chấp nhận trên SAP là hai bằng chứng cần nối với nhau, không phải hai khoản chi phí.

### Giờ công khác giờ dừng máy

- **Giờ công** đo nỗ lực lao động. Đơn vị có thể là giờ hoặc phút và phải được kiểm tra trước khi nhập.
- **Thời gian dừng máy** đo khoảng thiết bị không phục vụ sản xuất.
- **Khoảng thời gian công việc** là khoảng từ lúc bắt đầu đến lúc kết thúc, có thể gồm nghỉ hoặc nhiều người làm đồng thời.

Ví dụ, một người chuẩn bị 30 phút khi máy còn chạy rồi thực hiện 60 phút trong lúc máy dừng tạo ra **1,5 giờ công**, nhưng chỉ **1 giờ dừng máy**. Không tự kéo dài dừng máy thành 1,5 giờ để làm khớp công. Ngược lại, không bỏ 30 phút chuẩn bị khỏi chi phí chỉ vì phần này nằm ngoài giờ dừng.

## 3. Kiểm tra nền tảng trước khi ghi nhận

Các kiểm tra dưới đây là danh sách chuẩn bị cho bài thử, không phải yêu cầu tự sửa cấu hình trên hệ thống thật.

### 3.1. Công nội bộ

| Nội dung | Cần xác minh |
|---|---|
| Lệnh và công đoạn | Đúng lệnh, đúng công đoạn nội bộ, trạng thái cho phép xác nhận |
| Work center | Đúng nơi thực hiện, đúng nhà máy và thời hạn hiệu lực |
| Trung tâm chi phí cung cấp hoạt động | Là đối tượng gửi công trong thiết kế CO, không mặc định bằng đối tượng nhận quyết toán |
| Activity type | Loại hoạt động dùng để tính công; không nhầm với loại nghiệp vụ bảo trì trên đầu lệnh |
| Giá hoạt động | Đúng tổ hợp dữ liệu, kỳ/năm tài chính, đơn vị và cơ chế định giá |
| Ngày | Phân biệt ngày thực hiện với ngày hạch toán; kỳ hạch toán phải được phép |
| Kênh nhập | Chọn kênh xác nhận trực tiếp hoặc luồng bảng chấm công đã tích hợp, tránh đưa cùng công vào cả hai luồng |

Trong bài thử, dùng đơn giá đã duyệt **200.000 đồng/giờ** và không áp dụng điều chỉnh giá hoạt động cuối kỳ. Trong triển khai thật, phải kiểm tra cả quy tắc định giá và các bước tính lại giá nếu có.

SAP nêu trường hợp xác nhận có thể được lưu nhưng tính chi phí lỗi, chẳng hạn thiếu giá activity type đầu năm. Vì thế, thông báo lưu thành công không thay cho kiểm tra chứng từ chi phí; phải xử lý lỗi tính giá theo quy trình hậu xử lý phù hợp. [SAP Help: Cost Determination and Display of Actual Costs](https://help.sap.com/docs/SAP_ERP/b4174aff4a234ed5be928a10c60997fb/ea29bf53d25ab64ce10000000a174cb4.html?locale=en-US&version=6.18.latest)

### 3.2. Dịch vụ thuê ngoài

Trước hết, xác định hệ thống thử dùng **dịch vụ truyền thống** hay **lean services**. Không trộn giao diện, loại dòng mua và trạng thái của hai cách xử lý trong cùng một hướng dẫn thao tác.

Kiểm tra tối thiểu:

1. Phạm vi công việc, đơn vị tính, khối lượng và giá đã được phê duyệt.
2. Dòng mua dịch vụ quy chiếu đúng công đoạn hoặc đối tượng chi phí của lệnh.
3. Cách ghi nhận dịch vụ, thời điểm ghi chi phí và yêu cầu đối chiếu hóa đơn.
4. Người lập, người nghiệm thu, người phê duyệt và người kiểm tra hóa đơn.
5. Quyền và trạng thái cho phép hoàn tất hồ sơ dịch vụ còn lại sau hoàn tất kỹ thuật.
6. Quy tắc quyết toán, đối tượng nhận và điều kiện đóng nghiệp vụ.

Nếu dùng lean services, SAP hỗ trợ lập SES tham chiếu đơn mua và gửi phê duyệt. Khi SES được người có thẩm quyền chấp thuận, hệ thống tạo chứng từ nhận hàng; hóa đơn tương ứng được xử lý tiếp theo. [SAP Help: Manage Service Entry Sheets – Lean Services](https://help.sap.com/docs/r/0e602d466b99490187fcbb30d1dc897c/LATEST/en-US/02d4f657772ebc12e10000000a4450e5.html)

## 4. Ghi nhận giờ công nội bộ có thể truy vết

### Bước 1: Xác định đúng đối tượng

Mở lệnh và công đoạn từ danh sách công việc được giao. Đối chiếu thiết bị, vị trí, nội dung công việc và người thực hiện trước khi nhập giờ. Một xác nhận có lượng công đúng nhưng gắn nhầm lệnh vẫn là sai nghiệp vụ.

Lưu tham chiếu bảng công hoặc phiếu công việc. Nếu dữ liệu đi từ hệ thống khác, lưu thêm mã giao dịch nguồn để tìm lần gửi lại; không coi mỗi lần nhận thông điệp là một lần làm việc mới.

### Bước 2: Chuẩn hóa đơn vị

Với dữ liệu 90 phút:

~~~text
90 phút / 60 = 1,5 giờ
1,5 giờ × 200.000 đồng/giờ = 300.000 đồng
~~~

**1 giờ 30 phút không phải 1,30 giờ.** Khi giao diện dùng dấu thập phân khác quy ước trình bày tiếng Việt, nhập theo thiết lập của ứng dụng và đọc lại giá trị đã lưu. Không dùng cùng một số 90 cho trường giờ.

Có thể ghi hai phần 0,5 giờ chuẩn bị và 1,0 giờ thực hiện nếu thiết kế công đoạn cho phép, hoặc một xác nhận tổng 1,5 giờ kèm diễn giải. Đây là hai cách biểu diễn thay thế: không nhập cả tổng lẫn các phần vào chi phí.

### Bước 3: Ghi tiến độ trung thực

Dùng xác nhận từng phần khi công việc còn lại chưa hoàn tất. Chỉ xác nhận cuối khi đúng điều kiện của công đoạn. Không đánh dấu cuối chỉ để bỏ cảnh báo hoặc xóa công còn lại.

Ghi ngày thực hiện, giờ bắt đầu/kết thúc nếu được yêu cầu, lượng công thực tế, work center, activity type và nội dung đã làm. Không suy ra toàn bộ lượng công chỉ từ hai mốc đồng hồ mà bỏ số người, nghỉ hoặc phần chuẩn bị.

### Bước 4: Kiểm tra sau lưu

Giữ số xác nhận và tham chiếu đảo/hủy nếu có. Kiểm tra:

- Tổng lượng công có hiệu lực, đã loại các xác nhận bị hủy.
- Chứng từ chi phí của lệnh và đối tượng cung cấp hoạt động.
- Giá áp dụng và giá trị tính ra.
- Hàng đợi hoặc nhật ký lỗi tính chi phí.
- Tổng công của công việc sau mọi lần gửi lại.

**Yêu cầu kiểm soát:** cùng một công việc được nhập lại không được làm tăng công hợp lệ. Cần kiểm tra bằng tham chiếu và quy trình chống trùng của hệ thống triển khai; không mặc định SAP sẽ tự phát hiện mọi bản nhập tay trùng.

### Bước 5: Sửa sai bằng chuỗi chứng từ

Nếu xác nhận đã hạch toán sai lượng hoặc sai lệnh, dùng chức năng hủy/đảo phù hợp rồi ghi lại theo quyền được cấp. Giữ liên kết từ xác nhận gốc đến chứng từ sửa. Không sửa số tổng trong báo cáo để che sai lệch và không tạo một xác nhận mới mà bỏ nguyên khoản sai.

## 5. Đối chiếu dịch vụ với biên bản nghiệm thu

### 5.1. Ma trận đối chiếu theo dòng

Không chỉ so tổng tiền đầu chứng từ. Lập bảng cho từng dòng dịch vụ:

| Thuộc tính | Đơn mua | Biên bản nghiệm thu | SES/chứng từ nhận | Hóa đơn |
|---|---|---|---|---|
| Lệnh/công đoạn | Đối tượng dự kiến chịu phí | Công việc thực tế thuộc lệnh nào | Đối tượng được ghi nhận | Đối tượng kế toán liên quan |
| Phạm vi | Công việc đặt mua | Công việc được chấp nhận | Nội dung đã nhập | Nội dung yêu cầu thanh toán |
| Lượng và đơn vị | Lượng được phép | Lượng đạt được chấp nhận | Lượng ghi nhận hợp lệ | Lượng tính tiền |
| Giá và tiền | Giá/giới hạn được duyệt | Căn cứ giá trị chấp nhận | Giá trị nhận | Giá trị lập hóa đơn |
| Tham chiếu | Số đơn, dòng | Số biên bản, ngày, người duyệt | Số SES, dòng và trạng thái | Số hóa đơn, dòng và chứng từ nhận |

Biên bản cần mô tả đủ kết quả kiểm tra, phần chưa đạt nếu có và quyết định chấp nhận. Một chữ ký không tự giải thích vì sao khối lượng hoặc phạm vi khác đơn mua.

Nếu có sai lệch, tách ba câu hỏi: **công việc có thực sự hoàn thành không, có được chấp nhận không, có được phép tính giá đó không?** Chỉ khi có căn cứ mới cập nhật chứng từ hoặc trình phê duyệt bổ sung. Không nâng lượng nghiệm thu cho khớp hóa đơn.

### 5.2. Trình tự kiểm chứng

1. Truy từ lệnh đến đơn mua và dòng dịch vụ.
2. So biên bản với dòng mua, lưu tài liệu vào đúng hồ sơ.
3. Nhập SES theo lượng thực tế được chấp nhận, không mặc định lấy toàn bộ lượng đặt.
4. Gửi đúng luồng phê duyệt; theo dõi trạng thái, không xem bản nháp là đã nhận.
5. Kiểm tra chứng từ nhận và chi phí sau chấp nhận.
6. Đối chiếu hóa đơn với lượng và giá trị đã nhận, xét mọi chứng từ hủy/đảo.
7. Đóng các phần còn mở theo quy trình; không bỏ cam kết hoặc dịch vụ chưa xử lý để đóng lệnh cho đẹp báo cáo.

Trong lean services, người phê duyệt được xác định theo workflow của hệ thống. Người nhập SES không được tự xem việc lưu của mình là quyết định nghiệm thu của người có thẩm quyền. [SAP Help: Approval Process of Service Entry Sheets](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/ddb5845dfd6744ffbfada3470be8e36d.html?version=2023.latest)

### 5.3. Không ghi chi phí dịch vụ hai lần

SAP ghi chi phí lean services khi SES được chấp nhận và cập nhật ảnh hưởng chênh lệch thích hợp khi nhận hóa đơn. Bởi vậy, không cộng nguyên giá trị hóa đơn lần nữa vào chi phí lệnh nếu khoản dịch vụ đã được ghi lúc nghiệm thu. [SAP Help: Analyzing Costs and Settling the Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/2d32b8ac5466449285b667cf8a02e0d5.html?locale=en-US)

Với **nhánh bài thử chọn nhận dịch vụ có định giá**, bút toán dưới đây chỉ minh họa bản chất, không quy định số tài khoản cho mọi hệ thống:

~~~text
Khi chấp nhận dịch vụ 250.000:
  Nợ chi phí dịch vụ, gắn PM-22        250.000
  Có tài khoản trung gian nhận/hóa đơn 250.000

Khi nhận hóa đơn khớp 250.000:
  Nợ tài khoản trung gian             250.000
  Có công nợ nhà cung cấp             250.000
  Chi phí tăng thêm trên PM-22:             0
~~~

Không tạo thêm bút toán thủ công trên lệnh nếu luồng mua hàng đã ghi khoản này. Trường hợp cấu hình ghi chi phí tại thời điểm khác phải được mô tả riêng; không ép kết quả bằng một bút toán bù thiếu căn cứ.

Công nội bộ cũng không phải lần chi tiền lương thứ hai. Trong mô hình phân bổ hoạt động, lệnh nhận chi phí từ đối tượng cung cấp công. Không cộng thêm bảng lương vào cùng phần công đã phân bổ cho lệnh.

## 6. Bài thực hành: hồ sơ PM-22 tại NM01

### 6.1. Đề bài

Thiết bị **EQ-01**, vị trí **FL-01**, được bảo trì theo thông báo **BT-22** và lệnh **PM-22**. Khoảng dừng được duyệt là **12:00–13:00 ngày 22/06/2026**. Chỉ dùng nhánh bảo trì này, không cộng với các lệnh sản xuất của tình huống NM-06.

| Dữ liệu | Giá trị |
|---|---:|
| Phụ tùng đặt trước và xuất cho PM-22 | 2 chiếc |
| Giá mỗi phụ tùng | 150.000 đồng |
| Phụ tùng không dùng trả lại kho | 1 chiếc |
| Công nội bộ thực tế | 1,5 giờ |
| Đơn giá công nội bộ | 200.000 đồng/giờ |
| Phần chuẩn bị trong công nội bộ | 30 phút, ngoài giờ dừng máy |
| Dịch vụ thuê ngoài được chấp nhận | 250.000 đồng |
| Thời điểm xác nhận dịch vụ | Sau hoàn tất kỹ thuật, trước đóng nghiệp vụ |
| Đối tượng nhận quyết toán được duyệt | CC-01 |

Bài thử giả định không có thuế, không có chi phí khác, hóa đơn dịch vụ khớp giá trị đã nghiệm thu, không có chênh lệch định giá công cuối kỳ. Chọn luồng ghi chi phí dịch vụ tại nghiệm thu như mục 5.3.

Các mã nhà cung cấp, đơn mua, SES, biên bản và số chứng từ kế toán chưa được cấp trong đề. Người hướng dẫn phải gán chúng trong môi trường thử và ghi vào hồ sơ bằng chứng; không xem tên minh họa là chứng từ đã tồn tại. Tương tự, **CC-01 là bên nhận quyết toán**, đề không cho mã trung tâm chi phí cung cấp công.

### 6.2. Nhiệm vụ, chưa xem phần tự đối chiếu

1. Kiểm tra lệnh, công đoạn, work center, activity type và đơn giá kỳ 06/2026. Ghi lại tuyến xác nhận công được chọn.
2. Tính lượng công và chi phí nội bộ. Giải thích vì sao không lấy một giờ dừng máy làm toàn bộ giờ công.
3. Ghi công đúng một lần; truy số xác nhận và chứng từ chi phí. Nếu chia hai phần công, chứng minh không có thêm một dòng tổng trùng.
4. Đối chiếu xuất và trả phụ tùng theo tham chiếu, rồi xác định chi phí vật tư ròng.
5. Lập bảng nối dòng mua dịch vụ, biên bản, SES, chứng từ nhận và hóa đơn.
6. Chứng minh xác nhận dịch vụ được hoàn tất sau hoàn tất kỹ thuật nhưng trước đóng nghiệp vụ theo luồng trạng thái mà hệ thống thử hỗ trợ. Không tự tháo chặn trên hệ thống thật.
7. So sánh chi phí PM-22 trước và sau hóa đơn khớp.
8. Kiểm tra điều kiện quyết toán, thực hiện trong môi trường thử và đối chiếu với CC-01.
9. Lưu ảnh hoặc bản xuất số liệu chứng minh số dư lệnh và lịch sử chi phí, không chỉ ảnh trạng thái cuối.

**Điểm kiểm soát trạng thái:** hoàn tất kỹ thuật và đóng nghiệp vụ không phải một sự kiện. Với đề này, còn bước dịch vụ phải hoàn tất trước khi đóng nghiệp vụ. Nếu hệ thống thử chặn bước muộn đó, ghi thông báo, loại trạng thái và luồng đang dùng để người hướng dẫn xác định cách xử lý được hỗ trợ; không đóng sớm, tự đảo trạng thái hoặc ghi khoản ngoài lệnh chỉ để vượt chặn.

## 7. Tự đối chiếu sau thực hành

### 7.1. Lượng và giá trị đúng

~~~text
Vật tư đã xuất:       2 × 150.000 = 300.000 đồng
Vật tư trả lại:       1 × 150.000 = 150.000 đồng
Vật tư tiêu hao ròng: 1 chiếc     = 150.000 đồng

Công nội bộ:          1,5 × 200.000 = 300.000 đồng
  Trong đó chuẩn bị: 0,5 × 200.000 = 100.000 đồng
  Phần còn lại:      1,0 × 200.000 = 200.000 đồng

Dịch vụ thuê ngoài:                   250.000 đồng
Tổng chi phí PM-22: 150.000 + 300.000 + 250.000
                   = 700.000 đồng
~~~

Không cộng thêm 100.000 đồng chuẩn bị vào 300.000 đồng công, vì 1,5 giờ đã bao gồm phần chuẩn bị. Không lấy vật tư đã xuất 300.000 đồng làm chi phí ròng sau khi đã có chứng từ trả một chiếc.

### 7.2. Đối chiếu theo các mốc kế toán

Bảng sau nhóm mốc để giải thích dòng tiền chi phí; không quy định xuất vật tư và xác nhận công phải phát sinh cùng lúc.

| Mốc | Chi phí vật tư ròng | Công nội bộ | Dịch vụ | Tổng chi phí phát sinh của lệnh |
|---|---:|---:|---:|---:|
| Đã xuất 2, chưa trả; công đã ghi đủ | 300.000 | 300.000 | 0 | 600.000 |
| Đã trả lại 1, chưa ghi chi phí dịch vụ | 150.000 | 300.000 | 0 | 450.000 |
| Dịch vụ đã được chấp nhận và ghi chi phí | 150.000 | 300.000 | 250.000 | 700.000 |
| Hóa đơn dịch vụ khớp đã ghi | 150.000 | 300.000 | 250.000 | 700.000 |

Tổng **950.000 đồng** sau hóa đơn là dấu hiệu đã cộng dịch vụ 250.000 đồng hai lần. Tổng **600.000 đồng** ở mốc cuối có thể do bỏ 30 phút chuẩn bị; phải truy dòng chi tiết thay vì tự kết luận chỉ từ tổng số.

Trong phép thử quyết toán đầy đủ:

- PM-22 chuyển **700.000 đồng** về **CC-01** theo quy tắc đã duyệt.
- Số dư còn lại của PM-22 về **0** nếu không còn khoản phát sinh khác.
- Lịch sử vẫn thể hiện 700.000 đồng chi phí và phần chuyển đi tương ứng; số dư 0 không có nghĩa lệnh chưa từng tốn chi phí.
- Không lấy 700.000 trên PM-22 cộng với 700.000 nhận tại CC-01 thành 1.400.000 đồng chi phí mới.
- Không đưa khoản này vào MO-06 hoặc lệnh sản xuất đã chốt giá thành.

Cũng không đánh đồng hóa đơn khớp với thanh toán: công nợ nhà cung cấp có thể vẫn mở. Bài này kiểm tra ghi nhận chi phí và quyết toán lệnh, không yêu cầu trả tiền.

## 8. Các phép thử sai và cách đọc kết quả

Mỗi phép thử chạy trên bản sao hoặc khôi phục trạng thái chuẩn. Không cộng dồn các lỗi thử vào kết quả 700.000 đồng.

| Phép thử | Kết quả cần phát hiện | Hướng xử lý có dấu vết |
|---|---|---|
| Nhập 1,0 giờ vì chỉ nhìn giờ dừng | Thiếu 0,5 giờ công, thiếu 100.000 đồng | Đối chiếu phiếu công; sửa xác nhận theo quy trình |
| Nhập 90 vào trường giờ | Sai đơn vị, chi phí không còn hợp lý | Kiểm tra giá trị lưu, hủy/sửa đúng cách rồi xác nhận 1,5 giờ |
| Gửi lại cùng công 1,5 giờ | Không được tăng công hợp lệ lên 3 giờ | Tra tham chiếu nguồn và xác nhận đã có; kiểm tra cơ chế chống trùng |
| Thiếu đơn giá hoạt động | Xác nhận có thể có nhưng chi phí thiếu hoặc lỗi | Sửa dữ liệu có thẩm quyền và hậu xử lý, không nhập thêm công bù |
| Bỏ phiếu trả một phụ tùng | Vật tư ròng còn 300.000, tổng có thể thành 850.000 | Kiểm tra hàng trả thực tế và chứng từ trả đúng tham chiếu |
| Biên bản chưa chấp nhận mà SES bị xem là đã nhận | Bằng chứng và trạng thái không nhất quán | Giữ bước duyệt chưa hoàn tất; không tự công nhận nghiệm thu |
| SES hoặc hóa đơn gắn sai lệnh | Tổng tiền có thể đúng nhưng đối tượng chịu phí sai | Truy dòng mua và chuỗi đảo/sửa, không sửa mỗi báo cáo |
| Ghi lại nguyên chi phí khi hóa đơn khớp | Chi phí cuối tăng lên 950.000 | Đối chiếu chứng từ nhận và dòng hóa đơn; xử lý khoản ghi trùng |
| Đóng nghiệp vụ trước bước dịch vụ còn thiếu | Hồ sơ tài chính chưa đầy đủ | Hoàn tất theo luồng được phê duyệt, không bỏ qua kiểm soát trạng thái |

Nếu hóa đơn khác giá trị nghiệm thu, đó là phép thử khác với nhánh khớp giá của đề. Phải xác minh giá, lượng, đơn vị, giới hạn và phê duyệt; không tự chấp nhận chênh lệch để giữ tổng 700.000 đồng.

## 9. Bộ bằng chứng hoàn tất

Một hồ sơ đạt cần cho người khác truy ngược được từ tổng tiền về giao dịch gốc:

- Lệnh PM-22 liên kết BT-22, EQ-01 và FL-01.
- Công đoạn và tuyến xác nhận đã chọn; số xác nhận, lượng công, đơn vị, ngày thực hiện và ngày hạch toán.
- Chứng từ chi phí công nội bộ cùng căn cứ đơn giá 200.000 đồng/giờ.
- Chứng từ xuất 2, trả 1 và giá trị vật tư ròng 150.000 đồng.
- Dòng mua dịch vụ, biên bản nghiệm thu và quyết định chấp nhận.
- SES, trạng thái phê duyệt, chứng từ nhận và hóa đơn khớp 250.000 đồng.
- Mốc hoàn tất kỹ thuật, hoàn tất hồ sơ dịch vụ và đóng nghiệp vụ theo luồng hệ thống thử.
- Chi phí trước hóa đơn, sau hóa đơn và đối chiếu quyết toán về CC-01.
- Tham chiếu các chứng từ hủy/đảo, nếu có; không xóa chúng khỏi lịch sử kiểm tra.

**Tiêu chí đạt:** 1,5 giờ công được tính một lần thành 300.000 đồng; một phụ tùng tiêu hao ròng thành 150.000 đồng; dịch vụ 250.000 đồng có đủ căn cứ nghiệm thu và hóa đơn không làm tăng lại chi phí. Tổng 700.000 đồng được quyết toán đúng CC-01, số dư lệnh về 0 và không lẫn vào chi phí sản xuất đã chốt.

