# So sánh hai chiều abstraction và implementation với họ thuật toán thay thế của Strategy

**Bridge (Cầu nối)** và **Strategy (Chiến lược)** đều có thể dùng interface và composition để ủy quyền công việc. Vì có hình dạng mã nguồn khá giống nhau, hai mẫu thường bị nhầm lẫn. Điểm phân biệt nằm ở vấn đề thiết kế mà chúng giải quyết: Bridge tách **hai chiều biến thể độc lập** thành hai hệ phân cấp; Strategy đóng gói **một họ thuật toán có thể thay thế** để một context lựa chọn cách thực hiện.

Bridge giúp phần abstraction và phần implementation phát triển riêng. Strategy giúp thay đổi thuật toán hoặc chính sách thực hiện một hành vi mà không phải sửa logic của context. Hiểu rõ điều gì đang biến đổi trong hệ thống sẽ giúp chọn đúng mẫu, tránh tạo thêm cấu trúc không cần thiết.

## 1. Hai mẫu giải quyết hai bài toán khác nhau

Hãy xét hai tình huống.

**Tình huống A: nhiều hình dạng và nhiều cách vẽ.** Ứng dụng có hình tròn, hình chữ nhật và hình tam giác. Mỗi hình có thể được vẽ bằng renderer vector, raster hoặc renderer của một nền tảng cụ thể. Loại hình và công nghệ vẽ là hai chiều thay đổi độc lập. Nếu kế thừa để tạo một lớp cho từng cặp, số lớp kết hợp sẽ tăng nhanh. Bridge tách `Shape` khỏi `Renderer`.

**Tình huống B: nhiều chính sách giảm giá.** Một quy trình thanh toán cần áp dụng giảm giá thường, giảm giá thành viên hoặc giảm giá theo mùa. Quy trình thanh toán vẫn giữ nguyên; chỉ thuật toán tính giá thay đổi. Strategy đóng gói mỗi chính sách trong một đối tượng riêng và cho phép `Checkout` sử dụng chính sách được chọn.

| Khía cạnh | Bridge | Strategy |
|---|---|---|
| Ý định chính | Tách hai chiều biến thể để chúng phát triển độc lập. | Đóng gói một họ thuật toán có thể thay thế. |
| Cấu trúc trọng tâm | Abstraction + Implementor, thường có hai hệ phân cấp. | Context + Strategy interface + các Concrete Strategy. |
| Điều gì thay đổi? | Cả loại abstraction và cách triển khai nền tảng. | Cách thực hiện một hành vi hoặc chính sách trong context. |
| Quan hệ chính | Abstraction giữ một Implementor và ủy quyền thao tác nền tảng. | Context giữ một Strategy và ủy quyền thuật toán. |
| Khi thêm biến thể | Có thể thêm abstraction hoặc implementation mà không phải tạo lớp cho mọi cặp. | Thêm một thuật toán mới mà không phải sửa context nếu hợp đồng đã đủ. |
| Câu hỏi dẫn đường | “Hai chiều nào cần thay đổi độc lập?” | “Có những thuật toán nào có thể thay thế cho cùng một hành vi?” |

## 2. Bridge: hai hệ phân cấp thay đổi độc lập

Trong Bridge, Abstraction cung cấp API cấp cao cho Client. Nó giữ một tham chiếu đến Implementor và ủy quyền các thao tác nền tảng qua hợp đồng đó.

Các vai trò thường gặp:

- **Abstraction:** định nghĩa thao tác cấp cao và giữ tham chiếu đến Implementor.
- **Refined Abstraction:** mở rộng hoặc chuyên biệt hóa hành vi cấp cao.
- **Implementor:** định nghĩa hợp đồng cho thao tác nền tảng.
- **Concrete Implementor:** hiện thực hợp đồng theo thiết bị, nền tảng hoặc công nghệ cụ thể.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        +draw()
    }
    class Circle {
        <<Refined Abstraction>>
        -radius
        +draw()
    }
    class Rectangle {
        <<Refined Abstraction>>
        -width
        -height
        +draw()
    }
    class Renderer {
        <<Implementor>>
        +drawCircle(int)
        +drawRectangle(int,int)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

Hai chiều có thể được mở rộng riêng:

- Thêm `Triangle extends Shape` để bổ sung một loại hình.
- Thêm `SvgRenderer implements Renderer` để bổ sung một cách vẽ.

Khi contract đủ ổn định, `Triangle` không cần biết renderer cụ thể; `SvgRenderer` không cần biết Client nào đang yêu cầu vẽ. Một đối tượng `Triangle` có thể kết hợp với `VectorRenderer`, `RasterRenderer` hoặc `SvgRenderer`.

## 3. Ví dụ Java cho Bridge

Ví dụ sau minh họa hai chiều: loại hình và cách vẽ. Có thể lưu thành `BridgeExample.java`.

```java
import java.util.Objects;

public final class BridgeExample {
    interface Renderer {
        void drawCircle(int radius);
        void drawRectangle(int width, int height);
    }

    static final class VectorRenderer implements Renderer {
        public void drawCircle(int radius) {
            System.out.println("Draw vector circle, radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            System.out.println(
                    "Draw vector rectangle " + width + "x" + height);
        }
    }

    static final class RasterRenderer implements Renderer {
        public void drawCircle(int radius) {
            System.out.println("Draw raster circle, radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            System.out.println(
                    "Draw raster rectangle " + width + "x" + height);
        }
    }

    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer);
        }

        protected Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    static final class Circle extends Shape {
        private final int radius;

        Circle(Renderer renderer, int radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException("Radius must be positive");
            }
            this.radius = radius;
        }

        public void draw() {
            renderer().drawCircle(radius);
        }
    }

    static final class Rectangle extends Shape {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException(
                        "Dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        public void draw() {
            renderer().drawRectangle(width, height);
        }
    }

    public static void main(String[] args) {
        Shape vectorCircle = new Circle(new VectorRenderer(), 5);
        Shape rasterRectangle = new Rectangle(new RasterRenderer(), 8, 4);

        vectorCircle.draw();
        rasterRectangle.draw();

        // Cùng một loại hình có thể dùng renderer khác.
        Shape rasterCircle = new Circle(new RasterRenderer(), 5);
        rasterCircle.draw();
    }
}
```

`Shape` không kế thừa từ `VectorRenderer` hoặc `RasterRenderer`. Nó giữ `Renderer` bằng composition. `Circle` và `Rectangle` biểu diễn chiều abstraction; `VectorRenderer` và `RasterRenderer` biểu diễn chiều implementation.

Với `m` loại hình và `n` renderer, thiết kế tạo một lớp riêng cho từng cặp có thể cần `m × n` lớp. Bridge giữ các biến thể thành hai nhóm, nên số lớp biến thể thường gần `m + n`, ngoài các kiểu nền. Số tổ hợp có thể sử dụng vẫn là tích của hai chiều; Bridge giảm số lớp phải viết và phụ thuộc phải duy trì, chứ không xóa các tổ hợp hợp lệ.

## 4. Strategy: một họ thuật toán thay thế trong Context

Strategy tập trung vào một hành vi có nhiều cách thực hiện. Context sử dụng một interface Strategy và không cần biết thuật toán cụ thể.

Các vai trò:

- **Context:** chứa luồng nghiệp vụ và ủy quyền phần thuật toán thay đổi.
- **Strategy:** định nghĩa hợp đồng chung cho thuật toán.
- **Concrete Strategy:** hiện thực từng thuật toán hoặc chính sách.
- **Client:** chọn hoặc cung cấp Strategy phù hợp cho Context.

```mermaid
classDiagram
    class Checkout {
        <<Context>>
        -DiscountStrategy strategy
        +totalFor(subtotal)
        +setStrategy(strategy)
    }
    class DiscountStrategy {
        <<Strategy>>
        +apply(subtotal)
    }
    class NoDiscount {
        <<Concrete Strategy>>
    }
    class MemberDiscount {
        <<Concrete Strategy>>
    }
    class SeasonalDiscount {
        <<Concrete Strategy>>
    }
    Checkout o--> DiscountStrategy
    DiscountStrategy <|.. NoDiscount
    DiscountStrategy <|.. MemberDiscount
    DiscountStrategy <|.. SeasonalDiscount
```

`Checkout` vẫn thực hiện cùng quy trình tính tổng. Strategy được chọn quyết định chính sách giảm giá. Khi thêm một chính sách mới, ta thêm Concrete Strategy và cung cấp nó cho Context; không cần tạo một lớp `Checkout` mới cho mỗi chính sách.

## 5. Ví dụ Java cho Strategy

Ví dụ sau dùng `BigDecimal` để tránh sai số thường gặp khi tính tiền bằng `double`. Có thể lưu thành `StrategyExample.java`.

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class StrategyExample {
    interface DiscountStrategy {
        BigDecimal apply(BigDecimal subtotal);
    }

    static final class NoDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal;
        }
    }

    static final class MemberDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal.multiply(new BigDecimal("0.90"));
        }
    }

    static final class SeasonalDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal.multiply(new BigDecimal("0.85"));
        }
    }

    static final class Checkout {
        private DiscountStrategy strategy;

        Checkout(DiscountStrategy strategy) {
            setStrategy(strategy);
        }

        void setStrategy(DiscountStrategy strategy) {
            this.strategy = Objects.requireNonNull(strategy);
        }

        BigDecimal totalFor(BigDecimal subtotal) {
            Objects.requireNonNull(subtotal);
            if (subtotal.signum() < 0) {
                throw new IllegalArgumentException(
                        "Subtotal cannot be negative");
            }
            return strategy.apply(subtotal);
        }
    }

    public static void main(String[] args) {
        BigDecimal subtotal = new BigDecimal("100.00");
        Checkout checkout = new Checkout(new NoDiscount());
        System.out.println(checkout.totalFor(subtotal));

        checkout.setStrategy(new MemberDiscount());
        System.out.println(checkout.totalFor(subtotal));

        checkout.setStrategy(new SeasonalDiscount());
        System.out.println(checkout.totalFor(subtotal));
    }
}
```

Context `Checkout` giữ một `DiscountStrategy`. Khi chính sách thay đổi, Client có thể cung cấp strategy khác bằng constructor hoặc `setStrategy`. Họ thuật toán có chung chữ ký và ngữ nghĩa: nhận subtotal, trả về số tiền sau giảm giá. Không có chiều abstraction thứ hai như loại hình trong ví dụ Bridge.

## 6. Vì sao hai mẫu dễ bị nhầm?

Cả hai đều có thể biểu diễn bằng một đối tượng giữ tham chiếu đến interface:

- Bridge: `Shape` giữ `Renderer`.
- Strategy: `Checkout` giữ `DiscountStrategy`.

Trong cả hai trường hợp, lớp chính không gọi trực tiếp một lớp cụ thể mà ủy quyền qua interface. Tuy nhiên, nhìn riêng đoạn code có composition chưa đủ để xác định mẫu. Cần xem mục đích và cấu trúc biến thể.

**Bridge chủ động tách hai chiều.** Phía abstraction có thể có nhiều lớp con đại diện cho các loại hình hoặc thao tác cấp cao; phía implementation có nhiều renderer. Cả hai phía có thể phát triển riêng và kết hợp với nhau.

**Strategy thay thế một thuật toán.** Context có một điểm ủy quyền cho một họ chính sách. Các Concrete Strategy là những cách thực hiện khác nhau của cùng một hành vi. Context thường không cần một hệ phân cấp riêng cho từng tổ hợp với Strategy.

Một Strategy có thể được thay trong lúc chạy. Bridge cũng có thể hỗ trợ thay Implementor nếu Abstraction cung cấp cơ chế thay thế. Khả năng thay đối tượng lúc chạy không phải tiêu chí duy nhất để phân biệt hai mẫu.

## 7. So sánh qua tình huống mở rộng

| Yêu cầu mới | Bridge | Strategy |
|---|---|---|
| Thêm một loại hình mới | Thêm Refined Abstraction như `Triangle`; renderer hiện có có thể tiếp tục dùng nếu contract hỗ trợ. | Không liên quan trực tiếp đến họ thuật toán giảm giá. |
| Thêm một renderer mới | Thêm Concrete Implementor như `SvgRenderer`; các loại hình không cần viết lại. | Không phải thêm một thuật toán giảm giá. |
| Thêm thuật toán giảm giá mới | Không phải thay đổi Bridge nếu giảm giá là trách nhiệm độc lập. | Thêm Concrete Strategy mới; Context tiếp tục dùng contract cũ. |
| Thêm một dimension độc lập khác | Có thể cần một abstraction/implementor hoặc collaborator riêng, tùy trách nhiệm. | Nếu đó chỉ là một họ thuật toán khác, tạo Strategy interface khác; không gộp mọi thuật toán vào một interface. |

Ví dụ Bridge có hai chiều `Shape` và `Renderer`. Nếu cần thêm `SvgRenderer`, chỉ phía implementation mở rộng. Nếu cần thêm `Triangle`, chỉ phía abstraction mở rộng, miễn là Implementor contract có thao tác phù hợp hoặc được thiết kế để hỗ trợ hình đó.

Ví dụ Strategy có một chiều thuật toán `DiscountStrategy`. Khi thêm `StudentDiscount`, chỉ thêm một lớp strategy mới và đăng ký hoặc lựa chọn nó. `Checkout` không cần biết lớp cụ thể nào đang được sử dụng.

## 8. Tiêu chí chọn mẫu trong thực tế

Hãy bắt đầu bằng việc xác định điều gì đang thay đổi và thay đổi đó có độc lập với một chiều khác hay không.

Chọn **Bridge** khi:

- Có hai chiều biến thể thực sự độc lập, chẳng hạn loại điều khiển và loại thiết bị, loại tài liệu và nền tảng hiển thị.
- Kế thừa từng cặp làm số lớp tăng theo tích của các lựa chọn.
- Muốn abstraction không phụ thuộc backend cụ thể và backend không phụ thuộc abstraction.
- Cần mở rộng cả hai hệ phân cấp mà không sửa mọi tổ hợp hiện có.

Chọn **Strategy** khi:

- Một context cần nhiều thuật toán hoặc chính sách thay thế cho cùng một trách nhiệm.
- Client hoặc cấu hình chọn thuật toán phù hợp theo tình huống.
- Muốn loại bỏ các nhánh điều kiện chọn thuật toán khỏi context.
- Không cần mô hình hóa một hệ phân cấp abstraction độc lập với hệ thuật toán.

Nếu chỉ có một chiều thuật toán thay đổi, Strategy thường đơn giản và trực tiếp hơn. Nếu có hai chiều độc lập và mỗi chiều cần phát triển riêng, Bridge thể hiện cấu trúc đó rõ hơn.

## 9. Phân biệt thêm với Adapter

Adapter cũng thường dùng composition và ủy quyền, nhưng mục tiêu khác: chuyển đổi một interface đã có thành interface mà Client mong đợi. Adapter hữu ích khi tích hợp một thư viện cũ hoặc API nhà sản xuất không tương thích.

Bridge thường được thiết kế để hai hệ phân cấp có thể thay đổi độc lập ngay từ đầu. Adapter thường được thêm vào để kết nối hai interface đã tồn tại và không khớp nhau. Một Concrete Implementor của Bridge có thể chứa Adapter bên trong để chuyển API backend sang Implementor contract; hai mẫu có thể phối hợp nhưng không thay thế mục tiêu của nhau.

## 10. Có thể kết hợp Bridge và Strategy không?

Có. Một hệ thống có thể cần tách abstraction khỏi backend, đồng thời cần thay thuật toán cho một hành vi cấp cao. Ví dụ, ứng dụng xuất báo cáo có thể dùng Bridge để tách `Report` khỏi `OutputDevice` (PDF, màn hình hoặc máy in), trong khi Strategy chọn thuật toán phân trang hoặc nén nội dung.

```mermaid
flowchart TD
    C[Client] --> A[Report Abstraction]
    A --> I[OutputDevice Implementor]
    I --> PDF[PdfOutput]
    I --> SCREEN[ScreenOutput]
    A --> S[PaginationStrategy]
    S --> FIXED[FixedPagination]
    S --> ADAPTIVE[AdaptivePagination]
```

Trong thiết kế kết hợp, mỗi interface vẫn có trách nhiệm riêng:

- `OutputDevice` biểu diễn chiều implementation của Bridge.
- `PaginationStrategy` biểu diễn họ thuật toán của Strategy.
- `Report` điều phối việc tạo báo cáo, sử dụng hai collaborator cho hai mục đích khác nhau.

Không nên kết hợp mẫu chỉ vì có thể. Chỉ thêm Strategy nếu thực sự có nhiều thuật toán cần thay thế; chỉ dùng Bridge nếu abstraction và implementation cần phát triển độc lập. Mỗi lớp và interface mới phải giải quyết một lý do thay đổi có thật.

## 11. Những lỗi thường gặp khi lựa chọn

**Gọi mọi interface được inject là Bridge.** Một lớp giữ một interface chưa đủ để tạo thành Bridge. Cần có hai chiều biến thể và một abstraction ủy quyền cho một hệ implementor.

**Gọi mọi thuật toán được inject là Bridge.** Nếu chỉ thay một thuật toán trong context, Strategy thường là mô hình phù hợp hơn. Không cần tạo thêm hệ phân cấp abstraction khi không có chiều biến thể thứ hai.

**Dùng Strategy để xử lý sự bùng nổ lớp kết hợp giữa hai hệ phân cấp.** Strategy có thể tách một hành vi thay đổi, nhưng nếu cả loại abstraction và backend đều cần phát triển riêng, chỉ thêm Strategy có thể chưa biểu đạt đầy đủ hai chiều đó.

**Dùng Bridge cho một thuật toán đơn lẻ.** Nếu chỉ có một cách tính toán và không có kế hoạch mở rộng backend, Bridge có thể làm thiết kế phức tạp hơn mà không đem lại lợi ích tương xứng.

**Nhầm khả năng thay thế lúc chạy với ý định mẫu.** Cả Bridge và Strategy đều có thể hỗ trợ thay đối tượng qua composition. Hãy phân biệt theo cấu trúc biến thể và lý do thay đổi, không chỉ theo thời điểm thay đối tượng.

## 12. Checklist review

- Có xác định rõ hai chiều biến thể độc lập khi chọn Bridge không?
- Abstraction giữ Implementor qua interface thay vì phụ thuộc lớp cụ thể không?
- Implementor contract mô tả thao tác nền tảng, không phải một thuật toán nghiệp vụ tùy chọn không liên quan?
- Nếu dùng Strategy, các Concrete Strategy có thực sự là các thuật toán thay thế cho cùng một trách nhiệm không?
- Context có thể sử dụng Strategy mà không chứa nhánh điều kiện theo từng thuật toán không?
- Việc thêm một biến thể mới có buộc sửa các lớp ở chiều còn lại không?
- Mỗi interface có một mục đích và ngữ nghĩa rõ ràng không?
- Có đang kết hợp Bridge và Strategy vì hai nhu cầu thật, hay chỉ làm cấu trúc phức tạp thêm?

## Kết luận

Bridge tách hai chiều biến thể độc lập: Abstraction và Implementor. Strategy đóng gói một họ thuật toán có thể thay thế trong một Context. Cả hai có thể dùng composition và interface, nhưng khác nhau ở cấu trúc và ý định. Khi thêm loại abstraction hoặc backend, hãy nghĩ đến Bridge; khi thay cách thực hiện một hành vi trong cùng context, hãy nghĩ đến Strategy. Nếu hệ thống có cả hai nhu cầu, có thể kết hợp hai mẫu, miễn là mỗi hợp đồng giữ một trách nhiệm rõ ràng.
