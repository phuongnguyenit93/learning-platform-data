# Thử nghiệm chuyển đổi endpoint giữa các môi trường

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, ERP thường trao đổi dữ liệu với WMS, CRM, HR, ngân hàng, cổng hóa đơn điện tử, nền tảng thương mại điện tử, hệ thống báo cáo và các dịch vụ dùng chung. Mỗi hệ thống có thể cung cấp endpoint riêng cho DEV, SIT, UAT, PRE-PROD và PROD. Khi chuyển cấu hình tích hợp từ môi trường này sang môi trường khác, dự án phải chứng minh ứng dụng gọi đúng đích, dùng đúng danh tính, truyền đúng dữ liệu và không làm lẫn dữ liệu giữa các môi trường.

**Thử nghiệm chuyển đổi endpoint (endpoint switching test)** xác minh rằng khi thay đổi cấu hình đích của một kết nối tích hợp, toàn bộ luồng gửi, nhận, callback và xử lý bất đồng bộ tiếp tục hoạt động theo thiết kế. Phép thử cần kiểm tra cả cấu hình đã lưu lẫn cấu hình đang được tiến trình thực thi sử dụng.

Một endpoint chuyển đúng không chỉ có nghĩa URL mới phản hồi HTTP 200. Cần xác nhận:

- Đúng môi trường và đúng tenant/dataset.
- Đúng API version, route, resource và contract.
- Đúng credential, certificate, token audience/scope và quyền.
- Đúng DNS, firewall, proxy, allowlist và TLS.
- Đúng callback URL, webhook, queue/topic, SFTP folder hoặc các kênh liên quan.
- Không còn worker, cache, connection pool hoặc job nền sử dụng endpoint cũ ngoài dự kiến.
- Không có dữ liệu test đi vào production hoặc dữ liệu production đi ra môi trường thấp hơn.
- Có thể quan sát, đối soát, xử lý lỗi và quay lại cấu hình trước theo runbook.

Mục tiêu của bài là xây dựng cách kiểm thử có thể lặp lại trước khi promote tích hợp giữa các môi trường và trước khi go-live ERP.

## 2. Endpoint và phạm vi của một lần chuyển đổi

### 2.1. Endpoint là gì?

Endpoint là địa chỉ và điểm giao tiếp mà một thành phần sử dụng để gọi hoặc nhận dịch vụ. Tùy kiểu tích hợp, endpoint có thể là:

| Kiểu tích hợp | Endpoint/thông tin đích cần kiểm tra |
|---|---|
| REST/HTTP API | Base URL, path, method, API version, gateway route. |
| SOAP | Service URL, binding, WSDL/schema version và certificate. |
| Webhook/callback | URL nhận sự kiện, public route, token/signature và allowlist. |
| Message broker | Broker host, port, namespace, queue/topic, subscription và consumer group. |
| SFTP/file exchange | Host, port, user/key reference, inbound/outbound folder và file naming convention. |
| Event streaming | Cluster, topic, schema registry, consumer group và offset policy. |
| Database connector | Host, port, database/service name, schema và quyền truy cập; chỉ dùng khi kiến trúc được phê duyệt. |

Một luồng ERP–WMS có thể đồng thời dùng REST để gửi yêu cầu xuất kho, webhook để nhận xác nhận và message queue để xử lý trạng thái. Chỉ thay base URL của REST mà quên callback hoặc queue vẫn có thể khiến luồng tích hợp hỏng một phần.

### 2.2. Phân biệt thay endpoint và thay phiên bản ứng dụng

- **Endpoint switch:** thay đích kết nối hoặc cấu hình định tuyến giữa các môi trường.
- **Application deployment:** triển khai phiên bản code/module mới.
- **API contract change:** thay đổi schema, resource, method hoặc semantics.
- **Credential rotation:** thay client secret, certificate hoặc key.
- **Data migration:** chuyển dữ liệu nghiệp vụ.

Các thay đổi có thể diễn ra cùng đợt release nhưng cần được nhận diện riêng. Nếu đổi URL, API version và credential cùng lúc mà không có test phân biệt, khi lỗi xảy ra sẽ khó xác định nguyên nhân. Change record cần liệt kê từng loại thay đổi và thứ tự phụ thuộc.

### 2.3. Phạm vi kiểm thử hai chiều

Kiểm tra cả:

1. **Outbound:** ERP gọi dịch vụ đích, gửi API request, publish event hoặc đặt file.
2. **Inbound:** ERP nhận API request, webhook, message hoặc file từ hệ thống đối tác.
3. **Callback:** dịch vụ đích gọi ngược về ERP.
4. **Asynchronous processing:** worker, scheduler, queue consumer và retry job.
5. **Operations:** health check, monitoring, alert, log và hỗ trợ vận hành.

## 3. Mô hình môi trường và nguyên tắc cách ly

### 3.1. Vai trò các môi trường

| Môi trường | Mục đích | Dữ liệu và đối tác |
|---|---|---|
| DEV | Phát triển và kiểm tra sớm. | Dữ liệu tổng hợp; mock hoặc sandbox của hệ thống liên quan. |
| SIT | Kiểm thử tích hợp giữa các module/hệ thống. | Dataset SIT được quản lý; endpoint SIT của các hệ thống tham gia. |
| UAT | Người dùng nghiệp vụ xác nhận quy trình. | Dữ liệu UAT được chuẩn bị/anonymize; endpoint UAT riêng. |
| PRE-PROD | Diễn tập release/cutover trong điều kiện gần production. | Cấu hình tương đương production nhưng dùng tenant và dữ liệu thử được kiểm soát. |
| PROD | Vận hành chính thức. | Dữ liệu thật và endpoint production; quyền thay đổi bị kiểm soát. |

Không phải dự án nào cũng có đủ năm môi trường. Tên môi trường có thể khác, nhưng phải có bảng ánh xạ rõ ràng giữa ERP, hệ thống tích hợp và hạ tầng.

### 3.2. Ma trận đích theo môi trường

Ví dụ minh họa cho tích hợp ERP với WMS:

| ERP environment | WMS environment | Base URL minh họa | Data scope |
|---|---|---|---|
| DEV | WMS-DEV | https://wms-dev.example/api/v1 | Synthetic DEV data |
| SIT | WMS-SIT | https://wms-sit.example/api/v1 | SIT test data |
| UAT | WMS-UAT | https://wms-uat.example/api/v1 | UAT test data |
| PRE-PROD | WMS-PREPROD | https://wms-preprod.example/api/v1 | Controlled rehearsal data |
| PROD | WMS-PROD | https://wms.example/api/v1 | Production data |

Các domain kết thúc bằng .example chỉ là placeholder minh họa. Dự án phải thay bằng endpoint được chủ hệ thống xác nhận và lưu trong danh mục cấu hình được quản lý.

### 3.3. Nguyên tắc cách ly môi trường

- Mỗi môi trường có endpoint, tenant, credential và data scope riêng.
- Token/certificate của DEV/SIT/UAT không được dùng để xác thực vào PROD.
- PROD không được gửi dữ liệu thật tới endpoint môi trường thấp hơn.
- Callback, webhook, queue/topic và SFTP folder phải phân biệt môi trường.
- Không dùng chung queue, bucket, folder hoặc database schema nếu không có cơ chế namespace và kiểm soát được phê duyệt.
- Dữ liệu production không được sao chép nguyên trạng sang môi trường thấp hơn nếu chưa được phép và chưa có biện pháp bảo vệ phù hợp.
- Dashboard và log phải thể hiện rõ environment để tránh nhầm lẫn khi xử lý sự cố.

Một phép thử âm tính quan trọng là cố tình cấu hình sai đích hoặc dùng credential sai môi trường, sau đó xác nhận kết nối bị từ chối và không có side effect tại hệ thống không thuộc phạm vi.

## 4. Danh mục endpoint và cấu hình theo môi trường

### 4.1. Endpoint inventory

Trước khi test, lập danh mục cho từng interface:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Interface ID | Mã tích hợp duy nhất, ví dụ IF-ERP-WMS-01. |
| Business flow | Quy trình nghiệp vụ, ví dụ gửi yêu cầu xuất kho. |
| Source system/component | ERP module, service hoặc worker gửi dữ liệu. |
| Target system/component | WMS service, API gateway, broker hoặc file server. |
| Direction | Outbound, inbound, callback hoặc asynchronous. |
| Environment | DEV/SIT/UAT/PRE-PROD/PROD. |
| Endpoint | URL, host/port, queue/topic hoặc folder tương ứng. |
| API/schema version | Contract và schema được hỗ trợ. |
| Authentication | OAuth2, mTLS, signed webhook, SSH key hoặc cơ chế được duyệt. |
| Network | DNS, firewall, proxy, route và allowlist. |
| Owner | Chủ hệ thống nguồn, đích và integration owner. |
| Config version | Phiên bản cấu hình và thời điểm hiệu lực. |
| Test evidence | Smoke, contract, E2E, security và switch test liên quan. |

### 4.2. Cấu hình phải tách khỏi mã nguồn

Endpoint, tenant, audience, queue name và các tham số môi trường nên được quản lý bằng cấu hình triển khai hoặc secret/configuration service được doanh nghiệp phê duyệt. Không hardcode URL production trong code, script hoặc file dùng chung cho mọi môi trường.

Ví dụ cấu hình minh họa:

~~~yaml
integration:
  wms:
    baseUrl: https://wms-sit.example/api/v1
    tenant: CT09-SIT
    authAudience: wms-sit
    callbackUrl: https://erp-sit.example/integration/wms/callback
    timeoutSeconds: 15
    retryPolicy: wms-standard
    secretRef: secret-store/erp-sit/wms-client
    configVersion: IF-ERP-WMS-01-SIT-1.4
~~~

Đây là ví dụ cấu trúc, không phải cấu hình thật. Giá trị bí mật chỉ được tham chiếu bằng secret reference; không ghi secret/token/password vào file, source control hoặc log.

### 4.3. Kiểm tra tính đầy đủ của cấu hình

Mỗi interface cần kiểm tra:

- Base URL và path đúng environment.
- API version và schema version tương thích.
- Tenant/company/legal entity mapping đúng.
- Audience, scope, client ID và secret reference đúng môi trường.
- Callback URL và webhook signing configuration đúng đích.
- Queue/topic/subscription và consumer group đúng namespace.
- SFTP host, key reference, folder và quyền file đúng.
- Timeout, retry, rate limit và circuit breaker theo profile đã duyệt.
- Feature flag hoặc route flag có trạng thái đúng.

Không coi cấu hình mặc định là cấu hình đã được xác nhận. Phải so sánh cấu hình thực thi (runtime configuration) với bản cấu hình đã duyệt.

## 5. Danh tính, credential và bảo mật kết nối

### 5.1. Kiểm tra xác thực

Với từng môi trường, xác nhận:

- Client/service principal được cấp riêng.
- Credential lấy từ secret manager/vault theo đúng environment.
- Token có issuer, audience, scope và expiry đúng.
- Certificate còn hiệu lực, đúng subject/SAN, chain và trust store.
- mTLS được cấu hình đúng ở cả client và server nếu áp dụng.
- Webhook signature được xác minh bằng key của đúng môi trường.
- SSH key cho SFTP thuộc đúng service identity và host key được xác minh.

### 5.2. Kiểm tra phân quyền

Xác thực thành công không có nghĩa có quyền thực hiện mọi hành động. Test cần xác nhận principal chỉ được truy cập resource và operation cần thiết:

- ERP-SIT chỉ gọi API của WMS-SIT trong scope được cấp.
- Service account chỉ gửi/đọc đúng loại thông điệp và tenant.
- Callback chỉ chấp nhận chữ ký hoặc danh tính được đăng ký.
- Tài khoản môi trường thấp không thể đọc/ghi dữ liệu PROD.
- Credential sai, hết hạn, bị thu hồi hoặc sai audience bị từ chối.

### 5.3. Quản lý secret và certificate khi chuyển môi trường

- Tạo/cấp credential qua quy trình IAM/security.
- Lưu secret ở secret store, cấp quyền đọc cho đúng workload.
- Xác nhận cách xoay vòng và thời điểm hết hạn.
- Không đưa credential vào manifest công khai hoặc ảnh chụp màn hình.
- Khi rollback, biết credential cũ còn hiệu lực hay phải khôi phục secret reference khác.
- Có quy trình thu hồi credential bị lộ hoặc không còn sử dụng.

## 6. DNS, mạng, TLS và định tuyến

Endpoint đúng trên file cấu hình vẫn có thể không kết nối được do DNS, firewall, proxy, route hoặc certificate.

### 6.1. Network pre-check

1. DNS resolve ra địa chỉ dự kiến của đúng môi trường.
2. Route từ source subnet tới destination subnet/gateway được phép.
3. Firewall rule mở đúng protocol/port và chỉ cho nguồn cần thiết.
4. Proxy hoặc API gateway dùng đúng route và không ghi đè sang environment khác.
5. Allowlist IP giữa hai hệ thống khớp với sơ đồ triển khai.
6. TLS handshake thành công; certificate chain và hostname được xác minh.
7. Thời gian hệ thống đồng bộ để token, certificate và chữ ký không bị lỗi do clock skew.

### 6.2. Kiểm tra TLS

Không tắt kiểm tra certificate hoặc hostname để làm test pass. Nếu certificate không hợp lệ, phải sửa trust chain, SAN, expiry hoặc cấu hình TLS. Test cần ghi lại certificate identity/fingerprint phù hợp, thời hạn và kết quả handshake mà không lộ private key.

### 6.3. DNS và connection cache

Khi endpoint chuyển qua DNS alias hoặc load balancer:

- Kiểm tra TTL và thời điểm resolver cập nhật.
- Xác nhận worker/container mới và cũ không giữ cache khác nhau ngoài dự kiến.
- Kiểm tra connection pool, persistent connection và DNS cache sau khi switch.
- Xác nhận tất cả node/replica dùng cùng config version.
- Nếu dùng service discovery, xác minh registration và health status của instance đích.

## 7. Chiến lược và chuẩn bị thử nghiệm chuyển endpoint

### 7.1. Chọn cách switch

Tùy nền tảng, việc chuyển có thể thực hiện bằng:

- Thay config bundle và restart/redeploy workload.
- Cập nhật secret/config reference qua configuration service.
- Thay route tại API gateway/service mesh.
- Chuyển DNS alias hoặc load balancer backend.
- Đổi queue/topic/consumer subscription.
- Cập nhật callback/webhook registration hoặc SFTP folder.
- Dùng feature flag để bật route mới theo phạm vi đã duyệt.

Phương thức được chọn phải có version, người phê duyệt, thời điểm áp dụng và phương án quay lại. Không sửa thủ công trực tiếp trên production mà không có change record.

### 7.2. Chuẩn bị test

- Chốt interface ID và tất cả endpoint liên quan theo cả hai chiều.
- Lấy config hiện tại và config đích đã được phê duyệt.
- Xác nhận target environment sẵn sàng, health check và test account hoạt động.
- Chuẩn bị dữ liệu tổng hợp/anonymized, ID test và expected result.
- Xác nhận test không gửi thông điệp hoặc giao dịch vào production.
- Chuẩn bị quyền, credential, certificate, firewall và allowlist.
- Chốt cửa sổ test, người vận hành, người quan sát và người xác nhận.
- Xác định log, correlation ID, dashboard và nơi lưu bằng chứng.
- Chuẩn bị rollback config và tiêu chí dừng.

### 7.3. Baseline trước switch

Ghi lại:

- Endpoint/config version đang hoạt động.
- Số request/message trong queue và trạng thái xử lý.
- Các job đang chạy, connection pool và worker.
- Tỷ lệ thành công, latency, lỗi và retry baseline.
- Số bản ghi test đã gửi/nhận và trạng thái đối soát.

Baseline giúp phân biệt lỗi đã tồn tại trước switch với lỗi phát sinh sau thay đổi.

## 8. Các lớp kiểm thử cần thực hiện

### 8.1. Configuration test

So sánh runtime configuration với endpoint matrix đã duyệt. Kiểm tra URL, tenant, path, version, callback, queue, secret reference, timeout và feature flag.

### 8.2. Connectivity/smoke test

Kiểm tra DNS, TCP/TLS, health endpoint và một request an toàn không tạo giao dịch. Smoke test xác nhận kết nối cơ bản; nó không thay thế kiểm thử nghiệp vụ.

### 8.3. Contract test

Xác nhận request/response schema, required field, enum, API version, header, authentication và error response tương thích giữa consumer và provider.

### 8.4. End-to-end test

Thực hiện một luồng nghiệp vụ hoàn chỉnh từ ERP sang hệ thống đích, nhận callback/event và xác nhận trạng thái cuối ở cả hai hệ thống.

### 8.5. Negative/security test

Thử sai endpoint, sai tenant, sai credential, token sai audience, certificate hết hạn, quyền vượt scope và truy cập chéo môi trường. Kết quả cần là từ chối có kiểm soát, không phát sinh side effect.

### 8.6. Resilience test

Kiểm tra timeout, rate limit, service unavailable, retry, duplicate delivery, circuit breaker, queue backlog, replay và khôi phục sau khi endpoint hoạt động lại.

### 8.7. Operational test

Xác nhận log, metric, alert, dashboard, runbook, support contact, trace ID và khả năng xác định endpoint/config version đang được dùng.

## 9. Quy trình thực hiện một lần switch test

1. **Freeze scope:** chốt interface, môi trường nguồn/đích, thời gian và test data.
2. **Capture baseline:** lưu config hiện tại, trạng thái queue/job, health và metric.
3. **Pre-check target:** xác minh endpoint mới, certificate, credential, network và contract.
4. **Apply switch:** áp dụng config/route bundle đã duyệt theo đúng change procedure.
5. **Refresh runtime:** restart/reload workload theo thiết kế; xác nhận cache và connection pool cập nhật.
6. **Verify runtime target:** kiểm tra log/config version hoặc endpoint identity để chứng minh tiến trình thực sự dùng đích mới.
7. **Smoke/contract:** gọi health và kiểm tra contract với test identity.
8. **Run E2E:** gửi dữ liệu test và theo dõi phản hồi/callback/event tới trạng thái cuối.
9. **Run negative tests:** xác nhận không thể truy cập nhầm môi trường hoặc dùng credential không phù hợp.
10. **Run resilience checks:** kiểm tra lỗi tạm thời, retry, idempotency và replay theo phạm vi.
11. **Reconcile:** so số request, message, record và trạng thái nguồn–đích.
12. **Decide:** người phụ trách tích hợp và owner nghiệp vụ ký kết quả; nếu fail, kích hoạt rollback theo tiêu chí.
13. **Close evidence:** lưu change ID, config version, test run, log, report và quyết định.

## 10. Bộ test case cho endpoint switching

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INT-SW-01 | Runtime config đang trỏ tới endpoint SIT theo baseline. | Ghi nhận đúng endpoint/config version trước switch. |
| INT-SW-02 | Chuyển cấu hình ERP-SIT sang WMS-SIT mới đã duyệt. | Tất cả workload liên quan dùng đúng endpoint và version mới. |
| INT-SW-03 | Switch sang UAT theo release plan. | ERP-UAT gọi WMS-UAT, đúng tenant và credential UAT. |
| INT-SW-04 | Một worker chưa reload config. | Phát hiện worker dùng version cũ; không sign-off cho đến khi đồng nhất. |
| INT-SW-05 | DNS hoặc gateway route chưa cập nhật. | Smoke test fail có chẩn đoán; không tạo giao dịch nghiệp vụ. |
| INT-SW-06 | Certificate sai hostname/hết hạn. | TLS handshake bị từ chối; không tắt kiểm tra certificate để bypass. |
| INT-SW-07 | Dùng token SIT gọi endpoint PROD. | Bị từ chối do audience/scope/identity không phù hợp. |
| INT-SW-08 | ERP-PROD bị cấu hình trỏ nhầm WMS-UAT. | Guardrail/change validation phát hiện và chặn trước khi gửi dữ liệu thật. |
| INT-SW-09 | Callback URL vẫn trỏ về ERP-SIT sau khi chuyển UAT. | Test phát hiện callback sai đích; không coi luồng E2E là pass. |
| INT-SW-10 | Queue/topic hoặc consumer group dùng nhầm namespace. | Không nhận/gửi chéo môi trường; cảnh báo cấu hình sai. |
| INT-SW-11 | SFTP folder hoặc key của môi trường khác. | Kết nối/ghi file bị từ chối hoặc bị phát hiện sai scope. |
| INT-SW-12 | Request hợp lệ tới endpoint mới. | Đúng response, correlation ID và trạng thái nghiệp vụ. |
| INT-SW-13 | Gửi lại cùng request sau timeout. | Không tạo giao dịch trùng; trả kết quả theo idempotency policy. |
| INT-SW-14 | Endpoint đích tạm thời unavailable. | Retry/backoff/circuit breaker hoạt động theo cấu hình; không mất thông điệp. |
| INT-SW-15 | Endpoint hoạt động lại sau outage. | Queue được xử lý có kiểm soát; backlog giảm và đối soát đạt. |
| INT-SW-16 | Rollback về endpoint/config version trước. | Tất cả workload dùng lại version trước; không còn kết nối ngoài dự kiến. |
| INT-SW-17 | Một node có config version khác các node còn lại. | Phát hiện split configuration; giữ release ở trạng thái chưa đạt. |
| INT-SW-18 | Log/metric sau switch. | Có environment, interface ID, config version, trace/correlation ID và outcome. |

Mỗi test case phải có precondition, test data, steps, expected result, actual result, evidence, tester và reviewer. Không đánh dấu PASS chỉ dựa trên HTTP status; phải xác minh side effect và trạng thái nghiệp vụ.

## 11. Xử lý timeout, retry và thông điệp đang tồn

Endpoint switch có thể diễn ra khi queue còn message hoặc request đang chạy. Cần xác định cách xử lý để tránh mất hoặc nhân đôi dữ liệu.

### 11.1. Message đang xử lý

- Xác định queue depth và message in-flight trước khi switch.
- Quy định có drain queue, pause consumer hay chuyển route tại thời điểm nào.
- Không để cùng một message được xử lý đồng thời bởi consumer ở hai môi trường.
- Lưu offset/sequence và trạng thái message.
- Xác định cách xử lý message gửi trước switch nhưng callback đến sau switch.

### 11.2. Retry và idempotency

Retry cần có giới hạn, backoff, timeout và phân loại lỗi transient/permanent. Dùng idempotency key hoặc business reference ổn định để ngăn tạo giao dịch trùng khi request được gửi lại.

Không retry vô hạn với lỗi xác thực, schema hoặc business validation. Các lỗi đó cần alert và chuyển sang xử lý phù hợp.

### 11.3. Callback đến muộn

Callback có thể đến từ endpoint cũ sau khi client đã chuyển endpoint. Cần xác định:

- Có cho phép endpoint cũ hoạt động trong khoảng chuyển tiếp không?
- Callback cũ được nhận, từ chối hay chuyển tiếp?
- Có kiểm tra environment, signature, event ID và transaction correlation không?
- Khi nào endpoint cũ bị thu hồi hoàn toàn?

Chính sách phải được thiết kế rõ; không mở cả hai endpoint vô thời hạn chỉ để tránh lỗi callback.

## 12. Ví dụ thực hành: chuyển endpoint ERP–WMS từ SIT sang UAT

**Bối cảnh giả định:** ERP gửi yêu cầu xuất kho tới WMS qua REST API. WMS trả kết quả bằng callback. Dự án chuẩn bị chuyển kiểm thử từ SIT sang UAT để người dùng kho xác nhận luồng.

### 12.1. Cấu hình cần chuyển

| Thành phần | SIT | UAT |
|---|---|---|
| ERP runtime | ERP-SIT | ERP-UAT |
| WMS base URL | wms-sit.example/api/v1 | wms-uat.example/api/v1 |
| Tenant | CT09-SIT | CT09-UAT |
| Client identity | svc-erp-sit-wms | svc-erp-uat-wms |
| Token audience | wms-sit | wms-uat |
| Callback | erp-sit.example/integration/wms/callback | erp-uat.example/integration/wms/callback |
| Queue/namespace | wms-sit | wms-uat |
| Data | SIT synthetic | UAT test data |

Các giá trị host được rút gọn để minh họa. Khi thực hiện phải dùng endpoint đầy đủ đã được owner cung cấp.

### 12.2. Các bước thử

1. Lưu config version SIT, queue depth, request đang xử lý và health baseline.
2. Xác minh WMS-UAT, tenant UAT, credential/audience UAT, callback và queue đã sẵn sàng.
3. Áp dụng config bundle UAT đã duyệt và reload tất cả worker/instance liên quan.
4. Xác nhận runtime version đồng nhất; không còn worker dùng config SIT.
5. Gửi một yêu cầu test có ID riêng, ví dụ UAT-OUT-0001.
6. Kiểm tra request tới WMS-UAT, tenant CT09-UAT và callback quay về ERP-UAT.
7. Xác nhận trạng thái yêu cầu xuất kho ở cả ERP và WMS khớp, có cùng correlation ID.
8. Dùng token SIT thử gọi WMS-UAT và thử route sang PROD; các yêu cầu sai phải bị từ chối, không có dữ liệu được tạo.
9. Gửi lại request test để kiểm tra idempotency; chỉ có một nghiệp vụ tương ứng.
10. Lưu log, config version, response, callback, queue và biên bản UAT.

### 12.3. Điều kiện pass

- Outbound API dùng đúng WMS-UAT.
- Callback nhận tại ERP-UAT.
- Tenant, credential, audience và queue đúng môi trường.
- Request/response schema tương thích.
- Trạng thái nghiệp vụ khớp ở hai hệ thống.
- Không có request nào đi vào SIT hoặc PROD ngoài phạm vi.
- Không phát sinh duplicate khi retry.
- Log và metric truy vết được toàn bộ luồng.

Nếu một worker còn dùng endpoint SIT hoặc callback quay về ERP-SIT, test phải FAIL dù request đầu tiên đã tới WMS-UAT thành công.

## 13. Rollback và khôi phục endpoint

### 13.1. Khi nào rollback?

Kích hoạt rollback khi:

- Endpoint mới không ổn định hoặc không đạt smoke/contract/E2E.
- Credential/certificate/network chưa đúng và không thể sửa trong cửa sổ cho phép.
- Có nguy cơ dữ liệu đi chéo môi trường.
- Callback, queue hoặc file exchange không thể xử lý đúng.
- Runtime config không đồng nhất giữa các node.
- Lỗi gây mất, trùng hoặc sai trạng thái giao dịch.

### 13.2. Quy trình rollback

1. Dừng gửi giao dịch mới hoặc bật pause/feature flag theo runbook.
2. Ghi nhận request/message đã gửi tới endpoint mới và trạng thái từng giao dịch.
3. Xác định callback, queue hoặc file đang chờ.
4. Khôi phục config/route version trước đã lưu.
5. Reload worker, connection pool và cache theo thiết kế.
6. Xác minh tất cả node dùng endpoint/version cũ.
7. Kiểm tra health, smoke và một luồng thử an toàn.
8. Đối soát giao dịch đã gửi trong khoảng chuyển tiếp; không gửi lại mù quáng.
9. Thu hồi hoặc khóa cấu hình/credential mới nếu cần.
10. Ghi incident/change record và kế hoạch khắc phục trước lần thử tiếp theo.

Rollback endpoint không tự động đảo các giao dịch đã được hệ thống đích xử lý. Cần đối chiếu transaction ID và quyết định replay, compensate hoặc giữ nguyên theo quy trình nghiệp vụ.

## 14. Tiêu chí nghiệm thu và bàn giao vận hành

Một lần chuyển endpoint chỉ được sign-off khi:

- Endpoint inventory và environment matrix được owner hai đầu xác nhận.
- Config bundle có version, approver và runtime evidence.
- Credential, certificate, DNS, firewall, proxy, route và TLS đạt.
- Outbound, inbound, callback và asynchronous path được kiểm tra.
- Contract và E2E test đạt theo phạm vi.
- Negative test chứng minh cách ly môi trường.
- Retry, idempotency, queue backlog và callback muộn được xử lý.
- Không còn node/worker dùng config cũ ngoài kế hoạch.
- Monitoring, alert, dashboard và runbook được bàn giao.
- Rollback được diễn tập hoặc có bằng chứng kiểm tra phù hợp.
- Defect và ngoại lệ có owner, hạn và quyết định.

### 14.1. Bằng chứng cần lưu

- Change/request ID và phê duyệt.
- Endpoint inventory/environment matrix.
- Config version trước/sau và runtime version.
- Test plan, test case, expected/actual và test run ID.
- Log có timestamp, environment, interface ID và correlation ID.
- Kết quả DNS/TLS/connectivity và health check.
- Kết quả contract, E2E, security, resilience và negative test.
- Queue/message reconciliation và báo cáo duplicate/loss.
- Rollback result hoặc quyết định không cần rollback.
- Sign-off của integration owner và process owner.

### 14.2. Người xác nhận

| Vai trò | Xác nhận |
|---|---|
| Integration owner | Endpoint, contract, route, credential và E2E flow. |
| System owner của hệ thống đích | Endpoint/tenant đích, health, quyền và log phía provider. |
| Security/network | IAM, certificate, TLS, firewall, allowlist và isolation. |
| QA/test lead | Test coverage, kết quả, defect và bằng chứng. |
| Process owner | Trạng thái nghiệp vụ và kết quả UAT. |
| Operations/release manager | Monitoring, runbook, rollback và hỗ trợ. |

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ thay base URL. | Callback, queue, SFTP hoặc webhook vẫn trỏ môi trường cũ. | Lập inventory toàn bộ đường giao tiếp hai chiều. |
| Dùng chung credential giữa SIT và UAT. | Khó cách ly và khó truy vết quyền. | Principal/secret riêng theo môi trường. |
| Test chỉ bằng HTTP 200. | Không chứng minh đúng tenant, dữ liệu hoặc trạng thái nghiệp vụ. | Kiểm tra E2E, side effect và reconciliation. |
| Không reload worker/cache. | Một số node vẫn gọi endpoint cũ. | Kiểm tra runtime config trên tất cả instance. |
| Tắt TLS verification để test pass. | Che lỗi certificate và tạo rủi ro bảo mật. | Sửa trust chain, hostname hoặc certificate. |
| Không kiểm tra negative routing. | Dữ liệu test có thể vào production. | Thử sai audience/route và xác nhận bị chặn. |
| Switch khi queue còn message mà không có kế hoạch. | Mất, trùng hoặc xử lý sai thứ tự. | Drain/pause, giữ offset và đối soát in-flight message. |
| Retry không có idempotency. | Tạo giao dịch trùng. | Dùng request key và quy tắc replay. |
| Không lưu config version. | Không xác định được runtime đang dùng cấu hình nào. | Version hóa config và ghi trong log/run manifest. |
| Không chuẩn bị rollback. | Sự cố kéo dài và khó khôi phục. | Lưu config cũ, test rollback và đặt decision point. |

## 16. Checklist thử nghiệm chuyển endpoint

### Cấu hình và môi trường

- [ ] Endpoint inventory có đủ outbound, inbound, callback, event, queue và file exchange.
- [ ] Environment matrix xác định đúng source, target, tenant và data scope.
- [ ] URL/path/API version/schema version đúng với môi trường đích.
- [ ] Config bundle có version, owner, approval và runtime verification.
- [ ] Không hardcode endpoint/secret trong source code hoặc log.

### Kết nối và bảo mật

- [ ] DNS, route, firewall, proxy, allowlist và TLS đạt.
- [ ] Credential, audience, scope, certificate và service identity đúng môi trường.
- [ ] Callback/webhook signing và SFTP host key được xác minh.
- [ ] Negative test chứng minh credential/route sai môi trường bị từ chối.
- [ ] Dữ liệu production không đi vào môi trường thấp hơn.

### Luồng nghiệp vụ và vận hành

- [ ] Smoke, contract và E2E test đạt.
- [ ] Tất cả worker/node dùng cùng config version đã duyệt.
- [ ] Retry, timeout, idempotency, queue và callback muộn được kiểm tra.
- [ ] Không có request/message bị mất hoặc nhân đôi chưa giải thích.
- [ ] Log/metric/alert có environment, interface ID và correlation ID.
- [ ] Rollback/restore config được kiểm tra và có người chịu trách nhiệm.
- [ ] Defect, exception, reconciliation và sign-off được lưu đầy đủ.

**Kết quả cần đạt:** chuyển endpoint giữa các môi trường phải được kiểm tra như một thay đổi cấu hình tích hợp có kiểm soát. Đúng URL chỉ là điều kiện đầu tiên; hệ thống còn phải dùng đúng tenant, danh tính, quyền, mạng, callback và kênh bất đồng bộ, đồng thời giữ cách ly dữ liệu và có thể khôi phục. Chỉ khi runtime evidence, kiểm thử nghiệp vụ, kiểm thử âm tính và bằng chứng vận hành đều đạt, endpoint mới đủ điều kiện được nghiệm thu và sử dụng ở môi trường tiếp theo.
