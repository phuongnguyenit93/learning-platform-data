# Diễn tập lỗi đồng bộ điều chuyển nhân sự trước khi chạy lương và nghiệm thu sau khi gửi bù

## 1. Mục tiêu của kiểm thử liên phòng ban

Điều chuyển nhân sự giữa hai đơn vị trong cùng một pháp nhân có vẻ là thay đổi hồ sơ nhân sự đơn giản. Trong ERP, quyết định điều chuyển có thể đồng thời ảnh hưởng tới hồ sơ nhân viên, cơ cấu tổ chức, trung tâm chi phí, chấm công, phê duyệt timesheet, tính lương, hạch toán chi phí, phân quyền ứng dụng và báo cáo nhân sự. Nếu một hệ thống nhận quyết định nhưng hệ thống khác chưa có mã tổ chức đích, dữ liệu có thể bị phân bổ sai hoặc quy trình lương bị chốt trên một khoảng hiệu lực không chính xác.

**Kiểm thử liên phòng ban (cross-functional testing)** xác minh một giao dịch xuyên suốt qua nhiều vai trò, phân hệ và hệ thống. Với điều chuyển nhân sự, kiểm thử phải chứng minh quyết định được đồng bộ đúng, khoảng hiệu lực không bị hở hoặc chồng lấn, công được duyệt bởi đúng quản lý, chi phí lương được phân bổ theo đúng thời gian làm việc, quyền cũ được thu hồi và báo cáo phản ánh đúng cả kỳ ghi sổ lẫn kỳ làm việc.

Bài này tập trung vào một lỗi cụ thể: hệ thống đích chưa có trung tâm chi phí mới khi nhận quyết định điều chuyển. Hệ thống phải ghi nhận ngoại lệ, chặn chốt lương cho hồ sơ nhân viên bị ảnh hưởng, đồng bộ danh mục còn thiếu, gửi bù quyết định và chạy lại kiểm tra. Không được tự gán toàn bộ tháng về trung tâm chi phí cũ để làm cho bảng lương chạy qua.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — kịch bản này liên kết HR, quản lý trực tiếp, payroll, kế toán, IAM, đội tích hợp và phân tích dữ liệu. Kết quả phải có bằng chứng ở từng điểm bàn giao.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập bản đồ quy trình điều chuyển nhân sự và xác định trách nhiệm từng phòng ban.
2. Kiểm tra ngày hiệu lực, khoảng phân công, đơn vị và trung tâm chi phí.
3. Xử lý lỗi mapping khi hệ thống đích chưa có mã tổ chức mới.
4. Chặn đúng hồ sơ bị ảnh hưởng và gửi bù quyết định một cách idempotent.
5. Đối chiếu bảng công, giờ làm thêm, lương, tạm ứng, khoản phải trả và thanh toán.
6. Phân bổ chi phí theo ngày làm việc và phân biệt với kỳ ghi sổ.
7. Kiểm chứng quyền ứng dụng sau điều chuyển, lỗi phạm vi Fiori và thu hồi quyền khi nghỉ việc.
8. Đối chiếu số người theo ngày, báo cáo chi phí và quyền xem dữ liệu lương.
9. Chuẩn bị SIT/UAT, bằng chứng và tiêu chí nghiệm thu liên phòng ban.

## 2. Phạm vi và sơ đồ quy trình

Một quyết định điều chuyển thường đi qua các bước sau:

1. HR lập quyết định và xác định ngày hiệu lực.
2. Quản lý đơn vị cũ và mới xác nhận bàn giao công việc, lịch công và quyền duyệt.
3. HR master data kiểm tra đơn vị, trung tâm chi phí và mã tổ chức.
4. Integration chuyển quyết định tới ERP và các hệ thống liên quan.
5. IAM cập nhật role và phạm vi tổ chức.
6. Hệ thống chấm công chuyển quyền nhập/duyệt theo ngày hiệu lực.
7. Payroll lấy dữ liệu công, giờ thêm, phụ cấp và phân bổ chi phí.
8. Kế toán kiểm tra bút toán và đối chiếu bảng lương.
9. Treasury lập tệp chi; người được ủy quyền duyệt chi độc lập.
10. BI/Data Analytics đối chiếu headcount và chi phí theo đơn vị, kỳ.
11. HR, kế toán, vận hành và chủ quy trình ký nghiệm thu.

~~~mermaid
flowchart TD
    A[HR lập quyết định điều chuyển] --> B[Kiểm tra ngày hiệu lực và tổ chức]
    B --> C[Đồng bộ sang hệ thống đích]
    C --> D{Có đủ mapping CC-B?}
    D -->|Không| E[MAP-07: chặn hồ sơ NV-07]
    E --> F[Đồng bộ CC-B]
    F --> G[Gửi bù DC-07]
    G --> H[Đối chiếu khoảng hiệu lực]
    D -->|Có| H
    H --> I[HR và kế toán ký xác nhận]
    I --> J[Chạy kiểm tra công và lương]
    J --> K[Đối soát GL, thanh toán và quyền]
    K --> L[UAT và nghiệm thu]
~~~

Phạm vi này là một nhân viên được điều chuyển trong cùng pháp nhân NS01. Không cộng các giao dịch mua bán, kho, ngân hàng hoặc tình huống độc lập khác vào cùng bộ số liệu.

## 3. Dữ liệu tổ chức và khoảng hiệu lực

### 3.1. Hồ sơ nhân viên

| Trường | Giá trị |
|---|---|
| Công ty | NS01 |
| Nhân viên | NV-07 |
| Tài khoản đăng nhập | U-07 |
| Ngày vào làm | 01/07/2026 |
| Quyết định tuyển dụng | TD-07 |
| Đơn vị ban đầu | A |
| Trung tâm chi phí ban đầu | CC-A |
| Đơn vị sau điều chuyển | B |
| Trung tâm chi phí sau điều chuyển | CC-B |
| Quyết định điều chuyển | DC-07 |
| Ngày duyệt DC-07 | 13/07/2026 |
| Hiệu lực DC-07 | 00:00 ngày 16/07/2026 |

Hai đơn vị A và B thuộc cùng công ty NS01. Đây là điều chuyển nội bộ, không phải nghỉ việc rồi tuyển mới. Mã nhân viên và danh tính đăng nhập phải được giữ nguyên.

### 3.2. Hai khoảng phân công

| Khóa hồ sơ | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Khoảng thời gian phải liên tục và không chồng lấn:
- Khoảng A kết thúc hết ngày 15/07.
- Khoảng B bắt đầu đúng 00:00 ngày 16/07.
- Không có ngày nào đồng thời thuộc cả A và B.
- Không có ngày nào bị bỏ trống giữa hai khoảng.

Khi hệ thống lưu thời điểm, phải thống nhất timezone Việt Nam và quy tắc inclusive/exclusive của trường ngày. Không diễn giải ngày kết thúc theo hai cách khác nhau giữa HR và payroll.

### 3.3. Kiểm tra idempotency của quyết định

Nhập lại TD-07 hoặc DC-07 với cùng mã và cùng nội dung vẫn chỉ có một nhân viên và một quyết định hiệu lực. Việc gửi lại thông điệp không được tạo:
- Nhân viên NV-07 thứ hai.
- Bản phân công trùng cho A hoặc B.
- Hai lần thay đổi cùng một khoảng hiệu lực.
- Hai lần chuyển quyền hoặc hai lần ghi nhận chi phí.

Cần dùng decision ID, employee ID, source event ID và phiên bản dữ liệu để nhận diện bản gửi lại.

## 4. Thiết kế lỗi đồng bộ MAP-07

### 4.1. Điều kiện lỗi

Trong nhánh lỗi, hệ thống đích chưa có mã trung tâm chi phí CC-B khi nhận DC-07. Quyết định đã được HR duyệt ngày 13/07 và có hiệu lực 16/07, nhưng mapping tổ chức ở đích chưa sẵn sàng.

Hệ thống phải:
1. Ghi ngoại lệ MAP-07 với nguyên nhân thiếu CC-B.
2. Giữ nguyên quyết định nguồn DC-07 và ngày hiệu lực.
3. Chặn chốt lương cho hồ sơ NV-07.
4. Không tự gán toàn bộ tháng về CC-A.
5. Không tự tạo CC-B hoặc chọn một cost center gần giống.
6. Đồng bộ CC-B theo quy trình master data.
7. Gửi bù DC-07 bằng đúng mã quyết định gốc.
8. Chạy lại kiểm tra khoảng hiệu lực và phân bổ.
9. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

### 4.2. Vì sao chỉ chặn hồ sơ bị ảnh hưởng?

Lỗi mapping CC-B liên quan đến hồ sơ NV-07. Nếu chính sách cho phép xử lý các nhân viên khác trong cùng kỳ, hệ thống có thể tiếp tục các hồ sơ hợp lệ và đưa NV-07 vào danh sách ngoại lệ. Không được chặn hoặc làm sai bảng lương của toàn công ty chỉ vì một nhân viên thiếu mapping; cũng không được âm thầm cho NV-07 chạy theo CC-A.

Phạm vi chặn phải hiển thị rõ:
- Employee ID: NV-07.
- Decision ID: DC-07.
- Missing reference: CC-B.
- Exception ID: MAP-07.
- Payroll period bị ảnh hưởng.
- Người xử lý và người có quyền bỏ chặn.

### 4.3. Phân biệt lỗi master data và lỗi nghiệp vụ

| Tình huống | Phân loại | Hành động |
|---|---|---|
| CC-B chưa tồn tại ở hệ thống đích | Master data/mapping | Đồng bộ CC-B rồi gửi bù DC-07 |
| DC-07 thiếu ngày hiệu lực | Validation nghiệp vụ | HR sửa quyết định theo workflow |
| Hai khoảng phân công chồng nhau | Lỗi dữ liệu hiệu lực | Chặn, yêu cầu HR xác nhận |
| CC-B tồn tại nhưng không thuộc NS01 | Sai phạm vi tổ chức | Không dùng; chuyển master data owner |
| Thông điệp DC-07 được gửi lặp | Duplicate delivery | Idempotent processing |
| HR và đích có version khác nhau | Version conflict | Đối chiếu version, không ghi đè mù |

## 5. Quy trình gửi bù và đối soát

### Bước 1 — Ghi nhận ngoại lệ

Integration ghi MAP-07, payload reference, source decision ID, employee ID, thời điểm nhận, lỗi mapping và trạng thái xử lý. Không sửa nội dung DC-07 đã được duyệt.

### Bước 2 — Đồng bộ CC-B

Master data owner kiểm tra CC-B thuộc đúng NS01, còn hiệu lực từ ngày cần dùng và được mở cho quy trình payroll. Ghi lại mã yêu cầu và kết quả đồng bộ.

### Bước 3 — Gửi bù DC-07

Gửi lại quyết định theo cơ chế retry/replay được kiểm soát. Giữ nguyên source decision ID và nội dung nghiệp vụ. Nếu integration tạo một delivery/run ID mới, phải liên kết với lần gửi trước.

### Bước 4 — Kiểm tra bản ghi đích

Xác nhận:
- NV-07 vẫn là một nhân viên.
- DC-07 chỉ được áp dụng một lần.
- CC-B được gán từ 16/07.
- A/CC-A kết thúc hết 15/07.
- B/CC-B bắt đầu 16/07.
- QL-A và QL-B được gán theo đúng khoảng hiệu lực.
- Không có khoảng trống hoặc chồng lấn.

### Bước 5 — Đối soát độc lập

HR xác nhận quyết định và hồ sơ hiệu lực. Kế toán xác nhận trung tâm chi phí, phân bổ chi phí và kỳ ghi nhận. Chỉ sau khi hai bên ký xác nhận mới bỏ chặn MAP-07 cho NV-07.

### Bước 6 — Chạy lại kiểm tra lương

Chạy lại bước validation hoặc payroll simulation cho NV-07. Kiểm tra dữ liệu công trước và sau ngày 16/07 được gán đúng CC-A/CC-B. Không tạo thêm bảng lương hoặc bút toán chỉ vì chạy lại kiểm tra.

## 6. Bản đồ trách nhiệm liên phòng ban

| Vai trò | Trách nhiệm | Bằng chứng |
|---|---|---|
| HR Operations | Lập TD-07/DC-07, ngày hiệu lực và phân công | Quyết định được duyệt |
| HR Master Data | Duy trì đơn vị và trung tâm chi phí | Master data report |
| QL-A | Duyệt công và xác nhận bàn giao phần A | Timesheet approval |
| QL-B | Duyệt công phần B từ ngày hiệu lực | Timesheet approval |
| Integration team | Ghi MAP-07, đồng bộ và gửi bù DC-07 | Integration log/retry record |
| Payroll | Kiểm tra công, tính lương và xử lý hồi tố | Payroll register |
| Kế toán | Kiểm tra CC, bút toán và số dư phải trả | GL/subledger reconciliation |
| Treasury | Lập tệp chi và đối chiếu ngân hàng | Payment file/statement |
| IAM/SAP Operations | Cập nhật role, thu hồi quyền cũ và kiểm tra phiên | Access report/negative test |
| SAP Functional | Truy vết khoảng hiệu lực tới chứng từ chi phí | Functional test evidence |
| SAP Data Analytics | Đối chiếu headcount và chi phí theo kỳ | BI report/access test |
| Test lead | Điều phối test, defect, bằng chứng và sign-off | Test summary |

Người lập bảng lương PAY-LAP không được duyệt bảng hoặc phát hành lệnh chi. PAY-DUYET kiểm tra; kế toán ghi sổ; thủ quỹ lập tệp; người được ủy quyền duyệt chi độc lập. Không gộp các vai trò này thành một tài khoản dùng chung.

## 7. Kiểm thử bảng công và phân bổ chi phí

### 7.1. Quy tắc tính

Dữ liệu thử quy định:
- Lịch làm việc từ thứ Hai đến thứ Sáu, 8 giờ/ngày.
- Giờ thường và phép có lương cùng đơn giá 50.000 đồng/giờ.
- Giờ làm thêm đã duyệt trả 75.000 đồng/giờ, nằm ngoài giờ thường.
- Phụ cấp một lần 200.000 đồng tính cho đơn vị B.
- Bỏ qua thuế, bảo hiểm và khoản ngoài dữ kiện.
- Ngày 09/07 nghỉ 8 giờ phép có lương.
- Số dư phép đầu tháng 16 giờ, cuối tháng 8 giờ.

### 7.2. Bảng công đã duyệt ngày 31/07 lúc 18:00

| Bảng công | Trung tâm chi phí | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |
| Tổng | | 176 | 8 | 4 | 200.000 | 9.700.000 |

184 giờ theo lịch gồm 176 giờ thực làm trong ca và 8 giờ phép có lương. Bốn giờ làm thêm là giờ ngoài lịch, không cộng vào 184 giờ theo lịch.

### 7.3. Tự kiểm tra số tiền

- CC-A: (80 + 8) × 50.000 = 4.400.000 đồng.
- CC-B: 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000 đồng.
- Tổng chi phí lương L-07: 4.400.000 + 5.300.000 = 9.700.000 đồng.

Bốn giờ làm thêm của B diễn ra ngày 21/07, thuộc khoảng phân công B/CC-B. Ngày phép 09/07 thuộc khoảng A/CC-A.

### 7.4. Kiểm soát phân bổ

Không phân bổ toàn bộ lương theo đơn vị hiện tại tại ngày chạy payroll. Phải phân bổ theo khoảng hiệu lực và dữ liệu công đã duyệt. Kiểm tra cả:
- Ngày làm việc.
- Đơn vị và cost center tại ngày làm việc.
- Người duyệt công theo thời gian.
- Loại giờ và đơn giá.
- Phụ cấp thuộc đơn vị nào.
- Mã quyết định làm thay đổi tổ chức.
- Kết quả mapping tại hệ thống đích.

## 8. Tính lương, tạm ứng và khoản phải trả

### 8.1. Chứng từ trong tháng 7

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 10/07 | ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |
| 31/07 | OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |
| 03/08 | BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |

L-07 ghi chi phí 9.700.000 đồng. Tạm ứng 1.000.000 được cấn trừ, vì vậy số còn phải trả là 8.700.000 đồng. Số dư tạm ứng và lương phải trả đầu kỳ đều bằng 0.

### 8.2. Đối chiếu trước khi phát hành tệp chi

- Lương phải trả trước cấn trừ: 9.700.000 đồng.
- Tạm ứng đã chi: 1.000.000 đồng.
- Cấn trừ theo OFF-07: 1.000.000 đồng.
- Lương còn phải trả: 8.700.000 đồng.
- Tệp CHI-07: đúng một dòng cho NV-07.
- BK-07 ngày 03/08: bằng chứng ghi nợ/chi trả để đối chiếu.

Biên nhận ngân hàng hoặc thông báo tệp đã tiếp nhận không đủ để tất toán. Chỉ đối chiếu khoản chi khi có BK-07 theo dữ kiện.

### 8.3. Phân tách nhiệm vụ

PAY-LAP chỉ lập dữ liệu/bảng lương. PAY-DUYET kiểm tra và duyệt bảng. Kế toán ghi sổ. Thủ quỹ lập tệp chi. Người được ủy quyền duyệt chi độc lập. Test phải chứng minh người lập không thể tự phê duyệt hoặc tự phát hành khoản chi.

## 9. Xử lý giờ làm thêm bị bỏ sót và payroll hồi tố

### 9.1. Sự kiện OT-07

Ngày 05/08, QL-A xác nhận phiếu OT-07 bị bỏ sót gồm 2 giờ làm thêm ngày 14/07. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố. Ngày làm việc 14/07 thuộc khoảng NV-07/A, trung tâm CC-A, dù lúc phát hiện và chạy hồi tố nhân viên đã làm ở B.

Tiền làm thêm bổ sung:
- 2 giờ × 75.000 đồng/giờ = 150.000 đồng.
- Phân bổ về CC-A theo ngày làm việc gốc.
- RET-07 chỉ ghi phần chênh 150.000 đồng trong tháng 8.
- Giữ nguyên L-07 đã khóa.
- Không sửa trực tiếp bảng lương tháng 7 đã duyệt.
- Không chuyển 150.000 đồng sang CC-B.

### 9.2. Luồng hồi tố

1. QL-A xác nhận OT-07 cho ngày 14/07.
2. HR kiểm tra lịch sử phân công và phê duyệt hồi tố ngày 06/08.
3. Payroll đọc phiếu OT đã duyệt.
4. Hệ thống xác định ngày làm việc gốc thuộc A/CC-A.
5. RET-07 chỉ tạo phần chênh 150.000 đồng.
6. Kế toán ghi JL-RET-07 vào chi phí CC-A.
7. Tệp CHI-RET-07 có đúng một dòng 150.000 đồng.
8. BK-RET-07 ngày 07/08 được đối chiếu.
9. Giữ L-07 và chứng từ tháng 7 nguyên trạng.

### 9.3. Không ghi trùng khi phát lại

Phát lại OT-07 hoặc nhận lại thông báo BK-RET-07 không được tạo:
- Một RET-07 thứ hai.
- Chi phí 150.000 đồng lần thứ hai.
- Một dòng chi 150.000 đồng thứ hai.
- Một khoản phải trả mới cho cùng sự kiện.

Dùng OT ID, employee ID, ngày làm việc, loại giờ, payroll adjustment ID và payment reference để chống xử lý lặp.

## 10. Đối chiếu sổ cái và thanh toán sau hồi tố

### 10.1. Chứng từ bổ sung

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 06/08 | JL-RET-07 | Chi phí CC-A | Lương phải trả | 150.000 |
| 07/08 | BK-RET-07 | Lương phải trả | Tiền gửi | 150.000 |

Sau ngày 07/08:
- Lương phải trả bằng 0.
- Tạm ứng bằng 0.
- Hai tệp lương CHI-07 và CHI-RET-07 tổng cộng 8.850.000 đồng.
- Cộng khoản tạm ứng đã chi trước đó, tổng tiền ra là 9.850.000 đồng.

### 10.2. Kiểm tra tổng

- CHI-07: 8.700.000 đồng.
- CHI-RET-07: 150.000 đồng.
- Tổng hai tệp lương: 8.850.000 đồng.
- ADV-07: 1.000.000 đồng đã chi trước.
- Tổng tiền ra gồm tạm ứng: 9.850.000 đồng.

Không cộng tạm ứng vào chi phí lương lần thứ hai. ADV-07 là dòng tiền ứng trước và OFF-07 là cấn trừ vào khoản phải trả.

### 10.3. Kiểm soát số dư

Đối chiếu theo từng nhân viên và từng chứng từ:
- Lương phải trả trước cấn trừ.
- Tạm ứng.
- Khoản cấn trừ.
- Số còn phải trả.
- Payment file và bank statement.
- Bút toán chi phí theo CC-A/CC-B.
- Điều chỉnh hồi tố và chứng từ gốc.

Tổng số tiền khớp không đủ nếu chi phí bị phân bổ sai cost center hoặc một nhân viên được trả hai lần.

## 11. Hai góc nhìn báo cáo: kỳ ghi sổ và tháng làm việc

Hồi tố làm phát sinh hai cách nhìn hợp lệ nhưng không được trộn lẫn.

### 11.1. Báo cáo theo kỳ ghi sổ

| Kỳ ghi sổ | Chi phí |
|---|---:|
| Tháng 7 | 9.700.000 |
| Tháng 8 | 150.000 |
| Tổng | 9.850.000 |

RET-07 được ghi sổ trong tháng 8, vì vậy báo cáo theo posting period thể hiện thêm 150.000 đồng ở tháng 8.

### 11.2. Báo cáo theo tháng làm việc sau hồi tố

| Trung tâm chi phí | Chi phí |
|---|---:|
| CC-A | 4.550.000 |
| CC-B | 5.300.000 |
| Tổng | 9.850.000 |

CC-A gồm 4.400.000 đồng trong L-07 và 150.000 đồng OT hồi tố cho ngày 14/07. CC-B giữ 5.300.000 đồng. Không chuyển khoản OT sang B chỉ vì RET-07 được chạy trong tháng 8.

### 11.3. Điều kiện so sánh

Hai báo cáo phải ghi rõ:
- Kỳ ghi sổ hoặc ngày làm việc.
- Cost center theo thời điểm nào.
- Có bao gồm điều chỉnh hồi tố không.
- Phiên bản dữ liệu và thời điểm chạy.
- Phạm vi có loại trừ bảng lương thường kỳ tháng 8 hay không.

Dữ kiện chỉ xét các chứng từ đã nêu; không cộng bảng lương thường kỳ tháng 8.

## 12. Phân quyền sau điều chuyển

Điều chuyển tổ chức có thể thay đổi quyền duyệt công, xem hồ sơ, truy cập ứng dụng và phạm vi dữ liệu. Không được giả định rằng quyền HR tự động quyết định quyền ghi trên mọi ứng dụng nghiệp vụ.

### 12.1. Ma trận quyền theo mốc

| Mốc thử | Quyền được giữ | Kết quả phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc phiếu OT-07 đã duyệt để chạy hồi tố | Sửa trực tiếp L-07 hoặc tự duyệt tệp chi |
| 01/09 | Chỉ người có quyền lưu trữ được tra lịch sử theo phạm vi | U-07 đăng nhập hoặc thực hiện giao dịch sau khi nghỉ việc |

### 12.2. Kiểm tra quyền kế thừa

Sau điều chuyển, kiểm tra cả quyền trực tiếp và quyền kế thừa từ nhóm cũ. Nhánh thử phải cố ý giữ nhầm vai trò A trên bản sao để tái hiện lỗi, sau đó:
1. Xác định nguồn cấp quyền cũ.
2. Thu hồi đúng group/role.
3. Mở phiên đăng nhập mới.
4. Thử lại thao tác theo scope B.
5. Xác nhận thao tác A bị từ chối.
6. Lưu mã yêu cầu, người thực hiện, thời gian và kết quả trước/sau.

Không chỉ nhìn danh sách role trực tiếp; nested group hoặc role kế thừa có thể giữ quyền cũ.

### 12.3. Quyền ứng dụng và quyền HR

Một người có quyền xem hồ sơ HR không mặc nhiên có quyền ghi giao dịch trong ứng dụng nghiệp vụ. Test cần chạy bằng đúng tài khoản và role của từng ứng dụng. Không suy luận quyền Fiori, payroll, chấm công hoặc kế toán chỉ từ quyền xem hồ sơ nhân viên.

## 13. Lỗi phạm vi Fiori và kiểm chứng sau sửa

Trong nhánh Fiori riêng, sau điều chuyển U-07 vẫn nhìn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc 08:10 ngày 16/07. INC-07 cho thấy role mới thiếu phạm vi B.

Quy trình kiểm thử:
1. Lưu kết quả 08:10: ứng dụng hiển thị nhưng thao tác B bị từ chối.
2. Mở INC-07 và xác định role/scope thiếu.
3. Xin phê duyệt thay đổi đúng quy trình.
4. Bổ sung phạm vi B, không mở rộng quyền A hoặc toàn tổ chức.
5. Đăng xuất và mở phiên mới.
6. Thử lại lúc 09:00 ngày 16/07.
7. Xác nhận yêu cầu cho B thành công.
8. Xác nhận yêu cầu cho A vẫn bị từ chối.
9. Đính kèm cả kết quả trước và sau khi sửa.

Không kết luận lỗi đã khắc phục chỉ vì ứng dụng hiển thị hoặc role assignment đã thay đổi. Bằng chứng phải chứng minh hành vi thực tế theo hai scope.

## 14. Kết thúc hợp đồng và thu hồi quyền ngày 01/09

Quyết định TV-07 có hiệu lực từ 00:00 ngày 01/09. Đây là nhánh kiểm thử riêng trên bản sao, không tính thêm lương.

Sau thời điểm hiệu lực:
- U-07 không thể đăng nhập hoặc thực hiện giao dịch.
- Chỉ người có quyền lưu trữ được tra lịch sử theo phạm vi.
- Các quyền cũ được kiểm tra ở từng ứng dụng theo cấu hình thực tế.
- Token/session và quyền kế thừa phải được xem xét.
- Lịch sử hồ sơ vẫn được lưu theo chính sách; không xóa chứng từ kiểm toán.
- Không phát sinh thêm bảng lương trong nhánh thử kết thúc hợp đồng.

Kiểm thử phải chứng minh việc vô hiệu hóa danh tính không làm mất lịch sử và không cho phép tài khoản cũ tiếp tục giao dịch.

## 15. Đối chiếu headcount và quyền xem báo cáo

Để kiểm tra báo cáo nhân sự, bổ sung 9 nhân viên nền ở A và 7 nhân viên nền ở B không thay đổi trong kỳ. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử.

| Mốc | Đơn vị A | Đơn vị B | Tổng nhân viên khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực | 9 | 7 | 16 |

Tổng nhân viên khác nhau vẫn là 17 sau điều chuyển vì NV-07 chuyển từ A sang B, không tạo thêm nhân viên. Sau khi TV-07 có hiệu lực, tổng còn 16.

### 15.1. Kiểm tra quyền BI

| Tài khoản | Dữ liệu được xem | Phải bị từ chối |
|---|---|---|
| BI-A | Số người tổng hợp của A | Lương cá nhân, chi tiết nhân viên và export |
| BI-AB | Số người tổng hợp của A và B | Lương cá nhân, chi tiết nhân viên và export |
| BI-0 | Không thấy dữ liệu | Mọi số liệu và chi tiết thuộc phạm vi |

Thử bằng đúng tài khoản BI-A, BI-AB và BI-0. Không chỉ kiểm tra trang dashboard; cần kiểm tra drill-down, export và API/query nếu thuộc phạm vi. Cả ba tài khoản đều không được xem lương cá nhân qua chi tiết hoặc xuất tệp.

## 16. Kiểm thử tích hợp và chống gửi trùng

### 16.1. Khóa định danh cần giữ

- Employee ID: NV-07.
- Login ID: U-07.
- Hiring decision: TD-07.
- Transfer decision: DC-07.
- Missing mapping exception: MAP-07.
- Cost centers: CC-A và CC-B.
- Timesheet: TS-A và TS-B.
- Payroll run: L-07.
- Advance: ADV-07.
- Offset: OFF-07.
- Overtime request: OT-07.
- Retro payroll: RET-07.
- Payroll payment files: CHI-07 và CHI-RET-07.
- Payment evidence: BK-07 và BK-RET-07.
- Fiori incident: INC-07.
- Termination decision: TV-07.

### 16.2. Kiểm soát idempotency

Gửi lại cùng TD-07 hoặc DC-07 không tạo thêm nhân viên hoặc khoảng phân công. Phát lại OT-07 không tạo RET-07 thứ hai. Nhận lại thông báo BK-RET-07 không tạo thêm khoản chi. Các khóa kỹ thuật cần liên kết với khóa nghiệp vụ để có thể truy vết từ nguồn tới đích.

### 16.3. Xử lý trạng thái không rõ

Nếu integration timeout sau khi hệ thống đích đã nhận DC-07, không gửi một quyết định mới với nội dung khác. Tra cứu theo decision ID và employee ID, xác định bản ghi đã áp dụng chưa, rồi mới retry hoặc replay. Trường hợp thiếu CC-B là lỗi mapping xác định; không dùng retry vô hạn khi master data chưa được đồng bộ.

## 17. Bộ kiểm thử SIT

| Test ID | Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|---|
| HR-TR-01 | HR master | Tạo TD-07 cho NV-07 | Một hồ sơ NV-07, ngày vào làm 01/07 |
| HR-TR-02 | Effective dating | Áp dụng DC-07 từ 00:00 ngày 16/07 | A kết thúc 15/07, B bắt đầu 16/07 |
| HR-TR-03 | Duplicate | Gửi lại TD-07/DC-07 cùng nội dung | Không tạo nhân viên hoặc phân công trùng |
| HR-TR-04 | Mapping | Đích chưa có CC-B | Tạo MAP-07 và chặn hồ sơ NV-07 |
| HR-TR-05 | Payroll gate | Chạy kiểm tra lương khi MAP-07 còn mở | NV-07 không được chốt lương |
| HR-TR-06 | Default control | Thử gán cả tháng cho CC-A | Bị chặn, không phân bổ sai |
| HR-TR-07 | Resync | Đồng bộ CC-B rồi gửi bù DC-07 | Một quyết định, đúng hai khoảng hiệu lực |
| HR-TR-08 | Sign-off | HR/kế toán chưa ký | MAP-07 chưa được bỏ chặn |
| HR-TR-09 | Timesheet | Ngày 15/07 và 16/07 | QL-A duyệt A; QL-B duyệt B |
| HR-TR-10 | Payroll | Tính TS-A và TS-B | 4,4 triệu và 5,3 triệu |
| HR-TR-11 | Advance | Cấn trừ ADV-07 qua OFF-07 | Còn phải trả 8,7 triệu |
| HR-TR-12 | Retro | OT-07 hai giờ ngày 14/07 | RET-07 150.000 về CC-A |
| HR-TR-13 | Duplicate OT | Phát lại OT-07 | Không tạo chi phí hoặc RET lần hai |
| HR-TR-14 | Payment | BK-07 và BK-RET-07 | Đối chiếu đúng 8,7 triệu và 150.000 |
| HR-TR-15 | Duplicate notice | Gửi lại thông báo BK-RET-07 | Không ghi nhận thanh toán lần hai |
| HR-TR-16 | Access | U-07 trước/sau ngày 16/07 | Quyền A/B thay đổi đúng scope |
| HR-TR-17 | Fiori | INC-07 thiếu scope B | Bị từ chối 08:10; sau sửa B cho phép 09:00, A vẫn từ chối |
| HR-TR-18 | Termination | TV-07 từ 00:00 ngày 01/09 | U-07 không đăng nhập hoặc giao dịch |
| HR-TR-19 | Headcount | Đếm 15/07, 16/07, 31/07 | 10/7, 9/8, tổng 17 |
| HR-TR-20 | BI security | BI-A, BI-AB, BI-0 | Chỉ số tổng hợp đúng scope, không lộ lương cá nhân |

## 18. Kiểm thử âm tính và tình huống biên

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| HR-NEG-01 | DC-07 có ngày hiệu lực trống | Không đồng bộ như quyết định hợp lệ |
| HR-NEG-02 | Khoảng A và B chồng lấn | Chặn xác nhận hồ sơ |
| HR-NEG-03 | Có khoảng trống giữa A và B | Chặn chốt lương NV-07 |
| HR-NEG-04 | CC-B thuộc sai pháp nhân | Không chấp nhận mapping |
| HR-NEG-05 | QL-A duyệt công sau 16/07 | Bị từ chối theo scope hiện tại |
| HR-NEG-06 | U-07 tự duyệt timesheet | Bị từ chối |
| HR-NEG-07 | Người lập PAY-LAP tự duyệt bảng | Bị chặn theo SoD |
| HR-NEG-08 | Người lập tự duyệt tệp chi | Bị chặn |
| HR-NEG-09 | Sửa trực tiếp L-07 sau khi khóa | Bị từ chối, yêu cầu hồi tố |
| HR-NEG-10 | Chuyển OT ngày 14/07 sang CC-B | Đối soát phát hiện sai cost center |
| HR-NEG-11 | Replay OT-07 | Không tạo khoản 150.000 lần hai |
| HR-NEG-12 | Replay BK-RET-07 | Không tạo thanh toán thứ hai |
| HR-NEG-13 | U-07 dùng quyền kế thừa A sau 16/07 | Thao tác A bị từ chối |
| HR-NEG-14 | U-07 xem lương người khác | Bị từ chối và audit |
| HR-NEG-15 | BI-A export chi tiết lương | Bị từ chối |
| HR-NEG-16 | U-07 đăng nhập sau 01/09 | Bị từ chối |

## 19. Kiểm thử UAT theo vai trò

### 19.1. HR Operations

- Xác nhận TD-07 và DC-07.
- Xác nhận ngày hiệu lực 16/07.
- Xác nhận hai khoảng A/B liên tục, không chồng lấn.
- Xác nhận MAP-07 chỉ được bỏ chặn sau khi CC-B đồng bộ và HR/kế toán ký.

### 19.2. Quản lý A và B

- QL-A duyệt công phần A đến 15/07.
- QL-B duyệt công phần B từ 16/07.
- QL-A không sửa hồ sơ hiện tại sau điều chuyển.
- Giờ OT-07 ngày 14/07 được xác nhận theo ngày làm việc gốc.

### 19.3. Payroll và kế toán

- TS-A/TS-B và tổng 9.700.000 đúng.
- ADV-07 và OFF-07 cấn trừ đúng.
- BK-07 đối chiếu 8.700.000.
- OT-07 được hồi tố thành 150.000 về CC-A.
- JL-RET-07 và BK-RET-07 chỉ ghi nhận một lần.
- Sau 07/08, lương phải trả và tạm ứng bằng 0.
- Báo cáo theo kỳ ghi sổ và tháng làm việc được phân biệt.

### 19.4. IAM, SAP Operations và Data Analytics

- Quyền U-07 đổi đúng scope, quyền cũ không còn hiệu lực.
- Fiori cho B hoạt động sau sửa, A vẫn bị từ chối.
- TV-07 thu hồi đăng nhập và giao dịch sau 01/09.
- BI-A/BI-AB/BI-0 chỉ xem số tổng hợp đúng phạm vi.
- Không tài khoản nào xem hoặc export lương cá nhân.

## 20. Đối chiếu báo cáo và bằng chứng cần nộp

### 20.1. Báo cáo cần đối chiếu

- HR master: hai khoảng hiệu lực NV-07.
- Mapping log: MAP-07, CC-B và lần gửi bù DC-07.
- Timesheet: TS-A, TS-B và OT-07.
- Payroll: L-07 và RET-07.
- GL: JL-07-A, JL-07-B, OFF-07, JL-RET-07.
- Payment: CHI-07, BK-07, CHI-RET-07, BK-RET-07.
- Access: role trước/sau, quyền kế thừa và kết quả Fiori.
- Headcount: 15/07, 16/07, 31/07 và sau TV-07.
- BI: quyền và kết quả truy cập BI-A, BI-AB, BI-0.

### 20.2. Bằng chứng theo nhóm

| Nhóm | Bằng chứng cần nộp |
|---|---|
| ERP nghiệp vụ | Đối chiếu bảng công, tiền lương và sổ cái |
| ERP triển khai | Nhật ký lỗi ánh xạ MAP-07 và biên bản thử lại |
| SAP Functional | Truy hai khoảng hiệu lực tới chứng từ chi phí |
| SAP Operations | Chứng minh quyền cũ đã bị thu hồi và giao dịch mới chạy được |
| SAP Data Analytics | Đối chiếu số người theo ngày với chi phí theo kỳ, kèm kết quả thử quyền |
| HR | Quyết định và sign-off ngày hiệu lực |
| Payroll/Finance | Bảng lương, hồi tố, cấn trừ và đối chiếu thanh toán |
| IAM/Security | Effective access, negative tests và lịch sử thu hồi |

Mỗi bằng chứng cần có test ID, môi trường, thời điểm, người thực hiện, source/target reference và kết quả. Không dùng ảnh chụp màn hình không có định danh làm bằng chứng duy nhất nếu có báo cáo hoặc log truy xuất được.

## 21. Quản lý defect, retest và kết luận

Mỗi defect phải liên kết với test ID, employee ID và chứng từ liên quan. Ví dụ:
- MAP-07: thiếu CC-B.
- INC-07: role Fiori thiếu phạm vi B.
- Lỗi phân bổ: OT ngày 14/07 bị đưa sang CC-B.
- Lỗi trùng: phát lại OT-07 tạo thêm RET-07.
- Lỗi quyền: U-07 còn role A qua nested group sau 16/07.

Khi sửa lỗi:
1. Lưu expected và actual result trước sửa.
2. Ghi nguyên nhân gốc và thay đổi được duyệt.
3. Chạy lại bằng test data được reset hoặc bản sao theo kế hoạch.
4. Dùng phiên đăng nhập mới khi kiểm tra quyền.
5. Đối chiếu cả tác động phụ và kết quả cũ.
6. Lưu bằng chứng retest.
7. Người nghiệp vụ liên quan xác nhận đóng.

Không đóng defect MAP-07 chỉ vì message DC-07 được gửi thành công. Phải chứng minh khoảng hiệu lực, CC-B, phân bổ lương và sign-off đúng.

## 22. Tiêu chí Go/No-go

### Go

Chỉ đề xuất Go khi:
- DC-07 được đồng bộ và áp dụng một lần.
- A/CC-A kết thúc 15/07; B/CC-B bắt đầu 16/07.
- MAP-07 được xử lý, HR và kế toán ký.
- Timesheet và payroll phân bổ đúng.
- L-07 giữ nguyên sau khi khóa.
- OT-07 hồi tố đúng 150.000 về CC-A.
- ADV-07/OFF-07 và các khoản thanh toán khớp.
- Không có chi phí hoặc thanh toán trùng khi replay.
- Quyền U-07, QL-A, QL-B và payroll group đúng scope.
- Fiori test trước/sau INC-07 có bằng chứng.
- TV-07 và BI access test đạt.
- Headcount và chi phí theo kỳ khớp.
- Các owner đã ký UAT và runbook vận hành sẵn sàng.

### No-go hoặc defer

Hoãn nghiệm thu nếu:
- CC-B chưa có hoặc sai pháp nhân.
- Khoảng hiệu lực có gap/overlap.
- MAP-07 còn mở nhưng hồ sơ NV-07 đã bị đưa vào chốt lương.
- Chi phí tháng 7 bị dồn toàn bộ về CC-A.
- OT-07 bị phân bổ sang CC-B.
- L-07 bị sửa trực tiếp sau khi khóa.
- Có khoản lương/tạm ứng chưa đối chiếu.
- Replay tạo chi phí hoặc thanh toán trùng.
- Quyền A còn hiệu lực sau điều chuyển hoặc U-07 còn truy cập sau TV-07.
- BI làm lộ chi tiết lương cá nhân.
- Thiếu bằng chứng HR, kế toán hoặc owner hệ thống.

## 23. Tình huống thực hành HR-07: câu hỏi và tự đối chiếu

### Đề bài

NS01 có nhân viên NV-07, tài khoản U-07, vào làm 01/07/2026 theo TD-07. NV-07 thuộc A/CC-A từ 01/07 đến hết 15/07, QL-A duyệt công; từ 00:00 ngày 16/07 chuyển sang B/CC-B, QL-B duyệt công theo DC-07 được duyệt ngày 13/07. Hệ thống đích ban đầu chưa có CC-B nên phát sinh MAP-07. Chặn chốt lương cho NV-07, đồng bộ CC-B, gửi bù DC-07, đối chiếu hai khoảng ngày và chỉ bỏ chặn sau khi HR/kế toán ký.

Bảng công đã duyệt:
- TS-A: 80 giờ thường, 8 giờ phép, chi phí 4.400.000 đồng.
- TS-B: 96 giờ thường, 4 giờ làm thêm ngày 21/07, phụ cấp 200.000 đồng, chi phí 5.300.000 đồng.
- Giờ thường và phép 50.000 đồng/giờ; giờ thêm 75.000 đồng/giờ.
- Tổng 184 giờ theo lịch gồm 176 giờ thực làm và 8 giờ phép; 4 giờ thêm nằm ngoài lịch.

ADV-07 là 1.000.000 đồng ngày 10/07. L-07 ghi chi phí 9.700.000 đồng; OFF-07 cấn trừ 1.000.000; BK-07 thanh toán 8.700.000 ngày 03/08. Ngày 05/08 phát hiện OT-07 bị bỏ sót: 2 giờ ngày 14/07, HR duyệt hồi tố 06/08. RET-07 là 150.000 đồng về CC-A; L-07 giữ nguyên. CHI-RET-07 có một dòng và BK-RET-07 ngày 07/08. Sau 07/08, lương phải trả và tạm ứng bằng 0.

Quyền U-07 chuyển từ A sang B ngày 16/07; kiểm tra QL-A, QL-B, payroll group, lỗi Fiori INC-07, nghỉ việc TV-07 ngày 01/09 và báo cáo BI-A/BI-AB/BI-0 theo dữ kiện các mục 12–15.

### Câu hỏi

1. Vì sao MAP-07 phải chặn hồ sơ NV-07 thay vì tự gán toàn tháng về CC-A?
2. Cần chứng minh điều gì sau khi đồng bộ CC-B và gửi bù DC-07?
3. Vì sao 8 giờ phép 09/07 thuộc CC-A và 4 giờ OT ngày 21/07 thuộc CC-B?
4. Tự tính chi phí TS-A, TS-B và tổng L-07.
5. Sau ADV-07 và OFF-07, số còn phải trả là bao nhiêu?
6. Vì sao OT-07 ngày 14/07 phải được hồi tố về CC-A dù được duyệt trong tháng 8?
7. Hai báo cáo theo kỳ ghi sổ và tháng làm việc có tổng nào, khác nhau ở đâu?
8. Những thao tác nào phải bị từ chối với U-07 và QL-A sau 16/07?
9. Làm sao chứng minh lỗi Fiori INC-07 đã được sửa đúng scope?
10. Headcount thay đổi ra sao sau điều chuyển và sau TV-07?
11. Làm sao bảo đảm phát lại OT-07 và thông báo BK-RET-07 không tạo giao dịch trùng?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. CC-B chưa có mapping nên không thể xác định đúng đơn vị chi phí sau 16/07. Gán cả tháng về CC-A sẽ làm sai phân bổ và che giấu lỗi master data. Chỉ chặn NV-07, giữ ngoại lệ MAP-07, gửi bù sau khi CC-B sẵn sàng.
2. Một nhân viên duy nhất; DC-07 áp dụng một lần; A kết thúc hết 15/07; B bắt đầu 16/07; không gap/overlap; CC-B thuộc NS01; QL-A/QL-B đúng khoảng; HR và kế toán ký trước khi bỏ chặn.
3. Ngày 09/07 nằm trong khoảng A/CC-A. Ngày 21/07 nằm trong khoảng B/CC-B. Phân bổ theo ngày làm việc, không theo ngày chạy payroll.
4. TS-A = (80+8)×50.000 = 4.400.000. TS-B = 96×50.000 + 4×75.000 + 200.000 = 5.300.000. Tổng L-07 = 9.700.000.
5. 9.700.000 − 1.000.000 = 8.700.000 đồng còn phải trả.
6. Ngày làm việc gốc 14/07 thuộc A/CC-A. Việc phát hiện và phê duyệt hồi tố tháng 8 không thay đổi đơn vị chịu chi phí của ngày làm việc đó.
7. Theo kỳ ghi sổ: tháng 7 là 9.700.000, tháng 8 thêm 150.000. Theo tháng làm việc sau hồi tố: CC-A 4.550.000, CC-B 5.300.000. Cả hai cùng tổng 9.850.000; khác nhau ở thời điểm ghi sổ và cách phân bổ theo thời gian làm việc.
8. Sau 16/07, U-07 không ghi cho A hoặc tự duyệt; QL-A không sửa hồ sơ hiện tại của NV-07; U-07 không xem lương người khác. QL-B duyệt công B theo scope được cấp.
9. Lưu lỗi 08:10 bị từ chối B, INC-07, phê duyệt thay đổi scope, rồi dùng phiên mới thử 09:00: B thành công, A vẫn bị từ chối. Lưu cả hai kết quả.
10. Ngày 15/07: A=10, B=7, tổng 17. Ngày 16/07 và 31/07: A=9, B=8, tổng 17. Sau TV-07 có hiệu lực: A=9, B=7, tổng 16.
11. Dùng khóa OT-07/employee/date/type để chống tạo RET lần hai; dùng payment reference hoặc transaction ID cho BK-RET-07. Replay phải trả trạng thái đã xử lý, không tạo thêm payroll, GL hoặc payment posting.

</details>

## 24. Checklist nghiệm thu kiểm thử liên phòng ban

1. **Phạm vi nhân sự rõ:** NS01, NV-07, U-07, đơn vị A/B và các hệ thống liên quan.
2. **Quyết định hợp lệ:** TD-07/DC-07 có mã, ngày duyệt và ngày hiệu lực.
3. **Khoảng hiệu lực chính xác:** A hết 15/07, B bắt đầu 16/07, không gap/overlap.
4. **Mapping tổ chức đạt:** CC-B tồn tại đúng pháp nhân và dùng được cho payroll.
5. **MAP-07 được xử lý:** có log, gửi bù và sign-off HR/kế toán.
6. **Idempotency đạt:** gửi lại quyết định không tạo hồ sơ hoặc phân công trùng.
7. **Timesheet đúng scope:** QL-A/QL-B duyệt đúng thời gian.
8. **Payroll đúng số:** TS-A 4.400.000, TS-B 5.300.000, L-07 9.700.000.
9. **Tạm ứng khớp:** ADV-07/OFF-07 cấn trừ 1.000.000, còn trả 8.700.000.
10. **Thanh toán đúng:** BK-07 8.700.000 và đối chiếu đầy đủ.
11. **Hồi tố đúng:** OT-07 2 giờ ngày 14/07 tạo RET-07 150.000 về CC-A.
12. **Không sửa kỳ đã khóa:** L-07 giữ nguyên; điều chỉnh có chứng từ riêng.
13. **Không ghi trùng:** replay OT-07/BK-RET-07 không nhân đôi chi phí hoặc thanh toán.
14. **Số dư cuối đúng:** sau 07/08 lương phải trả và tạm ứng bằng 0.
15. **Báo cáo phân biệt đúng:** kỳ ghi sổ và tháng làm việc đều tổng 9.850.000 theo phạm vi đề.
16. **Phân quyền đạt:** U-07, QL-A, QL-B và payroll group đúng scope.
17. **Fiori đạt:** lỗi INC-07 có kết quả trước/sau và kiểm tra A/B.
18. **Nghỉ việc đạt:** TV-07 có hiệu lực 01/09; U-07 không đăng nhập hoặc giao dịch.
19. **Headcount đúng:** 17 người trước/sau điều chuyển, còn 16 sau nghỉ việc.
20. **BI bảo mật:** BI-A/BI-AB/BI-0 đúng scope, không lộ lương cá nhân hoặc export.
21. **Bằng chứng đầy đủ:** HR, integration, payroll, finance, SAP Functional, SAP Operations và Data Analytics.
22. **Sign-off đúng vai trò:** HR, kế toán, chủ đơn vị, IAM/Operations và test lead.

Kiểm thử liên phòng ban đạt khi quyết định điều chuyển được đồng bộ đúng và có thể truy vết từ hồ sơ HR tới công, lương, chi phí, quyền và báo cáo. Với HR-07, điểm kiểm soát cốt lõi là không chốt sai hồ sơ khi CC-B chưa sẵn sàng; sau khi gửi bù phải chứng minh hai khoảng hiệu lực chính xác, chi phí được phân bổ theo ngày làm việc, hồi tố không sửa bảng đã khóa hoặc tạo giao dịch trùng, và quyền truy cập thay đổi đúng phạm vi.
