# Chọn tập thao tác nguyên thủy vừa đủ cho các abstraction dự kiến

Trong Bridge, interface `Implementor` định nghĩa những thao tác mà phía abstraction cần ủy quyền. Các lớp `Concrete Implementor` hiện thực hợp đồng này bằng công nghệ, nền tảng hoặc cơ chế cụ thể. Chất lượng của Bridge phụ thuộc nhiều vào cách chọn hợp đồng: nếu hợp đồng thiếu thao tác, abstraction phải tìm đường vòng; nếu hợp đồng chứa quá nhiều chi tiết hoặc thao tác không cần thiết, các concrete implementor bị ràng buộc bởi một API cồng kềnh.

Mục tiêu là chọn một **tập thao tác nguyên thủy vừa đủ** cho các abstraction mà hệ thống dự kiến hỗ trợ. “Nguyên thủy” ở đây có nghĩa là một thao tác nền tảng có ý nghĩa đối với abstraction và có thể được các implementation thực hiện theo cách riêng. Nó không nhất thiết là lệnh cấp thấp của CPU, pixel hay lời gọi hệ điều hành.

## Implementor contract nằm ở đâu trong Bridge?

Bridge chia hệ thống thành hai phía:

- **Abstraction** định nghĩa API và hành vi mức cao mà client sử dụng. Các lớp `Refined Abstraction` mở rộng hoặc điều chỉnh hành vi này.
- **Implementor** định nghĩa hợp đồng thao tác nền tảng mà abstraction cần. Các lớp `Concrete Implementor` hiện thực hợp đồng đó cho từng cơ chế cụ thể.

Abstraction giữ một tham chiếu có kiểu là interface `Implementor`. Nó không cần biết lớp cụ thể nào đang đứng phía sau. Concrete Implementor chỉ cần biết hợp đồng mà nó phải thực hiện; nó không cần phụ thuộc vào các lớp abstraction.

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
        +drawCircle(x, y, radius, color)
        +drawRectangle(x, y, width, height, color)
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

Trong ví dụ, `Shape` là abstraction, `Circle` và `Rectangle` là các refined abstraction, `DrawingBackend` là implementor, còn `RasterBackend` và `SvgBackend` là concrete implementor. Hai lớp backend có thể dùng thư viện hoàn toàn khác nhau nhưng vẫn đáp ứng cùng hợp đồng.

## Xác định thao tác từ nhu cầu của abstraction

Không nên bắt đầu bằng cách liệt kê mọi tính năng mà một backend có thể cung cấp. Hãy bắt đầu từ các hành vi mà abstraction cần thực hiện. Ví dụ, nếu ứng dụng dự kiến có `Circle` và `Rectangle`, ta liệt kê những thao tác nền tảng mà hai abstraction đó cần:

| Abstraction dự kiến | Hành vi mức cao | Thao tác cần từ Implementor |
|---|---|---|
| `Circle` | Vẽ hình tròn tại tâm với bán kính và màu | `drawCircle(x, y, radius, color)` |
| `Rectangle` | Vẽ hình chữ nhật với vị trí, kích thước và màu | `drawRectangle(x, y, width, height, color)` |
| `ColoredCircle` | Vẽ hình tròn với màu do client chọn | Dùng lại `drawCircle(...)`; màu là dữ liệu của thao tác |
| `OutlinedRectangle` | Vẽ hình chữ nhật có đường viền | Có thể dùng `drawRectangle(...)` nếu hợp đồng đã mô tả kiểu vẽ; nếu cần cả tô nền và viền riêng, bổ sung tham số hoặc thao tác khi yêu cầu thực sự cần |

Từ bảng này, ta có thể rút ra một interface gồm hai thao tác. Không cần thêm `drawTriangle`, `drawText`, `loadTexture` hoặc `setAnimationSpeed` nếu các abstraction dự kiến chưa yêu cầu chúng. Cũng không nên bỏ sót thao tác mà một abstraction đã cần: nếu `Circle` phải truy cập trực tiếp thư viện raster để vẽ, ranh giới Bridge đã bị phá vỡ.

Quy trình xác định hợp đồng có thể thực hiện theo các bước:

1. **Liệt kê các abstraction cần hỗ trợ.** Ghi lại API và hành vi mà mỗi loại abstraction phải cung cấp cho client.
2. **Tìm thao tác nền tảng mà các abstraction cần.** Tách phần có thể thực hiện độc lập ở backend khỏi quy tắc nghiệp vụ và trình tự mức cao của abstraction.
3. **Nhóm thao tác có cùng ngữ nghĩa.** Nếu nhiều abstraction cần cùng một thao tác, dùng chung một phương thức có ý nghĩa rõ ràng thay vì tạo các phương thức trùng tên nhưng khác cách hiểu.
4. **Kiểm tra với từng concrete implementor dự kiến.** Mỗi implementation phải có cách thực hiện hợp lý cho mọi phương thức bắt buộc. Nếu một implementation không thể hỗ trợ một thao tác, cần xác định đó là capability riêng hay dấu hiệu hợp đồng đang thiết kế sai.
5. **Chốt ngữ nghĩa của tham số và kết quả.** Quy định đơn vị, miền giá trị, tác động phụ, lỗi có thể xảy ra và yêu cầu về đồng bộ hoặc bất đồng bộ.
6. **Trì hoãn thao tác chưa có nhu cầu.** Khi abstraction mới thực sự xuất hiện, đánh giá xem nên mở rộng hợp đồng chung hay tạo một capability riêng.

## Chọn đúng mức độ trừu tượng

Một hợp đồng có thể quá cao, quá thấp hoặc phù hợp với trách nhiệm của Bridge.

### Hợp đồng quá cao: implementor biết chi tiết abstraction

Ví dụ không tốt:

```java
interface DrawingBackend {
    void renderShape(Shape shape);
    void renderUrgentNotification(UrgentNotification notification);
}
```

Backend phải biết các lớp `Shape`, `UrgentNotification` và có thể phải kiểm tra từng loại abstraction. Khi thêm một refined abstraction, interface implementor lại phải thay đổi. Quan hệ phụ thuộc bị đảo chiều: phía implementation biết chi tiết của abstraction mà nó đáng lẽ chỉ phục vụ.

Hãy để abstraction quyết định hành vi mức cao rồi ủy quyền thao tác nền tảng bằng dữ liệu hoặc lệnh có ý nghĩa đối với implementor. Với hình học, `drawCircle(...)` và `drawRectangle(...)` cho backend biết cần vẽ gì mà không cần nhận đối tượng `Circle` hay `Rectangle`.

### Hợp đồng quá thấp: abstraction phải tự xây dựng thao tác nền tảng

Một interface chỉ có `writePixel(x, y, color)` có vẻ tổng quát, nhưng nếu mỗi abstraction phải tự tính hàng nghìn điểm ảnh để vẽ hình tròn hoặc hình chữ nhật, abstraction đã bị kéo vào chi tiết raster. Backend không còn cung cấp thao tác nền tảng ở mức phù hợp.

Ngược lại, nếu tất cả backend đều hỗ trợ tốt thao tác hình tròn và hình chữ nhật, các phương thức `drawCircle` và `drawRectangle` là mức trừu tượng hợp lý. Một backend raster có thể chuyển chúng thành pixel; backend SVG có thể tạo phần tử hình học trong tài liệu vector.

### Hợp đồng phù hợp: thao tác ổn định và có ý nghĩa chung

Một thao tác phù hợp có ba đặc điểm:

- Abstraction thực sự cần nó để thực hiện hành vi của mình.
- Mọi concrete implementor được phép nhận vào đều có thể thực hiện đúng ngữ nghĩa của nó.
- Tên, tham số và kết quả mô tả một khái niệm ổn định, không để lộ thư viện hoặc cấu trúc nội bộ của một backend.

Không có một mức trừu tượng cố định cho mọi Bridge. Với renderer, `drawCircle` có thể là thao tác phù hợp. Với một Bridge điều khiển thiết bị, `powerOn` có thể là thao tác phù hợp. Mức nguyên thủy phải được đánh giá tương đối với abstraction và các implementation dự kiến.

## Ví dụ Java: hợp đồng vẽ cho nhiều backend

Ví dụ sau dùng cùng một tập thao tác cho backend raster và backend SVG. Tọa độ và kích thước được tính bằng **đơn vị logic** của vùng vẽ. Backend chịu trách nhiệm ánh xạ đơn vị đó sang pixel hoặc hệ tọa độ vector của mình.

```java
import java.util.Objects;

// Implementor: chỉ công bố các thao tác vẽ mà Shape cần.
interface DrawingBackend {
    void drawCircle(
            double centerX,
            double centerY,
            double radius,
            String color
    );

    void drawRectangle(
            double x,
            double y,
            double width,
            double height,
            String color
    );
}

// Concrete Implementor A: chuyển thao tác sang cách vẽ raster.
class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(
            double centerX, double centerY, double radius, String color) {
        System.out.printf(
                "Raster circle: center=(%.1f, %.1f), radius=%.1f, color=%s%n",
                centerX, centerY, radius, color
        );
    }

    @Override
    public void drawRectangle(
            double x, double y, double width, double height, String color) {
        System.out.printf(
                "Raster rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f, color=%s%n",
                x, y, width, height, color
        );
    }
}

// Concrete Implementor B: chuyển thao tác sang cách vẽ vector.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(
            double centerX, double centerY, double radius, String color) {
        System.out.printf(
                "SVG: <circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" fill=\"%s\"/>%n",
                centerX, centerY, radius, color
        );
    }

    @Override
    public void drawRectangle(
            double x, double y, double width, double height, String color) {
        System.out.printf(
                "SVG: <rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" fill=\"%s\"/>%n",
                x, y, width, height, color
        );
    }
}

// Abstraction: giữ implementor và dữ liệu chung của hình.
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

// Refined Abstraction: định nghĩa hình tròn ở mức nghiệp vụ.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    public Circle(
            DrawingBackend backend,
            double centerX,
            double centerY,
            double radius,
            String color) {
        super(backend, color);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        backend().drawCircle(centerX, centerY, radius, color());
    }
}

// Refined Abstraction: định nghĩa hình chữ nhật ở mức nghiệp vụ.
class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    public Rectangle(
            DrawingBackend backend,
            double x,
            double y,
            double width,
            double height,
            String color) {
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

public class BridgeContractDemo {
    public static void main(String[] args) {
        Shape rasterCircle =
                new Circle(new RasterBackend(), 10, 12, 5, "red");
        Shape vectorRectangle =
                new Rectangle(new SvgBackend(), 2, 3, 8, 4, "blue");
        Shape vectorCircle =
                new Circle(new SvgBackend(), 20, 20, 7, "green");

        rasterCircle.draw();
        vectorRectangle.draw();
        vectorCircle.draw();
    }
}
```

Kết quả minh họa:

```text
Raster circle: center=(10.0, 12.0), radius=5.0, color=red
SVG: <rect x="2.0" y="3.0" width="8.0" height="4.0" fill="blue"/>
SVG: <circle cx="20.0" cy="20.0" r="7.0" fill="green"/>
```

`Circle` chỉ biết rằng backend có thể vẽ hình tròn. `RasterBackend` và `SvgBackend` tự quyết định cách chuyển yêu cầu thành kết quả cụ thể. Cùng một abstraction có thể kết hợp với hai implementor khác nhau mà không cần lớp `RasterCircle` hoặc `SvgCircle`.

## Quy định ngữ nghĩa của hợp đồng

Chữ ký phương thức chỉ mô tả tên và kiểu dữ liệu. Để các concrete implementor có thể thay thế nhau, hợp đồng còn phải quy định hành vi quan sát được.

Với `DrawingBackend`, cần thống nhất ít nhất những điều sau:

- **Đơn vị tọa độ:** `x`, `y`, `radius`, `width`, `height` dùng đơn vị logic của vùng vẽ; không được backend này hiểu là pixel còn backend khác hiểu là centimet.
- **Miền giá trị:** bán kính, chiều rộng và chiều cao phải dương. Quy tắc kiểm tra có thể đặt ở abstraction như ví dụ, hoặc ở implementor nếu hợp đồng cho phép nhiều client gọi trực tiếp.
- **Màu sắc:** `color` dùng một định dạng chung đã công bố, chẳng hạn tên màu chuẩn hoặc mã `#RRGGBB`. Backend chịu trách nhiệm chuyển định dạng chung sang biểu diễn riêng.
- **Thời điểm hoàn tất:** phương thức `draw...` hoàn tất khi thao tác đã được ghi nhận hoặc thực thi theo định nghĩa chung. Nếu backend bất đồng bộ, hợp đồng phải thể hiện rõ bằng kiểu trả về như `CompletionStage` thay vì để một implementation âm thầm trả về trước.
- **Lỗi:** quy định các lỗi có thể truyền ra, ví dụ `RenderingException` cho lỗi backend. Không để mỗi concrete implementor sử dụng một bộ exception không được abstraction biết đến.
- **Tác động phụ và trạng thái:** nói rõ thao tác chỉ thêm hình vào vùng vẽ hiện tại hay thay đổi trạng thái dùng cho lần vẽ tiếp theo. Tham số tường minh thường dễ hiểu và ít phụ thuộc thứ tự gọi hơn trạng thái ẩn.

Ví dụ, nếu một backend giữ màu hiện tại trong trạng thái nội bộ và yêu cầu gọi `setColor()` trước `drawCircle()`, client có thể vô tình quên bước hoặc một lời gọi xen giữa làm thay đổi màu. Truyền màu trực tiếp vào `drawCircle` làm hợp đồng tự mô tả và giảm phụ thuộc vào thứ tự gọi.

Không phải hợp đồng nào cũng cần tất cả thuộc tính trên được mã hóa thành nhiều phương thức. Điều quan trọng là các concrete implementor hiểu cùng một ngữ nghĩa và có thể được thay thế mà client không phải đổi cách sử dụng.

## Khi nào nên tách capability thành interface riêng?

Nếu mọi abstraction dự kiến đều cần một thao tác và mọi implementor được phép kết nối đều có thể hỗ trợ nó, thao tác đó phù hợp với hợp đồng chung. Nếu chỉ một nhóm abstraction cần một khả năng tùy chọn, có thể tách capability thành interface chuyên biệt.

Ví dụ, một backend có thể hỗ trợ xuất ảnh động trong khi backend khác chỉ hỗ trợ ảnh tĩnh. Nếu animation là yêu cầu bắt buộc của mọi abstraction trong module, `DrawingBackend` có thể định nghĩa rõ thao tác tương ứng và mọi implementor phải đáp ứng. Nếu chỉ `AnimatedShape` cần khả năng đó, có thể tạo `AnimationBackend` riêng để tránh buộc backend tĩnh phải cung cấp phương thức rỗng hoặc ném `UnsupportedOperationException`.

Khi tách interface, cần quyết định cách abstraction nhận capability. Có thể dùng một constructor riêng nhận `AnimationBackend` cho refined abstraction cần animation, hoặc một factory kiểm tra capability trước khi tạo cặp. Tránh ép kiểu tùy tiện từ `DrawingBackend` sang `AnimationBackend` ở nhiều nơi trong code.

Việc tách capability cũng không nên quá vụn. Nếu mỗi phương thức trở thành một interface riêng, người đọc khó biết một backend cần triển khai tập nào để hỗ trợ một abstraction. Hãy nhóm các thao tác thường được sử dụng cùng nhau và có cùng ý nghĩa nghiệp vụ.

## Tiến hóa hợp đồng khi hệ thống mở rộng

Hợp đồng tốt cần ổn định, nhưng hệ thống vẫn có thể xuất hiện abstraction mới. Khi điều đó xảy ra, hãy đánh giá thay đổi theo ba trường hợp:

1. **Dùng được thao tác hiện có.** Nếu abstraction mới chỉ cần kết hợp các thao tác đã có, không cần sửa interface. Abstraction mới điều phối chúng theo cách riêng.
2. **Cần thao tác mới mà mọi implementor đều có thể hỗ trợ.** Mở rộng hợp đồng chung và cập nhật các concrete implementor. Với Java, thêm một phương thức abstract vào interface có thể khiến mọi lớp triển khai hiện tại không biên dịch cho đến khi được cập nhật. Đây là thay đổi hợp đồng cần được quản lý như một thay đổi có chủ đích.
3. **Cần capability mới chỉ ở một số implementor.** Tạo interface capability riêng hoặc một abstraction chuyên biệt có hợp đồng riêng. Không làm phình interface chung bằng các phương thức không áp dụng cho tất cả.

Không nên thêm phương thức chỉ vì “có thể sẽ cần sau này”. Mỗi thao tác làm tăng trách nhiệm mà mọi implementor phải hiểu và kiểm thử. Chờ đến khi có abstraction hoặc use case cụ thể sẽ giúp hợp đồng bám sát nhu cầu thật.

## Kiểm thử hợp đồng và các lớp triển khai

Có thể kiểm thử hai phía độc lập vì abstraction chỉ phụ thuộc vào interface.

- **Kiểm thử abstraction bằng fake implementor:** truyền một `FakeDrawingBackend` vào `Circle`, gọi `draw()` và xác nhận `drawCircle` được gọi với đúng tọa độ, bán kính và màu. Kiểm thử này xác minh abstraction ủy quyền đúng thao tác.
- **Kiểm thử từng concrete implementor:** chạy cùng bộ kiểm thử hợp đồng cho `RasterBackend` và `SvgBackend`, xác nhận mỗi lớp tuân thủ cùng đơn vị tọa độ, miền giá trị, quy tắc màu và hành vi lỗi.
- **Kiểm thử tích hợp:** kết hợp các refined abstraction với backend thực trong môi trường phù hợp, xác minh điểm lắp ghép chọn đúng cặp và tài nguyên được quản lý đúng.

Một bộ contract test dùng chung đặc biệt hữu ích khi có nhiều concrete implementor. Nếu thêm `PdfBackend`, có thể chạy lại cùng các kiểm thử hợp đồng để phát hiện backend mới có cách hiểu khác về tọa độ, màu hoặc lỗi hay không.

## Phân biệt với Adapter và Strategy

Bridge dùng interface implementor như một hợp đồng được thiết kế để các abstraction dựa vào. Adapter chuyển đổi interface của một lớp hoặc thư viện đã có sang interface mà client cần. Vì vậy, nếu thư viện raster cũ có `paintEllipse()` thay cho `drawCircle()`, có thể viết `LegacyRasterAdapter implements DrawingBackend` để chuyển lời gọi. Adapter làm thư viện phù hợp với hợp đồng; Bridge giữ `Shape` tách khỏi các cách vẽ.

Strategy cũng đóng gói một hành vi có thể thay thế qua interface. Nếu mục tiêu là đổi thuật toán chống răng cưa giữa `FastAntialiasing` và `QualityAntialiasing`, đó là một tình huống Strategy. Nếu cần các loại hình học và các backend vẽ phát triển độc lập, Bridge là cấu trúc chính; Strategy có thể được dùng bên trong một concrete backend để chọn thuật toán.

Trước khi chốt `Implementor`, hãy tự hỏi: các abstraction dự kiến cần chính xác những thao tác nào, từng concrete implementor có thể thực hiện chúng theo cùng ngữ nghĩa không, và hợp đồng có buộc phía nào biết chi tiết nội bộ của phía kia không? Khi câu trả lời rõ ràng, interface sẽ đủ nhỏ để ổn định và đủ đầy để abstraction ủy quyền mà không tìm đường vòng.
