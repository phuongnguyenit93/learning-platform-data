# Dùng generic khi ràng buộc kiểu giúp biểu diễn tính tương thích rõ ràng hơn

Trong Bridge, abstraction giữ một tham chiếu đến implementor và ủy quyền công việc qua interface. Nếu mọi implementor đều xử lý cùng một kiểu dữ liệu chung, một interface thông thường có thể đã đủ. Nhưng khi mỗi implementor chỉ hỗ trợ một nhóm dữ liệu nhất định, generic giúp biểu diễn quan hệ tương thích ngay trong chữ ký kiểu. Trình biên dịch có thể phát hiện việc ghép nhầm abstraction với backend trước khi chương trình chạy.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, generic hữu ích khi ràng buộc kiểu là một phần thực sự của hợp đồng. Ví dụ, renderer chỉ hiểu dữ liệu hình tròn không nên được truyền vào hình chữ nhật. Ta sẽ dùng **Renderer<T>** và **Shape<T>** để mô tả điều đó, đồng thời dùng wildcard có cận dưới để cho phép một renderer tổng quát hơn xử lý nhiều loại dữ liệu.

## Vấn đề khi interface không biểu diễn được kiểu dữ liệu

Giả sử một ứng dụng vẽ hình có hai abstraction: hình tròn và hình chữ nhật. Một backend chỉ biết chuyển dữ liệu hình tròn thành JSON; backend khác chỉ biết chuyển dữ liệu hình chữ nhật thành văn bản.

Nếu interface không có generic:

~~~java
interface Renderer {
    String render(Object data);
}
~~~

mọi lớp đều có thể truyền bất kỳ đối tượng nào vào **render**. Renderer hình tròn có thể nhận dữ liệu hình chữ nhật; lỗi chỉ được phát hiện khi ép kiểu hoặc xử lý dữ liệu lúc chạy. Mã client cũng không thể nhìn vào chữ ký để biết backend hỗ trợ loại dữ liệu nào.

Ta có thể dùng một interface riêng cho từng kiểu, nhưng khi số kiểu dữ liệu tăng, các interface và lớp lặp lại cũng tăng theo. Generic cho phép giữ một hợp đồng duy nhất và gắn kiểu dữ liệu được hỗ trợ vào từng tham số kiểu.

## Định nghĩa mô hình dữ liệu và hợp đồng generic

Trước hết, định nghĩa một kiểu gốc đánh dấu các mô hình hình học hợp lệ:

~~~java
interface ShapeData {
}

record CircleData(double radius) implements ShapeData {
    CircleData {
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException(
                    "Bán kính phải hữu hạn và lớn hơn 0.");
        }
    }
}

record RectangleData(double width, double height) implements ShapeData {
    RectangleData {
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException(
                    "Chiều rộng và chiều cao phải hữu hạn, lớn hơn 0.");
        }
    }
}
~~~

Interface generic đặt ràng buộc **T extends ShapeData**:

~~~java
interface Renderer<T extends ShapeData> {
    String render(T data);
}
~~~

**T** là kiểu dữ liệu mà renderer có thể nhận. Ràng buộc **extends ShapeData** bảo đảm kiểu thay thế phải thuộc nhóm mô hình hình học mà hệ thống quy định. Ví dụ, **Renderer<CircleData>** nhận dữ liệu hình tròn; **Renderer<RectangleData>** nhận dữ liệu hình chữ nhật.

## Dùng wildcard có cận dưới trong abstraction

Abstraction cũng được tham số hóa theo kiểu dữ liệu mà nó đại diện:

~~~java
import java.util.Objects;

abstract class Shape<T extends ShapeData> {
    private final Renderer<? super T> renderer;
    private final T data;

    protected Shape(Renderer<? super T> renderer, T data) {
        this.renderer = Objects.requireNonNull(renderer);
        this.data = Objects.requireNonNull(data);
    }

    public final String draw() {
        return renderer.render(data);
    }
}
~~~

Điểm đáng chú ý là **Renderer<? super T>**. Renderer nhận dữ liệu **T**, nên nó đóng vai trò **consumer** của T. Cận dưới **? super T** cho phép abstraction dùng:

- Renderer nhận đúng kiểu T, chẳng hạn **Renderer<CircleData>** cho **Shape<CircleData>**.
- Renderer nhận một kiểu cha của T, chẳng hạn **Renderer<ShapeData>** cũng có thể xử lý **CircleData**.

Wildcard này không cho phép truyền một renderer chỉ nhận kiểu con không tương thích. Ví dụ **Renderer<RectangleData>** không thể được dùng cho **Shape<CircleData>**.

Hai refined abstraction giữ mô hình dữ liệu đúng kiểu:

~~~java
final class Circle extends Shape<CircleData> {
    Circle(Renderer<? super CircleData> renderer, double radius) {
        super(renderer, new CircleData(radius));
    }
}

final class Rectangle extends Shape<RectangleData> {
    Rectangle(
            Renderer<? super RectangleData> renderer,
            double width,
            double height) {
        super(renderer, new RectangleData(width, height));
    }
}
~~~

**Circle** chỉ nhận renderer có thể xử lý **CircleData**; **Rectangle** chỉ nhận renderer có thể xử lý **RectangleData**. Quan hệ này được kiểm tra ở thời điểm biên dịch. Các lớp hình không cần biết renderer cụ thể là văn bản, JSON hay một backend khác.

## Viết concrete implementor theo từng kiểu

Một renderer chỉ xử lý hình tròn có thể triển khai **Renderer<CircleData>**:

~~~java
final class CircleTextRenderer implements Renderer<CircleData> {
    @Override
    public String render(CircleData data) {
        return "Circle(radius=" + data.radius() + ")";
    }
}
~~~

Một renderer chỉ xử lý hình chữ nhật triển khai **Renderer<RectangleData>**:

~~~java
final class RectangleTextRenderer implements Renderer<RectangleData> {
    @Override
    public String render(RectangleData data) {
        return "Rectangle(width=" + data.width()
                + ", height=" + data.height() + ")";
    }
}
~~~

Hai lớp này cùng thực hiện hợp đồng **Renderer<T>**, nhưng mỗi lớp khai báo rõ kiểu dữ liệu mà nó hỗ trợ. Abstraction gọi **render(data)** qua interface; không cần ép kiểu hoặc kiểm tra **instanceof**.

## Dùng một implementor generic để tái sử dụng cơ chế định dạng

Khi phần thực thi có thể được cung cấp bằng một hàm định dạng, ta có thể viết một concrete implementor generic dùng lại cho nhiều kiểu dữ liệu:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class FunctionRenderer<T extends ShapeData> implements Renderer<T> {
    private final Function<? super T, String> formatter;

    FunctionRenderer(Function<? super T, String> formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    @Override
    public String render(T data) {
        return formatter.apply(data);
    }
}
~~~

**FunctionRenderer<T>** thực hiện interface **Renderer<T>**. Hàm **Function<? super T, String>** cũng nhận dữ liệu T, vì vậy cận dưới cho phép truyền một hàm nhận T hoặc kiểu cha của T.

Tạo các renderer cho văn bản và JSON:

~~~java
Renderer<CircleData> circleText = new FunctionRenderer<>(
        data -> "Circle(radius=" + data.radius() + ")");

Renderer<RectangleData> rectangleText = new FunctionRenderer<>(
        data -> "Rectangle(" + data.width() + " x "
                + data.height() + ")");

Renderer<CircleData> circleJson = new FunctionRenderer<>(
        data -> "{\"shape\":\"circle\",\"radius\":"
                + data.radius() + "}");

Renderer<RectangleData> rectangleJson = new FunctionRenderer<>(
        data -> "{\"shape\":\"rectangle\",\"width\":"
                + data.width() + ",\"height\":" + data.height() + "}");
~~~

Đây là cùng một lớp implementor generic được cấu hình bằng các hàm khác nhau. Kiểu tham số vẫn được giữ rõ ràng: **circleJson** là **Renderer<CircleData>**, còn **rectangleJson** là **Renderer<RectangleData>**.

## Ghép nhiều tổ hợp mà không ép kiểu

Composition root tạo các abstraction với renderer tương thích:

~~~java
import java.util.List;

public class GenericBridgeDemo {
    public static void main(String[] args) {
        Renderer<CircleData> circleText = new FunctionRenderer<>(
                data -> "Circle(radius=" + data.radius() + ")");
        Renderer<RectangleData> rectangleText = new FunctionRenderer<>(
                data -> "Rectangle(" + data.width() + " x "
                        + data.height() + ")");
        Renderer<CircleData> circleJson = new FunctionRenderer<>(
                data -> "{\"shape\":\"circle\",\"radius\":"
                        + data.radius() + "}");
        Renderer<RectangleData> rectangleJson = new FunctionRenderer<>(
                data -> "{\"shape\":\"rectangle\",\"width\":"
                        + data.width() + ",\"height\":" + data.height() + "}");

        List<Shape<?>> shapes = List.of(
                new Circle(circleText, 5.0),
                new Circle(circleJson, 3.0),
                new Rectangle(rectangleText, 4.0, 2.0),
                new Rectangle(rectangleJson, 6.0, 3.0));

        for (Shape<?> shape : shapes) {
            System.out.println(shape.draw());
        }
    }
}
~~~

**Shape<?>** cho phép danh sách chứa các hình có tham số kiểu khác nhau. Client chỉ gọi **draw()**, phương thức không cần biết kiểu dữ liệu cụ thể bên trong từng phần tử. Kiểu an toàn vẫn được giữ ở constructor và trong từng đối tượng hình.

Kết quả dự kiến:

~~~text
Circle(radius=5.0)
{"shape":"circle","radius":3.0}
Rectangle(4.0 x 2.0)
{"shape":"rectangle","width":6.0,"height":3.0}
~~~

## Chia sẻ renderer tổng quát cho nhiều kiểu dữ liệu

Vì **CircleData** và **RectangleData** cùng triển khai **ShapeData**, một renderer nhận kiểu cha **ShapeData** có thể xử lý cả hai. Nhờ wildcard **? super T**, abstraction của từng loại hình đều có thể nhận renderer này:

~~~java
Renderer<ShapeData> summaryRenderer = new FunctionRenderer<>(
        data -> "Model=" + data.getClass().getSimpleName());

Shape<?> circleSummary = new Circle(summaryRenderer, 5.0);
Shape<?> rectangleSummary = new Rectangle(summaryRenderer, 4.0, 2.0);

System.out.println(circleSummary.draw());
System.out.println(rectangleSummary.draw());
~~~

Kết quả:

~~~text
Model=CircleData
Model=RectangleData
~~~

Renderer tổng quát phải thật sự có khả năng xử lý mọi kiểu dữ liệu mà nó nhận. Nếu một backend chỉ hỗ trợ hình tròn, hãy khai báo **Renderer<CircleData>** thay vì khai báo rộng thành **Renderer<ShapeData>** rồi ném lỗi khi nhận hình chữ nhật. Chữ ký kiểu cần phản ánh đúng hợp đồng thực tế.

## Hiểu tính bất biến của generic và lỗi ghép sai

Trong Java, generic là bất biến (invariant). Dù **CircleData** là một **ShapeData**, **Renderer<CircleData>** không phải subtype của **Renderer<ShapeData>**. Điều này ngăn việc dùng một renderer chỉ nhận hình tròn ở nơi có thể yêu cầu nó nhận mọi loại hình.

Đoạn mã sau không biên dịch:

~~~java
Renderer<RectangleData> rectangleOnly = new RectangleTextRenderer();

// Lỗi biên dịch: renderer này không thể nhận CircleData.
Circle invalid = new Circle(rectangleOnly, 5.0);
~~~

Trình biên dịch từ chối lời gọi constructor vì **Renderer<RectangleData>** không phù hợp với **Renderer<? super CircleData>**. Lỗi được phát hiện trước khi ứng dụng chạy, không cần đợi đến lúc renderer ép kiểu dữ liệu.

Nếu dùng wildcard **? extends T** cho một renderer nhận dữ liệu, hợp đồng sẽ không phù hợp. Một **Renderer<? extends ShapeData>** có thể là renderer chỉ nhận **CircleData**; abstraction không thể an toàn gọi **render** với một **RectangleData**. Với đối tượng nhận dữ liệu, cận dưới **? super T** mới biểu diễn đúng khả năng tương thích.

## Khi nào nên dùng ? extends và ? super?

Quy tắc PECS (Producer Extends, Consumer Super) giúp chọn wildcard:

| Trường hợp | Kiểu phù hợp | Lý do |
|---|---|---|
| Renderer nhận dữ liệu hình để xử lý | **Renderer<? super CircleData>** | Renderer là consumer của **CircleData**. |
| Client chỉ đọc danh sách các shape từ nguồn | **List<? extends Shape<?>>** | Danh sách là producer các đối tượng shape để client đọc. |
| Một hàm nhận dữ liệu hình tròn hoặc kiểu cha của nó | **Function<? super CircleData, String>** | Hàm tiêu thụ **CircleData**. |

Không nên thêm wildcard chỉ để làm chữ ký trông linh hoạt. Hãy chọn wildcard theo hướng dữ liệu đi qua ranh giới. Với **Renderer<T>**, phương thức **render(T data)** nhận dữ liệu, do đó **? super T** là lựa chọn tự nhiên khi abstraction cần chấp nhận renderer tổng quát hơn.

## Kiểm thử tương thích kiểu và hành vi

JUnit có thể kiểm tra các tổ hợp hợp lệ ở runtime:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GenericBridgeTest {
    @Test
    void rendererHinhTronNhanDungDuLieuHinhTron() {
        Renderer<CircleData> renderer = new FunctionRenderer<>(
                data -> "radius=" + data.radius());

        Shape<?> circle = new Circle(renderer, 4.0);

        assertEquals("radius=4.0", circle.draw());
    }

    @Test
    void rendererNhanKieuChaCoTheDungChoNhieuHinh() {
        Renderer<ShapeData> renderer = new FunctionRenderer<>(
                data -> data.getClass().getSimpleName());

        Shape<?> circle = new Circle(renderer, 4.0);
        Shape<?> rectangle = new Rectangle(renderer, 2.0, 3.0);

        assertEquals("CircleData", circle.draw());
        assertEquals("RectangleData", rectangle.draw());
    }

    @Test
    void rendererJsonVanDuocGhepVoiDungLoaiHinh() {
        Renderer<CircleData> circleJson = new FunctionRenderer<>(
                data -> "{\"radius\":" + data.radius() + "}");

        assertEquals(
                "{\"radius\":2.5}",
                new Circle(circleJson, 2.5).draw());
    }
}
~~~

Kiểm thử runtime xác nhận kết quả của những tổ hợp hợp lệ. Trường hợp ghép sai kiểu được bảo vệ bởi trình biên dịch và có thể được minh họa bằng một ví dụ không biên dịch; không nên đưa dòng mã sai đó vào bộ test thông thường vì nó sẽ khiến cả test source không biên dịch.

Khi cần kiểm tra một thư viện API generic, có thể thêm compile-testing hoặc kiểm tra biên dịch trong build riêng. Với ứng dụng thông thường, giữ kiểu tham số rõ ràng và bật cảnh báo compiler cho raw type/unchecked conversion thường đã giúp phát hiện phần lớn lỗi.

Các ví dụ dùng **record**, vì vậy cần JDK 16 trở lên; dùng JDK 17 trở lên là lựa chọn phù hợp cho dự án mới. Có thể đặt các kiểu trong cùng package ở các file riêng như **ShapeData.java**, **CircleData.java**, **RectangleData.java**, **Renderer.java**, **Shape.java**, **Circle.java**, **Rectangle.java**, **FunctionRenderer.java** và **GenericBridgeDemo.java**. Mỗi import thuộc file chứa kiểu tương ứng; nếu gộp ví dụ vào một file, gom import lên đầu và chỉ khai báo một lần. Đặt **GenericBridgeTest** trong test source root riêng và thêm JUnit 5 vào test classpath. Ví dụ ghép sai kiểu ở phần trên chỉ dùng để minh họa lỗi biên dịch, không đưa vào source set chạy được.

## Những trường hợp generic không cần thiết

Generic không phải lúc nào cũng làm Bridge tốt hơn. Nếu tất cả renderer đều nhận cùng một mô hình trung gian tổng quát và có thể xử lý mọi biến thể theo hợp đồng, một interface không tham số hóa hoặc **Renderer<ShapeData>** có thể đơn giản hơn.

Nên dùng generic khi:

- Mỗi implementor chỉ nhận một kiểu dữ liệu hoặc một họ kiểu cụ thể.
- Ghép sai loại abstraction/implementation là lỗi có thể xảy ra và cần bị chặn lúc biên dịch.
- API cần cho phép renderer nhận kiểu dữ liệu cụ thể hoặc một kiểu cha của dữ liệu đó.
- Có thể dùng lại một implementor generic mà không mất thông tin kiểu.

Không nên thêm generic khi:

- Tất cả implementation có cùng hợp đồng dữ liệu và không có ràng buộc tương thích riêng.
- Kiểu tham số không được dùng để kiểm soát hành vi hay mối quan hệ giữa các đối tượng.
- Chữ ký generic quá phức tạp khiến người dùng API khó hiểu hơn lợi ích mà nó mang lại.

Generic cũng không xác minh ngữ nghĩa. **Renderer<CircleData>** có thể biên dịch nhưng vẫn tạo JSON sai, bỏ qua bán kính hoặc định dạng không đúng. Contract test vẫn cần xác minh hành vi, định dạng và lỗi của từng concrete implementor.

## Những lỗi thường gặp khi thiết kế Bridge generic

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng **Object** thay cho kiểu dữ liệu cụ thể | Mất kiểm tra tương thích ở compile time. | Dùng **Renderer<T>** với ràng buộc kiểu phù hợp. |
| Dùng raw type như **Renderer** | Bỏ qua kiểm tra generic và có thể phát sinh cảnh báo hoặc lỗi ép kiểu lúc chạy. | Giữ đầy đủ tham số kiểu ở field, constructor và biến cục bộ. |
| Dùng **? extends T** cho renderer nhận T | Không thể gọi an toàn phương thức nhận dữ liệu. | Dùng **? super T** cho consumer. |
| Khai báo renderer tổng quát hơn khả năng thật | Chữ ký cho phép dữ liệu mà backend không hỗ trợ. | Chỉ dùng kiểu cha khi implementation thực sự xử lý mọi subtype liên quan. |
| Tạo quá nhiều tham số kiểu không cần thiết | API khó đọc và khó bảo trì. | Chỉ tham số hóa các quan hệ kiểu có ý nghĩa. |
| Cho rằng generic bảo đảm đầu ra đúng | Mã biên dịch nhưng hành vi vẫn có thể sai. | Kết hợp kiểm tra kiểu với contract test. |

## Checklist trước khi thêm generic vào Bridge

Trước khi thay interface thường bằng generic, hãy xác nhận:

1. Kiểu dữ liệu nào đi từ abstraction sang implementor?
2. Mỗi implementor hỗ trợ kiểu cụ thể hay hỗ trợ cả một kiểu cha?
3. Ràng buộc **T extends ...** có giới hạn kiểu thay thế đúng với miền dữ liệu không?
4. Renderer là consumer của dữ liệu hay producer của kết quả?
5. Wildcard **? super T** hoặc **? extends T** có phản ánh đúng hướng dữ liệu không?
6. Có ví dụ ghép sai nào được trình biên dịch từ chối không?
7. Contract test có xác nhận ngữ nghĩa của từng concrete implementor không?
8. Generic có làm API rõ hơn so với một interface chung đơn giản không?

Khi quan hệ kiểu là một phần của hợp đồng, generic làm cho khả năng tương thích giữa abstraction và implementation trở nên tường minh. Bridge vẫn giữ cấu trúc composition và hai chiều biến thể độc lập; generic bổ sung một lớp bảo vệ ở compile time để ngăn các tổ hợp không hợp lệ ngay từ lúc viết mã.
