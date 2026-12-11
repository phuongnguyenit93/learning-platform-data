# Implementor: khai báo các thao tác phục vụ phía abstraction

Trong Bridge, **Implementor** là hợp đồng mô tả những thao tác nền tảng mà phía **Abstraction** cần sử dụng. Hợp đồng này tạo ranh giới giữa chức năng cấp cao và cách chức năng đó được thực hiện. Các lớp **ConcreteImplementor** cung cấp cách thực hiện cụ thể, còn abstraction chỉ gọi những thao tác đã được khai báo trong hợp đồng.

Điểm quan trọng khi thiết kế Implementor là chọn đúng mức thao tác. Các thao tác cần đủ để abstraction hoàn thành trách nhiệm của nó, nhưng không nên để hợp đồng phụ thuộc vào một lớp abstraction cụ thể hoặc làm lộ chi tiết nội bộ của một nền tảng.

## 1. Implementor giữ vai trò gì?

Một Bridge có hai phía thay đổi độc lập:

- Abstraction cung cấp hành vi mà client yêu cầu. Nó quyết định *cần làm gì* ở mức nghiệp vụ hoặc chức năng.
- Implementor khai báo các thao tác nền tảng để abstraction thực hiện hành vi đó. Nó xác định *có thể yêu cầu phía triển khai làm những gì*.
- ConcreteImplementor hiện thực các thao tác ấy theo một công nghệ, thiết bị hoặc môi trường cụ thể.

Abstraction giữ tham chiếu đến Implementor thông qua hợp đồng. Vì vậy, nó không cần biết đối tượng phía sau là SVG renderer, bộ vẽ trên màn hình, thiết bị vật lý hay một bản ghi phục vụ kiểm thử.

Ví dụ, một hệ thống vẽ có các hình như hình chữ nhật và hình tam giác. Client yêu cầu `draw()` trên một hình. Hình chữ nhật biết cách chia hình học của nó thành bốn cạnh; hình tam giác biết cách chia thành ba cạnh. Cả hai chỉ cần một thao tác nền tảng là vẽ một đoạn thẳng. Hợp đồng `DrawingApi` có thể khai báo `drawLine(...)`, còn từng renderer quyết định cách biến đoạn thẳng thành đầu ra phù hợp.

Trong ví dụ này:

- `Shape` là Abstraction.
- `Rectangle` và `Triangle` là các biến thể của phía abstraction.
- `DrawingApi` là Implementor.
- `SvgDrawingApi` và `TraceDrawingApi` là các ConcreteImplementor.

## 2. Chọn thao tác nào đưa vào Implementor?

Hãy bắt đầu từ các hành vi cấp cao mà abstraction phải cung cấp, sau đó xác định những thao tác nền tảng tối thiểu để thực hiện chúng.

Một cách làm có thể áp dụng:

1. Liệt kê các hành vi client gọi trên abstraction, ví dụ `draw()` hoặc `resize()`.
2. Phân tích mỗi hành vi cần những thao tác nền tảng nào từ phía triển khai.
3. Tìm phần thao tác chung có thể phục vụ nhiều biến thể abstraction.
4. Đặt các thao tác chung đó vào hợp đồng Implementor, với tham số và kết quả đủ rõ để mọi ConcreteImplementor có thể thực hiện.
5. Kiểm tra xem abstraction có thể dùng hợp đồng mà không cần kiểm tra lớp cụ thể hay không.

Không nhất thiết mỗi phương thức của abstraction phải có một phương thức tương ứng trong Implementor. Một hành vi cấp cao có thể được tạo thành từ nhiều thao tác nền tảng. Ngược lại, một thao tác nền tảng có thể phục vụ nhiều hành vi cấp cao.

Trong ví dụ vẽ hình, nếu Implementor khai báo `drawRectangle(...)` và `drawTriangle(...)`, các lớp triển khai phải biết khái niệm hình chữ nhật và hình tam giác. Khi thêm loại hình mới, ta có thể phải sửa mọi renderer. Hợp đồng khi đó đã mang kiến thức của phía abstraction sang phía implementation.

Nếu hợp đồng chỉ khai báo `drawLine(...)`, mỗi hình tự quyết định cần những đoạn thẳng nào. Renderer chỉ cần biết cách vẽ một đoạn thẳng. Cách thiết kế này giữ ranh giới rõ hơn và cho phép thêm loại hình mới mà không buộc renderer hiểu loại hình đó.

Tuy vậy, không phải lúc nào thao tác càng nhỏ càng tốt. Nếu một nền tảng chỉ có thể thực hiện một lệnh nguyên khối, hoặc thao tác nguyên khối là đơn vị ổn định của miền bài toán, hợp đồng có thể khai báo thao tác ở mức cao hơn. Hãy chọn mức trừu tượng dựa trên những gì các phía thực sự cần chia sẻ.

## 3. Hợp đồng cần mô tả cả ngữ nghĩa

Chữ ký phương thức cho biết tên thao tác, tham số và kiểu trả về. Nó chưa mô tả đầy đủ cách mọi ConcreteImplementor phải hành xử. Một hợp đồng tốt cần làm rõ ngữ nghĩa để abstraction có thể dựa vào cùng một kỳ vọng dù implementation được thay đổi.

Khi thiết kế từng thao tác, hãy xác định:

| Thành phần hợp đồng | Điều cần làm rõ |
|---|---|
| Tên và mục đích | Thao tác thực hiện việc gì, ở mức nào? |
| Tham số | Đơn vị đo, miền giá trị, hệ tọa độ và giá trị biên là gì? |
| Kết quả | Trả về dữ liệu gì, hay chỉ tạo tác động? |
| Thứ tự | Có phải giữ thứ tự các lời gọi liên tiếp không? |
| Lỗi | Trường hợp nào có thể thất bại và lỗi được báo bằng cách nào? |
| Tài nguyên | Ai tạo, sử dụng và giải phóng tài nguyên? |
| Thực thi | Thao tác đồng bộ hay bất đồng bộ; có yêu cầu về luồng gọi không? |

Không phải hợp đồng nào cũng cần quy định tất cả các mục trên. Hãy ghi rõ những điều ảnh hưởng đến cách abstraction sử dụng thao tác và những điều mà mọi ConcreteImplementor phải tuân theo.

Với `DrawingApi.drawLine(x1, y1, x2, y2)`, ví dụ có thể quy định tọa độ dùng cùng một hệ tọa độ logic, trục X tăng về bên phải, trục Y tăng xuống dưới, mỗi lời gọi biểu diễn một đoạn thẳng và thứ tự lời gọi được giữ nguyên. Renderer SVG có thể chuyển tọa độ logic thành phần tử SVG; renderer khác có thể chuyển thành lệnh vẽ riêng. Cả hai vẫn phải tuân theo ý nghĩa chung của thao tác.

Nếu một implementation âm thầm bỏ qua lệnh lỗi trong khi implementation khác ném ngoại lệ, abstraction sẽ có hành vi khác nhau khi thay đối tượng. Vì thế, cách báo lỗi cũng là một phần của hợp đồng khi lỗi ảnh hưởng đến luồng xử lý của abstraction.

## 4. Ví dụ Java: hợp đồng vẽ một đoạn thẳng

Ví dụ dưới đây dùng một thao tác nền tảng `drawLine`. Các hình tự phân rã hình học thành những đoạn thẳng; các renderer chỉ chịu trách nhiệm biểu diễn từng đoạn thẳng theo cách riêng.

~~~java
import java.util.Locale;
import java.util.Objects;

// Implementor: hợp đồng thao tác nền tảng mà Shape cần.
interface DrawingApi {
    /**
     * Vẽ một đoạn thẳng trong hệ tọa độ logic chung.
     * Mỗi lời gọi biểu diễn một đoạn và thứ tự gọi được giữ nguyên.
     */
    void drawLine(double x1, double y1, double x2, double y2);
}

// ConcreteImplementor: chuyển đoạn thẳng thành phần tử SVG.
final class SvgDrawingApi implements DrawingApi {
    @Override
    public void drawLine(double x1, double y1, double x2, double y2) {
        System.out.printf(
                Locale.ROOT,
                "<line x1=\"%.1f\" y1=\"%.1f\" x2=\"%.1f\" y2=\"%.1f\" />%n",
                x1, y1, x2, y2
        );
    }
}

// ConcreteImplementor: ghi lại lệnh để quan sát hoặc kiểm thử.
final class TraceDrawingApi implements DrawingApi {
    @Override
    public void drawLine(double x1, double y1, double x2, double y2) {
        System.out.printf(
                Locale.ROOT,
                "drawLine (%.1f, %.1f) -> (%.1f, %.1f)%n",
                x1, y1, x2, y2
        );
    }
}

// Abstraction: giữ Implementor và cung cấp điểm ủy quyền.
abstract class Shape {
    private final DrawingApi drawingApi;

    protected Shape(DrawingApi drawingApi) {
        this.drawingApi = Objects.requireNonNull(drawingApi, "drawingApi");
    }

    protected final void drawLine(
            double x1, double y1, double x2, double y2
    ) {
        drawingApi.drawLine(x1, y1, x2, y2);
    }

    public abstract void draw();
}

// Biến thể abstraction: hình chữ nhật gồm bốn đoạn thẳng.
final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(
            DrawingApi drawingApi,
            double x, double y, double width, double height
    ) {
        super(drawingApi);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "width and height must be positive"
            );
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        double right = x + width;
        double bottom = y + height;

        drawLine(x, y, right, y);
        drawLine(right, y, right, bottom);
        drawLine(right, bottom, x, bottom);
        drawLine(x, bottom, x, y);
    }
}

// Một biến thể abstraction khác: hình tam giác gồm ba đoạn thẳng.
final class Triangle extends Shape {
    private final double x1, y1;
    private final double x2, y2;
    private final double x3, y3;

    Triangle(
            DrawingApi drawingApi,
            double x1, double y1,
            double x2, double y2,
            double x3, double y3
    ) {
        super(drawingApi);
        this.x1 = x1;
        this.y1 = y1;
        this.x2 = x2;
        this.y2 = y2;
        this.x3 = x3;
        this.y3 = y3;
    }

    @Override
    public void draw() {
        drawLine(x1, y1, x2, y2);
        drawLine(x2, y2, x3, y3);
        drawLine(x3, y3, x1, y1);
    }
}

public class BridgeImplementorDemo {
    public static void main(String[] args) {
        Shape svgRectangle =
                new Rectangle(new SvgDrawingApi(), 10, 10, 80, 40);
        Shape tracedTriangle =
                new Triangle(
                        new TraceDrawingApi(),
                        10, 10, 50, 70, 90, 10
                );

        // Có thể kết hợp cùng abstraction với implementation khác.
        Shape tracedRectangle =
                new Rectangle(new TraceDrawingApi(), 0, 0, 30, 20);
        Shape svgTriangle =
                new Triangle(
                        new SvgDrawingApi(),
                        0, 0, 20, 30, 40, 0
                );

        svgRectangle.draw();
        tracedTriangle.draw();
        tracedRectangle.draw();
        svgTriangle.draw();
    }
}
~~~

### Theo dõi lời gọi qua hợp đồng

Khi gọi `svgRectangle.draw()`, `Rectangle` tính bốn cạnh dựa trên tọa độ, chiều rộng và chiều cao. Mỗi cạnh được chuyển thành một lời gọi `drawLine(...)`. Lời gọi đi qua trường `drawingApi` của `Shape` và đến `SvgDrawingApi`, nơi các tọa độ được chuyển thành phần tử SVG.

Khi gọi `tracedTriangle.draw()`, `Triangle` tính ba cạnh và gửi ba lời gọi đến cùng hợp đồng `DrawingApi`. Đối tượng nhận lời gọi lần này là `TraceDrawingApi`, nên đầu ra là các dòng ghi vết. `Triangle` không cần thay đổi để làm việc với renderer này.

| Thành phần | Vai trò | Điều nó cần biết |
|---|---|---|
| `Shape` | Abstraction | Có một `DrawingApi` để ủy quyền thao tác |
| `Rectangle`, `Triangle` | Biến thể abstraction | Cách phân rã hình học thành các đoạn thẳng |
| `DrawingApi` | Implementor | Ý nghĩa và chữ ký của thao tác `drawLine` |
| `SvgDrawingApi` | ConcreteImplementor | Cách biểu diễn đoạn thẳng thành SVG |
| `TraceDrawingApi` | ConcreteImplementor | Cách ghi lại một lệnh vẽ |

Hợp đồng không khai báo `drawRectangle` hoặc `drawTriangle`, nên renderer không cần phụ thuộc vào các lớp hình. Khi bổ sung `Hexagon`, ta chỉ cần tạo biến thể abstraction mới và sử dụng các đoạn thẳng đã có trong hợp đồng. Khi bổ sung renderer mới, lớp đó chỉ cần thực hiện `DrawingApi`.

## 5. Giữ Implementor ổn định và vừa đủ

Hợp đồng Implementor là điểm phụ thuộc chung giữa abstraction và mọi concrete implementation. Thay đổi hợp đồng có thể ảnh hưởng đến tất cả lớp triển khai, vì vậy cần cân nhắc kỹ trước khi thêm hoặc đổi thao tác.

**Chỉ khai báo thao tác abstraction thực sự cần.** Một phương thức không được abstraction sử dụng có thể buộc mọi ConcreteImplementor triển khai phần việc thừa. Nếu có nhiều nhóm thao tác tùy chọn, hãy xem xét tách thành các hợp đồng nhỏ theo khả năng thay vì đưa tất cả vào một interface lớn.

**Không đưa kiểu cụ thể của một backend vào hợp đồng chung.** Nếu `DrawingApi` nhận một đối tượng `SvgElement` hoặc một lớp đồ họa chỉ có trên một thư viện nhất định, các implementation khác sẽ phải phụ thuộc vào công nghệ đó. Hãy dùng kiểu dữ liệu và khái niệm ổn định mà mọi phía có thể hiểu.

**Không che giấu một hợp đồng mơ hồ sau tham số tổng quát.** Một phương thức như `execute(Object command)` có vẻ linh hoạt, nhưng người triển khai không biết cần hỗ trợ loại lệnh nào, dữ liệu nào hợp lệ và kết quả ra sao. Nếu miền thao tác có cấu trúc rõ, hãy biểu diễn cấu trúc đó bằng phương thức hoặc kiểu dữ liệu cụ thể.

**Đừng để abstraction kiểm tra loại ConcreteImplementor.** Các nhánh `instanceof SvgDrawingApi` hoặc `instanceof TraceDrawingApi` trong `Shape` làm mất lợi ích của hợp đồng. Nếu abstraction cần một khả năng chung, hãy biểu diễn khả năng đó trong Implementor; nếu khả năng chỉ có ở một số backend, cần xem xét thiết kế hợp đồng hoặc giới hạn tính năng một cách rõ ràng.

**Giữ ngữ nghĩa nhất quán giữa các implementation.** Hai lớp cùng triển khai một interface nhưng hiểu khác nhau về đơn vị đo, thứ tự gọi hoặc lỗi sẽ khiến việc thay thế implementation không còn an toàn. Hãy mô tả các quy tắc quan trọng bằng tài liệu API và kiểm thử hợp đồng.

## 6. Kiểm tra một Implementor có được thiết kế tốt không

Trước khi hoàn tất hợp đồng, hãy xem xét các câu hỏi sau:

1. Các thao tác đã khai báo có trực tiếp phục vụ những hành vi mà abstraction cung cấp không?
2. Mức thao tác có đủ nền tảng để nhiều biến thể abstraction dùng chung không?
3. ConcreteImplementor có thể thực hiện hợp đồng mà không cần biết các lớp abstraction cụ thể không?
4. Tên, tham số, kết quả và lỗi có ngữ nghĩa thống nhất giữa các implementation không?
5. Hợp đồng có tránh phụ thuộc vào thư viện, thiết bị hoặc định dạng riêng của một backend không?
6. Khi thêm một abstraction hoặc ConcreteImplementor mới, có phải sửa những lớp không liên quan không?

Nếu câu trả lời cho thấy hợp đồng ổn định, rõ nghĩa và đủ nhỏ để phục vụ các hành vi cấp cao, nó đang làm đúng vai trò của Implementor trong Bridge. Abstraction có thể tập trung vào chức năng của mình, còn mỗi ConcreteImplementor chịu trách nhiệm chuyển các thao tác chung thành hành động phù hợp với môi trường của nó.
