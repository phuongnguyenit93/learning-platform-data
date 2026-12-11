# Phân tích bối cảnh thiết kế chủ động và tích hợp thành phần có giao diện không tương thích

## Hai vấn đề khác nhau thường bị nhầm lẫn

Bridge và Adapter đều có thể sử dụng interface, composition và ủy quyền. Vì vậy, nhìn vào một đoạn mã có trường tham chiếu đến interface chưa đủ để xác định mẫu nào đang được áp dụng. Cần bắt đầu từ bối cảnh thiết kế và câu hỏi mà hệ thống cần giải quyết.

- **Bridge** phù hợp khi ta chủ động thiết kế một abstraction có nhiều biến thể và phần thực hiện cũng có nhiều biến thể. Hai chiều này cần thay đổi độc lập, nên ta tách chúng thành hai hệ phân cấp và kết nối bằng composition.
- **Adapter** phù hợp khi đã có một thành phần hoặc thư viện cung cấp API không khớp với API mà client cần. Ta bọc thành phần đó và chuyển đổi lời gọi, tham số hoặc kết quả để client có thể sử dụng nó qua interface mong đợi.

Hãy xem xét hệ thống đồ họa. Sản phẩm cần hỗ trợ nhiều hình dạng như `Circle`, `Rectangle`, đồng thời cần kết xuất bằng SVG, Canvas hoặc một thư viện raster của bên thứ ba. Việc hình dạng và backend thay đổi độc lập là bối cảnh cho Bridge. Nếu thư viện raster cũ có API khác với hợp đồng `Renderer` mà hệ thống đã chọn, việc chuyển đổi API cũ sang `Renderer` là bối cảnh cho Adapter.

Hai mẫu không loại trừ nhau. Một Adapter có thể đóng vai trò Concrete Implementor trong cấu trúc Bridge: Bridge tổ chức hai chiều biến thể; Adapter giúp một backend cũ đáp ứng hợp đồng của phía Implementor.

## Phân tích bối cảnh trước khi chọn mẫu

Trước khi viết lớp, hãy xác định nguồn gốc của hai phía và lý do cần tách chúng.

| Câu hỏi phân tích | Nếu câu trả lời là... | Hướng thiết kế |
|---|---|---|
| Ta đang xây dựng một API mới với nhiều loại abstraction và nhiều cách thực hiện? | Có; cả hai chiều sẽ tiếp tục mở rộng. | Xem xét Bridge. |
| Ta đã có thư viện hoặc lớp cũ và không thể sửa API của nó? | Có; chữ ký hoặc ngữ nghĩa lời gọi không khớp. | Xem xét Adapter. |
| Ta muốn thêm backend mới mà không sửa các lớp hình dạng? | Có; backend là một chiều biến thể độc lập. | Đặt backend sau Implementor trong Bridge. |
| Ta chỉ cần chuyển `drawEllipse(x, y, w, h)` thành `drawCircle(cx, cy, r)`? | Có; đây là chuyển đổi giữa hai hợp đồng. | Adapter có thể đủ. |
| Ta cần cả nhiều loại hình dạng lẫn nhiều thư viện vẽ, trong đó một thư viện có API cũ? | Có; có cả hai vấn đề. | Bridge cho cấu trúc chung và Adapter cho thư viện cũ. |

Không nên chọn Bridge chỉ vì có hai interface, hoặc chọn Adapter chỉ vì một lớp đang ủy quyền cho đối tượng khác. Mục tiêu của thiết kế mới và sự không tương thích của thành phần hiện có mới là căn cứ chính.

## Bối cảnh chủ động thiết kế: dùng Bridge cho hình dạng và renderer

Giả sử ta kiểm soát mã nguồn ứng dụng và đang thiết kế hệ thống đồ họa mới. Các hình dạng cần có API cấp cao `draw()`. Các backend cần cung cấp thao tác vẽ hình tròn và hình chữ nhật. Hai chiều dự kiến thay đổi riêng:

- Nhóm nghiệp vụ có thể bổ sung `Triangle`, `Polygon` hoặc `RoundedRectangle`.
- Nhóm nền tảng có thể bổ sung `SvgRenderer`, `CanvasRenderer` hoặc `PdfRenderer`.

Nếu dùng kế thừa để tạo lớp cho từng tổ hợp, số lớp tăng theo tích của số hình dạng và số backend. Bridge tách chúng:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle {
        +draw()
    }
    class Rectangle {
        +draw()
    }
    class Renderer {
        <<interface>>
        +drawCircle(cx, cy, radius, color)
        +drawRectangle(x, y, width, height, color)
    }
    class SvgRenderer
    class CanvasRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : composition
    Renderer <|.. SvgRenderer
    Renderer <|.. CanvasRenderer
```

Trong cấu trúc này, `Shape` là Abstraction; `Circle` và `Rectangle` là Refined Abstraction; `Renderer` là Implementor; `SvgRenderer` và `CanvasRenderer` là Concrete Implementor. `Shape` giữ tham chiếu đến `Renderer` qua composition và ủy quyền thao tác vẽ.

Ví dụ hợp đồng và abstraction có thể được viết như sau:

```java
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

abstract class Shape {
    private final Renderer renderer;
    private final String color;

    protected Shape(Renderer renderer, String color) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
        this.color = Objects.requireNonNull(color, "color");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    protected final String color() {
        return color;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, String color,
           double centerX, double centerY, double radius) {
        super(renderer, color);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius, color());
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, String color,
              double x, double y, double width, double height) {
        super(renderer, color);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive and finite");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer().drawRectangle(x, y, width, height, color());
    }
}
```

Hai lớp hình dạng không biết renderer tạo SVG hay vẽ lên Canvas. Khi thêm `PdfRenderer`, ta triển khai `Renderer` mới và có thể dùng nó với cả `Circle` lẫn `Rectangle`. Khi thêm `Triangle`, ta thêm abstraction hình dạng và mở rộng hợp đồng theo các primitive đã chọn.

## Bối cảnh tích hợp: dùng Adapter cho API cũ không tương thích

Giả sử hệ thống đã có hợp đồng `Renderer` ở trên, nhưng một thư viện raster cũ không triển khai interface đó. Ta không thể sửa thư viện. API của nó trông như sau:

```java
final class LegacyRasterEngine {
    void ellipse(int left, int top, int width, int height, int argb) {
        // Gọi API raster cũ để vẽ ellipse.
    }

    void rectangle(int left, int top, int width, int height, int argb) {
        // Gọi API raster cũ để vẽ hình chữ nhật.
    }
}
```

Sự khác biệt so với `Renderer` gồm:

- Thư viện dùng tọa độ góc trên bên trái và kích thước nguyên; `Renderer` dùng tọa độ tâm và bán kính dạng `double` cho hình tròn.
- Thư viện nhận màu ở dạng số nguyên ARGB; `Renderer` nhận màu dạng chuỗi `#RRGGBB`.
- Tên phương thức và thứ tự tham số khác nhau.

Đây là vấn đề tích hợp API. Ta tạo **object Adapter** để giữ một `LegacyRasterEngine` và chuyển đổi lời gọi từ `Renderer` sang API cũ.

```java
import java.util.Objects;

final class LegacyRasterRendererAdapter implements Renderer {
    private final LegacyRasterEngine engine;

    LegacyRasterRendererAdapter(LegacyRasterEngine engine) {
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        int left = roundPixel(centerX - radius);
        int top = roundPixel(centerY - radius);
        int diameter = roundPixel(radius * 2.0);
        engine.ellipse(left, top, diameter, diameter, toArgb(color));
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        engine.rectangle(roundPixel(x), roundPixel(y),
                roundPixel(width), roundPixel(height), toArgb(color));
    }

    private int roundPixel(double value) {
        if (!Double.isFinite(value)
                || value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("coordinate outside raster range");
        }
        return (int) Math.round(value);
    }

    private int toArgb(String color) {
        Objects.requireNonNull(color, "color");
        if (!color.matches("#[0-9a-fA-F]{6}")) {
            throw new IllegalArgumentException("Expected color in #RRGGBB format");
        }
        return (int) (0xFF000000L | Long.parseLong(color.substring(1), 16));
    }
}
```

Adapter chịu trách nhiệm chuyển đổi hình học và màu sắc. Với hình tròn, nó tính góc trái và góc trên từ tâm trừ bán kính, sau đó chuyển đường kính thành pixel nguyên. Việc làm tròn có thể làm mất độ chính xác dưới một pixel; đó là đặc tính cần được công bố và kiểm thử của adapter. Nếu backend có quy tắc khác về pixel hoặc gốc tọa độ, adapter phải thực hiện phép biến đổi tương ứng.

## Kết hợp Bridge và Adapter trong cùng hệ thống

Khi dùng `LegacyRasterRendererAdapter` làm một Concrete Implementor, toàn bộ hệ thống có cả hai mẫu:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(cx, cy, radius, color)
        +drawRectangle(x, y, width, height, color)
    }
    class SvgRenderer
    class LegacyRasterRendererAdapter {
        -LegacyRasterEngine engine
        +drawCircle(...)
        +drawRectangle(...)
    }
    class LegacyRasterEngine

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : Bridge composition
    Renderer <|.. SvgRenderer
    Renderer <|.. LegacyRasterRendererAdapter : Adapter
    LegacyRasterRendererAdapter --> LegacyRasterEngine : bọc và chuyển đổi
```

Client tạo đối tượng hình dạng với renderer phù hợp:

```java
Renderer svg = new SvgRenderer();
Renderer legacyRaster =
        new LegacyRasterRendererAdapter(new LegacyRasterEngine());

Shape circleOnSvg = new Circle(svg, "#3366CC", 50, 40, 12);
Shape rectangleOnRaster =
        new Rectangle(legacyRaster, "#CC6633", 10, 15, 80, 30);

circleOnSvg.draw();
rectangleOnRaster.draw();
```

Ở đây:

- Bridge cho phép cùng một `Circle` hoặc `Rectangle` làm việc với các renderer khác nhau.
- Adapter cho phép thư viện raster cũ xuất hiện như một `Renderer` hợp lệ.
- `Shape` không biết adapter tồn tại; nó chỉ biết interface `Renderer`.
- Adapter không cần biết lớp `Circle` hoặc `Rectangle`; nó chỉ chuyển các thao tác của hợp đồng.

Sự kết hợp này giữ cho mã nghiệp vụ không phụ thuộc trực tiếp vào API bên thứ ba, đồng thời cho phép thay backend mà không tạo các lớp tổ hợp theo từng hình dạng.

## Phân biệt object Adapter và class Adapter

Ví dụ trên là **object Adapter**: adapter chứa một đối tượng `LegacyRasterEngine` và ủy quyền lời gọi cho nó. Cách này thường linh hoạt vì có thể bọc một instance đã được cấu hình, hoạt động với lớp `final` và không phụ thuộc vào việc kế thừa từ lớp adaptee.

**Class Adapter** dùng kế thừa để thích nghi API, thường triển khai target interface đồng thời kế thừa adaptee. Cách này bị giới hạn bởi cơ chế đơn kế thừa lớp của Java và không dùng được nếu adaptee là `final`. Nó cũng làm adapter phụ thuộc mạnh vào lớp cụ thể.

Với thư viện bên thứ ba, object Adapter thường là lựa chọn thực tế hơn vì ta không sở hữu vòng đời hoặc cấu trúc kế thừa của thư viện.

## Khi nào chỉ cần Adapter, khi nào cần Bridge?

| Bối cảnh | Mẫu phù hợp | Lý do |
|---|---|---|
| Một client mới cần dùng thư viện cũ có API không khớp; chỉ có một chiều thay đổi đáng kể. | Adapter | Chỉ cần chuyển đổi interface để client sử dụng thành phần hiện có. |
| Ứng dụng chủ động hỗ trợ nhiều hình dạng và nhiều backend, cả hai phía phát triển độc lập. | Bridge | Cần tách hai hệ phân cấp và kết hợp chúng qua composition. |
| Ứng dụng có nhiều hình dạng, nhiều backend, trong đó một backend là thư viện cũ. | Bridge và Adapter | Bridge tạo cấu trúc biến thể; Adapter đưa thư viện cũ vào hợp đồng Implementor. |
| Hai interface đã tương thích, chỉ cần chọn một implementation trong lúc chạy. | Có thể chỉ cần composition hoặc Strategy tùy mục tiêu | Không có API không tương thích cần chuyển đổi; Bridge chỉ cần thiết khi thật sự có hai chiều abstraction/implementation cần tách. |

Một dấu hiệu dễ nhận ra: nếu bỏ thư viện cũ khỏi ví dụ mà ta vẫn cần hai hệ phân cấp hình dạng và renderer, Bridge vẫn có lý do tồn tại. Nếu chỉ còn nhu cầu làm cho thư viện cũ tương thích với một interface đã có, Adapter là đủ.

## Kiểm thử hai trách nhiệm riêng biệt

Vì Bridge và Adapter giải quyết hai vấn đề khác nhau, hãy kiểm thử chúng ở hai ranh giới.

**Kiểm thử Bridge:** dùng một `RecordingRenderer` giả để xác nhận `Circle.draw()` gọi `drawCircle()` với đúng tâm, bán kính và màu; `Rectangle.draw()` gọi `drawRectangle()` với đúng tọa độ và kích thước. Có thể dùng cùng fake với nhiều hình dạng để kiểm tra Abstraction không phụ thuộc backend cụ thể.

**Kiểm thử Adapter:** dùng một `RecordingLegacyRasterEngine` giả để xác nhận adapter chuyển đúng tọa độ, kích thước và ARGB. Ví dụ, với hình tròn tâm `(10, 12)`, bán kính `5`, adapter phải gửi bounding box `(5, 7, 10, 10)` sau quy tắc làm tròn đã chọn. Màu `#3366CC` phải được chuyển thành ARGB `0xFF3366CC`.

Một số trường hợp cần kiểm tra:

- Tọa độ âm và tọa độ nằm ngoài phạm vi số nguyên của backend.
- Bán kính hoặc kích thước không hữu hạn, bằng 0 hoặc âm.
- Màu sai định dạng, màu có alpha hoặc màu viết thường/viết hoa.
- Hình tròn có đường kính lẻ sau khi làm tròn và sai số hình học có thể chấp nhận.
- Backend ném lỗi; adapter truyền hoặc chuyển lỗi theo hợp đồng đã công bố.
- Một renderer khác được truyền vào `Circle` mà không cần sửa lớp hình dạng.

Không nên chỉ kiểm tra rằng `LegacyRasterRendererAdapter` triển khai `Renderer`. Điều quan trọng là phép chuyển đổi phải giữ đúng ý nghĩa hình học và màu sắc. Adapter biên dịch được nhưng đổi sai tâm thành góc trái vẫn là adapter sai.

## Những lỗi thiết kế thường gặp

- **Dùng Adapter thay cho Bridge khi có hai chiều biến thể độc lập:** ta chỉ bọc một API nhưng vẫn tạo các lớp tổ hợp hình dạng/backend.
- **Dùng Bridge để che giấu API cũ không tương thích:** nếu chữ ký và ngữ nghĩa không khớp, vẫn cần một lớp chuyển đổi ở ranh giới tích hợp.
- **Để Abstraction phụ thuộc vào adaptee:** `Circle` gọi trực tiếp `LegacyRasterEngine`, khiến mã hình dạng gắn với thư viện bên thứ ba.
- **Để Adapter biết các lớp hình dạng cụ thể:** adapter nên chuyển hợp đồng target, không dò `instanceof Circle` hoặc `Rectangle`.
- **Chuyển đổi đơn vị mà không định nghĩa quy tắc:** tọa độ, kích thước, màu hoặc hệ trục có thể bị lệch giữa hai API.
- **Dùng Adapter để tạo năng lực không tồn tại:** chuyển đổi interface không thể làm một backend thiếu chức năng trở thành backend có chức năng đó.
- **Tạo lớp Adapter cho từng tổ hợp hình dạng/backend:** adapter nên đại diện cho một ranh giới API cụ thể; Bridge thực hiện việc kết hợp hai chiều biến thể.

## Ghi nhớ

Hãy dùng Bridge khi chủ động thiết kế hai chiều biến thể cần phát triển độc lập, chẳng hạn hình dạng và renderer. Hãy dùng Adapter khi cần tích hợp một thành phần có API không tương thích bằng cách chuyển đổi lời gọi và dữ liệu. Trong một hệ thống lớn, Adapter có thể triển khai Implementor của Bridge: Bridge quản lý cách kết hợp abstraction với backend, còn Adapter bảo vệ hệ thống khỏi API cũ hoặc API bên thứ ba. Chọn mẫu theo vấn đề thực tế, rồi kiểm thử riêng cấu trúc ủy quyền của Bridge và tính chính xác của phép chuyển đổi Adapter.
