# Thay phụ thuộc bằng fake hoặc stub có ngữ nghĩa đại diện

Một thành phần liên kết lỏng cộng tác với các thành phần khác qua hợp đồng rõ ràng. Khi kiểm thử, ta thường không muốn gọi database, payment provider, message broker hoặc API thật cho mọi trường hợp. Có thể thay dependency bằng một đối tượng kiểm thử, nhưng đối tượng thay thế chỉ hữu ích khi nó mô phỏng đúng những ngữ nghĩa mà caller dựa vào.

**Stub** cung cấp câu trả lời đã định trước cho những lời gọi mà test quan tâm. **Fake** là một implementation đơn giản nhưng có thể thực hiện một phần hành vi thực tế, chẳng hạn repository lưu dữ liệu trong bộ nhớ. Cả hai đều là test double: đối tượng được dùng thay dependency thật trong một phạm vi kiểm thử. Chúng giúp test nhanh, xác định và độc lập với hạ tầng, nhưng không nên giả lập tùy tiện chi tiết nội bộ của dependency.

Điểm cốt lõi của bài học là tính đại diện về ngữ nghĩa. Fake hoặc stub cần giữ những quy tắc quan trọng của hợp đồng như cách xử lý dữ liệu, kết quả, lỗi, trạng thái, tính nhất quán và idempotency trong phạm vi test. Một fake quá đơn giản có thể làm test xanh dù implementation thật sẽ thất bại; một stub trả về dữ liệu bất kỳ có thể khiến test kiểm tra một tình huống không thể xảy ra trong hệ thống.

Sau bài học này, bạn có thể:

- Phân biệt fake, stub, mock, spy và dummy trong kiểm thử.
- Chọn fake hoặc stub theo hành vi cần xác minh.
- Thiết kế test double dựa trên hợp đồng của dependency.
- Mô phỏng kết quả, lỗi, trạng thái và dữ liệu biên một cách xác định.
- Dùng contract test để kiểm tra fake và implementation thật cùng tuân thủ hợp đồng.
- Nhận diện fake thiếu fidelity, mock quá chi tiết và những test tạo cảm giác an toàn giả.

## 1. Vì sao cần thay dependency trong kiểm thử?

Giả sử `OrderService` cần `OrderRepository` để lưu đơn và `PaymentGateway` để thu tiền. Unit test của quy tắc đặt hàng không nhất thiết phải mở database hoặc gọi nhà cung cấp thanh toán thật. Nếu test phụ thuộc vào các hệ thống đó, test có thể:

- Chạy chậm do mạng, transaction, container hoặc khởi động hạ tầng.
- Không ổn định khi dịch vụ ngoài gặp sự cố hoặc dữ liệu môi trường thay đổi.
- Tạo side effect thật như giao dịch, email hoặc message.
- Khó tạo các tình huống hiếm như timeout, lỗi xác thực hoặc dữ liệu trùng.
- Khó xác định lỗi đến từ logic đang kiểm thử hay từ môi trường.

Dependency injection tạo một điểm thay thế rõ ràng. Production cung cấp adapter thật; unit test cung cấp fake hoặc stub đáp ứng cùng abstraction.

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

final class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    void place(Order order) {
        orders.save(order);
    }
}
```

Test có thể truyền một implementation in-memory vào constructor. `OrderService` không cần biết test đang dùng database hay bộ nhớ; nó chỉ cần hợp đồng `OrderRepository`.

## 2. Phân biệt các loại test double

Các thuật ngữ thường được dùng gần nhau nhưng chúng mô tả vai trò khác nhau:

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Dummy | Đối tượng được truyền vào để lấp một tham số nhưng test không sử dụng nó | `UnusedAuditContext` trong test không liên quan audit |
| Stub | Trả kết quả được cấu hình trước cho lời gọi cụ thể | `findById(id)` luôn trả một order mẫu |
| Fake | Implementation đơn giản có hành vi thực tế trong phạm vi giới hạn | Repository in-memory lưu và tìm order trong map |
| Mock | Ghi nhận và kiểm tra tương tác được kỳ vọng | Xác minh gateway nhận đúng một lệnh charge với amount xác định |
| Spy | Bọc hoặc theo dõi một đối tượng để ghi nhận lời gọi trong khi vẫn có hành vi | Ghi số lần gọi `publish()` của một adapter giả |

Một thư viện mocking có thể tạo stub, mock hoặc spy; công cụ không quyết định vai trò. Vai trò được xác định bởi cách test sử dụng đối tượng. Ví dụ, mock chỉ được cấu hình để trả dữ liệu có thể đang hoạt động như stub; khi test đặt kỳ vọng về số lần gọi và thứ tự, nó đang được dùng như mock.

Bài học này tập trung vào fake và stub vì chúng thường giúp thay thế dependency mà vẫn kiểm tra hành vi của thành phần đang test. Mock/spy có thể hữu ích khi tương tác là một phần của hợp đồng, nhưng không nên dùng để khóa mọi lời gọi nội bộ.

## 3. Ngữ nghĩa đại diện nghĩa là gì?

Một fake hoặc stub có ngữ nghĩa đại diện không cần sao chép toàn bộ implementation thật. Nó cần mô phỏng những quy tắc có ý nghĩa với caller và test.

Ví dụ, `OrderRepository` có hợp đồng:

- `save(order)` lưu đơn theo ID.
- Lưu một order có cùng ID cập nhật phiên bản hiện hành theo quy tắc đã định.
- `findById(id)` trả order mới nhất hoặc `Optional.empty()` nếu chưa có.
- Caller không thể sửa dữ liệu nội bộ của repository thông qua một tham chiếu được trả về.

Fake in-memory nên giữ các quy tắc đó. Nó không cần dùng SQL, transaction log hay index giống database production, nhưng không nên trả về bản ghi cũ khi contract quy định đọc bản mới nhất.

Với `PaymentGateway`, một stub có thể mô phỏng `Accepted`, `Declined` hoặc `Unavailable`. Nó không cần thực hiện giao dịch thật, nhưng kết quả và loại lỗi phải tương ứng với những trạng thái mà hợp đồng công bố.

Hãy hỏi ba câu trước khi viết test double:

1. Caller đang dựa vào cam kết nào của dependency?
2. Test cần điều khiển đầu vào, kết quả, lỗi hay trạng thái nào?
3. Nếu fake/stub khác implementation thật ở một chi tiết, chi tiết đó có thể làm test xanh giả hoặc đỏ giả không?

## 4. Stub: kiểm soát câu trả lời của dependency

Stub phù hợp khi test cần kiểm soát dữ liệu trả về hoặc lỗi để đưa component vào một nhánh cụ thể. Ví dụ, test `OrderService` khi khách hàng không tồn tại:

```java
final class CustomerRepositoryStub implements CustomerRepository {
    private final Map<CustomerId, Customer> customers;

    CustomerRepositoryStub(Map<CustomerId, Customer> customers) {
        this.customers = Map.copyOf(customers);
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        return Optional.ofNullable(customers.get(id));
    }
}
```

Test tạo stub với dữ liệu phù hợp:

```java
@Test
void rejectsOrderWhenCustomerDoesNotExist() {
    CustomerRepository customers = new CustomerRepositoryStub(Map.of());
    OrderService service = new OrderService(customers, new InMemoryOrderRepository());

    assertThrows(
        CustomerNotFoundException.class,
        () -> service.place(orderFor(new CustomerId("cus-404")))
    );
}
```

Stub giúp test tập trung vào nhánh cần kiểm tra. Nó không nhất thiết phải hỗ trợ ghi dữ liệu hoặc nhiều trạng thái. Nếu test chỉ cần một phản hồi cố định, một stub nhỏ thường dễ đọc hơn một fake tổng quát.

### Stub mô phỏng lỗi có kiểm soát

Stub có thể trả lỗi hoặc ném exception để kiểm tra cách caller phản ứng:

```java
final class FailingPaymentGateway implements PaymentGateway {
    private final RuntimeException failure;

    FailingPaymentGateway(RuntimeException failure) {
        this.failure = failure;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        throw failure;
    }
}
```

Test có thể xác minh service không đánh dấu đơn là đã thanh toán khi gateway báo không sẵn sàng. Nếu hợp đồng phân biệt lỗi nghiệp vụ và lỗi hạ tầng, stub cần tạo đúng loại lỗi thay vì luôn ném `RuntimeException` chung.

## 5. Fake: implementation đơn giản có hành vi thực tế

Fake phù hợp khi test cần nhiều thao tác tương tác với cùng dependency, và việc duy trì một implementation đơn giản sẽ dễ hiểu hơn cấu hình nhiều stub riêng lẻ.

Ví dụ repository in-memory:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order.copy());
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id)).map(Order::copy);
    }
}
```

Fake này có thể lưu nhiều đơn, tìm theo ID và trả bản sao để caller không sửa trực tiếp trạng thái nội bộ. Nó phù hợp cho test nghiệp vụ cần lưu rồi đọc lại, nhưng không mô phỏng transaction, khóa đồng thời, constraint SQL hoặc durability của database.

Fake cần được giữ đơn giản. Nếu nó trở thành một database mini với query engine, transaction manager và concurrency model phức tạp, chi phí bảo trì có thể vượt lợi ích. Khi cần kiểm tra đặc tính của database thật, hãy dùng integration test với database phù hợp.

## 6. Chọn stub hay fake theo mục tiêu test

| Nhu cầu kiểm thử | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Cần một kết quả cụ thể cho một lời gọi | Stub | Cấu hình ngắn, dễ thấy tình huống |
| Cần mô phỏng nhiều lần lưu/đọc có trạng thái | Fake | Hành vi giống một implementation nhỏ |
| Cần tạo một lỗi hiếm hoặc timeout | Stub/fake có thể điều khiển lỗi | Test chủ động kích hoạt failure mode |
| Cần xác minh hợp đồng repository qua nhiều thao tác | Fake chạy contract test | Cùng quy tắc được kiểm tra trên nhiều implementation |
| Cần xác minh SQL, transaction hoặc index thật | Integration test với database | Fake không thể chứng minh đặc tính hạ tầng |
| Cần xác minh một side effect cụ thể được phát | Spy/mock hoặc fake ghi nhận sự kiện | Tương tác là kết quả cần kiểm tra |

Không có quy tắc rằng fake luôn tốt hơn stub. Chọn đối tượng nhỏ nhất diễn đạt rõ kịch bản và giữ đúng ngữ nghĩa mà test quan tâm.

## 7. Giữ test double cùng hợp đồng với dependency

Fake và implementation thật có thể dần lệch nhau khi hợp đồng thay đổi. Ví dụ, repository thật bắt đầu áp dụng quy tắc không cho ghi đè order đã xác nhận, nhưng fake vẫn cho phép `save()` thay thế mọi trạng thái. Unit test tiếp tục xanh trong khi production có thể từ chối thao tác.

Hãy xác định contract chung và chạy cùng bộ test trên các implementation:

```java
abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository createRepository();

    @Test
    void savedOrderCanBeReadBack() {
        OrderRepository repository = createRepository();
        Order order = sampleOrder();

        repository.save(order);

        assertEquals(order, repository.findById(order.id()).orElseThrow());
    }

    @Test
    void missingOrderReturnsEmpty() {
        OrderRepository repository = createRepository();

        assertTrue(repository.findById(new OrderId("missing")).isEmpty());
    }
}
```

Có thể tạo lớp test cụ thể cho `InMemoryOrderRepository` và adapter database thật. Cùng contract test giúp phát hiện khi fake hoặc implementation thật không còn giữ hợp đồng chung.

Không phải mọi đặc tính đều áp dụng cho mọi implementation. Ví dụ, fake in-memory không thể kiểm tra durability sau process restart. Hãy chia contract thành phần chung và các integration test riêng cho đặc tính chỉ thuộc implementation hạ tầng.

## 8. Chọn dữ liệu đại diện, không chỉ dữ liệu thuận tiện

Test double cần cung cấp dữ liệu đủ phong phú để kiểm tra các quyết định của component. Nếu mọi test đều dùng một order đơn giản với một dòng hàng, test có thể bỏ sót lỗi liên quan tới nhiều dòng, tiền tệ, trạng thái hoặc dữ liệu tùy chọn.

Một bộ dữ liệu đại diện nên bao gồm:

- Trường hợp bình thường và giá trị phổ biến.
- Biên hợp lệ: số lượng tối thiểu, tổng bằng 0 nếu được phép, collection rỗng.
- Trường hợp không có dữ liệu: không tìm thấy ID, không có kết quả.
- Dữ liệu có nhiều phần tử hoặc thứ tự quan trọng.
- Giá trị tùy chọn vắng mặt và giá trị khác biệt giữa null/empty nếu hợp đồng phân biệt.
- Dữ liệu không hợp lệ và lỗi miền tương ứng.
- Trạng thái trước/sau thao tác để kiểm tra transition.

Không nên tạo dữ liệu ngẫu nhiên thiếu kiểm soát cho test đơn vị. Dữ liệu nên dễ đọc, có tên hoặc factory mô tả mục đích, để người xem hiểu vì sao test đi vào nhánh đó.

## 9. Mô phỏng thời gian và trạng thái một cách xác định

Một fake có thể cần giữ trạng thái để mô phỏng repository, queue hoặc workflow. Test nên có khả năng thiết lập trạng thái ban đầu và quan sát trạng thái sau thao tác.

Ví dụ, fake inventory giữ số lượng tồn:

```java
final class InMemoryInventory implements InventoryGateway {
    private final Map<ProductId, Integer> stock = new HashMap<>();

    void setStock(ProductId product, int quantity) {
        stock.put(product, quantity);
    }

    @Override
    public ReservationResult reserve(ProductId product, int quantity) {
        int available = stock.getOrDefault(product, 0);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải lớn hơn 0");
        }
        if (available < quantity) {
            return ReservationResult.insufficientStock();
        }
        stock.put(product, available - quantity);
        return ReservationResult.reserved();
    }
}
```

Fake này có thể đại diện cho quy tắc cơ bản: không giữ số lượng vượt tồn và số lượng yêu cầu phải dương. Nhưng nếu production inventory hỗ trợ giữ hàng đồng thời giữa nhiều instance, fake đơn luồng chưa mô phỏng race condition. Cần test tích hợp hoặc concurrency test với implementation thật để xác minh bảo đảm đó.

Với logic phụ thuộc thời gian, inject `Clock` thay vì gọi trực tiếp `Instant.now()` trong code nghiệp vụ. Test có thể dùng `Clock.fixed(...)` để tạo kết quả xác định. Tương tự, inject scheduler hoặc abstraction thời gian nếu cần kiểm tra retry/backoff.

## 10. Không để fake che giấu lỗi hợp đồng

Một fake quá dễ dãi có thể khiến test xanh trong khi production từ chối dữ liệu hoặc có semantics khác.

Ví dụ, fake payment gateway luôn trả `Accepted` bất kể request:

```java
final class AlwaysAcceptingPaymentGateway implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        return PaymentResult.accepted("test-reference");
    }
}
```

Fake này hữu ích nếu test chỉ cần một payment thành công và validation đã được kiểm tra ở nơi khác. Nhưng nó không phù hợp để kiểm tra:

- Số tiền không hợp lệ.
- Loại tiền không được hỗ trợ.
- Giao dịch bị từ chối.
- Idempotency khi gửi lại request.
- Timeout sau khi provider có thể đã nhận giao dịch.

Nếu dùng fake này cho mọi test, các nhánh quan trọng sẽ không được kiểm tra. Hãy có stub/fake riêng cho các failure mode và contract test cho quy tắc đầu vào/kết quả.

Fake cũng không nên tự sửa input để làm cho test pass, tự tạo dữ liệu mặc định không có trong hợp đồng hoặc bỏ qua invariant mà implementation thật bắt buộc.

## 11. Tránh mock quá chi tiết implementation

Một test có thể mock từng lời gọi nội bộ theo đúng thứ tự:

```java
when(repository.findDraft(id)).thenReturn(draft);
when(pricing.calculate(draft)).thenReturn(total);
when(repository.save(any())).thenReturn(saved);
verify(repository).findDraft(id);
verify(pricing).calculate(draft);
verify(repository).save(any());
```

Một số tương tác cần kiểm tra, nhưng nếu test xác minh mọi lời gọi theo trình tự cứng, một refactor nội bộ có thể làm test thất bại dù kết quả và hợp đồng không thay đổi. Test đang khóa cách triển khai thay vì bảo vệ hành vi.

Ưu tiên kiểm tra kết quả quan sát được và invariant:

- Đơn được lưu với trạng thái đúng.
- Tổng tiền được tính theo chính sách.
- Gateway chỉ được gọi khi điều kiện nghiệp vụ hợp lệ.
- Không có side effect khi validation thất bại.

Chỉ xác minh tương tác khi tương tác đó chính là yêu cầu, ví dụ không được gọi payment gateway khi order không hợp lệ hoặc một event bắt buộc phải được publish sau khi transaction thành công. Tránh xác minh số lần gọi của method helper nội bộ không thuộc hợp đồng.

## 12. Stub và fake cho lỗi, timeout và retry

Để kiểm thử resilience, test double cần mô phỏng các kịch bản có thể xảy ra theo hợp đồng:

- Lỗi tạm thời rồi thành công.
- Lỗi liên tục đến khi hết retry budget.
- Timeout và kết quả chưa xác định.
- Lỗi nghiệp vụ không được retry.
- Phản hồi chậm nhưng vẫn nằm trong deadline.
- Kết quả đến muộn sau khi caller đã timeout.

Có thể tạo một fake theo chuỗi phản hồi:

```java
final class SequencedPaymentGateway implements PaymentGateway {
    private final Queue<Function<PaymentRequest, PaymentResult>> outcomes;
    private int calls;

    SequencedPaymentGateway(
        Queue<Function<PaymentRequest, PaymentResult>> outcomes
    ) {
        this.outcomes = new ArrayDeque<>(outcomes);
    }

    int calls() {
        return calls;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        calls++;
        Function<PaymentRequest, PaymentResult> outcome = outcomes.remove();
        return outcome.apply(request);
    }
}
```

Test có thể cấu hình lần đầu trả lỗi tạm thời, lần hai trả accepted; sau đó xác minh số lần gọi, idempotency key và trạng thái cuối. Với timeout thật ở HTTP client, fake này chưa đủ; cần stub server hoặc integration test để kiểm tra timeout socket và cancellation.

## 13. Giữ fidelity đúng phạm vi

Fidelity là mức độ test double phản ánh dependency thật. Một fake không cần giống hệt database hay payment provider, nhưng cần giống ở những quy tắc ảnh hưởng đến kết luận test.

| Đặc tính dependency | Fake/stub có thể mô phỏng? | Khi cần implementation thật |
|---|---|---|
| Mapping dữ liệu và kết quả nghiệp vụ | Có | Contract/integration test xác minh adapter |
| Trả lỗi theo loại đã định nghĩa | Có | Kiểm tra mapping status/exception thực tế |
| Lưu/đọc trạng thái đơn giản | Có, bằng in-memory fake | Transaction, index, durability và query semantics |
| Timeout logic của caller | Có thể dùng fake clock/future | Socket, DNS, TLS và client timeout thực tế |
| Concurrency trong một process | Có thể mô phỏng một phần | Lock, isolation và race condition của hạ tầng thật |
| Exactly-once side effect | Không nên giả định fake chứng minh được | Kiểm thử tích hợp với idempotency/storage thực |
| Retry policy của service | Có | Kiểm tra adapter/network retry nếu SDK có retry riêng |

Hãy dùng test double để kiểm tra logic của caller, rồi dùng integration/contract test để kiểm tra ranh giới với implementation thật. Không dùng một fake đơn giản làm bằng chứng cho mọi đặc tính của hệ thống production.

## 14. Một bộ contract test dùng chung cho fake và adapter thật

Nếu có nhiều implementation của cùng port, có thể tạo contract test chạy với mỗi implementation. Ví dụ, `CustomerRepository` có in-memory fake và database adapter.

Contract test có thể xác minh:

- Lưu rồi đọc trả cùng dữ liệu nghiệp vụ.
- ID không tồn tại trả absence theo hợp đồng.
- Quy tắc unique hoặc conflict được biểu diễn đúng.
- Dữ liệu trả về không cho caller sửa trạng thái nội bộ ngoài ý muốn.
- Thứ tự hoặc tính nhất quán được giữ nếu contract đã cam kết.

Không đưa vào contract chung những đặc tính chỉ có ở database, như transaction isolation cụ thể hoặc durability qua restart. Những đặc tính đó cần test riêng cho adapter database.

Một cách tổ chức test:

```java
abstract class CustomerRepositoryContractTest {
    protected abstract CustomerRepository createRepository();

    @Test
    void savesAndFindsCustomerById() {
        CustomerRepository repository = createRepository();
        Customer customer = customer("cus-18");

        repository.save(customer);

        assertEquals(customer, repository.findById(customer.id()).orElseThrow());
    }

    @Test
    void returnsEmptyForUnknownId() {
        CustomerRepository repository = createRepository();

        assertTrue(repository.findById(new CustomerId("unknown")).isEmpty());
    }
}
```

Lớp test cụ thể tạo fake hoặc repository thật trong container kiểm thử. Nhờ vậy, fake không âm thầm lệch khỏi hợp đồng khi adapter production thay đổi.

## 15. Tổ chức test theo ranh giới cộng tác

Khi test một use case, hãy quyết định dependency nào cần thay và dependency nào cần chạy thật:

- **Unit test:** thay tất cả dependency ngoài phạm vi bằng fake/stub; tập trung vào logic của use case.
- **Component test:** chạy component cùng một số adapter hoặc fake server để kiểm tra wiring và mapping.
- **Integration test:** dùng database/broker/client thật trong môi trường kiểm soát để kiểm tra đặc tính hạ tầng.
- **Contract test:** chạy cùng bộ kiểm tra trên các implementation để xác minh hợp đồng chung.

Không cần dùng fake cho mọi thứ. Nếu một adapter đơn giản có thể chạy nhanh với database test container và đặc tính transaction là điều đang kiểm tra, dùng hạ tầng thật có thể cho bằng chứng tốt hơn. Ngược lại, không cần khởi động cả hệ thống để kiểm tra một nhánh validation trong service.

## 16. Quản lý trạng thái của fake

Fake có trạng thái cần được reset hoặc tạo mới cho từng test. Nếu dùng chung instance giữa các test, dữ liệu từ test trước có thể ảnh hưởng test sau và tạo kết quả phụ thuộc thứ tự chạy.

Thực hành tốt:

- Tạo fake mới trong mỗi test hoặc fixture độc lập.
- Cung cấp method setup có tên rõ như `givenCustomer(...)`, `setStock(...)`.
- Không để test truy cập trực tiếp map/list nội bộ của fake.
- Cung cấp query nhỏ để xác minh trạng thái quan sát được qua hợp đồng.
- Dọn queue, clock, scheduler và recorded calls giữa các kịch bản.
- Tránh static mutable fake dùng chung trong toàn bộ test suite.

Nếu fake cần nhiều method chỉ để test thiết lập trạng thái, hãy cân nhắc builder/test fixture hoặc factory tạo trạng thái ban đầu. Đừng mở rộng API production chỉ để phục vụ một fake; test helper có thể có API riêng.

## 17. Tránh fake trở thành một implementation thứ hai cần bảo trì

Một fake phức tạp có thể dần trở thành sản phẩm riêng: có nhiều tùy chọn, cấu hình, trạng thái và logic riêng. Khi đó, test double có nguy cơ chứa bug giống hoặc khác production, nhưng không có bộ test tương xứng.

Giữ fake nhỏ bằng cách:

- Chỉ triển khai những thao tác cần thiết cho contract test và unit test.
- Không mô phỏng chi tiết SQL, network protocol hoặc thread scheduling nếu test không cần.
- Không thêm behavior không có trong hợp đồng.
- Dùng stub riêng cho tình huống đặc biệt thay vì thêm hàng chục cờ vào fake chung.
- Chạy contract test chung trên fake và adapter thật.
- Đánh dấu rõ những đặc tính fake không mô phỏng để tránh người khác suy luận quá mức.

Nếu nhiều test cần một fake lớn, có thể chia theo port/capability hoặc dùng thư viện test support có chủ sở hữu rõ. Đừng để một fake toàn cục biết mọi service trong ứng dụng.

## 18. Ví dụ tổng hợp: test use case đặt hàng

Use case cần kiểm tra khách hàng hợp lệ, lưu đơn và thu tiền. Có thể dùng stub customer, fake repository và stub payment gateway:

```java
@Test
void savesOrderAfterPaymentIsAccepted() {
    Customer customer = customer("cus-18");
    CustomerRepository customers = new CustomerRepositoryStub(
        Map.of(customer.id(), customer)
    );
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    PaymentGateway payments = new PaymentGatewayStub(
        PaymentResult.accepted("pay-901")
    );

    PlaceOrder useCase = new PlaceOrder(customers, orders, payments);

    OrderReceipt receipt = useCase.execute(validOrderRequest(customer.id()));

    Order saved = orders.findById(receipt.orderId()).orElseThrow();
    assertEquals(OrderStatus.CONFIRMED, saved.status());
    assertEquals("pay-901", saved.paymentReference());
}
```

Test này xác minh kết quả nghiệp vụ quan sát được. Stub payment đại diện cho một giao dịch được chấp nhận theo hợp đồng; fake repository lưu và đọc trạng thái đơn. Các test khác cần kiểm tra payment bị từ chối, khách hàng không tồn tại, lỗi tạm thời và timeout.

Không nên suy luận rằng database production sẽ có đúng semantics chỉ vì in-memory fake hoạt động. Adapter database cần contract/integration test riêng để xác minh mapping, transaction và constraint.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Stub trả kết quả bất kỳ không theo hợp đồng | Test xanh với trạng thái không thể xảy ra | Tạo fixture hợp lệ và mô phỏng đúng lỗi/kết quả |
| Fake bỏ qua invariant | Logic caller được kiểm thử trên hành vi khác production | Giữ các quy tắc caller dựa vào; chạy contract test |
| Dùng mock cho mọi lời gọi nội bộ | Test gắn chặt vào cách triển khai | Ưu tiên kết quả và invariant; mock tương tác có ý nghĩa |
| Dùng fake để chứng minh transaction/database behavior | Test không kiểm tra hạ tầng thật | Bổ sung integration test |
| Chia sẻ fake mutable giữa test | Test phụ thuộc thứ tự và dữ liệu cũ | Tạo instance mới hoặc reset có kiểm soát |
| Fake quá phức tạp | Tăng chi phí bảo trì và bug trong test support | Giữ fake tối thiểu; dùng stub cho trường hợp riêng |
| Không kiểm tra fake với contract chung | Fake dần lệch implementation thật | Chạy cùng contract suite trên các implementation |
| Dùng dữ liệu quá đơn giản | Bỏ sót biên và trạng thái đặc biệt | Chọn fixture đại diện theo hợp đồng |

## 20. Quy trình tạo fake hoặc stub có ngữ nghĩa đại diện

Khi viết test cho một component có dependency, hãy thực hiện:

1. **Đọc hợp đồng dependency.** Liệt kê input, output, lỗi, side effect, trạng thái và các invariant caller dựa vào.
2. **Xác định mục tiêu test.** Test cần một phản hồi cụ thể, một implementation có trạng thái hay một tương tác được ghi nhận?
3. **Chọn test double tối thiểu.** Dùng stub cho phản hồi định trước; dùng fake khi cần hành vi nhiều bước; chỉ dùng mock/spy khi tương tác là điều cần xác minh.
4. **Tạo dữ liệu đại diện.** Bao gồm trường hợp bình thường, biên, absence, lỗi và trạng thái có ý nghĩa.
5. **Giữ semantics quan trọng.** Không bỏ qua validation, invariant, quy tắc cập nhật hoặc loại lỗi mà caller dựa vào.
6. **Viết test qua abstraction.** Component nhận fake/stub qua constructor hoặc port; test không phụ thuộc vào class cụ thể ngoài hợp đồng.
7. **Kiểm tra trạng thái và side effect.** Xác minh kết quả, dữ liệu được lưu, số lần gọi có ý nghĩa và không có tác dụng phụ sai.
8. **Chạy contract test chung.** So sánh fake với adapter/implementation thật trong phạm vi hợp đồng chung.
9. **Bổ sung integration test cho phần fake không mô phỏng.** Transaction, concurrency, protocol, durability và timeout mạng cần bằng chứng từ hạ tầng phù hợp.
10. **Giữ test double nhỏ và độc lập.** Reset trạng thái, tránh sleep/clock thực không kiểm soát và ghi rõ giới hạn fidelity.

## Ghi nhớ

Fake và stub thay dependency để kiểm thử component nhanh, xác định và không tạo side effect từ hạ tầng thật. Stub cung cấp phản hồi định trước; fake là implementation đơn giản có hành vi, chẳng hạn repository in-memory. Chúng chỉ tạo bằng chứng đáng tin khi giữ đúng ngữ nghĩa mà caller dựa vào: dữ liệu, kết quả, lỗi, trạng thái và invariant. Chọn test double nhỏ nhất phù hợp với mục tiêu; không dùng mock để khóa mọi chi tiết nội bộ và không dùng fake để khẳng định đặc tính chỉ database hoặc network thật mới có. Contract test giúp fake và adapter giữ cùng hợp đồng, còn integration test xác minh transaction, concurrency, protocol và durability. Một test double đại diện tốt giúp kiểm thử ranh giới cộng tác mà không tạo cảm giác an toàn giả.
