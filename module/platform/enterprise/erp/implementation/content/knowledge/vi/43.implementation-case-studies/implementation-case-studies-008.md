# Diễn tập cutover với lỗi nạp dữ liệu và quyết định go hoặc no-go

## 1. Mục tiêu và bối cảnh tình huống

Trong dịch vụ **ERP_IMPLEMENTATION**, cutover là giai đoạn chuyển từ hệ thống nguồn sang ERP đích để bắt đầu vận hành chính thức. Một kế hoạch cutover cần điều phối khóa giao dịch, trích xuất dữ liệu, nạp master data và số dư, đối soát, kiểm tra quyền/kết nối, xử lý giao dịch ngoại tuyến và đưa hệ thống vào phục vụ. Quyết định Go/No-Go phải dựa trên bằng chứng của toàn bộ chuỗi này và thời gian còn lại để khôi phục an toàn.

Tình huống CD-09 mô phỏng một lỗi nạp dữ liệu khó phát hiện: hai khoản phải thu bị hoán đổi khách hàng nhưng tổng công nợ vẫn bằng số nguồn và Trial Balance vẫn cân. Nếu chỉ so tổng số tiền, đội cutover có thể kết luận sai rằng dữ liệu đã chính xác. Sai lệch thực chất làm khoản quá hạn thuộc nhầm khách hàng, ảnh hưởng thu hồi nợ, đối chiếu và kiểm soát.

Bài học trọng tâm:

- Cutover cần đối chiếu theo khóa nghiệp vụ và đối tượng, không chỉ theo tổng tiền.
- Mỗi lượt chạy phải có snapshot, run ID, công cụ và nhật ký riêng.
- Không nạp chồng dữ liệu mới lên lượt lỗi chưa được reset/đảo hợp lệ.
- Khi kết quả commit chưa rõ, phải coi là Unknown và xác minh trước khi chạy lại.
- Quyết định No-Go phải được đưa ra trước khi mất cửa sổ rollback.
- Giao dịch ngoại tuyến phát sinh sau snapshot phải được quản lý riêng và nhập đúng một lần.

## 2. Mục tiêu học tập

Sau khi hoàn thành tình huống, người học có thể:

1. Đọc và kiểm tra bảng số dư nguồn trước cutover.
2. Xác định quan hệ giữa source key, destination key và business partner.
3. Phát hiện lỗi hoán đổi khoản mở dù tổng AR và Trial Balance vẫn cân.
4. Lập kế hoạch bảo toàn log, sửa mapping, reset/đảo và chạy lại.
5. Phân biệt lượt R1, lượt R2 và các nhánh kiểm thử độc lập.
6. Tính decision deadline từ thời gian khôi phục, xác minh và dự phòng.
7. Ra quyết định Go/No-Go có căn cứ, đúng thẩm quyền.
8. Xử lý giao dịch ngoại tuyến và giao dịch thử sau cutover mà không làm sai snapshot nguồn.

## 3. Bối cảnh và phạm vi dữ liệu CD-09

**Công ty:** CT09. **Tiền tệ:** VND. **Múi giờ:** giờ Việt Nam. **Thời điểm chốt nguồn:** 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị tiền trong bảng được biểu diễn bằng triệu đồng, trừ khi ghi rõ đơn giá.

Bộ dữ liệu được dùng để diễn tập di chuyển đối tượng và đối chiếu trước/sau chuyển đổi. Hai phương án thực hiện có công cụ và nhật ký riêng. Không trộn kết quả của hai phương án và không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi.

### 3.1. Danh sách số dư và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 VND |
| FA-01 | TS-01 | Tài sản | 90 net | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 3.2. Trial Balance nguồn

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 |  |  |
| **Tổng** | **350** | **Tổng** | **350** |

Giá trị tài sản ròng là 90 = nguyên giá 120 − hao mòn lũy kế 30. Giá trị ròng này dùng để kiểm tra sổ tài sản; không ghi thêm 90 thành một số dư tài sản mới trong GL khi GL đã có nguyên giá và hao mòn.

Nếu khoản mở theo từng khách hàng/nhà cung cấp đã tự tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng của tài khoản kiểm soát. Cần xác định rõ cách nạp được chọn để tránh ghi nhận hai lần.

## 4. Đề bài diễn tập: lỗi mapping trong lượt R1

### 4.1. Diễn biến được cung cấp

Ở lượt R1, bước chuẩn hóa mã khách hàng xử lý sai: A-09 và B-09 cùng bị rút thành khóa 09. Bảng ánh xạ được sửa thủ công nhưng ghép nhầm hai khoản:

- AR-01, giá trị 80 triệu VND, khách A-09, quá hạn, được nạp sang BP-B.
- AR-02, giá trị 50 triệu VND, khách B-09, chưa đến hạn, được nạp sang BP-A.

R1 vẫn có đủ hai khoản phải thu. Tổng AR đích vẫn là 130 triệu VND và Trial Balance vẫn cân. Tuy nhiên, hai khoản mở thuộc sai đối tượng. Quy ước tính chênh lệch là **đích trừ nguồn**.

### 4.2. Đồng hồ cutover

| Thời điểm | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc. |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa mapping và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút. |
| 00:00 ngày 01/10 | Hạn cuối để đưa hệ thống đã xác minh trở lại phục vụ. |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Trưởng vận hành thông báo không còn đủ cửa sổ dự phòng nếu tiếp tục chạy R2 theo ước lượng ban đầu. Chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo phải quyết định hoãn và bắt đầu khôi phục trước hoặc tại mốc cuối an toàn.

### 4.3. Câu hỏi cần giải quyết

1. Vì sao R1 không đạt dù tổng AR và Trial Balance đều cân?
2. Chênh lệch theo BP-A và BP-B là bao nhiêu? Khoản quá hạn đang bị gán sai ở đâu?
3. Có được nạp hai khoản AR đúng lên trên dữ liệu R1 không? Vì sao?
4. Cần giữ lại bằng chứng nào trước khi reset/đảo lượt R1?
5. Những điều kiện nào phải đạt trước khi chạy R2?
6. Mốc quyết định Go/No-Go muộn nhất là lúc nào?
7. Với ước lượng R2 chỉ xác minh xong lúc 23:10, quyết định phù hợp cho lượt R1 là gì?
8. Ở một lượt diễn tập độc lập tiếp theo, điều kiện nào phải được xác nhận trước khi phê duyệt?

## 5. Phân tích lỗi R1 theo đối tượng

### 5.1. Bảng chênh lệch theo business partner

| Đối tác | Số đúng theo nguồn | Số thực tế R1 | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

### 5.2. Tác động nghiệp vụ

- BP-A thiếu 30 triệu VND so với khoản phải thu thực tế của khách A-09.
- BP-B thừa 30 triệu VND so với khoản phải thu thực tế của khách B-09.
- Khoản AR-01 đã quá hạn bị gán sang BP-B.
- Khoản AR-02 chưa đến hạn bị gán sang BP-A.
- Tuổi nợ, nhắc nợ, đối chiếu công nợ và lịch sử thanh toán theo khách hàng sẽ sai.

Tổng AR bằng nhau chỉ chứng minh tổng giá trị được nạp, không chứng minh tính đúng đắn của khóa đối tượng. Đây là lỗi toàn vẹn dữ liệu trọng yếu, không thể chấp nhận bằng một journal cân tổng.

### 5.3. Kiểm tra Trial Balance không đủ

R1 có thể vẫn cho kết quả Nợ 350 triệu và Có 350 triệu vì việc hoán đổi chỉ thay đổi đối tượng chi tiết trong cùng tài khoản kiểm soát. Do đó phải có hai tầng kiểm tra:

1. Đối chiếu tổng hợp: số dư subledger với tài khoản kiểm soát và Trial Balance.
2. Đối chiếu chi tiết: source key, business partner, chứng từ, hạn thanh toán, số tiền và trạng thái.

Chỉ đạt cả hai tầng mới có cơ sở ký xác nhận khoản mở.

## 6. Phân loại mức độ và tiêu chí chấp nhận

Lỗi R1 phải được phân loại là lỗi nghiêm trọng về tính toàn vẹn dữ liệu và kiểm soát công nợ vì:

- Hai khóa nguồn bị hợp nhất trong bước chuẩn hóa.
- Mapping làm đảo quan hệ giữa khoản mở và khách hàng.
- Khoản quá hạn được gán sang khách hàng khác.
- Tổng số tiền cân nên lỗi có thể lọt qua kiểm tra tổng hợp.
- Không được phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài diễn tập.

Không chấp nhận workaround production cho R1. Việc chỉnh tay số dư tổng hoặc ghi journal bù không sửa được quan hệ giữa khoản phải thu, khách hàng và tuổi nợ.

## 7. Quy trình xử lý R1 trước khi chạy lại

1. Giữ nguyên run ID, log, file đầu vào, kết quả nạp và báo cáo đối chiếu R1.
2. Đánh dấu hai dòng AR-01/AR-02 bị ánh xạ sai; ghi rõ khóa nguồn và khóa đích thực tế.
3. Dừng mọi thao tác nạp tiếp theo trong phạm vi liên quan.
4. Xác định chính xác dữ liệu nào đã commit ở đích.
5. Sửa quy tắc chuẩn hóa để A-09 và B-09 vẫn phân biệt được.
6. Sửa mapping AR-01 → BP-A và AR-02 → BP-B.
7. Dùng thủ tục reset hoặc reversal được hỗ trợ trong môi trường thử.
8. Xác nhận dữ liệu R1 đã được đưa về baseline mong muốn.
9. Kiểm tra không còn job hoặc lần nạp cũ chạy nền.
10. Tạo snapshot/run ID mới cho R2 và liên kết nó với R1.

Không nạp chồng hai khoản AR đúng lên trên hai khoản sai. Không xóa log R1. Không sửa trực tiếp database để làm biến mất chứng từ. Hai phương án di chuyển phải dùng công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi.

## 8. Điều kiện chạy R2 và nhánh kiểm thử âm

### 8.1. Điều kiện chạy R2

- Baseline sau reset/đảo đã được xác nhận.
- Quy tắc chuẩn hóa giữ riêng A-09 và B-09.
- Mapping đúng với từng source key.
- Mỗi khóa nguồn tạo đúng một dòng ở đích.
- Master data và các đối tượng phụ thuộc đã được nạp theo đúng thứ tự.
- Tổng số dư và chi tiết theo đối tượng có báo cáo đối chiếu.
- Không có khoản mở trùng hoặc số dư tài khoản kiểm soát bị nhập hai lần.
- Run ID, snapshot và công cụ được ghi nhận riêng.

### 8.2. Kết quả mong đợi ở R2

| Khóa nguồn | Khóa đích | Giá trị (triệu VND) | Kiểm tra |
|---|---|---:|---|
| AR-01 | BP-A | 80 | Khách A-09, quá hạn |
| AR-02 | BP-B | 50 | Khách B-09, chưa đến hạn |
| AP-01 | BP-C | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | 60 | 100 chiếc × 600.000 VND |
| FA-01 | TS-01 | 90 net | Gross 120, accumulated depreciation 30 |
| BK-01 | NH-01 | 40 | Khớp sao kê |

### 8.3. Nhánh kiểm thử âm riêng

Trong một lượt thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng có bị từ chối đúng quy tắc hay không.
- Lỗi có chỉ rõ trường bắt buộc bị thiếu hay không.
- Dòng lỗi có được giữ lại để điều tra không.
- Thứ tự nạp có ngăn khoản mở tham chiếu tới đối tượng chưa hợp lệ không.
- Chạy lại sau khi sửa có tạo đúng một dòng hay không.

Đây là nhánh kiểm thử âm, không trộn vào kết quả R2 thành công và không dùng nó để kết luận dữ liệu sản xuất đã sẵn sàng.

## 9. Đối chiếu khoản thu thử sau R2

Trong một bản sao sau R2, thực hiện giao dịch thử thu 20 triệu VND cho AR-01:

| Khoản mục | Trước thu | Thu/chi | Sau thu |
|---|---:|---:|---:|
| BP-A / AR-01 | 80 | -20 | 60 |
| BP-B / AR-02 | 50 | 0 | 50 |
| NH-01 / BK-01 | 40 | +20 | 60 |

Giao dịch này dùng để kiểm tra liên kết khoản thu, phân bổ công nợ và ghi nhận tiền. Nó là giao dịch thử trong bản sao sau R2, không thuộc snapshot nguồn lúc 20:00 ngày 30/09/2026 và không được cộng vào biên bản số dư mở đầu của snapshot đó.

Sau giao dịch thử, phải xác nhận khoản thu được phân bổ đúng AR-01/BP-A, BP-B không thay đổi và số dư NH-01 tăng đúng 20 triệu. Không nhập giao dịch thử này như một khoản mở ban đầu.

## 10. Tính decision deadline và quyết định cho lượt R1

Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10/2026. Thời gian cần để quay lui:

- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Dự phòng: 15 phút.

Tổng cửa sổ cần giữ là 75 phút. Do đó:

\[
T_{\text{decision}}=00{:}00-45-15-15=22{:}45
\]

Ước lượng tại 22:10 cho biết sửa mapping và chạy R2 cần 40 phút, kiểm chứng thêm 20 phút. Kết quả R2 chỉ được xác nhận lúc 23:10, muộn hơn decision deadline 25 phút.

Vì R1 có lỗi nghiêm trọng, chủ nghiệp vụ không ký số liệu và R2 không thể được xác minh trước mốc an toàn, quyết định phù hợp cho lượt R1 là:

<badge color="danger">NO-GO / POSTPONE</badge>

- Không đưa R1 vào vận hành.
- Bảo toàn toàn bộ log và bằng chứng.
- Bắt đầu khôi phục trước hoặc tại 22:45.
- Dành đủ 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.
- Ghi biên bản quyết định của Ban chỉ đạo.

Không chờ tới 23:10 để xem R2 có chạy xong hay không. Nếu chờ, dự án sẽ tiêu hết cửa sổ dự phòng và có thể không đưa được hệ thống đã xác minh trở lại đúng hạn.

## 11. Lượt diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, mapping đã được sửa đúng, R2 hoàn tất và giao dịch thử hoàn tất trước 22:35. Đây là lượt diễn tập mới, không cộng thời gian, số liệu hoặc kết quả của nó vào lượt R1 đã bị No-Go.

Chỉ phê duyệt khi đồng thời có xác nhận:

1. Số dư và khoản mở khớp theo đối tượng, tài khoản và giá trị.
2. Phân quyền và organizational scope đúng.
3. Kết nối và các giao diện trọng yếu hoạt động.
4. Khả năng phục hồi đã được xác nhận trong cửa sổ yêu cầu.
5. Nhân sự trực và người có thẩm quyền đã sẵn sàng.
6. Không còn giao dịch trọng yếu ở trạng thái Unknown.
7. Tài chính, kho và vận hành ký đúng phạm vi.

R2 đúng khóa là điều kiện cần, nhưng chưa đủ để Go nếu quyền, kết nối, phục hồi hoặc nhân sự chưa đạt.

## 12. Xử lý đơn ngoại tuyến OFF-09

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55. Vì nó phát sinh sau snapshot 20:00, cần được quản lý như giao dịch sau thời điểm chốt:

- Ghi nhận mã đơn, thời điểm phát sinh, người giữ chứng từ và nội dung nghiệp vụ.
- Xác định hệ thống nào được chọn để mở giao dịch.
- Chỉ nhập OFF-09 sau khi hệ thống được chọn đã mở và sẵn sàng nhận giao dịch.
- Nhập đúng một lần, lưu document ID và người thực hiện.
- Kiểm tra không có bản ghi trùng từ hệ thống nguồn hoặc interface.
- Đối chiếu số lượng/giá trị và trạng thái sau khi nhập.

Không cộng OFF-09 vào snapshot số dư 20:00. Nếu hệ thống cũ và hệ thống mới cùng có thể nhận đơn, phải chỉ định rõ một nơi là nguồn ghi nhận duy nhất trong thời gian chuyển đổi và đối chiếu trước khi đóng cutover.

## 13. Điều kiện Go, Conditional Go và No-Go

| Quyết định | Điều kiện | Hành động |
|---|---|---|
| Go | Số dư đúng theo khóa và đối tượng; không trùng; quyền, kết nối, phục hồi và nhân sự đạt; owner ký xác nhận. | Mở hệ thống theo kế hoạch, nhập giao dịch sau snapshot theo kiểm soát. |
| Conditional Go | Không còn hard blocker; rủi ro còn lại giới hạn được, có workaround đã thử, owner, deadline, phạm vi và phê duyệt. | Chỉ mở phạm vi được duyệt, giám sát tăng cường và giữ điều kiện dừng. |
| No-Go/Postpone | Sai khóa/số dư trọng yếu, trạng thái commit không rõ, thiếu sign-off, không đủ thời gian rollback hoặc thiếu điều kiện vận hành. | Hoãn cutover, bảo toàn bằng chứng và khôi phục theo runbook. |

Conditional Go không được dùng để bỏ qua sai lệch khoản mở, sai phân quyền, mất dữ liệu hoặc thiếu khả năng khôi phục. Chỉ xem xét giới hạn phạm vi khi phần còn lại có thể tách biệt thực sự và không làm hỏng quy trình liên đơn vị.

## 14. Vai trò và ký xác nhận

| Vai trò | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ, khoản mở và sổ cái. |
| Trưởng kho | Số lượng, giá trị và vị trí tồn kho. |
| Trưởng vận hành | Timeline, thời gian khôi phục, khả năng phục hồi và sẵn sàng vận hành. |
| Data/Migration Lead | Mapping, uniqueness, số dòng và reconciliation theo khóa. |
| Integration/Technical Lead | Trạng thái giao diện, job, kết nối và log. |
| Ban chỉ đạo | Quyết định Go/No-Go, hoãn và chấp nhận rủi ro trong thẩm quyền. |

Người thực hiện nạp dữ liệu không nên là người duy nhất ký xác nhận kết quả. Mỗi chữ ký phải dựa trên báo cáo thuộc phạm vi người ký và có timestamp.

## 15. Hồ sơ cutover và bằng chứng phải lưu

Lưu ít nhất:

- Snapshot nguồn 20:00 ngày 30/09/2026, bộ lọc và timestamp.
- Run ID, công cụ và nhật ký riêng của từng phương án di chuyển.
- Mapping trước/sau và danh sách source key/destination key.
- Log R1, hai dòng sai và báo cáo chênh lệch BP-A/BP-B.
- Bằng chứng reset/reversal và xác nhận baseline trước R2.
- Run ID, snapshot và kết quả R2.
- Kết quả nhánh kiểm thử âm BP-B.
- Bằng chứng giao dịch thu 20 trong bản sao sau R2.
- Quyết định No-Go của R1 và bằng chứng khôi phục.
- Kết quả diễn tập độc lập tiếp theo và các sign-off.
- Hồ sơ OFF-09 và bằng chứng nhập đúng một lần sau khi mở.

Phân biệt ba loại hồ sơ: nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định dự án. Log kỹ thuật không thay thế chữ ký xác nhận số dư; biên bản họp không thay thế bằng chứng hệ thống đã chạy đúng.

## 16. Sai lầm thường gặp trong cutover

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ so tổng AR hoặc Trial Balance. | Lỗi hoán đổi khách hàng không được phát hiện. | Đối chiếu theo business key, đối tác, chứng từ và hạn thanh toán. |
| Nạp chồng hai khoản đúng lên R1. | Có thể tạo duplicate và làm mất dấu vết. | Giữ log, reset/đảo hợp lệ rồi mới chạy R2. |
| Xóa log lượt lỗi. | Không thể giải thích hoặc audit. | Bảo toàn run ID, input và error evidence. |
| Chạy Migration Cockpit lại vào hệ thống đã chuyển đổi. | Có thể nạp trùng hoặc làm sai dữ liệu đã có. | Dùng quy trình reset/restore và công cụ được chọn cho đúng phương án. |
| Cộng FA net vào GL ngoài nguyên giá và hao mòn. | Đếm trùng tài sản. | Đối chiếu gross cost và accumulated depreciation riêng. |
| Nhập thêm số dư tổng sau khi khoản mở đã tạo control balance. | Ghi nhận trùng AR/AP. | Xác định cách nạp và control account trước cutover. |
| Chờ R2 vượt decision deadline. | Mất cửa sổ rollback và dự phòng. | Tính ngược mốc quyết định và No-Go đúng hạn. |
| Gộp các lượt diễn tập độc lập. | Số liệu và kết luận không còn nhất quán. | Ghi run ID và báo cáo từng lượt riêng. |
| Đưa OFF-09 vào snapshot 20:00. | Sai cut-off và sai số dư mở. | Theo dõi giao dịch sau snapshot riêng, nhập đúng một lần. |
| Chỉ kiểm tra số dư mà bỏ qua quyền/kết nối/nhân sự. | Hệ thống có thể cân nhưng chưa sẵn sàng vận hành. | Dùng đầy đủ go-live gates. |

## 17. Mẫu biên bản quyết định Go/No-Go

| Trường | Nội dung cần ghi |
|---|---|
| Cutover/Wave ID | Mã đợt chuyển đổi. |
| Entity/site/scope | Pháp nhân, địa điểm, module và phạm vi. |
| Source snapshot | Thời điểm chốt, timezone và mã snapshot. |
| Migration run | Phương án, công cụ, run ID và log. |
| Data reconciliation | Tổng số dư và đối chiếu theo khóa/đối tượng. |
| Defect/exception | Mã lỗi, tác động, severity và trạng thái. |
| Hard gates | Kết quả từng điều kiện bắt buộc. |
| Rollback window | Thời gian khôi phục, xác minh và dự phòng. |
| Decision deadline | Mốc cuối để quyết định. |
| Decision | Go, Conditional Go hoặc No-Go/Postpone. |
| Conditions/limitations | Phạm vi, workaround, deadline và điều kiện dừng nếu có. |
| Sign-off | Finance, Warehouse, Operations, Data/IT và Ban chỉ đạo. |
| Next action | Mở hệ thống, tiếp tục rehearsal, hoãn hoặc rollback. |

Mẫu này cần được hoàn tất trước khi vượt qua decision deadline. Nếu chưa đủ bằng chứng hoặc chưa có chữ ký bắt buộc, trạng thái quyết định phải thể hiện rõ là chưa được phê duyệt.

## 18. Checklist diễn tập cutover

### Trước khi nạp

- [ ] Phạm vi pháp nhân, kỳ, tiền tệ và timezone đã xác nhận.
- [ ] Snapshot nguồn 20:00 có timestamp và báo cáo đối chiếu.
- [ ] Master data, source key và destination key đã được kiểm tra.
- [ ] Công cụ, phương án di chuyển và run ID được xác định riêng.
- [ ] Có recovery point, người trực và decision deadline.

### Trong khi nạp và đối chiếu

- [ ] Mỗi source key chỉ tạo đúng một dòng đích.
- [ ] Đối chiếu theo business partner, chứng từ, hạn và giá trị.
- [ ] AR/AP, inventory, FA, bank và GL được kiểm tra theo đúng cấp độ.
- [ ] Không nhập trùng control account hoặc FA net.
- [ ] Log lỗi và dữ liệu lượt chạy được bảo toàn.

### Khi phát hiện lỗi

- [ ] Dừng nạp tiếp trong phạm vi ảnh hưởng.
- [ ] Xác định dữ liệu đã commit và trạng thái Unknown.
- [ ] Không nạp chồng lên lượt lỗi.
- [ ] Sửa mapping, reset/đảo và xác nhận baseline.
- [ ] Chạy lại với run ID/snapshot mới và kiểm tra uniqueness.
- [ ] Nhánh negative test được tách khỏi kết quả thành công.

### Trước quyết định Go/No-Go

- [ ] Tính decision deadline từ restore, verify và buffer.
- [ ] Số dư và khoản mở khớp theo đối tượng.
- [ ] Phân quyền, kết nối, khả năng phục hồi và nhân sự trực đạt.
- [ ] OFF-09 và giao dịch sau snapshot có kiểm soát riêng.
- [ ] Finance, Warehouse, Operations và Ban chỉ đạo ký đúng phạm vi.
- [ ] Nếu không đạt trước decision deadline, No-Go và bắt đầu rollback đúng hạn.

**Kết quả cần đạt:** cutover chỉ được phê duyệt khi dữ liệu đúng cả ở cấp tổng hợp lẫn cấp đối tượng, không có nạp trùng, các điều kiện vận hành và khôi phục đã được xác nhận, và người có thẩm quyền đã ký. Với R1 của CD-09, lỗi hoán đổi AR-01/AR-02 làm sai đối tượng dù tổng AR và Trial Balance cân; R2 dự kiến xác minh lúc 23:10 vượt decision deadline 22:45, nên phải No-Go/Postpone và rollback đúng cửa sổ. Lượt diễn tập độc lập tiếp theo chỉ được phê duyệt khi R2 đúng khóa hoàn tất trước 22:35 và số dư, phân quyền, kết nối, phục hồi cùng nhân sự trực đều đạt.
