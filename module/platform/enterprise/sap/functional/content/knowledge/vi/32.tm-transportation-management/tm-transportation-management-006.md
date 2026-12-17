# Kiểm chứng tender, xác nhận chuyến và mốc thực hiện khi đổi tải, đổi tuyến hoặc nhà vận tải từ chối

## Mục tiêu và giới hạn bài học

Một freight order đã có tên nhà vận tải chưa chứng minh rằng nhà vận tải đã nhận đúng phiên bản công việc. Một phản hồi đồng ý cũng chưa chứng minh rằng xe đã rời kho hay khách đã nhận hàng. Sai lệch giữa ba lớp này thường xuất hiện khi tải trọng, lịch nhận hoặc tuyến đường thay đổi sau lần gửi đầu tiên.

Trong phạm vi SAP Functional, bài này hướng dẫn thiết kế và thực hiện kiểm thử nghiệp vụ cho chuỗi:

**Nhu cầu vận tải → đề nghị nhận vận chuyển → phản hồi → chốt phương án khả thi → thực hiện → đối chiếu sự kiện và chứng từ.**

Sau bài học, người học có thể:

- Xác định một phản hồi đang nói về chuyến, nhà vận tải và nội dung đề nghị nào.
- Phân biệt gửi tender thành công về kỹ thuật với được nhà vận tải chấp nhận.
- Giữ phần hàng chưa có phương tiện ở trạng thái chờ phân công, thay vì ép chuyến quá tải thành hoàn tất.
- Kiểm tra việc thay tải, thay tuyến và thay lịch không sử dụng lại xác nhận đã mất hiệu lực.
- Đối chiếu giờ thực hiện với lịch khách đã duyệt, không dùng giờ ERP nhận thông điệp để thay thế giờ nghiệp vụ.
- Lập bằng chứng cho phản hồi muộn, phản hồi lặp và sự kiện đến không theo thứ tự.

Đây là hướng dẫn kiểm thử trong môi trường thử với dữ liệu giả lập, không phải yêu cầu gửi tender, thông báo hoặc thay đổi chứng từ trên hệ thống thật. Các kết quả bên dưới là chuẩn đối chiếu của bài, chưa phải kết quả đã chạy SAP.

## 1. Những điều phải tách riêng trước khi kiểm thử

### 1.1. Tender và xác nhận chuyến không phải một bước duy nhất

SAP mô tả tender theo RFQ là quá trình mời, nhận và đánh giá chào giá để chọn nhà vận tải. Có thể tổ chức mời tuần tự hoặc đồng thời theo profile. Chọn nhà vận tải, gửi công việc và nhận xác nhận là các mốc cần theo dõi riêng. [SAP Learning: Selecting Carriers and Tendering](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-transportation-management/selecting-carriers-and-tendering_d66f6116-ed5d-491f-b91b-e958fdedf2a5).

Ở kịch bản direct tendering, có thể gửi road freight order trực tiếp cho nhà vận tải chỉ định mà không tạo freight RFQ. Vì vậy, không dùng tiêu chí “phải có RFQ” cho mọi bài thử nhận chuyến. [SAP Help: Freight Tendering](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/6c921d2b67584ec2a2a7c0bcc8a0b8dc.html).

Khi lập hồ sơ thử, chọn một luồng phù hợp với môi trường rồi giữ nhất quán:

| Luồng thử | Đầu vào cần chứng minh | Đầu ra cần phân biệt |
|---|---|---|
| Tender theo RFQ | Nội dung công việc, người được mời, hạn phản hồi | Chào giá, đánh giá/chọn, công việc giao cho nhà vận tải |
| Direct tendering/xác nhận freight order | Freight order và nhà vận tải nhận đề nghị | Chấp nhận, từ chối hoặc nội dung cần xử lý lại |
| Ghi nhận thực hiện | Công việc đang có hiệu lực và sự kiện thực tế | Đã nhận xe, xếp hàng, rời điểm đi, đến điểm nhận hoặc các mốc đã cấu hình |

Bảng là khung bằng chứng nghiệp vụ, không phải danh sách giá trị trạng thái kỹ thuật cố định của mọi bản SAP.

### 1.2. Sáu câu hỏi khác nhau về cùng một chuyến

Không gộp tất cả thành một cột “đã xong”.

| Lớp kiểm soát | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Khả thi | Tải, phương tiện, tuyến và thời gian có đáp ứng không? | Kết quả kiểm tra công suất và lịch |
| Lựa chọn | Đơn vị nào được đề xuất hoặc chọn? | Danh sách lựa chọn, quyết định phân công |
| Gửi nhận | Đề nghị đã tới đúng bên chưa? | Tham chiếu thông điệp và nhật ký truyền nhận |
| Phản hồi | Bên đó chấp nhận đúng nội dung nào? | Mã phản hồi, người gửi, nội dung/phiên bản |
| Thực hiện | Xe và hàng đã thực sự ở mốc nào? | Sự kiện thực tế gắn đúng điểm dừng |
| Chứng từ nguồn | Kho và ERP đã ghi gì về lượng hàng? | Delivery, chứng từ xuất và lịch sử đối chiếu |

Một thông điệp được middleware tiếp nhận chỉ giải thích lớp gửi nhận. Nó không thay cho phản hồi đồng ý về nghiệp vụ. Tương tự, xác nhận nhận chuyến không được dùng làm bằng chứng khách đã nhận hàng.

Nếu cấu hình hệ thống tự chuyển một số trạng thái sau xác nhận, vẫn phải kiểm tra ý nghĩa trạng thái đó. “Sẵn sàng thực hiện” không đồng nghĩa “đã thực hiện xong”. SAP liệt kê các trạng thái thực hiện và nêu việc suy ra trạng thái có thể phụ thuộc cấu hình loại chứng từ và sự kiện. [SAP Help: Explanation of Statuses of Business Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/6b4f5954a81f49f28dc88f3e332be4fe.html).

## 2. Dữ liệu tình huống TM-08 dùng trong bài

### 2.1. Ca chính và ranh giới số lượng

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg. Không có cơ sở trong dữ liệu để tự kết luận về giới hạn thể tích, tải trục hoặc kích thước kiện; khi thử thực tế phải ghi rõ các kiểm tra bổ sung đã bật.

Các mã dưới đây là định danh học tập, không nhất thiết là số chứng từ nội bộ do SAP sinh.

| Mã | Dữ kiện liên quan |
|---|---|
| GR-81 | Nhập 60 chiếc lô L8 vào HU-81 tại A01 ngày 04/06 |
| GR-82 | Nhập 40 chiếc cùng lô vào HU-82 tại A02 ngày 07/06 |
| SO-08 | Bán 75 chiếc cho KH-08 |
| DL-81 / FO-81 | Giao 50 chiếc từ A01, chuyến ngày 10/06 |
| DL-82 / FO-82 | Giao 25 chiếc từ A02, chuyến ngày 11/06 sau khi đổi lịch nhận |
| RT-08 | Ngày 12/06 khách trả 5 chiếc từ DL-82 vào HU-RT08 tại A02 |
| VC-02 | Nhà vận tải được dùng trong hồ sơ cước của ca chính |

FO-81 và FO-82 là hai chuyến vận chuyển ra. RT-08 không phải bằng chứng rằng FO-82 chỉ từng chở 20 chiếc: chuyến đã giao ra 25, sau đó mới có trả lại 5. Dữ liệu không quy định phương án vận tải chiều trả, vì vậy không tự tạo thêm một chuyến hồi hay thêm phí để hoàn thiện bài.

Máy quét gửi lại tác vụ lấy 25 chiếc của DL-82. Thông điệp lặp không được làm lượng đã lấy tăng thêm. Phiếu xuất DL-82 tới ERP ngày 12/06, trước RT-08; vẫn phải đối chiếu về ngày xuất thực 11/06 và đúng khóa DL-82.

### 2.2. Bốn loại thời điểm

| Chuyến | Xuất kho thực tế | Hẹn đầu | Hẹn được khách duyệt gần nhất | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Khách duyệt dời lịch FO-82 lúc **09:00 ngày 10/06**.

Ngày 12/06, AR-08 được lập lúc 08:00; RT-08 được nhận lúc 10:00. Những mốc này giúp kiểm tra thứ tự tài liệu, không phải mốc xe rời kho hoặc mốc khách nhận hàng.

Trong ca chính không có giờ gửi tender, giờ phản hồi của VC-02 hay thời hạn trả lời. Người thử không được tự điền chúng như sự thật đã xảy ra. Chúng phải được ghi từ lượt chạy thử, hoặc để “chưa có dữ liệu”.

### 2.3. Hai biến thể độc lập

Khôi phục dữ liệu trước từng phép thử, không cộng các biến thể vào ca chính:

1. **Giảm lượng trước xuất:** đã lấy 25 chiếc nhưng khách giảm còn 20 trước khi xuất. Trả 5 chiếc về A02 rồi đối chiếu lại lượng được phép xuất.
2. **Thiếu phương tiện:** hai đơn độc lập cùng tuyến có tải 30 kg và 25 kg, xe tối đa 50 kg. Nếu nhà vận tải từ chối chuyến thứ hai, giữ 25 kg chờ phân công và cập nhật giờ dự kiến.

Các đơn của biến thể thứ hai không được tự gán thành DL-81 hoặc DL-82. Chúng không sửa số lượng 50/25 kg của hai chuyến ca chính.

## 3. Chuẩn bị môi trường và bảng ánh xạ

Không bắt đầu bằng việc bấm gửi hàng loạt. Trước hết lập một phiếu cấu hình thử:

| Nội dung | Cần ghi |
|---|---|
| Sản phẩm và phiên bản | Embedded/decentralized TM, bản phát hành và phạm vi được cấp |
| Chứng từ thử | Freight order type, cách ánh xạ các mã FO-81/FO-82 |
| Luồng cộng tác | RFQ-based hay direct tendering; kênh nào được mô phỏng |
| Quyền người thử | Người lập kế hoạch, xử lý tender, xác nhận và xem sự kiện |
| Chính sách thay đổi | Thay lượng/lịch/tuyến phản ứng thế nào, ai được phê duyệt |
| Điều kiện công suất | Xe 50 kg; đơn vị trọng lượng và mức kiểm tra được áp dụng |
| Sự kiện | Mốc nào bắt buộc, ở điểm dừng nào, nguồn nào cung cấp |
| Truyền nhận | Theo dõi gửi, lỗi, gửi lại, phản hồi và thứ tự thông điệp |
| Đồng hồ | Múi giờ hiển thị, thời điểm nghiệp vụ và thời điểm hệ thống tiếp nhận |

Tên app và đường dẫn cấu hình phải lấy từ môi trường đang thử. Không chép menu của TM 9.x sang S/4HANA hoặc coi kết nối Business Network đã có chỉ vì tài liệu mô tả khả năng tích hợp.

SAP Business Network Freight Collaboration có các luồng thông điệp riêng cho RFQ, xác nhận freight order và hủy; tài liệu cấu hình cũng đề cập xử lý thứ tự nhiều chào giá hoặc nhiều xác nhận. Đây là lý do phải ghi rõ luồng đang kiểm thử, thay vì coi mọi thông điệp phản hồi là cùng một loại. [SAP Learning: Configuring Tendering and Subcontracting](https://learning.sap.com/courses/implementing-sap-business-network-for-logistics/configuring-tendering-and-subcontracting-all-modes).

Nếu chưa có kết nối, có thể thực hiện bài bằng bộ hồ sơ mô phỏng. Kết luận phải ghi “đối chiếu chứng từ/sự kiện giả lập”, không ghi “đã kiểm thử tích hợp nhà vận tải”.

## 4. Hợp đồng bằng chứng cho mỗi lần gửi

### 4.1. Chụp nội dung công việc trước khi phát hành

Mỗi đề nghị cần đủ dữ liệu để biết nhà vận tải đã được yêu cầu làm gì:

- Tham chiếu freight order và phạm vi delivery/hàng liên quan.
- Nhà vận tải được gửi, phương tiện hoặc điều kiện công suất.
- Điểm đi, điểm đến, điểm dừng trung gian nếu có.
- Ngày giờ lấy hàng, ngày giờ giao đã được duyệt và múi giờ.
- Số lượng, trọng lượng cùng đơn vị.
- Điều kiện dịch vụ và phạm vi chi phí liên quan, nếu luồng thử có dùng.
- Mã/tham chiếu lần gửi, thời điểm gửi, trạng thái kỹ thuật và nội dung đã gửi.

Không yêu cầu SAP phải có sẵn một trường mang tên “revision” theo đúng cách đặt của bài. Có thể nhận diện bản công việc bằng lịch sử thay đổi, bản thông điệp, dấu thời gian hoặc cơ chế phiên bản đã triển khai. Bằng chứng phải đủ để so được **nội dung cũ** với **nội dung đang có hiệu lực**.

### 4.2. Gắn phản hồi với công việc được gửi

Với mỗi phản hồi, đối chiếu:

| Thành phần | Phép kiểm |
|---|---|
| Người gửi | Đúng đối tác được phép trả lời |
| Chứng từ | Đúng freight order hoặc đề nghị liên quan |
| Nội dung | Khớp tải, tuyến, lịch và phạm vi dịch vụ |
| Kết quả | Đồng ý, từ chối hay đề nghị sửa điều kiện |
| Thời điểm | Lúc tạo phản hồi, lúc nhận tại hệ thống và hạn phản hồi nếu đã đặt |
| Tham chiếu | Có thể tìm lại đề nghị gốc và lịch sử xử lý |

Không đánh đồng ba tình huống:

- **Từ chối:** có phản hồi không nhận công việc, kèm lý do nếu luồng cung cấp.
- **Hết hạn:** đến hạn nhưng chưa có phản hồi hợp lệ.
- **Lỗi truyền nhận:** chưa biết đề nghị hoặc phản hồi đã tới nơi chưa.

Ba tình huống có cách xử lý khác nhau. Gửi lại mà chưa biết yêu cầu trước có được xử lý không có thể làm người điều phối hiểu nhầm thành hai công việc.

### 4.3. Tiêu chí đóng một lượt tender

Trong bài thử, chỉ coi lượt chọn và nhận chuyến đã giải quyết khi có:

1. Phương án khả thi cho lượng hàng đang được giao.
2. Kết quả lựa chọn/phê duyệt theo luồng đã chọn.
3. Nội dung gửi cho bên nhận được lưu vết.
4. Phản hồi và trạng thái nghiệp vụ phù hợp với luồng đó.
5. Không còn đề nghị cũ có thể gây nhận nhầm cùng phần hàng.
6. Các phần nhu cầu chưa được đáp ứng vẫn được theo dõi là còn mở.

Nếu luồng cấu hình không yêu cầu một kiểu phản hồi nào đó, ghi rõ bằng chứng thay thế được phê duyệt. Không ép mọi hệ thống phải giống sơ đồ lý tưởng, nhưng cũng không bỏ trống bằng chứng rồi kết luận đã nhận chuyến.

## 5. Thay đổi tải, tuyến và lịch: điều gì phải kiểm tra lại?

### 5.1. Nguyên tắc phiên bản có hiệu lực

Dùng một chuỗi logic để kiểm thử:

~~~text
Nội dung được lập
    -> Nội dung đã gửi
    -> Phản hồi hợp lệ cho nội dung đó
    -> Có thay đổi?
         Không: kiểm tra điều kiện thực hiện
         Có: đánh giá ảnh hưởng
              -> giữ hiệu lực có căn cứ
              hoặc
              -> dừng/chỉnh/hủy đề nghị cũ theo luồng
              -> gửi nội dung mới và xử lý lại
~~~

Sơ đồ mô tả quyết định nghiệp vụ của bài, không phải máy trạng thái kỹ thuật SAP.

Không phải thay đổi nào cũng nhất thiết hủy freight order. SAP cung cấp change controller có thể phản ứng theo cấu hình: điều chỉnh kế hoạch, dừng hoặc khởi động lại tender, vô hiệu hóa chứng từ kế tiếp hay phát cảnh báo. Cần kiểm tra chiến lược thực tế gắn với loại chứng từ. [SAP Learning: Understanding Change Controller](https://learning.sap.com/courses/applying-planning-and-execution-in-sap-s-4hana-cloud-private-edition-transportation-management/understanding-change-controller_b951d991-0b11-4ae6-968a-081b77644be9).

Ví dụ, tài liệu SAP về các strategy chuẩn phân biệt kiểm tra lại công suất khi đổi lượng, xếp lại lịch khi đổi ngày và các hành động dừng tender. Không suy rằng mọi môi trường đều tự chạy một strategy cụ thể chỉ từ việc người dùng sửa số lượng. [SAP Help: Objects Delivered by SAP for the Change Controller](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9c0e9410a4ff462ba259010673b64fc1.html).

### 5.2. Thay lượng không chỉ là sửa con số trên freight order

Với biến thể đã lấy 25 nhưng chỉ còn giao 20:

1. Xác minh thay đổi được phép và hàng chưa xuất.
2. Sửa nhu cầu/delivery theo quy trình nguồn được môi trường thử hỗ trợ.
3. Trả 5 chiếc từ phần đã lấy về A02, ghi đúng lượng và tham chiếu.
4. Đối chiếu số trên kho, nhu cầu vận tải và kế hoạch chuyến.
5. Đánh giá xác nhận cũ cho 25 có còn được chấp nhận theo chính sách thay đổi không.
6. Nếu cần, gửi công việc cập nhật cho 20 và lấy bằng chứng nhà vận tải đã được thông báo hoặc xác nhận lại.
7. Chỉ cho phép xuất theo lượng mới đã được duyệt.

Không được sửa freight order thành 20 nhưng để kho vẫn xuất 25. Cũng không được ghi trả 5 hai lần chỉ vì thao tác cập nhật được lặp.

Sau lần thay đổi, bảng đối chiếu phải giải thích được 25 chiếc ban đầu thành 20 chuẩn bị giao và 5 đã trả về. Chưa có căn cứ để gọi cả 25 là “đã giao”.

### 5.3. Thay tuyến cần đánh giá nội dung, không chỉ tên tuyến

Phân biệt:

- Đổi cách đi giữa cùng điểm đi/đến.
- Thêm hoặc bỏ điểm dừng.
- Đổi điểm nhận của khách.
- Đổi chuỗi chặng hoặc đơn vị thực hiện.

Mỗi kiểu có thể ảnh hưởng khác nhau đến thời gian, công suất, điều kiện dịch vụ hoặc giá. Hồ sơ thử phải cho biết yếu tố nào thực sự đổi.

Bộ dữ liệu TM-08 không cung cấp quãng đường, tốc độ hoặc tọa độ. Vì vậy, khi mô phỏng đổi tuyến, người học lập danh sách thông tin cần bổ sung và kiểm tra việc không phát hành phương án thiếu căn cứ. Không tính ra một ETA mới rồi trình bày như kết quả định tuyến của SAP.

Một tuyến mới có thể khả thi về tải nhưng không đáp ứng lịch. Khi đó cần ghi ngoại lệ, phương án bổ sung và người chịu trách nhiệm xử lý; không lặng lẽ dời giờ hẹn khách để xóa dấu trễ.

### 5.4. Thay lịch phải giữ cả lịch cũ lẫn lịch đã duyệt

Đối với FO-82:

- Hẹn đầu: 10/06 11:00.
- Khách duyệt đổi lúc 10/06 09:00.
- Hẹn mới: 11/06 11:00.
- Thực tế khách nhận: 11/06 11:20.

Bằng chứng phê duyệt lịch mới phải tồn tại độc lập với việc nhân viên sửa trường giờ hẹn. Việc sửa giờ không tự chứng minh đã có sự đồng ý của khách.

Khi gửi lại công việc sau đổi lịch, kiểm tra nhà vận tải đang thấy ngày 11/06, không phải bản cũ ngày 10/06. Nếu phản hồi đồng ý cho bản ngày 10/06 tới muộn, không dùng nó để tự hoàn tất nhận chuyến cho ngày 11/06. Người điều phối phải đối chiếu và xử lý chênh lệch nội dung theo quy trình đã cấu hình.

## 6. Nhà vận tải từ chối: giữ nguyên sự thật về hàng và công suất

### 6.1. Biến thể 30 kg và 25 kg

Đây là hai đơn độc lập, cùng tuyến, một xe chỉ chở được 50 kg:

~~~text
Nhu cầu vận chuyển = 30 + 25 = 55 kg
Khả năng một xe   = 50 kg
Phần vượt         = 5 kg
~~~

Không được tạo một chuyến 55 kg rồi lấy phản hồi “đồng ý” làm lý do bỏ qua giới hạn xe.

Trong biến thể nhà vận tải từ chối chuyến thứ hai:

- Theo dõi phương án đã có cho 30 kg với trạng thái thực tế của riêng nó.
- Giữ 25 kg còn lại ở danh sách chờ phân công.
- Không mặc định 30 kg đã xuất chỉ vì 25 kg bị từ chối.
- Ghi lý do từ chối, thời điểm và tham chiếu đề nghị.
- Chọn lại nhà vận tải hoặc công suất khác theo quyền được cấp.
- Cập nhật thời gian dự kiến của phần 25 kg; chưa có dữ liệu thì ghi chưa xác nhận.
- Không đổi lượng đơn khách từ 25 thành 20 để “vừa xe” khi chưa được chấp thuận.

Kiểm soát tổng theo từng mốc:

| Mốc | Đã có phương án vận tải hợp lệ | Chưa có phương án | Tổng nhu cầu |
|---|---:|---:|---:|
| Chỉ phương án 30 kg còn hợp lệ | 30 kg | 25 kg | 55 kg |
| Chưa có bằng chứng nhận chuyến cho cả hai | 0 kg | 55 kg | 55 kg |
| Hai phương án riêng đều hợp lệ | 55 kg trên các phương án riêng | 0 kg | 55 kg |

“Có phương án hợp lệ” không phải “đã xuất” hoặc “đã giao”. Với mỗi mốc, vẫn phải giữ các cột thực hiện riêng.

### 6.2. Đổi nhà vận tải không được tạo hai chủ nhận cùng việc

Trước khi phân cho bên mới, kiểm tra đề nghị gửi bên cũ đã được xử lý thế nào:

- Bị từ chối dứt điểm, đã hết hiệu lực hay đang chờ phản hồi?
- Đã gửi thông báo dừng/hủy cần thiết chưa?
- Có phản hồi muộn nào có thể tới sau quyết định phân công mới?
- Kho có đang làm theo một bản chỉ dẫn cũ không?
- Các tham chiếu sự kiện và hồ sơ cước đã gắn với đúng bên thực hiện chưa?

Hủy tender, hủy đề nghị nhận chuyến và hủy freight order là các thao tác có phạm vi khác nhau. Chọn đúng thao tác được luồng thử hỗ trợ; không xóa delivery hoặc đơn bán chỉ vì một nhà vận tải không nhận.

Nếu đã phát sinh vận chuyển thực tế, không khôi phục hồ sơ như thể xe chưa từng chạy. Cần ghi ngoại lệ và phối hợp quy trình điều chỉnh được phép, giữ nguyên bằng chứng đã xảy ra.

## 7. Kiểm chứng mốc thực hiện và thông điệp đến muộn

### 7.1. Sự kiện phải gắn đúng chuyến và đúng điểm dừng

Một bản ghi sự kiện tối thiểu cần trả lời:

| Nội dung | Ví dụ trong bài |
|---|---|
| Đối tượng | FO-82, kèm tham chiếu DL-82 khi liên quan |
| Phạm vi | Điểm đi hay điểm nhận; cấp nào được cấu hình |
| Loại sự kiện | Xuất/rời kho hoặc khách nhận |
| Thời điểm xảy ra | 11/06 08:30 hoặc 11/06 11:20 |
| Thời điểm nhận vào hệ thống | Có thể muộn hơn, phải ghi riêng |
| Nguồn | Kho, nhà vận tải hoặc bằng chứng tiếp nhận |
| Khóa đối chiếu | Tham chiếu đủ để nhận diện cùng một sự kiện |
| Kết quả xử lý | Đã áp dụng, lặp, chờ xác minh hoặc lỗi |

SAP quản lý handling execution status dựa trên sự kiện; event profile quy định các sự kiện và thứ tự, gồm mốc bắt buộc hoặc tùy chọn. Vì thế, bài thử phải đối chiếu với profile thật, không tự đánh dấu mọi mốc là bắt buộc. [SAP Help: Execution of Freight Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/e8ac530638b3495dbe44e947a3324e38.html).

Không coi phiếu xuất kho đương nhiên là mọi loại sự kiện TM. Ghi rõ ánh xạ được triển khai và kiểm tra đúng tầng chịu trách nhiệm sinh sự kiện.

### 7.2. Giờ nghiệp vụ khác giờ tiếp nhận thông điệp

Phiếu DL-82:

~~~text
Xuất thực tế:            11/06 08:30
ERP nhận phiếu xuất:     12/06 07:30
Độ trễ ghi nhận:         23 giờ
Khách nhận hàng:         11/06 11:20
~~~

Hồ sơ có thể cho thấy bằng chứng khách nhận đến trước khi ERP đã tiếp nhận đủ phiếu xuất. Trường hợp này cần đối chiếu theo tham chiếu và thời điểm thực, không tự đổi giờ xuất sang ngày 12/06 để làm trình tự trên màn hình trông đẹp hơn.

Trong môi trường thử, quy định cách giữ hoặc xử lý sự kiện thiếu tiền nhiệm. Kết quả chấp nhận được phải giữ bằng chứng và cho biết ngoại lệ đã được giải quyết thế nào. Không yêu cầu mọi cài đặt SAP tự xử lý giống nhau mà không kiểm tra cấu hình.

### 7.3. Phản hồi lặp và sự kiện lặp là hai phép thử khác nhau

- Phản hồi xác nhận lặp có thể làm sai người nhận công việc hoặc khôi phục nhầm trạng thái cũ.
- Sự kiện xuất/lấy hàng lặp có thể làm sai lượng hoặc sinh hồ sơ thực hiện trùng.
- Phiếu trả lặp có thể làm tăng tồn hoặc tạo thêm chứng từ giảm.

Bài thử phải lưu tham chiếu gốc và kết quả cuối. Một log báo “đã nhận hai thông điệp” không có nghĩa nghiệp vụ được ghi hai lần. Ngược lại, nhìn tổng lượng không đổi chưa đủ kết luận nếu hệ thống đã tạo thêm một chuyến rỗng hoặc một chỉ dẫn vận tải thứ hai.

Cơ chế khóa, đối chiếu và xử lý lặp phải được đánh giá tại tầng thực tế chịu trách nhiệm. Không mặc định mọi bản tin SAP có cùng một khóa chống trùng.

## 8. Bộ đề thực hành

### 8.1. Cách nộp bằng chứng

Thực hiện trên môi trường thử được cấp hoặc dùng bảng mô phỏng. Với từng ca, ghi:

- Tiền điều kiện và dữ liệu đã khôi phục.
- Các trường cấu hình có ảnh hưởng.
- Thao tác hoặc thông điệp đầu vào.
- Nội dung đang có hiệu lực trước/sau.
- Trạng thái nghiệp vụ và trạng thái truyền nhận tách riêng.
- Đối chiếu lượng, thời điểm và tài liệu nguồn.
- Kết luận đạt/không đạt/chưa kiểm thử cùng lý do.

Đánh dấu rõ thao tác nào đã chạy và phần nào chỉ đọc tài liệu. Không ghi “PASS SAP” cho một phép tính trên bảng.

### 8.2. Ca T1 — Gửi nhưng chưa có phản hồi

Dùng FO-81, tải 50 kg. Phát hành đề nghị theo luồng môi trường hỗ trợ. Chỉ cung cấp bằng chứng hệ thống đã tiếp nhận việc gửi, chưa có phản hồi nghiệp vụ.

Yêu cầu: xác định điều gì đã biết, điều gì chưa biết, ai xử lý bước tiếp và bằng chứng nào còn thiếu. Không tự thêm giờ chấp nhận vào nhật ký.

### 8.3. Ca T2 — Đổi lịch FO-82 khi công việc cũ đã gửi

Lập bản công việc theo hẹn đầu, sau đó áp dụng phê duyệt đổi lịch lúc 10/06 09:00. Cho phản hồi của bản cũ tới sau thay đổi.

Yêu cầu: so hai nội dung, giải thích phản hồi nào có thể dùng, chỉ ra các bước cần thiết trước khi coi bản ngày 11/06 đã được nhận.

### 8.4. Ca T3 — Nhà vận tải từ chối phần 25 kg

Dùng biến thể hai đơn 30 kg và 25 kg, xe 50 kg. Giữ phương án 30 kg đã được chấp nhận trong bản thử; bên được mời từ chối chuyến thứ hai.

Yêu cầu: chứng minh bảo toàn tổng nhu cầu; chỉ ra phần còn mở; đề xuất cách phân công lại mà không tạo chuyến 55 kg hoặc giả định hàng đã xuất.

### 8.5. Ca T4 — Giảm 25 xuống 20 trước xuất

Dùng biến thể độc lập đã lấy 25, khách giảm còn 20 trước xuất. Mô phỏng cập nhật lặp một lần.

Yêu cầu: lập bảng kho–delivery–TM, kiểm tra 5 chiếc được trả đúng một lần, xác nhận cũ được đánh giá lại và lượng cuối được phép xuất không còn 25.

### 8.6. Ca T5 — Đổi tuyến nhưng thiếu dữ kiện định thời gian

Giữ tải và điểm đầu/cuối, đề nghị đổi đường đi. Không bổ sung dữ liệu quãng đường hoặc thời gian chạy.

Yêu cầu: chỉ ra điều gì có thể xác minh ngay, thông tin nào còn thiếu và vì sao chưa được cam kết một ETA tính toán. Nếu môi trường có máy định tuyến, tách kết quả thực chạy khỏi dữ liệu gốc của bài.

### 8.7. Ca T6 — Đến muộn, đến lặp và chênh lệch đồng hồ

Dùng các giờ FO-82 đã cho. Gửi phiếu DL-82 tới ERP lúc 12/06 07:30, rồi phát lại cùng phiếu. Đối chiếu cả tác vụ lấy 25 đã từng gửi lại.

Yêu cầu: tính độ trễ ghi nhận, kiểm tra lượng không tăng thêm và giải thích việc tách giờ nhận hàng khỏi giờ ERP nhận phiếu.

### 8.8. Ca T7 — Đối chiếu toàn ca chính

Dùng lại đúng ca chính sau khi khôi phục các biến thể. Lập bảng hai chuyến và bảng tồn sau RT-08. Đánh giá đúng hẹn theo lịch được duyệt gần nhất, đồng thời giữ chỉ số so với lịch gốc của FO-82.

Yêu cầu: không tạo thêm FO vì phiếu về muộn; không đổi tải đã giao ra thành tải sau khi khách trả.

## 9. Phần tự đối chiếu

Chỉ đọc phần này sau khi đã hoàn tất bộ đề và lưu bảng của mình.

### T1: Gửi không phải nhận chuyến

Có thể kết luận đề nghị đã qua một mốc truyền nhận theo bằng chứng có được. Chưa đủ kết luận nhà vận tải đã nhận công việc, đã tới kho hoặc đã giao hàng. Cần kiểm tra phản hồi/điều kiện nhận chuyến đúng luồng và trạng thái hiện hành.

Nếu phải thử hết hạn, cần cấu hình hoặc quy ước hạn cụ thể trong hồ sơ thử. TM-08 không cho sẵn thời hạn đó.

### T2: Không dùng bản cũ thay bản đã đổi lịch

Bản ngày 10/06 và bản ngày 11/06 khác nội dung dịch vụ. Phản hồi gắn bản cũ phải được đối chiếu và xử lý theo chính sách thay đổi, không tự coi là đồng ý lịch mới. Cần lưu phê duyệt khách lúc 10/06 09:00, nội dung gửi cập nhật và bằng chứng xử lý với nhà vận tải.

Không được xóa hẹn đầu hoặc phê duyệt để báo cáo chỉ còn một ngày thuận lợi.

### T3: Giữ 25 kg còn mở

30 kg có phương án hợp lệ; 25 kg chờ phân công; tổng vẫn 55 kg. Tình trạng xuất/giao của 30 kg chưa được chứng minh chỉ từ xác nhận chuyến. Một xe 50 kg không được nhận cả 55 kg.

Phản hồi từ chối không làm nhu cầu 25 kg biến mất. Nếu không có bên thay thế, báo chưa xác nhận phương án và dự kiến, không ghi đã giao.

### T4: Bảo toàn lượng trước xuất

~~~text
25 chiếc đã lấy = 20 chiếc chuẩn bị giao + 5 chiếc trả về A02
~~~

Phát lại cập nhật không trả thêm 5. Phải đối chiếu nguồn, kho và TM. Ca này không có RT-08; trả về do giảm trước xuất khác với khách trả sau khi đã giao.

### T5: Không tạo thời gian từ dữ kiện không có

Có thể kiểm tra tải hiện có, nội dung tuyến đã thay và trạng thái phê duyệt. Chưa thể tính một giờ đến mới từ TM-08. Kết quả của công cụ định tuyến, nếu thực chạy, phải có đầu vào, phiên bản và bằng chứng riêng.

### T6: Hai thước đo thời gian khác nhau

~~~text
Độ trễ ERP nhận DL-82
= 12/06 07:30 − 11/06 08:30
= 23 giờ

Trễ giao theo lịch mới
= 11/06 11:20 − 11/06 11:00
= 20 phút
~~~

Không cộng 23 giờ vào mức trễ giao. Phiếu và tác vụ phát lại không tạo lần xuất hoặc chuyến mới. Sự kiện phải giữ đúng đối tượng và thời điểm thực tế.

### T7: Kết quả ca chính

| Chỉ tiêu | Kết quả cần giải thích |
|---|---|
| FO-81 | Chở ra 50 kg, đúng giới hạn xe |
| FO-82 | Chở ra 25 kg, không thành 20 kg vì RT-08 |
| Tổng giao ra | 75 chiếc/75 kg qua hai chuyến |
| FO-81 so lịch đã duyệt | Sớm 10 phút |
| FO-82 so lịch đã duyệt | Trễ 20 phút |
| FO-82 so lịch đầu | Trễ 24 giờ 20 phút |
| Độ trễ ERP nhận phiếu DL-81 | 5 phút |
| Độ trễ ERP nhận phiếu DL-82 | 23 giờ |

Tồn cuối sau trả hàng:

| Vị trí | Kiện | Số chiếc L8 |
|---|---|---:|
| A01 | HU-81 | 10 |
| A02 | HU-82 | 15 |
| A02 | HU-RT08 | 5 |
| **Tổng** | Ba kiện riêng | **30** |

Đối chiếu: 100 nhập − 75 xuất + 5 trả = 30. Không gộp kiện trả vào HU-82 để che mất lịch sử.

Nếu xem cước để kiểm tra ranh giới hồ sơ, ca chính chỉ chấp nhận 1.100.000 đồng sau điều chỉnh phụ phí bị lặp, hạch toán chi phí bán hàng và chưa chi. Không tăng số chuyến để hợp thức hóa khoản đòi 1.150.000. Việc nhận tender cũng không thay cho nghiệm thu và đối chiếu cước.

## 10. Checklist nghiệm thu và các lỗi cần bắt

### 10.1. Checklist tối thiểu

- [ ] Ghi rõ luồng tender/xác nhận, phiên bản SAP và phạm vi mô phỏng.
- [ ] Nhận diện được nội dung đã gửi và nội dung hiện hành.
- [ ] Phản hồi gắn đúng nhà vận tải, chứng từ và điều kiện công việc.
- [ ] Tách lỗi truyền nhận, hết hạn và từ chối nghiệp vụ.
- [ ] Đổi lượng/tuyến/lịch có đánh giá ảnh hưởng và bằng chứng phê duyệt cần thiết.
- [ ] Phần 25 kg chưa được nhận vẫn còn mở trong biến thể thiếu xe.
- [ ] Không có chuyến 55 kg trên xe 50 kg.
- [ ] Chỉ dẫn cũ không tiếp tục điều khiển kho sau khi đã mất hiệu lực.
- [ ] Sự kiện có đối tượng, điểm dừng, giờ thực và giờ tiếp nhận riêng.
- [ ] Sự kiện lặp không tăng lượng, tạo chuyến hoặc chỉ dẫn thứ hai.
- [ ] Báo cáo giao đúng hẹn dùng lịch khách đã duyệt, vẫn truy được lịch gốc.
- [ ] Kết luận chỉ nói điều đã có bằng chứng, không đánh đồng tài liệu với tích hợp đã chạy.

### 10.2. Mẫu ghi lỗi có thể tái hiện

~~~text
Tình huống:
Nội dung công việc trước thay đổi:
Thay đổi và phê duyệt:
Phản hồi/sự kiện đầu vào:
Đối tượng và tham chiếu:
Kỳ vọng:
Kết quả quan sát:
Ảnh hưởng đến phần hàng còn mở:
Ảnh hưởng đến lượng, giờ và chứng từ:
Bằng chứng đính kèm:
Phạm vi đã chạy / chưa chạy:
~~~

Ví dụ lỗi cần bắt: bản FO-82 đang hẹn ngày 11/06 nhưng phản hồi bản ngày 10/06 làm hệ thống coi công việc mới đã được xác nhận mà không có đối chiếu. Khi ghi lỗi, đính kèm hai nội dung và tham chiếu phản hồi; không chỉ chụp một ô trạng thái màu xanh.

Một hồ sơ tốt giải thích được **ai nhận việc gì, theo điều kiện nào, phần nào chưa được đáp ứng và mốc nào đã thật sự xảy ra**. Đó là tiêu chuẩn thực dụng để kiểm chứng tender và thực hiện vận tải khi kế hoạch thay đổi.
