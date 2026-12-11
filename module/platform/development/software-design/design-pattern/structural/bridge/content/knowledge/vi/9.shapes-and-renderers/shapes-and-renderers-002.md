# Nhận diện Shape là abstraction và Renderer là hợp đồng triển khai

Một cách trực quan để nhận diện mẫu thiết kế **Bridge** là xem hệ thống vẽ hình. Phía chức năng có các loại hình như **Circle** và **Rectangle**. Phía công nghệ có các cách vẽ như SVG hoặc đầu ra văn bản. Client muốn yêu cầu một hình được vẽ mà không cần biết hình đó sẽ được biểu diễn bằng công nghệ nào.

Trong cấu trúc này, **Shape là abstraction**: nó mô tả một hình và cung cấp thao tác cấp cao như **draw()**. **Renderer là implementor contract**: nó định nghĩa các thao tác mà Shape cần để giao việc vẽ cho phần triển khai. Các lớp **Circle** và **Rectangle** mở rộng Shape; **SvgRenderer** và **TextRenderer** thực hiện hợp đồng Renderer.

Điểm nối giữa hai phía là composition. Mỗi Shape giữ một tham chiếu **Renderer** được truyền vào khi tạo đối tượng. Khi client gọi **draw()**, Shape chuyển dữ liệu hình học cho renderer. Nhờ đó, cùng một loại hình có thể dùng nhiều renderer khác nhau.

## 1. Nhận diện hai chiều trong ví dụ

Hãy đặt hai câu hỏi khi đọc yêu cầu:

1. **Đối tượng cần vẽ là hình gì?** Đây là chiều chức năng hoặc abstraction. Ví dụ: hình tròn, hình chữ nhật.
2. **Hình được biểu diễn hoặc vẽ bằng cách nào?** Đây là chiều triển khai. Ví dụ: SVG, lệnh vẽ văn bản hoặc một backend đồ họa khác.

| Vai trò Bridge | Trách nhiệm | Lớp trong ví dụ |
|---|---|---|
| Abstraction | Giữ hợp đồng chức năng cấp cao và tham chiếu implementor | **Shape** |
| Refined Abstraction | Chuyên biệt hóa hình học và dữ liệu của từng hình | **Circle**, **Rectangle** |
| Implementor | Định nghĩa các thao tác vẽ mà Shape cần | **Renderer** |
| Concrete Implementor | Thực hiện thao tác vẽ theo một công nghệ | **SvgRenderer**, **TextRenderer** |

Hai chiều có lý do thay đổi khác nhau:

- Thêm một loại hình là thay đổi về mô hình hình học hoặc chức năng của ứng dụng.
- Thêm một renderer là thay đổi cách biểu diễn hoặc công nghệ đầu ra.

Ví dụ, ứng dụng có thể cần thêm hình tròn mà vẫn dùng SVG và đầu ra văn bản. Ngược lại, ứng dụng có thể cần thêm một renderer mới mà không thay đổi cách **Circle** lưu tâm điểm và bán kính.

## 2. Cấu trúc lớp và quan hệ giữa hai chiều

Sơ đồ dưới đây thể hiện hai hệ kiểu độc lập. Các mũi tên kế thừa nằm trong từng hệ; đường nối từ **Shape** đến **Renderer** thể hiện quan hệ giữ tham chiếu và ủy quyền.

~~~mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        #Renderer renderer
        +draw() String
    }
    class Circle {
        -double x
        -double y
        -double radius
        +draw() String
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw() String
    }
    class Renderer {
        <<Implementor>>
        +renderCircle(x, y, radius) String
        +renderRectangle(x, y, width, height) String
    }
    class SvgRenderer
    class TextRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. TextRenderer
    Shape --> Renderer : has-a / delegates
~~~

**Shape** không kế thừa **Renderer**, và **SvgRenderer** không kế thừa **Circle**. Hai cây kiểu biểu diễn hai chiều khác nhau. Một đối tượng **Circle** có một **Renderer**; nó sử dụng hợp đồng đó để vẽ chính hình tròn của mình.

Đừng nhầm **Renderer** với một lớp cha của các hình. Renderer không mô tả một loại hình; nó mô tả khả năng thực hiện thao tác vẽ. Tương tự, **Shape** không cần biết cách ghi thẻ SVG hoặc phát lệnh đồ họa cụ thể.

## 3. API cấp cao của Shape và hợp đồng Renderer

API của phía abstraction nên nói theo ngôn ngữ của client:

- **Shape.draw()** yêu cầu vẽ hình hiện tại.
- **Circle** lưu tâm điểm và bán kính.
- **Rectangle** lưu vị trí, chiều rộng và chiều cao.

API của implementor mô tả các thao tác vẽ mà Shape cần:

- **renderCircle(x, y, radius)** biểu diễn hình tròn theo dữ liệu hình học.
- **renderRectangle(x, y, width, height)** biểu diễn hình chữ nhật theo dữ liệu hình học.

Hai API không cần giống nhau. Client chỉ gọi **draw()**; lớp hình cụ thể ủy quyền sang thao tác phù hợp của **Renderer**. Renderer chuyển dữ liệu thành đầu ra theo công nghệ của nó.

Hợp đồng Renderer cần thống nhất về ý nghĩa tham số và kết quả. Ví dụ, tọa độ và kích thước đều dùng cùng đơn vị; bán kính, chiều rộng và chiều cao phải dương; kết quả trả về là một đoạn biểu diễn có thể được sử dụng trong đầu ra của renderer. Mỗi concrete renderer có thể dùng cú pháp khác nhau, nhưng phải giữ ý nghĩa hình học mà Shape gửi tới.

## 4. Ví dụ Java: Shape kết hợp với nhiều Renderer

Đoạn mã sau minh họa Bridge bằng Java. Hai renderer trả về chuỗi để ta quan sát được cùng một hình được biểu diễn theo hai cách. Trong ứng dụng đồ họa thực tế, phần trả về có thể được thay bằng thao tác ghi vào SVG, canvas, bitmap hoặc một đích vẽ khác.

~~~java
import java.util.Locale;
import java.util.Objects;

// Implementor: hợp đồng triển khai các thao tác vẽ.
interface Renderer {
    String renderCircle(double x, double y, double radius);

    String renderRectangle(
            double x, double y, double width, double height);
}

// Concrete Implementor: tạo các phần tử SVG.
final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(double x, double y, double radius) {
        return String.format(
                Locale.ROOT,
                "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                x, y, radius);
    }

    @Override
    public String renderRectangle(
            double x, double y, double width, double height) {
        return String.format(
                Locale.ROOT,
                "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />",
                x, y, width, height);
    }
}

// Concrete Implementor: tạo mô tả hình học dạng văn bản.
final class TextRenderer implements Renderer {
    @Override
    public String renderCircle(double x, double y, double radius) {
        return String.format(
                Locale.ROOT,
                "Circle(center=(%.1f, %.1f), radius=%.1f)",
                x, y, radius);
    }

    @Override
    public String renderRectangle(
            double x, double y, double width, double height) {
        return String.format(
                Locale.ROOT,
                "Rectangle(origin=(%.1f, %.1f), size=%.1f x %.1f)",
                x, y, width, height);
    }
}

// Abstraction: biểu diễn một hình và giữ Renderer.
abstract class Shape {
    protected final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public abstract String draw();
}

// Refined Abstraction: hình tròn.
final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer.renderCircle(x, y, radius);
    }
}

// Refined Abstraction: hình chữ nhật.
final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(
            Renderer renderer,
            double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "width and height must be positive");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer.renderRectangle(x, y, width, height);
    }
}

public class ShapesAndRenderersDemo {
    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer text = new TextRenderer();

        Shape svgCircle = new Circle(svg, 10, 20, 5);
        Shape textCircle = new Circle(text, 10, 20, 5);
        Shape svgRectangle = new Rectangle(svg, 0, 0, 30, 15);
        Shape textRectangle = new Rectangle(text, 0, 0, 30, 15);

        System.out.println(svgCircle.draw());
        System.out.println(textCircle.draw());
        System.out.println(svgRectangle.draw());
        System.out.println(textRectangle.draw());
    }
}
~~~

Quan sát bốn đối tượng trong **main**:

| Đối tượng | Chiều Shape | Chiều Renderer |
|---|---|---|
| **svgCircle** | **Circle** | **SvgRenderer** |
| **textCircle** | **Circle** | **TextRenderer** |
| **svgRectangle** | **Rectangle** | **SvgRenderer** |
| **textRectangle** | **Rectangle** | **TextRenderer** |

Hai đối tượng hình tròn dùng cùng dữ liệu hình học nhưng tạo ra biểu diễn khác nhau. Tương tự, một **SvgRenderer** có thể được dùng bởi cả **Circle** và **Rectangle**. Không cần các lớp như **SvgCircle**, **TextCircle**, **SvgRectangle** hay **TextRectangle**.

## 5. Vì sao composition giúp tránh lớp kết hợp

Nếu gộp cả loại hình và công nghệ vào cùng một hệ kế thừa, mỗi tổ hợp có thể cần một lớp riêng:

| Loại hình | SVG | Văn bản |
|---|---|---|
| Hình tròn | **SvgCircle** | **TextCircle** |
| Hình chữ nhật | **SvgRectangle** | **TextRectangle** |

Với 3 loại hình và 4 renderer, cách gộp hai chiều có thể dẫn đến 3 × 4 = 12 lớp kết hợp. Khi thêm một renderer, cần xem xét lớp kết hợp cho từng hình. Khi thêm một hình, cần xem xét lớp kết hợp cho từng renderer.

Bridge giữ các biến thể trong hai hệ kiểu riêng. Nếu có 3 lớp hình và 4 renderer, ta có thể có 3 lớp hình cùng 4 lớp renderer, rồi tạo các tổ hợp bằng cách truyền renderer vào constructor của Shape. Số đối tượng được tạo có thể nhiều, nhưng số lớp phải duy trì không cần tăng theo mọi tổ hợp.

Bridge không tự động bảo đảm mọi chiều luôn hoàn toàn độc lập. Hợp đồng Renderer trong ví dụ có phương thức riêng cho từng hình. Khi thêm **Triangle**, ta có thể cần thêm **renderTriangle()** và cập nhật mọi renderer. Đây là sự phụ thuộc ở mức hợp đồng primitive. Nếu hệ thống dự kiến thêm nhiều loại hình thường xuyên, hãy cân nhắc một hợp đồng hình học trung lập hơn, chẳng hạn **renderPath(path, style)**, để các Shape chuyển hình học thành đường dẫn chung và renderer chỉ xử lý đường dẫn đó.

Hãy chọn mức trừu tượng theo nhu cầu thật. Một giao diện gồm các primitive rõ ràng dễ hiểu khi tập hình tương đối ổn định. Một mô hình **Path** tổng quát có ích khi cần mở rộng hình học độc lập với công nghệ, nhưng cũng cần định nghĩa rõ lệnh đường dẫn, đơn vị, màu sắc và quy tắc biến đổi.

## 6. Cách nhận diện Bridge trong codebase

Khi xem một hệ thống vẽ hiện có, hãy tìm các dấu hiệu sau:

1. **Một abstraction có dữ liệu hình học và API cấp cao.** Ví dụ **Shape** có **draw()**, **Circle** có bán kính, **Rectangle** có chiều rộng và chiều cao.
2. **Một hợp đồng triển khai được abstraction giữ bằng composition.** Ví dụ trường **Renderer renderer** trong **Shape**.
3. **Nhiều lớp triển khai cùng thực hiện hợp đồng đó.** Ví dụ **SvgRenderer** và **TextRenderer**.
4. **Phương thức cấp cao ủy quyền qua hợp đồng.** **Circle.draw()** gọi **renderer.renderCircle()** thay vì tự tạo thẻ SVG.
5. **Không có phụ thuộc vào lớp renderer cụ thể trong các lớp hình.** Constructor nhận **Renderer**, không tự gọi **new SvgRenderer()**.

Nếu thấy **Circle** tự tạo chuỗi SVG, **Rectangle** tự ghi lệnh canvas, hoặc mỗi lớp hình có một nhánh **if/else** để chọn công nghệ, hai chiều đang bị trộn. Có thể tách phần biểu diễn ra thành Renderer và để Shape chuyển dữ liệu hình học qua hợp đồng.

## 7. Các lỗi thiết kế thường gặp

- **Shape tự khởi tạo renderer cụ thể.** Ví dụ **new SvgRenderer()** bên trong **Circle** khiến việc thay công nghệ phải sửa lớp hình. Hãy truyền **Renderer** qua constructor hoặc một factory.
- **Renderer phụ thuộc vào lớp hình cụ thể.** Nếu **SvgRenderer** nhận **Circle** rồi đọc các trường nội bộ, nó cần biết cấu trúc của abstraction. Hãy để Shape chuyển các giá trị hình học cần thiết qua hợp đồng.
- **Đảo vai trò hai chiều.** **Circle** không phải implementor và **SvgRenderer** không phải refined abstraction. Hãy phân loại theo trách nhiệm: hình là chức năng, renderer là cách thực hiện.
- **Hợp đồng không đủ khả năng cho mọi hình.** Nếu thêm một hình mới khiến renderer phải suy đoán hoặc nhận dữ liệu thiếu, hãy xem lại API primitive hoặc mô hình hình học trung lập.
- **Dùng Bridge dù chỉ có một chiều biến thể.** Nếu ứng dụng chỉ có một hình và một cách vẽ ổn định, hai hệ phân cấp có thể là cấu trúc dư thừa.
- **Nhầm việc thay renderer với thay hình.** Thay **SvgRenderer** bằng **TextRenderer** không làm hình tròn trở thành hình chữ nhật; nó chỉ thay đổi cách biểu diễn hình tròn.

## 8. Thay renderer và mở rộng hệ thống

Trong ví dụ, renderer được truyền vào constructor nên có thể chọn cách biểu diễn ngay khi tạo hình:

~~~java
Shape circleAsSvg = new Circle(new SvgRenderer(), 5, 5, 3);
Shape circleAsText = new Circle(new TextRenderer(), 5, 5, 3);
~~~

Hai đối tượng có cùng loại hình học nhưng khác cách triển khai. Nếu muốn thay renderer trên cùng một đối tượng khi chương trình đang chạy, có thể cho **Shape** giữ một tham chiếu có thể cập nhật và cung cấp phương thức thay thế có kiểm soát. Đây là lựa chọn bổ sung; Bridge vẫn hoạt động khi renderer được cố định tại thời điểm khởi tạo.

Khi thêm **PdfRenderer**, các lớp **Circle** và **Rectangle** vẫn có thể dùng renderer mới nếu nó thực hiện đầy đủ hợp đồng. Khi thêm **Triangle**, lớp mới mở rộng **Shape** và dùng hợp đồng Renderer hiện có nếu hợp đồng đã biểu diễn đủ hình học cần thiết. Nếu chưa đủ, hãy điều chỉnh hợp đồng hoặc chuyển sang mô hình hình học trung lập như đã phân tích.

Việc tạo các tổ hợp hợp lệ nên được đặt ở factory hoặc composition root khi ứng dụng có nhiều quy tắc cấu hình. Client có thể yêu cầu một **Shape** đã được cấu hình mà không cần biết lớp triển khai cụ thể.

## 9. Tự kiểm tra

**Tình huống A:** Ứng dụng có **Circle**, **Rectangle** và **Triangle**. Mỗi hình có thể xuất thành SVG hoặc được gửi đến một backend canvas. Hai chiều biến thể là gì?

**Gợi ý:** Các loại hình là chiều abstraction; SVG và canvas là chiều implementor. **Shape** giữ tham chiếu **Renderer** và ủy quyền phần biểu diễn.

**Tình huống B:** **Circle** gọi trực tiếp **graphics.fillOval(...)**, còn **Rectangle** gọi trực tiếp **graphics.fillRect(...)**. Khi muốn thêm SVG, nhóm phải sửa tất cả lớp hình. Nên tách phần nào?

**Gợi ý:** Các lời gọi API đồ họa thuộc chiều triển khai. Đưa chúng vào hợp đồng **Renderer**; để **Circle** và **Rectangle** gửi dữ liệu hình học qua hợp đồng đó.

**Tình huống C:** Một **SvgRenderer** được dùng bởi cả **Circle** và **Rectangle**. Điều này có làm renderer phải biết đối tượng nào đang gọi nó không?

**Gợi ý:** Không nhất thiết. Shape gọi đúng thao tác của hợp đồng và truyền dữ liệu hình học. Renderer chỉ thực hiện thao tác tương ứng, không cần giữ tham chiếu ngược đến Shape.

Khi nhận diện Bridge qua ví dụ Shape và Renderer, hãy tìm hai câu trả lời riêng: **hình nào đang được mô hình hóa** và **hình được biểu diễn bằng cách nào**. Nếu các loại hình và renderer nằm trong hai hệ kiểu riêng, được nối qua một tham chiếu implementor và lời gọi ủy quyền, bạn đã tìm thấy cấu trúc cốt lõi của Bridge.
