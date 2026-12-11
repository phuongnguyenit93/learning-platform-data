# Thiết kế các thao tác vẽ nguyên thủy phục vụ Circle và Rectangle

## Tách hình dạng khỏi cách kết xuất

Một hệ thống đồ họa thường có hai chiều thay đổi độc lập:

- **Hình dạng cần vẽ:** hình tròn, hình chữ nhật, đường thẳng, đa giác...
- **Cách kết xuất:** vector, raster, canvas trên trình duyệt, thư viện đồ họa của hệ điều hành hoặc một backend khác.

Nếu dùng kế thừa để kết hợp hai chiều, ta dễ tạo các lớp như `VectorCircle`, `RasterCircle`, `VectorRectangle` và `RasterRectangle`. Khi thêm hình dạng hoặc backend, số lớp tổ hợp tiếp tục tăng.

Bridge tách hai chiều này. Phía **Abstraction** mô tả hình dạng và giữ một tham chiếu đến **Implementor**. Phía Implementor định nghĩa các thao tác vẽ nguyên thủy mà hình dạng cần. Các Concrete Implementor hiện thực những thao tác đó theo backend của mình.

Trong bài này, ta dùng hai hình dạng `Circle` và `Rectangle`, cùng hai backend `VectorRenderer` và `RasterRenderer`. Mục tiêu là thiết kế một hợp đồng `Renderer` đủ rõ để cả hai hình dạng có thể ủy quyền công việc mà không phụ thuộc vào chi tiết của backend.

## Chọn các thao tác vẽ nguyên thủy

Với phạm vi hình dạng hiện tại, hợp đồng có thể gồm hai thao tác:

```java
interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);
    void drawRectangle(double x, double y, double width, double height);
}
```

`drawCircle` nhận tọa độ tâm và bán kính. `drawRectangle` nhận tọa độ góc trên bên trái, chiều rộng và chiều cao. Đây là các thao tác ở mức hình học mà `Circle` và `Rectangle` cần để biểu diễn chính chúng.

Một hợp đồng dùng được cho nhiều backend cần quy định ngữ nghĩa của tham số, không chỉ ghi tên và kiểu dữ liệu. Ví dụ trong thiết kế này:

| Tham số | Ngữ nghĩa chung |
|---|---|
| `centerX`, `centerY` | Tọa độ tâm hình tròn trong không gian logic của bản vẽ. |
| `radius` | Bán kính theo đơn vị logic; phải hữu hạn và lớn hơn 0. |
| `x`, `y` | Góc trên bên trái của hình chữ nhật trong cùng không gian logic. |
| `width`, `height` | Kích thước theo đơn vị logic; phải hữu hạn và lớn hơn 0. |

Quy ước tọa độ trong ví dụ lấy gốc ở góc trên bên trái, trục X hướng sang phải và trục Y hướng xuống dưới. Backend có thể đổi đơn vị hoặc biến đổi tọa độ để phù hợp với thiết bị, nhưng kết quả nhìn từ client phải giữ cùng vị trí và kích thước logic.

Hợp đồng cũng cần xác định cách xử lý giá trị không hợp lệ. Ví dụ, các hình dạng kiểm tra kích thước ngay khi khởi tạo và ném `IllegalArgumentException` nếu bán kính, chiều rộng hoặc chiều cao không dương hoặc không hữu hạn. Vì thế, mọi lời gọi hợp lệ đến `Renderer` đều nhận được hình học hợp lệ.

## Cấu trúc Bridge cho Circle và Rectangle

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle {
        -double centerX
        -double centerY
        -double radius
        +draw()
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw()
    }
    class Renderer {
        <<interface>>
        +drawCircle(centerX, centerY, radius)
        +drawRectangle(x, y, width, height)
    }
    class VectorRenderer
    class RasterRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : ủy quyền
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

| Vai trò | Thành phần | Trách nhiệm |
|---|---|---|
| Abstraction | `Shape` | Giữ tham chiếu đến `Renderer` và định nghĩa API `draw()`. |
| Refined Abstraction | `Circle`, `Rectangle` | Lưu dữ liệu hình học và gọi đúng thao tác nguyên thủy. |
| Implementor | `Renderer` | Khai báo hợp đồng vẽ cho các hình dạng được hỗ trợ. |
| Concrete Implementor | `VectorRenderer`, `RasterRenderer` | Chuyển hình học logic thành lệnh của backend tương ứng. |

`Shape` có một `Renderer` qua composition. Các lớp hình dạng không tự tạo backend và không cần biết backend là vector hay raster. Ngược lại, renderer không cần tạo hoặc quản lý các đối tượng `Circle` và `Rectangle`; nó chỉ thực hiện các thao tác vẽ mà hợp đồng cung cấp.

## Luồng gọi khi vẽ một hình

Client gọi `draw()` trên hình dạng. Hình dạng chọn thao tác nguyên thủy phù hợp rồi ủy quyền cho renderer đang được giữ bên trong.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Circle (Abstraction mở rộng)
    participant R as Renderer (Implementor)
    participant V as VectorRenderer hoặc RasterRenderer

    C->>S: draw()
    S->>R: drawCircle(centerX, centerY, radius)
    R->>V: thực hiện thao tác theo backend
    V-->>R: hoàn tất
    R-->>S: hoàn tất
    S-->>C: kết thúc lời gọi
```

Hình dạng chịu trách nhiệm xác định *đang vẽ loại hình nào* và các tham số hình học của nó. Renderer chịu trách nhiệm xác định *các tham số đó được chuyển thành đầu ra như thế nào*. Sự phân chia này giữ cho hai chiều có thể thay đổi độc lập.

## Ví dụ Java hoàn chỉnh

Ví dụ sau gom các kiểu vào một lớp bao ngoài để có thể lưu thành `BridgeShapesAndRenderersDemo.java`. Mã dùng Java 8 trở lên. Các renderer in ra lệnh minh họa để làm rõ cách ủy quyền; một backend thực tế sẽ thay phần in log bằng lời gọi đến SVG, Java2D, Canvas hoặc thư viện raster tương ứng.

```java
import java.util.Objects;

public class BridgeShapesAndRenderersDemo {
    // Implementor: hợp đồng vẽ nguyên thủy trong không gian tọa độ logic.
    interface Renderer {
        void drawCircle(double centerX, double centerY, double radius);
        void drawRectangle(double x, double y, double width, double height);
    }

    static final class Geometry {
        private Geometry() {}

        static double requirePositiveFinite(String name, double value) {
            if (!Double.isFinite(value) || value <= 0) {
                throw new IllegalArgumentException(
                        name + " phai la so huu han va lon hon 0");
            }
            return value;
        }

        static double requireFinite(String name, double value) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(name + " phai la so huu han");
            }
            return value;
        }
    }

    // Abstraction: sở hữu dữ liệu kết xuất và ủy quyền cho Renderer.
    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    // Refined Abstraction thứ nhất.
    static final class Circle extends Shape {
        private final double centerX;
        private final double centerY;
        private final double radius;

        Circle(Renderer renderer, double centerX, double centerY, double radius) {
            super(renderer);
            this.centerX = Geometry.requireFinite("centerX", centerX);
            this.centerY = Geometry.requireFinite("centerY", centerY);
            this.radius = Geometry.requirePositiveFinite("radius", radius);
        }

        @Override
        public void draw() {
            renderer().drawCircle(centerX, centerY, radius);
        }
    }

    // Refined Abstraction thứ hai.
    static final class Rectangle extends Shape {
        private final double x;
        private final double y;
        private final double width;
        private final double height;

        Rectangle(Renderer renderer, double x, double y,
                  double width, double height) {
            super(renderer);
            this.x = Geometry.requireFinite("x", x);
            this.y = Geometry.requireFinite("y", y);
            this.width = Geometry.requirePositiveFinite("width", width);
            this.height = Geometry.requirePositiveFinite("height", height);
        }

        @Override
        public void draw() {
            renderer().drawRectangle(x, y, width, height);
        }
    }

    // Concrete Implementor: phát ra lệnh theo định dạng vector/SVG.
    static final class VectorRenderer implements Renderer {
        @Override
        public void drawCircle(double centerX, double centerY, double radius) {
            System.out.printf(
                    "SVG: <circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\"/>%n",
                    centerX, centerY, radius);
        }

        @Override
        public void drawRectangle(double x, double y, double width, double height) {
            System.out.printf(
                    "SVG: <rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\"/>%n",
                    x, y, width, height);
        }
    }

    // Concrete Implementor: đổi đơn vị logic sang pixel và phát lệnh raster.
    static final class RasterRenderer implements Renderer {
        private final double pixelsPerUnit;

        RasterRenderer(double pixelsPerUnit) {
            this.pixelsPerUnit = Geometry.requirePositiveFinite(
                    "pixelsPerUnit", pixelsPerUnit);
        }

        private long toPixel(double logicalValue) {
            return Math.round(logicalValue * pixelsPerUnit);
        }

        @Override
        public void drawCircle(double centerX, double centerY, double radius) {
            System.out.printf(
                    "RASTER: circle center=(%d,%d) radius=%d px%n",
                    toPixel(centerX), toPixel(centerY), toPixel(radius));
        }

        @Override
        public void drawRectangle(double x, double y, double width, double height) {
            System.out.printf(
                    "RASTER: rectangle origin=(%d,%d) size=%dx%d px%n",
                    toPixel(x), toPixel(y), toPixel(width), toPixel(height));
        }
    }

    public static void main(String[] args) {
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer(2.0);

        Shape vectorCircle = new Circle(vector, 10, 12, 5);
        Shape vectorRectangle = new Rectangle(vector, 2, 3, 8, 4);
        Shape rasterCircle = new Circle(raster, 10, 12, 5);
        Shape rasterRectangle = new Rectangle(raster, 2, 3, 8, 4);

        vectorCircle.draw();
        vectorRectangle.draw();
        rasterCircle.draw();
        rasterRectangle.draw();
    }
}
```

Kết quả minh họa có thể tương tự:

```text
SVG: <circle cx="10.0" cy="12.0" r="5.0"/>
SVG: <rect x="2.0" y="3.0" width="8.0" height="4.0"/>
RASTER: circle center=(20,24) radius=10 px
RASTER: rectangle origin=(4,6) size=16x8 px
```

`Circle` luôn gọi `drawCircle`; `Rectangle` luôn gọi `drawRectangle`. Cả hai không thay đổi khi backend thay đổi. `RasterRenderer` áp dụng tỷ lệ pixel của nó, còn `VectorRenderer` phát lệnh SVG. Việc chuyển đổi đơn vị nằm trong Concrete Implementor.

## Vì sao không đưa mã backend vào lớp hình dạng?

Nếu `Circle.draw()` tự kiểm tra `renderer instanceof VectorRenderer` rồi phát SVG, hoặc kiểm tra `RasterRenderer` để gọi API pixel, lớp `Circle` sẽ biết các backend cụ thể. Mỗi backend mới lại buộc các lớp hình dạng phải thêm nhánh điều kiện.

Thiết kế Bridge giữ lời gọi qua interface:

```java
// Trong Circle:
renderer().drawCircle(centerX, centerY, radius);
```

Không có nhánh theo loại renderer. Đối tượng được truyền vào constructor quyết định cách thực hiện. Điều này cũng giúp kiểm thử `Circle` bằng một renderer giả mà không cần tạo SVG hay bitmap thật.

## Chọn mức độ trừu tượng cho thao tác nguyên thủy

`drawCircle` và `drawRectangle` là các thao tác ở mức hình dạng. Chúng thuận tiện khi tập hình dạng tương đối ổn định và mỗi backend có thể kết xuất trực tiếp từng loại. Tuy nhiên, việc chọn mức độ nguyên thủy ảnh hưởng đến khả năng mở rộng.

| Cách thiết kế | Ví dụ hợp đồng | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Nguyên thủy theo hình dạng | `drawCircle`, `drawRectangle` | Dễ hiểu, tham số rõ, backend có thể tối ưu riêng từng hình. | Thêm hình dạng mới thường yêu cầu thêm phương thức vào mọi renderer. |
| Nguyên thủy hình học thấp hơn | `moveTo`, `lineTo`, `arcTo`, `closePath`, `fill` | Backend cần một bộ thao tác hình học chung; nhiều hình có thể được xây từ các thao tác đó. | Logic chuyển hình dạng thành đường dẫn có thể phức tạp và bị lặp ở nhiều lớp hình dạng. |
| Đường dẫn tổng quát | `drawPath(Path path)` | Hợp đồng có thể phục vụ nhiều hình dạng và đường cong. | Cần một mô hình `Path` ổn định, độc lập với API của backend. |

Với yêu cầu chỉ có `Circle` và `Rectangle`, hai phương thức theo hình dạng tạo hợp đồng trực tiếp và dễ học. Nếu hệ thống có hàng trăm loại hình dạng thay đổi thường xuyên, một hợp đồng dựa trên `Path` hoặc các thao tác hình học tổng quát có thể phù hợp hơn.

Tránh tạo một phương thức chung như `draw(Object shape)` rồi để renderer kiểm tra `instanceof Circle`, `instanceof Rectangle`. Cách đó chuyển việc phân nhánh loại hình dạng xuống backend, làm cho mỗi renderer phải biết hệ phân cấp Abstraction và khiến việc thêm hình dạng vẫn đòi sửa các renderer.

## Khi thêm hình dạng hoặc backend

Với hợp đồng theo hình dạng hiện tại:

- **Thêm backend:** tạo một lớp mới triển khai `Renderer` và hiện thực `drawCircle` cùng `drawRectangle`. Các lớp hình dạng không cần sửa.
- **Thêm hình dạng:** tạo một lớp con mới của `Shape` và gọi thao tác tương ứng. Nếu hợp đồng cần thao tác mới, cập nhật interface `Renderer` và tất cả Concrete Implementor.
- **Thêm biến thể hình dạng:** nếu đó chỉ là dữ liệu hoặc quy tắc nghiệp vụ riêng, tạo Refined Abstraction thích hợp; không tạo một lớp cho từng tổ hợp backend.

| Hình dạng | Vector | Raster |
|---|---|---|
| Circle | `Circle` + `VectorRenderer` | `Circle` + `RasterRenderer` |
| Rectangle | `Rectangle` + `VectorRenderer` | `Rectangle` + `RasterRenderer` |

Ta có bốn tổ hợp đối tượng nhưng chỉ cần hai lớp hình dạng và hai lớp renderer. Khi thêm `SvgRenderer` hoặc `CanvasRenderer`, ta chỉ bổ sung Concrete Implementor. Khi thêm `Triangle`, ta bổ sung lớp hình dạng và mở rộng hợp đồng theo mức nguyên thủy đã chọn.

## Kiểm thử hợp đồng và việc ủy quyền

Một `RecordingRenderer` có thể ghi lại thao tác và tham số để kiểm tra hình dạng gọi đúng primitive. Cách này kiểm tra hành vi của Abstraction mà không phụ thuộc vào đầu ra của backend thật.

```java
static final class RecordingRenderer implements Renderer {
    String operation;
    double[] arguments;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        operation = "circle";
        arguments = new double[] {centerX, centerY, radius};
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        operation = "rectangle";
        arguments = new double[] {x, y, width, height};
    }
}

static void verifyCircleDelegation() {
    RecordingRenderer renderer = new RecordingRenderer();
    Shape circle = new Circle(renderer, 4, 6, 3);
    circle.draw();

    if (!"circle".equals(renderer.operation)
            || renderer.arguments[0] != 4
            || renderer.arguments[1] != 6
            || renderer.arguments[2] != 3) {
        throw new AssertionError("Circle did not delegate the expected geometry");
    }
}
```

Ngoài kiểm thử ủy quyền, mỗi Concrete Implementor cần kiểm thử hợp đồng tọa độ và kích thước. Với cùng một đầu vào logic, các backend phải biểu diễn cùng hình học, dù cách lưu hoặc phát lệnh khác nhau. Ví dụ, nếu `RasterRenderer` dùng hệ số `pixelsPerUnit`, kiểm thử cần xác nhận phép đổi đơn vị áp dụng nhất quán cho cả vị trí và kích thước.

Các trường hợp nên kiểm tra gồm:

- Bán kính, chiều rộng và chiều cao bằng 0 hoặc âm bị từ chối ở lớp hình dạng.
- Tọa độ `NaN` hoặc vô cực bị từ chối.
- `Circle.draw()` gọi đúng `drawCircle` với tâm và bán kính đã lưu.
- `Rectangle.draw()` gọi đúng `drawRectangle` với gốc và kích thước đã lưu.
- Một renderer mới có thể dùng với cả hai hình dạng mà không cần thay đổi mã của chúng.

## Lỗi thiết kế thường gặp

- **Để hình dạng tự gọi API của backend:** `Circle` phụ thuộc trực tiếp vào SVG, Java2D hoặc Canvas và không còn độc lập.
- **Dùng một interface quá mơ hồ:** `draw(Object)` khiến renderer phải dò kiểu và biết các lớp hình dạng cụ thể.
- **Không quy định hệ tọa độ:** backend diễn giải gốc, chiều trục hoặc đơn vị khác nhau, làm cùng hình có vị trí và kích thước không nhất quán.
- **Đặt quá nhiều chi tiết backend vào hợp đồng:** tham số như `SvgElement` hoặc `BufferedImage` làm interface gắn với một nền tảng.
- **Chọn primitive không phù hợp:** primitive quá cao khiến backend không kiểm soát được kết xuất; primitive quá thấp khiến Abstraction phải điều phối nhiều lệnh hình học không cần thiết.
- **Quên cập nhật tất cả renderer khi mở rộng hợp đồng bắt buộc:** một Concrete Implementor không hỗ trợ đúng primitive sẽ phá vỡ khả năng thay thế.

## Ghi nhớ

Để `Circle` và `Rectangle` làm việc với nhiều backend, hãy để `Shape` giữ một `Renderer` và ủy quyền qua các thao tác nguyên thủy có ngữ nghĩa rõ như `drawCircle` và `drawRectangle`. Hợp đồng cần thống nhất cách hiểu tọa độ, kích thước và lỗi đầu vào. Mỗi Concrete Implementor chuyển các tham số logic thành lệnh riêng của backend. Khi chọn mức primitive, hãy cân bằng giữa tính trực tiếp của thao tác theo hình dạng và khả năng tái sử dụng của các primitive hình học tổng quát.
