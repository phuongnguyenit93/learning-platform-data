---
chapters:
  - "Đối soát dữ liệu"
  - "Kế hoạch cutover"
  - "Quyết định go-live"
lessons:
  - "Số dư sổ cái và liên kết tới kỳ chuyển đổi"
  - "Công nợ phải thu, phải trả và tuổi nợ theo đối tượng"
  - "Tồn kho theo kho, vị trí, lô, serial, hạn dùng và giá trị khi áp dụng"
  - "Tài sản cố định cùng nguyên giá, hao mòn và giá trị còn lại"
  - "Ngăn ghi nhận lặp giao dịch đã được phản ánh trong số dư đầu kỳ"
  - "Thiết kế migration số dư, tồn kho và chứng từ mở có đối soát"
  - "Diễn tập cutover với lỗi nạp dữ liệu và quyết định go hoặc no-go"
---
# CD-09 · Diễn tập chuyển đổi và quyết định vận hành

## Phạm vi

Công ty CT09 dùng VND. Giờ Việt Nam, chốt nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các số dưới đây tính bằng triệu đồng. Dùng bộ số này để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước và sau chuyển đổi hệ thống. Hai phương án có công cụ và nhật ký riêng, không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử có bên Nợ gồm phải thu 130, tồn kho 60, nguyên giá 120 và tiền 40. Bên Có gồm hao mòn 30, phải trả 70 và vốn 250. Tổng mỗi bên 350. Dòng tài sản trong bảng nguồn thể hiện giá trị còn lại, không ghi thêm 90 vào sổ cái. Nếu nhập khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

## Lỗi cần tái hiện

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A. Vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Chênh lệch theo quy ước đích trừ nguồn là BP-A âm 30, BP-B dương 30. Khoản quá hạn thuộc sai khách hàng. Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

Giữ nhật ký R1. Đánh dấu hai dòng sai, sửa bảng ánh xạ và dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2. Không nạp chồng hai khoản mới. Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn. Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký. Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Còn 60 ở BP-A và 50 ở BP-B, tiền gửi tăng từ 40 lên 60. Loại giao dịch thử khỏi biên bản số dư lúc chốt.

## Đồng hồ diễn tập

| Giờ | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử. |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Mốc quyết định cuối là 22:45. Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng, chủ nghiệp vụ không ký số liệu R1, ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận. Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00.

## Bàn giao

Trưởng tài chính ký đối chiếu công nợ và sổ cái, trưởng kho ký lượng và giá trị, trưởng vận hành xác nhận thời gian cùng khả năng phục hồi. Ban chỉ đạo ký quyết định cuối. Lưu mã lượt chạy, thời điểm, khóa sai và đúng, báo cáo chênh lệch trước và sau, người thực hiện, người kiểm tra và quyết định. Theo dõi đơn OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại. Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.
