# Hiệu năng báo cáo vào giờ cao điểm hoặc cuối kỳ

## 1. Mục tiêu và bối cảnh

Trong **ERP_IMPLEMENTATION**, báo cáo là một phần của quy trình vận hành và kiểm soát: nhân viên kho cần xem tồn khả dụng, bán hàng theo dõi đơn và công nợ, kế toán kiểm tra sổ phụ và báo cáo cuối kỳ, ban quản lý xem doanh thu và dòng tiền. Những báo cáo này thường dùng chung cơ sở dữ liệu, dịch vụ ứng dụng, bộ lập lịch, kho dữ liệu và hạ tầng với các giao dịch đang phát sinh.

Vào giờ cao điểm hoặc cuối kỳ, số người dùng đồng thời, số giao dịch, khối lượng dữ liệu và số báo cáo chạy cùng lúc đều tăng. Một truy vấn vốn phản hồi nhanh có thể chậm khi nhiều người cùng lọc theo pháp nhân, kỳ, kho hoặc đối tác. Báo cáo cuối tháng có thể quét dữ liệu nhiều năm, tính lại số dư và kết hợp nhiều phân hệ đúng lúc các tác vụ khóa sổ, phân bổ, định giá tồn kho và đồng bộ dữ liệu cũng đang chạy. Nếu chỉ tăng CPU hoặc RAM mà chưa xác định nguyên nhân, chi phí có thể tăng nhưng thời gian phản hồi vẫn không cải thiện.

Bài học này hướng dẫn xác định yêu cầu và cải thiện **hiệu năng báo cáo vào giờ cao điểm hoặc cuối kỳ** mà vẫn bảo toàn độ chính xác, tính nhất quán, quyền truy cập và khả năng truy vết. Trọng tâm là đo tải thực tế, phân loại mức quan trọng, tìm điểm nghẽn, chọn giải pháp phù hợp và nghiệm thu bằng dữ liệu đại diện.

Sau bài học, người học có thể:

- Thu thập yêu cầu về thời gian phản hồi, độ mới dữ liệu, khối lượng và số người dùng đồng thời.
- Phân loại báo cáo vận hành, quản trị, phân tích và báo cáo kiểm soát cuối kỳ.
- Đo p50, p95, p99, throughput, concurrency, queue time và resource utilization.
- Phân biệt bottleneck ở ứng dụng, truy vấn, cơ sở dữ liệu, tích hợp, ETL và hạ tầng.
- Tối ưu truy vấn, chỉ mục, phân vùng, tổng hợp và cache có kiểm soát.
- Quyết định khi nào dùng read replica, reporting database, data warehouse hoặc báo cáo chạy nền.
- Quản lý workload và lịch chạy để giảm tranh chấp tài nguyên trong kỳ đóng sổ.
- Bảo đảm báo cáo không đọc dữ liệu sai kỳ, thiếu giao dịch hoặc vượt quyền.
- Thiết kế kiểm thử tải, tiêu chí nghiệm thu, cảnh báo và runbook vận hành.

## 2. Hiệu năng báo cáo là yêu cầu nghiệp vụ

Một báo cáo nhanh nhưng dữ liệu cũ, thiếu dòng hoặc sai quyền vẫn không đạt yêu cầu. Vì vậy, hiệu năng cần được mô tả cùng với tính đúng đắn và độ mới của dữ liệu.

Mỗi báo cáo nên có một **report requirement** tối thiểu gồm:

| Thuộc tính | Câu hỏi cần chốt |
| --- | --- |
| Mục đích nghiệp vụ | Người dùng cần ra quyết định hoặc hoàn tất bước nào? |
| Người dùng/đối tượng | Ai sử dụng, theo vai trò, pháp nhân, đơn vị, kho hay vùng nào? |
| Trigger/frequency | Chạy khi mở màn hình, theo lịch, theo sự kiện hay theo yêu cầu? |
| Response time | Người dùng cần nhận kết quả trong bao lâu? |
| Data freshness | Dữ liệu phải cập nhật tới thời điểm nào? Có chấp nhận trễ không? |
| Volume | Số dòng, số kỳ, số pháp nhân và độ dài lịch sử? |
| Concurrency | Bao nhiêu người hoặc tác vụ chạy đồng thời ở giờ cao điểm? |
| Output | Bảng, dashboard, PDF, Excel, file gửi đối tác hay API? |
| Correctness | Quy tắc tổng hợp, kỳ, trạng thái, tiền tệ và làm tròn nào áp dụng? |
| Security | Có lọc theo vai trò, pháp nhân, cost center hoặc dữ liệu nhạy cảm không? |
| Failure behavior | Nếu quá tải hoặc nguồn dữ liệu chưa sẵn sàng thì xử lý ra sao? |
| Owner | Ai sở hữu định nghĩa nghiệp vụ, dữ liệu và SLA? |

Không nên ghi chung “báo cáo phải nhanh”. Cần mô tả theo hành vi người dùng, ví dụ: “Bảng tồn khả dụng theo kho phải hiển thị số liệu đủ mới để nhân viên xác nhận đơn; nếu dữ liệu WMS chưa đồng bộ, màn hình phải thể hiện thời điểm cập nhật gần nhất”. Cách mô tả này xác định cả thời gian phản hồi và giới hạn độ mới.

## 3. Phân loại báo cáo theo mức độ ưu tiên

Không phải mọi báo cáo đều cần cùng một SLA. Cần phân loại để dành tài nguyên cho tác vụ có ảnh hưởng lớn nhất.

| Nhóm báo cáo | Ví dụ | Đặc tính thường gặp | Cách phục vụ phù hợp |
| --- | --- | --- | --- |
| **Operational / interactive** | Tồn khả dụng, trạng thái đơn, công nợ theo đối tác | Cần phản hồi nhanh, phạm vi hẹp, người dùng thao tác liên tục | Truy vấn tối ưu, cache ngắn nếu cho phép, API/query service |
| **Management dashboard** | Doanh thu, đơn hàng, tồn theo vùng | Nhiều người xem, dữ liệu có thể trễ một khoảng đã thống nhất | Aggregate, cache, reporting store |
| **Analytical / ad hoc** | Phân tích xu hướng nhiều năm, drill-down | Truy vấn linh hoạt, quét dữ liệu lớn, thời gian có thể dài hơn | Data warehouse/lakehouse, query engine, job nền |
| **Period-end / control** | Trial balance, AR/AP aging, inventory valuation, fixed assets | Đòi hỏi đúng kỳ, đầy đủ, có thể chạy lâu và cần bằng chứng | Snapshot có kiểm soát, batch/report job, đối soát và sign-off |
| **Regulatory / statutory** | Báo cáo thuế, báo cáo theo biểu mẫu pháp định | Có quy tắc và thời điểm chốt cụ thể | Bộ dữ liệu được kiểm soát, version định nghĩa, kiểm tra và phê duyệt |

### 3.1. Định nghĩa mức ưu tiên

Có thể dùng các mức tham khảo:

- **P1 – vận hành trọng yếu:** chậm làm dừng giao dịch hoặc ảnh hưởng quyết định ngay tại điểm làm việc.
- **P2 – quản trị quan trọng:** cần trong ca làm việc hoặc cuộc họp, có thể chấp nhận hàng đợi ngắn.
- **P3 – phân tích:** có thể chạy nền hoặc theo lịch; người dùng cần biết thời gian dự kiến.
- **P4 – lịch sử/ít dùng:** ưu tiên tài nguyên thấp hơn hoặc chạy ngoài giờ.

Báo cáo cuối kỳ không mặc nhiên luôn P1. Một số báo cáo cần hoàn tất trước deadline đóng sổ, nhưng có thể chạy theo job có thứ tự và SLA riêng. Ngược lại, báo cáo tồn khả dụng trong giờ xuất hàng có thể P1 dù chỉ hiển thị vài cột.

## 4. Xây dựng SLA/SLO có thể đo được

### 4.1. Tách các thành phần thời gian

Thời gian người dùng cảm nhận không chỉ là thời gian SQL chạy. Nên đo:

~~~~text
End-to-end report time
= queue wait
+ application processing
+ database execution
+ data transfer
+ rendering/export
~~~~

Nếu báo cáo chạy nền, thêm thời gian chờ scheduler và thời gian từ lúc hoàn tất đến khi người dùng nhận được thông báo. Một SQL mất 2 giây nhưng chờ hàng đợi 40 giây vẫn là báo cáo chậm đối với người dùng.

### 4.2. Dùng percentile thay vì chỉ dùng trung bình

- **p50:** thời gian của yêu cầu ở giữa phân bố.
- **p95:** 95% yêu cầu hoàn thành trong hoặc bằng thời gian này.
- **p99:** phản ánh nhóm yêu cầu chậm nhất, hữu ích khi có tail latency.
- **Maximum:** cần xem để tìm sự cố ngoại lệ, nhưng dễ bị chi phối bởi một lần lỗi.

Trung bình có thể che giấu việc một nhóm người dùng thường xuyên chờ rất lâu. SLA/SLO nên quy định percentile, khoảng đo, phạm vi báo cáo và điều kiện tải.

### 4.3. Ví dụ mục tiêu minh họa

Các con số dưới đây chỉ là ví dụ để minh họa cách viết yêu cầu; dự án phải xác nhận bằng baseline, năng lực hệ thống và nhu cầu thực tế.

| Nhóm | SLO minh họa | Độ mới dữ liệu minh họa |
| --- | --- | --- |
| P1 interactive | p95 ≤ 3 giây ở tải thiết kế | Dữ liệu giao dịch hiện tại hoặc watermark được công bố |
| P2 dashboard | p95 ≤ 8 giây | Trễ không quá 5 phút nếu nghiệp vụ cho phép |
| P3 analytical job | Hoàn tất trong cửa sổ đã đặt, ví dụ 30 phút | Snapshot/watermark của lần chạy |
| P4 archive | Hoàn tất theo lịch hoặc thời gian dự kiến được thông báo | Theo thời điểm archive |

Không áp dụng một ngưỡng cho mọi hệ thống. Báo cáo kiểm toán hoặc cuối kỳ có thể cần thời gian dài hơn nhưng phải hoàn tất trước deadline, đúng snapshot và có khả năng tái lập. Một dashboard có thể nhanh nhưng vẫn không đạt nếu dữ liệu trễ hơn mức nghiệp vụ cho phép.

### 4.4. Ghi rõ điều kiện nghiệm thu

SLO phải gắn với:

- Môi trường và cấu hình kiểm thử.
- Số người dùng đồng thời.
- Phân bố bộ lọc và kích thước kết quả.
- Khối lượng dữ liệu và thời gian lịch sử.
- Cache nóng/lạnh.
- Các batch hoặc tác vụ chạy đồng thời.
- Độ mới dữ liệu và thời gian cập nhật.
- Tiêu chí đúng số liệu và quyền truy cập.

## 5. Đo workload giờ cao điểm và cuối kỳ

Trước khi tối ưu, phải hiểu hệ thống thực sự làm gì. Không chỉ lấy một truy vấn chạy riêng lẻ trong môi trường rảnh để đại diện cho tải production.

### 5.1. Thu thập workload profile

Theo từng báo cáo, ghi nhận:

- Số lượt chạy theo phút/giờ/ngày.
- Số người dùng đồng thời và số session.
- Thời gian chạy p50/p95/p99.
- Số dòng đọc, trả về và xuất file.
- Kích thước dữ liệu, số kỳ, số pháp nhân, kho và đối tác.
- Bộ lọc thường dùng và tổ hợp lọc tốn tài nguyên.
- Tần suất refresh dashboard.
- Thời gian ETL, interface và job cuối kỳ.
- Tỷ lệ timeout, lỗi, retry và yêu cầu bị hủy.

Cần lấy mẫu trong nhiều khung giờ: đầu ca, giờ cao điểm, cuối ngày, ngày cuối tháng và thời điểm chạy các tác vụ đóng sổ. Nếu chỉ đo vào buổi trưa ít tải, kết quả có thể không đại diện.

### 5.2. Xác định peak window

Peak window là khoảng thời gian có tải cao hoặc mức cạnh tranh tài nguyên cao. Có thể khác nhau theo nghiệp vụ:

- Buổi sáng khi nhân viên bán hàng và kho bắt đầu xử lý đơn.
- Cuối ca khi WMS gửi movement và Finance đối chiếu.
- Cuối tháng khi nhiều pháp nhân chạy trial balance, aging, định giá tồn kho và phân bổ.
- Ngày đầu tháng khi người dùng xem dashboard và báo cáo quản trị.
- Thời điểm chạy đồng thời backup, ETL, interface hoặc data refresh.

Không nên giả định peak chỉ là số người dùng cao nhất. Một job định giá tồn kho hoặc refresh dashboard toàn bộ pháp nhân có thể tạo I/O lớn dù ít người dùng trực tiếp.

### 5.3. Workload mix

Một bài test thực tế nên phối hợp nhiều kiểu tải:

- Người dùng mở báo cáo và đổi filter liên tục.
- Dashboard tự refresh theo lịch.
- Người dùng xuất Excel/PDF.
- Job cuối ngày hoặc cuối kỳ đang chạy.
- ETL và đồng bộ dữ liệu nguồn.
- Truy vấn ad hoc của quản lý hoặc chuyên viên phân tích.

Nếu chỉ chạy một loại truy vấn giống nhau, hệ thống có thể đạt kết quả đẹp nhưng vẫn nghẽn khi workload hỗn hợp.

## 6. Các chỉ số hiệu năng cần theo dõi

| Nhóm | Chỉ số | Câu hỏi chẩn đoán |
| --- | --- | --- |
| User experience | p50/p95/p99, timeout, error rate | Người dùng phải chờ bao lâu? |
| Throughput | Reports/minute, rows/sec, jobs/hour | Hệ thống xử lý được bao nhiêu yêu cầu? |
| Concurrency | Active sessions, running queries, queue depth | Bao nhiêu yêu cầu cùng tranh tài nguyên? |
| Database | CPU, memory, IOPS, read/write latency, locks, waits | Nghẽn CPU, bộ nhớ, I/O hay khóa? |
| Query | Execution time, logical reads, scans, spills, plan changes | Truy vấn đọc quá nhiều hoặc dùng plan kém? |
| Application | Thread pool, connection pool, heap, GC, worker queue | Yêu cầu chờ trước khi tới database? |
| Integration/ETL | Lag, throughput, rejected records, watermark age | Dữ liệu tới chậm hoặc refresh đang cạnh tranh? |
| Cache | Hit ratio, miss, eviction, stale response | Cache có giúp giảm tải và vẫn đúng hạn dữ liệu? |
| Output | Rows returned, render time, export size | Chậm ở truy vấn hay dựng file? |
| Data freshness | Source watermark, last successful refresh | Báo cáo nhanh nhưng dữ liệu có đủ mới? |

### 6.1. Đọc chỉ số cùng nhau

- CPU cao, logical reads cao và query time tăng thường gợi ý truy vấn quét hoặc tính toán quá nhiều.
- I/O latency cao cùng nhiều physical reads có thể chỉ ra dữ liệu không nằm trong bộ nhớ hoặc storage bị tranh chấp.
- Database execution thấp nhưng end-to-end cao có thể do queue, connection pool, ứng dụng hoặc render/export.
- Queue depth tăng liên tục cho thấy tốc độ đến cao hơn tốc độ xử lý.
- p50 ổn định nhưng p99 tăng mạnh có thể do lock, một số filter rất rộng, plan khác biệt hoặc tác vụ nền.
- Cache hit ratio cao không chứng minh dữ liệu đúng hoặc không quá cũ; cần đo freshness và invalidation.

Không kết luận nguyên nhân chỉ từ một chỉ số. Ghép timestamp, trace ID, query plan và workload tại cùng thời điểm.

## 7. Phân tích điểm nghẽn từ đầu đến cuối

Một báo cáo thường đi qua nhiều lớp. Cần xác định lớp nào chiếm phần lớn thời gian và lớp nào tạo hàng đợi.

### 7.1. Application/API layer

Kiểm tra:

- Thread/worker pool có bị cạn không.
- Connection pool có chờ cấp kết nối không.
- Có truy vấn N+1 khi render từng dòng không.
- Ứng dụng có tải toàn bộ kết quả vào bộ nhớ rồi mới phân trang không.
- Có chuyển đổi định dạng hoặc tính toán lặp ở tầng ứng dụng không.
- Có gọi API ngoài theo từng dòng báo cáo không.
- Có timeout hoặc retry khuếch đại tải khi dịch vụ đích chậm không.

### 7.2. Database layer

Kiểm tra:

- Execution plan thực tế.
- Table/index scan và số dòng ước lượng so với thực tế.
- Logical/physical reads.
- Join order, join type và cardinality.
- Sort/hash có spill ra đĩa không.
- Lock wait, deadlock và transaction kéo dài.
- Statistics có lỗi thời không.
- Parameter-sensitive plan hoặc plan regression.
- I/O, temp space, memory grant và CPU.

### 7.3. Data pipeline layer

Kiểm tra:

- ETL/ELT có chạy trễ hoặc bị backlog không.
- Refresh aggregate có trùng với peak interactive không.
- Watermark có bỏ sót giao dịch đến muộn không.
- Có full refresh trong khi incremental đủ dùng không.
- Một nguồn lỗi có làm báo cáo trộn dữ liệu cũ/mới không.
- Job có retry toàn bộ sau lỗi một phần không.

### 7.4. Output/rendering layer

Báo cáo có thể truy vấn nhanh nhưng xuất Excel/PDF chậm do hàng trăm nghìn dòng, nhiều công thức, biểu đồ hoặc định dạng. Cần đo riêng thời gian lấy dữ liệu, dựng nội dung, nén và tải file. Với kết quả rất lớn, nên tạo job nền và thông báo khi file sẵn sàng thay vì giữ request tương tác mở.

## 8. Chọn chiến lược phục vụ báo cáo

Không phải báo cáo nào cũng nên truy vấn trực tiếp cơ sở dữ liệu giao dịch. Lựa chọn cần xét độ mới, mức quan trọng, khối lượng và khả năng chấp nhận trễ.

| Chiến lược | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| Query trực tiếp trên ERP | Báo cáo hẹp, dữ liệu cần mới, truy vấn đã tối ưu | Giới hạn phạm vi và tránh quét lớn trên OLTP |
| Read replica | Cần tách một phần tải đọc khỏi primary | Có replication lag; không dùng số liệu chưa đồng bộ cho quyết định chốt |
| Reporting database | Nhiều báo cáo lặp lại, cần mô hình đọc riêng | Phải quản lý refresh, schema và quyền |
| Data warehouse | Phân tích đa kỳ, đa pháp nhân, dữ liệu từ nhiều hệ thống | Có độ trễ ETL và định nghĩa metric cần thống nhất |
| Materialized view/aggregate | Dashboard lặp lại cùng phép tổng hợp | Phải refresh/invalidate và đối soát |
| Background report job | Kết quả lớn hoặc xử lý lâu | Có queue, trạng thái job, retry và thông báo |
| Cache | Nhiều yêu cầu giống nhau, dữ liệu chấp nhận độ trễ | Cần TTL, invalidation, scope theo quyền và freshness |

### 8.1. Không chuyển mọi báo cáo sang kho dữ liệu

Báo cáo tồn khả dụng dùng để quyết định có thể xuất hàng thường cần dữ liệu mới hơn dashboard doanh thu tháng. Nếu dùng snapshot cũ mà không hiển thị watermark, người dùng có thể ra quyết định sai. Ngược lại, báo cáo xu hướng nhiều năm không nên quét trực tiếp các bảng giao dịch trên ERP trong giờ cao điểm nếu có thể dùng warehouse đã được đối soát.

### 8.2. Tách workload theo mức ưu tiên

Có thể dùng các pool/queue riêng:

- Interactive P1: giới hạn truy vấn và ưu tiên worker.
- Dashboard P2: cache hoặc aggregate, giới hạn refresh.
- Analytical P3: queue riêng, chạy nền, giới hạn concurrency.
- Period-end P1/P2: cửa sổ và tài nguyên được lập lịch trước.
- Archive P4: chạy ngoài giờ hoặc mức ưu tiên thấp.

Tách queue giúp kiểm soát fairness, nhưng không tạo thêm năng lực vật lý. Cần đặt quota để workload phân tích không chiếm hết CPU, memory, I/O hoặc connection của ERP.
## 9. Tối ưu truy vấn và mô hình dữ liệu

Tối ưu cần dựa trên execution plan và truy vấn thực tế. Không thêm index, cache hoặc phần cứng theo cảm tính.

### 9.1. Giảm lượng dữ liệu phải đọc

- Chỉ chọn các cột cần thiết; tránh lấy toàn bộ trường của bảng.
- Bắt buộc hoặc khuyến nghị bộ lọc phạm vi hợp lý như pháp nhân, kỳ, kho hoặc trạng thái.
- Dùng pagination/keyset pagination cho danh sách dài.
- Đẩy phép lọc và tổng hợp phù hợp xuống database thay vì tải hàng triệu dòng về ứng dụng.
- Tránh gọi một truy vấn riêng cho từng dòng kết quả.
- Giới hạn khoảng thời gian mặc định; cho phép mở rộng lịch sử qua job nếu cần.
- Tránh join các bảng chi tiết không cần thiết chỉ để lấy một thuộc tính mô tả.

Một báo cáo aging có thể tổng hợp theo đối tác và bucket ngày quá hạn trước, sau đó mới tải chi tiết khi người dùng drill-down. Điều này giảm số dòng truyền qua mạng và render.

### 9.2. Viết điều kiện lọc có thể dùng index

Điều kiện lọc nên cho phép database tìm kiếm theo index khi phù hợp. Tránh bọc cột được index trong hàm hoặc ép kiểu không cần thiết ở phía điều kiện, vì có thể làm mất khả năng index seek. Chuẩn hóa kiểu dữ liệu tham số và tránh so sánh khác kiểu.

Ví dụ khái niệm:

~~~~sql
-- Kém thuận lợi cho index trên posting_date nếu phải áp hàm lên cột
WHERE YEAR(posting_date) = 2026
  AND MONTH(posting_date) = 6

-- Thường thuận lợi hơn cho index range scan
WHERE posting_date >= '2026-06-01'
  AND posting_date <  '2026-07-01'
~~~~

Cú pháp ngày, timezone và kiểu tham số phải phù hợp nền tảng thực tế. Với cột timestamp, xác định rõ biên đầu/cuối và timezone của kỳ.

### 9.3. Index đúng theo workload

Index có thể giảm reads nhưng làm tăng chi phí ghi, dung lượng và bảo trì. Khi thiết kế:

- Chọn cột lọc/join/sort thường dùng và có tính chọn lọc phù hợp.
- Xem xét thứ tự cột trong composite index theo pattern truy vấn.
- Tránh tạo nhiều index gần giống nhau.
- Cân nhắc covering index khi có lợi, nhưng không làm index quá rộng.
- Đo chi phí insert/update/delete và thời gian bảo trì.
- Kiểm tra index usage, fragmentation và statistics theo hệ quản trị.

Không tạo index cho mọi cột hoặc mọi filter hiếm khi dùng. Một index phù hợp với báo cáo nhưng làm chậm posting đơn hàng và nhập kho có thể làm giảm hiệu năng tổng thể ERP.

### 9.4. Join, aggregate và cardinality

- Join theo khóa có kiểu dữ liệu tương thích.
- Tránh join thiếu điều kiện dẫn đến nhân bản dòng.
- Tổng hợp ở đúng grain trước khi join các bảng chi tiết có quan hệ một-nhiều.
- Kiểm tra cardinality estimate với số dòng thực tế.
- Dùng bảng dimension/lookup cho thuộc tính lặp lại nếu mô hình reporting hỗ trợ.
- Xem xét pre-aggregation cho phép tính lặp lại và tốn kém.

Nếu join invoice header với payment allocation và invoice line mà không xác định grain, tổng tiền có thể bị nhân đôi. Tối ưu tốc độ không được làm thay đổi kết quả nghiệp vụ.

### 9.5. Partition và lưu trữ lịch sử

Partition theo ngày, kỳ hoặc tổ chức có thể giúp pruning khi truy vấn lọc đúng partition key. Cần:

- Chọn partition key dựa trên workload và vòng đời dữ liệu.
- Đảm bảo filter dùng partition key.
- Quản lý partition boundary, index và statistics.
- Có quy trình archive dữ liệu cũ và kiểm tra khả năng truy xuất.
- Không chia partition quá nhỏ gây overhead quản trị.
- Không giả định partition tự động làm mọi query nhanh hơn.

## 10. Aggregate, materialized view và cache

### 10.1. Aggregate cho báo cáo lặp lại

Báo cáo doanh thu theo ngày, tồn theo kho hoặc AR aging thường dùng các phép tổng hợp lặp lại. Có thể tính trước aggregate theo grain phù hợp, ví dụ:

- Ngày × pháp nhân × đơn vị kinh doanh.
- Kỳ × tài khoản GL × cost center.
- Ngày × item × warehouse × batch.
- Đối tác × currency × aging bucket.

Phải xác định rõ grain, nguồn, quy tắc tính và thời điểm cập nhật. Aggregate sai grain có thể làm mất khả năng drill-down hoặc nhân đôi khi join.

### 10.2. Materialized view và refresh

Materialized view lưu kết quả đã tính trước. Nó có thể giảm thời gian truy vấn nhưng cần quản lý:

- Full refresh hay incremental refresh.
- Lịch refresh và mức ưu tiên.
- Cửa sổ dữ liệu nhất quán.
- Xử lý giao dịch đến muộn hoặc điều chỉnh hồi tố.
- Trạng thái refresh thất bại và lần thành công gần nhất.
- Đối soát aggregate với dữ liệu chi tiết.

Không hiển thị aggregate cũ như số liệu hiện tại. Màn hình cần công bố thời điểm refresh hoặc watermark.

### 10.3. Cache và invalidation

Cache hữu ích khi nhiều người hỏi cùng một kết quả trong thời gian ngắn. Cần quy định:

- Cache key bao gồm filter, kỳ, pháp nhân và security scope cần thiết.
- TTL phù hợp với độ mới dữ liệu.
- Invalidation khi dữ liệu nguồn thay đổi hoặc khi quyền thay đổi.
- Không dùng chung cache giữa hai người dùng có phạm vi dữ liệu khác nhau.
- Có cách bỏ qua cache để kiểm tra hoặc đối soát.
- Gắn thời điểm tạo dữ liệu vào kết quả.

Cache không được phép làm lộ dữ liệu xuyên pháp nhân hoặc giữ dữ liệu của người đã bị thu hồi quyền. Với báo cáo tài chính chốt kỳ, phải xác định cache lấy từ snapshot nào và có được phép sử dụng làm bằng chứng không.

### 10.4. Tránh cache stampede

Nếu nhiều cache key hết hạn cùng lúc, nhiều request có thể đồng thời chạy lại cùng truy vấn nặng. Có thể dùng single-flight/request coalescing, refresh trước hạn, jitter cho TTL hoặc stale-while-revalidate nếu nghiệp vụ cho phép. Với số liệu tài chính trọng yếu, không phục vụ stale data nếu policy yêu cầu số liệu đã chốt.

## 11. Tách tải đọc khỏi giao dịch ERP

### 11.1. Read replica

Read replica có thể chuyển một phần truy vấn đọc khỏi primary, nhưng thường có độ trễ sao chép. Cần đo replication lag và định nghĩa báo cáo nào được phép đọc dữ liệu chưa đồng bộ.

Không dùng replica lagging để xác nhận một chứng từ vừa ghi sổ đã xuất hiện trong báo cáo kiểm soát. Nếu người dùng cần read-your-writes, truy vấn có thể cần quay về primary hoặc chờ watermark đáp ứng.

### 11.2. Reporting database và data warehouse

Reporting database có thể chuẩn hóa dữ liệu cho truy vấn báo cáo; data warehouse hỗ trợ phân tích đa hệ thống, đa kỳ. Cần thống nhất:

- Source of truth cho từng miền.
- Mapping key và cách xử lý bản ghi sửa/xóa.
- Lịch và watermark ETL.
- Định nghĩa metric thống nhất.
- Quy tắc lịch sử và late-arriving facts.
- Phân quyền theo người dùng/pháp nhân.
- Quy trình đối soát và khôi phục khi refresh lỗi.

### 11.3. Không để reporting refresh tranh tài nguyên với close

Refresh lớn nên được lập lịch theo cửa sổ đã thống nhất. Nếu báo cáo cuối kỳ cần dữ liệu mới, cần xác định thứ tự: hoàn tất posting, hoàn tất interface, chạy allocation/valuation, chốt snapshot, refresh reporting dataset, sau đó mới chạy báo cáo. Thứ tự chính xác phụ thuộc quy trình doanh nghiệp nhưng phải được ghi thành lịch và dependency rõ ràng.

## 12. Bảo toàn tính đúng đắn và nhất quán dữ liệu

Hiệu năng không được đánh đổi bằng số liệu sai. Đặc biệt với báo cáo tài chính, tồn kho và công nợ, cần hiểu dữ liệu được đọc tại một thời điểm hay qua nhiều thời điểm khác nhau.

### 12.1. Snapshot và isolation

Nếu một báo cáo đọc nhiều bảng trong khi giao dịch vẫn đang cập nhật, kết quả có thể trộn trạng thái trước và sau một transaction. Chọn isolation level hoặc snapshot mechanism theo hệ quản trị và yêu cầu nghiệp vụ. Tránh dirty read cho báo cáo cần độ tin cậy tài chính.

### 12.2. Báo cáo cuối kỳ cần snapshot được xác định

Một bộ báo cáo đóng sổ nên gắn với:

- Company/legal entity và ledger.
- Fiscal period và cutoff date/time.
- Timezone và quy ước posting date.
- Batch/interface watermark.
- Trạng thái posting và các bước close đã hoàn tất.
- Snapshot ID hoặc run ID.
- Phiên bản định nghĩa báo cáo và mapping.
- Người chạy, người kiểm tra và thời điểm sign-off.

Nếu có giao dịch đến muộn hoặc posting điều chỉnh sau snapshot, cần xác định có mở lại snapshot, tạo bản điều chỉnh hay phát hành phiên bản báo cáo mới. Không âm thầm ghi đè báo cáo đã ký.

### 12.3. Cùng một định nghĩa metric

Doanh thu, giá vốn, tồn khả dụng, dư nợ và DSO phải có định nghĩa thống nhất giữa dashboard và báo cáo cuối kỳ. Ví dụ doanh thu có thể tính theo ngày hóa đơn, ngày giao hàng hoặc ngày ghi nhận kế toán; mỗi định nghĩa trả lời câu hỏi khác nhau. Tài liệu báo cáo cần ghi rõ grain, trạng thái chứng từ, ngày áp dụng và cách xử lý trả hàng/credit note.

### 12.4. Phân quyền khi dùng cache hoặc reporting store

- Áp dụng row-level/column-level security theo đúng phạm vi.
- Giữ tenant/company boundary.
- Kiểm tra quyền ở cả API, query layer, export và cache.
- Thu hồi quyền phải có hiệu lực trên dữ liệu đã cache trong giới hạn được định nghĩa.
- Ghi audit cho truy vấn/export dữ liệu nhạy cảm.
- Không dùng tài khoản service có quyền rộng để bỏ qua security của người dùng cuối.

## 13. Quản lý workload giờ cao điểm và kỳ đóng sổ

### 13.1. Lập lịch và giới hạn concurrency

- Tránh khởi chạy đồng thời tất cả báo cáo cuối kỳ.
- Chia job thành nhóm theo dependency và mức ưu tiên.
- Giới hạn concurrency của export lớn, ad hoc query và refresh.
- Dùng queue để kiểm soát tải đỉnh và cung cấp thời gian chờ dự kiến.
- Tránh chạy backup, index maintenance, full ETL và close job cùng thời điểm nếu gây tranh chấp I/O.
- Dành capacity headroom cho giao dịch vận hành và tác vụ phục hồi.

### 13.2. Ưu tiên theo tác động

Không nên để một truy vấn phân tích tùy ý chiếm toàn bộ tài nguyên và làm chậm posting hoặc thanh toán. Có thể áp dụng workload management, resource group hoặc quota theo loại tác vụ nếu nền tảng hỗ trợ. Quy tắc ưu tiên phải minh bạch, tránh để job P3 bị đói tài nguyên vô thời hạn.

### 13.3. Report job bất đồng bộ

Với báo cáo lớn:

1. Người dùng gửi yêu cầu và nhận job ID.
2. Hệ thống xác thực filter, quyền và phạm vi.
3. Job được xếp hàng theo mức ưu tiên.
4. Worker chạy truy vấn trên nguồn dữ liệu phù hợp.
5. Kết quả được lưu an toàn với thời hạn truy cập.
6. Người dùng nhận thông báo khi hoàn tất.
7. Hệ thống lưu trạng thái, thời điểm, snapshot và lỗi nếu có.

Cần hỗ trợ hủy job, retry có kiểm soát, giới hạn kích thước file và dọn kết quả hết hạn. Không để job nền tiếp tục chạy vô hạn sau khi người dùng đã hủy hoặc session hết hiệu lực.

### 13.4. Kịch bản đóng kỳ

Một lịch close có thể gồm:

- Chốt thời điểm nhận giao dịch theo quy tắc.
- Hoàn tất interface và xử lý hàng đợi.
- Hoàn tất posting, allocation và valuation.
- Xác nhận các phân hệ đã khóa/đủ điều kiện.
- Tạo snapshot và watermark.
- Chạy báo cáo kiểm soát theo dependency.
- Đối chiếu GL với subledger và các miền vận hành.
- Xử lý exception, phát hành phiên bản và sign-off.

Hiệu năng cần được kiểm tra trên cả lịch thực tế, không chỉ từng report riêng lẻ.
## 14. Kiểm thử hiệu năng và dung lượng

### 14.1. Kiểm thử theo workload thực tế

Bài test cần tái hiện cách người dùng và job chạy đồng thời:

- Kịch bản đăng nhập và mở dashboard đầu ca.
- Nhiều người lọc tồn theo kho, item và lô.
- Finance chạy aging, trial balance và báo cáo chi tiết.
- Quản lý xuất Excel/PDF dung lượng lớn.
- ETL hoặc refresh aggregate chạy cùng thời điểm.
- Job cuối kỳ chạy theo dependency.
- Một số request timeout, bị hủy hoặc retry.
- User có quyền và phạm vi dữ liệu khác nhau.

Không chỉ dùng một truy vấn lặp lại với cùng filter. Phân bố filter và kích thước kết quả cần phản ánh thực tế, gồm trường hợp ít dòng, nhiều dòng, pháp nhân lớn và dữ liệu lệch/skew.

### 14.2. Các loại kiểm thử

| Loại test | Mục đích |
| --- | --- |
| Baseline | Đo hiệu năng khi tải bình thường |
| Load test | Kiểm tra tải dự kiến và concurrency thiết kế |
| Stress test | Tìm ngưỡng quá tải và hành vi khi vượt capacity |
| Spike test | Kiểm tra tải tăng đột ngột |
| Soak test | Kiểm tra suy giảm qua thời gian dài, leak hoặc backlog |
| Period-end rehearsal | Mô phỏng lịch close, job và workload thực tế |
| Regression test | Bảo đảm tối ưu không làm chậm luồng khác hoặc sai số liệu |

### 14.3. Quy mô dữ liệu và điều kiện môi trường

Dữ liệu kiểm thử nên gần với production về:

- Số năm lịch sử.
- Số pháp nhân, kho, tài khoản và đối tác.
- Số giao dịch theo ngày/kỳ.
- Phân bố trạng thái chứng từ.
- Tỷ lệ dữ liệu trùng, late-arriving và điều chỉnh.
- Kích thước bảng, index và partition.
- Mức độ skew theo một số tổ chức hoặc mã hàng.

Không dùng bộ dữ liệu nhỏ để chứng minh truy vấn có thể chạy tốt trên dữ liệu production. Nếu không thể sao chép dữ liệu thật, tạo dữ liệu tổng hợp có phân bố tương tự và bảo đảm dữ liệu nhạy cảm được bảo vệ.

### 14.4. Cache nóng và cache lạnh

Chạy cả hai trạng thái nếu phù hợp. Cache nóng cho thấy hiệu năng khi dữ liệu thường dùng đã nằm trong bộ nhớ; cache lạnh cho thấy hành vi sau restart, failover hoặc khi người dùng mở báo cáo ít dùng. Không xóa cache production chỉ để kiểm thử. Mọi phép thử cache lạnh phải được thực hiện trong môi trường và thời điểm được phê duyệt.

### 14.5. Đo trước và sau tối ưu

Với mỗi thay đổi, lưu:

- Phiên bản query/report và cấu hình.
- Dataset và snapshot.
- Workload profile và concurrency.
- p50/p95/p99, throughput, queue time.
- CPU, memory, I/O, lock wait và logical reads.
- Kết quả đối chiếu dữ liệu.
- Ảnh hưởng tới transaction write và job khác.

Không kết luận cải thiện chỉ từ một lần chạy. Dùng nhiều lần lặp, cùng điều kiện và so sánh phân bố.

## 15. Phân tích nguyên nhân và chọn biện pháp khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra/khắc phục |
| --- | --- | --- |
| Một báo cáo luôn chậm | Query plan, join hoặc filter kém | Xem execution plan, cardinality, index và grain |
| Chỉ chậm giờ cao điểm | Concurrency, lock, I/O hoặc connection pool | Ghép trace theo thời điểm, giới hạn workload và capacity |
| p50 tốt, p99 rất xấu | Filter rộng, lock, spill hoặc một số tenant lớn | Phân tích theo tham số, tổ chức và query fingerprint |
| Dashboard chậm khi refresh | Nhiều người cùng refresh hoặc aggregate chưa có | Cache/aggregate, stagger refresh và giới hạn concurrency |
| Export chậm nhưng query nhanh | Render, format, memory hoặc file transfer | Tách thời gian render/export, dùng job nền |
| Báo cáo cuối kỳ chậm | Quét lịch sử, nhiều phép tính và job tranh chấp | Snapshot, pre-aggregation, partition, lịch dependency |
| Replica nhanh nhưng số liệu cũ | Replication lag | Công bố watermark, route critical read về nguồn phù hợp |
| Sau deploy mới chậm | Plan regression, schema hoặc code thay đổi | So sánh query plan, release diff và rollback/patch |
| Cache hit cao nhưng báo cáo sai cũ | Invalidation/TTL hoặc cache key thiếu scope | Kiểm tra freshness, key, security và refresh |
| CPU thấp nhưng queue dài | Giới hạn worker, connection, lock hoặc downstream | Theo dõi queue từng lớp và thời gian chờ |

### 15.1. Quy trình xử lý bottleneck

1. Xác định report ID, thời điểm, người dùng và filter.
2. Đo end-to-end và phân rã thời gian theo lớp.
3. Ghép trace/correlation ID với query, job và database wait.
4. Xác định một nguyên nhân chính có bằng chứng.
5. Đưa ra thay đổi nhỏ, có thể kiểm chứng và có phương án quay lui.
6. Chạy regression test cho báo cáo và giao dịch liên quan.
7. Đối chiếu số liệu và security trước khi phát hành.
8. Theo dõi production sau release và so với baseline.

Không thay đồng thời query, index, cache và cấu hình hạ tầng nếu không thể xác định thay đổi nào tạo ra kết quả. Thay từng nhóm có kiểm soát giúp việc điều tra và rollback rõ ràng.

## 16. Ví dụ thực hành: báo cáo cuối tháng chậm khi nhiều pháp nhân đóng sổ

### 16.1. Bối cảnh

Một doanh nghiệp có nhiều pháp nhân chạy các báo cáo cuối tháng gồm trial balance, AR/AP aging, inventory valuation và dashboard doanh thu. Vào ngày cuối tháng, Finance chạy báo cáo theo từng pháp nhân trong khi WMS gửi movement, ERP xử lý posting, ETL cập nhật warehouse và người quản lý refresh dashboard.

Ban đầu, báo cáo tổng hợp nhiều năm chạy trực tiếp trên cơ sở dữ liệu giao dịch. Khi nhiều người chạy cùng lúc, p95 tăng, một số truy vấn timeout và posting cũng chậm. Nhóm dự án không được phép giảm phạm vi số liệu hoặc bỏ qua giao dịch chưa đồng bộ để làm báo cáo nhanh hơn.

### 16.2. Cách phân tích

- Gắn report ID và correlation ID cho từng lần chạy.
- Đo queue wait, app time, DB time và export time.
- Nhóm query theo report và pháp nhân.
- Xem execution plan của báo cáo trial balance và inventory valuation.
- Kiểm tra lock wait và I/O trong thời gian ETL/valuation.
- Kiểm tra replication lag nếu báo cáo đọc từ replica.
- So sánh số liệu report với snapshot và nguồn giao dịch.
- Xác định dashboard nào có thể dùng aggregate và độ mới nào được nghiệp vụ chấp nhận.

Giả sử phép đo cho thấy một truy vấn tồn kho quét toàn bộ lịch sử movement, trong khi dashboard doanh thu refresh cùng một lúc ở tất cả pháp nhân. Đây là hai workload khác nhau và cần hai biện pháp riêng.

### 16.3. Thiết kế cải thiện

1. Báo cáo tồn kho cuối kỳ chạy trên snapshot có watermark sau khi movement và valuation hoàn tất.
2. Tối ưu filter theo pháp nhân, kho, item và kỳ; kiểm tra index/partition pruning.
3. Tạo aggregate tồn theo item/kho/lô cho báo cáo tổng quan, giữ drill-down tới movement chi tiết.
4. Dashboard doanh thu dùng reporting store với refresh theo lịch được stagger, không chạy full refresh đồng loạt.
5. Báo cáo export chi tiết chạy nền, có job ID và thời gian dự kiến.
6. Giới hạn concurrency của truy vấn ad hoc và export lớn.
7. Trial balance và AR/AP aging dùng cùng snapshot/run ID và quy tắc cutoff đã ký.
8. Đối soát tổng, chi tiết và số lượng với nguồn trước khi phát hành.

### 16.4. Tiêu chí kết quả

- p95/p99 đạt SLO đã phê duyệt trong workload test đại diện.
- Posting và các giao dịch vận hành không suy giảm ngoài ngưỡng cho phép.
- Báo cáo dùng đúng snapshot và watermark.
- Tổng GL, subledger, inventory và doanh thu khớp quy tắc nghiệp vụ.
- Không có dữ liệu vượt phạm vi pháp nhân hoặc quyền người dùng.
- Job lỗi có thể retry an toàn và không phát hành file kết quả thiếu.
- Người dùng thấy rõ thời điểm dữ liệu và trạng thái báo cáo.

Ví dụ này không áp đặt một ngưỡng thời gian chung. Nhóm dự án phải đo baseline và thống nhất SLO với Finance, Operations, IT và Data Owner.

## 17. Vận hành, cảnh báo và runbook

### 17.1. Dashboard giám sát

Nên có dashboard kỹ thuật theo report/interface/job với:

- Request count và success/error/timeout.
- p50/p95/p99.
- Queue depth và queue wait.
- Active/running queries và concurrency.
- Database CPU, memory, I/O, locks và waits.
- Application worker/connection pool.
- ETL/refresh duration và watermark age.
- Cache hit/miss và stale response.
- Job/export size và trạng thái.
- Số liệu đối soát hoặc exception đang mở.

Cần drill-down từ chỉ số tổng tới report ID, query fingerprint và thời điểm. Không đưa nội dung nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào log.

### 17.2. Cảnh báo

Cảnh báo nên dựa trên SLO và xu hướng, ví dụ:

- p95 vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- p99 tăng bất thường so với baseline.
- Queue depth tăng liên tục.
- Timeout/error rate vượt ngưỡng.
- Database wait hoặc lock tăng đột biến.
- ETL watermark quá hạn.
- Replica lag vượt mức cho phép.
- Period-end job có nguy cơ trễ deadline.
- Báo cáo hoàn tất nhưng reconciliation variance khác 0 ngoài dung sai.

Tránh cảnh báo quá nhạy với một spike ngắn không ảnh hưởng nghiệp vụ. Mỗi alert phải có owner, mức độ và hành động tương ứng.

### 17.3. Runbook khi báo cáo chậm cuối kỳ

1. Xác định report ID, pháp nhân, kỳ và snapshot.
2. Kiểm tra queue, job dependency và deadline đóng sổ.
3. Xác định chậm ở application, database, ETL, replica hay export.
4. Kiểm tra có query bất thường hoặc workload ad hoc chiếm tài nguyên không.
5. Ưu tiên tác vụ close theo lịch đã duyệt; giới hạn hoặc tạm dừng workload ít ưu tiên theo quyền.
6. Xác minh watermark, snapshot và tính đầy đủ trước khi chạy lại.
7. Nếu dùng replica, kiểm tra lag và route theo chính sách.
8. Chỉ retry job an toàn; tránh chạy trùng snapshot hoặc tạo file báo cáo trùng.
9. Đối soát kết quả sau khi hoàn tất.
10. Thông báo trạng thái và thời gian dự kiến cho Process Owner.
11. Ghi nhận nguyên nhân, tác động, biện pháp và hành động phòng ngừa.

Không hạ mức isolation, bỏ bộ lọc quyền hoặc dùng dữ liệu cũ mà không được nghiệp vụ phê duyệt để đạt SLA thời gian.

## 18. Tiêu chí nghiệm thu và bàn giao

### 18.1. Tiêu chí nghiệm thu

- Yêu cầu báo cáo có owner, mục đích, filter, grain và định nghĩa metric.
- SLO về p95/p99, throughput, concurrency và freshness được phê duyệt.
- Workload test đại diện cho giờ cao điểm và cuối kỳ.
- Kết quả performance đạt SLO trong điều kiện test đã ghi.
- Báo cáo đúng số liệu, đúng cutoff và đúng snapshot.
- Quyền truy cập, row-level security và export được kiểm thử.
- Cache/aggregate/replica có watermark và quy tắc invalidation.
- Không làm suy giảm giao dịch ghi hoặc các job trọng yếu ngoài ngưỡng.
- Retry, timeout, cancel và phục hồi được kiểm thử.
- Monitoring, alert, runbook và owner trực đã sẵn sàng.
- Sai lệch còn lại có owner, mức độ và phê duyệt.

### 18.2. Hồ sơ bàn giao

1. Report catalog và business definition.
2. Workload profile và peak window.
3. Baseline performance và SLO/SLA.
4. Query plan, index/partition design và thay đổi cấu hình.
5. Reporting architecture và data lineage.
6. Snapshot, watermark, refresh schedule và cache policy.
7. Load/stress/soak/period-end test results.
8. Data reconciliation và security test evidence.
9. Dashboard monitoring và alert thresholds.
10. Runbook, escalation, owner và support schedule.
11. Danh sách rủi ro/ngoại lệ và kế hoạch cải thiện tiếp theo.

### 18.3. Checklist trước khi go-live

- [ ] Đã xác định báo cáo P1/P2/P3/P4 và workload tương ứng.
- [ ] Đã đo giờ cao điểm và lịch đóng kỳ đại diện.
- [ ] Có baseline p50/p95/p99 và throughput.
- [ ] Đã đo queue wait, database wait và thời gian render/export.
- [ ] Query plan và index được đánh giá trên dữ liệu đủ lớn.
- [ ] Aggregate/materialized view có grain và refresh policy rõ.
- [ ] Cache có TTL, invalidation, security scope và freshness.
- [ ] Replica/reporting store có watermark và xử lý lag.
- [ ] Snapshot cuối kỳ có cutoff, run ID và sign-off.
- [ ] Không có dirty read hoặc dữ liệu trộn kỳ ngoài chính sách.
- [ ] Kết quả báo cáo được đối soát với nguồn.
- [ ] Load test có workload hỗn hợp và job chạy đồng thời.
- [ ] Giao dịch ERP vẫn đáp ứng mục tiêu hiệu năng.
- [ ] Alert, runbook, owner và escalation đã được xác nhận.
- [ ] Không còn lỗi Critical hoặc ngoại lệ chưa phê duyệt.

## 19. Bài tập thực hành

### Đề bài

Một doanh nghiệp triển khai ERP cho ba pháp nhân. Vào ngày cuối tháng, các báo cáo trial balance, AR aging, AP aging, inventory valuation và dashboard doanh thu chạy đồng thời. Người dùng phản ánh:

- Dashboard doanh thu phản hồi nhanh lúc sáng sớm nhưng chậm khi Finance bắt đầu đóng sổ.
- Inventory valuation có lúc timeout.
- Trial balance chạy xong nhưng một số giao dịch WMS đến muộn.
- Export Excel mất nhiều thời gian dù màn hình tổng hợp hiển thị nhanh.
- Một số người dùng chỉ được xem pháp nhân của mình, nhưng dashboard dùng cache chung.

**Yêu cầu:**

1. Phân loại báo cáo theo mức ưu tiên và yêu cầu freshness.
2. Xác định các chỉ số cần đo để phân biệt queue wait, database time và render/export time.
3. Nêu ít nhất ba nguyên nhân có thể làm inventory valuation chậm.
4. Đề xuất chiến lược phục vụ phù hợp cho dashboard doanh thu, trial balance và export chi tiết.
5. Thiết kế watermark/snapshot cho giao dịch WMS đến muộn.
6. Nêu cách bảo vệ row-level security khi sử dụng cache hoặc reporting store.
7. Đề xuất workload test cho giờ cao điểm và cuối kỳ.
8. Xác định điều kiện go/no-go nếu báo cáo nhanh nhưng snapshot chưa đầy đủ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Dashboard doanh thu có thể dùng reporting store/aggregate nếu freshness được chấp nhận và hiển thị watermark.
- Trial balance cần snapshot/cutoff rõ, không trộn giao dịch chưa đồng bộ hoặc giao dịch sau cutoff.
- Inventory valuation cần kiểm tra query plan, volume, join, index/partition, lock/I/O và job tranh chấp.
- Export Excel cần đo riêng render, memory, file size và transfer; có thể dùng background job.
- Cache key phải bao gồm security scope; không chia sẻ kết quả giữa pháp nhân nếu người dùng không có quyền.
- Test phải có ba pháp nhân, concurrency, workload hỗn hợp, ETL/WMS job, cache nóng/lạnh và export lớn.
- Go-live không đạt nếu số liệu chưa đầy đủ, watermark chưa đạt, quyền bị lộ hoặc variance trọng yếu chưa giải thích.

</details>

## 20. Checklist quản trị yêu cầu báo cáo

- [ ] Mỗi báo cáo có mục đích, owner và người phê duyệt định nghĩa.
- [ ] Có phân loại operational, management, analytical và period-end.
- [ ] Có SLO response time, percentile, concurrency và freshness.
- [ ] Có workload profile theo peak window và ngày cuối kỳ.
- [ ] Có chỉ số end-to-end và phân rã theo từng lớp.
- [ ] Có chính sách query trực tiếp, replica, reporting store, warehouse, aggregate hoặc cache.
- [ ] Có query/index/partition review dựa trên execution plan.
- [ ] Có quản lý job, queue, quota và lịch close.
- [ ] Có snapshot, cutoff, watermark và quy tắc late-arriving data.
- [ ] Có kiểm soát tính nhất quán, metric definition và security scope.
- [ ] Có kiểm thử load, stress, spike, soak và period-end rehearsal.
- [ ] Có reconciliation trước khi phát hành báo cáo cuối kỳ.
- [ ] Có monitoring, alert, runbook, owner và escalation.
- [ ] Có bằng chứng nghiệm thu và danh sách ngoại lệ được phê duyệt.

**Điểm cần ghi nhớ:** cải thiện hiệu năng báo cáo ERP bắt đầu từ việc xác định báo cáo nào cần nhanh, cần dữ liệu mới đến đâu và phải chịu tải đồng thời nào. Đo end-to-end, tìm bottleneck có bằng chứng, chọn query/aggregate/cache/reporting store hoặc background job phù hợp, rồi kiểm thử trên workload cuối kỳ thực tế. Báo cáo chỉ được coi là đạt khi vừa đáp ứng SLO, vừa đúng snapshot, đúng quyền và đối soát được với dữ liệu nguồn.



