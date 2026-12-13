# Theo dõi Slack API changelog, thư viện phụ thuộc và phương thức bị thay thế

Slack API, Slack Java SDK và các thư viện nền tảng không phát hành thay đổi cùng một nhịp. Một method Web API có thể được đánh dấu deprecated trước khi phiên bản Java SDK mới xuất hiện; một bản SDK có thể sửa lỗi transport mà không thay đổi Slack API; một dependency HTTP hoặc JSON transitive có thể tạo lỗ hổng bảo mật dù code tích hợp Slack không đổi.

Vì vậy, vận hành tích hợp Slack cần theo dõi ba luồng riêng: **vòng đời API/method**, **vòng đời Slack Java SDK**, và **vòng đời dependency/runtime của ứng dụng**. Hãy duy trì inventory những method đang dùng, kiểm tra changelog và release notes định kỳ, có kế hoạch thay thế trước ngày ngừng hỗ trợ, rồi xác minh bằng contract test và rollout có kiểm soát. Không đợi đến khi production trả `method_not_found`, `invalid_arguments` hoặc lỗi xác thực mới bắt đầu tìm phương án.

## 1. Ba luồng thay đổi cần theo dõi

| Luồng | Thay đổi có thể xảy ra | Nguồn cần theo dõi | Tác động lên ứng dụng |
|---|---|---|---|
| Slack Web API và Events API | Method/field deprecated, method mới, thay đổi scope, payload, rate limit, event hoặc response | Slack API changelog, method/event reference, platform documentation | Có thể phải sửa request, quyền OAuth, handler, retry hoặc data mapping |
| Slack Java SDK | API Java mới, sửa bug, thay đổi model/builder, transport, Bolt middleware, Java baseline | Slack Java SDK GitHub releases, migration notes, Javadoc | Có thể cần đổi dependency, code compile, cấu hình HTTP/WebSocket hoặc handler |
| Dependency và runtime | CVE, bản vá, Java/Spring compatibility, HTTP client, JSON parser, logging hoặc TLS behavior | Maven Central, release notes của dependency, security advisory, Spring/JDK release notes | Có thể cần nâng version, loại trừ transitive dependency, đổi cấu hình hoặc runtime |

Không suy ra rằng nâng Slack Java SDK tự động giải quyết mọi API deprecation. SDK là thư viện client; Slack Web API chạy phía dịch vụ. Ngược lại, API method chưa deprecated cũng không có nghĩa phiên bản SDK đang dùng đã hết lỗi bảo mật hoặc tương thích runtime.

## 2. Nguồn chính thức và cách đọc chúng

Ưu tiên nguồn chính thức theo thứ tự:

1. **Slack API changelog:** thông báo thay đổi nền tảng, deprecation, retirement, rollout và ngày hiệu lực.
2. **Method/event reference:** hợp đồng cụ thể của method hoặc event đang dùng, gồm scope, tham số, response, lỗi và giới hạn.
3. **Slack Java SDK releases:** thay đổi trong artifact Java, bug fix, API model, Bolt và transport.
4. **Javadoc của đúng phiên bản SDK:** xác nhận class, method, builder và accessor có thực sự tồn tại trong dependency đang pin.
5. **Release notes/security advisories của dependency nền:** HTTP client, JSON library, logging, Spring và JDK.

Một changelog entry thường chỉ tóm tắt thay đổi. Khi phát hiện mục liên quan, mở trang reference của method/event để xác định chính xác ứng dụng có dùng phần bị ảnh hưởng hay không. Kiểm tra cả request và response: một field response thay đổi có thể làm hỏng mapping dù request vẫn thành công.

Không dùng một bài blog, câu trả lời diễn đàn hoặc changelog cũ làm căn cứ duy nhất để quyết định method còn được hỗ trợ. Lưu link nguồn chính thức, ngày kiểm tra và người chịu trách nhiệm trong ticket hoặc inventory.

## 3. Phân biệt deprecation, retirement và breaking change

Các thuật ngữ này có ý nghĩa vận hành khác nhau:

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
| Active/supported | Method hoặc field hiện được hỗ trợ | Tiếp tục theo dõi và giữ test hợp đồng |
| Deprecated | Nhà cung cấp khuyến nghị không dùng nữa; có thể công bố phương án thay thế | Lập kế hoạch migration, không tạo thêm usage mới |
| Sunset/retirement announced | Có ngày hoặc giai đoạn ngừng hỗ trợ | Đặt deadline trước ngày hiệu lực và kiểm thử phương án thay thế |
| Retired/removed | Method không còn dùng được hoặc không còn được hỗ trợ | Chuyển sang method/flow thay thế; không retry method cũ |
| Breaking change | Hành vi, kiểu dữ liệu hoặc hợp đồng thay đổi theo cách có thể phá client | Đánh giá ảnh hưởng, nâng cấp có kiểm soát và chạy compatibility tests |
| Additive change | Thêm field, event hoặc khả năng mới mà không nhất thiết phá client | Kiểm tra parser có chịu được field chưa biết và cập nhật khi cần |

Deprecated không nhất thiết đồng nghĩa method sẽ bị xóa ngay. Tuy nhiên, không nên tiếp tục mở rộng usage mới vì chi phí migration thường tăng theo số caller và số template phụ thuộc vào method đó.

Breaking change cũng không chỉ là xóa method. Thay đổi scope, rate limit, thời hạn token, response field, lỗi trả về, semantics thread hoặc hành vi mặc định đều có thể làm thay đổi kết quả nghiệp vụ.

## 4. Duy trì inventory API method đang sử dụng

Không thể đánh giá changelog nếu không biết ứng dụng đang gọi những method nào. Hãy duy trì inventory có thể truy ngược từ method tới code, scope, owner và test.

Một bản ghi tối thiểu nên có:

| Trường | Ví dụ |
|---|---|
| Slack method/event | `chat.postMessage`, `chat.update`, `files.completeUploadExternal`, `app_mention` |
| Code owner | `SlackMessageSender`, `SlackFilePublisher`, `MentionEventHandler` |
| Delivery mode | Web API, Incoming Webhook, Events API HTTP, Socket Mode |
| Token type | Bot, user hoặc App-level token tùy luồng |
| OAuth scopes | `chat:write`, `files:write` hoặc scope tương ứng theo method |
| Request/response contract | Field bắt buộc, field tùy chọn, response/error được xử lý |
| Rate limit behavior | Bucket, `Retry-After`, concurrency và retry policy |
| Deprecation status | Active, deprecated, retirement announced hoặc retired |
| Replacement | Method/flow thay thế và ticket migration |
| Tests | Unit, contract, sandbox integration và test owner |
| Last reviewed | Ngày đối chiếu tài liệu Slack gần nhất |

Inventory có thể lưu trong tài liệu vận hành hoặc một file machine-readable của dự án nếu quy trình repo cho phép. Bài học này không yêu cầu tạo một file mới; mục tiêu là xác định trách nhiệm và cách giữ inventory cập nhật.

### Tìm usage trong codebase

Tìm kiếm source để tìm lời gọi trực tiếp và các wrapper:

```bash
rg -n "chatPostMessage|chatUpdate|filesUpload|filesCompleteUploadExternal|oauthV2Access" src
rg -n "chat\.postMessage|chat\.update|files\.upload|files\.completeUploadExternal" .
```

Tên Java method có thể khác tên Slack Web API method. Một adapter nội bộ cũng có thể che tên method sau interface chung; vì vậy, kết hợp tìm kiếm source với inventory và dependency/API test. Không dựa duy nhất vào tìm kiếm chuỗi vì method có thể được gọi qua reflection, generated client hoặc wrapper.

## 5. Thiết lập quy trình theo dõi changelog

Một quy trình hiệu quả cần đều đặn, có người sở hữu và có cách chuyển phát hiện thành công việc cụ thể.

### Nhịp kiểm tra gợi ý

- **Mỗi sprint hoặc mỗi tháng:** kiểm tra Slack API changelog, Slack Java SDK releases và security advisories của dependency trực tiếp.
- **Trước mỗi lần nâng SDK/Spring/JDK:** rà compatibility matrix, migration notes và deprecation warnings.
- **Khi Slack thông báo retirement:** tạo ticket ngay, ghi deadline, owner, phạm vi usage và replacement.
- **Trước release production:** kiểm tra không còn method retired trong đường đi được triển khai; chạy contract/integration tests.
- **Sau release:** theo dõi API error rate, `invalid_auth`, `missing_scope`, `method_not_found`, lỗi parse và response warnings.

Đây là cadence vận hành gợi ý, không phải lịch phát hành do Slack quy định. Có thể tự động hóa việc phát hiện release hoặc advisory bằng công cụ dependency management, nhưng quyết định ảnh hưởng API vẫn cần người kiểm tra method reference và changelog.

### Quy trình xử lý một changelog entry

1. Đọc entry và xác định ngày công bố, ngày bắt đầu deprecation/retirement và thời điểm có hiệu lực.
2. Xác định method, event, field, scope, token type hoặc SDK artifact bị ảnh hưởng.
3. Tìm tất cả caller trong code và cấu hình triển khai.
4. Đánh giá ảnh hưởng tới request, response, rate limit, retry, OAuth và dữ liệu đang lưu.
5. Xác định replacement chính thức hoặc phương án thay thế được Slack hỗ trợ.
6. Tạo migration ticket có owner, deadline, acceptance criteria và rollback plan.
7. Thêm test tái hiện hành vi cũ và test hợp đồng mới.
8. Triển khai adapter/flow mới song song nếu có thể.
9. Rollout theo môi trường hoặc installation, quan sát lỗi và latency.
10. Xóa code cũ sau khi xác nhận không còn caller và job cũ.

Không đánh dấu migration hoàn tất chỉ vì code compile. Phải xác minh scope, installation, payload, response, rate limit và hành vi thực tế trong workspace sandbox.

## 6. Ví dụ migration method bị thay thế: upload file

Một ví dụ quan trọng trong Slack platform là luồng upload file cũ `files.upload` được thay thế bằng external upload flow. Luồng mới tách upload thành các bước: xin URL upload, gửi bytes và hoàn tất chia sẻ file. Khi gặp deprecation/retirement như vậy, không thể chỉ đổi tên Java method; toàn bộ vòng đời upload và trạng thái lỗi cần được cập nhật.

| Luồng cũ | Luồng mới | Thay đổi cần xử lý |
|---|---|---|
| `files.upload` | `files.getUploadURLExternal` | Xin `upload_url` và `file_id` với filename/length |
| Gửi file qua một method | HTTP POST bytes tới `upload_url` | Xử lý content length, content type, timeout và upload response |
| Method hoàn tất cùng upload | `files.completeUploadExternal` | Hoàn tất một lần, chia sẻ file tới channel nếu cần và kiểm tra `ok` |
| Một response tổng hợp | Ticket/upload state/complete response | Lưu `file_id`, trạng thái từng bước và xử lý kết quả `UNKNOWN` |

Luồng Java minh họa:

```java
// 1. Xin upload URL và file ID qua Slack Web API.
FilesGetUploadURLExternalResponse ticket = methods.filesGetUploadURLExternal(req -> req
    .filename(filename)
    .length(fileBytes.length));

if (!ticket.isOk()) {
    throw new SlackUploadException(ticket.getError());
}

// 2. Gửi bytes tới URL do Slack cấp bằng HTTP client phù hợp.
uploadHttpClient.postBytes(ticket.getUploadUrl(), fileBytes);

// 3. Hoàn tất upload và tùy chọn chia sẻ vào channel.
FilesCompleteUploadExternalResponse completed =
    methods.filesCompleteUploadExternal(req -> req
        .files(List.of(new FilesCompleteUploadExternalRequest.FileDetails(
            ticket.getFileId(), title)))
        .channelId(channelId));

if (!completed.isOk()) {
    throw new SlackUploadException(completed.getError());
}
```

Đây là ví dụ khung; kiểu builder và `FileDetails` phải khớp phiên bản Slack Java SDK đang pin. Bước upload bytes không phải Slack Web API method thông thường và cần dùng URL tạm thời do Slack trả về. Bảo vệ URL này như dữ liệu nhạy cảm, không log hoặc lưu lâu hơn cần thiết.

Migration cần kiểm thử thêm:

- `filename`, `length`, content type và bytes thực tế khớp nhau.
- Upload URL hết hạn hoặc upload bytes timeout.
- `files.completeUploadExternal` chỉ được gọi một lần cho một upload ticket.
- Nếu complete timeout, đối soát `file_id` trước khi tạo upload flow mới.
- `channel_id` đúng workspace và bot có quyền chia sẻ.
- Scope mới/hiện tại phù hợp với external upload flow.
- File private và file được chia sẻ có trạng thái khác nhau.
- Không retry mù quáng nếu Slack có thể đã hoàn tất thao tác.

Ví dụ này cho thấy một deprecation có thể yêu cầu thay đổi data model, queue state và retry policy chứ không chỉ đổi một dòng code.

## 7. Theo dõi Slack Java SDK releases

Slack Java SDK cung cấp API client, Bolt framework và các module transport. Khi đọc release notes, hãy phân loại thay đổi:

- API model hoặc builder mới/thay đổi.
- Bug fix cho response parsing, OAuth, Socket Mode, Webhook hoặc retry.
- Thay đổi Java version tối thiểu.
- Thay đổi package/class hoặc module artifact.
- Thay đổi HTTP/WebSocket transport và dependency transitive.
- Security fix hoặc dependency upgrade.
- Thay đổi Bolt middleware, authorization hoặc `InstallationService` contract.

Không nâng một artifact `com.slack.api` riêng lẻ lên version khác nếu những artifact Slack SDK khác trong cùng ứng dụng vẫn ở version cũ mà chưa xác minh compatibility. Nên quản lý tất cả Slack SDK artifacts qua một version property hoặc version catalog để tránh lệch model và runtime.

### Maven: pin phiên bản tập trung

```xml
<properties>
    <slack-java-sdk.version>REVIEWED_VERSION</slack-java-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>slack-api-client</artifactId>
        <version>${slack-java-sdk.version}</version>
    </dependency>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt-jetty</artifactId>
        <version>${slack-java-sdk.version}</version>
    </dependency>
</dependencies>
```

`REVIEWED_VERSION` là placeholder; thay bằng version đã kiểm tra từ release chính thức và Maven repository. Chỉ khai báo artifact mà ứng dụng thực sự dùng. Nếu chạy Spring Boot với Jakarta hoặc Socket Mode, chọn đúng artifact tương thích với servlet/WebSocket stack thay vì sao chép nguyên ví dụ Jetty.

### Gradle: version catalog

```toml
[versions]
slack-java-sdk = "REVIEWED_VERSION"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
slack-bolt = { module = "com.slack.api:bolt", version.ref = "slack-java-sdk" }
```

Trong build file:

```kotlin
dependencies {
    implementation(libs.slack.api.client)
    implementation(libs.slack.bolt)
}
```

Không dùng dynamic version như `1.+` trong production. Dynamic resolution khiến cùng một commit có thể resolve dependency khác nhau ở các lần build. Pin version, commit lockfile nếu dự án dùng dependency locking và bật dependency verification/checksum khi phù hợp.

## 8. Kiểm tra dependency tree và xung đột phiên bản

Sau khi nâng SDK, kiểm tra version thực tế được resolve, không chỉ nhìn file build.

Maven:

```bash
mvn dependency:tree -Dincludes=com.slack.api
mvn help:effective-pom
```

Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency com.slack.api --configuration runtimeClasspath
```

Kiểm tra:

- Các artifact Slack SDK có cùng release line theo hướng dẫn của SDK.
- Không có bản cũ bị kéo vào qua dependency khác.
- Không có hai phiên bản JSON/HTTP client gây classpath conflict.
- Artifact Bolt tương thích servlet namespace (`javax` hoặc `jakarta`) và runtime.
- JDK/Spring Boot version đáp ứng yêu cầu tối thiểu của release mới.
- Test/runtime classpath không khác biệt bất ngờ với production packaging.

Không giải quyết xung đột bằng cách exclude dependency tùy tiện. Trước khi override transitive dependency, xác minh API compatibility, security advisory và test transport thực tế.

## 9. Quản lý security advisory và dependency updates

Slack SDK không phải dependency duy nhất cần theo dõi. HTTP client, JSON serializer, logging framework, Spring, servlet container, WebSocket implementation và JDK đều ảnh hưởng đến việc gửi/nhận Slack.

Một quy trình dependency hygiene có thể gồm:

- Dùng Dependabot, Renovate hoặc công cụ nội bộ để mở pull request cập nhật dependency.
- Bật Maven/Gradle dependency locking hoặc verification nếu dự án yêu cầu build tái lập.
- Chạy công cụ SCA/security scan trên dependency graph và SBOM.
- Ưu tiên bản vá security theo mức độ ảnh hưởng và exploitability, không chỉ theo số version.
- Kiểm tra release notes để phát hiện thay đổi runtime hoặc Java baseline.
- Chạy unit, contract, integration và smoke tests trước khi merge.
- Xác minh image/container build dùng đúng JDK và dependency đã kiểm tra.
- Ghi lại lý do trì hoãn một bản cập nhật có rủi ro hoặc không tương thích.

Không nâng mọi dependency cùng một lúc nếu không thể xác định nguyên nhân khi test thất bại. Nhóm các thay đổi liên quan, review diff dependency tree và giữ khả năng rollback.

## 10. Kiểm tra API deprecation trong response và logs

Slack API response có thể chứa warning ở top-level hoặc trong `response_metadata.warnings`. Warning có thể giúp phát hiện request format cũ, header thiếu hoặc hành vi cần cập nhật. Tuy nhiên, không phải mọi deprecation đều bảo đảm có warning runtime; changelog và method reference vẫn là nguồn chính.

Với Web API, theo dõi:

- HTTP status.
- `ok` và `error`.
- Top-level `warning` nếu có.
- `response_metadata.warnings` và `response_metadata.messages` nếu có.
- Request ID từ HTTP response header nếu transport expose.
- Slack method, SDK version và app release version.

Với Incoming Webhooks, kiểm tra HTTP status và response body text; không áp parser `ok/error/response_metadata` của Web API cho webhook response.

Không log toàn bộ response hoặc request payload nếu có nội dung khách hàng, token hay webhook URL. Log mã warning, method, version, correlation ID và request ID đã redact.

## 11. Không bỏ qua lỗi compile và runtime sau khi nâng SDK

Một bản SDK mới có thể đổi package, model hoặc builder. Sau khi cập nhật version:

1. Chạy compile để phát hiện API Java đã đổi.
2. Sửa import và builder theo Javadoc/release notes của version mới.
3. Chạy unit tests cho template, response adapter và error classifier.
4. Chạy contract tests với request/response fixture.
5. Chạy integration test trong workspace Slack sandbox.
6. Khởi động ứng dụng với cùng JDK, Spring profile và transport config như production.
7. Kiểm tra startup, OAuth installation store, Socket Mode/HTTP ingress và connection pool.
8. Gửi một notification test qua mỗi delivery mode đang sử dụng.
9. Quan sát warning, API errors, latency, rate limit và reconnect behavior.

Không xem `mvn test` hoặc `gradle test` thành bằng chứng duy nhất rằng Slack API method còn được hỗ trợ. Compile test kiểm tra Java source; contract/integration test kiểm tra hợp đồng dịch vụ và quyền thực tế.

## 12. Thay thế method mà không làm gián đoạn delivery

Khi method cũ có replacement, hãy thiết kế adapter để caller nghiệp vụ không phụ thuộc trực tiếp vào method Slack. Ví dụ:

```java
public interface SlackFilePublisher {
    PublishedFile publish(FileCommand command);
}
```

Caller gọi `SlackFilePublisher`; implementation chịu trách nhiệm dùng flow upload hiện hành. Khi Slack thay đổi method, thay adapter và test thay vì sửa mọi service nghiệp vụ.

Quy trình migration an toàn:

- **Inventory:** tìm caller, job đang pending, template, scope và installation.
- **Contract:** ghi lại input/output cũ và mới, lỗi, rate limit, side effect và giới hạn.
- **Adapter:** triển khai flow mới phía sau interface ổn định.
- **Compatibility:** nếu cần, giữ đọc dữ liệu cũ trong giai đoạn chuyển đổi nhưng không tạo request mới bằng method đã retired.
- **Canary:** bật cho sandbox hoặc một nhóm installation có thể rollback.
- **Observe:** so sánh accepted rate, latency, error class, duplicate và queue age.
- **Cutover:** chuyển toàn bộ traffic khi tiêu chí pass đạt.
- **Cleanup:** xóa method cũ, dependency không còn dùng và feature flag sau khi hết job cũ.

Không gửi cùng một notification qua cả method cũ và mới để “so sánh” nếu điều đó tạo message trùng trong channel. Nếu cần đối chiếu, dùng dry-run/fixture hoặc workspace sandbox riêng.

## 13. Xử lý OAuth scope khi method thay thế yêu cầu quyền khác

Một method mới có thể yêu cầu scope khác hoặc cách authorization khác. Kiểm tra method reference của cả method cũ và method mới:

- Bot scope hay user scope?
- Có yêu cầu app được thêm vào channel không?
- Có cần scope đọc bổ sung để đối soát trạng thái không?
- Token type nào được hỗ trợ?
- Có thay đổi quyền khi upload, chia sẻ file hoặc mở conversation không?
- Installation hiện tại có cần reauthorization/reinstall để cấp scope mới không?

Thêm scope vào manifest/code không tự động cấp quyền cho token đã phát hành. Thường cần quy trình OAuth consent/reinstall theo chính sách Slack app. Không yêu cầu quyền rộng hơn nếu replacement chỉ cần một scope hẹp.

Nếu scope mới chưa được cấp, phân loại `missing_scope` thành configuration block; không retry liên tục. Theo dõi tỷ lệ installation đã được nâng cấp và giữ khả năng dừng migration nếu chưa đủ workspace được authorize.

## 14. Kiểm thử hợp đồng cho method đang dùng và replacement

Mỗi adapter Slack nên có test chứng minh request đúng method và xử lý response theo hợp đồng.

| Nhóm test | Assertion |
|---|---|
| Request contract | Đúng endpoint/method, tham số bắt buộc, encoding và content type |
| Scope/auth | Token type và scope đúng; `missing_scope` được phân loại riêng |
| Response contract | `ok`, `error`, warnings và method-specific fields được parse đúng |
| Rate limit | HTTP 429 đọc `Retry-After`, cập nhật bucket và không retry sớm |
| Deprecated path | Không còn caller mới cho method đã deprecated/retired |
| Replacement | Flow mới hoàn tất đủ bước và lưu đúng resource ID/state |
| Idempotency | Retry/timeout không tạo duplicate side effect ngoài policy |
| Compatibility | SDK version và transport thực tế tương thích JDK/Spring |
| Integration | Workspace sandbox chấp nhận request và quyền thực tế phù hợp |

Fixture nên chứa cả success, lỗi nghiệp vụ, warning, response thiếu field tùy chọn và lỗi parse. Parser nên chịu được field mới chưa biết nếu JSON model/serializer hỗ trợ; không giả định response luôn chứa mọi field.

## 15. Rollout và rollback một thay đổi Slack integration

Không nâng SDK hoặc thay method trên toàn bộ installation mà không có kế hoạch quan sát.

Một rollout có thể chia thành:

1. Local/unit test và contract test.
2. Workspace development/sandbox.
3. Staging với token/scope và network tương tự production.
4. Canary một nhóm installation hoặc một phần traffic.
5. Mở rộng dần sau khi đạt error/latency criteria.
6. Hoàn tất và xóa feature flag/adapter cũ sau thời gian ổn định.

Rollback cần được thiết kế trước. Nếu API cũ vẫn được Slack hỗ trợ, có thể quay lại implementation cũ trong thời gian ngắn; nếu method đã retired, rollback code không khôi phục khả năng phía Slack. Trong trường hợp đó, rollback phải là quay về bản ứng dụng vẫn dùng replacement flow đã được xác minh hoặc tắt tạm loại notification liên quan với thông báo vận hành rõ ràng.

Database migration phải tương thích ngược trong giai đoạn rollout nhiều phiên bản. Nếu flow mới cần cột trạng thái hoặc resource ID mới, thêm schema trước, deploy code đọc được cả trạng thái cũ/mới, rồi mới chuyển traffic và dọn field cũ sau.

## 16. Theo dõi sau migration

Sau khi thay method hoặc nâng SDK, theo dõi ít nhất:

- Delivery success/accepted rate theo Slack method và SDK version.
- `error` code như `method_not_found`, `invalid_arguments`, `missing_scope`, `invalid_auth` và lỗi replacement-specific.
- HTTP 429, `Retry-After` và bucket blocked duration.
- HTTP 5xx, timeout và trạng thái `UNKNOWN`.
- Warning top-level và `response_metadata.warnings`.
- Request latency p50/p95/p99 và queue age.
- Duplicate message/resource count.
- Tỷ lệ installation đã cấp đủ scope mới.
- Retry, dead-letter và notification hết TTL.
- SDK/Java/Spring version đang chạy theo deployment.

Đặt alert khi lỗi method tăng đột biến sau release, warning mới xuất hiện hoặc accepted rate giảm so với baseline. Không đưa token, webhook URL, message text hoặc user data vào metric label.

## 17. Runbook khi phát hiện method deprecated hoặc retired

1. Xác nhận thông tin từ Slack API changelog và method reference chính thức.
2. Ghi rõ trạng thái hiện tại, ngày retirement và replacement được công bố.
3. Tìm tất cả caller, wrapper, job, template và integration test.
4. Xác định scope/token, rate limit, response fields và side effects thay đổi.
5. Mở migration ticket với owner, deadline và acceptance criteria.
6. Triển khai adapter mới và cập nhật contract tests.
7. Kiểm tra dependency tree, JDK/Spring compatibility nếu cần nâng SDK.
8. Test trong workspace sandbox, sau đó staging/canary.
9. Theo dõi error/warning/latency/duplicate và mở rộng rollout.
10. Xóa usage cũ, cập nhật inventory và lưu bằng chứng kiểm thử.

Nếu method đã retired và request trả lỗi, dừng retry method đó. Chuyển job sang trạng thái configuration/migration blocked, giữ dữ liệu nghiệp vụ và triển khai replacement. Không để retry queue gửi lặp request chắc chắn không còn được hỗ trợ.

## 18. Checklist quản lý vòng đời Slack integration

- [ ] Có inventory các Slack API method, event, webhook và SDK artifact đang dùng.
- [ ] Mỗi method có owner, scope, delivery mode, replacement và test liên quan.
- [ ] Có cadence kiểm tra Slack API changelog và Java SDK releases.
- [ ] Có theo dõi dependency/security advisory cho HTTP, JSON, Spring và JDK.
- [ ] Các artifact `com.slack.api` được pin và nâng cấp đồng bộ theo compatibility đã kiểm tra.
- [ ] Không dùng dynamic dependency version trong production build.
- [ ] CI kiểm tra dependency tree, compile, unit/contract test và security scan.
- [ ] Deprecation/retirement có ticket, deadline, owner và migration plan.
- [ ] Replacement đã kiểm tra scope, token type, rate limit và response contract.
- [ ] Có sandbox integration test và rollout/canary criteria.
- [ ] Có rollback/feature-disable plan; không dựa vào method đã retired.
- [ ] Logs/metrics ghi method, SDK version và error code nhưng không lộ secret.
- [ ] Inventory được cập nhật sau khi migration hoàn tất.

## 19. Tài liệu tham khảo

- [Slack API changelog](https://docs.slack.dev/changelog/)
- [Slack Web API methods](https://docs.slack.dev/reference/methods/)
- [Slack API deprecations](https://docs.slack.dev/changelog/)
- [Slack Java SDK releases](https://github.com/slackapi/java-slack-sdk/releases)
- [Slack Java SDK repository](https://github.com/slackapi/java-slack-sdk)
- [Slack Java SDK documentation](https://docs.slack.dev/tools/java-slack-sdk/)
- [Slack: External file upload flow](https://docs.slack.dev/messaging/working-with-files/)
- [Maven dependency plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Gradle dependency insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/)

## 20. Nguyên tắc cần ghi nhớ

Theo dõi Slack API changelog, method reference, Slack Java SDK releases và dependency/security advisories như các luồng riêng. Duy trì inventory để biết ứng dụng đang dùng method, event, scope, token type và artifact nào. Khi phát hiện deprecation hoặc retirement, xác định ngày hiệu lực và replacement chính thức, tìm mọi caller, cập nhật adapter/test, kiểm tra OAuth scope và rollout có kiểm soát.

Pin phiên bản Slack SDK tập trung, kiểm tra dependency tree và JDK/Spring compatibility; không dựa vào việc compile thành công để kết luận API còn được hỗ trợ. Một migration như `files.upload` sang external upload flow có thể thay đổi toàn bộ trạng thái upload, retry và đối soát. Sau cutover, theo dõi error code, warning, accepted rate, latency và duplicate; xóa method cũ khi đã xác nhận không còn caller. Quy trình này giúp tích hợp Slack Java/Spring theo kịp thay đổi nền tảng mà không làm gián đoạn notification production.
