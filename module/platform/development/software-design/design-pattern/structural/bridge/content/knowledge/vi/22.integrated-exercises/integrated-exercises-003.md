# Bài tập triển khai hệ thống hình vẽ với hai loại hình và hai renderer

Bài thực hành này giúp triển khai Bridge từ đầu trong Java. Ta xây dựng một hệ thống có hai loại hình (`Circle`, `Rectangle`) và hai cách render (`VectorRenderer`, `RasterRenderer`). Mỗi hình nhận một renderer qua constructor, giữ tham chiếu đến interface `Renderer` và ủy quyền thao tác vẽ cho implementation đã được chọn.

Mục tiêu là tạo được cả bốn tổ hợp mà không cần bốn lớp kết hợp như `VectorCircle`, `RasterCircle`, `VectorRectangle` và `RasterRectangle`. Bài tập kết hợp các kỹ năng của module Bridge: tách hai chiều biến thể, dùng composition, lựa chọn implementation tại composition root, kiểm tra tương thích, kiểm thử hành vi và đánh giá chi phí của thiết kế.

## 1. Bối cảnh và yêu cầu

Một ứng dụng đồ họa nhỏ cần hiển thị hình tròn và hình chữ nhật. Ứng dụng có hai backend:

- **Vector:** tạo các phần tử SVG để giữ hình học dưới dạng vector.
- **Raster:** vẽ lên một canvas ký tự đơn giản, mỗi ô là một pixel minh họa.

Các loại hình và renderer có lý do thay đổi khác nhau. Khi thêm một loại hình, ta muốn giữ các renderer hiện có nếu chúng đáp ứng hợp đồng. Khi thêm renderer, ta muốn dùng lại các hình hiện có mà không sửa lớp hình.

Yêu cầu chức năng:

1. Có interface `Renderer` với thao tác vẽ hình tròn và hình chữ nhật.
2. Có abstraction `Shape` giữ `Renderer` bằng composition.
3. Có hai refined abstraction: `Circle` và `Rectangle`.
4. Có hai concrete implementor: `VectorRenderer` và `RasterRenderer`.
5. Constructor của hình nhận renderer và từ chối dependency null.
6. Hình kiểm tra tọa độ và kích thước hợp lệ.
7. Client có thể tạo đủ bốn cặp hình–renderer.
8. Không có nhánh `if/else` kiểm tra kiểu renderer trong `Shape`, `Circle` hoặc `Rectangle`.

## 2. Phân tích vai trò Bridge

Trước khi viết code, xác định hai chiều biến thể và trách nhiệm của từng vai trò:

| Vai trò | Thành phần | Trách nhiệm |
|---|---|---|
| Client / composition root | `DrawingDemo` | Tạo renderer, tạo hình và chọn cách ghép |
| Abstraction | `Shape` | Giữ `Renderer` và khai báo hành vi `draw()` |
| RefinedAbstraction | `Circle`, `Rectangle` | Giữ dữ liệu hình học và ủy quyền thao tác tương ứng |
| Implementor | `Renderer` | Khai báo các thao tác render nền tảng |
| ConcreteImplementor | `VectorRenderer`, `RasterRenderer` | Thực hiện cách biểu diễn vector hoặc raster |

Sơ đồ cấu trúc:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() void
    }
    class Circle {
        -double centerX
        -double centerY
        -double radius
        +draw() void
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw() void
    }
    class Renderer {
        <<interface>>
        +drawCircle(x, y, radius) void
        +drawRectangle(x, y, width, height) void
    }
    class VectorRenderer
    class RasterRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : composition
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

`Shape` không biết nó đang dùng SVG hay canvas raster. `Renderer` cũng không biết client đang sử dụng loại abstraction cụ thể nào. Hai hệ phân cấp được nối qua interface và composition.

## 3. Bài tập từng bước

Hãy hoàn thành các bước sau trước khi xem lời giải mẫu ở phần tiếp theo.

### Bước 1 — Khai báo Implementor

Tạo interface `Renderer` với hai phương thức:

```java
void drawCircle(double centerX, double centerY, double radius);
void drawRectangle(double x, double y, double width, double height);
```

Các tham số phải là dữ liệu hình học trung lập. Không truyền `Circle` hoặc `Rectangle` vào renderer, vì như vậy implementor sẽ phụ thuộc ngược vào abstraction.

### Bước 2 — Tạo Abstraction

Tạo abstract class `Shape` với:

- Một trường `private final Renderer renderer`.
- Constructor nhận `Renderer` và kiểm tra null.
- Một phương thức bảo vệ `renderer()` để lớp con sử dụng dependency.
- Một phương thức `public abstract void draw()`.

Không tạo renderer cụ thể bên trong `Shape`.

### Bước 3 — Tạo hai loại hình

`Circle` lưu tâm và bán kính; `Rectangle` lưu vị trí, chiều rộng và chiều cao. Constructor phải kiểm tra giá trị hữu hạn và kích thước dương. Phương thức `draw()` chỉ gọi thao tác phù hợp trên `renderer()`.

### Bước 4 — Tạo hai renderer

- `VectorRenderer` tạo các phần tử SVG `<circle>` và `<rect>`.
- `RasterRenderer` vẽ các ký tự `*` cho hình tròn và `#` cho hình chữ nhật lên một canvas ký tự có kích thước cố định.

### Bước 5 — Ghép đủ bốn tổ hợp

Tạo một hình tròn vector, hình chữ nhật vector, hình tròn raster và hình chữ nhật raster. Gọi `draw()` cho cả bốn và quan sát kết quả.

### Bước 6 — Kiểm thử

Kiểm tra rằng hình gọi đúng thao tác renderer, hai renderer hỗ trợ cả hai loại hình và dữ liệu hình học không hợp lệ bị từ chối.

## 4. Lời giải mẫu Java hoàn chỉnh

Đặt code trong một file `DrawingDemo.java`. Ví dụ dùng Java 11 trở lên và chỉ sử dụng thư viện chuẩn.

### 4.1. Interface Implementor và Abstraction

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);

    void drawRectangle(double x, double y, double width, double height);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}
```

`renderer` là `final`, nên dependency được cố định khi tạo hình. Client chịu trách nhiệm chọn implementation tại điểm lắp ghép. `Shape` chỉ biết interface `Renderer`, vì vậy không cần thay đổi khi có renderer mới.

### 4.2. Hai RefinedAbstraction

```java
final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (!Double.isFinite(centerX) || !Double.isFinite(centerY)) {
            throw new IllegalArgumentException("Circle coordinates must be finite");
        }
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius);
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double x, double y,
              double width, double height) {
        super(renderer);
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException("Rectangle coordinates must be finite");
        }
        if (!Double.isFinite(width) || !Double.isFinite(height)
                || width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "Rectangle dimensions must be positive and finite");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer().drawRectangle(x, y, width, height);
    }
}
```

Hai lớp chỉ giữ dữ liệu hình học và gọi đúng phương thức trong hợp đồng. Chúng không biết renderer cụ thể và không chứa thuật toán raster hay cú pháp SVG.

### 4.3. VectorRenderer tạo SVG

```java
final class VectorRenderer implements Renderer {
    private final int canvasWidth;
    private final int canvasHeight;
    private final StringBuilder elements = new StringBuilder();

    VectorRenderer(int canvasWidth, int canvasHeight) {
        if (canvasWidth <= 0 || canvasHeight <= 0) {
            throw new IllegalArgumentException("Canvas dimensions must be positive");
        }
        this.canvasWidth = canvasWidth;
        this.canvasHeight = canvasHeight;
    }

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        elements.append(String.format(Locale.ROOT,
                "  <circle cx=\"%.2f\" cy=\"%.2f\" r=\"%.2f\" />%n",
                centerX, centerY, radius));
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        elements.append(String.format(Locale.ROOT,
                "  <rect x=\"%.2f\" y=\"%.2f\" width=\"%.2f\" height=\"%.2f\" />%n",
                x, y, width, height));
    }

    String toSvg() {
        return String.format(Locale.ROOT,
                "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"%d\" height=\"%d\">%n%s</svg>%n",
                canvasWidth, canvasHeight, elements);
    }
}
```

`VectorRenderer` chuyển tham số hình học thành các phần tử SVG. Nó chỉ nhận tọa độ và kích thước, không cần biết lời gọi đến từ `Circle` hay `Rectangle` cụ thể. Trong ứng dụng thực tế, có thể bổ sung màu sắc, stroke, transform hoặc ghi SVG ra file.

### 4.4. RasterRenderer tạo canvas ký tự

```java
final class RasterRenderer implements Renderer {
    private final int width;
    private final int height;
    private final char[][] pixels;

    RasterRenderer(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Canvas dimensions must be positive");
        }
        this.width = width;
        this.height = height;
        this.pixels = new char[height][width];
        clear();
    }

    private void clear() {
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                pixels[y][x] = ' ';
            }
        }
    }

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        double radiusSquared = radius * radius;
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                double dx = x + 0.5 - centerX;
                double dy = y + 0.5 - centerY;
                if (dx * dx + dy * dy <= radiusSquared) {
                    pixels[y][x] = '*';
                }
            }
        }
    }

    @Override
    public void drawRectangle(double x, double y, double rectangleWidth,
                              double rectangleHeight) {
        double right = x + rectangleWidth;
        double bottom = y + rectangleHeight;
        for (int row = 0; row < height; row++) {
            for (int column = 0; column < width; column++) {
                double pixelX = column + 0.5;
                double pixelY = row + 0.5;
                if (pixelX >= x && pixelX < right
                        && pixelY >= y && pixelY < bottom) {
                    pixels[row][column] = '#';
                }
            }
        }
    }

    String toText() {
        StringBuilder result = new StringBuilder();
        for (int y = 0; y < height; y++) {
            result.append(pixels[y]).append(System.lineSeparator());
        }
        return result.toString();
    }
}
```

Raster renderer duyệt các ô canvas và quyết định ô nào thuộc hình. Tâm của mỗi pixel được coi là `(column + 0.5, row + 0.5)`. Các tọa độ ngoài canvas tự động bị bỏ qua vì vòng lặp chỉ duyệt vùng canvas. Đây là bộ raster hóa tối giản phục vụ bài tập; thuật toán đồ họa thực tế có thể dùng scan conversion, anti-aliasing hoặc thư viện GPU.

### 4.5. Composition root tạo đủ bốn tổ hợp

```java
public class DrawingDemo {
    public static void main(String[] args) {
        VectorRenderer vector = new VectorRenderer(20, 10);
        RasterRenderer raster = new RasterRenderer(20, 10);

        List<Shape> shapes = List.of(
                new Circle(vector, 4, 4, 2),
                new Rectangle(vector, 10, 1, 6, 4),
                new Circle(raster, 4, 4, 2),
                new Rectangle(raster, 10, 1, 6, 4)
        );

        shapes.forEach(Shape::draw);

        System.out.println("--- SVG output ---");
        System.out.println(vector.toSvg());

        System.out.println("--- Raster output ---");
        System.out.print(raster.toText());
    }
}
```

Composition root tạo renderer trước rồi truyền đúng instance vào constructor từng hình. `List<Shape>` chỉ cần biết abstraction; khi gọi `draw()`, Java đa hình gọi phương thức của renderer đã được gắn với từng hình.

## 5. Ma trận kết hợp và kết quả mong đợi

Với hai loại hình và hai renderer, ma trận gồm bốn tổ hợp:

| Abstraction | Vector renderer | Raster renderer |
|---|---|---|
| `Circle` | SVG `<circle>` | Các ô `*` trên canvas |
| `Rectangle` | SVG `<rect>` | Các ô `#` trên canvas |

Phần SVG có dạng:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10">
  <circle cx="4.00" cy="4.00" r="2.00" />
  <rect x="10.00" y="1.00" width="6.00" height="4.00" />
</svg>
```

Raster output là một canvas ký tự. Vị trí và hình dạng chính xác phụ thuộc vào quy tắc lấy tâm pixel trong renderer; cần thấy cả `*` và `#` trong kết quả:

```text
          ######
   **     ######
  ****    ######
  ****    ######
   **
```

Các dòng minh họa đã lược bỏ bốn cột trống ở cuối canvas để dễ đọc; chương trình vẫn tạo canvas rộng 20 ký tự.

Hai renderer có thể được dùng lại cho nhiều hình nếu vòng đời và trạng thái của chúng cho phép. Trong ví dụ, mỗi renderer sở hữu một output buffer riêng; hai hình gắn với cùng renderer sẽ cùng ghi vào buffer đó. Nếu cần canvas độc lập cho từng hình hoặc từng phiên vẽ, hãy tạo renderer riêng theo phạm vi tài nguyên.

## 6. Kiểm thử ủy quyền bằng RecordingRenderer

Để kiểm thử `Circle` và `Rectangle`, không cần khởi tạo SVG hoặc canvas. Một fake renderer có thể ghi lại thao tác cuối cùng:

```java
final class RecordingRenderer implements Renderer {
    private String operation;
    private double[] values;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        operation = "circle";
        values = new double[] {centerX, centerY, radius};
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        operation = "rectangle";
        values = new double[] {x, y, width, height};
    }

    String operation() {
        return operation;
    }

    double[] values() {
        return values;
    }
}
```

Ví dụ kiểm thử thủ công:

```java
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 3, 4, 2);
circle.draw();

if (!"circle".equals(fake.operation())) {
    throw new AssertionError("Circle must delegate to drawCircle");
}
if (fake.values()[2] != 2) {
    throw new AssertionError("Radius was not forwarded");
}
```

Có thể viết test tương tự cho `Rectangle`, xác nhận thứ tự và giá trị các tham số. Cần bổ sung kiểm thử constructor từ chối renderer null, bán kính không dương, kích thước không dương và tọa độ không hữu hạn.

## 7. Ví dụ JUnit 5 cho ma trận bốn tổ hợp

Một kiểm thử tham số hóa có thể chạy cùng một assertion với từng cặp được hỗ trợ. Ví dụ dưới đây kiểm tra rằng mỗi loại hình đều có thể được ghép với cả hai renderer và tạo ra output tương ứng.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class DrawingCombinationTest {
    private static Stream<Arguments> supportedPairs() {
        return Stream.of(
                Arguments.of("circle-vector"),
                Arguments.of("rectangle-vector"),
                Arguments.of("circle-raster"),
                Arguments.of("rectangle-raster")
        );
    }

    @ParameterizedTest(name = "supported pair: {0}")
    @MethodSource("supportedPairs")
    void rendersEachSupportedPair(String pair) {
        VectorRenderer vector = new VectorRenderer(20, 10);
        RasterRenderer raster = new RasterRenderer(20, 10);

        switch (pair) {
            case "circle-vector":
                new Circle(vector, 4, 4, 2).draw();
                assertTrue(vector.toSvg().contains("<circle"));
                break;
            case "rectangle-vector":
                new Rectangle(vector, 10, 1, 6, 4).draw();
                assertTrue(vector.toSvg().contains("<rect"));
                break;
            case "circle-raster":
                new Circle(raster, 4, 4, 2).draw();
                assertTrue(raster.toText().contains("*"));
                break;
            case "rectangle-raster":
                new Rectangle(raster, 10, 1, 6, 4).draw();
                assertTrue(raster.toText().contains("#"));
                break;
            default:
                throw new AssertionError("Unknown pair: " + pair);
        }
    }
}
```

Trong một dự án lớn, thay chuỗi trong test bằng enum hoặc một factory test có kiểu rõ ràng để tránh lỗi chính tả. Test này minh họa việc bao phủ từng cặp; các test khác vẫn cần xác nhận chính xác tọa độ, kích thước và hành vi biên. Không nên chỉ kiểm tra output có ký tự `*` hoặc `#` nếu cần xác minh thuật toán raster đầy đủ.

## 8. Câu hỏi phân tích sau khi hoàn thành

Trả lời các câu hỏi sau để kiểm tra bạn hiểu cấu trúc, không chỉ chép được code:

1. Vì sao `Renderer` là Implementor còn `Shape` là Abstraction?
2. Nếu `Circle` tự tạo `new VectorRenderer()`, điều gì xảy ra khi cần raster?
3. Vì sao `Renderer` nhận tọa độ và kích thước thay vì nhận đối tượng `Circle`?
4. Khi thêm `SvgRenderer`, cần sửa những class nào và vì sao?
5. Khi thêm `Triangle`, cần thêm phương thức nào vào `Renderer`? Tác động tới các ConcreteImplementor hiện có là gì?
6. Có nên cho mọi hình dùng chung một `RasterRenderer` không? Điều đó phụ thuộc vào trạng thái canvas và vòng đời tài nguyên như thế nào?
7. Nếu một renderer chỉ hỗ trợ hình chữ nhật, cần mô hình hóa khả năng đó ra sao để không tạo lời hứa giả trong interface?
8. Khi nào số lớp giảm từ `N × M` xuống gần `N + M` không đủ để biện minh cho Bridge?

## 9. Gợi ý mở rộng

Sau khi bốn tổ hợp cơ bản hoạt động, hãy chọn một hoặc nhiều thử thách:

- **Thêm `Triangle`:** mở rộng hợp đồng renderer và cập nhật cả hai ConcreteImplementor. Xem xét liệu một hợp đồng hình học ổn định có còn phù hợp khi số loại hình tăng.
- **Thêm `SvgRenderer`:** triển khai một renderer thứ ba mà không sửa `Circle` và `Rectangle`.
- **Thêm thuộc tính màu:** quyết định màu thuộc dữ liệu của hình, tham số của thao tác render hay một style object trung lập.
- **Thay renderer lúc chạy:** thiết kế API thay thế có chủ đích hoặc tạo hình mới với renderer khác; cân nhắc trạng thái buffer và tài nguyên.
- **Kiểm tra tương thích:** nếu một renderer không hỗ trợ một loại hình, dùng capability hoặc interface chuyên biệt và từ chối cặp không hợp lệ tại composition root.
- **Đo hiệu năng:** so sánh cách vẽ với canvas kích thước khác nhau; phân biệt chi phí ủy quyền của Bridge với chi phí thuật toán raster.

Không nên thêm tất cả tính năng vào interface chỉ để bài tập có nhiều phương thức. Mỗi thao tác mới là một cam kết đối với tất cả ConcreteImplementor. Nếu một nhóm backend có năng lực riêng, hãy xem xét capability interface hoặc hợp đồng tách biệt.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| `Shape` khởi tạo renderer cụ thể | Abstraction bị khóa vào một backend | Tiêm `Renderer` qua constructor |
| Trường trong `Shape` có kiểu `VectorRenderer` | Không thay được bằng raster hoặc fake | Dùng kiểu interface `Renderer` |
| `Renderer.draw(Circle circle)` | Implementor phụ thuộc vào refined abstraction | Truyền dữ liệu hình học trung lập |
| `if (renderer instanceof RasterRenderer)` trong `Circle` | Hình biết chi tiết backend | Để đa hình chọn ConcreteImplementor |
| Mỗi cặp có một lớp con riêng | Số lớp tăng theo hai chiều | Dùng hai hệ phân cấp và ghép bằng composition |
| Dùng chung canvas mutable mà không có quy tắc | Hình vẽ có thể ghi đè hoặc trộn trạng thái | Quy định rõ ownership, scope và đồng bộ |
| Kiểm thử chỉ một renderer | Bỏ sót lỗi trong tổ hợp còn lại | Bao phủ ma trận các cặp được hỗ trợ |

## 11. Tiêu chí hoàn thành

- [ ] `Renderer` định nghĩa hai thao tác vẽ hình tròn và hình chữ nhật.
- [ ] `Shape` giữ `Renderer` qua composition và nhận dependency bằng constructor.
- [ ] `Circle` và `Rectangle` chỉ quản lý dữ liệu hình học, sau đó ủy quyền đúng thao tác.
- [ ] `VectorRenderer` tạo SVG cho cả hai loại hình.
- [ ] `RasterRenderer` vẽ cả hai loại hình lên canvas ký tự.
- [ ] Client tạo và chạy đủ bốn tổ hợp.
- [ ] Constructor từ chối dependency null và dữ liệu hình học không hợp lệ.
- [ ] Có test cho ủy quyền và ma trận tổ hợp.
- [ ] Không có kiểm tra kiểu concrete trong abstraction hoặc lớp hình.
- [ ] Có thể thêm renderer mới mà không sửa các lớp hình hiện có.

Bài tập hoàn tất khi hai loại hình có thể làm việc với hai renderer qua cùng một hợp đồng, bốn tổ hợp được kiểm thử và client chịu trách nhiệm lắp ghép chúng. Đây là lợi ích cốt lõi của Bridge: loại hình và cách render có thể mở rộng riêng, trong khi composition kết nối chúng mà không tạo một lớp con cho từng cặp.
