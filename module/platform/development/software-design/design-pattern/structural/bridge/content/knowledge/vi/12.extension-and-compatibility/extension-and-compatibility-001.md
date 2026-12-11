# Thêm RefinedAbstraction bằng các thao tác đã có trong hợp đồng

Một lợi ích của Bridge là có thể mở rộng hệ phân cấp abstraction mà không phải thay đổi các concrete implementor hiện có. Khi một hành vi mức cao mới có thể được tạo từ những thao tác đã có trong `Implementor`, ta chỉ cần thêm một lớp `Refined Abstraction` và kết hợp các thao tác đó theo quy tắc mới.

Ví dụ, hệ thống vẽ đã có `Shape` và hai backend `SvgRenderer`, `RasterRenderer`. Hợp đồng `DrawingBackend` cung cấp thao tác `drawCircle(...)`. Sau này, ứng dụng cần thêm hình tròn có quầng sáng (`HaloCircle`). Ta có thể vẽ quầng ngoài rồi vẽ phần lõi bằng cách gọi `drawCircle(...)` hai lần. Hai renderer hiện có vẫn đáp ứng được yêu cầu và không cần biết lớp `HaloCircle`.

## Mở rộng phía abstraction, giữ nguyên phía implementation

Trước khi mở rộng, cấu trúc có các vai trò:

- `Shape` là Abstraction, giữ tham chiếu đến `DrawingBackend`.
- `Circle` là một Refined Abstraction hiện có.
- `DrawingBackend` là Implementor contract với thao tác vẽ hình tròn.
- `SvgRenderer` và `RasterRenderer` là Concrete Implementor.

Ta muốn bổ sung `HaloCircle` với hành vi mức cao: vẽ một hình tròn lớn làm quầng, sau đó vẽ hình tròn nhỏ hơn làm phần lõi. Yêu cầu này chỉ cần thao tác `drawCircle` hiện có.

```mermaid
classDiagram
    class Shape {
        <<abstract>>
        -DrawingBackend backend
        +draw()
    }
    class Circle {
        +draw()
    }
    class HaloCircle {
        +draw()
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(x, y, radius, color)
    }
    class SvgRenderer {
        +drawCircle(...)
    }
    class RasterRenderer {
        +drawCircle(...)
    }
    Shape <|-- Circle
    Shape <|-- HaloCircle
    Shape --> DrawingBackend : tham chiếu / ủy quyền
    DrawingBackend <|.. SvgRenderer
    DrawingBackend <|.. RasterRenderer
```

Điểm mở rộng nằm ở phía abstraction: `HaloCircle` bổ sung một cách biểu diễn hình mới. Phía implementation vẫn chỉ cần biết cách vẽ một hình tròn với tọa độ, bán kính và màu. Không có lý do để thêm `drawHaloCircle()` vào hợp đồng nếu hành vi quầng sáng chỉ là tổ hợp của các thao tác hình tròn đã được hỗ trợ.

## Xác nhận hợp đồng hiện có đủ để diễn đạt hành vi mới

Trước khi viết lớp mới, hãy chuyển yêu cầu thành các thao tác nền tảng:

| Bước của `HaloCircle.draw()` | Thao tác implementor | Dữ liệu truyền vào |
|---|---|---|
| Vẽ quầng ngoài | `drawCircle(...)` | Tâm, bán kính lớn, màu quầng |
| Vẽ phần lõi | `drawCircle(...)` | Cùng tâm, bán kính nhỏ hơn, màu lõi |

Hai thao tác đều nằm trong hợp đồng hiện tại. Nếu `SvgRenderer` và `RasterRenderer` đều đã định nghĩa cùng ngữ nghĩa cho `drawCircle`, cả hai có thể thực hiện `HaloCircle` mà không cần thay đổi.

Một hợp đồng đủ dùng không chỉ có chữ ký phương thức phù hợp. Các implementor phải hiểu thống nhất đơn vị tọa độ, ý nghĩa bán kính, định dạng màu và tác động của mỗi lời gọi. Ví dụ này giả định tọa độ và bán kính dùng cùng đơn vị logic, màu được truyền tường minh, và mỗi lời gọi thêm một hình tròn vào đầu ra. Nếu một renderer xóa nội dung cũ mỗi lần vẽ, hai lời gọi sẽ không tạo được quầng và lõi như mong muốn; khi đó ngữ nghĩa hợp đồng cần được xem lại.

## Ví dụ Java: thêm HaloCircle mà không sửa renderer

Đây là trạng thái của hệ thống sau khi bổ sung lớp mới. `DrawingBackend`, `SvgRenderer` và `RasterRenderer` là các thành phần đã có. Lớp `HaloCircle` được thêm vào hệ phân cấp `Shape` và chỉ sử dụng phương thức hiện có.

```java
import java.util.Objects;

// Implementor contract đã có.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);
}

// Concrete Implementor đã có: không cần biết HaloCircle.
class SvgRenderer implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "SVG circle: center=(%.1f, %.1f), radius=%.1f, fill=%s%n",
                centerX, centerY, radius, color);
    }
}

// Concrete Implementor đã có: cũng không cần biết HaloCircle.
class RasterRenderer implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "Raster circle: center=(%.1f, %.1f), radius=%.1f, color=%s%n",
                centerX, centerY, radius, color);
    }
}

// Abstraction đã có.
abstract class Shape {
    private final DrawingBackend backend;

    protected Shape(DrawingBackend backend) {
        this.backend = Objects.requireNonNull(backend, "backend");
    }

    protected final DrawingBackend backend() {
        return backend;
    }

    public abstract void draw();
}

// Refined Abstraction đã có.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;
    private final String color;

    Circle(DrawingBackend backend, double centerX, double centerY,
           double radius, String color) {
        super(backend);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
        this.color = Objects.requireNonNull(color, "color");
    }

    @Override
    public void draw() {
        backend().drawCircle(centerX, centerY, radius, color);
    }
}

// Refined Abstraction mới: phối hợp hai thao tác đã có.
class HaloCircle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double outerRadius;
    private final double innerRadius;
    private final String haloColor;
    private final String coreColor;

    HaloCircle(DrawingBackend backend, double centerX, double centerY,
               double outerRadius, double innerRadius,
               String haloColor, String coreColor) {
        super(backend);
        if (innerRadius <= 0 || outerRadius <= innerRadius) {
            throw new IllegalArgumentException(
                    "radii must satisfy 0 < innerRadius < outerRadius");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.outerRadius = outerRadius;
        this.innerRadius = innerRadius;
        this.haloColor = Objects.requireNonNull(haloColor, "haloColor");
        this.coreColor = Objects.requireNonNull(coreColor, "coreColor");
    }

    @Override
    public void draw() {
        // Vẽ hình lớn trước để hình nhỏ nằm phía trên.
        backend().drawCircle(centerX, centerY, outerRadius, haloColor);
        backend().drawCircle(centerX, centerY, innerRadius, coreColor);
    }
}

// Client phụ thuộc Shape nên không cần thay đổi khi thêm HaloCircle.
class Canvas {
    public void render(Shape shape) {
        shape.draw();
    }
}

public class BridgeExtensionDemo {
    public static void main(String[] args) {
        Canvas canvas = new Canvas();

        Shape plainCircle =
                new Circle(new SvgRenderer(), 20, 20, 8, "navy");
        Shape svgHalo = new HaloCircle(
                new SvgRenderer(), 20, 20, 12, 7, "lightblue", "navy");
        Shape rasterHalo = new HaloCircle(
                new RasterRenderer(), 40, 40, 10, 6, "yellow", "black");

        canvas.render(plainCircle);
        canvas.render(svgHalo);
        canvas.render(rasterHalo);
    }
}
```

Kết quả minh họa:

```text
SVG circle: center=(20.0, 20.0), radius=8.0, fill=navy
SVG circle: center=(20.0, 20.0), radius=12.0, fill=lightblue
SVG circle: center=(20.0, 20.0), radius=7.0, fill=navy
Raster circle: center=(40.0, 40.0), radius=10.0, color=yellow
Raster circle: center=(40.0, 40.0), radius=6.0, color=black
```

`HaloCircle` hoạt động với cả hai renderer. Lớp mới chỉ cần gọi `drawCircle` hai lần theo đúng thứ tự. `SvgRenderer` và `RasterRenderer` không kiểm tra `instanceof HaloCircle`, không import lớp này và không cần thêm phương thức mới.

## Vì sao client và implementor hiện có vẫn tương thích?

Client `Canvas` nhận `Shape` và gọi `draw()`. `HaloCircle` tuân theo abstraction đó nên client hiện tại có thể sử dụng nó mà không cần biết lớp cụ thể. Đây là khả năng thay thế ở phía abstraction.

Hai renderer hiện có tiếp tục hiện thực cùng `DrawingBackend`. `HaloCircle` chỉ sử dụng thao tác đã được công bố, vì vậy mỗi renderer thực hiện phần nền tảng bằng cách riêng. Đây là khả năng tái sử dụng ở phía implementation.

| Thành phần | Thay đổi khi thêm `HaloCircle`? | Lý do |
|---|---|---|
| `DrawingBackend` | Không | `drawCircle` đã đủ diễn đạt hành vi mới. |
| `SvgRenderer` | Không | Đã biết cách vẽ một hình tròn theo hợp đồng. |
| `RasterRenderer` | Không | Đã biết cách vẽ một hình tròn theo hợp đồng. |
| `Shape` | Không | API `draw()` vẫn phù hợp. |
| `Canvas` | Không | Client làm việc với kiểu `Shape`. |
| `HaloCircle` | Thêm mới | Chứa quy tắc phối hợp hai thao tác nền tảng. |

Composition root hoặc nơi tạo hình chỉ cần khởi tạo `HaloCircle` với renderer được chọn. Nếu một client cần API đặc thù của `HaloCircle`, nó có thể phụ thuộc vào kiểu refined abstraction đó ở đúng nơi cần thiết; các client chỉ cần `Shape.draw()` vẫn không phải thay đổi.

## Quy trình thêm Refined Abstraction tương thích

Khi có yêu cầu về một biến thể abstraction mới, hãy thực hiện theo trình tự:

1. **Mô tả hành vi mức cao.** Xác định client cần thêm loại đối tượng hoặc thao tác nào và quy tắc riêng của biến thể mới.
2. **Phân rã thành thao tác implementor.** Liệt kê các lời gọi nền tảng cần thiết theo đúng thứ tự. Trong ví dụ, quầng sáng gồm hai lần gọi `drawCircle`.
3. **Đối chiếu với hợp đồng hiện tại.** Kiểm tra chữ ký, ngữ nghĩa, tham số, đơn vị và tác động phụ. Đừng chỉ thấy tên phương thức giống nhau rồi kết luận tương thích.
4. **Tạo Refined Abstraction mới.** Kế thừa `Abstraction`, nhận implementor qua constructor và điều phối các thao tác hiện có.
5. **Giữ lựa chọn implementation ở điểm lắp ghép.** Client hoặc factory tạo `HaloCircle` với `SvgRenderer`, `RasterRenderer` hay một implementor khác phù hợp.
6. **Kiểm thử thứ tự và dữ liệu.** Dùng fake implementor ghi lại từng lời gọi để xác nhận lớp mới gửi đúng tham số theo đúng trình tự.
7. **Kiểm tra các cặp được hỗ trợ.** Chạy kiểm thử hợp đồng trên các implementor và xác minh ma trận tương thích của ứng dụng.

## Khi nào thao tác hiện có không đủ?

Không phải mọi hành vi mới đều có thể biểu diễn bằng hợp đồng hiện tại. Khi phân rã yêu cầu mà không tìm được tổ hợp thao tác có cùng ngữ nghĩa, hãy chọn một trong các hướng sau:

- **Mở rộng Implementor contract chung** nếu thao tác mới là khả năng nền tảng mà mọi concrete implementor hợp lệ đều có thể cung cấp. Cần cập nhật và kiểm thử tất cả lớp hiện thực, đồng thời đánh giá ảnh hưởng đến các client của interface.
- **Tạo capability interface riêng** nếu chỉ một nhóm implementor hỗ trợ thao tác mới. Refined abstraction cần capability đó phải nhận đúng interface hoặc được factory kiểm tra tương thích trước khi tạo.
- **Giữ hành vi ở abstraction** nếu nó chỉ là quy tắc nghiệp vụ hoặc tổ hợp của các primitive hiện có. Không đưa một thao tác mức cao như `drawHaloCircle` vào implementor chỉ để backend biết một loại hình mới.

Nếu thêm phương thức abstract vào Java interface, các lớp hiện thực hiện có có thể không biên dịch cho đến khi được cập nhật. Một phương thức `default` có thể giúp tương thích ở mức mã nguồn trong một số trường hợp, nhưng không tự bảo đảm ngữ nghĩa phù hợp cho mọi implementor. Chỉ dùng nó khi có cách triển khai mặc định đúng với hợp đồng và mọi concrete class đều có thể chấp nhận hành vi đó.

Không nên ép một implementor không hỗ trợ khả năng mới trả về giá trị giả, bỏ qua thao tác hoặc ném `UnsupportedOperationException` chỉ để làm cho nó có vẻ tương thích. Hãy biểu diễn capability và các cặp hợp lệ rõ ràng.

## Kiểm thử Refined Abstraction mới

Một `RecordingBackend` có thể ghi lại từng thao tác mà abstraction yêu cầu:

```java
import java.util.ArrayList;
import java.util.List;

class RecordingBackend implements DrawingBackend {
    private final List<String> calls = new ArrayList<String>();

    @Override
    public void drawCircle(double x, double y,
                           double radius, String color) {
        calls.add(radius + ":" + color);
    }

    public List<String> calls() {
        return calls;
    }
}
```

Với `HaloCircle`, kiểm thử có thể xác nhận danh sách lời gọi chứa bán kính ngoài và màu quầng trước, sau đó là bán kính trong và màu lõi. Kiểm thử này tập trung vào quy tắc của refined abstraction mà không phụ thuộc SVG hoặc raster.

Ngoài ra, hãy chạy cùng contract test cho `SvgRenderer` và `RasterRenderer` để xác nhận mỗi lớp vẫn tuân thủ ngữ nghĩa `drawCircle`. Một kiểm thử tích hợp có thể tạo `HaloCircle` với từng renderer và xác nhận không cần thay đổi cấu hình hoặc client hiện có.

## Những lỗi cần tránh khi mở rộng

- **Thêm thao tác implementor cho mọi biến thể mức cao.** Điều này làm interface phình to và buộc tất cả backend thay đổi dù primitive cũ đã đủ.
- **Đưa logic phối hợp vào concrete implementor.** `SvgRenderer` không nên biết cách kết hợp quầng và lõi của `HaloCircle`.
- **Sửa client để kiểm tra lớp mới.** Nếu client chỉ cần `draw()`, hãy tiếp tục nhận `Shape` và để đa hình xử lý biến thể.
- **Bỏ qua thứ tự thao tác.** Một hành vi gồm nhiều primitive có thể cho kết quả khác nếu thứ tự gọi thay đổi.
- **Giả định mọi implementor đều tương thích mà không kiểm tra ngữ nghĩa.** Các backend phải cùng hiểu đơn vị, màu, trạng thái và tác động của mỗi lời gọi.
- **Dùng kế thừa để ghép hai chiều.** Không tạo `SvgHaloCircle` và `RasterHaloCircle`; hãy truyền backend vào `HaloCircle` qua composition.

## Phân biệt với Adapter và Strategy

Bridge cho phép thêm `HaloCircle` ở phía abstraction và kết hợp nó với các renderer hiện có qua hợp đồng `DrawingBackend`. Adapter cần thiết nếu một thư viện vẽ cũ có API không tương thích với `drawCircle`; adapter chuyển đổi API đó sang contract chung. Strategy phù hợp nếu muốn thay thuật toán tạo hiệu ứng quầng, chẳng hạn cách tính màu hoặc bán kính, trong khi vẫn giữ nguyên loại hình và renderer.

Khi một hành vi mới có thể được diễn đạt bằng các thao tác implementor đã có, hãy ưu tiên thêm Refined Abstraction và giữ contract ổn định. Cách mở rộng này cho phép hệ phân cấp abstraction tiến hóa mà các concrete implementor và client hiện tại vẫn tiếp tục hoạt động.
