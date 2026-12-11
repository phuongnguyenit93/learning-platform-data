# Tránh kiểm tra kiểu concrete implementation trong hành vi cấp cao

Trong Bridge, abstraction chỉ nên biết hợp đồng `Implementor` mà nó sử dụng. Khi một phương thức mức cao kiểm tra `instanceof`, so sánh `getClass()` hoặc ép kiểu sang `Concrete Implementor`, abstraction đã biết chi tiết của phía triển khai. Mỗi lần thêm backend mới, hành vi mức cao có thể phải sửa theo. Điều này làm mất lợi ích quan trọng của Bridge: hai chiều biến thể có thể mở rộng độc lập.

Thiết kế đúng là để abstraction gọi các thao tác đã công bố trên interface. Java sẽ phân giải lời gọi đến phương thức của đối tượng thực tế tại runtime. Mỗi concrete implementation tự chịu trách nhiệm chuyển thao tác chung thành cách thực thi riêng. Abstraction tiếp tục điều phối hành vi nghiệp vụ mà không cần biết backend là raster, SVG, PDF hay một nền tảng khác.

## Vì sao kiểm tra concrete type làm hỏng ranh giới Bridge?

Giả sử ứng dụng có các hình cần vẽ (`Circle`, `Rectangle`) và nhiều backend (`RasterBackend`, `SvgBackend`). Hai chiều biến thể là:

- **Abstraction:** loại hình và hành vi mức cao mà client yêu cầu.
- **Implementation:** cách vẽ trên từng công nghệ hoặc định dạng đầu ra.

Một đoạn code như sau đặt chi tiết backend vào abstraction:

```java
interface DrawingBackend { }

class SvgBackend implements DrawingBackend {
    void drawCircleAsPath(double x, double y, double radius) { }
}

class RasterBackend implements DrawingBackend {
    void drawCirclePixels(double x, double y, double radius) { }
}

class Circle {
    private final DrawingBackend backend;

    Circle(DrawingBackend backend) {
        this.backend = backend;
    }

    void draw(double x, double y, double radius) {
        if (backend instanceof SvgBackend) {
            ((SvgBackend) backend).drawCircleAsPath(x, y, radius);
        } else if (backend instanceof RasterBackend) {
            ((RasterBackend) backend).drawCirclePixels(x, y, radius);
        } else {
            throw new IllegalArgumentException("Backend không được hỗ trợ");
        }
    }
}
```

Đoạn code này có một số vấn đề:

- `Circle` phải biết tên các lớp backend cụ thể.
- Thêm `PdfBackend` buộc phải mở `Circle.draw()` và thêm một nhánh mới.
- Nếu có nhiều loại hình, các nhánh kiểm tra backend dễ bị sao chép trong nhiều abstraction.
- Ép kiểu làm cho code phụ thuộc vào chi tiết API riêng của từng backend.
- Backend mới có thể đã hỗ trợ vẽ hình tròn nhưng vẫn bị từ chối chỉ vì chưa có trong danh sách `if/else`.

Đây là dấu hiệu abstraction đang tự lựa chọn cách thực thi nền tảng. Trách nhiệm đó thuộc về phía implementor.

## Dùng interface và dynamic dispatch

Hãy đặt thao tác mà abstraction cần vào một interface chung. Các concrete implementor cung cấp cách thực hiện tương ứng:

```java
interface DrawingBackend {
    void drawCircle(double x, double y, double radius);
}

class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Vẽ hình tròn bằng pixel");
    }
}

class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Tạo phần tử circle trong SVG");
    }
}

class Circle {
    private final DrawingBackend backend;

    Circle(DrawingBackend backend) {
        this.backend = backend;
    }

    void draw(double x, double y, double radius) {
        backend.drawCircle(x, y, radius);
    }
}
```

`Circle` chỉ gọi `drawCircle` trên interface. Nếu trường `backend` đang giữ một `RasterBackend`, Java thực thi `RasterBackend.drawCircle`; nếu đang giữ `SvgBackend`, Java thực thi `SvgBackend.drawCircle`. Cơ chế này gọi là **dynamic dispatch** (phân giải phương thức theo kiểu thực tế của đối tượng).

```mermaid
classDiagram
    class Shape {
        -DrawingBackend backend
        +draw()
    }
    class Circle {
        +draw()
    }
    class Rectangle {
        +draw()
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(...)
        +drawRectangle(...)
    }
    class RasterBackend {
        +drawCircle(...)
        +drawRectangle(...)
    }
    class SvgBackend {
        +drawCircle(...)
        +drawRectangle(...)
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape *-- DrawingBackend : composition / ủy quyền
    DrawingBackend <|.. RasterBackend
    DrawingBackend <|.. SvgBackend
```

Trong sơ đồ, `Shape` giữ tham chiếu `DrawingBackend` bằng composition. `Circle` và `Rectangle` mở rộng phía abstraction; `RasterBackend` và `SvgBackend` hiện thực phía implementor. Mỗi hệ phân cấp có thể bổ sung lớp mới mà không cần thêm lớp kết hợp cho từng cặp.

## Ví dụ Java hoàn chỉnh: abstraction không biết backend cụ thể

Ví dụ dưới đây có hai refined abstraction và hai concrete implementor. Các lớp hình chỉ mô tả hình cần vẽ; backend quyết định cách chuyển yêu cầu thành đầu ra.

```java
import java.util.Objects;

// Implementor: các thao tác nền tảng mà Shape cần.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

// Concrete Implementor A.
class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf("Raster circle (%s), radius %.1f%n", color, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf("Raster rectangle (%s), %.1f x %.1f%n",
                color, width, height);
    }
}

// Concrete Implementor B.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf("SVG circle (%s), radius %.1f%n", color, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf("SVG rectangle (%s), %.1f x %.1f%n",
                color, width, height);
    }
}

// Abstraction: giữ hợp đồng implementor, không giữ lớp concrete.
abstract class Shape {
    private final DrawingBackend backend;
    private final String color;

    protected Shape(DrawingBackend backend, String color) {
        this.backend = Objects.requireNonNull(backend, "backend");
        this.color = Objects.requireNonNull(color, "color");
    }

    protected final DrawingBackend backend() {
        return backend;
    }

    protected final String color() {
        return color;
    }

    public abstract void draw();
}

// Refined Abstraction A.
class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(DrawingBackend backend, double x, double y,
           double radius, String color) {
        super(backend, color);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        backend().drawCircle(x, y, radius, color());
    }
}

// Refined Abstraction B.
class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(DrawingBackend backend, double x, double y,
              double width, double height, String color) {
        super(backend, color);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        backend().drawRectangle(x, y, width, height, color());
    }
}

public class AbstractionDesignDemo {
    public static void main(String[] args) {
        // Composition root chọn implementation.
        Shape rasterCircle =
                new Circle(new RasterBackend(), 10, 10, 5, "red");
        Shape svgCircle =
                new Circle(new SvgBackend(), 10, 10, 5, "red");
        Shape svgRectangle =
                new Rectangle(new SvgBackend(), 2, 3, 8, 4, "blue");

        // Client chỉ làm việc với abstraction.
        rasterCircle.draw();
        svgCircle.draw();
        svgRectangle.draw();
    }
}
```

Kết quả minh họa:

```text
Raster circle (red), radius 5.0
SVG circle (red), radius 5.0
SVG rectangle (blue), 8.0 x 4.0
```

Khi thêm `PdfBackend implements DrawingBackend`, không cần sửa `Circle` hoặc `Rectangle`. Khi thêm `Triangle extends Shape`, lớp mới gọi thao tác thích hợp trên `DrawingBackend` mà không cần kiểm tra đang dùng raster, SVG hay PDF.

## Phân biệt kiểm tra kiểu ở abstraction và chọn implementation ở composition root

Không phải mọi kiểm tra kiểu trong ứng dụng đều sai. Cần đặt đúng nơi và đúng mục đích.

**Trong hành vi cấp cao của abstraction:** không nên hỏi backend là lớp nào để quyết định cách gọi. Hành vi nên dùng hợp đồng chung và dynamic dispatch. Đây là phần cốt lõi giúp Bridge tách hai chiều.

**Ở composition root hoặc factory:** có thể đọc cấu hình như `renderer=svg` rồi chọn `new SvgBackend()`. Đây là nơi có trách nhiệm tạo và kết nối đối tượng. Việc chọn implementation dựa trên cấu hình không làm abstraction phụ thuộc vào concrete type.

Ví dụ:

```java
DrawingBackend backend;
if ("raster".equals(rendererName)) {
    backend = new RasterBackend();
} else if ("svg".equals(rendererName)) {
    backend = new SvgBackend();
} else {
    throw new IllegalArgumentException(
            "Renderer không được hỗ trợ: " + rendererName);
}

Shape shape = new Circle(backend, 10, 10, 5, "red");
shape.draw();
```

Nhánh chọn lớp cụ thể được giới hạn ở điểm lắp ghép. `Shape` và các refined abstraction không cần biết chuỗi cấu hình hoặc tên backend.

## Khi abstraction cần một capability tùy chọn

Đôi khi chỉ một số backend hỗ trợ một khả năng, chẳng hạn xuất ảnh động hoặc tạo hiệu ứng chuyển cảnh. Không nên thêm một phương thức vào interface chung rồi để backend không hỗ trợ trả về `false`, bỏ qua lệnh hoặc ném `UnsupportedOperationException`.

Có thể biểu diễn capability riêng:

```java
import java.util.Objects;

interface DrawingBackend {
    void drawCircle(double x, double y, double radius, String color);
}

interface AnimationBackend extends DrawingBackend {
    void animateCircle(double fromRadius, double toRadius, int durationMs);
}
```

Một abstraction cần animation có thể nhận `AnimationBackend` ngay trong constructor:

```java
class AnimatedCircle {
    private final AnimationBackend backend;

    AnimatedCircle(AnimationBackend backend) {
        this.backend = Objects.requireNonNull(backend, "backend");
    }

    void animate() {
        backend.animateCircle(2, 10, 500);
    }
}
```

Như vậy, kiểu của constructor thể hiện yêu cầu capability. Nếu implementation được nạp động, factory có thể xác minh capability trước khi tạo `AnimatedCircle` và trả lỗi cấu hình rõ ràng nếu backend không đáp ứng.

Không nên dùng `instanceof AnimationBackend` rải rác trong mọi phương thức `Shape`. Nếu một abstraction thật sự cần capability đó, hãy biểu diễn nó trong kiểu dependency hoặc một factory có trách nhiệm kiểm tra tương thích.

## Các dấu hiệu abstraction đang biết quá nhiều về backend

Khi rà soát code, hãy tìm những dạng sau trong lớp abstraction và refined abstraction:

- `backend instanceof SvgBackend` hoặc `backend instanceof RasterBackend`.
- `backend.getClass() == SvgBackend.class`.
- Ép kiểu như `((SvgBackend) backend).exportDocument()`.
- `switch` hoặc `if/else` dựa trên tên lớp concrete.
- Gọi getter để đọc trạng thái nội bộ riêng của một backend rồi tự quyết định thao tác tiếp theo.
- Danh sách concrete class được cập nhật mỗi khi thêm một implementation mới.

Không phải mọi `instanceof` đều là lỗi. Kiểm tra kiểu ở ranh giới tích hợp, bộ chuyển đổi dữ liệu hoặc factory có thể cần thiết. Câu hỏi cần đặt ra là: **hành vi mức cao có đang phụ thuộc vào danh tính concrete của implementor để hoàn thành nhiệm vụ của nó không?** Nếu có, hãy xem lại interface và trách nhiệm của implementor.

## Refactor hành vi có kiểm tra concrete type

Khi tìm thấy nhánh kiểm tra backend trong abstraction, có thể refactor theo trình tự sau:

1. **Xác định hành vi mà abstraction muốn đạt được.** Ví dụ `Circle` muốn vẽ một hình tròn, không phải muốn tạo pixel hoặc ghi SVG.
2. **Rút ra thao tác ở implementor.** Đặt `drawCircle(x, y, radius, color)` vào `DrawingBackend` nếu mọi backend hợp lệ đều có thể thực hiện hành vi này.
3. **Chuyển phần chi tiết vào concrete implementor.** Mã tạo pixel chuyển sang `RasterBackend`; mã tạo phần tử vector chuyển sang `SvgBackend`.
4. **Thay nhánh điều kiện bằng lời gọi interface.** `Circle.draw()` gọi `backend.drawCircle(...)` và không cần biết lớp thực tế.
5. **Chuyển việc chọn concrete class đến composition root.** Factory hoặc cấu hình khởi tạo backend rồi truyền vào constructor của abstraction.
6. **Kiểm tra thêm một implementation mới.** Tạo một fake hoặc backend thứ ba chỉ bằng cách hiện thực interface. Nếu vẫn phải sửa abstraction, hợp đồng có thể còn thiếu hoặc đang rò rỉ chi tiết cụ thể.

Sau refactor, việc thêm backend thường chỉ cần tạo lớp hiện thực interface và đăng ký nó tại điểm lắp ghép. Các abstraction hiện có tiếp tục hoạt động nhờ hợp đồng ổn định.

## Kiểm thử để phát hiện phụ thuộc concrete type

Một cách kiểm tra hiệu quả là dùng fake implementor không thuộc bất kỳ concrete class production nào:

```java
class RecordingBackend implements DrawingBackend {
    String lastOperation;

    @Override
    public void drawCircle(double x, double y,
                           double radius, String color) {
        lastOperation = "circle:" + radius + ":" + color;
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        lastOperation = "rectangle:" + width + "x" + height + ":" + color;
    }
}
```

Truyền `RecordingBackend` vào `Circle`, gọi `draw()`, rồi xác nhận thao tác và tham số được ghi nhận đúng. Nếu abstraction chỉ hoạt động với `RasterBackend` và `SvgBackend` đã biết trước, rất có thể nó đang kiểm tra concrete type hoặc phụ thuộc vào API riêng.

Nên kiểm thử ở ba mức:

- **Abstraction test:** dùng fake implementor để xác nhận abstraction gọi đúng thao tác với đúng dữ liệu.
- **Implementor contract test:** chạy cùng các kiểm thử hợp đồng trên từng backend để xác nhận mọi lớp hiện thực cùng ngữ nghĩa.
- **Composition test:** xác nhận factory hoặc cấu hình tạo đúng cặp abstraction/implementation.

## Phân biệt với Adapter và Strategy

Adapter có thể dùng để bọc một thư viện cũ có API khác với interface `Implementor`. Sau khi được chuyển đổi thành interface chung, abstraction chỉ gọi hợp đồng đó và không cần biết adapter đang bọc lớp nào.

Strategy cũng dùng đa hình để thay thuật toán qua interface. Nếu `Circle` chọn giữa hai thuật toán tính đường viền, Strategy có thể phù hợp. Bridge tập trung vào việc tách hệ phân cấp abstraction khỏi hệ phân cấp implementation. Trong cả hai trường hợp, hành vi mức cao vẫn nên gọi hợp đồng đã công bố thay vì kiểm tra concrete class để chọn nhánh thực thi.

Khi thiết kế phía abstraction, hãy giữ API tập trung vào ý định nghiệp vụ, dùng interface implementor cho thao tác nền tảng và để dynamic dispatch chọn cách thực hiện. Nếu abstraction cần biết backend là lớp nào, hãy kiểm tra lại xem hợp đồng có thiếu một thao tác chung hoặc capability riêng nào không. Khi ranh giới đúng, thêm implementation mới không đòi hỏi sửa hành vi cấp cao hiện có.
