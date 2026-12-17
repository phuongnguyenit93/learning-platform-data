# Dung lượng dữ liệu hiện tại cùng tăng trưởng dự kiến

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, ước lượng dung lượng dữ liệu là một phần của thiết kế hạ tầng, kiểm thử phi chức năng, lập ngân sách, migration và kế hoạch vận hành. ERP lưu dữ liệu danh mục, giao dịch, lịch sử, chứng từ đính kèm, log và dữ liệu phục vụ tích hợp. Khối lượng tăng theo số người dùng, số giao dịch, số pháp nhân, thời gian lưu trữ và mức độ số hóa quy trình.

Nếu chỉ đo kích thước database hiện tại rồi nhân một hệ số chung, dự án có thể đánh giá thiếu hoặc thừa đáng kể. Giao dịch kế toán, dữ liệu master, ảnh chứng từ, log tích hợp và bản sao lưu có tốc độ tăng, thời gian lưu và cách lưu trữ khác nhau. Dung lượng logic cũng khác dung lượng vật lý sau nén, index, replication và backup.

Bài này hướng dẫn:

- Đo footprint hiện tại theo nhóm dữ liệu và nơi lưu trữ.
- Dự báo tăng trưởng theo volume, kích thước bản ghi và chính sách retention.
- Ước lượng database, index, attachment, staging, log, backup và replica.
- Xác định headroom và mốc cần mở rộng.
- Thiết kế kiểm thử tăng trưởng, tải, lưu trữ, archive và restore.
- Chuyển dự báo thành giả định, ngân sách và ngưỡng giám sát có thể kiểm chứng.

Kết quả cần đạt là một mô hình dung lượng có nguồn số liệu, công thức, giả định, kịch bản và owner. Con số dự báo phải có thể cập nhật khi dự án có dữ liệu vận hành mới.

## 2. Phân biệt các khái niệm dung lượng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Logical data volume | Kích thước dữ liệu nghiệp vụ theo cách nhìn logic. | Tổng kích thước bảng giao dịch và master data. |
| Database allocated size | Dung lượng database đã được cấp phát, có thể gồm vùng trống nội bộ. | Data files, tablespace hoặc storage allocation. |
| Used/occupied size | Phần dung lượng thực sự được dữ liệu và cấu trúc sử dụng. | Table, index, LOB và metadata. |
| Index overhead | Dung lượng cấu trúc index phục vụ truy vấn. | B-tree, column store hoặc index khác tùy nền tảng. |
| Attachment/object storage | File, ảnh, PDF, bản scan hoặc nội dung nhị phân. | Hóa đơn, hợp đồng, chứng từ giao nhận. |
| Temporary/staging | Vùng tạm và vùng trung gian cho batch, interface, import hoặc sort. | Staging migration, temporary tables, work area. |
| Operational logs | Log ứng dụng, tích hợp, audit và telemetry. | Request/response metadata, trace, error log. |
| Backup capacity | Dung lượng lưu bản backup theo retention. | Full, incremental, snapshot và archive backup. |
| Replica/DR capacity | Dung lượng cho bản sao đồng bộ hoặc môi trường dự phòng. | Read replica, standby database, DR copy. |
| Capacity headroom | Phần dự phòng để hấp thụ tăng trưởng, peak và hoạt động bảo trì. | Khoảng trống trước khi đạt ngưỡng vận hành. |

Không cộng tất cả các con số mà không xác định ranh giới. Ví dụ, attachment có thể nằm trong database LOB hoặc object storage; backup có thể đã bao gồm database và attachment; replica là một bản sao vật lý của dữ liệu chính. Mô hình phải tránh đếm hai lần.

## 3. Xác định phạm vi và đơn vị đo

### 3.1. Phạm vi cần thống nhất

Trước khi đo, xác định:

- Hệ thống, module, database, tenant và môi trường được tính.
- Pháp nhân, nhà máy, kho, đơn vị và người dùng thuộc phạm vi.
- Ngày chốt số liệu, timezone và khoảng thời gian quan sát.
- Dữ liệu online, archive, staging, log và backup có nằm trong báo cáo hay không.
- Hệ thống tích hợp nào lưu bản sao dữ liệu và file.
- Dữ liệu nào bị loại trừ hoặc được lưu ở nền tảng khác.

Phải tách DEV/SIT/UAT/PRE-PROD/PROD. Dung lượng môi trường test có thể lớn do copy dữ liệu, tạo bản test hoặc chạy migration nhiều lần; không cộng trực tiếp tất cả vào production forecast nếu chúng dùng storage pool khác.

### 3.2. Chuẩn hóa đơn vị

Ghi rõ đang dùng:

- Byte, KB/MB/GB/TB theo hệ thập phân; hoặc
- KiB/MiB/GiB/TiB theo hệ nhị phân.

Không trộn GB với GiB trong cùng phép tính. Trong ví dụ của bài, dùng **GB hệ thập phân**: 1 GB = 1.000.000.000 byte. Báo cáo thực tế cần ghi đơn vị đúng theo công cụ database/storage.

### 3.3. Phân biệt logical và physical

Một bảng có 100 GB dữ liệu logic không có nghĩa storage cần đúng 100 GB. Cần tính thêm index, page/block overhead, free space, compression, replication, backup, temporary space và mức sử dụng mục tiêu. Ngược lại, kích thước file được cấp phát có thể lớn hơn dữ liệu đang dùng do vùng trống hoặc file chưa co lại.

Khi báo cáo, nên có ít nhất ba số:

1. Dữ liệu logic đang dùng.
2. Dung lượng vật lý đã cấp phát và còn trống.
3. Dung lượng dự kiến cần cấp trong horizon kế hoạch.

## 4. Thu thập footprint hiện tại

### 4.1. Nguồn số liệu

Ưu tiên lấy số liệu từ:

- Công cụ quản trị database: table size, index size, LOB, partition, tablespace và growth history.
- Storage/platform monitoring: volume, disk, object bucket, snapshot và replica.
- ERP application: record count, document count, attachment count, batch history.
- Middleware: message count, queue depth, payload size, retry và dead-letter.
- Backup platform: full/incremental size, retention, compression và restore point.
- Log/observability platform: ingest GB/day, retention, index và archive.
- Data owner: chính sách lưu chứng từ, lịch sử và thời hạn pháp lý.

Không chỉ dựa vào dung lượng tổng trên dashboard. Cần drill-down tới nhóm dữ liệu để biết phần nào đang tăng nhanh.

### 4.2. Phân nhóm dữ liệu

| Nhóm dữ liệu | Thành phần cần đo |
|---|---|
| Master/reference | Business partner, supplier, customer, material, chart, cost center, price list. |
| Transaction | PO, SO, invoice, journal, inventory movement, production order, payroll transaction. |
| Historical/archive | Chứng từ đã đóng kỳ, lịch sử thay đổi, dữ liệu phục vụ audit. |
| Attachment/content | PDF, ảnh scan, hợp đồng, hóa đơn, biên bản, file import/export. |
| Audit/security | Change log, access log, approval history, security event. |
| Integration | Message metadata, payload archive, retry, error/dead-letter. |
| Temporary/staging | Migration staging, interface staging, work table, sort/temp area. |
| Technical | Index, metadata, database catalog, cache và cấu trúc nội bộ. |

Một loại dữ liệu có thể được lưu ở nhiều nơi. Ví dụ invoice header/line ở database, PDF ở object storage, metadata và audit ở các bảng khác. Phải lập quan hệ để tránh bỏ sót hoặc đếm trùng.

### 4.3. Baseline tối thiểu

Với mỗi nhóm, ghi:

- Record/file count tại ngày chốt.
- Tổng kích thước và kích thước trung bình.
- Tăng ròng theo ngày/tháng.
- Tốc độ tạo mới và tốc độ cập nhật/xóa.
- Tỷ lệ dữ liệu online so với archive.
- Retention hiện tại và ngày dự kiến hết hạn.
- Index/metadata overhead nếu có.
- Nguồn đo, công cụ, người xác nhận và mức tin cậy.

Nên quan sát nhiều kỳ có tính mùa vụ, chẳng hạn ngày thường, cuối tháng, cuối quý và cuối năm. Một snapshot duy nhất không thể hiện được peak và tốc độ tăng.

## 5. Xác định yếu tố làm dữ liệu tăng

### 5.1. Driver nghiệp vụ

- Số nhân viên, khách hàng, nhà cung cấp và đối tác mới.
- Số PO, SO, invoice, journal, receipt và shipment mỗi ngày.
- Số dòng trung bình trên một chứng từ.
- Số lần thay đổi master và lịch sử cần giữ.
- Số lượt chạy payroll, MRP, costing và closing.
- Số pháp nhân, nhà máy, kho và quốc gia được rollout.
- Tỷ lệ số hóa chứng từ và file đính kèm.

### 5.2. Driver kỹ thuật

- Số cột, độ dài trường và kiểu dữ liệu.
- Số index, partition, materialized view hoặc cấu trúc tìm kiếm.
- Payload size và tần suất retry của interface.
- Mức log/trace/audit được bật.
- Số môi trường, bản sao và snapshot.
- Compression, deduplication và lifecycle policy.
- Tần suất full/incremental backup và thời hạn lưu.

### 5.3. Tăng trưởng theo rollout

Khi thêm pháp nhân hoặc nhà máy, dữ liệu có thể tăng theo bước nhảy thay vì tỷ lệ đều. Ví dụ, rollout một công ty mới có thể bổ sung master data, lịch sử mở đầu, người dùng, chứng từ và attachment ngay tại thời điểm chuyển đổi. Cần mô hình hóa từng wave theo lịch rollout, không chỉ dùng compound growth.

## 6. Phương pháp dự báo dung lượng

### 6.1. Dự báo theo tỷ lệ tăng trưởng

Khi dữ liệu tăng tương đối ổn định, có thể dùng:

\[
D_n=D_0(1+g)^n
\]

Trong đó:

- \(D_0\): dung lượng hiện tại.
- \(g\): tỷ lệ tăng trưởng mỗi kỳ.
- \(n\): số kỳ dự báo.
- \(D_n\): dung lượng dự kiến sau \(n\) kỳ.

Tỷ lệ phải gắn với một nhóm dữ liệu và một đơn vị thời gian. Không dùng chung một \(g\) cho transaction, attachment, master và log nếu chúng có driver khác nhau.

### 6.2. Dự báo theo số bản ghi

Với nhóm dữ liệu có volume dễ đếm:

\[
D=\frac{N\times S}{10^9}
\]

Trong đó \(N\) là số bản ghi và \(S\) là kích thước trung bình mỗi bản ghi tính bằng byte; kết quả là GB thập phân. Nếu một chứng từ có nhiều dòng, phải tính header, line, index và các bảng liên quan theo đúng cardinality.

### 6.3. Dự báo theo lưu lượng tạo mới

Nếu biết số bản ghi phát sinh mỗi ngày:

\[
D_{\text{new}}=\frac{R_d\times S\times W}{10^9}
\]

Trong đó \(R_d\) là số bản ghi/ngày, \(S\) là byte/bản ghi và \(W\) là số ngày hoạt động trong kỳ. Cộng với dữ liệu hiện có, điều chỉnh xóa, nén, archive và retention để ra dung lượng còn online.

### 6.4. Dự báo attachment

Với file đính kèm:

\[
D_{\text{file}}=N_{\text{file}}\times S_{\text{avg}}
\]

Cần tính số file/chứng từ, kích thước trung bình, phân phối file lớn, bản scan nhiều trang, file trùng và tỷ lệ tăng theo số giao dịch. File lớn có thể làm sai dự báo nếu chỉ dùng average; nên đo cả median, p90/p95 và maximum hợp lý.

### 6.5. Dự báo theo retention

Dung lượng online phụ thuộc số năm dữ liệu được giữ nóng. Với tốc độ tạo mới ổn định:

\[
D_{\text{online}}\approx R_{\text{year}}\times S_{\text{record}}\times Y_{\text{online}}
\]

Đây là ước lượng đơn giản. Cần điều chỉnh theo tăng trưởng, xóa, nén, archive, legal hold và dữ liệu lịch sử phải truy cập nhanh.

### 6.6. Kết hợp các phương pháp

Một mô hình tốt dùng:

- Record-based cho transaction và master.
- File-based cho attachment.
- Ingest/day và retention cho log/message.
- Tỷ lệ đo thực tế cho index/metadata.
- Lịch backup và số bản sao cho backup/DR.
- Mô hình theo wave cho rollout pháp nhân.

## 7. Lập kịch bản tăng trưởng

Không chỉ lập một con số trung bình. Nên có ít nhất ba kịch bản:

| Kịch bản | Giả định | Cách sử dụng |
|---|---|---|
| Low | Tăng trưởng thấp, rollout chậm, tỷ lệ attachment thấp. | Ước lượng mức tối thiểu. |
| Base | Kế hoạch kinh doanh và rollout có xác suất cao nhất. | Lập ngân sách và capacity baseline. |
| High | Tăng giao dịch, file lớn, rollout nhanh hoặc peak cao hơn dự kiến. | Kiểm tra giới hạn, headroom và trigger mở rộng. |

Các giả định cần được business owner xác nhận: số người dùng, số chứng từ, số dòng/chứng từ, số ngày hoạt động, tỷ lệ attachment, retention và lịch rollout.

### 7.1. Tăng trưởng tuyến tính và tăng trưởng lũy kế

Nếu mỗi tháng thêm cố định 5 GB, mô hình tuyến tính có thể phù hợp. Nếu số giao dịch tăng theo tỷ lệ phần trăm trên nền hiện có, dùng compound growth. Không áp dụng compound growth cho mọi nhóm nếu driver thực tế là rollout theo wave hoặc số lượng cố định.

### 7.2. Mùa vụ và peak

Cuối tháng/quý/năm có thể phát sinh nhiều journal, invoice, report, archive job và backup. Dung lượng tạm thời và I/O có thể tăng mạnh dù dung lượng dữ liệu lưu dài hạn không tăng tương ứng. Cần tách:

- Average daily growth.
- Peak daily ingest.
- Month-end/year-end working set.
- Temporary space trong batch/rebuild/restore.
- Retention sau khi hoàn tất kỳ.

## 8. Từ logical footprint đến capacity cần cấp

### 8.1. Thành phần cần tính

Tùy kiến trúc, capacity plan có thể gồm:

1. Table/transaction/master data.
2. Index và metadata.
3. LOB/attachment nếu lưu trong database.
4. Object/file storage nếu attachment lưu ngoài database.
5. Temporary/staging/sort/work area.
6. Log và telemetry theo retention.
7. Backup và snapshot theo lịch lưu.
8. Replica/standby/DR copy.
9. Free space phục vụ growth, maintenance và recovery.

### 8.2. Công thức headroom

Nếu dự kiến dữ liệu sử dụng là \(D_p\) và mức sử dụng tối đa mục tiêu là \(u\), capacity tối thiểu theo mô hình đơn giản:

\[
C_{\text{required}}=\frac{D_p}{u}
\]

Ví dụ \(u=0{,}75\) nghĩa là chỉ lập kế hoạch sử dụng tối đa 75% capacity, để lại 25% headroom. Không được cộng thêm 25% lần nữa sau khi đã chia cho 0,75.

### 8.3. Không gộp mọi storage pool

Database, object storage, log platform và backup vault có thể có đặc tính hiệu năng, replication và retention khác nhau. Hãy lập capacity riêng cho từng pool, sau đó mới tổng hợp ngân sách hạ tầng. Nếu một file đã được lưu ngoài database, không cộng nó vào database LOB nữa.

### 8.4. Backup và DR

Backup capacity phụ thuộc:

- Kích thước full backup sau compression.
- Tần suất full và incremental.
- Mức thay đổi dữ liệu mỗi ngày.
- Số restore point và thời hạn retention.
- Snapshot, immutable copy và offsite copy.
- Chính sách xóa bản hết hạn và legal hold.

Replica/DR có thể cần gần bằng dữ liệu primary nhưng tùy mô hình đồng bộ, compression và số bản sao. Phải tính riêng RPO/RTO và khả năng restore; không suy ra backup đã đủ chỉ từ số GB được cấp.

## 9. Retention, archive và xóa dữ liệu

### 9.1. Phân loại vòng đời dữ liệu

- **Hot/online:** giao dịch đang mở hoặc thường xuyên tra cứu.
- **Warm:** dữ liệu ít truy cập nhưng cần truy xuất tương đối nhanh.
- **Archive:** dữ liệu đóng kỳ, giữ theo policy hoặc yêu cầu audit.
- **Expired:** dữ liệu đã hết thời hạn lưu và đủ điều kiện xóa theo quy trình.

### 9.2. Chính sách retention

Với mỗi nhóm dữ liệu, xác định:

- Owner nghiệp vụ và owner dữ liệu.
- Mục đích lưu.
- Thời hạn lưu theo chính sách/pháp luật áp dụng.
- Mức truy cập và thời gian đáp ứng khi truy xuất.
- Có legal hold, tranh chấp hoặc audit hold không.
- Điều kiện archive, restore và purge.
- Cách bảo toàn liên kết giữa header, line, attachment và chứng từ tham chiếu.

Không tự đặt thời hạn lưu pháp lý. Finance, HR, Legal, Compliance và Data Owner phải xác nhận theo loại hồ sơ và nơi hoạt động.

### 9.3. Kiểm thử archive và purge

- Dữ liệu đủ điều kiện được archive đúng phạm vi.
- Dữ liệu đang mở hoặc bị legal hold không bị archive/xóa sai.
- Sau archive vẫn truy xuất được theo SLA.
- Báo cáo tổng hợp không mất số liệu lịch sử.
- Liên kết chứng từ và attachment được bảo toàn.
- Purge chỉ xóa dữ liệu đã được phê duyệt và có audit trail.
- Restore một tập dữ liệu archive có thể đối chiếu được.

Archive có thể giảm database online nhưng không nhất thiết giảm tổng storage nếu bản archive vẫn phải giữ đầy đủ ở nơi khác.

## 10. Chiến lược kiểm thử dung lượng và tăng trưởng

### 10.1. Baseline test

Đo footprint ban đầu trên dataset đại diện:

- Record count và size theo bảng/nhóm.
- Index size và tỷ lệ index/data.
- Attachment count và size distribution.
- Log/message ingest theo ngày.
- Temporary/staging peak.
- Backup size và thời gian hoàn tất.
- Restore duration và dung lượng phục hồi.

### 10.2. Growth test

Nạp dữ liệu theo các mốc 12, 24, 36 hoặc 60 tháng giả lập. Xác minh:

- Kích thước tăng theo dự báo.
- Index và query plan vẫn phù hợp.
- Batch, report, close và migration không vượt cửa sổ.
- Backup/restore đáp ứng RPO/RTO.
- Storage không chạm ngưỡng trước horizon kế hoạch.

### 10.3. Volume/load test

Kiểm tra cả tổng dữ liệu và tốc độ phát sinh:

- Nhiều giao dịch đồng thời.
- Số dòng lớn trên chứng từ.
- Attachment lớn hoặc nhiều file nhỏ.
- Batch import và interface backlog.
- Month-end/year-end close.
- Index rebuild, partition maintenance và archive job.

### 10.4. Soak test

Chạy hệ thống liên tục trong thời gian đủ dài với tốc độ tạo dữ liệu gần thực tế. Theo dõi tăng trưởng database, log, queue, temp, memory, I/O và khả năng giải phóng tài nguyên. Soak test giúp phát hiện log không được dọn, queue tích lũy và vùng tạm không được thu hồi.

### 10.5. Capacity boundary test

Tăng dataset và throughput tới ngưỡng đã định để quan sát:

- Thời điểm latency tăng rõ.
- Query/batch bắt đầu chậm.
- Queue backlog không còn drain kịp.
- Backup/recovery vượt cửa sổ.
- Storage đạt ngưỡng cảnh báo.
- Hệ thống từ chối ghi nhận an toàn khi hết dung lượng.

Không thử làm đầy production. Boundary test thực hiện ở môi trường kiểm thử được cô lập và có giới hạn tài nguyên.

## 11. Các kịch bản test case

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| CAP-01 | Đo baseline database theo nhóm dữ liệu. | Có record count, table/index size và ngày chốt. |
| CAP-02 | Nạp volume transaction theo forecast 12 tháng. | Kích thước và thời gian xử lý nằm trong ngưỡng. |
| CAP-03 | Nạp volume 36 tháng giả lập. | Capacity và query/batch đáp ứng horizon đã duyệt. |
| CAP-04 | Tăng attachment theo kịch bản high. | Object/LOB storage và upload/download đáp ứng. |
| CAP-05 | Chạy peak cuối tháng. | Batch, report và close hoàn tất trong cửa sổ. |
| CAP-06 | Chạy log ingest ở mức peak. | Log retention và storage không tăng vô hạn. |
| CAP-07 | Queue backlog tăng khi hệ thống ngoài dừng. | Queue storage đủ chỗ và có cảnh báo. |
| CAP-08 | Hệ thống ngoài phục hồi, queue drain. | Backlog giảm và không mất/nhân đôi message. |
| CAP-09 | Archive dữ liệu đã đóng kỳ. | Dữ liệu được chuyển đúng và vẫn truy xuất được. |
| CAP-10 | Purge dữ liệu hết hạn, không có legal hold. | Chỉ dữ liệu được duyệt bị xóa; audit trail còn. |
| CAP-11 | Archive job gặp lỗi giữa chừng. | Có thể resume/retry mà không tạo bản sao hoặc mất dữ liệu. |
| CAP-12 | Full/incremental backup theo retention. | Dung lượng, lịch và restore point đáp ứng policy. |
| CAP-13 | Restore database và attachment. | Dữ liệu liên kết khớp, RTO/RPO đạt. |
| CAP-14 | Index rebuild/partition maintenance. | Temporary space đủ và không làm gián đoạn vượt ngưỡng. |
| CAP-15 | Storage đạt warning threshold. | Alert gửi đúng owner trước khi cạn dung lượng. |
| CAP-16 | Storage tiến sát hard limit trong test environment. | Hệ thống từ chối an toàn, log rõ, không corruption. |
| CAP-17 | Rollout thêm pháp nhân/nhà máy. | Forecast cập nhật theo volume và master data mới. |
| CAP-18 | Đối chiếu dự báo với số đo sau test. | Sai số được giải thích và mô hình được hiệu chỉnh. |

Mỗi test phải có dataset size, tốc độ nạp, thời gian chạy, resource allocation, metric, expected result, actual result và người xác nhận. Không ghi test pass nếu chỉ nạp đủ số dòng mà không đo dung lượng và hiệu năng.

## 12. Ví dụ thực hành: dự báo dung lượng ba năm

**Các số liệu sau là giả định minh họa**, không phải baseline của một khách hàng hoặc sizing khuyến nghị cho một nền tảng cụ thể. Dùng GB hệ thập phân.

### 12.1. Baseline hiện tại

| Nhóm dữ liệu | Dung lượng hiện tại | Giả định tăng trưởng năm |
|---|---:|---:|
| Transaction | 120 GB | 20% |
| Master data | 15 GB | 5% |
| Attachment | 80 GB | 30% |
| Audit/history | 20 GB | 25% |

Giả định bổ sung:

- Index bằng 25% tổng dung lượng transaction + master + audit.
- Temporary/staging peak bằng 15% tổng transaction + master + audit.
- Log ingest hiện tại 0,4 GB/ngày, retention online 30 ngày.
- Log tăng 20%/năm.
- Mục tiêu sử dụng tối đa của working storage là 75%.
- Log có storage pool riêng, mục tiêu sử dụng tối đa 70%.
- Chưa tính OS, application binaries, replica, backup vault, snapshot và DR copy.

### 12.2. Dự báo từng nhóm sau ba năm

Dùng công thức compound growth:

\[
D_3=D_0(1+g)^3
\]

| Nhóm | Phép tính | Dung lượng năm 3 |
|---|---|---:|
| Transaction | \(120\times1{,}20^3\) | 207,36 GB |
| Master data | \(15\times1{,}05^3\) | 17,36 GB |
| Attachment | \(80\times1{,}30^3\) | 175,76 GB |
| Audit/history | \(20\times1{,}25^3\) | 39,06 GB |
| **Tổng dữ liệu chính** | Cộng bốn nhóm | **439,55 GB** |

### 12.3. Tính index và temporary/staging

Structured data gồm transaction + master + audit:

\[
207{,}36+17{,}364375+39{,}0625=263{,}786875\text{ GB}
\]

Index ước lượng:

\[
263{,}786875\times25\%=65{,}94671875\text{ GB}
\]

Temporary/staging peak:

\[
263{,}786875\times15\%=39{,}56803125\text{ GB}
\]

Working footprint minh họa:

\[
439{,}546875+65{,}94671875+39{,}56803125
\approx545{,}061625\text{ GB}
\]

Đây là tổng logic cho mô hình đơn giản. Trong kiến trúc thật, attachment, temporary và database có thể nằm ở storage pool khác nhau; phải tách capacity theo từng pool và tránh đếm trùng.

### 12.4. Tính capacity có headroom

Với mục tiêu sử dụng tối đa 75%:

\[
C_{\text{required}}=\frac{545{,}061625}{0{,}75}
\approx726{,}748833\text{ GB}
\]

Do đó, mô hình minh họa cần khoảng 545,06 GB working footprint dự kiến và khoảng 726,75 GB capacity được cấp cho cùng pool để giữ mức sử dụng không quá 75%. Đây chưa phải tổng storage vật lý của toàn giải pháp vì chưa cộng backup, replica, DR và các pool riêng.

### 12.5. Dự báo log riêng

Dung lượng log online hiện tại:

\[
0{,}4\times30=12\text{ GB}
\]

Sau ba năm, nếu ingest tăng 20% mỗi năm:

\[
0{,}4\times1{,}2^3\times30=20{,}736\text{ GB}
\]

Với mục tiêu sử dụng tối đa 70% cho log pool:

\[
C_{\text{log}}=\frac{20{,}736}{0{,}70}
\approx29{,}62\text{ GB}
\]

Không cộng log pool vào 726,75 GB nếu nó được cấp phát riêng. Nếu dùng chung storage pool, phải cộng dung lượng sử dụng rồi áp dụng một mức headroom nhất quán.

### 12.6. Phần chưa nằm trong phép tính

Để hoàn thiện sizing, cần bổ sung:

- Full/incremental backup theo retention và compression thực tế.
- Replica, standby và DR copy.
- Snapshot và immutable backup.
- Database internal overhead, free space và maintenance workspace.
- OS, application binaries, interface landing zone và file exchange.
- Tăng trưởng theo rollout wave và kịch bản high.
- Mức nén, deduplication và giới hạn thực tế của nền tảng.

Không lấy kết quả 726,75 GB làm con số mua sắm cuối cùng khi chưa đo các thành phần này.

## 13. Kiểm tra độ nhạy và cập nhật forecast

### 13.1. Kiểm tra giả định tăng trưởng

Với nhóm transaction, thay đổi growth rate từ 20% lên 25% hoặc 30% có thể làm forecast nhiều năm khác đáng kể. Hãy chạy lại mô hình theo từng nhóm, không chỉ cộng thêm một tỷ lệ dự phòng tùy ý vào tổng.

### 13.2. Sai số dự báo

So sánh:

- Forecast theo tháng/quý.
- Actual growth từ database/storage monitoring.
- Số giao dịch thực tế.
- Số file và kích thước file thực tế.
- Tỷ lệ index/data và temp peak.
- Số liệu backup và restore.

Ghi sai số tuyệt đối và phần trăm. Nếu lệch liên tục, xác định driver thay đổi: volume, row width, attachment, retention, index, logging hoặc rollout.

### 13.3. Chu kỳ cập nhật

Forecast nên được cập nhật:

- Sau mỗi wave rollout.
- Sau migration rehearsal hoặc volume test.
- Khi thêm module/interface/pháp nhân.
- Khi thay đổi retention, logging hoặc backup policy.
- Theo chu kỳ capacity review đã thống nhất.

## 14. Giám sát và trigger mở rộng

### 14.1. Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Used/allocated capacity | Mức sử dụng trên tổng dung lượng được cấp. |
| Growth GB/day hoặc GB/month | Tốc độ tăng thực tế. |
| Table/index/LOB size | Nhóm dữ liệu đang chiếm dung lượng. |
| Attachment count/size | Số file và phân phối kích thước. |
| Log ingest và retention | Lượng log tạo mới và số ngày giữ. |
| Queue depth/oldest age | Dữ liệu tích lũy khi interface chậm. |
| Temp peak | Mức dùng cao nhất trong batch/rebuild. |
| Backup size/duration | Dung lượng và thời gian backup. |
| Restore duration | Thời gian khôi phục dữ liệu. |
| Archive/purge rate | Tốc độ chuyển/xóa dữ liệu theo policy. |

### 14.2. Ngưỡng cảnh báo

Ngưỡng phải dựa trên khả năng mở rộng, thời gian mua/cấp storage và tốc độ tăng. Ví dụ minh họa:

- Warning khi sử dụng đạt 70%.
- Critical khi đạt 85%.
- Escalate sớm hơn nếu tốc độ tăng dự báo chạm ngưỡng trước lead time mở rộng.

Các tỷ lệ trên chỉ là ví dụ để thiết kế alert; không phải chuẩn bắt buộc cho mọi database. Cần xác nhận với platform/DBA và nhà cung cấp giải pháp.

### 14.3. Dự báo ngày chạm ngưỡng

Nếu dung lượng trống hiện tại là \(F\), tốc độ tăng ròng là \(r\) GB/ngày và không đổi:

\[
T_{\text{threshold}}=\frac{F}{r}
\]

Đây là phép ước lượng nhanh. Nếu tăng trưởng theo mùa vụ hoặc rollout wave, cần dùng forecast theo tháng và kịch bản thay vì tuyến tính.

## 15. Vai trò và quản trị capacity

| Vai trò | Trách nhiệm |
|---|---|
| Business/Data Owner | Dự báo volume, retention, archive và legal hold. |
| Solution Architect | Kiến trúc lưu trữ, data lifecycle và phân bổ pool. |
| DBA/Platform Engineer | Baseline, database/index sizing, storage, backup và restore. |
| Integration Lead | Message/file volume, queue retention và retry footprint. |
| Security/Compliance | Chính sách lưu, xóa, bảo vệ và audit. |
| Operations | Monitoring, alert, capacity review và mở rộng. |
| Project Manager/Finance | Ngân sách, lead time, hợp đồng và kế hoạch rollout. |

Mỗi giả định forecast phải có owner và nguồn. Khi owner thay đổi giả định, mô hình và quyết định capacity phải được version hóa.

## 16. Tiêu chí nghiệm thu dung lượng

Capacity plan có thể được chấp nhận khi:

- Baseline có nguồn đo, ngày chốt, đơn vị và phạm vi rõ.
- Dữ liệu được phân loại, không bỏ sót attachment, index, log, staging và archive.
- Growth driver và retention được owner xác nhận.
- Có low/base/high scenario và horizon phù hợp kế hoạch kinh doanh.
- Công thức không đếm trùng database, attachment, backup và replica.
- Headroom và storage pool được tính riêng theo kiến trúc.
- Growth/volume/soak/boundary test có số đo actual.
- Backup, restore, archive và purge đạt policy/RPO/RTO.
- Monitoring, alert, owner và trigger mở rộng đã cấu hình.
- Sai số giữa forecast và actual có giải thích, mô hình được cập nhật.
- Ngân sách và lead time mở rộng được phê duyệt.

Không ký nghiệm thu chỉ vì dung lượng hiện tại còn trống. Phải chứng minh capacity đủ cho horizon, peak, bảo trì và khôi phục theo yêu cầu.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một growth rate cho mọi nhóm. | Sai lệch forecast attachment, transaction và log. | Dự báo theo data class và driver riêng. |
| Chỉ lấy database size hiện tại. | Bỏ sót index, temp, log, file và backup. | Đo toàn bộ footprint theo kiến trúc. |
| Nhầm allocated với used. | Đánh giá sai headroom. | Báo cáo cả used, allocated và free. |
| Đếm attachment ở database và object storage hai lần. | Dự toán thừa. | Xác định nơi lưu vật lý và quan hệ dữ liệu. |
| Không tính retention/archive. | Online storage tăng không kiểm soát hoặc xóa quá sớm. | Có lifecycle và legal owner. |
| Không tính rollout theo wave. | Thiếu capacity tại thời điểm mở pháp nhân mới. | Forecast theo mốc triển khai. |
| Chỉ test tổng dung lượng, không test tốc độ tăng. | Bỏ sót batch peak và queue backlog. | Kết hợp growth, volume, soak và peak test. |
| Cộng 25% headroom sau khi đã chia cho 75%. | Tính dự phòng hai lần. | Dùng một công thức nhất quán. |
| Coi backup/replica là free space của primary. | Thiếu dung lượng khi khôi phục hoặc DR. | Lập capacity riêng cho từng bản sao/pool. |
| Dùng forecast minh họa làm sizing mua sắm. | Quyết định thiếu cơ sở thực tế. | Đo baseline, chạy test và xác nhận vendor/DBA. |

## 18. Checklist dung lượng hiện tại và tăng trưởng dự kiến

### Baseline và phân loại

- [ ] Chốt scope hệ thống, module, môi trường, tenant và ngày đo.
- [ ] Chuẩn hóa đơn vị GB/GiB.
- [ ] Đo table, index, LOB, attachment, log, staging, backup và replica.
- [ ] Có record count, file count, size distribution và growth history.
- [ ] Phân biệt used, allocated, free và logical footprint.

### Forecast và capacity

- [ ] Mỗi data class có growth driver và retention riêng.
- [ ] Có low/base/high scenario và rollout wave.
- [ ] Forecast 12/24/36/60 tháng theo horizon dự án.
- [ ] Tính index, temp, log và headroom, tránh double-count.
- [ ] Backup, replica, snapshot và DR được tính riêng.
- [ ] Có ngân sách và lead time mở rộng.

### Kiểm thử và vận hành

- [ ] Baseline, growth, volume, soak và boundary test có số đo.
- [ ] Archive, purge, backup và restore được kiểm tra.
- [ ] Dashboard theo dõi growth, queue, temp, backup và restore.
- [ ] Warning/critical threshold có owner và runbook.
- [ ] Forecast được cập nhật sau rollout và capacity review.
- [ ] Có sign-off của Data Owner, DBA/Platform, Operations và Project/Finance.

**Kết quả cần đạt:** dung lượng ERP phải được dự báo từ số liệu hiện tại và các driver tăng trưởng có thể giải thích, theo từng nhóm dữ liệu và từng storage pool. Mô hình cần tính tới retention, archive, index, temporary space, log, backup, replica và headroom mà không đếm trùng. Chỉ khi forecast được kiểm chứng bằng volume/growth test, có giám sát và kế hoạch mở rộng rõ ràng, dự án mới có cơ sở xác nhận hệ thống đáp ứng nhu cầu lưu trữ trong horizon đã chọn.
