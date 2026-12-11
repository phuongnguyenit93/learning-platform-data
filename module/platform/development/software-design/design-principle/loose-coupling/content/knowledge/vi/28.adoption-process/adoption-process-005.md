# Lựa chọn kỹ thuật giảm liên kết theo vấn đề đã xác định

## Mục tiêu bài học

Một hệ thống có thể dùng nhiều kỹ thuật thiết kế: encapsulation, interface, Dependency Inversion, dependency injection, event, adapter, composition hoặc architecture test. Tuy nhiên, áp dụng một kỹ thuật chỉ vì nó phổ biến không đảm bảo coupling sẽ giảm. Một interface mới có thể chỉ đổi tên cho dependency cũ; một event có thể biến lời gọi trực tiếp thành một workflow phân tán khó vận hành; một abstraction quá tổng quát có thể làm hợp đồng khó hiểu hơn.

Muốn chọn đúng kỹ thuật, trước hết phải xác định loại phụ thuộc đang gây khó khăn và tác động thực tế của nó. Một service biết quá nhiều về database cần xử lý khác với hai module cùng sửa một DTO, một class để lộ trạng thái nội bộ hoặc một luồng chỉ hoạt động khi các bước chạy theo đúng thứ tự.

Trong thiết kế liên kết lỏng (Loose Coupling), mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai nhưng vẫn giữ hợp đồng cộng tác rõ ràng. Bài học này giúp bạn chuyển từ chẩn đoán sang lựa chọn kỹ thuật theo vấn đề đã xác định. Sau bài học, bạn có thể:

- Phân loại coupling theo dependency source, data, state, lifecycle, temporal và deployment boundary.
- Chọn encapsulation, interface segregation, DIP, DI, adapter, event hoặc architecture test theo nguyên nhân.
- Phân biệt kỹ thuật giải quyết nguyên nhân với kỹ thuật chỉ che dấu triệu chứng.
- Ước lượng trade-off về độ phức tạp, testability, runtime và vận hành.
- Chọn thay đổi nhỏ nhất có thể kiểm chứng và lập kế hoạch migration an toàn.
- Xác nhận hiệu quả bằng boundary test, architecture test và dữ liệu thay đổi thực tế.

## 1. Bắt đầu từ vấn đề, không bắt đầu từ tên pattern

Giả sử mỗi lần đổi database, nhiều application service phải sửa. Có thể nghĩ ngay đến việc tạo interface cho mọi repository. Nhưng nguyên nhân thật có thể là service đang gọi JDBC trực tiếp, domain model chứa kiểu vendor, transaction boundary bị rò rỉ hoặc query được nhúng trong business logic.

Trước khi chọn kỹ thuật, hãy viết vấn đề dưới dạng có thể quan sát:

> Khi thay đổi implementation persistence, các use case tạo đơn hàng, tra cứu đơn hàng và hoàn tiền đều phải sửa dù hợp đồng nghiệp vụ không thay đổi.

Mô tả này hữu ích hơn câu “code đang tight coupling” vì nó cho biết:

- **Trigger:** thay implementation persistence;
- **Affected parts:** ba use case;
- **Unexpected impact:** consumer phải sửa dù contract không đổi;
- **Desired behavior:** thay adapter mà không sửa business logic;
- **Evidence:** dependency graph, diff lịch sử, test failures và thời gian migration.

### 1.1. Phân biệt triệu chứng và nguyên nhân

| Triệu chứng quan sát được | Nguyên nhân có thể có | Cần xác minh |
|---|---|---|
| Đổi database làm nhiều service sửa | Business logic phụ thuộc JDBC/JPA hoặc vendor type | Import, constructor, method signature, query và transaction |
| Consumer phải implement method không dùng | Interface gom nhiều capability | Method usage và các implementation không hỗ trợ method |
| Thay field DTO làm nhiều feature cập nhật | Contract dữ liệu quá rộng hoặc semantics không rõ | Consumer thực sự dùng field nào, ai sở hữu schema |
| Một class sửa ở nhiều loại yêu cầu | Nhiều trách nhiệm hoặc nhiều lý do thay đổi | Các change set và nhóm hành vi trong class |
| Module A và B phụ thuộc vòng | Contract đặt sai vị trí hoặc hai trách nhiệm chưa tách | Dependency graph và ownership domain |
| Test cần khởi tạo database/network | Dependency không thể thay thế ở boundary | Constructor, object creation và test seam |
| Thay đổi thứ tự gọi làm workflow lỗi | Temporal coupling hoặc state transition không rõ | Preconditions, side effects, transaction và retry |
| Tách service nhưng khó điều tra lỗi | Boundary phân tán thiếu observability | Trace, correlation, log, owner và runbook |

Một triệu chứng có thể có nhiều nguyên nhân. Không chọn kỹ thuật trước khi kiểm tra ít nhất một bằng chứng từ source, runtime hoặc lịch sử thay đổi.

## 2. Phân loại loại phụ thuộc cần giảm

Các kỹ thuật khác nhau tác động vào những chiều coupling khác nhau.

| Loại phụ thuộc | Mô tả | Dấu hiệu thường gặp |
|---|---|---|
| Implementation coupling | Consumer biết class cụ thể hoặc chi tiết triển khai | `new JdbcRepository()`, import SDK vendor |
| Interface coupling | Contract quá rộng hoặc không ổn định | Consumer phải phụ thuộc method không dùng |
| Data coupling | Thành phần chia sẻ schema/DTO quá lớn | Thay một field làm nhiều feature phải sửa |
| State coupling | Nhiều thành phần cùng đọc/ghi trạng thái mutable | Một object bị sửa ở nhiều nơi, lỗi phụ thuộc thứ tự |
| Temporal coupling | Hoạt động phải chạy theo thứ tự hoặc thời điểm ngầm định | B phải đợi A nhưng contract không nói rõ |
| Lifecycle coupling | Thành phần cùng sở hữu/đóng tài nguyên | Consumer đóng connection pool dùng chung |
| Framework coupling | Domain/application phụ thuộc framework | Annotation hoặc API framework xuất hiện trong domain |
| Deployment coupling | Các phần phải release hoặc scale cùng nhau | Version lockstep, rollout phải đồng bộ |
| Diagnostic coupling | Việc điều tra cần hiểu nội bộ nhiều thành phần | Không có correlation, ownership hoặc log thống nhất |

Không cần loại bỏ mọi phụ thuộc. Một dependency ổn định, có ý nghĩa và được thể hiện qua contract rõ có thể là cần thiết. Mục tiêu là loại bỏ dependency không phù hợp với trách nhiệm và boundary.

## 3. Ma trận chọn kỹ thuật theo vấn đề

Bảng sau là điểm bắt đầu để chọn giải pháp. Hãy đọc cùng bằng chứng và ràng buộc của hệ thống.

| Vấn đề đã xác định | Kỹ thuật nên xem xét đầu tiên | Kỹ thuật bổ trợ | Cần tránh |
|---|---|---|---|
| Class để lộ state hoặc cấu trúc nội bộ | Encapsulation, immutable value | Narrow public API, module visibility | Thêm interface mà không ẩn state |
| Business logic phụ thuộc implementation cụ thể | DIP, port/abstraction ở đúng boundary | Constructor DI, adapter | Chỉ đổi `new Concrete()` thành `new Factory()` trong cùng class |
| Consumer phụ thuộc nhiều method không dùng | Interface Segregation | Role interface, consumer-specific contract | Tách mỗi method thành một interface máy móc |
| Framework/vendor lọt vào domain | Adapter và dependency direction | Module boundary, architecture rule | Để domain import SDK rồi bọc bằng một tên interface |
| Nhiều feature cùng sửa shared DTO | Contract nhỏ theo capability | Mapping/projection, schema versioning | Tạo một DTO tổng hợp mới trong `common` |
| Nhiều thành phần sửa cùng mutable object | Encapsulation, ownership rõ, immutable message | Command/query, event, transaction | Chia sẻ object mutable rộng hơn |
| Hai module phụ thuộc vòng | Đặt lại abstraction/ownership | Event hoặc module contract | Thêm `shared` package chứa mọi thứ |
| Consumer tự tạo dependency | Dependency Injection | Composition root, factory khi cần runtime choice | Service Locator hoặc global registry |
| Workflow phụ thuộc thứ tự ngầm | State machine/explicit orchestration | Event, idempotency, retry policy | Chuyển sang async mà không thiết kế recovery |
| Quy tắc bị vi phạm lặp lại | Architecture test/build rule | Code review checklist | Chỉ ghi quy tắc trong tài liệu |
| Khó chẩn đoán sau khi tách process | Structured logs, metrics, tracing | Correlation ID, SLO, runbook | Tách thêm service trước khi có năng lực vận hành |

## 4. Encapsulation: chọn khi cấu trúc hoặc state bị lộ

Encapsulation phù hợp khi consumer biết quá nhiều về cách một object lưu trữ dữ liệu hoặc thực hiện hành vi. Nếu class công khai field, collection mutable hoặc method thay đổi state tùy ý, mọi consumer có thể vô tình phụ thuộc vào cấu trúc nội bộ.

### 4.1. Trước: state bị truy cập trực tiếp

```java
public class ShoppingCart {
    public List<CartItem> items = new ArrayList<>();
    public Money total;
}

// Consumer tự sửa cấu trúc và tính lại tổng.
cart.items.add(item);
cart.total = calculateTotal(cart.items);
```

Consumer biết cart dùng `List`, biết tổng được lưu thế nào và tự chịu trách nhiệm giữ hai field nhất quán. Một thay đổi nội bộ từ `List` sang cấu trúc khác có thể ảnh hưởng nhiều nơi.

### 4.2. Sau: object sở hữu invariant

```java
public final class ShoppingCart {
    private final List<CartItem> items = new ArrayList<>();

    public void add(CartItem item) {
        items.add(Objects.requireNonNull(item));
    }

    public List<CartItem> items() {
        return List.copyOf(items);
    }

    public Money total() {
        return items.stream()
            .map(CartItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}
```

Object kiểm soát cách thay đổi state và cung cấp view không thể sửa collection nội bộ. Consumer dùng hành vi và giá trị công khai thay vì tự thao tác cấu trúc.

### 4.3. Khi nào chọn encapsulation?

- Consumer truy cập field hoặc collection mutable trực tiếp.
- Nhiều nơi tự duy trì cùng một invariant.
- Thay đổi cấu trúc dữ liệu kéo theo nhiều sửa đổi không cần thiết.
- Một class có thể tự bảo vệ quy tắc bằng method có tên theo domain.

Encapsulation không giải quyết dependency giữa hai service độc lập nếu hợp đồng cộng tác vẫn sai. Nó bảo vệ boundary bên trong object hoặc module.

## 5. DIP và port/adapter: chọn khi hướng phụ thuộc sai

Dependency Inversion phù hợp khi policy cấp cao phụ thuộc trực tiếp vào chi tiết hạ tầng hoặc implementation dễ thay đổi. Abstraction nên thuộc về phía policy/consumer cần nó; adapter cụ thể triển khai hợp đồng đó.

### 5.1. Trước: use case phụ thuộc database cụ thể

```java
public final class PlaceOrderService {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();

    public void place(Order order) {
        orders.insert(order);
    }
}
```

Use case tự tạo và phụ thuộc vào JDBC repository. Thay database hoặc test không dùng JDBC đều tác động vào use case.

### 5.2. Sau: abstraction ở phía application

```java
public interface OrderStore {
    void save(Order order);
}

public final class PlaceOrderService {
    private final OrderStore orders;

    public PlaceOrderService(OrderStore orders) {
        this.orders = orders;
    }

    public void place(Order order) {
        orders.save(order);
    }
}

public final class JdbcOrderStore implements OrderStore {
    @Override
    public void save(Order order) {
        // Map domain data and persist with JDBC.
    }
}
```

Application định nghĩa port mà use case cần. JDBC adapter phụ thuộc vào contract đó. Composition root nối hai phía.

### 5.3. Chọn DIP khi nào?

- Policy nghiệp vụ import database, filesystem, HTTP SDK hoặc framework.
- Implementation thay đổi theo môi trường/provider.
- Unit test không thể thay dependency bằng fake mà không sửa code production.
- Dependency graph đi từ module ổn định đến module chi tiết.

Không tạo interface cho mọi class. Chỉ tạo abstraction tại boundary có biến động, nhiều implementation hợp lệ hoặc nhu cầu kiểm soát dependency rõ ràng.

## 6. Dependency Injection: chọn khi consumer tự tạo collaborator

DIP định hướng hợp đồng và dependency direction; Dependency Injection quyết định cách cung cấp implementation cho consumer. Nếu class tự gọi `new` cho repository, gateway hoặc clock, constructor injection thường là thay đổi trực tiếp nhất.

```java
public final class CheckoutService {
    private final PaymentGateway payments;
    private final OrderStore orders;

    public CheckoutService(PaymentGateway payments, OrderStore orders) {
        this.payments = payments;
        this.orders = orders;
    }
}
```

Composition root tạo adapter cụ thể và truyền vào service. Nếu lựa chọn phụ thuộc dữ liệu runtime, có thể inject factory. Không nên inject toàn bộ application context rồi để service tự tra cứu dependency.

### 6.1. Phân biệt DI và Factory

| Tình huống | Cách phù hợp |
|---|---|
| Một implementation được chọn khi khởi động ứng dụng | Constructor DI từ composition root |
| Implementation được chọn theo request/format/tenant | Inject factory hoặc resolver có contract rõ |
| Object đơn giản chỉ là value của domain | Tạo trực tiếp bằng constructor/static factory |
| Consumer tự lấy bean từ registry toàn cục | Refactor sang dependency tường minh |

Factory không cần thiết nếu nó chỉ bọc một lệnh `new` cố định mà không có quyết định, lifecycle hoặc variation riêng.

## 7. Interface Segregation: chọn khi contract quá rộng

Nếu consumer phải phụ thuộc method không sử dụng, hãy nhóm method theo capability hoặc role của bên sử dụng.

### 7.1. Trước: một interface nhiều capability

```java
public interface CustomerOperations {
    BillingDetails billingDetails(CustomerId id);
    ShippingDetails shippingDetails(CustomerId id);
    SupportTier supportTier(CustomerId id);
    MarketingPreferences marketingPreferences(CustomerId id);
}
```

Billing chỉ cần billing details nhưng phụ thuộc toàn bộ contract. Một thay đổi cho marketing có thể buộc billing compile/test lại.

### 7.2. Sau: role interfaces

```java
public interface BillingCustomerReader {
    BillingDetails billingDetails(CustomerId id);
}

public interface ShippingCustomerReader {
    ShippingDetails shippingDetails(CustomerId id);
}
```

Một adapter có thể triển khai nhiều role interface; mỗi consumer chỉ inject role cần thiết. Không cần tách mỗi method thành một interface nếu các method cùng tạo thành một capability gắn kết.

### 7.3. Dùng khi nào?

- Nhiều implementation ném `UnsupportedOperationException` hoặc no-op.
- Consumer chỉ sử dụng một phần nhỏ của interface.
- Các method có owner hoặc lý do thay đổi khác nhau.
- Mock/fake phải triển khai nhiều hành vi không liên quan.

## 8. Adapter: chọn khi chi tiết vendor/framework lọt qua boundary

Adapter phù hợp khi hệ thống phải cộng tác với một thư viện, SDK, database hoặc protocol bên ngoài nhưng không muốn domain/application phụ thuộc trực tiếp vào kiểu của nó.

```java
public interface PaymentPort {
    PaymentResult authorize(PaymentCommand command);
}

public final class AcmePaymentAdapter implements PaymentPort {
    private final AcmeSdkClient client;

    public AcmePaymentAdapter(AcmeSdkClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        AcmeResponse response = client.charge(
            command.amount().value(),
            command.currency().code()
        );
        return mapToApplicationResult(response);
    }
}
```

Adapter chuyển kiểu, lỗi và semantics vendor sang contract của ứng dụng. Nếu đổi SDK, phần mapping có thể thay đổi mà consumer vẫn giữ nguyên.

Chọn adapter khi:

- SDK/vendor type xuất hiện trong public signature của domain/application;
- lỗi hoặc response vendor được truyền nguyên vẹn qua nhiều layer;
- đổi provider làm nhiều consumer sửa;
- cần cô lập giao thức hoặc serialization.

Adapter không tự giải quyết việc hai module có ownership dữ liệu chồng lấn hoặc contract nghiệp vụ không rõ. Hãy sửa cả boundary dữ liệu nếu đó mới là nguyên nhân.

## 9. Event và message: chọn khi cộng tác đồng bộ không cần thiết

Event phù hợp khi một thành phần công bố một sự kiện đã xảy ra và các consumer khác cần phản ứng độc lập. Nó giảm lời gọi trực tiếp và cho phép consumer tiến hóa riêng, nhưng tạo thêm temporal coupling, eventual consistency và chi phí vận hành.

Ví dụ sau khi đơn hàng được xác nhận, notification có thể gửi email. Order use case không cần chờ email gửi xong để trả kết quả.

```mermaid
flowchart TD
    O[Order Application] -->|publish OrderConfirmed| B[Event Broker]
    B --> N[Notification Consumer]
    N --> E[Email Provider]
    B --> A[Analytics Consumer]
```

### 9.1. Chọn event khi

- publisher không cần biết danh sách consumer;
- các consumer có thể xử lý độc lập;
- kết quả có thể eventual consistent;
- cần mở rộng subscriber mà không sửa publisher;
- có cơ chế retry, idempotency, observability và ownership.

### 9.2. Không chọn event chỉ để né một interface

Nếu consumer cần response đồng bộ để quyết định bước nghiệp vụ tiếp theo, event có thể làm hợp đồng khó hiểu hơn. Nếu cần đảm bảo email được gửi trước khi xác nhận đơn hàng, phải xác định rõ semantics đó; chuyển sang event rồi trả success ngay có thể thay đổi behavior.

### 9.3. Transactional outbox và delivery semantics

Nếu order được lưu trong database nhưng event publish thất bại, trạng thái có thể không nhất quán. Transactional outbox ghi thay đổi nghiệp vụ và event record trong cùng transaction; publisher nền gửi outbox sau đó.

Consumer cần idempotency vì broker có thể giao message nhiều lần. Event không mặc nhiên là exactly-once end-to-end.

## 10. Data boundary: chọn khi schema hoặc shared object quá rộng

Nếu nhiều feature cùng sửa một DTO hoặc entity, hãy xác định dữ liệu nào thật sự là contract chung và dữ liệu nào thuộc riêng consumer.

### 10.1. Projection theo nhu cầu

```java
public record BillingCustomerView(
    String legalName,
    PostalAddress billingAddress
) {}

public record ShippingRecipientView(
    String recipientName,
    PostalAddress deliveryAddress
) {}
```

Billing và shipping có projection riêng. `PostalAddress` chỉ nên chia sẻ nếu hai bên có cùng semantics và ownership ổn định.

### 10.2. Chọn immutable value khi chia sẻ giá trị

Nếu các consumer cần cùng một giá trị nhưng không cần cùng một object mutable, hãy dùng value object bất biến hoặc message snapshot. Việc chia sẻ giá trị bất biến giảm coupling do thay đổi state.

### 10.3. Không tách dữ liệu một cách máy móc

Tạo DTO riêng cho mọi endpoint có thể nhân bản semantics và làm các quy tắc lệch nhau. Chia sẻ một contract nhỏ khi các consumer thật sự cần cùng khái niệm. Tách khi quyền truy cập, lifecycle, ownership hoặc lý do thay đổi khác nhau.

## 11. State và temporal coupling: chọn kỹ thuật theo invariant

Nếu nhiều thành phần cùng sửa một object mutable, hãy bắt đầu bằng việc xác định owner và invariant. Encapsulation, command method, immutable value hoặc transaction có thể phù hợp hơn việc chuyển mọi thao tác sang event.

Nếu vấn đề là thứ tự thực thi, hãy mô hình hóa workflow/state machine và điều kiện chuyển trạng thái. Event hoặc orchestration chỉ nên được chọn sau khi định nghĩa rõ retry, timeout, duplicate và compensation.

| Vấn đề | Kỹ thuật thường phù hợp | Kiểm tra bắt buộc |
|---|---|---|
| Nhiều nơi sửa cùng object | Encapsulation, aggregate ownership | Invariant luôn đúng sau mọi operation |
| Chia sẻ state giữa thread | Immutable data, concurrency control | Race condition và visibility |
| Phụ thuộc thứ tự method call | Explicit state machine/API | Invalid transition bị từ chối |
| Workflow qua nhiều service | Orchestration/event với trạng thái bền vững | Retry, idempotency, timeout, compensation |
| Tài nguyên bị đóng sai owner | Lifecycle boundary/managed resource | Không leak, không double-close |

## 12. Architecture test: chọn khi quy tắc bị phá vỡ lặp lại

Nếu nhóm đã thống nhất dependency direction nhưng các thay đổi mới liên tục import adapter vào domain, tài liệu và code review chưa đủ. Hãy chuyển quy tắc thành kiểm tra tự động.

Ví dụ với ArchUnit:

```java
@ArchTest
static final ArchRule domainMustNotDependOnAdapters =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter..");
```

Architecture test phù hợp để bảo vệ package boundary, layer direction, cycle và public API. Nó không thay thế contract test cho hành vi runtime hoặc integration test cho network.

Chọn architecture rule khi:

- quy tắc cấu trúc đã rõ và ổn định;
- vi phạm có thể phát hiện từ source/bytecode/dependency graph;
- nhóm muốn fail build sớm thay vì phát hiện trong review hoặc production.

Không viết rule mơ hồ hoặc quá rộng. Rule cần có subject, relation, target, direction, scope và ngoại lệ được quản lý.

## 13. Khi nào cần tách process/service?

Nếu vấn đề chỉ là implementation coupling trong cùng ứng dụng, interface/adapter/DI thường đủ. Tách process chỉ nên được cân nhắc khi có lợi ích rõ về ownership, scale, isolation, security hoặc release autonomy.

### 13.1. Các tín hiệu có thể biện minh cho deployment boundary

- capability có workload hoặc nhu cầu scale khác biệt đáng kể;
- team có ownership và lịch release độc lập;
- cần cô lập lỗi hoặc tài nguyên;
- có yêu cầu bảo mật/network boundary riêng;
- contract giữa capability đã đủ ổn định;
- tổ chức có năng lực vận hành telemetry, on-call và recovery.

### 13.2. Chi phí phải tính

- network latency và failure;
- timeout, retry, idempotency và eventual consistency;
- distributed tracing, correlation ID và log retention;
- deployment, secrets, configuration và version compatibility;
- dashboard, alert, runbook và incident ownership.

Nếu lợi ích chỉ là “code trông tách biệt hơn”, giữ modular monolith và enforce module boundary có thể là lựa chọn tốt hơn.

## 14. Chọn mức abstraction vừa đủ

Abstraction giảm coupling khi nó biểu diễn hợp đồng ổn định và che giấu chi tiết có khả năng thay đổi. Nó làm tăng complexity khi không có consumer thay thế, không có variation thực tế hoặc chỉ chuyển dependency qua nhiều lớp trung gian.

### 14.1. Dấu hiệu abstraction có ích

- có ít nhất một boundary thực sự cần thay implementation hoặc test double;
- tên abstraction diễn tả capability/domain concept;
- consumer chỉ thấy các operation cần thiết;
- implementation detail được giữ ở adapter;
- contract có semantics, error và lifecycle rõ.

### 14.2. Dấu hiệu abstraction quá mức

- interface có một implementation duy nhất và không che giấu biến động nào;
- factory chỉ trả về một class cố định;
- mỗi method có một interface riêng dù chúng luôn được dùng cùng nhau;
- consumer phải đi qua nhiều wrapper chỉ để gọi một thao tác;
- việc debug cần nhảy qua nhiều lớp mà không có lợi ích về boundary.

Không có quy tắc cứng rằng một interface chỉ được có một implementation hoặc phải có ít nhất hai implementation. Hãy đánh giá lý do tồn tại của abstraction và chi phí nó tạo ra.

## 15. Quy trình lựa chọn kỹ thuật theo bằng chứng

### Bước 1: Mô tả thay đổi gây tác động dây chuyền

Ghi lại trigger, thành phần bị ảnh hưởng, phần phải sửa ngoài dự kiến và tác động đến test/release.

### Bước 2: Thu thập bằng chứng

Đọc dependency graph, call/import, public signature, change history, test failure và runtime behavior. Nếu vấn đề chỉ xuất hiện trong vận hành, thu thập trace/log/metric và incident timeline.

### Bước 3: Xác định loại coupling

Phân loại implementation, interface, data, state, temporal, lifecycle, framework, deployment hoặc diagnostic coupling. Có thể có nhiều loại cùng lúc.

### Bước 4: Xác định invariant và ownership

Hỏi ai sở hữu dữ liệu/quy tắc, điều gì phải luôn nhất quán và consumer cần biết những gì. Không tách một invariant chỉ để giảm số import.

### Bước 5: Chọn kỹ thuật nhỏ nhất xử lý nguyên nhân

Ví dụ: encapsulation cho state bị lộ; ISP cho contract quá rộng; DIP/adapter cho hướng phụ thuộc sai; DI cho object creation bị trộn; event cho phản ứng độc lập; architecture test cho rule bị phá vỡ lặp lại.

### Bước 6: Viết contract trước khi đổi implementation

Định nghĩa input/output, error semantics, consistency, lifecycle, authorization và compatibility. Với async boundary, thêm delivery/retry/idempotency.

### Bước 7: Refactor một đường đi đại diện

Chọn một use case có tác động rõ, thay boundary, chuyển consumer và giữ behavior. Tránh thay toàn bộ hệ thống cùng lúc nếu có thể chia nhỏ.

### Bước 8: Kiểm thử đúng ranh giới

Chạy unit test consumer bằng fake, contract test cho adapter, architecture test cho dependency rule và integration test cho wiring/network khi cần.

### Bước 9: Đo kết quả và chi phí mới

So sánh số module phải sửa, số test bị ảnh hưởng, effort phối hợp, release coupling, latency, lỗi, vận hành và độ phức tạp.

### Bước 10: Cập nhật quy tắc và tài liệu

Ghi lại boundary, owner, lý do lựa chọn, trade-off và điều kiện xem xét lại. Nếu cần, thêm architecture rule để bảo vệ quyết định.

## 16. Ví dụ tổng hợp: chọn kỹ thuật cho hệ thống đặt hàng

Giả sử nhóm phát hiện bốn vấn đề:

1. `PlaceOrderService` tự tạo `JdbcOrderRepository`.
2. `OrderController` nhận một `OrderOperations` có nhiều method không sử dụng.
3. Notification được gửi trực tiếp trong transaction đặt hàng và làm request chậm.
4. Domain package import annotation JPA.

Không nên áp dụng một pattern duy nhất cho cả bốn vấn đề.

| Vấn đề | Chẩn đoán | Lựa chọn | Kiểm chứng |
|---|---|---|---|
| Tự tạo JDBC repository | Implementation và creation coupling | Port + DIP + constructor DI + adapter | Unit test bằng fake; đổi adapter không sửa use case |
| Interface nhiều method | Consumer phụ thuộc capability không dùng | Tách role interface theo ISP | Compile/test consumer chỉ với contract cần thiết |
| Email làm chậm request | Notification không cần đồng bộ với response đặt hàng | Event/outbox nếu semantics cho phép | Test outbox, idempotent consumer, workflow completion |
| Domain import JPA | Framework coupling và dependency direction sai | Persistence adapter + mapping; architecture rule | ArchUnit fail nếu domain phụ thuộc JPA |

### 16.1. Luồng sau khi cải thiện

```mermaid
flowchart TD
    C[Order Controller] --> A[Place Order Use Case]
    A --> P[OrderStore Port]
    P -.implemented by.-> R[JPA Order Adapter]
    A --> O[Outbox Port]
    O -.implemented by.-> D[Database Outbox Adapter]
    D --> W[Outbox Publisher]
    W --> B[Message Broker]
    B --> N[Notification Consumer]
    N --> E[Email Adapter]
```

Sơ đồ thể hiện các ranh giới khác nhau. Domain không cần biết JPA; application phụ thuộc port; email được xử lý bất đồng bộ nếu nghiệp vụ cho phép. Mỗi ranh giới có contract và test riêng.

### 16.2. Những điều vẫn cần quyết định

- Nếu email thất bại lâu dài, order vẫn ở trạng thái nào?
- Có cần gửi email trước khi trả response không?
- Outbox publisher retry ra sao và consumer chống duplicate thế nào?
- Ai sở hữu email template và schema event?
- Có cần tách notification thành process riêng ngay hay có thể chạy worker trong cùng ứng dụng trước?

Các câu hỏi này cho thấy chọn kỹ thuật luôn gắn với semantics và năng lực vận hành, không chỉ cấu trúc code.

## 17. Đánh giá trade-off trước khi chấp nhận giải pháp

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Coupling giảm được | Dependency cụ thể nào được loại bỏ hoặc ổn định hơn? |
| Cohesion | Các method/data sau thay đổi có cùng trách nhiệm hơn không? |
| Contract | Consumer và provider có hiểu cùng semantics không? |
| Testability | Có thể test consumer/adapter độc lập ở đúng boundary không? |
| Complexity | Có thêm type, layer, config, queue hoặc state machine nào? |
| Runtime | Latency, memory, throughput và resource usage thay đổi ra sao? |
| Failure | Có thêm timeout, retry, duplicate, partial failure hoặc recovery không? |
| Operations | Ai sở hữu alert, dashboard, runbook và deployment? |
| Migration | Có thể chuyển từng consumer mà giữ compatibility không? |
| Reversibility | Nếu giải pháp không hiệu quả, có thể thu hồi hoặc đơn giản hóa không? |

### 17.1. Ưu tiên thay đổi có thể đảo ngược

Tạo port nội bộ, inject dependency hoặc thêm architecture test thường có thể thực hiện theo từng bước. Chia database hoặc tách service có thể khó đảo ngược hơn vì dữ liệu, ownership và vận hành đã thay đổi.

Khi bằng chứng chưa đủ, chọn thử nghiệm nhỏ có thể đo được. Không cần cam kết một distributed architecture toàn diện chỉ để xác minh một boundary.

### 17.2. Đo kết quả bằng tác động thay đổi

Sau refactor, theo dõi:

- số file/module phải sửa cho cùng một loại thay đổi;
- số consumer bị ảnh hưởng dù contract họ dùng không đổi;
- số test cần sửa vì implementation detail;
- thời gian review, release và phối hợp;
- lỗi do contract mismatch hoặc duplicate side effect;
- độ phức tạp vận hành và thời gian chẩn đoán.

Giảm số interface hoặc số dòng code không phải mục tiêu cuối. Kết quả cần thể hiện khả năng thay đổi tốt hơn mà vẫn giữ behavior đúng.

## 18. Những lỗi thường gặp khi chọn kỹ thuật

- **Chọn pattern trước khi chẩn đoán:** tạo factory hoặc interface nhưng nguyên nhân nằm ở data ownership hoặc state leakage.
- **Dùng một kỹ thuật cho mọi vấn đề:** DIP không tự giải quyết temporal coupling; event không tự sửa interface quá rộng.
- **Tạo abstraction không có boundary:** interface chỉ đổi tên class cụ thể và vẫn làm lộ vendor type.
- **Tách quá nhỏ:** nhiều interface, adapter và wrapper làm flow khó hiểu hơn.
- **Dùng event để né giao tiếp:** consumer cần response nhưng publisher lại không chờ kết quả.
- **Tách process quá sớm:** thêm network, telemetry, deployment và on-call mà chưa có lợi ích độc lập rõ.
- **Chia sẻ DTO tổng hợp:** mọi feature vẫn bị ràng buộc vào một schema nhiều lý do thay đổi.
- **Chia sẻ mutable state:** nhiều thành phần vẫn có thể phá invariant của nhau.
- **Không quản lý lifecycle:** DI container tạo object nhưng không rõ ai đóng resource hoặc scope nào được dùng.
- **Chỉ viết unit test:** contract hoặc wiring ở boundary không được kiểm chứng.
- **Chỉ viết architecture test:** cấu trúc đúng nhưng runtime semantics vẫn sai.
- **Không đo trước/sau:** không biết coupling thực sự giảm hay chỉ chuyển sang nơi khác.
- **Không ghi ownership:** contract có nhiều consumer nhưng không ai chịu trách nhiệm tiến hóa.

## 19. Checklist lựa chọn kỹ thuật

- [ ] Vấn đề được mô tả bằng trigger, affected parts và tác động ngoài dự kiến chưa?
- [ ] Có bằng chứng từ dependency graph, change history, test hoặc runtime không?
- [ ] Đã phân loại loại coupling chính chưa?
- [ ] Đã xác định invariant và owner của dữ liệu/quy tắc chưa?
- [ ] Encapsulation có đủ để bảo vệ state hoặc cấu trúc nội bộ không?
- [ ] Có cần DIP/port vì policy đang phụ thuộc implementation không?
- [ ] DI có giải quyết việc consumer tự tạo dependency không?
- [ ] ISP có phù hợp vì consumer bị ép phụ thuộc method không dùng không?
- [ ] Adapter có cần để cô lập framework/vendor type không?
- [ ] Event có thực sự phù hợp với semantics bất đồng bộ và eventual consistency không?
- [ ] Architecture test có thể bảo vệ rule đã thống nhất không?
- [ ] Giải pháp có tạo thêm runtime, lifecycle hoặc operational cost nào?
- [ ] Contract, error, timeout, retry, idempotency và versioning đã rõ chưa?
- [ ] Có thể triển khai từng bước và rollback an toàn không?
- [ ] Test và metric nào chứng minh coupling đã giảm?

## 20. Kết luận

Không có một kỹ thuật duy nhất giải quyết mọi loại coupling. Hãy xác định chính xác phụ thuộc đang gây tác động dây chuyền: state bị lộ cần encapsulation; policy phụ thuộc implementation cần DIP và port; consumer tự tạo collaborator cần DI; interface quá rộng cần ISP; vendor/framework lọt qua boundary cần adapter; phản ứng độc lập có thể dùng event; quy tắc kiến trúc bị phá vỡ lặp lại cần architecture test. Với mỗi lựa chọn, hãy kiểm tra semantics, ownership, trade-off, khả năng vận hành và chi phí migration. Chọn thay đổi nhỏ nhất xử lý nguyên nhân, kiểm chứng bằng test và dữ liệu trước/sau. Thiết kế liên kết lỏng tốt là thiết kế có boundary vừa đủ, hợp đồng rõ và cho phép thay đổi phần triển khai mà không kéo theo những thành phần không liên quan.
