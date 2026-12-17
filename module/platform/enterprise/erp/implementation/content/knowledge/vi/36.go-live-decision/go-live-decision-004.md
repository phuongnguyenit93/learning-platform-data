# Xác nhận hiệu năng, tích hợp, sao lưu và khả năng phục hồi

## 1. Mục tiêu xác nhận trước go-live

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trước khi đưa ERP vào vận hành, dự án phải chứng minh hệ thống có thể xử lý khối lượng công việc dự kiến, trao đổi dữ liệu đúng với các hệ thống liên quan, bảo vệ dữ liệu và phục hồi được khi chuyển đổi hoặc vận hành gặp sự cố.

**Xác nhận sẵn sàng go-live (go-live readiness confirmation)** là hoạt động kiểm tra bằng chứng và quyết định xem hệ thống, dữ liệu, tích hợp, hạ tầng, con người và quy trình hỗ trợ đã đáp ứng điều kiện đưa vào sử dụng hay chưa. Bài này tập trung vào bốn nhóm kỹ thuật trọng yếu:

- **Hiệu năng (performance/capacity):** hệ thống đáp ứng workload, concurrency, batch window và thời hạn nghiệp vụ.
- **Tích hợp (integration):** giao dịch đi qua API, message, file hoặc batch được truyền, xử lý, phản hồi và đối soát chính xác.
- **Sao lưu (backup):** có bản sao dữ liệu/cấu hình hợp lệ, bảo vệ được và có thể truy xuất khi cần.
- **Khả năng phục hồi (recovery/rollback):** có thể khôi phục dữ liệu và dịch vụ về trạng thái được xác định trong thời gian cho phép, đồng thời kiểm chứng được tính đúng sau khôi phục.

Các nhóm này có quan hệ phụ thuộc. Một hệ thống có throughput tốt nhưng interface mất message thì chưa sẵn sàng. Backup chạy thành công nhưng chưa từng restore thì chưa chứng minh được khả năng phục hồi. Một lần migration hoàn tất nhưng số dư sai khóa đối tượng hoặc không có thời gian quay lui thì không đủ điều kiện go-live.

**Nguyên tắc:** Quyết định go-live dựa trên bằng chứng kỹ thuật và nghiệp vụ đã được xác nhận, rủi ro còn lại, thời gian dự phòng và chữ ký của đúng người có thẩm quyền. Trạng thái job “Completed”, tổng số dư cân hoặc việc không còn lỗi nghiêm trọng trên dashboard không thể thay thế xác nhận dữ liệu, quyền, tích hợp, phục hồi và khả năng vận hành.

## 2. Phạm vi và các cổng sẵn sàng

### 2.1. Các cổng cần xác nhận

| Cổng | Nội dung | Bằng chứng điển hình |
|---|---|---|
| Performance/capacity | Workload, concurrency, batch window và thời gian phản hồi đáp ứng yêu cầu. | Kết quả load/volume test, metrics, capacity report. |
| Integration | Source/target, message, trạng thái, retry và reconciliation đúng. | Interface test, control totals, message log, exception report. |
| Data migration/conversion | Master data, số dư, open items và khóa đích chính xác, không mất/trùng. | Mapping sign-off, load log, đối chiếu theo đối tượng và GL. |
| Backup/restore | Bản sao lưu có thể đọc, khôi phục và xác minh. | Backup job, integrity check, restore rehearsal, recovery log. |
| Security/access | Người dùng, role, quyền và phân tách nhiệm vụ đúng. | Access matrix, negative test, approval và recertification. |
| Operations | Job, interface, monitoring, nhân sự trực và runbook sẵn sàng. | Support roster, alert test, runbook, escalation matrix. |
| Business acceptance | Chủ nghiệp vụ xác nhận dữ liệu và quy trình đủ điều kiện. | UAT sign-off, reconciliation sign-off, exception approval. |
| Go/No-Go | Ban chỉ đạo quyết định theo tiêu chí và rủi ro còn lại. | Decision record có thời điểm, người ký và căn cứ. |

Không nên gộp tất cả thành một trạng thái “ready” mà không có tiêu chí. Mỗi cổng cần owner, điều kiện đạt, bằng chứng, ngoại lệ và người có thẩm quyền chấp nhận.

### 2.2. Phân biệt technical completion và business acceptance

- Technical completion xác nhận job/interface/hệ thống đã thực hiện các bước kỹ thuật.
- Data reconciliation xác nhận dữ liệu nguồn và đích khớp theo khóa, số lượng, giá trị và trạng thái.
- Business acceptance xác nhận dữ liệu và quy trình đủ đúng để doanh nghiệp sử dụng.
- Go-live approval là quyết định quản trị tổng thể dựa trên các bằng chứng và rủi ro còn lại.

Ví dụ, một batch có thể nạp đủ hai khoản phải thu và giữ tổng AR đúng 130 triệu đồng, nhưng nếu hai khoản bị ghép sang nhầm khách hàng thì dữ liệu chưa được chấp nhận. Tương tự, một interface có HTTP 200 hoặc technical ACK nhưng message chưa được xử lý nghiệp vụ thì chưa thể coi giao dịch đã hoàn tất.

## 3. Thiết lập tiêu chí hiệu năng và năng lực

### 3.1. Thu thập workload

Trước khi xác nhận hiệu năng, cần có mô hình tải được process owner và solution team thống nhất:

- Số lượng chứng từ, dòng giao dịch, master data và message theo ngày/kỳ.
- Kích thước payload/file và độ phức tạp của từng giao dịch.
- Số người dùng đồng thời theo giờ cao điểm.
- Số batch, interface và job cuối ngày chạy song song.
- Khối lượng dồn sau downtime hoặc khi chạy catch-up.
- Tăng trưởng dự kiến theo tháng/năm và số năm dữ liệu lưu trữ.
- Cửa sổ xử lý, cut-off, lịch đóng ngày/đóng kỳ và thời hạn nghiệp vụ.

Không lấy tải trung bình làm đại diện cho peak. Ngày trả lương, đóng tháng, kiểm kê, chạy MRP hoặc dồn message sau khi kết nối phục hồi có thể tạo tải khác hẳn ngày thường.

### 3.2. Chỉ số cần đo

| Nhóm | Chỉ số |
|---|---|
| Online transaction | Response time, p95/p99 latency, error rate, concurrent users. |
| Batch | Volume, throughput, run duration, stage duration, restart time. |
| Database | CPU, memory, I/O, lock wait, deadlock, connection pool, transaction log. |
| Interface | Message rate, queue depth, oldest message age, consumer lag, retry, timeout. |
| Infrastructure | CPU/RAM, disk capacity, storage latency, network bandwidth và health. |
| Business processing | Số chứng từ hoàn tất, bị giữ, bị từ chối và còn pending. |

Ngưỡng chấp nhận phải lấy từ SLA/NFR đã phê duyệt. Nếu dự án chưa có ngưỡng cho một chỉ số, phải ghi rõ khoảng trống và để owner quyết định trước khi dùng kết quả làm căn cứ Go/No-Go.

### 3.3. Kiểm thử theo nhiều mức tải

Nên có:

- Baseline ở tải chuẩn.
- Load test tại tải dự kiến.
- Peak/volume test theo ngày hoặc kỳ cao điểm.
- Concurrency test khi người dùng thao tác cùng lúc với batch.
- Stress/spike test có kiểm soát để xác định giới hạn.
- Soak test để phát hiện suy giảm khi chạy lâu.
- Catch-up test sau khi interface hoặc hệ thống downstream ngừng.

Kết quả cần cho thấy hệ thống giữ được năng lực trong toàn cửa sổ nghiệp vụ, không chỉ trong một đoạn test ngắn. Nếu môi trường test khác production về CPU, database, storage, middleware hoặc dữ liệu, phải ghi giới hạn và không ngoại suy tuyến tính một cách máy móc.

### 3.4. Xác nhận thời gian hoàn tất

Với batch có volume \(V\) cần xử lý trong cửa sổ \(T\):

\[
\text{Throughput tối thiểu}=\frac{V}{T}
\]

Ngoài thời gian xử lý chính, phải tính extract, validation, mapping, posting, downstream jobs, reconciliation và thời gian dự phòng để xử lý ngoại lệ. Một batch đạt tốc độ nhưng kết thúc sau cut-off vẫn không đáp ứng yêu cầu.

### 3.5. Tiêu chí hiệu năng go-live

Trước khi ký:

- Workload mục tiêu và peak đã được kiểm thử.
- Online transaction không bị ảnh hưởng vượt ngưỡng.
- Batch/interface hoàn tất trong cửa sổ.
- Không còn queue backlog vượt SLA.
- Không có bottleneck chưa được đánh giá hoặc không có owner.
- Tài nguyên có headroom theo forecast đã phê duyệt.
- Job có thể được giám sát, cảnh báo và khởi động lại theo runbook.

## 4. Xác nhận tích hợp đầu-cuối

### 4.1. Danh mục interface

Lập inventory các luồng tích hợp trong phạm vi go-live:

- ERP với ngân hàng và cổng thanh toán.
- ERP với WMS/MES và hệ thống vận hành nhà máy.
- ERP với CRM, thương mại điện tử hoặc hệ thống bán hàng.
- ERP với hóa đơn điện tử và hệ thống thuế.
- ERP với HRIS/payroll.
- ERP với hệ thống báo cáo, data warehouse và công cụ BI.
- ERP với hệ thống master data, IAM hoặc nền tảng quản lý tài liệu.

Với mỗi interface, ghi owner nguồn/đích, pattern, business key, schema version, lịch chạy, volume, SLA, retry, bảo mật, giám sát và cách reconciliation.

### 4.2. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| Created/Queued | Dữ liệu được tạo hoặc đưa vào hàng đợi. |
| Sent | Producer đã gửi request/message/file. |
| Technical ACK/Received | Kênh hoặc consumer xác nhận đã nhận. |
| Validated | Cấu trúc và điều kiện kiểm tra đã đạt. |
| Accepted | Hệ thống nghiệp vụ nhận xử lý. |
| Processed/Posted | Giao dịch đã được xử lý hoặc ghi nhận. |
| Rejected/Dead-letter | Không thể xử lý theo contract; cần owner và lý do. |
| Reconciled | Kết quả nguồn/đích đã được đối chiếu. |

Technical ACK không đồng nghĩa Accepted hoặc Posted. Nếu sender chỉ nhận ACK nhưng consumer chưa xử lý, dashboard phải thể hiện trạng thái đang chờ, không báo thành công nghiệp vụ.

### 4.3. Kiểm thử dữ liệu tích hợp

Với mỗi interface, kiểm tra:

- Đúng khóa nguồn và khóa đích.
- Mapping đúng pháp nhân, đối tác, vật tư, UOM, tiền tệ và tài khoản.
- Đúng số lượng, giá trị, ngày chứng từ và ngày hạch toán.
- Đúng trạng thái phê duyệt và điều kiện xử lý.
- Không mất, trùng hoặc đảo thứ tự ngoài quy tắc.
- Lỗi có reason code, owner và cách xử lý.
- Log có message ID, correlation ID, source reference và target reference.

Đối chiếu cả cấp tổng và cấp bản ghi. Hai dòng bị hoán đổi có thể làm tổng vẫn cân; chỉ đối chiếu số tổng sẽ bỏ sót sai lệch theo đối tượng.

### 4.4. Retry, timeout và idempotency

Phải kiểm thử tình huống producer gửi message, hệ thống đích đã commit dữ liệu nhưng ACK bị mất. Khi retry, consumer phải nhận diện business key/event ID và không tạo hiệu ứng nghiệp vụ lần hai.

Các kiểm soát cần xác nhận:

- Idempotency key hoặc cơ chế deduplication.
- Retry có giới hạn, backoff và phân biệt lỗi tạm thời/lỗi nghiệp vụ.
- Dead-letter queue và người xử lý.
- Tra cứu trạng thái giao dịch trước khi gửi lại.
- Reconciliation sau khi replay.
- Không chạy đồng thời hai batch có cùng phạm vi nếu thiết kế không hỗ trợ.

Không tự gửi lại lệnh thanh toán, goods movement hoặc posting chỉ vì chưa nhận ACK. Trước tiên phải xác định giao dịch đã được ghi nhận ở hệ thống đích hay chưa.

### 4.5. Kiểm thử dừng và mở lại interface

Trước go-live, diễn tập:

- Dừng interface theo cutover plan.
- Xác nhận không còn message đang xử lý hoặc xác định rõ backlog.
- Chụp số lượng/giá trị message ở source, queue và target.
- Ghi nhận watermark/offset cuối.
- Mở lại interface theo thứ tự đã duyệt.
- Replay phần được phép và đối soát không mất/trùng.

Phải có quy tắc xử lý giao dịch phát sinh ngoài hệ thống hoặc trong thời gian freeze. Không đưa các giao dịch này vào snapshot chốt trước cutover nếu chúng chưa thuộc thời điểm chốt; theo dõi riêng và nhập đúng một lần sau khi hệ thống được chọn mở lại.

## 5. Xác nhận migration và tính đúng của số dư

### 5.1. Phân biệt đối tượng và số dư tổng hợp

Migration/conversion có thể tải master data, tài sản, tồn kho, số dư và open items. Cần xác định cách mỗi đối tượng được ghi nhận để tránh nạp hai lần:

- Nếu tải open items và hệ thống tự tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng.
- Nếu tài sản cố định được tải theo nguyên giá và hao mòn lũy kế, không cộng thêm giá trị còn lại lần nữa vào GL.
- Nếu số lượng tồn kho được tải theo vật tư/plant/kho/UOM, phải đối chiếu giá trị và tài khoản tồn kho theo cách thiết kế.
- Nếu tiền gửi được tải theo tài khoản ngân hàng, phải đối chiếu với số dư đã xác nhận sao kê.

### 5.2. Kiểm tra khóa và mapping

Mỗi nguồn phải ánh xạ tới một khóa đích đúng và duy nhất theo quy tắc nghiệp vụ. Không rút ngắn mã hoặc chuẩn hóa làm mất tính phân biệt. Ví dụ A-09 và B-09 không được cùng trở thành 09 nếu hai đối tượng là hai khách hàng khác nhau.

Kiểm tra:

- Source key và target key.
- Tính duy nhất và quan hệ một-một/nhiều-một theo thiết kế.
- Company code, partner, plant, storage location và account.
- Document reference, due date và trạng thái open/cleared.
- Số lượng, UOM, currency và amount.
- Trường bắt buộc và điều kiện từ chối.

### 5.3. Đối chiếu theo nhiều chiều

Đối chiếu tối thiểu:

1. Tổng số record và tổng giá trị.
2. Theo loại đối tượng và pháp nhân.
3. Theo từng khóa nguồn/khóa đích.
4. Theo đối tác, chứng từ và hạn thanh toán.
5. Theo tài khoản đối chiếu/subledger và GL.
6. Theo trạng thái, ngày hiệu lực và kỳ.

Quy ước chênh lệch phải thống nhất. Ví dụ:

\[
\text{Variance}=\text{Target}-\text{Source}
\]

Nếu tổng bằng 0 nhưng variance từng đối tượng khác 0, dữ liệu vẫn sai. Không chấp nhận lệch khóa, số lượng hoặc tiền trên khoản mở chỉ vì tổng sổ cái cân.

### 5.4. Lưu vết từng lượt chạy

Mỗi lần chạy migration/conversion phải có:

- Run ID và phương án/công cụ.
- Input snapshot và thời điểm chốt.
- Mapping/config version.
- Người thực hiện và người kiểm tra.
- Log accepted/rejected/skipped.
- Báo cáo chênh lệch trước/sau.
- Quyết định reset, reverse hoặc rerun.
- Bằng chứng đối soát và sign-off.

Nếu có hai phương án chuyển đổi, mỗi phương án phải dùng công cụ và nhật ký riêng. Không nạp lại dữ liệu bằng Migration Cockpit vào hệ thống đã được chuyển đổi nếu cách làm đó không thuộc thiết kế được phê duyệt; phải dùng đúng thủ tục của phương án đang diễn tập và giữ traceability riêng.

## 6. Xác nhận backup

### 6.1. Xác định phạm vi backup

Backup phải bao gồm các thành phần cần thiết để khôi phục dịch vụ, không chỉ database:

- Database và transaction log theo kiến trúc.
- File đính kèm, document repository và file interface cần giữ.
- Cấu hình ERP, workflow, role và integration settings.
- Mapping, master data và dữ liệu vận hành liên quan.
- Scheduler/job definitions và thông tin phụ thuộc.
- Certificate/secret theo quy trình quản lý an toàn.
- Tài liệu runbook và thông tin cần để khởi động dịch vụ.

Không lưu secret dưới dạng văn bản rõ trong gói backup hoặc bằng chứng test. Phải xác định nơi lưu, mã hóa, quyền truy cập, retention và người có quyền restore.

### 6.2. Kiểm tra chất lượng backup

Xác nhận:

- Backup job hoàn tất và có run ID.
- Thời điểm snapshot đúng với cutover plan.
- Có thể đọc/kiểm tra integrity theo công cụ.
- Kích thước và thành phần phù hợp kỳ vọng.
- Bản backup được mã hóa và quyền truy cập được giới hạn.
- Có bản sao ở vị trí/phạm vi phục hồi đã được phê duyệt.
- Log và cảnh báo backup được lưu.
- Có đủ transaction log/chain để đạt điểm phục hồi mong muốn.

Trạng thái “backup success” chỉ chứng minh job đã báo thành công. Chỉ restore rehearsal mới chứng minh bản backup có thể sử dụng để khôi phục.

### 6.3. Điểm phục hồi và snapshot nguồn

Trước khi khóa giao dịch, xác định:

- Business date và thời điểm chốt.
- Timezone dùng để diễn giải timestamp.
- Giao dịch nào đã được ghi nhận vào snapshot.
- Interface/job nào phải dừng hoặc hoàn tất.
- Snapshot nào là nguồn chuẩn để đối chiếu.
- Cách ghi nhận giao dịch ngoại tuyến phát sinh sau snapshot.

Giữ nguyên ảnh chụp số dư nguồn và bằng chứng đối chiếu. Không cập nhật snapshot gốc bằng giao dịch phát sinh sau cut-off; các giao dịch sau đó được theo dõi trong danh sách riêng.

## 7. Kiểm thử restore, recovery và rollback

### 7.1. Restore rehearsal

Restore rehearsal là diễn tập khôi phục bản backup vào môi trường được phép, xác minh dịch vụ và dữ liệu sau khi khôi phục. Nên thực hiện trên môi trường thử có thể đặt lại, với dữ liệu được bảo vệ phù hợp.

Các bước:

1. Chọn backup/snapshot và ghi rõ thời điểm.
2. Kiểm tra quyền, dung lượng và điều kiện môi trường đích.
3. Restore database, log và thành phần phụ thuộc theo runbook.
4. Khởi động dịch vụ theo thứ tự.
5. Kiểm tra kết nối, job, interface và quyền.
6. Đối chiếu số dư, open items và dữ liệu trọng yếu.
7. Ghi thời gian restore, thời gian verify và lỗi phát sinh.
8. Reset môi trường thử nếu cần và lưu bằng chứng.

### 7.2. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ/quy trình.
- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất, thể hiện theo thời gian hoặc điểm dữ liệu.

RTO/RPO phải do business owner và IT/operations phê duyệt theo mức độ trọng yếu. Đo thời gian từ lúc bắt đầu khôi phục đến khi nghiệp vụ có thể tiếp tục an toàn; không dừng đồng hồ ở lúc database báo online nếu người dùng chưa thể thực hiện giao dịch.

### 7.3. Rollback khác với sửa lỗi dữ liệu

Rollback là đưa hệ thống hoặc quy trình về trạng thái trước chuyển đổi theo kế hoạch đã duyệt. Correction/reversal là xử lý một giao dịch hoặc dữ liệu sai trong hệ thống hiện hành. Hai việc có thể liên quan nhưng không thay thế nhau.

Rollback plan cần quy định:

- Điều kiện kích hoạt và người có quyền quyết định.
- Điểm dừng migration/interface và cách ngăn giao dịch mới.
- Bản backup/snapshot cần phục hồi.
- Thời gian restore, verify và buffer.
- Cách xử lý giao dịch phát sinh sau snapshot.
- Cách mở lại hệ thống nguồn và interface.
- Cách đối chiếu sau khôi phục.
- Kênh truyền thông và người trực.

Không coi rollback hoàn tất khi chỉ khởi động lại hệ thống cũ. Cần xác nhận người dùng, quyền, dữ liệu, interface, job và quy trình nghiệp vụ đã hoạt động.

### 7.4. Kiểm thử điểm thất bại

Diễn tập các tình huống:

- Backup không hoàn tất hoặc file backup lỗi.
- Restore chậm hơn dự kiến.
- Database restore xong nhưng file/interface chưa sẵn sàng.
- Migration dừng giữa các nhóm đối tượng.
- Mapping sai nhưng tổng số dư vẫn cân.
- Message đã commit nhưng ACK bị mất.
- Người dùng tạo giao dịch offline trong thời gian freeze.
- Không đủ người có thẩm quyền để ký xác nhận.

Mỗi tình huống phải có trigger, người ra quyết định, hành động, thời hạn và bằng chứng phục hồi.

## 8. Xây dựng runbook cutover và đồng hồ quyết định

### 8.1. Runbook theo mốc

Runbook cần ghi:

- Mốc thời gian và timezone.
- Bước thực hiện, owner và người kiểm tra.
- Điều kiện bắt đầu và điều kiện hoàn tất.
- Dependency và thời gian dự kiến.
- Bằng chứng phải lưu.
- Điểm quyết định tiếp tục/dừng/quay lui.
- Thời hạn cuối để bắt đầu rollback.
- Phương án nếu vượt mốc.

Không để thời điểm rollback chỉ là một dòng ghi chú. Phải tính ngược từ thời điểm cần có dịch vụ trở lại, cộng thời gian restore, verify và buffer.

### 8.2. Tính ngược thời điểm quyết định

Nếu thời điểm cần hệ thống sẵn sàng là \(T_d\), tổng thời gian phục hồi là \(T_r\), xác minh là \(T_v\), dự phòng là \(T_b\), thời điểm bắt đầu rollback muộn nhất:

\[
T_{\text{decision}}=T_d-(T_r+T_v+T_b)
\]

Nếu quyết định bị trì hoãn sau mốc này, dự án có thể không còn đủ thời gian phục hồi và xác minh trước khi cần vận hành.

### 8.3. Cập nhật dự báo trong diễn tập

Khi một lỗi xuất hiện:

- Cập nhật thời gian sửa, rerun và retest dựa trên ước lượng có owner.
- Tính lại thời điểm hoàn tất dự kiến.
- So sánh với decision deadline và rollback deadline.
- Kiểm tra buffer còn lại.
- Xác định có đủ bằng chứng để tiếp tục không.

Không tiếp tục chỉ vì đội kỹ thuật tin rằng sẽ kịp. Nếu dự báo mới vượt thời điểm phải bắt đầu rollback, ban chỉ đạo phải quyết định trước khi cửa sổ phục hồi bị mất.

## 9. Tiêu chí Go/No-Go

### 9.1. Điều kiện Go

Chỉ xem xét Go khi các điều kiện trọng yếu đã đạt:

- Performance đáp ứng workload và batch window được phê duyệt.
- Interface trọng yếu hoạt động, backlog được kiểm soát và reconciliation đạt.
- Migration/conversion đúng khóa, số lượng, giá trị và trạng thái.
- Backup hợp lệ và restore/rollback rehearsal đạt tiêu chí.
- Quyền truy cập, SoD và tài khoản đặc quyền đã xác nhận.
- Kết nối, job, scheduler, monitoring và alert hoạt động.
- Runbook, escalation và người trực đủ năng lực.
- Chủ nghiệp vụ ký số dư, quy trình và ngoại lệ thuộc phạm vi.
- Không có rủi ro nghiêm trọng chưa được xử lý hoặc chấp nhận đúng thẩm quyền.

### 9.2. Điều kiện No-Go hoặc hoãn

Các dấu hiệu cần dừng hoặc hoãn:

- Số dư tổng cân nhưng khóa đối tượng, khách hàng hoặc chứng từ sai.
- Có dữ liệu mất/trùng hoặc không xác định được phạm vi ảnh hưởng.
- Interface có thể tạo giao dịch trùng khi retry.
- Backup chưa restore được hoặc thời gian phục hồi vượt cửa sổ.
- Job/interface trọng yếu không có monitoring hoặc owner.
- Quyền truy cập sai hoặc vi phạm SoD.
- Chủ nghiệp vụ không ký số liệu.
- Không còn đủ thời gian rollback và verify.
- Nhân sự trực, approver hoặc người xử lý ngoại lệ chưa sẵn sàng.

### 9.3. Ngoại lệ và chấp nhận rủi ro

Mọi ngoại lệ phải có:

- Mô tả và bằng chứng.
- Tác động nghiệp vụ/dữ liệu/tài chính.
- Phạm vi bị ảnh hưởng.
- Workaround và kiểm soát bù.
- Owner và thời hạn.
- Người có thẩm quyền phê duyệt.
- Điều kiện tự động dừng hoặc nâng cấp quyết định.

Không dùng một biên bản chung để thay chữ ký chuyên môn. Người chịu trách nhiệm tài chính, kho và vận hành phải xác nhận phần thuộc thẩm quyền; ban chỉ đạo quyết định Go/No-Go cuối cùng.

## 10. Bàn giao trách nhiệm và bộ bằng chứng

### 10.1. Vai trò ký xác nhận

| Vai trò | Nội dung xác nhận |
|---|---|
| Trưởng tài chính | Công nợ, sổ cái, số dư tài khoản và đối chiếu tài chính. |
| Trưởng kho | Số lượng, đơn vị tính, vị trí, batch và giá trị tồn kho. |
| Trưởng vận hành | Thời gian, khả năng phục hồi, job/interface và nhân sự trực. |
| Integration/IT owner | Kết nối, message, retry, log, monitoring và quyền kỹ thuật. |
| Data owner | Mapping, khóa nguồn/đích, master data và chất lượng dữ liệu. |
| Process owner | Quy trình đầu-cuối, ngoại lệ và khả năng vận hành. |
| Ban chỉ đạo | Quyết định Go/No-Go, hoãn hoặc rollback. |

### 10.2. Evidence pack

Bộ hồ sơ quyết định nên có:

- Run ID, phương án chuyển đổi, thời điểm và môi trường.
- Snapshot nguồn và target build/config version.
- Mapping version và danh sách khóa đúng/sai.
- Batch/interface log và control totals.
- Báo cáo chênh lệch trước/sau theo từng đối tượng.
- Backup ID, integrity result và restore evidence.
- Performance metrics và batch completion time.
- Access/security test và xác nhận phân quyền.
- Danh sách exception/defect, owner và quyết định.
- Thời gian rollback dự kiến/thực tế và buffer.
- Chữ ký nghiệp vụ, kỹ thuật, vận hành và quyết định ban chỉ đạo.

### 10.3. Phân biệt ba loại hồ sơ

- **Biên bản quyết định dự án:** ghi quyết định Go/No-Go/hoãn/rollback, căn cứ và người phê duyệt.
- **Nhật ký kỹ thuật:** ghi run ID, timestamp, log, lỗi, hành động và kết quả hệ thống.
- **Xác nhận nghiệp vụ:** ghi đối chiếu công nợ, sổ cái, kho, quy trình và ngoại lệ do owner xác nhận.

Ba loại hồ sơ liên kết bằng mã lượt chạy và thời điểm nhưng có mục đích khác nhau. Không thay biên bản quyết định bằng log kỹ thuật hoặc thay xác nhận nghiệp vụ bằng chữ ký của đội IT.

## 11. Theo dõi sau khi mở hệ thống

Go-live không kết thúc ở thời điểm ban chỉ đạo ký. Sau khi mở:

- Theo dõi interface, queue, job nền và giao dịch đầu tiên.
- Kiểm tra các giao dịch ngoại tuyến cần nhập lại.
- Đối chiếu số dư và trạng thái sau khi mở giao dịch.
- Kiểm tra duplicate/retry và message còn pending.
- Theo dõi performance, batch window và response time.
- Xác nhận backup mới sau khi hệ thống hoạt động.
- Kiểm tra alert, người trực và escalation.
- Ghi nhận incident/defect và chuyển giao owner.

Giao dịch ngoại tuyến phát sinh trong freeze phải được ghi danh sách riêng, có khóa duy nhất và owner. Khi mở hệ thống, nhập đúng một lần vào hệ thống được chọn; đối chiếu trạng thái để bảo đảm không vừa được nhập thủ công vừa được replay qua interface.

## 12. KPI xác nhận sẵn sàng

| KPI | Cách đo | Mục đích |
|---|---|---|
| Performance test pass rate | Scenario đạt ngưỡng / tổng scenario bắt buộc. | Đo mức đáp ứng NFR. |
| Batch window compliance | Job/chuỗi job hoàn tất trong cửa sổ / tổng job đến hạn. | Đo khả năng hoàn tất đúng lịch. |
| Interface reconciliation rate | Message/giao dịch đối chiếu khớp / tổng giao dịch trong phạm vi. | Đo tính toàn vẹn tích hợp. |
| Duplicate transaction count | Số giao dịch bị ghi nhận trùng. | Chỉ số cần kiểm soát về 0 trong phạm vi đã xác định. |
| Migration key-match rate | Đối tượng có source-target key đúng / tổng đối tượng cần tải. | Phát hiện lỗi mapping. |
| Balance variance | Chênh lệch target-source theo đối tượng/tài khoản. | Xác nhận số dư. |
| Backup success and integrity | Backup hoàn tất và integrity check đạt. | Đo chất lượng bản sao. |
| Restore rehearsal duration | Thời gian restore + verify. | So với RTO/cửa sổ. |
| Recovery rehearsal pass rate | Kịch bản phục hồi đạt / tổng kịch bản bắt buộc. | Đo khả năng phục hồi. |
| Open critical exception | Số ngoại lệ nghiêm trọng chưa có quyết định. | Hỗ trợ Go/No-Go. |
| Operational coverage | Vai trò trực/approver có người sẵn sàng / tổng vai trò cần. | Xác nhận vận hành. |

KPI tổng hợp không được che giấu sai lệch theo đối tượng. Báo cáo phải cho phép xem chi tiết theo pháp nhân, khách hàng, chứng từ, plant, tài khoản và run ID.

## 13. Ví dụ diễn tập quyết định chuyển đổi

### 13.1. Dữ liệu đầu vào của diễn tập

Tình huống CD-09 dùng công ty CT09, tiền tệ VND. Giờ Việt Nam, chốt nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các giá trị dưới đây tính bằng **triệu đồng**. Dùng bộ số này để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước và sau chuyển đổi hệ thống.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi phương án phải được truy vết bằng công cụ, run ID và log tương ứng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu đồng) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn. |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn. |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán. |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng. |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30. |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê. |

### 13.2. Kiểm tra bảng cân đối thử

Bên Nợ:

- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản cố định: 120.
- Tiền gửi: 40.
- **Tổng Nợ: 350.**

Bên Có:

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.
- **Tổng Có: 350.**

Tổng Nợ và Có đều bằng 350 triệu đồng. Dòng tài sản cố định trong bảng nguồn thể hiện giá trị còn lại 90 triệu đồng (120 nguyên giá trừ 30 hao mòn); không ghi thêm 90 vào GL. Nếu nhập khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng. Điều này ngăn việc ghi nhận trùng giữa open items/subledger và control account.

Đối với tồn kho, kiểm tra:

\[
100\ \text{chiếc}\times600.000\ \text{đồng}=60.000.000\ \text{đồng}
\]

Đối với tài sản:

\[
120-30=90\ \text{triệu đồng giá trị còn lại}
\]

Tổng Nợ/Có cân là điều kiện cần nhưng chưa đủ. Phải đối chiếu từng khóa, đối tác, chứng từ, hạn thanh toán, tài khoản và giá trị.

### 13.3. Lỗi R1 và tác động

Ở lượt R1, bước chuẩn hóa sai rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 bị đưa sang BP-B thay vì BP-A.
- AR-02 bị đưa sang BP-A thay vì BP-B.

R1 vẫn có hai khoản phải thu, tổng AR vẫn là 130 triệu đồng và sổ cái vẫn cân. Tuy nhiên, khoản AR-01 trị giá 80 triệu đồng, khách A-09, hạn 25/09 và đã quá hạn bị gán nhầm sang BP-B; khoản AR-02 trị giá 50 triệu đồng, khách B-09, hạn 12/10 chưa đến hạn bị gán sang BP-A.

Theo quy ước chênh lệch đích trừ nguồn:

| Khóa đích | Nguồn đúng cần có | R1 thực tế | Variance target-source |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Hai variance triệt tiêu ở tổng. Vì vậy, đối chiếu tổng AR hoặc tổng GL không phát hiện được lỗi. Đây là lý do phải kiểm tra theo đối tác, chứng từ và hạn thanh toán.

### 13.4. Quy tắc xử lý R1 và R2

Giữ nhật ký R1. Đánh dấu hai dòng sai, sửa bảng ánh xạ và dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2. Không nạp chồng hai khoản mới. Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn.

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Trong bản sao sau R2, thử thu 20 triệu đồng cho AR-01:

- BP-A còn phải thu 60 triệu đồng.
- BP-B còn phải thu 50 triệu đồng.
- Tiền gửi tăng từ 40 lên 60 triệu đồng.

Loại giao dịch thử này khỏi biên bản số dư lúc chốt. Đây là giao dịch diễn tập sau R2, không thuộc snapshot nguồn tại 20:00.

### 13.5. Đồng hồ diễn tập và quyết định rollback

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử. |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút. |
| 23:10 | Thời điểm dự kiến xác nhận R2 theo ước lượng ban đầu. |
| 22:45 | Mốc quyết định cuối để bắt đầu rollback. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

Thời gian quay lui:

- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- **Tổng cần: 75 phút.**

Tính ngược từ 00:00:

\[
00{:}00-75\text{ phút}=22{:}45
\]

Nếu bắt đầu rollback lúc 22:45, dự kiến khôi phục xong 23:30, xác minh xong 23:45 và còn 15 phút dự phòng trước 00:00.

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Khi đó chỉ còn 50 phút đến 00:00, ít hơn cả 60 phút cần cho khôi phục và xác minh, chưa kể 15 phút dự phòng. Trưởng vận hành báo không còn đủ cửa sổ dự phòng, chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ đến 23:10.

### 13.6. Diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở đúng theo đối tượng, chứng từ, hạn thanh toán và tài khoản.
- Phân quyền đúng và không có lỗi truy cập trọng yếu.
- Kết nối và giao diện hoạt động, message được đối soát.
- Khả năng phục hồi đã được xác minh trong cửa sổ.
- Nhân sự trực và người có thẩm quyền ký xác nhận đều sẵn sàng.

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Sau khi mở lại, theo dõi đơn này cùng tác vụ nền, interface và số dư để tránh bỏ sót hoặc nhập trùng.

### 13.7. Bàn giao và bằng chứng

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký lượng và giá trị.
- Trưởng vận hành xác nhận thời gian cùng khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.

Lưu mã lượt chạy, thời điểm, khóa sai và đúng, báo cáo chênh lệch trước/sau, người thực hiện, người kiểm tra và quyết định. Theo dõi OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại. Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 14. Checklist Go/No-Go

### 14.1. Hiệu năng và tích hợp

- [ ] Workload average/peak/growth đã được xác nhận.
- [ ] Performance test đạt SLA và batch window.
- [ ] Tải online đồng thời không vượt ngưỡng.
- [ ] Interface inventory có owner, SLA, business key và runbook.
- [ ] Technical ACK được phân biệt với business acceptance.
- [ ] Retry, timeout, duplicate, ordering và dead-letter được kiểm thử.
- [ ] Queue/backlog và giao dịch pending được đối soát.

### 14.2. Dữ liệu, backup và phục hồi

- [ ] Snapshot nguồn có thời điểm, timezone và business date rõ.
- [ ] Mapping và source-target key được kiểm tra theo từng đối tượng.
- [ ] Số dư, open items, số lượng và giá trị được đối chiếu.
- [ ] Không nạp trùng control account với open items.
- [ ] Backup integrity đạt và restore rehearsal hoàn tất.
- [ ] RTO/RPO hoặc cửa sổ phục hồi được phê duyệt và kiểm chứng.
- [ ] Rollback có decision deadline, restore, verify và buffer.
- [ ] Giao dịch offline/late transaction có quy tắc nhập đúng một lần.

### 14.3. Vận hành và phê duyệt

- [ ] Role, quyền và SoD đã được xác nhận.
- [ ] Job/interface/monitoring/alert hoạt động.
- [ ] Runbook, escalation và nhân sự trực sẵn sàng.
- [ ] Trưởng tài chính ký công nợ và GL.
- [ ] Trưởng kho ký số lượng và giá trị.
- [ ] Trưởng vận hành ký thời gian và phục hồi.
- [ ] Ngoại lệ có owner, biện pháp, hạn và approver.
- [ ] Ban chỉ đạo ghi quyết định Go/No-Go/hoãn/rollback.

## 15. Bài tập áp dụng

Sử dụng tình huống CD-09 của CT09, giờ Việt Nam, tiền tệ VND, số liệu triệu đồng và snapshot nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các đối tượng nguồn cần chuyển:

| Khóa nguồn | Khóa đích đúng | Giá trị | Dữ kiện |
|---|---|---:|---|
| AR-01 | BP-A | 80 | A-09, hạn 25/09, quá hạn. |
| AR-02 | BP-B | 50 | B-09, hạn 12/10, chưa đến hạn. |
| AP-01 | BP-C | 70 | Chưa thanh toán. |
| ST-01 | PL1/K01/M01/L01 | 60 | 100 chiếc × 600.000 đồng. |
| FA-01 | TS-01 | 90 | Nguyên giá 120, hao mòn lũy kế 30. |
| BK-01 | NH-01 | 40 | Đã đối chiếu sao kê. |

Bảng cân đối thử có Nợ gồm phải thu 130, tồn kho 60, nguyên giá 120 và tiền 40; Có gồm hao mòn 30, phải trả 70 và vốn 250. Tổng mỗi bên 350. Giá trị còn lại tài sản cố định là 90; không ghi thêm 90 vào GL. Nếu open items tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng tương ứng.

Ở R1, A-09 và B-09 bị rút cùng thành khóa 09; AR-01 bị ánh xạ sang BP-B và AR-02 sang BP-A. Tổng AR vẫn 130 và GL vẫn cân. Variance theo quy ước target-source là BP-A âm 30, BP-B dương 30. Giữ log R1, đánh dấu dòng sai, sửa mapping và reset/đảo hợp lệ trong môi trường thử trước R2. R2 dùng cùng đầu vào phải giữ một dòng cho mỗi khóa nguồn. Một nhánh riêng bỏ trường bắt buộc của BP-B để kiểm tra từ chối và thứ tự tải lại.

Đồng hồ: khóa giao dịch 20:00–20:30; chuẩn hóa/nạp 20:30–21:40; đối chiếu R1 21:40–22:10. Từ 22:10, sửa và chạy R2 ước tính 40 phút, xác minh 20 phút, dự kiến xong 23:10. Hạn phục vụ là 00:00 ngày 01/10. Rollback cần 45 phút restore, 15 phút verify và 15 phút dự phòng; mốc quyết định cuối 22:45. Trưởng vận hành báo không còn đủ buffer, chủ nghiệp vụ không ký R1; ban chỉ đạo quyết định hoãn và bắt đầu rollback trước hoặc tại 22:45, không chờ 23:10.

Ở lần diễn tập độc lập sau đó, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận. OFF-09 phát sinh lúc 21:55 phải nhập đúng một lần vào hệ thống được chọn sau khi mở giao dịch, không cộng vào snapshot 20:00. Trưởng tài chính ký công nợ/GL; trưởng kho ký lượng/giá trị; trưởng vận hành ký thời gian/khả năng phục hồi; ban chỉ đạo ký quyết định.

Hãy trả lời:

1. Vì sao tổng Nợ/Có cân và tổng AR bằng 130 vẫn không chứng minh migration đúng?
2. Tính variance BP-A và BP-B theo quy ước target-source; khoản quá hạn thuộc khách hàng nào?
3. Vì sao phải giữ log R1 và reset/đảo hợp lệ trước R2? Điều kiện nào chứng minh rerun không tạo dòng trùng?
4. Tại sao không được nạp thêm giá trị còn lại 90 vào GL và không được nạp thêm số dư tổng khi open items đã tạo tài khoản đối chiếu?
5. Tính thời gian rollback tổng cộng và mốc quyết định cuối từ hạn 00:00.
6. Vì sao quyết định phải đưa ra trước hoặc tại 22:45 thay vì chờ R2 dự kiến xong lúc 23:10?
7. Điều kiện nào phải đạt trước khi phê duyệt lần diễn tập độc lập có R2 đúng?
8. Xử lý OFF-09 và giao dịch thử thu 20 triệu sau R2 như thế nào để không làm sai snapshot 20:00?
9. Ai ký xác nhận phần tài chính, kho, vận hành và quyết định cuối? Cần lưu những bằng chứng nào?

## 16. Gợi ý tự đối chiếu

1. Tổng số dư chỉ kiểm tra tính cân bằng ở mức tổng. Hai khoản phải thu có thể bị hoán đổi khách hàng nhưng tổng vẫn 130; vì vậy cần đối chiếu theo source key, target key, đối tác, chứng từ, hạn thanh toán và tài khoản.
2. BP-A đúng phải là 80 nhưng R1 thực tế 50, nên variance = 50 − 80 = **-30 triệu đồng**. BP-B đúng phải là 50 nhưng R1 thực tế 80, nên variance = 80 − 50 = **+30 triệu đồng**. Khoản quá hạn 80 triệu đồng AR-01 thuộc khách A-09/BP-A.
3. Giữ log R1 để bảo toàn bằng chứng và xác định chính xác dòng sai. Sửa mapping, reset hoặc reverse theo thủ tục hợp lệ trong môi trường thử trước khi chạy lại. R2 phải dùng cùng đầu vào và chứng minh mỗi source key chỉ có một target record, không có posting/receipt trùng; đối chiếu record-level và run log.
4. FA-01 có nguyên giá 120 và hao mòn 30, nên giá trị còn lại 90 đã được phản ánh qua cấu trúc tài sản; ghi thêm 90 sẽ trùng giá trị. Khi tải open items, hệ thống có thể tự tạo số dư tài khoản đối chiếu; nạp thêm số dư tổng tương ứng sẽ làm tăng trùng.
5. Tổng thời gian rollback = 45 + 15 + 15 = **75 phút**. Từ hạn 00:00 trừ 75 phút, mốc quyết định cuối là **22:45**.
6. R2 và kiểm chứng dự kiến hoàn tất 23:10, chỉ còn 50 phút đến 00:00, ít hơn 60 phút restore + verify và không còn 15 phút dự phòng. Bắt đầu tại 22:45 cho phép restore dự kiến xong 23:30, verify xong 23:45 và còn 15 phút buffer.
7. R2 đúng khóa; số dư và khoản mở được đối chiếu theo đối tượng; quyền truy cập đúng; kết nối/interface hoạt động; khả năng phục hồi đạt trong cửa sổ; nhân sự trực và người ký sẵn sàng. Không có ngoại lệ trọng yếu chưa được phê duyệt.
8. Giao dịch thu 20 triệu là giao dịch thử sau R2: BP-A còn 60, BP-B còn 50, tiền gửi tăng từ 40 lên 60. Loại giao dịch thử khỏi biên bản số dư snapshot lúc 20:00. OFF-09 phát sinh 21:55 nằm ngoài snapshot; ghi nhận riêng và nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch, sau đó đối chiếu source/target để tránh bỏ sót hoặc trùng.
9. Trưởng tài chính ký công nợ và GL; trưởng kho ký lượng và giá trị; trưởng vận hành ký thời gian và khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Lưu run ID, timestamp, mapping, khóa sai/đúng, log R1/R2, báo cáo variance, snapshot, backup/restore evidence, interface reconciliation, người thực hiện/kiểm tra và quyết định.

**Điểm cần ghi nhớ:** Go-live chỉ được phê duyệt khi hiệu năng, tích hợp, dữ liệu, backup/restore, quyền và nhân sự vận hành cùng đạt điều kiện đã duyệt. Tổng số dư cân không chứng minh khóa đối tượng đúng; backup thành công không chứng minh restore được; technical ACK không chứng minh giao dịch đã hoàn tất. Hãy tính ngược decision deadline từ thời gian phục hồi và buffer, giữ bằng chứng từng lượt chạy và để đúng owner ký phần trách nhiệm của mình trước quyết định cuối của ban chỉ đạo.
