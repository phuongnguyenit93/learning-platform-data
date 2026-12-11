# Bổ sung loại hình mới mà không sửa các renderer đã đủ năng lực

Một lợi ích quan trọng của Bridge là có thể mở rộng phía abstraction mà không phải sửa từng implementation. Với ví dụ hình vẽ, ta muốn thêm `Triangle` hoặc `Polygon` mà các renderer vector và raster hiện có vẫn hoạt động. Điều này chỉ đạt được khi hợp đồng `Renderer` mô tả một khả năng đủ tổng quát, chẳng hạn render một đường hình học (`GeometryPath`) cùng kiểu nét và màu, thay vì định nghĩa một phương thức riêng cho từng loại hình.

Điều kiện “renderer đã đủ năng lực” rất quan trọng: hình mới phải được biểu diễn bằng những dữ liệu và thao tác mà hợp đồng hiện tại hỗ trợ. Nếu hình mới đòi hỏi một năng lực thực sự chưa có, như render bề mặt 3D hoặc hiệu ứng vật liệu đặc biệt, không thể chỉ thêm một lớp abstraction rồi kỳ vọng backend tự hiểu. Khi đó cần thiết kế phần mở rộng hợp đồng hoặc một cơ chế tương thích phù hợp.

## 1. Nhìn thấy vấn đề trong hợp đồng quá cụ thể

Giả sử ban đầu hệ thống chỉ có hình tròn và hình chữ nhật. Một thiết kế đơn giản có thể khai báo:

```java
interface Renderer {
    void drawCircle(double radius);
    void drawRectangle(double width, double height);
}
```

Khi thêm `Triangle`, ta phải thêm `drawTriangle(...)` vào `Renderer`. Tất cả lớp hiện thực như `VectorRenderer`, `RasterRenderer` và các renderer khác đều phải bổ sung phương thức này để tiếp tục biên dịch. Mỗi loại hình mới lại làm thay đổi hợp đồng của mọi backend.

```mermaid
classDiagram
    class Renderer {
        <<Implementor>>
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    class VectorRenderer {
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    class RasterRenderer {
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

Hợp đồng đang mô tả danh sách loại hình thay vì mô tả năng lực render chung. Abstraction và implementation vì thế bị ghép theo từng loại hình. Nếu có nhiều renderer, mỗi lần thêm hình mới sẽ tạo ra một loạt thay đổi ở phía implementation.

Một cách khác là để renderer nhận một biểu diễn hình học tổng quát:

```java
interface Renderer {
    void render(GeometryPath path, PaintStyle style);
}
```

`GeometryPath` mô tả đường viền bằng các điểm hoặc lệnh hình học. `PaintStyle` mô tả cách tô và vẽ nét. Renderer chỉ cần hiểu hợp đồng hình học này; nó không cần biết path được tạo bởi `Circle`, `Rectangle` hay `Triangle`.

## 2. Cấu trúc Bridge sau khi ổn định hợp đồng

Trong thiết kế này, phía abstraction chứa các loại hình. Mỗi loại hình chịu trách nhiệm chuyển dữ liệu riêng của nó thành một `GeometryPath`, rồi ủy quyền cho renderer. Phía implementation chứa các cách render path đó, ví dụ vector hoặc raster.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        -PaintStyle style
        #createGeometry() GeometryPath
        +draw()
    }
    class Circle {
        <<Refined Abstraction>>
        -double radius
        #createGeometry() GeometryPath
    }
    class Rectangle {
        <<Refined Abstraction>>
        -double width
        -double height
        #createGeometry() GeometryPath
    }
    class Triangle {
        <<Refined Abstraction>>
        -Point a
        -Point b
        -Point c
        #createGeometry() GeometryPath
    }
    class Renderer {
        <<Implementor>>
        +render(path, style)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    class GeometryPath {
        <<Value Object>>
        -List~Point~ points
        -boolean closed
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape <|-- Triangle
    Shape --> Renderer : delegates
    Shape ..> GeometryPath : creates
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

Các vai trò được phân chia như sau:

- `Shape` là **Abstraction**. Nó giữ tham chiếu `Renderer`, giữ kiểu vẽ và điều phối thao tác `draw()`.
- `Circle`, `Rectangle` và `Triangle` là **Refined Abstraction**. Mỗi lớp biết cách tạo biểu diễn hình học của chính nó.
- `Renderer` là **Implementor**. Hợp đồng này mô tả thao tác ổn định: render một path với style.
- `VectorRenderer` và `RasterRenderer` là **Concrete Implementor**. Chúng chuyển path thành đầu ra theo cách riêng.
- `GeometryPath` là đối tượng dữ liệu trung gian. Nó không phải một renderer hay một loại hình; nó là cách biểu diễn hình học mà mọi renderer đã cam kết hỗ trợ.

Điểm mấu chốt nằm ở chiều phụ thuộc: lớp hình tạo ra path; renderer tiêu thụ path. Renderer không cần kiểm tra kiểu của lớp hình để quyết định cách vẽ.

## 3. Ví dụ Java: thêm Triangle mà không sửa renderer

Ví dụ sau dùng `GeometryPath` gồm các điểm và cờ đóng đường. Renderer vector tạo lệnh path dạng SVG; renderer raster chuyển các điểm thành `Path2D` và vẽ lên ảnh. Mô hình path đơn giản này đủ để minh họa các đa giác và đường khép kín. Hệ thống đồ họa thực tế có thể mở rộng path bằng các lệnh cong Bézier, transform hoặc clipping nếu đó là năng lực chung cần thiết.

Lưu đoạn mã vào `BridgeShapeDemo.java`. Các kiểu được đặt lồng trong một lớp để ví dụ có thể biên dịch độc lập bằng Java có thư viện đồ họa chuẩn `java.desktop`.

```java
import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.geom.Path2D;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeShapeDemo {

    static final class Point {
        final double x;
        final double y;

        Point(double x, double y) {
            this.x = x;
            this.y = y;
        }
    }

    // Biểu diễn hình học chung, không phụ thuộc loại Shape cụ thể.
    static final class GeometryPath {
        private final List<Point> points;
        private final boolean closed;

        GeometryPath(List<Point> points, boolean closed) {
            if (points == null || points.size() < 2) {
                throw new IllegalArgumentException("A path needs at least two points");
            }
            this.points = Collections.unmodifiableList(new ArrayList<>(points));
            this.closed = closed;
        }

        List<Point> getPoints() {
            return points;
        }

        boolean isClosed() {
            return closed;
        }
    }

    static final class PaintStyle {
        private final Color fill;
        private final Color stroke;
        private final float strokeWidth;

        PaintStyle(Color fill, Color stroke, float strokeWidth) {
            this.fill = Objects.requireNonNull(fill);
            this.stroke = Objects.requireNonNull(stroke);
            if (strokeWidth <= 0) {
                throw new IllegalArgumentException("strokeWidth must be positive");
            }
            this.strokeWidth = strokeWidth;
        }

        Color getFill() {
            return fill;
        }

        Color getStroke() {
            return stroke;
        }

        float getStrokeWidth() {
            return strokeWidth;
        }
    }

    // Implementor: chỉ biết render path và style tổng quát.
    interface Renderer {
        void render(GeometryPath path, PaintStyle style);
    }

    // Concrete Implementor: chuyển path thành lệnh vector.
    static final class VectorRenderer implements Renderer {
        @Override
        public void render(GeometryPath path, PaintStyle style) {
            StringBuilder data = new StringBuilder();
            List<Point> points = path.getPoints();

            for (int i = 0; i < points.size(); i++) {
                Point point = points.get(i);
                data.append(i == 0 ? "M " : " L ")
                    .append(point.x).append(' ').append(point.y);
            }

            if (path.isClosed()) {
                data.append(" Z");
            }

            System.out.println("VECTOR path=" + data
                    + " fill=" + toHex(style.getFill())
                    + " stroke=" + toHex(style.getStroke()));
        }

        private String toHex(Color color) {
            return String.format("#%02x%02x%02x",
                    color.getRed(), color.getGreen(), color.getBlue());
        }
    }

    // Concrete Implementor: raster hóa path bằng Graphics2D.
    static final class RasterRenderer implements Renderer {
        @Override
        public void render(GeometryPath path, PaintStyle style) {
            BufferedImage image = new BufferedImage(
                    256, 256, BufferedImage.TYPE_INT_ARGB);
            Graphics2D graphics = image.createGraphics();

            try {
                Path2D.Double geometry = new Path2D.Double();
                List<Point> points = path.getPoints();
                Point first = points.get(0);
                geometry.moveTo(first.x, first.y);

                for (int i = 1; i < points.size(); i++) {
                    Point point = points.get(i);
                    geometry.lineTo(point.x, point.y);
                }

                if (path.isClosed()) {
                    geometry.closePath();
                    graphics.setColor(style.getFill());
                    graphics.fill(geometry);
                }

                graphics.setColor(style.getStroke());
                graphics.setStroke(new BasicStroke(style.getStrokeWidth()));
                graphics.draw(geometry);
            } finally {
                graphics.dispose();
            }

            System.out.println("RASTER image=" + image.getWidth()
                    + "x" + image.getHeight());
        }
    }

    // Abstraction: giữ renderer và ủy quyền sau khi tạo path.
    static abstract class Shape {
        private final Renderer renderer;
        private final PaintStyle style;

        protected Shape(Renderer renderer, PaintStyle style) {
            this.renderer = Objects.requireNonNull(renderer);
            this.style = Objects.requireNonNull(style);
        }

        protected abstract GeometryPath createGeometry();

        public final void draw() {
            renderer.render(createGeometry(), style);
        }
    }

    static final class Circle extends Shape {
        private final double centerX;
        private final double centerY;
        private final double radius;

        Circle(Renderer renderer, PaintStyle style,
               double centerX, double centerY, double radius) {
            super(renderer, style);
            if (radius <= 0) {
                throw new IllegalArgumentException("radius must be positive");
            }
            this.centerX = centerX;
            this.centerY = centerY;
            this.radius = radius;
        }

        @Override
        protected GeometryPath createGeometry() {
            List<Point> points = new ArrayList<>();
            int segments = 48;
            for (int i = 0; i < segments; i++) {
                double angle = 2.0 * Math.PI * i / segments;
                points.add(new Point(
                        centerX + radius * Math.cos(angle),
                        centerY + radius * Math.sin(angle)));
            }
            return new GeometryPath(points, true);
        }
    }

    static final class Rectangle extends Shape {
        private final double x;
        private final double y;
        private final double width;
        private final double height;

        Rectangle(Renderer renderer, PaintStyle style,
                  double x, double y, double width, double height) {
            super(renderer, style);
            this.x = x;
            this.y = y;
            this.width = width;
            this.height = height;
        }

        @Override
        protected GeometryPath createGeometry() {
            return new GeometryPath(Arrays.asList(
                    new Point(x, y),
                    new Point(x + width, y),
                    new Point(x + width, y + height),
                    new Point(x, y + height)), true);
        }
    }

    // Refined Abstraction mới: chỉ tạo hình học của tam giác.
    static final class Triangle extends Shape {
        private final Point a;
        private final Point b;
        private final Point c;

        Triangle(Renderer renderer, PaintStyle style,
                 Point a, Point b, Point c) {
            super(renderer, style);
            this.a = Objects.requireNonNull(a);
            this.b = Objects.requireNonNull(b);
            this.c = Objects.requireNonNull(c);
        }

        @Override
        protected GeometryPath createGeometry() {
            return new GeometryPath(Arrays.asList(a, b, c), true);
        }
    }

    public static void main(String[] args) {
        PaintStyle style = new PaintStyle(Color.WHITE, Color.BLACK, 2.0f);
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer();

        new Circle(vector, style, 80, 80, 30).draw();
        new Rectangle(raster, style, 20, 20, 100, 60).draw();

        // Hình mới được ghép với cả hai renderer hiện có.
        new Triangle(vector, style,
                new Point(40, 180), new Point(100, 120), new Point(160, 180)).draw();
        new Triangle(raster, style,
                new Point(40, 180), new Point(100, 120), new Point(160, 180)).draw();
    }
}
```

`Triangle` chỉ thêm dữ liệu ba đỉnh và cách tạo `GeometryPath`. Lớp này không kiểm tra `renderer` là vector hay raster. Hai renderer cũng không kiểm tra path được tạo từ tam giác hay hình chữ nhật. Chúng chỉ xử lý một hợp đồng chung, vì vậy không cần sửa `Renderer`, `VectorRenderer` hoặc `RasterRenderer` khi thêm tam giác.

## 4. Quy trình bổ sung một loại hình mới

Khi cần thêm `Triangle`, `Polygon` hoặc một loại hình khác, hãy làm theo các bước:

1. Xác định hình mới có thể biểu diễn bằng `GeometryPath` và `PaintStyle` hiện tại không.
2. Tạo lớp refined abstraction kế thừa `Shape`, giữ dữ liệu riêng của hình đó.
3. Cài đặt `createGeometry()` để chuyển dữ liệu thành path hợp lệ.
4. Dùng constructor truyền một `Renderer` vào hình, không tạo renderer cụ thể bên trong lớp hình.
5. Kiểm tra hình mới với từng renderer hiện có để xác nhận cả hai thực hiện đúng hợp đồng.
6. Kiểm tra lại các hình cũ để chắc rằng việc bổ sung không làm thay đổi hành vi trước đó.

Các bước này chỉ thêm một lớp ở phía abstraction. Chúng giữ nguyên phía implementation khi hợp đồng render đã đủ biểu đạt hình học mới.

## 5. Điều kiện để không phải sửa renderer

Không phải mọi loại hình mới đều tự động tương thích. Có thể chia tình huống thành ba nhóm:

| Loại thay đổi | Ví dụ | Hướng xử lý |
|---|---|---|
| Hình mới chỉ dùng năng lực hình học đã có | Tam giác, đa giác, hình chữ nhật bo góc được xấp xỉ bằng các đoạn thẳng | Thêm refined abstraction tạo `GeometryPath`; giữ nguyên renderer |
| Hình mới cần biểu diễn phong phú hơn nhưng có thể mở rộng mô hình dữ liệu chung | Đường cong Bézier, nhiều subpath, transform | Mở rộng `GeometryPath` thành một mô hình path có các lệnh hình học ổn định; cập nhật các renderer theo hợp đồng mới một cách có chủ đích |
| Hình mới cần năng lực backend hoàn toàn khác | Bề mặt 3D, shader, vật liệu hoặc văn bản cần engine chuyên biệt | Thiết kế capability/interface bổ sung, adapter hoặc renderer phù hợp; không giả định backend cũ có thể thực hiện năng lực chưa hỗ trợ |

Điều kiện của bài toán là renderer hiện có đã đủ năng lực. Nếu một backend không thể biểu diễn path hoặc style theo hợp đồng, việc giữ nguyên backend sẽ dẫn tới kết quả sai hoặc phải tạo nhánh xử lý đặc biệt. Khi đó cần làm rõ khả năng hỗ trợ thay vì che giấu giới hạn.

Nếu hợp đồng có nhiều năng lực tùy chọn, có thể biểu diễn bằng capability riêng, ví dụ `GradientRenderer` hoặc `TextRenderer`, thay vì thêm hàng loạt phương thức mặc định không có ý nghĩa vào mọi renderer. Phía tạo đối tượng có thể kiểm tra capability ở nơi cấu hình hoặc chọn backend. Không nên để mỗi lớp hình tự kiểm tra kiểu concrete renderer, vì điều đó sẽ đảo ngược phụ thuộc và làm các biến thể hình biết chi tiết implementation.

## 6. Những cách làm khiến Bridge mất tác dụng

**Thêm phương thức theo từng loại hình vào `Renderer`.** Cách này khiến mỗi hình mới buộc mọi renderer hiện có thay đổi. Hãy giữ hợp đồng ở mức thao tác chung mà các backend thực sự hỗ trợ.

**Để renderer nhận `Shape` rồi dùng `instanceof`.** Ví dụ `if (shape instanceof Triangle) ... else if (shape instanceof Circle) ...` khiến backend biết toàn bộ cây abstraction. Mỗi hình mới lại phải sửa mọi renderer, chỉ chuyển sự bùng nổ lớp từ kế thừa sang các nhánh điều kiện.

**Tạo renderer bên trong lớp hình.** Nếu `Triangle` gọi `new VectorRenderer()`, hình mới đã khóa vào một backend. Hãy nhận `Renderer` qua constructor để client hoặc factory lựa chọn tổ hợp.

**Đưa thuật toán render vào lớp hình.** Nếu `Triangle.draw()` trực tiếp tạo SVG hoặc thao tác `Graphics2D`, abstraction đã chứa logic của một implementation. Hãy để hình tạo mô hình hình học và ủy quyền phần render.

**Làm hợp đồng quá chung chung.** Một phương thức nhận `Object` hoặc `Map<String, Object>` có thể tránh sửa interface lúc đầu nhưng khiến renderer phải ép kiểu, đọc khóa và kiểm tra dữ liệu không an toàn. Hợp đồng chung phải có cấu trúc và kiểu dữ liệu rõ ràng như `GeometryPath` và `PaintStyle`.

## 7. Kiểm tra thiết kế sau khi mở rộng

Sau khi thêm một loại hình, hãy kiểm tra các điểm sau:

- Lớp hình mới chỉ phụ thuộc vào abstraction `Renderer`.
- Lớp hình mới chuyển dữ liệu của nó thành kiểu dữ liệu hình học chung.
- Renderer không cần `instanceof`, ép kiểu hoặc so sánh tên lớp hình.
- Không có phương thức riêng cho loại hình mới được thêm vào interface implementor nếu năng lực chung đã đủ.
- Cùng một hình có thể dùng với nhiều renderer qua constructor.
- Các renderer hiện có vẫn đáp ứng hợp đồng cho cả hình cũ và hình mới.
- Nếu hình mới vượt khả năng backend, giới hạn đó được thể hiện rõ bằng capability hoặc kết quả không hỗ trợ có chủ đích.

Có thể kiểm thử hợp đồng bằng cách gửi cùng một `GeometryPath` tới từng renderer và xác nhận renderer xử lý được path đóng, path mở, số điểm hợp lệ và style. Sau đó kiểm tra một `Triangle` có thể render qua cả `VectorRenderer` lẫn `RasterRenderer`. Đây là cách xác minh khả năng thay thế implementor và khả năng mở rộng abstraction.

Bridge giúp thêm loại hình mà không sửa renderer khi hợp đồng implementor đã mô tả đúng năng lực render chung. Abstraction chịu trách nhiệm chuyển hình thành biểu diễn hình học; implementation chịu trách nhiệm chuyển biểu diễn đó thành đầu ra cụ thể. Khi ranh giới này ổn định, mỗi phía có thể được mở rộng độc lập và số lớp kết hợp không tăng theo mọi cặp hình và renderer.
