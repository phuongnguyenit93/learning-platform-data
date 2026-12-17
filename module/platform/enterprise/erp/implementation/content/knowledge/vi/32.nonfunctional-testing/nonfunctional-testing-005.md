# Sao lưu, phục hồi và xác nhận dữ liệu sau restore

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, ERP là hệ thống vận hành các quy trình liên phòng ban như tài chính, mua hàng, bán hàng, kho, sản xuất, nhân sự và tích hợp với ngân hàng, hóa đơn điện tử, WMS, MES hoặc CRM. Khi cơ sở dữ liệu hỏng, cấu hình sai, vùng cloud mất khả năng hoạt động, ransomware mã hóa dữ liệu hoặc một đợt triển khai gây lỗi nghiêm trọng, doanh nghiệp cần khôi phục hệ thống về một trạng thái có thể vận hành và kiểm chứng được.

**Backup** là việc tạo và lưu bản sao có thể dùng để phục hồi. **Restore** là quá trình đưa dữ liệu hoặc thành phần hệ thống từ bản sao về môi trường đích. **Recovery validation** là việc xác nhận sau restore rằng hệ thống mở được, dữ liệu nhất quán, giao dịch không bị mất/trùng ngoài phạm vi cho phép, quyền và tích hợp an toàn, các quy trình nghiệp vụ trọng yếu hoạt động đúng.

Bài học thuộc chương **Kiểm thử phi chức năng** của module **ERP_IMPLEMENTATION**. Trong tổng thể lập kế hoạch và triển khai ERP, năng lực backup/restore hỗ trợ kiểm soát dữ liệu khi migration, kiểm thử liên phòng ban, nghiệm thu, cutover và hỗ trợ vận hành. Bài tập trung vào ba lớp:

- **Sao lưu:** xác định phạm vi, RPO/RTO, loại backup, lịch, retention, mã hóa, bản sao bất biến và giám sát.
- **Phục hồi:** chọn điểm khôi phục, dựng lại các thành phần ERP, xử lý phụ thuộc, cô lập môi trường, khôi phục dữ liệu và mở dịch vụ theo thứ tự.
- **Xác nhận sau restore:** kiểm tra tính toàn vẹn kỹ thuật, số dư và trạng thái nghiệp vụ, tích hợp, bảo mật, hiệu năng và khả năng vận hành.

Sau bài học, người học có thể:

1. Phân biệt backup, replication, high availability, archive và disaster recovery.
2. Xác định RPO, RTO và phạm vi dữ liệu cần bảo vệ theo mức độ quan trọng nghiệp vụ.
3. Thiết kế chiến lược backup phù hợp với database, file, cấu hình, middleware và các thành phần ERP liên quan.
4. Lập runbook restore có kiểm soát, bao gồm point-in-time recovery và thứ tự phụ thuộc.
5. Xác nhận dữ liệu sau restore bằng kiểm tra kỹ thuật, đối soát nghiệp vụ và kiểm thử đầu cuối.
6. Đo thời gian phục hồi, độ mất dữ liệu, tỷ lệ thành công và lưu bằng chứng nghiệm thu.

**Nguyên tắc:** Một job backup báo SUCCESS chưa chứng minh doanh nghiệp có thể khôi phục. Chỉ coi khả năng phục hồi đã được kiểm chứng khi nhóm dự án thực hiện restore thử, kiểm tra dữ liệu và chứng minh quy trình vận hành đáp ứng RPO/RTO đã được phê duyệt.

## 2. Vì sao ERP cần kế hoạch backup và restore riêng?

ERP thường có nhiều thành phần liên kết. Một bản backup database có thể không chứa:

- Tài liệu scan, hợp đồng, ảnh, file đính kèm và chứng từ nằm ở object/file storage.
- Cấu hình ứng dụng, extension, workflow, form, report và bảng mapping.
- Integration flow, API configuration, message queue, certificate và secret.
- Identity/role mapping, service account và cấu hình kết nối.
- Dữ liệu của WMS, MES, ngân hàng, cổng thanh toán hoặc hệ thống SaaS bên ngoài.
- Các thay đổi phát sinh ở hệ thống khác sau thời điểm backup ERP.

Nếu chỉ restore database mà thiếu file đính kèm, chứng từ có thể mở nhưng không xem được bằng chứng. Nếu restore ERP về trước thời điểm một message đã được gửi sang WMS, ERP có thể không còn dấu vết gửi trong khi WMS đã xử lý; replay message một cách mù có thể tạo giao dịch lặp. Nếu khôi phục dữ liệu người dùng nhưng không khôi phục đúng cấu hình quyền, quyền truy cập có thể sai.

Vì vậy, phạm vi backup phải được xác định theo **dịch vụ nghiệp vụ đầu cuối**, không chỉ theo danh sách máy chủ hoặc database.

## 3. Phân biệt backup, replication, HA và archive

| Khái niệm | Mục đích | Giới hạn cần hiểu |
| --- | --- | --- |
| **Backup** | Lưu bản sao để phục hồi dữ liệu/hệ thống về một điểm đã chọn | Cần kiểm tra bản sao, retention, khóa mã hóa và khả năng restore |
| **Replication** | Sao chép thay đổi sang một hệ thống/vùng khác | Có thể sao chép cả thao tác xóa, hỏng dữ liệu hoặc ransomware |
| **High Availability (HA)** | Duy trì dịch vụ khi một thành phần lỗi | Không thay thế backup; lỗi logic có thể lan sang node dự phòng |
| **Archive** | Lưu dữ liệu dài hạn để tra cứu/tuân thủ | Không nhất thiết đáp ứng tốc độ phục hồi vận hành |
| **Disaster Recovery (DR)** | Khôi phục dịch vụ sau sự cố nghiêm trọng ở site/vùng/hạ tầng | Cần kế hoạch, tài nguyên, runbook, diễn tập và quyết định chuyển đổi |
| **Point-in-time recovery (PITR)** | Khôi phục dữ liệu đến một thời điểm cụ thể bằng backup và log | Phụ thuộc log chain, retention và khả năng chọn điểm trước khi lỗi xảy ra |

HA giúp giảm gián đoạn khi hỏng phần cứng hoặc node. Replication giúp có bản sao gần thời gian thực. Nhưng nếu người dùng xóa nhầm hàng loạt hoặc ransomware mã hóa dữ liệu, thay đổi xấu có thể được replicate ngay. Backup độc lập, bất biến và có lịch sử là lớp bảo vệ khác.

## 4. Business Impact Analysis và phạm vi dịch vụ

Trước khi chọn lịch backup, cần xác định tác động nếu từng dịch vụ bị gián đoạn.

### 4.1. Kiểm kê dịch vụ và dữ liệu

| Miền nghiệp vụ | Dữ liệu/thành phần cần bảo vệ | Tác động nếu không khôi phục |
| --- | --- | --- |
| General Ledger | Journal, balances, periods, ledger setup | Không chốt sổ, báo cáo tài chính sai hoặc chậm |
| AP/AR | Invoice, payment, receipt, open items | Không thanh toán/thu tiền hoặc ghi nhận trùng |
| Purchasing | PR, PO, supplier, approval history | Gián đoạn đặt hàng và nhận hàng |
| Sales | SO, pricing, customer, delivery status | Không xử lý đơn và giao hàng |
| Inventory | On-hand, reservation, lot/serial, movement | Sai tồn kho, xuất/nhập không kiểm soát |
| Manufacturing | BOM, routing, production order, WIP | Dừng hoặc mất khả năng truy vết sản xuất |
| HR/Payroll | Employee, time, payroll result | Ảnh hưởng nhân sự và chi trả |
| Integration | API, queues, mappings, offsets, certificates | Mất luồng dữ liệu hoặc replay sai |
| Document management | Invoice images, contracts, attachments | Thiếu chứng từ và bằng chứng |
| Identity/security | Roles, service accounts, audit configuration | Sai quyền hoặc không thể vận hành an toàn |

### 4.2. Xác định phạm vi theo phụ thuộc

Với mỗi dịch vụ, ghi:

- Thành phần chính và thành phần phụ thuộc.
- Data owner, system owner và service owner.
- Nguồn chuẩn (system of record) của từng miền dữ liệu.
- Vị trí lưu database, file, cấu hình và log.
- Tích hợp đi vào/đi ra và bên thứ ba liên quan.
- Cửa sổ backup, retention, RPO/RTO và yêu cầu pháp lý.
- Quy trình nghiệp vụ cần chạy được sau phục hồi.

Không mặc định tất cả thành phần có cùng RPO/RTO. Dịch vụ ghi sổ và thanh toán có thể cần điểm khôi phục chặt hơn kho dữ liệu báo cáo hoặc môi trường đào tạo.

## 5. RPO, RTO và thời gian gián đoạn cho phép

Hai chỉ số cốt lõi:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường đo bằng thời gian giữa thời điểm sự cố và điểm dữ liệu khôi phục.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ về mức hoạt động được xác định.

Có thể bổ sung:

- **MTPD/MAO:** khoảng gián đoạn tối đa doanh nghiệp có thể chịu trước khi tác động trở nên không chấp nhận được.
- **RLO (Recovery Level Objective):** mức dịch vụ/dữ liệu tối thiểu cần khôi phục, ví dụ chỉ khôi phục giao dịch lõi trước rồi mới mở báo cáo.
- **Service restoration target:** các mốc khôi phục từng chức năng theo thứ tự ưu tiên.

### 5.1. Ví dụ phân biệt

Nếu RPO được phê duyệt là 15 phút, điểm khôi phục không được cũ hơn quá 15 phút so với thời điểm sự cố theo cách đo đã thống nhất. Nếu RTO là 4 giờ, dịch vụ phải đạt tiêu chí “available for business” trong 4 giờ; việc máy chủ chỉ khởi động được chưa đủ.

RPO/RTO là mục tiêu nghiệp vụ cần được business owner, IT, Finance, risk và nhà cung cấp thống nhất. Không tự dùng 15 phút hoặc 4 giờ làm chuẩn cho mọi ERP.

### 5.2. Cách đo

\[
RPO_{actual}=T_{incident}-T_{recovery\ point}
\]

\[
RTO_{actual}=T_{service\ restored}-T_{incident}
\]

Phải định nghĩa rõ T_service_restored: có thể là thời điểm người dùng được phép thực hiện giao dịch lõi sau khi kiểm tra và phê duyệt, không phải thời điểm VM/database bật lên.

## 6. Xây dựng ma trận backup theo dữ liệu

Một ma trận cơ bản:

| Thành phần | Cách bảo vệ có thể dùng | Điểm cần xác minh |
| --- | --- | --- |
| ERP database | Full/incremental backup, transaction log, snapshot nhất quán | PITR, log chain, consistency, encryption |
| Application/configuration | Versioned config, image/package, export được hỗ trợ | Phiên bản tương thích với database |
| Attachments/document store | Object/file backup, versioning, immutable copy | Quan hệ document ID, checksum và retention |
| Integration platform | Export integration artifacts/config, backup queue/state theo hỗ trợ | Không replay message cũ ngoài ý muốn |
| API gateway/network | Export policy, route, certificate metadata | Secret và private key được bảo vệ riêng |
| Identity/access | Backup cấu hình role, group, service account, federation metadata | Khôi phục quyền an toàn, không mở rộng mặc định |
| Reports/analytics | Metadata, semantic model, extract theo nhu cầu | Không nhầm dữ liệu tái tạo được với system of record |
| Encryption keys/secrets | Key management và recovery escrow theo policy | Có thể giải mã bản backup sau sự cố |
| Monitoring/audit | Config, alert rules, log retention cần thiết | Khả năng điều tra và bằng chứng sau restore |

Backup cần được thiết kế cho từng thành phần. Có thể dùng công cụ quản lý backup tập trung nhưng phải chứng minh từng loại dữ liệu được bao phủ.

## 7. Các loại backup và cách chọn

### 7.1. Full backup

Sao lưu toàn bộ tập dữ liệu thuộc phạm vi. Dễ hiểu khi phục hồi nhưng có thể tốn thời gian, dung lượng và băng thông. Thường dùng làm nền cho chuỗi backup tiếp theo.

### 7.2. Incremental backup

Chỉ lưu thay đổi kể từ lần backup gần nhất (full hoặc incremental tùy nền tảng). Tiết kiệm dung lượng và thời gian tạo, nhưng restore có thể phải ghép full cùng nhiều incremental theo đúng thứ tự.

### 7.3. Differential backup

Lưu thay đổi kể từ full backup gần nhất. Mỗi differential có thể lớn dần theo thời gian; restore thường cần full và differential được chọn.

### 7.4. Transaction log backup

Lưu các log giao dịch để phục hồi tới thời điểm cụ thể. Cần bảo đảm log chain liên tục, retention đủ dài và quy trình xử lý khi log backup bị thiếu.

### 7.5. Snapshot

Ảnh chụp volume, database hoặc máy ảo tại một thời điểm. Snapshot có thể rất nhanh nhưng không mặc nhiên application-consistent, không nhất thiết độc lập khỏi storage gốc và có thể bị xóa cùng môi trường nếu quyền quản trị không tách biệt.

### 7.6. Export logic

Xuất dữ liệu qua API, công cụ migration hoặc chức năng export được hỗ trợ. Hữu ích cho một số cấu hình/danh mục nhưng có thể không giữ đầy đủ transaction history, trạng thái nội bộ, sequence hoặc quan hệ phức tạp.

Không có một loại backup phù hợp cho mọi thành phần. Chọn dựa trên RPO/RTO, kích thước, tần suất thay đổi, khả năng restore và tài liệu của nền tảng.

## 8. Nhất quán dữ liệu: crash-consistent và application-consistent

### 8.1. Crash-consistent

Tương đương ảnh chụp trạng thái như sau một lần mất điện đột ngột. Database có thể phải chạy crash recovery khi mở. Cách này có thể phù hợp với một số workload nhưng không bảo đảm các ứng dụng liên quan đã hoàn tất giao dịch hoặc flush dữ liệu.

### 8.2. Application-consistent

Ứng dụng/database được đưa về trạng thái nhất quán theo cơ chế hỗ trợ, ví dụ checkpoint, quiesce, freeze/thaw hoặc backup API. Mục tiêu là bảo đảm dữ liệu được ghi và metadata cần thiết phù hợp tại thời điểm backup.

### 8.3. Nhất quán xuyên nhiều thành phần

ERP có thể ghi database và file đính kèm ở hai kho khác nhau. Nếu backup database trước, file sau, trong khoảng giữa có chứng từ mới được tạo, database có thể trỏ tới file chưa nằm trong bản backup. Cần:

- Dùng snapshot coordination hoặc application quiesce khi nền tảng hỗ trợ.
- Lưu manifest/sequence/timestamp cho từng thành phần.
- Có quy tắc xử lý file được tạo trong cửa sổ backup.
- Kiểm tra tham chiếu sau restore và phát hiện attachment thiếu.
- Chấp nhận rõ giới hạn nếu không thể có snapshot phân tán nguyên tử.

Không gọi một tập backup rời rạc là “consistent recovery point” nếu chưa chứng minh các thành phần liên kết cùng một ranh giới dữ liệu.

## 9. Backup database ERP

Database thường là nguồn dữ liệu giao dịch chính nên cần:

- Full backup theo lịch đã duyệt.
- Incremental/differential theo khả năng sản phẩm.
- Transaction log backup đủ thường xuyên cho RPO.
- Kiểm tra backup chain và log sequence.
- Mã hóa khi lưu/truyền.
- Lưu bản sao ở failure domain khác.
- Kiểm tra database consistency theo công cụ được hỗ trợ.
- Kiểm tra restore thử trên môi trường cô lập.

### 9.1. Kiểm tra trước backup

- Phiên bản database và dung lượng.
- Cấu hình recovery model/logging.
- Dung lượng backup destination và retention.
- Tình trạng job trước, log chain và cảnh báo.
- Quota/băng thông và cửa sổ chạy.
- Khóa mã hóa và quyền tài khoản backup.

### 9.2. Kiểm tra sau backup

- Job hoàn tất và có backup catalog/manifest.
- Kích thước, checksum hoặc cơ chế integrity được hỗ trợ.
- Thời điểm backup và phạm vi database đúng.
- Transaction log sequence liên tục theo yêu cầu.
- Bản sao đã được sao chép tới vị trí độc lập.
- Có cảnh báo nếu thiếu bản backup hoặc quá tuổi.

Thông báo SUCCESS của scheduler chỉ là một tín hiệu. Cần kiểm tra khả năng đọc và restore của artifact.

## 10. Bảo vệ file, tài liệu và dữ liệu phi cấu trúc

ERP có thể lưu invoice image, hợp đồng, chứng từ scan, ảnh sản phẩm, file thiết kế, nhãn, bản vẽ hoặc tài liệu chất lượng bên ngoài database.

Đối với mỗi kho file:

- Xác định storage account/bucket/share và chủ sở hữu.
- Sao lưu nội dung cùng metadata và quyền truy cập cần thiết.
- Giữ document ID, path/key, version và quan hệ với chứng từ ERP.
- Dùng checksum hoặc manifest để phát hiện file thiếu/hỏng.
- Xác định retention, legal hold và quy định xóa.
- Thử mở file sau restore từ giao diện nghiệp vụ.

Không chỉ kiểm tra số lượng file. Cần kiểm tra file có mở được, đúng nội dung, đúng phiên bản và đúng chứng từ tham chiếu.

## 11. Backup cấu hình, extension và tích hợp

Các thành phần cần xem xét:

- Extension, custom code, package, transport và phiên bản triển khai.
- Workflow, approval rule, form, report, print layout và mapping.
- API gateway, endpoint, routing, integration flow và schema.
- Message queue, topic, offset, dead-letter queue và trạng thái xử lý.
- Certificate, key reference, secret identifier và cấu hình rotate.
- Network route, firewall policy, DNS, private endpoint và allowlist.
- Scheduler, job definition và lịch chạy.

Secret/private key cần được quản lý theo quy trình key management; không đưa plaintext vào file cấu hình hoặc tài liệu backup thông thường. Phải có cách khôi phục key được phê duyệt, nếu không bản backup mã hóa có thể không giải mã được.

### 11.1. Không restore rồi phát lại tất cả message

Queue hoặc integration state sau restore có thể chứa message đã được hệ thống ngoài xử lý trước sự cố. Trước khi bật consumer:

1. Giữ outbound/inbound flow ở trạng thái kiểm soát.
2. Đối chiếu message ID, business key và trạng thái tại hệ thống ngoài.
3. Phân loại message đã xử lý, chưa xử lý, đang chờ và không xác định.
4. Chỉ replay theo policy idempotency và phê duyệt.
5. Theo dõi duplicate và reconciliation sau khi mở flow.

Đặc biệt, không để môi trường restore tự động gửi lại payment, bank instruction, invoice, shipment hoặc sales order ra production.

## 12. Lịch backup, retention và bản sao độc lập

### 12.1. Lịch backup

Lịch cần dựa trên tốc độ thay đổi dữ liệu và RPO:

- Full backup theo lịch phù hợp với kích thước và khả năng restore.
- Incremental/differential theo chiến lược nền tảng.
- Transaction log backup theo RPO và năng lực database.
- File/object backup theo thay đổi và versioning.
- Backup cấu hình sau mỗi thay đổi được phê duyệt.
- Backup trước release, migration hoặc thay đổi rủi ro cao.

Backup trước release không thay thế lịch backup thường xuyên. Nó tạo điểm phục hồi gần trước thay đổi lớn.

### 12.2. Retention

Thiết kế retention theo:

- Yêu cầu kế toán, kiểm toán và pháp lý.
- Thời gian phát hiện lỗi tiềm ẩn.
- Nhu cầu khôi phục theo ngày/tuần/tháng.
- Chi phí lưu trữ và khả năng phục hồi.
- Data classification và quyền riêng tư.
- Legal hold hoặc điều tra sự cố.

Không xóa bản backup cũ trước khi xác nhận chuỗi backup mới có thể restore và retention policy cho phép.

### 12.3. Mô hình 3-2-1-1-0

Một nguyên tắc tham khảo:

- **3** bản dữ liệu: bản đang vận hành và ít nhất hai bản sao.
- **2** loại phương tiện hoặc failure domain độc lập.
- **1** bản sao ngoài site/vùng chính.
- **1** bản sao offline hoặc immutable có kiểm soát.
- **0** lỗi chưa được phát hiện trong quá trình kiểm tra integrity/restore theo kế hoạch.

Đây là nguyên tắc thiết kế tham khảo, không phải chứng nhận tự động. Cần kiểm tra quyền xóa, tài khoản quản trị, khóa mã hóa và khả năng truy cập bản sao khi identity provider chính bị sự cố.

## 13. Mã hóa, khóa và quyền truy cập backup

Backup thường chứa dữ liệu nhạy cảm: lương, thông tin khách hàng, giá mua, tài khoản ngân hàng, dữ liệu cá nhân và bí mật thương mại.

### 13.1. Bảo vệ dữ liệu

- Mã hóa khi truyền và khi lưu theo chính sách.
- Phân loại dữ liệu và giới hạn người được khôi phục/xuất.
- Mask hoặc pseudonymize dữ liệu khi restore sang môi trường thử nếu phù hợp.
- Kiểm soát download, copy và chia sẻ backup.
- Ghi audit cho restore, delete, export và key access.
- Quản lý khóa tách biệt với bản backup.

### 13.2. Separation of duties

Người quản trị ERP không nên mặc nhiên có quyền xóa mọi bản backup. Người vận hành backup không nên tự phê duyệt restore production nếu chính sách yêu cầu kiểm soát kép.

Tách vai trò:

- Backup operator.
- Storage/immutability administrator.
- Key custodian.
- Restore operator.
- Data/business approver.
- Security incident lead.

### 13.3. Break-glass access

Khi identity provider chính bị lỗi, quy trình khẩn cấp phải có tài khoản/quyền phục hồi được kiểm soát riêng, xác thực mạnh, lưu giữ an toàn và audit. Kiểm thử khả năng truy cập break-glass định kỳ nhưng không dùng nó như tài khoản dùng chung hàng ngày.

## 14. Kiểm chứng backup trước khi cần dùng

Một bản backup chỉ được xem là có thể phục hồi khi đã kiểm tra artifact và thực hiện restore test phù hợp.

### 14.1. Các cấp kiểm tra

| Cấp | Kiểm tra | Bằng chứng |
| --- | --- | --- |
| 1. Job | Job chạy đúng lịch và không báo lỗi | Scheduler/job log |
| 2. Artifact | File/object tồn tại, kích thước hợp lý, catalog có entry | Backup manifest |
| 3. Integrity | Checksum, verify hoặc công cụ kiểm tra định dạng | Integrity result |
| 4. Chain | Full/incremental/log chain liên tục | Chain/sequence report |
| 5. Restore | Phục hồi được vào môi trường thử | Restore log |
| 6. Application | Ứng dụng mở được và truy vấn dữ liệu | Smoke test |
| 7. Business | Đối soát số liệu và quy trình trọng yếu | Reconciliation/sign-off |

### 14.2. Restore drill

Định kỳ chọn một bản backup theo mẫu và phục hồi vào môi trường cô lập. Ghi:

- Backup ID và recovery point.
- Thời điểm bắt đầu/kết thúc từng bước.
- Phiên bản database/application.
- Lỗi và cách khắc phục.
- Kết quả integrity, smoke test và reconciliation.
- RPO/RTO thực tế.
- Người thực hiện và người phê duyệt.

Không chỉ restore bản mới nhất; cần kiểm tra khả năng dùng bản lưu trữ dài hạn và khả năng phục hồi khi mất vùng chính.

## 15. Các kiểu restore

### 15.1. Full system restore

Khôi phục toàn bộ dịch vụ gồm database, application, file, cấu hình, integration và thành phần phụ thuộc. Dùng khi môi trường chính mất hoặc hỏng diện rộng.

### 15.2. Database restore

Khôi phục database từ full + incremental/differential + log theo chuỗi. Cần xác định điểm dừng trước lỗi hoặc trước giao dịch gây hỏng.

### 15.3. Point-in-time recovery

Khôi phục database tới thời điểm cụ thể, ví dụ ngay trước thao tác xóa nhầm hoặc lỗi dữ liệu. Cần log chain đầy đủ và xác định chính xác thời điểm giao dịch xấu xảy ra.

### 15.4. Partial/object-level restore

Khôi phục một bảng, file hoặc đối tượng. Cần kiểm tra quan hệ khóa ngoại, sequence, attachment reference và tác động đến dữ liệu phát sinh sau điểm backup. Không phải ERP/database nào cũng hỗ trợ object-level restore an toàn.

### 15.5. Cross-region/cross-site recovery

Khôi phục ở vùng hoặc site khác. Cần kiểm tra DNS, network, identity, key, certificate, license, capacity và endpoint. Có backup ở vùng khác nhưng không có quyền truy cập hoặc key giải mã vẫn không thể phục hồi.

## 16. Chọn recovery point

Không phải lúc nào bản backup gần nhất cũng là điểm khôi phục tốt nhất. Nếu lỗi logic hoặc mã độc đã tồn tại trước đó, restore gần nhất có thể mang lỗi trở lại.

Quy trình chọn điểm:

1. Xác định thời điểm phát hiện và khoảng thời gian có thể đã bị ảnh hưởng.
2. Xác định thời điểm bắt đầu lỗi hoặc thay đổi gây hỏng.
3. Kiểm tra backup, log chain và bản sao có nằm trong phạm vi bị ảnh hưởng không.
4. Chọn recovery point trước thời điểm lỗi với RPO được phê duyệt.
5. Kiểm tra dữ liệu giao dịch hợp lệ phát sinh sau recovery point và cách replay/nhập bù.
6. Business owner/incident lead phê duyệt điểm khôi phục.

Nếu restore về trước thời điểm hiện tại, các giao dịch hợp lệ sau recovery point có thể bị mất khỏi ERP. Cần danh sách giao dịch để nhập bù hoặc đối soát từ hệ thống nguồn, theo quy trình kiểm soát.

## 17. Runbook restore: chuẩn bị và cô lập

### 17.1. Kích hoạt

Restore production cần incident/DR record, mức độ nghiêm trọng, người có thẩm quyền và phạm vi dịch vụ. Ghi rõ:

- Sự cố và thời điểm phát hiện.
- Hệ thống/pháp nhân/kho/quy trình bị ảnh hưởng.
- Recovery point đề xuất.
- RPO/RTO mục tiêu.
- Nguồn backup và bản sao được chọn.
- Người chỉ huy, người vận hành và người phê duyệt.
- Rủi ro giao dịch trong thời gian gián đoạn.

### 17.2. Cô lập môi trường

Trước khi mở môi trường restore:

- Tắt hoặc chặn outbound integration.
- Ngăn kết nối tới ngân hàng, payment gateway và đối tác production.
- Ngăn scheduler/job tự động phát lệnh.
- Cô lập queue consumer và xác định offset.
- Kiểm soát DNS/URL để người dùng không ghi nhầm vào môi trường cũ.
- Đảm bảo không có hai hệ thống cùng nhận quyền ghi cho một phạm vi dữ liệu.
- Dùng tài khoản restore riêng và ghi audit.

Môi trường restore thử phải tách biệt production. Không dùng dữ liệu phục hồi để gửi thật lệnh thanh toán, đơn mua hoặc thông báo khách hàng.

## 18. Trình tự phục hồi hệ thống ERP

Thứ tự phụ thuộc kiến trúc, nhưng một trình tự tham khảo:

1. Khôi phục nền tảng hạ tầng, network, DNS và storage.
2. Khôi phục key management/secret theo quy trình khẩn cấp.
3. Khôi phục database và transaction log tới recovery point đã duyệt.
4. Chạy kiểm tra database integrity và recovery.
5. Khôi phục application/runtime đúng phiên bản tương thích.
6. Khôi phục cấu hình, extension, workflow và mapping.
7. Khôi phục file/document store và xác minh tham chiếu.
8. Khôi phục integration configuration nhưng giữ flow ở trạng thái chặn.
9. Khôi phục identity, role và service account theo ma trận quyền đã duyệt.
10. Khởi động dịch vụ theo thứ tự dependency.
11. Chạy kiểm tra kỹ thuật và nghiệp vụ.
12. Đối soát message/payment/transaction với hệ thống bên ngoài.
13. Phê duyệt mở người dùng và outbound integration từng bước.

Không áp dụng thứ tự máy móc nếu nhà cung cấp có runbook riêng. Ví dụ, database managed service có thể cần được restore bằng control plane; key management có thể cần sẵn sàng trước khi mount backup mã hóa.

### 18.1. Cổng quyết định trước khi mở dịch vụ

~~~mermaid
flowchart TD
    A["Kích hoạt incident/DR"] --> B["Chọn recovery point và bản backup"]
    B --> C{"Backup, key và log chain hợp lệ?"}
    C -->|Không| D["Chọn bản/điểm khác hoặc phương án recovery đã duyệt"]
    D --> B
    C -->|Có| E["Restore trong môi trường cô lập"]
    E --> F["Kiểm tra database, application, file và cấu hình"]
    F --> G{"Kiểm tra kỹ thuật đạt?"}
    G -->|Không| H["Điều tra, restore lại hoặc mở recovery exception"]
    H --> E
    G -->|Có| I["Đối soát dữ liệu nghiệp vụ và recovery gap"]
    I --> J["Đối chiếu queue, payment và hệ thống ngoài"]
    J --> K{"Security, business và integration sign-off đạt?"}
    K -->|Không| L["Giữ dịch vụ/luồng ở trạng thái cô lập, xử lý exception"]
    L --> I
    K -->|Có| M["Mở dịch vụ theo phạm vi và theo dõi hypercare"]
~~~

Không được bỏ qua cổng xác nhận để rút ngắn thời gian. Nếu một tiêu chí trọng yếu chưa đạt, incident/DR lead và business owner phải quyết định tiếp tục cô lập, phục hồi lại hay chấp nhận ngoại lệ theo thẩm quyền.

## 19. Khôi phục database và point-in-time recovery

### 19.1. Chuỗi phục hồi

Một quy trình tổng quát:

1. Chọn full backup làm nền.
2. Áp dụng incremental/differential theo đúng chuỗi.
3. Áp dụng transaction log liên tục theo thứ tự.
4. Dừng tại recovery point được phê duyệt.
5. Chạy recovery/consistency check theo công cụ database.
6. Mở database ở trạng thái phù hợp cho kiểm thử.
7. Lưu log, backup ID, sequence và recovery timestamp.

Nếu thiếu một log bắt buộc, không tự bỏ qua rồi tuyên bố phục hồi đúng điểm. Phải chọn recovery point sớm hơn có chuỗi đầy đủ hoặc thực hiện phương án được vendor hỗ trợ.

### 19.2. Chọn thời điểm trước giao dịch lỗi

Ví dụ người dùng xóa nhầm một nhóm master lúc 14:18. Nhóm phục hồi cần xác định commit time, transaction ID hoặc log position của thao tác xóa. Recovery point phải ở trước giao dịch đó, đồng thời cần đánh giá các giao dịch hợp lệ phát sinh sau điểm này.

### 19.3. Không sửa trực tiếp dữ liệu sau restore để “làm khớp”

Nếu dữ liệu sau restore sai, ghi nhận defect và dùng quy trình sửa dữ liệu có phê duyệt. Không chạy SQL tùy tiện trên database ERP đóng gói nếu nhà cung cấp không hỗ trợ; ưu tiên API, công cụ quản trị, migration utility hoặc chức năng nghiệp vụ được công bố.

## 20. Khung xác nhận sau restore

Xác nhận sau restore cần bao phủ nhiều lớp:

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Infrastructure | Hạ tầng, storage, network và DNS hoạt động? | Health check, resource status |
| Database | Database mở, integrity check đạt và recovery point đúng? | DB log, consistency report |
| Application | Người dùng đăng nhập và chức năng lõi chạy? | Smoke test, application log |
| Data | Bản ghi, quan hệ, số dư và trạng thái nhất quán? | Counts, control totals, reconciliation |
| Integration | Message/offset/trạng thái với đối tác được kiểm soát? | Queue report, partner confirmation |
| Security | Quyền, secret, certificate và audit đúng? | Access test, security review |
| Performance | Latency/throughput đủ để vận hành? | Load/smoke metrics |
| Operations | Monitoring, backup tiếp theo, runbook và support hoạt động? | Dashboard, alert test, handover |

### 20.1. Thứ tự xác nhận

Không mở tất cả người dùng ngay khi database online. Đi theo thứ tự:

1. Kiểm tra nền tảng và database.
2. Kiểm tra application và cấu hình.
3. Kiểm tra dữ liệu và quan hệ.
4. Kiểm tra quyền và bảo mật.
5. Kiểm tra quy trình nghiệp vụ trọng yếu bằng dữ liệu kiểm soát.
6. Kiểm tra tích hợp trong chế độ an toàn.
7. Đối soát giao dịch với các hệ thống ngoài.
8. Phê duyệt mở dịch vụ theo phạm vi.

## 21. Xác nhận tính toàn vẹn database

Kiểm tra theo khả năng database và hướng dẫn nhà cung cấp:

- Database recovery hoàn tất không có lỗi chưa xử lý.
- Datafile, index và transaction log ở trạng thái hợp lệ.
- Integrity/consistency check đạt hoặc ngoại lệ được đánh giá.
- Constraint, referential integrity và sequence/identity đúng.
- Schema version phù hợp với application version.
- Số bản ghi trọng yếu và partition/table cần thiết tồn tại.
- Không có transaction chưa hoàn tất gây trạng thái không nhất quán.
- Recovery point/time được ghi nhận và khớp phê duyệt.

Không chạy công cụ sửa chữa destructive trên production restore chỉ để xóa lỗi kiểm tra. Phải giữ bản gốc, chụp bằng chứng và theo quy trình vendor/DBA.

## 22. Xác nhận dữ liệu nghiệp vụ

Database có thể hợp lệ về cấu trúc nhưng dữ liệu nghiệp vụ vẫn sai hoặc thiếu. Cần xác nhận theo miền:

### 22.1. General Ledger

- Trial balance theo ledger, company code, currency và kỳ.
- Tổng debit/credit và số dư đầu/cuối kỳ.
- Journal ID, posting status và document sequence.
- Kỳ kế toán mở/đóng đúng.
- Các bút toán cuối kỳ và tài khoản kiểm soát.

### 22.2. AP/AR

- Tổng công nợ theo vendor/customer và currency.
- Open invoices, credit notes, payments, receipts và unapplied amounts.
- Trạng thái thanh toán, clearing và due date.
- Không phát sinh chứng từ thanh toán lặp do replay sau restore.

### 22.3. Inventory

- On-hand theo item, warehouse, bin, lot, serial và stock status.
- Reservation, blocked stock, quality inspection và in-transit.
- Tổng lượng theo UOM và giá trị tồn kho theo valuation.
- Không mất hoặc lặp goods movement.

### 22.4. Purchasing/Sales

- PR/PO/SO còn mở và trạng thái approval.
- Số lượng đặt, nhận, giao và còn lại.
- Liên kết header/line, delivery, invoice và đối tác.
- Không tự gửi lại đơn hoặc shipment đã được hệ ngoài xử lý.

### 22.5. Manufacturing/HR và dữ liệu khác

- Production order, WIP, BOM/routing version và material issue.
- Employee master, time, payroll period và trạng thái tính lương.
- Attachments, approval history và audit trail.
- Báo cáo trọng yếu và dữ liệu phụ thuộc.

Các control total phải được lấy từ nguồn tin cậy tại cùng recovery point hoặc từ nguồn đối chiếu được phê duyệt. Không so dữ liệu đã restore với báo cáo nguồn ở một thời điểm khác mà không giải thích delta.

## 23. Xác nhận dữ liệu tích hợp và tránh replay trùng

Đây là bước rất quan trọng với ERP tích hợp nhiều hệ thống.

### 23.1. Đối chiếu trạng thái message

Với từng interface, lập danh sách:

- Message đã gửi và được hệ đích xác nhận.
- Message đã gửi nhưng chưa có ACK cuối.
- Message chưa gửi.
- Message bị reject hoặc nằm trong DLQ.
- Message đã được replay.
- Message được tạo sau recovery point ở hệ thống ngoài.

Giữ message ID, business key, correlation ID, target reference, trạng thái và thời điểm. Nếu ERP restore về trước khi message được đánh dấu SENT nhưng WMS đã xử lý, cần xác minh WMS trước khi phát lại.

### 23.2. Tạm dừng outbound và xử lý từng nhóm

- Giữ outbound queue ở trạng thái pause cho đến khi reconciliation đạt.
- Không bật scheduler gửi payment, bank file, invoice hoặc shipment tự động.
- So sánh business key và idempotency key với hệ thống ngoài.
- Với message đã xử lý ở đích, cập nhật lại trạng thái/reference trong ERP theo quy trình được hỗ trợ.
- Với message chưa xử lý, replay sau phê duyệt.
- Với trạng thái unknown, giữ ngoại lệ để xác minh.

### 23.3. Kiểm tra inbound

Inbound message có thể được gửi lại sau restore. Consumer phải có idempotency/deduplication theo business key/event ID. Đối chiếu offset/checkpoint và dữ liệu đã commit trước khi mở consumer.

Không tăng tốc replay toàn bộ queue để “bắt kịp” trước khi xác định các message đã xử lý ở hệ ngoài.

## 24. Xác nhận bảo mật sau restore

Sau restore, kiểm tra:

- Tài khoản đặc quyền, service account và quyền quản trị.
- Role/group mapping và phạm vi pháp nhân/kho.
- User bị khóa/đã nghỉ việc có được khôi phục ngoài ý muốn không.
- Secret/certificate có còn hiệu lực và đúng môi trường.
- Firewall, endpoint, DNS và allowlist có trỏ nhầm production hay không.
- Audit log và security monitoring có hoạt động.
- Tài khoản break-glass được kiểm soát.
- Backup/restore operator và key custodian không có quyền vượt nhu cầu.

Restore từ backup cũ có thể khôi phục cả user/role đã bị thu hồi sau thời điểm đó. Vì vậy, quyền phải được đối chiếu với nguồn IAM hiện hành và phê duyệt trước khi mở cho người dùng.

## 25. Smoke test, functional test và performance sanity check

Sau restore, chạy tập kiểm thử tối thiểu theo mức độ quan trọng:

- Đăng nhập và kiểm tra quyền.
- Mở dashboard và truy vấn chứng từ trọng yếu.
- Tạo/đọc/cập nhật một giao dịch kiểm thử trong môi trường được phép.
- Chạy approval workflow mẫu.
- In/xuất chứng từ và mở file đính kèm.
- Kiểm tra báo cáo tài chính/tồn kho.
- Kiểm tra interface ở chế độ sandbox hoặc mock.
- Đo thời gian phản hồi và tài nguyên ở tải kiểm tra đã xác định.

Không tạo giao dịch thật nếu chưa được phê duyệt. Dùng dữ liệu test hoặc quy trình giao dịch kiểm soát, sau đó xác nhận dữ liệu thử không đi vào sổ thật.

## 26. Ví dụ diễn tập: phục hồi database ERP

### 26.1. Giả định bài tập

Một doanh nghiệp giả định phê duyệt:

- RPO mục tiêu: **15 phút**.
- RTO mục tiêu: **4 giờ**.
- Full backup gần nhất hoàn tất lúc **01:00**.
- Transaction log backup được lưu theo chu kỳ **5 phút**.
- Sự cố phát hiện lúc **14:20**.
- Nhóm DBA xác định recovery point an toàn gần nhất là **14:15**.
- Dịch vụ chỉ được coi là phục hồi khi database, ứng dụng, dữ liệu trọng yếu, quyền và tích hợp đã qua kiểm tra.

Các con số chỉ phục vụ diễn tập, không phải chuẩn mặc định của ERP.

### 26.2. Tính RPO thực tế

\[
RPO_{actual}=14{:}20-14{:}15=5\ \text{phút}
\]

So với mục tiêu 15 phút, RPO thực tế đạt trong giả định này.

### 26.3. Timeline restore

| Thời điểm | Công việc |
| --- | --- |
| 14:20 | Phát hiện sự cố, mở incident và chặn ghi dữ liệu |
| 14:30 | Chọn recovery point 14:15, xác nhận backup/log chain |
| 15:00 | Khôi phục database và log tới 14:15 |
| 15:30 | Integrity check và xác nhận database |
| 16:00 | Khôi phục application/config/file phụ thuộc |
| 16:30 | Smoke test và đối soát GL/AP/AR/Inventory |
| 17:00 | Đối chiếu message/outbound với hệ thống ngoài |
| 17:20 | Business/IT sign-off và mở dịch vụ theo phạm vi |

\[
RTO_{actual}=17{:}20-14{:}20=3\ \text{giờ}
\]

RTO thực tế đạt mục tiêu 4 giờ trong ví dụ. Nếu chỉ tính database online lúc 15:30 thì không được báo RTO 70 phút, vì dịch vụ chưa qua xác nhận và chưa sẵn sàng cho người dùng.

### 26.4. Kiểm tra dữ liệu sau restore

- Trial balance và control totals khớp tại recovery point 14:15.
- Các giao dịch hợp lệ từ 14:15 đến 14:20 được liệt kê từ nguồn tin cậy để đánh giá nhập bù.
- PO/SO/GR/AP/AR không có chứng từ lặp do replay.
- Attachment tham chiếu được mở và checksum phù hợp.
- Queue outbound còn pause cho đến khi đối chiếu xong.
- User/role được rà soát theo IAM hiện hành.
- Backup mới được thực hiện sau khi hệ thống phục hồi và lịch backup tiếp tục bình thường.

## 27. Xử lý giao dịch phát sinh sau recovery point

Restore về một điểm trong quá khứ có thể làm mất những giao dịch hợp lệ được ghi sau điểm đó. Không được tùy tiện lấy toàn bộ giao dịch từ hệ thống khác và nhập lại vì có thể có giao dịch đã được xử lý ở ERP trước sự cố hoặc đã phát ra ngoài.

### 27.1. Lập recovery gap register

Mỗi giao dịch trong khoảng từ recovery point đến thời điểm sự cố cần:

- Source system và business key.
- Loại chứng từ và pháp nhân.
- Thời điểm tạo, duyệt, gửi, commit và ACK.
- Trạng thái ở ERP trước sự cố nếu có log.
- Trạng thái ở hệ thống ngoài.
- Có được khôi phục từ log hay phải nhập bù?
- Owner, quyết định và bằng chứng.

### 27.2. Phân loại

| Trạng thái | Cách xử lý |
| --- | --- |
| Chỉ tồn tại ở hệ thống nguồn, chưa gửi ERP | Đưa vào luồng inbound sau khi mở và kiểm tra idempotency |
| ERP đã commit nhưng bị mất khỏi recovery point | Đối chiếu target/system ngoài và nhập bù có kiểm soát |
| ERP đã gửi outbound, hệ đích đã xử lý | Khôi phục tham chiếu/trạng thái, không gửi lại |
| ERP gửi outbound nhưng không rõ đích đã xử lý chưa | UNKNOWN, tra cứu trước replay |
| Giao dịch bị hủy/đảo sau recovery point | Lấy trạng thái cuối từ nguồn có thẩm quyền và xử lý theo version |
| Giao dịch tài chính đã ghi nhận ở sổ ngoài | Finance xác nhận phương án đối chiếu và bút toán |

### 27.3. Phê duyệt nhập bù

Nhập bù phải có nguồn dữ liệu được xác nhận, khóa chống trùng, quy tắc ngày hạch toán và owner nghiệp vụ. Sau nhập bù, chạy reconciliation lại theo số lượng, giá trị, trạng thái và tham chiếu.

## 28. Kiểm thử backup/restore và DR

Không chỉ thử backup job. Cần có nhiều mức diễn tập:

| Loại test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Backup verification | Kiểm tra artifact và chain | Checksum, catalog, log sequence |
| File/object restore | Xác nhận file và metadata | Mở attachment từ chứng từ |
| Database restore | Xác nhận database có thể phục hồi | Restore full + log vào sandbox |
| PITR test | Khôi phục trước một giao dịch lỗi | Chọn recovery point theo timestamp |
| Application recovery | Dựng lại runtime và config | Mở chức năng ERP sau DB restore |
| Integration recovery | Tránh message/payment replay sai | Pause queue, reconcile, replay có duyệt |
| Full DR exercise | Phục hồi dịch vụ tại failure domain khác | Dựng site/vùng dự phòng |
| Cyber recovery drill | Khôi phục từ bản sạch sau sự cố bảo mật | Clean room, key recovery, credential reset |
| Tabletop exercise | Kiểm tra quyết định và giao tiếp | Mô phỏng mất site/identity/backup |

### 28.1. Tần suất

Tần suất phải dựa trên criticality, RPO/RTO, thay đổi kiến trúc, yêu cầu pháp lý và hợp đồng vendor. Có thể kiểm tra integrity thường xuyên, restore mẫu theo lịch, diễn tập full DR định kỳ và chạy test bổ sung sau thay đổi lớn.

Không tự đặt một tần suất chung cho mọi tổ chức. Phải ghi lịch, owner, tiêu chí, phạm vi và cách xử lý nếu test thất bại.

### 28.2. Bộ test case mẫu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **NFR-BR-01** | Tạo full backup theo lịch | Artifact, catalog và manifest đúng phạm vi |
| **NFR-BR-02** | Restore full + incremental/differential | Khôi phục đúng chuỗi và database mở hợp lệ |
| **NFR-BR-03** | Restore full + transaction log tới PITR | Recovery point đúng thời điểm được duyệt |
| **NFR-BR-04** | Thiếu một transaction log trong chain | Phát hiện lỗi; không báo đạt PITR vượt qua log thiếu |
| **NFR-BR-05** | Restore từ immutable/offsite copy | Truy cập được bản sao, key hợp lệ và integrity đạt |
| **NFR-BR-06** | Restore attachment/object store | File mở được, metadata và document reference đúng |
| **NFR-BR-07** | Restore database và application version không khớp | Phát hiện dependency/version conflict trước khi mở |
| **NFR-BR-08** | ERP restore nhưng WMS đã xử lý outbound message | Queue giữ pause; tra cứu WMS trước replay |
| **NFR-BR-09** | Restore payment instruction có trạng thái unknown | Không gửi lại khi chưa xác minh ngân hàng |
| **NFR-BR-10** | Khôi phục role từ backup cũ | User đã bị thu hồi được đối chiếu IAM và không tự có lại quyền |
| **NFR-BR-11** | Đo RPO/RTO trong diễn tập | Actual RPO/RTO được tính bằng timestamp và so mục tiêu |
| **NFR-BR-12** | Full DR/cyber recovery ở clean room | Dịch vụ được phục hồi cô lập, kiểm tra integrity và sign-off |
| **NFR-BR-13** | Nhập bù giao dịch sau recovery point | Không tạo duplicate; reconciliation đạt |
| **NFR-BR-14** | Backup mới sau restore | Lịch backup, monitoring và cảnh báo hoạt động trở lại |

Mỗi test case cần ghi backup ID, recovery point, môi trường, phiên bản, dữ liệu mẫu, thời gian từng bước, log, kết quả đối soát, defect và người phê duyệt. Test restore chỉ PASS khi có bằng chứng dữ liệu và nghiệp vụ, không chỉ vì lệnh restore trả exit code thành công.

## 29. Chỉ số vận hành backup và recovery

| Chỉ số | Cách hiểu | Ý nghĩa |
| --- | --- | --- |
| Backup success rate | Tỷ lệ job hoàn tất đúng yêu cầu | Độ tin cậy của quy trình backup |
| Backup age | Tuổi bản backup gần nhất hợp lệ | Phát hiện bản sao quá cũ |
| Log-chain continuity | Tính liên tục của transaction log | Khả năng PITR |
| Restore success rate | Tỷ lệ restore test thành công | Khả năng sử dụng bản backup |
| Actual RPO | Thời gian dữ liệu có thể mất trong test/sự cố | Mức bảo vệ dữ liệu |
| Actual RTO | Thời gian đến khi dịch vụ sẵn sàng theo định nghĩa | Khả năng phục hồi vận hành |
| Integrity failure | Lỗi checksum/consistency/attachment | Nguy cơ dữ liệu hỏng hoặc thiếu |
| Recovery backlog | Số giao dịch cần nhập bù/đối chiếu | Khối lượng phục hồi nghiệp vụ |
| Replay duplicate rate | Tỷ lệ phát lại tạo duplicate | Hiệu quả kiểm soát tích hợp |
| Immutable copy coverage | Tỷ lệ dữ liệu trọng yếu có bản sao bất biến | Khả năng chống xóa/mã hóa |
| Restore test coverage | Tỷ lệ thành phần đã được restore thử | Phạm vi đã được kiểm chứng |

Mỗi metric cần có công thức, nguồn, khoảng đo, ngưỡng, owner và hành động. “Backup success 100%” không có nghĩa “restore success 100%”.

## 30. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business owner** | Xác định mức gián đoạn/mất dữ liệu chấp nhận được và xác nhận nghiệp vụ |
| **Service owner** | Chịu trách nhiệm dịch vụ ERP đầu cuối và tiêu chí sẵn sàng |
| **DBA/Database owner** | Backup, log chain, PITR, integrity và database restore |
| **Infrastructure/Cloud team** | Storage, network, compute, DNS, region và nền tảng |
| **Application/ERP team** | Runtime, extension, configuration, workflow và smoke test |
| **Integration team** | Queue, message state, API, replay, idempotency và đối soát hệ ngoài |
| **Security/IAM** | Key, secret, quyền, break-glass, clean room và audit |
| **Data/Finance owner** | Control totals, balances, open items và nhập bù |
| **QA/Test lead** | Kịch bản restore, bằng chứng, defect và kết quả kiểm thử |
| **Incident/DR lead** | Điều phối sự cố, quyết định recovery point và escalation |
| **Đối tác ERP/vendor** | Hỗ trợ restore theo phạm vi sản phẩm/SOW và xác nhận giới hạn |

Một người có thể kiêm nhiều vai trò, nhưng quyết định restore production, mở outbound và chấp nhận sai lệch tài chính phải có thẩm quyền rõ ràng.

## 31. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra job backup SUCCESS | Bản sao có thể hỏng hoặc không restore được | Restore drill và kiểm tra integrity |
| Chỉ backup database | Thiếu attachment, config, integration state | Backup theo service dependency |
| Coi replication là backup | Xóa/hỏng dữ liệu lan sang bản sao | Bản backup độc lập, immutable và lịch sử |
| Không kiểm tra log chain | Không PITR được tới thời điểm cần | Theo dõi sequence và diễn tập |
| Không backup encryption key | Có backup nhưng không giải mã được | Key recovery/escrow theo policy |
| Restore thiếu application/config version | Database và ứng dụng không tương thích | Version manifest và dependency map |
| Mở outbound ngay sau restore | Gửi lặp payment/order/message | Pause, reconcile và mở theo phê duyệt |
| Không kiểm tra giao dịch sau recovery point | Mất hoặc ghi trùng giao dịch hợp lệ | Recovery gap register và nhập bù |
| Chỉ kiểm tra database online | Nghiệp vụ vẫn có thể sai | Smoke test và business reconciliation |
| Restore production vào môi trường có kết nối thật | Gửi lệnh/notification không mong muốn | Clean room và chặn endpoint |
| Khôi phục quyền từ backup cũ không rà soát | Tái kích hoạt user/role đã bị thu hồi | Đối chiếu IAM hiện hành |
| Không đo RTO thực tế | Mục tiêu không có bằng chứng | Ghi timestamp từng bước và service-ready |
| Không thử bản backup dài hạn | Không biết bản cũ có thể phục hồi | Restore test theo retention tier |
| Không có owner cho exception | Sai lệch tồn tại sau mở hệ thống | Exception register, SLA và sign-off |

## 32. Checklist nghiệm thu backup, restore và dữ liệu sau phục hồi

- [ ] BIA và inventory dịch vụ/dữ liệu đã được phê duyệt.
- [ ] RPO, RTO, RLO và tiêu chí service restored được định nghĩa.
- [ ] Phạm vi backup bao phủ database, file, cấu hình, extension, integration và key dependencies.
- [ ] Loại backup, lịch, retention và backup chain phù hợp.
- [ ] Có bản sao ở failure domain khác và bản immutable/offline theo chính sách.
- [ ] Encryption, key recovery, quyền backup/restore và separation of duties được kiểm soát.
- [ ] Backup manifest, catalog, checksum/integrity và log sequence được xác minh.
- [ ] Restore test đã thực hiện trên môi trường cô lập.
- [ ] Database consistency, schema/application version và recovery point đạt.
- [ ] Attachment/document store được mở và đối chiếu tham chiếu.
- [ ] Trial balance, AP/AR, inventory và open transactions được đối soát.
- [ ] Recovery gap register bao phủ giao dịch sau recovery point.
- [ ] Inbound/outbound queue, message ID, idempotency và trạng thái đối tác được đối chiếu.
- [ ] Payment, bank instruction, invoice, shipment và notification không bị replay mù.
- [ ] Role, user, service account, certificate và secret được rà soát.
- [ ] Smoke test, functional test và performance sanity check đạt.
- [ ] Actual RPO/RTO được tính từ timestamp và so với mục tiêu.
- [ ] Exception có owner, due date, mức độ, phê duyệt và bằng chứng.
- [ ] Runbook, contact tree, escalation và break-glass được kiểm tra.
- [ ] Sau restore, lịch backup mới và monitoring đã hoạt động.
- [ ] Business owner, IT, Security, Finance và service owner ký xác nhận theo phạm vi.

## 33. Bài tập thực hành

**Bối cảnh:** ERP của một doanh nghiệp giả định gặp lỗi dữ liệu sau khi một job cập nhật sai trạng thái hàng loạt. Sự cố được phát hiện lúc **16:40**. Nhóm kỹ thuật xác định bản backup full gần nhất lúc **00:00**, transaction log được backup mỗi **10 phút**, và recovery point an toàn được chọn là **16:30**. Mục tiêu đã được phê duyệt cho bài tập là RPO **20 phút**, RTO **3 giờ**.

Sau khi restore:

- Database integrity check đạt.
- Application khởi động được.
- 12 attachment trong tập mẫu không mở được.
- 8 message outbound đã được gửi sang WMS trước sự cố nhưng trong ERP sau restore hiển thị trạng thái chưa gửi.
- Có 3 payment instruction trạng thái unknown; ngân hàng chưa cung cấp xác nhận cuối.
- Trial balance khớp control total tại recovery point.
- Có 17 giao dịch bán hàng hợp lệ phát sinh trong khoảng **16:30–16:40** từ hệ thống nguồn.
- Role của 2 nhân viên đã bị thu hồi lúc 16:35 xuất hiện lại trong bản restore.

**Nhiệm vụ:**

1. Tính RPO thực tế và thời điểm cuối cùng có thể phục hồi.
2. Nêu RTO thực tế nếu dịch vụ chỉ được mở sau khi xử lý các vấn đề trọng yếu.
3. Phân loại các lỗi sau restore theo database, attachment, integration, payment, recovery gap và security.
4. Đề xuất cách xử lý 8 message đã gửi WMS nhưng ERP hiển thị chưa gửi.
5. Nêu cách xác minh 3 payment unknown trước khi quyết định replay.
6. Lập kế hoạch phục hồi 17 giao dịch bán hàng sau 16:30.
7. Xử lý quyền của 2 nhân viên đã bị thu hồi.
8. Đề xuất bằng chứng và điều kiện go/no-go.

### 33.1. Gợi ý tự đối chiếu

RPO thực tế:

\[
16{:}40-16{:}30=\mathbf{10\ phút}
\]

RPO 10 phút đạt mục tiêu 20 phút theo giả định. Việc database integrity đạt và application khởi động được chưa đủ để kết luận RTO đạt; cần xác định thời điểm tất cả kiểm tra trọng yếu hoàn tất và dịch vụ được phê duyệt mở. Nếu hoàn tất lúc 19:10:

\[
19{:}10-16{:}40=\mathbf{2\ giờ\ 30\ phút}
\]

RTO đạt mục tiêu 3 giờ trong ví dụ.

**12 attachment lỗi:** xác minh manifest/checksum, restore lại object/file từ bản sao đúng, kiểm tra document ID và mở từ giao diện ERP. Không thay file bằng bản bất kỳ có cùng tên.

**8 outbound message:** giữ outbound pause; tra cứu WMS theo business key/message ID và trạng thái nghiệp vụ. Nếu WMS đã xử lý, khôi phục target reference/trạng thái trong ERP theo quy trình. Nếu chưa xử lý mới replay có kiểm soát. Nếu chưa rõ, giữ UNKNOWN.

**3 payment unknown:** tra cứu ngân hàng bằng instruction/end-to-end ID, tài khoản, số tiền và ngày gửi. Không gửi lại chỉ vì ERP hiển thị chưa gửi. Chỉ replay khi có bằng chứng ngân hàng chưa nhận/thực hiện và có phê duyệt.

**17 giao dịch bán hàng:** lấy danh sách từ source of record, đối chiếu business key và trạng thái ở ERP/WMS, loại giao dịch đã được xử lý ở đích, sau đó nhập bù bằng idempotency key và chạy reconciliation.

**Hai user đã thu hồi:** đối chiếu IAM hiện hành, vô hiệu hóa lại quyền đã bị thu hồi, kiểm tra session/token và audit các thao tác sau restore.

Go/no-go cần có database integrity, attachment validation, GL/control totals, 8 message đã phân loại, 3 payment có trạng thái/owner, 17 giao dịch đã xử lý hoặc có exception được duyệt, quyền đã đúng, smoke test đạt và actual RPO/RTO được ghi nhận.

## 34. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Backup | Bản sao dùng để phục hồi |
| Restore | Khôi phục từ bản sao |
| Recovery | Quá trình đưa dữ liệu/dịch vụ về trạng thái hoạt động chấp nhận được |
| RPO | Mức mất dữ liệu tối đa có thể chấp nhận |
| RTO | Thời gian mục tiêu để khôi phục dịch vụ |
| PITR | Khôi phục tới một thời điểm cụ thể |
| Log chain | Chuỗi transaction log cần thiết để phục hồi |
| Immutable backup | Bản sao không thể bị sửa/xóa trong thời hạn kiểm soát |
| Clean room | Môi trường phục hồi cô lập để điều tra/kiểm chứng |
| Recovery gap | Giao dịch hợp lệ phát sinh sau recovery point cần đánh giá |
| Reconciliation | Đối chiếu số lượng, giá trị, trạng thái và tham chiếu |
| DR | Kế hoạch/khả năng phục hồi sau thảm họa |

**Kết quả mong đợi:** Doanh nghiệp có thể chứng minh bản sao lưu thực sự phục hồi được, xác định đúng điểm dữ liệu, dựng lại đầy đủ các thành phần ERP và xác nhận số liệu nghiệp vụ trước khi mở hệ thống. Khi RPO/RTO, backup integrity, restore runbook, recovery gap, kiểm soát replay và reconciliation được kiểm thử cùng nhau, khả năng phục hồi trở thành một năng lực vận hành có thể đo lường và nghiệm thu.
