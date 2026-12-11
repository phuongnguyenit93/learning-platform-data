# Phân biệt kiểm chứng hành vi với khóa chặt chuỗi tương tác nội bộ

Kiểm thử là một phần của thiết kế liên kết lỏng. Một bộ test tốt cho phép thay đổi cách triển khai bên trong mà vẫn phát hiện khi hành vi mà consumer dựa vào bị phá vỡ. Ngược lại, test khóa chặt thứ tự gọi từng helper, mapper hoặc repository nội bộ có thể thất bại sau một lần tái cấu trúc dù kết quả mà người dùng quan sát không thay đổi.

Điều cần kiểm chứng là **hợp đồng hành vi tại ranh giới có ý nghĩa**: đầu vào nào được chấp nhận, kết quả nào được trả về, trạng thái nào được lưu, tác động bên ngoài nào phải xảy ra và lỗi nào được công bố. Chuỗi tương tác nội bộ chỉ nên trở thành một phần của test khi thứ tự hoặc số lần tương tác đó thực sự là cam kết của hợp đồng, chẳng hạn phải ghi nhận thanh toán trước khi phát hành xác nhận.

Bài học này phân biệt kiểm thử dựa trên trạng thái/kết quả với kiểm thử dựa trên tương tác, chỉ ra dấu hiệu của test mong manh và hướng dẫn dùng fake, mock, contract test cùng integration test để kiểm tra hành vi mà không biến cấu trúc nội bộ thành hợp đồng vô tình.

## 1. Hành vi quan sát được và chi tiết triển khai

Hãy xem một use case thanh toán đơn hàng. Consumer quan tâm:

- Đơn hàng hợp lệ được thanh toán thì kết quả là PAID.
- Đơn hàng được lưu với trạng thái và mã tham chiếu thanh toán phù hợp.
- Một yêu cầu thanh toán được gửi với số tiền và idempotency key đúng.
- Nếu thanh toán bị từ chối, đơn hàng không được đánh dấu đã thanh toán.
- Lỗi của nhà cung cấp được chuyển thành kết quả hoặc lỗi theo hợp đồng ứng dụng.

Consumer thường không quan tâm:

- Service gọi helper normalizeAmount trước hay sau buildCommand.
- Mapper được gọi một lần hay domain object tự tạo persistence model.
- Một private method được tách thành hai private method.
- Repository dùng một câu SQL hay nhiều câu lệnh.
- Một lớp điều phối dùng if hay một strategy nội bộ.

Hai cách triển khai có thể tạo cùng hành vi quan sát được:

~~~mermaid
flowchart LR
    A[Checkout Use Case]
    A --> B1[Implementation A]
    A --> B2[Implementation B]
    B1 --> C[Same public result and side effects]
    B2 --> C
~~~

Nếu test chỉ mô tả hành vi ở ranh giới, cả hai implementation có thể vượt qua test. Nếu test kiểm tra từng lời gọi private helper hoặc thứ tự gọi các collaborator nội bộ, một trong hai cách có thể bị đánh dấu sai dù hợp đồng vẫn được giữ nguyên.

Một câu hỏi hữu ích khi viết assertion là: **Nếu tôi tái cấu trúc các lớp bên trong nhưng giữ nguyên kết quả và tác động đã cam kết, test này có còn nên vượt qua không?** Nếu câu trả lời là không, có thể test đang phụ thuộc vào chi tiết triển khai.

## 2. Kiểm thử dựa trên trạng thái, kết quả và tương tác

Ba cách tiếp cận thường được dùng kết hợp:

### Kiểm thử dựa trên trạng thái (state-based testing)

Test thực hiện hành động rồi kiểm tra trạng thái quan sát được của đối tượng hoặc hệ thống:

- Đơn hàng được lưu ở trạng thái PAID.
- Số dư được cập nhật đúng.
- Một bản ghi được tạo với dữ liệu hợp lệ.
- Một subscription hết hạn không còn quyền truy cập.

### Kiểm thử dựa trên kết quả (output-based testing)

Test kiểm tra giá trị trả về hoặc phản hồi công khai:

- Kết quả use case chứa OrderId và trạng thái đúng.
- API trả mã trạng thái và response body theo hợp đồng.
- Một phép tính trả đúng tổng tiền và đơn vị.
- Một lỗi được chuyển thành loại lỗi ứng dụng đã công bố.

### Kiểm thử dựa trên tương tác (interaction-based testing)

Test kiểm tra một collaborator có được gọi với dữ liệu hoặc số lần cụ thể không:

- Payment port nhận đúng OrderId, số tiền và idempotency key.
- Notification port được yêu cầu gửi thông báo sau khi đơn hàng được xác nhận.
- Repository được gọi để lưu thay đổi cần thiết.
- Một thao tác không được gọi khi điều kiện nghiệp vụ không đạt.

| Cách kiểm thử | Câu hỏi chính | Assertion điển hình |
| --- | --- | --- |
| State-based | Trạng thái cuối cùng có đúng không? | Đọc lại aggregate hoặc projection |
| Output-based | Consumer nhận được kết quả gì? | So sánh result, response hoặc error |
| Interaction-based | Hệ thống đã yêu cầu collaborator làm gì? | Verify lời gọi tại một port |

Không có một cách duy nhất phù hợp với mọi test. State/output thường phù hợp để kiểm tra quy tắc và kết quả nghiệp vụ. Interaction hữu ích khi một tác động bên ngoài là một phần của hợp đồng hoặc khi không thể quan sát kết quả bằng trạng thái cục bộ. Điều cần tránh là kiểm tra mọi lời gọi nội bộ chỉ vì test framework cho phép.

## 3. Ví dụ: kiểm tra hành vi của use case thanh toán

Giả sử ứng dụng có một use case và hai outbound port:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(
            OrderId orderId,
            Money amount,
            IdempotencyKey key
    );
}

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

public interface CheckoutUseCase {
    CheckoutResult checkout(
            Order order,
            IdempotencyKey key
    );
}
~~~

Implementation có thể điều phối các port:

~~~java
public final class CheckoutService implements CheckoutUseCase {
    private final PaymentPort payments;
    private final OrderRepository orders;

    public CheckoutService(
            PaymentPort payments,
            OrderRepository orders
    ) {
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public CheckoutResult checkout(
            Order order,
            IdempotencyKey key
    ) {
        PaymentOutcome outcome = payments.charge(
                order.id(),
                order.total(),
                key
        );

        if (outcome instanceof PaymentApproved approved) {
            Order paidOrder = order.markPaid(approved.reference());
            orders.save(paidOrder);
            return CheckoutResult.paid(
                    paidOrder.id(),
                    approved.reference()
            );
        }

        return CheckoutResult.declined(order.id());
    }
}
~~~

Một test tập trung vào kết quả và trạng thái có thể dùng fake:

~~~java
@Test
void approvedPaymentMarksAndStoresOrderAsPaid() {
    Order order = anUnpaidOrder();
    IdempotencyKey key = IdempotencyKey.of("checkout-2048");

    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.approved(
                    PaymentReference.of("pay-771")
            )
    );
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    CheckoutResult result = checkout.checkout(order, key);

    assertEquals(CheckoutStatus.PAID, result.status());
    assertEquals(
            OrderStatus.PAID,
            orders.findById(order.id()).orElseThrow().status()
    );
    assertEquals(
            PaymentReference.of("pay-771"),
            orders.findById(order.id()).orElseThrow().paymentReference()
    );
}
~~~

Test không quan tâm service dùng bao nhiêu private method hoặc mapper nào. Nó kiểm tra kết quả use case và trạng thái qua repository test. Nếu implementation chuyển sang domain method khác hoặc thêm một helper, test vẫn có thể giữ nguyên.

Một test riêng kiểm tra hợp đồng tương tác với payment provider:

~~~java
@Test
void checkoutRequestsChargeWithOrderAmountAndStableKey() {
    Order order = anUnpaidOrder();
    IdempotencyKey key = IdempotencyKey.of("checkout-2048");
    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.declined()
    );
    CheckoutUseCase checkout = new CheckoutService(
            payments,
            new InMemoryOrderRepository()
    );

    checkout.checkout(order, key);

    assertEquals(1, payments.requests().size());
    PaymentRequest request = payments.requests().get(0);
    assertEquals(order.id(), request.orderId());
    assertEquals(order.total(), request.amount());
    assertEquals(key, request.idempotencyKey());
}
~~~

Ở đây số lần gọi và tham số là có ý nghĩa: cùng một ý định thanh toán phải dùng đúng idempotency key, và một checkout không được vô tình thu tiền hai lần. Test vẫn kiểm tra port công khai của application service, không khóa thứ tự gọi các helper nội bộ.

## 4. Test mong manh khi khóa chuỗi tương tác nội bộ

Một test có thể dùng Mockito để xác nhận thứ tự mọi collaborator:

~~~java
@Test
void checkoutCallsEveryInternalCollaboratorInExactOrder() {
    InOrder order = inOrder(validator, mapper, repository, auditLogger);

    service.checkout(command);

    order.verify(validator).validate(command);
    order.verify(mapper).toDomain(command);
    order.verify(repository).save(any(Order.class));
    order.verify(auditLogger).record(any(AuditEntry.class));
    verifyNoMoreInteractions(validator, mapper, repository, auditLogger);
}
~~~

Test này có thể thất bại nếu:

- Validation được chuyển vào constructor của command.
- Mapper được thay bằng factory hoặc domain method.
- Audit được ghi qua event handler sau transaction.
- Repository lưu một lần thay vì hai lần.
- Một helper được gộp hoặc tách.

Những thay đổi này có thể giữ nguyên hợp đồng bên ngoài. Test đang mô tả cách implementation hiện tại được viết thay vì điều mà consumer cần.

### Vì sao verifyNoMoreInteractions thường làm test dễ vỡ?

verifyNoMoreInteractions có thể hữu ích khi một lời gọi ngoài dự kiến là lỗi thực sự, nhưng dùng đại trà sẽ làm mọi lời gọi mới trở thành lý do test thất bại. Thêm metric, trace, audit hoặc cache nội bộ có thể phá test dù không thay đổi hành vi nghiệp vụ.

Hãy chỉ xác minh điều có ý nghĩa:

- Một khoản thanh toán không được gửi hai lần cho cùng key.
- Không gửi thông báo thành công khi thanh toán bị từ chối.
- Không ghi nhận đơn đã thanh toán nếu provider trả kết quả decline.
- Một event cần được phát sau khi thay đổi đã commit nếu thứ tự đó là hợp đồng.

Không cần xác minh các helper hoặc collaborator nội bộ không có ý nghĩa độc lập với consumer.

## 5. Thứ tự tương tác khi nào là một phần của hợp đồng?

Không phải mọi assertion về thứ tự đều sai. Một số trình tự là điều kiện đúng đắn của hệ thống:

- Phải xác thực quyền trước khi thực hiện tác động bảo vệ.
- Phải commit dữ liệu trước khi ACK message.
- Chỉ phát sự kiện OrderPaid sau khi trạng thái thanh toán đã được lưu bền vững.
- Phải giữ reservation trước khi xác nhận đơn nếu nghiệp vụ yêu cầu không bán vượt tồn kho.
- Phải ghi inbox marker và cập nhật trạng thái trong cùng transaction.

Trong những trường hợp này, test có thể kiểm tra thứ tự hoặc tính nguyên tử tại ranh giới phù hợp. Tuy nhiên, nên kiểm tra **quan hệ nhân quả và cam kết quan sát được**, không khóa mọi bước kỹ thuật ở giữa.

Ví dụ, thay vì kiểm tra mapper -> repository -> logger -> metrics theo thứ tự chính xác, có thể kiểm tra:

- Khi transaction commit thành công, event được công bố.
- Khi transaction rollback, không có event thành công được công bố.
- Khi payment bị decline, không có trạng thái PAID và không có receipt thành công.

Test ở mức tích hợp có thể xác minh transaction/outbox cùng nhau. Test application có thể kiểm tra kết quả use case. Mỗi test nên kiểm tra đúng ranh giới mà nó sở hữu.

## 6. Tập trung vào port thay vì class nội bộ

Trong kiến trúc Ports and Adapters, application core cộng tác với port. Test nên ưu tiên hợp đồng của port và hành vi use case:

~~~mermaid
flowchart TB
    T[Behavior Test]
    T --> U[Use Case]
    U --> P1[Payment Port]
    U --> P2[Order Repository Port]
    P1 -. "Fake / Contract Test" .-> A1[Payment Adapter]
    P2 -. "Fake / Contract Test" .-> A2[Database Adapter]
~~~

Test use case có thể dùng fake cho các port. Test adapter xác nhận implementation cụ thể tuân thủ port. Test tích hợp kiểm tra các thành phần thật cùng hoạt động.

Nếu test application phải mock OrderMapper, OrderValidator, OrderFactory, OrderAssembler và các lớp khác dù chúng không phải ranh giới bên ngoài, có thể abstraction đã bị chia quá nhỏ hoặc test đang kiểm tra implementation thay vì hành vi.

Điều này không có nghĩa mọi lớp nội bộ phải nằm trong một class lớn. Tách lớp vẫn có thể cải thiện cohesion và khả năng đọc hiểu. Chỉ cần tránh để cấu trúc nội bộ quyết định toàn bộ assertion của test bên ngoài.

## 7. Chọn test double theo mục đích

Các test double thường gặp:

| Loại | Vai trò | Khi hữu ích |
| --- | --- | --- |
| Dummy | Được truyền vào nhưng không sử dụng | Đáp ứng tham số bắt buộc trong test |
| Stub | Trả kết quả định trước | Kiểm tra nhánh logic theo kết quả collaborator |
| Fake | Implementation đơn giản hoạt động thật trong phạm vi test | Repository trong bộ nhớ, fake clock, fake gateway |
| Spy | Ghi lại cách sử dụng để assertion sau | Xác nhận số lần gọi hoặc tham số có ý nghĩa |
| Mock | Định nghĩa kỳ vọng tương tác và thất bại nếu kỳ vọng không được đáp ứng | Ranh giới có tác động bên ngoài hoặc giao thức lời gọi quan trọng |

Tên gọi có thể khác nhau giữa các framework và tài liệu. Hãy chọn theo mục tiêu:

- Dùng stub để điều khiển kết quả đầu vào của use case.
- Dùng fake để kiểm tra trạng thái qua một hợp đồng có implementation nhẹ.
- Dùng spy khi cần quan sát một tác động cụ thể.
- Dùng mock khi tương tác là hợp đồng cần xác minh.

Không dùng mock chỉ vì một dependency được inject. Nếu collaborator là hàm thuần, object đơn giản hoặc fake có thể được tạo dễ dàng, dùng implementation thật thường làm test dễ đọc và ít gắn với cấu trúc hơn.

## 8. Ví dụ test quá tập trung vào tương tác và cách sửa

Giả sử một service tính giá đơn hàng. Test mong manh:

~~~java
verify(discountPolicy).loadFor(customerId);
verify(priceCalculator).calculate(lines);
verify(taxCalculator).calculate(subtotal);
verify(orderFactory).create(customerId, lines, total);
verify(repository).save(any(Order.class));
verifyNoMoreInteractions(
        discountPolicy,
        priceCalculator,
        taxCalculator,
        orderFactory,
        repository
);
~~~

Test này buộc service phải gọi đúng năm collaborator theo cách hiện tại. Nếu gom tính giá và thuế vào một domain policy, hoặc repository nhận một command thay vì entity, test thất bại dù tổng tiền và đơn hàng lưu được vẫn đúng.

Test tập trung vào hành vi:

~~~java
@Test
void orderUsesApplicableDiscountAndStoresCorrectTotal() {
    Customer customer = aCustomerEligibleForDiscount();
    List<OrderLine> lines = orderLinesWithSubtotal(Money.vnd(200_000));
    InMemoryOrderRepository repository = new InMemoryOrderRepository();

    OrderPricingService service = new OrderPricingService(
            aTenPercentDiscountPolicy(),
            aTenPercentTaxPolicy(),
            repository
    );

    OrderResult result = service.place(customer, lines);

    assertEquals(Money.vnd(198_000), result.total());
    Order saved = repository.findById(result.orderId()).orElseThrow();
    assertEquals(Money.vnd(198_000), saved.total());
}
~~~

Con số trong test phụ thuộc quy tắc ví dụ: giảm 10% từ 200.000 còn 180.000, sau đó cộng thuế 10% thành 198.000. Test xác minh quy tắc và trạng thái cuối. Cách implementation tính discount và tax có thể thay đổi nếu kết quả hợp đồng giữ nguyên.

Nếu thứ tự áp dụng discount trước thuế là quy tắc nghiệp vụ, hãy có test domain riêng kiểm tra phép tính đó. Không cần test application service phải gọi hai collaborator cụ thể theo đúng thứ tự nội bộ nếu domain policy đã sở hữu quy tắc.

## 9. Kiểm tra lỗi và nhánh không thành công

Test hành vi cần bao gồm cả kết quả thất bại. Ví dụ với thanh toán:

~~~java
@Test
void declinedPaymentDoesNotMarkOrderAsPaid() {
    Order order = anUnpaidOrder();
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    FakePaymentPort payments = new FakePaymentPort(
            PaymentOutcome.declined()
    );
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    CheckoutResult result = checkout.checkout(
            order,
            IdempotencyKey.of("checkout-2048")
    );

    assertEquals(CheckoutStatus.DECLINED, result.status());
    assertTrue(orders.findById(order.id()).isEmpty());
}
~~~

Nếu ứng dụng luôn lưu cả đơn chưa thanh toán, assertion cuối cần phản ánh hợp đồng thật, ví dụ đơn tồn tại ở trạng thái PAYMENT_DECLINED thay vì không có bản ghi. Test phải dựa trên chính sách nghiệp vụ đã chọn, không lấy ví dụ minh họa làm quy tắc mặc định.

Một test interaction có thể xác minh không gửi email thành công khi thanh toán bị từ chối:

~~~java
verify(notificationPort, never()).sendPaymentReceipt(any());
~~~

Đây là assertion có ý nghĩa vì receipt là tác động bên ngoài và việc gửi sai có thể gây hiểu nhầm cho người dùng. Nó không khóa chuỗi helper nội bộ.

## 10. Contract test cho port và adapter

Test use case với fake chứng minh application logic hoạt động theo hợp đồng mà fake cung cấp. Nhưng fake có thể khác implementation thật. Contract test giúp kiểm tra nhiều implementation tuân thủ cùng hành vi.

Ví dụ, OrderRepository có thể có một bộ contract test:

~~~java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @Test
    void savedOrderCanBeLoadedById() {
        OrderRepository repository = repository();
        Order order = anUnpaidOrder();

        repository.save(order);

        assertEquals(
                order,
                repository.findById(order.id()).orElseThrow()
        );
    }

    @Test
    void savingSameOrderUpdatesItsStoredState() {
        OrderRepository repository = repository();
        Order order = anUnpaidOrder();
        repository.save(order);
        Order paid = order.markPaid(
                PaymentReference.of("pay-771")
        );

        repository.save(paid);

        assertEquals(
                OrderStatus.PAID,
                repository.findById(order.id()).orElseThrow().status()
        );
    }
}
~~~

Test suite cụ thể có thể kế thừa contract test và cung cấp in-memory hoặc database repository. Khi đó cùng một bộ hành vi được chạy trên nhiều adapter.

Contract test không thay thế integration test. Database adapter vẫn cần kiểm tra mapping, transaction, constraint, query và cấu hình với database phù hợp. Mục tiêu là tách kiểm tra hợp đồng khỏi chi tiết hạ tầng.

## 11. Kiểm thử adapter và side effect ở ranh giới

Adapter là nơi chuyển đổi giữa hợp đồng nội bộ và công nghệ ngoài. Test adapter nên kiểm tra:

- Request gửi ra có đúng schema, header, authentication và idempotency key không?
- Response của provider được ánh xạ đúng sang kiểu nội bộ không?
- Timeout, 429, 5xx và lỗi nghiệp vụ được phân loại ra sao?
- Retry của SDK hoặc HTTP client có đúng giới hạn không?
- Transaction hoặc serialization được xử lý theo hợp đồng không?

Mock server hoặc test container có thể hữu ích để kiểm tra adapter với giao thức thật mà không cần kiểm tra chuỗi gọi private method. Ví dụ, một test HTTP adapter có thể xác minh request thực tế được gửi đến endpoint đúng và response provider được chuyển đổi chính xác.

Đối với side effect, hãy xác định điểm quan sát:

- Event đã được ghi vào outbox.
- Email được yêu cầu gửi qua notification port.
- Payment provider nhận một request với key ổn định.
- Broker nhận event theo schema công bố.

Test nên kiểm tra đúng điểm đó. Không cần verify mọi method bên trong adapter nếu chúng không tạo ra một hợp đồng riêng.

## 12. Tránh test gắn với thứ tự không có ý nghĩa

Một số pattern dễ tạo test quá chặt:

### Verify mọi lời gọi theo thứ tự

Dùng InOrder cho tất cả collaborator khiến test gắn với cách code được tổ chức. Chỉ dùng khi thứ tự có ý nghĩa nghiệp vụ hoặc giao thức.

### Verify số lần gọi của helper

Một helper có thể được gọi một lần, nhiều lần hoặc được cache mà kết quả không đổi. Chỉ xác minh số lần khi số lần thực hiện tạo khác biệt quan sát được, như không được thu tiền hai lần.

### Verify đối số nội bộ không phải hợp đồng

Một object trung gian có thể đổi tên hoặc cấu trúc. Assertion nên tập trung vào giá trị mà port công khai nhận hoặc kết quả mà consumer thấy.

### VerifyNoMoreInteractions trên mọi mock

Điều này khiến thêm logging, metrics, tracing hoặc cache thành thay đổi phá test. Dùng khi cần khẳng định không có tác động phụ cụ thể, chẳng hạn không gửi receipt khi payment declined.

### Test private method bằng reflection

Private method không phải API cho consumer. Nếu logic đủ quan trọng để test riêng, cân nhắc nó có phải một policy hoặc collaborator có trách nhiệm rõ không. Nếu không, kiểm tra qua hành vi công khai của lớp.

## 13. Test dễ đọc thường là test có ít chi tiết nội bộ

Một test tốt thường kể một câu chuyện:

1. Cho một trạng thái ban đầu.
2. Thực hiện một hành động của consumer.
3. Quan sát kết quả hoặc trạng thái có ý nghĩa.
4. Kiểm tra tác động bên ngoài cần thiết.

Ví dụ:

~~~java
@Test
void successfulCheckoutStoresPaidOrderAndReturnsReceiptReference() {
    // Arrange
    Order order = anUnpaidOrder();
    FakePaymentPort payments = approvedPayment("pay-771");
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CheckoutUseCase checkout = new CheckoutService(payments, orders);

    // Act
    CheckoutResult result = checkout.checkout(
            order,
            IdempotencyKey.of("checkout-2048")
    );

    // Assert
    assertEquals(CheckoutStatus.PAID, result.status());
    assertEquals(
            OrderStatus.PAID,
            orders.findById(order.id()).orElseThrow().status()
    );
    assertEquals(
            PaymentReference.of("pay-771"),
            result.paymentReference()
    );
}
~~~

Test có thể đọc như một ví dụ về hợp đồng. Khi có lỗi, tên test và assertion giúp xác định hành vi bị phá vỡ. Nếu test cần nhiều mock, nhiều verify và một thứ tự gọi dài để hiểu, hãy xem xét test đang mô tả một kịch bản kỹ thuật quá sâu.

## 14. Khi nào interaction test đặc biệt hữu ích?

Interaction test phù hợp khi:

- Một tác động bên ngoài phải xảy ra đúng một lần.
- Một collaborator phải nhận đúng dữ liệu theo hợp đồng.
- Một thao tác không được xảy ra trong nhánh lỗi.
- Một message hoặc command phải được phát sau một điều kiện đã commit.
- Một tài nguyên phải được giải phóng hoặc hủy.
- Một giao thức yêu cầu thứ tự cụ thể, ví dụ begin/commit hoặc acquire/release.

Interaction test ít phù hợp khi:

- Chỉ muốn xác minh kết quả nghiệp vụ có thể đọc lại.
- Collaborator là helper thuần nằm trong cùng implementation.
- Số lần gọi không ảnh hưởng kết quả hoặc tác động bên ngoài.
- Thứ tự gọi chỉ phản ánh cấu trúc hiện tại của service.
- Mock thay thế quá nhiều thành phần khiến test không còn chạy logic thật.

Một quy tắc thực tế: **kiểm tra tương tác tại ranh giới mà tác động trở nên quan sát được; kiểm tra kết quả ở nơi nghiệp vụ sở hữu kết quả.**

## 15. Cân bằng test state và interaction trong một bộ test

Một bộ test có thể có nhiều lớp:

| Lớp test | Trọng tâm | Test double thường dùng |
| --- | --- | --- |
| Domain unit test | Bất biến, quy tắc và chuyển trạng thái | Ít hoặc không dùng double |
| Application behavior test | Kết quả use case và cộng tác qua port | Stub, fake |
| Interaction test tại port | Tham số, số lần và tác động bên ngoài | Mock, spy |
| Contract test | Hành vi mà mọi adapter phải giữ | Implementation thật hoặc fake |
| Adapter integration test | Giao thức, mapping, transaction và lỗi kỹ thuật | Mock server, container |
| End-to-end test | Hành vi qua các ranh giới chính | Hệ thống tích hợp |

Không cần lặp lại mọi assertion ở mọi lớp. Domain test kiểm tra quy tắc chi tiết; application test xác nhận use case; adapter test xác nhận chuyển đổi công nghệ; end-to-end test chỉ bao phủ một số luồng quan trọng để kiểm soát chi phí.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Verify mọi lời gọi helper theo thứ tự | Test thất bại khi refactor không đổi hành vi | Kiểm tra kết quả và hợp đồng ở ranh giới |
| Mock mọi dependency | Test chỉ kiểm tra cách mock được gọi, ít kiểm chứng logic thật | Dùng fake hoặc implementation nhẹ khi phù hợp |
| Dùng verifyNoMoreInteractions tràn lan | Thêm metric hoặc helper làm test vỡ | Chỉ cấm tương tác có tác động sai |
| Test private method bằng reflection | Test gắn chặt với cấu trúc lớp | Test qua public behavior hoặc tách policy có ý nghĩa |
| Không kiểm tra side effect thật sự quan trọng | Có thể gửi tiền, event hoặc email sai | Interaction test tại port bên ngoài |
| Chỉ kiểm tra lời gọi mà không kiểm tra kết quả | Collaborator được gọi nhưng nghiệp vụ vẫn sai | Assertion cả outcome và state |
| Dùng fake không tuân thủ hợp đồng thật | Unit test qua nhưng adapter thật sai | Chạy contract test trên adapter |
| Kiểm tra thứ tự mọi thao tác | Test áp đặt thứ tự không thuộc nghiệp vụ | Chỉ kiểm tra thứ tự có quan hệ nhân quả |
| Test quá nhiều tầng end-to-end | Suite chậm và khó xác định lỗi | Phân tầng unit, application, contract và integration |

## 17. Quy trình review một test

Khi viết hoặc sửa test, hãy lần lượt hỏi:

1. **Ai là consumer?** Test đang đại diện cho người dùng, application service, adapter hay một lớp nội bộ?
2. **Hợp đồng nào cần được giữ?** Kết quả, trạng thái, lỗi, schema hay tác động bên ngoài?
3. **Assertion có quan sát được không?** Consumer có thể nhận biết điều này qua API hoặc port không?
4. **Thứ tự có thực sự quan trọng không?** Nếu đổi thứ tự nội bộ mà kết quả không đổi, test có nên vẫn vượt qua?
5. **Số lần gọi có ý nghĩa không?** Một lần gọi lặp có thể gây thu tiền hoặc phát event trùng không?
6. **Có thể dùng fake thay mock không?** Một implementation đơn giản có giúp test đọc như kịch bản nghiệp vụ không?
7. **Test có chạy logic thật cần kiểm chứng không?** Nếu tất cả collaborator đều bị mock, phần logic nào đang được thực thi?
8. **Có contract test cho adapter không?** Fake và implementation thật có cùng hành vi quan sát được không?
9. **Test có kiểm tra nhánh lỗi và tác động phụ không?** Có xác nhận không gửi thông báo hoặc không lưu trạng thái sai không?
10. **Một refactor hợp lệ có làm test thất bại không?** Nếu có, hãy xem assertion nào đang khóa implementation detail.

Checklist:

- Test có tên theo hành vi hoặc kết quả mong đợi không?
- Arrange/Act/Assert có rõ ràng không?
- Assertion tập trung vào outcome, state và side effect có ý nghĩa không?
- Mock chỉ xuất hiện tại ranh giới cần kiểm tra tương tác không?
- Có verify thứ tự nội bộ hoặc verifyNoMoreInteractions không cần thiết không?
- Có dùng idempotency và số lần gọi khi chống tác động lặp không?
- Có contract test xác nhận adapter thật tuân thủ port không?
- Có kiểm thử lỗi và nhánh không thành công không?
- Test có tiếp tục đúng sau khi đổi helper, mapper hoặc cấu trúc nội bộ không?

## 18. Kết luận

Kiểm chứng hành vi giúp test tập trung vào điều consumer được quyền dựa vào: kết quả, trạng thái, lỗi và tác động tại ranh giới. Khóa chặt chuỗi tương tác nội bộ khiến test trở thành hợp đồng ngoài ý muốn với cách triển khai hiện tại, làm refactor khó khăn và tăng chi phí thay đổi.

Hãy dùng state/output test cho quy tắc và kết quả nghiệp vụ; dùng interaction test khi lời gọi, tham số, số lần hoặc thứ tự là một phần thực sự của hợp đồng bên ngoài. Fake và stub giúp kiểm soát đầu vào, mock và spy giúp xác nhận tác động có ý nghĩa, còn contract và integration test xác nhận adapter thật. Một bộ test cân bằng bảo vệ hành vi quan trọng mà vẫn cho phép các thành phần bên trong được tổ chức lại độc lập.
