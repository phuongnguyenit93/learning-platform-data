# Bridge và Abstract Factory: khởi tạo các thành phần thuộc một họ tương thích

Mẫu thiết kế **Bridge** tách một abstraction khỏi cách triển khai của nó để hai chiều biến thể có thể phát triển độc lập. Khi hệ thống có nhiều concrete implementor và mỗi implementor cần thêm các thành phần hỗ trợ riêng, việc tạo đúng tổ hợp đối tượng cũng trở thành một trách nhiệm cần quản lý. **Abstract Factory** có thể đảm nhiệm việc đó: nó tạo ra một họ đối tượng liên quan và tương thích với nhau.

Ví dụ xuyên suốt bài này là ứng dụng vẽ hình. Phía Bridge có **Shape** làm abstraction, **Circle** và **Rectangle** làm refined abstraction, **Renderer** làm implementor contract. Ứng dụng hỗ trợ hai họ backend: SVG và PDF. Mỗi họ có renderer, bộ mã hóa màu và bộ đo văn bản riêng. **SvgBackendFactory** tạo các thành phần SVG; **PdfBackendFactory** tạo các thành phần PDF tương thích.

Hai mẫu có vai trò khác nhau:

- **Bridge** định nghĩa cách Shape sử dụng Renderer qua composition và delegation.
- **Abstract Factory** quyết định tạo renderer cùng các thành phần hỗ trợ thuộc cùng một họ backend.

Abstract Factory không thay thế Bridge. Nó giúp khởi tạo và ghép đúng các đối tượng cụ thể để cấu trúc Bridge hoạt động nhất quán.

## 1. Vì sao cần Abstract Factory bên cạnh Bridge?

Nếu Bridge chỉ có một implementor đơn giản, client có thể truyền trực tiếp một renderer vào constructor của Shape. Nhưng một backend thực tế có thể cần nhiều thành phần phối hợp:

- **Renderer** chuyển dữ liệu hình học thành đầu ra.
- **ColorCodec** chuyển màu trung lập sang biểu diễn màu mà backend hiểu.
- **TextMetrics** đo kích thước văn bản theo quy tắc của backend.

Các thành phần này phải dùng cùng quy ước. Ví dụ, một renderer PDF có thể cần mã màu ARGB và phép đo văn bản theo đơn vị point. Nếu vô tình ghép nó với codec màu SVG hoặc bộ đo dùng đơn vị khác, đầu ra có thể sai dù từng đối tượng đều thực hiện đúng interface Java của mình.

Ta có thể tạo các thành phần bằng nhiều câu lệnh khởi tạo ở nhiều nơi, nhưng khi số backend và số thành phần tăng lên, client phải nhớ tổ hợp nào tương thích. Abstract Factory gom quyết định này vào một nơi.

| Họ backend | Renderer | ColorCodec | TextMetrics |
|---|---|---|---|
| SVG | SvgRenderer | SvgColorCodec | SvgTextMetrics |
| PDF | PdfRenderer | PdfColorCodec | PdfTextMetrics |

Các thành phần trong cùng một hàng thuộc một họ tương thích. Mỗi factory cụ thể tạo ra các sản phẩm của đúng hàng đó.

## 2. Vai trò của Bridge và Abstract Factory trong cùng cấu trúc

Trong Bridge, **Shape** không biết backend cụ thể. Nó chỉ giữ một tham chiếu kiểu **Renderer**. Các lớp Circle và Rectangle cung cấp dữ liệu hình học, sau đó ủy quyền việc biểu diễn cho renderer.

Abstract Factory nằm ở tầng tạo đối tượng. Factory tạo renderer và các thành phần hỗ trợ của cùng backend. Composition root nhận họ sản phẩm, sau đó truyền renderer vào Shape. Các dịch vụ khác trong ứng dụng có thể dùng bộ đo văn bản hoặc codec màu từ cùng họ.

~~~mermaid
classDiagram
    class Shape {
        <<Bridge Abstraction>>
        -Renderer renderer
        +draw() String
    }
    class Circle
    class Rectangle
    class Renderer {
        <<Bridge Implementor>>
        +renderCircle(...)
        +renderRectangle(...)
    }
    class SvgRenderer
    class PdfRenderer
    class RenderBackendFactory {
        <<Abstract Factory>>
        +createColorCodec()
        +createTextMetrics()
        +createRenderer(...)
    }
    class SvgBackendFactory
    class PdfBackendFactory
    class ColorCodec {
        <<Abstract Product>>
    }
    class TextMetrics {
        <<Abstract Product>>
    }
    class RenderBackend {
        +renderer
        +colorCodec
        +textMetrics
    }

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Shape --> Renderer : Bridge composition
    RenderBackendFactory <|.. SvgBackendFactory
    RenderBackendFactory <|.. PdfBackendFactory
    RenderBackendFactory ..> Renderer : creates
    RenderBackendFactory ..> ColorCodec : creates
    RenderBackendFactory ..> TextMetrics : creates
    RenderBackend o-- Renderer
    RenderBackend o-- ColorCodec
    RenderBackend o-- TextMetrics
~~~

Sơ đồ có hai ranh giới cần phân biệt:

1. **Shape → Renderer** là quan hệ của Bridge. Nó cho phép thay cách triển khai mà không thay loại hình.
2. **RenderBackendFactory → các sản phẩm** là quan hệ tạo đối tượng của Abstract Factory. Nó đảm bảo renderer, codec và bộ đo được lấy từ cùng một họ.

Factory không phải là lớp cha của Shape hoặc Renderer. Nó cũng không phải implementor của Bridge. Factory chỉ chịu trách nhiệm tạo các đối tượng cụ thể phù hợp.

## 3. Hợp đồng của họ sản phẩm

Trước khi viết factory, hãy xác định các hợp đồng trừu tượng mà các họ backend cùng thực hiện:

- **Renderer** nhận dữ liệu hình học và trả về biểu diễn đầu ra.
- **ColorCodec** nhận màu theo một dạng trung lập, chẳng hạn chuỗi màu hex, rồi chuyển thành biểu diễn mà backend sử dụng.
- **TextMetrics** đo chiều rộng văn bản theo một cỡ chữ và quy ước đơn vị đã thống nhất.

Các interface phải đủ ổn định để Shape hoặc dịch vụ cấp cao sử dụng mà không biết lớp cụ thể. Các sản phẩm cụ thể có thể khác nhau về thuật toán và định dạng, nhưng phải tuân thủ ngữ nghĩa chung của interface.

Một factory trừu tượng định nghĩa các phương thức tạo từng loại sản phẩm:

~~~java
interface RenderBackendFactory {
    ColorCodec createColorCodec();
    TextMetrics createTextMetrics();
    Renderer createRenderer(ColorCodec colors, TextMetrics metrics);
}
~~~

Các factory cụ thể tạo sản phẩm thuộc một họ:

- **SvgBackendFactory** tạo **SvgColorCodec**, **SvgTextMetrics** và **SvgRenderer**.
- **PdfBackendFactory** tạo **PdfColorCodec**, **PdfTextMetrics** và **PdfRenderer**.

Phương thức **createRenderer()** nhận các sản phẩm hỗ trợ được tạo từ cùng factory. Nhờ đó, renderer sử dụng codec và bộ đo tương ứng với backend. Interface Java chỉ kiểm tra kiểu trừu tượng; việc gọi các phương thức tạo sản phẩm qua cùng một factory là quy ước wiring bảo đảm tính tương thích của họ.

## 4. Ví dụ Java: tạo một họ backend hoàn chỉnh

Đoạn mã sau minh họa cách kết hợp hai mẫu. Các renderer trả về chuỗi mô tả để ví dụ có thể chạy độc lập; **PdfRenderer** là backend minh họa, không tạo tệp PDF nhị phân thực tế.

~~~java
import java.util.Locale;
import java.util.Objects;

public class BridgeAbstractFactoryDemo {

    // Các hợp đồng sản phẩm trừu tượng.
    interface ColorCodec {
        String encode(String rgb);
    }

    interface TextMetrics {
        double measureWidth(String text, double fontSize);
    }

    // Implementor contract của Bridge.
    interface Renderer {
        String renderCircle(
                double x, double y, double radius,
                String color, String label);
    }

    // Abstract Factory: tạo các sản phẩm thuộc cùng một họ backend.
    interface RenderBackendFactory {
        ColorCodec createColorCodec();
        TextMetrics createTextMetrics();
        Renderer createRenderer(ColorCodec colors, TextMetrics metrics);
    }

    // Sản phẩm của họ SVG.
    static final class SvgColorCodec implements ColorCodec {
        @Override
        public String encode(String rgb) {
            if (rgb == null || !rgb.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException("Expected #RRGGBB");
            }
            return rgb.toUpperCase(Locale.ROOT);
        }
    }

    static final class SvgTextMetrics implements TextMetrics {
        @Override
        public double measureWidth(String text, double fontSize) {
            return text.length() * fontSize * 0.60;
        }
    }

    static final class SvgRenderer implements Renderer {
        private final ColorCodec colors;
        private final TextMetrics metrics;

        SvgRenderer(ColorCodec colors, TextMetrics metrics) {
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        @Override
        public String renderCircle(
                double x, double y, double radius,
                String color, String label) {
            String fill = colors.encode(color);
            double labelWidth = metrics.measureWidth(label, 12);
            return String.format(
                    Locale.ROOT,
                    "SVG circle(cx=%.1f, cy=%.1f, r=%.1f, "
                            + "fill=%s, labelWidth=%.1f)",
                    x, y, radius, fill, labelWidth);
        }
    }

    static final class SvgBackendFactory implements RenderBackendFactory {
        @Override
        public ColorCodec createColorCodec() {
            return new SvgColorCodec();
        }

        @Override
        public TextMetrics createTextMetrics() {
            return new SvgTextMetrics();
        }

        @Override
        public Renderer createRenderer(
                ColorCodec colors, TextMetrics metrics) {
            return new SvgRenderer(colors, metrics);
        }
    }

    // Sản phẩm của họ PDF.
    static final class PdfColorCodec implements ColorCodec {
        @Override
        public String encode(String rgb) {
            if (rgb == null || !rgb.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException("Expected #RRGGBB");
            }
            return "ARGB(FF" + rgb.substring(1).toUpperCase(Locale.ROOT) + ")";
        }
    }

    static final class PdfTextMetrics implements TextMetrics {
        @Override
        public double measureWidth(String text, double fontSize) {
            return text.length() * fontSize * 0.52;
        }
    }

    static final class PdfRenderer implements Renderer {
        private final ColorCodec colors;
        private final TextMetrics metrics;

        PdfRenderer(ColorCodec colors, TextMetrics metrics) {
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        @Override
        public String renderCircle(
                double x, double y, double radius,
                String color, String label) {
            String fill = colors.encode(color);
            double labelWidth = metrics.measureWidth(label, 12);
            return String.format(
                    Locale.ROOT,
                    "PDF-COMMAND circle(x=%.1f, y=%.1f, r=%.1f, "
                            + "color=%s, textWidthPt=%.1f)",
                    x, y, radius, fill, labelWidth);
        }
    }

    static final class PdfBackendFactory implements RenderBackendFactory {
        @Override
        public ColorCodec createColorCodec() {
            return new PdfColorCodec();
        }

        @Override
        public TextMetrics createTextMetrics() {
            return new PdfTextMetrics();
        }

        @Override
        public Renderer createRenderer(
                ColorCodec colors, TextMetrics metrics) {
            return new PdfRenderer(colors, metrics);
        }
    }

    // Bundle chứa các sản phẩm được tạo từ cùng một factory.
    static final class RenderBackend {
        private final Renderer renderer;
        private final ColorCodec colors;
        private final TextMetrics metrics;

        RenderBackend(
                Renderer renderer, ColorCodec colors, TextMetrics metrics) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        Renderer renderer() {
            return renderer;
        }

        ColorCodec colors() {
            return colors;
        }

        TextMetrics metrics() {
            return metrics;
        }
    }

    // Composition root: gọi một factory để tạo trọn họ sản phẩm.
    static RenderBackend createBackend(RenderBackendFactory factory) {
        Objects.requireNonNull(factory, "factory");
        ColorCodec colors = factory.createColorCodec();
        TextMetrics metrics = factory.createTextMetrics();
        Renderer renderer = factory.createRenderer(colors, metrics);
        return new RenderBackend(renderer, colors, metrics);
    }

    // Abstraction của Bridge.
    abstract static class Shape {
        protected final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public abstract String draw();
    }

    // Refined Abstraction: hình tròn không biết backend cụ thể.
    static final class Circle extends Shape {
        private final double x;
        private final double y;
        private final double radius;
        private final String color;
        private final String label;

        Circle(
                Renderer renderer,
                double x, double y, double radius,
                String color, String label) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
            this.color = Objects.requireNonNull(color, "color");
            this.label = Objects.requireNonNull(label, "label");
        }

        @Override
        public String draw() {
            return renderer.renderCircle(x, y, radius, color, label);
        }
    }

    public static void main(String[] args) {
        RenderBackend svg = createBackend(new SvgBackendFactory());
        RenderBackend pdf = createBackend(new PdfBackendFactory());

        Shape svgCircle = new Circle(
                svg.renderer(), 40, 50, 18, "#336699", "Tâm A");
        Shape pdfCircle = new Circle(
                pdf.renderer(), 40, 50, 18, "#336699", "Tâm A");

        System.out.println(svgCircle.draw());
        System.out.println(pdfCircle.draw());

        // Các dịch vụ khác có thể dùng sản phẩm cùng họ.
        System.out.println("SVG label width: "
                + svg.metrics().measureWidth("Tâm A", 12));
        System.out.println("PDF color: " + pdf.colors().encode("#336699"));
    }
}
~~~

Trong ví dụ, **createBackend()** gọi ba phương thức của cùng một factory rồi đóng gói kết quả thành **RenderBackend**. Renderer nhận đúng codec màu và bộ đo văn bản do factory đó tạo. Shape chỉ nhận renderer qua constructor; nó không biết Abstract Factory tồn tại.

Hai đối tượng **svgCircle** và **pdfCircle** có cùng dữ liệu hình học, màu và nhãn. Khác biệt đầu ra đến từ renderer và các sản phẩm hỗ trợ thuộc họ backend tương ứng. Không cần tạo **SvgCircle** hay **PdfCircle**.

## 5. Theo dõi quá trình tạo và sử dụng đối tượng

Quá trình khởi tạo có thể được đọc theo hai giai đoạn:

1. **Tạo họ sản phẩm:** Composition root chọn **SvgBackendFactory** hoặc **PdfBackendFactory**. Factory tạo codec màu, bộ đo văn bản và renderer phù hợp.
2. **Sử dụng Bridge:** Client truyền renderer vào **Circle**. Khi gọi **draw()**, Circle ủy quyền cho Renderer; renderer sử dụng các sản phẩm hỗ trợ cùng họ để tạo đầu ra.

~~~mermaid
sequenceDiagram
    participant Client
    participant Factory as SvgBackendFactory
    participant Shape as Circle
    participant Renderer as SvgRenderer
    participant Codec as SvgColorCodec
    participant Metrics as SvgTextMetrics

    Client->>Factory: createColorCodec()
    Factory-->>Client: SvgColorCodec
    Client->>Factory: createTextMetrics()
    Factory-->>Client: SvgTextMetrics
    Client->>Factory: createRenderer(codec, metrics)
    Factory-->>Client: SvgRenderer
    Client->>Shape: new Circle(renderer, ...)
    Client->>Shape: draw()
    Shape->>Renderer: renderCircle(...)
    Renderer->>Codec: encode(color)
    Codec-->>Renderer: SVG color
    Renderer->>Metrics: measureWidth(label, size)
    Metrics-->>Renderer: width
    Renderer-->>Shape: SVG representation
    Shape-->>Client: result
~~~

Abstract Factory quyết định **đối tượng nào được tạo cùng nhau**. Bridge quyết định **đối tượng abstraction ủy quyền công việc cho implementor như thế nào**. Giữ hai giai đoạn riêng giúp mỗi mẫu có trách nhiệm rõ ràng.

## 6. Vì sao không để client tự ghép các lớp cụ thể?

Nếu không dùng Abstract Factory, client có thể viết:

~~~java
ColorCodec colors = new SvgColorCodec();
TextMetrics metrics = new PdfTextMetrics();
Renderer renderer = new SvgRenderer(colors, metrics);
Shape shape = new Circle(renderer, 40, 50, 18, "#336699", "Tâm A");
~~~

Đoạn mã vẫn biên dịch vì các đối tượng đều thực hiện đúng interface. Nhưng nó trộn codec của SVG với bộ đo của PDF. Sai lệch chỉ xuất hiện ở thời gian chạy hoặc trong đầu ra, khó phát hiện qua kiểm tra kiểu.

Khi client phải nhớ nhiều quy tắc ghép nối, mỗi nơi tạo đối tượng có thể chọn nhầm một thành phần. Abstract Factory gom các lựa chọn tương thích vào một factory cụ thể, để composition root chỉ cần chọn họ backend.

Factory không loại bỏ hoàn toàn khả năng ghép sai nếu client cố tình lấy sản phẩm từ nhiều factory khác nhau. Vì vậy, nên giữ việc tạo **RenderBackend** tại một điểm khởi tạo tập trung, đóng gói các sản phẩm vào một bundle và truyền bundle hoặc các interface cần thiết đến đúng thành phần.

## 7. Phân biệt Bridge, Abstract Factory và Factory Method

Ba mẫu thường xuất hiện gần nhau nhưng giải quyết các vấn đề khác nhau:

| Mẫu | Câu hỏi chính | Trách nhiệm trong ví dụ |
|---|---|---|
| Bridge | Làm thế nào để hai chiều biến thể phát triển độc lập? | Shape sử dụng Renderer qua composition |
| Abstract Factory | Làm thế nào tạo một họ sản phẩm tương thích? | SVG factory tạo renderer, codec và bộ đo SVG; PDF factory tạo họ PDF |
| Factory Method | Lớp con hoặc một phương thức quyết định tạo đối tượng cụ thể nào? | Một phương thức có thể chọn một renderer cụ thể dựa trên loại yêu cầu |

Bridge là cấu trúc chính của các đối tượng làm việc lúc chạy. Abstract Factory là cơ chế tạo họ sản phẩm. Factory Method thường tập trung vào một điểm tạo sản phẩm và có thể được dùng bên trong một concrete factory.

Không nên gọi một lớp là Abstract Factory chỉ vì nó có phương thức **createRenderer()**. Để phù hợp với ý tưởng Abstract Factory, nó thường phải tạo nhiều loại sản phẩm liên quan trong một họ. Nếu chỉ có một loại sản phẩm đơn lẻ, một factory đơn giản hoặc dependency injection có thể đã đủ.

## 8. Khi nào nên kết hợp hai mẫu?

Kết hợp Bridge với Abstract Factory hữu ích khi:

- Có nhiều biến thể ở chiều abstraction và implementor.
- Mỗi concrete implementor cần thêm các thành phần hỗ trợ đi kèm.
- Các thành phần trong cùng backend phải dùng chung quy ước hoặc tài nguyên.
- Có nhiều môi trường hoặc nền tảng, mỗi môi trường cần một họ sản phẩm riêng.
- Ứng dụng muốn thay cả họ backend mà không sửa các lớp abstraction.

Ví dụ, một ứng dụng có thể hỗ trợ backend SVG, PDF và Canvas. Mỗi backend có cách mã hóa màu, đo văn bản, quản lý tài nguyên và tạo đầu ra riêng. Bridge giữ các loại hình độc lập với backend; Abstract Factory tạo đúng bộ thành phần cho từng backend.

Không cần Abstract Factory nếu mỗi renderer là một đối tượng độc lập, không có sản phẩm hỗ trợ đi kèm hoặc quy tắc tương thích cần bảo vệ. Khi đó, truyền trực tiếp Renderer vào Shape có thể đơn giản hơn.

## 9. Những lỗi thường gặp khi kết hợp

- **Đưa factory vào Shape.** Nếu Shape tự gọi **factory.createRenderer()**, abstraction phải biết cơ chế tạo đối tượng. Hãy tạo backend ở composition root rồi inject Renderer.
- **Nhầm factory với implementor.** Factory tạo Renderer; nó không thực hiện thao tác render mà Shape ủy quyền.
- **Trộn sản phẩm của nhiều họ.** **SvgRenderer** dùng **PdfColorCodec** có thể tạo đầu ra sai. Hãy tạo và đóng gói sản phẩm từ cùng một factory.
- **Factory trở thành một switch lớn.** Nếu một factory có hàng loạt nhánh cho từng backend và loại hình, hãy tách concrete factory theo họ sản phẩm.
- **Factory tạo mọi thứ trong ứng dụng.** Chỉ đưa vào họ các sản phẩm liên quan và cần tương thích. Không biến factory backend thành nơi tạo cả repository, dịch vụ thanh toán hoặc thành phần không cùng trách nhiệm.
- **Bridge bị mất vì factory trả về lớp cụ thể.** Client vẫn nên sử dụng kiểu **Renderer**; không ép Shape nhận **SvgRenderer** hoặc **PdfRenderer**.
- **Tạo bundle nhưng không rõ quyền sở hữu.** Nếu sản phẩm giữ tài nguyên, phải quy định ai đóng và các sản phẩm có chia sẻ vòng đời hay không.
- **Dùng Abstract Factory chỉ để tránh một câu lệnh khởi tạo.** Thêm một tầng factory chỉ có ích khi nó bảo vệ một họ sản phẩm hoặc cô lập quyết định tạo đối tượng có ý nghĩa.

## 10. Kiểm thử họ sản phẩm và mối nối Bridge

Nên kiểm tra riêng hai trách nhiệm:

### Kiểm tra Abstract Factory

- **SvgBackendFactory** tạo **SvgRenderer**, **SvgColorCodec** và **SvgTextMetrics**.
- **PdfBackendFactory** tạo **PdfRenderer**, **PdfColorCodec** và **PdfTextMetrics**.
- Renderer được tạo nhận đúng các sản phẩm hỗ trợ do cùng factory cung cấp.
- Mã hóa màu và phép đo văn bản tuân thủ hợp đồng trừu tượng.

### Kiểm tra Bridge

- **Circle** có thể dùng bất kỳ Renderer hợp lệ nào.
- Circle không kiểm tra lớp cụ thể của renderer.
- Cùng một dữ liệu hình học có thể được biểu diễn bằng các backend khác nhau.
- Thêm một refined abstraction không buộc thay đổi các factory nếu hợp đồng Renderer đã hỗ trợ nó.

### Kiểm tra tích hợp

- Khởi tạo mỗi backend từ factory tương ứng.
- Tạo Circle bằng renderer trong bundle.
- Xác nhận renderer sử dụng codec và bộ đo cùng họ.
- Cố ý thử một tổ hợp không tương thích trong bài kiểm thử riêng để bảo đảm composition root không tạo tổ hợp đó trong ứng dụng.

Nếu cần xác nhận mạnh hơn, có thể dùng kiểu sản phẩm cụ thể hoặc một bundle bất biến để hạn chế việc truyền nhầm. Tuy nhiên, không nên đưa kiểm tra **instanceof** vào Shape; kiểm soát tính tương thích thuộc tầng tạo đối tượng.

## 11. Thay toàn bộ họ backend

Khi cần chuyển từ SVG sang PDF, composition root tạo một bundle mới từ **PdfBackendFactory**. Các Shape mới được tạo với renderer trong bundle PDF. Các lớp Circle và Rectangle không cần thay đổi.

Nếu ứng dụng cần đổi backend cho các Shape đang tồn tại, có thể kết hợp kỹ thuật thay implementor của Bridge với một thao tác cập nhật bundle. Khi đó phải xác định rõ:

- Việc thay chỉ áp dụng cho một Shape, một tài liệu hay toàn bộ phiên.
- Các sản phẩm hỗ trợ như codec và bộ đo có được thay cùng lúc với renderer không.
- Các thao tác đang chạy có được hoàn tất với họ cũ không.
- Ai chịu trách nhiệm đóng các tài nguyên của họ backend cũ.

Không thay renderer riêng lẻ nếu renderer mới phụ thuộc vào codec hoặc bộ đo của một họ khác. Hãy chuyển cả nhóm phụ thuộc như một đơn vị hoặc tạo lại abstraction với bundle tương ứng.

## 12. Tự kiểm tra

**Tình huống A:** Ứng dụng có Shape và Renderer, nhưng mỗi renderer không cần thành phần hỗ trợ nào khác. Có nhất thiết phải thêm Abstract Factory không?

**Gợi ý:** Không. Bridge có thể nhận Renderer trực tiếp qua constructor. Abstract Factory chỉ có ích khi cần tạo một họ sản phẩm liên quan hoặc bảo vệ quy tắc tương thích.

**Tình huống B:** Một backend PDF cần PdfRenderer, PdfColorCodec và PdfTextMetrics. Backend SVG cần các thành phần tương ứng của SVG. Mẫu nào giúp tạo đúng từng họ?

**Gợi ý:** Abstract Factory định nghĩa các phương thức tạo sản phẩm; PdfBackendFactory và SvgBackendFactory tạo các thành phần thuộc từng họ. Bridge vẫn nối Shape với Renderer.

**Tình huống C:** Client gọi factory để tạo Renderer, sau đó Shape gọi **renderer.renderCircle()**. Factory có phải là implementor của Bridge không?

**Gợi ý:** Không. Renderer mới là implementor. Factory chỉ tạo đối tượng renderer; Shape không ủy quyền thao tác vẽ cho factory.

**Tình huống D:** Một client lấy SvgRenderer từ SvgBackendFactory nhưng lấy PdfColorCodec từ PdfBackendFactory. Vì sao đây là lỗi thiết kế?

**Gợi ý:** Các sản phẩm thuộc hai họ có thể dùng quy ước khác nhau. Hãy tạo chúng qua cùng factory và đóng gói thành một backend bundle trước khi inject vào các thành phần cần dùng.

Khi kết hợp Bridge với Abstract Factory, hãy xác định hai chiều biến thể của Bridge trước, sau đó liệt kê những sản phẩm cần phối hợp trong từng họ implementor. Bridge giữ các lớp chức năng độc lập với cách triển khai; Abstract Factory tạo các thành phần tương thích để composition root ghép đúng họ và truyền implementor vào abstraction.
