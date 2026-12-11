# Giảm liên kết so với tăng số lớp và độ gián tiếp

Giảm coupling thường cần một boundary rõ: interface, port, adapter, facade, mapper hoặc một module sở hữu hợp đồng. Nhưng mỗi boundary cũng tạo thêm cấu trúc mà người phát triển phải hiểu, cấu hình, kiểm thử và vận hành. Nếu thêm một interface chỉ chuyển tiếp method, một adapter chỉ đổi tên class hoặc một service chỉ gọi service khác mà không bảo vệ quyết định thay đổi nào, hệ thống có thể có ít phụ thuộc trực tiếp hơn trên sơ đồ nhưng lại khó hiểu và khó sửa hơn.

Thiết kế tốt cần cân bằng hai chi phí: **chi phí do liên kết gây ra khi thay đổi** và **chi phí do lớp gián tiếp mới tạo ra**. Một abstraction đáng giữ khi nó cô lập được một quyết định có khả năng thay đổi độc lập, làm rõ quyền sở hữu hợp đồng, cho phép kiểm thử/thay thế hoặc giới hạn failure boundary. Một lớp trung gian không có mục tiêu đó thường chỉ làm luồng điều khiển dài hơn.

Trong phạm vi thiết kế thành phần liên kết lỏng, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai nhưng vẫn giữ hợp đồng cộng tác rõ ràng. Bài học này giúp bạn nhận diện các chiều coupling, đánh giá chi phí của indirection, chọn nơi nên tạo abstraction và biết khi nào class trực tiếp hoặc một module đơn giản là lựa chọn hợp lý hơn.

Sau bài học này, bạn có thể:

- Phân biệt coupling cần thiết với coupling gây thay đổi lan rộng.
- Nhận diện các chi phí mới do interface, adapter, mapper, service và network boundary tạo ra.
- Đánh giá abstraction dựa trên volatility, ownership, consumer và khả năng thay thế.
- Chọn class trực tiếp, port, facade, adapter hoặc service boundary theo mục tiêu cụ thể.
- Tránh cả thiết kế dính chặt lẫn overengineering bằng nhiều tầng chuyển tiếp.
- Đưa ra quyết định có căn cứ và đo lại lợi ích sau khi refactor.

## 1. Hai loại chi phí cần cân bằng

Khi hai thành phần phụ thuộc trực tiếp vào nhau, thay đổi implementation của một bên có thể buộc bên kia thay đổi theo. Đó là chi phí của coupling. Ta có thể giảm nó bằng cách thêm abstraction hoặc chuyển đổi ở một boundary.

Ví dụ, application gọi trực tiếp SDK của payment provider:

```java
final class CheckoutService {
    private final VendorPaymentClient client;

    CheckoutService(VendorPaymentClient client) {
        this.client = client;
    }

    Receipt checkout(Order order) {
        VendorPaymentResponse response = client.createCharge(
            new VendorChargeRequest(order.total().amount(), order.id().value())
        );
        return new Receipt(response.transactionCode());
    }
}
```

Nếu đổi provider, `CheckoutService` phải biết API, request, response và lỗi của provider mới. Một port do application sở hữu cùng adapter có thể cách ly các chi tiết đó.

Tuy nhiên, mỗi abstraction thêm vào cũng có chi phí:

- Người đọc phải lần qua nhiều type để tìm luồng xử lý.
- Cần thêm contract, implementation, wiring và mapping.
- Có thể xuất hiện cấu hình DI, qualifier hoặc registry phức tạp.
- Debug phải đi qua nhiều stack frame hoặc process.
- Mapping có thể làm mất thông tin hoặc tạo semantics khác nhau.
- Network boundary thêm latency, timeout, retry và failure mode.
- Mỗi abstraction cần test và owner.

Vì vậy, câu hỏi không phải “có thể thêm một interface không?” mà là “chi phí liên kết hiện tại có lớn hơn chi phí của boundary mới không, và boundary đó có giảm đúng loại coupling đang gây vấn đề không?”.

## 2. Coupling có nhiều chiều

Một hệ thống có thể giảm một loại coupling nhưng tăng loại khác. Cần xác định loại nào đang gây chi phí trước khi chọn giải pháp.

| Chiều coupling | Biểu hiện | Cách giảm có thể phù hợp |
|---|---|---|
| Source/compile-time | Consumer import class hoặc package implementation | Interface/port, module API, dependency inversion |
| Structural | Consumer đọc field, schema hoặc cấu trúc nội bộ | Encapsulation, DTO/contract, mapping |
| Semantic | Consumer dựa vào quy tắc hoặc assumption không được công bố | Contract rõ, invariant, versioning |
| Temporal | Hai thành phần phải hoạt động cùng lúc hoặc đúng thứ tự | Queue/event, deadline, workflow state |
| Runtime | Caller phụ thuộc vào process/service đang chạy | Timeout, fallback, bulkhead, circuit breaker |
| Data/state | Nhiều thành phần cùng sửa trạng thái hoặc chia sẻ mutable object | Ownership dữ liệu, command/API, immutable value |
| Deployment | Nhiều module phải phát hành đồng thời | API evolution, backward compatibility, modular boundary |
| Organizational | Nhiều team phải phối hợp cho một thay đổi nhỏ | Ownership rõ, contract ổn định, giảm shared implementation |

Một interface có thể giảm compile-time coupling nhưng không giải quyết temporal coupling. Một event có thể giảm coupling thời gian nhưng tăng coupling qua schema message, delivery semantics và eventual consistency. Tách service có thể giảm deployment coupling giữa codebase nhưng làm tăng runtime và operational coupling.

Hãy mô tả vấn đề theo đúng chiều. Nếu issue là “thay SDK phải sửa nhiều module”, port/adapter có thể phù hợp. Nếu issue là “service B không sẵn sàng làm service A giữ request”, thêm interface nội bộ không giải quyết được; cần xử lý deadline, concurrency và failure isolation.

## 3. Abstraction có giá trị khi bảo vệ một quyết định thay đổi

Một boundary đáng đầu tư thường che giấu một quyết định mà consumer không cần biết:

- Nhà cung cấp bên ngoài hoặc thư viện có thể thay đổi.
- Cách lưu trữ có thể đổi từ SQL sang một hệ thống khác.
- Thuật toán/chính sách có nhiều biến thể được lựa chọn theo nghiệp vụ.
- Một capability có owner khác với consumer.
- Consumer cần chạy test độc lập với network hoặc database.
- API nội bộ cần tiến hóa mà không buộc mọi caller cập nhật cùng lúc.

Ví dụ, application cần lưu order. Port có thể mô tả capability mà use case cần:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Adapter persistence ánh xạ port sang database. Application không cần biết ORM, table hoặc query. Boundary có mục tiêu rõ vì implementation và công nghệ lưu trữ có thể thay đổi độc lập với use case.

Ngược lại, một helper thuần Java chỉ định dạng chuỗi nội bộ và có một cách thực hiện ổn định có thể được gọi trực tiếp. Tạo `Formatter` interface và `DefaultFormatter` implementation trong trường hợp đó chưa chắc giảm coupling có ý nghĩa.

## 4. Độ gián tiếp không đồng nghĩa với khả năng thay thế

Thêm interface không tự động làm implementation có thể thay thế an toàn. Hai class cùng triển khai một interface nhưng khác cách xử lý null, exception, thứ tự, consistency hoặc side effect thì caller vẫn phải biết class nào đang được dùng.

Một abstraction tốt cần:

- Mô tả capability mà consumer cần.
- Có semantics đủ rõ để caller không phải đoán implementation.
- Giới hạn kiểu dữ liệu và lỗi của provider ở phía sau boundary.
- Định nghĩa tiền điều kiện, hậu điều kiện và invariant liên quan.
- Cho phép test contract trên các implementation.

Nếu interface chỉ sao chép method signature của vendor SDK, nhưng return type vẫn là vendor object và exception vẫn là vendor exception, coupling chưa được cách ly đáng kể.

## 5. Ví dụ: quá nhiều tầng chuyển tiếp

Một luồng đơn giản có thể bị mở rộng thành:

```text
Controller
  -> OrderFacade
      -> OrderServiceInterface
          -> OrderServiceImpl
              -> OrderRepositoryInterface
                  -> OrderRepositoryAdapter
                      -> JpaRepository
```

Nhiều tầng có thể hợp lý nếu mỗi tầng có boundary khác nhau: controller adapter, application use case, port và persistence adapter. Nhưng nếu `OrderFacade` chỉ gọi `OrderService`, interface chỉ phản chiếu implementation và adapter không chuyển đổi semantics hoặc che giấu hạ tầng, số tầng tăng mà không có lợi ích tương ứng.

Một luồng gọn hơn có thể là:

```text
HTTP Controller (inbound adapter)
  -> PlaceOrder (application use case)
      -> OrderRepository (application port)
          <- JpaOrderRepository (outbound adapter)
```

Mỗi thành phần có vai trò riêng. Không cần thêm facade hoặc interface trung gian nếu chúng không bảo vệ thêm một quyết định thay đổi nào.

## 6. Chi phí nhận thức và khả năng đọc code

Một abstraction làm giảm coupling nhưng tăng số khái niệm cần hiểu. Người đọc phải biết:

- Interface nằm ở package nào và ai sở hữu nó?
- Implementation được chọn ở đâu?
- Mapping có thay đổi semantics không?
- Có bao nhiêu implementation và điều kiện chọn là gì?
- Error được chuyển đổi ở tầng nào?
- Luồng gọi đồng bộ hay bất đồng bộ?

Nếu một thay đổi nhỏ yêu cầu đọc qua nhiều file nhưng không làm rõ thêm trách nhiệm, abstraction có thể làm tăng cognitive load. Điều này đặc biệt rõ khi interface, factory, registry, facade và adapter đều chỉ chuyển tiếp cùng một lệnh.

Giữ cấu trúc dễ đọc bằng cách đặt tên theo capability, giới hạn số tầng, đặt composition root rõ ràng và giữ mapping tại boundary có trách nhiệm. Số file ít không phải mục tiêu tuyệt đối; điều quan trọng là mỗi file giúp hiểu một quyết định hoặc trách nhiệm.

## 7. Chi phí wiring và Dependency Injection

Dependency injection giúp object nhận dependency từ bên ngoài, nhưng wiring vẫn cần được tổ chức. Với một dependency đơn giản, constructor injection class trực tiếp có thể đủ:

```java
final class InvoiceNumberGenerator {
    String next() {
        return "INV-" + UUID.randomUUID();
    }
}

final class IssueInvoice {
    private final InvoiceNumberGenerator numbers;

    IssueInvoice(InvoiceNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
```

Không cần tạo interface chỉ vì container DI có thể bind interface. Nếu có nhiều strategy hoặc muốn cách ly một dependency biến động, interface có thể phù hợp. Nhưng khi số lượng binding, qualifier và registry tăng, hãy kiểm tra chúng có phản ánh lựa chọn nghiệp vụ thực sự hay chỉ tạo indirection.

Composition root nên là nơi chọn implementation. Không nên để service nghiệp vụ tra cứu container theo tên bean chỉ vì wiring phức tạp; đó là dấu hiệu cần xem lại hợp đồng hoặc cấu hình.

## 8. Chi phí mapping và chuyển đổi dữ liệu

Adapter thường cần chuyển dữ liệu giữa contract nội bộ và model của provider. Mapping có lợi khi nó che giấu cấu trúc biến động, nhưng cũng có thể tạo:

- Code chuyển đổi lặp lại ở nhiều nơi.
- Mất precision, timezone, nullability hoặc metadata.
- Khác biệt semantics giữa request và response.
- Chi phí allocation/copy và độ trễ.
- Công việc đồng bộ schema giữa nhiều model.
- Khó trace giá trị từ input tới kết quả cuối.

Không nên tạo DTO mới cho mọi method nếu kiểu dữ liệu hiện tại đã ổn định và thuộc cùng một boundary. Ngược lại, nếu consumer đang dùng trực tiếp ORM entity hoặc vendor object, mapping có thể là khoản đầu tư đáng giá.

Hãy đặt mapping ở đúng boundary, viết contract test cho chuyển đổi và chỉ sao chép những trường consumer cần. Đừng biến adapter thành một lớp chứa toàn bộ business policy; adapter nên chuyển đổi protocol/representation, còn quy tắc nghiệp vụ thuộc về owner phù hợp.

## 9. Chi phí runtime khi tạo thêm service boundary

Chuyển một lời gọi method trong process thành HTTP hoặc RPC không chỉ là thêm một lớp trừu tượng. Nó thay đổi failure model:

- Network có thể chậm, mất kết nối hoặc trả kết quả không xác định.
- Caller cần timeout, deadline và retry policy.
- Cần xác thực, authorization, tracing và observability.
- Message/request cần versioning và serialization.
- Deploy, rollback và compatibility cần được điều phối.
- Test cần môi trường tích hợp hoặc contract test.
- Dữ liệu có thể không nhất quán tức thời.

Tách service chỉ để giảm số import có thể làm hệ thống phức tạp hơn đáng kể. Nếu hai phần luôn được triển khai cùng nhau, có cùng owner và cần transaction/invariant chung, một modular monolith với package boundary tốt có thể phù hợp hơn.

## 10. Modular monolith có thể liên kết lỏng

Loose coupling không đòi hỏi mỗi capability phải thành một microservice. Một ứng dụng chạy trong một process vẫn có thể có boundary tốt nếu:

- Module sở hữu dữ liệu và quy tắc của mình.
- Consumer chỉ dùng API công bố.
- Package nội bộ không bị import trực tiếp.
- Dependency direction rõ và không có cycle.
- Implementation có thể được thay sau port hoặc adapter khi cần.
- Test module có thể chạy độc lập ở mức phù hợp.

Một modular monolith thường giảm chi phí vận hành và network failure so với việc tách service quá sớm. Nếu nhu cầu scale, ownership hoặc deployment độc lập xuất hiện, module có thể được tách sau khi contract đã rõ.

## 11. Đánh giá chi phí thay đổi so với chi phí abstraction

Trước khi tạo một lớp mới, hãy so sánh hai phía:

| Chi phí coupling hiện tại | Chi phí abstraction mới |
|---|---|
| Số consumer phải sửa khi implementation đổi | Số contract, adapter và mapping cần duy trì |
| Số module/team phải phối hợp | Số owner và quy trình versioning mới |
| Test phải khởi động dependency thật | Contract test và integration test bổ sung |
| Rủi ro lộ chi tiết provider | Rủi ro mapping sai hoặc contract không đủ |
| Deploy đồng thời | Chi phí compatibility và rollout |
| Failure lan qua shared resource | Network, queue hoặc fallback failure mới nếu boundary phân tán |

Không cần tính thành một công thức chính xác. Hãy ghi các chi phí cụ thể, tần suất chúng xảy ra và tác động của chúng. Một abstraction đáng giá khi lợi ích giảm thay đổi lan rộng hoặc rủi ro lớn hơn chi phí duy trì nó.

## 12. Một heuristic ưu tiên

Có thể dùng mô hình định tính:

```text
Giá trị abstraction tăng khi:
  volatility của implementation tăng
  x phạm vi consumer bị ảnh hưởng tăng
  x chi phí test/triển khai hiện tại tăng

Chi phí abstraction tăng khi:
  số tầng chuyển tiếp tăng
  + mapping và wiring phức tạp hơn
  + runtime/operational boundary mới xuất hiện
  + contract khó hiểu hoặc khó duy trì
```

Đây là heuristic để tổ chức thảo luận, không phải công thức đo lường chuẩn. Nếu dependency ít thay đổi, chỉ có một consumer cùng owner và thay đổi dễ sửa, abstraction có thể không cần thiết. Nếu một vendor API thường xuyên đổi và nhiều consumer bị ảnh hưởng, adapter có thể mang lại lợi ích lớn.

## 13. Khi nào nên dùng class trực tiếp?

Class trực tiếp thường hợp lý khi:

- Class là logic thuần, không truy cập hạ tầng ngoài.
- Nó có một trách nhiệm và một lý do thay đổi rõ.
- Consumer và class cùng thuộc một module/owner.
- Không có biến thể implementation cần thay thế.
- Public API không làm lộ chi tiết cần che giấu.
- Test có thể tạo class trực tiếp và xác minh hành vi.
- Chi phí thay đổi thấp và dễ xử lý.

Ví dụ một `MoneyFormatter` nội bộ, một value object hoặc một phép tính thuần có thể được gọi trực tiếp. Nếu cần điều khiển locale hoặc currency, có thể inject dữ liệu/cấu hình cần thiết thay vì tạo một hierarchy interface quá sớm.

Class trực tiếp không có nghĩa là phụ thuộc global hoặc `new` mọi collaborator bên trong method. Vẫn nên dùng constructor injection để công khai dependency và bảo đảm object được khởi tạo hợp lệ.

## 14. Khi nào nên tạo interface/port?

Interface/port thường phù hợp khi:

- Consumer cần tránh phụ thuộc vào vendor, framework hoặc storage technology.
- Dependency có nhiều implementation hợp lệ theo môi trường hoặc policy.
- Unit test cần thay network/database bằng fake hoặc stub có ngữ nghĩa.
- Contract thuộc về phía consumer/application, còn implementation nằm ở adapter.
- Nhiều module cần dùng một capability ổn định nhưng không cần biết chi tiết nội bộ.
- Có yêu cầu tiến hóa API độc lập và quản lý compatibility.

Port nên nhỏ theo nhu cầu consumer. Không nên sao chép toàn bộ interface của SDK vào một interface nội bộ rồi coi như đã đảo ngược dependency. Hãy thiết kế contract theo ngôn ngữ của ứng dụng và chuyển đổi kiểu vendor ở adapter.

## 15. Khi nào nên dùng facade hoặc adapter?

Facade có thể đơn giản hóa một subsystem phức tạp thành một API phù hợp với caller. Adapter chuyển đổi một interface hoặc protocol sang contract mà consumer cần.

Dùng chúng khi:

- Consumer phải biết quá nhiều class hoặc thứ tự gọi của thư viện.
- Vendor model/exception không nên lan vào application.
- Nhiều consumer lặp lại cùng mapping hoặc error translation.
- Có thể thay provider mà không muốn sửa consumer.
- Cần đặt authentication, retry, timeout hoặc observability ở một boundary thống nhất.

Không nên thêm facade chỉ để đổi tên một method duy nhất nếu không giảm kiến thức mà caller phải có. Adapter cũng không nên trở thành nơi chứa business rule vì điều đó làm ranh giới khó hiểu.

## 16. Khi nào nên dùng event hoặc queue?

Event có thể giảm temporal coupling khi producer không cần biết consumer nào xử lý tiếp. Nhưng nó tăng một số dạng coupling khác:

- Producer và consumer phải thống nhất schema và semantics của event.
- Delivery có thể at-least-once, nên consumer cần idempotency.
- Ordering, replay, retention và dead-letter cần chính sách.
- Trạng thái nghiệp vụ có thể eventual consistent.
- Debug cần correlation ID và quan sát luồng bất đồng bộ.

Chỉ dùng event khi producer thực sự không cần kết quả đồng bộ hoặc có lợi ích rõ từ việc tách thời gian. Nếu caller cần quyết định ngay dựa trên kết quả, một port đồng bộ có timeout rõ có thể đơn giản và chính xác hơn.

## 17. Ví dụ: giảm coupling quá mức làm tăng độ gián tiếp

Giả sử một module chỉ cần tính tổng tiền:

```java
interface TotalCalculator {
    Money calculate(List<LineItem> items);
}

final class DefaultTotalCalculator implements TotalCalculator {
    public Money calculate(List<LineItem> items) {
        return items.stream()
            .map(LineItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}

final class TotalCalculatorFactory {
    TotalCalculator create() {
        return new DefaultTotalCalculator();
    }
}

final class TotalCalculationService {
    private final TotalCalculator calculator;

    TotalCalculationService(TotalCalculatorFactory factory) {
        this.calculator = factory.create();
    }
}
```

Nếu không có policy thay thế, không có plugin và calculator không có dependency ngoài, factory cùng interface có thể không đem lại lợi ích. Một class trực tiếp dễ đọc hơn:

```java
final class TotalCalculator {
    Money calculate(List<LineItem> items) {
        return items.stream()
            .map(LineItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}

final class TotalCalculationService {
    private final TotalCalculator calculator;

    TotalCalculationService(TotalCalculator calculator) {
        this.calculator = calculator;
    }
}
```

Nếu sau này xuất hiện nhiều cách tính theo hợp đồng khác nhau, có thể đưa interface trở lại. Việc thêm abstraction khi nhu cầu đã rõ thường tạo contract tốt hơn việc dự đoán sớm.

## 18. Ví dụ: abstraction giảm coupling thật sự

Ngược lại, nếu application gọi trực tiếp payment SDK ở nhiều nơi, một port/adapter có thể giảm thay đổi lan rộng:

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

```java
final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        try {
            VendorResponse response = client.createCharge(
                new VendorRequest(request.amount(), request.reference())
            );
            return PaymentResult.accepted(response.transactionId());
        } catch (VendorUnavailableException ex) {
            return PaymentResult.unavailable();
        }
    }
}
```

Application service chỉ biết `PaymentGateway` và kiểu dữ liệu nội bộ. Adapter giữ vendor request, response và exception. Nếu đổi SDK, phần mapping tập trung ở adapter; unit test của use case dùng fake gateway.

Boundary này có chi phí: mapping, adapter test, wiring và contract maintenance. Nhưng nếu payment SDK là dependency biến động và nhiều use case đang dùng nó, chi phí đó có thể thấp hơn việc sửa nhiều consumer mỗi lần provider đổi.

## 19. Abstraction có thể làm tăng coupling ngữ nghĩa

Một lớp trung gian đôi khi che mất thông tin mà caller cần. Ví dụ, adapter chuyển mọi lỗi provider thành `PaymentFailed` chung. Caller không thể phân biệt:

- Giao dịch bị từ chối rõ ràng.
- Provider không sẵn sàng trước khi nhận request.
- Request đã được nhận nhưng response bị timeout.
- Kết quả chưa xác định và cần reconciliation.

Nếu contract làm mất khác biệt này, caller có thể retry một giao dịch đã được thu tiền hoặc báo thất bại sai. Abstraction tốt cần giữ lại semantics có ý nghĩa, không chỉ đơn giản hóa số kiểu exception.

Đánh giá contract bằng các kịch bản thành công, lỗi, timeout, duplicate và recovery. Nếu consumer vẫn phải biết chi tiết provider để xử lý an toàn, boundary chưa hoàn chỉnh.

## 20. Đừng tạo microservice chỉ để giảm compile-time dependency

Một package dependency có thể được giải quyết bằng module boundary, public API hoặc port trong cùng process. Chuyển thành service qua mạng sẽ thêm:

- Network latency và partition.
- Authentication/authorization giữa service.
- Retry, timeout, circuit breaker và load shedding.
- Serialization, schema evolution và observability.
- Deployment, scaling và incident response riêng.
- Data consistency và workflow/reconciliation.

Nếu hai module có cùng lifecycle, cùng team và cần transaction chung, tách process có thể tăng chi phí hơn lợi ích. Hãy thử modularize trong cùng application trước nếu mục tiêu là giảm source-level coupling.

Tách service có ý nghĩa khi cần ownership/deployment/scaling độc lập hoặc boundary nghiệp vụ thực sự phù hợp với distributed operation. Nó là quyết định vận hành và dữ liệu, không chỉ là quyết định tổ chức package.

## 21. Đo lợi ích sau khi thêm indirection

Trước khi refactor, ghi lại một số chỉ số gắn với vấn đề:

- Số package/module phải sửa khi provider thay đổi.
- Số team hoặc release cần phối hợp.
- Thời gian test và số dependency phải khởi động.
- Số test cần thay đổi khi implementation đổi.
- Số kiểu vendor/framework xuất hiện trong public API.
- Số lỗi hoặc regression liên quan tới dependency.
- Latency, failure rate và chi phí vận hành nếu thêm network boundary.

Sau refactor, đo lại cùng loại thay đổi. Nếu số module phải sửa giảm nhưng thời gian debug tăng mạnh vì nhiều tầng mapping, cần xem lại cấu trúc. Nếu test chạy nhanh hơn nhưng contract test không kiểm tra adapter thật, độ tin cậy có thể giảm.

Một abstraction thành công thường làm rõ hơn nơi cần sửa, giới hạn số consumer bị ảnh hưởng và giữ semantics ổn định. Không nên đánh giá chỉ bằng số interface tăng hoặc số import giảm.

## 22. Ma trận quyết định: thêm hay không thêm một lớp?

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cân nhắc |
|---|---|---|
| Implementation thay đổi độc lập với consumer? | Consumer có thể bị kéo theo | Port/interface hoặc adapter |
| Consumer chỉ cần một capability nhỏ? | API hiện tại có thể quá rộng | Facade hoặc port hẹp |
| Có nhiều policy/strategy thực sự? | Cần lựa chọn implementation | Strategy/registry |
| Dependency là logic thuần và ổn định? | Boundary riêng có thể không cần | Class trực tiếp |
| Lớp mới chỉ chuyển tiếp method? | Chưa có lợi ích rõ | Không thêm hoặc loại bỏ tầng |
| Mapping làm mất semantics quan trọng? | Contract chưa đủ | Giữ thông tin hoặc thiết kế contract khác |
| Thêm network boundary? | Có chi phí vận hành/failure mới | Chỉ tách khi có lý do deployment/ownership rõ |
| Test cần thay dependency ngoài? | Có seam kiểm thử thực tế | Constructor injection và fake/stub |

Không dùng bảng như một bộ luật máy móc. Hãy kết hợp với tần suất thay đổi, ownership, rủi ro và khả năng bảo trì của toàn hệ thống.

## 23. Các dấu hiệu overengineering

Hãy xem xét lại thiết kế nếu:

- Một thao tác đơn giản phải đi qua nhiều facade/service/manager không có trách nhiệm độc lập.
- Interface và implementation luôn thay đổi cùng nhau.
- Factory chỉ tạo một class cố định và không encapsulate logic tạo object.
- Registry tổng quát cho phép lookup tùy ý thay vì diễn đạt capability cụ thể.
- DTO được tạo và map qua nhiều tầng nhưng không che giấu schema nào.
- Một module nội bộ bị tách thành service mà không có nhu cầu ownership hoặc deployment độc lập.
- DI configuration và qualifier khó hiểu hơn luồng nghiệp vụ.
- Người đọc không thể trả lời mỗi lớp trung gian bảo vệ điều gì.

Không phải mọi tầng nhiều đều là overengineering. Controller adapter, use case, port và infrastructure adapter có thể là các boundary có ý nghĩa. Cần đánh giá vai trò, không chỉ đếm số tầng.

## 24. Các dấu hiệu coupling chưa được giảm đủ

Ngược lại, cần xem lại thiết kế nếu:

- Application import vendor SDK hoặc ORM entity.
- Nhiều module cùng đọc một bảng hoặc cấu trúc nội bộ không có contract.
- Thay implementation buộc sửa consumer dù semantics không đổi.
- Test use case cần gọi database/network thật.
- Một dependency lỗi làm cạn tài nguyên của chức năng khác.
- Consumer phải biết thứ tự gọi method hoặc lifecycle của provider.
- Package/module có dependency cycle.
- Mọi implementation cùng interface nhưng khác behavior khiến caller phải phân nhánh theo class cụ thể.

Trong trường hợp này, thêm một abstraction có thể cần thiết, nhưng phải xác định đúng chiều coupling và contract trước khi triển khai.

## 25. Quy trình cân bằng coupling và indirection

Khi cân nhắc một lớp abstraction mới hoặc loại bỏ lớp hiện có, hãy thực hiện:

1. **Mô tả chi phí hiện tại.** Dùng một thay đổi, lỗi hoặc test cụ thể để chứng minh coupling.
2. **Xác định chiều coupling.** Source, structural, semantic, temporal, runtime, data hay deployment.
3. **Xác định consumer và owner.** Ai cần capability, ai sở hữu hợp đồng và ai thay implementation?
4. **Đo volatility và blast radius.** Tần suất thay đổi, số consumer, số module/team và rủi ro.
5. **Đề xuất boundary tối thiểu.** Class trực tiếp, port, facade, adapter, strategy, event hoặc module API.
6. **Liệt kê chi phí mới.** Mapping, wiring, test, latency, observability, versioning và vận hành.
7. **Kiểm tra semantics.** Contract mới có giữ đủ kết quả, lỗi, invariant và trạng thái cần thiết không?
8. **So sánh trade-off.** Lợi ích giảm coupling có lớn hơn chi phí indirection không?
9. **Triển khai theo bước nhỏ.** Chuyển consumer, giữ compatibility khi cần và xóa đường cũ sau cùng.
10. **Đo lại.** Xác minh số nơi phải sửa, test friction, runtime behavior và độ rõ của ownership.

## 26. Ví dụ quyết định: một module hay một service?

Giả sử `Invoice` và `Order` hiện nằm ở hai package. Cả hai được cùng team phát triển, luôn deploy cùng ứng dụng và cần transaction chung khi xác nhận đơn. Một đề xuất muốn tách `Invoice` thành microservice chỉ vì package `orders` import package `invoices`.

Trước khi tách process, hãy xem xét:

- Có thể công bố `InvoiceApplicationPort` và giữ implementation trong cùng deployable không?
- Hai module có ownership và lifecycle thực sự độc lập không?
- Nếu tách, transaction chung sẽ được thay bằng workflow/saga nào?
- Có cần eventual consistency và reconciliation không?
- Network failure có làm luồng xác nhận đơn khó xử lý hơn không?
- Có nhu cầu scale hoặc deploy độc lập đủ lớn để bù chi phí vận hành không?

Nếu vấn đề chỉ là source dependency, modular monolith với port có thể đủ. Nếu invoice có owner riêng, tải riêng và cần release độc lập, service boundary có thể hợp lý; khi đó cần thiết kế API, event, data ownership và failure handling đầy đủ.

## 27. Ghi quyết định và tránh abstraction hóa theo phong trào

Với quyết định có ảnh hưởng lớn, ghi ngắn gọn:

- Vấn đề coupling cụ thể và bằng chứng.
- Consumer và owner của boundary.
- Abstraction được chọn và chi tiết nó che giấu.
- Chi phí mới được chấp nhận.
- Phương án khác đã cân nhắc.
- Điều kiện đánh giá lại khi số consumer hoặc volatility thay đổi.

Không cần ADR cho mọi interface nhỏ. Nhưng với việc tách service, tạo shared contract hoặc thêm framework/registry chung, quyết định nên được ghi lại để nhóm sau hiểu lý do.

## Ghi nhớ

Giảm liên kết có thể làm tăng số lớp, mapping, wiring, test và chi phí vận hành. Một abstraction có giá trị khi nó che giấu quyết định thay đổi độc lập, giữ hợp đồng thuộc owner phù hợp, cho phép thay implementation hoặc giới hạn failure boundary. Với logic thuần, ổn định và cùng owner, class trực tiếp thường dễ hiểu hơn interface hình thức. Phân biệt source coupling với semantic, temporal, runtime, data và deployment coupling; chọn giải pháp đúng loại thay vì thêm interface cho mọi vấn đề. Trước khi thêm indirection, ghi rõ chi phí hiện tại, consumer, volatility và lợi ích kỳ vọng; sau đó tính cả chi phí mapping, wiring, observability và vận hành mới. Modular monolith có thể liên kết lỏng mà không cần tách microservice. Đánh giá bằng thay đổi thực tế và test có ý nghĩa, không bằng số lượng interface hoặc số tầng. Thiết kế tốt giữ số boundary vừa đủ để thay đổi được cô lập mà luồng cộng tác vẫn dễ hiểu.
