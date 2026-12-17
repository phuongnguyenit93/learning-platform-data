---
chapters:
  - "Quản lý dự án SAP PS"
lessons:
  - "Phân biệt thời điểm lập hóa đơn với ghi nhận doanh thu theo hợp đồng và giải pháp áp dụng"
  - "Xác định sự kiện ghi nhận doanh thu theo loại hợp đồng, phương pháp và phạm vi giải pháp được kích hoạt"
  - "Truy phần đã nghiệm thu nhưng chưa lập hóa đơn từ dự án đến bút toán cuối kỳ"
  - "Đối chiếu doanh thu chưa lập hóa đơn khi chứng từ billing được tạo ở kỳ tiếp theo"
  - "Kiểm tra khoản điều chỉnh khi hóa đơn bị tranh chấp nhưng khối lượng nghiệm thu giữ nguyên"
  - "Xác minh quyền bảo hành theo số máy, duyệt dự toán sửa chữa và lập hóa đơn phần khách phải trả"
  - "Giải thích khoản lỗ trên lệnh sửa chữa khi hóa đơn đã đúng nhưng doanh nghiệp chịu chi phí vật tư bảo hành"
---
# DV-07 · Dự án dịch vụ qua hai kỳ

## Hợp đồng và quy tắc của bài tập

Hợp đồng HD-07 của KH-07 bằng VND, bỏ qua thuế. Dự án PS-07 có WBS-10 cho tư vấn và WBS-20 cho triển khai. Chốt tháng theo giờ Việt Nam. Chỉ giờ được duyệt và khách nghiệm thu mới được tính phí, đơn giá bán 1.000.000 đồng/giờ. Chi phí nội bộ 400.000 đồng cho mỗi giờ thực làm, kể cả giờ phải sửa hồ sơ. Chi hộ được khách duyệt thu lại đúng giá. Các khoản này là quy ước minh họa để thử báo cáo, không phải chính sách kế toán bắt buộc.

**Quy ước ghi nhận.** Trong tình huống này doanh thu phát sinh khi khách nghiệm thu. Hóa đơn được lập sau đó. Chi phí ghi ở tháng phát sinh, không vốn hóa. Tranh chấp giá không tự động đảo biên bản nghiệm thu. Chỉ điều chỉnh doanh thu khi hai bên ký giảm giá. Ghi rõ giải pháp và phương pháp dùng để mô phỏng nếu hệ thống không có chức năng tương ứng.

Báo giá BG-07 dự kiến 20 giờ. WBS-20 chỉ được nghiệm thu sau WBS-10. Trong bản sao lập kế hoạch, NV-07 có 8 giờ trống ngày 26/06 nhưng được xếp 8 giờ cho PS-07 và 3 giờ cho PS-08. Phải đổi lịch hoặc đổi người cho 3 giờ trùng trước khi chốt. Đề nghị thêm 2 giờ chưa được duyệt không nằm trong bảng giờ. Đối chứng riêng tiền công trước giảm giá nếu trả theo mốc 12 và 8 triệu hoặc trọn gói 19 triệu, chi hộ 600.000 tính riêng như nhau.

## Lịch giao dịch

| Ngày năm 2026 | Chứng từ | Dữ kiện |
|---|---|---|
| 25/06 | TS-10 | 12 giờ WBS-10, tất cả được duyệt. |
| 26/06 | TS-20 | 8 giờ WBS-20, 5 giờ được duyệt, 3 giờ bị trả về vì thiếu biên bản. |
| 28/06 | EX-07 | Chi hộ WBS-10 là 600.000 được thu lại, chi phí nội bộ WBS-20 là 400.000 tự chịu. |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ. Hoãn toàn bộ WBS-20. |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06. |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20, không khai thêm giờ làm hoặc chi phí. |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20. |
| 08/07 | PAY-07 | Khách trả 18.600.000, hết INV-10 và 6.000.000 của INV-20. Phần còn lại đang tranh chấp. |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20. Khoản chưa trả còn lại vẫn là phải thu. |

## Đối chiếu theo kỳ

Đơn vị triệu đồng. Doanh thu thuần và hóa đơn thuần đã trừ chứng từ giảm giá đúng kỳ.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa lập hóa đơn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Tháng 6 có 20 giờ làm, 17 giờ được duyệt nhưng chỉ 12 giờ đủ căn cứ ghi nhận doanh thu. Sang tháng 7, INV-10 chuyển khoản đã ghi nhận sang phải thu, không tạo thêm 12,6 triệu doanh thu. WBS-10 có chi phí 5,4 và doanh thu 12,6. WBS-20 có chi phí 3,6 và doanh thu sau giảm 7,5. Hai giá trị lãi gộp lần lượt là 7,2 và 3,9. Không cộng dồn hai số dư cuối kỳ.

## Phân biệt khác kỳ và thiếu dữ liệu

Dùng hai bản sao của sổ dịch vụ. Khóa đối chiếu gồm dự án PS-07, WBS-10, năm 2026, chứng từ và dòng. Nguồn đã ghi bút toán doanh thu REV-06/10 trị giá 12.600.000 lúc 17:00 ngày 30/06 theo AC-06. Ngày 02/07 lúc 09:00, INV-10/10 chuyển đúng 12.600.000 từ khoản chưa lập hóa đơn sang phải thu. Hai dòng có ngày hạch toán trùng ngày phát sinh nêu trên. Mỗi lượt lấy số chốt lúc 18:00 theo giờ Việt Nam.

| Bản sao | Lượt và ngày | Sự kiện | Dòng nguồn | Dòng ghi mới | Doanh thu tháng 6 tại đích |
|---|---|---|---:|---:|---:|
| Đủ | OK-1 ngày 30/06 | Nạp REV-06/10 | 1 | 1 | 12.600.000 |
| Đủ | OK-2 ngày 02/07 | Nạp INV-10/10 | 1 | 1 | 12.600.000 |
| Lỗi | ERR-1 ngày 30/06 | Dừng trước khi ghi REV-06/10 | 1 | 0 | 0 |
| Lỗi | ERR-2 ngày 02/07 | Chỉ nạp INV-10/10 | 1 | 1 | 0 |
| Lỗi | FIX-1 ngày 03/07 | Nạp bù REV-06/10 | 1 | 1 | 12.600.000 |
| Lỗi | FIX-2 ngày 03/07 | Đọc lại cùng khóa sau FIX-1 | 1 | 0 | 12.600.000 |

Cả hai bản đều có hóa đơn tháng 6 bằng 0. Bản đủ chỉ lệch kỳ giữa nghiệm thu và hóa đơn. Bản lỗi thiếu một dòng doanh thu dù hóa đơn đã về. Trước khi phát hành báo cáo, kiểm tra đủ hai khóa và doanh thu của INV-10/10 bằng 0. Không cộng hai bản sao hoặc đưa giao dịch của WBS-20 vào phép thử này.

## Biến thể kiểm soát WBS

Trước khi nghiệm thu dịch vụ thuê ngoài, dùng một bản sao của dự án để thử ngân sách, không cộng giao dịch thử vào bảng kết quả trên. Ngân sách WBS-20 là 10 triệu, thực chi 3,6 và cam kết mở 4. Quy tắc mẫu cảnh báo khi vượt 90% và chặn khi vượt 100%. Đơn bổ sung 2 triệu đưa mức sử dụng lên 96%, có cảnh báo. Thử lại từ trạng thái ban đầu với đơn 3 triệu thì mức dự kiến 106%, phải chặn.

Từ trạng thái ban đầu, nghiệm thu 1,5 triệu trên cam kết 4 triệu làm thực chi tăng lên 5,1 và cam kết còn 2,5. Khi đóng phần chưa thực hiện, giải phóng 2,5, số khả dụng là 4,9. Xác nhận không còn cam kết, xử lý giờ bị trả và kiểm tra quy tắc quyết toán theo đối tượng nhận được cấu hình. Trong bản sao tập hợp chi phí nội bộ, quy tắc mẫu chuyển 100% của 5,1 triệu về CC-20, số dư cần quyết toán về 0. Giữ theo dõi khoản phải thu còn mở độc lập với trạng thái kỹ thuật của dự án.

## Biến thể sửa chữa có bảo hành

Dùng hồ sơ SC-07 của KH-07, thiết bị TB-07, tách khỏi PS-07. Ngày 14/07, tiếp nhận yêu cầu lúc 08:00. Điều phối viên xác minh số máy, giao KTV-07 và giữ hai vật tư lúc 08:30. Trưởng dịch vụ duyệt phần bảo hành, khách duyệt báo giá 1.200.000 lúc 09:00. Chỉ khi có cả hai xác nhận mới phát hành lệnh. Kỹ thuật viên làm tại hiện trường từ 10:00 đến 12:00, khách ký nhận hai vật tư cùng 2 giờ công lúc 12:10. Trong nhánh khách chưa duyệt, giữ lệnh chờ và không xuất hóa đơn. VT-1 thuộc bảo hành có giá vốn 600.000, không thu của khách. VT-2 ngoài bảo hành có giá vốn 300.000, bán 500.000. Công sửa giá vốn 200.000 đồng/giờ, thu 350.000 đồng/giờ. Không có khoản bồi hoàn từ hãng. Nhân viên dịch vụ kiểm tra phạm vi bảo hành theo số máy và lập hóa đơn 1.200.000. Kế toán truy đủ chi phí 1.300.000 và giải thích khoản lỗ 100.000 dù hóa đơn đúng.
