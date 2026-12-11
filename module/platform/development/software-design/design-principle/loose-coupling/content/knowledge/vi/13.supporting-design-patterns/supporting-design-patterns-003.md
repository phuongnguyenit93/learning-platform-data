# Strategy để tách thuật toán hoặc chính sách có thể thay thế

Trong một hệ thống, cùng một mục tiêu nghiệp vụ có thể được thực hiện bằng nhiều thuật toán hoặc chính sách khác nhau. Ví dụ, phí giao hàng có thể được tính theo khoảng cách, theo trọng lượng hoặc theo hợp đồng khách hàng; cách sắp xếp kết quả có thể thay đổi theo tiêu chí người dùng; chính sách giảm giá có thể khác nhau theo hạng thành viên hoặc chiến dịch. Nếu tất cả biến thể được nhúng vào một service bằng nhiều nhánh `if/else` hoặc `switch`, mỗi lần thêm chính sách mới có thể buộc phải sửa luồng điều phối hiện có.

**Strategy pattern (mẫu Chiến lược)** tách mỗi thuật toán hoặc chính sách thành một thành phần có cùng hợp đồng, để thành phần sử dụng có thể cộng tác với một chiến lược được chọn mà không cần biết chi tiết triển khai. Cách tổ chức này hỗ trợ loose coupling khi các biến thể thực sự có thể thay thế và có lý do thay đổi độc lập.

Strategy không phải lý do để biến mọi đoạn logic thành interface. Chỉ nên tách khi có một điểm biến thiên có ý nghĩa: nhiều cách thực hiện cùng một nhiệm vụ, chính sách có thể được lựa chọn theo ngữ cảnh, hoặc thuật toán cần được kiểm thử và thay thế độc lập. Sau bài học này, bạn có thể:

- Nhận diện thuật toán hoặc chính sách đang làm một service chứa quá nhiều nhánh điều kiện.
- Xác định hợp đồng chung mà các chiến lược có thể cùng đáp ứng.
- Tách thuật toán thành Strategy và để Context điều phối bằng composition.
- Chọn chiến lược theo cấu hình, dữ liệu hoặc ngữ cảnh nghiệp vụ.
- Đánh giá chi phí của Strategy và tránh tạo abstraction khi chỉ có một quy tắc ổn định.
- Kiểm thử từng chiến lược và hợp đồng chung để bảo đảm khả năng thay thế.

## 1. Nhận diện điểm biến thiên

Giả sử ứng dụng bán hàng cần tính phí giao hàng. Ban đầu chỉ có một cách tính đơn giản. Sau đó, doanh nghiệp bổ sung giao hàng tiêu chuẩn, giao nhanh và giao miễn phí cho đơn đủ điều kiện.

Một cách triển khai ban đầu thường đặt mọi chính sách trong cùng service:

```java
final class ShippingService {
    Money calculateFee(Order order, String shippingType) {
        if ("STANDARD".equals(shippingType)) {
            return order.weight().multiply(ratePerKg());
        }
        if ("EXPRESS".equals(shippingType)) {
            return order.weight().multiply(expressRatePerKg())
                .add(expressSurcharge());
        }
        if ("FREE".equals(shippingType)) {
            if (order.total().isGreaterThanOrEqualTo(freeShippingThreshold())) {
                return Money.zero(order.currency());
            }
            return order.weight().multiply(ratePerKg());
        }
        throw new IllegalArgumentException("Loại giao hàng không hỗ trợ");
    }
}
```

Khi thêm một loại giao hàng, service phải sửa và có thể phát sinh thêm nhánh. Các điều kiện lựa chọn, thuật toán tính phí và dữ liệu cấu hình đang bị trộn trong một nơi. Nếu chính sách thay đổi thường xuyên hoặc do các nhóm khác nhau sở hữu, lớp này trở nên khó kiểm thử và dễ phát sinh lỗi khi mở rộng.

Điểm cần tách là **cách tính phí**. Luồng nghiệp vụ vẫn cần biết khi nào phải tính phí và cách sử dụng kết quả, nhưng không cần tự triển khai từng thuật toán.

## 2. Ý tưởng của Strategy pattern

Strategy pattern đưa các thuật toán có cùng mục đích vào những implementation riêng, cùng tuân theo một hợp đồng. Context sử dụng hợp đồng đó và nhận chiến lược từ bên ngoài.

```mermaid
classDiagram
    class ShippingService {
        -ShippingFeeStrategy strategy
        +calculateFee(input) Money
    }
    class ShippingFeeStrategy {
        <<interface>>
        +calculate(input) Money
    }
    class StandardShippingStrategy {
        +calculate(input) Money
    }
    class ExpressShippingStrategy {
        +calculate(input) Money
    }
    class FreeShippingStrategy {
        +calculate(input) Money
    }
    ShippingService --> ShippingFeeStrategy
    StandardShippingStrategy ..|> ShippingFeeStrategy
    ExpressShippingStrategy ..|> ShippingFeeStrategy
    FreeShippingStrategy ..|> ShippingFeeStrategy
```

Các vai trò chính:

- **Strategy:** hợp đồng mô tả thao tác chung mà mọi thuật toán cần cung cấp.
- **Concrete Strategy:** implementation cụ thể của từng thuật toán hoặc chính sách.
- **Context:** thành phần sử dụng Strategy để hoàn thành luồng nghiệp vụ; nó không cần biết chi tiết từng thuật toán.
- **Composition root hoặc policy selector:** nơi chọn và cung cấp Strategy phù hợp theo cấu hình hoặc ngữ cảnh.

Điểm quan trọng là các chiến lược cùng thể hiện một ý nghĩa nghiệp vụ. Nếu hai thuật toán có đầu vào, kết quả hoặc cam kết hoàn toàn khác nhau, ép chúng vào một interface chung có thể tạo hợp đồng mơ hồ.

## 3. Thiết kế hợp đồng Strategy theo nhu cầu

Trước tiên, xác định dữ liệu mà mọi chính sách tính phí thực sự cần và kết quả mà caller cần nhận. Không nên đưa toàn bộ entity hoặc kiểu riêng của từng thuật toán vào hợp đồng nếu không cần.

```java
record ShippingInput(
    Money orderTotal,
    Weight parcelWeight,
    Distance distance,
    CustomerTier customerTier
) {}

interface ShippingFeeStrategy {
    Money calculate(ShippingInput input);
}
```

Hợp đồng có thể quy định:

- `input` không null và chứa các giá trị hợp lệ theo miền nghiệp vụ.
- Kết quả là phí giao hàng cùng loại tiền với tổng tiền đơn hàng.
- Phí không âm.
- Chiến lược không sửa dữ liệu đầu vào.
- Nếu thiếu dữ liệu cần thiết cho một chính sách, lỗi được biểu diễn theo hợp đồng đã thống nhất.

Hợp đồng này mô tả điều Context cần. Nó không nói chiến lược phải dùng bảng giá, công thức hoặc cấu trúc dữ liệu nào.

## 4. Tách các thuật toán thành Strategy

Mỗi implementation tập trung vào một chính sách:

```java
final class StandardShippingStrategy implements ShippingFeeStrategy {
    private final Money ratePerKg;

    StandardShippingStrategy(Money ratePerKg) {
        this.ratePerKg = Objects.requireNonNull(ratePerKg);
    }

    @Override
    public Money calculate(ShippingInput input) {
        return ratePerKg.multiply(input.parcelWeight().inKilograms());
    }
}

final class ExpressShippingStrategy implements ShippingFeeStrategy {
    private final Money ratePerKg;
    private final Money surcharge;

    ExpressShippingStrategy(Money ratePerKg, Money surcharge) {
        this.ratePerKg = Objects.requireNonNull(ratePerKg);
        this.surcharge = Objects.requireNonNull(surcharge);
    }

    @Override
    public Money calculate(ShippingInput input) {
        return ratePerKg.multiply(input.parcelWeight().inKilograms())
            .add(surcharge);
    }
}

final class FreeShippingStrategy implements ShippingFeeStrategy {
    private final Money threshold;
    private final ShippingFeeStrategy fallback;

    FreeShippingStrategy(Money threshold, ShippingFeeStrategy fallback) {
        this.threshold = Objects.requireNonNull(threshold);
        this.fallback = Objects.requireNonNull(fallback);
    }

    @Override
    public Money calculate(ShippingInput input) {
        if (input.orderTotal().isGreaterThanOrEqualTo(threshold)) {
            return Money.zero(input.orderTotal().currency());
        }
        return fallback.calculate(input);
    }
}
```

Mỗi chiến lược sở hữu công thức và cấu hình riêng. `FreeShippingStrategy` có thể kết hợp một chiến lược khác làm fallback khi đơn chưa đạt ngưỡng. Composition này giúp tái sử dụng chính sách cơ sở mà không cần kế thừa hoặc sao chép công thức.

Trong mã thực tế, cần bảo đảm các giá trị tiền tệ cùng loại, làm tròn theo quy tắc đã công bố và xử lý các biên như trọng lượng bằng không hoặc khoảng cách ngoài vùng phục vụ. Ví dụ trên minh họa cấu trúc; các quy tắc nghiệp vụ cụ thể phải được xác định trong hợp đồng của module.

## 5. Context điều phối nhưng không chứa thuật toán

`ShippingService` nhận Strategy qua constructor và sử dụng hợp đồng:

```java
final class ShippingService {
    private final ShippingFeeStrategy strategy;

    ShippingService(ShippingFeeStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy, "strategy");
    }

    Money calculateFee(ShippingInput input) {
        return strategy.calculate(input);
    }
}
```

Context không cần nhánh `if/else` cho từng cách tính. Nó thực hiện trách nhiệm điều phối và dựa vào hợp đồng `ShippingFeeStrategy`. Khi thêm `RegionalShippingStrategy`, không cần sửa Context nếu chiến lược mới tuân thủ hợp đồng và việc lựa chọn được cấu hình ở nơi phù hợp.

Không nên chuyển mọi logic sang Strategy rồi để Context trở thành lớp rỗng không có trách nhiệm. Context vẫn có thể kiểm tra quyền, xác định thời điểm tính phí, phối hợp với đơn hàng và lưu kết quả. Phần được tách chỉ là thuật toán/chính sách có thể thay thế.

## 6. Chọn Strategy theo cấu hình hoặc ngữ cảnh

Có nhiều cách lựa chọn chiến lược. Cách đơn giản nhất là composition root cung cấp một implementation cố định:

```java
ShippingFeeStrategy strategy = new StandardShippingStrategy(ratePerKg);
ShippingService shipping = new ShippingService(strategy);
```

Nếu chính sách được chọn theo yêu cầu của người dùng hoặc đơn hàng, có thể dùng một selector/factory:

```java
final class ShippingStrategySelector {
    private final Map<ShippingType, ShippingFeeStrategy> strategies;

    ShippingStrategySelector(Map<ShippingType, ShippingFeeStrategy> strategies) {
        this.strategies = Map.copyOf(strategies);
    }

    ShippingFeeStrategy select(ShippingType type) {
        ShippingFeeStrategy strategy = strategies.get(type);
        if (strategy == null) {
            throw new UnsupportedShippingTypeException(type);
        }
        return strategy;
    }
}
```

Use case lấy Strategy phù hợp rồi sử dụng:

```java
final class CreateShipmentQuote {
    private final ShippingStrategySelector selector;

    CreateShipmentQuote(ShippingStrategySelector selector) {
        this.selector = selector;
    }

    Money quote(ShippingType type, ShippingInput input) {
        return selector.select(type).calculate(input);
    }
}
```

Selector chịu trách nhiệm ánh xạ loại chính sách sang implementation. Nếu danh sách chiến lược thay đổi, phần lựa chọn có thể được cập nhật mà không làm thuật toán của từng chiến lược bị trộn lẫn với nhau.

Với chính sách nhạy cảm như quyền truy cập hoặc giá theo hợp đồng, không nên tin trực tiếp một chuỗi do client gửi lên để chọn Strategy. Hãy xác thực lựa chọn theo quyền, trạng thái và chính sách được phép ở phía server.

## 7. Strategy khác với một chuỗi if/else như thế nào?

Một chuỗi điều kiện không luôn là vấn đề. Nếu chỉ có hai trường hợp nhỏ, ổn định và không có khả năng mở rộng, `if/else` có thể dễ hiểu hơn. Strategy hữu ích khi các biến thể có logic đủ độc lập hoặc có thể được thêm/thay đổi riêng.

| Tiêu chí | If/else trong một service | Strategy pattern |
|---|---|---|
| Vị trí thuật toán | Tập trung trong một phương thức hoặc class | Mỗi biến thể có implementation riêng |
| Mở rộng biến thể | Thường phải sửa nhánh điều kiện | Có thể thêm Strategy mới và cấu hình lựa chọn |
| Kiểm thử | Test có thể cần bao phủ nhiều nhánh trong cùng service | Có thể kiểm thử từng Strategy riêng và Context qua hợp đồng |
| Lựa chọn lúc chạy | Điều kiện nằm trực tiếp trong service | Selector hoặc composition root chọn implementation |
| Chi phí cấu trúc | Ít class và abstraction hơn | Có thêm interface, implementation và cấu hình |
| Phù hợp | Ít biến thể, logic nhỏ và ổn định | Nhiều chính sách độc lập, thay đổi thường xuyên hoặc cần thay thế |

Không nên chuyển một `if` đơn giản thành năm class chỉ để giảm số dòng trong service. Hãy xem xét số biến thể, tốc độ thay đổi, khả năng kiểm thử và ý nghĩa của hợp đồng.

## 8. Strategy và Dependency Injection

Strategy mô tả cách đóng gói các thuật toán có thể thay thế; Dependency Injection cung cấp implementation cho Context. Hai kỹ thuật thường được kết hợp:

- Strategy định nghĩa hợp đồng chung và các biến thể.
- DI đưa một biến thể phù hợp vào Context.
- Composition root hoặc selector quyết định implementation được dùng.

Có thể dùng DI container để đăng ký nhiều Strategy theo key, hoặc tạo map trong bootstrap. Không bắt buộc phải dùng framework. Constructor injection thủ công cũng đủ nếu graph đơn giản.

Điều cần tránh là để Context tự tạo các class cụ thể hoặc tự truy cập container toàn cục. Khi đó Context lại biết các implementation và việc thay đổi chiến lược vẫn có thể buộc nó sửa.

## 9. Strategy và Open/Closed Principle

Strategy có thể hỗ trợ Open/Closed Principle (OCP): module sử dụng hợp đồng có thể mở rộng bằng implementation mới mà không cần sửa logic ổn định của Context. Tuy nhiên, OCP không có nghĩa hệ thống không bao giờ phải sửa code cũ.

Khi thêm một chính sách mới, vẫn có thể cần:

- Đăng ký Strategy mới tại composition root.
- Thêm giá trị vào enum hoặc cấu hình lựa chọn nếu mô hình lựa chọn yêu cầu.
- Cập nhật validation hoặc quyền cho phép sử dụng chính sách mới.
- Thay đổi hợp đồng nếu nhu cầu mới thực sự khác ngữ nghĩa cũ.

Mục tiêu là hạn chế sửa đổi vào nơi không sở hữu biến thể. Context không phải biết công thức mới; selector có thể cần cập nhật để cho phép lựa chọn. Nếu lựa chọn được cấu hình bằng registry/plugin, việc đăng ký có thể diễn ra độc lập hơn, nhưng hệ thống vẫn cần kiểm soát tính hợp lệ và tương thích.

## 10. Khi không nên dùng Strategy

Strategy có thể là overengineering nếu:

- Chỉ có một thuật toán ổn định và không có lý do thực tế để thay thế.
- Các nhánh điều kiện rất nhỏ, không có logic độc lập hoặc dữ liệu cấu hình riêng.
- Các biến thể không thực sự cùng một hợp đồng; interface chung phải chứa nhiều tham số không liên quan hoặc trả kết quả mơ hồ.
- Việc tạo class và đăng ký strategy làm luồng xử lý khó theo dõi hơn.
- Khác biệt chỉ là một giá trị cấu hình đơn giản, có thể biểu diễn bằng dữ liệu thay vì class riêng.

Ví dụ, nếu chỉ có một ngưỡng miễn phí vận chuyển thay đổi theo môi trường, cấu hình `freeShippingThreshold` có thể đủ. Không cần tạo một Strategy riêng chỉ để đọc một con số. Nếu sau này chính sách miễn phí có nhiều điều kiện, ngoại lệ theo khu vực và ưu tiên khách hàng, tách Strategy có thể trở nên hợp lý.

## 11. Quản lý trạng thái và vòng đời của Strategy

Strategy thường phù hợp khi stateless: mỗi lần gọi nhận input và trả kết quả, không giữ trạng thái theo request. Khi đó, một implementation có thể được dùng chung an toàn nếu nó thực sự thread-safe.

Nếu Strategy có trạng thái, cần xác định:

- Trạng thái đó là cấu hình bất biến hay dữ liệu thay đổi theo từng request?
- Có thể dùng chung một instance giữa nhiều thread không?
- Ai khởi tạo, reset và giải phóng tài nguyên?
- Trạng thái có được giữ giữa các lần gọi hoặc các khách hàng khác nhau không?
- Khi thay Strategy, trạng thái hiện tại được chuyển giao hay khởi tạo lại?

Không nên lưu dữ liệu riêng của một đơn hàng trong field của Strategy singleton. Điều đó có thể làm các request ảnh hưởng lẫn nhau. Hãy truyền dữ liệu theo tham số hoặc dùng instance có scope phù hợp nếu trạng thái là cần thiết.

## 12. Hợp đồng chung và khả năng thay thế

Các Strategy phải cùng đáp ứng hợp đồng, không chỉ có cùng chữ ký. Với `ShippingFeeStrategy`, cần xác định:

- Tiền điều kiện: dữ liệu đầu vào hợp lệ, đơn vị đo và loại tiền được xác định.
- Hậu điều kiện: trả phí không âm, đúng loại tiền và theo chính sách được chọn.
- Bất biến: không sửa `ShippingInput` hoặc trạng thái đơn hàng.
- Lỗi: vùng giao hàng không hỗ trợ, thiếu dữ liệu hoặc cấu hình sai được biểu diễn rõ.
- Tác dụng phụ: việc tính báo giá không tự đặt chỗ hoặc tạo giao dịch nếu hợp đồng chỉ yêu cầu tính toán.

Nếu một Strategy trả phí bằng loại tiền khác, sửa đơn hàng hoặc gửi yêu cầu đặt chỗ trong khi các Strategy khác chỉ tính toán, chúng không còn có cùng ngữ nghĩa. Hãy tách capability hoặc làm rõ hợp đồng thay vì che giấu khác biệt dưới một interface chung.

## 13. Kiểm thử Strategy và hợp đồng

Nên kết hợp các mức kiểm thử:

| Loại kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit test từng Strategy | Xác minh thuật toán/chính sách cụ thể | Express fee gồm phí theo trọng lượng và phụ phí |
| Contract test | Mọi Strategy tuân thủ cùng cam kết | Phí không âm, đúng loại tiền, không sửa input |
| Unit test Context | Context gọi Strategy được cung cấp và sử dụng kết quả đúng | `ShippingService` trả kết quả của strategy đã inject |
| Test selector | Loại chính sách được ánh xạ đúng và trường hợp không hỗ trợ được xử lý | `EXPRESS` chọn `ExpressShippingStrategy` |
| Integration test | Cấu hình và lắp ghép hoạt động như dự kiến | Application context đăng ký đủ các Strategy |

Ví dụ test một chiến lược:

```java
@Test
void expressStrategyAddsSurcharge() {
    ShippingFeeStrategy strategy = new ExpressShippingStrategy(
        money("2.00", "USD"),
        money("5.00", "USD")
    );
    ShippingInput input = shippingInput(weight("3.0", "kg"));

    Money fee = strategy.calculate(input);

    assertEquals(money("11.00", "USD"), fee);
}
```

Contract test có thể chạy cùng bộ assertion trên mọi implementation. Ngoài kết quả số học, hãy kiểm tra biên, loại tiền, dữ liệu thiếu, lỗi và việc không sửa input. Test selector xác minh lựa chọn chính sách; nó không thay thế test thuật toán.

## 14. Refactor từ điều kiện sang Strategy

Khi một service có nhiều nhánh chính sách, có thể refactor từng bước:

1. **Ghi nhận hành vi hiện tại.** Liệt kê các nhánh, đầu vào, kết quả, lỗi và trường hợp biên.
2. **Tìm phần biến thiên.** Xác định đoạn thuật toán thay đổi độc lập với luồng điều phối.
3. **Định nghĩa hợp đồng nhỏ.** Chọn tham số và kết quả chung theo ngữ nghĩa caller cần.
4. **Tách từng implementation.** Di chuyển logic của mỗi nhánh vào Strategy tương ứng mà vẫn giữ kết quả hiện tại.
5. **Đưa Strategy vào Context.** Thay nhánh điều kiện bằng lời gọi qua hợp đồng.
6. **Tạo selector nếu cần.** Tách việc chọn chính sách khỏi việc thực thi thuật toán.
7. **Kiểm thử tương đương.** Chạy cùng các trường hợp trước và sau refactor để phát hiện thay đổi ngoài ý muốn.
8. **Đánh giá chi phí.** Nếu số class hoặc indirection tăng mà không cô lập được thay đổi, cân nhắc giữ giải pháp đơn giản hơn.

Không nên đồng thời thay đổi công thức nghiệp vụ khi chỉ đang tách cấu trúc. Giữ kết quả tương đương trước giúp phân biệt lỗi do refactor với thay đổi chính sách.

## 15. Ví dụ khác: chính sách định tuyến thông báo

Một hệ thống có thể gửi thông báo qua email, SMS hoặc push notification. Nếu `NotificationService` chứa mọi chi tiết gửi trong một switch, nó phụ thuộc vào các SDK và cấu hình của từng kênh.

Có thể định nghĩa `NotificationChannel` với thao tác gửi một `NotificationMessage`. Các adapter `EmailChannel`, `SmsChannel` và `PushChannel` triển khai hợp đồng. Context chịu trách nhiệm xác định thông báo cần gửi và gọi channel phù hợp; adapter chịu trách nhiệm giao tiếp với provider.

Tuy nhiên, không nên ép ba kênh vào một hợp đồng nếu semantics khác nhau đáng kể. Ví dụ SMS có giới hạn độ dài và chi phí theo phân đoạn, push cần device token, email có tiêu đề và nội dung HTML. Có thể dùng một mô hình thông điệp chung ở mức nghiệp vụ và các capability/adapter riêng cho dữ liệu đặc thù. Hợp đồng phải phản ánh điểm chung thực sự, không che giấu khác biệt quan trọng.

## Ghi nhớ

Strategy tách các thuật toán hoặc chính sách có cùng mục đích thành những implementation tuân theo một hợp đồng chung. Context sử dụng hợp đồng qua composition, còn composition root hoặc selector chọn chiến lược theo cấu hình/ngữ cảnh. Mẫu này giúp thêm hoặc thay biến thể mà không nhúng mọi nhánh vào một service, đồng thời hỗ trợ kiểm thử độc lập. Chỉ dùng Strategy khi có điểm biến thiên thực sự; với quy tắc nhỏ, ổn định hoặc chỉ khác một giá trị cấu hình, giải pháp trực tiếp có thể đơn giản hơn. Các Strategy phải giữ cùng ngữ nghĩa, tiền điều kiện, hậu điều kiện và invariant; cần quản lý trạng thái, vòng đời và lựa chọn implementation rõ ràng.
