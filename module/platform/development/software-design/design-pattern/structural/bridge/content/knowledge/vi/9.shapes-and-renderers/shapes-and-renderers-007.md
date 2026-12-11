# Bổ sung renderer mới và kiểm tra các loại hình hiện có

Bridge cho phép thêm một cách hiển thị mới mà không phải sửa các lớp hình đã có. Để thấy rõ điều đó, ta xây dựng một hệ thống có hai loại hình là hình tròn và hình chữ nhật, cùng nhiều renderer có cách biểu diễn khác nhau. Sau đó thêm **JsonRenderer** và chạy lại cả hai loại hình bằng cùng API của abstraction.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, phía abstraction biểu diễn hình học và giữ một tham chiếu đến implementor **Renderer** bằng composition. Các lớp hình quyết định dữ liệu hình học cần vẽ; renderer quyết định cách biểu diễn dữ liệu đó. Khi hai chiều được tách đúng, thêm renderer mới không buộc phải sửa **Circle** hoặc **Rectangle**.

## Hai chiều biến thể trong ví dụ

Ta có hai trục thay đổi độc lập:

| Chiều | Vai trò Bridge | Các lớp |
|---|---|---|
| Loại hình | Abstraction / Refined Abstraction | **Shape**, **Circle**, **Rectangle** |
| Cách hiển thị | Implementor / Concrete Implementor | **Renderer**, **TextRenderer**, **SvgRenderer**, **JsonRenderer** |

**Shape** cung cấp API chung **draw()**. Mỗi hình giữ một **Renderer** và ủy quyền phần chuyển dữ liệu thành đầu ra. **Circle** biết bán kính; **Rectangle** biết chiều rộng và chiều cao. Chúng không cần biết kết quả sẽ là văn bản, SVG hay JSON.

Sơ đồ lớp:

~~~mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() String
    }
    class Circle {
        -double radius
        +draw() String
    }
    class Rectangle {
        -double width
        -double height
        +draw() String
    }
    class Renderer {
        <<interface>>
        +renderCircle(radius) String
        +renderRectangle(width, height) String
    }
    class TextRenderer
    class SvgRenderer
    class JsonRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer : composition
    Renderer <|.. TextRenderer
    Renderer <|.. SvgRenderer
    Renderer <|.. JsonRenderer
~~~

**Renderer** là hợp đồng của chiều implementation. Trong ví dụ, hợp đồng có một thao tác cho từng loại hình hiện tại. Mỗi concrete renderer phải cung cấp cách biểu diễn cho cả hình tròn và hình chữ nhật.

## Định nghĩa abstraction và implementor

Interface **Renderer** mô tả những thao tác mà một renderer cần thực hiện:

~~~java
interface Renderer {
    String renderCircle(double radius);
    String renderRectangle(double width, double height);
}
~~~

Lớp trừu tượng **Shape** giữ tham chiếu đến interface. Constructor yêu cầu một renderer hợp lệ và cung cấp điểm truy cập có kiểm soát cho các lớp con:

~~~java
import java.util.Objects;

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}
~~~

Hai refined abstraction giữ dữ liệu hình học và gọi đúng thao tác trên renderer:

~~~java
final class Circle extends Shape {
    private final double radius;

    Circle(Renderer renderer, double radius) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException(
                    "Bán kính phải là số hữu hạn và lớn hơn 0.");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}

final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double width, double height) {
        super(renderer);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException(
                    "Chiều rộng và chiều cao phải hữu hạn, lớn hơn 0.");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().renderRectangle(width, height);
    }
}
~~~

Việc kiểm tra kích thước nằm ở abstraction vì đó là bất biến hình học, không phụ thuộc định dạng đầu ra. Renderer nhận dữ liệu đã hợp lệ và tập trung vào cách biểu diễn.

## Các renderer đã có

Giả sử hệ thống đã có renderer văn bản và SVG. **TextRenderer** tạo chuỗi dễ đọc trong log hoặc terminal:

~~~java
import java.util.Locale;

final class TextRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        return String.format(
                Locale.ROOT, "Circle(radius=%.1f)", radius);
    }

    @Override
    public String renderRectangle(double width, double height) {
        return String.format(
                Locale.ROOT,
                "Rectangle(width=%.1f, height=%.1f)",
                width, height);
    }
}
~~~

**SvgRenderer** chuyển dữ liệu thành các phần tử SVG:

~~~java
import java.util.Locale;

final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        double diameter = radius * 2;
        return String.format(
                Locale.ROOT,
                "<svg viewBox=\"0 0 %.1f %.1f\">"
                + "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\"/>"
                + "</svg>",
                diameter, diameter, radius, radius, radius);
    }

    @Override
    public String renderRectangle(double width, double height) {
        return String.format(
                Locale.ROOT,
                "<svg viewBox=\"0 0 %.1f %.1f\">"
                + "<rect x=\"0\" y=\"0\" width=\"%.1f\" height=\"%.1f\"/>"
                + "</svg>",
                width, height, width, height);
    }
}
~~~

Hai renderer cùng tuân thủ **Renderer**, nhưng tạo ra hai định dạng khác nhau. Các lớp hình không cần thay đổi khi ứng dụng chọn một renderer khác.

## Thêm JsonRenderer

Giả sử yêu cầu mới là xuất dữ liệu hình học thành JSON để gửi qua API hoặc lưu thành dữ liệu trao đổi. Ta chỉ cần thêm một concrete implementor mới:

~~~java
final class JsonRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        return "{\"shape\":\"circle\",\"radius\":"
                + Double.toString(radius) + "}";
    }

    @Override
    public String renderRectangle(double width, double height) {
        return "{\"shape\":\"rectangle\",\"width\":"
                + Double.toString(width)
                + ",\"height\":" + Double.toString(height) + "}";
    }
}
~~~

**JsonRenderer** thực hiện cùng hợp đồng mà **TextRenderer** và **SvgRenderer** đang dùng. **Circle** và **Rectangle** không cần import, khởi tạo hoặc kiểm tra **JsonRenderer**. Chúng tiếp tục gọi **Renderer.renderCircle(...)** hoặc **Renderer.renderRectangle(...)**.

Trong ví dụ, dữ liệu đầu ra chỉ gồm số và tên loại hình cố định nên không cần xử lý escaping chuỗi tùy ý. Nếu sau này JSON chứa nhãn do người dùng nhập, hãy dùng thư viện JSON để mã hóa giá trị đúng cách thay vì nối chuỗi thủ công.

## Chạy cùng các loại hình với từng renderer

Điểm lắp ráp (composition root) tạo các renderer cụ thể và ghép chúng với các hình. Một hàm client nhận interface **Renderer**, sau đó tạo cả hai loại hình và gọi API chung **draw()**:

~~~java
import java.util.List;

public class ShapesBridgeDemo {
    public static void main(String[] args) {
        List<Renderer> renderers = List.of(
                new TextRenderer(),
                new SvgRenderer(),
                new JsonRenderer());

        for (Renderer renderer : renderers) {
            chayVoiRenderer(renderer);
        }
    }

    private static void chayVoiRenderer(Renderer renderer) {
        System.out.println();
        System.out.println("Renderer: "
                + renderer.getClass().getSimpleName());

        List<Shape> shapes = List.of(
                new Circle(renderer, 5.0),
                new Rectangle(renderer, 4.0, 3.0));

        for (Shape shape : shapes) {
            System.out.println(shape.draw());
        }
    }
}
~~~

Mỗi đối tượng hình giữ cùng renderer được truyền vào constructor. Hàm **chayVoiRenderer** chỉ phụ thuộc vào interface **Renderer** và abstraction **Shape**; nó không có nhánh **if** theo loại renderer hoặc loại hình. Vòng lặp gọi **draw()** trên mọi **Shape**, còn dynamic dispatch chọn phương thức của **Circle** hoặc **Rectangle**, sau đó renderer cụ thể tạo đầu ra.

Các khối mã Java ở trên là những phần của cùng một package và có thể đặt trong các file nguồn riêng như **Renderer.java**, **Shape.java**, **Circle.java**, **Rectangle.java**, **TextRenderer.java**, **SvgRenderer.java**, **JsonRenderer.java** và **ShapesBridgeDemo.java**. Mỗi khối có import ở đầu file tương ứng; khi gộp vào một file, gom các import lên đầu file và chỉ khai báo một lần. Lớp **ShapesBridgeDemo** là lớp public nên tên file chạy chính phải là **ShapesBridgeDemo.java**.

## Kết quả chạy dự kiến

Với bán kính hình tròn là **5.0**, hình chữ nhật có chiều rộng **4.0** và chiều cao **3.0**, đầu ra có dạng:

~~~text
Renderer: TextRenderer
Circle(radius=5.0)
Rectangle(width=4.0, height=3.0)

Renderer: SvgRenderer
<svg viewBox="0 0 10.0 10.0"><circle cx="5.0" cy="5.0" r="5.0"/></svg>
<svg viewBox="0 0 4.0 3.0"><rect x="0" y="0" width="4.0" height="3.0"/></svg>

Renderer: JsonRenderer
{"shape":"circle","radius":5.0}
{"shape":"rectangle","width":4.0,"height":3.0}
~~~

Đầu ra cho thấy hai loại hình đều chạy được với ba renderer. Khi thêm **JsonRenderer**, mã của **Circle**, **Rectangle** và **Shape** vẫn giữ nguyên. Phần cần bổ sung chỉ là lớp renderer mới và cấu hình đăng ký nó ở composition root.

## Kiểm tra hồi quy cho mọi tổ hợp

Thêm một renderer mới cần xác minh hai điều: renderer mới hỗ trợ mọi loại hình hiện có, và renderer cũ vẫn tạo kết quả như trước. Có thể dùng JUnit 5 để kiểm tra hợp đồng chung:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ShapeRendererContractTest {
    private List<Renderer> allRenderers() {
        return List.of(
                new TextRenderer(),
                new SvgRenderer(),
                new JsonRenderer());
    }

    @Test
    void moiRendererDeVeDuocTatCaLoaiHinhHienCo() {
        for (Renderer renderer : allRenderers()) {
            Shape circle = new Circle(renderer, 5.0);
            Shape rectangle = new Rectangle(renderer, 4.0, 3.0);

            assertNotNull(circle.draw());
            assertFalse(circle.draw().isBlank());
            assertNotNull(rectangle.draw());
            assertFalse(rectangle.draw().isBlank());
        }
    }

    @Test
    void jsonRendererTraVeDuLieuDungChoHaiLoaiHinh() {
        Renderer renderer = new JsonRenderer();

        assertEquals(
                "{\"shape\":\"circle\",\"radius\":5.0}",
                new Circle(renderer, 5.0).draw());
        assertEquals(
                "{\"shape\":\"rectangle\",\"width\":4.0,\"height\":3.0}",
                new Rectangle(renderer, 4.0, 3.0).draw());
    }

    @Test
    void rendererSvgCuVanVeDungPhanTu() {
        Renderer renderer = new SvgRenderer();

        assertTrue(new Circle(renderer, 5.0).draw().contains("<circle"));
        assertTrue(new Rectangle(renderer, 4.0, 3.0)
                .draw().contains("<rect"));
    }

    @Test
    void rendererVanBanCuVanTraVeMoTaHinh() {
        Renderer renderer = new TextRenderer();

        assertEquals(
                "Circle(radius=5.0)",
                new Circle(renderer, 5.0).draw());
        assertEquals(
                "Rectangle(width=4.0, height=3.0)",
                new Rectangle(renderer, 4.0, 3.0).draw());
    }
}
~~~

Kiểm thử đầu tiên là contract test: mọi renderer phải xử lý được mọi loại hình đang có và trả về kết quả không rỗng. Các kiểm thử còn lại xác nhận định dạng cụ thể của JSON và bảo vệ hành vi đã tồn tại của SVG, văn bản. Nếu renderer mới không hỗ trợ một thao tác trong hợp đồng, lỗi sẽ xuất hiện ngay ở contract test thay vì chỉ lộ ra trong một cấu hình ít được sử dụng.

Nên mở rộng ma trận kiểm thử khi thêm loại hình hoặc renderer. Với **n** loại hình và **m** renderer, có **n × m** tổ hợp cần được xem xét. Không nhất thiết mọi tổ hợp đều cần một integration test riêng, nhưng mọi cặp abstraction/implementor phải có ít nhất một kiểm tra hợp đồng phù hợp.

## Nếu thêm loại hình mới thì sao?

Trong hợp đồng hiện tại, **Renderer** có phương thức riêng cho hình tròn và hình chữ nhật. Nếu bổ sung **Triangle**, ta cần quyết định cách mở rộng hợp đồng. Một lựa chọn trực tiếp là thêm **renderTriangle(...)** vào **Renderer**, rồi cập nhật tất cả concrete renderer để thực hiện thao tác mới. Điều đó cho thấy Bridge tách hai chiều thay đổi nhưng không làm biến mất quan hệ giữa hợp đồng và các implementor: thay đổi hợp đồng vẫn cần được triển khai ở mọi lớp cụ thể.

Nếu dự kiến có nhiều loại hình tùy ý, có thể thiết kế implementor ở mức primitive tổng quát hơn, chẳng hạn **drawPath(...)** hoặc nhận một mô hình hình học trung gian. Khi đó cần cân nhắc độ phức tạp của mô hình trung gian, khả năng biểu diễn của từng renderer và việc kiểm tra dữ liệu. Không nên làm interface tổng quát quá sớm nếu hệ thống chỉ có vài loại hình ổn định.

## Những lỗi thường gặp khi bổ sung renderer

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Thêm nhánh **if (renderer instanceof JsonRenderer)** vào **Circle** | Abstraction biết concrete implementor và phải sửa khi có renderer mới. | Gọi thao tác qua interface **Renderer**. |
| Để **JsonRenderer** nhận trực tiếp **Circle** và **Rectangle** | Implementation phụ thuộc ngược vào các refined abstraction. | Cho renderer nhận dữ liệu hình học qua hợp đồng đã định nghĩa. |
| Chỉ kiểm tra hình tròn với renderer mới | Có thể bỏ sót thao tác hình chữ nhật chưa được triển khai đúng. | Chạy contract test trên toàn bộ loại hình hiện có. |
| Chỉ kiểm tra renderer mới, bỏ qua renderer cũ | Thay đổi hợp đồng hoặc cấu hình có thể làm hỏng đầu ra cũ. | Giữ kiểm thử hồi quy cho các concrete renderer hiện tại. |
| Trộn kiểm tra kích thước vào từng renderer | Các renderer có thể chấp nhận dữ liệu khác nhau. | Đặt bất biến hình học ở abstraction hoặc kiểu dữ liệu hình học. |
| Đưa logic định dạng vào **Shape.draw()** | Mỗi hình phải biết mọi định dạng đầu ra. | Để **Shape** ủy quyền phần biểu diễn cho renderer. |

## Các bước bổ sung renderer trong dự án

Khi thêm một cách hiển thị mới, có thể làm theo trình tự:

1. Đọc interface **Renderer** và xác định toàn bộ thao tác mà implementor phải hỗ trợ.
2. Tạo lớp concrete renderer mới và triển khai mọi phương thức của hợp đồng.
3. Chuyển dữ liệu hình học sang định dạng mới; giữ nguyên ý nghĩa và đơn vị đo của dữ liệu.
4. Đăng ký renderer tại composition root hoặc factory.
5. Chạy contract test cho mọi loại hình với renderer mới.
6. Chạy kiểm thử hồi quy cho các renderer hiện có.
7. Xem lại client để bảo đảm không xuất hiện nhánh theo tên lớp renderer.

Ví dụ này minh họa việc thêm renderer mà không sửa các lớp hình. Nếu hợp đồng **Renderer** đã ổn định và các concrete implementor tuân thủ cùng ngữ nghĩa, phía abstraction có thể tiếp tục phát triển độc lập. Đó là lợi ích cốt lõi của Bridge khi hệ thống cần nhiều loại hình và nhiều cách hiển thị.

Với ví dụ dùng **List.of** và **String.isBlank** trong phần kiểm thử, sử dụng JDK 11 trở lên. Đặt file kiểm thử trong test source root riêng. Để biên dịch demo không kèm JUnit, chạy **javac Renderer.java Shape.java Circle.java Rectangle.java TextRenderer.java SvgRenderer.java JsonRenderer.java ShapesBridgeDemo.java**, sau đó chạy **java ShapesBridgeDemo**. Để chạy contract test, thêm JUnit 5 vào test classpath của dự án.
