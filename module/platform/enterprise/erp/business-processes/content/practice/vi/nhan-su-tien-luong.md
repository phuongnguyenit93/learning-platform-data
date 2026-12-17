---
lessons:
  - "Quản lý thông tin có hiệu lực theo thời gian và lịch sử thay đổi"
  - "Liên kết nhân viên với đơn vị, trung tâm chi phí và đối tượng tính chi phí"
  - "Tiếp nhận nhân viên và phối hợp cấp tài sản, tài khoản cùng quyền truy cập"
  - "Điều chuyển nhân viên giữa bộ phận hoặc pháp nhân và ảnh hưởng đến chi phí"
  - "Nghỉ việc, thu hồi quyền, hoàn trả tài sản và tất toán các khoản liên quan"
  - "Phân quyền dữ liệu nhân sự và kiểm soát truy cập thông tin cá nhân"
  - "Lịch làm việc, ca, ngày nghỉ và dữ liệu thời gian của nhân viên"
  - "Ghi nhận chấm công, làm thêm, nghỉ phép và phê duyệt ngoại lệ"
  - "Liên kết thời gian lao động với sản xuất, dự án hoặc trung tâm chi phí"
  - "Đầu vào tính lương gồm thông tin hợp đồng, thời gian, phụ cấp và khoản khấu trừ"
  - "Kiểm tra kết quả lương theo kỳ, nhân viên và biến động so với kỳ trước"
  - "Phê duyệt bảng lương trước khi ghi nhận nghĩa vụ và thực hiện chi trả"
  - "Phân bổ chi phí lương cùng các khoản liên quan theo chính sách áp dụng"
  - "Đối chiếu bảng lương, khoản phải trả, tệp thanh toán và sổ cái"
  - "Xử lý điều chỉnh hồi tố, truy lĩnh hoặc khoản lương chưa chi trả"
  - "Quản lý bảo mật, khóa kỳ lương và dấu vết thay đổi dữ liệu"
  - "Đối chiếu lương truy lĩnh với bảng công cũ khi nhân viên đã chuyển trung tâm chi phí"
  - "Theo dõi nhân viên từ tiếp nhận đến chấm công, chi phí lương và chi trả"
  - "Thực hành khóa sổ lương khi nhân viên chuyển bộ phận giữa kỳ và được duyệt bổ sung giờ làm thêm"
---
# HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm

## Dữ liệu dùng chung

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Các mức tiền, lịch công và cách hạch toán dưới đây chỉ dùng để kiểm thử. Bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Không dùng hồ sơ, tài khoản hay thông tin ngân hàng thật.

NV-07 vào làm ngày 01/07/2026 theo quyết định TD-07, mã đăng nhập U-07. Đơn vị A dùng trung tâm chi phí CC-A, đơn vị B dùng CC-B. Hai đơn vị thuộc cùng NS01. Quyết định DC-07 được duyệt ngày 13/07 và có hiệu lực từ 00:00 ngày 16/07. Hai khoảng hiệu lực không được hở hoặc chồng lên nhau.

| Khóa hồ sơ | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công. Nhập lại TD-07 hoặc DC-07 với cùng mã và nội dung vẫn chỉ có một nhân viên. Trong nhánh lỗi, hệ thống đích chưa có CC-B khi nhận DC-07. Ghi ngoại lệ MAP-07, chặn chốt lương cho hồ sơ này và không tự gán toàn bộ tháng về CC-A. Đồng bộ CC-B, gửi bù DC-07, chạy lại rồi đối chiếu hai khoảng ngày. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

## Bảng công và bảng lương đầu tiên

Lịch giả lập từ thứ Hai đến thứ Sáu, 8 giờ mỗi ngày. Giờ thường và phép có lương cùng giá 50.000 đồng/giờ. Giờ làm thêm đã duyệt trả trọn 75.000 đồng/giờ, nằm ngoài giờ thường. Ngày 09/07 nghỉ 8 giờ phép có lương, số dư phép đầu tháng 16 giờ, cuối tháng 8 giờ. Phụ cấp một lần 200.000 đồng tính cho B. Không có phụ cấp khác. Bảng sau là đầu vào đã duyệt lúc 18:00 ngày 31/07.

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

Chốt 184 giờ theo lịch, gồm 176 giờ thực làm trong ca và 8 giờ phép. Bốn giờ thêm của B diễn ra ngày 21/07. QL-A và QL-B đã duyệt phần của đơn vị mình trước khi khóa. Ngày 10/07, nhân viên nhận tạm ứng ADV-07 là 1.000.000 đồng. Số dư tạm ứng và lương phải trả đầu kỳ bằng 0. Người lập bảng lương PAY-LAP không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra, kế toán ghi sổ, thủ quỹ lập tệp và người được ủy quyền duyệt chi độc lập.

## Chứng từ và kết quả đối chiếu

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 10/07 | ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 31/07 | OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |
| 03/08 | BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả | Tiền gửi | 150.000 |

- Ngày 31/07, bảng L-07 ghi chi phí 9.700.000 đồng. Sau cấn trừ, tạm ứng bằng 0 và còn phải trả 8.700.000 đồng. Tệp CHI-07 có một dòng NV-07. Biên nhận tệp chưa đủ để tất toán. Chỉ đối chiếu khi có BK-07 ngày 03/08.
- Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm ngày 14/07. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố, không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A. Giữ nguyên L-07 đã khóa. Bảng RET-07 chỉ ghi phần chênh 150.000 đồng trong tháng 8 về CC-A theo ngày làm việc gốc. Người duyệt bác phương án chuyển khoản này sang CC-B.
- Tệp CHI-RET-07 có đúng một dòng 150.000 đồng. Phát lại OT-07 và thông báo BK-RET-07 không sinh bảng, chi phí hoặc khoản chi thứ hai. Sau 07/08, cả lương phải trả và tạm ứng đều bằng 0. Tổng hai tệp lương là 8.850.000 đồng. Cộng tiền tạm ứng đã chi thì tiền ra là 9.850.000 đồng.
- Báo cáo theo kỳ ghi sổ giữ tháng 7 ở 9.700.000 đồng và tháng 8 thêm 150.000 đồng. Báo cáo theo tháng làm việc sau hồi tố phân bổ 4.550.000 đồng cho CC-A và 5.300.000 đồng cho CC-B. Tổng hai cách nhìn trên cùng phạm vi đều là 9.850.000 đồng. Chỉ xét các chứng từ nêu trên, không tính bảng lương thường kỳ tháng 8.

## Thử quyền và báo cáo nhân sự

| Mốc thử | Quyền được giữ | Kết quả phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B, QL-B duyệt công B | U-07 ghi cho A, QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc phiếu OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07 hoặc tự duyệt tệp chi |
| 01/09 | Chỉ người có quyền lưu trữ được tra lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau khi nghỉ việc |

Trong nhánh kết thúc hợp đồng, quyết định TV-07 có hiệu lực từ 00:00 ngày 01/09. Thử riêng trên bản sao, không tính thêm lương. Khi điều chuyển, kiểm tra cả quyền kế thừa từ nhóm cũ. Cố ý giữ nhầm vai trò A trên bản sao để tái hiện lỗi, sau đó thu hồi đúng nguồn cấp và thử lại bằng phiên mới. Lưu mã yêu cầu, người thực hiện, thời gian và kết quả trước sau. Kiểm tra quyền trên từng ứng dụng theo phạm vi cấu hình thực tế. Không suy quyền ghi trên ứng dụng nghiệp vụ chỉ từ quyền xem hồ sơ HR.

Trong nhánh Fiori riêng, sau điều chuyển U-07 vẫn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc 08:10 ngày 16/07. Phiếu INC-07 cho thấy vai trò mới thiếu phạm vi B. Sau khi được duyệt và chỉnh đúng phạm vi, thử lại lúc 09:00 bằng phiên mới. Yêu cầu cho B thành công, yêu cầu cho A vẫn bị từ chối. Đính kèm cả hai kết quả trước khi kết luận vấn đề đã được xử lý.

Để kiểm tra số người, bổ sung 9 nhân viên nền ở A và 7 ở B không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử. Ngày 15/07 có 10 người tại A và 7 tại B. Ngày 16/07 và 31/07 có 9 tại A và 8 tại B. Tổng vẫn là 17 người khác nhau. Sau khi TV-07 có hiệu lực còn 16. Tài khoản BI-A chỉ thấy số người tổng hợp của A, BI-AB thấy cả hai đơn vị, BI-0 không thấy dữ liệu. Cả ba không được xem lương cá nhân qua chi tiết hoặc xuất tệp. Kiểm tra số liệu bằng tài khoản đúng vai trò.

## Bằng chứng cần nộp

ERP nghiệp vụ đối chiếu bảng công, tiền lương và sổ cái. ERP triển khai nộp nhật ký lỗi ánh xạ cùng biên bản thử lại. SAP Functional truy hai khoảng hiệu lực đến chứng từ chi phí. SAP Operations chứng minh quyền cũ đã bị thu hồi và giao dịch mới chạy được. SAP Data Analytics đối chiếu số người theo ngày với chi phí theo kỳ, kèm kết quả thử quyền.
