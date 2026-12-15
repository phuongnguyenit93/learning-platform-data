# Đối tượng thay thế (test double) là gì và khi nào cần dùng

Một unit test thường cần kiểm tra một thành phần trong khi thành phần đó phụ thuộc vào cơ sở dữ liệu, cổng thanh toán, dịch vụ gửi thư, đồng hồ hệ thống hoặc một dịch vụ khác. Nếu mỗi lần chạy test đều gọi các hệ thống thật, test có thể chậm, khó lặp lại và thất bại vì nguyên nhân nằm ngoài hành vi đang kiểm tra. Đối tượng thay thế (test double) giúp kiểm soát những phụ thuộc này trong môi trường test.

Test double là một đối tượng được dùng thay cho phụ thuộc thật để tạo phản hồi xác định, lưu lại tương tác hoặc cung cấp một phiên bản đơn giản có thể chạy được. Nhờ đó, test có thể tập trung vào hành vi của thành phần đang kiểm tra (System Under Test – SUT). Tuy nhiên, test double cần được dùng có mục đích: thay thế quá nhiều thành phần có thể khiến test chỉ xác nhận các giả định do chính người viết test đặt ra.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Đối tượng thay thế**. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh và thay đổi mã an toàn.

## 1. Test double là gì?

Trong một test, SUT là thành phần mà ta muốn xác nhận hành vi. Các đối tượng mà SUT cộng tác được gọi là phụ thuộc (collaborators). Test double đứng vào vị trí một hoặc nhiều phụ thuộc để test điều khiển được điều kiện và quan sát kết quả.

Ví dụ, `CheckoutService` có thể gọi `PaymentGateway` để thu tiền và `OrderRepository` để lưu đơn. Khi kiểm tra quy tắc “cổng thanh toán từ chối thì đơn không được đánh dấu đã thanh toán”, ta không nhất thiết cần gọi cổng thanh toán thật. Một test double có thể trả về kết quả từ chối theo yêu cầu để test kiểm tra trạng thái đơn.

Test double thường được tạo bằng một lớp đơn giản do nhóm viết, một thư viện mocking hoặc một fake có sẵn trong test support. Nó có thể thay thế phụ thuộc ở ranh giới như:

- Hệ thống bên ngoài: cổng thanh toán, API đối tác, dịch vụ gửi SMS hoặc email.
- Hạ tầng: cơ sở dữ liệu, hàng đợi thông điệp, hệ thống tệp.
- Nguồn không xác định: đồng hồ, bộ sinh số ngẫu nhiên, UUID hoặc dữ liệu môi trường.
- Thành phần chậm hoặc khó dựng: một dịch vụ tính toán nặng hoặc một adapter cần nhiều cấu hình.

Mục tiêu là tạo điều kiện kiểm thử có thể kiểm soát, chứ không phải mô phỏng toàn bộ hệ thống thật. Một test double tốt có phạm vi nhỏ, phản ánh đúng hợp đồng mà SUT cần và giúp test đọc được ý định.

## 2. Vì sao cần dùng test double?

Test double hữu ích khi phụ thuộc thật làm cho test khó chạy nhanh, khó lặp lại hoặc khó tạo tình huống cần kiểm tra.

### Kiểm soát phản hồi của phụ thuộc

Ta có thể yêu cầu một cổng thanh toán trả về thành công, từ chối hoặc timeout mà không cần tạo giao dịch thật. Điều này giúp kiểm tra từng nhánh xử lý, kể cả lỗi hiếm khi xảy ra.

### Tăng tốc độ phản hồi

Một unit test dùng đối tượng trong bộ nhớ thường chạy nhanh hơn test phải khởi động cơ sở dữ liệu, gọi mạng hoặc chờ dịch vụ ngoài. Phản hồi nhanh giúp vòng Red–Green–Refactor ngắn và khuyến khích chạy test thường xuyên.

### Làm test ổn định và lặp lại

Kết quả không còn phụ thuộc vào mạng, dữ liệu dùng chung hoặc trạng thái của hệ thống bên ngoài. Với thời gian, ngẫu nhiên và cấu hình môi trường, ta có thể cung cấp giá trị cố định.

### Kiểm tra tương tác tại ranh giới

Một số hành vi được thể hiện qua tương tác, ví dụ yêu cầu gửi thanh toán phải được gửi đúng số tiền, hoặc không được gửi khi giỏ hàng không hợp lệ. Test double có thể ghi nhận và cho phép xác minh tương tác đó.

### Cô lập trách nhiệm của SUT

Khi test thay thế phụ thuộc ngoài, lỗi trong test thường dễ quy về logic của SUT hơn. Nếu test gọi nhiều hệ thống thật cùng lúc, một lỗi mạng có thể che khuất hành vi cần kiểm tra.

Test double không thay thế mọi kiểm thử với hệ thống thật. Nó xác nhận cách SUT phản ứng với hợp đồng giả lập. Integration test vẫn cần để kiểm tra adapter, cấu hình, ánh xạ dữ liệu và giao tiếp giữa các thành phần thật.

## 3. Năm loại test double thường gặp

Các thuật ngữ dưới đây thường được dùng trong phân loại test double của Gerard Meszaros. Trong thực tế, ranh giới giữa chúng đôi khi thay đổi theo thư viện hoặc cách nhóm sử dụng; hãy chú ý mục đích của đối tượng trong test.

| Loại | Vai trò | Ví dụ sử dụng |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng không được test sử dụng trong tình huống đó | Một context không liên quan đến hành vi đang kiểm tra |
| Stub | Trả về dữ liệu hoặc phản hồi được định trước | Cổng thanh toán luôn trả về `approved` |
| Fake | Cài đặt đơn giản nhưng hoạt động được | Repository lưu đơn trong bộ nhớ |
| Spy | Ghi nhận lời gọi hoặc dữ liệu được truyền vào để kiểm tra sau | Bộ ghi nhận thông báo đã gửi |
| Mock | Được cấu hình kỳ vọng về tương tác và xác minh các kỳ vọng đó | Xác nhận cổng thanh toán được gọi đúng một lần với số tiền đúng |

### Dummy – đối tượng không được sử dụng

Dummy chỉ tồn tại để thỏa mãn chữ ký phương thức hoặc constructor. Test không quan tâm đến hành vi của nó và đường chạy đang kiểm tra không gọi đến nó.

```java
record RequestContext(String traceId) {}

@Test
void createsDraft_whenCartIsValid() {
    RequestContext unusedContext = new RequestContext("test-trace");

    Order order = orderService.createDraft(validCart(), unusedContext);

    assertEquals(OrderStatus.DRAFT, order.status());
}
```

Trong ví dụ, `unusedContext` chỉ là dummy nếu `createDraft` không đọc hoặc sử dụng context trong đường chạy này. Nếu SUT kiểm tra `traceId` hoặc ghi log dựa trên nó, đối tượng đó đã tham gia vào hành vi và không còn là dummy thuần túy.

Dummy không nên chứa logic hoặc trạng thái phức tạp. Nếu cần phản hồi, hãy dùng stub; nếu cần ghi nhận lời gọi, hãy dùng spy hoặc mock.

### Stub – cung cấp phản hồi cố định

Stub trả về giá trị đã định trước để test kiểm tra cách SUT xử lý kết quả. Stub thường không xác minh rằng một phương thức đã được gọi; trọng tâm là đầu ra hoặc trạng thái của SUT.

```java
interface PaymentGateway {
    PaymentResult charge(long amountInVnd);
}

record PaymentResult(boolean approved) {
    static PaymentResult approvedResult() {
        return new PaymentResult(true);
    }

    static PaymentResult declinedResult() {
        return new PaymentResult(false);
    }
}

@Test
void marksOrderAsPaid_whenPaymentIsApproved() {
    PaymentGateway approvedGateway = amount -> PaymentResult.approvedResult();
    CheckoutService service = new CheckoutService(approvedGateway, new InMemoryOrderRepository());

    Order order = service.checkout(100_000);

    assertEquals(OrderStatus.PAID, order.status());
}
```

Lambda trong ví dụ là một stub vì nó luôn trả về phản hồi thành công. Test không cần kết nối nhà cung cấp thanh toán. Có thể tạo stub khác trả về `declinedResult()` để kiểm tra nhánh từ chối.

Stub cũng có thể trả về dữ liệu khác nhau theo tham số. Ví dụ, `InventoryGateway` có thể trả về tồn kho 10 cho SKU A và 0 cho SKU B. Hãy giữ logic stub đơn giản; nếu nó bắt đầu chứa nhiều quy tắc nghiệp vụ, có thể bạn đang xây dựng một implementation khác thay vì một test double.

### Fake – phiên bản đơn giản có thể chạy

Fake có hành vi thực tế nhưng đơn giản hơn implementation production. Một repository trong bộ nhớ là ví dụ phổ biến:

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Fake này lưu đơn trong `Map` thay vì cơ sở dữ liệu. Nó cho phép test kiểm tra việc lưu và truy vấn mà không cần cài đặt database. Tuy nhiên, nó không kiểm tra được SQL, transaction, index, mapping hoặc hành vi đồng thời của database thật.

Fake phù hợp khi test cần một phụ thuộc có nhiều hành vi liên quan hoặc cần lưu trạng thái qua nhiều lời gọi. Hãy giữ fake nhỏ và tuân theo hợp đồng của interface. Nếu fake ngày càng phức tạp, có nhiều nhánh hoặc bắt đầu mô phỏng cả hạ tầng, hãy cân nhắc dùng một hệ thống thử nghiệm thật ở tầng integration test.

### Spy – ghi nhận lời gọi

Spy lưu lại thông tin về các tương tác để test có thể kiểm tra sau khi hành động diễn ra. Có thể tự viết spy đơn giản:

```java
interface NotificationGateway {
    void sendOrderConfirmation(String email, String orderId);
}

final class RecordingNotificationGateway implements NotificationGateway {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendOrderConfirmation(String email, String orderId) {
        recipients.add(email);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

Test có thể xác nhận thông báo được gửi đến địa chỉ phù hợp:

```java
@Test
void sendsConfirmationToCustomer_whenOrderIsCreated() {
    RecordingNotificationGateway notifications = new RecordingNotificationGateway();
    OrderService service = new OrderService(repository, notifications);

    service.createOrder(customerWithEmail("lan@example.com"), validCart());

    assertEquals(List.of("lan@example.com"), notifications.recipients());
}
```

Spy thích hợp khi tương tác là một phần của hành vi cần quan sát. Đừng ghi lại mọi lời gọi nội bộ. Ví dụ, test thường không cần biết SUT gọi helper nào trước helper nào nếu thứ tự đó không thuộc hợp đồng.

### Mock – xác minh kỳ vọng tương tác

Mock cho phép khai báo trước tương tác được mong đợi, rồi xác minh rằng SUT đã thực hiện đúng tương tác đó. Các thư viện như Mockito hỗ trợ tạo mock, định nghĩa phản hồi và xác minh lời gọi.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Test
    void requestsPaymentWithOrderTotal_whenCheckoutStarts() {
        when(paymentGateway.charge(100_000))
                .thenReturn(PaymentResult.approvedResult());
        CheckoutService service = new CheckoutService(paymentGateway, orderRepository);

        service.checkout(100_000);

        verify(paymentGateway).charge(100_000);
    }
}
```

Ví dụ này vừa cấu hình mock để trả kết quả đã định trước (vai trò stub), vừa xác minh lời gọi `charge` với số tiền đúng (vai trò mock). Đây là cách dùng phổ biến trong Mockito. Một đối tượng có thể đảm nhận nhiều vai trò test double tùy cách cấu hình.

Chỉ xác minh tương tác khi nó có ý nghĩa đối với hợp đồng. Nếu điều cần biết là đơn có trạng thái `PAID`, hãy ưu tiên assertion trên trạng thái. Không nên xác minh từng lời gọi repository hoặc helper chỉ để khóa chặt cách cài đặt hiện tại; điều đó khiến test dễ hỏng khi refactor dù hành vi không đổi.

## 4. Phân biệt stub, spy và mock trong cách sử dụng

Ba loại này thường dễ bị nhầm vì thư viện mocking có thể tạo tất cả chúng. Hãy phân biệt theo câu hỏi test muốn trả lời:

| Câu hỏi của test | Loại phù hợp | Trọng tâm |
|---|---|---|
| “Phụ thuộc trả về kết quả nào?” | Stub | Điều khiển đầu vào của SUT |
| “Phụ thuộc đã được gọi với dữ liệu nào?” | Spy | Ghi nhận tương tác để assertion sau |
| “SUT có thực hiện tương tác bắt buộc không?” | Mock | Thiết lập và xác minh kỳ vọng |
| “Tôi cần một phiên bản đơn giản vẫn lưu và truy vấn được dữ liệu?” | Fake | Hành vi có thể chạy với trạng thái đơn giản |

Một stub không nhất thiết biết nó đã được gọi bao nhiêu lần. Một mock thường có kỳ vọng rõ về số lần gọi hoặc đối số. Spy thường ghi nhận sự kiện đã xảy ra để test tự kiểm tra. Các framework có thể đặt tên khác nhau, nên hãy đọc ý nghĩa hành vi thay vì chỉ dựa vào tên annotation hoặc lớp.

## 5. Khi nào nên dùng test double?

Không phải phụ thuộc nào cũng cần thay thế. Hãy cân nhắc dùng test double khi một hoặc nhiều điều kiện sau đúng:

### Phụ thuộc nằm ngoài quyền kiểm soát của test

Ví dụ, API bên thứ ba có thể thay đổi, bị giới hạn tốc độ hoặc không khả dụng. Stub cho phép test logic xử lý phản hồi mà không phụ thuộc trạng thái dịch vụ thật.

### Cần kiểm tra lỗi khó tái tạo

Timeout, mất kết nối, từ chối thanh toán, phản hồi không hợp lệ hoặc lỗi ghi dữ liệu có thể khó tạo có kiểm soát ở hệ thống thật. Stub có thể cung cấp chính xác tình huống đó.

### Phụ thuộc chậm hoặc tốn tài nguyên

Nếu unit test phải khởi động container, database hoặc dịch vụ lớn chỉ để kiểm tra một quy tắc nhỏ, hãy xem xét thay thế phụ thuộc ở ranh giới. Giữ integration test riêng để kiểm tra phần tích hợp thật.

### Cần xác minh tương tác bên ngoài

Nếu hợp đồng yêu cầu phát thông điệp, gửi yêu cầu thanh toán hoặc không gọi dịch vụ khi đầu vào không hợp lệ, spy hoặc mock có thể giúp xác minh hành vi tại ranh giới.

### Phụ thuộc tạo kết quả không xác định

Đồng hồ thật, số ngẫu nhiên hoặc ID sinh ngẫu nhiên có thể làm test khó lặp lại. Truyền `Clock`, `Random` hoặc một interface sinh ID vào SUT giúp test cung cấp giá trị cố định.

Ví dụ với đồng hồ Java:

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
);
PasswordResetService service = new PasswordResetService(repository, fixedClock);
```

Test có thể xác nhận thời hạn token dựa trên thời điểm cố định thay vì phụ thuộc thời gian thực lúc chạy. Trong production, ứng dụng truyền `Clock.systemUTC()` hoặc đồng hồ phù hợp với quy tắc múi giờ của hệ thống.

## 6. Khi nào không nên dùng test double?

Dùng test double không đúng chỗ có thể làm giảm giá trị của test. Hãy cân nhắc giữ phụ thuộc thật trong các trường hợp sau:

- **Đối tượng đơn giản, thuần túy:** value object, phép tính nhỏ hoặc collection trong bộ nhớ thường dễ dùng trực tiếp và không cần mock.
- **Hành vi chính là điều cần kiểm tra:** nếu test nhằm xác nhận SQL, transaction, serialization hoặc cấu hình adapter, thay thành phần thật bằng mock sẽ loại bỏ chính phần cần kiểm tra.
- **Mock chỉ lặp lại dữ liệu của SUT:** nếu mock được cấu hình để trả đúng một giá trị rồi test chỉ xác nhận giá trị đó, test có thể không kiểm tra được logic đáng kể.
- **Test trở nên gắn chặt với implementation:** xác minh quá nhiều lời gọi nội bộ, thứ tự gọi không thuộc hợp đồng hoặc phương thức private khiến refactor khó khăn.
- **Fake quá phức tạp:** một fake mô phỏng nhiều quy tắc của database hoặc nhà cung cấp bên ngoài có thể có lỗi riêng và tạo cảm giác an toàn sai.

Một nguyên tắc hữu ích là dùng đối tượng thật cho các phụ thuộc rẻ, xác định và dễ dựng; dùng fake khi cần hành vi đơn giản có trạng thái; dùng stub hoặc mock khi cần kiểm soát phản hồi hoặc xác minh tương tác ở ranh giới.

## 7. Cung cấp phụ thuộc để có thể thay thế trong test

Để dùng test double, SUT cần có một điểm cho phép thay thế phụ thuộc. Dependency injection (DI) là cách cung cấp phụ thuộc từ bên ngoài thay vì để SUT tự tạo tất cả các đối tượng cần thiết.

Với phụ thuộc bắt buộc, constructor injection thường thể hiện hợp đồng rõ ràng:

```java
final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    CheckoutService(PaymentGateway paymentGateway,
                    OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    Order checkout(long amountInVnd) {
        if (amountInVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        Order order = new Order(amountInVnd);
        PaymentResult result = paymentGateway.charge(amountInVnd);
        if (result.approved()) {
            order.markPaid();
        } else {
            order.markPaymentDeclined();
        }
        orderRepository.save(order);
        return order;
    }
}
```

Trong production, constructor nhận adapter thanh toán và repository thật. Trong unit test, nó nhận stub, fake hoặc mock. Cả hai dùng chung interface nên SUT không cần biết đối tượng được cung cấp là thật hay giả.

Không nên tạo interface cho mọi lớp chỉ để có thể mock. Tạo abstraction ở ranh giới có ý nghĩa: nơi có thể thay đổi implementation, giao tiếp với hạ tầng hoặc cần cô lập trong test. Với một lớp giá trị đơn giản không có phụ thuộc bên ngoài, dùng trực tiếp thường rõ hơn.

## 8. Ví dụ đầy đủ: kiểm tra kết quả thanh toán bằng stub và fake

Giả sử `CheckoutService` nhận `PaymentGateway` và `OrderRepository`. Ta muốn kiểm tra rằng khi thanh toán bị từ chối, đơn được lưu với trạng thái `PAYMENT_DECLINED`.

Trong test, có thể dùng stub cho cổng thanh toán và fake cho repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> savedOrders = new ArrayList<>();

    @Override
    public void save(Order order) {
        savedOrders.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(savedOrders);
    }
}

class CheckoutServiceTest {
    @Test
    void savesDeclinedOrder_whenPaymentIsRejected() {
        PaymentGateway declinedGateway = amount -> PaymentResult.declinedResult();
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        CheckoutService service = new CheckoutService(declinedGateway, repository);

        Order returnedOrder = service.checkout(100_000);

        assertEquals(OrderStatus.PAYMENT_DECLINED, returnedOrder.status());
        assertEquals(1, repository.savedOrders().size());
        assertEquals(OrderStatus.PAYMENT_DECLINED,
                repository.savedOrders().get(0).status());
    }
}
```

Stub luôn trả về từ chối; fake lưu các đơn được gửi đến. Test xác nhận trạng thái của đối tượng trả về và trạng thái đã được lưu. Test không cần kết nối cổng thanh toán hoặc database thật.

Nếu cần kiểm tra thêm rằng SUT không gửi thanh toán khi số tiền không hợp lệ, có thể dùng mock hoặc spy để xác minh `charge` không được gọi. Nhưng trước hết hãy kiểm tra xem điều đó có thuộc hợp đồng của `CheckoutService` không. Nếu hành vi quan trọng chỉ là ném `IllegalArgumentException`, assertion ngoại lệ có thể đã đủ; không cần xác minh mọi tương tác phụ.

## 9. Kết hợp test double với trường hợp biên và lỗi

Test double đặc biệt hữu ích để kiểm tra các nhánh ít xuất hiện trong môi trường bình thường. Ví dụ với cổng thanh toán:

| Phản hồi phụ thuộc | Hành vi của SUT cần xác nhận |
|---|---|
| Duyệt thanh toán | Đơn chuyển sang `PAID` |
| Từ chối thanh toán | Đơn chuyển sang trạng thái từ chối hoặc giữ trạng thái theo hợp đồng |
| Timeout | Xử lý theo chính sách timeout đã xác nhận; không tự suy ra giao dịch chắc chắn thất bại |
| Lỗi kết nối | Trả lỗi hoặc retry theo chính sách đã được quy định |
| Phản hồi không hợp lệ | Không đánh dấu đơn đã thanh toán nếu chưa có xác nhận hợp lệ |
| Phản hồi lặp | Không tạo tác dụng phụ trùng lặp nếu hợp đồng yêu cầu idempotency |

Các quy tắc như retry bao nhiêu lần, thời gian chờ, trạng thái trung gian hoặc cách xử lý giao dịch chưa rõ kết quả phải đến từ yêu cầu đã xác nhận. Không tự đặt số lần retry chỉ vì test double có thể mô phỏng timeout.

Khi dùng stub cho một trường hợp lỗi, hãy xác nhận cả kết quả quan sát được lẫn những tác dụng phụ quan trọng. Ví dụ, nếu thanh toán bị từ chối, đơn có thể được lưu ở trạng thái phù hợp; nếu timeout, hệ thống có thể cần lưu trạng thái chờ xác minh thay vì đánh dấu thất bại ngay. Expected phải dựa trên hợp đồng nghiệp vụ và tích hợp.

## 10. Bảo đảm test double phản ánh hợp đồng thật

Một rủi ro lớn là fake hoặc stub có hành vi khác implementation production. Unit test dùng double có thể đạt nhưng hệ thống thật vẫn lỗi khi tích hợp. Để giảm rủi ro:

- **Dựa trên cùng interface:** test double và adapter thật nên tuân theo cùng hợp đồng về tham số, kết quả, lỗi và trạng thái.
- **Giữ double đơn giản:** chỉ cài đặt phần hành vi mà test cần; không tạo một bản sao phức tạp của hệ thống ngoài.
- **Dùng contract test khi phù hợp:** chạy cùng bộ kiểm tra hợp đồng trên fake và adapter thật để xác nhận chúng đáp ứng các quy tắc chung.
- **Có integration test:** kiểm tra giao tiếp thật với database, broker hoặc API trong môi trường thử nghiệm được kiểm soát.
- **Kiểm tra giả định về lỗi:** timeout, retry và tính idempotent cần được xác nhận ở ranh giới thật, không chỉ dựa trên stub.
- **Cập nhật khi hợp đồng đổi:** khi interface hoặc quy tắc tích hợp thay đổi, xem lại cả double và test đang sử dụng nó.

Ví dụ, nếu `InMemoryOrderRepository` lưu đối tượng theo ID nhưng database thật có ràng buộc duy nhất hoặc transaction, fake cần không tạo cảm giác rằng các hành vi đó đã được kiểm tra. Ghi rõ giới hạn của fake và để integration test xác nhận phần database.

## 11. Các lỗi thường gặp khi dùng test double

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Mock mọi phụ thuộc dù chúng đơn giản | Test dài và khó hiểu, tăng chi phí bảo trì | Dùng đối tượng thật cho value object và logic thuần túy |
| Xác minh mọi lời gọi nội bộ | Test hỏng khi refactor mà hành vi không đổi | Chỉ xác minh tương tác thuộc hợp đồng |
| Stub trả dữ liệu không thực tế | Test xanh trong điều kiện không thể xảy ra | Đối chiếu phản hồi với hợp đồng và dữ liệu thật |
| Fake mô phỏng quá nhiều hạ tầng | Fake có lỗi riêng và khó đồng bộ | Giữ fake tối thiểu, bổ sung integration test |
| Chia sẻ double có trạng thái giữa các test | Test phụ thuộc thứ tự chạy | Tạo double mới hoặc reset trạng thái cho từng test |
| Dùng mock để thay integration test | Không phát hiện lỗi mapping, cấu hình hoặc giao thức | Kiểm tra ranh giới bằng adapter và hạ tầng thật |
| Dùng spy để quan sát chi tiết private | Test phụ thuộc implementation | Quan sát kết quả và tương tác công khai |
| Đặt chính sách lỗi chưa xác nhận vào stub | Test bảo vệ một giả định nghiệp vụ | Làm rõ yêu cầu trước khi chốt expected |

## 12. Quy trình chọn và sử dụng test double

Khi viết một test mới, có thể đi theo các bước sau:

1. **Xác định SUT:** thành phần hoặc hành vi nào đang được kiểm tra?
2. **Liệt kê phụ thuộc:** phụ thuộc nào ảnh hưởng đến kết quả hoặc tạo tác dụng phụ?
3. **Quyết định phạm vi:** phụ thuộc nào có thể dùng thật, phụ thuộc nào cần thay thế để test nhanh và xác định?
4. **Chọn loại double:** dummy, stub, fake, spy hay mock dựa trên mục đích kiểm tra.
5. **Cung cấp qua ranh giới rõ ràng:** ưu tiên constructor injection cho phụ thuộc bắt buộc.
6. **Viết test theo hành vi:** đặt điều kiện, gọi SUT và kiểm tra kết quả hoặc tương tác có ý nghĩa.
7. **Chạy độc lập:** bảo đảm test không dựa vào trạng thái do test khác tạo ra.
8. **Bổ sung kiểm tra tích hợp:** xác nhận adapter thật tuân theo hợp đồng mà double đang mô phỏng.

Trong TDD, test double có thể được đưa vào ngay bước Red để mô tả một tình huống cụ thể. Ở bước Green, viết mã tối thiểu để test đạt. Ở bước Refactor, xem lại ranh giới phụ thuộc và đơn giản hóa double nếu chúng đang phản ánh quá nhiều chi tiết nội bộ.

## 13. Checklist trước khi chấp nhận test double

- [ ] Đã xác định rõ SUT và phụ thuộc đang được thay thế.
- [ ] Có lý do cụ thể để dùng double: tốc độ, tính xác định, kiểm soát lỗi hoặc xác minh tương tác.
- [ ] Loại double được chọn phù hợp với mục tiêu: dummy, stub, fake, spy hoặc mock.
- [ ] Double chỉ mô phỏng phần hợp đồng mà test cần và không chứa logic nghiệp vụ phức tạp không cần thiết.
- [ ] Phản hồi và dữ liệu của double phản ánh một tình huống hợp lệ theo yêu cầu.
- [ ] Test kiểm tra hành vi quan sát được, không xác minh chi tiết implementation không thuộc hợp đồng.
- [ ] Double được tạo mới hoặc reset để test độc lập và có thể chạy riêng.
- [ ] Các hành vi phụ thuộc thật quan trọng vẫn được kiểm tra bằng integration hoặc contract test.
- [ ] Giới hạn của fake hoặc stub được hiểu rõ và không bị xem là bằng chứng tích hợp thật đã hoạt động.
- [ ] Khi hợp đồng phụ thuộc thay đổi, double và test liên quan được xem xét cập nhật.

Test double giúp kiểm soát phụ thuộc để unit test nhanh, ổn định và có thể tạo những tình huống khó tái hiện với hệ thống thật. Khi chọn đúng loại double và chỉ dùng ở ranh giới cần thiết, test tập trung vào hành vi của SUT, hỗ trợ chu trình Red–Green–Refactor và vẫn giữ được sự tin cậy nhờ các kiểm tra hợp đồng và tích hợp với thành phần thật.
