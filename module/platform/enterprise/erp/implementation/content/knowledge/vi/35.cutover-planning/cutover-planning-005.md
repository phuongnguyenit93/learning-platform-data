# Chuyển endpoint, phân quyền production và bật tích hợp

> **Chương:** Kế hoạch cutover  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập kế hoạch chuyển endpoint từ môi trường cũ sang production ERP có kiểm soát.
2. Phân biệt endpoint, credential, certificate, route, queue và cấu hình kết nối.
3. Chuẩn bị, cấp và kích hoạt quyền production đúng người, đúng vai trò, đúng phạm vi và đúng thời điểm.
4. Bật các tích hợp theo thứ tự phụ thuộc, kiểm tra kết nối, xử lý message backlog và ngăn giao dịch trùng.
5. Phối hợp chuyển endpoint, mở quyền và bật tích hợp trong cùng cutover runbook.
6. Thiết kế smoke test, business verification, reconciliation, rollback và điều kiện go/no-go.
7. Ghi nhận quyết định, nhật ký kỹ thuật, xác nhận nghiệp vụ và bằng chứng bàn giao.
8. Áp dụng diễn tập CD-09 để đưa ra quyết định tiếp tục hay hoãn chuyển đổi dựa trên thời gian phục hồi, chất lượng dữ liệu và khả năng sẵn sàng vận hành.

## 2. Chuyển endpoint và bật tích hợp là gì?

Trong dự án ERP, **endpoint** là địa chỉ hoặc điểm kết nối mà một hệ thống sử dụng để giao tiếp với hệ thống khác. Endpoint có thể là API URL, hostname, port, SFTP location, message broker, webhook, database service hoặc địa chỉ của middleware/API gateway.

Khi cutover, các hệ thống vệ tinh phải bắt đầu gửi/nhận dữ liệu với endpoint production đã được xác nhận. Đồng thời, user và service account phải có quyền production phù hợp để thực hiện giao dịch. Nếu chỉ đổi URL mà không đổi credential, certificate, allowlist hoặc quyền, kết nối có thể thất bại. Nếu bật interface trước khi dữ liệu và quyền đã sẵn sàng, giao dịch có thể bị từ chối, xử lý sai hoặc chạy lặp.

Ba hoạt động liên quan nhưng cần được quản lý riêng:

- **Endpoint switch:** thay đổi đích kết nối và cấu hình mạng/bảo mật để traffic đi đúng hệ thống production.
- **Production access provisioning:** cấp hoặc kích hoạt quyền cho người dùng, service account và integration identity trên production.
- **Integration activation:** cho phép API, queue, file transfer, event consumer, scheduler hoặc batch job bắt đầu xử lý giao dịch thật.

Ba hoạt động phải đồng bộ qua cutover plan, nhưng không được xem một health check thành công là bằng chứng rằng toàn bộ quy trình nghiệp vụ đã hoạt động đúng.

## 3. Phạm vi và nguyên tắc cutover

### 3.1. Xác định hệ thống và luồng dữ liệu

Lập danh sách các hệ thống liên quan:

- ERP core và các module tài chính, mua hàng, bán hàng, kho, sản xuất, nhân sự.
- CRM, WMS, TMS, MES, HRIS, e-commerce hoặc portal.
- Ngân hàng, e-invoice, tax gateway và payment provider.
- Identity Provider/SSO/IAM.
- Middleware, API gateway, message broker, SFTP và scheduler.
- BI/data warehouse, reporting và document management.

Với mỗi kết nối, ghi rõ hệ thống nguồn, hệ thống đích, chiều dữ liệu, owner, endpoint hiện tại, endpoint production, giao thức, authentication, certificate, IP allowlist, lịch chạy, SLA và cách đối soát.

### 3.2. Xác định source of truth

Trong cutover phải xác định hệ thống nào là nguồn dữ liệu có thẩm quyền cho từng loại giao dịch. Cần nêu:

- Thời điểm dừng ghi nhận ở hệ thống cũ.
- Thời điểm hệ thống mới được phép nhận giao dịch thật.
- Giao dịch pending hoặc offline được xử lý ở đâu.
- Hệ thống nào được phép phát sinh mã chứng từ.
- Cách ngăn hai hệ thống cùng xử lý một giao dịch.
- Điều kiện và thẩm quyền rollback.

Không để hệ thống cũ và mới cùng nhận một giao dịch mà không có cơ chế phân định nguồn chuẩn, idempotency và đối soát.

### 3.3. Nguyên tắc an toàn

- Cấu hình production được quản lý theo version và có người phê duyệt.
- Credential, secret và private key không ghi trực tiếp vào tài liệu hoặc log.
- Endpoint production phải được xác minh độc lập trước khi mở traffic.
- Chỉ cấp quyền tối thiểu cần thiết, có scope và ngày hiệu lực.
- Bật tích hợp theo dependency và từng nhóm luồng.
- Theo dõi message ID, correlation ID và business reference để ngăn xử lý trùng.
- Có checkpoint, rollback plan và người ra quyết định rõ ràng.
- Mọi quyết định go/no-go dựa trên dữ liệu, quyền, kết nối, recovery và staffing.

## 4. Danh mục endpoint và cấu hình kết nối

### 4.1. Các trường cần quản lý

| Trường | Nội dung |
|---|---|
| Interface ID | Mã kết nối duy nhất |
| Source/Target | Hệ thống gửi và nhận |
| Direction | Inbound, outbound hoặc bidirectional |
| Protocol | HTTPS/API, SFTP, AMQP, IDoc, SOAP hoặc giao thức dự án dùng |
| Host/URL/Port | Endpoint production |
| Path/Topic/Queue | Resource cụ thể |
| Authentication | OAuth2, mTLS, certificate, key hoặc service identity |
| Network control | Firewall, allowlist, proxy, DNS, routing |
| Certificate/Secret reference | ID tham chiếu kho bí mật, ngày hết hạn |
| Version | API/schema/interface version |
| Owner | Business owner và technical owner |
| Schedule/SLA | Lịch chạy, timeout, retry và thời gian xử lý |
| Monitoring | Log, alert, dashboard và correlation ID |
| Rollback value | Endpoint/config version trước cutover |

Không lưu password, token, private key hoặc secret value trong endpoint inventory. Chỉ lưu secret reference và owner chịu trách nhiệm rotation.

### 4.2. Phân biệt endpoint theo môi trường

Mỗi môi trường phải có cấu hình riêng:

- Development: phục vụ phát triển.
- Test/SIT: kiểm thử tích hợp.
- UAT: nghiệm thu nghiệp vụ.
- Pre-production/rehearsal: diễn tập gần production.
- Production: xử lý giao dịch thật.

Tên host hoặc URL có thể giống nhau về cấu trúc nhưng phải được nhận diện rõ môi trường, tenant, client và dữ liệu. Không dùng credential production để kiểm thử ở môi trường khác nếu chưa được phê duyệt.

### 4.3. Các cấu hình dễ bị bỏ sót

- DNS record và TTL.
- TLS version, certificate chain và hostname validation.
- mTLS client certificate và trust store.
- OAuth issuer, audience, scope và token endpoint.
- IP allowlist, firewall rule và outbound NAT.
- API gateway route, path rewrite và rate limit.
- SFTP folder, key, file naming và archive.
- Queue/topic, consumer group và dead-letter queue.
- Webhook callback URL và retry policy.
- Timezone, timestamp format và sequence/watermark.
- Connection pool, cache và secret refresh.

### 4.4. Kiểm tra endpoint độc lập

Trước khi switch:

1. So sánh endpoint production với cấu hình được phê duyệt.
2. Kiểm tra DNS resolve, network route và port.
3. Kiểm tra certificate, chain, expiry và hostname.
4. Xác minh service identity và token scope.
5. Gọi health endpoint hoặc handshake không tạo giao dịch nghiệp vụ.
6. Xác nhận target system/build/tenant đúng.
7. Kiểm tra log ghi đúng environment và correlation ID.
8. Lưu kết quả, timestamp và người kiểm tra.

Health check chỉ chứng minh điểm kết nối phản hồi. Cần business smoke test riêng để chứng minh payload và giao dịch được xử lý đúng.

## 5. Chuẩn bị chuyển endpoint

### 5.1. Endpoint inventory và ownership

Mỗi interface cần có một technical owner và một business owner:

- Technical owner xác nhận network, endpoint, certificate, authentication, routing và monitoring.
- Business owner xác nhận dữ liệu, chiều giao dịch, quy tắc xử lý, cut-off và kết quả nghiệp vụ.
- Security owner xác nhận secret, certificate, access policy và audit.
- Operations owner xác nhận lịch trực, cảnh báo, runbook và khả năng phục hồi.

Không để một interface chỉ có tên kỹ thuật mà không có người chịu trách nhiệm nghiệp vụ khi giao dịch bị treo hoặc sai dữ liệu.

### 5.2. Quản lý cấu hình theo version

Trước cutover, lưu:

- Endpoint cũ và endpoint production đã phê duyệt.
- API/schema version.
- Authentication method và secret reference.
- Certificate fingerprint/serial và expiry.
- Route, allowlist, queue/topic và schedule.
- Timeout, retry, backoff và idempotency policy.
- Config version, người thay đổi, người review và thời điểm.

Thay đổi phải qua change control. Cấu hình rollback phải được lưu sẵn và kiểm tra khả năng khôi phục; không dựa vào việc nhớ URL cũ hoặc sửa tay trong lúc sự cố.

### 5.3. Chuẩn bị DNS, certificate và secret

- Hạ DNS TTL trước cửa sổ cutover nếu thiết kế dùng DNS switch và có thể kiểm soát ảnh hưởng.
- Kiểm tra certificate còn hạn đủ dài qua chu kỳ vận hành dự kiến.
- Xác nhận certificate production được cài đúng trust store ở hai đầu.
- Xác minh secret reference trỏ tới đúng vault/secret version.
- Rotation phải có kế hoạch đồng bộ hai đầu và khả năng thu hồi.
- Xác minh giờ hệ thống/NTP để tránh lỗi token, signature và certificate.

### 5.4. Tránh split-brain

Split-brain xảy ra khi một phần hệ thống gửi giao dịch tới endpoint cũ, phần khác tới endpoint mới hoặc cả hai cùng xử lý. Để phòng tránh:

- Chọn một điểm điều khiển route trung tâm khi kiến trúc hỗ trợ.
- Xác định thời điểm switch và người có quyền thực hiện.
- Pause outbound jobs/consumers trước thay đổi.
- Kiểm tra DNS cache, connection pool và application cache.
- Drain hoặc khóa queue cũ theo runbook.
- Không mở đồng thời hai consumer cùng xử lý một business stream nếu không có partition/ownership rõ.
- Ghi lại message watermark/sequence để tiếp tục đúng điểm.

## 6. Cấp và kích hoạt quyền production

### 6.1. Phân loại identity

Quyền production thường áp dụng cho:

- End user: người thực hiện nghiệp vụ.
- Approver: người duyệt theo hạn mức và phạm vi.
- Super user: hỗ trợ người dùng theo role được giới hạn.
- Service account: tích hợp hệ thống với hệ thống.
- Technical/admin account: vận hành và quản trị nền tảng.
- Emergency/break-glass identity: xử lý sự cố có thời hạn.

Không dùng một tài khoản chung cho nhiều người hoặc dùng tài khoản admin để chạy giao dịch nghiệp vụ.

### 6.2. Nguyên tắc cấp quyền

- Least privilege và need-to-know.
- Role gắn với nhiệm vụ và process ownership.
- Data scope theo pháp nhân, plant, warehouse, cost center hoặc phạm vi được giao.
- Approval authority theo hạn mức, loại giao dịch và thời hạn.
- Segregation of duties giữa maker, checker, approver và releaser.
- Ngày hiệu lực và ngày hết hạn rõ.
- Cấp theo danh sách đã được manager/role owner phê duyệt.

### 6.3. Quy trình provisioning

1. HR/manager xác nhận người dùng còn hiệu lực và nhiệm vụ tương lai.
2. Process/role owner xác nhận role và data scope cần thiết.
3. Security/IAM kiểm tra SoD, role conflict và quyền hiện có.
4. Approver phê duyệt quyền theo matrix.
5. IAM/IT provision role trên production theo thời điểm được phép.
6. Kiểm tra effective permission trên hệ thống đích.
7. Người dùng/SME thực hiện positive và negative access test có kiểm soát.
8. Lưu ticket, approval, before/after, executor, timestamp và kết quả.

### 6.4. Staged activation

Có thể chuẩn bị user và role trước cutover nhưng cần kiểm soát thời điểm kích hoạt:

- Provision ở trạng thái disabled/scheduled nếu hệ thống hỗ trợ.
- Chưa mở giao dịch production trước quyết định go-live.
- Kích hoạt role theo nhóm và thời điểm trong runbook.
- Kiểm tra approver/delegation trước khi mở workflow.
- Thu hồi role tạm hoặc quyền từ hệ thống cũ khi source of truth thay đổi.

Không cấp quyền toàn công ty hoặc quyền admin hàng loạt để tiết kiệm thời gian cutover.

### 6.5. Service account và integration identity

Mỗi integration identity cần:

- Owner nghiệp vụ và owner kỹ thuật.
- Mục đích, source/target và interface ID.
- API scope/permission tối thiểu.
- Credential/secret reference và rotation policy.
- Certificate, IP/network restriction.
- Rate limit, allowed operations và audit.
- Ngày review/expiry và cách revoke.

Service account không được dùng để đăng nhập tương tác thay người dùng hoặc bỏ qua approval workflow.

### 6.6. Quyền khẩn cấp

Break-glass cần incident ID, người yêu cầu, người phê duyệt độc lập, scope tối thiểu, thời hạn, log và hậu kiểm. Quyền phải tự hết hạn hoặc được thu hồi ngay sau sự cố. Không dùng emergency access để xử lý backlog thông thường.

## 7. Bật tích hợp theo dependency

### 7.1. Phân loại interface

| Loại | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Master data inbound | Customer, supplier, material, employee | Key, mapping, duplicate và validation |
| Master data outbound | ERP gửi master sang WMS/CRM/BI | Version, ordering và acknowledgement |
| Transaction inbound | GR, sales order, bank statement, time entry | Idempotency, status và business validation |
| Transaction outbound | PO, invoice, payment instruction, delivery | Approval, payload, target và response |
| Event/message | Status change, workflow event | Queue, consumer, retry, ordering |
| File/batch | SFTP, bank file, payroll file, e-invoice | Filename, manifest, checksum, schedule |
| Reporting/analytics | ERP to data warehouse | Watermark, latency, scope và reconciliation |

### 7.2. Thứ tự kích hoạt

Thứ tự cụ thể tùy kiến trúc, nhưng nên dựa vào dependency:

1. Identity, network, DNS, certificate và secret.
2. Master/reference data cần cho giao dịch.
3. Inbound/outbound integration không tạo giao dịch tài chính, dùng để xác minh mapping.
4. Transaction interfaces có kiểm soát và dữ liệu thử được phê duyệt.
5. Workflow, notification và approval callback.
6. Financial, payment, inventory movement và các interface có tác động ghi sổ.
7. Scheduler, recurring batch và downstream reporting.

Không bật toàn bộ interface cùng lúc nếu chưa xác minh dependency, queue state và owner. Interface tài chính hoặc tạo stock movement cần gate chặt hơn.

### 7.3. Queue và backlog

Trước khi mở consumer:

- Kiểm tra số lượng message pending, oldest message age và dead-letter queue.
- Xác định message thuộc thời điểm trước hay sau cut-off.
- Xác định message đã được xử lý ở hệ thống đích chưa.
- Kiểm tra sequence, watermark, partition và ordering.
- Loại trừ message test hoặc message từ rehearsal.
- Có danh sách message được phép replay và người phê duyệt.

Không replay toàn bộ queue chỉ vì endpoint mới vừa được bật. Một số message có thể đã được xử lý trước khi response bị mất.

### 7.4. Idempotency và duplicate prevention

Mỗi giao dịch cần business key/message ID/correlation ID phù hợp. Khi retry:

- Giữ nguyên idempotency key cho cùng một ý định giao dịch.
- Tra cứu target status trước khi gửi lại.
- Không tạo document mới chỉ vì timeout.
- Lưu source message, target document và response.
- Kiểm tra duplicate ở cả producer và consumer nếu kiến trúc yêu cầu.

Health check thành công không chứng minh idempotency; cần test duplicate/retry có kiểm soát.

### 7.5. Enablement checklist theo interface

Trước khi bật từng interface:

- Endpoint và version đúng.
- Credential/certificate/allowlist hợp lệ.
- Service account đúng scope.
- Mapping/master data đã sẵn sàng.
- Queue/consumer/scheduler ở trạng thái được kiểm soát.
- Watermark/cut-off đã chốt.
- Retry/idempotency đã kiểm thử.
- Monitoring/alert và owner trực đã sẵn sàng.
- Có smoke payload hoặc business test được phê duyệt.
- Có cách pause/disable và rollback.

## 8. Runbook chuyển endpoint và bật tích hợp

### 8.1. Cấu trúc một cutover task

Mỗi task trong runbook cần:

| Trường | Mục đích |
|---|---|
| Task ID | Nhận diện duy nhất |
| Predecessor/dependency | Task phải hoàn tất trước |
| Start/end window | Cửa sổ thời gian |
| Executor | Người thực hiện |
| Checker | Người xác minh độc lập |
| Approver | Người cho phép bước có rủi ro |
| System/interface | Hệ thống và kết nối bị tác động |
| Precondition | Điều kiện trước khi chạy |
| Action | Lệnh/thao tác cần thực hiện |
| Expected result | Kết quả cụ thể |
| Evidence | Log, screenshot, report hoặc reference |
| Failure path | Dừng, retry, rollback hoặc escalation |
| Status | Pending, In Progress, Done, Failed, Waived |

Task phải đủ chi tiết để người trực ca có thể thực hiện mà không phải tự đoán endpoint, user, thời gian hoặc lệnh tiếp theo.

### 8.2. Các pha cutover tham khảo

**Pha A — Freeze và bảo vệ trạng thái nguồn**

- Thông báo freeze window và dừng giao dịch mới theo phạm vi.
- Pause outbound interface, scheduler và batch tạo giao dịch.
- Drain queue hoặc chụp watermark theo thiết kế.
- Ghi nhận giao dịch đang chạy/pending.
- Chụp snapshot số dư, open items và inventory.
- Xác nhận backup/restore point và người có quyền khôi phục.

**Pha B — Chuẩn bị đích**

- Xác nhận build/config production và tenant.
- Nạp master data, opening balances và open items theo dependency.
- Kiểm tra mapping, khóa, quantity và value.
- Đối soát nguồn–đích và ghi nhận exception.
- Provision role production theo danh sách được duyệt nhưng giữ trạng thái kích hoạt theo gate.

**Pha C — Kiểm tra kết nối production**

- Kiểm tra endpoint, DNS, route, certificate, secret và allowlist.
- Xác minh service account và scope.
- Thực hiện handshake/health check không tạo giao dịch.
- Kiểm tra log, monitoring và correlation ID.
- Xác nhận interface owner và on-call đã sẵn sàng.

**Pha D — Chuyển endpoint**

- Pause producer/consumer liên quan.
- Thay route/endpoint theo config version đã duyệt.
- Refresh connection pool/cache nếu cần.
- Kiểm tra endpoint đích và phiên bản API.
- Bật luồng kiểm tra theo từng interface, không mở toàn bộ traffic ngay.
- Giữ endpoint cũ trong trạng thái không nhận giao dịch mới nhưng còn khả năng phục hồi theo runbook.

**Pha E — Kích hoạt quyền và tích hợp**

- Kích hoạt user role theo nhóm và effective time.
- Kích hoạt integration identity.
- Mở master/reference interfaces trước các transaction interfaces phụ thuộc.
- Bật queue consumer và scheduler theo thứ tự.
- Kiểm tra message backlog, watermark và duplicate.
- Chạy business smoke test được phê duyệt.

**Pha F — Xác nhận vận hành**

- Đối soát giao dịch và số dư đầu tiên.
- Xác minh role, approval và data scope.
- Kiểm tra interface success/error/retry.
- Xác nhận batch/job và monitoring.
- Thu thập sign-off Finance, Warehouse, Operations và process owner.
- Ban chỉ đạo ra quyết định go/no-go.

### 8.3. Nguyên tắc bật theo từng luồng

Với mỗi interface, thực hiện một chu trình nhỏ:

1. Kiểm tra cấu hình và dependency.
2. Mở kết nối hoặc consumer ở chế độ kiểm soát.
3. Gửi một payload/synthetic transaction được phê duyệt.
4. Xác nhận message đến đúng target.
5. Xác nhận dữ liệu và trạng thái nghiệp vụ đúng.
6. Đối chiếu source/target và log.
7. Ghi nhận kết quả, rồi mới tăng traffic hoặc mở luồng kế tiếp.

Nếu interface tạo financial posting, payment, inventory movement hoặc customer commitment, cần approval gate riêng trước khi mở giao dịch thật.

## 9. Điều kiện bắt đầu và điều kiện kết thúc

### 9.1. Entry criteria trước cutover

- Cutover scope, runbook, task owner và dependency đã được phê duyệt.
- Endpoint inventory và production config đã baseline.
- Backup/restore, rollback và recovery time đã diễn tập.
- Source freeze, snapshot/cut-off và delta strategy rõ.
- Data migration đã có mapping và reconciliation rule.
- Master data và required reference objects đã sẵn sàng.
- Production roles, approval matrix và SoD đã được kiểm tra.
- Service accounts, secrets, certificates và network access đã xác minh.
- Interface sequence, queue/watermark và idempotency đã được định nghĩa.
- Support roster, escalation và decision authority sẵn sàng.
- Business, Finance, Warehouse, Security và Operations biết cửa sổ cutover.

### 9.2. Exit criteria trước khi mở production traffic

- Target endpoint đúng hệ thống, tenant, version và certificate.
- Service identity được xác thực, scope tối thiểu đúng.
- User roles và approval authority đúng người/đúng phạm vi.
- Không có SoD conflict trọng yếu chưa xử lý.
- Master/open items/balances đã đối chiếu.
- Queue/backlog/watermark được kiểm soát.
- Smoke test và business verification pass.
- Không có duplicate, missing hoặc trạng thái unknown chưa xử lý cho giao dịch trọng yếu.
- Monitoring, alert, runbook và on-call đã hoạt động.
- Recovery/rollback window vẫn đủ.
- Owner chuyên môn đã ký phần thuộc trách nhiệm.

### 9.3. Exit criteria sau khi mở hệ thống

- Các interface trọng yếu xử lý đúng giao dịch đầu tiên.
- Giao dịch offline/pending được nhập đúng một lần.
- Background job và scheduler chạy theo lịch mới.
- Số dư, open items và giao dịch đầu kỳ được đối chiếu.
- Quyền production thực tế khớp danh sách đã duyệt.
- Không còn lỗi critical hoặc exception không có owner.
- Operations nhận runbook, alert, support roster và escalation.
- Ban chỉ đạo/authorized approver ghi quyết định cuối.

## 10. Go/no-go và quyết định hoãn

### 10.1. Tiêu chí quyết định

Go-live chỉ được chấp thuận khi đồng thời xác nhận:

- **Data:** mapping, số lượng, giá trị, open items và balances đúng.
- **Access:** người dùng và service account có đúng quyền; SoD đạt.
- **Connectivity:** endpoint, certificate, network và authentication hoạt động.
- **Integration:** interface, queue, retry và reconciliation sẵn sàng.
- **Recovery:** có đủ thời gian và khả năng phục hồi.
- **People:** người vận hành, người duyệt và support trực đủ.
- **Business:** process owner chấp nhận kết quả và các ngoại lệ.

Một nhóm tiêu chí không đạt không thể được bù bằng việc các nhóm khác đạt tốt.

### 10.2. Quyết định

| Quyết định | Khi sử dụng | Hành động |
|---|---|---|
| **GO** | Tất cả hard gate đạt, người có thẩm quyền ký | Mở traffic và giao dịch theo runbook |
| **GO WITH CONDITIONS** | Chỉ còn điều kiện được phép, có kiểm soát và owner | Ghi điều kiện, expiry và monitoring; không vượt hard gate |
| **HOLD** | Thiếu evidence, còn unknown hoặc dependency chưa sẵn sàng | Dừng bước tiếp theo, điều tra và đánh giá lại |
| **NO-GO / POSTPONE** | Hard gate fail hoặc không còn đủ cửa sổ recovery | Hoãn, khôi phục hoặc giữ hệ thống ở trạng thái an toàn |

### 10.3. Quyền quyết định

- Cutover Manager điều phối và báo cáo trạng thái.
- Technical/Integration Lead xác nhận endpoint và kết nối.
- IAM/Security Owner xác nhận quyền production.
- Data/Finance Owner xác nhận mapping, open items và balances.
- Warehouse Owner xác nhận số lượng/giá trị tồn.
- Operations Lead xác nhận thời gian, staffing và recovery.
- Business Process Owner xác nhận quy trình.
- Steering Committee/authorized decision maker quyết định GO/NO-GO.

Người thực hiện task không tự quyết định bỏ qua hard gate của task mình.

## 11. Rollback và khôi phục

### 11.1. Khi nào cần rollback?

- Dữ liệu nguồn–đích sai khóa hoặc sai giá trị trọng yếu.
- Quyền production sai hoặc có truy cập trái phép.
- Endpoint trỏ nhầm tenant/môi trường.
- Interface tạo duplicate/missing transaction.
- Queue hoặc scheduler không thể kiểm soát.
- Business process không thể hoàn thành giao dịch trọng yếu.
- Không còn đủ thời gian phục hồi trước hạn mở lại.

### 11.2. Trình tự rollback

1. Ban chỉ đạo/authorized approver phát lệnh rollback/hoãn.
2. Dừng producer, consumer, scheduler và giao dịch mới.
3. Ghi watermark, message backlog và các giao dịch đã post.
4. Chặn route mới, khôi phục endpoint/config version cũ.
5. Khôi phục certificate/secret/allowlist theo phương án đã diễn tập nếu cần.
6. Khôi phục source system/backup theo thứ tự runbook.
7. Xác minh hệ thống nguồn, số dư, queue và quyền.
8. Phân loại giao dịch đã phát sinh trong thời gian chuyển tiếp.
9. Chọn một hệ thống duy nhất làm nơi tiếp tục nhận giao dịch.
10. Nhập giao dịch offline/pending đúng một lần sau khi hệ thống được mở lại.
11. Đối soát và lấy xác nhận nghiệp vụ trước khi kết thúc rollback.

### 11.3. Không rollback bằng cách xóa log hoặc nạp chồng

Không xóa material/financial document, message log hoặc audit để làm trạng thái nhìn có vẻ sạch. Sử dụng restore, reversal hoặc correction được hỗ trợ; giữ run ID, reference và before/after evidence.

Không nạp lại cùng dữ liệu vào hệ thống đã chuyển đổi nếu không có thủ tục reset/reversal được phê duyệt. Mỗi phương án migration/cutover cần công cụ, nhật ký và trạng thái riêng. Với hệ thống đã chuyển đổi, không chạy lại Migration Cockpit như một lần import mới để bù dữ liệu nếu điều đó có thể tạo bản ghi trùng.

### 11.4. Tính ngược thời điểm rollback cuối

Nếu thời hạn phải khôi phục và mở hệ thống là \(T\), thời gian rollback gồm:

\[
\text{Rollback Duration}=
\text{Restore}+\text{Verification}+\text{Safety Buffer}
\]

Thời điểm quyết định muộn nhất:

\[
\text{Latest Rollback Start}=T-\text{Rollback Duration}
\]

Phải ra quyết định trước hoặc tại mốc này. Không chờ kết quả thử tiếp theo nếu thời gian còn lại không đủ để khôi phục và xác minh.

## 12. Diễn tập CD-09: dữ liệu, endpoint và quyết định vận hành

> **Phạm vi thực hành:** Công ty CT09 dùng VND, giờ Việt Nam. Khóa dữ liệu nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị tiền trong bài tính bằng triệu đồng. Hai phương án chuyển đổi có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi.

### 12.1. Dữ liệu nguồn phải được bảo toàn

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Trước khi chuyển, xác nhận đúng khóa nguồn/đích và các thuộc tính nghiệp vụ. Không chỉ kiểm tra tổng giá trị.

### 12.2. Đối chiếu bảng cân đối thử

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

FA-01 có nguyên giá 120 và hao mòn lũy kế 30, giá trị còn lại 90. Dòng tài sản trong dữ liệu nguồn thể hiện giá trị còn lại 90; không cộng thêm 90 vào sổ cái khi bảng cân đối thử đã ghi nguyên giá 120 và hao mòn 30. Nếu nhập các khoản mở đã tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng tương ứng lần nữa.

Với ST-01, 100 chiếc × 600.000 đồng = 60 triệu đồng. Cần đối chiếu cả item, plant, warehouse/storage location, batch/serial nếu có, quantity và value. Với BK-01, 40 triệu đồng phải khớp sao kê đã đối chiếu.

### 12.3. Chuẩn bị endpoint và quyền cho đích

Trước khi mở production traffic, lập endpoint inventory cho ERP và các kết nối liên quan:

- Xác nhận target tenant/environment và API/interface version.
- Kiểm tra certificate, secret reference, route, allowlist và authentication.
- Xác minh service account có đúng scope.
- Chuẩn bị user role cho Finance, Warehouse và Operations theo danh sách được duyệt.
- Xác minh người duyệt có authority đúng; không dùng tài khoản chung.
- Giữ giao dịch thật ở trạng thái khóa cho đến khi dữ liệu và quyền được xác nhận.
- Health check không tạo chứng từ; business smoke test chỉ thực hiện trong môi trường thử hoặc sau khi được cho phép.

Endpoint đúng nhưng dữ liệu sai vẫn không đủ điều kiện mở hệ thống. Ngược lại, dữ liệu đúng nhưng service account hoặc user role sai cũng phải giữ trạng thái Hold.

## 13. R1: phát hiện lỗi hoán đổi khóa khách hàng

### 13.1. Lỗi cần tái hiện

Trong lượt R1, bước chuẩn hóa đã rút hai mã khách hàng A-09 và B-09 thành cùng khóa 09. Bảng mapping bị sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09, quá hạn) sang BP-B.
- AR-02 (50 triệu, khách B-09, chưa đến hạn) sang BP-A.

R1 vẫn có hai khoản phải thu, tổng 130 triệu và bảng cân đối thử cân. Nhưng số dư theo đối tác bị sai:

| Đối tác | Nguồn đúng | R1 thực tế | Chênh lệch (đích − nguồn) |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Khoản quá hạn của A-09 đang gắn nhầm BP-B. Đây là lỗi nghiêm trọng dù tổng phải thu và GL vẫn cân. Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

### 13.2. Hành động ngay sau R1

1. Giữ nguyên nhật ký R1 và kết quả đã phát hiện.
2. Đánh dấu hai dòng sai, lưu source key, target key và variance.
3. Dừng mở endpoint/consumer tạo giao dịch thật.
4. Không sửa âm thầm mapping trên kết quả đã ký.
5. Dùng thủ tục reset hoặc reversal hợp lệ trong môi trường thử trước R2.
6. Xác nhận trạng thái đích đã sạch cho lần chạy lại, không còn hai khoản R1.
7. Giữ cùng đầu vào nguồn để kiểm tra khả năng tái lập.

### 13.3. R2 và kiểm tra mapping

Sau khi sửa mapping:

- AR-01 phải liên kết đúng BP-A với 80 triệu.
- AR-02 phải liên kết đúng BP-B với 50 triệu.
- Chạy lại cùng đầu vào R2 chỉ có đúng một dòng cho từng khóa nguồn.
- Không nạp chồng hai khoản mới lên kết quả R1.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để xác minh:

- Dòng liên quan bị từ chối rõ ràng.
- Error log chỉ ra trường/đối tượng thiếu.
- Các dòng hợp lệ không bị ghi nhận trùng khi retry.
- Sau khi bổ sung trường bắt buộc, chỉ tải lại phần bị từ chối theo thủ tục hỗ trợ.

Không trộn nhánh lỗi thiếu trường với kết quả R2 chuẩn. Hai nhánh phải có run ID và nhật ký riêng.

### 13.4. Kiểm tra giao dịch thu tiền trong bản sao sau R2

Trong bản sao sau R2, thử thu 20 triệu đồng cho AR-01:

- AR-01/BP-A giảm từ 80 xuống còn **60 triệu**.
- AR-02/BP-B vẫn còn **50 triệu**.
- Tiền gửi tăng từ 40 lên **60 triệu**.
- Khoản phải thu quá hạn phải tiếp tục thuộc BP-A.
- Giao dịch thử phải có reference và được đối chiếu với chứng từ thu/tiền gửi.

Đây là giao dịch kiểm tra sau R2 trên bản sao thử. Loại giao dịch thử khỏi biên bản số dư tại thời điểm chốt nguồn 20:00 ngày 30/09/2026. Không cộng giao dịch này ngược vào snapshot ban đầu.

## 14. Đồng hồ cutover và quyết định rollback CD-09

### 14.1. Lịch diễn tập

| Giờ Việt Nam | Mốc | Bằng chứng cần lưu |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và interface, chụp số dư nguồn, xác nhận bản phục hồi | Freeze confirmation, source snapshot, job/interface status, restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master data, số dư và khoản mở theo thứ tự phụ thuộc | Run ID, mapping version, load log, reject log |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report, BP-A/B variance, defect/decision log |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút | Estimate, resource confirmation, revised timeline |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/no-go decision và service readiness |

### 14.2. Tính mốc rollback cuối

Khôi phục cần:

- Restore: 45 phút.
- Verification: 15 phút.
- Safety buffer: 15 phút.
- Tổng: **75 phút**.

Hạn mở lại hệ thống là 00:00 ngày 01/10. Vì vậy:

\[
\text{Latest Rollback Start}=00{:}00-75\text{ phút}=22{:}45
\]

Nếu tiếp tục theo ước lượng tại 22:10, R2 mất 40 phút và kiểm chứng thêm 20 phút, chỉ có thể xác nhận lúc **23:10**. Khi đó đã qua mốc 22:45 và không còn đủ 75 phút cho restore, verification và buffer trước 00:00.

### 14.3. Quyết định đúng trong lượt R1

Tại 22:10:

- R1 có lỗi hoán đổi hai khách hàng.
- Chủ nghiệp vụ không ký số liệu R1.
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục R2 theo ước lượng ban đầu.
- Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại **22:45**.

Không chờ tới 23:10 mới quyết định. Việc tổng AR vẫn là 130 và GL cân không thay thế xác nhận đúng đối tác và đúng khoản mở.

## 15. Diễn tập độc lập tiếp theo và điều kiện mở lại

Trong lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là lượt diễn tập riêng, phải có run ID, config version và log riêng; không gộp với lượt R1 đã bị hoãn.

Chỉ được phê duyệt mở lại khi đồng thời xác nhận:

1. Số dư và khoản mở đúng theo đối tác, chứng từ, hạn và tài khoản.
2. Inventory đúng quantity, location và value.
3. Fixed asset đúng nguyên giá, hao mòn và giá trị còn lại.
4. Bank balance khớp sao kê.
5. User role và service account production đúng phạm vi.
6. Endpoint, certificate, connectivity và authentication hoạt động.
7. Interface, queue, scheduler và retry/idempotency đã được kiểm tra.
8. Khả năng phục hồi và thời gian rollback còn đáp ứng kế hoạch.
9. Finance, Warehouse, Operations và các process owner đã ký phần thuộc trách nhiệm.
10. Nhân sự trực và escalation contact sẵn sàng.

Kết quả R2 đúng khóa là điều kiện cần nhưng chưa đủ nếu quyền production, kết nối, recovery hoặc nhân sự trực chưa được xác nhận.

## 16. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55** trong cửa sổ cutover. Đây là giao dịch ngoài hệ thống tại thời điểm freeze:

- Ghi OFF-09 vào offline transaction register với thời điểm, người tạo, chứng từ và trạng thái.
- Không đưa OFF-09 vào snapshot số dư nguồn lúc 20:00.
- Khi quyết định hệ thống nào tiếp tục phục vụ, chọn đúng một hệ thống làm nơi nhập giao dịch.
- Trước khi nhập, tra cứu reference để xác nhận OFF-09 chưa được ghi nhận ở hệ thống được chọn.
- Nhập đúng một lần sau khi hệ thống được mở lại.
- Lưu document ID, người nhập, thời điểm và bằng chứng đối chiếu.
- Kiểm tra interface/queue không gửi lại cùng giao dịch lần thứ hai.

Nếu rollback về hệ thống cũ, nhập OFF-09 ở hệ thống cũ sau khi đã mở lại. Nếu go-live được phê duyệt trên ERP mới, nhập ở ERP mới. Không ghi cùng một giao dịch ở cả hai hệ thống.

## 17. Ma trận kích hoạt endpoint, quyền và tích hợp

### 17.1. Ma trận chuyển đổi tham khảo

| Nhóm | Trước cutover | Thao tác trong cutover | Bằng chứng sau thao tác |
|---|---|---|---|
| ERP API endpoint | Production config đã staging, chưa nhận traffic | Switch route/URL theo version được duyệt | Target tenant/version, health check, log |
| CRM/WMS/TMS | Pause producer hoặc giữ queue | Đổi endpoint và xác minh handshake | Message/correlation ID, response |
| Bank/e-invoice | Credential/certificate đã xác minh, chưa gửi giao dịch | Mở kết nối theo approval riêng | Connectivity test, acknowledgement, reconciliation |
| SSO/IAM | User/role list được duyệt | Kích hoạt role theo nhóm và effective time | Access reconciliation, positive/negative test |
| Service account | Secret/certificate staged | Enable đúng scope và endpoint | Authentication log, API scope test |
| Message broker | Consumer paused, watermark ghi nhận | Chuyển route/consumer và mở từng queue | Queue depth, oldest age, processed IDs |
| Scheduler/batch | Job disabled hoặc pause | Enable theo lịch mới và dependency | Job run ID, start/end, output control total |
| BI/reporting | Extract giữ ở watermark đã chốt | Mở extract sau khi source data ổn định | Row count, watermark, reconciliation |

### 17.2. Ma trận quyền production theo vai trò

| Nhóm người dùng | Quyền cần thiết | Giới hạn/kiểm soát |
|---|---|---|
| Finance | Xem và đối chiếu số dư, open items, posting theo nhiệm vụ | Không tự duyệt giao dịch do mình lập nếu SoD cấm |
| Warehouse | Xác nhận receipt, stock status, quantity và location theo kho | Không điều chỉnh kho ngoài scope hoặc tự duyệt variance của mình |
| Operations | Theo dõi job/interface, xử lý incident theo runbook | Admin action có audit và approval; không tự thay đổi số liệu nghiệp vụ |
| Process Owner | Xem dashboard/exception và quyết định trong authority | Không mặc nhiên có quyền admin hoặc post mọi giao dịch |
| Approver | Duyệt theo pháp nhân, loại giao dịch, hạn mức và effective date | Maker/checker độc lập, delegation có thời hạn |
| Integration service | Gửi/nhận đúng API/file/event cần thiết | Scope tối thiểu, secret rotation và monitoring |

### 17.3. Thứ tự kích hoạt quyền

1. Xác nhận danh tính và trạng thái nhân sự.
2. Xác nhận role, data scope và approval authority.
3. Chạy SoD conflict check.
4. Provision user role ở trạng thái staging/scheduled nếu hệ thống hỗ trợ.
5. Provision service identity và secret reference.
6. Kích hoạt quyền khi cutover gate cho phép.
7. Kiểm tra positive và negative access.
8. Thu hồi quyền cũ, quyền tạm và delegation hết hạn.
9. Đối soát effective permissions trên ERP và hệ thống liên kết.

Không bật toàn bộ quyền production ngay khi endpoint kết nối được. Quyền chỉ được kích hoạt khi dữ liệu, quy trình và thời điểm vận hành đã sẵn sàng.

## 18. Business smoke test sau khi chuyển endpoint

### 18.1. Kiểm tra theo tầng

| Tầng | Kiểm tra | Kết quả cần có |
|---|---|---|
| Network | DNS, route, port, firewall | Kết nối đúng host/tenant |
| Transport | TLS, certificate, mTLS | Handshake hợp lệ |
| Authentication | Token/service identity | Đúng issuer, audience và identity |
| Authorization | API scope/role/data scope | Đúng thao tác được phép và bị chặn |
| Application | Health/API/schema | Đúng version, không lỗi cấu hình |
| Integration | Payload/message/file | Đúng mapping, correlation ID và response |
| Business | Giao dịch đại diện | Chứng từ và trạng thái đúng |
| Reconciliation | Source/target | Không duplicate/missing, control total đúng |

### 18.2. Smoke test không tạo tác động ngoài dự kiến

Ưu tiên health check và payload thử được phê duyệt. Nếu cần tạo chứng từ nghiệp vụ thật, phải:

- Xác định rõ test transaction ID và loại giao dịch.
- Có môi trường hoặc pháp nhân thử được chấp thuận.
- Có owner và approver cho test.
- Ghi rõ cách reverse/close hoặc loại khỏi báo cáo chốt.
- Ngăn interface gửi giao dịch test sang đối tác thật.
- Đối soát và lưu kết quả trước khi mở traffic rộng.

Không sử dụng giao dịch thử để làm đẹp số liệu nghiệm thu. Giao dịch thử phải được nhận diện riêng và xử lý theo quy trình.

### 18.3. Các luồng smoke test gợi ý

- Finance: đọc open item, tạo/đối chiếu chứng từ thử, xác minh account mapping và báo cáo số dư.
- Warehouse: tra tồn, xác nhận stock status/location và kiểm tra một transfer/receipt thử.
- CRM/Order: tạo hoặc truy vấn một đơn thử, xác nhận trạng thái về đúng hệ thống.
- Bank: kiểm tra handshake/test channel, không phát lệnh chi thật nếu chưa có phê duyệt.
- HR/Payroll: kiểm tra role và truy vấn dữ liệu giả lập, không xuất dữ liệu lương thật.
- BI: xác minh extract watermark và scope dữ liệu.

## 19. RACI và vai trò trong cửa sổ cutover

| Hoạt động | Cutover Manager | Technical/Integration | IAM/Security | Finance | Warehouse | Operations | Steering |
|---|---|---|---|---|---|---|---|
| Freeze và source snapshot | A | R | I | R | R | R | I |
| Endpoint/config switch | A | R | C | I | I | R | I |
| Production role activation | A | C | R | C | C | I | I |
| Enable integration/queue | A | R | C | C | C | R | I |
| Reconcile AR/AP/GL | I | C | I | R/A | I | C | I |
| Reconcile inventory | I | C | I | C | R/A | C | I |
| Recovery/rollback execution | A | R | C | C | C | R | I |
| Go/no-go decision | R | C | C | C | C | C | A |

RACI cần được điều chỉnh theo cơ cấu thật. Finance ký số dư/công nợ/sổ cái; Warehouse ký lượng và giá trị tồn; Operations xác nhận thời gian, khả năng phục hồi và staffing; Steering/authorized approver ra quyết định cuối.

## 20. Bằng chứng và nhật ký cần lưu

### 20.1. Nhật ký kỹ thuật

- Cutover run ID và task ID.
- Endpoint/config version trước và sau.
- DNS, route, certificate fingerprint/expiry và secret reference.
- Authentication/authorization result.
- Interface ID, queue/topic, watermark và message IDs.
- Job/scheduler run ID và control totals.
- Thời điểm pause, switch, enable, disable và rollback.
- Executor, checker và approver.
- Error, retry, dead-letter và replay history.

### 20.2. Bằng chứng nghiệp vụ

- Source snapshot và target balance.
- AR/AP open item theo partner/document/due date/account.
- Inventory quantity/location/value.
- Fixed asset gross cost, accumulated depreciation và net book value.
- Bank reconciliation.
- User role/data scope và SoD result.
- Business smoke test và test transaction references.
- Reconciliation variance trước/sau.
- OFF-09 offline register và document ID sau nhập.

### 20.3. Tách ba loại hồ sơ

1. **Technical log:** chứng minh endpoint, interface, job, queue và thao tác kỹ thuật đã chạy như thế nào.
2. **Business acceptance/reconciliation:** chứng minh dữ liệu, giao dịch và kết quả nghiệp vụ đúng.
3. **Project decision record:** chứng minh ai quyết định GO, HOLD, NO-GO hoặc rollback, dựa trên evidence nào.

Một log kỹ thuật xanh không thay thế chữ ký Finance/Warehouse. Một biên bản nghiệp vụ không thay thế nhật ký cấu hình và message. Một quyết định của ban chỉ đạo phải dẫn tới cả hai loại bằng chứng.

## 21. Ma trận kiểm thử cutover

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CUT-EP-01 | Endpoint production trỏ nhầm tenant | Chặn switch; không gửi traffic nghiệp vụ |
| CUT-EP-02 | Certificate hết hạn hoặc hostname mismatch | TLS/mTLS handshake fail và có cảnh báo |
| CUT-EP-03 | DNS cache còn trỏ endpoint cũ | Phát hiện split routing; chưa mở traffic |
| CUT-EP-04 | Secret reference sai version | Authentication fail; không ghi secret vào log |
| CUT-EP-05 | API version/schema không tương thích | Chặn enablement và yêu cầu sửa contract |
| CUT-ACC-01 | User production chưa được phê duyệt | Không provision/activate role |
| CUT-ACC-02 | User có role nhưng sai legal entity/data scope | Negative access test bị từ chối |
| CUT-ACC-03 | Maker có thể tự approve/release | Security/SoD gate fail |
| CUT-ACC-04 | Delegation đã hết hạn | Approval bị từ chối |
| CUT-ACC-05 | Service account có scope rộng hơn interface | Thu hẹp quyền trước khi bật |
| CUT-INT-01 | Bật master data interface trước transaction interface | Mapping/dependency sẵn sàng trước giao dịch |
| CUT-INT-02 | Consumer mở khi backlog chưa được phân loại | Chặn mở; yêu cầu queue assessment |
| CUT-INT-03 | Gửi lại message đã post nhưng response mất | Không tạo chứng từ thứ hai |
| CUT-INT-04 | Message có sequence cũ sau watermark | Reject/quarantine theo quy tắc, không ghi đè dữ liệu mới |
| CUT-INT-05 | Interface timeout sau khi target xử lý | Tra cứu target status trước retry |
| CUT-INT-06 | Scheduler chạy trước khi migration hoàn tất | Job bị giữ theo dependency gate |
| CUT-DATA-01 | AR-01 và AR-02 bị map nhầm BP-A/B | Phát hiện theo partner/document/due date; không ký |
| CUT-DATA-02 | Tổng AR đúng 130 nhưng từng partner sai | Gate fail; tổng GL cân không đủ |
| CUT-DATA-03 | FA-01 net 90 bị nhập thêm vào TB ngoài gross 120/depreciation 30 | Phát hiện double count |
| CUT-DATA-04 | Open item import đồng thời aggregate control balance | Chặn duplicate opening balance |
| CUT-DATA-05 | ST-01 quantity 100 nhưng value/location sai | Inventory sign-off fail |
| CUT-DATA-06 | Nhánh test thiếu trường bắt buộc BP-B | Dòng bị reject, error rõ, retry có kiểm soát |
| CUT-DATA-07 | R2 cùng input tạo hai dòng cùng source key | Idempotency/reconciliation fail |
| CUT-OPS-01 | R2 ước tính xong 23:10 trong khi latest rollback start 22:45 | NO-GO/postpone; không chờ tới 23:10 |
| CUT-OPS-02 | Rollback duration không tính verification/buffer | Tính lại deadline trước khi tiếp tục |
| CUT-OPS-03 | OFF-09 nhập vào cả hệ cũ và mới | Duplicate detected; chỉ một system of record |
| CUT-OPS-04 | OFF-09 được cộng vào snapshot 20:00 | Snapshot reconciliation fail |
| CUT-OPS-05 | Finance/Warehouse/Operations chưa ký | Giữ Hold; Steering chưa quyết định GO |
| CUT-OPS-06 | R1 log bị xóa trước R2 | Audit gate fail; giữ nguyên run history |

## 22. Kịch bản xử lý lỗi endpoint và integration

### 22.1. Endpoint production không kết nối được

1. Giữ producer/consumer ở trạng thái pause.
2. Kiểm tra DNS, route, firewall, port và proxy.
3. Kiểm tra certificate chain, hostname, expiry và time sync.
4. Kiểm tra token issuer/audience/scope hoặc mTLS identity.
5. Xác nhận target tenant và service availability.
6. Đối chiếu config version với bản đã phê duyệt.
7. Chỉ retry sau khi nguyên nhân đã được sửa và có owner xác nhận.

Không chuyển sang endpoint tùy ý khác để “thử cho chạy” trong production.

### 22.2. Endpoint kết nối được nhưng business message bị từ chối

- Giữ message ID và payload reference.
- Xác định lỗi schema, master data, permission hay business validation.
- Không đổi business key để vượt duplicate check.
- Sửa dữ liệu ở nguồn chuẩn hoặc mapping đã phê duyệt.
- Replay đúng message/version theo quy trình.
- Xác nhận một target document duy nhất.
- Đối chiếu trạng thái và control total.

### 22.3. Timeout và unknown outcome

Timeout không chứng minh target chưa xử lý giao dịch:

1. Dừng retry tự động nếu giao dịch có tác động tài chính/kho.
2. Tra cứu target theo message ID, business key và correlation ID.
3. Kiểm tra response, document status, queue và statement nếu liên quan.
4. Nếu đã xử lý, cập nhật trạng thái nguồn, không gửi lại.
5. Nếu chưa xử lý và contract cho phép, retry cùng idempotency key.
6. Nếu chưa xác định, giữ unknown và escalated.

### 22.4. Rollback endpoint

Khi cần quay lại:

- Pause producer/consumer.
- Lưu backlog, watermark và các giao dịch đã xử lý.
- Switch về config version đã lưu.
- Xác minh route và credential cũ còn hiệu lực.
- Kiểm tra không có traffic đồng thời tới hai đích.
- Reconcile các giao dịch phát sinh trong thời gian chuyển tiếp.
- Chỉ mở hệ thống nguồn sau khi Operations xác nhận.

## 23. Checklist nghiệm thu endpoint, production access và integration

### 23.1. Endpoint và bảo mật kết nối

- [ ] Endpoint inventory đầy đủ source/target/direction/protocol/owner.
- [ ] Production tenant, host, path, port và API version đúng.
- [ ] DNS, routing, firewall, proxy và allowlist được xác minh.
- [ ] TLS/mTLS certificate đúng, còn hạn và đúng trust chain.
- [ ] OAuth issuer/audience/scope hoặc authentication config đúng.
- [ ] Secret reference trỏ đúng vault/version; không lộ secret trong log.
- [ ] Config version và rollback version đã lưu, được review.
- [ ] Không có split-brain hoặc route cũ còn nhận giao dịch ngoài kế hoạch.

### 23.2. Production access

- [ ] User list và service account có owner.
- [ ] Role, data scope, approval limit và effective time đã được duyệt.
- [ ] SoD conflict đã kiểm tra.
- [ ] Maker/checker/approver/releaser được phân tách.
- [ ] Quyền admin/break-glass có scope, expiry và audit.
- [ ] Positive/negative access test đạt.
- [ ] Quyền cũ, delegation và role tạm được thu hồi đúng thời điểm.
- [ ] Effective permission được đối soát trên ứng dụng đích.

### 23.3. Integration activation

- [ ] Dependency và activation order đã được xác nhận.
- [ ] Master/reference data sẵn sàng trước transaction interface.
- [ ] Queue depth, backlog, watermark và dead-letter queue đã kiểm tra.
- [ ] Retry/idempotency/duplicate prevention đã kiểm thử.
- [ ] Scheduler/job chỉ bật sau dependency gate.
- [ ] Message/file/API được xác nhận ở target đúng tenant.
- [ ] Business smoke test và reconciliation đạt.
- [ ] Monitoring, alert, on-call và pause/disable path sẵn sàng.

### 23.4. Cutover decision và bàn giao

- [ ] Source snapshot, freeze và restore point có bằng chứng.
- [ ] Data migration/open items/balances đối chiếu theo khóa.
- [ ] Rollback duration và latest decision time đã tính.
- [ ] Finance ký AR/AP/GL và các số dư thuộc phạm vi.
- [ ] Warehouse ký quantity/value/location.
- [ ] Operations ký thời gian, recovery và staffing.
- [ ] Process Owner xác nhận quy trình và exception.
- [ ] Steering/authorized approver ghi GO/NO-GO.
- [ ] OFF-09 và các giao dịch offline được nhập đúng một lần sau reopen.
- [ ] Run ID, timestamp, config version, actor, checker, variance và decision log được lưu.
- [ ] Background jobs, interface, queue và balances được theo dõi sau mở lại.

## 24. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách phòng tránh |
|---|---|---|
| Chỉ đổi URL mà quên certificate/secret | Kết nối thất bại hoặc sai identity | Endpoint checklist theo từng lớp |
| Health check pass được coi là UAT pass | Message có thể sai schema hoặc nghiệp vụ | Business smoke test và reconciliation |
| Bật tất cả interface cùng lúc | Khó xác định lỗi và có thể xử lý sai thứ tự | Bật theo dependency và từng luồng |
| Enable consumer khi backlog chưa phân loại | Replay giao dịch cũ hoặc duplicate | Queue assessment và watermark |
| Cấp quyền admin hàng loạt | Rủi ro truy cập và SoD | Role-based staged provisioning |
| Endpoint cũ và mới cùng nhận traffic | Split-brain và duplicate | Pause, route control và source of truth |
| Retry sau timeout mà không tra cứu | Giao dịch trùng | Unknown outcome và idempotency |
| Tổng GL cân được coi là mapping đúng | Open item sai khách hàng vẫn tồn tại | Reconcile partner/document/due date |
| Nhập net asset ngoài gross/depreciation | Double count tài sản | Đối chiếu gross, accumulated depreciation và NBV |
| Nạp lại Migration Cockpit vào hệ đã chuyển đổi | Duplicate opening data | Reset/reversal hợp lệ, tool/log riêng |
| Chờ tới khi R2 xong mới tính rollback | Không còn cửa sổ phục hồi | Tính latest rollback start trước |
| Nhập giao dịch offline vào cả hai hệ | Double posting | Chọn một system of record và kiểm tra reference |
| Chỉ lưu log kỹ thuật | Thiếu xác nhận nghiệp vụ | Tách technical log, business acceptance và decision record |
| Go-live thiếu nhân sự trực | Không xử lý được sự cố | Staffing và escalation là hard gate |

## 25. Bài tập thực hành

### Đề bài

Sử dụng diễn tập CD-09:

1. Liệt kê các thông tin endpoint cần xác nhận trước khi bật kết nối production.
2. Nêu thứ tự cấp/kích hoạt quyền cho Finance, Warehouse, Operations và service account.
3. Giải thích vì sao health check pass chưa đủ để bật transaction interface.
4. Tính tổng Nợ/Có của bảng cân đối thử và giải thích vì sao không nhập thêm 90 triệu giá trị còn lại của FA-01.
5. Xác định đúng mapping AR-01/AR-02 và tính variance R1 của BP-A/B.
6. Vì sao R1 không được ký dù tổng phải thu 130 triệu và GL cân?
7. Mô tả cách reset/reversal R1 và chạy R2 mà không nạp chồng.
8. Tính số dư AR-01, AR-02 và bank sau khi thu thử 20 triệu trên bản sao R2.
9. Tính latest rollback start và quyết định ở 22:10 khi R2 dự kiến kiểm chứng xong 23:10.
10. OFF-09 phải được xử lý thế nào sau khi mở lại hệ thống?
11. Ai ký đối chiếu công nợ/sổ cái, lượng/giá trị kho, thời gian/khả năng phục hồi và quyết định cuối?

### Gợi ý tự đối chiếu

1. Host/URL/port/path, tenant, API version, DNS, route, TLS/mTLS, certificate, secret reference, authentication scope, allowlist, queue/topic, owner, schedule, timeout/retry, monitoring và rollback version.
2. Finance/Warehouse/Operations được cấp role theo nhiệm vụ và scope sau approval; service account có identity riêng và API scope tối thiểu. Chạy SoD, positive/negative test rồi kích hoạt đúng mốc.
3. Health check chỉ xác minh điểm kết nối. Cần xác minh schema, mapping, quyền, target document, business status, idempotency và reconciliation.
4. Nợ = 130 + 60 + 120 + 40 = **350 triệu**. Có = 30 + 70 + 250 = **350 triệu**. FA-01 NBV = 120 − 30 = 90; không cộng thêm 90 vào TB vì đã phản ánh bằng gross cost và accumulated depreciation.
5. AR-01 → BP-A = 80; AR-02 → BP-B = 50. R1 thực tế BP-A 50, BP-B 80; variance đích trừ nguồn: BP-A **−30**, BP-B **+30**.
6. Vì đối tác và khoản mở bị gắn sai; hạn thanh toán và trạng thái quá hạn thuộc sai khách. Tổng và GL cân không chứng minh đúng khóa.
7. Giữ log R1, đánh dấu dòng sai, dùng reset/reversal hợp lệ trong môi trường thử, xác nhận target sạch, chạy lại cùng input R2 và kiểm tra một dòng duy nhất cho mỗi source key.
8. AR-01/BP-A = **60 triệu**; AR-02/BP-B = **50 triệu**; bank = **60 triệu**. Giao dịch thử loại khỏi snapshot 20:00.
9. Rollback = 45 + 15 + 15 = **75 phút**. Latest start = 00:00 − 75 phút = **22:45**. Hoãn và bắt đầu khôi phục trước/tại 22:45; không chờ tới 23:10.
10. Ghi offline register; chọn đúng một hệ thống sau khi mở lại; tra reference chưa ghi; nhập một lần; lưu document ID và đối soát; không cộng vào snapshot 20:00.
11. Trưởng tài chính ký công nợ/sổ cái; trưởng kho ký lượng/giá trị; trưởng vận hành xác nhận thời gian/khả năng phục hồi; ban chỉ đạo ký quyết định cuối.

## 26. Mẫu quyết định endpoint/integration cutover

~~~text
CUTOVER DECISION RECORD
Run ID:
Date/time and timezone:
Source system / Target system:
Scope / Legal entities / Interfaces:
Endpoint configuration version:
Production access version:

DATA READINESS
- Source snapshot:
- AR/AP/open items reconciliation:
- Inventory quantity/value:
- Fixed asset gross/accumulated depreciation/NBV:
- Bank reconciliation:
- Exceptions:

ENDPOINT AND ACCESS
- DNS/route/certificate:
- Authentication/service identity:
- User roles/data scopes/SoD:
- Positive/negative tests:

INTEGRATION READINESS
- Interface sequence:
- Queue/backlog/watermark:
- Retry/idempotency:
- Smoke test:
- Reconciliation:

RECOVERY WINDOW
- Reopen deadline:
- Restore duration:
- Verification duration:
- Safety buffer:
- Latest rollback start:

DECISION
- GO / GO WITH CONDITIONS / HOLD / NO-GO
- Evidence reviewed:
- Conditions / risks:
- Rollback or continuation action:

SIGN-OFF
- Finance:
- Warehouse:
- Security/IAM:
- Technical/Integration:
- Operations:
- Business Process Owner:
- Steering/Authorized Approver:
~~~

## 27. Checklist bàn giao sau cutover

- [ ] Endpoint inventory và config version được bàn giao.
- [ ] Certificate/secret owner và expiry được ghi trong vault/monitoring.
- [ ] User/service account owner và role review được xác định.
- [ ] Integration owner, SLA, queue và schedule được bàn giao.
- [ ] Dashboard, alert và runbook có người trực.
- [ ] Source/target reconciliation và exception được lưu.
- [ ] OFF-09/offline register đã đối soát và đóng.
- [ ] Known issues, waiver và action owner có hạn xử lý.
- [ ] Rollback config và recovery evidence được lưu.
- [ ] Finance/Warehouse/Operations/Business sign-off hoàn tất.
- [ ] Project decision record liên kết technical log và business acceptance.
- [ ] Theo dõi giao dịch đầu tiên, background jobs, interface backlog và balances sau reopen.

**Điểm cốt lõi:** Chuyển endpoint, cấp quyền production và bật tích hợp là một chuỗi quyết định có phụ thuộc. Chỉ mở traffic khi target, credential, quyền, dữ liệu, queue, recovery và nhân sự đều sẵn sàng. Diễn tập CD-09 chứng minh tổng số dư cân không đủ để ký nếu khóa đối tác sai; khi R2 không thể được xác minh trước mốc rollback cuối 22:45, quyết định đúng là hoãn và khôi phục. Sau khi mở lại, OFF-09 phải được nhập đúng một lần vào hệ thống được chọn, còn log kỹ thuật, xác nhận nghiệp vụ và quyết định dự án phải được lưu thành các bằng chứng liên kết nhưng phân biệt.
