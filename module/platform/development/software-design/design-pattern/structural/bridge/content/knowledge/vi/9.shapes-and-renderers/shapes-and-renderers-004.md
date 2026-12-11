# Hiện thực VectorRenderer và RasterRenderer theo cùng hợp đồng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện hai chiều biến thể trong ví dụ hình học: loại hình và cách kết xuất.
- Thiết kế hợp đồng `Renderer` dùng chung cho nhiều bộ kết xuất.
- Hiện thực `VectorRenderer` và `RasterRenderer` với cùng chữ ký và ngữ nghĩa thao tác.
- Ghép `Circle` hoặc `Rectangle` với từng renderer bằng composition.
- Giải thích cách thêm hình mới hoặc renderer mới mà không tạo lớp cho từng tổ hợp.

## Bài toán: hình học và cách kết xuất là hai chiều khác nhau

Một ứng dụng đồ họa có thể hỗ trợ nhiều loại hình như hình tròn, hình chữ nhật, hình tam giác; đồng thời có thể kết xuất chúng theo nhiều cách như vector, raster, SVG hoặc một định dạng lệnh cho thiết bị. Đây là hai chiều biến thể độc lập:

- **Chiều abstraction:** hình nào cần được mô tả và có những thuộc tính hình học nào?
- **Chiều implementation:** hình đó được chuyển thành đầu ra cụ thể như thế nào?

Nếu kết hợp hai chiều bằng kế thừa, ta có thể tạo `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle` và tiếp tục nhân số lớp khi thêm hình hoặc renderer. Bridge tách chúng thành hai hệ phân cấp riêng. Các lớp hình giữ dữ liệu và hành vi ở mức hình học; các renderer thực hiện thao tác kết xuất thông qua một hợp đồng chung.

## Hợp đồng Renderer

Trong ví dụ này, `Renderer` định nghĩa hai thao tác nền tảng: vẽ hình tròn và vẽ hình chữ nhật. Mọi triển khai phải hiểu cùng một đơn vị tọa độ logic và cùng miền giá trị hợp lệ. Cụ thể, bán kính hình tròn lớn hơn 0 và không vượt quá 10; chiều rộng và chiều cao hình chữ nhật lớn hơn 0 và không vượt quá 20. Các thao tác trả về một chuỗi biểu diễn hình đã kết xuất.

| Thành phần | Trách nhiệm |
|---|---|
| `Shape` | Abstraction: giữ tham chiếu `Renderer` và cung cấp API `draw()` cho client. |
| `Circle`, `Rectangle` | Refined Abstraction: giữ dữ liệu hình học và gọi thao tác renderer tương ứng. |
| `Renderer` | Implementor: hợp đồng cho các thao tác kết xuất hình học. |
| `VectorRenderer` | Concrete Implementor: biểu diễn hình dưới dạng vector SVG. |
| `RasterRenderer` | Concrete Implementor: raster hóa hình vào một lưới ô ký tự để minh họa đầu ra dạng pixel. |

Hai renderer phải giữ cùng ngữ nghĩa hình học: cùng bán kính hoặc kích thước đầu vào biểu thị cùng một hình logic. Cách mã hóa đầu ra có thể khác nhau. `VectorRenderer` tạo các phần tử SVG có thể phóng to mà không phụ thuộc vào lưới pixel; `RasterRenderer` đánh dấu các ô lưới nằm trong vùng hình học.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() String
    }
    class Circle {
        -double radius
        +draw() String
    }
    class Rectangle {
        -double width
        -double height
        +draw() String
    }
    class Renderer {
        <<interface>>
        +drawCircle(radius) String
        +drawRectangle(width, height) String
    }
    class VectorRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

Quan hệ composition giữa `Shape` và `Renderer` là điểm nối hai hệ. `Circle` không cần biết nó đang sử dụng SVG hay raster; nó chỉ yêu cầu renderer vẽ một hình tròn với bán kính đã lưu.

## Hiện thực Java

Ví dụ dưới đây dùng Java tiêu chuẩn, không cần thư viện đồ họa bên ngoài. Raster renderer tạo một lưới ký tự `#` và dấu cách để biểu diễn những ô được tô. Đây là cách minh họa thuật toán raster hóa trong một bài học; một ứng dụng đồ họa thực tế có thể thay lưới ký tự bằng `BufferedImage`, pixel buffer hoặc bề mặt đồ họa.

```java
import java.util.Locale;
import java.util.Objects;

// Implementor: hợp đồng chung cho mọi cách kết xuất.
interface Renderer {
    /**
     * Vẽ hình tròn có bán kính trong miền (0, 10].
     * Tâm hình tròn nằm tại tâm canvas logic.
     */
    String drawCircle(double radius);

    /**
     * Vẽ hình chữ nhật có width và height trong miền (0, 20].
     * Hình được đặt chính giữa canvas logic.
     */
    String drawRectangle(double width, double height);
}

// Kiểm tra miền dữ liệu chung để các renderer tuân thủ cùng hợp đồng.
final class ShapeDimensions {
    private ShapeDimensions() {}

    static double radius(double radius) {
        if (!Double.isFinite(radius) || radius <= 0 || radius > 10) {
            throw new IllegalArgumentException("radius phải thuộc (0, 10]");
        }
        return radius;
    }

    static double dimension(double value, String name) {
        if (!Double.isFinite(value) || value <= 0 || value > 20) {
            throw new IllegalArgumentException(name + " phải thuộc (0, 20]");
        }
        return value;
    }
}

// Abstraction: giữ Renderer bằng composition.
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}

// Refined Abstraction: mô tả hình tròn và ủy quyền việc kết xuất.
final class Circle extends Shape {
    private final double radius;

    Circle(double radius, Renderer renderer) {
        super(renderer);
        this.radius = ShapeDimensions.radius(radius);
    }

    @Override
    public String draw() {
        return renderer().drawCircle(radius);
    }
}

// Refined Abstraction: mô tả hình chữ nhật và ủy quyền việc kết xuất.
final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(double width, double height, Renderer renderer) {
        super(renderer);
        this.width = ShapeDimensions.dimension(width, "width");
        this.height = ShapeDimensions.dimension(height, "height");
    }

    @Override
    public String draw() {
        return renderer().drawRectangle(width, height);
    }
}

// Concrete Implementor: tạo đầu ra vector SVG.
final class VectorRenderer implements Renderer {
    private static final String SVG_START =
            "<svg xmlns=\"http://www.w3.org/2000/svg\" "
            + "width=\"210\" height=\"210\" viewBox=\"0 0 21 21\">";

    @Override
    public String drawCircle(double radius) {
        ShapeDimensions.radius(radius);
        return SVG_START
                + String.format(Locale.ROOT,
                        "<circle cx=\"10\" cy=\"10\" r=\"%.2f\" "
                                + "fill=\"none\" stroke=\"black\"/>",
                        radius)
                + "</svg>";
    }

    @Override
    public String drawRectangle(double width, double height) {
        ShapeDimensions.dimension(width, "width");
        ShapeDimensions.dimension(height, "height");
        double x = (21 - width) / 2;
        double y = (21 - height) / 2;
        return SVG_START
                + String.format(Locale.ROOT,
                        "<rect x=\"%.2f\" y=\"%.2f\" "
                                + "width=\"%.2f\" height=\"%.2f\" "
                                + "fill=\"none\" stroke=\"black\"/>",
                        x, y, width, height)
                + "</svg>";
    }
}

// Concrete Implementor: tô các ô trên lưới để minh họa raster output.
final class RasterRenderer implements Renderer {
    private static final int SIZE = 21;
    private static final double CENTER = 10;

    @Override
    public String drawCircle(double radius) {
        ShapeDimensions.radius(radius);
        char[][] pixels = blankCanvas();

        for (int row = 0; row < SIZE; row++) {
            for (int col = 0; col < SIZE; col++) {
                double dx = col - CENTER;
                double dy = row - CENTER;
                if (Math.hypot(dx, dy) <= radius) {
                    pixels[row][col] = '#';
                }
            }
        }
        return toText(pixels);
    }

    @Override
    public String drawRectangle(double width, double height) {
        ShapeDimensions.dimension(width, "width");
        ShapeDimensions.dimension(height, "height");
        char[][] pixels = blankCanvas();

        for (int row = 0; row < SIZE; row++) {
            for (int col = 0; col < SIZE; col++) {
                double dx = Math.abs(col - CENTER);
                double dy = Math.abs(row - CENTER);
                if (dx <= width / 2 && dy <= height / 2) {
                    pixels[row][col] = '#';
                }
            }
        }
        return toText(pixels);
    }

    private char[][] blankCanvas() {
        char[][] pixels = new char[SIZE][SIZE];
        for (int row = 0; row < SIZE; row++) {
            java.util.Arrays.fill(pixels[row], ' ');
        }
        return pixels;
    }

    private String toText(char[][] pixels) {
        StringBuilder output = new StringBuilder();
        for (char[] row : pixels) {
            output.append(row).append(System.lineSeparator());
        }
        return output.toString();
    }
}

public class BridgeRendererDemo {
    public static void main(String[] args) {
        Shape vectorCircle = new Circle(5, new VectorRenderer());
        Shape rasterCircle = new Circle(5, new RasterRenderer());
        Shape vectorRectangle = new Rectangle(12, 6, new VectorRenderer());
        Shape rasterRectangle = new Rectangle(12, 6, new RasterRenderer());

        System.out.println("Vector circle:");
        System.out.println(vectorCircle.draw());

        System.out.println("Raster circle:");
        System.out.println(rasterCircle.draw());

        System.out.println("Vector rectangle:");
        System.out.println(vectorRectangle.draw());

        System.out.println("Raster rectangle:");
        System.out.println(rasterRectangle.draw());
    }
}
```

### Đọc kết quả và xác định vai trò

Trong đoạn mã:

- `Shape` là Abstraction. Nó giữ `Renderer` và công bố `draw()`.
- `Circle` và `Rectangle` là Refined Abstraction. Mỗi lớp giữ dữ liệu hình học riêng rồi gọi đúng thao tác renderer.
- `Renderer` là Implementor. Hai phương thức của nó mô tả cùng hợp đồng hình học.
- `VectorRenderer` là Concrete Implementor tạo tài liệu SVG.
- `RasterRenderer` là Concrete Implementor tạo lưới ký tự đại diện cho ảnh raster.

Ví dụ `new Circle(5, new VectorRenderer())` và `new Circle(5, new RasterRenderer())` cho thấy cùng một loại hình có thể kết hợp với hai cách triển khai. Tương tự, một renderer có thể được ghép với nhiều loại hình. Client chỉ gọi `draw()` và xử lý chuỗi kết quả theo ngữ cảnh ứng dụng.

## Luồng kết xuất qua Bridge

```mermaid
sequenceDiagram
    actor Client
    participant Shape as Circle
    participant Contract as Renderer
    participant Backend as RasterRenderer
    Client->>Shape: draw()
    Shape->>Contract: drawCircle(radius)
    Contract->>Backend: dispatch drawCircle(radius)
    Backend->>Backend: tạo canvas và tô các ô
    Backend-->>Shape: chuỗi raster
    Shape-->>Client: kết quả draw()
```

Trong quá trình này, `Circle` chỉ truyền bán kính. Nó không tự tính từng pixel và cũng không biết renderer dùng mảng ký tự, `BufferedImage` hay một thư viện vector. Ngược lại, `RasterRenderer` không cần biết client đang yêu cầu hình tròn để biểu diễn trạng thái nào trong nghiệp vụ; nó chỉ thực hiện thao tác hình học được yêu cầu.

## Vì sao cùng hợp đồng giúp thay thế renderer?

Hợp đồng chung cho phép Abstraction dựa vào các thao tác ổn định. `Circle` luôn gọi `drawCircle(radius)` và `Rectangle` luôn gọi `drawRectangle(width, height)`. Mọi renderer phải chấp nhận cùng miền dữ liệu và biểu diễn cùng hình học theo cách phù hợp với định dạng của nó.

Khi thay `VectorRenderer` bằng `RasterRenderer`, các lớp hình không cần sửa. Sự khác nhau chỉ nằm ở đối tượng được truyền vào constructor:

```java
Renderer renderer = new VectorRenderer();
Shape circle = new Circle(5, renderer);
System.out.println(circle.draw());

renderer = new RasterRenderer();
Shape sameKindOfCircle = new Circle(5, renderer);
System.out.println(sameKindOfCircle.draw());
```

Hai đối tượng `Circle` có cùng dữ liệu và cùng hành vi ở mức abstraction; cách biểu diễn kết quả do renderer quyết định. Nếu cần đổi renderer trên chính một đối tượng đang tồn tại, thiết kế có thể cung cấp một phương thức thay thế được kiểm soát. Khi đó phải xác định liệu renderer có giữ trạng thái hay tài nguyên nào cần chuyển giao. Với renderer không trạng thái, tạo một Shape mới thường đơn giản và dễ dự đoán hơn.

## Mở rộng hai chiều độc lập

Giả sử cần thêm `Triangle`. Ta bổ sung một Refined Abstraction và mở rộng hợp đồng `Renderer` bằng thao tác hình tam giác nếu tất cả renderer phải hỗ trợ hình này. Mỗi Concrete Implementor cần cài đặt thao tác mới. Ngược lại, khi thêm một renderer mới mà hợp đồng đã đủ, chỉ cần tạo Concrete Implementor mới.

| Nhu cầu thay đổi | Phần thường cần bổ sung |
|---|---|
| Thêm hình tròn có quy tắc nghiệp vụ khác | Một Refined Abstraction mới hoặc một biến thể của `Circle` |
| Thêm hình tam giác và mọi renderer phải hỗ trợ | `Triangle`, phương thức tương ứng trong `Renderer` và hiện thực ở từng renderer |
| Thêm renderer mới hỗ trợ toàn bộ hình hiện tại | Một Concrete Implementor mới |
| Cải thiện thuật toán raster hóa | `RasterRenderer` |
| Thay đổi cách tạo SVG | `VectorRenderer` |

Một giới hạn cần nhớ là thêm phương thức vào `Renderer` có thể buộc mọi Concrete Implementor hiện tại phải cập nhật. Nếu một số renderer không có khả năng thực hiện thao tác mới, hãy xem xét capability riêng hoặc phân tách hợp đồng theo nhóm chức năng. Không nên tạo một phương thức mặc định giả vờ thành công nhưng không tạo ra đầu ra đúng.

## So sánh số lớp khi dùng Bridge

Giả sử có `M` loại hình và `N` renderer. Nếu tạo một lớp cho mỗi tổ hợp, số lớp kết hợp có thể lên tới `M × N`. Với Bridge, ta có khoảng `M + N` lớp biến thể, cộng hai kiểu dùng chung là Abstraction và Implementor.

Ví dụ với 3 loại hình và 2 renderer:

| Cách tổ chức | Các lớp cần có |
|---|---:|
| Lớp kết hợp theo từng cặp | 3 × 2 = 6 |
| Bridge, chỉ tính lớp biến thể | 3 + 2 = 5 |
| Bridge, tính thêm hai kiểu cơ sở | 3 + 2 + 2 = 7 |

Với số biến thể nhỏ, số kiểu của Bridge có thể không ít hơn cách kết hợp đơn giản. Lợi ích xuất hiện khi mỗi chiều có thể phát triển độc lập: thêm một hình không cần viết lại từng renderer, và thêm một renderer không cần tạo lại mọi lớp hình. Việc giảm lớp không làm mất nhu cầu kiểm thử các cặp tương thích cần hỗ trợ.

## Kiểm thử hai hệ độc lập

Có thể kiểm thử Bridge theo ba mức:

1. **Kiểm thử hình học:** xác minh `Circle` truyền đúng bán kính và `Rectangle` truyền đúng chiều rộng, chiều cao đến renderer. Dùng fake renderer ghi nhận tham số để không phụ thuộc định dạng đầu ra.
2. **Kiểm thử từng renderer:** xác minh `VectorRenderer` tạo SVG đúng và `RasterRenderer` tô đúng các ô theo quy tắc hình học.
3. **Kiểm thử kết hợp:** ghép từng hình với từng renderer được hỗ trợ để xác minh cùng hợp đồng hoạt động xuyên suốt.

Nên có các trường hợp biên cho bán kính và kích thước, ví dụ giá trị nhỏ nhất hợp lệ, giá trị lớn nhất, 0, số âm, `NaN` và vô cực. Cả hai renderer phải từ chối dữ liệu ngoài miền hợp đồng theo cùng cách. Các kiểm thử đầu ra không nên đòi SVG và raster có cùng chuỗi; chúng cần kiểm tra cùng ý nghĩa hình học theo đặc điểm của từng định dạng.

## Những lỗi thiết kế thường gặp

- **Tạo lớp cho từng tổ hợp:** `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle` làm hai chiều biến thể bị ghép vào một hệ kế thừa.
- **Để Shape tự tạo định dạng:** nếu `Circle` ghép chuỗi SVG hoặc tự thao tác pixel, nó đã phụ thuộc vào backend.
- **Để Renderer quyết định loại hình nghiệp vụ:** nếu renderer có các phương thức như `drawWarningCircle` hoặc `drawSuccessRectangle`, logic ở chiều abstraction bị lặp lại trong từng backend.
- **Hợp đồng không đồng nhất:** nếu renderer này hiểu bán kính theo pixel, renderer kia hiểu theo đơn vị khác mà không quy định chuyển đổi, cùng một Shape có thể tạo ra kết quả khó so sánh.
- **Mở rộng interface tùy tiện:** thêm thao tác mà không đánh giá khả năng của mọi renderer có thể làm hợp đồng khó thực hiện hoặc buộc một số lớp giả vờ hỗ trợ.

## Ghi nhớ

`Shape` và các lớp con mô tả hình học ở phía abstraction; `Renderer` và các lớp triển khai mô tả cách kết xuất ở phía implementation. `VectorRenderer` và `RasterRenderer` tuân theo cùng hợp đồng nên một hình có thể sử dụng bất kỳ renderer tương thích nào qua composition. Bridge giữ hai chiều biến thể độc lập, giảm nhu cầu tạo lớp cho từng tổ hợp và giúp mở rộng hình hoặc cách kết xuất mà không buộc chiều còn lại thay đổi theo.
