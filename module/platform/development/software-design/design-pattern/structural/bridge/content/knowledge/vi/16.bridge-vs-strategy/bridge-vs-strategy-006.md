# Nhận diện trường hợp một chiều thuật toán chỉ cần Strategy

## Khi nào một interface và một nhóm thuật toán là đủ?

Không phải mọi thiết kế có composition và một interface đều cần Bridge. Nếu hệ thống chỉ có **một context** cần lựa chọn giữa nhiều cách thực hiện cùng một nhiệm vụ, và các cách thực hiện đó là những thuật toán có thể thay thế cho nhau, **Strategy** thường là mẫu phù hợp.

Ví dụ, một ứng dụng bán hàng cần tính phí giao hàng. Quy tắc tính phí có thể thay đổi theo lựa chọn của khách hàng:

- Giao hàng tiêu chuẩn tính phí theo vùng và khối lượng.
- Giao hàng nhanh có phụ phí cố định.
- Giao hàng miễn phí áp dụng khi đơn hàng đạt điều kiện khuyến mãi.

Context `ShippingCostCalculator` cần một kết quả phí giao hàng. Nó không cần một hệ phân cấp abstraction riêng cho từng loại đơn hàng và một hệ phân cấp implementation riêng cho từng cách tính phí. Nó chỉ cần một thuật toán được chọn để tính cùng một kết quả.

Đó là dấu hiệu của Strategy: đóng gói mỗi thuật toán sau một interface chung, rồi để context sử dụng một strategy được cung cấp hoặc chọn tại thời điểm chạy.

## Nhận diện số chiều biến thể

Hãy liệt kê những gì có thể thay đổi độc lập trong bài toán. Đừng đếm số interface hoặc số lớp; hãy đếm các chiều thay đổi thực sự trong miền nghiệp vụ.

| Dấu hiệu | Một chiều thuật toán – Strategy | Hai chiều độc lập – cân nhắc Bridge |
|---|---|---|
| Thành phần ổn định | Một context có mục tiêu tương đối ổn định. | Một abstraction có API nghiệp vụ riêng. |
| Điều thay đổi | Cách thực hiện một nhiệm vụ, ví dụ thuật toán tính phí. | Cả các biến thể abstraction và các cách thực hiện phía dưới nó. |
| Quan hệ giữa các biến thể | Các strategy thay thế nhau cho cùng một điểm mở rộng. | Có thể kết hợp nhiều biến thể ở hai phía theo các tổ hợp hợp lệ. |
| Điều client lựa chọn | Một strategy cho context. | Một abstraction cụ thể và một implementor tương thích. |
| Mở rộng điển hình | Thêm thuật toán mới mà không sửa context. | Thêm loại abstraction hoặc cách triển khai mà không nhân đôi lớp tổ hợp. |

Một câu hỏi thực tế giúp quyết định: *Nếu thêm một thuật toán mới, tôi chỉ cần thêm một Strategy và cấu hình nó cho context hiện tại, hay tôi còn phải mở rộng một họ abstraction có API và vòng đời riêng?* Nếu câu trả lời chỉ là thêm một thuật toán, Strategy thường đã đủ.

Bridge có thể cũng chứa một interface và dùng composition, nhưng mục tiêu của nó là giữ hai hệ phân cấp có thể phát triển độc lập. Strategy tập trung vào việc hoán đổi một hành vi hoặc thuật toán trong một context. Cấu trúc mã có thể giống nhau; lý do thiết kế mới là điều phân biệt hai mẫu.

## Ví dụ Java: lựa chọn thuật toán tính phí giao hàng

Giả sử mọi cách tính phí đều nhận cùng một dữ liệu đầu vào và trả về số tiền theo cùng một đơn vị tiền tệ. Hợp đồng Strategy có thể được viết như sau:

```java
import java.math.BigDecimal;

final class ShippingOrder {
    private final BigDecimal subtotal;
    private final BigDecimal weightKg;
    private final String zone;

    ShippingOrder(BigDecimal subtotal, BigDecimal weightKg, String zone) {
        if (subtotal == null || weightKg == null || zone == null) {
            throw new NullPointerException("Order fields must not be null");
        }
        if (subtotal.signum() < 0 || weightKg.signum() < 0) {
            throw new IllegalArgumentException("Amounts and weight must be non-negative");
        }
        this.subtotal = subtotal;
        this.weightKg = weightKg;
        this.zone = zone;
    }

    BigDecimal subtotal() { return subtotal; }
    BigDecimal weightKg() { return weightKg; }
    String zone() { return zone; }
}

// Strategy: một hợp đồng cho các thuật toán tính phí có thể thay thế.
interface ShippingCostStrategy {
    BigDecimal calculate(ShippingOrder order);
}

final class StandardShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        BigDecimal base = order.zone().equals("REMOTE")
                ? new BigDecimal("5.00")
                : new BigDecimal("2.00");
        return base.add(order.weightKg().multiply(new BigDecimal("0.50")));
    }
}

final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        BigDecimal base = order.zone().equals("REMOTE")
                ? new BigDecimal("12.00")
                : new BigDecimal("8.00");
        return base.add(order.weightKg().multiply(new BigDecimal("1.20")));
    }
}

final class FreeShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        if (order.subtotal().compareTo(new BigDecimal("500.00")) >= 0) {
            return BigDecimal.ZERO;
        }
        // Không đủ điều kiện khuyến mãi thì áp dụng mức phí tiêu chuẩn.
        return new StandardShipping().calculate(order);
    }
}

// Context: điều phối một nhiệm vụ và ủy quyền phần thuật toán.
final class ShippingCostCalculator {
    private final ShippingCostStrategy strategy;

    ShippingCostCalculator(ShippingCostStrategy strategy) {
        if (strategy == null) {
            throw new NullPointerException("strategy");
        }
        this.strategy = strategy;
    }

    BigDecimal calculate(ShippingOrder order) {
        if (order == null) {
            throw new NullPointerException("order");
        }
        return strategy.calculate(order);
    }
}

public class StrategyShippingDemo {
    public static void main(String[] args) {
        ShippingOrder order = new ShippingOrder(
                new BigDecimal("650.00"),
                new BigDecimal("3.5"),
                "CITY");

        ShippingCostCalculator standard =
                new ShippingCostCalculator(new StandardShipping());
        ShippingCostCalculator express =
                new ShippingCostCalculator(new ExpressShipping());
        ShippingCostCalculator free =
                new ShippingCostCalculator(new FreeShipping());

        System.out.println("Standard: " + standard.calculate(order));
        System.out.println("Express: " + express.calculate(order));
        System.out.println("Free: " + free.calculate(order));
    }
}
```

Trong ví dụ:

- `ShippingCostStrategy` là Strategy interface.
- `StandardShipping`, `ExpressShipping` và `FreeShipping` là Concrete Strategy.
- `ShippingCostCalculator` là Context.
- `ShippingOrder` là dữ liệu đầu vào chung cho các thuật toán.

Context không cần biết công thức chi tiết. Nó chỉ kiểm tra đầu vào ở mức chung rồi gọi `strategy.calculate(order)`. Mỗi thuật toán tự thực hiện quy tắc của mình và tuân thủ cùng hợp đồng: với một đơn hàng hợp lệ, trả về phí giao hàng; `FreeShipping` áp dụng mức 0 khi đủ điều kiện khuyến mãi và dùng mức tiêu chuẩn nếu không đủ điều kiện.

Các con số chỉ nhằm minh họa cấu trúc. Trong ứng dụng thật, mức phí, đơn vị tiền tệ, làm tròn và điều kiện khuyến mãi cần được xác định theo quy tắc nghiệp vụ cụ thể.

## Thay thế Strategy khi chạy

Nếu người dùng chọn phương thức giao hàng tại checkout, ứng dụng có thể chọn strategy tương ứng rồi cung cấp cho context. Context không cần thay đổi khi có strategy mới.

```java
enum ShippingMode {
    STANDARD,
    EXPRESS,
    FREE
}

final class ShippingStrategyFactory {
    private ShippingStrategyFactory() {}

    static ShippingCostStrategy create(ShippingMode mode) {
        switch (mode) {
            case STANDARD:
                return new StandardShipping();
            case EXPRESS:
                return new ExpressShipping();
            case FREE:
                return new FreeShipping();
            default:
                throw new IllegalArgumentException("Unsupported shipping mode: " + mode);
        }
    }
}
```

Factory là nơi ánh xạ lựa chọn cấu hình sang strategy cụ thể. Nếu danh sách thuật toán được nạp từ dependency injection hoặc registry, có thể thay factory bằng cơ chế đó. Dù chọn cách nào, `ShippingCostCalculator` vẫn chỉ phụ thuộc vào interface Strategy.

Có thể thay strategy trên cùng một context nếu nghiệp vụ cho phép:

```java
final class ConfigurableShippingCalculator {
    private ShippingCostStrategy strategy;

    ConfigurableShippingCalculator(ShippingCostStrategy initialStrategy) {
        setStrategy(initialStrategy);
    }

    void setStrategy(ShippingCostStrategy strategy) {
        if (strategy == null) {
            throw new NullPointerException("strategy");
        }
        this.strategy = strategy;
    }

    BigDecimal calculate(ShippingOrder order) {
        if (order == null) {
            throw new NullPointerException("order");
        }
        return strategy.calculate(order);
    }
}
```

Thay đổi strategy trong lúc chạy hữu ích khi người dùng có thể đổi phương thức giao hàng trước khi xác nhận đơn. Nếu một context được nhiều luồng dùng chung, cần xác định chính sách đồng bộ và tránh thay strategy giữa chừng trong một quy trình tính toán cần nhất quán.

## Khi nào Strategy đã đủ?

Các dấu hiệu dưới đây cho thấy một chiều thuật toán có thể chỉ cần Strategy:

1. **Một nhiệm vụ ổn định, nhiều cách làm:** context luôn cần tính phí, sắp xếp, nén, xác thực hoặc định tuyến; phần thay đổi là thuật toán.
2. **Các lựa chọn cùng một hợp đồng:** mọi thuật toán nhận dữ liệu có cùng ý nghĩa và trả kết quả có cùng ý nghĩa.
3. **Các thuật toán có thể thay thế:** client có thể chọn một strategy mà không cần thay đổi cấu trúc hoặc API nghiệp vụ của context.
4. **Không có một họ abstraction thứ hai cần quản lý:** không cần tạo nhiều loại context có API và vòng đời riêng, mỗi loại lại cần kết hợp với nhiều họ implementation.
5. **Thêm thuật toán không làm nổ lớp tổ hợp:** chỉ cần thêm một Concrete Strategy và đăng ký hoặc cấu hình nó.

Ví dụ điển hình khác gồm các chiến lược sắp xếp danh sách, cách nén dữ liệu, cách xác thực thông tin đăng nhập, cách tính thuế hoặc cách chọn tuyến giao hàng. Nếu các lựa chọn chỉ là thuật toán thay thế cho một nhiệm vụ, Strategy thường diễn đạt ý định rõ ràng hơn Bridge.

## Khi nào bài toán đã có hai chiều và nên cân nhắc Bridge?

Hãy thay đổi ví dụ: ngoài cách tính phí, hệ thống còn có nhiều loại quy trình giao hàng với API nghiệp vụ khác nhau:

- `DomesticDelivery` quản lý mã bưu chính, vùng nội địa và xác nhận giao hàng.
- `InternationalDelivery` quản lý quốc gia, khai báo hải quan và chứng từ.
- Mỗi quy trình có thể dùng nhiều cách định tuyến hoặc nhà vận chuyển khác nhau: `EconomyCarrier`, `PriorityCarrier`, `GreenCarrier`.

Ở đây, cả loại quy trình giao hàng và cách thực hiện vận chuyển đều có biến thể riêng. Nếu chúng cần phát triển độc lập và có thể kết hợp theo nhiều tổ hợp, Bridge có thể phù hợp: abstraction giao hàng giữ tham chiếu đến một implementor vận chuyển qua interface. `DomesticDelivery` và `InternationalDelivery` mở rộng abstraction; `EconomyCarrier`, `PriorityCarrier` và `GreenCarrier` hiện thực implementor.

Strategy vẫn có thể được dùng bên trong Bridge cho một điểm quyết định thuật toán. Hai mẫu không loại trừ nhau. Nhưng nếu chỉ có một `ShippingCostCalculator` chọn giữa `StandardShipping`, `ExpressShipping` và `FreeShipping`, việc tạo thêm một hệ phân cấp abstraction và một hệ phân cấp implementation sẽ tăng độ phức tạp mà không giải quyết thêm chiều thay đổi nào.

| Câu hỏi | Nếu chỉ có Strategy | Nếu cần Bridge |
|---|---|---|
| Có bao nhiêu context nghiệp vụ cần mô hình hóa? | Một context hoặc một API ổn định. | Nhiều biến thể abstraction có trách nhiệm riêng. |
| Phần nào thay đổi? | Thuật toán được context lựa chọn. | Abstraction và cách thực hiện thay đổi độc lập. |
| Cách ghép | Context giữ một Strategy. | Abstraction giữ một Implementor; hai phía có thể mở rộng riêng. |
| Thêm một biến thể | Thêm Concrete Strategy. | Thêm Refined Abstraction hoặc Concrete Implementor ở phía tương ứng. |
| Rủi ro nếu dùng Bridge quá sớm | Tạo lớp và interface không cần thiết. | Không áp dụng nếu không có chiều biến thể thứ hai. |

## Strategy có thể là một phần của Bridge

Một Bridge có thể ủy quyền cho Implementor, và Implementor đó có thể được chọn từ một tập thuật toán Strategy. Ví dụ, `Report` là Abstraction; `ReportRenderer` là Implementor; `HtmlRenderer` là một Concrete Implementor. Bên trong `HtmlRenderer`, có thể dùng `TableLayoutStrategy` để chọn cách bố trí bảng.

```mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +render()
    }
    class ReportRenderer {
        <<interface>>
        +render(data)
    }
    class HtmlRenderer {
        -TableLayoutStrategy layout
        +render(data)
    }
    class PdfRenderer
    class TableLayoutStrategy {
        <<interface>>
        +layout(rows)
    }
    class CompactLayout
    class AccessibleLayout

    Report --> ReportRenderer : Bridge
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. PdfRenderer
    HtmlRenderer --> TableLayoutStrategy : Strategy
    TableLayoutStrategy <|.. CompactLayout
    TableLayoutStrategy <|.. AccessibleLayout
```

Bridge trả lời câu hỏi: *báo cáo được kết xuất qua họ backend nào?* Strategy bên trong `HtmlRenderer` trả lời câu hỏi: *HTML sắp xếp bảng theo thuật toán nào?* Hai quyết định nằm ở hai mức khác nhau.

## Những lỗi thiết kế thường gặp

- **Dùng Bridge cho một điểm thay đổi thuật toán:** tạo thêm abstraction và implementor trong khi chỉ cần một context và một Strategy.
- **Gọi Strategy là Bridge chỉ vì có composition:** composition là kỹ thuật; ý định và số chiều biến thể mới quyết định mẫu.
- **Để Strategy phụ thuộc vào context cụ thể:** thuật toán khó tái sử dụng và không còn là một lựa chọn thay thế độc lập.
- **Các Strategy có hợp đồng khác nhau:** context phải kiểm tra kiểu cụ thể hoặc ép kiểu, làm mất khả năng thay thế.
- **Nhồi mọi nhánh vào một Strategy lớn:** một lớp có nhiều `if` theo chế độ có thể cho thấy các thuật toán chưa được tách.
- **Chọn Strategy bằng nhiều điều kiện rải rác:** quy tắc lựa chọn nên tập trung ở cấu hình, factory hoặc một nơi điều phối rõ ràng.
- **Tạo Bridge chỉ để dự phòng tương lai:** nếu chưa có chiều abstraction thứ hai và không có lý do thực tế để tách, cấu trúc thêm có thể làm mã khó hiểu hơn.

## Quy trình quyết định

1. Mô tả nhiệm vụ mà client cần thực hiện bằng một câu.
2. Liệt kê các thuật toán thay thế cho nhiệm vụ đó.
3. Kiểm tra xem mọi thuật toán có thể tuân theo cùng một interface và cùng ngữ nghĩa không.
4. Xác định có một chiều biến thể khác với API nghiệp vụ và vòng đời riêng hay không.
5. Nếu chỉ có một chiều thuật toán, tạo Strategy và Context tối thiểu.
6. Nếu có hai chiều độc lập, đánh giá Bridge; nếu cả hai mẫu giải quyết hai quyết định khác nhau, có thể kết hợp chúng.
7. Viết kiểm thử để xác nhận Context sử dụng đúng Strategy và các chiến lược có thể thay thế mà không làm thay đổi hợp đồng của client.

## Ghi nhớ

Khi một context chỉ cần lựa chọn giữa nhiều thuật toán cùng thực hiện một nhiệm vụ, Strategy thường là đủ: đóng gói mỗi thuật toán sau một interface và ủy quyền từ context. Bridge phù hợp khi có thêm một chiều abstraction cần phát triển độc lập với họ cách thực hiện. Đừng quyết định dựa trên số interface hay việc mã có composition; hãy nhìn vào những chiều thay đổi thực sự và lý do cần tách chúng.
