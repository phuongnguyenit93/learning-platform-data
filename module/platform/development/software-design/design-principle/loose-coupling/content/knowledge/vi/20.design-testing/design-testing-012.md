# Đánh giá phạm vi kiểm thử cần chạy khi thay đổi một thành phần

Khi thay đổi một thành phần, câu hỏi quan trọng không chỉ là “test nào của thành phần này cần chạy?” mà còn là “những hành vi nào có thể bị ảnh hưởng qua các ranh giới cộng tác?”. Một sửa đổi nhỏ trong mapper có thể làm sai dữ liệu mà nhiều use case sử dụng. Một thay đổi ở interface có thể ảnh hưởng tới tất cả adapter và consumer. Một thay đổi trong cách tính tiền có thể lan tới hóa đơn, thanh toán, hoàn tiền và báo cáo dù các module đó không import trực tiếp class vừa sửa.

Chạy toàn bộ test sau mọi thay đổi có thể tốn thời gian và làm phản hồi chậm. Chỉ chạy unit test gần nhất lại có nguy cơ bỏ sót lỗi ở hợp đồng, tích hợp hoặc hành vi xuyên module. Cần chọn phạm vi kiểm thử dựa trên **đồ thị phụ thuộc, loại thay đổi, ranh giới bị ảnh hưởng và mức độ rủi ro**.

Mục tiêu là xây dựng một chiến lược kiểm thử theo tầng: luôn chạy các kiểm tra nhanh và trực tiếp liên quan; mở rộng tới consumer, adapter, contract và integration test khi thay đổi đi qua các ranh giới; chạy regression rộng hơn khi phạm vi hoặc rủi ro đủ lớn. Phạm vi này cần có thể giải thích và lặp lại, thay vì chọn test theo cảm tính.

## 1. Vì sao thay đổi một thành phần có thể ảnh hưởng nhiều nơi?

Trong hệ thống liên kết lỏng, một thành phần vẫn có thể có consumer. Loose coupling không có nghĩa là không có phụ thuộc; nó có nghĩa là phụ thuộc được đặt qua hợp đồng rõ và được giới hạn. Khi hợp đồng hoặc semantics thay đổi, consumer có thể bị ảnh hưởng dù không biết implementation nội bộ.

Ví dụ một hệ thống đơn hàng:

~~~text
OrderPricing
    |
    +--> CheckoutUseCase
    +--> InvoiceGenerator
    +--> RefundCalculator
    +--> OrderSummaryQuery
~~~

Nếu OrderPricing chỉ thay đổi thuật toán nội bộ nhưng giữ nguyên đầu vào, đầu ra và quy tắc làm tròn, phạm vi test có thể tập trung vào unit test của pricing và một số consumer quan trọng. Nếu thay đổi semantics của giá sau giảm giá, tất cả consumer dựa vào tổng tiền có thể cần được kiểm chứng.

Một thay đổi ở interface có thể lan theo chiều ngược lại:

~~~text
PaymentPort
    ^
    +-- HttpPaymentAdapter
    +-- SandboxPaymentAdapter
    +-- FakePaymentAdapter
    |
    +--> CheckoutUseCase
    +--> RefundUseCase
~~~

Thay đổi chữ ký PaymentPort có thể ảnh hưởng tới mọi implementation và mọi consumer. Test chỉ chạy CheckoutUseCase sẽ không chứng minh RefundUseCase hoặc adapter khác vẫn tuân thủ hợp đồng.

Do đó, phạm vi kiểm thử phải dựa trên quan hệ phụ thuộc thực tế và loại hợp đồng bị tác động, không chỉ dựa trên file được sửa.

## 2. Lập bản đồ phạm vi ảnh hưởng

Trước khi chọn test, xác định thành phần nào thay đổi và những thành phần nào có thể chịu ảnh hưởng. Bắt đầu từ dependency graph:

- **Dependency trực tiếp:** class hoặc module import, gọi, triển khai hoặc dùng kiểu của thành phần thay đổi.
- **Dependency bắc cầu:** thành phần phụ thuộc vào consumer trực tiếp hoặc nhận dữ liệu do thành phần đó tạo ra.
- **Runtime dependency:** quan hệ được tạo bởi cấu hình, dependency injection, reflection, event subscription hoặc plugin registration.
- **Data dependency:** quan hệ qua schema, DTO, event, database view hoặc định dạng file.
- **Operational dependency:** quan hệ về thứ tự deploy, migration, feature flag, timeout hoặc cấu hình.

~~~mermaid
flowchart TD
    C[Changed component]
    C --> D1[Direct consumer A]
    C --> D2[Direct consumer B]
    D1 --> T1[Downstream service X]
    D2 --> T2[Downstream service Y]
    C -. "Contract or schema" .-> K[Contract tests]
    D1 --> I1[Integration path A]
    D2 --> I2[Integration path B]
~~~

Đồ thị này chỉ là điểm khởi đầu. Một module có thể không import module khác nhưng vẫn trao đổi event qua broker. Một service có thể không dùng chung class nhưng vẫn phụ thuộc schema. Hãy kết hợp dependency analysis với danh sách consumer, contract registry, event subscriptions, cấu hình runtime và ownership của các module.

### Tạo danh sách affected components

Với mỗi thay đổi, ghi:

| Thành phần | Quan hệ với thành phần đổi | Rủi ro cần xem |
| --- | --- | --- |
| Consumer trực tiếp | Gọi API hoặc dùng kiểu | Chữ ký, semantics, lỗi |
| Adapter | Implement port hoặc chuyển đổi dữ liệu | Contract, mapping, protocol |
| Consumer bắc cầu | Dùng kết quả của consumer trực tiếp | Hành vi đầu cuối |
| Database/schema | Đọc hoặc ghi dữ liệu liên quan | Migration, constraint, compatibility |
| Event consumer | Nhận event do thành phần phát | Schema, ordering, duplicate handling |
| Runtime configuration | Tạo hoặc nối dependency | Wiring, scope, feature flag |

Đừng mặc định mọi consumer trong đồ thị đều cần chạy mọi test. Danh sách này cho biết nơi cần đánh giá; bước tiếp theo là phân loại thay đổi và chọn test có khả năng phát hiện lỗi tương ứng.

## 3. Phân loại thay đổi trước khi chọn test

Một quy trình chọn test tốt bắt đầu bằng việc hỏi thay đổi tác động tới điều gì.

| Loại thay đổi | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| Refactor nội bộ | Đổi private method, tách helper | Hành vi vô tình đổi |
| Thuật toán | Thay cách tính giá hoặc phân bổ | Kết quả biên, làm tròn, invariant |
| API/interface | Đổi method, kiểu tham số hoặc kết quả | Consumer và implementation không tương thích |
| Semantics | Giữ chữ ký nhưng đổi ý nghĩa | Consumer hiểu sai kết quả |
| Data/schema | Thêm field, đổi enum hoặc migration | Producer/consumer lệch phiên bản |
| Adapter/integration | Đổi HTTP client hoặc database adapter | Protocol, mapping, transaction |
| Dependency/configuration | Đổi bean wiring, scope, timeout | Runtime graph và lifecycle |
| Concurrency/time | Đổi lock, clock, scheduler hoặc retry | Race, timeout, thứ tự và tính lặp |
| Security | Đổi authorization hoặc dữ liệu nhạy cảm | Quyền truy cập và rò rỉ dữ liệu |

Một commit có thể chứa nhiều loại thay đổi. Khi đó, chọn phạm vi theo loại có rủi ro cao nhất và hợp nhất các affected components. Nếu không xác định được semantics của thay đổi, cần làm rõ hợp đồng trước khi rút gọn test.

## 4. Các tầng kiểm thử và câu hỏi chúng trả lời

Không phải mọi test đều có cùng mục đích. Chọn test theo tầng giúp bao phủ đúng rủi ro mà không chạy trùng lặp một cách thiếu chủ đích.

| Tầng kiểm thử | Phạm vi | Câu hỏi chính |
| --- | --- | --- |
| Static checks | Compile, type checks, lint, architecture rules | Cấu trúc và kiểu có hợp lệ không? |
| Unit test | Một class hoặc logic nhỏ | Quy tắc cục bộ có đúng không? |
| Component test | Một module với collaborator thay thế | Hợp đồng của module có đúng không? |
| Contract test | Consumer/provider hoặc port/adapter | Hai phía có hiểu cùng một hợp đồng không? |
| Integration test | Nhiều thành phần thật | Wiring, persistence, protocol và transaction có đúng không? |
| End-to-end test | Luồng người dùng xuyên hệ thống | Hành vi quan trọng có hoạt động từ đầu đến cuối không? |
| Regression suite | Tập test đã chọn theo rủi ro | Hành vi cũ có bị phá vỡ không? |

Static checks và compile thường là lớp phản hồi nhanh. Unit test xác minh logic chi tiết. Contract test hữu ích khi thay đổi API hoặc schema. Integration test cần thiết khi thay đổi chạm database, broker, framework hoặc adapter thật. End-to-end test nên tập trung vào một số luồng quan trọng vì thường chậm và khó chẩn đoán hơn.

## 5. Quy tắc cơ bản: chạy test gần thay đổi trước

Với mọi thay đổi, bắt đầu từ các kiểm tra trực tiếp:

1. Compile hoặc type check các module bị sửa.
2. Unit test của class và package bị ảnh hưởng.
3. Component test của module sở hữu thành phần.
4. Architecture test nếu thay đổi package, dependency direction hoặc module boundary.
5. Test của consumer trực tiếp nếu public API hoặc semantics có thể ảnh hưởng họ.

Đây là tập test nền tảng. Từ đó, mở rộng phạm vi theo rủi ro và quan hệ phụ thuộc. Không nên dừng ở test gần nhất khi thay đổi đã vượt qua ranh giới module.

Ví dụ, đổi private helper trong OrderFormatter mà không thay output contract có thể chỉ cần unit/component test của formatter và compile module. Đổi định dạng ngày được public API trả về cần test consumer, contract hoặc serialization test, vì caller có thể dựa vào định dạng cũ.

## 6. Chọn test theo loại thay đổi

### Refactor nội bộ không đổi hợp đồng

Ví dụ đổi cấu trúc class, tách method hoặc thay collection nội bộ.

Phạm vi hợp lý:

- Compile module bị sửa.
- Unit test của logic thay đổi.
- Component test bao phủ public behavior của module.
- Architecture test nếu cấu trúc package/dependency thay đổi.

Nếu output, side effect, lỗi và timing contract không đổi, không cần chạy mọi end-to-end test chỉ vì file nội bộ đã thay.

### Thay đổi thuật toán hoặc quy tắc nghiệp vụ

Ví dụ đổi cách tính phí, chọn discount hoặc xác định eligibility.

Phạm vi hợp lý:

- Unit test cho quy tắc và biên giá trị.
- Test bất biến của domain object.
- Component/application test cho use case sử dụng quy tắc.
- Consumer test của các luồng quan trọng dùng kết quả.
- Regression test cho các lỗi nghiệp vụ từng xảy ra.

Nếu semantics thay đổi, hãy xác định mọi consumer của kết quả, kể cả consumer bắc cầu như invoice, refund và reporting.

### Thay đổi public API hoặc interface

Ví dụ đổi method trong PaymentPort, thêm tham số bắt buộc hoặc đổi kiểu trả về.

Phạm vi hợp lý:

- Compile toàn bộ implementation và consumer trong phạm vi API.
- Unit/component test của từng consumer bị ảnh hưởng.
- Contract test của provider và consumer.
- Adapter integration test nếu implementation chuyển đổi sang protocol bên ngoài.
- Compatibility check nếu API được phát hành cho module hoặc service khác.

Đừng chỉ test một implementation. Một port có thể có nhiều adapter, fake và test implementation.

### Thay đổi semantics nhưng giữ chữ ký

Ví dụ method total() trước đây trả tổng chưa thuế, nay trả tổng đã gồm thuế.

Phạm vi hợp lý:

- Unit test cho semantics mới và trường hợp biên.
- Consumer test cho mọi nơi diễn giải kết quả.
- Contract test hoặc API documentation test nếu hợp đồng được chia sẻ.
- Integration/regression test cho luồng có tác động tài chính.

Đây là loại thay đổi dễ lọt qua compile và API compatibility checks. Chữ ký không đổi không có nghĩa hợp đồng không đổi.

### Thay đổi schema, event hoặc persistence

Ví dụ thêm field bắt buộc, đổi enum, đổi column type hoặc migration.

Phạm vi hợp lý:

- Schema validation và compatibility checks.
- Serialization/deserialization tests.
- Producer và consumer contract tests.
- Migration test trên database phù hợp.
- Integration test với phiên bản schema cũ/mới nếu cần rollout lệch phiên bản.
- Test xử lý unknown enum/field, nullability, duplicate và event replay khi liên quan.

### Thay đổi adapter hoặc dependency ngoài

Ví dụ thay SDK payment, JDBC driver, HTTP client hoặc broker adapter.

Phạm vi hợp lý:

- Unit test cho mapping và error translation.
- Contract test của port.
- Adapter integration test với mock server, test container hoặc sandbox.
- Test timeout, retry, authentication, serialization và cancellation nếu các hành vi đó thay đổi.
- Consumer component test để xác nhận application core vẫn hoạt động với port.

### Thay đổi wiring, scope hoặc cấu hình

Ví dụ đổi Spring bean, constructor binding, request scope hoặc transaction configuration.

Phạm vi hợp lý:

- Compile và architecture rules.
- Context/wiring test khởi động module liên quan.
- Integration test cho lifecycle, transaction và request scope.
- Test concurrency nếu state có thể được chia sẻ giữa request.
- Smoke test cho đường khởi tạo quan trọng.

### Thay đổi bảo mật hoặc quyền truy cập

Ví dụ đổi policy authorization, package visibility hoặc filter chain.

Phạm vi hợp lý:

- Unit test cho policy và decision matrix.
- Negative tests cho quyền bị từ chối.
- Integration test qua ranh giới HTTP/message thực tế.
- Regression test cho vai trò và resource nhạy cảm.
- Architecture test nếu thay đổi package/module exposure.

## 7. Chọn consumer cần kiểm thử

Không phải lúc nào cũng cần chạy toàn bộ test của mọi consumer. Hãy ưu tiên theo mức phụ thuộc:

1. **Consumer trực tiếp:** gọi API, implement interface hoặc dùng schema thay đổi.
2. **Consumer có semantics nhạy cảm:** diễn giải kết quả tài chính, quyền truy cập, trạng thái hoặc dữ liệu quan trọng.
3. **Consumer có tác động bên ngoài:** gửi tiền, phát event, gửi thông báo, thay đổi tồn kho.
4. **Consumer bắc cầu trên đường đi quan trọng:** kết quả của nó được dùng trong luồng đầu cuối có rủi ro cao.
5. **Consumer ít rủi ro hoặc không sử dụng phần thay đổi:** chỉ chạy khi dependency analysis cho thấy có khả năng ảnh hưởng.

Một cách phân loại đơn giản:

| Consumer | Quan hệ | Mức ưu tiên ban đầu |
| --- | --- | --- |
| Gọi method hoặc implement interface bị đổi | Trực tiếp | Cao |
| Đọc field/schema/event bị đổi | Trực tiếp qua dữ liệu | Cao |
| Dùng kết quả có semantics đổi | Trực tiếp hoặc bắc cầu | Cao |
| Chỉ dùng API khác, không dùng phần thay đổi | Không liên quan theo dependency hiện có | Thấp |
| Nằm trong luồng tiền, bảo mật hoặc dữ liệu quan trọng | Tác động rủi ro cao | Cao |

Nếu hệ thống không có dependency graph đầy đủ, hãy hỏi owner hoặc tra code search, build graph, API registry và event subscription. Không loại một consumer chỉ vì không thấy import trực tiếp.

## 8. Ví dụ: thay đổi PaymentPort

Giả sử PaymentPort được sử dụng bởi CheckoutUseCase và RefundUseCase, với hai adapter: HttpPaymentAdapter và SandboxPaymentAdapter.

Thay đổi: phương thức charge() bổ sung IdempotencyKey và trả PaymentOutcome thay vì boolean.

Đồ thị:

~~~mermaid
flowchart TB
    P[PaymentPort changed]
    P --> H[HttpPaymentAdapter]
    P --> S[SandboxPaymentAdapter]
    P --> C[CheckoutUseCase]
    P --> R[RefundUseCase]
    H --> I[Payment provider integration]
    C --> E[Checkout flow]
    R --> F[Refund flow]
~~~

Phạm vi test nên bao gồm:

| Thành phần | Kiểm tra |
| --- | --- |
| PaymentPort | Hợp đồng, semantics của outcome và idempotency |
| HttpPaymentAdapter | Mapping request/response, error, timeout và key |
| SandboxPaymentAdapter | Cùng hành vi port trong môi trường sandbox |
| CheckoutUseCase | Approved, declined, unknown và retry/idempotency |
| RefundUseCase | Không nhầm kết quả charge với kết quả refund |
| Provider integration | Request thực tế và response mapping |
| Checkout/Refund E2E | Các luồng quan trọng nếu thay đổi có rủi ro cao |

Chỉ chạy CheckoutUseCase sẽ bỏ sót RefundUseCase và SandboxPaymentAdapter. Chỉ chạy unit test của port cũng không kiểm chứng adapter thực tế.

## 9. Phân biệt test bắt buộc, test có điều kiện và test rộng

Một test selection policy có thể chia thành ba nhóm:

**Bắt buộc (always run):**

- Compile/type check module bị sửa.
- Unit test trực tiếp liên quan.
- Architecture/static checks được áp dụng cho module.
- Test của public behavior thuộc thành phần thay đổi.

**Có điều kiện (impact-triggered):**

- Consumer test khi API/semantics/schema có thay đổi.
- Contract test khi provider/consumer contract bị ảnh hưởng.
- Adapter integration test khi protocol, mapping hoặc wiring thay đổi.
- Migration test khi schema/database thay đổi.
- Security tests khi quyền hoặc dữ liệu nhạy cảm bị ảnh hưởng.

**Regression rộng (risk-triggered):**

- End-to-end suite của luồng kinh doanh trọng yếu.
- Cross-service integration tests.
- Performance/load tests khi thay đổi concurrency, query hoặc throughput.
- Chaos/resilience tests khi thay đổi retry, timeout, circuit breaker hoặc failure handling.
- Full regression suite trước release lớn hoặc khi impact không thể xác định đáng tin cậy.

Phân loại này giúp tránh hai cực: luôn chạy mọi thứ dù không liên quan, hoặc chỉ chạy unit test nhanh dù hợp đồng đã thay đổi.

## 10. Sử dụng impact analysis để chọn test tự động

Có thể biểu diễn việc chọn test như một quy trình:

~~~mermaid
flowchart TD
    A[Change detected] --> B[Classify change type]
    B --> C[Find direct dependencies]
    C --> D[Expand to contracts and runtime/data consumers]
    D --> E[Assign risk]
    E --> F[Run always-required checks]
    F --> G{Boundary or contract affected?}
    G -->|Yes| H[Run consumer and contract tests]
    G -->|No| I[Keep focused component scope]
    H --> J{High impact or uncertain?}
    I --> J
    J -->|Yes| K[Run integration and regression suite]
    J -->|No| L[Review results and record scope]
    K --> L
~~~

Một pipeline có thể dùng path filters hoặc build graph để xác định module bị sửa, sau đó map module tới test task. Tuy nhiên, path-based selection một mình không đủ: thay đổi schema, annotation, generated API hoặc shared contract có thể ảnh hưởng consumer không nằm trong cùng thư mục.

Quy trình tự động cần kết hợp:

- Build dependency graph.
- Test ownership và tags.
- Contract registry hoặc schema references.
- Event producer/consumer mapping.
- Change classification từ diff hoặc metadata.
- Risk rules cho security, persistence, payment và concurrency.

Nếu công cụ không thể xác định impact, lựa chọn an toàn là mở rộng phạm vi tới module hoặc suite liên quan, không âm thầm bỏ qua.

## 11. Gắn test với module và hợp đồng

Để test selection hoạt động, test cần có metadata đủ để xác định chúng bảo vệ điều gì. Có thể dùng naming, package, JUnit tags hoặc build task:

~~~java
@Tag("checkout")
@Tag("contract")
class CheckoutPaymentContractTest {
    // Kiểm tra CheckoutUseCase tuân thủ PaymentPort contract.
}
~~~

Một số tag có thể gồm:

- module: orders, payments, shipping.
- layer: domain, application, adapter.
- type: unit, component, contract, integration, e2e.
- risk: security, money, persistence, concurrency.
- boundary: http, database, broker, filesystem.

Không nên tạo quá nhiều tag khiến test selection khó hiểu. Chỉ cần tag hỗ trợ chọn phạm vi, phân tích thời gian và ownership.

Trong Gradle, có thể tách test task hoặc source set theo nhóm, nhưng cần giữ cách chạy thống nhất trong CI và trên máy developer. Một tag không có pipeline sử dụng sẽ nhanh chóng lỗi thời.

## 12. Contract test giúp thu hẹp phạm vi mà vẫn bảo vệ consumer

Khi nhiều consumer phụ thuộc vào một port hoặc schema, contract test là cách kiểm tra các bên có cùng hiểu hợp đồng. Nếu contract không đổi, một refactor nội bộ có thể chỉ cần chạy test của provider và contract suite liên quan. Nếu contract đổi, chạy test của consumer bị ảnh hưởng.

Ví dụ một contract test cho repository:

~~~java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @Test
    void savedOrderCanBeRetrievedById() {
        OrderRepository repository = repository();
        Order order = anOrder();

        repository.save(order);

        assertEquals(
                order,
                repository.findById(order.id()).orElseThrow()
        );
    }
}
~~~

Các implementation như InMemoryOrderRepository và JpaOrderRepository có thể chạy cùng bộ contract test. Khi thay đổi port, test này chạy trên tất cả implementation được hỗ trợ.

Với API giữa service, consumer-driven contract hoặc schema compatibility test giúp xác định consumer nào bị ảnh hưởng. Tuy nhiên, contract test không thay thế end-to-end test cho luồng kinh doanh có nhiều ranh giới.

## 13. Kiểm thử schema và tương thích trong giai đoạn rollout

Thay đổi schema thường yêu cầu nhiều phiên bản producer và consumer cùng tồn tại. Phạm vi test cần kiểm tra các tổ hợp tương thích quan trọng:

| Producer | Consumer | Kỳ vọng |
| --- | --- | --- |
| Payload cũ | Consumer cũ | Tiếp tục hoạt động |
| Payload mới có field optional | Consumer cũ | Bỏ qua field chưa biết nếu định dạng hỗ trợ |
| Payload mới | Consumer mới | Đọc đầy đủ dữ liệu |
| Payload cũ | Consumer mới | Có fallback/default hợp lệ nếu cam kết hỗ trợ |

Với database migration, test cần kiểm tra cả schema trước và sau migration, dữ liệu cũ, rollback strategy nếu có và khả năng chạy code cũ trong giai đoạn chuyển tiếp. Không chỉ chạy unit test cho migration helper.

Nếu hệ thống dùng event, cần kiểm tra unknown field/enum, duplicate delivery, ordering và replay khi những hành vi này thuộc hợp đồng.

## 14. Mức rủi ro ảnh hưởng đến phạm vi kiểm thử

Một thay đổi ở helper format log không cần cùng phạm vi với thay đổi trong authorization hoặc tính tiền. Có thể đánh giá rủi ro theo:

- **Impact:** số consumer và mức độ quan trọng của hành vi bị ảnh hưởng.
- **Likelihood:** khả năng thay đổi gây lỗi dựa trên độ phức tạp và lịch sử.
- **Detectability:** khả năng phát hiện lỗi bằng test nhanh hoặc quan sát production.
- **Reversibility:** khả năng rollback hoặc tắt tính năng an toàn.

Một ma trận đơn giản:

| Rủi ro | Ví dụ | Phạm vi khuyến nghị |
| --- | --- | --- |
| Thấp | Refactor private helper, output giữ nguyên | Unit + component test liên quan |
| Trung bình | Thay thuật toán hoặc mapping trong một module | Unit + consumer trực tiếp + integration liên quan |
| Cao | Đổi public contract, schema hoặc semantics tài chính | Contract + mọi consumer bị ảnh hưởng + integration + regression luồng trọng yếu |
| Rất cao | Authorization, migration dữ liệu lớn, payment hoặc concurrency | Bộ test rộng, security/resilience và kiểm thử rollout theo rủi ro |

Ma trận là hướng dẫn, không phải thay thế đánh giá kỹ thuật. Một thay đổi nhỏ trong code có thể có impact cao nếu nằm ở shared contract hoặc authentication boundary.

## 15. Khi nào nên chạy toàn bộ regression suite?

Full regression suite có chi phí cao nhưng vẫn cần trong một số trường hợp:

- Không thể xác định đầy đủ consumer hoặc dependency graph.
- Thay đổi cross-cutting như logging, serialization, security filter, transaction hoặc shared runtime.
- Nâng framework, JDK, ORM, messaging client hoặc thư viện lõi.
- Thay đổi semantics có ảnh hưởng tới nhiều bounded context.
- Thay đổi dữ liệu hoặc migration khó rollback.
- Phát hành lớn, trước mốc release hoặc sau một incident nghiêm trọng.
- Có lịch sử lỗi lan truyền ở khu vực code vừa thay.

Nếu suite quá lớn để chạy trên mọi commit, có thể chia thành fast checks, affected tests và scheduled full regression. Tuy nhiên, phải có cơ chế bảo đảm full suite chạy định kỳ và trước các mốc rủi ro cao.

## 16. Đừng chọn test chỉ dựa trên file diff

Một số thay đổi không thể được hiểu chỉ từ tên file:

- Sửa annotation có thể đổi Spring component scanning hoặc serialization.
- Sửa interface chung có thể ảnh hưởng nhiều module không cùng thư mục.
- Sửa schema migration có thể ảnh hưởng dữ liệu tồn tại lâu năm.
- Sửa config có thể thay timeout hoặc retry cho nhiều adapter.
- Sửa event name hoặc routing key có thể ảnh hưởng consumer đăng ký bằng cấu hình.
- Sửa shared library có thể ảnh hưởng binary consumer ở repository khác.

Do đó, path-based test selection cần được bổ sung bằng dependency graph, ownership, API/schema registry và quy tắc rủi ro. Khi không đủ thông tin, mở rộng phạm vi hoặc yêu cầu owner xác nhận impact.

## 17. Giảm phạm vi test bằng cách cải thiện kiến trúc

Nếu một thay đổi nhỏ luôn buộc chạy nhiều test cross-module vì các module phụ thuộc sâu vào nhau, vấn đề có thể nằm ở ranh giới thiết kế.

Một số cải tiến:

- Tạo port ổn định để consumer không phụ thuộc implementation.
- Dùng adapter để cô lập framework và provider.
- Tách domain model khỏi persistence/entity hoặc DTO bên ngoài.
- Dùng event contract tương thích ngược cho giao tiếp bất đồng bộ.
- Giảm package cycles và kiểm tra dependency direction.
- Tách module theo lý do thay đổi và ownership.
- Làm rõ error contract và semantics của API.
- Tạo contract test tái sử dụng cho nhiều adapter.

Không nên tối ưu kiến trúc chỉ để giảm số test chạy. Nếu một thay đổi thực sự ảnh hưởng nhiều hành vi, cần kiểm thử đủ rộng. Mục tiêu là làm phạm vi ảnh hưởng rõ và giảm phụ thuộc không cần thiết, để các test không liên quan có thể được loại ra một cách có căn cứ.

## 18. Theo dõi chất lượng của chiến lược test selection

Một chiến lược chọn test cũng cần được đánh giá. Nếu phạm vi quá hẹp, lỗi có thể lọt qua và xuất hiện ở production. Nếu quá rộng, feedback chậm và developer có thể bỏ qua kết quả.

Có thể theo dõi:

- Thời gian feedback của fast checks và affected tests.
- Tỷ lệ lỗi được phát hiện ở test đã chọn so với test chạy rộng hơn.
- Số lỗi lọt tới integration hoặc production do consumer bị bỏ sót.
- Tỷ lệ test selection phải mở rộng thủ công vì thiếu dependency metadata.
- Thời gian chẩn đoán khi test thất bại.
- Tỷ lệ flaky test trong các suite được chọn.

Nếu một lỗi chỉ được phát hiện bởi full regression, truy ngược xem dependency nào bị bỏ sót và cập nhật mapping. Nếu test được chọn thường xuyên thất bại do không liên quan, điều chỉnh rule hoặc tách suite. Không tối ưu chỉ theo tốc độ mà bỏ qua khả năng phát hiện lỗi.

## 19. Ví dụ ma trận test selection cho thay đổi phổ biến

| Thay đổi | Unit/component | Consumer tests | Contract/schema | Integration | E2E/regression |
| --- | --- | --- | --- | --- | --- |
| Private refactor, output giữ nguyên | Bắt buộc | Thường không | Không | Không | Không |
| Đổi thuật toán giá | Bắt buộc | Consumer tính tiền | Nếu API/schema đổi | Luồng invoice/payment liên quan | Luồng tài chính trọng yếu |
| Đổi interface port | Bắt buộc | Tất cả consumer trực tiếp | Port contract | Tất cả adapter | Luồng trọng yếu |
| Đổi event schema | Bắt buộc | Event consumers | Bắt buộc | Producer/consumer integration | Luồng event trọng yếu |
| Đổi JPA mapping | Bắt buộc | Use case dùng repository | Repository contract | Database integration + migration | Khi dữ liệu/luồng trọng yếu |
| Đổi Spring wiring/scope | Bắt buộc | Bean consumers liên quan | Không nhất thiết | Context/wiring test | Smoke test nếu ảnh hưởng startup |
| Đổi authorization | Bắt buộc | Use case được bảo vệ | API/security contract | HTTP/message security integration | Security regression |
| Nâng shared framework | Bắt buộc | Module sử dụng framework | Compatibility checks | Integration rộng | Full regression theo rủi ro |

Ma trận này là điểm khởi đầu. Mỗi codebase cần map test thực tế, consumer và công cụ build của mình. Không nên coi một ô “Không” là lệnh bỏ qua nếu dependency analysis phát hiện rủi ro đặc biệt.

## 20. Quy trình quyết định phạm vi kiểm thử cho một thay đổi

Khi review một pull request hoặc change item, thực hiện:

1. **Mô tả thay đổi.** Xác định component, API, semantics, data và runtime behavior nào thay đổi.
2. **Phân loại thay đổi.** Nội bộ, thuật toán, contract, schema, adapter, configuration, security hay concurrency.
3. **Lập impact graph.** Tìm consumer trực tiếp, bắc cầu, runtime, event và data dependency.
4. **Xác định hợp đồng bị tác động.** Chữ ký, semantics, lỗi, state, side effect, schema hoặc lifecycle.
5. **Đánh giá rủi ro.** Xem impact, likelihood, detectability và reversibility.
6. **Chọn test bắt buộc.** Compile, static checks, unit và component test gần thay đổi.
7. **Mở rộng theo ranh giới.** Consumer, contract, adapter, integration và migration test khi cần.
8. **Quyết định regression rộng.** Chạy full hoặc critical E2E khi impact cao hoặc chưa xác định chắc chắn.
9. **Ghi lại phạm vi.** Nêu test nào đã chạy, test nào không chạy và lý do.
10. **Cập nhật dependency/test mapping.** Nếu phát hiện consumer bị bỏ sót, bổ sung vào graph và pipeline.

Checklist review:

- Đã phân loại loại thay đổi chưa?
- Đã xác định consumer trực tiếp và bắc cầu chưa?
- Đã xét runtime, event, schema và configuration dependency chưa?
- Test unit/component trực tiếp đã chạy chưa?
- Public API hoặc semantics thay đổi có consumer/contract test tương ứng không?
- Adapter hoặc database thay đổi có integration test phù hợp không?
- Security, money, concurrency hoặc migration có cần phạm vi rộng hơn không?
- Có lý do rõ nếu không chạy một suite thường liên quan không?
- CI có thể tái tạo cùng phạm vi test không?
- Kết quả và giới hạn của test selection đã được ghi nhận chưa?

## 21. Kết luận

Phạm vi kiểm thử cần chạy khi thay đổi một thành phần được quyết định bởi loại thay đổi, đồ thị phụ thuộc, hợp đồng bị tác động và mức độ rủi ro. Bắt đầu với compile, static checks, unit và component test gần thay đổi; mở rộng tới consumer, contract, adapter và integration test khi thay đổi đi qua ranh giới; dùng end-to-end và full regression cho tác động rộng hoặc rủi ro cao.

Đừng chọn test chỉ dựa trên file diff và cũng đừng mặc định mọi thay đổi cần toàn bộ suite. Hãy lập impact graph, hiểu consumer trực tiếp và bắc cầu, phân biệt chữ ký với semantics, rồi ghi rõ lý do chọn hoặc bỏ từng tầng kiểm thử. Khi dependency và contract được thiết kế rõ, nhóm có thể chạy đúng test cần thiết, phát hiện lỗi lan truyền và vẫn giữ feedback nhanh cho các thay đổi độc lập.
