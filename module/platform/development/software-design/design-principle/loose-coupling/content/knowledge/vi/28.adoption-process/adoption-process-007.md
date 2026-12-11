# Thử kịch bản thay đổi và quan sát phạm vi ảnh hưởng

## Mục tiêu bài học

Một thiết kế có vẻ liên kết lỏng khi nhìn vào sơ đồ class hoặc package chưa chắc đã dễ thay đổi trong thực tế. Một interface có thể che giấu dependency trực tiếp nhưng thay đổi contract vẫn làm hàng loạt consumer phải sửa. Một module có thể không import module khác nhưng cùng phụ thuộc schema, shared state hoặc thứ tự xử lý. Muốn đánh giá boundary có thực sự bảo vệ được hệ thống, hãy thử đặt ra các thay đổi có khả năng xảy ra và quan sát phạm vi ảnh hưởng.

Kịch bản thay đổi biến một nhận định như “module này độc lập” thành một giả thuyết có thể kiểm chứng: nếu thay adapter database, những phần nào cần thay đổi? Nếu thay quy tắc tính giá, những consumer nào phải cập nhật? Nếu thay schema event, producer và consumer nào bị ảnh hưởng? Kết quả cho biết dependency nào là chủ đích, dependency nào đang lan rộng ngoài dự kiến.

Trong thiết kế liên kết lỏng (Loose Coupling), mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai nhưng vẫn giữ hợp đồng cộng tác rõ ràng. Sau bài học, bạn có thể:

- Xây dựng kịch bản thay đổi dựa trên rủi ro và thay đổi nghiệp vụ/triển khai thường gặp.
- Dự đoán phạm vi ảnh hưởng trước khi sửa code.
- Theo dõi dependency trực tiếp, gián tiếp, dữ liệu, trạng thái, thời gian và runtime.
- Thực hiện thay đổi có kiểm soát trên branch hoặc test fixture.
- Quan sát file/class/module, test, API, event, dữ liệu và vận hành bị ảnh hưởng.
- Phân biệt tác động cần thiết với tác động bất ngờ.
- Đánh giá lại boundary và chọn cải tiến dựa trên bằng chứng.

## 1. Vì sao cần thử kịch bản thay đổi?

Code review thường đánh giá một diff cụ thể. Nhưng chất lượng boundary thể hiện rõ hơn khi ta hỏi hệ thống phản ứng thế nào trước một loại thay đổi khác nhau. Một thay đổi nhỏ ở implementation có thể tạo ra diff rất rộng nếu nhiều thành phần biết chi tiết nội bộ. Ngược lại, một thay đổi nghiệp vụ có thể hợp lý khi ảnh hưởng nhiều module vì chúng cùng thực thi một invariant.

Kịch bản thay đổi giúp trả lời:

- Một thay đổi ở một thành phần có buộc consumer không liên quan phải sửa không?
- Hợp đồng công khai có đủ ổn định để thay implementation không?
- Các phụ thuộc ẩn qua dữ liệu, event, shared state hoặc cấu hình có xuất hiện không?
- Test nào phát hiện tác động và test nào đang phụ thuộc quá sâu vào chi tiết nội bộ?
- Có thể triển khai thay đổi từng bước mà vẫn giữ hệ thống hoạt động không?

### 1.1. Phân biệt dự đoán và quan sát

Trước khi thực hiện thay đổi, hãy ghi rõ phạm vi dự kiến. Sau đó mới quan sát diff, test failure và runtime behavior. Nếu chỉ xem kết quả sau khi sửa, nhóm dễ hợp lý hóa mọi tác động đã xảy ra.

Ví dụ:

> Giả thuyết: thay JDBC adapter bằng JPA adapter chỉ ảnh hưởng module infrastructure và composition root. Application use case, domain model và API không cần sửa vì `OrderStore` giữ nguyên semantics.

Sau khi thay đổi, nếu controller, domain entity hoặc nhiều test nghiệp vụ phải sửa, đó là bằng chứng boundary chưa che giấu hết chi tiết persistence hoặc test đang phụ thuộc implementation.

### 1.2. Phạm vi ảnh hưởng không chỉ là số file thay đổi

Một thay đổi có thể sửa ít file nhưng gây tác động lớn, ví dụ đổi ý nghĩa một field event khiến nhiều consumer diễn giải sai mà vẫn compile. Ngược lại, một refactor có thể đổi nhiều file nhưng giữ contract và behavior không đổi.

Hãy quan sát nhiều lớp:

- source files, classes, packages và modules;
- public APIs, method signatures và dependency graph;
- database schema, DTO, event schema và message metadata;
- unit, contract, architecture, integration và end-to-end tests;
- runtime latency, error rate, queue lag và trạng thái nghiệp vụ;
- deployment, configuration, ownership và quy trình vận hành.

## 2. Xây dựng một change scenario có thể kiểm chứng

Một kịch bản tốt mô tả một thay đổi cụ thể, có lý do và có tiêu chí đánh giá. Tránh kịch bản mơ hồ như “nếu hệ thống thay đổi thì sao?”.

### 2.1. Mẫu mô tả kịch bản

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Trigger | Điều gì thay đổi? Ví dụ thay database, provider, policy hoặc schema |
| Origin | Thay đổi bắt đầu ở module, contract hay hệ thống bên ngoài nào? |
| Expected impact | Thành phần nào được dự đoán phải thay đổi? |
| Protected boundary | Thành phần nào nên giữ nguyên? |
| Observable evidence | Diff, test, trace, metric hoặc trạng thái nào chứng minh tác động? |
| Acceptance criteria | Điều kiện nào cho thấy boundary hoạt động đúng? |
| Risk | Nếu dự đoán sai, hậu quả có thể là gì? |

### 2.2. Ví dụ kịch bản hoàn chỉnh

```text
Scenario: Thay payment provider
Trigger: Chuyển từ Provider A sang Provider B
Origin: Payment infrastructure adapter
Expected impact: Adapter, configuration và contract tests của adapter
Protected boundary: Checkout use case, Order domain, public API
Evidence: Git diff, architecture test, unit test, provider contract test
Acceptance: CheckoutService không import SDK và không đổi khi thay provider
Risk: Khác semantics lỗi/timeout hoặc trạng thái giao dịch chưa đối soát
```

Kịch bản này không giả định provider mới có behavior giống hệt provider cũ. Nó yêu cầu adapter ánh xạ semantics của provider mới vào contract application đã thống nhất, đồng thời kiểm tra các khác biệt có ý nghĩa.

### 2.3. Chọn kịch bản từ rủi ro thật

Ưu tiên những thay đổi từng gây nhiều effort hoặc có khả năng xảy ra:

- thay database, ORM, filesystem hoặc external SDK;
- thay policy thuế, giá, phí, hạn sử dụng hoặc quyền truy cập;
- thêm consumer mới cho event;
- thay field hoặc version của DTO/API/event;
- tách hoặc gộp module;
- đổi thứ tự xử lý hoặc chuyển synchronous call sang asynchronous;
- thay clock, timezone, business calendar hoặc scheduler;
- thay configuration, authentication hoặc resource lifecycle.

Không cần thử mọi kịch bản. Chọn một tập nhỏ bao phủ các boundary quan trọng và rủi ro cao.

## 3. Dự đoán phạm vi ảnh hưởng trước khi sửa

Trước khi tạo diff, vẽ đường đi từ nơi thay đổi đến các consumer. Phân biệt dependency trực tiếp với dependency gián tiếp và dependency chỉ xuất hiện ở runtime.

### 3.1. Dependency trực tiếp

Đây là quan hệ nhìn thấy trong source hoặc build graph:

- import hoặc reference type;
- field, constructor parameter, method argument hoặc return type;
- method call, inheritance hoặc annotation;
- module dependency trong Maven/Gradle;
- package được export hoặc mở qua module system.

Các quan hệ này giúp dự đoán compile impact. Tuy nhiên, chúng không bao phủ hết cấu hình runtime, reflection, message subscription hoặc schema contract.

### 3.2. Dependency gián tiếp

Một module có thể không import module khác nhưng vẫn bị ảnh hưởng qua:

- shared DTO hoặc database table;
- event/message schema;
- common configuration key;
- shared mutable state hoặc cache;
- quy tắc thứ tự xử lý;
- side effect bên ngoài;
- dữ liệu được tạo bởi một phiên bản producer khác.

Hãy vẽ cả quan hệ cấu trúc lẫn quan hệ cộng tác. Một dependency graph chỉ dựa trên import có thể bỏ sót những liên hệ này.

### 3.3. Phân tầng impact radius

| Tầng ảnh hưởng | Phạm vi | Ví dụ |
|---|---|---|
| Local | Một method/class | Thay thuật toán private không đổi contract |
| Module | Nhiều class trong cùng module | Đổi implementation repository nội bộ |
| Contract | Consumer của API/port/event | Đổi chữ ký `PaymentPort` |
| Data | Producer, consumer và dữ liệu lưu trữ | Đổi semantics cột `expires_at` |
| Runtime | Các process/hệ thống tích hợp | Thay timeout hoặc retry policy |
| Operational | Deployment, alert, runbook, ownership | Tách worker thành service riêng |

Impact radius không phải lúc nào cũng tăng tuyến tính theo số module. Một thay đổi contract có thể tác động ít module nhưng có rủi ro lớn nếu module đó xử lý giao dịch quan trọng.

## 4. Phân biệt thay đổi implementation và thay đổi contract

Đây là một trong những kịch bản có giá trị nhất để đánh giá loose coupling.

### 4.1. Thay implementation, giữ contract

Giả sử application phụ thuộc vào port:

```java
public interface OrderStore {
    void save(Order order);
    Optional<Order> find(OrderId id);
}
```

Có thể thay `JdbcOrderStore` bằng `JpaOrderStore` nếu cả hai giữ semantics:

- lưu đúng trạng thái đơn hàng;
- transaction boundary phù hợp;
- lỗi được ánh xạ nhất quán;
- dữ liệu đọc lại tương đương theo contract;
- concurrency và consistency không bị thay đổi ngoài ý muốn.

Nếu chỉ thay tên class mà transaction hoặc error semantics thay đổi, contract chưa thực sự được giữ.

### 4.2. Thay contract

Nếu cần đổi `save(Order)` thành `save(Order, SaveOptions)`, đây là thay đổi contract. Consumer có thể cần cập nhật. Điều quan trọng là xác định đúng consumer, versioning và compatibility strategy, không kỳ vọng mọi consumer đều đứng yên.

### 4.3. Bảng dự đoán

| Kịch bản | Phần dự kiến thay đổi | Phần nên giữ nguyên |
|---|---|---|
| JDBC → JPA, port không đổi | Adapter, config, adapter tests | Use case và domain |
| Thay SDK payment, port không đổi | Payment adapter và mapping | Checkout consumer |
| Thêm field tùy chọn vào response | Provider, schema/client mapping có liên quan | Consumer không dùng field |
| Đổi semantics của `expiresAt` | Contract, migration, consumer và tests liên quan | Thành phần không diễn giải hạn |
| Thay thuật toán private | Class sở hữu thuật toán và unit tests | Consumer của public contract |

## 5. Thực hiện thay đổi có kiểm soát

Kịch bản nên được thử trên branch hoặc môi trường an toàn, với baseline được ghi lại. Mục tiêu là quan sát tác động mà không làm mất khả năng so sánh.

### 5.1. Ghi baseline

Trước khi sửa, ghi nhận:

- commit hoặc branch nền;
- số module/file liên quan trực tiếp;
- test suite nào đang pass;
- public API/contract hiện tại;
- metric hoặc behavior cần giữ;
- cấu hình và version đang triển khai.

Baseline giúp phân biệt lỗi mới do thay đổi với lỗi đã tồn tại.

### 5.2. Tạo branch cho một scenario

Mỗi branch hoặc change set nên kiểm tra một giả thuyết chính. Nếu vừa thay database, đổi DTO, chuyển sang event và sửa policy cùng lúc, sẽ khó biết yếu tố nào tạo ra tác động lan truyền.

Có thể dùng branch thử nghiệm, feature branch hoặc test fixture cô lập. Không cần triển khai production để kiểm tra một dependency source nếu architecture test hoặc integration test đã đủ.

### 5.3. Thay đúng điểm xuất phát

Ví dụ khi thay payment provider, chỉ thay adapter/configuration trước. Giữ port và use case không đổi. Nếu phải sửa nhiều consumer, ghi lại từng lý do thay vì lập tức mở rộng contract.

### 5.4. Không cố ý phá dữ liệu production

Thử nghiệm schema, migration, timeout, retry hoặc provider failure trong test, staging hay sandbox được kiểm soát. Với production, dùng rollout an toàn và cơ chế quan sát phù hợp; không tạo lỗi chủ động nếu chưa có quy trình được phê duyệt.

## 6. Quan sát phạm vi ảnh hưởng ở source và dependency graph

Sau khi thực hiện thay đổi, so sánh diff thực tế với impact map đã dự đoán.

### 6.1. Xem diff theo file và module

```bash
git diff --stat BASE...HEAD
git diff --name-only BASE...HEAD
```

Hai lệnh giúp thấy số file và danh sách file thay đổi. Chúng không tự nói file nào thay đổi ngoài dự kiến; cần đối chiếu với scenario.

### 6.2. Kiểm tra dependency graph

Với Java, có thể dùng IDE dependency analysis, Maven/Gradle dependency report hoặc ArchUnit để xem quan hệ package/class. Với repository lớn, nhóm có thể tạo graph theo module và kiểm tra cycle.

Một architecture test minh họa:

```java
@ArchTest
static final ArchRule domainMustNotDependOnInfrastructure =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..infrastructure..", "..adapter..");
```

Nếu scenario thay adapter làm rule này fail, có thể implementation detail đã lọt vào domain. Nếu rule vẫn pass nhưng consumer vẫn phải sửa, hãy kiểm tra data contract, runtime behavior hoặc test coupling.

### 6.3. Phân biệt file thay đổi hợp lý và ngoài dự kiến

Ví dụ thay JDBC adapter:

| File/module thay đổi | Diễn giải |
|---|---|
| `JpaOrderStore` | Dự kiến |
| `PersistenceConfiguration` | Dự kiến |
| `JpaOrderStoreContractTest` | Dự kiến |
| `PlaceOrderService` | Cần điều tra: có thể consumer phụ thuộc JDBC detail |
| `Order` domain entity | Cần điều tra: có thể persistence annotation hoặc lazy behavior bị lộ |
| `OrderController` | Cần điều tra: có thể API đang phụ thuộc persistence model |
| `NotificationService` | Cần điều tra: có thể thay đổi làm lộ coupling gián tiếp |

Không tự động coi mọi file ngoài danh sách dự kiến là lỗi. Một số thay đổi contract hoặc semantics có thể buộc consumer cập nhật hợp lý. Hãy ghi rõ lý do và bằng chứng.

## 7. Quan sát phạm vi ảnh hưởng qua test

Test là một cách đo boundary rất hữu ích. Khi thay đổi implementation, những test nào phải sửa? Những test nào chỉ cần chạy lại? Test nào thất bại dù behavior bên ngoài không đổi?

### 7.1. Chọn lớp test phù hợp

| Loại test | Câu hỏi được kiểm chứng | Tín hiệu impact |
|---|---|---|
| Unit test consumer | Use case có giữ behavior khi thay dependency không? | Consumer cần sửa chỉ vì implementation |
| Adapter contract test | Adapter có giữ semantics của port không? | Adapter mới không tương thích |
| Architecture test | Dependency direction/boundary có bị phá không? | Import hoặc cycle ngoài ý muốn |
| Integration test | Wiring, database, broker hoặc HTTP boundary có hoạt động không? | Cấu hình/runtime coupling |
| End-to-end test | Workflow người dùng có giữ kết quả không? | Tác động xuyên nhiều module |
| Migration test | Dữ liệu cũ và mới có cùng semantics không? | Data compatibility |

### 7.2. Phân biệt test failure và test maintenance coupling

Một test có thể fail vì behavior thực sự sai. Nó cũng có thể fail vì test mock private collaborator hoặc assert thứ tự gọi nội bộ không thuộc contract.

Nếu thay `JdbcOrderStore` bằng `JpaOrderStore` mà unit test của `PlaceOrderService` phải thay mock class cụ thể, test đang phản ánh implementation coupling. Nếu contract test của adapter fail vì transaction semantics thay đổi, đó có thể là một regression thực sự.

### 7.3. Theo dõi số test cần sửa

Ghi riêng:

- test chỉ cần chạy lại và vẫn pass;
- test fail do behavior thay đổi;
- test cần sửa do contract thay đổi có chủ đích;
- test cần sửa do phụ thuộc implementation không cần thiết;
- test thiếu và cần bổ sung.

Không dùng tổng số test fail làm chỉ số duy nhất. Phân loại nguyên nhân mới cho biết boundary đang ở đâu.

## 8. Quan sát ảnh hưởng dữ liệu và contract

Một thay đổi có thể không làm compile fail nhưng vẫn phá semantics của dữ liệu.

### 8.1. DTO và API

Kịch bản: đổi `customerName` thành `displayName` hoặc thay field nullable thành required.

Hãy quan sát:

- producer và consumer nào dùng field;
- validation và default value;
- serialization/deserialization;
- API schema hoặc generated client;
- dữ liệu cũ trong database/cache;
- consumer version cũ có còn đọc được payload mới không.

### 8.2. Event/message

Kịch bản: thêm `schemaVersion`, đổi enum value hoặc tách một event thành hai event.

Kiểm tra:

- producer và toàn bộ subscriber;
- message đang tồn tại trong queue/retention store;
- consumer có xử lý unknown field/value không;
- replay có thể đọc event lịch sử không;
- retry/DLQ có lưu message version cũ không;
- dashboard/alert có dựa vào event name cũ không.

### 8.3. Database schema

Kịch bản: đổi kiểu cột hoặc tách bảng.

Kiểm tra:

- application code và query;
- report/ETL/job ngoài luồng chính;
- migration và rollback;
- dữ liệu cũ, nullability và default;
- read replica, cache và consumer đồng bộ dữ liệu.

Các phụ thuộc này có thể không xuất hiện trong code graph. Cần đối chiếu schema usage, query logs hoặc ownership documentation.

## 9. Quan sát ảnh hưởng runtime và vận hành

Khi scenario làm thay đổi network, async processing, resource hoặc lifecycle, cần quan sát runtime. Compile và unit test không đủ.

### 9.1. Logging có cấu trúc

Ghi các sự kiện tại boundary như request nhận, adapter gọi provider, event publish/consume, retry và kết quả cuối. Dùng correlation ID hoặc business ID đã được phê duyệt để tìm cùng một workflow.

### 9.2. Metrics

Theo dõi traffic, error rate, latency, saturation, queue depth/lag và kết quả nghiệp vụ. Không đưa ID duy nhất như `order_id` hoặc `trace_id` vào metric label vì cardinality có thể tăng không kiểm soát.

### 9.3. Distributed tracing

Nếu thay đổi tạo thêm network hop hoặc message boundary, kiểm tra trace context có được truyền qua HTTP/broker không. Quan sát span duration, retry, error và khoảng chờ queue.

### 9.4. Workflow state

Với luồng bất đồng bộ, theo dõi trạng thái trung gian, số lần retry, dead-letter và thời gian đến trạng thái cuối. HTTP 202 hoặc message acknowledged không đồng nghĩa business workflow đã hoàn tất.

### 9.5. Không thu thập dữ liệu không cần thiết

Tránh log secret, token hoặc payload nhạy cảm. Chọn retention, sampling và access control theo mục đích điều tra. Observability cần hỗ trợ chẩn đoán mà không tạo rủi ro dữ liệu mới.

## 10. Đo impact radius và khả năng thay đổi

Không có một con số duy nhất đại diện cho coupling. Có thể dùng một bảng scorecard để so sánh trước/sau.

### 10.1. Impact map

| Dimension | Trước thay đổi | Sau thay đổi | Nhận xét |
|---|---|---|---|
| Source modules phải sửa | Ghi số module | Ghi số module | Có consumer không liên quan bị kéo theo? |
| Public contracts thay đổi | Ghi số contract | Ghi số contract | Có giữ compatibility không? |
| Test phải chỉnh sửa | Phân loại theo nguyên nhân | Phân loại theo nguyên nhân | Test đang bảo vệ contract hay implementation? |
| Data migrations | Ghi schema/data changes | Ghi schema/data changes | Có cần dual-read/dual-write không? |
| Deployment units | Ghi số unit/release | Ghi số unit/release | Có thêm coordination không? |
| Runtime hops | Ghi số hop | Ghi số hop | Latency/failure boundary tăng hay giảm? |
| Operational actions | Alert/runbook/on-call changes | Alert/runbook/on-call changes | Owner có rõ không? |
| Recovery complexity | Steps/compensation | Steps/compensation | Có thể replay/rollback an toàn không? |

### 10.2. Đếm có trọng số khi cần

Một thay đổi ở module ít quan trọng không có cùng tác động với thay đổi ở payment authorization. Nếu cần so sánh, nhóm có thể gán trọng số dựa trên criticality, release coupling, effort và risk.

Ví dụ một scorecard nội bộ:

\[
ImpactScore = \sum_i (Affected_i \times Weight_i)
\]

Trong đó `Affected_i` có thể là 0/1 hoặc mức độ tác động; `Weight_i` phản ánh mức quan trọng của dimension. Đây chỉ là công cụ so sánh trong cùng bối cảnh, không phải metric chuẩn áp dụng cho mọi hệ thống.

### 10.3. Đo thời gian thay đổi

Theo dõi lead time từ khi thay đổi được yêu cầu đến khi merge/release, thời gian review, số lần phối hợp liên nhóm và số lần rollback. Một boundary có thể giảm số file sửa nhưng tăng thời gian phối hợp do contract/versioning phức tạp hơn.

## 11. Các kịch bản mẫu để thử boundary

### 11.1. Thay database adapter

**Giả thuyết:** thay JDBC bằng JPA chỉ ảnh hưởng adapter, configuration và adapter contract tests.

**Quan sát:** source diff, architecture rule, unit tests của use case, transaction behavior, migration và integration test.

**Dấu hiệu boundary yếu:** domain entity mang annotation ORM; use case gọi API JDBC; controller nhận persistence entity; test business logic phải mock repository implementation cụ thể.

### 11.2. Thay payment provider

**Giả thuyết:** thay provider chỉ ảnh hưởng adapter và wiring nếu `PaymentPort` giữ semantics.

**Quan sát:** mapping success/decline/timeout, idempotency, provider reference, error translation, retry và reconciliation.

**Dấu hiệu boundary yếu:** checkout service import SDK; domain lưu enum vendor; test use case phải thay theo response type của provider.

### 11.3. Thay quy tắc tính giá

**Giả thuyết:** thay policy giá ảnh hưởng pricing policy và các consumer cần kết quả giá; không ảnh hưởng persistence hoặc notification implementation nếu contract không đổi.

**Quan sát:** test policy, invoice/quote behavior, rounding, tax, currency, event payload và lịch sử giá.

**Dấu hiệu boundary yếu:** nhiều module tự tính lại cùng công thức; DTO không phân biệt gross/net; thay đổi rounding làm các consumer lệch nhau.

### 11.4. Thêm notification channel

**Giả thuyết:** thêm SMS bên cạnh email chỉ thêm consumer/adapter và cấu hình notification; order use case không cần biết channel cụ thể.

**Quan sát:** event contract, subscriber registration, retry, template ownership, opt-out, delivery metrics và DLQ.

**Dấu hiệu boundary yếu:** order service có nhánh `if email else sms`; thêm channel buộc sửa domain; event không có recipient/context đủ dùng.

### 11.5. Thay timezone hoặc quy tắc ngày

**Giả thuyết:** thay zone hoặc calendar chỉ ảnh hưởng time policy và consumer thực sự diễn giải ngày; các use case không liên quan giữ nguyên.

**Quan sát:** `Clock`, `ZoneId`, `Instant`/`LocalDate`, DST, expiry boundary, database/API representation và tests.

**Dấu hiệu boundary yếu:** nhiều class gọi `LocalDate.now()` mặc định; timestamp bị hiểu là local time ở service khác; test phụ thuộc ngày chạy.

### 11.6. Chuyển xử lý đồng bộ sang bất đồng bộ

**Giả thuyết:** consumer không cần response đồng bộ có thể chuyển sang event/outbox; use case publisher giữ kết quả nghiệp vụ đã cam kết.

**Quan sát:** transaction/outbox, delivery semantics, idempotency, ordering, workflow state, timeout, trace propagation và recovery.

**Dấu hiệu boundary yếu:** publisher trả success dù event chưa được lưu bền vững; consumer xử lý duplicate gây side effect lặp; không có cách tìm workflow pending.

## 12. Phân biệt tác động cần thiết và tác động ngoài dự kiến

Không phải mọi tác động lan sang consumer đều là coupling xấu. Một thay đổi domain invariant có thể cần nhiều consumer cập nhật. Điều cần phân biệt là lý do của từng thay đổi.

| Quan sát | Tác động có thể hợp lý | Tác động cần điều tra |
|---|---|---|
| Thay policy thuế làm invoice và refund cập nhật | Cả hai phải tuân thủ cùng quy tắc pháp lý | Controller phải biết kiểu SDK tax vendor |
| Thay payment port làm adapter và consumer cập nhật | Contract semantics đã thay đổi có chủ đích | Consumer sửa chỉ vì class adapter đổi tên |
| Thêm field event optional | Consumer cần field mới cập nhật có chủ đích | Consumer không dùng field vẫn fail parse |
| Đổi database schema | Migration và persistence adapter cập nhật | Domain logic sửa vì entity ORM bị lộ |
| Chuyển sang async | Workflow state/monitoring được bổ sung | Không ai biết message đã xử lý hay còn pending |

Hãy ghi lý do nghiệp vụ hoặc kỹ thuật cho mỗi vùng bị ảnh hưởng. Nếu không thể giải thích vì sao một consumer cần thay đổi, đó là tín hiệu để kiểm tra boundary.

## 13. Quy trình thực hiện change-impact experiment

### Bước 1: Chọn một rủi ro hoặc thay đổi đại diện

Ưu tiên thay đổi từng gây regression, cần phối hợp nhiều nhóm hoặc có khả năng xảy ra trong roadmap.

### Bước 2: Viết giả thuyết và acceptance criteria

Ghi origin, expected impact, protected boundary, evidence và điều kiện pass/fail.

### Bước 3: Chụp baseline

Ghi commit, dependency graph, test status, contract version, runtime metrics và configuration liên quan.

### Bước 4: Vẽ impact map

Liệt kê trực tiếp và gián tiếp các class, module, schema, event consumer, deployment unit và owner có liên quan.

### Bước 5: Thực hiện thay đổi trong phạm vi kiểm soát

Dùng branch, fake adapter, fixture, contract test hoặc staging. Chỉ thay một yếu tố chính trong mỗi thử nghiệm.

### Bước 6: Thu thập bằng chứng

So sánh Git diff, test failures, architecture rules, schema compatibility, logs, traces, metrics và workflow outcomes.

### Bước 7: Phân loại impact

Gắn từng thay đổi vào nhóm: expected contract change, implementation leak, test coupling, data coupling, runtime coupling hoặc operational impact.

### Bước 8: Xác định nguyên nhân

Truy ngược dependency hoặc invariant khiến consumer phải đổi. Không chỉ sửa file đầu tiên báo lỗi.

### Bước 9: Chọn cải tiến nhỏ nhất

Có thể là encapsulation, port, adapter, role interface, projection, event contract, architecture test hoặc cập nhật ownership. Chỉ thêm abstraction nếu nó bảo vệ một boundary có ý nghĩa.

### Bước 10: Lặp lại scenario

Sau refactor, chạy lại cùng kịch bản với cùng acceptance criteria. So sánh phạm vi ảnh hưởng trước và sau.

### Bước 11: Ghi lại quyết định

Ghi scenario, bằng chứng, lựa chọn, trade-off, owner và điều kiện xem xét lại. Điều này giúp nhóm dùng lại kết quả khi có thay đổi tương tự.

## 14. Tổ chức kết quả thành change-impact report

Một báo cáo ngắn có thể dùng cấu trúc:

```text
Scenario:
Baseline:
Change performed:
Expected impact:
Observed impact:
Unexpected impact:
Tests affected:
Runtime/data/contract effects:
Root cause:
Boundary decision:
Follow-up action:
Owner:
```

Ví dụ:

```text
Scenario: Replace JDBC order adapter with JPA adapter
Expected impact: persistence adapter, configuration, adapter tests
Observed impact: adapter, config, domain entity, controller tests
Unexpected impact: domain entity has ORM annotations; controller returns JPA entity
Root cause: persistence model crosses application boundary
Boundary decision: map persistence entity to domain/application model in adapter
Follow-up action: add ArchUnit rule and API contract test
```

Báo cáo nên phân biệt fact với assumption. Nếu chưa quan sát runtime, ghi “chưa kiểm tra” thay vì suy đoán rằng behavior không đổi.

## 15. Kiểm soát rollout và thay đổi có rủi ro

Một scenario có thể chứng minh source boundary tốt nhưng vẫn có rủi ro khi triển khai dữ liệu hoặc nhiều version cùng chạy.

### 15.1. Compatibility trước rollout

- API/event thay đổi cần kiểm tra consumer version cũ.
- Database migration cần chiến lược expand/contract khi cần deploy nhiều version.
- Consumer mới cần xử lý payload cũ còn trong queue/retention.
- Producer cũ có thể tiếp tục publish schema cũ trong giai đoạn rollout.

### 15.2. Canary và feature flag

Với thay đổi runtime, có thể triển khai theo tỷ lệ nhỏ hoặc bật theo tenant/segment nếu kiến trúc hỗ trợ. Theo dõi error rate, latency và business outcomes. Feature flag cần owner, ngày xem xét và kế hoạch xóa để không trở thành nhánh vĩnh viễn.

### 15.3. Rollback và side effect

Rollback code không nhất thiết đảo ngược database migration, event đã publish hoặc giao dịch với provider. Hãy xác định dữ liệu có thể đảo ngược, thao tác cần compensation và điều kiện dừng rollout.

### 15.4. Không dùng production làm môi trường thử nghiệm tùy tiện

Thử nghiệm failure injection, replay message hoặc thay đổi schema cần môi trường và quyền phù hợp. Nếu thực hiện trên production, phải có phạm vi, giám sát, rollback và người chịu trách nhiệm được xác định trước.

## 16. Những lỗi thường gặp khi thử phạm vi ảnh hưởng

- **Không ghi giả thuyết trước:** sau thay đổi, nhóm dễ hợp lý hóa mọi diff và không biết boundary có tốt hơn không.
- **Thay nhiều yếu tố cùng lúc:** không thể xác định nguyên nhân của tác động.
- **Chỉ đếm số file:** bỏ qua thay đổi semantics, data, runtime và operations.
- **Chỉ xem import graph:** bỏ sót schema, event, configuration, reflection và shared state.
- **Coi mọi test failure là regression:** test có thể phụ thuộc implementation detail.
- **Coi mọi test failure là test yếu:** có thể bỏ qua contract hoặc behavior thực sự bị phá.
- **Không phân biệt contract change với implementation change:** kỳ vọng consumer đứng yên dù semantics đã đổi.
- **Không kiểm tra dữ liệu lịch sử:** payload cũ, event cũ hoặc row cũ có thể làm rollout lỗi.
- **Không đo workflow cuối:** API trả thành công nhưng công việc bất đồng bộ chưa hoàn tất.
- **Không gán owner:** tác động được phát hiện nhưng không ai chịu trách nhiệm xử lý.
- **Không chạy lại cùng scenario sau refactor:** không có bằng chứng cải tiến thực sự.
- **Tối ưu số file thay đổi:** có thể làm contract phức tạp hoặc tạo abstraction không cần thiết.
- **Thử failure trên production thiếu kiểm soát:** tạo side effect và rủi ro dữ liệu ngoài phạm vi.

## 17. Checklist tự đánh giá

- [ ] Kịch bản có trigger, origin và mục tiêu thay đổi rõ ràng không?
- [ ] Expected impact và protected boundary đã được ghi trước khi sửa chưa?
- [ ] Có baseline commit, test, contract và runtime behavior không?
- [ ] Đã xem dependency trực tiếp và gián tiếp chưa?
- [ ] Data schema, event, configuration, state và lifecycle có được đưa vào impact map không?
- [ ] Thay đổi được thử trong branch/test/staging phù hợp không?
- [ ] Diff source được phân loại expected/unexpected chưa?
- [ ] Test failure được phân loại theo behavior, contract và implementation coupling chưa?
- [ ] Runtime logs, metrics, traces và business workflow được quan sát khi cần chưa?
- [ ] Có xem xét version compatibility, migration và rollback không?
- [ ] Root cause đã được xác định thay vì chỉ sửa nơi báo lỗi chưa?
- [ ] Giải pháp có xử lý nguyên nhân với độ phức tạp vừa đủ không?
- [ ] Cùng scenario đã được chạy lại sau refactor chưa?
- [ ] Có báo cáo, owner và follow-up action rõ ràng không?

## 18. Kết luận

Thử kịch bản thay đổi là cách kiểm chứng boundary bằng hành vi thực tế của quá trình phát triển. Hãy viết giả thuyết về nơi bắt đầu thay đổi, thành phần dự kiến bị ảnh hưởng và phần cần được bảo vệ; sau đó thực hiện một thay đổi có kiểm soát và quan sát source diff, dependency graph, test, contract, dữ liệu và runtime. Phân biệt tác động cần thiết do invariant hoặc contract thay đổi với tác động bất ngờ do implementation, state hoặc data detail bị rò rỉ. Chọn cải tiến nhỏ nhất xử lý nguyên nhân rồi chạy lại cùng scenario để so sánh. Một thiết kế liên kết lỏng được chứng minh khi thay đổi có thể diễn ra trong phạm vi dự đoán, các hợp đồng cần phối hợp vẫn rõ ràng và những thành phần không liên quan không bị kéo vào thay đổi.
