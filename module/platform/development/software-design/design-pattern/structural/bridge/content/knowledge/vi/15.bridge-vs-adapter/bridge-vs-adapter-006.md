# Dùng Adapter bên trong ConcreteImplementor để bọc thư viện có sẵn

Trong mẫu thiết kế **Bridge**, abstraction giữ một tham chiếu đến implementor và ủy quyền công việc qua hợp đồng đó. Khi cần tích hợp một thư viện đồ họa hoặc tài liệu đã tồn tại, API của thư viện có thể không khớp với implementor contract mà Bridge mong đợi. Ta có thể đặt một **Adapter bên trong ConcreteImplementor** để chuyển đổi lời gọi, tham số và kết quả của thư viện cũ sang giao diện mà concrete implementor sử dụng.

Ví dụ xuyên suốt bài này là ứng dụng vẽ hình. **Shape** là abstraction; **Circle** và **Rectangle** là refined abstraction. **Renderer** là implementor contract; **SvgRenderer** và **PdfRenderer** là concrete implementor. Ứng dụng đã có một thư viện PDF cũ với API riêng. **PdfRenderer** sẽ dùng một cổng nội bộ là **PdfCanvas**, còn **LegacyPdfKitAdapter** chuyển lời gọi từ PdfCanvas sang API của thư viện cũ.

Hai mẫu giải quyết hai ranh giới khác nhau:

- **Bridge** tách các loại hình khỏi các cách biểu diễn hình.
- **Adapter** làm cho API của thư viện có sẵn tương thích với cổng mà PdfRenderer cần.

Adapter nằm bên trong ConcreteImplementor nên chi tiết của thư viện cũ không rò rỉ lên Shape hoặc các refined abstraction.

## 1. Nhận diện vị trí của Bridge và Adapter

Trước tiên, xác định các vai trò trong cấu trúc tổng thể:

| Vai trò | Thành phần | Trách nhiệm |
|---|---|---|
| Abstraction | **Shape** | Cung cấp thao tác cấp cao như vẽ hình |
| Refined Abstraction | **Circle**, **Rectangle** | Lưu dữ liệu hình học và chuyên biệt hóa thao tác vẽ |
| Implementor | **Renderer** | Định nghĩa hợp đồng kết xuất mà Shape cần |
| Concrete Implementor | **SvgRenderer**, **PdfRenderer** | Thực hiện kết xuất theo định dạng hoặc backend |
| Cổng nội bộ của PdfRenderer | **PdfCanvas** | Định nghĩa các thao tác mức thấp mà PdfRenderer cần |
| Adaptee | **LegacyPdfKit** | Thư viện cũ có API không tương thích |
| Adapter | **LegacyPdfKitAdapter** | Chuyển PdfCanvas thành các lời gọi LegacyPdfKit |

**Renderer** là implementor contract của Bridge. **PdfCanvas** chỉ là một hợp đồng nội bộ ở bên trong concrete implementor PDF. Không nên nhầm PdfCanvas với implementor contract mà Shape phụ thuộc.

~~~mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        +draw() byte[]
    }
    class Circle
    class Rectangle
    class Renderer {
        <<Bridge Implementor>>
        +renderCircle(...)
        +renderRectangle(...)
    }
    class SvgRenderer
    class PdfRenderer {
        -PdfCanvas canvas
    }
    class PdfCanvas {
        <<Internal Target>>
        +beginPage(title)
        +drawEllipse(...)
        +drawRectangle(...)
        +finishPage()
        +abortPage()
    }
    class LegacyPdfKitAdapter {
        <<Adapter>>
        -LegacyPdfKit adaptee
    }
    class LegacyPdfKit {
        <<Adaptee>>
        +createSheet(...)
        +drawOval(...)
        +drawBox(...)
        +commitAndClose()
    }

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Shape --> Renderer : Bridge composition
    PdfRenderer --> PdfCanvas : internal composition
    PdfCanvas <|.. LegacyPdfKitAdapter
    LegacyPdfKitAdapter --> LegacyPdfKit : adapts
~~~

Đường nối từ Shape đến Renderer là ranh giới Bridge. Đường nối từ PdfRenderer đến PdfCanvas và từ Adapter đến thư viện cũ là phần tích hợp bên trong một concrete implementor.

## 2. Vì sao không gọi trực tiếp thư viện cũ từ Shape?

Giả sử thư viện PDF cũ có API như sau:

- Tạo trang bằng phương thức nhận tiêu đề và kích thước trang.
- Vẽ ellipse bằng tọa độ hai góc đối diện.
- Vẽ hình chữ nhật bằng tọa độ hai góc đối diện.
- Màu được truyền dưới dạng số nguyên ARGB.
- Hoàn tất trang bằng một phương thức đóng và trả về byte.

Trong khi đó, mô hình hình học của ứng dụng dùng tâm và bán kính cho hình tròn, hoặc vị trí, chiều rộng và chiều cao cho hình chữ nhật. Nếu Shape gọi trực tiếp thư viện, các lớp nghiệp vụ phải biết:

- Tên lớp và kiểu dữ liệu riêng của thư viện.
- Cách đổi bán kính thành hai góc của ellipse.
- Cách đổi màu dạng chuỗi thành số ARGB.
- Quy trình mở trang, ghi nội dung, hoàn tất hoặc hủy trang.

Khi đó, Shape vừa mô tả hình học vừa xử lý khác biệt của một thư viện PDF cụ thể. Thêm một thư viện mới có thể buộc sửa các lớp hình. Đây là sự phụ thuộc cần tránh.

Ta giữ Renderer làm hợp đồng Bridge trung lập với thư viện. PdfRenderer chuyển hình học thành thao tác trên PdfCanvas. Adapter chuyển các thao tác PdfCanvas thành API LegacyPdfKit. Mỗi lớp xử lý một mức chuyển đổi riêng.

## 3. Xác định hợp đồng nội bộ mà ConcreteImplementor cần

PdfRenderer cần một giao diện đủ nhỏ để:

1. Bắt đầu một trang tài liệu.
2. Vẽ ellipse theo vị trí góc trên bên trái, chiều rộng và chiều cao.
3. Vẽ hình chữ nhật theo vị trí, chiều rộng và chiều cao.
4. Hoàn tất trang và lấy dữ liệu đầu ra.
5. Hủy trang hiện tại nếu thao tác thất bại.

Ta định nghĩa **PdfCanvas** theo những nhu cầu đó. Đây là Target interface của Adapter trong ví dụ. Adapter thực hiện giao diện này và bọc thư viện cũ.

Hợp đồng nội bộ nên diễn đạt ý nghĩa ổn định, không sao chép nguyên xi tên hoặc kiểu tham số của thư viện cũ. Ví dụ, PdfCanvas dùng left, top, width và height. Adapter tự chuyển sang x1, y1, x2 và y2 nếu thư viện yêu cầu tọa độ hai góc.

Quy ước của ví dụ:

- Gốc tọa độ nằm ở góc trên bên trái trang.
- Trục X tăng sang phải; trục Y tăng xuống dưới.
- Kích thước và tọa độ được tính theo đơn vị điểm nguyên.
- Màu được biểu diễn bằng chuỗi hex dạng #RRGGBB ở cổng nội bộ.
- Một phiên trang phải được bắt đầu trước khi vẽ và phải kết thúc bằng finishPage hoặc abortPage.

Nếu thư viện cũ dùng gốc tọa độ ở góc dưới bên trái, Adapter có thể chuyển trục Y. Nếu thư viện dùng màu ARGB, Adapter chuyển chuỗi màu sang số nguyên. Những quy tắc chuyển đổi đó thuộc Adapter vì chúng xuất phát từ khác biệt giữa hai API.

## 4. Ví dụ Java hoàn chỉnh

Đoạn mã sau dùng một lớp **LegacyPdfKit** mô phỏng API của thư viện cũ để ví dụ có thể đọc và thử nghiệm độc lập. Phần đầu ra của lớp mô phỏng là nhật ký lệnh dạng byte, không phải tệp PDF thật. Trong ứng dụng thực tế, thay lớp mô phỏng bằng thư viện PDF đang dùng; giữ nguyên vai trò của PdfCanvas, Adapter và PdfRenderer.

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Objects;

public class BridgeAdapterInsideImplementorDemo {

    // Implementor contract của Bridge: Shape chỉ biết Renderer.
    interface Renderer {
        byte[] renderCircle(double centerX, double centerY, double radius);

        byte[] renderRectangle(
                double x, double y, double width, double height);
    }

    // Cổng nội bộ mà PdfRenderer cần; đây là Target của Adapter.
    interface PdfCanvas {
        void beginPage(String title);

        void drawEllipse(
                int left, int top, int width, int height, String color);

        void drawRectangle(
                int left, int top, int width, int height, String color);

        byte[] finishPage();

        void abortPage();
    }

    // Mô phỏng thư viện PDF cũ: API có tên và tham số khác PdfCanvas.
    static final class LegacyPdfKit {
        private ByteArrayOutputStream currentPage;

        public void createSheet(String title, int pageWidth, int pageHeight) {
            if (currentPage != null) {
                throw new IllegalStateException("A page is already open");
            }
            currentPage = new ByteArrayOutputStream();
            append("NEW_PAGE|" + title + "|" + pageWidth + "|" + pageHeight);
        }

        // Thư viện cũ nhận tọa độ hai góc và màu ARGB.
        public void drawOval(
                int x1, int y1, int x2, int y2, int argbColor) {
            append("OVAL|" + x1 + "|" + y1 + "|" + x2 + "|"
                    + y2 + "|" + argbColor);
        }

        public void drawBox(
                int x1, int y1, int x2, int y2, int argbColor) {
            append("BOX|" + x1 + "|" + y1 + "|" + x2 + "|"
                    + y2 + "|" + argbColor);
        }

        public byte[] commitAndClose() {
            ensurePageOpen();
            byte[] result = currentPage.toByteArray();
            currentPage = null;
            return result;
        }

        public void discardSheet() {
            currentPage = null;
        }

        private void append(String command) {
            ensurePageOpen();
            byte[] bytes = (command + "\n").getBytes(StandardCharsets.UTF_8);
            currentPage.write(bytes, 0, bytes.length);
        }

        private void ensurePageOpen() {
            if (currentPage == null) {
                throw new IllegalStateException("No page is open");
            }
        }
    }

    // Adapter: chuyển PdfCanvas sang API không tương thích của LegacyPdfKit.
    static final class LegacyPdfKitAdapter implements PdfCanvas {
        private static final int PAGE_WIDTH = 595;
        private static final int PAGE_HEIGHT = 842;

        private final LegacyPdfKit adaptee;

        LegacyPdfKitAdapter(LegacyPdfKit adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public void beginPage(String title) {
            adaptee.createSheet(title, PAGE_WIDTH, PAGE_HEIGHT);
        }

        @Override
        public void drawEllipse(
                int left, int top, int width, int height, String color) {
            int right = left + width;
            int bottom = top + height;
            adaptee.drawOval(left, top, right, bottom, toArgb(color));
        }

        @Override
        public void drawRectangle(
                int left, int top, int width, int height, String color) {
            int right = left + width;
            int bottom = top + height;
            adaptee.drawBox(left, top, right, bottom, toArgb(color));
        }

        @Override
        public byte[] finishPage() {
            return adaptee.commitAndClose();
        }

        @Override
        public void abortPage() {
            adaptee.discardSheet();
        }

        private int toArgb(String color) {
            if (color == null || !color.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException(
                        "Color must use #RRGGBB format");
            }
            return 0xFF000000 | Integer.parseInt(color.substring(1), 16);
        }
    }

    // Concrete Implementor của Bridge; Adapter được chứa bên trong lớp này.
    static final class PdfRenderer implements Renderer {
        private final PdfCanvas canvas;

        PdfRenderer(PdfCanvas canvas) {
            this.canvas = Objects.requireNonNull(canvas, "canvas");
        }

        @Override
        public byte[] renderCircle(
                double centerX, double centerY, double radius) {
            int diameter = toPoint(radius * 2);
            int left = toPoint(centerX - radius);
            int top = toPoint(centerY - radius);
            return renderPage("Circle", () ->
                    canvas.drawEllipse(
                            left, top, diameter, diameter, "#202020"));
        }

        @Override
        public byte[] renderRectangle(
                double x, double y, double width, double height) {
            int left = toPoint(x);
            int top = toPoint(y);
            int pixelWidth = toPoint(width);
            int pixelHeight = toPoint(height);
            return renderPage("Rectangle", () ->
                    canvas.drawRectangle(
                            left, top, pixelWidth, pixelHeight, "#202020"));
        }

        private byte[] renderPage(String title, Runnable drawing) {
            canvas.beginPage(title);
            try {
                drawing.run();
                return canvas.finishPage();
            } catch (RuntimeException failure) {
                try {
                    canvas.abortPage();
                } catch (RuntimeException abortFailure) {
                    failure.addSuppressed(abortFailure);
                }
                throw failure;
            }
        }

        private int toPoint(double value) {
            return (int) Math.round(value);
        }
    }

    // Một concrete implementor khác của Bridge, không dùng thư viện PDF.
    static final class SvgRenderer implements Renderer {
        @Override
        public byte[] renderCircle(
                double centerX, double centerY, double radius) {
            String svg = String.format(
                    Locale.ROOT,
                    "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                            + "<circle cx=\"%.1f\" cy=\"%.1f\" "
                            + "r=\"%.1f\" fill=\"#202020\"/>"
                            + "</svg>",
                    centerX, centerY, radius);
            return svg.getBytes(StandardCharsets.UTF_8);
        }

        @Override
        public byte[] renderRectangle(
                double x, double y, double width, double height) {
            String svg = String.format(
                    Locale.ROOT,
                    "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                            + "<rect x=\"%.1f\" y=\"%.1f\" "
                            + "width=\"%.1f\" height=\"%.1f\" "
                            + "fill=\"#202020\"/>"
                            + "</svg>",
                    x, y, width, height);
            return svg.getBytes(StandardCharsets.UTF_8);
        }
    }

    // Abstraction của Bridge.
    abstract static class Shape {
        protected final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public abstract byte[] draw();
    }

    // Refined Abstraction: chỉ giữ dữ liệu hình học của hình tròn.
    static final class Circle extends Shape {
        private final double x;
        private final double y;
        private final double radius;

        Circle(Renderer renderer, double x, double y, double radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
        }

        @Override
        public byte[] draw() {
            return renderer.renderCircle(x, y, radius);
        }
    }

    // Refined Abstraction: chỉ giữ dữ liệu hình học của hình chữ nhật.
    static final class Rectangle extends Shape {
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
        public byte[] draw() {
            return renderer.renderRectangle(x, y, width, height);
        }
    }

    public static void main(String[] args) {
        Renderer svgRenderer = new SvgRenderer();

        // Adapter được tạo bên trong cấu hình của PdfRenderer.
        PdfCanvas legacyCanvas =
                new LegacyPdfKitAdapter(new LegacyPdfKit());
        Renderer pdfRenderer = new PdfRenderer(legacyCanvas);

        Shape svgCircle = new Circle(svgRenderer, 100, 120, 30);
        Shape pdfCircle = new Circle(pdfRenderer, 100, 120, 30);
        Shape pdfRectangle = new Rectangle(pdfRenderer, 20, 30, 160, 90);

        System.out.println(new String(
                svgCircle.draw(), StandardCharsets.UTF_8));
        System.out.println(new String(
                pdfCircle.draw(), StandardCharsets.UTF_8));
        System.out.println(new String(
                pdfRectangle.draw(), StandardCharsets.UTF_8));
    }
}
~~~

### Theo dõi một lời gọi từ Shape đến thư viện cũ

Khi client gọi **pdfCircle.draw()**, các bước diễn ra như sau:

1. **Circle.draw()** gửi tâm và bán kính qua **Renderer.renderCircle()**.
2. Đối tượng thực tế là **PdfRenderer**. Nó đổi tâm và bán kính thành hình chữ nhật bao quanh ellipse theo đơn vị điểm.
3. **PdfRenderer** gọi **PdfCanvas.drawEllipse(left, top, width, height, color)**.
4. Đối tượng PdfCanvas thực tế là **LegacyPdfKitAdapter**. Adapter tính tọa độ góc đối diện và đổi màu hex thành số ARGB.
5. Adapter gọi **LegacyPdfKit.drawOval(x1, y1, x2, y2, argbColor)**.
6. Khi hoàn tất, PdfRenderer gọi finishPage; Adapter chuyển lời gọi thành commitAndClose của thư viện cũ và trả dữ liệu về.

Mỗi lớp chỉ xử lý một ranh giới. Circle biết hình học; PdfRenderer biết cách chuyển hình học sang thao tác trên cổng PDF; Adapter biết cách gọi API cũ; thư viện cũ thực hiện thao tác cụ thể.

## 5. Vì sao Adapter nằm bên trong ConcreteImplementor?

PdfRenderer có trách nhiệm thực hiện implementor contract của Bridge. Nó nhận các thao tác ở mức hình học từ Shape và điều phối quá trình tạo trang PDF. Để làm việc đó, PdfRenderer cần một cổng có ý nghĩa ổn định như PdfCanvas.

Thư viện cũ lại có API khác. Adapter được đặt phía sau PdfCanvas để chuyển đổi:

| Khái niệm ở PdfCanvas | API của thư viện cũ | Chuyển đổi do Adapter thực hiện |
|---|---|---|
| beginPage(title) | createSheet(title, width, height) | Bổ sung kích thước trang mặc định |
| drawEllipse(left, top, width, height, color) | drawOval(x1, y1, x2, y2, argb) | Tính góc phải và góc dưới; đổi màu |
| drawRectangle(left, top, width, height, color) | drawBox(x1, y1, x2, y2, argb) | Chuyển kích thước thành tọa độ hai góc |
| finishPage() | commitAndClose() | Ánh xạ thao tác hoàn tất và kết quả |
| abortPage() | discardSheet() | Ánh xạ thao tác hủy |

Cấu trúc này có một lợi ích quan trọng: **PdfRenderer không cần biết tên lớp, kiểu dữ liệu hoặc quy tắc gọi của thư viện cũ**. Nếu thay thư viện PDF, ta có thể tạo một adapter khác vẫn thực hiện PdfCanvas. PdfRenderer và các Shape không cần thay đổi nếu hợp đồng PdfCanvas giữ nguyên.

Adapter cũng là nơi phù hợp để chuyển đổi exception của thư viện, chuẩn hóa mã lỗi, xử lý quy ước tọa độ và quản lý khác biệt về vòng đời. Chỉ đưa những chuyển đổi cần thiết vào adapter; không chuyển quy tắc nghiệp vụ của Shape xuống đây.

## 6. Phân biệt trách nhiệm Bridge và Adapter

Hai mẫu có thể xuất hiện cùng nhau nhưng không thay thế nhau:

| Câu hỏi | Bridge | Adapter bên trong ConcreteImplementor |
|---|---|---|
| Vấn đề giải quyết | Tách hai chiều biến thể để chúng phát triển độc lập | Làm API có sẵn tương thích với một hợp đồng mà thành phần cần |
| Phạm vi | Cấu trúc chính của abstraction và implementor | Ranh giới tích hợp với thư viện cũ |
| Trong ví dụ | Shape kết hợp với Renderer | LegacyPdfKitAdapter chuyển PdfCanvas sang LegacyPdfKit |
| Lý do thay đổi | Loại hình và cách biểu diễn thay đổi riêng | API thư viện, phiên bản hoặc quy ước tích hợp thay đổi |
| Client biết gì? | Client làm việc với Shape | PdfRenderer làm việc với PdfCanvas; không biết API cũ |

Bridge được thiết kế để tách hai chiều ngay trong cấu trúc của ứng dụng. Adapter thường được đưa vào khi cần dùng một thành phần đã có nhưng giao diện của nó không khớp với giao diện mong đợi.

Trong ví dụ này:

- **Shape** không phụ thuộc vào LegacyPdfKit.
- **Renderer** không nhắc đến kiểu dữ liệu của thư viện PDF.
- **PdfRenderer** thực hiện Renderer và dùng PdfCanvas.
- **LegacyPdfKitAdapter** thực hiện PdfCanvas, đồng thời giữ tham chiếu đến thư viện cũ.

Như vậy, Adapter không phải là mối nối Bridge giữa Shape và Renderer. Nó là một lớp tích hợp được composition bên trong PdfRenderer.

## 7. Một lựa chọn khác: Adapter trực tiếp thực hiện Renderer

Nếu việc tích hợp rất đơn giản, Adapter có thể trực tiếp thực hiện implementor contract:

~~~java
final class LegacyPdfRendererAdapter implements Renderer {
    private final LegacyPdfKit legacy;

    LegacyPdfRendererAdapter(LegacyPdfKit legacy) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
    }

    @Override
    public byte[] renderCircle(
            double centerX, double centerY, double radius) {
        // Chuyển trực tiếp tham số của Renderer sang API thư viện.
        // Phần thân cụ thể phụ thuộc vào SDK PDF được tích hợp.
        throw new UnsupportedOperationException("Illustrative adapter");
    }

    @Override
    public byte[] renderRectangle(
            double x, double y, double width, double height) {
        throw new UnsupportedOperationException("Illustrative adapter");
    }
}
~~~

Trong cấu trúc này, adapter vừa là Adapter vừa đóng vai trò ConcreteImplementor của Bridge vì nó trực tiếp thực hiện Renderer. Cách này hợp lý khi lớp chuyển đổi nhỏ và không cần một tầng điều phối riêng.

Bài học chính dùng một PdfRenderer riêng vì nó còn có trách nhiệm chuyển hình học, quản lý vòng đời trang và điều phối nhiều thao tác. PdfCanvas giúp cô lập phần tích hợp với thư viện. Chọn một tầng hay hai tầng dựa trên số trách nhiệm và độ phức tạp thật; tránh tạo thêm adapter chỉ để tăng số lớp.

## 8. Đặt Adapter ở đúng nơi trong quá trình wiring

Factory hoặc composition root là nơi phù hợp để tạo chuỗi đối tượng cụ thể:

~~~java
static Renderer createPdfRenderer() {
    LegacyPdfKit library = new LegacyPdfKit();
    PdfCanvas canvas = new LegacyPdfKitAdapter(library);
    return new PdfRenderer(canvas);
}
~~~

Sau đó, client chỉ nhận Renderer:

~~~java
Renderer renderer = createPdfRenderer();
Shape shape = new Circle(renderer, 100, 120, 30);
byte[] document = shape.draw();
~~~

Không nên để Circle tự tạo PdfRenderer hoặc LegacyPdfKitAdapter. Nếu làm vậy, abstraction sẽ biết công nghệ cụ thể và khó thay renderer trong các môi trường khác nhau.

Việc tạo adapter ở composition root cũng giúp kiểm thử. Có thể truyền một PdfCanvas giả lập vào PdfRenderer để kiểm tra thao tác và thứ tự gọi mà không cần tải thư viện PDF thật. Có thể truyền một Renderer giả lập vào Circle để kiểm tra dữ liệu hình học được chuyển đúng.

## 9. Kiểm thử hai ranh giới riêng

Vì Bridge và Adapter có trách nhiệm khác nhau, nên kiểm tra chúng theo hai nhóm.

### Kiểm thử hợp đồng Bridge

- Cùng một Circle có thể được ghép với SvgRenderer hoặc PdfRenderer.
- Rectangle cũng có thể dùng các renderer hợp lệ.
- Shape chỉ gọi các phương thức của Renderer.
- Thêm một renderer không yêu cầu sửa Circle hoặc Rectangle.

### Kiểm thử chuyển đổi của Adapter

- Tọa độ trái/trên và kích thước được chuyển thành đúng hai góc.
- Màu #RRGGBB được chuyển thành số ARGB với alpha phù hợp.
- Kích thước trang được truyền đúng khi tạo trang.
- finishPage chuyển sang thao tác hoàn tất đúng của thư viện.
- abortPage hủy phiên đang mở.
- Lỗi từ thư viện được chuyển thành lỗi có ý nghĩa theo hợp đồng nội bộ.

### Kiểm thử tích hợp

- Tạo PdfRenderer với LegacyPdfKitAdapter và thực hiện vẽ một hình.
- Xác nhận dữ liệu đầu ra được trả về sau khi hoàn tất.
- Cố ý làm một thao tác thất bại và xác nhận trang được hủy.
- Thay adapter bằng một adapter cho thư viện PDF khác nhưng vẫn thực hiện PdfCanvas; PdfRenderer không cần biết thay đổi đó.

Không nên chỉ kiểm tra rằng lớp Adapter có đủ phương thức để biên dịch. Phải kiểm tra ý nghĩa của phép chuyển đổi, vì lỗi tọa độ hoặc màu sắc có thể vẫn tạo đầu ra hợp lệ về mặt cú pháp nhưng sai hình ảnh.

## 10. Quản lý lỗi và vòng đời thư viện

Adapter thường phải xử lý những khác biệt ngoài chữ ký phương thức:

- **Exception:** Thư viện cũ có thể ném exception riêng. Adapter có thể chuyển chúng thành lỗi thuộc hợp đồng PdfCanvas, giữ nguyên nguyên nhân gốc.
- **Tài nguyên:** Thư viện có thể giữ file, stream hoặc native handle. Cần xác định Adapter hay factory chịu trách nhiệm đóng chúng.
- **Trạng thái:** Thư viện có thể yêu cầu mở trang trước khi vẽ. Adapter phải tuân thủ thứ tự và giữ trạng thái phiên nhất quán.
- **Đơn vị:** Thư viện có thể dùng pixel, point hoặc tọa độ hai góc. Adapter phải chuyển đổi theo một quy ước được ghi rõ.
- **Thread safety:** Thư viện cũ có thể không an toàn khi nhiều luồng dùng chung. Adapter không tự động giải quyết vấn đề đó; cần đồng bộ hoặc tạo phiên/thể hiện riêng theo request.

Trong ví dụ, PdfRenderer gọi abortPage khi thao tác vẽ hoặc hoàn tất thất bại. Adapter chuyển lời gọi này thành discardSheet. Với SDK thật, hãy xác minh rằng thao tác hủy an toàn khi trang chưa được tạo xong và không làm mất tài nguyên của phiên khác.

Nếu adapter sở hữu thư viện cũ, có thể triển khai AutoCloseable và đóng thư viện tại nơi quản lý vòng đời. Nếu thư viện được chia sẻ từ bên ngoài, Adapter không nên tự ý đóng nó khi không phải chủ sở hữu.

## 11. Dấu hiệu thiết kế sai

- **Shape biết thư viện cũ.** Nếu Circle import LegacyPdfKit hoặc nhận một đối tượng của thư viện, ranh giới Bridge đã bị rò rỉ.
- **Renderer contract chứa kiểu của SDK.** Ví dụ Renderer nhận LegacyPaint hoặc LegacyPage. Hợp đồng triển khai không còn độc lập với thư viện.
- **Adapter chứa quy tắc hình học nghiệp vụ.** Chuyển bán kính thành dữ liệu hình học thuộc PdfRenderer hoặc Shape; Adapter chỉ nên chuyển cách gọi và biểu diễn theo API thư viện.
- **PdfRenderer tự gọi nhiều API cũ trực tiếp.** Nếu mỗi phương thức chứa logic tọa độ, màu, tên lệnh và vòng đời riêng, phần chuyển đổi chưa được cô lập.
- **Adapter trở thành một lớp trung gian rỗng.** Nếu nó chỉ chuyển tiếp cùng tên, cùng tham số và không tạo ranh giới hữu ích, có thể không cần Adapter.
- **Tạo Adapter cho mọi ConcreteImplementor theo cùng một khuôn không cần thiết.** Chỉ dùng Adapter nơi có API cần chuyển đổi.
- **Một Adapter cố hỗ trợ nhiều API không liên quan.** Hãy giữ mỗi adapter tập trung vào một adaptee hoặc một nhóm API có cùng mục đích.

## 12. Tự kiểm tra

**Tình huống A:** Shape gọi Renderer. PdfRenderer gọi PdfCanvas. LegacyPdfKitAdapter thực hiện PdfCanvas và gọi thư viện PDF cũ. Đâu là mối nối Bridge, đâu là Adapter?

**Gợi ý:** Shape đến Renderer là mối nối Bridge. LegacyPdfKitAdapter chuyển PdfCanvas sang API LegacyPdfKit là Adapter.

**Tình huống B:** Thư viện PDF cũ nhận tọa độ hai góc, còn PdfCanvas nhận vị trí và kích thước. Lớp nào nên tính góc phải và góc dưới?

**Gợi ý:** Adapter nên thực hiện chuyển đổi vì đó là khác biệt biểu diễn giữa hai API. PdfRenderer tiếp tục làm việc với PdfCanvas theo hợp đồng ổn định.

**Tình huống C:** Một thư viện mới có API hoàn toàn khớp PdfCanvas. Có cần tạo Adapter không?

**Gợi ý:** Không nhất thiết. Có thể dùng trực tiếp nếu phụ thuộc đó phù hợp với kiến trúc. Adapter chỉ có ích khi cần chuyển đổi hoặc cô lập một giao diện không tương thích.

**Tình huống D:** Khi thêm một thư viện PDF mới, nhóm phải sửa Circle và Rectangle. Điều đó cho thấy vấn đề ở đâu?

**Gợi ý:** Chi tiết thư viện đã rò rỉ qua ranh giới Bridge. Giữ Renderer ổn định, tạo một ConcreteImplementor mới hoặc thay adapter nội bộ của PdfRenderer để bọc thư viện mới.

Khi dùng Adapter bên trong ConcreteImplementor, hãy xác định trước hợp đồng Bridge mà abstraction cần, sau đó xác định cổng nội bộ mà concrete implementor cần để thực hiện hợp đồng. Đặt Adapter tại ranh giới với thư viện có sẵn, nơi nó chuyển đổi chữ ký, tham số, đơn vị, trạng thái và lỗi. Cấu trúc này giữ cho các lớp nghiệp vụ độc lập với API cũ, đồng thời cho phép thay thư viện mà không làm thay đổi cách Bridge kết nối hai chiều biến thể.
