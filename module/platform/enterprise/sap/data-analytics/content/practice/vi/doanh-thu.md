---
chapters:
  - "Đối soát lượt nạp"
  - "Dự án đối chiếu doanh thu"
lessons:
  - "Theo dõi chứng từ đảo xuất hiện sau lần nạp đầu"
  - "Thiết kế nạp lại có khóa để không nhân bản chứng từ"
  - "Khôi phục sau mất kết nối mà vẫn giữ được dấu vết nạp"
  - "Nghiệm thu nạp bù sau gián đoạn bằng số kiểm soát"
  - "Thử quyền bằng tài khoản thuộc hai công ty khác nhau"
  - "Kiểm tra người dùng không có bản ghi cấp quyền"
  - "Chạy lại tác vụ lỗi và xác minh dữ liệu không bị nhân đôi"
  - "Truy vết chênh lệch do chứng từ đảo hoặc điều chỉnh muộn"
  - "Nghiệm thu báo cáo doanh thu bằng chứng từ và số tổng từng công ty"
  - "Phát hiện lượt nạp thành công nhưng thiếu phạm vi dữ liệu"
  - "Đối chiếu chỉ tiêu từ báo cáo về nguồn trên bộ chứng từ nghiệm thu"
  - "Thực hiện kiểm thử quyền bằng tài khoản có phạm vi khác nhau"
  - "Nghiệm thu độ mới, lịch chạy và kịch bản nạp bù"
  - "Bảo vệ portfolio phân tích SAP bằng số kiểm soát theo công ty, ca thử quyền và nhật ký sửa dữ liệu"
---
# DT-06 · Tổng doanh thu khớp nhưng sai theo từng công ty

## Nguồn kiểm soát

Kỳ 06/2026, sổ 0L, múi giờ Việt Nam, đơn vị triệu đồng. Tất cả các dòng đã ghi sổ, cùng loại tiền VND, không có thuế hoặc chuyển đổi tỷ giá. Dấu âm của bản đảo đã nằm trong số tiền. Khóa dòng gồm hệ thống S1, mã công ty, năm tài chính 2026, số chứng từ và dòng. Chỉ tiêu mẫu là tổng giá trị có dấu của các dòng doanh thu theo ngày hạch toán. Không lọc bỏ riêng hóa đơn gốc khi đã cộng cả hai dòng gốc và đảo.

| Công ty | Chứng từ, dòng | Giờ ghi sổ ngày 30/06 | Tham chiếu | Giá trị | Lượt dự kiến |
|---|---|---|---|---:|---|
| A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30, loại nhầm dòng đảo vì quy tắc lọc dấu âm. L3 đọc sau 17:30 đến hết 18:00, bị bỏ qua khi tác vụ dừng. Mốc đối chiếu là 18:00. Các khoảng thời gian mô tả nhật ký thử, không thay thế cơ chế theo dõi delta của nguồn SAP thực tế. Trước khi sửa, đích chỉ có 61001/10. Giữ nhật ký từng lượt, phiên bản quy tắc và số dòng thực nạp.

## Bảng nghiệm thu

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích trừ nguồn | Đích sau nạp bù |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | −120 | 120 |
| Tổng | 4 | 120 | 120 | 0 | 120 |

Sửa điều kiện loại số âm và khôi phục L2, L3 theo cơ chế được nguồn hỗ trợ. Nạp đúng ba dòng thiếu. Nếu chỉ sửa L2 thì tổng tạm thời bằng 0, chưa được phát hành. Sau L3 có 4 khóa riêng biệt, tổng dương 240, tổng âm −120 và tổng ròng 120. Chạy lại cùng phạm vi phải giữ nguyên 4 dòng và từng số dư. Kiểm tra không nhân dòng khi nối bản đảo với hóa đơn gốc. Chỉ cập nhật mốc hoàn tất sau khi kiểm chứng đủ từng lượt.

## Quyền và bằng chứng

- U-A chỉ thấy hai dòng A và tổng 0. U-B chỉ thấy hai dòng B và tổng 120. U-AB thấy bốn dòng và tổng 120. U-0 không được xem chi tiết hoặc tổng hợp. Trước khi sửa, U-B không có dòng dữ liệu, khác với U-A sau sửa có hai dòng bù trừ.
- Thử số tổng, truy ngược, bộ lọc, xuất tệp và quyền trên kết nối thực tế. Tổng 120 của U-B không chứng minh người đó xem được công ty A. Không dùng kết quả của tài khoản quản trị để nghiệm thu quyền người dùng.
- Từ báo cáo lần theo bộ lọc, mô hình, nguồn CDS được phép dùng, khóa chứng từ và nhật ký nạp. Ghi mốc dữ liệu, số dòng, tổng có dấu, thời gian truy vấn và người xác nhận trước khi công bố. Trường hợp so kỳ hóa đơn với kỳ nghiệm thu dùng bộ dịch vụ riêng, không trộn vào ca thiếu dữ liệu này.

Người phụ trách nghiệp vụ ký công thức và số đúng theo công ty. Nhóm phát triển bàn giao khóa dòng cùng quy ước bản đảo. Nhóm phân tích lưu bằng chứng đối soát và thử quyền. Nhóm vận hành ghi thời điểm dừng, chạy bù, kiểm tra lịch kế tiếp và thời điểm công bố lại.
