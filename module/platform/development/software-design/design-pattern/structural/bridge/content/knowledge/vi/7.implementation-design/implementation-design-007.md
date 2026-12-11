# Giới hạn phụ thuộc của implementation vào client và RefinedAbstraction

Trong Bridge, phía implementation cung cấp cách thực hiện các thao tác nền tảng thông qua hợp đồng `Implementor`. Một `Concrete Implementor` cần biết hợp đồng đó và những API kỹ thuật mà nó sử dụng. Nó không cần biết client nào đang gọi, client đang chạy ca sử dụng nào hoặc abstraction cụ thể nào đã ủy quyền thao tác.

Nếu `SvgBackend` phải import `Circle`, kiểm tra `instanceof UrgentShape` hoặc gọi `client.onRendered()`, phía implementation đã phụ thuộc ngược vào những lớp ở phía abstraction hoặc ứng dụng. Khi thêm một `Refined Abstraction` hay thay client, backend có thể phải sửa theo. Ranh giới Bridge khi đó không còn độc lập.

Nguyên tắc thiết kế là: **Concrete Implementor phụ thuộc vào hợp đồng Implementor và các thành phần kỹ thuật cần thiết; thông tin mà nó cần phải được truyền qua hợp đồng bằng dữ liệu trung lập.** Abstraction điều phối hành vi mức cao, còn implementor thực hiện thao tác được yêu cầu.

## Hướng phụ thuộc trong Bridge

Client gọi API của `Abstraction`. Abstraction giữ một tham chiếu `Implementor` và ủy quyền các thao tác nền tảng. `Refined Abstraction` kế thừa abstraction để mở rộng hành vi mức cao. `Concrete Implementor` hiện thực interface implementor.

```mermaid
classDiagram
    class Client
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation(data)
    }
    class ConcreteImplementor {
        +primitiveOperation(data)
    }
    Client --> Abstraction : gọi API
    RefinedAbstraction --|> Abstraction
    Abstraction --> Implementor : ủy quyền
    ConcreteImplementor ..|> Implementor : hiện thực
```

Mũi tên thể hiện các quan hệ quan trọng:

- Client biết abstraction mà nó sử dụng.
- Abstraction biết interface implementor, không cần biết lớp concrete.
- Refined Abstraction biết lớp abstraction cơ sở để kế thừa hành vi chung.
- Concrete Implementor biết interface implementor để hiện thực hợp đồng; nó không cần tham chiếu đến Client hoặc Refined Abstraction.

Composition root (điểm lắp ghép đối tượng, thường nằm trong cấu hình khởi động hoặc factory) có thể biết các lớp cụ thể ở cả hai phía để tạo thành một cặp tương thích. Đây là nơi lựa chọn và kết nối đối tượng. Sự hiện diện của concrete type ở composition root không có nghĩa concrete implementor phải biết client hoặc refined abstraction.

## Dấu hiệu phụ thuộc ngược không phù hợp

Xét ví dụ backend vẽ hình. Đoạn code sau cho thấy một thiết kế bị ghép chặt:

```java
abstract class Shape { }

class Circle extends Shape {
    double radius() { return 5; }
}

class Rectangle extends Shape {
    double width() { return 8; }
}

class DrawingClient {
    void onRendered(Shape shape) { }
}

interface DrawingBackend {
    void render(Shape shape, DrawingClient client);
}

class SvgBackend implements DrawingBackend {
    @Override
    public void render(Shape shape, DrawingClient client) {
        if (shape instanceof Circle) {
            Circle circle = (Circle) shape;
            System.out.println("Tạo SVG circle với bán kính "
                    + circle.radius());
        } else if (shape instanceof Rectangle) {
            Rectangle rectangle = (Rectangle) shape;
            System.out.println("Tạo SVG rectangle với chiều rộng "
                    + rectangle.width());
        }

        client.onRendered(shape);
    }
}
```

Thiết kế này có ba vấn đề:

- `SvgBackend` phụ thuộc vào các lớp `Shape`, `Circle` và `Rectangle` thuộc phía abstraction.
- Khi thêm `Triangle` hoặc `HighlightedCircle`, backend phải được sửa để nhận diện lớp mới.
- Backend biết `DrawingClient` và cách client muốn nhận thông báo hoàn tất. Điều này kéo logic ứng dụng vào chi tiết nền tảng.

Nếu có nhiều backend, mỗi backend có thể phải lặp lại các nhánh kiểm tra refined abstraction. Nếu có nhiều client, implementor có thể phải hỗ trợ nhiều API callback khác nhau. Hai chiều biến thể lại bị buộc vào nhau.

## Truyền dữ liệu qua hợp đồng trung lập

Implementation thường cần dữ liệu để thực hiện thao tác: tọa độ, kích thước, màu, nội dung, định dạng hoặc mã tài nguyên. Dữ liệu này nên được biểu diễn bằng tham số hoặc kiểu dữ liệu trung lập thuộc hợp đồng implementor.

Ví dụ, thay vì truyền `Circle` cho backend, abstraction gọi `drawCircle(centerX, centerY, radius, color)`. Backend nhận đúng dữ liệu cần thiết mà không cần biết dữ liệu đến từ `Circle`, `AnimatedCircle` hay một refined abstraction khác.

Nếu có nhiều tham số hoặc cấu trúc phức tạp, có thể tạo value object như `CircleSpec` hoặc `RenderRequest`. Đặt kiểu dữ liệu này trong package hợp đồng dùng chung, không đặt trong package chứa các lớp `Refined Abstraction`. Value object nên mang dữ liệu và ngữ nghĩa ổn định; nó không nên giữ tham chiếu đến client hoặc chứa hành vi nghiệp vụ của abstraction.

Hãy truyền dữ liệu đủ để implementor thực hiện thao tác, nhưng không đưa toàn bộ đối tượng abstraction vào hợp đồng chỉ để backend tự đọc trạng thái nội bộ. Khi implementor cần một thuộc tính mới, hãy đánh giá xem thuộc tính đó có thực sự thuộc ngữ nghĩa thao tác nền tảng hay chỉ là quy tắc của refined abstraction.

## Ví dụ Java: backend độc lập với client và refined abstraction

Trong ví dụ dưới đây, `DrawingBackend` là hợp đồng implementor. `SvgBackend` và `RasterBackend` chỉ nhận dữ liệu hình học và màu. `Shape` giữ backend bằng composition; `Circle` và `Rectangle` điều phối thao tác phù hợp. Client chỉ làm việc với `Shape`.

```java
import java.util.Objects;

// Implementor contract: chỉ chứa thao tác và dữ liệu cần cho backend.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

// Concrete Implementor: phụ thuộc DrawingBackend và API kỹ thuật của nó.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "SVG circle: cx=%.1f, cy=%.1f, r=%.1f, fill=%s%n",
                centerX, centerY, radius, color);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf(
                "SVG rectangle: x=%.1f, y=%.1f, w=%.1f, h=%.1f, fill=%s%n",
                x, y, width, height, color);
    }
}

class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.println("Raster: vẽ hình tròn " + color);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.println("Raster: vẽ hình chữ nhật " + color);
    }
}

// Abstraction: chỉ phụ thuộc vào interface Implementor.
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

// Refined Abstraction: quyết định gọi thao tác hình tròn.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(DrawingBackend backend, double centerX, double centerY,
           double radius, String color) {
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

// Refined Abstraction: quyết định gọi thao tác hình chữ nhật.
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

// Client: không biết backend cụ thể và không gọi trực tiếp backend.
class DrawingClient {
    public void display(Shape shape) {
        shape.draw();
    }
}

public class ImplementationBoundaryDemo {
    public static void main(String[] args) {
        // Composition root được phép chọn các lớp concrete.
        Shape circle = new Circle(new SvgBackend(), 10, 12, 5, "red");
        Shape rectangle = new Rectangle(
                new RasterBackend(), 2, 3, 8, 4, "blue");

        DrawingClient client = new DrawingClient();
        client.display(circle);
        client.display(rectangle);
    }
}
```

Kết quả minh họa:

```text
SVG circle: cx=10.0, cy=12.0, r=5.0, fill=red
Raster: vẽ hình chữ nhật blue
```

`SvgBackend` không import hoặc gọi `DrawingClient`, `Shape`, `Circle` hay `Rectangle`. Nó chỉ hiện thực `DrawingBackend` và nhận các giá trị cần để vẽ. Khi thêm `Triangle`, backend không cần thay đổi nếu hợp đồng đã có thao tác phù hợp hoặc refined abstraction có thể diễn đạt hành vi bằng các thao tác hiện có.

## Khi implementor cần trả kết quả hoặc báo sự kiện

Không phải thao tác nền tảng nào cũng chỉ có hiệu ứng phụ. Một implementor có thể cần trả về mã tài nguyên, kết quả ghi file hoặc trạng thái thực thi. Hãy thể hiện kết quả trong hợp đồng thay vì để backend gọi ngược client.

Ví dụ, nếu backend tạo tài liệu và cần trả về định danh:

```java
interface DocumentBackend {
    String createDocument(String title, String content);
}
```

Abstraction nhận `String` hoặc một kiểu kết quả trung lập rồi quyết định bước tiếp theo. Concrete implementor không cần biết client sẽ hiển thị định danh, lưu nó hay gửi cho một dịch vụ khác.

Nếu cần thông báo bất đồng bộ, có thể thiết kế hợp đồng trả về `CompletionStage<Result>` hoặc nhận một interface listener trung lập được khai báo cùng hợp đồng implementor. Listener chỉ nên mô tả sự kiện hoặc kết quả kỹ thuật mà implementor cần công bố. Tránh truyền một `DrawingClient` hoặc `RefinedAbstraction` cụ thể làm callback.

Callback không phải lúc nào cũng sai. Nó trở thành phụ thuộc ngược không phù hợp khi implementor biết API hoặc quy tắc riêng của client/refined abstraction. Một listener trung lập có thể là một phần hợp lệ của contract khi bất đồng bộ là yêu cầu thực sự và vòng đời callback được quy định rõ.

## Tổ chức package để giữ ranh giới phụ thuộc

Với ứng dụng nhỏ, các interface có thể nằm cùng package. Khi hệ thống lớn hơn, package có thể giúp thể hiện hướng phụ thuộc:

```text
drawing/
  contract/
    DrawingBackend.java
    RenderResult.java
  abstraction/
    Shape.java
    Circle.java
    Rectangle.java
  implementation/
    SvgBackend.java
    RasterBackend.java
  application/
    DrawingClient.java
  bootstrap/
    DrawingConfiguration.java
```

Trong cách tổ chức này:

- `abstraction` phụ thuộc `contract`.
- `implementation` phụ thuộc `contract` và thư viện kỹ thuật mà nó sử dụng.
- `application` phụ thuộc API abstraction.
- `bootstrap` có thể phụ thuộc vào các lớp concrete để lắp ghép đối tượng.
- `implementation` không import `application` hoặc `abstraction`.

Không cần tạo nhiều module chỉ để áp dụng Bridge. Điều quan trọng là hướng phụ thuộc trong code được giữ đúng. Package hoặc module tách riêng hữu ích khi chúng giúp ngăn một phụ thuộc ngược xuất hiện ngoài ý muốn.

## Khi nào phụ thuộc vào Refined Abstraction có thể là dấu hiệu sai thiết kế?

Một số biểu hiện thường gặp:

- Concrete implementor nhận `Shape`, `Circle` hoặc `UrgentNotification` làm tham số rồi kiểm tra kiểu.
- Backend gọi phương thức riêng của refined abstraction để lấy dữ liệu thay vì nhận dữ liệu cần thiết qua contract.
- Concrete implementor giữ một danh sách client hoặc refined abstraction để gọi lại khi hoàn tất.
- Backend có `switch` theo tên lớp abstraction để chọn cách xử lý.
- Khi thêm refined abstraction, phải sửa từng backend hiện có dù thao tác nền tảng không đổi.

Nếu gặp các dấu hiệu này, hãy xác định thông tin thực sự cần cho thao tác nền tảng. Chuyển thông tin đó thành tham số hoặc value object trung lập; để abstraction quyết định cách biến trạng thái nghiệp vụ thành dữ liệu; để implementor chỉ xử lý dữ liệu theo hợp đồng.

## Refactor phụ thuộc ngược

Có thể xử lý theo trình tự:

1. **Tìm phụ thuộc cụ thể.** Tìm import, tham số, kiểu trả về, callback và nhánh kiểm tra liên quan đến client hoặc refined abstraction trong package implementation.
2. **Xác định dữ liệu thực sự cần.** Ghi lại backend cần thuộc tính nào để thực hiện thao tác. Không chuyển toàn bộ đối tượng abstraction nếu chỉ cần một vài giá trị.
3. **Đưa dữ liệu vào hợp đồng trung lập.** Dùng tham số tường minh hoặc value object trong package contract. Chốt đơn vị, miền giá trị và ngữ nghĩa lỗi.
4. **Đưa điều phối về abstraction.** Refined abstraction chuyển trạng thái nghiệp vụ thành lời gọi implementor phù hợp. Concrete implementor không tự suy đoán loại abstraction.
5. **Giữ callback ở mức hợp đồng nếu thật sự cần.** Dùng kết quả hoặc listener trung lập cho sự kiện kỹ thuật; tránh callback phụ thuộc vào client cụ thể.
6. **Kiểm tra thêm một lớp ở mỗi phía.** Thêm một refined abstraction mới và một concrete implementor mới. Nếu phải sửa lớp ở phía đối diện chỉ vì tên lớp mới, ranh giới còn bị rò rỉ.

## Kiểm thử hướng phụ thuộc

Kiểm thử hành vi vẫn cần thiết, nhưng có thể kiểm tra thêm cấu trúc phụ thuộc:

- **Contract test:** chạy cùng bộ kiểm thử trên mọi concrete implementor để xác nhận các thao tác có cùng ngữ nghĩa.
- **Abstraction test:** dùng fake implementor để xác nhận refined abstraction gửi đúng dữ liệu qua contract mà không cần backend thật.
- **Composition test:** xác nhận bootstrap chọn và kết nối các lớp phù hợp.
- **Kiểm tra package:** rà soát import hoặc dùng công cụ phân tích kiến trúc để ngăn package implementation phụ thuộc vào package application/abstraction. Nếu dùng quy tắc kiến trúc tự động, hãy giới hạn nó đúng các package liên quan.

Một bài kiểm tra hữu ích là thêm `RecordingBackend implements DrawingBackend`, ghi lại thao tác và tham số được gọi. Nếu có thể truyền backend này vào `Circle` mà không sửa `Circle`, abstraction đang làm việc qua hợp đồng. Tương tự, có thể thêm `Triangle` mà không sửa `SvgBackend` hoặc `RasterBackend` nếu các thao tác nền tảng hiện có đủ diễn đạt yêu cầu.

## Phân biệt với Adapter và Strategy

Adapter có thể bọc một thư viện cũ và làm cho nó hiện thực `DrawingBackend`. Concrete adapter sẽ phụ thuộc vào API thư viện cũ và contract implementor, nhưng vẫn không cần biết client hoặc `Circle`. Adapter giải quyết sự không tương thích interface ở phía triển khai.

Strategy cũng dùng interface để thay thuật toán. Nếu backend cần chọn thuật toán raster hóa giữa hai chiến lược, Strategy có thể nằm bên trong `RasterBackend`. Bridge vẫn giữ các refined abstraction độc lập với backend và thuật toán nội bộ của backend.

Khi thiết kế phía implementation, hãy giữ concrete class tập trung vào thao tác nền tảng, nhận dữ liệu qua hợp đồng trung lập và chỉ phụ thuộc vào các thành phần mà nó thực sự cần. Khi implementor không biết client hoặc refined abstraction, hai phía của Bridge có thể được phát triển, kiểm thử và thay thế độc lập.
