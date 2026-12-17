# Diễn tập cutover và cập nhật thời lượng dựa trên kết quả thực

## 1. Vì sao phải diễn tập cutover?

Cutover là giai đoạn chuyển hoạt động từ hệ thống hoặc cách vận hành hiện tại sang hệ thống đích. Đây là chuỗi công việc có thời hạn chặt chẽ: dừng giao dịch, khóa dữ liệu nguồn, trích xuất, chuẩn hóa, nạp dữ liệu, đối soát, chuyển kết nối, kiểm tra quyền, xác nhận nghiệp vụ và mở hệ thống. Một bước hoàn tất muộn có thể làm các bước phụ thuộc phía sau trễ theo, khiến doanh nghiệp không còn đủ thời gian kiểm chứng hoặc khôi phục trước giờ mở cửa.

**Diễn tập cutover (cutover rehearsal)** là lần chạy thử có kiểm soát để xác minh trình tự, người thực hiện, phụ thuộc, công cụ, dữ liệu, thời lượng và tiêu chí quyết định. Mục tiêu không chỉ là chứng minh nhóm dự án có thể chạy hết danh sách công việc. Diễn tập phải cho biết thời gian thực tế, điểm nghẽn, lỗi dữ liệu, thời gian đối soát, khả năng khôi phục và thời điểm cuối cùng phải quyết định tiếp tục hay quay lui.

Kế hoạch cutover ban đầu thường dựa trên ước lượng. Sau mỗi lần diễn tập, đội dự án phải cập nhật thời lượng bằng kết quả đã đo: thời gian bắt đầu/kết thúc, thời gian chờ, số lần chạy lại, thời gian sửa dữ liệu, thời gian kiểm tra và thời gian ký xác nhận. Không được giữ nguyên thời lượng ước lượng nếu kết quả thực cho thấy công việc lâu hơn hoặc có phụ thuộc mới.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — diễn tập cutover kết nối quản trị dữ liệu, tích hợp, vận hành, tài chính, kho, phân quyền và quyết định go/no-go. Kết quả cần có nhật ký kỹ thuật, bằng chứng nghiệp vụ và quyết định của người có thẩm quyền.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập kịch bản diễn tập cutover theo trình tự và dependency.
2. Đo thời lượng thực tế của từng công việc và xác định critical path.
3. Cập nhật kế hoạch dựa trên số đo, thời gian chờ và thời gian xác minh.
4. Đối chiếu số dư, khoản mở, tồn kho, tài sản và ngân hàng sau migration.
5. Phát hiện lỗi ánh xạ dù tổng số dư và bảng cân đối vẫn khớp.
6. Xác định thời điểm quyết định cuối và cửa sổ quay lui.
7. Thực hiện reset hoặc reversal an toàn giữa các lượt thử.
8. Kiểm soát giao dịch ngoại tuyến phát sinh trong cửa sổ đóng băng.
9. Chuẩn bị bằng chứng, sign-off và theo dõi sau khi mở hệ thống.

## 2. Diễn tập cutover khác gì kiểm thử migration?

Kiểm thử migration thường xác nhận dữ liệu được trích xuất, chuyển đổi và nạp đúng. Diễn tập cutover bao gồm migration nhưng còn kiểm tra cả lịch dừng/mở hệ thống, nhân sự, tích hợp, phân quyền, khôi phục và quyết định vận hành.

| Hoạt động | Trọng tâm | Bằng chứng |
|---|---|---|
| Data migration test | Chất lượng và mapping dữ liệu | Source-target reconciliation |
| Integration test | Kết nối và luồng dữ liệu | Interface log, message status |
| Cutover rehearsal | Toàn bộ trình tự chuyển đổi có thời gian | Timeline, run log, dependency và decision gate |
| Rollback rehearsal | Khả năng khôi phục trong cửa sổ cho phép | Restore duration, verification và recovery evidence |
| Go-live readiness | Khả năng vận hành sau chuyển đổi | Sign-off dữ liệu, quyền, kết nối, người trực |
| Post-cutover validation | Số dư và giao dịch sau mở hệ thống | Business reconciliation và exception log |

Một lần nạp dữ liệu thành công chưa chứng minh doanh nghiệp có thể mở hệ thống đúng giờ. Tương tự, hệ thống khởi động được không chứng minh dữ liệu và quyền đã chính xác.

## 3. Nguyên tắc tổ chức diễn tập

### 3.1. Dùng môi trường thử có thể đặt lại

Bài thực hành CD-09 sử dụng môi trường thử có thể reset. Không chạy lỗi mapping, giao dịch thử hoặc thao tác rollback trên hệ thống production. Môi trường cần có:
- Bản dữ liệu nguồn đã chốt.
- Bản sao hoặc restore point đã kiểm tra.
- Cấu hình và mapping được version hóa.
- Tài khoản theo vai trò.
- Log đầy đủ cho migration, integration và đối soát.
- Cơ chế reset/reversal có kiểm soát.
- Đồng hồ và timezone thống nhất.

### 3.2. Một lượt chạy có định danh riêng

Mỗi lượt rehearsal phải có run ID, thời điểm, phiên bản dữ liệu, phiên bản mapping, công cụ và người thực hiện. Không ghi đè nhật ký R1 khi chạy R2. Khi cần thử nhánh lỗi, dùng một bản sao hoặc nhánh thử riêng để không làm nhiễm kết quả clean run.

### 3.3. Phân biệt thời lượng công việc và thời gian lịch

- **Effort time:** thời gian người thực hiện trực tiếp làm việc.
- **Elapsed time:** thời gian từ lúc bắt đầu tới lúc hoàn tất, gồm chờ.
- **Wait time:** thời gian chờ phụ thuộc, phê duyệt hoặc hệ thống.
- **Retry/rework time:** thời gian chạy lại hoặc sửa lỗi.
- **Verification time:** thời gian kiểm tra và đối soát.
- **Critical-path duration:** thời lượng các công việc nối tiếp quyết định thời điểm hoàn tất cuối.

Kế hoạch cutover phải dùng elapsed time cho cửa sổ vận hành. Chỉ cộng effort time sẽ đánh giá thấp thời gian thực tế khi phải chờ batch, người duyệt hoặc hệ thống nguồn.

### 3.4. Không rút ngắn bằng cách bỏ kiểm soát

Nếu đối soát cần 20 phút thì không thể ghi là hoàn tất chỉ vì job nạp dữ liệu kết thúc. Không bỏ qua kiểm tra quyền, số dư, khả năng phục hồi hoặc sign-off để giữ lịch. Khi cửa sổ không đủ, phải dùng decision gate và phương án hoãn đã được phê duyệt.

## 4. Phạm vi và dữ liệu diễn tập CD-09

### 4.1. Bối cảnh

Công ty CT09 sử dụng VND. Thời điểm khóa dữ liệu nguồn là 20:00 ngày 30/09/2026, theo giờ Việt Nam. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng triệu đồng, trừ số lượng và đơn giá ghi riêng.

Bộ dữ liệu dùng để kiểm tra chuyển đổi đối tượng khi triển khai mới hoặc đối chiếu trước/sau chuyển đổi hệ thống. Hai phương án có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi. Phải chọn đúng công cụ và runbook cho phương án đang thử, giữ riêng run ID và nhật ký của từng phương án.

### 4.2. Danh mục đối tượng nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu đồng) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn tại 30/09 |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn tại 30/09 |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Giá trị còn lại; nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 4.3. Bảng cân đối thử nguồn

| Bên Nợ | Giá trị | Bên Có | Giá trị |
|---|---:|---|---:|
| Phải thu AR-01 + AR-02 | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả AP-01 | 70 |
| Nguyên giá tài sản cố định | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

FA-01 có giá trị còn lại 90 = nguyên giá 120 − hao mòn lũy kế 30. Trong sổ cái, ghi nguyên giá 120 ở bên Nợ và hao mòn lũy kế 30 ở bên Có. Giá trị còn lại 90 là số liệu sổ tài sản để đối chiếu, không được cộng thêm 90 vào bảng cân đối thử.

Nếu nạp chi tiết khoản mở AR/AP và các khoản này tự tạo số dư tài khoản đối chiếu, không nạp thêm tổng số dư kiểm soát tương ứng lần nữa. Phải chọn một cách nạp được thiết kế và đối chiếu; không vừa nạp từng khoản mở vừa nạp lại số dư tổng cho cùng nghĩa vụ.

## 5. Chuẩn bị runbook và dependency

Trước khi bấm giờ, chia cutover thành công việc có owner, đầu vào, đầu ra và điều kiện hoàn tất.

| Work package | Owner chính | Đầu vào | Điều kiện hoàn tất |
|---|---|---|---|
| Freeze giao dịch | Cutover manager/Business owner | Lịch cutoff, danh sách hệ thống | Giao dịch mới được dừng theo phạm vi |
| Dừng job/interface | IT/Integration | Job schedule, endpoint list | Không còn xử lý nền ngoài kế hoạch |
| Snapshot nguồn | Data/DB operations | Restore point, source reports | Snapshot có ID và kiểm tra được |
| Chuẩn hóa khóa | Data migration lead | Mapping đã duyệt | Khóa nguồn/đích không mơ hồ |
| Nạp master data | Master data owner | Business partner, org, item, asset master | Đối tượng tham chiếu tồn tại |
| Nạp khoản mở/số dư | Migration lead/Finance | AR/AP, stock, FA, bank, GL | Thứ tự phụ thuộc đúng |
| Đối soát | Finance/Warehouse | Source-target reports | Sai lệch được giải thích và xử lý |
| Kiểm tra quyền/kết nối | IAM/Operations | Role matrix, interface inventory | Người dùng và luồng hệ thống hoạt động đúng |
| Go/no-go | Steering committee | Evidence pack, risk log | Quyết định được ghi nhận |
| Mở hệ thống | Operations | Quyết định Go | Dịch vụ và giao dịch được mở theo phạm vi |
| Kiểm tra sau mở | Business/Operations | Runbook và giao dịch kiểm tra | Số dư, interface và giao dịch hợp lệ |

Thứ tự nạp phụ thuộc vào master data. Business partner và tổ chức đích phải tồn tại trước khoản mở AR/AP; material và cấu trúc kho phải tồn tại trước số dư tồn; asset master phải sẵn sàng trước dữ liệu tài sản. Không chạy một bước khi đối tượng tham chiếu bắt buộc chưa được xác nhận.

## 6. Ghi nhận thời lượng thực tế

### 6.1. Nhật ký thời gian tối thiểu

Mỗi công việc nên ghi:

| Trường | Nội dung |
|---|---|
| Run ID | Mã lượt rehearsal |
| Work item ID | Mã bước trong runbook |
| Owner | Người chịu trách nhiệm |
| Planned start/end | Thời gian kế hoạch |
| Actual start/end | Thời gian thực tế |
| Elapsed duration | Thời gian thực tế đã trôi qua |
| Wait time | Thời gian chờ |
| Retry/rework | Số lần và thời lượng xử lý lại |
| Dependency | Bước phải hoàn tất trước |
| Evidence reference | Log, report hoặc ticket |
| Result | Pass, fail, blocked, rolled back |
| Notes | Nguyên nhân chênh lệch và hành động |

### 6.2. Ghi cả thời gian chờ và xác minh

Ví dụ, job nạp dữ liệu chạy 10 phút nhưng người kiểm tra cần thêm 20 phút để đối chiếu. Thời lượng hoàn tất công việc không phải 10 phút. Cần ghi cả job duration và verification duration. Tương tự, thời gian đợi owner duyệt hoặc chờ master data đồng bộ phải nằm trong elapsed time.

### 6.3. Cập nhật ước lượng

Sau mỗi lần diễn tập:
1. So planned với actual.
2. Tách thời gian xử lý chính, chờ, sửa và xác minh.
3. Xác định công việc nào nằm trên critical path.
4. Ghi nguyên nhân tăng/giảm thời gian.
5. Cập nhật dependency và nguồn lực.
6. Đưa thời lượng đã đo vào phiên bản kế hoạch mới.
7. Giữ buffer và mốc quyết định quay lui.
8. Yêu cầu owner xác nhận runbook đã cập nhật.

Không lấy một lần chạy nhanh nhất làm cam kết nếu chưa hiểu điều kiện tạo ra kết quả đó. Một lượt chạy có dữ liệu ít hơn, ít lỗi hơn hoặc có nhiều người hỗ trợ hơn có thể không đại diện cho lần chuyển đổi thực tế.

## 7. Trình tự diễn tập và các mốc CD-09

### 7.1. Timeline được giao

| Giờ | Hoạt động | Bằng chứng/kết quả |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Freeze log, source snapshot, restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo thứ tự phụ thuộc | Mapping version, load log |
| 21:40–22:10 | Đối soát R1 và phát hiện hai khóa khách hàng bị hoán đổi | R1 reconciliation report |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút | Updated estimate |
| 23:10 | Thời điểm dự kiến hoàn tất R2 và xác minh nếu tiếp tục theo ước lượng | Không kịp decision gate |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Hard deadline |

### 7.2. Phân loại thời lượng trong timeline

Các khoảng 20:00–20:30, 20:30–21:40 và 21:40–22:10 là các mốc thực tế của lượt diễn tập R1. Mốc sửa/R2 40 phút và xác minh 20 phút là ước lượng tại 22:10, không phải thời gian đã hoàn tất. Khi cập nhật kế hoạch, phải giữ sự phân biệt này.

Từ 22:10, nếu tiếp tục:
- Sửa và chạy R2: 40 phút, dự kiến tới 22:50.
- Kiểm chứng: thêm 20 phút, dự kiến tới 23:10.

Không được ghi 22:10 là thời điểm R2 đã bắt đầu hoặc 23:10 là kết quả đã được xác nhận. Đây là dự báo dựa trên ước lượng.

## 8. Phát hiện lỗi R1: khóa khách hàng bị hoán đổi

### 8.1. Lỗi chuẩn hóa và ánh xạ

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ sửa tay sau đó ghép nhầm:
- AR-01 sang BP-B thay vì BP-A.
- AR-02 sang BP-A thay vì BP-B.

Tổng phải thu vẫn là 130 triệu đồng. Tổng Nợ/Có vẫn cân 350 triệu đồng. Tuy nhiên, số dư từng đối tác sai và tình trạng quá hạn bị chuyển nhầm khách hàng.

### 8.2. Đối chiếu theo khóa đích

Quy ước variance = số đích − số nguồn:

| Đối tác | Nguồn đúng | R1 đích | Variance | Kết quả |
|---|---:|---:|---:|---|
| BP-A | 80 | 50 | -30 | Sai |
| BP-B | 50 | 80 | +30 | Sai |
| **Tổng** | **130** | **130** | **0** | Tổng đúng nhưng chi tiết sai |

AR-01 là khoản của khách A-09, hạn 25/09, đã quá hạn tại ngày chốt 30/09. AR-02 thuộc B-09, hạn 12/10, chưa đến hạn. Khi hoán đổi BP-A/BP-B, báo cáo tuổi nợ và hoạt động thu hồi công nợ sẽ gán sai khách hàng. Đây là lỗi nghiệp vụ trọng yếu dù tổng AR và bảng cân đối vẫn khớp.

### 8.3. Vì sao tổng cân không đủ?

Tổng số dư chỉ kiểm tra tổng hợp. Nó không chứng minh:
- Khoản mở gắn đúng khách hàng.
- Hạn thanh toán và tuổi nợ đúng.
- Chứng từ truy được về khóa nguồn.
- Người phụ trách thu hồi công nợ nhận đúng danh sách.
- Phân quyền và tranh chấp gắn đúng đối tác.

Do đó, reconciliation phải có cấp tổng và cấp chi tiết theo source key, business partner, chứng từ, hạn thanh toán và tài khoản.

## 9. Xử lý R1 và chuẩn bị R2 an toàn

Khi phát hiện R1 sai:
1. Dừng bước ký xác nhận R1.
2. Giữ nguyên log, báo cáo và mapping version R1.
3. Đánh dấu hai dòng sai và ghi variance BP-A -30, BP-B +30.
4. Sửa bảng ánh xạ theo dữ liệu chủ đã xác nhận.
5. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử.
6. Xác nhận các dòng R1 đã được loại khỏi trạng thái đích theo cách có audit.
7. Chạy R2 với cùng đầu vào đã chốt và mapping đã sửa.
8. Đối chiếu số lượng dòng theo từng source key.
9. Xác nhận mỗi khóa nguồn chỉ có một dòng đích đúng.
10. Lưu run ID R2, mapping version, người thực hiện và reviewer.

Không xóa log R1 để làm sạch kết quả. Không nạp chồng hai khoản mới lên hai khoản R1 đang tồn tại. Nếu môi trường được reset, lưu bằng chứng reset và xác nhận trạng thái trước R2; nếu dùng reversal, giữ liên kết tới chứng từ gốc.

## 10. Kết quả kỳ vọng của R2

R2 phải giữ đúng ánh xạ:

| Khóa nguồn | Khóa đích | Giá trị (triệu đồng) | Điều kiện |
|---|---|---:|---|
| AR-01 | BP-A | 80 | Khách A-09, quá hạn |
| AR-02 | BP-B | 50 | Khách B-09, chưa đến hạn |
| AP-01 | BP-C | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | 90 | Giá trị còn lại, đối chiếu nguyên giá/hao mòn |
| BK-01 | NH-01 | 40 | Khớp sao kê |

Tiêu chí:
- Một dòng đích cho mỗi khóa nguồn trong phạm vi dữ liệu.
- Không trùng business partner hoặc chứng từ.
- Không mất khoản mở.
- Không đổi due date hoặc trạng thái thanh toán.
- Số lượng tồn là 100 chiếc, đúng tổ chức/vị trí.
- Giá trị tồn là 60 triệu.
- Tài sản có giá trị còn lại 90 triệu, nguyên giá 120 và hao mòn 30.
- Tiền gửi 40 triệu khớp sao kê.
- Tổng Nợ/Có 350 triệu mỗi bên.
- Không có sai lệch chưa giải thích.

## 11. Nhánh thử riêng: thiếu trường bắt buộc BP-B

Ngoài R2 sạch, chạy một nhánh âm tính riêng trên bản sao có thể reset. Cố ý bỏ trường bắt buộc của BP-B để kiểm tra cơ chế từ chối đối tượng.

Kết quả mong đợi:
- BP-B bị từ chối với lỗi validation cụ thể.
- AR-02 không được nạp như một khoản phải thu hợp lệ nếu business partner tham chiếu chưa đủ.
- Hệ thống lưu source key AR-02, lỗi, thời điểm và run ID.
- Các đối tượng không phụ thuộc vẫn được xử lý theo thiết kế; không đánh dấu toàn bộ batch là thành công nếu còn reject.
- Sau khi bổ sung trường bắt buộc và xác nhận BP-B, nạp lại theo đúng thứ tự phụ thuộc.
- AR-02 được tạo đúng một lần và liên kết BP-B.
- Báo cáo cuối không còn reject chưa xử lý.

Nhánh âm tính phải tách khỏi R2 sạch. Không để lỗi có chủ đích làm bẩn dữ liệu nghiệm thu R2. Thứ tự tải phải là master BP-B trước, sau đó mới tải khoản mở AR-02.

## 12. Đối chiếu các miền dữ liệu khác

### 12.1. Phải trả

AP-01 trị giá 70 triệu đồng gắn BP-C, chưa thanh toán. Kiểm tra:
- Business partner BP-C đúng nhà cung cấp.
- Chứng từ nguồn AP-01 và hạn/điều khoản thanh toán nếu có trong dữ liệu nguồn.
- Tài khoản phải trả và currency VND.
- Trạng thái chưa thanh toán.
- Số dư chi tiết khớp tài khoản kiểm soát.
- Không có bản ghi trùng do nạp cả open item và số dư tổng.

### 12.2. Tồn kho

ST-01 có 100 chiếc, đơn giá 600.000 đồng, tổng giá trị 60 triệu. Khóa đích phải đúng PL1/K01/M01/L01. Kiểm tra:
- Plant PL1.
- Storage location K01.
- Material M01.
- Batch/lot/valuation dimension L01 theo cấu trúc dữ liệu được giao.
- Số lượng 100 chiếc.
- Giá trị 60 triệu.
- Đơn vị tính và quy tắc định giá.
- Tổng tồn theo vị trí và tổng sổ cái.

Không chỉ đối chiếu tổng giá trị. Sai kho hoặc sai material có thể làm tổng vẫn đúng nhưng khả năng xuất/kiểm kê sai.

### 12.3. Tài sản cố định

FA-01 ánh xạ TS-01, giá trị còn lại 90 triệu, nguyên giá 120 triệu và hao mòn lũy kế 30 triệu. Kiểm tra sổ tài sản và GL cùng một cách biểu diễn. Không nhập thêm 90 triệu vào sổ cái nếu nguyên giá và hao mòn đã tạo đúng số dư 120/30. Đối chiếu asset ID, nguyên giá, ngày bắt đầu khấu hao nếu có, hao mòn lũy kế và giá trị còn lại.

### 12.4. Tiền gửi ngân hàng

BK-01 ánh xạ NH-01, số dư 40 triệu đã đối chiếu sao kê. Kiểm tra:
- Đúng tài khoản ngân hàng.
- Đúng số dư tại thời điểm 20:00.
- Sao kê và báo cáo nguồn khớp.
- Không nạp thêm số dư nếu bank/opening balance đã tạo số dư GL tương ứng.
- Giao dịch thử sau đó được phân biệt với snapshot chốt nguồn.

## 13. Thử giao dịch thu 20 triệu sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01 để kiểm tra xử lý khoản thu và cập nhật số dư.

Expected result:
- AR-01/BP-A giảm từ 80 xuống 60 triệu.
- AR-02/BP-B giữ nguyên 50 triệu.
- Tổng AR còn 110 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Tổng tài sản/đối ứng cập nhật theo bút toán thu tiền được thiết kế.
- Giao dịch thử có mã và run ID riêng.

Giao dịch thu 20 triệu này chỉ dùng trong bản sao thử sau R2. Loại nó khỏi biên bản số dư tại thời điểm khóa nguồn 20:00 ngày 30/09. Không sửa snapshot nguồn hoặc báo cáo opening balance để phản ánh giao dịch phát sinh sau thời điểm chốt.

## 14. Hai phương án công cụ và nhật ký migration

CD-09 yêu cầu phân biệt hai phương án chuyển đổi, mỗi phương án có công cụ và nhật ký riêng. Kế hoạch cần ghi rõ:
- Phương án đang thử và phạm vi đối tượng.
- Công cụ được phê duyệt cho phương án đó.
- Run ID, mapping version và log riêng.
- Trạng thái dữ liệu nguồn và đích.
- Quy tắc reset/reversal trong môi trường thử.
- Người vận hành và người kiểm tra.

Không dùng Migration Cockpit để nạp lại vào hệ thống đã chuyển đổi. Sau khi hệ thống đã được switch, mọi điều chỉnh phải đi theo quy trình correction/reconciliation đã phê duyệt, có chứng từ và audit trail. Không chạy một đợt migration mới lên hệ thống đang vận hành chỉ để sửa vài dòng sai.

Khi so sánh phương án triển khai mới với phương án chuyển đổi hệ thống hiện hữu, phải so theo cùng bộ dữ liệu và tiêu chí nhưng giữ công cụ/run log tách biệt. Không lấy log của phương án này làm bằng chứng cho phương án kia.

## 15. Cửa sổ đóng băng và giao dịch ngoại tuyến OFF-09

Từ 20:00 ngày 30/09, phạm vi nguồn được khóa để chụp số dư và chuyển dữ liệu. Mọi tác vụ nền, interface và người dùng phải tuân theo freeze plan.

OFF-09 phát sinh lúc 21:55 trong cửa sổ đóng băng. Đây là giao dịch ngoại tuyến, không được tự ý nhập ngay vào một hệ thống đang bị khóa hoặc nhập đồng thời vào cả nguồn và đích.

Cách xử lý:
1. Ghi OFF-09 vào sổ theo dõi ngoại tuyến với event time 21:55.
2. Ghi người tạo, nội dung, chứng từ nguồn và trạng thái phê duyệt.
3. Chờ quyết định hệ thống nào được mở lại.
4. Sau khi mở, nhập OFF-09 đúng một lần trên hệ thống được chọn.
5. Lưu posting time thực tế và tham chiếu event time 21:55.
6. Đối chiếu để bảo đảm giao dịch không tồn tại ở cả nguồn và đích.
7. Không cộng OFF-09 vào ảnh chốt số dư 20:00.

Nếu quyết định rollback và mở lại hệ thống nguồn, nhập giao dịch trên nguồn theo quy trình được chọn. Nếu cutover thành công và hệ thống đích được mở, nhập trên đích. Chỉ một hệ thống được ghi nhận giao dịch.

## 16. Tính cửa sổ quay lui và thời điểm quyết định cuối

Dữ kiện CD-09:
- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Dự phòng: 15 phút.
- Hạn đưa hệ thống đã xác minh trở lại phục vụ: 00:00 ngày 01/10/2026.

Tổng cửa sổ cần cho rollback:

\[
45 + 15 + 15 = 75 \text{ phút}
\]

Vì vậy, thời điểm bắt đầu rollback muộn nhất là 22:45 ngày 30/09:

\[
00{:}00 - 75 \text{ phút} = 22{:}45
\]

Đây là **mốc quyết định cuối**. Nếu không còn đủ bằng chứng để Go, phải hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không đợi tới hạn 00:00 mới bắt đầu rollback.

## 17. Quyết định R1: hoãn và quay lui

Tại 22:10, R1 phát hiện hai khoản AR bị hoán đổi. Chủ nghiệp vụ không ký số liệu R1. Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục sửa và chạy R2 theo ước lượng.

Tính lại:
- Từ 22:10 đến 22:45 chỉ còn 35 phút trước mốc bắt đầu rollback muộn nhất.
- Sửa và chạy R2 ước lượng 40 phút.
- Xác minh ước lượng thêm 20 phút.
- R2 và xác minh dự kiến hoàn tất 23:10.
- 23:10 muộn hơn 22:45 và chỉ còn 50 phút đến hạn 00:00, thấp hơn 75 phút cần cho rollback.

Vì vậy, tiếp tục R2 trong cửa sổ này sẽ làm mất khả năng quay lui an toàn. Quyết định đúng của ban chỉ đạo là hoãn, giữ nguyên bằng chứng R1 và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

### 17.1. Điều kiện của quyết định hoãn

- Không ký số liệu R1.
- Không mở hệ thống đích cho giao dịch nghiệp vụ.
- Giữ nguyên run log và báo cáo variance.
- Thực hiện rollback theo runbook đã diễn tập.
- Xác minh hệ thống được khôi phục trước 00:00.
- Thông báo quyết định hoãn tới các đơn vị bị ảnh hưởng.
- Ghi rõ owner, thời điểm, lý do và điều kiện cho lần diễn tập tiếp theo.

## 18. Trình tự rollback

Rollback phải là một quy trình đã được thử, có owner và tiêu chí hoàn tất.

1. Ban chỉ đạo xác nhận quyết định hoãn/quay lui.
2. Cutover manager dừng bước chuyển tiếp và xác nhận không phát sinh giao dịch mới trên đích.
3. Operations giữ lại log, snapshot, mapping và bằng chứng R1.
4. Khôi phục hệ thống theo restore point đã xác nhận.
5. Xác minh dịch vụ, dữ liệu và kết nối nguồn.
6. Kiểm tra quyền truy cập của người dùng vận hành.
7. Đối chiếu số dư và các giao dịch tại thời điểm khôi phục.
8. Xác nhận thời gian phục hồi và phần dự phòng.
9. Thông báo hệ thống nào được phép hoạt động.
10. Ghi nhận giao dịch ngoại tuyến như OFF-09 để nhập đúng một lần sau khi mở lại.

Thời lượng kế hoạch của CD-09 là 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Nhật ký thực tế phải ghi riêng từng khoảng. Nếu thực tế vượt thời lượng, phải phân tích nguyên nhân và cập nhật runbook trước lần tiếp theo.

## 19. Diễn tập độc lập tiếp theo và cập nhật thời lượng

Trong lần diễn tập độc lập tiếp theo:
- R2 có khóa đúng.
- Giao dịch kiểm tra hoàn tất trước 22:35.
- Kết quả được lưu trong run ID mới.
- Không dùng kết quả thành công này để xóa hoặc ghi đè lỗi R1.
- Đối chiếu số dư, quyền, kết nối, khả năng phục hồi và nhân sự trực trước khi phê duyệt.

Mốc hoàn tất trước 22:35 là kết quả của lần diễn tập độc lập tiếp theo, không phải kết quả của R1. Steering committee chỉ phê duyệt khi mọi điều kiện Go được xác nhận; việc R2 đúng khóa tự nó chưa đủ.

### 19.1. Cập nhật kế hoạch sau diễn tập

Cập nhật tối thiểu:
- Thời lượng thực tế từng work package.
- Thời gian chờ master data và approval.
- Thời gian nạp, đối soát, sửa lỗi và retest.
- Dependency mới phát hiện.
- Owner và nguồn lực cần có.
- Critical path và thời điểm quyết định.
- Thời lượng rollback và xác minh.
- Buffer còn lại tới deadline.
- Các bước không được phép bỏ qua.
- Kịch bản hoãn và thông báo người dùng.

### 19.2. Không lấy kết quả R2 làm lý do bỏ buffer

Một lần chạy R2 thành công trước 22:35 cho thấy phương án có thể đạt mốc trong điều kiện của lần diễn tập đó. Kế hoạch cuối vẫn phải bảo vệ thời gian xác minh và cửa sổ rollback. Nếu thay đổi dữ liệu, khối lượng, cấu hình, công cụ, nguồn lực hoặc dependency, phải đánh giá lại thời lượng.

## 20. Tiêu chí Go/No-go

### 20.1. Go

Chỉ phê duyệt khi tất cả điều kiện bắt buộc được xác nhận:
- R2 đúng khóa, không còn sai lệch chưa giải thích.
- AR/AP đúng business partner, chứng từ, hạn thanh toán và tài khoản.
- Tồn kho đúng plant, kho, material, vị trí, số lượng và giá trị.
- Tài sản khớp nguyên giá, hao mòn và giá trị còn lại.
- Tiền gửi khớp sao kê.
- Bảng cân đối thử Nợ/Có đều 350 triệu.
- Không double count khoản mở và tài khoản kiểm soát.
- Quyền người dùng và phân tách nhiệm vụ đúng.
- Kết nối và interface hoạt động theo phạm vi mở.
- Backup/restore và khả năng phục hồi đã được xác minh.
- Nhân sự trực và đầu mối escalation sẵn sàng.
- OFF-09 có phương án nhập đúng một lần sau khi mở.
- Trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo ký đúng trách nhiệm.

### 20.2. No-go hoặc hoãn

Không mở hệ thống nếu:
- Khóa khách hàng còn hoán đổi hoặc khoản mở gắn sai đối tác.
- Chỉ tổng số dư khớp nhưng chi tiết sai.
- Thiếu BP-B hoặc master data tham chiếu chưa hợp lệ.
- Số lượng hoặc giá trị tồn không khớp.
- FA net value bị ghi trùng với gross/accumulated depreciation.
- AR/AP open item bị nạp trùng với control account.
- Bank balance chưa đối chiếu.
- Phân quyền hoặc kết nối chưa được kiểm chứng.
- Không đủ thời gian xác minh và rollback.
- Thiếu người trực hoặc người có thẩm quyền ký.
- Không xác định được cách xử lý OFF-09.

## 21. Bàn giao và theo dõi sau khi mở lại

### 21.1. Chữ ký theo chuyên môn

| Người ký | Nội dung xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ, khoản mở, sổ cái và số dư |
| Trưởng kho | Số lượng, vị trí và giá trị tồn |
| Trưởng vận hành | Thời gian, kết nối, khả năng phục hồi và nhân sự trực |
| Ban chỉ đạo | Quyết định Go/No-go hoặc hoãn |
| Cutover manager | Nhật ký trình tự, dependency và hoàn thành runbook |

### 21.2. Bộ bằng chứng bàn giao

Lưu:
- Run ID của từng lượt.
- Thời điểm bắt đầu/kết thúc.
- Mapping và phiên bản dữ liệu.
- Khóa sai và khóa đúng.
- Báo cáo chênh lệch trước/sau.
- Danh sách reject và cách xử lý.
- Người thực hiện và người kiểm tra.
- Bằng chứng reset/reversal.
- Quyết định Go/No-go.
- Biên bản ký của các owner.
- Nhật ký rollback nếu có.
- Theo dõi OFF-09, tác vụ nền và interface sau mở lại.

Phân biệt ba loại hồ sơ:
1. **Quyết định dự án:** quyết định Go, No-go, hoãn hoặc rollback của ban chỉ đạo.
2. **Nhật ký kỹ thuật:** run log, interface log, restore log và thời gian xử lý.
3. **Xác nhận nghiệp vụ:** chữ ký tài chính, kho và owner quy trình.

Một log kỹ thuật thành công không thay thế chữ ký nghiệp vụ; một biên bản quyết định cũng không thay thế chi tiết kỹ thuật cần để audit.

### 21.3. Theo dõi sau mở

Sau khi mở hệ thống được chọn:
- Nhập OFF-09 đúng một lần.
- Theo dõi job và interface đang chờ.
- Đối chiếu số dư đầu ngày với snapshot đã ký.
- Kiểm tra giao dịch đầu tiên theo từng quy trình.
- Theo dõi lỗi, duplicate và giao dịch pending.
- Xác nhận quyền và người trực.
- Đóng ngoại lệ khi có bằng chứng và owner xác nhận.

## 22. Tình huống thực hành CD-09: tự tính và ra quyết định

### Đề bài

CT09 dùng VND, giờ Việt Nam. Khóa nguồn lúc 20:00 ngày 30/09/2026. Giá trị trong bảng tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Giá trị | Dữ kiện |
|---|---|---:|---|
| AR-01 | BP-A | 80 | A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | 50 | B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | 60 | 100 chiếc × 600.000 |
| FA-01 | TS-01 | 90 | Nguyên giá 120, hao mòn 30 |
| BK-01 | NH-01 | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử có Nợ: AR 130, tồn kho 60, nguyên giá tài sản 120, tiền 40. Có: hao mòn 30, AP 70, vốn 250. Tổng Nợ/Có 350. FA-01 có giá trị còn lại 90, không nhập thêm 90 vào GL ngoài nguyên giá và hao mòn. Nếu khoản mở tạo số dư control account thì không nạp tổng số dư tương ứng lần nữa.

R1 chuẩn hóa A-09 và B-09 thành cùng khóa 09 rồi hoán đổi mapping: AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR 130 và GL vẫn cân, nhưng BP-A lệch -30, BP-B lệch +30 theo quy ước đích trừ nguồn. Giữ log R1, sửa mapping và reset/reverse hợp lệ trước R2.

Timeline: 20:00–20:30 freeze và snapshot; 20:30–21:40 chuẩn hóa/nạp; 21:40–22:10 đối soát R1. Tại 22:10, sửa và chạy R2 ước lượng 40 phút, xác minh 20 phút. Hệ thống đã xác minh phải trở lại phục vụ trước 00:00 ngày 01/10. Rollback cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. OFF-09 phát sinh lúc 21:55 phải được ghi đúng một lần sau khi mở lại, không cộng vào snapshot 20:00.

### Câu hỏi

1. Vì sao R1 vẫn có tổng AR 130 và GL cân nhưng vẫn phải No-go?
2. Tính variance BP-A và BP-B theo quy ước đích trừ nguồn.
3. Vì sao FA-01 chỉ có giá trị còn lại 90 nhưng GL ghi nguyên giá 120 và hao mòn 30?
4. Điều gì xảy ra nếu nạp khoản mở AR/AP và số dư control account cùng lúc?
5. Tại sao cần giữ log R1 và reset/reverse trước R2?
6. Kết quả nào phải có trong R2?
7. Tính thời điểm bắt đầu rollback muộn nhất.
8. Nếu tiếp tục R2 từ 22:10, thời điểm xác minh dự kiến là khi nào và vì sao không đủ cửa sổ?
9. Tại sao ban chỉ đạo phải hoãn thay vì chờ 23:10?
10. OFF-09 được xử lý thế nào để không ghi nhận hai lần?
11. Những điều kiện nào phải xác nhận trước khi phê duyệt ở lần diễn tập độc lập tiếp theo?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Tổng AR chỉ phản ánh 80+50=130. R1 đã gắn sai khách hàng và làm sai tuổi nợ; BP-A/BP-B lệch chi tiết dù tổng và GL cân. Đây là lỗi dữ liệu nghiệp vụ critical.
2. BP-A: 50−80 = -30. BP-B: 80−50 = +30. Tổng variance bằng 0 nhưng hai đối tác sai.
3. Giá trị còn lại = 120−30 = 90. GL ghi nguyên giá Nợ 120 và hao mòn Có 30; không cộng thêm net value 90 vào GL.
4. Tạo số dư trùng cho AR/AP control account. Chọn cách nạp theo thiết kế và đối chiếu một lần.
5. R1 là bằng chứng lỗi và phục vụ audit/root cause. Reset/reversal bảo đảm R2 không nạp chồng hai khoản đã tồn tại.
6. AR-01->BP-A 80; AR-02->BP-B 50; AP-01->BP-C 70; ST-01 đúng vị trí và 100 chiếc/60; FA-01/TS-01 net90 khớp gross120/accum dep30; BK-01/NH-01 40; mỗi source key đúng một dòng; TB Nợ/Có 350.
7. 00:00 trừ 75 phút = 22:45 ngày 30/09.
8. R2 40 phút từ 22:10 tới 22:50; xác minh thêm 20 phút tới 23:10. Thời điểm này đã sau mốc rollback muộn nhất 22:45.
9. Nếu chờ tới 23:10, chỉ còn 50 phút tới deadline, ít hơn 75 phút cần cho rollback. Phải bảo vệ khả năng phục hồi và hoãn trước hoặc tại 22:45.
10. Ghi OFF-09 vào sổ ngoại tuyến với event time 21:55; sau khi mở hệ thống được chọn, nhập đúng một lần, giữ posting time thực tế và không cộng vào snapshot 20:00.
11. R2 đúng khóa; đối soát số dư; phân quyền; kết nối; restore/recovery; nhân sự trực; phương án OFF-09; trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo xác nhận.

</details>

## 23. Checklist nghiệm thu diễn tập cutover

1. **Phạm vi và thời điểm rõ:** CT09, VND, timezone và cutoff 20:00 ngày 30/09/2026.
2. **Môi trường thử an toàn:** có restore point, reset/reversal và log riêng.
3. **Runbook có owner:** từng bước, dependency, đầu vào/đầu ra và điều kiện hoàn tất.
4. **Thời lượng được đo:** planned/actual, elapsed, wait, retry và verification.
5. **R1 được lưu:** giữ log và variance BP-A -30/BP-B +30.
6. **Mapping đúng:** AR-01/BP-A, AR-02/BP-B, AP-01/BP-C.
7. **Kho khớp:** 100 chiếc, 60 triệu, đúng PL1/K01/M01/L01.
8. **Tài sản khớp:** net 90, gross 120, hao mòn 30; không ghi trùng.
9. **Ngân hàng khớp:** BK-01/NH-01 40 triệu.
10. **Trial balance cân:** Nợ 350, Có 350 và không double count control account.
11. **R2 idempotent:** mỗi source key đúng một dòng, không nạp chồng R1.
12. **Nhánh âm tính:** thiếu trường BP-B bị reject và reload đúng thứ tự.
13. **Giao dịch thử:** thu 20 triệu làm BP-A còn 60, BP-B còn 50, bank 60; loại khỏi snapshot 20:00.
14. **Công cụ đúng phương án:** công cụ và run log riêng; không nạp lại Migration Cockpit vào hệ thống đã chuyển đổi.
15. **Freeze được kiểm soát:** job/interface dừng và snapshot nguồn có bằng chứng.
16. **Rollback có cửa sổ:** 45+15+15=75 phút; quyết định cuối 22:45.
17. **Go/no-go có thẩm quyền:** không ký R1; quyết định hoãn trước hạn khi không đủ cửa sổ.
18. **OFF-09 được quản lý:** event 21:55, nhập một lần sau khi mở, ngoài snapshot 20:00.
19. **Lần diễn tập tiếp theo:** R2 đúng và giao dịch kiểm tra hoàn tất trước 22:35, các gate khác cũng đạt.
20. **Bàn giao đầy đủ:** run ID, chênh lệch, log, người thực hiện, reviewer và chữ ký nghiệp vụ/ban chỉ đạo.
21. **Theo dõi sau mở:** OFF-09, job, interface, số dư và giao dịch đầu tiên có owner.

Diễn tập cutover đạt yêu cầu khi nhóm dự án không chỉ chạy đúng dữ liệu mà còn biết thời lượng thực tế, nhận diện sai lệch ở cấp chi tiết, giữ bằng chứng, bảo vệ cửa sổ rollback và đưa ra quyết định đúng hạn. Với CD-09, R1 phải bị từ chối dù tổng AR và GL cân; ước lượng R2 tới 23:10 không còn đủ thời gian rollback từ mốc 22:45; lần diễn tập tiếp theo chỉ được phê duyệt sau khi R2 đúng và mọi điều kiện nghiệp vụ, vận hành, phục hồi và nhân sự đều được xác nhận.
