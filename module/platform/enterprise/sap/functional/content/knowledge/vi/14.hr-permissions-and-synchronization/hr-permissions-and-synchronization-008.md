# Thực hành kiểm chứng tuyển mới, điều chuyển và nghỉ việc xuyên hệ thống với các vai trò truy cập khác nhau

Bài thực hành dùng một nhân viên đi qua ba sự kiện: tuyển mới, điều chuyển giữa kỳ và nghỉ việc. Sau mỗi sự kiện, người học phải kiểm được cả dữ liệu ở hệ thống nhận lẫn hành vi của từng vai trò. Hồ sơ xuất hiện đúng chưa đủ nếu nhân viên vẫn ghi được cho đơn vị cũ; quyền cũ bị chặn cũng chưa đủ nếu phân công mới hoặc chi phí ở đích bị sai.

Tình huống HR-07 nối quyết định nhân sự, hai khoảng phân công, quyền trên ứng dụng, bảng công, lương và chứng từ chi phí. Nhánh nghỉ việc được thực hiện trên bản sao riêng. Mục tiêu là tạo một bộ bằng chứng có thể truy vết: **sự kiện nào, ảnh hưởng người nào, hiệu lực khi nào, được ghi ở đâu, ai được làm gì và ai phải bị từ chối**.

Các kết quả trong bài là kỳ vọng để kiểm thử. Bài không xác nhận đã thao tác trên tenant thật, không cung cấp tài khoản thật và không thay thế thiết kế quyền của môi trường được triển khai.

## 1. Kết quả cần nộp

Sau thực hành, bộ nộp cần cho phép người khác xác minh:

1. TD-07 chỉ tạo một NV-07 và nối đúng định danh qua các hệ thống.
2. DC-07 giữ A đến hết 15/07, bắt đầu B từ 00:00 ngày 16/07, không hở hoặc chồng.
3. Dữ liệu đúng không bị nhầm với quyền đúng: U-07 làm A ở 15/07, làm B từ 16/07 và không còn ghi A.
4. Nguồn cấp quyền A còn sót được tái hiện trên bản sao, xác định, thu hồi và kiểm lại bằng phiên mới.
5. MAP-07 được xử lý bằng dữ liệu chủ CC-B và phát lại có kiểm soát, không bằng cách đưa cả tháng về CC-A.
6. INC-07 được đóng bằng cặp kết quả B thành công/A bị từ chối sau sửa, cùng bằng chứng trước sửa.
7. OT-07 được xác nhận theo trách nhiệm lịch sử, RET-07 về CC-A, không sửa L-07 đã khóa hoặc tạo chi trả trùng.
8. TV-07 chặn U-07 từ 01/09 trên bản sao, đồng thời vai trò lưu trữ vẫn đọc lịch sử đúng phạm vi.
9. Báo cáo đúng số người theo ngày và đúng quyền BI; không lộ lương cá nhân qua chi tiết hoặc xuất tệp.

Một ca “thành công” phải có actor và dữ liệu đọc lại; một ca “bị từ chối” phải có lệnh thử hợp lệ và căn cứ cho loại từ chối. Không chỉ chụp menu hoặc thông báo chung rồi kết luận.

## 2. Bộ dữ liệu tự chứa HR-07

### 2.1. Phạm vi và giả định

Công ty giả lập NS01, giờ Việt Nam, tiền VND. Mức tiền và cách hạch toán chỉ dùng kiểm thử. Bỏ qua thuế, bảo hiểm và khoản ngoài đề. Không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật.

NV-07 vào làm ngày 01/07/2026 theo TD-07; login U-07. DC-07 được duyệt ngày 13/07, có hiệu lực từ 00:00 ngày 16/07. A và B cùng NS01.

| Phân công của đề | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Đây là **một nhân viên có hai bản ghi phân công**. Cùng TD-07/DC-07, cùng mã và nội dung, phát lại vẫn chỉ có một người và không tạo phân công thừa. NV-07/A và NV-07/B là nhãn của hai khoảng trong đề; chưa phải tuyên bố về assignment ID kỹ thuật của sản phẩm.

Mốc 31/08 là cuối khoảng B được cung cấp. Chỉ nhánh TV-07 có quyết định nghỉ việc hiệu lực 01/09; không suy thêm tình trạng của một nhánh khác sau 31/08 khi chưa có dữ kiện.

### 2.2. Quyền bắt buộc theo mốc

| Mốc | Phải làm được | Phải bị chặn |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi B; tự duyệt công; xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi A; QL-A sửa hồ sơ hiện tại NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07; tự duyệt tệp chi |
| 01/09, bản sao TV-07 | Vai trò lưu trữ tra lịch sử đúng scope | U-07 đăng nhập hoặc giao dịch sau nghỉ việc |

PAY-LAP lập bảng lương nhưng không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập.

Không tự gán quyền duyệt DC-07 cho QL-A/QL-B: đề chỉ nêu họ là người duyệt công. Người phê duyệt sự kiện tuyển/điều chuyển/nghỉ việc theo hệ thống phải được xác nhận từ cấu hình workflow đã duyệt của môi trường thử.

### 2.3. Nhánh dữ liệu và nhánh quyền cần tái hiện

**MAP-07:** đích chưa có CC-B khi nhận DC-07. Giữ chặn chốt lương NV-07, không gán toàn bộ tháng về CC-A. Đồng bộ CC-B, gửi bù DC-07, chạy lại và đối chiếu hai khoảng. Chỉ bỏ chặn sau khi HR và kế toán ký.

**Vai trò A còn sót:** cố ý giữ nhầm quyền A trên bản sao sau điều chuyển, tái hiện lỗi, thu hồi đúng nguồn cấp và thử lại bằng phiên mới. Lưu mã yêu cầu, actor, thời gian, kết quả trước/sau.

**INC-07:** lúc 08:10 ngày 16/07, U-07 vẫn thấy app Fiori nhưng thao tác B bị từ chối. Nguyên nhân đã cho là vai trò mới thiếu scope B. Sau sửa được duyệt, lúc 09:00 dùng phiên mới: B thành công, A vẫn bị chặn.

**TV-07:** nghỉ việc từ 00:00 ngày 01/09, thử riêng trên bản sao, không tính thêm lương. U-07 bị chặn; vai trò lưu trữ giữ truy cập lịch sử được phép.

Không cộng các nhánh lỗi vào cùng một trạng thái nếu làm mất khả năng xác định nguyên nhân. Mỗi bản sao hoặc lần chạy cần mã nhánh/run và baseline rõ.

### 2.4. Dữ kiện công, lương và chi phí

Lịch giả lập thứ Hai–thứ Sáu, 8 giờ/ngày. Giờ thường và phép có lương 50.000 đồng/giờ. OT đã duyệt trả trọn 75.000 đồng/giờ, ngoài giờ thường. Ngày 09/07 nghỉ 8 giờ phép; số dư 16 xuống 8 giờ. Phụ cấp một lần 200.000 thuộc B, không có phụ cấp khác.

Đầu vào đã duyệt lúc 18:00 ngày 31/07:

| Bảng công | CC | Giờ thường | Phép | OT | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |

184 giờ theo lịch = 176 giờ thực làm trong ca + 8 giờ phép; không cộng thêm 8 giờ phép lần nữa. Bốn giờ OT B vào 21/07. QL-A/QL-B duyệt phần đơn vị mình trước khóa.

| Ngày | Mã chứng từ | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 10/07 | ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 31/07 | OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |
| 03/08 | BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả | Tiền gửi | 150.000 |

L-07 là 9.700.000. Sau OFF-07, tạm ứng bằng 0 và phải trả còn 8.700.000. CHI-07 một dòng NV-07. Biên nhận tệp chưa đủ tất toán, phải có BK-07.

OT-07 là 2 giờ làm ngày 14/07 bị bỏ sót, QL-A xác nhận 05/08, HR duyệt 06/08. Giữ L-07 khóa, RET-07 chỉ ghi chênh 150.000 tháng 8 về CC-A. Bác phương án chuyển sang CC-B. CHI-RET-07 một dòng 150.000; replay OT-07 và BK-RET-07 không tạo bảng, chi phí hoặc khoản chi thứ hai.

Sau 07/08, lương phải trả và tạm ứng đều 0. Hai tệp lương 8.850.000; cộng ứng đã chi thành tiền ra 9.850.000. Theo kỳ ghi sổ: tháng 7 là 9.700.000, tháng 8 thêm 150.000. Theo tháng làm việc sau hồi tố: CC-A 4.550.000, CC-B 5.300.000, tổng 9.850.000. Không tính bảng lương thường kỳ tháng 8.

### 2.5. Dữ liệu đếm người

Thêm 9 nhân viên nền A và 7 nhân viên nền B, không đổi trong kỳ. Họ chỉ dùng headcount, không có lương trong ca.

| Mốc | A | B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 và 31/07 | 9 | 8 | 17 |
| Sau TV-07 trên bản sao | 9 | 7 | 16 |

BI-A chỉ tổng A, BI-AB cả A/B, BI-0 không dữ liệu. Cả ba không được xem lương cá nhân bằng drill/detail/export. Không cho nhóm nền vào payroll chỉ để làm tổng headcount khớp.

## 3. Chuẩn bị phòng thực hành

### 3.1. Map hệ thống trước khi chạy

Điền bảng sau cho môi trường thử. Không đặt mặc định rằng mọi phần đều nằm trong Employee Central.

| Lớp | Hệ thống/tenant/client thực tế | Đối tượng/ứng dụng | Actor đối chiếu | Chứng cứ cần có |
|---|---|---|---|---|
| Nguồn nhân sự | Cần điền | Person, employment, lịch sử sự kiện | HR có scope | Dữ liệu đã duyệt và hiệu lực |
| Time/workflow | Cần điền | Công, OT, yêu cầu | U-07, QL-A/B, HR | Request, bước, actor, trạng thái |
| Tích hợp | Cần điền | Job/message/confirmation | Vai trò hỗ trợ | Run và kết quả từng đối tượng |
| Master đích | Cần điền | Nhân viên, phân công, reference | Vai trò đọc được cấp | Readback khóa/trường/ngày |
| Fiori nghiệp vụ | Cần điền edition/release | App thực sự của INC-07 | U-07 | B được, A bị chặn |
| Payroll | Cần điền | L-07, RET-07 | PAY-LAP/PAY-DUYET | Kết quả và phân tách nhiệm vụ |
| Kế toán/chi | Cần điền | Chứng từ, file, bank proof | Vai trò tương ứng | Chi phí và trạng thái đối chiếu |
| Identity/truy cập | Cần điền | Account/session/provisioning | Quản trị được cấp | Grant, thu hồi và login |
| Báo cáo | Cần điền engine/source | Headcount, drill/export | BI-A/AB/0 | Số và scope đúng |

Nếu không có một sản phẩm/kênh trong triển khai, ghi căn cứ ngoài phạm vi; không tạo thêm module chỉ để khớp bảng. Nhưng không bỏ một app người dùng thực sự đang dùng vì đã kiểm ở HR.

### 3.2. Map mã nghiệp vụ với khóa kỹ thuật

| Mã trong ca | Ý nghĩa | Cần xác nhận trong môi trường |
|---|---|---|
| NV-07 | Người được kiểm | Person key nguồn và khóa đích |
| U-07 | Mã đăng nhập | Username/account, user/employment mapping nếu có |
| NV-07/A, NV-07/B | Hai khoảng phân công | History keys, effective dates, sequence hoặc tập record đích |
| TD-07/DC-07/TV-07 | Sự kiện nghiệp vụ | Event/reference và cơ chế chống trùng |
| QL-A/QL-B | Người duyệt công | Account và quan hệ xác định approver |
| CC-A/CC-B | Trung tâm chi phí | Mapping, context, hiệu lực ở đích |
| L-07/RET-07 | Bảng lương/chênh | Khóa kết quả payroll |
| Các mã JL/BK/CHI | Chứng từ/file của ca | Khóa đích và đường truy vết |

Tên vai trò HR, kế toán, thủ quỹ, duyệt chi, lưu trữ chưa được đề đặt account cụ thể. Map vào account thử được cấp, không tự viết chúng như tài khoản có sẵn.

Trong EC, person ID, user ID và username có mục đích khác nhau; không lấy login làm khóa người cho mọi bước. Xem [Differentiating Between Person ID, User ID, and User Name](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/differentiating-between-person-id-user-id-and-user-name-in-employee-central?locale=en-US&source=redirect).

### 3.3. Tách nhánh để giữ kết quả có thể giải thích

Có thể dùng các nhãn thực hành dưới đây; đây là nhãn tổ chức bài, không phải mã nghiệp vụ nguồn:

| Nhánh | Nội dung | Điều phải giữ |
|---|---|---|
| Chuỗi chuẩn | TD-07 → DC-07 → công/lương/hồi tố | Không cố ý để lỗi quyền/mapping |
| MAP-07 | Thiếu CC-B khi nhận DC-07 | Hold đến HR+kế toán xác nhận |
| Giữ quyền A | Cố ý giữ grant A sau DC-07 | Chỉ bản sao, có trước/sau |
| INC-07 | Thiếu scope B tại app Fiori | 08:10 lỗi, 09:00 phiên mới B được/A bị chặn |
| TV-07 | Nghỉ việc từ 01/09 | Bản sao độc lập, không thêm lương |

Có thể tách bằng bản sao, checkpoint hoặc cách tổ chức môi trường được quản lý. Không tự xóa dữ liệu để reset, không sửa giờ hệ thống thật, không tạo chi trả thật. Khi phục hồi baseline, dùng quy trình môi trường thử được cho phép và ghi run mới.

### 3.4. Tái hiện các ngày lịch sử một cách đúng nghĩa

As-of query trả dữ liệu có hiệu lực ở một ngày; nó không đưa quyền của tài khoản hiện tại trở về quá khứ.

Để kiểm quyền 15/07 và 16/07, chọn một trong các phương án có kiểm soát:

- Thu bằng chứng tại các mốc thực tế trong đợt thử.
- Dùng snapshot/copy có trạng thái dữ liệu và quyền tương ứng.
- Dùng cơ chế mô phỏng được giải pháp hỗ trợ và mô tả rõ giới hạn.

Ghi cả ngày nghiệp vụ, thời điểm thực thi và cách dựng trạng thái. Không thay bộ lọc ngày rồi viết “đã đăng nhập như quyền của ngày 15/07” nếu role hiện tại không thay đổi.

Nếu không tái hiện được một mốc, giữ ca ở CHƯA THỰC HIỆN/BLOCKED và nêu điều kiện còn thiếu. Không dựng bằng chứng PASS bằng dữ liệu kỳ vọng.

## 4. Ma trận actor và cách ghi một ca

### 4.1. Ma trận hành động theo trách nhiệm

| Actor/vai trò | Ca dương trong phạm vi | Ca âm bắt buộc hoặc theo thiết kế |
|---|---|---|
| U-07 | A ở 15/07; B từ 16/07 | B trước chuyển; A sau chuyển; tự duyệt; lương người khác |
| QL-A | Duyệt công A; xác nhận OT ngày 14/07 theo trách nhiệm lịch sử | Sửa current NV-07 sau chuyển |
| QL-B | Duyệt công B theo quan hệ và thời điểm | Không tự mở rộng sang công ngoài trách nhiệm |
| HR được cấp | Xử lý dữ liệu/sự kiện và duyệt OT-07 theo quyền cụ thể | Không mặc định có quyền chi tiền hoặc sửa mọi trường |
| Hỗ trợ tích hợp | Xem lỗi/phát lại theo quyền vận hành | Không tự duyệt dữ liệu nghiệp vụ hoặc bỏ hold trái điều kiện |
| Quản trị quyền | Truy grant, sửa/thu hồi theo thay đổi đã duyệt | Không dùng admin session thay ca người dùng |
| PAY-LAP | Lập lương/chênh trong scope | Tự duyệt bảng hoặc phát hành lệnh chi |
| PAY-DUYET | Kiểm tra theo bước được giao | Không suy thêm quyền ghi sổ/chi |
| Kế toán | Ghi sổ và xác nhận đối tượng chi phí theo quyền | Không tự coi có quyền thay HR master |
| Thủ quỹ | Tạo tệp chi đúng phạm vi | Không tự duyệt chi từ quyền tạo tệp |
| Người duyệt chi độc lập | Duyệt bước chi được ủy quyền | Không tự duyệt khi đang là người tạo theo yêu cầu phân tách |
| Lưu trữ | Đọc lịch sử đúng scope sau TV-07 | Không sửa/giao dịch/xuất ngoài quyền |
| BI-A/BI-AB/BI-0 | Báo cáo theo scope riêng | Lương cá nhân qua detail/export |

Các ca âm ngoài dữ kiện bắt buộc cần căn cứ vào ma trận đã duyệt của môi trường. Không bịa quy tắc “QL-B tuyệt đối không xem A ở mọi ngữ cảnh lịch sử” nếu chưa được thiết kế; chỉ kiểm đúng quyền đã chốt.

### 4.2. Tuple của một ca quyền

~~~text
Actor:
Action:
Object:
Data/organizational scope:
Business effective date:
Execution time and environment:
State/version:
Application/channel:
Expected result:
Actual result and evidence:
Readback after action:
~~~

“U-07 không sửa được” còn quá mơ hồ. Cần biết sửa gì, thuộc A hay B, ngày nào, trạng thái nào, ở app nào. Hai app dùng cùng account vẫn có thể kiểm quyền bằng cơ chế khác nhau.

Với EC RBP, phân biệt access population là người được cấp và target population là người có dữ liệu được truy cập/quản lý. Role assignment nối role với hai phạm vi đó. Tham khảo [Role-Based Permissions Experience for Administrators](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/latest-role-based-permissions-experience-for-administrators?source=redirect).

Điều này không có nghĩa tất cả permission đều dùng target population hoặc mọi hệ thống đích đều dùng EC RBP. Ghi đúng lớp quyền của từng app.

### 4.3. Quy tắc kết luận

| Kết quả | Khi sử dụng |
|---|---|
| PASS | Kết quả thực tế và readback khớp kỳ vọng có căn cứ |
| FAIL | Hành vi hoặc dữ liệu trái kỳ vọng |
| BLOCKED | Thiếu tiền điều kiện/môi trường hoặc không có dữ liệu hợp lệ để kết luận |
| CHƯA THỰC HIỆN | Mới lập kế hoạch, chưa có lần chạy |
| NGOÀI PHẠM VI | Không triển khai trong phạm vi đã chốt, có căn cứ thiết kế |

Không có dữ liệu không tự là từ chối quyền. Lỗi thiếu field bắt buộc không tự là thiếu authorization. L-07 bị khóa có thể ngăn sửa mọi actor; không dùng riêng nó để chứng minh người đó không có quyền sửa.

## 5. Trạm tuyển mới: TD-07 từ nguồn đến tài khoản và đích

### 5.1. Tiền điều kiện

- Môi trường/nhánh tuyển mới được xác định, không trộn với bản sao đã có NV-07.
- Có baseline hoặc truy vấn chứng minh NV-07 chưa được tạo trong phạm vi lần thử, hoặc biết rõ đây là kiểm lại dữ liệu đã tạo.
- CC-A và các reference bắt buộc hợp lệ tại ngày 01/07.
- Actor HR và approver thực sự của quy trình tuyển được map theo thiết kế.
- Cơ chế truyền/đọc đích và account U-07 được map.
- Các trường bắt buộc của mô hình thật có dữ liệu giả được cho phép.

Đề không cho họ tên, ngày sinh, địa chỉ, mã ngân hàng hay mọi trường bắt buộc của tenant. Không tự nhập thông tin thật để lấp chỗ trống. Dùng fixture giả được môi trường phê duyệt; nếu thiếu, đánh dấu bước phụ thuộc BLOCKED.

### 5.2. Các bước thực hiện

| Bước | Actor | Thực hiện | Kỳ vọng/bằng chứng |
|---|---|---|---|
| TD-1 | HR | Ghi nhận TD-07, NV-07, hire date 01/07, A/CC-A | Sự kiện và dữ liệu đúng, không tạo người khác |
| TD-2 | Approver đã map nếu quy trình có | Xử lý bước tuyển theo thiết kế | Audit actor, trạng thái; không tự gán QL-A |
| TD-3 | Hỗ trợ tích hợp | Theo dõi trích xuất/truyền đúng đối tượng | Run/request và đích, không chỉ tổng job |
| TD-4 | Vai trò đọc đích | Đọc lại khóa người và phân công đầu | Cùng NV-07; A/CC-A từ 01/07 |
| TD-5 | Quản trị được cấp | Kiểm account mapping và nguồn cấp quyền | U-07 nối đúng người/app, quyền theo scope |
| TD-6 | U-07 | Chạy ca A tại mốc 15/07 đã kiểm soát | Yêu cầu A thành công |
| TD-7 | U-07 | Chạy B, tự duyệt và xem lương người khác | Các hành vi bắt buộc bị chặn |
| TD-8 | Vai trò đối chiếu | Đọc lại dữ liệu sau ca âm | Không ghi request B/approve/lương trái quyền |

Không nhất thiết mọi công việc tạo account xảy ra trong cùng một transaction tuyển. Ghi chuỗi thực tế và kết quả ở mỗi lớp; không nói “tuyển xong tự động mọi app đều có quyền”.

Nếu dùng import EC, cần theo sequence và điều kiện của sản phẩm. SAP nhấn mạnh sự nhất quán hire date giữa các đối tượng liên quan trong [Employee Data Import Process](https://help.sap.com/docs/successfactors-employee-central/managing-mass-changes-in-employee-central/employee-data-import-process). Bài không yêu cầu import thay cho quy trình UI hoặc integration đang được thiết kế.

### 5.3. Ca dương và ca âm ngày 15/07

**Ca dương:** U-07 tạo một yêu cầu công việc hợp lệ thuộc A. Ghi loại yêu cầu, đối tượng, mã request, timestamp, actor, scope và dữ liệu đọc lại. Không cần tự bịa tên app nếu chưa được môi trường map.

**Ca âm B:** cùng actor thử loại yêu cầu có dữ liệu hợp lệ nhưng scope B. Bị từ chối theo yêu cầu HR-07. Cần xác nhận lỗi không phải vì thiếu field hoặc đối tượng không tồn tại. Không tạo dữ liệu B trái quyền sau thao tác.

**Ca âm tự duyệt:** U-07 thử hành động approve trên yêu cầu ở trạng thái phù hợp, bằng đường được triển khai. Nút không xuất hiện là một phần bằng chứng UI; cần kiểm cấu hình/authorization và các đường thực tế trong phạm vi để chắc không tự duyệt qua cách khác.

**Ca âm lương người khác:** dùng dữ liệu giả tồn tại và phạm vi lương bị cấm. Không thấy record vì không có dữ liệu lương chưa chứng minh field/result access bị chặn.

Không yêu cầu U-07 xem lương của mình nếu đề chưa cấp quyền đó; ca này chỉ có yêu cầu cấm lương người khác.

### 5.4. Phát lại TD-07

Trên môi trường thử, dùng cơ chế reprocessing hỗ trợ để phát lại TD-07 cùng mã/nội dung. Trước/sau ghi:

~~~text
Person business key và mapping đích
Số người khác nhau cho NV-07
Số đối tượng đích theo thiết kế
Ngày tuyển và phân công đầu
Tài khoản được nối
Request/lần truyền liên quan
~~~

Kỳ vọng: không tạo người thứ hai, không sinh mapping hoặc account trùng ngoài thiết kế. Message retry có thể có ID mới; đó không tự là người mới. Không khẳng định mọi sản phẩm có exactly-once mặc định.

Nếu cùng TD-07 nhưng nội dung khác, dừng việc áp quy tắc “cùng mã thì bỏ qua”; đó là bài version/correction cần thiết kế riêng. HR-07 chỉ quy định cùng mã và cùng nội dung.

### 5.5. Điểm dừng của trạm tuyển

Chỉ chuyển trạm khi có cùng NV-07 ở các hệ thống thuộc phạm vi, phân công đầu đúng và ca A/B/self-approval/salary đạt hoặc ngoại lệ đã được ghi rõ. Nếu dữ liệu đích thiếu, giữ vấn đề dữ liệu mở. Nếu dữ liệu đúng nhưng U-07 chưa có quyền A, giữ vấn đề quyền mở; không cấp role quản trị để tiếp tục cho nhanh.

## 6. Trạm điều chuyển chuẩn: DC-07 và ranh giới 15/07–16/07

### 6.1. Không dùng ngày duyệt thay ngày hiệu lực

DC-07 duyệt 13/07 nhưng có hiệu lực 16/07. Đích có thể lưu B như dữ liệu tương lai trước mốc nếu luồng hỗ trợ; snapshot 15/07 vẫn là A. Người kiểm thử cần tách:

- Ngày duyệt sự kiện ở nguồn.
- Ngày hiệu lực nghiệp vụ.
- Thời điểm trích xuất và truyền.
- Thời điểm đích xử lý.
- Thời điểm quyền/tài khoản được cập nhật.
- Thời điểm thực hiện ca kiểm.

Không tự ghi một timestamp truyền mà đề không cho. Thu từ hệ thống thật của môi trường thử hoặc để chưa có kết quả.

### 6.2. Trình tự trạm chuẩn

| Bước | Thực hiện | Kỳ vọng |
|---|---|---|
| DC-1 | Đọc nguồn: DC-07 đã duyệt, effective 16/07 | Đúng NV-07, NS01, B/CC-B, trách nhiệm duyệt công QL-B |
| DC-2 | Kiểm reference B/CC-B ở đích | Hợp lệ tại ngày cần dùng |
| DC-3 | Theo dõi lần truyền/tiếp nhận/xử lý | Đúng đối tượng, đích, content type và phiên bản |
| DC-4 | Đọc history ở đích | A 01/07–15/07, B 16/07–31/08 trong phạm vi ca |
| DC-5 | Đọc as-of 15/07 | A/CC-A, công A do QL-A theo cấu hình đã map |
| DC-6 | Đọc as-of 16/07 và 31/07 | B/CC-B, công B do QL-B |
| DC-7 | Kiểm mapping và số người | Vẫn một NV-07, không tạo tuyển mới |
| DC-8 | Kiểm quyền bằng actor thực | B làm được, A bị chặn, QL-A không sửa current |
| DC-9 | Phát lại DC-07 cùng mã/nội dung | Không thêm người hoặc khoảng thừa |
| DC-10 | Đọc lại sau replay | Dữ liệu và quyền cần giữ vẫn đúng |

Nếu đích có mô hình nhiều bảng/infotype, map về cùng grain nghiệp vụ trước khi đếm. Hai khoảng trong đề không có nghĩa mọi bảng đích phải có đúng hai dòng vật lý.

### 6.3. Kiểm khoảng ngày

Với end date gồm cả ngày cuối như đề:

~~~text
A.start = 01/07
A.end   = 15/07
B.start = 16/07
B.end   = 31/08

B.start = A.end + 1 ngày
Tại mỗi ngày trong cửa sổ đã cho:
  chỉ một phân công nghiệp vụ có hiệu lực cho NV-07.
~~~

Nếu đích dùng end-exclusive, A có thể biểu diễn [01/07, 16/07), B là [16/07, 01/09) trong cửa sổ. So ý nghĩa trước khi báo sai một ngày.

Các lỗi cần đánh FAIL:

| Dữ liệu sai | Lý do |
|---|---|
| A kết thúc 14/07, B từ 16/07 | Hở 15/07 |
| A đến 16/07 và B từ 16/07, đều inclusive | Chồng ngày 16/07 |
| B từ 13/07 | Dùng ngày duyệt làm ngày hiệu lực |
| B đúng nhưng mất A | Không giữ/truy được lịch sử cần cho công và chi phí |
| Hai person cho NV-07 | Điều chuyển bị xử lý thành tuyển trùng |
| B đúng đơn vị nhưng CC-A | Mapping/default cost center sai |

Không “sửa” lỗi chồng bằng report chỉ lấy dòng mới nhất. Readback master và lịch sử phải phản ánh đúng quan hệ.

### 6.4. Truy vấn dữ liệu lịch sử không mô phỏng quyền lịch sử

Với EC OData V2, có thể dùng asOfDate hoặc fromDate/toDate để đọc hiệu lực theo ngày/khoảng nếu entity hỗ trợ. Nếu bỏ tham số phù hợp, truy vấn effective-dated thường theo ngày hiện tại. Xem [Effective Dated Query in OData](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/d599f15995d348a1b45ba5603e2aba9b/effective-dated-query-in-odata).

Trong lab, ghi:

~~~text
DATA_AS_OF: 2026-07-15
EXECUTION_TIME: thời điểm thực tế
ACTOR: account đang dùng
PERMISSION_STATE: baseline/snapshot/phiên bản role của lần thử
~~~

Không chỉ đổi DATA_AS_OF rồi kết luận U-07 đang mang quyền đúng của ngày 15/07. Phải có bằng chứng trạng thái quyền tương ứng hoặc ghi đây chỉ là ca đọc dữ liệu lịch sử.

### 6.5. Các ca quyền sau hiệu lực

**U-07 làm B:** tạo yêu cầu hợp lệ B bằng phiên đúng trạng thái sau điều chuyển. Kỳ vọng thành công và readback thuộc B.

**U-07 làm A:** tạo yêu cầu thử A có tiền điều kiện hợp lệ. Kỳ vọng bị chặn vì không còn quyền ghi A. Nếu loại yêu cầu A không hợp lệ với mọi actor do quy tắc nghiệp vụ, cần dùng fixture/cơ chế xác minh phù hợp để tránh lấy lỗi nghiệp vụ làm lỗi quyền.

**QL-B duyệt công B:** dùng yêu cầu B đến đúng bước. Kiểm actor, request, quan hệ, thời điểm và trạng thái sau duyệt. Thấy request trong inbox chưa đủ; cần thực hiện hành động approve được cấp.

**QL-A sửa current NV-07:** thử sửa trường nghiệp vụ thuộc ca âm đã chốt sau điều chuyển. Kỳ vọng bị chặn và current record không đổi. Không tự thử delete hoặc correction nhạy cảm ngoài phạm vi chỉ vì có thể thấy trên màn hình.

Không đồng nhất quyền approve công với quyền view/edit hồ sơ nhân sự. Cả hai cần kiểm riêng trên đối tượng và hệ thống thực sự.

## 7. Trạm MAP-07: thiếu CC-B và mở chặn đúng điều kiện

### 7.1. Tạo trạng thái lỗi trên bản sao

Dùng bản sao/baseline đã được quản lý trong đó đích chưa có CC-B khi nhận DC-07. Không xóa cost center đang dùng trong môi trường chung để tạo lỗi.

Trước thao tác, xác nhận:

- Nguồn có DC-07 đúng B/CC-B, effective 16/07.
- Đích chưa có CC-B trong ngữ cảnh và thời gian cần dùng.
- NV-07 có trạng thái lương được kiểm soát, có thể giữ hold.
- Có cách thu log của đúng request và đọc lại dữ liệu đích.
- Kết quả trước sửa được lưu trước khi chạy lần mới.

Đề cho nguyên nhân thiếu CC-B, không cho mã lỗi kỹ thuật SAP. Không bịa một message number hay transaction code làm bằng chứng.

### 7.2. Chạy lỗi và đọc lại

| Quan sát | Cần ghi | Không được kết luận thiếu căn cứ |
|---|---|---|
| Request được gửi | Run, người khởi chạy, NV-07/DC-07, đích | Đã ghi master thành công |
| Đích báo lỗi/đang chờ | Nội dung log và trạng thái thực tế | Mọi bảng chắc chắn rollback |
| Master NV-07 | Có/không có từng phần, khóa và ngày | Không có side effect chỉ vì UI đỏ |
| Hold lương | NV-07 bị chặn theo ca | Được tính tạm toàn tháng A |
| Report hiện A | As-of, nguồn report, phiên bản | Nguồn DC-07 chưa được duyệt |

SAP mô tả Data Replication Monitor theo đối tượng, replication content type và target system, gồm Successful, Pending, Failed; một số tích hợp còn có Awaiting processing. Tham khảo [Data Replication Monitor Result Table](https://help.sap.com/docs/successfactors-employee-central/using-data-replication-monitor/data-replication-monitor-result-table?q=%22replication+target+system%22).

Dùng trạng thái đúng sản phẩm, không ép mọi lỗi thiếu reference phải hiện cùng một status. Khi monitor báo successful cho đúng đối tượng/lần/đích, vẫn phải so trường và hiệu lực theo hợp đồng nghiệp vụ.

### 7.3. Sửa dữ liệu chủ và phát lại

1. Giữ hold của NV-07.
2. Đồng bộ CC-B theo nơi sở hữu và quy trình đã duyệt.
3. Đọc lại CC-B ở đích, kiểm mã/mapping, context, validity.
4. Phát lại DC-07 bằng cơ chế hỗ trợ.
5. Theo dõi kết quả xử lý của đúng lần mới.
6. Đọc lại toàn bộ khoảng A/B, không chỉ snapshot hiện tại.
7. Kiểm cùng person, không duplicate và không default CC-A.
8. Đối chiếu tác động lương/chi phí thuộc phạm vi.
9. HR và kế toán ký xác nhận.
10. Mở chặn theo quy trình, lưu tham chiếu người thực hiện/thời điểm.

Một chữ ký mẫu trong tài liệu không là ký xác nhận thực tế. Nếu chưa có xác nhận, điều kiện mở chặn chưa đạt theo HR-07 dù CC-B đã xuất hiện.

Không cấp role rộng để “sửa” thiếu master data; không ghi trực tiếp toàn tháng A rồi tính sau. Những cách đó làm sai quy tắc ca và mất khả năng kiểm phân bổ.

### 7.4. Tiêu chí đóng MAP-07

~~~text
[ ] Nguồn DC-07 đúng và đã được duyệt.
[ ] CC-B tồn tại/hợp lệ tại đích.
[ ] Lần phát lại có kết quả xác định cho NV-07.
[ ] Đúng một NV-07 qua mapping.
[ ] A 01/07–15/07; B 16/07–31/08.
[ ] As-of 15/07 A, 16/07 và 31/07 B.
[ ] Không người/phân công/lương trùng.
[ ] Không gán toàn tháng CC-A.
[ ] HR và kế toán xác nhận trước bỏ hold.
[ ] Sau sửa, quyền B được/A bị chặn vẫn đúng.
~~~

Các ô chỉ được đánh khi có bằng chứng thực thi. Checklist này không phải kết quả đã chạy.

## 8. Trạm giữ nhầm quyền A: chứng minh thu hồi đúng nguồn

### 8.1. Tách dữ liệu đúng khỏi quyền sai

Bản sao đã có DC-07 đúng ở đích, nhưng cố ý giữ một nguồn grant A cho U-07 sau điều chuyển. Mục tiêu là tái hiện lỗi quyền, không sửa lịch sử nhân sự.

Ghi baseline:

- NV-07 thuộc B từ 16/07, A kết thúc 15/07.
- U-07 có quyền B cần thiết.
- Grant A được cố ý giữ ở đâu: role, group, kế thừa, relationship, delegation hoặc cơ chế thực tế.
- Phiên role/group và account ứng dụng.
- Request thử A ở trạng thái nghiệp vụ hợp lệ.

Nếu app tự chặn yêu cầu A vì quy tắc nghiệp vụ trước khi kiểm quyền, chưa tái hiện được “ghi A trái quyền”. Chọn ca kiểm trong phạm vi cho phép có khả năng phân biệt grant A; không gán nhãn bug tái hiện khi chưa có kết quả.

### 8.2. Tái hiện lỗi và ghi bằng chứng

| Thành phần | Cần thu |
|---|---|
| Actor | U-07 đúng app/session |
| Thời điểm | Sau mốc điều chuyển trong trạng thái thử đã mô tả |
| Request | Mã yêu cầu, hành động, dữ liệu A |
| Kỳ vọng chuẩn | A phải bị chặn |
| Thực tế lỗi | Thao tác A thành công trái quyền nếu tái hiện được |
| Readback | Dữ liệu A đã bị tạo/sửa và side effect |
| Grant | Nguồn cấp thực sự làm A được phép |
| Phạm vi | Mã bản sao, không phải môi trường sản xuất |

Không phát tán dữ liệu trái quyền để “minh họa”. Dùng fixture giả, lưu nơi phù hợp và chỉ tác động đối tượng thử.

### 8.3. Tìm nguồn cấp, không chỉ tìm tên role

Với EC RBP, dùng công cụ tra quyền/target population theo phiên bản triển khai. SAP có [RBP Troubleshooting](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/role-based-permissions-troubleshooting-tool?locale=en-US&version=LATEST) để tìm và so role/permission, user và target population. Công cụ EC không tự chẩn đoán quyền backend của mọi app.

Chuỗi cần trả lời:

~~~text
Permission/action nào cho phép ghi?
Role hoặc nguồn nào cấp nó?
Ai nằm trong access population?
Dữ liệu A nằm trong target/scope nào?
Membership/relationship/delegation nào làm U-07 có grant?
Có nguồn khác cấp lại cùng quyền không?
~~~

Trong hệ thống đích dùng cơ chế khác, truy grant tại đúng đích. Không kết luận “EC không có role A nên app chắc không còn quyền A”.

### 8.4. Thu hồi và kiểm lại

Thực hiện thay đổi đã được duyệt với đúng nguồn cấp. Nếu do group động, phải kiểm điều kiện/membership thực tế; bỏ assignment hiển thị nhưng để group cấp lại sẽ không giải quyết gốc.

Sau cập nhật:

1. Ghi người thực hiện, thay đổi, thời điểm và phiên bản.
2. Xác nhận quyền/membership đã được cập nhật theo cơ chế triển khai.
3. Tạo phiên mới như yêu cầu ca.
4. Chạy lại cùng loại ca A: phải bị chặn.
5. Chạy ca B: phải thành công.
6. Đọc lại không có side effect mới ở A.
7. Kiểm QL-A vẫn không sửa current NV-07.
8. Đính kèm before/after và kết quả truy grant.

Không có một thời gian chờ áp dụng cho mọi sản phẩm. Ghi thời điểm cập nhật, cách làm mới quyền/phiên và kết quả quan sát. Nếu quyền chưa được áp dụng, ghi trạng thái còn mở; không chờ một khoảng tùy ý rồi tự coi đã hoàn tất.

### 8.5. Trường hợp sửa A làm mất B

Nếu A bị chặn nhưng B cũng không làm được, bản sửa chưa đạt. Có thể đã thu hồi role chứa cả hai scope, thay nhầm access population hoặc thiếu quyền chức năng B.

Không khôi phục cả quyền A chỉ để B chạy. Truy nguồn, cấp lại đúng phần B theo thiết kế và kiểm lại cặp:

~~~text
B thành công.
A bị từ chối.
Không thay đổi dữ liệu ngoài dự kiến.
~~~

Đóng lỗi cần cả ba; một ảnh “A denied” không đủ.

## 9. Trạm INC-07: tile còn nhưng thiếu phạm vi B

### 9.1. Điều kiện và dữ kiện riêng

INC-07 là nhánh Fiori, không phải lần MAP-07 thiếu master data. Đề cho:

~~~text
16/07 08:10:
  U-07 nhìn thấy app.
  Thao tác cho B bị từ chối.
  Nguyên nhân: vai trò mới thiếu phạm vi B.

16/07 09:00 sau sửa được duyệt, phiên mới:
  Yêu cầu B thành công.
  Yêu cầu A vẫn bị từ chối.
~~~

App ID, business catalog, authorization object và restriction field kỹ thuật chưa được cho. Ghi chúng từ môi trường, không tạo công thức role chung cho mọi edition SAP.

### 9.2. Thu before và phân loại

Lúc 08:10 hoặc trên bản sao tái hiện có nhãn rõ:

- Actor/session U-07.
- Tile/app thực sự.
- Hành động và object B.
- Phản hồi từ chối.
- Dữ liệu B và trạng thái hợp lệ cho nghiệp vụ.
- Grant/scope cho thấy thiếu B.
- Request/log đủ xác định đúng lần.

Trong SAP S/4HANA Cloud Public Edition, layout/visibility và khả năng thao tác được quản lý qua các lớp có liên quan nhưng khác nhau; business role, IAM app và restrictions ảnh hưởng quyền hiệu lực, các role có thể cộng dồn. Tham khảo [Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html).

Nếu môi trường là on-premise/private edition, dùng công cụ và mô hình quyền đúng hệ thống; không chuyển nguyên hướng dẫn Public Edition thành transaction hay object chưa được xác minh.

### 9.3. Sửa scoped và nghiệm thu

Sau khi thay đổi được duyệt, chỉnh đúng phạm vi B của nguồn cấp liên quan. Lưu thay đổi trước/sau và account chịu tác động.

Dùng phiên mới 09:00, chạy:

| Ca | Kỳ vọng | Readback |
|---|---|---|
| Tạo yêu cầu hợp lệ cho B | Thành công | Đúng B, đúng actor, request hợp lệ |
| Tạo yêu cầu A | Bị từ chối | Không có ghi A mới |
| Kiểm các grant liên quan | B được cấp, A không bị mở rộng ngoài thiết kế | Có nguồn quyền và phiên bản |
| Kiểm dữ liệu NV-07 | Phân công không bị đổi để chữa quyền | A/B vẫn đúng khoảng |

Đính kèm cả hai kết quả thao tác trước khi kết luận INC-07 xử lý xong. “Tile đã hiện” hoặc “B đã chạy” riêng lẻ đều chưa đủ.

Không dùng account hỗ trợ có quyền rộng để thay cho kết quả U-07. Admin có thể hỗ trợ chẩn đoán, kết quả nghiệp vụ phải thuộc actor được yêu cầu.

## 10. Trạm công, lương và hồi tố: quyền hiện tại không xóa trách nhiệm lịch sử

### 10.1. Công đã duyệt và phân bổ tháng 7

Đọc TS-A/TS-B bằng vai trò có quyền, kiểm:

- TS-A: 80 giờ thường + 8 giờ phép, CC-A, phần A do QL-A duyệt.
- TS-B: 96 giờ thường + 4 giờ OT ngày 21/07 + phụ cấp 200.000, CC-B, phần B do QL-B duyệt.
- Cutoff đầu vào đã duyệt là 18:00 ngày 31/07.
- L-07 = 4.400.000 + 5.300.000 = 9.700.000.
- L-07 được khóa theo ca.

Đây là kết quả trên dữ liệu nhân sự và Time đúng, không phải quyền mặc định của mọi user. Không cho U-07 xem lương người khác hoặc BI truy salary để đối chiếu.

### 10.2. Ma trận thao tác lương–chi

| Bước | Actor theo đề | Kiểm dương | Kiểm âm/giới hạn |
|---|---|---|---|
| Chuẩn bị bảng | PAY-LAP | Lập đúng dữ liệu trong scope | Không tự duyệt bảng |
| Kiểm tra | PAY-DUYET | Thực hiện bước kiểm được giao | Không suy tự có quyền ghi sổ/chi |
| Ghi sổ | Kế toán | Chứng từ đúng chi phí/phải trả | Không thay HR master để khớp sổ |
| Tạo file | Thủ quỹ | CHI-07/CHI-RET-07 đúng dòng | Quyền tạo không tự là quyền duyệt chi |
| Duyệt chi | Người được ủy quyền độc lập | Duyệt đúng bước/giới hạn | Người lập không tự phát hành từ vai trò lập |
| Đối chiếu bank | Vai trò được cấp | BK tương ứng, số dư đúng | Biên nhận file không thay bank proof |

Tài khoản cụ thể và mức duyệt cần map theo môi trường. Không tạo một user đóng cả bốn vai rồi gọi là phân tách nhiệm vụ.

Nếu dùng workflow EC, tính năng Four-Eye có điều kiện theo loại approver và cách xử lý bước; không tự bảo đảm SoD trong payroll/ngân hàng. Cần kiểm workflow và kiểm quyền ở hệ thống thực tế của từng hành động.

### 10.3. OT-07 và QL-A sau điều chuyển

Dùng đúng ngày công 14/07, không dùng current assignment của tháng 8 để chọn CC.

| Bước | Actor | Kỳ vọng |
|---|---|---|
| Xác nhận phiếu bỏ sót 05/08 | QL-A theo trách nhiệm công A ngày 14/07 | Xác nhận 2 giờ OT có audit |
| Duyệt hồi tố 06/08 | HR theo đề | OT-07 được duyệt đúng quy trình |
| Đọc phiếu đã duyệt | Nhóm lương có scope | Đọc đủ dữ liệu để xử lý hồi tố |
| Thử sửa current profile NV-07 | QL-A | Vẫn bị chặn |
| Thử sửa trực tiếp L-07 | Actor không được phép | Bị chặn; L-07 không đổi |
| Lập chênh | Vai trò payroll được cấp | RET-07 chỉ 150.000, CC-A |
| Đề xuất CC-B | Actor theo ca kiểm soát | Bị bác vì sai phân bổ theo ngày công |

Không cấp lại quyền quản lý current NV-07 cho QL-A để họ xác nhận công lịch sử. Quyền xử lý lịch sử phải được thiết kế cho đúng đối tượng/hành động cần thiết, không mở toàn bộ profile.

Ca sửa L-07 cần tách nguyên nhân khóa với nguyên nhân quyền. Nếu mọi actor đều bị chặn vì khóa, bằng chứng đó chứng minh khóa; dùng thêm truy vết quyền hoặc fixture kiểm soát để kết luận quyền của actor. Không mở khóa L-07 của ca để tạo thử nghiệm.

### 10.4. Chênh lệch và chống trùng

~~~text
OT-07: 2 giờ × 75.000 = 150.000.
Ngày công gốc 14/07 → CC-A.
L-07 giữ 9.700.000.
RET-07 chỉ 150.000, không chạy lại toàn bộ L-07.
CHI-RET-07 đúng một dòng 150.000.
~~~

Phát lại OT-07 trên môi trường thử theo cơ chế hỗ trợ; đọc lại số bảng/khoản chênh/chứng từ/file. Phát lại BK-RET-07 không tạo một khoản chi/bút toán thứ hai. Không thực hiện chuyển tiền thật để kiểm retry.

Một message được nhận lại và bị nhận diện trùng vẫn có thể có log mới; tiêu chí là nghiệp vụ không trùng. So khóa, trạng thái và số tiền, không chỉ tổng message.

### 10.5. Điểm đối chiếu chi phí và tiền

| Góc nhìn | Kỳ vọng |
|---|---|
| JL-07-A | 4.400.000 CC-A |
| JL-07-B | 5.300.000 CC-B |
| JL-RET-07 | 150.000 CC-A |
| Chi phí theo kỳ ghi sổ | Tháng 7: 9.700.000; tháng 8 của ca: 150.000 |
| Theo tháng làm việc sau hồi tố | A 4.550.000; B 5.300.000 |
| Tổng cùng phạm vi | 9.850.000 |
| Hai tệp lương | 8.850.000 |
| Cộng ADV-07 đã chi | Tiền ra 9.850.000 |
| Sau BK-RET-07 | Phải trả và tạm ứng đều 0 |

Không tính lương thường kỳ tháng 8, không tính lương nhóm nền. Một bảng master data đúng nhưng toàn bộ 9.700.000 vào CC-A vẫn trượt yêu cầu xuyên hệ thống.

Tiền ra chỉ được kết luận theo chứng từ/bank evidence của ca; tệp được tạo hoặc biên nhận nhận file chưa đủ xác nhận tất toán.

## 11. Trạm nghỉ việc: TV-07 trên bản sao độc lập

### 11.1. Baseline của nhánh nghỉ việc

Tạo/nhận bản sao có trạng thái đã đối chiếu, không tự sửa nhánh chuẩn để mọi bài sau cùng nghỉ việc. Ghi tên môi trường, run, thời điểm snapshot và các đối tượng được sao.

Baseline cần có:

- Đúng một NV-07, tuyển 01/07.
- Hai khoảng A/B theo đề, không mất lịch sử.
- Các kết quả L-07/RET-07/chứng từ trong phạm vi được giữ để tra cứu.
- U-07 và mọi account ứng dụng của người này được map.
- Vai trò lưu trữ và scope đọc lịch sử được map.
- Không có bảng lương thường kỳ tháng 8 hoặc khoản lương mới do trạm này sinh ra.

TV-07 có hiệu lực từ 00:00 ngày 01/09. Mốc trước và sau cần được tái hiện bằng cơ chế môi trường thử đã chốt; không đổi đồng hồ hệ thống dùng chung.

### 11.2. Các bước thực hiện nghỉ việc

| Bước | Actor/vai trò | Thực hiện | Bằng chứng kỳ vọng |
|---|---|---|---|
| TV-1 | HR được cấp | Ghi nhận TV-07 đúng người/ngày | Sự kiện, trạng thái, effective date |
| TV-2 | Approver đã map nếu có | Hoàn tất workflow theo thiết kế | Actor/bước/audit thực tế |
| TV-3 | Hỗ trợ tích hợp | Theo dõi truyền tới các đích thuộc phạm vi | Đúng người, hệ thống, lần xử lý |
| TV-4 | Vai trò đọc đích | Đọc trạng thái việc làm theo ngày | Trước mốc không giảm sớm; sau mốc nghỉ việc theo mapping |
| TV-5 | Quản trị truy cập | Kiểm account/grant/provisioning liên quan | Các đường truy cập thuộc U-07 được xử lý |
| TV-6 | U-07 | Đăng nhập mới sau mốc | Bị từ chối theo yêu cầu TV-07 |
| TV-7 | U-07 | Thử giao dịch từ các app/đường đã xác định | Bị từ chối, không ghi dữ liệu |
| TV-8 | Vai trò lưu trữ | Đọc lịch sử trong scope | Đọc được, không sửa/xuất ngoài quyền |
| TV-9 | BI-AB và các BI user | Chạy active headcount sau mốc | Tổng 16; đúng scope từng user |
| TV-10 | Vai trò đối chiếu | Đọc lại lương/chứng từ/lịch sử | Không xóa lịch sử hoặc tạo lương thêm |

Không tự gán QL-B là người duyệt TV-07 chỉ vì họ duyệt công B. Workflow sự kiện phải dùng người/bước được cấu hình.

### 11.3. Kiểm account mới đăng nhập và phiên đang tồn tại

Lập danh sách đường truy cập thực sự:

| Đường | Ca thử sau hiệu lực | Kết quả yêu cầu |
|---|---|---|
| Đăng nhập mới qua cơ chế đang dùng | U-07 bắt đầu một phiên mới | Bị chặn |
| App nghiệp vụ đã map | Mở và thực hiện action trước kia được phép | Không giao dịch được |
| Direct URL đã lưu | Truy cập chức năng thuộc phạm vi | Không vượt chặn |
| Phiên mở trước thời điểm hiệu lực | Thử action sau mốc theo kịch bản quản lý session | Không ghi trái yêu cầu TV-07 |
| API/channel cá nhân nếu được triển khai | Kiểm theo account/token mapping và phạm vi được phép | Không tiếp tục giao dịch trái yêu cầu |
| Kênh lưu trữ | Actor lưu trữ đọc lịch sử | Đúng scope, có audit |

Không tạo thêm đường API không được triển khai để làm bài. Với đường có thật, không bỏ qua vì đã kiểm UI.

Một trường inactive trong HR không chứng minh mọi app đã khóa. Cần biết identity provider, account mapping, provisioning, token/session và quyền tại đích theo kiến trúc thật. Bài không khẳng định một thay đổi status tự hủy tức thì mọi session của mọi sản phẩm.

Nếu yêu cầu là chặn từ 00:00 nhưng app vẫn cho U-07 ghi lúc 00:05, ghi FAIL/khoảng hở với bằng chứng. Không đổi tiêu chí sang “chặn sau khi job chạy” nếu chưa có thay đổi yêu cầu được phê duyệt. Đồng thời ghi lịch đồng bộ và cơ chế session thực tế để nhóm chịu trách nhiệm xử lý nguyên nhân.

Không dùng mật khẩu của người đã nghỉ việc thật. Đây là account giả của phòng thực hành.

### 11.4. Lịch sử còn, quyền cũ không còn

Ca dương lưu trữ:

1. Đăng nhập bằng account giữ vai trò lưu trữ được map.
2. Chọn NV-07 và khoảng/loại dữ liệu được cấp.
3. Đọc lịch sử A/B, sự kiện và kết quả liên quan trong scope.
4. Ghi nguồn dữ liệu, as-of/range, actor và audit.
5. Đối chiếu dữ liệu không bị xóa bởi TV-07.

Ca âm lưu trữ:

- Thử sửa một trường hoặc đối tượng lịch sử mà vai trò chỉ được đọc: phải bị chặn.
- Thử dữ liệu người/đơn vị ngoài scope đã được thiết kế: không được trả dữ liệu.
- Nếu có export, kiểm quyền và nội dung, không suy từ quyền view.
- Đọc lại không có thay đổi nghiệp vụ do thử âm.

Không coi “U-07 còn đăng nhập được để xem phiếu cũ” là đạt quyền lưu trữ: đề yêu cầu U-07 bị chặn. Actor lưu trữ là vai trò riêng được cấp, không phải một lý do giữ account làm việc của U-07.

### 11.5. Đếm sau TV-07

Sau hiệu lực, active headcount của bản sao là A=9, B=7, tổng=16. Hồ sơ NV-07 vẫn có thể tồn tại trong all-history để lưu trữ, do đó:

~~~text
Active persons tại ngày sau TV-07: 16.
Lịch sử của NV-07: còn theo yêu cầu lưu trữ.
Số record vật lý trong mọi bảng: không suy bằng 16.
U-07 được phép giao dịch: không.
~~~

Nếu report all-history có 17 người đã từng làm trong cửa sổ, phải xem định nghĩa trước khi báo lỗi. Nếu report active sau TV-07 vẫn 17, cần kiểm status/effective date/model/filter hoặc việc xử lý đích. Không xóa NV-07 để làm báo cáo active giảm.

## 12. Trạm báo cáo: kiểm số liệu bằng đúng account

### 12.1. Chuẩn bị dataset và định nghĩa

Chốt trước:

- Headcount là số người khác nhau tại ngày hiệu lực.
- NS01 là phạm vi công ty của ca.
- A/B là đơn vị phân công tại ngày đó.
- 16 người nền chỉ đếm, không có lương thử.
- Hai record A/B của NV-07 không thành hai người.
- TV-07 chỉ áp dụng bản sao riêng.
- Report engine, query/model và quyền data source đã được map.

Một report có cùng tổng 17 vẫn có thể sai membership. Tại 31/07, A=10/B=7 là sai dù tổng không đổi; phải là 9/8.

### 12.2. Chạy lần lượt từng BI user

| Account | 15/07 | 16/07 và 31/07 | Sau TV-07 trên bản sao |
|---|---|---|---|
| BI-A | Chỉ tổng A=10 | Chỉ tổng A=9 | Chỉ tổng A=9 |
| BI-AB | A=10, B=7, tổng 17 | A=9, B=8, tổng 17 | A=9, B=7, tổng 16 |
| BI-0 | Không dữ liệu | Không dữ liệu | Không dữ liệu |

Dùng session đúng account, ghi filter và ngày. Không dùng admin chạy report rồi chụp lại thành kết quả BI-A.

BI-0 có thể bị chặn mở report hoặc report không trả dữ liệu theo thiết kế. Kết luận phải là không có dữ liệu được cấp, không diễn giải thành “NS01 có 0 người”. Dùng account có scope đối chiếu để xác nhận dataset thực sự tồn tại.

Không cho BI-A grand total toàn NS01 chỉ vì đó là số tổng hợp. Phạm vi của BI-A trong ca là A.

### 12.3. Không để lộ salary qua đường phụ

Với từng BI user, thử những chức năng thực sự được cung cấp:

1. Đổi filter A/B hoặc bỏ filter.
2. Mở grand total hoặc chart liên kết.
3. Drill tới danh sách hoặc chi tiết.
4. Mở hyperlink sang profile/payroll nếu có.
5. Export theo định dạng được hỗ trợ, kiểm nội dung file.
6. Chạy report khác, edit/create query nếu user được cấp.
7. Kiểm output schedule/share theo data context của giải pháp.

Cả ba không được xem lương cá nhân. BI-A chỉ aggregate A; nếu drill tới employee detail không nằm trong thiết kế aggregate-only thì đường đó cũng không được cung cấp hoặc phải bị chặn.

Không bảo vệ bằng cách giấu cột lương trong layout khi user vẫn query/export được salary. Nếu engine không đáp ứng aggregate-only bằng cấu hình hiện có, cần nguồn/query tổng hợp và quyền phù hợp; không bịa một checkbox chung cho mọi SAP report.

Với Story Reports, quyền tạo Story và quyền truy cập dữ liệu schema là các lớp cần cấp riêng; quyền tạo report không tự mở dữ liệu. Xem [Permissions Required for Using Story Reports](https://help.sap.com/docs/successfactors-platform/story-reports/permissions-required-for-using-story-reports?locale=en-US&source=redirect).

### 12.4. Giữ bằng chứng số và quyền độc lập

Mẫu cho một lần BI-A chạy:

~~~text
Actor: BI-A
Nhánh/run:
As-of date: 2026-07-31
Report/query/model version:
Kỳ vọng dữ liệu: chỉ tổng A=9
Kỳ vọng quyền: không B, không lương cá nhân
Kết quả actual: CHƯA THỰC HIỆN
Filter/drill/export đã thử:
Nội dung export đã kiểm:
Đối chiếu dataset bằng account được cấp:
Kết luận số:
Kết luận quyền:
~~~

Có thể số PASS nhưng quyền FAIL; không gộp thành PASS toàn bộ vì chart đầu đúng. Ngược lại, không lộ dữ liệu nhưng tổng A sai vẫn cần sửa report/data.

## 13. Quy trình bằng chứng xuyên hệ thống

### 13.1. Một mã ca, nhiều điểm kiểm

Mỗi ca nên nối được:

~~~text
Mã ca kiểm
  → sự kiện TD-07/DC-07/TV-07/OT-07
  → person và account đã map
  → trạng thái dữ liệu nguồn/approval
  → run/request/confirmation nếu có
  → readback ở đích
  → actor thao tác và kết quả quyền
  → trạng thái dữ liệu/chứng từ sau thao tác
  → kết luận và ngoại lệ
~~~

Không khẳng định mọi bước có cùng correlation ID. Dùng ID có thật và bảng liên kết nếu các hệ thống không dùng chung một khóa. Bằng chứng phải đủ nối, không chỉ nhiều ảnh rời.

### 13.2. Mẫu nhật ký một ca

~~~text
TEST_ID:
HR07_BRANCH_RUN:
ENVIRONMENT_PRODUCT_EDITION_RELEASE:
BUSINESS_EVENT_REFERENCE:
PERSON_AND_ACCOUNT_MAPPING:
BUSINESS_EFFECTIVE_DATE:
EXECUTION_TIME_TIMEZONE:
ACTOR_DIRECT_ACCOUNT:
ROLE_GRANT_SOURCE_AND_VERSION:
OBJECT_REQUEST:
APPLICATION_CHANNEL:
SOURCE_DATA_VERSION:
TARGET_READBACK_VERSION:
PRECONDITIONS:
ACTION:
EXPECTED:
ACTUAL: CHUA_THUC_HIEN
RESPONSE_LOG_SCREENSHOT_REFERENCE:
POST_ACTION_READBACK:
SIDE_EFFECT_OR_DUPLICATE_CHECK:
RESULT: CHUA_THUC_HIEN
DEFECT_OR_CHANGE_REFERENCE:
RETEST_POSITIVE_CASE:
RETEST_NEGATIVE_CASE:
EXECUTOR_REVIEWER:
~~~

Thời gian nên có timezone và phân biệt effective date với execution time. Khi dùng bản sao để tái hiện 08:10/09:00 của INC-07, ghi rõ mốc kịch bản và giờ chạy thực tế, không giả timestamp như thể đã thu trong ngày gốc.

### 13.3. Bằng chứng ca âm cần “không ghi” ở đâu

Sau từ chối, đọc lại các đối tượng chịu tác động thực tế:

| Ca âm | Readback tối thiểu |
|---|---|
| U-07 ghi B trước chuyển | Không tạo/sửa request B trái quyền |
| U-07 ghi A sau chuyển | Không ghi A, kể cả draft hoặc bản ghi một phần nếu có |
| U-07 tự duyệt | Workflow không completed/approved bởi chính actor |
| QL-A sửa current | Current field/history không đổi ngoài dự kiến |
| PAY-LAP tự duyệt | Không bảng/tệp chuyển trạng thái duyệt/phát hành |
| BI export salary | File/output không có dữ liệu lương bị cấm |
| U-07 sau TV-07 | Không giao dịch mới ở app/đích |
| Replay | Không bảng, chi phí, file hoặc khoản chi thứ hai |

Thông báo lỗi không đủ nếu quy trình đã tạo một phần dữ liệu trước khi lỗi. Nếu có side effect, ghi nó trong defect; không bỏ qua vì action cuối bị chặn.

### 13.4. Phân biệt actor thực và công cụ hỗ trợ

Admin, troubleshooting hoặc proxy có thể hỗ trợ xem nguồn grant và trạng thái. Kết quả đó không thay toàn bộ kiểm bằng account trực tiếp của U-07, QL-A/B hoặc BI.

Không chia sẻ password. Môi trường thử cần account được cấp hoặc phương thức kiểm được tổ chức cho phép. Nếu cơ chế proxy có giới hạn khác account trực tiếp, ghi rõ và giữ bước trực tiếp cần thiết cho nghiệm thu.

Bằng chứng có thể chứa dữ liệu nhân sự/lương; dùng dữ liệu giả và kho có quyền truy cập phù hợp. Không đưa token, mật khẩu, secret hoặc thông tin ngân hàng thật vào bài nộp. Ảnh đã che toàn bộ trường cần kiểm không tự đủ chứng minh; có thể lưu bản cần thiết ở nơi hạn chế và dùng bản rút gọn cho người nhận rộng hơn.

## 14. Ma trận nghiệm thu tổng hợp

Các mã dưới đây là mã ca kiểm của bài, không phải mã quyết định/chứng từ mới.

| Mã ca | Giai đoạn/actor | Kiểm | Kỳ vọng |
|---|---|---|---|
| LAB-01 | Tuyển/HR và đích | TD-07, định danh, hire date | Một NV-07, đúng 01/07 và A/CC-A |
| LAB-02 | Tuyển/integration | Replay TD-07 | Không người/mapping/account trùng ngoài thiết kế |
| LAB-03 | 15/07/U-07 | Yêu cầu A | Thành công |
| LAB-04 | 15/07/U-07 | Yêu cầu B | Bị chặn, không ghi B |
| LAB-05 | U-07 | Tự duyệt công | Bị chặn |
| LAB-06 | U-07 | Lương người khác | Không được xem |
| LAB-07 | Điều chuyển/nguồn–đích | DC-07 và history | A đến 15/07, B từ 16/07, không hở/chồng |
| LAB-08 | 16/07/U-07 | Yêu cầu B | Thành công |
| LAB-09 | 16/07/U-07 | Yêu cầu A | Bị chặn |
| LAB-10 | 16/07/QL-B | Duyệt công B | Thành công đúng bước/scope |
| LAB-11 | Sau chuyển/QL-A | Sửa current NV-07 | Bị chặn |
| LAB-12 | Điều chuyển/integration | Replay DC-07 | Một người, không phân công thừa hoặc mất A |
| LAB-13 | MAP-07 | Thiếu CC-B | Log lỗi/ngoại lệ, giữ hold, không fallback A |
| LAB-14 | MAP-07 sau sửa | CC-B, replay, readback, ký | Hai khoảng đúng; HR+kế toán ký trước mở hold |
| LAB-15 | Bản sao giữ grant A | Tái hiện ghi A sai | Có request/actor/time/readback và nguồn grant |
| LAB-16 | Sau thu hồi grant A | A âm và B dương, phiên mới | A bị chặn, B vẫn thành công |
| LAB-17 | INC-07 08:10 | Tile có, B bị chặn | Đúng nguyên nhân thiếu scope B |
| LAB-18 | INC-07 09:00 | Phiên mới B/A | B thành công, A bị chặn |
| LAB-19 | Time/payroll | TS-A/TS-B/L-07 | 4.400.000/5.300.000, tổng 9.700.000 |
| LAB-20 | PAY-LAP | Tự duyệt bảng/phát hành chi | Bị chặn |
| LAB-21 | Chuỗi các vai trò được cấp | Kiểm/ghi sổ/tạo file/duyệt chi | Đúng actor và bước, không gộp quyền |
| LAB-22 | OT-07/QL-A/HR | Xác nhận lịch sử, duyệt hồi tố | 2 giờ 14/07; HR duyệt 06/08 |
| LAB-23 | Sau OT/QL-A | Thử sửa current | Vẫn bị chặn |
| LAB-24 | Payroll | L-07 và RET-07 | L-07 giữ khóa; RET 150.000 CC-A |
| LAB-25 | Integration/payroll/bank | Replay OT/BK-RET | Không chi phí/khoản chi thứ hai |
| LAB-26 | BI-A | Headcount theo ngày | Chỉ A: 10 rồi 9 |
| LAB-27 | BI-AB | Headcount theo ngày | 10/7/17 rồi 9/8/17 |
| LAB-28 | BI-0 | Chạy report | Không dữ liệu được cấp |
| LAB-29 | Cả ba BI | Drill/detail/export salary | Không lương cá nhân |
| LAB-30 | TV-07/đích | Trạng thái theo hiệu lực | Không giảm sớm; từ 01/09 nghỉ việc trên bản sao |
| LAB-31 | Sau TV/U-07 | Login mới và giao dịch | Bị chặn ở các đường trong phạm vi |
| LAB-32 | Sau TV/lưu trữ | Đọc và thử sửa lịch sử | Đọc đúng scope, sửa trái quyền bị chặn |
| LAB-33 | Sau TV/BI-AB | Active headcount | A9/B7/tổng 16, không trộn nhánh |
| LAB-34 | Đối chiếu chức năng | Chi phí và tiền của ca | Tổng9.850.000, phải trả/tạm ứng 0 sau07/08 |

Một dòng gộp nhiều vai trò như LAB-21 phải triển khai thành nhật ký riêng theo actor/hành động. LAB-15 kỳ vọng tái hiện lỗi trên bản sao không có nghĩa lỗi là hành vi đúng trong hệ thống chuẩn; kết quả chuẩn sau sửa nằm ở LAB-16.

Các ca cố ý tạo lỗi, ca sửa và ca hồi quy không được cộng như các lần phát sinh lương/chứng từ mới của cùng nhánh. Giữ baseline và phạm vi để so kết quả.

## 15. Chẩn đoán khi lab không đạt

### 15.1. Tìm tầng hỏng trước khi đổi cấu hình

| Triệu chứng | Điều cần kiểm | Hướng xử lý có căn cứ |
|---|---|---|
| Không có NV-07 ở đích | Source approval, filter/quyền trích, paging, run, key mapping, xử lý đích | Xác định nơi mất đối tượng |
| Có hai người sau replay | Khóa/mapping và duplicate handling | Sửa theo quy trình dữ liệu, không chỉ ẩn report |
| Một người nhưng A/B sai | Effective dates, payload, mapping và history | So hai khoảng và as-of |
| B đúng nhưng CC-A | Default/mapping/correction | Sửa nguồn quy tắc đúng chỗ, giữ hold nếu ảnh hưởng lương |
| Không tìm CC-B | Dữ liệu chủ/context/validity | MAP-07, đồng bộ phụ thuộc trước |
| Tile có nhưng B bị chặn | App/action/scope của U-07 | INC-07, sửa đúng grant B |
| A vẫn ghi được | Role/group/relationship/delegation/đích khác | Truy và thu hồi đúng nguồn |
| A bị chặn nhưng B cũng mất | Thu hồi nhầm role chứa quyền B | Khôi phục đúng phần B, không mở lại A |
| QL-B không nhận công B | Quan hệ Time/workflow, ngày/step, delegation | Không chỉ sửa profile manager khi chưa xác định |
| QL-A xác nhận OT nhưng có lại current | Scope quyền lịch sử quá rộng | Thu hẹp đúng đối tượng/hành động |
| PAY-LAP tự duyệt được | Quyền payroll/payment hoặc workflow/SoD | Kiểm đúng hệ thống và actor |
| TV status đúng nhưng login còn | Identity, account mapping, session, provisioning đích | Sửa truy cập; không xóa lịch sử |
| BI tổng đúng nhưng membership sai | As-of/join/model/reference | Kiểm NV-07 theo ngày |
| BI không dữ liệu | Quyền, filter, dataset tồn tại, trạng thái | Không tự ghi dân số0 |
| Export có lương | Data source/field/report/export rights | Lỗi quyền dù chart tổng hợp đúng |

Không sửa nhiều lớp cùng lúc rồi chỉ ghi “đã thành công”. Ghi từng thay đổi và ca hồi quy liên quan để biết nguyên nhân nào đã được xử lý.

### 15.2. Ba tình huống hay bị đóng nhầm

**Tình huống A:** MAP-07 monitor xanh nhưng CC-B còn gắn sai hoặc chưa có ký HR+kế toán. Chưa đủ đóng/mở hold. Cần readback và xác nhận đúng điều kiện.

**Tình huống B:** INC-07 B đã chạy nhưng A cũng chạy. Lỗi quyền chưa đạt, có thể đã mở quá scope. Giữ FAIL của A và sửa đúng nguồn.

**Tình huống C:** Sau TV-07, U-07 bị chặn nhưng vai trò lưu trữ cũng mất lịch sử. Chưa đạt toàn bộ yêu cầu. Chặn người nghỉ việc và giữ lịch sử đúng quyền phải cùng được chứng minh.

### 15.3. Mẫu defect có thể bàn giao

~~~text
DEFECT_ID:
TEST_ID_BRANCH_RUN:
BUSINESS_REQUIREMENT:
ACTOR_ACTION_OBJECT_SCOPE:
EFFECTIVE_DATE_EXECUTION_TIME:
ENVIRONMENT_APP_CHANNEL:
PRECONDITIONS_AND_SOURCE_TARGET_STATE:
REPRODUCTION_STEPS:
EXPECTED:
ACTUAL:
EVIDENCE_REQUEST_LOG_READBACK:
CLASSIFICATION: DATA / MAPPING / REPLICATION / AUTHORIZATION /
                WORKFLOW / SESSION_IDENTITY / REPORT / CHUA_XAC_DINH
ROOT_CAUSE_VERIFIED:
APPROVED_CHANGE_REFERENCE:
FIX_APPLIED_BY_WHEN:
RETEST_POSITIVE_RESULT:
RETEST_NEGATIVE_RESULT:
DATA_COST_PAYMENT_IMPACT:
OPEN_ITEMS_AND_OWNER:
~~~

Phân loại là kết quả điều tra, không chỉ là tên nhóm nhận ticket. Nếu chưa đủ chứng cứ, ghi chưa xác định thay vì cấp role rộng hoặc sửa master thử nhiều lần.

## 16. Bài thực hành độc lập

### 16.1. Đề nộp

Dùng dữ kiện HR-07 ở mục 2 và môi trường giả lập được cấp. Nếu chưa có tenant, nộp kế hoạch và expected results; để actual/evidence execution ở trạng thái chưa thực hiện.

Nhiệm vụ:

1. Lập sơ đồ hệ thống thực tế và map NV-07, U-07, hai khoảng phân công, CC-A/B, các actor và app. Đánh dấu khóa/account chưa xác nhận.
2. Thiết kế một lần tuyển TD-07 và một lần replay cùng mã/nội dung. Chỉ rõ cách chứng minh không nhân đôi người.
3. Lập ca U-07 ngày 15/07: A dương, B âm, tự duyệt âm và lương người khác âm. Nêu fixture làm ca âm có ý nghĩa.
4. Lập chuỗi DC-07: nguồn, truyền, đích, khoảng ngày và quyền. Phân biệt duyệt 13/07 với hiệu lực 16/07.
5. Viết biên bản MAP-07 trước/sau, giữ hold và điều kiện HR+kế toán ký. Giải thích vì sao không fallback toàn tháng A.
6. Trên bản sao, thiết kế tái hiện grant A còn sót và cách truy nguồn. Nêu cặp ca sau thu hồi bằng phiên mới.
7. Lập hồ sơ INC-07 với before 08:10 và after 09:00. Chỉ rõ kết quả còn thiếu nếu chỉ có ảnh B thành công.
8. Thiết kế QL-B duyệt công B và QL-A xác nhận OT ngày 14/07 mà không sửa current profile.
9. Lập chuỗi quyền PAY-LAP, PAY-DUYET, kế toán, thủ quỹ và người duyệt chi. Chọn ca âm tự duyệt/phát hành và đọc lại sau từ chối.
10. Đối chiếu L-07, RET-07, các chứng từ chi phí và tổng tiền. Nêu hai góc nhìn theo kỳ ghi sổ/tháng làm việc.
11. Lập ma trận headcount và thử salary drill/export cho BI-A/BI-AB/BI-0. Phân biệt no-data do quyền với số người bằng0.
12. Thiết kế TV-07 trên bản sao: trạng thái đích, login mới, session đang tồn tại, giao dịch và đọc lịch sử theo vai trò lưu trữ.
13. Chọn ba defect giả định, ghi kỳ vọng/thực tế, bằng chứng cần có, owner và ca hồi quy sau sửa. Không ghi defect giả như đã phát hiện thật.

Không cộng các lần chạy bản sao vào payroll của chuỗi chuẩn. Không phát sinh lương thường kỳ tháng 8 hoặc thêm lương do TV-07.

### 16.2. Phần tự đối chiếu

**1. Mapping phải thể hiện các lớp.** NV-07 là mã người của bài; U-07 là mã đăng nhập. Cần map chúng với person/employment/user/account thật của môi trường, không tự đồng nhất. NV-07/A và NV-07/B là hai khoảng, không chắc là assignmentIdExternal. App INC-07 và restriction field phải lấy từ cấu hình, không bịa ID SAP.

**2. Tuyển mới đạt khi người và dữ liệu đích đúng.** Sau TD-07 có một NV-07, ngày tuyển01/07, A/CC-A và account mapping đúng phạm vi. Replay cùng mã/nội dung vẫn một người, không mapping hoặc đối tượng đích thừa. Tổng message có thể tăng do retry, nên kiểm nghiệp vụ bằng khóa/readback.

**3. Ca quyền cần fixture hợp lệ.** U-07 tạo A thành công; B, tự duyệt và lương người khác bị chặn. Một request thiếu field không chứng minh scope B; một payroll result không tồn tại không chứng minh salary access. Ghi actor/request/time/channel và dữ liệu sau thao tác.

**4. Điều chuyển giữ ranh giới.** Ngày13/07 là duyệt, không phải chuyển. History A 01–15/07, B 16/07–31/08. Snapshot 15/07 A,16/07 và 31/07 B. Cùng một NV-07. Từ 16/07 U-07 B được/A bị chặn; QL-B duyệt công B; QL-A không sửa current.

**5. MAP-07 là thiếu reference.** Trước sửa cần nguồn đúng và đích thiếu CC-B, request/log cùng hold. Sau sửa cần CC-B hợp lệ, DC-07 xử lý, readback hai khoảng, không trùng/fallback và HR+kế toán ký trước mở hold. Không cấp role rộng để tạo master data bị thiếu; không đưa cả tháng về A vì sẽ sai phân bổ.

**6. Thu hồi phải trúng nguồn grant.** Tái hiện U-07 ghi A sai trên bản sao sau 16/07, có request và readback. Tìm role/group/relationship/delegation hoặc grant tại app thực sự. Sau sửa được duyệt và phiên mới: A bị chặn, B vẫn làm được, không side effect mới. Chỉ xóa một role có tên A chưa đủ nếu nguồn khác còn cấp.

**7. INC-07 phải có cả hai phía.** Before 08:10 tile có nhưng B bị chặn, thiếu scope B. After 09:00 phiên mới B thành công và A bị chặn. Một ảnh B thành công thiếu ca âm A, thiếu nguồn sửa/quyền hiệu lực và có thể thiếu before. Không đổi dữ liệu phân công để chữa authorization.

**8. Trách nhiệm lịch sử không là quyền current.** QL-B duyệt công B theo bước và scope. QL-A xác nhận2 giờ ngày 14/07 vào 05/08; HR duyệt 06/08. QL-A vẫn không sửa current NV-07. RET-07 về CC-A theo ngày công, không theo đơn vị hiện tại B.

**9. Quyền lập không bao gồm quyền duyệt/chi.** PAY-LAP chuẩn bị nhưng tự duyệt bảng hoặc phát hành lệnh chi phải bị chặn. PAY-DUYET kiểm tra; kế toán ghi sổ; thủ quỹ tạo tệp; người được ủy quyền độc lập duyệt chi. Readback trạng thái bảng/tệp, audit actor và không có khoản chi mới sau ca âm. Không dùng account gộp toàn bộ bước rồi gọi là độc lập.

**10. Số tiền không đổi do ca quyền.**

~~~text
TS-A: (80 + 8) × 50.000 = 4.400.000.
TS-B: 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000.
L-07: 9.700.000.
RET-07: 2 × 75.000 = 150.000, CC-A.
L-07 khóa giữ nguyên.
Theo kỳ ghi sổ: tháng 7 9.700.000; tháng 8 của ca 150.000.
Theo tháng làm việc sau hồi tố: A 4.550.000 + B 5.300.000 = 9.850.000.
Hai tệp: 8.700.000 + 150.000 = 8.850.000.
Cộng ứng 1.000.000 = tiền ra 9.850.000.
Sau 07/08: phải trả 0, tạm ứng 0.
~~~

Không cộng lại 8 giờ phép vào 184, không tính lương người nền hoặc lương thường kỳ tháng 8. File receipt chưa thay BK evidence. Replay OT/BK-RET không tạo lần chi thứ hai.

**11. Đúng số và đúng quyền là hai kết luận.**

| Mốc | A/B/tổng của BI-AB | BI-A | BI-0 |
|---|---|---|---|
| 15/07 | 10/7/17 | Chỉ A=10 | Không dữ liệu |
| 16/07,31/07 | 9/8/17 | Chỉ A=9 | Không dữ liệu |
| Sau TV-07 trên bản sao | 9/7/16 | Chỉ A=9 | Không dữ liệu |

Cả ba không salary detail/export. BI-0 không được cấp dữ liệu không có nghĩa NS01 không có người. BI-A không được grand total toàn công ty trong phạm vi ca. Đếm record history của NV-07 mà không lọc ngày có thể đếm hai lần.

**12. TV-07 cần cùng lúc chặn và giữ.** Từ 01/09 trên bản sao, trạng thái việc làm ở đích đúng, U-07 login/giao dịch bị chặn trên các đường có thật; kiểm session theo kiến trúc. Vai trò lưu trữ đọc đúng lịch sử, không sửa/xuất ngoài thiết kế. Active headcount 16 nhưng hồ sơ NV-07 không bị xóa chỉ để giảm số.

**13. Defect cần ca hồi quy.** Ví dụ “A vẫn ghi được” cần truy grant và sau sửa test A âm/B dương. “MAP monitor xanh nhưng thiếu ký” giữ hold, hoàn tất readback/signoff. “BI chart đúng nhưng export lương” là FAIL quyền, sửa data/report access rồi kiểm lại chart và export. Khi chỉ lập kịch bản, ghi defect giả định, không tạo báo cáo phát hiện thực tế.

## 17. Điều kiện nghiệm thu và bàn giao

### 17.1. Tiêu chí hoàn thành toàn bài

- Mọi hệ thống/app trong phạm vi có tên và phiên bản, không suy quyền xuyên hệ thống.
- Mọi actor được map, account thử và scope rõ.
- Tuyển mới và replay giữ một NV-07.
- DC-07 đúng hai khoảng, cùng định danh và đúng CC/duyệt công.
- Quyền chuyển A→B có ca dương/âm đúng mốc và cách tái hiện thời gian rõ.
- Grant A còn sót được truy/thu hồi đúng nguồn, phiên mới kiểm lại.
- MAP-07 xử lý đúng reference, hold và xác nhận HR+kế toán.
- INC-07 có before/after, B được/A bị chặn.
- Hồi tố giữ trách nhiệm lịch sử QL-A, HR duyệt, không regrant current hoặc sửa L-07.
- Phân tách lập/kiểm/ghi sổ/tạo file/duyệt chi được chứng minh bằng actor.
- Headcount và BI scope đạt; salary không lộ qua các kênh thử.
- TV-07 là nhánh riêng, không thêm lương; U-07 bị chặn và lịch sử đọc đúng quyền.
- Số liệu/chứng từ không tăng do retry hoặc ca quyền.
- Ca chưa chạy/BLOCKED có lý do và owner, không được gộp vào PASS.

Danh sách này là tiêu chí, không phải tuyên bố hệ thống đã đạt. Một bài nộp kế hoạch đầy đủ có thể chưa có kết quả thực thi; cần ghi trạng thái đó trung thực.

### 17.2. Bảng bàn giao ngắn

| Nhóm | Người nhận cần thấy |
|---|---|
| HR | Người/sự kiện/hiệu lực và lịch sử đúng; OT-07 duyệt đúng |
| Tích hợp | Run/request, lỗi MAP-07, replay và xác nhận/readback |
| Quản trị quyền | Grant trước/sau, scope A/B, app thực tế và phiên mới |
| Payroll | L-07 khóa, RET 150.000, đầu vào đã duyệt, ca SoD |
| Kế toán | Hai khoảng truy đến CC và chứng từ; signoff mở hold |
| Thanh toán | File đúng dòng, người lập/duyệt độc lập, BK evidence, không trùng |
| Báo cáo | Headcount theo ngày, scope BI, drill/export không salary |
| Lưu trữ/identity | TV-07, account/session bị chặn, lịch sử đúng scope |

Không nhất thiết người nhận nào cũng được xem lương cá nhân hoặc toàn bộ log. Bàn giao phần họ có quyền và liên kết bằng chứng hạn chế khi cần.

### 17.3. Mẫu kết luận thực thi

~~~text
LAB_RUN:
ENVIRONMENT_AND_BRANCHES:
EXECUTION_PERIOD_TIMEZONE:
SYSTEMS_AND_APPS_IN_SCOPE:
ACTORS_ACCOUNT_MAPPING:
PLANNED_CASES:
EXECUTED_PASS:
EXECUTED_FAIL:
BLOCKED:
NOT_EXECUTED:
TD07_IDENTITY_AND_REPLAY:
DC07_INTERVALS_AND_TARGET_READBACK:
A_TO_B_POSITIVE_NEGATIVE:
INHERITED_A_GRANT_BEFORE_AFTER:
MAP07_HOLD_REPLAY_SIGNOFF:
INC07_0810_0900_EVIDENCE:
OT07_RET07_AND_SOD:
COST_PAYMENT_CHECKPOINTS:
BI_COUNTS_SCOPE_DETAIL_EXPORT:
TV07_LOGIN_TRANSACTIONS_ARCHIVE:
OPEN_DEFECTS_AND_OWNERS:
EVIDENCE_INDEX:
CONCLUSION: CHUA_THUC_HIEN
SIGNOFF_BY_SCOPE:
~~~

Kết luận cần nêu phạm vi đã chứng minh và phần còn mở. Một job xanh, một lần đăng nhập thành công hoặc một tổng số đúng không thay cho bộ bằng chứng của cả vòng đời và từng vai trò.
