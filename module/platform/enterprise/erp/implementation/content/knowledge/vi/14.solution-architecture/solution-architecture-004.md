# Yêu cầu về tải, tính sẵn sàng và khả năng mở rộng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển nhu cầu vận hành ERP thành yêu cầu phi chức năng có thể đo về **tải, hiệu năng, dung lượng, tính sẵn sàng và khả năng mở rộng**.
2. Mô tả workload theo người dùng đồng thời, giao dịch, tác vụ nền, thời điểm cao điểm, dữ liệu và tích hợp thay vì chỉ nêu số tài khoản.
3. Phân biệt **availability**, hiệu năng, độ tin cậy, khả năng phục hồi, **RTO** và **RPO** để đặt mục tiêu phù hợp với tác động kinh doanh.
4. Đánh giá kiến trúc mở rộng theo chiều dọc/ngang, các thành phần có trạng thái, database, queue, storage, network và giới hạn giấy phép.
5. Xây dựng tiêu chí chấp nhận cho năng lực hệ thống, thiết kế bài kiểm thử tải, stress, endurance, failover và phục hồi.
6. Liên kết các mục tiêu phi chức năng với kiến trúc giải pháp, hợp đồng nhà cung cấp, sizing, giám sát, vận hành, cutover và nghiệm thu ERP.

Bài thuộc chương **Kiến trúc giải pháp** của **ERP_IMPLEMENTATION**. Dự án ERP bao gồm lập kế hoạch và triển khai từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Kiến trúc chỉ đáp ứng nhu cầu khi có thể xử lý workload dự kiến, duy trì dịch vụ theo mục tiêu được duyệt, phục hồi trong giới hạn chấp nhận và tăng năng lực khi doanh nghiệp phát triển.

## 1. Vì sao tải, tính sẵn sàng và khả năng mở rộng phải được xác định từ đầu?

Một ERP có thể chạy tốt khi chỉ có vài người dùng và một ít dữ liệu, nhưng chậm hoặc mất ổn định vào giờ chốt đơn, đợt nhập kho, cuối tháng hoặc khi nhiều chi nhánh cùng làm việc. Một màn hình phản hồi nhanh trong demo cũng không chứng minh hệ thống chịu được số lượng giao dịch và các batch chạy đồng thời ở production.

Các yêu cầu này ảnh hưởng trực tiếp đến:

- **Lựa chọn giải pháp và mô hình triển khai:** SaaS, cloud riêng, on-premises hoặc kiến trúc kết hợp có giới hạn năng lực, cơ chế mở rộng và trách nhiệm vận hành khác nhau.
- **Thiết kế kiến trúc:** số lượng ứng dụng/worker, database, cache, queue, storage, network, dự phòng và điểm lỗi đơn.
- **Chi phí:** tài nguyên, giấy phép theo người dùng/instance, hạ tầng dự phòng, lưu trữ backup, giám sát và hỗ trợ.
- **Tích hợp:** số thông điệp, thời gian phản hồi, hàng đợi, retry và xử lý khi một hệ thống chậm hoặc ngừng.
- **Di chuyển dữ liệu:** thời gian tải dữ liệu, đối soát, chuyển delta và cửa sổ cutover.
- **Vận hành:** giám sát, trực sự cố, sao lưu, khôi phục, nâng cấp và mở rộng.
- **Nghiệm thu:** tiêu chí đo cụ thể để biết hệ thống đã đáp ứng nhu cầu hay chưa.

Không nên chờ đến UAT mới hỏi “hệ thống chịu được bao nhiêu người”. Khi đó, kiến trúc hoặc hợp đồng có thể đã bị khóa, việc bổ sung năng lực trở nên tốn kém và ảnh hưởng lịch go-live.

## 2. Phân biệt các khái niệm nền tảng

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong ERP |
|---|---|---|
| **Workload / tải công việc** | Người dùng và hệ thống thực hiện những loại công việc nào, với tần suất và dữ liệu ra sao? | Tra cứu tồn, tạo đơn bán, ghi nhận phiếu nhận, chạy tính giá, khóa sổ. |
| **Concurrency / đồng thời** | Có bao nhiêu người dùng hoặc tác vụ hoạt động cùng lúc? | 90 nhân viên cùng đăng nhập và thao tác vào đầu ca. |
| **Throughput / thông lượng** | Hệ thống hoàn thành bao nhiêu giao dịch hoặc tác vụ trong một đơn vị thời gian? | 45 giao dịch nghiệp vụ mỗi phút trong giờ cao điểm. |
| **Latency / độ trễ** | Một thao tác hoặc một bước tích hợp mất bao lâu? | p95 của thao tác mở chi tiết đơn bán. |
| **Capacity / dung lượng năng lực** | Hệ thống có thể phục vụ workload ở mức nào mà vẫn đáp ứng tiêu chí? | Số người đồng thời và thông lượng tại mức phản hồi đã duyệt. |
| **Availability / tính sẵn sàng** | Dịch vụ có thể sử dụng được trong khoảng thời gian cam kết đến đâu? | Tỷ lệ thời gian ERP phục vụ được các chức năng trong phạm vi SLA. |
| **Reliability / độ tin cậy** | Hệ thống vận hành ổn định, ít lỗi và cho kết quả đúng trong thời gian dài đến đâu? | Tỷ lệ giao dịch thành công, không mất/trùng dữ liệu. |
| **Resilience / khả năng chống chịu** | Hệ thống phản ứng và duy trì chức năng khi một thành phần gặp sự cố thế nào? | Worker hỏng nhưng giao dịch được xếp hàng và xử lý lại an toàn. |
| **Scalability / khả năng mở rộng** | Có thể tăng năng lực khi tải tăng mà không phải thiết kế lại toàn bộ không? | Thêm application workers hoặc tăng tài nguyên database. |
| **Recoverability / khả năng phục hồi** | Có thể khôi phục dịch vụ và dữ liệu sau sự cố trong giới hạn nào? | Restore database và tệp đính kèm trong mục tiêu RTO/RPO. |

Các khái niệm liên quan nhưng không thay thế nhau. Một dịch vụ có thể **available** nhưng phản hồi quá chậm để người dùng làm việc; hệ thống có thể nhanh trong giờ bình thường nhưng không **reliable** khi chạy batch; có thể scale-out ứng dụng nhưng database vẫn là nút thắt.

## 3. Xác định workload ERP bằng dữ liệu nghiệp vụ

Không bắt đầu bằng câu “cần máy chủ 16 CPU, 64 GB RAM”. Trước tiên, mô tả **công việc thực tế và mức tăng trưởng**. Sizing phần cứng là kết quả của workload, kiến trúc sản phẩm, benchmark và điều kiện vận hành; không phải đầu vào có thể chọn theo cảm tính.

### 3.1. Nhóm người dùng và giao dịch

Với mỗi nhóm vai trò, thu thập:

- Số tài khoản được cấp và số người dùng hoạt động theo ngày/ca.
- Số người đăng nhập đồng thời ở mức bình thường, cao điểm và đỉnh ngắn hạn.
- Những thao tác phổ biến: tra cứu, nhập liệu, duyệt, in, xuất báo cáo, ghi sổ, xác nhận kho.
- Tỷ lệ thao tác đọc/ghi và giao dịch có nhiều dòng.
- Tần suất thao tác và thời gian người dùng suy nghĩ giữa các lần gửi yêu cầu.
- Mức độ sử dụng qua web, mobile, API hoặc thiết bị kho.

**Số tài khoản được cấp không bằng số người dùng đồng thời.** Một tổ chức có 500 tài khoản có thể chỉ có 80 người hoạt động cùng lúc; ngược lại, ca làm việc hoặc đợt chốt sổ có thể khiến tỷ lệ đồng thời tăng đột biến.

### 3.2. Tác vụ nền và xử lý theo lô

ERP không chỉ xử lý thao tác trên màn hình. Cần tính thêm:

- Đồng bộ đơn, tồn, giá và trạng thái với CRM/WMS/e-commerce.
- Import/export dữ liệu, báo cáo lớn và xử lý tệp.
- Tính giá vốn, phân bổ, khấu hao, lập kế hoạch vật tư hoặc MRP.
- Chốt kỳ, hạch toán, đối chiếu và tổng hợp báo cáo.
- Email/thông báo, workflow, scheduler, queue và job tự động.
- Sao lưu, kiểm tra backup, nâng cấp, rebuild index và tác vụ quản trị.

Các job này có thể chạy đồng thời với giờ làm việc và tranh chấp CPU, bộ nhớ, I/O hoặc kết nối database. Phải xác định **cửa sổ chạy**, mức ưu tiên, giới hạn tài nguyên và hành vi khi backlog tăng.

### 3.3. Dữ liệu và tăng trưởng

Ghi nhận theo từng loại dữ liệu:

- Số khách hàng, nhà cung cấp, hàng hóa, kho, tài khoản và danh mục.
- Số chứng từ/ngày, số dòng/chứng từ, tỷ lệ hủy/đảo và thời gian lưu.
- Kích thước tệp đính kèm, ảnh, chứng từ scan, log và file import.
- Dữ liệu lịch sử phải truy cập trực tuyến và dữ liệu có thể lưu trữ lâu dài ở vùng archive.
- Tốc độ tăng theo tháng/năm, mùa vụ và thay đổi do mở chi nhánh.
- Nhu cầu backup, bản sao phụ, retention và vùng phục hồi.

Tăng trưởng database không chỉ là số bản ghi. Index, audit log, bảng sự kiện, tệp đính kèm, backup, bản sao DR và dung lượng tạm khi restore đều tiêu thụ tài nguyên.

### 3.4. Mẫu hồ sơ workload

| Trường | Nội dung cần ghi |
|---|---|
| Process / transaction ID | Mã nghiệp vụ hoặc loại giao dịch. |
| User role | Nhóm người dùng thực hiện. |
| Active users | Số người hoạt động theo ngày/ca. |
| Concurrent users | Mức thường, peak và burst đã đo/ước lượng. |
| Transaction volume | Số giao dịch và số dòng mỗi kỳ. |
| Peak window | Khung thời gian và sự kiện gây đỉnh. |
| Read/write mix | Tỷ lệ hoặc nhóm thao tác đọc/ghi. |
| Batch/integration | Tác vụ nền, thông điệp, kích thước và lịch chạy. |
| Data volume | Dung lượng hiện tại, tăng trưởng, retention. |
| Business criticality | Mức tác động nếu chậm/ngừng. |
| Source / confidence | Nguồn số liệu và độ tin cậy của giả định. |

Ưu tiên dùng log, báo cáo giao dịch, số liệu ca làm và dữ liệu mùa vụ. Nếu chưa có số liệu, ghi giả định, cách ước lượng, người xác nhận và kế hoạch đo lại trong pilot.

## 4. Viết yêu cầu tải và hiệu năng có thể kiểm thử

Một yêu cầu hiệu năng phải chỉ rõ **tác vụ, tải, điểm đo, ngưỡng, điều kiện môi trường và bằng chứng**. “Hệ thống phải nhanh” hoặc “chịu được 300 user” không phải tiêu chí đủ để nghiệm thu.

### 4.1. Các chỉ số thường dùng

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| **Response time** | Thời gian từ lúc client gửi yêu cầu đến khi nhận kết quả theo điểm đo đã định nghĩa. | Phải nêu tính cả network/client hay chỉ server-side. |
| **Percentile (p50/p95/p99)** | Phân vị của phân bố thời gian phản hồi. | p95 cho biết 95% mẫu có thời gian không vượt giá trị đó; không chỉ dùng trung bình. |
| **Throughput** | Số thao tác/giao dịch hoàn tất trong một đơn vị thời gian. | Phân biệt request kỹ thuật với giao dịch nghiệp vụ hoàn chỉnh. |
| **Error rate** | Tỷ lệ thao tác thất bại theo định nghĩa. | Phân loại lỗi ứng dụng, timeout, validation và lỗi người dùng. |
| **Concurrency** | Số phiên hoặc thao tác đồng thời theo cách đo. | Phải mô tả hành vi người dùng và think time. |
| **Queue depth / age** | Số lượng và tuổi tác vụ còn chờ. | Quan trọng với tích hợp và xử lý nền. |
| **Resource utilization** | CPU, memory, disk I/O, connection pool, network. | Dùng để tìm nút thắt, không thay thế kết quả nghiệp vụ. |
| **Batch completion time** | Thời gian hoàn thành job theo lịch. | Nêu khối lượng đầu vào, thời điểm bắt đầu và kết quả đối soát. |

### 4.2. Dùng percentile thay cho trung bình đơn lẻ

Giả sử 100 lần tra cứu có 95 lần dưới 2 giây và 5 lần mất 12 giây. Trung bình có thể che giấu trải nghiệm chậm của nhóm giao dịch cuối. Vì vậy, yêu cầu có thể quy định:

- p50 cho trải nghiệm điển hình.
- p95 cho phần lớn yêu cầu.
- p99 khi giao dịch rất chậm gây ảnh hưởng đáng kể và có đủ mẫu đo.
- Error rate và throughput để bảo đảm hệ thống không “nhanh” bằng cách từ chối yêu cầu.

Không đặt nhiều percentile nếu không có mục tiêu sử dụng cụ thể. Ghi rõ phương pháp tổng hợp, thời gian lấy mẫu, điều kiện warm-up, số mẫu và cách xử lý outlier.

### 4.3. Phân biệt concurrency với throughput

**Concurrency** là số người/tác vụ đang hoạt động cùng lúc; **throughput** là số công việc hoàn tất trong một đơn vị thời gian. Chúng liên quan nhưng không thể thay thế nhau.

Ví dụ 80 người dùng đồng thời có thể chỉ gửi một thao tác mỗi phút nếu họ nhập liệu dài; 80 người khác có thể liên tục quét mã và xác nhận kho, tạo tải cao hơn nhiều. Vì vậy, bài kiểm thử phải mô phỏng **hành vi giao dịch và think time**, không chỉ mở 80 kết nối đăng nhập.

### 4.4. Mẫu tiêu chí hiệu năng

> Với môi trường UAT có cấu hình ứng dụng, database và network đã ghi nhận; tập dữ liệu đại diện có quy mô tương đương thời điểm dự kiến go-live; 90 người dùng đồng thời thực hiện workload đã thống nhất trong 30 phút sau warm-up; p95 của thao tác tra cứu tồn theo mã hàng không vượt quá 2,5 giây, p95 của xác nhận phiếu nhận không vượt quá 4 giây, tỷ lệ lỗi kỹ thuật dưới 1%, và thông lượng hoàn tất tối thiểu 35 giao dịch nghiệp vụ/phút. Bằng chứng gồm kết quả load test, log, cấu hình, phân bố response time, error rate và số liệu đối soát giao dịch.

Các con số trong mẫu là **giả định minh họa**, không phải benchmark chung hay khuyến nghị cấu hình ERP. Dự án phải xác nhận chúng với chủ nghiệp vụ, kiến trúc sư, nhà cung cấp và đội vận hành dựa trên tác động thực tế.

## 5. Xác định peak, burst và năng lực dự phòng

Tải trung bình thường không đủ để sizing. Cần hiểu các loại đỉnh:

- **Daily peak:** đầu ca, giờ nhận hàng, cuối giờ bán hoặc thời điểm đồng bộ.
- **Weekly/monthly peak:** chốt tuần/tháng, đối soát, báo cáo tài chính.
- **Seasonal peak:** mùa bán hàng, chương trình khuyến mại, kỳ kiểm kê hoặc cao điểm sản xuất.
- **Burst:** nhiều người hoặc hệ thống cùng gửi yêu cầu trong khoảng thời gian ngắn.
- **Recovery surge:** sau khi dịch vụ trở lại, queue và giao dịch tồn đọng được xử lý dồn.

Một hệ thống chịu được 40 giao dịch/phút ổn định chưa chắc chịu được 200 thông điệp dồn vào trong một phút. Cần quyết định liệu hệ thống phải xử lý tức thời, xếp hàng, giới hạn tốc độ hay phân tán theo thời gian.

### 5.1. Tính toán workload ví dụ

**Tình huống giả định:** Công ty phân phối có 4 chi nhánh, 240 tài khoản ERP:

| Nhóm | Tài khoản | Người hoạt động đồng thời giờ thường | Peak dự kiến |
|---|---:|---:|---:|
| Bán hàng và chăm sóc khách hàng | 90 | 25 | 38 |
| Kho và điều phối | 70 | 20 | 32 |
| Mua hàng và kế hoạch | 30 | 8 | 12 |
| Kế toán và quản lý | 35 | 10 | 16 |
| Quản trị và hỗ trợ | 15 | 4 | 6 |
| **Tổng** | **240** | **67** | **104** |

Trong ví dụ này, 240 là số tài khoản được cấp, còn tải đồng thời peak ước tính là **104 người**. Đây vẫn là giả định cần xác nhận bằng log/pilot, chưa phải cam kết năng lực.

Giả sử trong giờ cao điểm, doanh nghiệp dự kiến:

- 18 giao dịch bán hàng/phút.
- 12 giao dịch kho/phút.
- 5 giao dịch mua hàng/phút.
- 10 giao dịch kế toán/phút.

Tổng là **45 giao dịch nghiệp vụ/phút**. Nếu workload duy trì trong 60 phút, số giao dịch hoàn tất mục tiêu là:

\[
45\times60=2.700\ \text{giao dịch/giờ}
\]

Không được tự suy ra cần đúng 45 request/giây hoặc một cấu hình máy chủ cụ thể. Mỗi giao dịch có thể tạo nhiều truy vấn, ghi DB, job nền và thông điệp tích hợp; phải đo trên giải pháp và dữ liệu đại diện.

### 5.2. Dự báo tăng trưởng

Giả sử số giao dịch peak hiện tại là 45/phút, doanh nghiệp dự báo tăng **20% mỗi năm** trong ba năm. Nếu tạm dùng mô hình tăng trưởng kép:

\[
V_{3}=45\times(1+0,20)^3=77,76
\]

Năng lực cần xem xét sau ba năm xấp xỉ **78 giao dịch/phút** ở cùng định nghĩa workload. Đây là dự báo số học, chưa bao gồm burst, thay đổi quy trình hoặc tăng độ phức tạp giao dịch. Cần kiểm tra lại giả định với kế hoạch kinh doanh và benchmark.

### 5.3. Capacity headroom

Thiết kế ở đúng mức tải dự kiến không để lại khoảng dự phòng cho tăng trưởng, dao động và bảo trì. Có thể xác định **headroom** cho CPU, memory, database connections, IOPS, network, queue và storage, nhưng mức dự phòng phải dựa trên workload, mô hình scale, thời gian cung cấp tài nguyên và chính sách chi phí.

Không áp một tỷ lệ dự phòng chung cho mọi thành phần. Database I/O có thể cần dự phòng khác CPU; storage cần tính cả backup và retention; worker queue cần năng lực xử lý backlog sau sự cố.

## 6. Dung lượng dữ liệu và lưu trữ

### 6.1. Ước tính tăng trưởng

Một mô hình đơn giản:

\[
D_{\text{tương lai}}=D_{\text{hiện tại}}+\sum_{i=1}^{n}(G_i\times T_i)
\]

Trong đó \(G_i\) là mức tăng dữ liệu của nhóm \(i\) mỗi kỳ, \(T_i\) là số kỳ dự báo. Cần tách dữ liệu có cấu trúc, tệp đính kèm, log, index, backup và bản sao DR.

Ví dụ giả định:

| Nhóm | Dung lượng hiện tại | Tăng trung bình mỗi tháng | Sau 12 tháng (ước tính tuyến tính) |
|---|---:|---:|---:|
| Database nghiệp vụ | 180 GB | 8 GB | 276 GB |
| Tệp đính kèm/chứng từ | 250 GB | 15 GB | 430 GB |
| Log/audit/index bổ sung | 70 GB | 5 GB | 130 GB |
| **Tổng** | **500 GB** | **28 GB** | **836 GB** |

Số liệu là giả định minh họa. Chúng chưa tính overhead filesystem, dung lượng tạm khi nâng cấp/restore, bản sao lưu, bản sao DR và mức tăng đột biến. Không lấy tổng 836 GB làm kích thước volume production ngay mà phải cộng các yêu cầu lưu trữ và vận hành riêng theo kiến trúc.

### 6.2. Những thành phần lưu trữ phải tính

- Database data và transaction/WAL/binlog theo nền tảng.
- Index, temporary space, sort, report và import/export staging.
- File đính kèm, ảnh, tài liệu scan, file trao đổi với hệ thống khác.
- Application logs, audit logs, integration logs và retention.
- Backup full/incremental, snapshot, bản sao ngoài site và vùng DR.
- Dung lượng tạm để restore, migrate, nâng cấp và chạy lại job.
- Archive và dữ liệu lịch sử cần truy xuất theo chính sách.

### 6.3. Tiêu chí lưu trữ

Một yêu cầu có thể quy định:

- Dung lượng trực tuyến hiện tại và dự báo theo năm.
- Mức tăng cảnh báo theo volume và database.
- Thời gian giữ dữ liệu trực tuyến/archived.
- Thời gian truy xuất dữ liệu lưu trữ.
- Mức sẵn sàng và bảo vệ của storage.
- Cách backup, kiểm tra checksum và phục hồi file.
- Cơ chế cảnh báo khi hết dung lượng hoặc tăng trưởng vượt dự báo.

Nếu ERP lưu database và file đính kèm ở hai vùng khác nhau, tiêu chí phục hồi phải xác định cách giữ **tính nhất quán giữa hai thành phần**. Chỉ restore DB có thể làm chứng từ mất file hoặc liên kết file không còn đúng.

## 7. Tính sẵn sàng (availability)

Availability thể hiện tỷ lệ thời gian dịch vụ được coi là **sẵn sàng theo định nghĩa đã thỏa thuận** trong một khoảng đo. Không chỉ tính trạng thái server “up”: người dùng có thể đăng nhập nhưng không tạo được chứng từ, database có thể truy cập nhưng tích hợp quan trọng ngừng, hoặc hệ thống chậm đến mức không hoàn thành nghiệp vụ.

### 7.1. Công thức cơ bản

\[
Availability=\frac{T_{\text{thời gian cam kết phục vụ}}-T_{\text{downtime tính SLA}}}{T_{\text{thời gian cam kết phục vụ}}}\times100\%
\]

Cần định nghĩa rõ:

- **Service window:** 24/7 hay giờ làm việc/ca sản xuất.
- **Downtime:** toàn dịch vụ ngừng, chức năng trọng yếu không dùng được hay chỉ một số người dùng bị ảnh hưởng.
- **Planned maintenance:** có tính vào mẫu số và downtime không?
- **Partial outage/degraded service:** chậm, mất một module hoặc một chi nhánh được tính thế nào?
- **Measurement point:** giám sát từ đâu, theo health check kỹ thuật hay giao dịch nghiệp vụ tổng hợp?
- **Exclusions:** sự cố mạng khách hàng, hệ thống ngoài, thiên tai hoặc điều kiện hợp đồng nào được loại trừ.

### 7.2. Hiểu ý nghĩa các tỷ lệ

Với giả định dịch vụ được cam kết 24/7 và tháng có 30 ngày:

| Mục tiêu availability | Downtime tối đa theo phép tính tháng 30 ngày |
|---|---:|
| 99,0% | 7 giờ 12 phút |
| 99,5% | 3 giờ 36 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19,2 giây |

Đây là phép tính minh họa theo **tháng 30 ngày**, chưa xét quy tắc bảo trì và loại trừ của hợp đồng. Mục tiêu càng cao thường đòi hỏi đầu tư dự phòng, tự động chuyển đổi, giám sát, diễn tập và hỗ trợ cao hơn. Không chọn tỷ lệ chỉ vì con số đẹp.

### 7.3. Availability khác performance

- **Availability:** dịch vụ có hoạt động và dùng được theo định nghĩa không?
- **Performance:** khi dùng được, thao tác có phản hồi trong giới hạn không?
- **Correctness:** giao dịch có cho kết quả đúng và không mất/trùng dữ liệu không?

Một dịch vụ trả về trang đăng nhập nhưng mọi xác nhận đơn đều timeout có thể không đạt mục tiêu sử dụng nghiệp vụ dù health check máy chủ trả trạng thái xanh. Nên có **synthetic transaction** hoặc kiểm tra luồng trọng yếu từ góc nhìn người dùng, bên cạnh giám sát hạ tầng.

## 8. SLO, SLA và SLI

Ba thuật ngữ này nên được dùng chính xác:

- **SLI (Service Level Indicator):** chỉ số đo thực tế, ví dụ tỷ lệ giao dịch tra cứu hoàn tất trong ngưỡng hoặc tỷ lệ thời gian dịch vụ sẵn sàng.
- **SLO (Service Level Objective):** mục tiêu nội bộ hoặc mục tiêu vận hành cho SLI, ví dụ p95 tra cứu dưới ngưỡng được duyệt.
- **SLA (Service Level Agreement):** cam kết dịch vụ trong hợp đồng, thường kèm phạm vi đo, loại trừ và biện pháp xử lý khi vi phạm.

SLO nội bộ có thể nghiêm hơn SLA để tạo khoảng an toàn, nhưng phải thống nhất cách đo và nguồn dữ liệu. Không lấy SLA tổng thể của nhà cung cấp cloud để suy ra ERP end-to-end có cùng availability: database, ứng dụng, mạng, cấu hình, tích hợp và quy trình vận hành đều có thể gây gián đoạn.

### 8.1. Xác định availability theo dịch vụ nghiệp vụ

Có thể chia phạm vi:

| Dịch vụ | Mức độ quan trọng | Cách đo ví dụ |
|---|---|---|
| Đăng nhập và truy cập ERP | Nền tảng | Tỷ lệ xác thực và mở trang làm việc thành công. |
| Tạo/xác nhận đơn bán | Trọng yếu với doanh thu | Giao dịch tổng hợp tạo và lưu đơn thử theo lịch. |
| Nhận/xuất kho | Trọng yếu với vận hành | Giao dịch kiểm tra trạng thái và ghi nhận kho. |
| Hạch toán/chốt kỳ | Trọng yếu theo cửa sổ nghiệp vụ | Khả năng hoàn thành tác vụ trong thời gian kế toán yêu cầu. |
| Tích hợp WMS/CRM | Phụ thuộc liên hệ thống | Tỷ lệ thông điệp nghiệp vụ được nhận và xử lý trong giới hạn. |
| Báo cáo quản trị | Tùy thời điểm sử dụng | Báo cáo mở và hoàn thành với dữ liệu cập nhật theo định nghĩa. |

Nếu một chức năng không sẵn sàng nhưng phần còn lại hoạt động, cần quy tắc tính tác động và phạm vi người dùng. Một số doanh nghiệp chọn đo availability theo **dịch vụ trọng yếu** thay vì gộp mọi chức năng thành một con số duy nhất.

## 9. Khả năng phục hồi: RTO, RPO và DR

Availability mô tả dịch vụ có sẵn; **khả năng phục hồi** mô tả điều gì xảy ra khi một phần hệ thống bị lỗi hoặc thảm họa làm mất khả năng vận hành.

### 9.1. RTO – Recovery Time Objective

**RTO** là khoảng thời gian mục tiêu để khôi phục dịch vụ sau một sự cố theo điểm bắt đầu và phạm vi được định nghĩa. Cần làm rõ đồng hồ bắt đầu từ lúc sự cố xảy ra, lúc phát hiện hay lúc tuyên bố thảm họa; thường dự án cần định nghĩa rõ để không đánh giá thiếu thời gian phát hiện và ra quyết định.

Ví dụ RTO 2 giờ có thể bao gồm:

- Phát hiện và xác nhận sự cố.
- Quyết định chuyển sang môi trường phục hồi.
- Khởi tạo hạ tầng/dịch vụ và khôi phục dữ liệu.
- Kiểm tra tính nhất quán, quyền và tích hợp.
- Xác nhận giao dịch nghiệp vụ trọng yếu hoạt động lại.

Không coi việc container hoặc máy chủ đã khởi động là dịch vụ đã phục hồi nếu người dùng chưa hoàn thành được giao dịch trọng yếu.

### 9.2. RPO – Recovery Point Objective

**RPO** là mức mất dữ liệu theo thời gian tối đa mà doanh nghiệp chấp nhận trong kịch bản phục hồi. RPO 15 phút nghĩa là điểm dữ liệu có thể phục hồi gần nhất không được cũ hơn quá 15 phút so với thời điểm sự cố theo định nghĩa đã thống nhất.

RPO không đơn giản là “backup mỗi 15 phút”. Có thể cần kết hợp backup, transaction log shipping, replication hoặc cơ chế khác tùy kiến trúc. Phải kiểm chứng điểm phục hồi thực tế và tính nhất quán giữa database, tệp, queue và dữ liệu tích hợp.

### 9.3. Ví dụ mục tiêu phục hồi

| Nhóm nghiệp vụ | RTO mục tiêu giả định | RPO mục tiêu giả định | Lý do cần xác nhận |
|---|---:|---:|---|
| Đơn bán và xác nhận giao hàng | 2 giờ | 15 phút | Ảnh hưởng doanh thu, giao hàng và trải nghiệm khách. |
| Kho và nhận/xuất hàng | 2 giờ | 15 phút | Tránh mất trạng thái giao dịch vật lý đã ghi nhận. |
| Báo cáo quản trị không tức thời | 8 giờ | 4 giờ | Có thể tái tạo từ dữ liệu nguồn theo điều kiện. |
| Kho dữ liệu lịch sử | 24 giờ | 24 giờ | Mức tác động và nhu cầu truy xuất khác hệ thống giao dịch. |

Các số là **ví dụ giả định**; không phải mức RTO/RPO mặc định cho ERP. Chủ nghiệp vụ phải phân tích tác động gián đoạn, dữ liệu có thể tái tạo, chi phí và khả năng kỹ thuật trước khi phê duyệt.

### 9.4. Backup, replication và DR không thay thế nhau

- **Backup:** bản sao có thể dùng để phục hồi dữ liệu tại một thời điểm; cần kiểm tra khả năng đọc, toàn vẹn và restore.
- **Replication:** sao chép thay đổi sang hệ thống khác để giảm mất dữ liệu/thời gian chuyển; có thể sao chép cả lỗi hoặc thao tác xóa nhầm.
- **High Availability (HA):** thiết kế để dịch vụ tiếp tục hoặc chuyển sang thành phần dự phòng khi một phần bị lỗi.
- **Disaster Recovery (DR):** phương án phục hồi khi vùng/hạ tầng chính không thể tiếp tục hoạt động.
- **Archive:** lưu dữ liệu theo thời hạn và nhu cầu truy xuất; không mặc nhiên là bản backup có thể khôi phục nhanh.

Một cụm HA không thay thế backup độc lập. Nếu dữ liệu bị xóa hoặc mã hóa trái phép, replication có thể truyền trạng thái sai sang bản dự phòng. Cần bản backup được bảo vệ, có retention và diễn tập restore.

## 10. Khả năng mở rộng (scalability)

Khả năng mở rộng là khả năng tăng năng lực phục vụ khi người dùng, giao dịch, dữ liệu hoặc số đơn vị tăng.

### 10.1. Mở rộng theo chiều dọc (scale-up)

Tăng CPU, RAM, IOPS hoặc năng lực một node hiện có.

**Ưu điểm:**
- Có thể đơn giản với ứng dụng hoặc database chưa hỗ trợ phân tán tốt.
- Ít thay đổi kiến trúc logic.
- Có thể giảm thời gian triển khai nếu nền tảng cho phép nâng tài nguyên.

**Giới hạn:**
- Có trần phần cứng/dịch vụ.
- Chi phí có thể tăng nhanh ở cấp tài nguyên lớn.
- Vẫn có thể giữ một điểm lỗi đơn.
- Nâng tài nguyên không giải quyết truy vấn kém, lock, index thiếu hoặc thuật toán không hiệu quả.

### 10.2. Mở rộng theo chiều ngang (scale-out)

Thêm instance/node để phân tán workload.

Ví dụ:
- Thêm application workers hoặc web instances sau load balancer.
- Tăng số worker xử lý queue.
- Tách service tích hợp hoặc báo cáo nặng khỏi luồng giao dịch.
- Mở rộng storage/object storage hoặc tầng cache theo khả năng sản phẩm.

**Điều kiện:** thành phần phải hỗ trợ nhiều instance; session, file, cache, queue, job scheduler và cấu hình phải được quản lý phù hợp. Nếu hai instance cùng chạy một scheduler không có cơ chế khóa, có thể xử lý job trùng.

### 10.3. Những thành phần ERP và cách mở rộng

| Thành phần | Nút thắt thường gặp | Hướng đánh giá |
|---|---|---|
| Web/application | CPU, memory, worker, session, request queue | Thêm worker/instance, load balancing, tối ưu request và session. |
| Database | CPU, I/O, lock, connection, query, index | Tối ưu query/index, connection pooling, scale-up, replica cho đọc nếu sản phẩm hỗ trợ. |
| Integration/API | Queue backlog, giới hạn API, timeout, retry | Tăng worker có kiểm soát, rate limit, partition queue, idempotency và giám sát. |
| Batch/scheduler | Job dài, tranh chấp tài nguyên, chạy trùng | Lịch chạy, tách queue/worker, ưu tiên và khóa job. |
| File/object storage | Dung lượng, throughput, số lượng tệp, latency | Storage phù hợp, lifecycle, cache, replication và backup. |
| Reporting/analytics | Truy vấn nặng trên DB giao dịch | Tối ưu truy vấn, snapshot/replica/data warehouse nếu kiến trúc hỗ trợ. |
| Network | Latency giữa chi nhánh, VPN, cloud và hệ thống ngoài | Đo đường truyền, định tuyến, bandwidth và cơ chế chịu lỗi. |

Không phải sản phẩm ERP nào cũng hỗ trợ scale-out mọi thành phần. Phải kiểm tra kiến trúc tham chiếu, hướng dẫn triển khai và giới hạn được nhà sản xuất hỗ trợ; không tự thêm node vào một hệ thống có trạng thái mà không xác minh.

### 10.4. Khả năng mở rộng và chi phí giấy phép

Tăng số instance, core, user, tenant, database hoặc module có thể ảnh hưởng chi phí giấy phép và hợp đồng hỗ trợ. Kiến trúc cần xem đồng thời:

- Giới hạn kỹ thuật của sản phẩm và database.
- Giới hạn gói dịch vụ/edition/tenant.
- Quy tắc tính phí theo user, core, instance, API hoặc dung lượng.
- Điều kiện support khi triển khai HA, DR hoặc custom topology.
- Chi phí môi trường test, staging, DR và backup.

Không đánh giá scale-out chỉ bằng số lượng máy chủ; phải xác nhận phương án đó **được cấp phép và được hỗ trợ**.

## 11. Kiến trúc tham chiếu cho ERP có yêu cầu sẵn sàng cao

Một kiến trúc logic có thể bao gồm:

~~~mermaid
flowchart TB
    U["Người dùng / chi nhánh / thiết bị kho"] --> N["DNS / WAF / Load Balancer"]
    N --> A1["ERP Application Node 1"]
    N --> A2["ERP Application Node 2"]
    A1 --> Q["Queue / Worker Pool"]
    A2 --> Q
    A1 --> DB[("Database primary")]
    A2 --> DB
    Q --> DB
    A1 --> F["Shared / Object File Storage"]
    A2 --> F
    DB --> R["Database replication / standby"]
    F --> FR["File replication / backup"]
    DB --> B["Backup vault"]
    F --> B
    R --> DR["DR environment"]
    FR --> DR
    I["CRM / WMS / Bank / e-Invoice"] <--> G["Integration gateway / API"]
    G <--> A1
    G <--> A2
    M["Monitoring / logs / alerts"] -.-> A1
    M -.-> A2
    M -.-> DB
    M -.-> Q
    M -.-> G
~~~

Sơ đồ là **mô hình khái niệm**, không phải kiến trúc triển khai được bảo đảm cho mọi ERP. Cần xem:

- Load balancer có health check đúng theo **khả năng phục vụ nghiệp vụ** không?
- Hai application node có dùng chung hoặc đồng bộ đúng file/session/cache không?
- Database failover có fencing/quorum hoặc cơ chế tránh split-brain không?
- Queue có bảo đảm xử lý lại và chống trùng không?
- Backup có tách quyền, tách vùng và bảo vệ trước xóa/mã hóa không?
- DR có đủ database, tệp, secrets, cấu hình, DNS, chứng thư, API credentials và quy trình vận hành không?
- Đội trực có giám sát và runbook để quyết định chuyển đổi không?

HA chỉ có ý nghĩa nếu **toàn bộ đường đi trọng yếu** được xem xét. Có hai application node nhưng chỉ một database và một storage không dự phòng thì dịch vụ vẫn có thể ngừng khi thành phần chung lỗi.

## 12. Thiết kế tiêu chí chấp nhận cho availability và scalability

### 12.1. Availability

Một tiêu chí cần nêu:

- Phạm vi dịch vụ/đơn vị đo.
- Service window và kỳ đo.
- Định nghĩa downtime, degraded service và planned maintenance.
- Nguồn đo, vị trí giám sát và tần suất.
- Mục tiêu và loại trừ.
- Cách báo cáo sự cố và tính thời gian.

Ví dụ (giả định):

> Trong cửa sổ phục vụ 24/7 của tháng nghiệm thu, dịch vụ ERP cốt lõi đạt availability tối thiểu 99,9% theo synthetic transaction tạo và truy vấn một giao dịch thử. Bảo trì đã được thông báo trước được xử lý theo quy tắc SLA đã ký; lỗi làm người dùng không thể hoàn thành giao dịch trọng yếu được tính theo định nghĩa downtime trong hợp đồng. Bằng chứng gồm báo cáo monitoring, log sự cố, lịch bảo trì và cách tính kỳ đo.

### 12.2. RTO/RPO

Ví dụ (giả định):

> Với kịch bản mất database primary, đội vận hành khôi phục dịch vụ giao dịch trọng yếu trong không quá 2 giờ kể từ thời điểm tuyên bố sự cố theo quy trình đã duyệt; điểm dữ liệu phục hồi không cũ hơn 15 phút so với thời điểm sự cố. Sau phục hồi, kiểm tra số lượng giao dịch, chứng từ, tệp đính kèm, queue và đối soát với hệ thống liên quan.

Tiêu chí này phải được thử bằng **diễn tập phục hồi** trên môi trường được phép, không thể chỉ suy ra từ tài liệu kiến trúc.

### 12.3. Scalability/capacity

Ví dụ (giả định):

> Hệ thống xử lý 104 người dùng đồng thời và 45 giao dịch nghiệp vụ/phút theo workload mix đã thống nhất trong 60 phút, với p95 các tác vụ trọng yếu trong ngưỡng được duyệt và error rate dưới ngưỡng. Sau khi tăng lên workload dự báo ba năm, hệ thống vẫn đạt tiêu chí đã thống nhất hoặc có phương án mở rộng được thử nghiệm và báo giá.

Nêu rõ “đã scale” nghĩa là thêm tài nguyên nào, thời gian cung cấp, có downtime hay không, cần thay đổi giấy phép không và có phải chạy regression không.

## 13. Thiết kế bộ kiểm thử năng lực

Không có một bài load test duy nhất đủ chứng minh mọi đặc tính. Nên chọn bộ thử phù hợp với rủi ro và kiến trúc.

| Loại kiểm thử | Mục đích | Cách thực hiện |
|---|---|---|
| **Baseline** | Đo hiệu năng trong điều kiện chuẩn để có mốc so sánh. | Workload đại diện, dữ liệu và cấu hình được ghi nhận. |
| **Load test** | Xác nhận hệ thống đáp ứng tải dự kiến. | Tăng đến concurrency/throughput mục tiêu và giữ trong khoảng đã định. |
| **Stress test** | Tìm giới hạn và hành vi khi vượt tải dự kiến. | Tăng tải có kiểm soát đến khi hệ thống suy giảm; quan sát bảo vệ dữ liệu và phục hồi. |
| **Spike test** | Kiểm tra burst tăng đột ngột. | Tăng tải nhanh, ví dụ sau khi mở ca hoặc đồng bộ hàng loạt. |
| **Endurance/soak test** | Tìm rò rỉ tài nguyên, backlog và suy giảm kéo dài. | Giữ workload ổn định trong nhiều giờ hoặc theo kỳ phù hợp. |
| **Failover test** | Kiểm tra chuyển sang thành phần dự phòng. | Mô phỏng mất node/dịch vụ theo kịch bản được phép; xác minh giao dịch và dữ liệu. |
| **Recovery/restore test** | Đo khả năng phục hồi sau mất dữ liệu/dịch vụ. | Khôi phục backup/DR, đo RTO/RPO và kiểm tra tính nhất quán. |
| **Batch contention test** | Kiểm tra job nền ảnh hưởng giao dịch trực tuyến ra sao. | Chạy batch đồng thời với workload người dùng. |

### 13.1. Chuẩn bị môi trường kiểm thử

Trước khi chạy:

- Cấu hình phần cứng/cloud, version ERP, database, module, extension và tham số phải gần với production dự kiến hoặc ghi rõ sai khác.
- Dữ liệu có quy mô và phân bố đại diện: số bản ghi, index, quan hệ, file và lịch sử.
- Workload mix mô tả thao tác thực, think time, concurrency và batch.
- Tài khoản test đại diện các role; không dùng tài khoản admin cho mọi giao dịch.
- Kết nối tích hợp được mô phỏng hoặc dùng sandbox có kiểm soát; không gửi giao dịch thật.
- Có monitoring CPU, memory, DB, I/O, network, worker, queue, error và application logs.
- Xác định cách dừng bài test an toàn, người chịu trách nhiệm và bảo vệ dữ liệu test.

Kết quả load test trên môi trường nhỏ hơn production không thể ngoại suy tuyến tính một cách chắc chắn. Nếu khác cấu hình, phải nêu hạn chế và kế hoạch kiểm chứng lại.

### 13.2. Workload mix mẫu

| Nhóm thao tác | Tỷ trọng giả định | Kịch bản |
|---|---:|---|
| Tra cứu đơn hàng/tồn kho | 35% | Tìm theo mã, xem chi tiết, lọc theo kho/chi nhánh. |
| Tạo/cập nhật đơn bán | 20% | Tạo đơn nhiều dòng, kiểm tra tín dụng và xác nhận. |
| Nhận/xuất kho | 20% | Quét mã, xác nhận số lượng, cập nhật trạng thái. |
| Mua hàng/phê duyệt | 10% | Tạo yêu cầu, gửi duyệt và xử lý ngoại lệ. |
| Kế toán/báo cáo | 10% | Tra cứu công nợ, báo cáo và hạch toán mẫu. |
| API/tác vụ nền | 5% | Đồng bộ đơn và trạng thái từ hệ thống ngoài. |

Tỷ trọng chỉ minh họa. Cần lấy số liệu thực tế, không để một nhóm thao tác nhẹ chiếm gần hết workload khiến kết quả trông tốt nhưng giao dịch ghi dữ liệu trọng yếu chưa được thử.

## 14. Xác định bottleneck và đọc kết quả

Khi test không đạt, không nên kết luận ngay “thiếu CPU”. Xem mối liên hệ giữa response time, throughput, error rate và tài nguyên:

| Dấu hiệu | Nguyên nhân có thể | Bước điều tra |
|---|---|---|
| CPU application cao, queue request tăng | Nhiều worker bận, xử lý đồng bộ nặng, code chậm | Profile request, kiểm tra worker/concurrency và tác vụ nặng. |
| CPU DB thấp nhưng response time cao | I/O, lock, network, query plan hoặc chờ connection | Xem query latency, wait events, lock, IOPS và pool. |
| Database connections cạn | Pool cấu hình sai, session kéo dài hoặc ứng dụng tạo quá nhiều kết nối | Kiểm tra connection lifecycle, pool, timeout và số worker. |
| Queue backlog tăng liên tục | Worker thiếu, job chậm hoặc upstream gửi quá nhanh | Đo arrival/completion rate, tuổi job, retry và giới hạn tốc độ. |
| Latency tăng vào cuối ngày | Batch, backup, report hoặc khóa sổ tranh tài nguyên | Chạy thử cùng lịch batch, xem I/O và lock. |
| Error rate tăng khi spike | Không đủ headroom, timeout, rate limit hoặc queue quá tải | Quan sát hành vi suy giảm, back-pressure và khả năng phục hồi. |
| Tồn kho/đơn bị lệch dù throughput cao | Giao dịch lặp, xử lý không idempotent hoặc lỗi nhất quán | Đối soát nghiệp vụ, message ID và trạng thái hai hệ thống. |

### 14.1. Hiệu năng không được đánh đổi tính đúng đắn

Một bài test chỉ đo thời gian phản hồi có thể báo PASS dù hệ thống tạo đơn trùng hoặc bỏ mất thông điệp. Cần kiểm tra sau tải:

- Số giao dịch nhận vào so với số giao dịch hoàn tất.
- Số lượng, giá trị và trạng thái chứng từ.
- Tác vụ lỗi, retry và queue còn tồn.
- Không có dữ liệu trùng hoặc sai liên kết.
- Báo cáo và số dư đối soát được.
- Người dùng có thể tiếp tục làm việc sau khi tải giảm.

## 15. Kế hoạch vận hành và giám sát

Yêu cầu kiến trúc phải được chuyển thành cách vận hành thực tế.

### 15.1. Giám sát tối thiểu

| Lớp | Chỉ số cần theo dõi |
|---|---|
| Người dùng/dịch vụ | Availability, synthetic transaction, p50/p95, error rate. |
| Application | CPU, memory, worker busy, request queue, exception, restart. |
| Database | CPU, memory, connection, lock, query latency, I/O, replication lag, growth. |
| Integration | Message throughput, queue depth/age, retry, dead-letter, ACK nghiệp vụ. |
| Storage | Dung lượng, IOPS/latency, file errors, backup success, retention. |
| Network | Latency, packet loss, bandwidth, VPN/connection health. |
| Batch/scheduler | Thời gian chạy, job lỗi, backlog, tác động đến giao dịch trực tuyến. |
| Backup/DR | Backup age, checksum, replication lag, lần restore gần nhất, kết quả diễn tập. |

Cảnh báo phải có ngưỡng, owner, kênh nhận, thời gian phản hồi và quy trình leo thang. Không tạo hàng trăm cảnh báo mà không có người theo dõi; ưu tiên tín hiệu có thể dẫn đến hành động cụ thể.

### 15.2. Runbook và trách nhiệm

Runbook nên mô tả:

- Cách nhận diện sự cố và xác định phạm vi ảnh hưởng.
- Người có quyền tuyên bố incident/DR.
- Cách chuyển đổi/failover và điều kiện dừng.
- Kiểm tra dữ liệu, queue, file và tích hợp sau phục hồi.
- Thông báo tới người dùng và đơn vị liên quan.
- Phương án xử lý giao dịch đang mở hoặc trạng thái chưa rõ.
- Cách quay về hệ thống chính khi DR kết thúc.
- Người phê duyệt, bằng chứng và báo cáo sau sự cố.

Đội vận hành cần được tham gia thiết kế và diễn tập trước go-live. Một kiến trúc chỉ có sơ đồ mà không có người trực, quyền truy cập và runbook chưa phải giải pháp sẵn sàng.

## 16. Nhà cung cấp, hợp đồng và trách nhiệm dịch vụ

Nếu ERP là SaaS hoặc dịch vụ cloud, cần phân biệt phần nhà cung cấp chịu trách nhiệm với phần doanh nghiệp phải quản trị:

- Nhà cung cấp đảm bảo những lớp nào: nền tảng, ứng dụng, database, backup, DR hay tích hợp?
- Availability được đo cho toàn dịch vụ hay từng thành phần?
- Planned maintenance, vùng dịch vụ, loại trừ và cách tính credit/biện pháp khắc phục ra sao?
- Có công bố giới hạn API, concurrency, dung lượng, storage, batch và tốc độ xử lý không?
- Có cơ chế export dữ liệu, backup độc lập và thời gian cung cấp khi chấm dứt dịch vụ không?
- Ai chịu trách nhiệm xử lý sự cố khi lỗi nằm ở ERP, nhà mạng, WMS hoặc connector của đối tác?
- Có quyền thực hiện kiểm thử tải, bảo mật và DR trong phạm vi môi trường được phép không?

SLA của một thành phần cloud **không tự động bằng SLA end-to-end của quy trình ERP**. Nếu một giao dịch cần ERP, API gateway, WMS và dịch vụ hóa đơn, mức sẵn sàng toàn luồng phụ thuộc các thành phần và cơ chế dự phòng/khôi phục giữa chúng.

### 16.1. Đánh giá availability của chuỗi phụ thuộc

Nếu một giao dịch bắt buộc đi qua nhiều dịch vụ độc lập theo kiểu nối tiếp, availability đầu-cuối có thể thấp hơn availability của từng dịch vụ. Trong giả định độc lập và không có phương án dự phòng, nếu ba thành phần đều có availability 99,9%:

\[
A_{\text{end-to-end}}=0,999\times0,999\times0,999\approx99,7003\%
\]

Đây chỉ là **mô hình minh họa đơn giản**. Trong thực tế, sự cố có thể tương quan; có cache, queue, retry, graceful degradation hoặc đường đi dự phòng. Vì vậy cần đánh giá theo kiến trúc và đo end-to-end thay vì cộng hoặc lấy trung bình các SLA.

## 17. Bài tập thực hành: chuyển nhu cầu thành yêu cầu năng lực và phục hồi

### Đề bài

Một doanh nghiệp phân phối giả định triển khai ERP cho 4 chi nhánh với dữ liệu:

- **240 tài khoản** được cấp.
- Peak dự kiến **104 người dùng đồng thời**.
- Workload peak **45 giao dịch nghiệp vụ/phút**.
- Dự báo giao dịch tăng **20% mỗi năm**.
- Doanh nghiệp muốn hệ thống phục vụ liên tục 24/7; trong tháng 30 ngày, mục tiêu availability đang được xem xét là **99,9%**.
- Chủ quy trình tạm đề xuất **RTO 2 giờ** và **RPO 15 phút** cho giao dịch bán hàng/kho; các chỉ tiêu này chưa được ban điều hành phê duyệt.
- Một lần trong tháng có batch đồng bộ và báo cáo cuối kỳ chạy cùng giờ cao điểm.

**Yêu cầu:**

1. Phân biệt số tài khoản, concurrency và throughput của tình huống.
2. Tính số giao dịch/giờ ở tải peak và tải/phút dự báo sau 3 năm theo tăng trưởng kép.
3. Tính downtime tối đa theo availability 99,9% trong tháng 30 ngày.
4. Nêu ít nhất **năm thành phần/điều kiện** cần kiểm tra khi thiết kế HA/DR cho ERP.
5. Đề xuất ít nhất **sáu tiêu chí kiểm thử** gồm load, batch contention, spike, failover, restore và đối soát dữ liệu.
6. Nêu những quyết định nào phải được chủ quy trình/ban điều hành phê duyệt trước khi coi RTO/RPO và availability là cam kết.

### Tự đối chiếu

1. **240** là số tài khoản được cấp; **104** là concurrency peak dự kiến; **45 giao dịch/phút** là throughput nghiệp vụ mục tiêu theo workload mix. Ba con số mô tả các khía cạnh khác nhau.
2. Peak theo giờ:

\[
45\times60=2.700\ \text{giao dịch/giờ}
\]

Tải dự báo sau ba năm:

\[
45\times1,2^3=77,76\approx78\ \text{giao dịch/phút}
\]

Đây là dự báo theo giả định tăng trưởng kép, chưa bao gồm burst và thay đổi cơ cấu giao dịch.

3. Thời gian một tháng 30 ngày:

\[
30\times24\times60=43.200\ \text{phút}
\]

Downtime cho phép ở mức 99,9%:

\[
43.200\times(1-0,999)=43,2\ \text{phút}
\]

Tương đương **43 phút 12 giây** trong tháng giả định, theo định nghĩa service window và loại trừ của SLA.

4. Các điều kiện HA/DR cần xem xét có thể gồm: application nodes/load balancer; database primary/standby và cơ chế failover tránh split-brain; storage và file attachments; backup độc lập/immutable; queue và trạng thái tích hợp; secrets/configuration; DNS/network; giám sát, runbook và đội vận hành. Cần kiểm tra cả giao dịch đầu-cuối sau chuyển đổi.
5. Bộ test có thể gồm:
   - Load test ở 104 concurrent và 45 giao dịch/phút với workload mix đại diện.
   - Soak test trong khoảng thời gian đủ dài để phát hiện rò rỉ/buildup queue.
   - Batch contention khi đồng bộ và báo cáo chạy cùng giờ cao điểm.
   - Spike test khi nhiều chi nhánh gửi giao dịch cùng lúc.
   - Failover test khi mất một application node hoặc database primary trong môi trường được phép.
   - Restore/DR test để đo RTO/RPO và kiểm tra file, queue, quyền, cấu hình.
   - Đối soát số giao dịch, số lượng tồn, chứng từ và trạng thái sau test.
6. Ban điều hành/chủ quy trình cần xác nhận thời gian hoạt động thật sự cần thiết, tác động khi ngừng, RTO/RPO theo từng nhóm nghiệp vụ, cửa sổ bảo trì, mức mất dữ liệu chấp nhận được, phạm vi SLA và chi phí đầu tư. IT/kiến trúc cần xác nhận phương án kỹ thuật, nhà cung cấp cần xác nhận giới hạn/hợp đồng, đội vận hành phải diễn tập để chứng minh tính khả thi.

## 18. Checklist xác nhận yêu cầu tải, availability và scalability

1. **Workload:** có số liệu theo vai trò, concurrency, giao dịch, batch, API và thời điểm cao điểm chưa?
2. **Nguồn số liệu:** phân biệt dữ liệu đo thực tế, ước lượng và giả định; có người xác nhận không?
3. **Hiệu năng:** tác vụ, percentile, throughput, error rate, môi trường và phương pháp đo có rõ không?
4. **Peak/burst:** đã kiểm tra mùa vụ, cuối kỳ, đồng bộ hàng loạt và backlog phục hồi chưa?
5. **Dung lượng:** database, index, file, log, backup, archive và vùng DR đã được tính chưa?
6. **Availability:** service window, downtime, degraded service, planned maintenance và cách đo đã thống nhất chưa?
7. **RTO/RPO:** có phân loại theo nghiệp vụ, định nghĩa điểm bắt đầu và phạm vi dữ liệu chưa?
8. **HA/DR:** có phân tích điểm lỗi đơn, phụ thuộc database/storage/network/queue và đường đi tích hợp không?
9. **Scalability:** thành phần nào scale-up/out được, giới hạn sản phẩm và giấy phép ra sao?
10. **Kiểm thử:** có baseline, load, stress, spike, endurance, batch contention, failover và restore phù hợp không?
11. **Tính đúng đắn:** sau test có đối soát giao dịch, dữ liệu, tệp và trạng thái tích hợp không?
12. **Giám sát:** mỗi chỉ số có ngưỡng, owner, cảnh báo, runbook và thời gian phản hồi không?
13. **Nhà cung cấp:** SLA, loại trừ, trách nhiệm, quota, hỗ trợ DR và quyền kiểm thử đã rõ chưa?
14. **Nghiệm thu:** ngưỡng nào được phê duyệt, ai ký, bằng chứng nào được lưu và rủi ro còn lại được chấp nhận ở cấp nào?

## Ghi nhớ

Yêu cầu về **tải** phải mô tả workload, concurrency, throughput, dữ liệu và peak; yêu cầu về **tính sẵn sàng** phải định nghĩa dịch vụ, cửa sổ đo và downtime; yêu cầu về **khả năng mở rộng** phải chỉ ra thành phần, giới hạn và cách tăng năng lực. RTO/RPO, backup, HA và DR cần được thiết kế theo tác động nghiệp vụ và **được thử phục hồi thực tế**. Với ERP, không chỉ đo máy chủ có hoạt động hay màn hình có mở; phải xác nhận giao dịch đầu-cuối đúng, không mất/trùng dữ liệu, tích hợp được đối soát và đội vận hành có thể giám sát, phục hồi. Các tiêu chí phải liên kết với kiến trúc, hợp đồng nhà cung cấp, kiểm thử, cutover và nghiệm thu để hệ thống đáp ứng nhu cầu hiện tại lẫn tăng trưởng tương lai.
