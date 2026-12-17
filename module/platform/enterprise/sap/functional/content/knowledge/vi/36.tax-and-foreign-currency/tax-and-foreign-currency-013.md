# Thử tệp thanh toán VND có một dòng bị trả lại và xác nhận trạng thái sau khi gửi bù

## 1. Kết quả cần đạt

Một tệp được ngân hàng nhận không có nghĩa mọi khoản trong tệp đã được chi. Khi một dòng bị từ chối và một dòng chưa có phản hồi, gửi lại cả tệp có thể tạo khoản thanh toán trùng. Bài này dùng dữ liệu giả lập để kiểm tra trọn vòng từ đề nghị thanh toán, duyệt lô, nhận phản hồi đến đối chiếu sao kê và công nợ.

Sau bài học, người học có thể:

- Phân biệt xác nhận nhận tệp, kết quả xử lý từng lệnh, dòng sao kê và trạng thái kế toán.
- Truy một lệnh thanh toán từ lô qua hóa đơn, đối tác và tham chiếu gốc.
- Giữ lệnh mất phản hồi ở trạng thái chưa xác định, thay vì coi đó là thất bại để gửi lại.
- Xử lý đúng một dòng bị từ chối bằng lần gửi bù có phê duyệt riêng.
- Chứng minh rằng thông báo lặp không làm tăng số lần chi, số tiền chi hoặc số hóa đơn.
- Đưa ra kết luận nghiệm thu dựa trên bằng chứng của từng dòng, không chỉ màu trạng thái của lô.

Đây là bài thực hành của SAP Functional: cấu hình và kiểm chứng quy trình, đối chiếu chứng từ và bút toán, xác định sai lệch. Không phải hướng dẫn chuyển tiền thật, không yêu cầu kết nối ngân hàng và không dùng số tài khoản thật.

## 2. Phạm vi, giả định và giới hạn hệ thống

### 2.1. Nhánh PAY-08 trong tình huống TM-08

Công ty giả lập TM01 dùng VND, giờ Việt Nam, tháng 06/2026. Bài này chỉ theo dõi nhánh thanh toán PAY-08 ngày 18/06. Thuế, chiết khấu và chênh lệch tỷ giá của ca chính bằng 0.

Không nhập các khoản dưới đây vào lô PAY-08:

- Khoản thu khách hàng RC-08 là giao dịch thu, không phải một dòng của lô chi.
- Cước bán trả VC-02 có số kiểm soát riêng, không nằm trong hai lệnh đang thử.
- Biến thể thuế giả lập 10%, giao dịch IC-08 và bảng vốn lưu động là các ca độc lập.
- Không tạo khoản chênh lệch ngoại tệ chỉ vì bài nằm trong chương “Thuế và ngoại tệ”.

Mục đích là kiểm chứng hành vi của một lô VND có hai lệnh, không phải thiết lập thuế hoặc tính toán tỷ giá. Các số tiền là dữ liệu học tập, không phải căn cứ kế toán hay thuế cho giao dịch thực tế.

### 2.2. Chọn đúng khả năng của hệ thống thử

Tùy phiên bản SAP, phạm vi triển khai và cấu hình, quy trình có thể sử dụng quản lý thanh toán tự động, Bank Communication Management, giao tiếp tệp hoặc một kênh tích hợp được phê duyệt. Bài không giả định rằng mọi hệ thống đều có cùng ứng dụng, nhãn trạng thái hoặc định dạng tệp.

Trước khi thực hành, ghi lại:

| Thông tin | Cần xác nhận |
|---|---|
| Sản phẩm và phiên bản | SAP S/4HANA Public Edition, Private Edition hoặc hệ thống khác đang dùng trong phòng lab |
| Phạm vi thanh toán | Có thành phần quản lý lô, phê duyệt và xử lý phản hồi nào |
| Định dạng xuất | Định dạng thử được hỗ trợ, phiên bản và quy tắc kiểm tra |
| Phản hồi đầu vào | Cấp tệp, cấp nhóm hay cấp từng giao dịch |
| Sao kê | Cách nhập giả lập, cách nhận diện dòng và quy tắc đối chiếu |
| Kế toán | Thời điểm ghi chứng từ thanh toán, cơ chế tài khoản trung gian và xử lý lệnh bị từ chối |
| Quyền hạn | Ai lập, ai sửa, ai duyệt, ai đối chiếu và ai được xem dữ liệu nhạy cảm |

Không chọn pain.001 hoặc một định dạng nội địa chỉ vì đồng tiền là VND. Định dạng thật còn phụ thuộc hợp đồng kết nối, ngân hàng, phương thức thanh toán và cấu hình. Mẫu bảng trong bài chỉ là dữ liệu kiểm thử logic.

Tài liệu SAP mô tả khả năng quản lý lô, theo dõi trạng thái và xử lý ngân hàng trong phạm vi Bank Communication Management. Khi áp dụng vào phòng lab, cần đối chiếu đúng phiên bản và chức năng đã kích hoạt, thay vì suy từ một ảnh giao diện. [SAP Help: Bank Communication Management](https://help.sap.com/docs/SAP_ERP/3eb91abaa20c4dc696ab706d9d50cb74/3f7ad0531d8b4208e10000000a174cb4.html)

## 3. Dữ liệu đầu vào của PAY-08

### 3.1. Các nghĩa vụ phải trả

| Đối tác | Hóa đơn | Giá trị VND | Ý nghĩa |
|---|---|---:|---|
| NCC-08 | IV-81 | 6.000.000 | Hóa đơn đợt nhận hàng đầu |
| NCC-08 | IV-82 | 4.000.000 | Hóa đơn đợt nhận hàng sau |
| VC-01 | IN-08 | 1.000.000 | Hóa đơn cước mua |
| **Tổng** | **3 hóa đơn** | **11.000.000** | **Nguồn đối chiếu của lô** |

Một lệnh có thể thanh toán nhiều hóa đơn. Vì vậy, ba hóa đơn không đồng nghĩa ba lệnh chuyển tiền.

Hồ sơ NCC-08 từng có yêu cầu đổi ngân hàng bị bác. Theo tình huống, kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06 và tiếp tục dùng tài khoản cũ đã xác minh. Trước khi lập lô ngày 18/06, người thử phải chứng minh rằng điều kiện thanh toán đã được giải quyết đúng thẩm quyền. Không tự gỡ khóa chỉ để làm bài chạy qua.

### 3.2. Hai lệnh trong lô ban đầu

| Lô | Lệnh | Người thụ hưởng | Hóa đơn được tham chiếu | Số tiền VND |
|---|---|---|---|---:|
| PAY-08 | P1 | NCC-08 | IV-81 và IV-82 | 10.000.000 |
| PAY-08 | P2 | VC-01 | IN-08 | 1.000.000 |
| **PAY-08** | **2 lệnh** | **2 đối tác** | **3 hóa đơn** | **11.000.000** |

NV-LAP lập lô. NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt trước khi gửi. Đây là hai vai trò khác nhau trong bài.

Phải giữ các cấp định danh riêng:

- Mã lô PAY-08 xác định gói gửi ban đầu.
- Mã lệnh P1 hoặc P2 xác định khoản chi bên trong.
- Mã hóa đơn xác định nghĩa vụ phải trả.
- Mã phản hồi hoặc dòng sao kê xác định một bằng chứng đầu vào.
- Mã lần gửi bù P2R xác định lần thử mới, có liên kết về P2.

Không dùng số tiền làm khóa duy nhất. Hai khoản có cùng số tiền vẫn có thể khác đối tác, hóa đơn hoặc ngày thực hiện.

## 4. Đọc đúng các loại bằng chứng

Có ít nhất bốn lớp thông tin cần phân biệt:

| Lớp | Câu hỏi được trả lời | Không được tự suy ra |
|---|---|---|
| Duyệt nội bộ | Người có thẩm quyền đã cho phép gửi dữ liệu nào? | Ngân hàng đã thực hiện |
| Nhận tệp | Bên nhận đã nhận thông điệp nào? | Mọi dòng đã được chấp nhận |
| Kết quả từng lệnh | Lệnh đang chờ, bị từ chối hay đã có kết quả? | Công nợ đã đối chiếu đúng |
| Sao kê và kế toán | Có dòng tiền nào, được khớp với chứng từ nào? | Mọi trạng thái giao diện đều tự cập nhật đồng thời |

Trong mô hình trao đổi ISO 20022, báo cáo trạng thái thanh toán và sao kê là các loại thông điệp khác nhau. Tài liệu SAP phân biệt phản hồi thanh toán với bước đối chiếu các khoản ghi nợ trên sao kê. Do đó, một ACK không thay thế bằng chứng ghi nợ và một màn hình báo “đã gửi” không thay thế việc đối chiếu công nợ. [SAP Learning: Approving Payment Batches and Transmitting Files via Bank Communication Management](https://learning.sap.com/courses/applying-business-processes-in-treasury-and-working-capital-management/approving-payment-batches-and-transmitting-files-via-bank-communication-management_d17123fc-1fd9-4d72-b17d-4aecfac3098c)

Trong bài này, các nhãn “chờ kết quả”, “bị từ chối”, “đã đối chiếu” là trạng thái nghiệp vụ của bảng kiểm thử. Khi ghi nhận kết quả SAP, thêm cột tên trạng thái thật và bằng chứng. Không khẳng định đây là bộ nhãn chuẩn chung của SAP.

## 5. Chuẩn bị môi trường thử và dữ liệu tệp

### 5.1. Điều kiện an toàn

Chỉ thực hiện trên hệ thống thử được phép và dùng dữ liệu giả lập:

1. Không có kênh tự động chuyển tệp thử sang ngân hàng thật.
2. Không chứa thông tin tài khoản thật, khóa ký, chứng thư hoặc thông tin đăng nhập.
3. Cơ chế nhập phản hồi và sao kê được xác nhận là mô phỏng.
4. Có điểm khôi phục dữ liệu để chạy độc lập từng biến thể.
5. Các vai trò thử không có quyền chi tiền thực tế.
6. Hồ sơ bằng chứng không để lộ dữ liệu ngân hàng của doanh nghiệp.

Nếu không xác nhận được ranh giới mô phỏng, dừng phần thao tác và chỉ làm bài trên bảng dữ liệu. Một tệp có tên “test” nhưng được gửi qua kênh sản xuất vẫn có thể gây hậu quả thật.

### 5.2. Mẫu biểu diễn logic

Bảng dưới biểu diễn bảy nhóm thông tin tối thiểu, không phải định dạng ngân hàng được chứng nhận:

```text
BatchId;PaymentId;BeneficiaryRef;InvoiceRefs;Amount;Currency;OriginalPaymentRef
PAY-08;P1;NCC-08;IV-81|IV-82;10000000;VND;
PAY-08;P2;VC-01;IN-08;1000000;VND;
```

Mã NCC-08 và VC-01 chỉ là tham chiếu đối tác giả lập. Tệp này không có số tài khoản hoặc thông tin định tuyến thực tế. Hai trường tham chiếu gốc để trống vì đây là lần gửi ban đầu.

Sai mã thụ hưởng của P2 được cài trong bộ mô phỏng theo quy tắc đã ghi trước. Người thử phải lưu giá trị thử trước và sau sửa ở khu vực được phép, nhưng không tự nhận rằng tình huống đã cung cấp một mã ngân hàng cụ thể.

Mẫu gửi bù chỉ có một dòng:

```text
BatchId;PaymentId;BeneficiaryRef;InvoiceRefs;Amount;Currency;OriginalPaymentRef
PAY-08R;P2R;VC-01;IN-08;1000000;VND;P2
```

Trong dữ liệu gửi thực của phòng lab, mã thụ hưởng của VC-01 phải là mã thử đã sửa và xác minh. Danh tính chủ nợ, hóa đơn và số tiền không thay đổi chỉ vì sửa mã. Không sửa tệp đã gửi để biến lịch sử P2 thành một lệnh “đúng từ đầu”.

### 5.3. Kiểm tra trước khi duyệt

| Kiểm tra | Kết quả mong muốn |
|---|---|
| Đồng tiền | Hai dòng đều là VND |
| Tổng dòng | Hai lệnh, không phải ba |
| Tổng tiền | 11.000.000 |
| Phân bổ P1 | IV-81 6.000.000 cộng IV-82 4.000.000 |
| Phân bổ P2 | IN-08 1.000.000 |
| Người lập và người duyệt | NV-LAP khác NV-DUYET |
| Tính nhất quán | Tệp được duyệt chính là tệp được gửi |
| Trạng thái khóa | Điều kiện thanh toán được xử lý đúng thẩm quyền |
| Dấu vết | Có mã lô, thời điểm, phiên bản dữ liệu và kết quả duyệt |

Lưu dấu vân tay tệp nếu công cụ thử hỗ trợ. Đây là cách phát hiện thay đổi sau duyệt, không phải bằng chứng ngân hàng đã chi tiền. Sửa số tiền, người thụ hưởng hoặc nội dung lệnh sau duyệt phải đi lại luồng phê duyệt phù hợp; không giữ nguyên kết quả duyệt của nội dung cũ.

## 6. Dòng thời gian chuẩn cần tái hiện

Tất cả mốc dưới đây thuộc ngày 18/06/2026, giờ Việt Nam.

| Giờ | Bằng chứng | Diễn biến |
|---|---|---|
| Trước gửi | Lô PAY-08 được duyệt | NV-DUYET xác nhận hai lệnh tổng 11.000.000 |
| 09:00 | ACK-08 | Xác nhận đã nhận tệp; hai dòng còn chờ kết quả |
| 09:03 | Phản hồi mô phỏng | P1 mất phản hồi; P2 bị trả vì sai mã thụ hưởng |
| 09:10 | BK-81 | Ghi nợ 10.000.000 cho P1 |
| 10:00 | Lô PAY-08R | Sửa mã VC-01, duyệt riêng P2R tham chiếu P2 |
| 10:15 | BK-82 | Ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại |

Mất phản hồi P1 không phải bằng chứng từ chối. Tương tự, thông báo lặp BK-82 không phải một khoản chi mới.

## 7. Bước A: duyệt và ghi nhận lần gửi ban đầu

NV-LAP đối chiếu ba hóa đơn với hai lệnh. NV-DUYET kiểm tra người thụ hưởng, điều kiện thanh toán và tổng tiền, sau đó duyệt phiên bản lô sẽ được gửi.

Trong mô phỏng, ghi lại:

- PAY-08 có đúng P1 và P2.
- Số tiền lô đúng 11.000.000 VND.
- P1 gắn với cả IV-81 và IV-82.
- P2 gắn với IN-08.
- Nội dung duyệt khớp nội dung giao cho bộ mô phỏng.
- Mã gửi và thời điểm gửi được lưu mà không thay thế mã lệnh.

Nếu tệp không đạt kiểm tra định dạng của phòng lab, không ghi trạng thái “đã nhận bởi ngân hàng”. Lỗi tạo tệp, lỗi truyền và lỗi xử lý nghiệp vụ là ba vị trí lỗi khác nhau, cần bằng chứng riêng.

## 8. Bước B: xử lý ACK-08 và mất phản hồi của P1

### 8.1. Tại 09:00

Nhận ACK-08 và liên kết với PAY-08. Kết quả đúng:

- Có bằng chứng nhận tệp.
- Chưa có bằng chứng ghi nợ cho P1 hoặc P2.
- Chưa kết luận cả hai lệnh đã thành công.
- Không giảm số dư tiền thực tế trong bảng đối chiếu chỉ dựa trên ACK.

Nếu hệ thống đã tạo bút toán thanh toán ở một bước sớm hơn theo cấu hình, vẫn phải phân biệt bút toán nội bộ đó với việc ngân hàng đã ghi nợ. Không xóa bút toán chỉ vì ACK chưa thể hiện kết quả thực hiện.

### 8.2. Tại 09:03

Ghi P1 là “chưa xác định kết quả cuối”. Lưu thời điểm và thông tin phản hồi thiếu. Không gán “thất bại” chỉ vì hết thời gian chờ của kết nối.

Đối với P1:

1. Giữ nguyên mã gốc và tham chiếu PAY-08.
2. Tra cứu trên bộ mô phỏng theo mã gốc.
3. Kiểm tra nhật ký tiếp nhận, phản hồi và dòng sao kê liên quan.
4. Không tạo P1R và không gửi lại PAY-08.
5. Nếu vẫn chưa đủ bằng chứng, mở ngoại lệ cần xác minh, không tự đóng thành công.

“Chưa biết” là một kết quả nghiệp vụ hợp lệ khi thông tin chưa đủ. Nó giúp ngăn việc biến sự cố truyền thông thành khoản chi trùng.

## 9. Bước C: nhận BK-81 và đối chiếu P1

Tại 09:10, BK-81 ghi nợ 10.000.000 cho P1. Bằng chứng phải liên kết được:

```text
BK-81 → P1 → PAY-08 → NCC-08
                    → IV-81: 6.000.000
                    → IV-82: 4.000.000
```

Thực hiện đối chiếu trên dữ liệu thử:

- Xác nhận BK-81 là dòng ghi nợ, không phải báo cáo lỗi.
- Khớp VND, số tiền và tham chiếu lệnh P1.
- Xác nhận chỉ có một dòng ghi nợ thực tế cho khoản này.
- Kiểm tra phân bổ đủ hai hóa đơn, không chỉ khớp tổng tiền.
- Ghi chứng từ thanh toán và chứng từ đối chiếu liên quan theo cấu hình.
- Nếu khoản mục đã được xóa công nợ ở bước tạo thanh toán, không thực hiện xóa công nợ lần hai; đối chiếu bước sao kê và tài khoản trung gian còn lại.

Không bắt buộc màn hình lô phải chuyển ngay sang một nhãn cụ thể để thừa nhận BK-81 là bằng chứng. Ngược lại, cũng không sửa nhãn thủ công để che một đối chiếu chưa hoàn tất.

Tại mốc này, tổng ghi nợ duy nhất đã có bằng chứng là 10.000.000. Nghĩa vụ IN-08 chưa được thanh toán thành công, vẫn cần xử lý theo nhánh P2.

## 10. Bước D: xử lý dòng P2 bị trả lại

P2 bị từ chối vì sai mã thụ hưởng. Việc đầu tiên là phân biệt lỗi này với các trường hợp sau:

| Trường hợp | Cách hiểu |
|---|---|
| P2 có thông báo từ chối rõ ràng | Có căn cứ xử lý lần thử thất bại của P2 |
| P1 không có phản hồi | Không đủ căn cứ coi là thất bại |
| ACK chỉ nhận tệp | Không phải chấp thuận toàn bộ lệnh |
| Lỗi nhập phản hồi vào SAP | Chưa chắc ngân hàng từ chối giao dịch |
| Thông báo không khớp lệnh gốc | Phải xử lý ngoại lệ, không gắn tùy tiện |

Giữ lịch sử P2 và lý do từ chối. Không xóa dòng lỗi khỏi PAY-08 để làm báo cáo trông như chưa từng xảy ra.

### 10.1. Công nợ IN-08 sau từ chối

Kết quả nghiệp vụ cần bảo đảm: IN-08 còn là nghĩa vụ phải trả, không có khoản chi thành công tương ứng với P2.

Cách biểu diễn trên SAP tùy luồng kế toán:

- Nếu trước đó chưa xóa khoản mục IN-08, nó tiếp tục ở trạng thái mở.
- Nếu payment run đã tạo chứng từ và xóa công nợ trước phản hồi ngân hàng, phải dùng quy trình xử lý lệnh bị từ chối được hỗ trợ để khôi phục hoặc điều chỉnh trạng thái phù hợp.
- Không tự tạo lại hóa đơn IN-08 để làm nó “mở trở lại”.
- Không tự đảo mọi chứng từ của cả PAY-08 vì P1 đã có bằng chứng ghi nợ.
- Ghi rõ chứng từ bị điều chỉnh, nguyên nhân, người thực hiện và quan hệ với P2.

SAP có chức năng xử lý phản hồi từ chối thanh toán, nhưng ứng dụng và tác động phải được xác nhận theo phạm vi triển khai. Không sao chép một thao tác từ hướng dẫn của hệ thống khác vào dữ liệu đang thử. [SAP Help: Process Payment Rejections](https://help.sap.com/docs/SAP_S4HANA_CLOUD/359dc44d8b954b4fa6d8a160ef68be82/05b8d4ac4e174553aec0fe3e8a0c5a30.html)

### 10.2. Sửa dữ liệu thụ hưởng

Người có quyền kiểm tra và sửa mã thụ hưởng VC-01 trong dữ liệu thử. Lưu giá trị thử trước, giá trị thử sau và bằng chứng xác minh, không dùng tài khoản thật.

Sửa mã thụ hưởng không tạo một chủ nợ mới và không tạo nghĩa vụ phải trả mới. Vẫn là VC-01, hóa đơn IN-08, số tiền 1.000.000 VND. Nếu bộ mô phỏng cần một mã thay thế cụ thể, mã đó phải được ghi vào kế hoạch thử trước khi chạy, không được trình bày như dữ kiện có sẵn của TM-08.

## 11. Bước E: duyệt riêng và gửi bù P2R

Tại 10:00, tạo lô PAY-08R chỉ chứa P2R. Các quan hệ bắt buộc:

```text
PAY-08R
└─ P2R: VC-01, IN-08, 1.000.000 VND
   └─ thay lần thử bị từ chối P2 trong PAY-08
```

Kiểm tra trước gửi:

| Thuộc tính | Giá trị hoặc điều kiện |
|---|---|
| Số dòng PAY-08R | 1 |
| Số tiền | 1.000.000 VND |
| Tham chiếu lệnh gốc | P2 |
| Nghĩa vụ phải trả | IN-08 gốc, không có bản sao |
| Dữ liệu thụ hưởng | Mã thử đã sửa và xác minh |
| Phê duyệt | Kết quả duyệt mới cho đúng dữ liệu gửi bù |
| P1 | Không xuất hiện |
| PAY-08 ban đầu | Được giữ nguyên trong lịch sử |

Phê duyệt PAY-08 không tự động là phê duyệt mọi thay đổi của PAY-08R. Bài yêu cầu lưu bằng chứng duyệt lô bù trước khi gửi.

Tổng số tiền trên hai tệp đã gửi là 12.000.000, do P2 xuất hiện ở lần đầu và P2R xuất hiện ở lần bù. Đây là tổng giá trị yêu cầu qua các lần thử, không phải số tiền thực chi. Không dùng chỉ tiêu này để kết luận đã chi thừa 1.000.000.

Ngược lại, việc tổng tệp gửi là 12.000.000 cũng không cho phép bỏ qua kiểm soát trùng. Phải chứng minh P2 bị từ chối không có dòng ghi nợ và khoản IN-08 chỉ được thanh toán thành công một lần.

## 12. Bước F: nhận BK-82 và thông báo lặp

Tại 10:15, BK-82 ghi nợ 1.000.000 cho P2R. Cùng thông báo được gửi lại. Lần nhận đầu phải tạo hoặc khớp đúng một dòng nghiệp vụ, lần nhận sau chỉ ghi nhận đã thấy thông điệp lặp.

Quan hệ đối chiếu:

```text
BK-82 → P2R → PAY-08R → IN-08 → VC-01
          └─ lần thay thế P2 bị từ chối
```

### 12.1. Kiểm tra chống xử lý trùng

Không chỉ kiểm tra tên tệp. Một thông điệp có thể được chuyển lại với tên tệp khác. Cũng không chỉ kiểm tra số tiền vì những khoản chi hợp lệ khác có thể cùng giá trị.

Trong thiết kế kiểm thử, nhận diện duy nhất dựa trên khóa ngân hàng và ngữ cảnh tài khoản/sao kê phù hợp mà cấu hình hỗ trợ. Đối với dữ liệu minh họa này, BK-82 là định danh bằng chứng duy nhất; khi áp dụng trên SAP phải ghi rõ trường thực tế được dùng.

Lưu ít nhất:

- Mã thông điệp nhận và định danh dòng sao kê.
- Tham chiếu ngân hàng hoặc tham chiếu lệnh được sử dụng để khớp.
- Số tiền, VND và chiều ghi nợ.
- Liên kết tới P2R và IN-08.
- Thời điểm tiếp nhận lần đầu và lần lặp.
- Kết quả xử lý lần đầu và lý do bỏ qua hoặc chặn lần lặp.
- Chứng từ kế toán được tạo, nếu có, cùng kiểm tra không sinh bản thứ hai.

Nếu phần mềm chỉ từ chối toàn bộ tệp trùng nhưng không kiểm soát lặp từng dòng, cần ghi rõ phạm vi đó. Không suy rằng “không lỗi ở lần nhập thứ hai” đồng nghĩa chống trùng thành công; có thể phần mềm đã ghi thêm dữ liệu mà giao diện chưa phản ánh.

### 12.2. Kết quả cuối nhánh

Sau khi đối chiếu hoàn tất:

- BK-81 là một dòng ghi nợ 10.000.000.
- BK-82 là một dòng ghi nợ 1.000.000.
- P2 cũ vẫn có lịch sử bị từ chối.
- P2R có kết quả đối chiếu thành công với IN-08.
- Thông báo BK-82 lặp không tạo thêm khoản chi hoặc chứng từ đối chiếu.
- Tổng nghĩa vụ IV-81, IV-82, IN-08 được thanh toán là 11.000.000.
- Không còn nghĩa vụ chưa thanh toán cho ba hóa đơn này; không tuyên bố mọi công nợ của công ty đều bằng 0.

## 13. Đối chiếu kế toán mà không ghi trùng chi phí

Ba hóa đơn đã phản ánh nghĩa vụ phải trả trong dữ liệu nguồn. Thanh toán là giải quyết nghĩa vụ đó, không phải nhập lại hóa đơn hoặc ghi thêm chi phí mua hàng.

Có thể trình bày hai lớp kế toán giản lược:

| Lớp | Nội dung cần kiểm tra | Không làm |
|---|---|---|
| Nghĩa vụ phải trả | Các hóa đơn gốc và việc thanh toán/xóa công nợ của chúng | Tạo lại IN-08 khi P2 bị trả |
| Dòng tiền và trung gian | Chứng từ thanh toán, tài khoản trung gian và sao kê khớp nhau | Ghi giảm tiền lần nữa chỉ vì nhận lại BK-82 |

Nếu luồng cấu hình dùng tài khoản thanh toán trung gian, kiểm tra khoản liên quan đến P1 và P2R được giải trình tới sao kê. Nếu mô phỏng sử dụng mô hình trực tiếp, ghi rõ giả định đó. Không đồng nhất một sơ đồ kế toán mẫu với cấu hình chuẩn cho mọi SAP.

Số kiểm soát của nhánh:

```text
Nghĩa vụ ban đầu = 6.000.000 + 4.000.000 + 1.000.000 = 11.000.000
Ghi nợ ngân hàng duy nhất = 10.000.000 + 1.000.000 = 11.000.000
Chênh lệch chưa giải thích cuối nhánh = 0
Số hóa đơn gốc = 3
Số lệnh từng được gửi = 3: P1, P2, P2R
Số khoản chi thành công duy nhất = 2: P1, P2R
```

Không cộng P2 và P2R thành hai lần thanh toán thành công. Không cộng 11.000.000 vào chi phí mua hàng một lần nữa sau khi đã hạch toán hóa đơn.

Công ty có số dư tiền đầu kỳ và các giao dịch khác trong ca TM-08. Chỉ với nhánh PAY-08, kết luận đúng là dòng tiền ra 11.000.000. Không suy số dư tiền cuối công ty bằng 9.000.000 hoặc 17.000.000 nếu chưa nêu đã đưa những giao dịch khác vào phạm vi nào.

## 14. Bảng trạng thái đa chiều

Dùng bảng này để tổng hợp sau mỗi mốc, điền bằng chứng thật của phòng lab bên cạnh:

| Mốc | P1 | P2 | P2R | Tổng ghi nợ duy nhất có bằng chứng |
|---|---|---|---|---:|
| Sau duyệt, trước ACK | Được duyệt/chờ kết quả | Được duyệt/chờ kết quả | Chưa có | 0 |
| 09:00 | Có ACK tệp, chờ kết quả | Có ACK tệp, chờ kết quả | Chưa có | 0 |
| 09:03 | Chưa xác định kết quả cuối | Bị từ chối | Chưa có | 0 |
| 09:10 | Có BK-81, đối chiếu P1 | Bị từ chối, IN-08 cần thanh toán | Chưa có | 10.000.000 |
| 10:00 | Giữ nguyên | Giữ lịch sử từ chối | Đã duyệt gửi bù | 10.000.000 |
| 10:15 sau xử lý lần đầu | Đã đối chiếu | Giữ lịch sử từ chối | Có BK-82, đối chiếu IN-08 | 11.000.000 |
| 10:15 sau thông báo lặp | Không thay đổi | Không thay đổi | Không sinh lần chi thứ hai | 11.000.000 |

Cột tổng dựa vào bằng chứng ghi nợ của tình huống, không phải suy từ trạng thái phê duyệt hay từ thời điểm SAP tạo chứng từ.

Nếu Monitor Payments còn hiển thị trạng thái cũ trong khi sao kê đã được xử lý, trước tiên kiểm tra liên kết và cấu hình cập nhật trạng thái. SAP có ghi nhận trường hợp trạng thái lô không cập nhật như mong đợi vì cơ chế diễn giải sao kê. Không dùng một nhãn đơn lẻ làm căn cứ gửi lại tiền. [SAP KBA 3136803: Payment Batch Status not updating from Sent to Bank to Completed](https://userapps.support.sap.com/sap/support/knowledge/en/3136803)

## 15. Ma trận kiểm thử và tiêu chí đạt

Mỗi biến thể phải khôi phục từ điểm dữ liệu đã xác định. Không để kết quả của một phép thử lỗi cộng thêm vào ca chuẩn.

| Mã | Tác động thử | Kết quả cần quan sát |
|---|---|---|
| T01 | Lập PAY-08 đúng dữ liệu | Hai lệnh, ba hóa đơn, tổng 11.000.000 |
| T02 | NV-LAP thử tự duyệt | Bị chặn theo phân tách vai trò đã thiết lập |
| T03 | Sửa dữ liệu sau duyệt | Nội dung mới không được gửi bằng duyệt cũ |
| T04 | Nhận ACK-08 | Chỉ ghi nhận nhận tệp, chưa coi mọi lệnh đã chi |
| T05 | P1 mất phản hồi | Không sinh P1R, không gửi lại cả lô |
| T06 | Nhận BK-81 | Một khoản ghi nợ 10.000.000, truy đủ IV-81 và IV-82 |
| T07 | P2 bị từ chối | Lưu lý do và lịch sử; IN-08 còn nghĩa vụ phải trả |
| T08 | Tạo PAY-08R có cả P1 | Bị chặn trước gửi, vì P1 không thuộc phạm vi bù |
| T09 | PAY-08R đúng | Một P2R, 1.000.000, tham chiếu P2, phê duyệt mới |
| T10 | P2R không tham chiếu P2 | Không đạt yêu cầu truy vết của bài |
| T11 | Nhận BK-82 lần đầu | Khớp một lần với P2R và IN-08 |
| T12 | Gửi lại cùng BK-82 | Không tăng số dòng nghiệp vụ, số tiền hoặc chứng từ |
| T13 | Giả lập phản hồi không khớp lệnh | Giữ ngoại lệ, không gắn theo số tiền tùy tiện |
| T14 | Phản hồi cũ đến sau phản hồi mới | Không làm lùi trạng thái đã có bằng chứng mạnh hơn nếu chưa có sự kiện nghiệp vụ mới |
| T15 | Trạng thái lô chưa đổi nhưng sao kê có đủ | Kiểm tra cấu hình và liên kết, không tạo khoản chi mới |
| T16 | Đối chiếu cuối nhánh | Hai dòng ghi nợ duy nhất, tổng 11.000.000, ba hóa đơn được giải quyết |

T14 là biến thể độc lập về thông điệp đến muộn, không bổ sung một giao dịch mới vào nhật ký chuẩn. Nếu bộ mô phỏng tạo một sự kiện hoàn trả tiền thực sự sau ghi nợ, đó là tình huống khác: phải xử lý như một nghiệp vụ mới có bằng chứng, không gộp vào “thông báo lặp”.

Đánh dấu “không kiểm thử được” nếu hệ thống thử không có chức năng cần quan sát. Không thay bằng “đạt” chỉ vì đọc được tài liệu mô tả.

## 16. Bài thực hành tự giải

Chưa đọc phần tự đối chiếu ở mục 17. Dùng dữ liệu ba hóa đơn, hai lệnh và dòng thời gian ở trên.

### Nhiệm vụ 1: lập hồ sơ lần gửi đầu

Lập bảng liên kết lô, lệnh, đối tác, hóa đơn và số tiền. Chứng minh tổng đúng trước khi duyệt. Ghi vai trò lập, vai trò duyệt và cách xác định phiên bản dữ liệu được duyệt.

### Nhiệm vụ 2: ra quyết định tại 09:03

Viết riêng quyết định cho P1 và P2. Nêu thông tin nào đã biết, thông tin nào chưa biết, bằng chứng cần tìm tiếp và hành động bị cấm vì có thể gây chi trùng.

### Nhiệm vụ 3: dựng lần gửi bù

Tạo bảng logic PAY-08R. Chỉ ra trường thay đổi, trường giữ nguyên, mối quan hệ với P2 và bằng chứng duyệt mới. Giải thích vì sao không tạo lại hóa đơn IN-08.

### Nhiệm vụ 4: kiểm tra BK-82 lặp

Mô tả phép thử nhập cùng thông báo hai lần. Ghi số dòng ngân hàng, số tiền ghi nợ, số chứng từ kế toán và trạng thái hóa đơn trước/sau lần nhập lặp.

### Nhiệm vụ 5: nghiệm thu và trình bày ngoại lệ

Viết kết luận ngắn gồm phạm vi, hai khoản chi thành công, một lần thử bị từ chối, tổng tiền và điều kiện đóng nhánh. Nếu màn hình lô không chuyển sang “hoàn tất”, nêu cách xác minh mà không tự gửi lại tiền.

## 17. Tự đối chiếu kết quả

### 17.1. Kết quả nhiệm vụ 1

PAY-08 chứa P1 thanh toán IV-81 cộng IV-82 cho NCC-08, tổng 10.000.000; P2 thanh toán IN-08 cho VC-01, số tiền 1.000.000. Hai lệnh liên quan ba hóa đơn, tổng 11.000.000. NV-LAP lập và NV-DUYET duyệt phiên bản gửi đi.

Nếu bảng có ba lệnh do tách P1 theo hai hóa đơn, người học đã thay đổi dữ liệu của đề, dù tổng tiền có thể vẫn đúng.

### 17.2. Kết quả nhiệm vụ 2

P1 chưa xác định kết quả cuối tại 09:03. Phải tra cứu theo mã gốc, không tạo lệnh thay thế chỉ vì timeout. BK-81 lúc 09:10 mới cung cấp bằng chứng ghi nợ 10.000.000.

P2 có phản hồi bị từ chối vì sai mã thụ hưởng. Lưu phản hồi, xử lý trạng thái kế toán theo cấu hình để IN-08 vẫn có thể được thanh toán, sửa dữ liệu có kiểm soát. Không gửi lại PAY-08 và không đảo cả phần P1.

### 17.3. Kết quả nhiệm vụ 3

PAY-08R chỉ có P2R, 1.000.000 VND, tham chiếu P2, vẫn gắn VC-01 và IN-08. Mã thụ hưởng thử được sửa, có kiểm tra và phê duyệt mới trước khi gửi tại 10:00. Lịch sử P2 bị từ chối được giữ nguyên.

Không có hóa đơn mới. Tổng nghĩa vụ phải trả vẫn là 11.000.000, không tăng thành 12.000.000 vì có một lần gửi bù.

### 17.4. Kết quả nhiệm vụ 4

Sau BK-82 lần đầu, có hai dòng ghi nợ duy nhất: BK-81 và BK-82, tổng 11.000.000. Sau thông báo BK-82 lặp, các số này giữ nguyên. Không có lần xóa IN-08, bút toán ngân hàng hoặc khoản chi thứ hai do thông báo lặp.

Chỉ tiêu “ba thông báo tiếp nhận” không có nghĩa ba dòng ghi nợ. Nhật ký kỹ thuật có thể ghi cả lần nhận lặp, trong khi sổ nghiệp vụ chỉ ghi một giao dịch của BK-82.

### 17.5. Kết quả nhiệm vụ 5

Có thể kết luận: “Nhánh PAY-08 đã đối chiếu P1 10.000.000 và P2R 1.000.000 với hai dòng sao kê duy nhất; P2 lưu lịch sử bị từ chối; IV-81, IV-82 và IN-08 được giải quyết đúng một lần; không tăng tiền chi khi nhận lại BK-82.”

Kết luận này chỉ được dùng khi có bằng chứng thực hành tương ứng. Nếu mới dựng bảng và đọc tài liệu, ghi “đã đối chiếu logic trên dữ liệu giả lập”, không ghi “SAP đã chạy đạt” hoặc “ngân hàng đã chuyển thành công”.

## 18. Hồ sơ bằng chứng và điều kiện đóng nhánh

Hồ sơ tối thiểu nên liên kết được các mục sau trong phạm vi dữ liệu giả lập:

- Danh sách ba hóa đơn và trạng thái trước thử.
- Lô PAY-08 cùng phiên bản dữ liệu và duyệt NV-DUYET.
- ACK-08 và giới hạn ý nghĩa của xác nhận nhận tệp.
- Ngoại lệ mất phản hồi P1 và quyết định không gửi lại.
- Phản hồi P2 bị từ chối cùng lý do.
- BK-81 và quan hệ tới hai hóa đơn NCC-08.
- Dữ liệu sửa mã VC-01, kết quả xác minh và phê duyệt PAY-08R.
- Liên kết P2R tới P2 và IN-08.
- BK-82, nhật ký nhận lặp và kết quả chống xử lý trùng.
- Đối chiếu công nợ, khoản trung gian liên quan và tổng dòng tiền ra.
- Những bước chỉ mô phỏng, những bước thực sự chạy trên hệ thống thử và phần chưa kiểm tra.

Đóng nhánh khi các bằng chứng nhất quán và mọi ngoại lệ liên quan đã được giải trình. Không đóng chỉ vì ACK thành công; không mở lệnh chi mới chỉ vì nhãn lô chưa cập nhật.

Nguyên tắc cốt lõi: **gửi bù đúng lần thử bị từ chối, giữ lịch sử, truy theo tham chiếu gốc và kiểm chứng số tiền thực chi từ bằng chứng duy nhất.** VND hay ngoại tệ đều cần các kiểm soát này; riêng bài PAY-08 không phát sinh tính thuế hoặc tỷ giá.
