# Sao lưu, kiểm tra phục hồi và lịch bảo trì

## 1. Mục tiêu bàn giao sao lưu và bảo trì

Sau khi ERP đi vào vận hành, doanh nghiệp phải duy trì khả năng bảo vệ dữ liệu, phục hồi dịch vụ và thay đổi hệ thống có kiểm soát. Sao lưu chỉ có giá trị khi bản sao có thể khôi phục được; bảo trì chỉ an toàn khi có kế hoạch, người chịu trách nhiệm, kiểm tra trước/sau và phương án xử lý nếu thay đổi không đạt.

ERP thường bao gồm nhiều thành phần liên kết: cơ sở dữ liệu giao dịch, file đính kèm, tài liệu, cấu hình, chương trình mở rộng, workflow, báo cáo, interface, message queue, lịch batch, chứng thư và cấu hình bảo mật. Nếu chỉ sao lưu database mà bỏ sót file store hoặc trạng thái tích hợp, một lần restore có thể làm mất quan hệ giữa chứng từ và tài liệu hoặc khiến giao dịch được xử lý lại. Tương tự, nếu chỉ kiểm tra job backup báo Success mà chưa từng restore và đối soát, đội vận hành chưa có bằng chứng về khả năng phục hồi.

Trong dịch vụ **ERP_IMPLEMENTATION**, bàn giao vận hành phải giúp đội BAU biết dữ liệu nào cần sao lưu, sao lưu ở đâu, ai giám sát, khi nào kiểm tra phục hồi, cách đo RPO/RTO, lịch bảo trì nào được phép và cách phối hợp với nghiệp vụ khi có downtime. Nội dung này kết nối kiến trúc giải pháp, migration, kiểm thử phi chức năng, cutover, hypercare và vận hành thường xuyên.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định phạm vi dữ liệu và cấu hình cần sao lưu cho ERP.
2. Phân biệt backup, snapshot, replication, archive và export.
3. Chọn phương pháp full, incremental, differential và transaction log theo thiết kế.
4. Thiết kế retention, mã hóa, phân quyền và bảo vệ bản sao.
5. Lập kế hoạch restore test và xác minh tính nhất quán nghiệp vụ.
6. Đo kết quả phục hồi so với RPO/RTO đã được phê duyệt.
7. Lập lịch bảo trì ứng dụng, database, tích hợp, hạ tầng và bảo mật.
8. Điều phối maintenance window, change approval, rollback và truyền thông.
9. Bàn giao runbook, lịch, bằng chứng và trách nhiệm cho đội vận hành.

## 2. Phân biệt backup, snapshot, replication và archive

Các cơ chế này hỗ trợ nhau nhưng không thể thay thế hoàn toàn cho nhau.

| Cơ chế | Mục đích | Điểm cần lưu ý |
| --- | --- | --- |
| Backup | Tạo bản sao có thể dùng để phục hồi dữ liệu/hệ thống | Cần kiểm tra tính toàn vẹn và restore thực tế |
| Snapshot | Ghi nhận trạng thái tại một thời điểm của volume/VM/database theo cơ chế nền tảng | Có thể phụ thuộc cùng storage hoặc cùng miền lỗi |
| Replication | Sao chép thay đổi sang hệ thống khác để tăng khả năng sẵn sàng | Lỗi logic/xóa nhầm có thể được replicate sang bản dự phòng |
| Archive | Lưu giữ dữ liệu lâu dài để tra cứu, tuân thủ hoặc giảm tải hệ thống | Không nhất thiết phục hồi được toàn bộ dịch vụ |
| Export | Trích xuất một tập dữ liệu hoặc cấu hình | Có thể thiếu quan hệ, metadata và khả năng phục hồi nguyên trạng |

### 2.1. Backup không phải replication

Replication giúp duy trì bản sao gần thời gian thực, nhưng không bảo vệ đầy đủ khỏi thao tác xóa nhầm, mã độc hoặc thay đổi sai được truyền sang replica. Backup có lịch sử điểm phục hồi và retention riêng giúp quay về trạng thái trước sự cố. Kiến trúc ERP cần xác định cả hai nếu yêu cầu sẵn sàng và phục hồi đòi hỏi.

### 2.2. Snapshot không tự động là backup độc lập

Snapshot lưu cùng storage hoặc cùng tài khoản quản trị có thể bị ảnh hưởng bởi lỗi, xóa hoặc chiếm quyền tại miền đó. Cần xác định snapshot có được sao chép sang miền bảo vệ độc lập, có retention và có khả năng restore hay không.

### 2.3. Archive không thay thế backup vận hành

Archive có thể giữ chứng từ hoặc dữ liệu lịch sử để truy xuất, nhưng không nhất thiết chứa trạng thái database, cấu hình, queue hoặc transaction log cần thiết để khôi phục ứng dụng. Xác định rõ mục đích archive và mục đích backup.

## 3. Xác định phạm vi sao lưu ERP

Phạm vi backup phải xuất phát từ kiến trúc và luồng dữ liệu thực tế. Không chỉ liệt kê máy chủ; cần xác định dữ liệu, quan hệ và cấu hình cần thiết để khôi phục một quy trình nghiệp vụ.

### 3.1. Thành phần dữ liệu

| Thành phần | Ví dụ | Vì sao cần sao lưu |
| --- | --- | --- |
| ERP database | Master, transaction, open items, balances | Phục hồi dữ liệu giao dịch và trạng thái |
| Transaction logs | Database log/redo log theo công nghệ | Khôi phục tới thời điểm trong phạm vi hỗ trợ |
| File/document store | Invoice scan, hợp đồng, chứng từ đính kèm | Duy trì liên kết giữa record và tài liệu |
| Object storage | Tệp xuất, chứng từ điện tử, file trao đổi | Phục hồi tài liệu và file nghiệp vụ |
| Configuration | Company, chart of accounts, tax, workflow, posting rules | Khôi phục hành vi hệ thống đã duyệt |
| Custom code/extensions | Add-on, report, integration adapter | Tái tạo phiên bản ứng dụng |
| Interface state | Queue, offset, checkpoint, outbox/inbox | Tránh mất hoặc xử lý trùng message |
| Scheduler/job definitions | Batch calendar, job parameters | Khôi phục tác vụ định kỳ |
| Identity/security config | Role, permission, SSO metadata, policy | Khôi phục quyền và kiểm soát |
| Certificates/secrets metadata | Certificate, key reference, vault configuration | Kết nối an toàn; bí mật phải được bảo vệ riêng |
| Reporting assets | Semantic model, report definition, refresh configuration | Khôi phục báo cáo và định nghĩa KPI |
| Audit/security logs | Audit events và security events theo retention | Điều tra và chứng minh kiểm soát |

### 3.2. Xác định phụ thuộc

Với mỗi thành phần, ghi:

- Owner và system of record.
- Vị trí lưu và miền lỗi.
- Quan hệ với thành phần khác.
- Tần suất thay đổi.
- Mức độ quan trọng.
- RPO/RTO yêu cầu.
- Phương pháp backup.
- Retention và quyền truy cập.
- Cách restore và người xác nhận.

### 3.3. Tính nhất quán giữa database và file store

Một giao dịch có thể ghi metadata trong database và lưu file ở object store. Nếu backup hai thành phần ở hai thời điểm khác nhau, bản restore có thể chứa record nhưng thiếu file hoặc ngược lại. Cần cơ chế snapshot đồng bộ, quiesce, version marker hoặc quy trình xác minh và reconcile sau restore theo kiến trúc.

### 3.4. Không bỏ sót trạng thái tích hợp

Nếu message đã được gửi nhưng chưa được xử lý, restore database mà không khôi phục queue/checkpoint đúng có thể làm mất event hoặc phát lại event đã commit. Thiết kế phải xác định source of truth cho từng trạng thái và quy tắc replay/idempotency sau recovery.

## 4. Phân loại dữ liệu và mức độ bảo vệ

Không phải mọi dữ liệu cần cùng tần suất backup hoặc retention. Phân loại theo tác động nếu mất, sai, lộ hoặc không thể truy xuất.

| Nhóm | Ví dụ | Yêu cầu xác định |
| --- | --- | --- |
| Critical transaction | Journal, AP/AR, payment, inventory movement | RPO/RTO, log protection, reconciliation |
| Master data | Customer, supplier, material, chart of accounts | Tần suất thay đổi, version và owner |
| Configuration | Workflow, role, tax, posting rules | Change history và restore version |
| Documents | Invoice, contract, delivery evidence | Retention, integrity và link metadata |
| Integration state | Queue, API event, batch checkpoint | Replay, duplicate prevention và traceability |
| Audit/security | Access change, approval, privileged action | Retention, integrity và quyền truy cập |
| Reporting | Dataset, semantic model, dashboard definition | Khôi phục logic và freshness |
| Temporary/cache | Temporary export, transient cache | Có thể tái tạo hay cần lưu trạng thái? |

Đối với dữ liệu tài chính, thuế, nhân sự và dữ liệu cá nhân, retention và quyền truy cập phải theo chính sách doanh nghiệp và nghĩa vụ áp dụng. Không tự đặt thời hạn lưu giữ chung cho mọi loại dữ liệu.

## 5. Thiết kế chiến lược backup

### 5.1. Full backup

Full backup tạo bản sao đầy đủ của phạm vi được chọn. Ưu điểm là dễ hiểu và có thể đơn giản hóa một số quy trình restore; nhược điểm là thời gian, dung lượng và tải hệ thống có thể lớn.

### 5.2. Incremental backup

Incremental backup chỉ lưu thay đổi kể từ lần backup gần nhất theo định nghĩa của công cụ. Restore có thể cần full backup cùng chuỗi incremental liên quan. Nếu một mắt xích bị thiếu hoặc hỏng, chuỗi phục hồi có thể không sử dụng được.

### 5.3. Differential backup

Differential backup lưu thay đổi kể từ lần full backup gần nhất. Restore thường cần full backup và differential phù hợp. Dung lượng differential có thể tăng dần tới lần full tiếp theo.

### 5.4. Transaction log backup

Với database hỗ trợ log backup, log có thể cho phép phục hồi tới một thời điểm trong phạm vi chuỗi backup hợp lệ. Cần kiểm tra tính liên tục của log, thứ tự, checkpoint và điều kiện recovery của nền tảng.

### 5.5. Ví dụ chuỗi backup

| Mốc | Loại | Vai trò |
| --- | --- | --- |
| Chủ nhật | Full | Điểm nền cho chu kỳ |
| Thứ Hai–Thứ Bảy | Incremental hoặc differential theo thiết kế | Ghi nhận thay đổi |
| Trong ngày | Transaction log theo cấu hình | Giảm data loss window |
| Theo kỳ | Copy sang kho bảo vệ độc lập | Chống mất miền lưu trữ chính |

Đây chỉ là ví dụ cấu trúc. Lịch thực tế phải dựa trên khả năng của nền tảng, tải hệ thống, RPO/RTO và kết quả restore rehearsal.

## 6. Tần suất backup và RPO

### 6.1. Recovery Point Objective

RPO là mức mất dữ liệu tối đa tính theo thời gian mà doanh nghiệp chấp nhận trong một kịch bản phục hồi. RPO cần được xác định theo dịch vụ/quy trình và owner phê duyệt.

\[
\text{Actual Data Loss Window}
= \text{Disruption Time} - \text{Latest Recoverable Committed Data Time}
\]

Ví dụ, nếu sự cố được xác nhận lúc 14:00 và điểm dữ liệu đã commit mới nhất có thể khôi phục là 13:55, data loss window là 5 phút. Đây là cách tính minh họa; cần xác định rõ dữ liệu commit, transaction log và giao dịch đang nằm ở hệ thống ngoài.

### 6.2. Tần suất không chỉ là lịch chạy

Tần suất backup phải đáp ứng RPO thực tế, tính liên tục của log và thời gian cần để xác nhận bản sao sẵn sàng. Job chạy mỗi giờ nhưng thường thất bại hoặc mất nhiều giờ mới phát hiện không đáp ứng RPO một cách đáng tin cậy.

### 6.3. Phân theo workload

- Transaction database có thể cần log backup thường xuyên hơn file archive.
- File store thay đổi liên tục cần snapshot/backup đồng bộ hoặc versioning.
- Configuration cần backup sau mỗi thay đổi đã phê duyệt.
- Queue/checkpoint cần phương án bảo toàn trạng thái và replay.
- Reporting model có thể tái tạo từ nguồn nhưng phải lưu định nghĩa và version.

## 7. Retention và vòng đời bản sao

Retention xác định bản backup được giữ trong bao lâu và khi nào có thể xóa. Phải phân biệt retention vận hành, archive dài hạn và legal hold.

### 7.1. Các câu hỏi cần quyết định

- Giữ bao nhiêu bản gần nhất?
- Giữ bản theo ngày/tuần/tháng/quý như thế nào?
- Dữ liệu nào có yêu cầu pháp lý hoặc kiểm toán?
- Bản backup nào phải giữ bất biến?
- Ai có quyền xóa và ai phê duyệt?
- Khi hết hạn, quy trình xóa an toàn là gì?
- Làm sao chứng minh bản sao đã bị xóa đúng chính sách?

### 7.2. Retention matrix

| Loại bản sao | Chu kỳ | Retention | Owner/approval |
| --- | --- | --- | --- |
| Operational backup | Theo lịch vận hành | Theo policy đã duyệt | Platform/DBA |
| Transaction log | Theo RPO và recovery chain | Theo khả năng point-in-time recovery | DBA |
| Monthly/periodic copy | Theo kỳ | Theo policy/tuân thủ | IT/Data owner |
| Configuration baseline | Sau thay đổi đã duyệt | Theo version/change policy | Application owner |
| Audit/security archive | Theo nghĩa vụ và điều tra | Theo retention policy | Security/Compliance |
| Legal hold copy | Theo yêu cầu pháp lý | Đến khi được giải phóng hợp lệ | Legal/Compliance |

Không điền số ngày tùy ý vào retention matrix. Owner phải xác nhận thời hạn theo dữ liệu, quy định, hợp đồng và khả năng lưu trữ.

### 7.3. WORM/immutability

Với bản sao cần bảo vệ khỏi sửa/xóa, cân nhắc immutable storage hoặc cơ chế WORM theo thiết kế. Kiểm tra quyền quản trị, retention lock, khả năng xóa khi hết hạn và quy trình emergency access. Immutability không thay thế kiểm soát tài khoản hoặc restore testing.

## 8. Bảo mật bản backup

Bản backup thường chứa dữ liệu nhạy cảm tương đương hoặc lớn hơn dữ liệu trong hệ thống đang chạy.

### 8.1. Mã hóa

- Mã hóa khi truyền và khi lưu theo baseline được phê duyệt.
- Quản lý encryption key độc lập với dữ liệu backup khi kiến trúc yêu cầu.
- Kiểm soát key rotation và quyền sử dụng key.
- Kiểm tra khả năng giải mã trong restore rehearsal.
- Không lưu key rõ trong script, ticket hoặc log.

### 8.2. Phân quyền

- Tài khoản backup riêng theo chức năng.
- Quyền tối thiểu để đọc nguồn và ghi kho backup.
- Tách quyền vận hành backup khỏi quyền xóa bản sao nếu có thể.
- MFA/approval cho thao tác quản trị nhạy cảm.
- Audit mọi thay đổi policy, retention và quyền.
- Rà soát tài khoản dịch vụ và credential định kỳ.

### 8.3. Tách miền lỗi

Bản sao quan trọng cần được bảo vệ khỏi cùng sự cố có thể làm hỏng hệ thống chính. Xem xét tách tài khoản, quyền quản trị, network, site/region và storage domain theo threat model.

### 8.4. Nguyên tắc 3-2-1-1-0

Có thể dùng nguyên tắc 3-2-1-1-0 làm checklist thiết kế:

- 3 bản dữ liệu/bản sao tính cả bản production.
- 2 loại phương tiện hoặc miền lưu trữ phù hợp.
- 1 bản sao ngoài site/miền chính.
- 1 bản sao offline hoặc immutable theo kiến trúc.
- 0 lỗi chưa được xác minh trong kiểm tra backup.

Đây là nguyên tắc tham khảo, không phải bằng chứng tự động đáp ứng RPO/RTO. Cần đánh giá phù hợp với nền tảng và yêu cầu doanh nghiệp.

## 9. Giám sát và xác nhận job backup

### 9.1. Các trạng thái cần theo dõi

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Scheduled | Đã lên lịch | Theo dõi tới thời điểm chạy |
| Running | Đang thực hiện | Theo dõi tiến độ và tải |
| Success | Job báo hoàn tất | Kiểm tra size, checksum/metadata và catalog |
| Warning | Hoàn tất nhưng có cảnh báo | Đánh giá phạm vi và ảnh hưởng |
| Failed | Job không hoàn tất | Incident, retry theo policy và điều tra |
| Missed | Không chạy theo lịch | Xác định scheduler/credential/dependency |
| Expired | Bản sao hết retention | Xác nhận xóa theo policy |
| Restore verified | Đã được restore test thành công | Lưu bằng chứng và thời điểm kiểm tra |

### 9.2. Không chỉ giám sát trạng thái Success

Kiểm tra:

- Backup size có bất thường không.
- Thời lượng có tăng đột biến không.
- Catalog/index có bản ghi mới không.
- Checksum/integrity check có đạt không.
- Transaction log chain có liên tục không.
- Kho lưu trữ còn dung lượng không.
- Bản sao đã tới vị trí offsite/immutable chưa.
- Alert có được gửi tới đúng owner không.

### 9.3. Alert và escalation

Mỗi lỗi cần có severity, owner, thời gian phản hồi, cách retry, điều kiện escalation và phương án nếu bản backup tiếp theo chưa sẵn sàng. Nếu backup Critical thất bại và không có bản sao hợp lệ thay thế, phải đánh giá rủi ro phục hồi của dịch vụ và thông báo owner.

## 10. Kiểm tra tính toàn vẹn backup

### 10.1. Kiểm tra kỹ thuật

- File/object tồn tại tại vị trí dự kiến.
- Metadata và catalog đọc được.
- Checksum/hash hoặc integrity check đạt theo công cụ.
- Chuỗi full/incremental/differential/log đầy đủ.
- Bản sao được mã hóa và có thể truy cập bằng quyền restore được duyệt.
- Không có lỗi đọc/ghi hoặc cảnh báo chưa xử lý.

### 10.2. Kiểm tra logic

Database có thể restore về trạng thái kỹ thuật nhưng vẫn sai nghiệp vụ nếu thiếu file, sai mapping hoặc mất trạng thái interface. Cần kiểm tra các đối tượng đại diện và đối chiếu với control totals hoặc nguồn có thẩm quyền.

### 10.3. Bằng chứng

Lưu backup ID, source, timestamp, backup type, size, checksum/integrity result, storage location, encryption/key reference, log chain và người xác nhận.

## 11. Thiết kế restore test

Restore test chứng minh đội vận hành có thể khôi phục dữ liệu hoặc dịch vụ từ bản sao trong điều kiện xác định. Restore test phải được lên kế hoạch, có phạm vi, người thực hiện, môi trường đích và tiêu chí đạt.

### 11.1. Các loại restore test

| Loại | Mục tiêu |
| --- | --- |
| File-level restore | Khôi phục một file/tài liệu |
| Database restore | Khôi phục database từ full/differential/incremental/log |
| Point-in-time recovery | Khôi phục tới mốc thời gian được chọn |
| Configuration restore | Khôi phục workflow, role, parameter hoặc baseline |
| Application recovery | Khởi động ứng dụng với dữ liệu và cấu hình đã phục hồi |
| Cross-component restore | Khôi phục database, file store và interface state nhất quán |
| Full service rehearsal | Khôi phục dịch vụ và xác nhận nghiệp vụ end-to-end |

### 11.2. Chọn môi trường

Ưu tiên môi trường cô lập hoặc recovery environment được phê duyệt. Tránh ghi đè production hoặc kết nối restore environment tới ngân hàng/đối tác thật. Dữ liệu nhạy cảm phải được bảo vệ, masking hoặc giới hạn truy cập theo policy.

### 11.3. Chuẩn bị trước test

- Chọn backup ID và recovery point.
- Xác nhận chuỗi backup/log đầy đủ.
- Xác nhận encryption key và quyền restore.
- Kiểm tra dung lượng, network và compute.
- Chuẩn bị application/configuration version tương thích.
- Xác định test data và business control totals.
- Chuẩn bị kịch bản rollback/cleanup của môi trường thử.
- Thông báo owner và người quan sát.

## 12. Quy trình restore test từng bước

### 12.1. Bước 1 – Chọn điểm phục hồi

Ghi rõ thời điểm, timezone, backup set, transaction log range và lý do chọn. Với point-in-time recovery, xác định sự kiện cần quay về trước/sau.

### 12.2. Bước 2 – Khôi phục dữ liệu

Thực hiện theo runbook của nền tảng và đúng thứ tự phụ thuộc. Ghi thời gian bắt đầu/kết thúc, lệnh/job ID, warning và người thực hiện. Không đưa secret vào bằng chứng.

### 12.3. Bước 3 – Kiểm tra database

- Database mở được và consistency check đạt.
- Schema/version tương thích với ứng dụng.
- Các bảng và object quan trọng hiện diện.
- Transaction log/recovery sequence không có lỗi.
- User/permission theo mô hình restore được kiểm tra.

### 12.4. Bước 4 – Khôi phục file/config/interface

Khôi phục tài liệu, attachment, configuration, code artifact, queue/checkpoint hoặc trạng thái tích hợp theo thiết kế. Xác nhận tham chiếu trong database trỏ tới đúng file/object.

### 12.5. Bước 5 – Khởi động ứng dụng

Khởi động theo dependency map. Kiểm tra authentication, connection pool, scheduler, interface, report service và monitoring. Giữ kết nối ra bên ngoài ở chế độ an toàn trong khi xác minh.

### 12.6. Bước 6 – Smoke test

Thực hiện các thao tác đọc/ghi được phê duyệt trong môi trường thử:

- Đăng nhập bằng role đại diện.
- Tra cứu master và chứng từ.
- Tạo giao dịch thử không phát hành ra bên ngoài.
- Chạy báo cáo đại diện.
- Kiểm tra workflow/approval.
- Xác nhận audit log.
- Kiểm tra interface ở chế độ test.

### 12.7. Bước 7 – Business validation

Chủ quy trình xác nhận số dư, open items, tồn kho, chứng từ, quan hệ dữ liệu và báo cáo. Không để DBA hoặc admin kỹ thuật tự ký thay kết quả nghiệp vụ.

### 12.8. Bước 8 – Ghi nhận kết quả

Ghi actual RTO, actual RPO/data loss window, lỗi, ngoại lệ, bằng chứng, owner và action item. Nếu test không đạt, phân loại nguyên nhân và lập kế hoạch khắc phục/retest.

## 13. Xác minh dữ liệu sau restore

### 13.1. Đối chiếu theo loại dữ liệu

| Đối tượng | Kiểm tra |
| --- | --- |
| General Ledger | Trial balance, journal count, posting period và control accounts |
| AR | Customer open items, invoice, due date, receipt và unapplied cash |
| AP | Supplier open items, payment status và clearing |
| Inventory | Quantity, UOM, plant, warehouse, lot/serial và valuation |
| Fixed Assets | Gross cost, accumulated depreciation và net book value |
| Bank | Cash book, statement reference và reconciliation status |
| Documents | Attachment tồn tại, mở được và đúng record |
| Workflow | Approval state, approver history và pending work |
| Integration | Message ID, offset, checkpoint, retry và duplicate |
| Audit | Event completeness, actor, timestamp và access |

### 13.2. Kiểm tra tổng và chi tiết

Tổng số dòng hoặc tổng giá trị có thể khớp trong khi khóa bị hoán đổi. Cần kiểm tra cả control total và chi tiết theo business key, company, partner, currency, document, due date hoặc warehouse.

### 13.3. Kiểm tra tính nhất quán thời gian

Xác nhận các thành phần database, file store, queue và audit dùng cùng mốc phục hồi phù hợp. Nếu một thành phần được phục hồi ở thời điểm khác, phải có reconciliation và xử lý phần chênh lệch.

### 13.4. Giao dịch sau recovery point

Xác định giao dịch đã phát sinh sau recovery point tại ERP hoặc hệ thống ngoài. Phải phân biệt committed, pending và unknown; tra cứu trước khi replay để tránh mất hoặc ghi trùng. Các giao dịch ngoại tuyến phải có sổ riêng và nhập lại đúng một lần sau khi owner cho phép.

## 14. Đo RTO và RPO trong restore test

### 14.1. RTO thực tế

RTO thực tế nên được đo tới mốc dịch vụ được xác minh có thể sử dụng theo định nghĩa đã duyệt, không chỉ tới thời điểm database restore xong.

\[
\text{Actual RTO}
= \text{Business-Validated Service Time} - \text{Recovery Start/Declaration Time}
\]

Doanh nghiệp phải thống nhất mốc bắt đầu đo: thời điểm phát hiện, khai báo incident hay bắt đầu recovery. Dùng cùng định nghĩa qua các lần diễn tập để so sánh được.

### 14.2. RPO thực tế

\[
\text{Actual RPO}
= \text{Disruption Time} - \text{Latest Recoverable Committed Data Time}
\]

Xác định latest recoverable committed data time từ log và transaction evidence. Không chỉ lấy timestamp của full backup nếu có transaction log hoặc replication point được phục hồi hợp lệ.

### 14.3. Ví dụ tính

Giả sử một restore rehearsal:

- Incident/recovery start được ghi lúc 09:00.
- Database và ứng dụng khởi động xong lúc 09:42.
- Smoke test đạt lúc 09:50.
- Business owner xác nhận giao dịch và đối soát lúc 10:05.
- Recovery point cuối cùng có dữ liệu đã commit hợp lệ là 08:56.

Nếu tiêu chí phục hồi là business validation:

\[
\text{Actual RTO} = 10{:}05 - 09{:}00 = 65\ \text{phút}
\]

Data loss window:

\[
\text{Actual RPO} = 09{:}00 - 08{:}56 = 4\ \text{phút}
\]

Các con số chỉ minh họa phép đo. Mục tiêu chính thức phải lấy từ BIA/service owner và policy của doanh nghiệp.

## 15. Tần suất restore test và diễn tập

Không chỉ chạy restore khi có sự cố thật. Lịch kiểm tra cần bao gồm nhiều cấp độ:

| Loại kiểm tra | Mục đích | Thời điểm |
| --- | --- | --- |
| Backup integrity check | Kiểm tra catalog/checksum/chain | Theo lịch tự động và policy |
| File restore sample | Xác nhận có thể khôi phục file | Theo lịch định kỳ/risk |
| Database restore test | Xác nhận chuỗi backup có thể phục hồi | Theo lịch được owner phê duyệt |
| Point-in-time recovery | Kiểm tra log và mốc phục hồi | Theo yêu cầu RPO/kiến trúc |
| Full application recovery | Kiểm tra ứng dụng và dependency | Theo kế hoạch DR |
| Business validation | Xác nhận quy trình và số liệu | Cùng restore rehearsal |
| DR/failback rehearsal | Kiểm tra chuyển site và quay về | Theo BCP/DR plan |

Tần suất cụ thể phải được quyết định dựa trên mức trọng yếu, thay đổi kiến trúc, yêu cầu pháp lý/hợp đồng, RPO/RTO và kết quả lần thử trước. Không có một chu kỳ duy nhất phù hợp cho mọi hệ thống.

## 16. Lịch bảo trì tổng thể

Bảo trì ERP cần đồng bộ giữa ứng dụng, database, hạ tầng, bảo mật, tích hợp và lịch nghiệp vụ. Một bản vá kỹ thuật có thể ảnh hưởng payment run, payroll, batch cuối ngày hoặc đóng kỳ nếu đặt sai thời điểm.

### 16.1. Các loại bảo trì

| Loại | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Preventive maintenance | Kiểm tra dung lượng, index, job, backup | Lịch định kỳ và threshold |
| Corrective maintenance | Sửa lỗi, khắc phục cấu hình | Incident/problem và change record |
| Security maintenance | Patch OS/DB/app, certificate rotation | Risk assessment, test và approval |
| Adaptive maintenance | Nâng cấp phiên bản, thay API hoặc endpoint | Compatibility/integration testing |
| Performance maintenance | Tối ưu query, index, batch và capacity | Baseline và performance evidence |
| Data maintenance | Archive, cleanup, master data review | Retention, approval và reconciliation |
| Operational maintenance | Rà soát quyền, runbook, monitoring | Owner và audit trail |

### 16.2. Lịch bảo trì theo lớp

| Lớp | Công việc cần lập lịch |
| --- | --- |
| Application | Patch, release, configuration review, custom code |
| Database | Backup, integrity, capacity, index/statistics, log |
| OS/Infrastructure | Security patch, storage, compute, network |
| Integration | Certificate, endpoint, queue, API, file transfer |
| Security/IAM | Access review, role cleanup, key/secret rotation |
| Reporting | Dataset refresh, model version, report performance |
| Data lifecycle | Archive, retention expiry, cleanup theo policy |
| Operations | Runbook review, alert test, restore rehearsal |

## 17. Xây dựng maintenance calendar

### 17.1. Các chiều lịch

- Ngày/giờ và timezone.
- Môi trường: development, test, staging, production.
- Hệ thống/module và thành phần phụ thuộc.
- Loại bảo trì và lý do.
- Thời lượng dự kiến và downtime.
- Business blackout period.
- Owner, approver và vendor contact.
- Backup/recovery point trước thay đổi.
- Test/validation sau thay đổi.
- Rollback plan và decision deadline.

### 17.2. Lịch mẫu

| Nhịp | Công việc tham khảo | Owner |
| --- | --- | --- |
| Hằng ngày | Kiểm tra backup status, failed jobs, interface backlog và dung lượng cảnh báo | Operations |
| Hằng tuần | Rà soát job lỗi, queue age, storage trend và known issues | Application/Integration |
| Hằng tháng | Rà soát access, certificate expiry, patch status và capacity | Security/Platform |
| Theo release | Test patch/upgrade, regression và deployment approval | Release manager |
| Theo kỳ tài chính | Xác nhận freeze window, backup và hỗ trợ close | Finance/Operations |
| Theo policy | Restore rehearsal, DR exercise và retention review | Service owner/DR lead |

Đây là mẫu lập lịch, không phải chỉ thị tần suất mặc định. Cần điều chỉnh theo nền tảng, workload, lịch nghiệp vụ và policy đã duyệt.

### 17.3. Tránh business blackout

Không lên lịch downtime trong các khoảng thời gian có giao dịch trọng yếu như:

- Payment run và ngân hàng cut-off.
- Payroll processing.
- Warehouse receiving/shipping peak.
- Manufacturing shift handover.
- Month-end/quarter-end/year-end close.
- Tax/e-invoice deadline.
- Sales order hoặc campaign peak.

Nếu bắt buộc bảo trì trong giai đoạn này, phải có đánh giá tác động, phương án liên tục, owner phê duyệt và thông báo tới người dùng bị ảnh hưởng.

## 18. Quy trình bảo trì và change control

### 18.1. Yêu cầu thay đổi

Mỗi maintenance/change record cần:

- Mã change và lý do.
- Hệ thống, môi trường và thành phần.
- Risk/impact assessment.
- Phụ thuộc và người dùng bị ảnh hưởng.
- Test evidence và approval.
- Thời gian thực hiện.
- Backup/recovery point.
- Deployment/implementation steps.
- Validation steps.
- Rollback trigger và rollback plan.
- Communication plan.

### 18.2. Pre-maintenance checklist

- Xác nhận change đã được phê duyệt.
- Xác nhận phạm vi và phiên bản.
- Kiểm tra backup/recovery point gần nhất hợp lệ.
- Xác nhận người thực hiện, checker và approver.
- Xác nhận vendor/on-call nếu cần.
- Kiểm tra môi trường test và kết quả rehearsal.
- Xác nhận maintenance window và business blackout.
- Thông báo người dùng và các hệ thống phụ thuộc.
- Kiểm tra rollback plan, thời lượng và deadline quyết định.
- Xác nhận monitoring và contact tree.

### 18.3. Trong khi bảo trì

- Mở change bridge hoặc war room theo mức rủi ro.
- Ghi actual start/end và task log.
- Thực hiện đúng runbook.
- Dừng nếu xuất hiện điều kiện ngoài phạm vi.
- Không tự thêm thay đổi không được phê duyệt.
- Cập nhật trạng thái và thời gian còn lại.
- Escalate trước khi vượt maintenance window.

### 18.4. Post-maintenance validation

- Ứng dụng và database health đạt.
- Đăng nhập và role đại diện hoạt động.
- Giao dịch mẫu được xử lý đúng.
- Interface, batch và scheduler hoạt động.
- Báo cáo và dashboard refresh đúng.
- Monitoring, backup và audit log hoạt động.
- Không có lỗi mới hoặc backlog bất thường.
- Business owner xác nhận quy trình nếu có ảnh hưởng nghiệp vụ.

### 18.5. Rollback

Rollback phải có trigger rõ ràng, ví dụ service không phục hồi trong cửa sổ, dữ liệu không nhất quán, lỗi bảo mật hoặc quy trình trọng yếu không hoạt động. Cần xác định:

- Ai có quyền quyết định rollback.
- Thời điểm cuối để bắt đầu rollback.
- Backup/config version cần dùng.
- Cách bảo toàn giao dịch phát sinh trong thời gian bảo trì.
- Cách kiểm tra sau rollback.
- Cách truyền thông và đóng change.

Không rollback chỉ bằng cách khôi phục binary nếu database schema hoặc dữ liệu đã thay đổi không tương thích. Kế hoạch phải xét cả code, schema, config và data migration.

## 19. Bảo trì database và hiệu năng ERP

### 19.1. Capacity monitoring

Theo dõi:

- Database/storage growth.
- Transaction log usage.
- CPU, memory và I/O.
- Connection pool và session.
- Query latency và lock/wait.
- Batch duration và job backlog.
- Archive growth và retention.

### 19.2. Index và statistics

Index maintenance và statistics update cần dựa trên nền tảng database, workload và khuyến nghị được phê duyệt. Không chạy thao tác nặng trong giờ cao điểm nếu chưa đánh giá locking, I/O và thời gian hoàn thành.

### 19.3. Database integrity

Lập lịch integrity check theo hướng dẫn của nền tảng. Khi có cảnh báo corruption, dừng các thao tác có thể làm tình trạng nặng hơn và escalation DBA/vendor. Không tự sửa cấu trúc dữ liệu trực tiếp để làm hết cảnh báo.

### 19.4. Log và archive

Transaction log phải được giám sát để tránh đầy dung lượng và làm gián đoạn posting. Archive/cleanup phải tuân thủ retention, có approval và xác nhận dữ liệu vẫn truy xuất được theo yêu cầu.

## 20. Bảo trì tích hợp, chứng thư và tác vụ nền

### 20.1. Certificate lifecycle

- Theo dõi ngày hết hạn.
- Xác định owner và hệ thống phụ thuộc.
- Chuẩn bị certificate mới và test chain.
- Cập nhật ở môi trường test trước production.
- Thay đổi trong maintenance window.
- Kiểm tra handshake, API và file transfer.
- Thu hồi certificate cũ theo kế hoạch.

### 20.2. Endpoint/API

Khi endpoint thay đổi, kiểm tra DNS, firewall, authentication, payload, timeout, retry, idempotency và logging. Cần phối hợp với đối tác trước khi chuyển.

### 20.3. Queue và batch

- Rà soát job failed và job chạy quá lâu.
- Kiểm tra queue depth và oldest message age.
- Kiểm tra dead-letter và retry policy.
- Xác nhận job không chạy trùng khi restart.
- Đối chiếu số lượng/giá trị sau replay.
- Kiểm tra owner và escalation khi scheduler dừng.

### 20.4. Không thay đổi lịch batch tùy tiện

Một batch có thể phụ thuộc vào job trước, cut-off hoặc dữ liệu từ đối tác. Mọi thay đổi lịch cần kiểm tra dependency, timezone, ngày nghỉ và khả năng chạy lại.

## 21. Bảo trì bảo mật và quyền truy cập

### 21.1. Access review

Rà soát:

- User không còn nhu cầu.
- Role thừa hoặc xung đột SoD.
- Tài khoản service không có owner.
- Quyền đặc quyền và break-glass.
- Quyền vendor/consultant tạm thời.
- Tài khoản không hoạt động.

Thu hồi quyền cần có approval, kiểm tra hiệu lực và audit trail.

### 21.2. Patch management

Patch cần được đánh giá theo mức độ rủi ro, khả năng khai thác, phụ thuộc và hỗ trợ của nhà cung cấp. Quy trình gồm:

1. Inventory phiên bản.
2. Đánh giá security/business impact.
3. Kiểm tra compatibility.
4. Test trên môi trường phù hợp.
5. Regression cho quy trình trọng yếu.
6. Approval và maintenance window.
7. Deployment và post-check.
8. Rollback hoặc remediation nếu không đạt.

### 21.3. Secret và key rotation

Xác định secret/certificate nào sắp hết hạn, owner, consumer và quy trình rotation. Không thay key production mà chưa kiểm tra các integration phụ thuộc. Kiểm tra credential cũ đã được thu hồi và không còn xuất hiện trong log/script.

## 22. Lịch bảo trì và lịch nghiệp vụ phải liên kết

Maintenance calendar cần được đối chiếu với business calendar, không chỉ lịch IT.

### 22.1. Business calendar

Ghi các mốc:

- Ngày chốt AP/AR.
- Payment run và bank cut-off.
- Inventory count.
- Production planning và shift change.
- Payroll.
- Tax/e-invoice.
- Month-end/quarter-end/year-end close.
- Báo cáo quản trị và deadline hợp đồng.

### 22.2. Cơ chế phê duyệt cửa sổ

Trước khi đặt maintenance window, service owner xác nhận phạm vi, business owner xác nhận không xung đột hoặc chấp nhận phương án, IT xác nhận kỹ thuật và change authority phê duyệt.

### 22.3. Emergency maintenance

Thay đổi khẩn cấp cần quy trình rút gọn theo policy nhưng vẫn phải ghi incident/change ID, người phê duyệt, phạm vi, rủi ro, bằng chứng và review sau thay đổi. Không dùng nhãn emergency để bỏ qua mọi kiểm soát.

## 23. Bàn giao backup, restore và maintenance cho BAU

### 23.1. Tài liệu bàn giao

- Architecture/data scope map.
- Backup policy và backup schedule.
- Retention matrix.
- Encryption/access model.
- Backup job inventory và alert routing.
- Restore runbook và restore test evidence.
- RTO/RPO theo service.
- Recovery dependency map.
- Maintenance calendar.
- Change/patch procedure.
- Vendor support and escalation contacts.
- Business blackout calendar.
- Known risks, exceptions và action items.

### 23.2. Knowledge transfer

Đội vận hành cần được walkthrough:

- Cách kiểm tra backup và catalog.
- Cách xác định recovery point.
- Cách restore trong môi trường được phép.
- Cách xác minh database/file/interface consistency.
- Cách đo RTO/RPO.
- Cách lên lịch và phê duyệt maintenance.
- Cách rollback và thông báo.
- Cách lưu bằng chứng và cập nhật runbook.

Nên để đội BAU tự thực hiện một bài restore/maintenance rehearsal có giám sát trước khi nhóm dự án rút.

### 23.3. Owner và backup

Mỗi lịch và runbook cần owner, backup owner và người phê duyệt. Tránh phụ thuộc vào một DBA hoặc một consultant duy nhất. Quyền khẩn cấp phải được kiểm soát và có audit.

## 24. RACI và trách nhiệm

| Hoạt động | Service Owner | DBA/Platform | Application Owner | Security | Business/Process Owner | Operations |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Xác định backup scope | A | R | R | C | C | C |
| Duy trì backup jobs | I | A/R | C | C | I | R |
| Rà retention | A | R | C | C | C | I |
| Quản lý encryption/access | C | R | C | A/R | I | C |
| Restore test kỹ thuật | A | R | R | C | I | R |
| Business validation | I | C | C | I | A/R | C |
| Duyệt maintenance window | A | R | R | C | C | C |
| Thực hiện patch/change | C | R | A/R theo lớp | C | I | R |
| Post-maintenance sign-off | A | R | R | C | R theo tác động | R |
| Cập nhật runbook/calendar | A | R | R | C | C | R |

RACI cần cụ thể hóa theo tổ chức và hợp đồng nhà cung cấp. Người thực hiện restore không nên là người duy nhất xác nhận dữ liệu nghiệp vụ đã đúng.

## 25. KPI theo dõi backup và bảo trì

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Backup success rate | Job thành công / job dự kiến | Độ tin cậy vận hành |
| Backup freshness | Thời điểm bản sao hợp lệ mới nhất | Kiểm soát RPO |
| Restore test success | Restore test đạt / restore test thực hiện | Khả năng phục hồi đã kiểm chứng |
| Restore duration | Thời gian từ recovery start tới validation | So sánh RTO |
| Data validation pass rate | Đối tượng/control total đạt / đối tượng kiểm tra | Chất lượng phục hồi |
| Retention compliance | Bản sao tuân thủ retention / bản sao thuộc phạm vi | Tuân thủ chính sách |
| Backup storage capacity | Dung lượng đã dùng và tốc độ tăng | Rủi ro hết chỗ |
| Maintenance completion | Thay đổi hoàn tất trong window / thay đổi đã duyệt | Hiệu quả lịch |
| Change success rate | Thay đổi không cần rollback / thay đổi thực hiện | Chất lượng triển khai |
| Patch compliance | Thành phần đã patch theo policy / thành phần thuộc phạm vi | Mức độ cập nhật |
| Unplanned downtime | Thời gian gián đoạn ngoài kế hoạch | Ổn định dịch vụ |
| Runbook currency | Runbook đã rà soát đúng kỳ / runbook thuộc phạm vi | Mức sẵn sàng vận hành |

Không chỉ báo cáo tỷ lệ job Success. Cần kết hợp freshness, restore success, validation và RTO/RPO thực tế.

## 26. Ví dụ thực hành: restore database và xác nhận ERP

### 26.1. Bối cảnh

Đội vận hành cần kiểm tra khả năng phục hồi ERP trong môi trường cô lập. Một sự cố giả định được khai báo lúc 09:00. Bản sao và transaction log cho phép khôi phục dữ liệu đã commit mới nhất tới 08:56. Database và ứng dụng được khởi động lại lúc 09:42; smoke test kỹ thuật đạt lúc 09:50; Finance và Warehouse xác nhận đối soát nghiệp vụ lúc 10:05.

### 26.2. Nhiệm vụ

1. Xác định các thành phần phải khôi phục cùng database.
2. Giải thích vì sao replication không thay thế backup.
3. Tính actual RPO và actual RTO nếu tiêu chí phục hồi là business validation.
4. Xác định bằng chứng kỹ thuật và nghiệp vụ cần lưu.
5. Nêu các đối tượng cần đối soát trước khi cho phép người dùng truy cập.
6. Xác định cách xử lý giao dịch có trạng thái Unknown sau recovery point.
7. Lập maintenance checklist nếu cần cập nhật database hoặc application sau restore.

### 26.3. Dữ liệu kiểm tra mẫu

| Đối tượng | Kiểm tra |
| --- | --- |
| GL | Trial balance và posting period |
| AR/AP | Open items, payment status, due date |
| Inventory | Quantity theo warehouse/lot/UOM |
| Fixed assets | Gross cost, accumulated depreciation, NBV |
| Bank | Cash book và bank reconciliation state |
| Documents | Attachment và liên kết chứng từ |
| Integration | Queue, checkpoint và duplicate |
| Security | User role, privileged access và audit |

### 26.4. Tự đối chiếu

\[
\text{RTO} = 10{:}05 - 09{:}00 = 65\ \text{phút}
\]

\[
\text{RPO} = 09{:}00 - 08{:}56 = 4\ \text{phút}
\]

RTO dừng ở mốc business validation, không dừng tại 09:42 khi server vừa khởi động. Giao dịch sau 08:56 cần được đối chiếu theo trạng thái committed/pending/unknown trước khi replay. Nếu database restore đúng nhưng attachment, queue hoặc configuration không nhất quán, dịch vụ chưa đạt điều kiện mở lại.

## 27. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi backup Success là đủ | Không biết có restore được hay không | Restore rehearsal và business validation |
| Chỉ backup database | Mất file, config hoặc interface state | Backup scope theo dependency map |
| Coi replication là backup | Lỗi logic được sao chép sang replica | Có backup history và immutable/offsite copy |
| Không kiểm tra log chain | Không thể phục hồi tới điểm mong muốn | Theo dõi continuity và test PITR |
| Không bảo vệ backup credentials | Kẻ tấn công xóa cả production và backup | Tách quyền, MFA và immutable storage |
| Retention không có owner | Xóa quá sớm hoặc lưu quá hạn | Retention matrix và approval |
| Restore không cô lập | Có thể gửi giao dịch thử ra ngoài | Recovery environment và chặn endpoint thật |
| Chỉ kiểm tra tổng | Bỏ sót khóa bị hoán đổi hoặc duplicate | Reconcile theo business key |
| Không đo RTO/RPO | Không chứng minh đáp ứng mục tiêu | Ghi timestamp và recovery point |
| Patch không test trước | Lỗi phát sinh trong production | Test, approval và rollback |
| Bảo trì trùng business close | Gián đoạn quy trình trọng yếu | Liên kết maintenance và business calendar |
| Không kiểm tra sau bảo trì | Dịch vụ mở nhưng job/interface hỏng | Post-maintenance validation |
| Không cập nhật runbook | Đội BAU phụ thuộc cá nhân cũ | Knowledge transfer và review định kỳ |

## 28. Checklist bàn giao sao lưu, phục hồi và bảo trì

- [ ] Backup scope bao gồm database, file/document, config và trạng thái tích hợp cần thiết.
- [ ] Các dependency và system of record được xác định.
- [ ] Backup, snapshot, replication, archive và export được phân biệt.
- [ ] Phương pháp full/incremental/differential/log phù hợp nền tảng.
- [ ] Tần suất backup đáp ứng RPO được phê duyệt.
- [ ] Retention matrix có owner, approval và legal hold.
- [ ] Backup được mã hóa, phân quyền và bảo vệ khỏi cùng miền lỗi.
- [ ] Backup job có monitoring, alert và escalation.
- [ ] Integrity check và log chain được xác minh.
- [ ] Restore test chạy trong môi trường được phép.
- [ ] Database, file store, configuration và interface state nhất quán.
- [ ] Business validation đối chiếu GL, AR/AP, inventory, assets, bank và documents.
- [ ] Giao dịch sau recovery point được phân loại trước replay.
- [ ] Actual RTO/RPO được đo và so sánh với mục tiêu.
- [ ] Maintenance calendar có owner, approver, window và business blackout.
- [ ] Patch/change có test, backup, pre-check, post-check và rollback.
- [ ] Database, integration, certificate, batch và security maintenance có lịch.
- [ ] Truyền thông và escalation đã sẵn sàng.
- [ ] BAU đã được hướng dẫn và thực hành restore/maintenance.
- [ ] Runbook, evidence, known risk và action item đã bàn giao.

**Nguyên tắc cần nhớ:** backup chỉ đáng tin khi có thể khôi phục và xác minh được dữ liệu nghiệp vụ; maintenance chỉ an toàn khi được lập lịch cùng lịch kinh doanh, có phê duyệt, kiểm tra trước/sau và phương án rollback. Đội vận hành phải sở hữu được phạm vi sao lưu, quyền truy cập, lịch, runbook và bằng chứng, không phụ thuộc vào trí nhớ của nhóm triển khai.
