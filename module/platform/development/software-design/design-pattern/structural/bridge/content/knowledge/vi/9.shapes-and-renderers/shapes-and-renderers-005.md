# Kết nối từng loại hình với từng renderer bằng constructor

Một cách dễ quan sát mẫu Bridge là tách **hình học cần vẽ** khỏi **cách vẽ hình đó**. `Circle` và `Rectangle` mô tả loại hình cùng dữ liệu hình học; `VectorRenderer` và `RasterRenderer` mô tả cách biểu diễn hình trên từng loại đầu ra. Mỗi hình nhận một đối tượng `Renderer` qua constructor và giữ tham chiếu đó để ủy quyền khi cần vẽ.

Cách ghép này cho phép kết hợp mỗi loại hình với mỗi renderer tương thích. Ta có thể tạo hình tròn vector, hình chữ nhật vector, hình tròn raster và hình chữ nhật raster mà không cần tạo bốn lớp riêng như `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle`.

## 1. Xác định hai chiều biến thể

Trong ví dụ này có hai chiều thay đổi độc lập:

- **Loại hình:** hình tròn, hình chữ nhật và những hình mới có thể xuất hiện sau này.
- **Cách render:** vector, raster và những cách biểu diễn mới như SVG, canvas hoặc thiết bị đồ họa khác.

Nếu dùng kế thừa để mã hóa từng cặp, khi có `N` loại hình và `M` renderer, số lớp kết hợp có thể tiến tới `N × M`. Thêm renderer mới sẽ đòi hỏi thêm một lớp cho từng loại hình. Thêm hình mới lại đòi hỏi một lớp cho từng renderer.

Bridge tách hai chiều đó thành hai hệ:

| Vai trò Bridge | Thành phần trong ví dụ | Trách nhiệm |
|---|---|---|
| Abstraction | `Shape` | Giữ tham chiếu `Renderer` và định nghĩa thao tác `draw()` |
| RefinedAbstraction | `Circle`, `Rectangle` | Lưu dữ liệu hình học và gọi thao tác render phù hợp |
| Implementor | `Renderer` | Khai báo các thao tác vẽ mà hình cần |
| ConcreteImplementor | `VectorRenderer`, `RasterRenderer` | Thực hiện thao tác vẽ theo cách biểu diễn cụ thể |
| Client / composition root | `main()` | Tạo renderer, tạo hình và ghép từng cặp qua constructor |

Điểm cần chú ý là `Circle` không kế thừa `VectorRenderer`, và `VectorRenderer` cũng không kế thừa `Shape`. Hình giữ một tham chiếu đến interface renderer bằng composition. Quan hệ kế thừa chỉ tồn tại trong từng chiều: `Circle` và `Rectangle` kế thừa `Shape`; các renderer triển khai `Renderer`.

## 2. Hợp đồng Renderer và constructor của Shape

Hợp đồng `Renderer` cần cung cấp những thao tác nền tảng mà các hình yêu cầu. Trong ví dụ, hai thao tác là vẽ hình tròn và hình chữ nhật. Các tham số chỉ là tọa độ và kích thước, nên renderer không cần biết lớp `Circle` hoặc `Rectangle`.

`Shape` nhận `Renderer` trong constructor, kiểm tra null và lưu vào trường `final`. Nhờ vậy, mọi lớp con đều được bảo đảm có renderer hợp lệ ngay khi được tạo. Phương thức `renderer()` bảo vệ cho phép lớp con gọi hợp đồng mà không để lộ trường nội bộ cho client.

```java
import java.util.List;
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

Trường `final` có ý nghĩa thiết kế: renderer được chọn khi khởi tạo và không thay đổi âm thầm trong vòng đời hình. Nếu cần đổi renderer, client có thể tạo hình mới với renderer khác hoặc thiết kế một thao tác thay thế riêng khi yêu cầu runtime thực sự cần đến. Constructor injection làm rõ phụ thuộc ngay tại điểm tạo đối tượng.

## 3. Tạo các RefinedAbstraction

Mỗi lớp hình lưu dữ liệu hình học của mình. Khi `draw()` được gọi, lớp đó chuyển các giá trị cần thiết qua interface `Renderer`.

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
            throw new IllegalArgumentException("Dimensions must be positive and finite");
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

`Circle` biết tâm và bán kính; `Rectangle` biết vị trí và kích thước. Chúng không chứa câu lệnh `if` để kiểm tra renderer là vector hay raster. Cũng không có logic dựng SVG hoặc ghi pixel trong hai lớp hình. Trách nhiệm của chúng là chuyển hành vi cấp cao `draw()` thành lời gọi nền tảng thích hợp qua `Renderer`.

## 4. Tạo các ConcreteImplementor

Mỗi renderer triển khai cùng hợp đồng nhưng có thể dùng thuật toán hoặc thư viện khác nhau. Ví dụ dưới đây mô phỏng đầu ra bằng thông điệp để tập trung vào cấu trúc Bridge; trong ứng dụng thực tế, `VectorRenderer` có thể ghi lệnh SVG còn `RasterRenderer` có thể ghi vào canvas hoặc bộ đệm pixel.

```java
final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf(
                "Vector circle: center=(%.1f, %.1f), radius=%.1f%n",
                centerX, centerY, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        System.out.printf(
                "Vector rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f%n",
                x, y, width, height);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf(
                "Rasterize circle: center=(%.1f, %.1f), radius=%.1f%n",
                centerX, centerY, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        System.out.printf(
                "Rasterize rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f%n",
                x, y, width, height);
    }
}
```

Hai renderer biết cách xử lý các tham số hình học, nhưng không biết hình đang được sử dụng bởi loại abstraction nào hoặc client nào. Nếu một backend cần thư viện đồ họa riêng, import và đối tượng SDK của nó chỉ nên xuất hiện bên trong ConcreteImplementor.

## 5. Ghép từng hình với từng renderer bằng constructor

Client tạo renderer trước, sau đó truyền renderer phù hợp vào constructor của từng hình. Đây là điểm lắp ghép hai chiều biến thể.

```java
public class ShapeRendererBridgeDemo {
    public static void main(String[] args) {
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer();

        List<Shape> shapes = List.of(
                new Circle(vector, 10, 10, 5),
                new Rectangle(vector, 0, 0, 20, 12),
                new Circle(raster, 10, 10, 5),
                new Rectangle(raster, 0, 0, 20, 12)
        );

        shapes.forEach(Shape::draw);
    }
}
```

Kết quả minh họa:

```text
Vector circle: center=(10.0, 10.0), radius=5.0
Vector rectangle: x=0.0, y=0.0, width=20.0, height=12.0
Rasterize circle: center=(10.0, 10.0), radius=5.0
Rasterize rectangle: x=0.0, y=0.0, width=20.0, height=12.0
```

Mỗi loại hình được kết hợp với cả hai renderer. `Circle` không cần hai lớp con riêng cho vector và raster; `Rectangle` cũng vậy. Nếu thêm `SvgRenderer`, ta có thể truyền instance mới vào constructor của `Circle` hoặc `Rectangle` mà không sửa các lớp hình.

Ma trận kết hợp:

| | `VectorRenderer` | `RasterRenderer` |
|---|---|---|
| `Circle` | `new Circle(vector, ...)` | `new Circle(raster, ...)` |
| `Rectangle` | `new Rectangle(vector, ...)` | `new Rectangle(raster, ...)` |

Với `N` loại hình và `M` renderer tương thích, client có thể lắp ghép các cặp cần dùng mà không phải khai báo `N × M` lớp kết hợp. Các lớp hình và renderer được định nghĩa riêng; constructor chỉ chọn cặp cụ thể cho một đối tượng.

## 6. Tạo renderer ở đâu và dùng chung như thế nào?

Không nên để `Circle` tự gọi `new VectorRenderer()` hoặc tự quyết định loại renderer trong constructor mặc định. Nếu hình tự tạo backend, nó sẽ bị ràng buộc với cách render cụ thể và client khó thay thế hoặc kiểm thử.

Hãy tạo renderer ở **composition root**: điểm khởi động ứng dụng, factory hoặc cấu hình dependency injection. Nơi này biết cấu hình đầu ra và có thể lắp ghép đối tượng phù hợp. Ví dụ:

```java
enum OutputMode { VECTOR, RASTER }
```

Trong composition root hoặc phương thức khởi tạo, chọn renderer theo cấu hình:

```java
OutputMode outputMode = OutputMode.VECTOR;
Renderer renderer;
switch (outputMode) {
    case VECTOR:
        renderer = new VectorRenderer();
        break;
    case RASTER:
        renderer = new RasterRenderer();
        break;
    default:
        throw new IllegalArgumentException("Unsupported output mode");
}

Shape shape = new Circle(renderer, 4, 6, 2.5);
shape.draw();
```

`outputMode` và các hằng `VECTOR`, `RASTER` đại diện cho cấu hình ứng dụng. Phần lựa chọn này nằm ngoài lớp hình. Nếu dùng dependency injection container, container có thể tạo renderer và truyền nó vào constructor thay cho đoạn switch.

Có thể chia sẻ một renderer giữa nhiều hình nếu renderer không giữ trạng thái riêng cho một lần vẽ hoặc được thiết kế an toàn khi dùng chung. Nếu renderer gắn với một canvas, tài liệu, cửa sổ hoặc bộ đệm cụ thể, hãy tạo và truyền đúng instance theo phạm vi tài nguyên đó. Không nên chia sẻ một renderer mutable giữa nhiều luồng nếu chưa xác định cách đồng bộ.

## 7. Kiểm thử việc ghép nối

Constructor injection giúp kiểm thử hình mà không cần thư viện đồ họa. Có thể tạo một renderer giả để ghi lại thao tác được gọi:

```java
final class RecordingRenderer implements Renderer {
    private String lastCall;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        lastCall = "circle:" + centerX + "," + centerY + "," + radius;
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        lastCall = "rectangle:" + x + "," + y + "," + width + "," + height;
    }

    String lastCall() {
        return lastCall;
    }
}

// Trong một test:
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 2, 3, 4);
circle.draw();

if (!"circle:2.0,3.0,4.0".equals(fake.lastCall())) {
    throw new AssertionError("Circle did not delegate to drawCircle");
}
```

Kiểm thử tương tự có thể xác nhận `Rectangle` gọi đúng `drawRectangle`, constructor từ chối renderer null và kích thước không hợp lệ bị từ chối. Ngoài kiểm thử ủy quyền, nên có kiểm thử riêng cho thuật toán của từng renderer bằng dữ liệu hình học đã biết.

Một kiểm thử tích hợp có thể lặp qua các cặp được hỗ trợ trong ma trận kết hợp. Mục tiêu là xác nhận mọi hình hoạt động với mọi renderer mà hợp đồng cam kết. Nếu một renderer không hỗ trợ một loại hình, hãy thể hiện giới hạn đó trong hợp đồng hoặc capability interface, và kiểm tra tính tương thích tại nơi lắp ghép thay vì để lỗi xuất hiện muộn khi `draw()` chạy.

## 8. Khi thêm một loại hình hoặc renderer

Khi thêm renderer mới, triển khai `Renderer` và cấu hình nó tại composition root. Các lớp hình hiện có không cần thay đổi nếu renderer hỗ trợ đầy đủ hợp đồng.

Khi thêm loại hình mới, tạo một lớp con của `Shape` và gọi thao tác tương ứng trên `Renderer`. Điều này có thể yêu cầu bổ sung phương thức vào `Renderer` và cập nhật các ConcreteImplementor. Vì vậy, hợp đồng renderer nên biểu diễn một tập thao tác hình học ổn định, phù hợp với miền bài toán. Nếu số hình và thao tác ngày càng lớn, hãy cân nhắc một mô hình hình học trung gian như path hoặc command để renderer xử lý thay vì thêm vô hạn phương thức đặc thù.

Không nên thêm một phương thức mặc định giả lập cho renderer không hỗ trợ. Nếu các renderer có năng lực khác nhau, tách năng lực thành interface riêng hoặc xác định tập cặp hợp lệ. Một hợp đồng rõ ràng giúp client biết cặp nào có thể lắp ghép.

## 9. Lỗi thường gặp khi kết nối bằng constructor

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Hình tự tạo renderer cụ thể | Hình bị khóa vào backend | Nhận interface `Renderer` qua constructor |
| Constructor nhận `VectorRenderer` thay vì `Renderer` | Không thể thay bằng raster hoặc fake | Dùng kiểu interface làm tham số và trường |
| Renderer nhận `Circle` hoặc `Rectangle` cụ thể | Hợp đồng implementation phụ thuộc vào abstraction | Truyền dữ liệu hình học trung lập qua thao tác renderer |
| Lớp hình có nhánh `if (renderer instanceof ...)` | Mỗi hình phải biết từng backend | Chuyển hành vi đặc thù vào ConcreteImplementor |
| Dùng một renderer mutable cho nhiều tài nguyên độc lập | Trạng thái vẽ có thể bị trộn lẫn | Chọn phạm vi instance phù hợp với canvas hoặc phiên làm việc |
| Thêm lớp con cho từng cặp hình–renderer | Tổ hợp lớp tăng theo tích hai chiều | Giữ hai hệ phân cấp riêng và ghép qua composition |

## 10. Checklist rà soát

- [ ] `Shape` giữ một tham chiếu `Renderer` qua composition.
- [ ] Mọi lớp hình nhận `Renderer` qua constructor và kiểm tra phụ thuộc bắt buộc.
- [ ] Các lớp hình không tự tạo renderer cụ thể.
- [ ] ConcreteImplementor chỉ triển khai hợp đồng renderer và xử lý thuật toán riêng.
- [ ] Tham số của `Renderer` là dữ liệu hình học trung lập, không phải lớp abstraction cụ thể.
- [ ] Composition root chịu trách nhiệm chọn và ghép renderer với từng hình.
- [ ] Vòng đời và khả năng chia sẻ renderer được xác định rõ.
- [ ] Các cặp kết hợp được hỗ trợ có kiểm thử phù hợp.

Kết nối hình với renderer qua constructor làm cho lựa chọn implementation trở nên rõ ràng ngay tại điểm tạo đối tượng. Abstraction giữ trách nhiệm mô tả hình, renderer giữ trách nhiệm biểu diễn hình, còn client quyết định cách ghép hai chiều. Khi thêm loại hình hoặc cách render mới, ta có thể mở rộng đúng phía cần thiết mà không phải nhân bản mọi tổ hợp thành các lớp con riêng.
