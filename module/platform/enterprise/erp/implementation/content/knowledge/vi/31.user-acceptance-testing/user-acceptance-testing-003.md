# Dữ liệu, tài khoản và phân quyền đúng vai trò

## Mục tiêu học tập

Sau bài học, người dùng chủ chốt và nhóm triển khai có thể:

1. Xác nhận dữ liệu nhân sự, quyết định điều chuyển, trung tâm chi phí và khoảng hiệu lực được ghi nhận chính xác.
2. Kiểm tra dữ liệu công, phép, làm thêm, phụ cấp, tạm ứng và kết quả tính lương theo quy tắc đã duyệt.
3. Đối chiếu bảng lương với công nợ phải trả, bút toán chi phí, tệp chi và sao kê ngân hàng.
4. Kiểm tra tài khoản đăng nhập, vai trò và phạm vi dữ liệu theo đơn vị, trung tâm chi phí và thời điểm hiệu lực.
5. Xác nhận quyền được cấp và quyền phải từ chối trên ứng dụng nghiệp vụ, Fiori, báo cáo và tệp xuất.
6. Kiểm thử xử lý hồi tố mà không mở lại kỳ đã khóa hoặc cấp lại quyền quản lý hồ sơ hiện tại.
7. Thu thập bằng chứng UAT, xử lý sai lệch và ký nghiệm thu theo trách nhiệm của HR, quản lý đơn vị, kế toán, vận hành và phân tích dữ liệu.

Bài thuộc chương **Nghiệm thu người dùng** của module **ERP_IMPLEMENTATION**. ERP được triển khai để kết nối quy trình, dữ liệu, tích hợp, phân quyền, kiểm thử liên phòng ban và chuyển đổi hệ thống. Một quy trình chỉ được nghiệm thu khi dữ liệu đúng, người dùng đúng vai trò thực hiện được công việc, người không có quyền bị từ chối và kết quả được phản ánh nhất quán giữa phân hệ nghiệp vụ, kế toán, thanh toán và báo cáo. Trong nghiệp vụ nhân sự - tiền lương, một quyết định điều chuyển giữa kỳ có thể ảnh hưởng tới chấm công, phân bổ chi phí, người duyệt, báo cáo nhân sự và quyền truy cập. Nếu chỉ kiểm tra nhân viên đã chuyển đơn vị mà không kiểm tra ngày hiệu lực, bảng công, quyền cũ và bút toán, UAT chưa chứng minh được quy trình hoạt động đúng.

## 1. UAT kiểm tra điều gì?

### 1.1. Mục tiêu của nghiệm thu người dùng

User Acceptance Testing (UAT) xác nhận hệ thống hỗ trợ được quy trình thực tế và đáp ứng điều kiện nghiệp vụ mà người dùng có trách nhiệm chấp nhận. UAT thường được thực hiện trên môi trường và dữ liệu đã được chuẩn bị, với vai trò đại diện cho người dùng thật.

Với bài toán dữ liệu, tài khoản và phân quyền, UAT cần trả lời:

- Hồ sơ nhân viên và các quyết định có đúng người, đúng mã và đúng ngày hiệu lực không?
- Dữ liệu công, phép, làm thêm và phụ cấp có được ghi nhận đúng đơn vị, đúng kỳ và đúng người duyệt không?
- Lương được tính đúng theo dữ liệu đã duyệt và có thể giải thích tới bảng công không?
- Người lập, người duyệt, kế toán ghi sổ, thủ quỹ và người duyệt chi có được tách biệt không?
- Khi nhân viên chuyển đơn vị, quyền cũ được thu hồi và quyền mới được cấp đúng thời điểm không?
- Báo cáo nhân sự có đúng số người, đúng phạm vi và không làm lộ lương cá nhân không?
- Khi có dữ liệu đến muộn hoặc hồi tố, hệ thống có giữ lịch sử, tạo phần chênh lệch và không ghi nhận trùng không?

### 1.2. Phân biệt kiểm thử chức năng và UAT

Kiểm thử chức năng xác minh một chức năng thực hiện đúng yêu cầu kỹ thuật. UAT xác minh người dùng có thể hoàn thành quy trình bằng dữ liệu và vai trò thực tế, kết quả có thể đối soát và ngoại lệ được xử lý theo chính sách.

Ví dụ, chức năng điều chuyển có thể lưu được đơn vị B. UAT còn phải xác nhận:

- Quyết định DC-07 có hiệu lực đúng ngày 16/07.
- Khoảng phân công A kết thúc ngày 15/07, khoảng B bắt đầu ngày 16/07, không hở hoặc chồng lấn.
- QL-A không còn quyền sửa hồ sơ hiện tại sau điều chuyển.
- QL-B có thể duyệt công của đơn vị B từ ngày hiệu lực.
- Chi phí tiền lương được phân bổ theo ngày làm việc gốc.
- Báo cáo số người chuyển đúng giữa hai đơn vị.

### 1.3. Người dùng ký nghiệm thu theo bằng chứng

Không ký UAT chỉ vì người dùng đăng nhập được hoặc màn hình hiển thị thành công. Mỗi kịch bản cần:

1. Điều kiện đầu vào và dữ liệu đã chuẩn bị.
2. Vai trò/tài khoản được dùng.
3. Các bước thực hiện.
4. Kết quả mong đợi.
5. Kết quả thực tế.
6. Bằng chứng: mã giao dịch, log, bảng công, bảng lương, bút toán, báo cáo hoặc ảnh màn hình.
7. Kết luận Pass/Fail/Blocked và người xác nhận.

Lỗi phân quyền phải được thử cả đường cho phép lẫn đường từ chối. Một thao tác bị chặn đúng là kết quả kiểm thử đạt, không phải lỗi hệ thống.

## 2. Dữ liệu nhân sự và khoảng hiệu lực điều chuyển

### 2.1. Hồ sơ nhân viên và quyết định

Ca thực hành HR-07 dùng công ty giả lập NS01, giờ Việt Nam và tiền VND. Các mức tiền, lịch công và cách hạch toán chỉ dùng để kiểm thử; bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Không dùng hồ sơ, tài khoản hay thông tin ngân hàng thật. NV-07 vào làm ngày 01/07/2026 theo quyết định TD-07, mã đăng nhập U-07. Đơn vị A dùng trung tâm chi phí CC-A; đơn vị B dùng CC-B. Quyết định điều chuyển DC-07 được duyệt ngày 13/07 và có hiệu lực từ 00:00 ngày 16/07.

| Khóa phân công | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Một nhân viên có hai bản ghi phân công theo thời gian, nhưng vẫn là một nhân viên duy nhất. Không tạo hồ sơ nhân viên mới chỉ vì chuyển đơn vị. Khóa hồ sơ/phân công phải giữ được lịch sử để báo cáo theo thời điểm và truy vết quyết định.

### 2.2. Kiểm tra ngày hiệu lực

UAT cần xác nhận:

- TD-07 tạo đúng một hồ sơ NV-07 có ngày vào làm 01/07.
- DC-07 được duyệt ngày 13/07 nhưng không có hiệu lực trước ngày 16/07.
- Khoảng A bao gồm hết ngày 15/07.
- Khoảng B bắt đầu từ 00:00 ngày 16/07.
- Không có ngày nào đồng thời thuộc cả hai khoảng.
- Không có khoảng trống giữa hai khoảng.
- Đơn vị và trung tâm chi phí đi cùng khoảng hiệu lực.
- Người duyệt công thay đổi từ QL-A sang QL-B đúng ngày.

Kiểm tra tại ba thời điểm: 15/07, 16/07 và 31/07. Không chỉ nhìn giá trị hiện tại của hồ sơ; cần mở lịch sử hiệu lực hoặc báo cáo phân công theo ngày.

### 2.3. Gửi lại quyết định và chống tạo trùng

Nhập lại TD-07 hoặc DC-07 với cùng mã và cùng nội dung chỉ được tạo một nhân viên hoặc một quyết định/phân công có hiệu lực. Hệ thống phải nhận diện bản tin đã xử lý và trả lại kết quả hiện có.

Nếu cùng mã quyết định nhưng nội dung khác, ví dụ đổi ngày hiệu lực hoặc trung tâm chi phí, hệ thống phải trả xung đột hoặc yêu cầu quy trình sửa có thẩm quyền. Không âm thầm ghi đè lịch sử.

### 2.4. Lỗi ánh xạ trung tâm chi phí MAP-07

Một nhánh lỗi độc lập: hệ thống đích chưa có CC-B khi nhận DC-07.

Kết quả mong đợi:

1. Ghi ngoại lệ MAP-07, nêu rõ thiếu mapping CC-B.
2. Chặn chốt lương của hồ sơ NV-07 cho đến khi ánh xạ được sửa.
3. Không tự gán toàn bộ tháng 7 về CC-A.
4. Đồng bộ/bổ sung CC-B theo quy trình dữ liệu chủ.
5. Gửi bù DC-07 với cùng tham chiếu nghiệp vụ.
6. Chạy lại xử lý và đối chiếu hai khoảng hiệu lực.
7. HR và kế toán cùng ký xác nhận trước khi bỏ chặn.

Đây là nhánh kiểm thử lỗi ánh xạ, không cộng thêm chi phí vào kết quả bảng lương chính. Sau khi khôi phục, phải xác nhận chỉ có một phân công A và một phân công B đúng khoảng ngày.

## 3. Dữ liệu chấm công và tính lương

### 3.1. Quy tắc tính trong ca thực hành

Các mức dưới đây chỉ dùng để kiểm thử, không phải quy định trả lương thực tế:

- Lịch giả lập từ thứ Hai đến thứ Sáu, 8 giờ mỗi ngày.
- Giờ thường: 50.000 đồng/giờ.
- Phép có lương: 50.000 đồng/giờ.
- Làm thêm đã duyệt: 75.000 đồng/giờ, nằm ngoài giờ thường.
- Ngày 09/07 nghỉ 8 giờ phép có lương.
- Số dư phép đầu tháng 16 giờ, cuối tháng 8 giờ.
- Phụ cấp một lần 200.000 đồng tính cho đơn vị B.
- Không có phụ cấp khác.
- Bảng công đầu vào đã được duyệt lúc 18:00 ngày 31/07.

### 3.2. Bảng công đã duyệt

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ làm thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |
| **Tổng** |  | **176** | **8** | **4** | **200.000** | **9.700.000** |

Chốt 184 giờ theo lịch, gồm 176 giờ thực làm trong ca và 8 giờ phép có lương. Bốn giờ làm thêm của đơn vị B diễn ra ngày 21/07 và được tính ngoài giờ thường. QL-A và QL-B đã duyệt phần công của đơn vị mình trước khi khóa bảng công lúc 18:00 ngày 31/07.

### 3.3. Tự tính để đối chiếu

**TS-A / CC-A**

- Giờ thường: 80 × 50.000 = 4.000.000 đồng.
- Phép có lương: 8 × 50.000 = 400.000 đồng.
- Tổng TS-A: 4.000.000 + 400.000 = **4.400.000 đồng**.

**TS-B / CC-B**

- Giờ thường: 96 × 50.000 = 4.800.000 đồng.
- Làm thêm: 4 × 75.000 = 300.000 đồng.
- Phụ cấp một lần: 200.000 đồng.
- Tổng TS-B: 4.800.000 + 300.000 + 200.000 = **5.300.000 đồng**.

**Tổng chi phí bảng lương L-07**

4.400.000 + 5.300.000 = **9.700.000 đồng**.

Kiểm tra phép: số dư đầu 16 giờ − 8 giờ đã nghỉ = **8 giờ** cuối tháng. Không trừ giờ phép lần thứ hai khỏi số giờ lương vì phép có lương đã được tính trong TS-A.

### 3.4. Kiểm soát người duyệt công

| Ngày | Người dùng | Thao tác được phép | Thao tác phải từ chối |
|---|---|---|---|
| 15/07 | U-07 | Nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 | Nhập yêu cầu cho B | Ghi cho A |
| 16/07 | QL-B | Duyệt công của B | Không tự mở rộng quyền duyệt công sang quyền sửa hồ sơ |
| 16/07 | QL-A | Tra cứu lịch sử nếu được cấp quyền | Sửa hồ sơ hiện tại NV-07 ở B |

Quyền nhập công, quyền duyệt công và quyền xem lương là các quyền khác nhau. Không suy ra một quyền từ quyền khác.

## 4. Nghiệm thu bảng lương L-07, tạm ứng và ghi sổ

### 4.1. Tách nhiệm vụ trong quy trình lương

Ca thực hành quy định:

- QL-A và QL-B duyệt công của đơn vị mình trước khi khóa.
- PAY-LAP lập bảng lương nhưng không được duyệt bảng hoặc phát hành lệnh chi.
- PAY-DUYET kiểm tra và duyệt bảng lương.
- Kế toán ghi sổ.
- Thủ quỹ lập tệp chi.
- Người được ủy quyền duyệt chi độc lập.

UAT phải kiểm tra cả hành động được phép và bị từ chối. Nếu PAY-LAP tự duyệt bảng hoặc tự phát hành tệp chi, quy trình không đạt dù số tiền tính đúng.

### 4.2. Tạm ứng ADV-07

Ngày 10/07, NV-07 nhận tạm ứng ADV-07 là 1.000.000 đồng. Số dư tạm ứng và lương phải trả đầu kỳ đều bằng 0.

Bút toán tạm ứng:

| Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---:|
| ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |

Khi bảng lương được duyệt, khoản tạm ứng được cấn trừ một lần. Không vừa trừ khỏi số phải trả vừa tạo thêm một khoản giảm chi phí.

### 4.3. Bảng lương và bút toán ngày 31/07

| Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---:|
| JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |

Sau hai bút toán chi phí, tổng lương phải trả là 9.700.000 đồng. Sau OFF-07, tạm ứng về 0 và lương phải trả còn **8.700.000 đồng**.

### 4.4. Tệp chi CHI-07 và bằng chứng ngân hàng

Tệp CHI-07 có đúng một dòng cho NV-07 với số tiền 8.700.000 đồng. Biên nhận cho biết tệp đã được tiếp nhận không đủ để kết luận đã thanh toán hoặc tất toán công nợ.

Chỉ đối chiếu khi có sao kê BK-07 ngày 03/08:

| Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---:|
| BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |

Sau BK-07, lương phải trả còn 0. Không ghi nhận đã thanh toán chỉ dựa vào trạng thái “đã gửi tệp”.

### 4.5. Bảng đối chiếu số dư

| Khoản mục | Trước xử lý | Sau JL-07-A/B | Sau OFF-07 | Sau BK-07 |
|---|---:|---:|---:|---:|
| Chi phí lương ghi nhận | 0 | 9.700.000 | 9.700.000 | 9.700.000 |
| Tạm ứng còn mở | 0 | 0 | 0 | 0 |
| Lương phải trả | 0 | 9.700.000 | 8.700.000 | 0 |
| Tiền đã chi cho tạm ứng | 0 | 1.000.000 | 1.000.000 | 1.000.000 |
| Tiền chi trả qua CHI-07 | 0 | 0 | 0 | 8.700.000 |

Tổng tiền ra liên quan đến NV-07 ở giai đoạn này gồm 1.000.000 đồng tạm ứng đã chi và 8.700.000 đồng thanh toán ròng sau cấn trừ.

## 5. Xử lý hồi tố OT-07 và trả bổ sung

### 5.1. Phát hiện giờ làm thêm bị bỏ sót

Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm ngày 14/07. Đây là ngày NV-07 còn thuộc A/CC-A. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố.

Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A. QL-A xác nhận dữ liệu công thuộc khoảng thời gian mình phụ trách; HR kiểm tra và duyệt điều chỉnh; nhóm lương đọc phiếu OT-07 đã duyệt để chạy hồi tố.

### 5.2. Tính phần chênh lệch

2 giờ × 75.000 đồng/giờ = **150.000 đồng**.

Giữ nguyên bảng L-07 đã khóa. Bảng RET-07 chỉ ghi phần chênh lệch 150.000 đồng trong tháng 8 và phân bổ về CC-A theo ngày làm việc gốc. Người duyệt bác phương án chuyển khoản này sang CC-B.

### 5.3. Bút toán và tệp chi hồi tố

| Chứng từ | Ngày | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| JL-RET-07 | 06/08 | Chi phí CC-A | Lương phải trả | 150.000 |
| BK-RET-07 | 07/08 | Lương phải trả | Tiền gửi | 150.000 |

Tệp CHI-RET-07 có đúng một dòng 150.000 đồng cho NV-07. Phát lại OT-07 hoặc thông báo BK-RET-07 không được sinh bảng, chi phí, dòng tệp chi hoặc khoản thanh toán thứ hai.

### 5.4. Đối chiếu sau hồi tố

Sau ngày 07/08:

- Lương phải trả = 0.
- Tạm ứng = 0.
- Tổng hai tệp lương: CHI-07 8.700.000 + CHI-RET-07 150.000 = **8.850.000 đồng**.
- Cộng khoản tạm ứng đã chi trước đó 1.000.000 đồng, tổng tiền ra = **9.850.000 đồng**.

Không nhầm tổng tệp chi 8.850.000 đồng với tổng tiền ra 9.850.000 đồng; khoản chênh 1.000.000 đồng là tạm ứng đã chi trước kỳ thanh toán lương.

## 6. Phân quyền đúng vai trò theo thời điểm

### 6.1. Quyền phải được xét theo cả vai trò và ngày hiệu lực

Một nhân viên có thể đổi đơn vị nhưng vẫn giữ mã nhân viên và tài khoản đăng nhập. Hệ thống cần xác định quyền theo:

- Danh tính người dùng và mã nhân viên.
- Vai trò được cấp và nguồn cấp vai trò.
- Đơn vị/trung tâm chi phí trong khoảng hiệu lực.
- Ngày giao dịch và trạng thái hồ sơ.
- Quyền nhập, xem, sửa, duyệt, ghi sổ hoặc xuất.
- Phân hệ/ứng dụng mà người dùng đang thao tác.

Quyền xem hồ sơ HR không tự động cấp quyền ghi giao dịch trên ứng dụng nghiệp vụ. Tương tự, quyền xem báo cáo tổng hợp không cho phép xem lương cá nhân hoặc xuất tệp lương.

### 6.2. Ma trận quyền U-07 và quản lý đơn vị

| Thời điểm | Vai trò | Được phép | Phải từ chối |
|---|---|---|---|
| 15/07 | U-07 | Nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công, xem lương người khác |
| 16/07 | U-07 | Nhập yêu cầu công việc cho B | Ghi cho A |
| 16/07 | QL-B | Duyệt công B | Sửa hồ sơ hiện tại của NV-07 ngoài phạm vi |
| 16/07 | QL-A | Truy cập lịch sử trong phạm vi được cấp | Sửa hồ sơ hiện tại NV-07 ở B |
| 06/08 | Nhóm lương | Đọc OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07 hoặc tự duyệt tệp chi |
| 01/09 | Người có quyền lưu trữ | Tra cứu lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau khi nghỉ việc |

### 6.3. Kiểm tra quyền cũ còn sót

Trong nhánh thử riêng, giữ nhầm vai trò A trên bản sao để tái hiện lỗi quyền sau điều chuyển. Sau đó:

1. Ghi nhận mã yêu cầu, người thực hiện, thời gian và kết quả trước/sau.
2. Xác định nguồn cấp role cũ, không chỉ xóa quyền ở một màn hình.
3. Thu hồi đúng assignment cũ.
4. Xác nhận quyền mới B đã được duyệt và gán đúng phạm vi.
5. Đăng xuất hoặc kết thúc session cũ.
6. Đăng nhập phiên mới và kiểm tra lại.
7. Xác nhận quyền cho B thành công, quyền cho A vẫn bị từ chối.

Không kết luận thu hồi thành công chỉ vì role không còn hiển thị trong một màn hình; phải kiểm tra các ứng dụng theo phạm vi cấu hình thực tế và session/token đang hoạt động.

### 6.4. Nhánh Fiori và lỗi thiếu phạm vi B

Đây là nhánh kiểm thử quyền ứng dụng riêng:

- Sau điều chuyển, U-07 vẫn nhìn thấy ứng dụng Fiori nhưng thao tác cho B bị từ chối lúc 08:10 ngày 16/07.
- Phiếu INC-07 cho thấy vai trò mới thiếu phạm vi B.
- Sau khi được duyệt và chỉnh đúng phạm vi, thử lại lúc 09:00 bằng phiên mới.
- Yêu cầu cho B thành công.
- Yêu cầu cho A vẫn bị từ chối.
- Đính kèm cả kết quả bị từ chối trước sửa và kết quả sau sửa.

Ứng dụng vẫn hiển thị không đồng nghĩa người dùng có quyền thực hiện giao dịch. Cần kiểm tra cả tile/app access và quyền nghiệp vụ ở thao tác thực tế.

### 6.5. Nhánh kết thúc hợp đồng TV-07

TV-07 có hiệu lực từ 00:00 ngày 01/09. Thử trên bản sao, không tính thêm lương:

- Khóa đăng nhập U-07 theo thời điểm hiệu lực.
- Thu hồi session/token và quyền giao dịch.
- Thu hồi quyền xem dữ liệu hiện tại; chỉ người có quyền lưu trữ được tra lịch sử theo phạm vi.
- Kiểm tra báo cáo, export và ứng dụng tích hợp không còn cấp quyền hoạt động cho U-07.
- Giữ lại lịch sử và audit theo chính sách lưu trữ.

Nhánh này độc lập với bảng lương tháng 7 và khoản hồi tố; không cộng thêm chi phí hoặc thanh toán.

## 7. Báo cáo nhân sự và bảo vệ dữ liệu lương

### 7.1. Đối chiếu số người theo ngày

Để kiểm tra headcount, bổ sung 9 nhân viên nền ở A và 7 nhân viên nền ở B, không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử.

| Ngày | Đơn vị A | Đơn vị B | Tổng nhân viên duy nhất |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau khi TV-07 có hiệu lực 01/09 | 9 | 7 | 16 |

Ngày 15/07 NV-07 thuộc A; từ 16/07 NV-07 thuộc B. Sau khi TV-07 có hiệu lực, NV-07 không còn thuộc headcount đang làm việc. Tổng nhân viên duy nhất không được đếm NV-07 hai lần chỉ vì có hai bản ghi phân công.

### 7.2. Quyền báo cáo BI-A, BI-AB và BI-0

| Tài khoản BI | Phạm vi số người được xem | Quyền lương cá nhân |
|---|---|---|
| BI-A | Chỉ số người tổng hợp của A | Không được xem qua drill-down hoặc export |
| BI-AB | Số người tổng hợp của cả A và B | Không được xem qua drill-down hoặc export |
| BI-0 | Không thấy dữ liệu nhân sự | Không được xem |

UAT phải thử trên báo cáo, drill-down, API và xuất tệp. Không được suy ra quyền xem lương cá nhân từ quyền xem headcount tổng hợp.

### 7.3. Đối chiếu chi phí theo kỳ ghi sổ và tháng làm việc

Hai báo cáo trả lời hai câu hỏi khác nhau:

| Cách nhìn | Tháng 7 | Tháng 8 | Tổng |
|---|---:|---:|---:|
| Theo kỳ ghi sổ | 9.700.000 | 150.000 | **9.850.000** |
| Theo tháng làm việc sau hồi tố | CC-A 4.550.000 + CC-B 5.300.000 | — | **9.850.000** |

Theo kỳ ghi sổ, L-07 ghi nhận 9.700.000 đồng trong tháng 7; JL-RET-07 ghi thêm 150.000 đồng trong tháng 8. Theo tháng làm việc, 150.000 đồng hồi tố được phân bổ về CC-A vì phát sinh ngày 14/07 trong khoảng NV-07 thuộc A. Chi phí theo đơn vị là CC-A 4.550.000 đồng và CC-B 5.300.000 đồng.

Không đưa toàn bộ khoản hồi tố sang CC-B chỉ vì bảng RET-07 được chạy trong tháng 8. Không cộng thêm bảng lương thường kỳ tháng 8 vì phạm vi đối chiếu chỉ gồm chứng từ được nêu trong ca.

## 8. Quy trình UAT và bằng chứng cần nộp

### 8.1. Chuẩn bị trước UAT

1. Xác nhận môi trường thử và baseline cấu hình.
2. Nạp hồ sơ NV-07, TD-07, DC-07, đơn vị A/B và CC-A/CC-B.
3. Chuẩn bị tài khoản U-07, QL-A, QL-B, PAY-LAP, PAY-DUYET và các tài khoản BI theo vai trò.
4. Chuẩn bị dữ liệu công TS-A/TS-B, phép, OT-07, ADV-07 và các chứng từ liên quan.
5. Xác nhận người duyệt, hạn mức và phân tách nhiệm vụ.
6. Chuẩn bị snapshot trước test và quy tắc reset cho nhánh độc lập.
7. Thống nhất người ghi bằng chứng và người ký nghiệm thu.

### 8.2. Thực hiện theo chuỗi nghiệp vụ

**HR:** kiểm tra TD-07, DC-07, ngày hiệu lực và lịch sử phân công.

**Quản lý đơn vị:** xác nhận TS-A/TS-B và quyền duyệt đúng khoảng thời gian.

**Payroll:** lập L-07 từ dữ liệu đã khóa; kiểm tra công thức, phụ cấp, tạm ứng và kết quả ròng.

**Finance/Accounting:** kiểm tra JL-07-A, JL-07-B, OFF-07, số dư phải trả và đối chiếu GL.

**Treasury/Payment:** kiểm tra CHI-07, phân tách người lập/người duyệt và xác nhận BK-07.

**HR/Payroll hồi tố:** xử lý OT-07 bằng RET-07, giữ nguyên L-07 và xác nhận CC-A.

**Security/Operations:** kiểm tra quyền U-07, QL-A, QL-B, Fiori, session và thu hồi quyền.

**Data Analytics:** kiểm tra headcount, phân bổ chi phí theo kỳ và quyền BI-A/BI-AB/BI-0.

### 8.3. Bằng chứng theo nhóm

| Nhóm | Bằng chứng cần nộp |
|---|---|
| ERP nghiệp vụ | Đối chiếu bảng công, tiền lương và sổ cái |
| ERP triển khai | Nhật ký lỗi ánh xạ MAP-07, lần gửi bù và biên bản thử lại |
| SAP Functional | Truy hai khoảng hiệu lực A/B tới chứng từ chi phí |
| SAP Operations | Chứng minh quyền cũ đã bị thu hồi và giao dịch mới chạy được |
| SAP Data Analytics | Đối chiếu số người theo ngày với chi phí theo kỳ, kèm kết quả thử quyền |
| Treasury/Payment | CHI-07, BK-07, CHI-RET-07 và BK-RET-07 |
| Security | Ma trận vai trò, kết quả cho phép/từ chối, INC-07 và bằng chứng session mới |

Không đưa hồ sơ, tài khoản hay thông tin ngân hàng thật vào bộ dữ liệu kiểm thử. Dùng dữ liệu giả lập theo ca HR-07.

## 9. Ma trận test UAT và tiêu chí nghiệm thu

### 9.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **HRU-01** | Nhập TD-07 lần đầu | Một hồ sơ NV-07, ngày vào làm 01/07 |
| **HRU-02** | Gửi lại TD-07 cùng nội dung | Không tạo nhân viên trùng |
| **HRU-03** | Nhập DC-07 | A kết thúc 15/07, B bắt đầu 16/07 |
| **HRU-04** | Gửi lại DC-07 cùng nội dung | Không tạo phân công trùng |
| **HRU-05** | Kiểm tra khoảng hiệu lực | Không hở, không chồng lấn |
| **HRU-06** | Thiếu CC-B khi nhận DC-07 | MAP-07, chặn chốt lương hồ sơ, không gán cả tháng về A |
| **HRU-07** | Đồng bộ CC-B và gửi bù DC-07 | Đối chiếu đúng hai khoảng; HR và kế toán ký trước bỏ chặn |
| **HRU-08** | Tính TS-A | 4.400.000 đồng |
| **HRU-09** | Tính TS-B | 5.300.000 đồng |
| **HRU-10** | Kiểm tra phép | 16 giờ đầu − 8 giờ nghỉ = 8 giờ cuối |
| **HRU-11** | PAY-LAP tự duyệt bảng lương | Bị từ chối |
| **HRU-12** | Đối chiếu L-07 và OFF-07 | Chi phí 9.700.000, tạm ứng 0, phải trả 8.700.000 |
| **HRU-13** | Chỉ có biên nhận tệp CHI-07 | Chưa tất toán phải trả |
| **HRU-14** | Đối chiếu BK-07 ngày 03/08 | Phải trả về 0 |
| **HRU-15** | Phát lại OT-07 | Không tạo hồi tố trùng |
| **HRU-16** | Tính RET-07 | 2 × 75.000 = 150.000, phân bổ CC-A |
| **HRU-17** | Phát lại thông báo BK-RET-07 | Không ghi nhận thanh toán lần hai |
| **HRU-18** | Kiểm tra U-07 ngày 15/07 và 16/07 | Quyền nhập công chuyển A sang B đúng ngày |
| **HRU-19** | QL-A sửa hồ sơ hiện tại sau 16/07 | Bị từ chối |
| **HRU-20** | QL-B duyệt công B | Cho phép trong phạm vi |
| **HRU-21** | Nhóm lương đọc OT-07 đã duyệt | Cho phép đọc để hồi tố; không cho sửa L-07 |
| **HRU-22** | PAY-LAP tự duyệt tệp chi | Bị từ chối |
| **HRU-23** | Fiori thiếu scope B lúc 08:10 | Từ chối và ghi INC-07 |
| **HRU-24** | Fiori sau sửa quyền lúc 09:00 phiên mới | B thành công, A vẫn bị từ chối |
| **HRU-25** | BI-A/BI-AB/BI-0 xem headcount | Chỉ thấy đúng phạm vi đã cấp |
| **HRU-26** | BI thử drill-down hoặc export lương cá nhân | Cả ba tài khoản bị từ chối |
| **HRU-27** | TV-07 hiệu lực 01/09 | U-07 không đăng nhập/giao dịch; lịch sử chỉ dành cho role lưu trữ |
| **HRU-28** | Đối chiếu chi phí theo hai cách nhìn | Kỳ ghi sổ và tháng làm việc đều tổng 9.850.000, phân bổ đúng |

### 9.2. Tiêu chí nghiệm thu

UAT đạt khi:

- Hồ sơ nhân viên và quyết định điều chuyển đúng mã, ngày hiệu lực và lịch sử.
- Hai khoảng A/B liên tục, không chồng lấn và gắn đúng CC-A/CC-B.
- Gửi lại quyết định không tạo hồ sơ hoặc phân công trùng.
- Thiếu mapping CC-B được chặn và xử lý theo MAP-07, không tự gán sai chi phí.
- Bảng công, phép, OT, phụ cấp và bảng lương khớp phép tính độc lập.
- Tạm ứng được cấn trừ một lần; số phải trả và sao kê được đối chiếu.
- Bảng L-07 khóa không bị sửa khi xử lý hồi tố.
- RET-07 chỉ ghi chênh lệch 150.000 đồng về CC-A; không chuyển sang CC-B.
- Tệp chi và thông báo ngân hàng gửi lại không tạo khoản chi/bút toán trùng.
- Quyền U-07, QL-A, QL-B và nhóm lương đúng vai trò theo thời điểm.
- Fiori và các ứng dụng liên quan được kiểm tra bằng phiên mới sau khi sửa quyền.
- BI-A, BI-AB, BI-0 chỉ xem đúng phạm vi headcount và không xem lương cá nhân.
- Quyền U-07 bị thu hồi khi TV-07 có hiệu lực; lịch sử được giữ theo chính sách.
- Có đủ bằng chứng từ HR, payroll, GL, payment, operations và analytics.

### 9.3. Điều kiện ký UAT

Người ký cần xác nhận:

1. Kịch bản trọng yếu đã chạy trên baseline và dữ liệu được duyệt.
2. Không còn lỗi nghiêm trọng về sai lương, sai phân bổ, lộ dữ liệu hoặc quyền vượt phạm vi.
3. Các lỗi còn lại có owner, mức độ, cách xử lý và thời hạn được chấp nhận.
4. Kết quả kiểm thử có thể truy từ yêu cầu tới hồ sơ, bảng công, bảng lương, bút toán, tệp chi và sao kê.
5. Quyền sau điều chuyển và kết thúc hợp đồng đã được xác minh trên ứng dụng liên quan.
6. HR, kế toán, vận hành và Data Analytics ký phần trách nhiệm của mình.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ cập nhật đơn vị hiện tại, không giữ lịch sử | Báo cáo và phân bổ chi phí sai kỳ | Lưu bản ghi có khoảng hiệu lực |
| Ngày điều chuyển hở hoặc chồng lấn | Một ngày có hai đơn vị hoặc không có đơn vị | Kiểm tra ngày cuối/ngày đầu và mốc 00:00 |
| Thiếu CC-B nhưng tự gán về CC-A | Sai chi phí và sai báo cáo | Chặn MAP-07, sửa mapping rồi đối chiếu |
| Gửi lại quyết định tạo hồ sơ trùng | Headcount và quyền sai | Idempotency theo mã quyết định |
| PAY-LAP tự duyệt | Phá vỡ phân tách nhiệm vụ | Tách lập, duyệt, ghi sổ và chi |
| Coi biên nhận tệp là đã trả lương | Tất toán công nợ trước sao kê | Chờ BK-07/BK-RET-07 |
| Ghi giờ OT hồi tố vào CC-B theo đơn vị hiện tại | Sai trung tâm chi phí | Phân bổ theo ngày làm việc gốc |
| Mở lại L-07 để thêm OT | Mất dấu vết bảng lương đã khóa | Tạo RET-07 chỉ chứa phần chênh |
| Phát lại OT hoặc thông báo ngân hàng tạo khoản chi mới | Trả lương hai lần | Khóa nghiệp vụ và idempotency |
| Thu hồi quyền trên HR nhưng quên Fiori | Người dùng vẫn có thể thao tác ở ứng dụng khác | Kiểm tra từng ứng dụng và phiên mới |
| Cho BI xem headcount rồi mặc nhiên cho xem lương | Lộ dữ liệu cá nhân | Tách quyền tổng hợp, drill-down và export |
| Đếm NV-07 hai lần do hai bản ghi phân công | Headcount sai | Đếm nhân viên duy nhất theo ngày hiệu lực |

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Kiểm tra điều chuyển giữa kỳ

NV-07 thuộc A/CC-A từ 01/07 đến hết 15/07. DC-07 được duyệt 13/07 và hiệu lực 00:00 ngày 16/07, chuyển sang B/CC-B.

**Yêu cầu:** Nêu các kiểm tra dữ liệu và quyền cần làm ở ngày 15/07, 16/07 và 31/07.

**Tự đối chiếu:** A còn hiệu lực hết 15/07; B bắt đầu 16/07. Không hở hoặc chồng lấn. U-07 nhập yêu cầu cho A ngày 15/07 và B ngày 16/07; không ghi ngược sang đơn vị cũ. QL-A không sửa hồ sơ hiện tại sau điều chuyển; QL-B duyệt công B.

### Bài 2 — Đối chiếu bảng công và bảng lương

TS-A có 80 giờ thường, 8 giờ phép, không OT, không phụ cấp. TS-B có 96 giờ thường, 4 giờ OT và phụ cấp 200.000 đồng. Giờ thường/phép 50.000 đồng; OT 75.000 đồng.

**Yêu cầu:** Tính chi phí từng trung tâm và tổng L-07.

**Tự đối chiếu:** TS-A = 80 × 50.000 + 8 × 50.000 = 4.400.000. TS-B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000. Tổng L-07 = **9.700.000 đồng**. Phép cuối kỳ = 16 − 8 = **8 giờ**.

### Bài 3 — Tạm ứng và thanh toán

ADV-07 là 1.000.000 đồng. L-07 là 9.700.000 đồng. CHI-07 chuyển số còn lại; BK-07 ngày 03/08 ghi nợ.

**Yêu cầu:** Tính số phải trả sau cấn trừ và giải thích vì sao biên nhận tệp chưa đủ.

**Tự đối chiếu:** 9.700.000 − 1.000.000 = **8.700.000 đồng** phải trả. Chỉ BK-07 xác nhận ghi nợ 8.700.000 mới đủ bằng chứng thanh toán; biên nhận chỉ xác nhận tiếp nhận tệp. Sau BK-07, phải trả và tạm ứng bằng 0.

### Bài 4 — Hồi tố giờ làm thêm

Ngày 05/08 phát hiện thiếu 2 giờ OT ngày 14/07 thuộc A/CC-A. HR duyệt ngày 06/08. L-07 đã khóa.

**Yêu cầu:** Xác định bảng hồi tố, chi phí, tệp chi và quyền người duyệt.

**Tự đối chiếu:** RET-07 chỉ ghi 2 × 75.000 = **150.000 đồng** về CC-A. Giữ nguyên L-07. CHI-RET-07 có một dòng 150.000; BK-RET-07 ngày 07/08 tất toán. Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A và không chuyển khoản hồi tố sang CC-B.

### Bài 5 — Kiểm tra quyền báo cáo

Ngày 16/07, BI-A, BI-AB và BI-0 truy cập báo cáo nhân sự. Hệ thống có số người tổng hợp và dữ liệu lương cá nhân.

**Yêu cầu:** Xác định kết quả đúng cho từng tài khoản và cách thử đường lộ dữ liệu.

**Tự đối chiếu:** BI-A chỉ xem headcount tổng hợp A; BI-AB xem A và B; BI-0 không xem dữ liệu. Cả ba không được drill-down hoặc export lương cá nhân. Thử trên dashboard, drill-through, API và file xuất, không chỉ dựa vào menu.

## Ghi nhớ

Nghiệm thu dữ liệu, tài khoản và phân quyền phải theo đúng **người, đơn vị, khoảng hiệu lực và vai trò**. Quyết định điều chuyển phải tạo hai khoảng liên tục, không chồng lấn; dữ liệu công/lương phải đối chiếu được tới trung tâm chi phí, tạm ứng, bút toán và sao kê. Hồi tố chỉ ghi phần chênh lệch, giữ nguyên bảng đã khóa và phân bổ theo ngày làm việc gốc. Quyền phải được kiểm tra ở từng ứng dụng, báo cáo và đường xuất dữ liệu; quyền cũ cần được thu hồi và quyền mới chỉ cấp sau phê duyệt. **Chỉ ký UAT khi số liệu đúng, người đúng vai trò làm được việc, người sai vai trò bị từ chối và toàn bộ kết quả có bằng chứng truy vết.**
