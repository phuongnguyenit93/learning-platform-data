# Xác định API mà client cần và ranh giới hành vi cấp cao

Trong Bridge, abstraction là mặt API mà client sử dụng. Thiết kế abstraction tốt bắt đầu từ những việc client cần hoàn thành, sau đó gom các thao tác nghiệp vụ có ý nghĩa vào một hợp đồng ổn định. Abstraction quản lý trạng thái và quy tắc cấp cao; implementor nhận những yêu cầu triển khai mà abstraction ủy quyền.

Ranh giới này quyết định Bridge có tách được hai chiều biến thể hay không. Nếu API của abstraction để lộ lệnh riêng của một nền tảng, client sẽ phụ thuộc vào implementation. Nếu abstraction ôm luôn chi tiết định dạng hoặc giao tiếp phần cứng, implementor không còn một trách nhiệm rõ ràng. Bài học này trình bày cách suy ra API từ nhu cầu của client, chọn hành vi thuộc về abstraction và giữ hợp đồng implementor ở mức phù hợp.

## 1. Bắt đầu từ công việc client cần thực hiện

Đừng bắt đầu bằng câu hỏi “cần tạo interface nào?”. Trước tiên hãy mô tả các tình huống mà client phải hỗ trợ. Một ví dụ trực quan là ứng dụng vẽ hình có thể hiển thị trên nhiều loại renderer.

Client cần:

- Tạo một hình chữ nhật hoặc hình tam giác.
- Di chuyển hình đến vị trí mong muốn.
- Thay đổi kích thước hình.
- Yêu cầu hình được vẽ và nhận kết quả để hiển thị hoặc lưu lại.

Ứng dụng có thể kết xuất hình thành SVG hoặc tạo một biểu diễn gỡ lỗi dạng văn bản. Đây là hai cách thực thi khác nhau của cùng một yêu cầu cấp cao: vẽ hình.

Ta có thể nhận diện hai chiều biến thể:

| Chiều | Câu hỏi | Ví dụ biến thể |
|---|---|---|
| Abstraction | Client đang làm việc với loại đối tượng và hành vi nào? | `Rectangle`, `Triangle`, sau này có thể là `Polygon` |
| Implementor | Hành vi cấp cao được thực hiện bằng cơ chế nào? | `SvgRenderer`, `DebugRenderer`, sau này có thể là renderer khác |

Client cần biết `Shape` có thể di chuyển, thay đổi kích thước và vẽ. Client không cần biết renderer tạo thẻ SVG, ghi pixel hay phát ra lệnh cho một thiết bị hiển thị.

## 2. Suy ra API cấp cao từ use case

Từ các tình huống trên, ta có thể rút ra các thao tác công khai của abstraction:

| Nhu cầu của client | API abstraction đề xuất | Lý do thuộc về abstraction |
|---|---|---|
| Đặt hình tại một vị trí | `moveTo(x, y)` | Vị trí là trạng thái hình học mà client điều khiển. |
| Thay đổi kích thước | `resize(factor)` | Đây là hành vi chung của hình, không phụ thuộc định dạng đầu ra. |
| Yêu cầu vẽ | `draw()` | Client diễn đạt ý định vẽ; abstraction quyết định dữ liệu hình học cần chuyển cho renderer. |

API có thể được hình dung như sau:

```java
abstract class Shape {
    public void moveTo(double x, double y);
    public void resize(double factor);
    public RenderedArtifact draw();
}
```

Đây là API theo ngôn ngữ của client. Một lời gọi `shape.draw()` thể hiện ý định nghiệp vụ rõ hơn việc yêu cầu client lần lượt tạo đường dẫn, mở một vùng vẽ, chọn định dạng và phát các lệnh đồ họa cấp thấp.

### Chọn đúng mức độ của thao tác

Một thao tác cấp cao nên đại diện cho một ý định mà client có thể gọi và hiểu kết quả. Nếu thao tác quá thấp, client phải biết quá nhiều về thứ tự các bước triển khai. Nếu thao tác quá rộng, abstraction có thể trở thành một lớp điều phối khổng lồ, chứa nhiều quy tắc không liên quan.

Ví dụ, `draw()` là một thao tác hợp lý nếu client chỉ cần yêu cầu vẽ toàn bộ hình. Các thao tác như `beginSvgDocument()`, `appendPolygonTag()` hoặc `flushPixelBuffer()` thuộc về chi tiết của renderer. Ngược lại, nếu client thực sự cần điều khiển một phiên vẽ tương tác theo từng bước, API có thể cần các khái niệm cấp cao riêng cho phiên đó; không nên thêm các lệnh định dạng cụ thể vào `Shape`.

## 3. Phân định hành vi của abstraction và implementor

Ranh giới có thể được xác định bằng câu hỏi: hành vi này mô tả **đối tượng là gì và client muốn làm gì với nó**, hay mô tả **hệ thống thực hiện yêu cầu đó bằng cách nào**?

| Hành vi hoặc dữ liệu | Nên đặt ở đâu | Giải thích |
|---|---|---|
| Vị trí, kích thước và hình dạng | Abstraction / refined abstraction | Mô tả trạng thái và ý nghĩa hình học của đối tượng. |
| Quy tắc hình chữ nhật có chiều rộng và chiều cao hợp lệ | `Rectangle` | Quy tắc này gắn với loại hình cụ thể. |
| Yêu cầu vẽ toàn bộ hình | API `Shape.draw()` | Đây là thao tác client cần sử dụng. |
| Chuyển hình học thành SVG | `SvgRenderer` | Phụ thuộc vào cách biểu diễn SVG. |
| Chuyển hình học thành chuỗi gỡ lỗi | `DebugRenderer` | Phụ thuộc vào định dạng đầu ra riêng. |
| Kiểm tra tọa độ và hệ số co giãn hợp lệ | Abstraction | Đây là điều kiện để trạng thái hình học có ý nghĩa. |
| Ghi dữ liệu ra file hoặc vùng nhớ đồ họa | Concrete implementor hoặc thành phần hạ tầng của nó | Đây là chi tiết thực thi và tài nguyên. |

Abstraction có thể tạo một mô tả hình học trung lập rồi ủy quyền. Implementor không cần biết client đã yêu cầu hình nào ở cấp nghiệp vụ; nó chỉ cần hiểu hợp đồng hình học mà abstraction cung cấp.

```mermaid
flowchart TD
    C[Client: muốn vẽ một hình] --> A[Shape API: moveTo / resize / draw]
    A --> S[Abstraction: quản lý trạng thái và hình học]
    S --> G[Geometry: mô tả trung lập]
    G --> I[Renderer interface]
    I --> R1[SvgRenderer]
    I --> R2[DebugRenderer]
    R1 --> O1[SVG artifact]
    R2 --> O2[Debug artifact]
```

## 4. Thiết kế hợp đồng implementor vừa đủ

Sau khi xác định API client, ta mới thiết kế hợp đồng mà abstraction cần để thực hiện API đó. Trong ví dụ, abstraction chỉ cần chuyển một mô tả hình học sang một artifact. Do vậy interface implementor có thể nhỏ:

```java
interface Renderer {
    RenderedArtifact render(Geometry geometry);
}
```

`Geometry` là dữ liệu trung lập gồm các điểm và thông tin đường khép kín. Hợp đồng không đề cập đến `SvgElement`, `BufferedImage`, `CanvasContext` hay một thư viện cụ thể. Concrete renderer chịu trách nhiệm diễn giải `Geometry` theo cách riêng.

Nếu interface thay vào đó có `drawRectangle()`, `drawTriangle()`, `drawSvgTag()` và `writePixel()`, nó đang trộn hai vấn đề. Mỗi khi thêm một loại hình, mọi renderer có thể phải bổ sung một phương thức. Mỗi khi thêm một định dạng, abstraction có nguy cơ phải hiểu thêm chi tiết định dạng. Một hợp đồng trung lập giúp hai chiều có thể mở rộng với ít phụ thuộc hơn.

Tuy nhiên, “nhỏ” không có nghĩa là chỉ có một phương thức bằng mọi giá. Hợp đồng phải đủ để triển khai hành vi cấp cao. Nếu renderer cần hỗ trợ nhiều loại hình học, hãy chọn một mô hình hình học chung có ngữ nghĩa rõ ràng. Nếu các renderer có năng lực thực sự khác nhau, có thể tách capability thành interface riêng thay vì thêm phương thức giả vào hợp đồng chính.

## 5. Ví dụ Java: API hình học không phụ thuộc renderer

Ví dụ dưới đây dùng Java 17. `Shape` cung cấp API cho client; `Rectangle` và `Triangle` định nghĩa hình học riêng; `Renderer` là hợp đồng implementor. `SvgRenderer` và `DebugRenderer` chuyển cùng một dữ liệu hình học thành hai loại kết quả khác nhau.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.StringJoiner;

public class AbstractionApiDemo {
    record Point(double x, double y) {
        Point {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException("Tọa độ phải hữu hạn");
            }
        }
    }

    record Geometry(List<Point> points, boolean closed) {
        Geometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("Cần ít nhất hai điểm");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) {
        RenderedArtifact {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    interface Renderer {
        RenderedArtifact render(Geometry geometry);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public RenderedArtifact render(Geometry geometry) {
            StringJoiner points = new StringJoiner(" ");
            for (Point point : geometry.points()) {
                points.add(String.format(
                    Locale.ROOT, "%.2f,%.2f", point.x(), point.y()
                ));
            }

            String element = geometry.closed()
                ? "polygon" : "polyline";
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" "
                + "viewBox=\"0 0 500 500\">"
                + "<" + element + " points=\"" + points + "\" "
                + "fill=\"none\" stroke=\"black\"/>"
                + "</svg>";

            return new RenderedArtifact("image/svg+xml", svg);
        }
    }

    static final class DebugRenderer implements Renderer {
        @Override
        public RenderedArtifact render(Geometry geometry) {
            StringJoiner points = new StringJoiner(" -> ");
            for (Point point : geometry.points()) {
                points.add("(" + point.x() + ", " + point.y() + ")");
            }

            String description = (geometry.closed() ? "Closed path: " : "Open path: ")
                + points;
            return new RenderedArtifact("text/plain", description);
        }
    }

    abstract static class Shape {
        private volatile Renderer renderer;
        private double x;
        private double y;
        private double scale = 1.0;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final void moveTo(double x, double y) {
            this.x = requireFinite(x, "x");
            this.y = requireFinite(y, "y");
        }

        public final void resize(double factor) {
            if (!Double.isFinite(factor) || factor <= 0) {
                throw new IllegalArgumentException(
                    "Hệ số thay đổi kích thước phải dương và hữu hạn"
                );
            }
            double nextScale = scale * factor;
            if (!Double.isFinite(nextScale) || nextScale <= 0) {
                throw new IllegalArgumentException("Kích thước vượt giới hạn");
            }
            scale = nextScale;
        }

        public final RenderedArtifact draw() {
            Renderer selectedRenderer = renderer;
            Geometry local = geometry();
            List<Point> transformed = new ArrayList<>();

            for (Point point : local.points()) {
                transformed.add(new Point(
                    x + point.x() * scale,
                    y + point.y() * scale
                ));
            }

            Geometry placed = new Geometry(transformed, local.closed());
            return selectedRenderer.render(placed);
        }

        // Chỉ cung cấp nếu sản phẩm thật sự cần đổi renderer lúc chạy.
        public final void changeRenderer(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract Geometry geometry();

        private static double requireFinite(double value, String name) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(name + " phải hữu hạn");
            }
            return value;
        }
    }

    static final class Rectangle extends Shape {
        Rectangle(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected Geometry geometry() {
            return new Geometry(List.of(
                new Point(0, 0),
                new Point(60, 0),
                new Point(60, 30),
                new Point(0, 30)
            ), true);
        }
    }

    static final class Triangle extends Shape {
        Triangle(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected Geometry geometry() {
            return new Geometry(List.of(
                new Point(0, 30),
                new Point(30, 0),
                new Point(60, 30)
            ), true);
        }
    }

    // Client chỉ nhận Shape và sử dụng API cấp cao.
    static void preview(Shape shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println("Media type: " + artifact.mediaType());
        System.out.println(artifact.content());
    }

    public static void main(String[] args) {
        // Composition root chọn implementation phù hợp cho ứng dụng.
        Shape rectangle = new Rectangle(new SvgRenderer());
        rectangle.moveTo(10, 20);
        rectangle.resize(1.5);

        // Client gọi cùng API trước và sau khi đổi renderer.
        preview(rectangle);
        rectangle.changeRenderer(new DebugRenderer());
        preview(rectangle);

        Shape triangle = new Triangle(new DebugRenderer());
        triangle.moveTo(100, 50);
        preview(triangle);
    }
}
```

Lưu mã vào `AbstractionApiDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac AbstractionApiDemo.java
java AbstractionApiDemo
```

Hàm `preview(Shape shape)` chỉ biết `Shape`. Nó gọi `draw()` và nhận `RenderedArtifact`, không gọi `SvgRenderer` hay `DebugRenderer` trực tiếp. Phần `main` đóng vai trò composition root: nơi cấu hình ứng dụng được phép chọn concrete renderer và nối nó với abstraction.

### Vì sao API này giữ được ranh giới?

- `moveTo`, `resize` và `draw` thể hiện nhu cầu của client và không nhắc đến SVG hoặc dạng debug.
- `Rectangle` và `Triangle` quyết định hình học của từng loại hình.
- `Shape` quản lý trạng thái vị trí, tỷ lệ và chuyển hình học cục bộ thành hình học đã đặt vị trí.
- `Renderer` nhận một mô tả hình học trung lập và trả về một artifact có metadata chung.
- `SvgRenderer` và `DebugRenderer` tự quyết định cách biểu diễn dữ liệu đó.

Việc dùng một mô hình `Geometry` chung cũng giúp tránh thêm `drawRectangle()` hoặc `drawTriangle()` vào interface mỗi khi xuất hiện một refined abstraction mới. Hợp đồng implementor mô tả khả năng kết xuất hình học, không liệt kê từng lớp nghiệp vụ.

Ví dụ chỉ minh họa API và luồng ủy quyền. `SvgRenderer` cần bổ sung xử lý escape hoặc kiểm soát dữ liệu nếu đầu vào có nội dung văn bản; mã hiện tại chỉ phát tọa độ số. Lớp `Shape` cũng giả định các thao tác thay đổi trạng thái được gọi tuần tự; nếu nhiều luồng cùng sửa vị trí, kích thước hoặc renderer, cần bổ sung chính sách đồng bộ thích hợp.

## 6. Quy tắc giữ API abstraction ổn định

### Đặt tên theo ý định, không theo công nghệ

Tên phương thức nên mô tả điều client muốn đạt được. `draw()` có ý nghĩa ở mức hình học; `writeSvg()` đã gắn client vào một định dạng. Tương tự, `moveTo()` mô tả thay đổi vị trí; `setCanvasOrigin()` gắn thao tác với một cách triển khai cụ thể.

### Trả về kiểu dữ liệu trung lập

Nếu client cần nhận kết quả, hãy chọn kiểu kết quả ổn định và đủ thông tin. `RenderedArtifact` cung cấp media type và nội dung. Không nên trả về `SvgDocument` trong một renderer nhưng lại trả về `DebugBuffer` trong renderer khác, vì khi đó kiểu trả về của abstraction sẽ phụ thuộc vào concrete implementation.

### Đặt quy tắc bất biến ở đúng phía

Abstraction chịu trách nhiệm bảo vệ các điều kiện chung như tọa độ hữu hạn, hệ số co giãn dương và renderer không null. Refined abstraction chịu trách nhiệm cho quy tắc riêng của hình cụ thể. Implementor có thể kiểm tra giới hạn kỹ thuật riêng, chẳng hạn kích thước tối đa của bộ đệm, nhưng không nên định nghĩa lại ý nghĩa nghiệp vụ của `resize()`.

### Chỉ đưa hành vi chung vào lớp abstraction cơ sở

Một phương thức chỉ nên nằm trong API chung nếu mọi refined abstraction có thể thực hiện nó với cùng ngữ nghĩa. Nếu chỉ một nhóm hình có khả năng đặc biệt, có thể dùng interface capability riêng. Không thêm `selectHdmiInput()` vào mọi thiết bị chỉ vì một TV hỗ trợ thao tác đó; tương tự, không thêm một phương thức chỉnh sửa đường cong vào mọi hình nếu một số hình không có đường cong.

### Kiểm soát việc lộ implementor

Client nghiệp vụ thường không cần gọi `getRenderer()` rồi tự quyết định cách sử dụng renderer. Việc chọn concrete implementor phù hợp nên nằm ở composition root, factory hoặc tầng cấu hình. Chỉ cung cấp `changeRenderer()` qua API công khai khi việc thay renderer thật sự là một khả năng mà client cần sử dụng. Nếu lựa chọn định dạng được cố định khi khởi tạo, giữ tham chiếu ở chế độ bất biến sẽ đơn giản hơn.

## 7. Dấu hiệu abstraction đang vượt qua ranh giới

Hãy xem lại API nếu có những dấu hiệu sau:

- Client phải import package hoặc thư viện của một renderer cụ thể để gọi thao tác thông thường.
- API công khai có tham số như `SvgElement`, `Graphics2D`, `CanvasContext` hoặc kiểu dữ liệu riêng của một nhà cung cấp.
- Abstraction có các nhánh `if`/`switch` dựa trên loại concrete renderer.
- Implementor phải biết `Rectangle` hay `Triangle` để áp dụng quy tắc nghiệp vụ thay vì chỉ nhận hình học trung lập.
- Một phương thức chung không có ý nghĩa với một số refined abstraction, khiến lớp con trả về giá trị giả hoặc ném ngoại lệ “không hỗ trợ”.
- Thêm một loại hình mới buộc mọi renderer thêm phương thức riêng, dù các renderer chỉ cần cùng một dạng dữ liệu hình học.
- Thay renderer làm thay đổi kiểu trả về hoặc buộc client thay đổi cách gọi API.

Các dấu hiệu này là gợi ý để kiểm tra thiết kế. Một API đôi khi cần cung cấp capability đặc thù hoặc thông tin định dạng cho client. Khi đó, hãy xác định rõ client nào cần thông tin đó và đặt nó trong hợp đồng phù hợp, thay vì để mọi client phụ thuộc vào chi tiết của một implementation.

## 8. Quy trình thiết kế abstraction

Khi bắt đầu một Bridge mới, có thể thực hiện lần lượt:

1. **Liệt kê use case của client.** Viết các tình huống cụ thể và kết quả mà client mong đợi.
2. **Rút ra các thao tác cấp cao.** Đặt tên theo ý định của client và chọn mức độ phù hợp cho mỗi thao tác.
3. **Xác định trạng thái và quy tắc nghiệp vụ.** Quyết định dữ liệu nào thuộc về abstraction, dữ liệu nào thuộc về từng refined abstraction.
4. **Tách chi tiết thực thi.** Tìm những phần thay đổi theo nền tảng, định dạng hoặc cơ chế kỹ thuật để chuyển sang implementor.
5. **Thiết kế hợp đồng implementor.** Chỉ đưa vào những thao tác và kiểu dữ liệu abstraction thực sự cần; ưu tiên mô hình trung lập.
6. **Kiểm tra nhiều tổ hợp.** Dùng nhiều refined abstraction với nhiều concrete implementor và xác nhận client vẫn dùng cùng API.
7. **Rà soát khả năng thay đổi.** Xác định cấu hình bất biến hay có thể thay lúc chạy, cùng chính sách vòng đời và đồng thời.

## 9. Ghi nhớ

- API của abstraction phải bắt nguồn từ use case và ngôn ngữ của client.
- Abstraction quản lý hành vi, trạng thái và quy tắc cấp cao; implementor thực hiện phần kỹ thuật được ủy quyền.
- Hợp đồng implementor nên dùng dữ liệu trung lập và đủ nhỏ để không phụ thuộc vào từng refined abstraction hoặc công nghệ cụ thể.
- Không để kiểu dữ liệu, tên phương thức hoặc ngoại lệ của concrete implementor rò rỉ vào API client nếu client không cần chúng.
- Giữ API chung có cùng ngữ nghĩa cho mọi lớp con; tách capability riêng khi chỉ một số abstraction hỗ trợ.
- Kiểm chứng ranh giới bằng cách thay renderer và thêm loại hình mới mà không buộc mã client đổi cách gọi.
