# Sử dụng kiểu hàm cho chiến lược đơn giản khi phù hợp

## Mục tiêu bài học

Một hệ thống thường có nhiều cách thực hiện cùng một bước nghiệp vụ: tính mức giảm giá, chọn cách chuẩn hóa dữ liệu, xác định điều kiện đủ tiêu chuẩn hoặc chuyển đổi một giá trị. Nếu mỗi cách được viết thành một lớp chỉ có một phương thức, thiết kế có thể trở nên nặng nề dù hành vi rất nhỏ.

Trong Java, functional interface và lambda expression cho phép biểu diễn một hành vi như một giá trị có thể truyền vào, lưu trữ hoặc thay thế. Cách này có thể tạo ra một chiến lược (strategy) nhẹ, giảm mã lớp trung gian và giữ dependency rõ ràng. Tuy nhiên, kiểu hàm tổng quát không phải lúc nào cũng là hợp đồng tốt nhất; khi hành vi có trạng thái, nhiều thao tác hoặc ngữ nghĩa riêng, một interface có tên và implementation rõ ràng thường dễ hiểu hơn.

Trong module Loose Coupling, người học cần chọn đúng mức abstraction để thay đổi thuật toán mà không buộc consumer biết implementation. Sau bài học, bạn có thể:

- Nhận diện chiến lược đơn giản có thể biểu diễn bằng functional interface.
- Chọn `Function`, `Predicate`, `Consumer`, `Supplier` hoặc functional interface có tên.
- Dùng lambda và method reference để thay implementation mà không thay consumer.
- Kết hợp chiến lược với constructor injection và cấu hình Spring.
- Nhận diện khi nào một lớp strategy đầy đủ phù hợp hơn kiểu hàm.
- Kiểm thử chiến lược và consumer độc lập, đồng thời tránh trạng thái mutable ẩn trong lambda.

## 1. Strategy là hành vi có thể thay thế

Strategy pattern tách một thuật toán hoặc chính sách có thể thay đổi khỏi thành phần sử dụng nó. Consumer làm việc qua một hợp đồng; từng strategy cung cấp một cách thực hiện hợp đồng đó.

Ví dụ, dịch vụ tính giá có thể áp dụng các chính sách giảm giá khác nhau:

```java
public interface DiscountStrategy {
    BigDecimal discountFor(Order order);
}

public final class SeasonalDiscountStrategy implements DiscountStrategy {
    @Override
    public BigDecimal discountFor(Order order) {
        return order.subtotal().multiply(new BigDecimal("0.10"));
    }
}

public final class LoyaltyDiscountStrategy implements DiscountStrategy {
    @Override
    public BigDecimal discountFor(Order order) {
        return order.loyaltyPoints() >= 1000
            ? order.subtotal().multiply(new BigDecimal("0.05"))
            : BigDecimal.ZERO;
    }
}
```

Consumer phụ thuộc vào abstraction:

```java
public final class PricingService {
    private final DiscountStrategy discountStrategy;

    public PricingService(DiscountStrategy discountStrategy) {
        this.discountStrategy = discountStrategy;
    }

    public BigDecimal discountFor(Order order) {
        return discountStrategy.discountFor(order);
    }
}
```

Thiết kế này đã tách chính sách giảm giá khỏi `PricingService`. Nhưng nếu mỗi strategy chỉ cần một thao tác đơn giản và không có trạng thái riêng, việc tạo một interface cùng một lớp cho mỗi cách tính có thể tạo nhiều file và boilerplate.

## 2. Functional interface là hợp đồng cho một hành vi

Một functional interface là interface có đúng một abstract method (SAM – Single Abstract Method). Nó có thể được triển khai bằng lambda expression hoặc method reference.

```java
@FunctionalInterface
public interface DiscountPolicy {
    BigDecimal discountFor(Order order);
}
```

Annotation `@FunctionalInterface` không bắt buộc để compiler xem interface là functional, nhưng giúp compiler kiểm tra ý định và giúp người đọc nhận biết hợp đồng chỉ có một hành vi trừu tượng.

Ta có thể viết các strategy bằng lambda:

```java
DiscountPolicy seasonal = order ->
    order.subtotal().multiply(new BigDecimal("0.10"));

DiscountPolicy loyalty = order -> order.loyaltyPoints() >= 1000
    ? order.subtotal().multiply(new BigDecimal("0.05"))
    : BigDecimal.ZERO;
```

Consumer vẫn nhận hợp đồng `DiscountPolicy`; nó không cần biết chiến lược là lambda, method reference hay một class cụ thể.

### 2.1. Lambda và method reference

Lambda diễn tả hành vi trực tiếp:

```java
DiscountPolicy noDiscount = order -> BigDecimal.ZERO;
```

Method reference trỏ đến một phương thức có chữ ký phù hợp:

```java
DiscountPolicy memberDiscount = Order::memberDiscount;
```

Ví dụ trên giả định `Order` có phương thức instance `BigDecimal memberDiscount()` nhận `Order` làm receiver. Compiler kiểm tra chữ ký method reference có khớp với abstract method hay không.

Lambda phù hợp khi logic ngắn và dễ hiểu ngay tại chỗ. Method reference phù hợp khi hành vi đã có tên và việc gọi nó làm ý định rõ hơn. Nếu lambda có nhiều nhánh, nhiều bước hoặc quy tắc nghiệp vụ khó đọc, hãy đặt logic trong phương thức hoặc class có tên.

## 3. Chọn kiểu hàm chuẩn của Java

Package `java.util.function` cung cấp các functional interface phổ biến. Chọn loại thể hiện đúng ý nghĩa thay vì dùng một kiểu tổng quát cho mọi tình huống.

| Kiểu hàm | Chữ ký khái quát | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `Function<T, R>` | `R apply(T value)` | Biến đổi đầu vào thành đầu ra | `Order -> InvoiceDraft` |
| `Predicate<T>` | `boolean test(T value)` | Kiểm tra điều kiện | `Order -> đủ điều kiện giao` |
| `Consumer<T>` | `void accept(T value)` | Nhận đầu vào và thực hiện hành động | Ghi audit cho `Order` |
| `Supplier<T>` | `T get()` | Cung cấp giá trị khi được gọi | Tạo correlation ID |
| `UnaryOperator<T>` | `T apply(T value)` | Biến đổi cùng kiểu đầu vào/đầu ra | Chuẩn hóa chuỗi |
| `BiFunction<T, U, R>` | `R apply(T, U)` | Kết hợp hai đầu vào thành kết quả | Tính phí từ đơn hàng và vùng |
| `BiPredicate<T, U>` | `boolean test(T, U)` | Kiểm tra điều kiện với hai đầu vào | Kiểm tra quyền theo user và resource |
| `Comparator<T>` | `int compare(T, T)` | Xác định thứ tự | Sắp xếp đơn hàng theo ngày |

Ví dụ:

```java
Predicate<Order> isLargeOrder = order ->
    order.subtotal().compareTo(new BigDecimal("5000000")) >= 0;

Function<Order, InvoiceDraft> toInvoice = InvoiceDraft::from;

Consumer<Order> auditOrder = order ->
    auditLog.record("ORDER_CHECKED", order.id());

Supplier<String> correlationId = idGenerator::next;

UnaryOperator<String> normalizeCode = code ->
    code.trim().toUpperCase(Locale.ROOT);
```

Chữ ký hàm giúp người đọc hiểu số lượng và hướng dữ liệu. Tuy nhiên, `Function<Order, Boolean>` thường kém rõ hơn `Predicate<Order>` vì ý nghĩa là kiểm tra điều kiện chứ không phải biến đổi tùy ý.

### 3.1. Primitive specializations

Nếu hàm thường xuyên xử lý kiểu primitive, có thể dùng specialization như `IntPredicate`, `ToIntFunction<T>`, `LongSupplier` hoặc `IntUnaryOperator` để tránh boxing/unboxing không cần thiết.

Đừng tối ưu quá sớm. Hãy dùng specialization khi API hoặc profiling cho thấy chi phí boxing có ý nghĩa; với logic nghiệp vụ thông thường, ưu tiên kiểu dễ đọc.

## 4. Ví dụ: dùng Function làm chiến lược chuyển đổi

Giả sử một pipeline cần chuyển `Order` thành một cấu trúc dùng cho các kênh khác nhau. Có thể truyền hàm chuyển đổi vào consumer:

```java
public final class OrderExportService {
    public <T> T export(Order order, Function<Order, T> mapper) {
        return mapper.apply(order);
    }
}
```

Các cách chuyển đổi:

```java
Function<Order, InvoiceView> invoiceMapper = order ->
    new InvoiceView(order.id(), order.subtotal(), order.customerName());

Function<Order, ShippingLabel> shippingMapper = order ->
    new ShippingLabel(order.id(), order.shippingAddress());

InvoiceView invoice = exportService.export(order, invoiceMapper);
ShippingLabel label = exportService.export(order, shippingMapper);
```

`OrderExportService` chỉ cần biết đầu vào là `Order` và kết quả được tạo bởi mapper. Nó không cần import từng mapper implementation.

Tuy nhiên, nếu mapper cần nhiều dependency, validation, mapping lỗi hoặc cấu hình phức tạp, một class `InvoiceMapper` được inject có thể diễn đạt trách nhiệm và vòng đời tốt hơn lambda dài.

## 5. Kết hợp các hàm đơn giản

Một lợi ích của kiểu hàm là có thể kết hợp hành vi nhỏ thành hành vi lớn hơn. Java cung cấp các method như `andThen`, `compose`, `and`, `or` và `negate`.

### 5.1. Kết hợp Function

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase = value -> value.toUpperCase(Locale.ROOT);

Function<String, String> normalize = trim.andThen(uppercase);
String code = normalize.apply("  vn-hcm  ");
```

`andThen` chạy hàm hiện tại trước rồi chuyển kết quả sang hàm tiếp theo. `compose` chạy hàm được truyền vào trước hàm hiện tại.

### 5.2. Kết hợp Predicate

```java
Predicate<Order> isPaid = order -> order.status() == OrderStatus.PAID;
Predicate<Order> isDomestic = order -> order.shippingCountry().equals("VN");

Predicate<Order> canUseLocalPromotion = isPaid.and(isDomestic);
```

Các điều kiện nhỏ có thể tái sử dụng và kết hợp. Cần chú ý short-circuit: `and()` không gọi predicate thứ hai nếu predicate thứ nhất trả `false`; `or()` không gọi predicate thứ hai nếu predicate thứ nhất trả `true`.

### 5.3. Không biến composition thành chuỗi khó đọc

```java
Predicate<Order> eligible = isPaid
    .and(isDomestic)
    .and(order -> order.subtotal().compareTo(minimumSpend) >= 0)
    .and(order -> !order.isFraudSuspected());
```

Đoạn này còn đọc được vì mỗi điều kiện đơn giản. Nếu chuỗi trở nên dài hoặc thứ tự có ý nghĩa nghiệp vụ, hãy đặt tên cho từng quy tắc hoặc tạo một policy có tên để làm rõ ý định.

## 6. Dùng kiểu hàm khi phù hợp, không phải cho mọi strategy

Kiểu hàm đặc biệt phù hợp khi strategy có một thao tác, ít trạng thái và có thể diễn đạt bằng chữ ký đơn giản.

### 6.1. Dấu hiệu nên dùng kiểu hàm

- Hành vi chỉ cần một thao tác rõ ràng.
- Logic ngắn, thuần hoặc ít side effect.
- Không cần quản lý vòng đời riêng.
- Không cần nhiều phương thức liên quan trong cùng một hợp đồng.
- Consumer chỉ cần gọi hành vi và không cần biết danh tính implementation.
- Các implementation có thể biểu diễn gọn bằng lambda hoặc method reference.

Ví dụ: `Predicate<Order>` để kiểm tra điều kiện, `Function<Order, InvoiceView>` để chuyển đổi hoặc `Comparator<Order>` để sắp xếp.

### 6.2. Dấu hiệu nên dùng interface/class có tên

- Hành vi gồm nhiều thao tác phải nhất quán với nhau.
- Implementation giữ trạng thái hoặc cần lifecycle rõ.
- Cần cấu hình, dependency hoặc tài nguyên riêng.
- Hợp đồng có ngữ nghĩa miền nghiệp vụ quan trọng cần tên cụ thể.
- Cần metadata như tên chiến lược, phiên bản, capability hoặc priority.
- Cần phân biệt lỗi nghiệp vụ, kết quả và side effect qua nhiều phương thức.
- Logic dài, nhiều nhánh hoặc cần được tài liệu hóa độc lập.

Ví dụ, `PaymentGateway` với `authorize`, `capture`, `refund` và `queryStatus` không nên bị ép thành một `Function<PaymentCommand, PaymentResult>` duy nhất. Các thao tác có semantics khác nhau và cần hợp đồng có tên.

### 6.3. So sánh hai cách thiết kế

| Tiêu chí | Functional type | Interface/class strategy |
|---|---|---|
| Số hành vi | Một hành vi chính | Có thể có nhiều hành vi liên quan |
| Boilerplate | Ít, có thể dùng lambda | Nhiều cấu trúc hơn |
| Ngữ nghĩa | Có thể tổng quát nếu dùng `Function` | Có thể đặt tên theo domain |
| Trạng thái | Lambda có thể capture state, nhưng dễ ẩn state | Field và lifecycle thể hiện rõ hơn |
| Dependency | Có thể capture hoặc được cung cấp qua bean | Constructor thể hiện dependency rõ |
| Metadata | Thường cần wrapper/record bổ sung | Có thể là method/field trong strategy |
| Khả năng mở rộng | Tốt cho hành vi nhỏ, đơn mục đích | Tốt cho giao thức cộng tác phong phú |

Đừng tạo một interface class chỉ để thay một lambda một dòng nếu tên và semantics của kiểu hàm đã đủ rõ. Ngược lại, đừng dùng `Function<String, Object>` cho một chính sách quan trọng nếu tên domain giúp hợp đồng dễ hiểu và ổn định hơn.

## 7. Kiểu hàm có tên thường là lựa chọn cân bằng

Java cho phép tự định nghĩa functional interface. Đây thường là lựa chọn tốt khi cần sự gọn nhẹ của lambda nhưng muốn giữ tên có ý nghĩa nghiệp vụ.

```java
@FunctionalInterface
public interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}
```

Consumer có thể inject `ShippingCostPolicy` thay vì `Function<Shipment, Money>`:

```java
public final class ShippingService {
    private final ShippingCostPolicy costPolicy;

    public ShippingService(ShippingCostPolicy costPolicy) {
        this.costPolicy = costPolicy;
    }

    public Money quote(Shipment shipment) {
        return costPolicy.calculate(shipment);
    }
}
```

Implementation vẫn có thể là lambda:

```java
ShippingCostPolicy flatRate = shipment -> Money.of("VND", 30000);
```

Kiểu `ShippingCostPolicy` mô tả rõ mục đích, còn lambda giữ phần triển khai ngắn. Nếu sau này policy cần thêm nhiều hành vi, có thể chuyển thành interface thông thường và cập nhật consumer theo một hợp đồng có tên sẵn.

### 7.1. Đặt tên theo vai trò, không theo implementation

Tên như `ShippingCostPolicy`, `OrderEligibility` hoặc `InvoiceMapper` nói về trách nhiệm. Tránh tên như `Lambda1`, `FunctionImpl` hoặc `DefaultFunction` vì không mô tả ý nghĩa cộng tác.

### 7.2. Tránh dùng kiểu hàm quá tổng quát ở biên công khai

`Function<Order, BigDecimal>` có thể đủ rõ trong một method nội bộ. Nhưng trong API được nhiều module dùng, `DiscountPolicy` có thể tốt hơn vì nó:

- công bố ý nghĩa nghiệp vụ;
- cho phép tài liệu hóa quy tắc và điều kiện;
- tạo điểm mở rộng nếu hợp đồng cần phát triển;
- giúp code review nhận ra thay đổi chính sách thay vì một phép biến đổi bất kỳ.

## 8. Dùng strategy dạng hàm với Spring

Spring có thể quản lý functional interface như một bean thông thường. Composition root được thể hiện qua cấu hình bean; service nhận strategy qua constructor injection.

### 8.1. Đăng ký một strategy bean

```java
@Configuration
public class PricingConfiguration {
    @Bean
    DiscountPolicy seasonalDiscountPolicy() {
        return order -> order.subtotal().multiply(new BigDecimal("0.10"));
    }
}
```

Inject vào service:

```java
@Service
public class PricingService {
    private final DiscountPolicy discountPolicy;

    public PricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public BigDecimal discountFor(Order order) {
        return discountPolicy.discountFor(order);
    }
}
```

Spring tạo bean và truyền nó vào constructor. `PricingService` chỉ phụ thuộc vào `DiscountPolicy`; không cần tự gọi `new SeasonalDiscountPolicy()`.

### 8.2. Có nhiều strategy bean

Nếu có nhiều bean cùng kiểu, injection một bean đơn lẻ có thể gây lỗi không xác định được candidate. Có thể dùng `@Qualifier`:

```java
@Configuration
public class DiscountConfiguration {
    @Bean
    @Qualifier("seasonal")
    DiscountPolicy seasonal() {
        return order -> order.subtotal().multiply(new BigDecimal("0.10"));
    }

    @Bean
    @Qualifier("loyalty")
    DiscountPolicy loyalty() {
        return order -> order.loyaltyPoints() >= 1000
            ? order.subtotal().multiply(new BigDecimal("0.05"))
            : BigDecimal.ZERO;
    }
}
```

Chọn một policy cụ thể bằng qualifier:

```java
@Service
public class SeasonalPricingService {
    private final DiscountPolicy policy;

    public SeasonalPricingService(@Qualifier("seasonal") DiscountPolicy policy) {
        this.policy = policy;
    }
}
```

Tên qualifier là một phần cấu hình lắp ghép. Nếu lựa chọn policy phụ thuộc dữ liệu nghiệp vụ ở runtime, đừng cố dùng qualifier để thay logic lựa chọn; hãy tạo resolver/registry có hợp đồng rõ.

### 8.3. Chọn strategy theo ngữ cảnh runtime

Spring có thể inject tập hợp các bean cùng kiểu, chẳng hạn `Map<String, DiscountPolicy>` hoặc `List<DiscountPolicy>`. Đây là cách xây dựng registry đơn giản:

```java
@Service
public class DiscountPolicyRegistry {
    private final Map<String, DiscountPolicy> policies;

    public DiscountPolicyRegistry(Map<String, DiscountPolicy> policies) {
        this.policies = Map.copyOf(policies);
    }

    public DiscountPolicy require(String code) {
        DiscountPolicy policy = policies.get(code);
        if (policy == null) {
            throw new UnknownDiscountPolicy(code);
        }
        return policy;
    }
}
```

Spring dùng tên bean làm key trong map injection theo kiểu này. Cần đặt tên bean ổn định, kiểm tra key hợp lệ và tránh để consumer tùy ý tra cứu mọi dependency trong application context. Registry chỉ nên quản lý một nhóm strategy có cùng hợp đồng.

Nếu lựa chọn chỉ có hai nhánh đơn giản, một `switch` rõ ràng có thể dễ hiểu hơn registry động. Nếu quy tắc lựa chọn phức tạp, hãy đóng gói nó trong resolver thay vì rải `Map.get()` ở nhiều consumer.

### 8.4. Functional bean và trạng thái

Bean Spring mặc định thường có scope singleton. Nếu lambda capture một object mutable và nhiều request dùng chung, cần bảo đảm thread-safety.

Ví dụ không an toàn:

```java
AtomicInteger counter = new AtomicInteger();
DiscountPolicy policy = order -> {
    int call = counter.incrementAndGet();
    return call % 2 == 0 ? order.subtotal().multiply(new BigDecimal("0.1")) : BigDecimal.ZERO;
};
```

Kết quả giảm giá phụ thuộc thứ tự request và trạng thái dùng chung, làm hành vi khó dự đoán. Nếu trạng thái là một phần nghiệp vụ, hãy mô hình hóa nó rõ trong một service có trách nhiệm, hoặc truyền dữ liệu cần thiết vào hàm thay vì capture mutable state.

## 9. Dependency Injection và function parameter

Không phải strategy nào cũng cần đăng ký thành bean. Nếu hành vi chỉ áp dụng cho một lần gọi và do caller quyết định, truyền function như tham số có thể đủ:

```java
public <T> List<T> select(
        List<T> values,
        Predicate<T> condition) {
    return values.stream().filter(condition).toList();
}
```

Caller cung cấp điều kiện:

```java
List<Order> urgent = selector.select(
    orders,
    order -> order.priority() == Priority.URGENT
);
```

Trong trường hợp này, function là input của thao tác, không nhất thiết là dependency dài hạn của một service. Nếu strategy được sử dụng xuyên nhiều use case hoặc có cấu hình/lifecycle riêng, constructor injection và bean có thể phù hợp hơn.

## 10. Xử lý exception và side effect trong functional interface

Các functional interface chuẩn như `Function` và `Consumer` không khai báo checked exception. Nếu hành vi cần gọi API có checked exception, có một số lựa chọn:

1. Xử lý exception tại lambda và chuyển thành domain exception phù hợp.
2. Dùng một functional interface có `throws` được định nghĩa riêng.
3. Để method được gọi nằm ngoài functional composition nếu việc xử lý lỗi cần rõ ràng hơn.

Ví dụ functional interface có checked exception:

```java
@FunctionalInterface
public interface CheckedFunction<T, R> {
    R apply(T value) throws IOException;
}
```

Không nên tạo một thư viện `CheckedFunction`, `CheckedConsumer`, `CheckedPredicate` và wrapper cho mọi kiểu nếu chỉ có một trường hợp đơn giản. Hãy cân nhắc nơi xử lý lỗi và giữ API nhỏ.

### 10.1. Function thuần và Consumer có side effect

`Function<T, R>` thường dễ kiểm thử khi nó chỉ biến đổi đầu vào thành đầu ra. `Consumer<T>` thường thể hiện một hành động và có thể tạo side effect như ghi log, gửi message hoặc lưu dữ liệu.

Đừng dùng `Function<Order, Order>` để che giấu một hành động ghi database nếu kết quả trả về không mang ý nghĩa biến đổi. Dùng một tên hành động rõ ràng hoặc interface có method như `OrderPersister.save()`.

## 11. Những giới hạn cần cân nhắc

Kiểu hàm giảm boilerplate nhưng có thể làm hợp đồng kém rõ nếu sử dụng không đúng.

- **Ngữ nghĩa quá tổng quát:** `Function<A, B>` không nói rõ đây là policy, mapper, validator hay factory.
- **Lambda quá dài:** logic nhiều nhánh và nhiều side effect khó đọc khi nằm trong cấu hình.
- **State capture:** lambda giữ tham chiếu đến biến/object bên ngoài, tạo dependency ẩn hoặc vấn đề thread-safety.
- **Dependency khó nhìn thấy:** lambda capture repository hoặc client từ scope bên ngoài thay vì nhận qua constructor của collaborator rõ ràng.
- **Checked exception:** kiểu hàm chuẩn không hỗ trợ checked exception trong chữ ký.
- **Metadata thiếu chỗ đặt:** cần tên, priority, version hoặc capability nhưng function đơn thuần không thể hiện.
- **Debugging khó hơn:** stack trace có thể hiển thị lambda tổng hợp hoặc tên generated; method/class có tên dễ đặt breakpoint và log hơn.
- **Lạm dụng composition:** chuỗi `andThen`/`compose` quá dài làm luồng dữ liệu khó theo dõi.

Khi gặp các giới hạn này, có thể nâng strategy thành một class có tên, hoặc bọc function trong một record/configuration chứa metadata cần thiết.

## 12. Ví dụ so sánh: tính phí giao hàng

Giả sử có ba cách tính phí:

- phí cố định;
- miễn phí khi đơn hàng đạt ngưỡng;
- phí theo khoảng cách.

### 12.1. Dùng functional interface

```java
@FunctionalInterface
public interface ShippingFeePolicy {
    Money calculate(Shipment shipment);
}

ShippingFeePolicy flat = shipment -> Money.vnd(30000);

ShippingFeePolicy freeOverThreshold = shipment ->
    shipment.orderTotal().compareTo(Money.vnd(500000)) >= 0
        ? Money.vnd(0)
        : Money.vnd(30000);

ShippingFeePolicy distanceBased = shipment ->
    Money.vnd(15000 + shipment.distanceKm() * 2000);
```

Service sử dụng một policy:

```java
public final class ShippingService {
    private final ShippingFeePolicy policy;

    public ShippingService(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    public Money quote(Shipment shipment) {
        return policy.calculate(shipment);
    }
}
```

Đây là lựa chọn tốt khi mỗi cách tính có một đầu vào và một kết quả, không cần trạng thái riêng và logic đủ ngắn.

### 12.2. Khi cần class strategy

Giả sử phí theo khoảng cách cần gọi dịch vụ bản đồ, cache bảng giá, áp dụng vùng giao hàng, xử lý lỗi provider và ghi metric. Khi đó một implementation có constructor dependency và helper riêng dễ quản lý hơn:

```java
public final class DistanceBasedShippingPolicy implements ShippingFeePolicy {
    private final DistanceClient distanceClient;
    private final ShippingRateRepository rates;

    public DistanceBasedShippingPolicy(
            DistanceClient distanceClient,
            ShippingRateRepository rates) {
        this.distanceClient = distanceClient;
        this.rates = rates;
    }

    @Override
    public Money calculate(Shipment shipment) {
        int distance = distanceClient.distanceKm(
            shipment.origin(), shipment.destination());
        ShippingRate rate = rates.findFor(shipment.region());
        return rate.baseFee().plus(rate.perKm().multiply(distance));
    }
}
```

Class này vẫn triển khai cùng `ShippingFeePolicy`, vì vậy consumer không đổi. Ta dùng lambda cho các biến thể đơn giản và class cho biến thể có cấu trúc, dependency hoặc logic riêng.

## 13. Kiểm thử function strategy và consumer

Functional strategy có thể được kiểm thử như một hàm: đưa input và xác nhận output. Consumer có thể được kiểm thử bằng một lambda giả hoặc strategy thật tùy mục tiêu test.

### 13.1. Unit test cho policy

```java
class FreeOverThresholdPolicyTest {
    private final ShippingFeePolicy policy = shipment ->
        shipment.orderTotal().compareTo(Money.vnd(500000)) >= 0
            ? Money.vnd(0)
            : Money.vnd(30000);

    @Test
    void waivesFeeAtThreshold() {
        Shipment shipment = shipmentWithTotal(Money.vnd(500000));

        assertEquals(Money.vnd(0), policy.calculate(shipment));
    }
}
```

Test nên bao gồm biên điều kiện, dữ liệu không hợp lệ và các trường hợp nghiệp vụ quan trọng. Với phép tính tiền, dùng kiểu decimal/value object thay vì `double` để tránh sai số biểu diễn.

### 13.2. Test consumer bằng fake strategy

```java
@Test
void usesInjectedPolicy() {
    ShippingFeePolicy fixed = shipment -> Money.vnd(42000);
    ShippingService service = new ShippingService(fixed);

    assertEquals(Money.vnd(42000), service.quote(sampleShipment()));
}
```

Test xác nhận `ShippingService` sử dụng hợp đồng được inject và không tự chọn implementation cụ thể.

### 13.3. Spring context test

Nếu strategy được đăng ký như bean, kiểm tra:

- bean cần thiết được tạo;
- qualifier hoặc bean name chọn đúng implementation;
- khi có nhiều candidate, cấu hình không mơ hồ;
- singleton strategy không giữ mutable state theo request;
- registry báo lỗi rõ khi mã policy không tồn tại.

Không cần kiểm thử toàn bộ nội bộ Spring container. Tập trung vào wiring và lựa chọn strategy mà ứng dụng dựa vào.

## 14. Quy trình quyết định

1. **Xác định phần có thể thay đổi:** thuật toán, quy tắc hoặc cách chuyển đổi nào cần được thay thế độc lập?
2. **Đếm hành vi trong hợp đồng:** nếu chỉ có một thao tác, functional interface là ứng viên; nếu nhiều thao tác liên quan, cân nhắc interface đầy đủ.
3. **Xem trạng thái và dependency:** strategy có cần field, resource, cấu hình hoặc lifecycle không?
4. **Chọn kiểu hàm:** dùng `Predicate`, `Function`, `Consumer`, `Supplier` hoặc kiểu chuyên biệt đúng ngữ nghĩa.
5. **Đặt tên nếu cần:** dùng functional interface có tên domain khi kiểu chuẩn quá tổng quát.
6. **Quyết định cách cung cấp:** tham số method cho hành vi theo từng lần gọi; constructor injection cho dependency ổn định; Spring bean cho strategy được cấu hình và tái sử dụng.
7. **Giữ lựa chọn implementation ở composition root:** dùng qualifier hoặc registry rõ ràng khi có nhiều strategy.
8. **Kiểm tra state capture:** bảo đảm lambda không giữ mutable state dùng chung ngoài ý muốn.
9. **Kiểm thử riêng:** test hành vi strategy và test consumer với strategy giả.
10. **Đánh giá lại khi phát triển:** nâng lên class strategy khi xuất hiện nhiều hành vi, metadata, state hoặc lifecycle.

## 15. Những lỗi thường gặp

- **Dùng `Function` cho mọi thứ:** hợp đồng mất ngữ nghĩa; chọn `Predicate`, `Consumer` hoặc kiểu domain phù hợp hơn.
- **Dùng lambda dài như một lớp ẩn:** logic khó đọc, khó đặt tên và khó kiểm thử riêng.
- **Capture mutable state trong bean singleton:** nhiều request có thể ảnh hưởng kết quả của nhau.
- **Tạo class cho mọi lambda một dòng:** tăng boilerplate mà không thêm hợp đồng có ý nghĩa.
- **Inject trực tiếp implementation cụ thể:** consumer vẫn phụ thuộc vào một cách thực hiện và khó thay thế.
- **Không dùng `@Qualifier` khi có nhiều bean cùng kiểu:** Spring không thể chọn candidate duy nhất.
- **Dùng qualifier để quyết định logic runtime:** wiring theo cấu hình bị trộn với quyết định nghiệp vụ.
- **Để mọi consumer tự tra cứu `ApplicationContext`:** biến container thành Service Locator và che giấu dependency.
- **Nhầm function composition với luồng nghiệp vụ lớn:** chuỗi hàm dài cần được đặt tên hoặc đóng gói.
- **Bỏ qua checked exception và side effect:** kiểu hàm chuẩn có thể không diễn đạt đầy đủ lỗi hoặc trách nhiệm.
- **Không kiểm thử ranh giới:** chỉ test lambda mà không xác nhận consumer thực sự dùng strategy được inject.

## 16. Checklist tự đánh giá

- [ ] Strategy có đúng một hành vi chính và chữ ký đơn giản không?
- [ ] Một functional interface chuẩn đã diễn đạt đúng ý nghĩa chưa?
- [ ] Nếu dùng `Function<T, R>`, ngữ nghĩa có đủ rõ hay nên có functional interface domain-specific?
- [ ] Lambda có ngắn, dễ đọc và không capture mutable state nguy hiểm không?
- [ ] Hành vi có cần dependency, lifecycle hoặc metadata riêng không?
- [ ] Nếu có nhiều thao tác liên quan, một interface/class strategy đầy đủ có phù hợp hơn không?
- [ ] Consumer nhận strategy qua constructor hoặc method thay vì tự tạo implementation không?
- [ ] Spring wiring dùng bean name/qualifier rõ ràng khi có nhiều strategy không?
- [ ] Lựa chọn strategy theo dữ liệu runtime có được đóng gói trong resolver/registry phù hợp không?
- [ ] Unit test bao phủ strategy và consumer độc lập chưa?
- [ ] Có kiểm tra thread-safety nếu function bean được dùng chung không?

Kiểu hàm là một cách biểu diễn strategy gọn khi hành vi đơn giản, có một thao tác và không cần cấu trúc riêng. Hãy chọn kiểu chuẩn đúng ngữ nghĩa hoặc tạo functional interface có tên domain, rồi cung cấp nó qua constructor injection, method parameter hoặc Spring bean tùy vòng đời. Khi strategy cần trạng thái, nhiều hành vi, dependency hoặc metadata, chuyển sang class có tên sẽ làm hợp đồng rõ hơn. Mục tiêu là giữ cho consumer phụ thuộc vào hành vi cần thiết và thay đổi implementation không kéo theo thay đổi không liên quan.
