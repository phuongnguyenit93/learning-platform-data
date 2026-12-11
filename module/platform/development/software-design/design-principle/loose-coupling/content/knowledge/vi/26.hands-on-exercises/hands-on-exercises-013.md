# Ghi lại quyết định thiết kế và phần liên kết vẫn cần giữ

**Chương:** Bài thực hành  
**Phạm vi:** SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING

Liên kết lỏng không có nghĩa là loại bỏ mọi dependency giữa các thành phần. Một hệ thống vẫn cần những mối liên hệ có chủ đích: Checkout phải biết kết quả giữ chỗ tồn kho trước khi xác nhận bước tiếp theo; một consumer phải hiểu semantics của event mà nó xử lý; các thành phần cùng thay đổi một quy tắc nghiệp vụ phải tuân theo cùng invariant. Mục tiêu thiết kế là giảm những phụ thuộc vô tình khiến thay đổi implementation lan rộng, đồng thời giữ các hợp đồng và quan hệ cần thiết để hệ thống hoạt động đúng.

Bài thực hành này yêu cầu bạn ghi lại một quyết định kiến trúc bằng **Architecture Decision Record (ADR)**. Bạn sẽ mô tả bối cảnh và rủi ro coupling, so sánh các phương án, quyết định dependency nào cần giảm hoặc chuyển qua boundary, chỉ rõ phần liên kết nào vẫn phải giữ, và giải thích vì sao. Sau đó, bạn xác định hệ quả, guardrails, test và tín hiệu khiến quyết định cần được xem xét lại.

Tình huống sử dụng là luồng xác nhận đơn hàng có các bước Inventory, Payment và Notification. Một số lời gọi trực tiếp đang khiến Checkout biết chi tiết provider và làm request bị ảnh hưởng bởi dịch vụ thông báo. Tuy nhiên, Inventory và Payment vẫn có những kết quả nghiệp vụ mà workflow cần biết để quyết định bước tiếp theo. Bạn cần đưa ra quyết định có căn cứ thay vì áp dụng một quy tắc chung như “mọi thứ phải qua interface” hoặc “mọi giao tiếp phải dùng event”.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn cần có khả năng:

1. Mô tả một vấn đề coupling bằng bằng chứng về thay đổi, consumer, runtime hoặc incident.
2. Phân biệt phụ thuộc vô tình cần giảm với liên kết nghiệp vụ cần giữ.
3. So sánh các phương án thiết kế và nêu rõ trade-off.
4. Viết ADR có context, decision, consequences, alternatives và trạng thái.
5. Ghi rõ phần coupling còn lại, owner và lý do chấp nhận.
6. Đặt guardrails và kiểm thử để chứng minh quyết định được thực hiện đúng.
7. Xác định tín hiệu hoặc điều kiện khiến ADR cần được xem xét lại.

## 2. Tình huống: luồng xác nhận đơn hàng

Ứng dụng bán hàng có một CheckoutService điều phối việc xác nhận đơn. Implementation hiện tại gọi trực tiếp các lớp và SDK cụ thể:

~~~java
public class CheckoutService {
    private final JpaInventoryService inventory;
    private final StripeClient stripe;
    private final JavaMailSender mailSender;
    private final OrderJpaRepository orders;

    public CheckoutService(
        JpaInventoryService inventory,
        StripeClient stripe,
        JavaMailSender mailSender,
        OrderJpaRepository orders
    ) {
        this.inventory = inventory;
        this.stripe = stripe;
        this.mailSender = mailSender;
        this.orders = orders;
    }

    public CheckoutResult confirm(CheckoutCommand command) {
        var entity = inventory.reserve(command.lines());
        var payment = stripe.paymentIntents().create(
            buildStripeRequest(command)
        );
        entity.setPaymentReference(payment.getId());
        entity.setStatus("CONFIRMED");
        orders.save(entity);
        mailSender.send(buildConfirmationEmail(entity));
        return CheckoutResult.confirmed(entity.getId());
    }
}
~~~

Đây là ví dụ rút gọn, không phải implementation production hoàn chỉnh. Nó cho thấy các loại phụ thuộc đang bị trộn:

- Checkout biết JpaInventoryService và entity persistence.
- Checkout biết StripeClient, request/response và cách gọi SDK thanh toán.
- Checkout biết JavaMailSender và cấu trúc email.
- Checkout biết OrderJpaRepository và cách lưu entity.
- Luồng xác nhận đơn bị chặn bởi việc gửi email, dù email có thể được xử lý sau.
- Không thể hiện rõ hành vi khi reservation thất bại, payment bị từ chối, timeout không rõ kết quả hoặc lưu đơn thất bại.

Không phải mọi quan hệ trong ví dụ đều cần loại bỏ. Workflow vẫn cần kết quả giữ chỗ và kết quả thanh toán để quyết định có xác nhận đơn hay không. Đơn hàng và payment có thể phải chia sẻ một số định danh hoặc trạng thái theo contract. Notification có thể xử lý độc lập sau khi đơn đã được xác nhận.

### 2.1. Bằng chứng giả định để phân tích

Giả sử nhóm đã thu thập các dữ kiện sau:

| Quan sát | Bằng chứng | Tác động |
|---|---|---|
| Nâng Stripe SDK làm Checkout phải sửa | Hai lần nâng cấp gần nhất sửa request/exception trong application package | Provider coupling lan vào use case |
| Đổi entity Inventory làm Checkout phải biên dịch lại và sửa mapping | Checkout đọc field của JPA entity | Persistence model bị lộ qua boundary |
| Email provider chậm làm request checkout tăng latency | Trace cho thấy email send nằm trên critical path | Availability coupling không cần thiết |
| Payment và Inventory cần kết quả trước khi xác nhận đơn | Business flow và quy tắc chống bán vượt | Có liên kết nghiệp vụ cần giữ |
| Notification chỉ cần biết đơn đã xác nhận | Consumer không trả kết quả quyết định checkout | Có thể xử lý bất đồng bộ |
| Đơn và event phải nhất quán | Incident trước đây cho thấy event bị mất sau database commit | Cần transactional outbox hoặc cơ chế tương đương |

Các dữ kiện này là giả định của bài tập. Trong dự án thật, bạn phải thay chúng bằng pull request, dependency graph, trace, incident hoặc xác nhận từ owner.

## 3. Phân biệt coupling cần giảm và coupling cần giữ

Trước khi chọn phương án, hãy phân loại từng mối liên hệ. Không nên đánh giá mọi dependency như nhau.

| Mối liên hệ | Phân loại ban đầu | Quyết định cần xem xét |
|---|---|---|
| Checkout → Stripe SDK types | Phụ thuộc implementation/provider | Giảm bằng payment port và adapter |
| Checkout → JPA Inventory entity | Phụ thuộc persistence model | Giảm bằng request/result contract |
| Checkout → JavaMailSender | Phụ thuộc transport/framework và availability không cần thiết | Đưa notification ra khỏi critical path |
| Checkout workflow → kết quả reservation | Liên kết nghiệp vụ | Giữ qua contract rõ ràng |
| Checkout workflow → kết quả payment | Liên kết nghiệp vụ | Giữ semantics authorized/declined/pending/unknown |
| Order ID → Payment reference | Liên kết dữ liệu cần thiết | Giữ định danh theo contract và ownership rõ |
| OrderConfirmed → Notification consumer | Event contract | Giữ fact nghiệp vụ, không gắn producer với implementation consumer |
| Order database commit → event publication | Nhất quán dữ liệu/event | Giữ quan hệ nguyên tử qua outbox |

### 3.1. Câu hỏi để nhận diện liên kết vô tình

- Consumer có biết class, entity, SDK type hoặc framework mà nó không cần không?
- Một thay đổi implementation có buộc consumer sửa dù nhu cầu nghiệp vụ không đổi không?
- Dependency có được tạo hoặc tìm thấy ẩn bên trong thay vì công khai qua constructor/contract không?
- Một tác vụ phụ có làm chậm hoặc làm hỏng kết quả cốt lõi không?
- Có nhiều consumer phụ thuộc vào schema nội bộ không có owner hoặc version policy không?

### 3.2. Câu hỏi để nhận diện liên kết cần giữ

- Caller có cần kết quả để quyết định bước tiếp theo không?
- Có invariant nghiệp vụ cần được bảo vệ qua một ranh giới không?
- Các thành phần có cần chia sẻ một định danh, version hoặc trạng thái theo contract không?
- Có yêu cầu ordering, consistency hoặc idempotency nào là một phần của semantics không?
- Nếu loại bỏ liên kết này, hệ thống sẽ mất khả năng xác định ai chịu trách nhiệm hoặc trạng thái nào là sự thật?

Một dependency có thể được giữ nhưng thay đổi hình thức. Ví dụ, Checkout vẫn cần biết kết quả payment, nhưng có thể phụ thuộc vào PaymentPort với PaymentOutcome thay vì StripeClient và PaymentIntent.

## 4. Phần A — Viết vấn đề và mục tiêu quyết định

Hãy viết một problem statement gồm ba phần:

1. **Hiện trạng:** thành phần nào phụ thuộc vào chi tiết nào?
2. **Tác động:** thay đổi hoặc lỗi đã gây ảnh hưởng gì?
3. **Mục tiêu:** khả năng thay đổi hoặc vận hành nào cần cải thiện?

Mẫu:

> Hiện tại ________ phụ thuộc trực tiếp vào ________. Khi ________ thay đổi, ________ cũng phải sửa/phát hành. Ngoài ra, ________ làm ________ bị ảnh hưởng. Chúng ta cần ________ trong khi vẫn giữ ________ vì ________.

Ví dụ tham khảo:

> Hiện tại Checkout phụ thuộc trực tiếp vào Stripe SDK, JPA Inventory entity và Spring Mail. Khi provider hoặc persistence model thay đổi, application layer phải sửa theo. Việc gửi email đồng bộ còn làm request xác nhận đơn phụ thuộc vào availability của mail provider. Chúng ta cần cô lập provider và persistence detail, đồng thời chuyển notification sang xử lý sau commit, trong khi vẫn giữ việc workflow nhận kết quả reservation và payment trước khi xác nhận đơn vì đó là điều kiện nghiệp vụ.

### 4.1. Viết mục tiêu có thể kiểm chứng

Tránh mục tiêu chỉ là “giảm coupling” hoặc “thêm interface”. Hãy mô tả kết quả:

- Stripe SDK types chỉ xuất hiện trong payment adapter.
- Checkout không import JPA entity hoặc Spring Data repository.
- Email provider không nằm trên critical path xác nhận đơn.
- Đơn chỉ chuyển sang CONFIRMED sau khi các điều kiện reservation/payment theo contract được đáp ứng.
- OrderConfirmed được publish nhất quán với database commit.
- Consumer có thể thay implementation adapter mà không sửa use case tests.

Chọn các mục tiêu thực sự liên quan tới vấn đề; không cần áp dụng tất cả cho mọi quyết định.

## 5. Phần B — So sánh các phương án

Với tình huống trên, hãy so sánh ít nhất ba phương án.

### Phương án 1: Giữ nguyên direct dependencies

Ưu điểm:

- Ít lớp và cấu hình hơn.
- Luồng gọi hiện tại dễ theo dõi ở một file.
- Không cần thêm contract mapping.

Nhược điểm:

- Application phụ thuộc SDK, ORM và Spring Mail.
- Thay provider có thể kéo theo sửa nhiều lớp.
- Email làm tăng availability/latency coupling.
- Khó test use case mà không kéo theo implementation/hạ tầng.

### Phương án 2: Tạo interface cho mọi dependency và giữ synchronous calls

Ưu điểm:

- Có thể inject fake hoặc implementation khác.
- Dependency trở nên tường minh.
- Có thể tách một số kiểu provider khỏi caller nếu contract được thiết kế đúng.

Nhược điểm:

- Nếu interface chỉ bọc nguyên xi SDK/ORM type, dependency leakage vẫn còn.
- Có thể tạo nhiều abstraction không có nhu cầu thay thế.
- Email vẫn nằm trên critical path nếu vẫn gọi đồng bộ.
- Chưa giải quyết nhất quán giữa database commit và event nếu có publish riêng.

### Phương án 3: Port/adapter cho provider, giữ workflow cốt lõi đồng bộ, event hóa notification

Ưu điểm:

- Checkout phụ thuộc vào contract do application sở hữu.
- SDK và persistence detail nằm trong adapter.
- Workflow vẫn nhận kết quả reservation/payment để quyết định trạng thái.
- Notification được xử lý độc lập sau khi đơn commit.
- Có thể kiểm thử use case và adapter ở ranh giới riêng.

Nhược điểm:

- Thêm request/result mapping và adapter tests.
- Cần quản lý event delivery, duplicate, retry và DLQ cho notification.
- Outbox cần được vận hành và dọn dẹp.
- Một số dependency nghiệp vụ vẫn còn vì chúng là điều kiện của workflow.

### Phương án 4: Chuyển toàn bộ workflow sang event choreography

Ưu điểm:

- Các service có thể xử lý độc lập và bất đồng bộ.
- Có thể giảm coupling thời gian chạy giữa các participant.
- Phù hợp nếu workflow dài và các bước có thể hoàn tất sau.

Nhược điểm:

- Luồng nghiệp vụ và trạng thái có thể bị phân tán.
- Cần correlation, state tracking, retry, idempotency, ordering và compensation.
- Khó trả kết quả xác nhận tức thời cho caller.
- Tăng chi phí vận hành và điều tra sự cố.

### 5.1. Bảng đánh giá phương án

Điền bảng sau theo bằng chứng của bạn:

| Tiêu chí | P1: Giữ nguyên | P2: Interface mọi nơi | P3: Port/adapter + event phụ | P4: Event choreography |
|---|---|---|---|---|
| Cô lập SDK/ORM | Thấp | Tùy chất lượng contract | Cao | Có thể cao |
| Luồng workflow rõ | Cao trong code hiện tại | Cao nếu vẫn sync | Cao ở phần cốt lõi | Có nguy cơ phân tán |
| Notification ảnh hưởng request | Có | Có nếu vẫn sync | Thấp hơn | Thấp hơn nhưng async toàn luồng |
| Eventual consistency | Ít ở luồng hiện tại | Ít | Chỉ ở consumer phụ | Cao hơn |
| Chi phí triển khai/vận hành | Thấp ban đầu | Trung bình | Trung bình | Cao |
| Khả năng thay provider | Thấp | Tùy contract | Cao hơn | Phụ thuộc contract và workflow |
| Khả năng điều tra workflow | Theo call stack | Theo call stack | Call stack + event trace | Cần workflow observability tốt |

Không điền điểm chỉ để chứng minh phương án đã chọn. Ghi lý do cho từng đánh giá, và thừa nhận nơi phương án được chọn có chi phí hoặc rủi ro cao hơn.

## 6. Phần C — Xác định quyết định và phần coupling còn giữ

Giả sử nhóm chọn phương án 3. Một kiến trúc sau thay đổi có thể là:

~~~mermaid
flowchart TD
    CLIENT["Client"] --> API["Checkout API"]
    API --> WF["Checkout workflow"]
    WF --> INVPORT["InventoryReservationPort"]
    INVPORT --> INVADAPTER["Inventory adapter"]
    INVADAPTER --> INV["Inventory implementation"]
    WF --> PAYPORT["PaymentPort"]
    PAYPORT --> PAYADAPTER["Payment adapter"]
    PAYADAPTER --> PROVIDER["Payment provider SDK/API"]
    WF --> TX["Order transaction"]
    TX --> DB["Order database"]
    TX --> OUTBOX["Outbox record"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Event broker"]
    BROKER --> NOTIFY["Notification consumer"]
~~~

### 6.1. Coupling được giảm

- Checkout không phụ thuộc vào Stripe request/response/exception.
- Checkout không phụ thuộc vào JPA entity và repository của Inventory.
- Notification provider không còn được gọi trong luồng đồng bộ xác nhận đơn.
- Producer không cần biết implementation hoặc số lượng notification consumer.

### 6.2. Coupling vẫn được giữ có chủ đích

- Checkout workflow vẫn cần kết quả reservation để quyết định có thể tiếp tục không.
- Checkout workflow vẫn cần semantics payment outcome để phân biệt authorized, declined, pending và unknown.
- Payment adapter vẫn phụ thuộc vào SDK/provider vì nó là nơi tích hợp provider.
- Inventory adapter vẫn phụ thuộc vào API hoặc implementation Inventory để thực hiện reservation.
- Order và event chia sẻ định danh cùng semantics OrderConfirmed.
- Outbox publisher phụ thuộc vào schema outbox và broker contract.
- Notification consumer phụ thuộc vào event schema và semantics của OrderConfirmed.

Các dependency còn lại không nhất thiết là lỗi. Chúng thể hiện những hợp đồng hoặc trách nhiệm cần thiết. Cần quản lý chúng bằng ownership, versioning, tests và observability.

### 6.3. Ghi lý do giữ từng liên kết

| Liên kết còn lại | Vì sao cần giữ? | Rủi ro còn lại | Cách kiểm soát |
|---|---|---|---|
| Workflow → Inventory result | Cần biết reservation đã được xác nhận trước khi tiếp tục | Timeout có thể làm outcome chưa rõ | Idempotency, query status, error contract |
| Workflow → Payment result | Cần quyết định trạng thái đơn theo kết quả thanh toán | Provider có trạng thái pending/unknown | Payment port, mapping và reconciliation |
| Adapter → Provider SDK | Adapter phải giao tiếp với provider hiện tại | SDK có thể đổi hoặc lỗi | Pin version, adapter tests, upgrade plan |
| Producer/consumer → event schema | Hai bên cần hiểu cùng fact nghiệp vụ | Schema/semantics có thể tiến hóa | Event owner, compatibility tests, version policy |
| Order DB → Outbox | Cần publish event nhất quán với commit | Publisher có thể gửi trùng | Transactional outbox và idempotent consumer |

## 7. Phần D — Viết Architecture Decision Record

ADR là bản ghi ngắn gọn về một quyết định kiến trúc quan trọng. Nó không phải tài liệu mô tả mọi chi tiết implementation. Một ADR tốt giúp người đọc sau này hiểu bối cảnh, phương án đã cân nhắc, quyết định được chọn, trade-off và điều kiện cần xem xét lại.

Một ADR thường có các phần:

1. **Title/ID:** định danh quyết định.
2. **Status:** proposed, accepted, superseded hoặc rejected.
3. **Date/Owners:** thời điểm và người/nhóm chịu trách nhiệm.
4. **Context:** vấn đề, constraints và bằng chứng.
5. **Decision drivers:** tiêu chí quan trọng để lựa chọn.
6. **Options considered:** phương án và lý do chấp nhận/từ chối.
7. **Decision:** phương án được chọn, phạm vi và cách áp dụng.
8. **Consequences:** lợi ích, chi phí, rủi ro và vận hành.
9. **Intentional remaining coupling:** dependency vẫn cần giữ, owner và lý do.
10. **Guardrails/Verification:** tests, metrics và điều kiện thành công.
11. **Revisit triggers:** tín hiệu khiến nhóm xem xét lại quyết định.
12. **Related decisions:** ADR hoặc contract liên quan.

### 7.1. Mẫu ADR để điền

~~~markdown
# ADR-0XX: [Tên quyết định]

- Status: Proposed / Accepted / Superseded / Rejected
- Date: YYYY-MM-DD
- Owners: [Team/role]

## Context
[Hiện trạng, bằng chứng, constraints, consumer và tác động.]

## Decision drivers
- [Tiêu chí 1]
- [Tiêu chí 2]

## Options considered
### Option A: [Tên]
- Benefits:
- Costs/risks:
- Reason accepted/rejected:

### Option B: [Tên]
- Benefits:
- Costs/risks:
- Reason accepted/rejected:

## Decision
[Chọn gì, áp dụng ở đâu, ai sở hữu contract và implementation.]

## Coupling to reduce
- [Dependency]
- [Tác động cần giảm]

## Intentional coupling to retain
- [Dependency/contract]
- [Vì sao cần giữ]
- [Owner]
- [Risk control]

## Consequences
### Positive
- ...
### Negative / trade-offs
- ...
### Operational consequences
- ...

## Guardrails and verification
- [Architecture/contract/integration tests]
- [Runtime metrics]
- [Compatibility/rollback]

## Revisit triggers
- [Sự kiện hoặc ngưỡng cần xem xét lại]
~~~

## 8. ADR mẫu đã điền

Ví dụ sau minh họa mức độ chi tiết phù hợp. Trong dự án thực tế, hãy thay owner, ngày, bằng chứng và tên contract bằng thông tin đã xác nhận.

~~~markdown
# ADR-014: Cô lập provider trong checkout và xử lý notification sau commit

- Status: Accepted
- Date: 2026-12-11
- Owners: Checkout team, Payment integration owner

## Context
Checkout currently imports Stripe SDK types, Inventory JPA entities,
Spring Data repositories and Spring Mail. Provider upgrades have caused
changes in application code. Email latency is also part of the synchronous
checkout path. The workflow must still know whether inventory is reserved
and payment is authorized before confirming an order.

## Decision drivers
- Keep order/payment state transitions correct and explicit.
- Limit provider and persistence changes to adapters.
- Remove non-critical notification delivery from the checkout request.
- Preserve traceability and recoverability when publishing events.

## Options considered
### Keep current direct dependencies
- Benefits: smallest immediate change.
- Costs: provider and persistence details remain in application code;
  email availability affects checkout.
- Reason: rejected because the observed change and runtime risks remain.

### Add interfaces around every dependency
- Benefits: dependencies become injectable.
- Costs: contracts may still expose SDK/entity types; email remains
  synchronous unless its workflow changes.
- Reason: rejected as a blanket rule; use abstractions only at boundaries.

### Ports/adapters for Inventory and Payment; async Notification
- Benefits: application-owned contracts; provider mapping is isolated;
  notification no longer blocks order confirmation.
- Costs: adapters, mapping, outbox, retry and event monitoring are required.
- Reason: accepted because it addresses the observed risks while keeping
  required workflow decisions explicit.

### Convert the entire workflow to event choreography
- Benefits: participants can process independently.
- Costs: workflow state, compensation and eventual consistency become
  distributed; caller cannot receive immediate final status.
- Reason: rejected for the current workflow requirements.

## Decision
Checkout will depend on InventoryReservationPort and PaymentPort, with
application-owned request/result/error types. Provider SDK and persistence
types remain inside adapters. The checkout workflow remains responsible for
the required reservation/payment decisions. After order confirmation is
committed, an OrderConfirmed event is written to the transactional outbox.
Notification consumers process that event asynchronously.

## Coupling to reduce
- Checkout to Stripe SDK request/response/exception types.
- Checkout to Inventory JPA entity and Spring Data repository.
- Checkout request to the availability and latency of the email provider.

## Intentional coupling to retain
- Workflow to reservation outcome: required before payment/confirmation.
- Workflow to payment outcome: required to choose the correct order state.
- Payment adapter to the selected provider SDK: necessary integration;
  isolated behind PaymentPort.
- Event consumers to OrderConfirmed schema and semantics: required contract;
  governed by the event owner and compatibility policy.
- Order commit to outbox record: required consistency boundary.

## Consequences
### Positive
- Provider and persistence implementation changes are localized.
- Email delivery failures do not reverse a confirmed order.
- The core workflow remains visible and testable.

### Negative / trade-offs
- Mapping and adapter tests must be maintained.
- Notification is eventually consistent and may be delayed.
- Outbox publisher and consumer retry/DLQ need operational ownership.

## Guardrails and verification
- Architecture tests forbid Stripe SDK and JPA entity dependencies in
  Checkout application/domain packages.
- Contract tests cover reservation and payment outcomes.
- Integration tests verify outbox persistence and duplicate-safe consumer.
- Checkout does not report CONFIRMED before required outcomes are known.
- Dashboards track outbox age, consumer lag and notification failures.

## Revisit triggers
- Inventory or Payment becomes a long-running workflow that cannot fit
  the current synchronous deadline.
- Provider changes repeatedly force changes outside the adapter.
- Event consumers need a new compatibility/version strategy.
- Notification becomes a prerequisite for a legally required workflow.
~~~

### 8.1. Vì sao ADR phải ghi cả phần liên kết còn lại?

Nếu ADR chỉ ghi “tách Payment qua interface và dùng event”, người đọc có thể hiểu nhầm rằng mọi dependency đã được loại bỏ. Trên thực tế, workflow vẫn phụ thuộc vào semantics của reservation và payment; adapter vẫn phụ thuộc provider; consumer vẫn phụ thuộc event schema. Việc ghi rõ các dependency này giúp nhóm:

- phân biệt quyết định có chủ đích với phần chưa được xử lý;
- xác định owner cho từng contract;
- biết test nào phải bảo vệ liên kết đó;
- tránh refactor tiếp theo làm mất invariant hoặc trạng thái cần thiết;
- đánh giá trade-off khi bối cảnh thay đổi.

## 9. Phần E — Xác định guardrails và bằng chứng hoàn tất

ADR cần nói rõ làm sao biết quyết định đã được triển khai đúng. Chọn guardrails phù hợp với coupling cần giảm và phần liên kết cần giữ.

### 9.1. Architecture tests

Ví dụ rule có thể ngăn provider type lan vào application layer:

~~~java
@AnalyzeClasses(packages = "com.example")
class CheckoutArchitectureTest {
    @ArchTest
    static final ArchRule checkout_application_does_not_depend_on_stripe =
        noClasses()
            .that().resideInAPackage("com.example.checkout.application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.stripe..");

    @ArchTest
    static final ArchRule checkout_does_not_depend_on_inventory_persistence =
        noClasses()
            .that().resideInAPackage("com.example.checkout..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.inventory.persistence..");
}
~~~

Đây là khung minh họa cho ArchUnit; cần điều chỉnh package và dependency theo dự án. Rule phải bảo vệ boundary đã quyết định, không nên cấm những dependency hợp lệ như UUID, Instant hoặc contract type được phép.

### 9.2. Contract tests

Kiểm thử PaymentPort với các kết quả mà workflow cần phân biệt:

- authorized;
- captured nếu contract có trạng thái này;
- declined;
- pending;
- outcome unknown;
- provider temporarily unavailable.

Kiểm thử InventoryReservationPort với reserved, rejected, timeout/unknown và idempotent retry. Nếu có nhiều adapter, chạy cùng contract suite trên từng implementation.

### 9.3. Integration tests

Kiểm thử transaction ghi order và outbox cùng nhau. Mô phỏng publisher restart hoặc broker tạm thời không sẵn sàng; xác nhận event cuối cùng được gửi và consumer xử lý duplicate an toàn. Kiểm tra notification failure không làm đổi trạng thái đơn đã xác nhận.

### 9.4. Runtime guardrails

Theo dõi:

- checkout latency và error rate;
- payment/inventory timeout và outcome unknown;
- outbox record age và số lần publish retry;
- consumer lag và DLQ volume;
- thời gian từ OrderConfirmed tới notification delivered;
- workflow ở trạng thái pending quá thời hạn.

Một quyết định kiến trúc không hoàn tất chỉ vì code compile hoặc CBO giảm. Nó cần chứng minh rủi ro mục tiêu đã giảm và phần liên kết giữ lại vẫn hoạt động đúng.

## 10. Phần F — Ghi nhận coupling còn lại theo owner và contract

Hoàn thành bảng sau cho kiến trúc bạn đề xuất:

| Dependency còn giữ | Lý do nghiệp vụ/kỹ thuật | Owner của contract | Test/bằng chứng | Rủi ro còn lại |
|---|---|---|---|---|
| Workflow → Inventory outcome | ________ | ________ | ________ | ________ |
| Workflow → Payment outcome | ________ | ________ | ________ | ________ |
| Adapter → Provider SDK | ________ | ________ | ________ | ________ |
| Producer/consumer → Event schema | ________ | ________ | ________ | ________ |
| Order transaction → Outbox | ________ | ________ | ________ | ________ |

Không ghi “không còn coupling” ở bất kỳ dòng nào nếu vẫn có contract, schema, protocol hoặc runtime dependency. Hãy mô tả chính xác điều gì được giữ và cách kiểm soát nó.

### 10.1. Xác định điều kiện để chấp nhận residual coupling

Một dependency còn lại có thể chấp nhận khi:

- có lý do rõ ràng gắn với nhu cầu hoặc invariant;
- contract có semantics và owner;
- caller chỉ phụ thuộc phần contract cần thiết;
- failure behavior được xác định;
- có test hoặc monitoring phù hợp;
- rủi ro và trade-off được ghi nhận;
- có điều kiện xem xét lại nếu bối cảnh thay đổi.

Nếu thiếu một trong các yếu tố này, ghi nó thành action item hoặc risk thay vì trình bày như quyết định đã được kiểm soát.

## 11. Phần G — Revisit trigger và trạng thái ADR

ADR không phải tài liệu bất biến. Một quyết định có thể phù hợp hôm nay nhưng không còn đúng khi lưu lượng, provider, yêu cầu nghiệp vụ hoặc tổ chức thay đổi.

### 11.1. Ví dụ revisit trigger

- Payment provider thay đổi contract đến mức adapter không còn đủ để cô lập semantics.
- Inventory xử lý reservation bất đồng bộ và không thể đáp ứng deadline hiện tại.
- Số consumer của OrderConfirmed tăng, cần schema versioning hoặc event ownership mới.
- Notification trở thành bước bắt buộc trước khi đơn được xem là hoàn tất theo yêu cầu mới.
- Outbox lag vượt SLO hoặc publisher cần mở rộng cách vận hành.
- Một dependency còn giữ gây incident lặp lại hoặc yêu cầu release đồng thời ngoài dự kiến.
- Contract test thất bại thường xuyên do semantics chưa được thống nhất.

### 11.2. Trạng thái ADR

| Status | Ý nghĩa |
|---|---|
| Proposed | Đang được thảo luận, chưa được chấp nhận |
| Accepted | Đã được owner có thẩm quyền chấp nhận |
| Rejected | Đã xem xét nhưng không chọn |
| Superseded | Được thay thế bởi một ADR mới |

Không sửa ADR cũ để xóa lịch sử quyết định. Khi quyết định thay đổi đáng kể, tạo ADR mới và liên kết tới ADR trước. Có thể bổ sung implementation notes hoặc status transition theo quy ước của dự án.

## 12. Bài tập tự thực hiện

Hãy chọn một hệ thống hoặc module mà bạn biết, hoặc dùng tình huống Checkout–Inventory–Payment–Notification ở trên.

### Nhiệm vụ 1: Lập bản đồ dependency

Liệt kê ít nhất sáu dependency. Với mỗi dependency, ghi:

- consumer và provider;
- kiểu liên kết: compile-time, runtime, data/schema, semantic, temporal hoặc availability;
- owner của contract/implementation;
- thay đổi gần đây hoặc rủi ro đã quan sát;
- tác động nếu dependency thay đổi hoặc lỗi.

### Nhiệm vụ 2: Phân loại

Chọn ít nhất hai dependency cần giảm và hai dependency cần giữ. Với mỗi lựa chọn, viết một lý do dựa trên consumer need, invariant, change history hoặc runtime evidence.

### Nhiệm vụ 3: So sánh phương án

Đề xuất ít nhất ba phương án, bao gồm phương án giữ nguyên hiện trạng. So sánh lợi ích, chi phí, failure mode, operational burden và mức thay đổi consumer.

### Nhiệm vụ 4: Viết ADR

Dùng mẫu ở mục 7.1. ADR phải có:

- context và evidence;
- decision drivers;
- alternatives considered;
- decision và phạm vi;
- coupling to reduce;
- intentional coupling to retain;
- consequences và trade-offs;
- guardrails/verification;
- revisit triggers.

### Nhiệm vụ 5: Vẽ sơ đồ trước và sau

Sơ đồ phải thể hiện:

- caller/use case;
- port hoặc contract;
- adapter/provider;
- event/message nếu có;
- data ownership hoặc outbox nếu có;
- các dependency còn lại mà workflow vẫn cần.

Không vẽ một sơ đồ chỉ có các interface mà bỏ mất quan hệ nghiệp vụ. Người đọc cần thấy cả boundary kỹ thuật và luồng quyết định.

### Nhiệm vụ 6: Đặt tiêu chí xác nhận

Chọn tối thiểu:

- hai architecture/contract tests;
- hai integration hoặc failure tests nếu có boundary I/O;
- hai runtime metrics hoặc operational signals;
- một kịch bản thay đổi provider để chứng minh phạm vi sửa đổi đã thu hẹp.

## 13. Đáp án tham khảo rút gọn

Một quyết định hợp lý cho tình huống mẫu có thể là:

**Giảm:**

- Checkout → Stripe SDK: chuyển qua PaymentPort và adapter.
- Checkout → Inventory JPA entity: chuyển sang request/result contract.
- Checkout → Spring Mail: loại khỏi critical path, phát OrderConfirmed sau commit.

**Giữ:**

- Workflow → reservation outcome: cần để quyết định có tiếp tục hay không.
- Workflow → payment outcome: cần để chọn trạng thái order chính xác.
- Adapter → provider SDK: cần cho tích hợp, nhưng chỉ nằm trong adapter.
- Producer/consumer → event schema: cần để hiểu fact OrderConfirmed.
- Database transaction → outbox record: cần để bảo đảm dữ liệu và event được ghi nhất quán.

**Trade-off được chấp nhận:**

- Notification eventual consistency; email có thể đến chậm.
- Outbox publisher và consumer cần retry, idempotency, DLQ và monitoring.
- Adapter thêm mapping code và contract tests.
- Payment/Inventory vẫn ảnh hưởng kết quả workflow; timeout cần semantics pending/unknown và reconciliation.

**Bằng chứng hoàn tất:**

- Architecture tests ngăn SDK/JPA type lọt vào Checkout application/domain.
- Contract tests bảo vệ payment và reservation outcomes.
- Integration tests xác minh outbox và duplicate-safe consumer.
- Trace cho thấy email không còn trên synchronous critical path.
- Một lần nâng SDK chỉ sửa payment adapter/configuration nếu contract không đổi.

Đây là một phương án có thể chấp nhận, không phải kiến trúc duy nhất. Nếu yêu cầu nghiệp vụ khác, quyết định có thể khác. Điều quan trọng là ADR phải nói rõ tại sao một dependency được giảm, tại sao dependency khác được giữ và ai chịu trách nhiệm cho các hợp đồng đó.

## 14. Thang tự đánh giá

| Mức | Mô tả |
|---|---|
| Chưa đạt | Chỉ liệt kê interface/event; không có evidence, alternatives hoặc dependency cần giữ |
| Đạt một phần | Có context và decision nhưng chưa nêu trade-off, owner hoặc cách kiểm chứng |
| Đạt | ADR có bối cảnh, phương án, quyết định, dependency giảm/giữ và test cơ bản |
| Tốt | Có evidence từ change/runtime, residual coupling có owner, guardrails và revisit triggers |
| Rất tốt | Quyết định cân bằng correctness, change impact và operational cost; có migration/rollback plan và outcome đo được |

## 15. Checklist review ADR

- [ ] Vấn đề coupling được mô tả bằng evidence cụ thể.
- [ ] Consumer và nhu cầu nghiệp vụ được xác định.
- [ ] Phân biệt dependency implementation với contract cần giữ.
- [ ] Có ít nhất một phương án giữ nguyên để so sánh.
- [ ] Các phương án được đánh giá cả lợi ích lẫn chi phí.
- [ ] Quyết định nêu phạm vi và owner.
- [ ] Phần coupling cần giảm được mô tả rõ.
- [ ] Phần coupling còn giữ có lý do, owner và cách kiểm soát.
- [ ] Failure behavior, consistency và ordering được xem xét khi có liên quan.
- [ ] Có architecture/contract/integration tests phù hợp.
- [ ] Có runtime/operational signals để kiểm chứng.
- [ ] Có revisit triggers và trạng thái ADR.
- [ ] Không tuyên bố “zero coupling” hoặc dùng metric làm tiêu chí thành công duy nhất.

## 16. Kết luận

Một quyết định thiết kế tốt cần ghi lại cả dependency được giảm lẫn phần liên kết vẫn phải giữ. Port, adapter, event và module boundary giúp cô lập implementation, nhưng workflow vẫn cần các contract về kết quả, trạng thái, định danh, consistency và ownership. Những dependency còn lại cần được xem là quyết định có chủ đích với semantics, owner, test và failure handling rõ ràng.

ADR giúp nhóm giải thích vì sao chọn một phương án, trade-off nào được chấp nhận, bằng chứng nào chứng minh kết quả và điều kiện nào khiến quyết định cần xem xét lại. Mục tiêu của liên kết lỏng là kiểm soát phạm vi thay đổi và tác động dây chuyền, không phải loại bỏ mọi quan hệ giữa các thành phần.
