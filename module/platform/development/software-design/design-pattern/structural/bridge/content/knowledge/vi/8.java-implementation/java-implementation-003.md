# Dùng composition và delegation trong thân phương thức Java

## Mục tiêu triển khai Bridge trong Java

Trong mẫu **Bridge**, abstraction giữ một tham chiếu đến interface `Implementor`. Khi client gọi một hành vi ở abstraction, phương thức của abstraction hoặc refined abstraction chuyển phần công việc thuộc nền tảng sang implementor bằng một lời gọi phương thức. Cách tổ chức đó kết hợp hai cơ chế Java quen thuộc:

- **Composition:** một đối tượng giữ tham chiếu đến đối tượng khác như một phần trong cấu trúc của nó.
- **Delegation:** một phương thức chuyển một phần hoặc toàn bộ công việc cho đối tượng được tham chiếu.

Java không có từ khóa `composition` hay `delegation`. Ta triển khai composition bằng field và constructor; triển khai delegation bằng lời gọi phương thức trên field đó. Trong Bridge, hai cơ chế này nối hai chiều biến thể mà không cần tạo lớp cho từng tổ hợp.

Ví dụ xuyên suốt bài là ứng dụng vẽ hình. Abstraction là `Shape` với các biến thể `Circle` và `Rectangle`. Implementation là `Renderer` với các cách xuất như SVG và dạng văn bản. `Circle` không tự tạo SVG hoặc định dạng văn bản; nó chuyển việc biểu diễn hình tròn cho renderer đang được kết nối.

Sau bài học, bạn có thể:

- Nhận diện composition và delegation trong mã Java của Bridge.
- Khởi tạo bridge reference qua constructor injection và bảo vệ nó bằng `private final`.
- Viết thân phương thức abstraction để kiểm tra dữ liệu, chuẩn bị tham số và delegate công việc đúng tầng.
- Kết hợp nhiều abstraction với nhiều concrete implementor mà không tạo lớp ghép cho từng cặp.
- Kiểm thử delegation và xử lý lỗi mà không phụ thuộc vào lớp triển khai cụ thể.

## Composition tạo cầu nối giữa hai chiều

Một quan hệ kế thừa thể hiện quan hệ “là một loại của”. Composition thể hiện một đối tượng có hoặc sử dụng một đối tượng khác. Trong Bridge, `Circle` là một `Shape`, còn `Shape` có một `Renderer` để biểu diễn hình.

```text
              Abstraction                      Implementor
                 Shape ------------------------ Renderer
                   ^                                ^
                   |                                |
           +-------+--------+               +-------+--------+
           |                |               |                |
         Circle         Rectangle        SvgRenderer    TextRenderer
```

Trong Java, composition thường được thể hiện bằng một field có kiểu interface:

```java
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }
}
```

Field có kiểu `Renderer`, không phải `SvgRenderer` hoặc `TextRenderer`. Vì vậy, `Shape` chỉ phụ thuộc vào hợp đồng. Constructor nhận implementation từ bên ngoài, cho phép client hoặc composition root chọn concrete implementor.

`private` giữ chi tiết kết nối bên trong abstraction. `final` bảo đảm tham chiếu không bị gán sang một đối tượng renderer khác sau khi constructor hoàn tất. `final` không làm cho đối tượng renderer bất biến; nó chỉ cố định tham chiếu mà `Shape` đang giữ.

Việc giữ tham chiếu cũng không tự động có nghĩa `Shape` sở hữu vòng đời tài nguyên của renderer. Nếu renderer được chia sẻ hoặc được quản lý bởi dependency injection container, nơi tạo ra nó thường chịu trách nhiệm đóng tài nguyên. Chỉ để `Shape` đóng renderer khi thiết kế xác định rõ `Shape` là chủ sở hữu của đối tượng đó.

## Delegation nằm trong thân phương thức

Sau khi có composition, abstraction sử dụng field để chuyển công việc sang implementor. Đó là delegation. Ví dụ:

```java
@Override
public String draw() {
    return renderer.renderCircle(radius);
}
```

Phương thức `draw()` vẫn là API mà client gọi. `Circle` biết bán kính của hình tròn và biết rằng cần yêu cầu renderer biểu diễn một hình tròn. `Renderer` quyết định biểu diễn đó thành SVG, văn bản hoặc một định dạng khác.

Một phương thức delegation có thể gồm nhiều bước:

1. Kiểm tra bất biến của abstraction.
2. Chuyển dữ liệu miền thành tham số mà implementor cần.
3. Gọi một hoặc nhiều thao tác qua interface.
4. Trả kết quả về client hoặc chuyển đổi kết quả sang ngữ nghĩa của abstraction.

Điều quan trọng là abstraction không tự đi sâu vào chi tiết backend. Nếu thân phương thức chứa `if (renderer instanceof SvgRenderer)`, gọi API SDK cụ thể hoặc tạo chuỗi định dạng SVG, ranh giới Bridge đã bị rò rỉ.

## Ví dụ Java hoàn chỉnh

Đoạn mã sau dùng một interface `Renderer`, hai concrete implementor và hai refined abstraction. Các lớp được đặt bên trong một lớp công khai để ví dụ có thể lưu thành một file `BridgeCompositionExample.java`.

```java
import java.util.Objects;

public class BridgeCompositionExample {
    interface Renderer {
        // Các kích thước đầu vào phải là số nguyên dương.
        String renderCircle(int radius);
        String renderRectangle(int width, int height);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(int radius) {
            long size = 2L * radius + 2;
            long center = (long) radius + 1;
            return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                    + size + " " + size + "\">"
                    + "<circle cx=\"" + center + "\" cy=\"" + center
                    + "\" r=\"" + radius + "\" fill=\"black\"/>"
                    + "</svg>";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                    + width + " " + height + "\">"
                    + "<rect width=\"" + width + "\" height=\"" + height
                    + "\" fill=\"black\"/>"
                    + "</svg>";
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(int radius) {
            return "Circle(radius=" + radius + ")";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "Rectangle(width=" + width + ", height=" + height + ")";
        }
    }

    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        public abstract String draw();
    }

    static final class Circle extends Shape {
        private final int radius;

        Circle(Renderer renderer, int radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException("radius must be positive");
            }
            this.radius = radius;
        }

        @Override
        public String draw() {
            return renderer().renderCircle(radius);
        }
    }

    static final class Rectangle extends Shape {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException("dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        @Override
        public String draw() {
            return renderer().renderRectangle(width, height);
        }
    }

    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer text = new TextRenderer();

        Shape svgCircle = new Circle(svg, 5);
        Shape textCircle = new Circle(text, 5);
        Shape svgRectangle = new Rectangle(svg, 8, 4);
        Shape textRectangle = new Rectangle(text, 8, 4);

        System.out.println(svgCircle.draw());
        System.out.println(textCircle.draw());
        System.out.println(svgRectangle.draw());
        System.out.println(textRectangle.draw());
    }
}
```

### Đọc cấu trúc trong mã

| Thành phần | Vai trò Bridge | Điều cần chú ý |
| --- | --- | --- |
| `Renderer` | `Implementor` | Hợp đồng mô tả các thao tác biểu diễn hình. |
| `SvgRenderer`, `TextRenderer` | `ConcreteImplementor` | Hiện thực cùng hợp đồng theo hai định dạng. |
| `Shape` | `Abstraction` | Giữ bridge reference và công bố `draw()`. |
| `Circle`, `Rectangle` | `RefinedAbstraction` | Giữ dữ liệu riêng của hình và delegate thao tác tương ứng. |

`Shape` không tạo renderer bên trong constructor. Nó nhận đối tượng đã được tạo từ bên ngoài. Cách làm này gọi là **constructor injection**. Client có thể truyền cùng một renderer cho nhiều hình, hoặc tạo một renderer khác cho từng hình tùy nhu cầu.

Trong `Circle.draw()`, phương thức lấy renderer qua `renderer()` rồi gọi `renderCircle(radius)`. Đây là delegation trực tiếp. `Circle` không cần biết kết quả là thẻ XML, văn bản hay dữ liệu đồ họa nhị phân.

Tương tự, `Rectangle.draw()` delegate sang `renderRectangle(width, height)`. Hai refined abstraction có thể cùng dùng một concrete implementor, và mỗi abstraction có thể dùng với nhiều concrete implementor. Bốn tổ hợp trong `main` được tạo bằng cách kết hợp hai chiều qua constructor.

## Vì sao không tạo lớp cho từng tổ hợp?

Nếu ghép biến thể bằng kế thừa, ta dễ tạo các lớp như:

```java
class SvgCircle { /* vẽ Circle thành SVG */ }
class TextCircle { /* vẽ Circle thành văn bản */ }
class SvgRectangle { /* vẽ Rectangle thành SVG */ }
class TextRectangle { /* vẽ Rectangle thành văn bản */ }
```

Với (n) loại hình và (m) định dạng, cách làm này có thể cần (n \times m) lớp. Khi thêm `Triangle` hoặc `PdfRenderer`, số lớp kết hợp tiếp tục tăng.

Với Bridge, mỗi chiều có hệ lớp riêng. Nếu có (n) refined abstraction và (m) concrete implementor, ta thường cần khoảng (n + m) lớp biến thể, cộng các interface và lớp cơ sở. Ma trận vẫn có (n \times m) tổ hợp cần kiểm tra, nhưng không phải viết một lớp riêng cho mỗi ô.

Kế thừa vẫn có chỗ đứng bên trong chiều abstraction: `Circle` và `Rectangle` có thể kế thừa `Shape`. Điều tạo nên Bridge là composition giữa `Shape` và `Renderer`, không phải việc loại bỏ mọi quan hệ kế thừa.

## Thân phương thức nên làm gì?

Delegation không có nghĩa là thân phương thức phải luôn có đúng một dòng. Abstraction có thể thực hiện logic thuộc trách nhiệm của nó trước và sau lời gọi implementor.

Ví dụ, một phương thức có thể kiểm tra quyền hoặc dữ liệu hình trước khi delegate. Tuy nhiên, quy tắc nghiệp vụ phải nằm ở abstraction hoặc tầng nghiệp vụ; thuật toán xuất định dạng phải nằm trong renderer.

| Công việc | Nơi phù hợp | Ví dụ |
| --- | --- | --- |
| Kiểm tra bán kính dương | `Circle` | Từ chối hình không hợp lệ trong constructor. |
| Lưu kích thước hình | `Circle` hoặc `Rectangle` | Field `radius`, `width`, `height`. |
| Chọn thẻ SVG hoặc định dạng văn bản | `ConcreteImplementor` | `SvgRenderer` hoặc `TextRenderer`. |
| Chuyển kết quả render về client | `draw()` | `return renderer().renderCircle(radius);` |
| Quyết định quyền người dùng được vẽ | Tầng nghiệp vụ hoặc abstraction thích hợp | Kiểm tra quyền trước khi gọi `draw()`. |
| Chuyển đổi ngoại lệ SDK sang lỗi chung | `ConcreteImplementor` | Ánh xạ lỗi thư viện sang ngoại lệ hoặc kết quả trong hợp đồng. |

Nếu abstraction gọi nhiều thao tác implementor để hoàn thành một hành vi, hãy đảm bảo thứ tự và ngữ nghĩa được mô tả rõ. Không nên để một concrete implementor tự gọi ngược lên abstraction cụ thể; chiều phụ thuộc chính vẫn là abstraction gọi implementor.

## Truyền kết quả và lỗi qua delegation

Trong ví dụ, các phương thức renderer trả về `String`. `draw()` trả trực tiếp kết quả đó cho client. Nếu renderer ném ngoại lệ, ngoại lệ sẽ lan qua `draw()` trừ khi abstraction có lý do rõ ràng để chuyển đổi nó.

Các nguyên tắc thực hành:

- Dùng kiểu trả về trung lập mà mọi concrete implementor có thể cung cấp.
- Không để client phải ép kiểu kết quả theo `SvgRenderer` hoặc `TextRenderer`.
- Không bắt mọi ngoại lệ trong `draw()` rồi trả chuỗi rỗng; cách đó che giấu lỗi và tạo kết quả thành công giả.
- Nếu lỗi kỹ thuật cần được chuyển thành lỗi nghiệp vụ, ánh xạ ở tầng hiểu cả hai ngữ nghĩa và giữ nguyên nguyên nhân khi cần chẩn đoán.
- Định nghĩa rõ liệu kết quả có nghĩa là “đã tạo biểu diễn”, “đã ghi file” hay “đã gửi đến nơi nhận”. Đừng dùng cùng một trạng thái cho các mức hoàn thành khác nhau.

## Chọn và thay implementation

Constructor injection là lựa chọn đơn giản khi implementation được chọn lúc tạo abstraction. Nếu muốn thay backend, có thể tạo một abstraction mới với renderer khác:

```java
Shape svgCircle = new Circle(new SvgRenderer(), 5);
Shape textCircle = new Circle(new TextRenderer(), 5);
```

Hai đối tượng cùng loại abstraction nhưng sử dụng hai cách triển khai khác nhau. Đây thường là đủ cho cấu hình ứng dụng, dependency injection hoặc lựa chọn backend lúc khởi tạo.

Nếu yêu cầu bắt buộc thay implementation của cùng một đối tượng trong thời gian chạy, có thể thiết kế một setter hoặc một phương thức thay thế. Khi đó cần cân nhắc:

- Có cho phép thay khi một thao tác đang chạy không?
- Renderer cũ có tài nguyên cần đóng không, và ai sở hữu nó?
- Renderer mới có hỗ trợ đầy đủ thao tác mà abstraction cần không?
- Có phải đồng bộ hóa khi nhiều luồng đọc và thay bridge reference không?

Không thêm setter chỉ vì có thể làm được. Field `final` và constructor injection tạo invariant đơn giản hơn khi runtime replacement không phải yêu cầu thực tế.

## Kiểm thử composition và delegation

Có thể kiểm thử delegation mà không cần tạo SVG thật hoặc gọi thư viện đồ họa. Một fake hoặc spy implementor giúp xác nhận abstraction gọi đúng phương thức với đúng tham số.

Ví dụ kiểm thử ý tưởng bằng JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CircleDelegationTest {
    static final class RecordingRenderer
            implements BridgeCompositionExample.Renderer {
        private int receivedRadius;

        @Override
        public String renderCircle(int radius) {
            receivedRadius = radius;
            return "circle-result";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "rectangle-result";
        }
    }

    @Test
    void drawDelegatesRadiusAndReturnsRendererResult() {
        RecordingRenderer renderer = new RecordingRenderer();
        BridgeCompositionExample.Circle circle =
                new BridgeCompositionExample.Circle(renderer, 7);

        String result = circle.draw();

        assertEquals(7, renderer.receivedRadius);
        assertEquals("circle-result", result);
    }
}
```

Đoạn kiểm thử giả định các lớp lồng trong ví dụ được đặt trong cùng package hoặc được điều chỉnh phạm vi truy cập phù hợp với cấu trúc dự án. Mục tiêu là kiểm tra hai điều: `Circle` gửi đúng bán kính cho renderer và trả lại kết quả mà renderer tạo ra.

Các ca kiểm thử nên có:

1. Constructor từ chối `null` cho implementor.
2. Constructor từ chối kích thước không hợp lệ.
3. `Circle.draw()` gọi `renderCircle` đúng một lần với bán kính của hình.
4. `Rectangle.draw()` gọi `renderRectangle` đúng một lần với chiều rộng và chiều cao.
5. Cùng một abstraction hoạt động với từng concrete implementor.
6. Lỗi từ implementor được truyền hoặc ánh xạ theo hợp đồng đã định.
7. Client làm việc qua kiểu `Shape`, không cần ép kiểu sang concrete abstraction hoặc concrete implementor.

## Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Field khai báo kiểu `SvgRenderer` | Abstraction bị khóa vào một backend | Khai báo field bằng interface `Renderer`. |
| Tạo concrete implementor bằng `new` bên trong `Shape` | Abstraction tự chọn backend và khó thay thế khi cấu hình đổi | Truyền implementor qua constructor hoặc dependency injection. |
| Dùng `instanceof` để chọn cách render | Abstraction biết chi tiết concrete implementor | Delegate trực tiếp qua hợp đồng. |
| Chép thuật toán SVG hoặc văn bản vào `Circle` | Trộn hành vi abstraction với chi tiết implementation | Chuyển thuật toán biểu diễn sang renderer. |
| Dùng kế thừa để tạo `SvgCircle`, `TextCircle` | Ghép hai chiều và làm số lớp tăng theo tổ hợp | Dùng `Circle` cùng một `Renderer` được inject. |
| Bắt và bỏ qua mọi exception | Client không biết thao tác thất bại | Truyền lỗi hoặc ánh xạ theo hợp đồng. |
| Dùng setter thay implementor tùy tiện | Có thể thay backend giữa lúc thao tác hoặc làm rối vòng đời tài nguyên | Chỉ cho phép thay khi có yêu cầu và quy tắc đồng bộ, sở hữu rõ ràng. |

## Checklist trước khi hoàn tất mã Java

- [ ] Abstraction giữ implementor qua field có kiểu interface.
- [ ] Bridge reference được truyền từ bên ngoài qua constructor.
- [ ] Field có phạm vi truy cập phù hợp và bất biến nếu không cần thay runtime.
- [ ] Thân phương thức delegate công việc nền tảng qua interface, không kiểm tra concrete class.
- [ ] Abstraction chỉ giữ dữ liệu và chính sách thuộc chiều của nó.
- [ ] Concrete implementor giữ chi tiết định dạng, giao thức hoặc thư viện.
- [ ] Kết quả và lỗi đi qua delegation theo hợp đồng rõ ràng.
- [ ] Kiểm thử dùng fake/spy để xác nhận lời gọi và khả năng thay implementation.

Composition tạo kết nối giữa hai chiều biến thể; delegation biến kết nối đó thành hành vi trong từng phương thức Java. Khi abstraction phụ thuộc vào interface và chuyển đúng phần việc cho implementor, mã có thể thêm hình mới hoặc renderer mới mà không cần tạo lớp cho từng tổ hợp, đồng thời vẫn giữ được trách nhiệm rõ ràng ở mỗi phía của Bridge.
