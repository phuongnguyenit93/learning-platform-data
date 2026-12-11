# Dùng instanceof hoặc ép kiểu backend trong abstraction để xử lý ngoại lệ thiết kế

Trong mẫu **Bridge**, abstraction chỉ nên biết hợp đồng implementation mà nó sử dụng. Concrete implementor chịu trách nhiệm thực hiện hợp đồng bằng công nghệ cụ thể. Nếu abstraction liên tục kiểm tra `instanceof`, ép kiểu sang `SvgRenderer`, `JdbcBackend` hoặc một lớp nhà cung cấp rồi mới quyết định cách xử lý, hai chiều đã bị ghép chặt trở lại.

Một lần kiểm tra kiểu cụ thể có thể giải quyết nhanh một ngoại lệ trước mắt. Nhưng khi thêm backend, thay thư viện hoặc đổi cách lắp ghép, các nhánh kiểm tra sẽ lan rộng qua abstraction. Thiết kế mất khả năng thay thế implementation, và số trường hợp cần kiểm thử tăng theo từng tổ hợp. Cách xử lý bền vững là đưa hành vi chung vào implementor contract, mô hình hóa khả năng tùy chọn bằng interface riêng, hoặc đặt chính sách lựa chọn ở composition root.

## 1. Dấu hiệu abstraction đang phụ thuộc concrete backend

Giả sử ứng dụng vẽ có `Shape` là abstraction và `Renderer` là implementor. Ứng dụng hỗ trợ SVG và raster. Một lớp shape có thể chứa mã như sau:

```java
void draw() {
    if (renderer instanceof SvgRenderer) {
        ((SvgRenderer) renderer).drawCircleAsSvg(x, y, radius);
    } else if (renderer instanceof RasterRenderer) {
        ((RasterRenderer) renderer).paintCirclePixels(x, y, radius);
    } else {
        throw new IllegalStateException("Renderer chưa được hỗ trợ");
    }
}
```

Đoạn mã này có một số dấu hiệu cảnh báo:

- `Shape` biết tên lớp cụ thể của từng renderer.
- Abstraction phải biết cách mỗi backend thực hiện cùng một ý định nghiệp vụ.
- Thêm `PdfRenderer` buộc sửa `Shape` hoặc mọi lớp shape có nhánh tương tự.
- Đổi tên hoặc thay thư viện của renderer có thể làm mã abstraction không biên dịch.
- Một implementation mới có thể được truyền vào constructor nhưng lại bị từ chối ở nhánh `else`.

Vấn đề không nằm ở cú pháp `instanceof` tự thân. Vấn đề là abstraction dùng kiểu concrete để quyết định hành vi mà đáng ra phải được biểu diễn qua hợp đồng ủy quyền.

## 2. Vì sao kiểm tra và ép kiểu backend làm hỏng lợi ích của Bridge?

### Phụ thuộc ngược vào chi tiết triển khai

Abstraction cấp cao cần phụ thuộc vào interface ổn định. Khi nó import `SvgRenderer`, `RasterRenderer` hoặc `VendorPdfEngine`, chi tiết triển khai đã lọt vào phía cần được bảo vệ khỏi thay đổi công nghệ.

```mermaid
flowchart TD
    A[Shape abstraction] --> B{instanceof backend?}
    B --> C[SvgRenderer]
    B --> D[RasterRenderer]
    B --> E[PdfRenderer]
    C --> F[API SVG cụ thể]
    D --> G[API pixel cụ thể]
    E --> H[API PDF cụ thể]
```

Mỗi backend mới tạo thêm một nhánh và thêm một lý do để sửa abstraction. Bridge lúc này chỉ còn là tên gọi; hai chiều biến thể không còn độc lập.

### Vi phạm nguyên tắc mở rộng

Khi thêm implementation, ta mong muốn thêm một concrete implementor mới và lắp ghép nó ở nơi khởi tạo. Nếu phải mở từng abstraction để thêm `if (renderer instanceof NewRenderer)`, việc mở rộng vẫn yêu cầu sửa mã đã ổn định.

### Làm tăng số tổ hợp cần kiểm thử

Giả sử có bốn loại shape và ba renderer. Nếu mỗi shape chứa nhánh riêng cho từng renderer, cần kiểm tra nhiều đường đi chéo: shape nào nhận biết renderer nào, nhánh nào hỗ trợ, nhánh nào báo lỗi. Thêm renderer thứ tư làm số nhánh cần rà soát tăng ở mọi shape.

### Che giấu hợp đồng chưa rõ ràng

Một nhánh `instanceof` thường xuất hiện vì interface chưa mô tả đúng thao tác cần thiết, hoặc vì một backend có capability riêng chưa được mô hình hóa. Thêm nhánh kiểm tra kiểu chỉ che dấu thiếu sót của hợp đồng, không giải quyết nguyên nhân.

## 3. Đặt thao tác chung vào implementor contract

Nếu mọi renderer đều có thể vẽ hình tròn và hình chữ nhật, hãy diễn tả hai thao tác đó trong interface chung. Shape chỉ gửi hình học; renderer tự quyết định cách tạo SVG, pixel hoặc PDF.

```java
record CircleGeometry(double centerX, double centerY, double radius) {}

record RectangleGeometry(double x, double y, double width, double height) {}

interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}
```

Abstraction không cần biết renderer đang hoạt động là lớp nào:

```java
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final CircleGeometry geometry;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Bán kính phải dương");
        }
        geometry = new CircleGeometry(x, y, radius);
    }

    @Override
    public void draw() {
        renderer().drawCircle(geometry);
    }
}

final class Rectangle extends Shape {
    private final RectangleGeometry geometry;

    Rectangle(Renderer renderer, double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Kích thước phải dương");
        }
        geometry = new RectangleGeometry(x, y, width, height);
    }

    @Override
    public void draw() {
        renderer().drawRectangle(geometry);
    }
}
```

Các concrete implementor thực hiện hợp đồng theo công nghệ riêng:

```java
final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.printf(
            "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />%n",
            circle.centerX(), circle.centerY(), circle.radius()
        );
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.printf(
            "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />%n",
            rectangle.x(), rectangle.y(), rectangle.width(), rectangle.height()
        );
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.println("Rasterize circle: " + circle);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.println("Rasterize rectangle: " + rectangle);
    }
}
```

Ở ví dụ minh họa, `RasterRenderer` ghi thông tin thay vì thực hiện rasterization thật. Trong ứng dụng thực tế, phần thân phương thức sẽ gọi thư viện đồ họa hoặc API thiết bị. Điều quan trọng là mọi renderer cùng cung cấp ý nghĩa của `drawCircle` và `drawRectangle`.

Thêm `PdfRenderer` giờ chỉ cần triển khai `Renderer`. Không phải sửa `Circle`, `Rectangle` hay `Shape`.

## 4. Khi backend có capability riêng, đừng ép mọi lớp vào interface khổng lồ

Không phải mọi implementation đều có cùng mọi khả năng. Ví dụ, một số renderer hỗ trợ vẽ theo layer, một số chỉ xuất một bề mặt phẳng. Nếu thêm `beginLayer()` vào `Renderer`, các backend không hỗ trợ có thể phải viết phương thức rỗng hoặc ném `UnsupportedOperationException`.

Đó là dấu hiệu cần tách capability riêng:

```java
interface LayeredRenderer extends Renderer {
    void beginLayer(String name);
    void endLayer();
}
```

Một abstraction thật sự cần layer có thể yêu cầu `LayeredRenderer` ngay từ constructor:

```java
final class LayeredDocument {
    private final LayeredRenderer renderer;

    LayeredDocument(LayeredRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    void drawLayer(String name, CircleGeometry circle) {
        renderer.beginLayer(name);
        try {
            renderer.drawCircle(circle);
        } finally {
            renderer.endLayer();
        }
    }
}
```

`LayeredDocument` không nhận một `Renderer` bất kỳ rồi kiểm tra `instanceof LayeredRenderer` khi chạy. Hợp đồng kiểu đã thể hiện rõ khả năng bắt buộc. Nếu một backend không hỗ trợ layer, nó không thể được truyền vào constructor này.

### Chọn đúng nơi sở hữu capability

| Nhu cầu | Cách mô hình hóa |
|---|---|
| Tất cả renderer đều vẽ được hình tròn | Đưa `drawCircle` vào `Renderer`. |
| Chỉ một nhóm renderer hỗ trợ layer và một abstraction cần layer | Tạo `LayeredRenderer` và abstraction yêu cầu interface đó. |
| Khả năng tùy chọn được phát hiện lúc kết nối thiết bị | Trả về một capability descriptor có kiểu rõ ràng từ factory/connection boundary; không ép kiểu backend trong nghiệp vụ. |
| Backend không hỗ trợ thao tác bắt buộc | Từ chối tổ hợp lúc cấu hình hoặc trả lỗi capability rõ ràng trước khi chạy workflow. |

Không nên tách interface cho mọi cờ cấu hình nhỏ. Một capability riêng có ích khi nó đại diện cho một nhóm thao tác có ý nghĩa, có thể được kiểm thử và được một abstraction cụ thể yêu cầu.

## 5. Đặt lựa chọn implementation ở composition root

Abstraction không nên tự quyết định lớp concrete dựa trên chuỗi cấu hình hoặc `instanceof`. Composition root, factory hoặc dependency injection container là nơi biết cấu hình ứng dụng và tạo đúng implementation.

```java
enum RenderFormat {
    SVG,
    RASTER
}

final class RendererFactory {
    Renderer create(RenderFormat format) {
        return switch (format) {
            case SVG -> new SvgRenderer();
            case RASTER -> new RasterRenderer();
        };
    }
}

public class DrawingApplication {
    public static void main(String[] args) {
        RendererFactory factory = new RendererFactory();
        Renderer renderer = factory.create(RenderFormat.SVG);

        Shape circle = new Circle(renderer, 40, 30, 12);
        circle.draw();
    }
}
```

Factory có thể chọn lớp cụ thể vì nó nằm ở ranh giới lắp ghép và có trách nhiệm tạo đối tượng. Sau khi được tạo, đối tượng được truyền qua interface `Renderer`. `Shape` không nhận `RenderFormat`, không import `SvgRenderer` và không chứa switch chọn backend.

Nếu hệ thống có plugin hoặc backend được đăng ký động, factory có thể dùng registry ánh xạ `RenderFormat` sang provider. Việc tra cứu và báo lỗi cấu hình vẫn nằm ở composition boundary; abstraction chỉ nhận một `Renderer` hợp lệ.

## 6. Chuyển lỗi backend thành lỗi theo hợp đồng

Một lý do khác khiến abstraction kiểm tra kiểu là mỗi backend ném một loại exception riêng. Ví dụ, abstraction bắt `SvgWriteException` cho SVG và `RasterMemoryException` cho raster để xử lý khác nhau.

Nếu client cần hiểu lỗi theo ý nghĩa chung, concrete implementor nên chuyển lỗi kỹ thuật thành loại lỗi theo hợp đồng:

```java
enum RenderFailureKind {
    INVALID_GEOMETRY,
    RESOURCE_EXHAUSTED,
    OUTPUT_UNAVAILABLE,
    INTERNAL_FAILURE
}

final class RenderException extends RuntimeException {
    private final RenderFailureKind kind;

    RenderException(
        RenderFailureKind kind,
        String message,
        Throwable cause
    ) {
        super(message, cause);
        this.kind = kind;
    }

    RenderFailureKind kind() {
        return kind;
    }
}
```

Concrete implementor chịu trách nhiệm ánh xạ exception riêng của thư viện:

```java
// Pseudocode bên trong một concrete renderer:
try {
    svgLibrary.write(document);
} catch (SvgLibraryOutOfMemoryException error) {
    throw new RenderException(
        RenderFailureKind.RESOURCE_EXHAUSTED,
        "Không đủ bộ nhớ để kết xuất tài liệu",
        error
    );
} catch (SvgLibraryException error) {
    throw new RenderException(
        RenderFailureKind.OUTPUT_UNAVAILABLE,
        "Không thể ghi tài liệu SVG",
        error
    );
}
```

Abstraction hoặc client có thể phản ứng theo `RenderFailureKind` mà không biết thư viện nào đã ném exception. Giữ `cause` để log và chẩn đoán. Không nên bắt mọi `RuntimeException` rồi trả về thành công hoặc một kết quả rỗng, vì điều đó che giấu lỗi và làm sai semantics của hợp đồng.

Nếu lỗi là đặc thù và chỉ có ý nghĩa với một backend, hãy giữ nó trong concrete implementation hoặc cung cấp một API chẩn đoán riêng ở ranh giới vận hành. Đừng làm ô nhiễm implementor contract bằng toàn bộ exception hierarchy của nhà cung cấp.

## 7. Khi nào kiểm tra kiểu vẫn có thể hợp lý?

Không cần biến `instanceof` thành điều cấm tuyệt đối. Kiểm tra kiểu có thể phù hợp khi đang xử lý một tập kiểu đóng đã được mô hình hóa rõ, hoặc ở ranh giới nơi hệ thống cần phân loại đối tượng trước khi lắp ghép.

Các trường hợp có thể hợp lý:

- Composition root nhận một cấu hình/plugin không đồng nhất và cần xác thực loại trước khi đăng ký.
- Một parser xử lý cây cú pháp hoặc tập sự kiện có các biến thể dữ liệu đóng, mỗi biến thể có payload khác nhau.
- Code migration hoặc compatibility layer cần nhận diện lớp legacy để chuyển sang abstraction mới.
- Một công cụ chẩn đoán hoặc telemetry cần ghi nhận loại implementation thực tế, nhưng không dùng loại đó để thay đổi semantics nghiệp vụ.

Các trường hợp nên tránh:

- `Shape.draw()` kiểm tra `SvgRenderer` hay `RasterRenderer` để chọn thuật toán vẽ.
- `Report.export()` ép kiểu `JdbcReportSink` để tự quản lý transaction SQL.
- `RemoteControl.volumeUp()` kiểm tra `Television` hay `Radio` để thay đổi cách tăng âm lượng.
- Abstraction bắt exception riêng của backend để chọn nhánh nghiệp vụ khác nhau.

Một câu hỏi review hữu ích: **nếu ngày mai thêm một concrete implementor mới, có phải sửa lớp abstraction này không?** Nếu có, hãy kiểm tra xem một thao tác chung, capability interface, refined abstraction hoặc adapter có thể thay thế nhánh kiểm tra kiểu hay không.

## 8. Phân biệt vấn đề Bridge với Strategy và Adapter

Một số nhánh `instanceof` xuất hiện vì một thiết kế đang gộp nhiều vấn đề. Cần chọn đúng cấu trúc để tránh thay một loại ghép chặt bằng một loại khác.

| Vấn đề | Hướng thiết kế phù hợp | Lý do |
|---|---|---|
| Shape và renderer có hai chiều biến thể độc lập | Bridge | Tách hai hierarchy và ghép bằng composition. |
| Một hành vi có nhiều thuật toán thay thế cho cùng trách nhiệm | Strategy | Context ủy quyền cho thuật toán được chọn. |
| API backend cũ không khớp implementor interface | Adapter | Chuyển đổi API cũ sang hợp đồng mà abstraction cần. |
| Chỉ một abstraction có thêm capability đặc thù | Refined abstraction + capability interface | Biểu diễn yêu cầu bằng kiểu thay vì ép kiểu concrete. |
| Chọn backend theo cấu hình | Factory/composition root | Tập trung quyết định lắp ghép tại ranh giới ứng dụng. |

Nếu `PdfRenderer` có API khác `Renderer`, hãy dùng Adapter để triển khai `Renderer`. Nếu cách chọn thuật toán nén thay đổi độc lập với renderer, Strategy có thể là collaborator riêng bên trong concrete renderer. Không nên để `Shape` biết các chi tiết này.

## 9. Kiểm thử để phát hiện phụ thuộc concrete bị rò rỉ

Kiểm thử nên chứng minh abstraction chỉ sử dụng implementor contract và các concrete implementor có thể thay thế trong những trường hợp hợp lệ.

### Unit test abstraction bằng fake implementor

```java
final class CapturingRenderer implements Renderer {
    CircleGeometry circle;
    RectangleGeometry rectangle;

    @Override
    public void drawCircle(CircleGeometry value) {
        circle = value;
    }

    @Override
    public void drawRectangle(RectangleGeometry value) {
        rectangle = value;
    }
}

// Trong test:
CapturingRenderer fake = new CapturingRenderer();
Shape shape = new Circle(fake, 10, 20, 5);
shape.draw();

assertEquals(new CircleGeometry(10, 20, 5), fake.circle);
```

Bài test này xác nhận `Circle` gửi đúng dữ liệu qua hợp đồng. Nó không cần biết SVG hay raster.

### Contract test cho từng concrete implementor

Với mỗi renderer, kiểm tra cùng các bảo đảm chung: hình hợp lệ được xử lý, tọa độ và kích thước được diễn giải theo cùng quy ước, lỗi được chuyển theo hợp đồng và tài nguyên được đóng đúng vòng đời. Những chi tiết định dạng riêng như XML escaping hoặc DPI có thể có test chuyên biệt cho backend đó.

### Kiểm tra không có phụ thuộc ngược

- Xem import của package abstraction; nó không nên import package concrete renderer.
- Tìm các nhánh `instanceof`, cast và `getClass()` trong abstraction.
- Kiểm tra constructor và field của abstraction chỉ yêu cầu implementor interface hoặc capability interface cần thiết.
- Thêm một fake implementor mới trong test. Nếu phải sửa abstraction để fake được chấp nhận, hợp đồng có thể chưa đúng.
- Kiểm tra factory từ chối cấu hình không hợp lệ trước khi tạo object graph.

Có thể dùng quy tắc kiến trúc hoặc static analysis để ngăn package abstraction phụ thuộc package implementation. Quy tắc đó nên kiểm tra chiều phụ thuộc, không cấm `instanceof` trên toàn bộ codebase.

## 10. Quy trình refactor khi đã có nhiều nhánh instanceof

Khi một abstraction đã chứa nhiều nhánh kiểm tra backend, hãy chuyển từng nhóm hành vi theo thứ tự:

1. Liệt kê mọi `instanceof`, cast và `getClass()` trong abstraction; ghi hành vi mà mỗi nhánh đang thực hiện.
2. Gom các nhánh có cùng ý nghĩa thành một thao tác chung mà abstraction cần.
3. Bổ sung thao tác đó vào implementor contract và triển khai ở tất cả concrete implementor.
4. Nếu chỉ một nhóm backend hỗ trợ thao tác, tách capability interface và tạo refined abstraction yêu cầu capability đó.
5. Chuyển logic đặc thù của SDK/giao thức vào concrete implementor hoặc Adapter.
6. Chuyển lựa chọn lớp cụ thể sang factory/composition root.
7. Viết unit test abstraction với fake, contract tests cho từng implementor và test tổ hợp quan trọng.
8. Xóa nhánh kiểm tra kiểu sau khi caller và mọi backend đã dùng hợp đồng mới.
9. Thêm quy tắc kiến trúc để ngăn phụ thuộc concrete quay trở lại.

Đừng xóa nhánh `instanceof` trước khi xác định hành vi mà nó đang bảo vệ. Một số nhánh có thể đang thực hiện quy tắc nghiệp vụ thật hoặc bảo vệ giới hạn capability. Hãy chuyển trách nhiệm đó sang đúng abstraction hoặc hợp đồng trước khi bỏ code cũ.

## 11. Những lỗi thiết kế thường gặp

- **Ép kiểu rồi gọi API riêng:** abstraction phải biết lớp cụ thể và không thể thay implementation tự do.
- **Dùng `else` cho backend chưa biết:** implementation mới hợp lệ bị từ chối dù triển khai đúng interface.
- **Thêm default method rỗng để né sửa backend:** hợp đồng trở nên mơ hồ; client tưởng thao tác đã xảy ra dù backend không làm gì.
- **Ném `UnsupportedOperationException` cho capability không phổ quát:** dấu hiệu interface quá rộng hoặc abstraction yêu cầu sai hợp đồng.
- **Đưa capability tùy chọn vào interface chung:** mọi backend phải giả vờ hỗ trợ hoặc tạo nhánh kiểm tra ở caller.
- **Dùng `instanceof` trong factory và cho rằng toàn bộ vấn đề đã giải quyết:** factory có thể chọn implementation, nhưng abstraction vẫn cần phụ thuộc interface và không chứa nhánh concrete.
- **Chuyển exception backend lên abstraction:** client bị buộc biết thư viện hoặc giao thức cụ thể.
- **Ẩn lỗi bằng fallback không rõ nghĩa:** trả về kết quả rỗng hoặc âm thầm bỏ qua thao tác làm vi phạm hợp đồng.
- **Tạo quá nhiều capability interface nhỏ:** interface chỉ nên tồn tại khi biểu diễn một khả năng có ý nghĩa và được client thực sự yêu cầu.

## 12. Checklist review

Trước khi chấp nhận một Bridge implementation, hãy kiểm tra:

- Abstraction chỉ giữ implementor interface hoặc capability interface cần thiết.
- Không có cast sang concrete backend để chọn cách thực hiện thao tác chung.
- Mọi concrete implementor tuân thủ cùng semantics, không chỉ cùng chữ ký phương thức.
- Khả năng không phổ quát được mô hình hóa rõ ràng, không dùng phương thức rỗng.
- Lỗi công nghệ được chuyển thành lỗi theo hợp đồng ở phía concrete implementor.
- Factory hoặc dependency injection chịu trách nhiệm tạo và chọn lớp cụ thể.
- Có unit test abstraction, contract tests implementor và integration tests backend phù hợp.
- Thêm một backend mới không yêu cầu sửa các abstraction hiện có.

## 13. Tự kiểm tra

**Tình huống A:** `Circle.draw()` kiểm tra `renderer instanceof SvgRenderer` để tạo thẻ `<circle>`, còn với `RasterRenderer` thì vẽ pixel. Có vấn đề gì?

**Gợi ý trả lời:** Shape biết chi tiết concrete renderer và đang chọn cách thực hiện theo backend. Đưa `drawCircle(geometry)` vào `Renderer`; mỗi concrete implementor tự chuyển hình học thành đầu ra của nó.

**Tình huống B:** Chỉ PDF renderer hỗ trợ nhúng font. Có nên thêm `embedFont()` vào `Renderer` và để SVG/raster triển khai phương thức rỗng không?

**Gợi ý trả lời:** Không. Nếu nhúng font là capability mà một abstraction cụ thể cần, tạo `FontEmbeddingRenderer` hoặc một capability contract phù hợp. Abstraction yêu cầu capability ngay từ lúc lắp ghép.

**Tình huống C:** Ứng dụng cần chọn SVG hay raster theo cấu hình người dùng. Có cần `Shape` kiểm tra kiểu renderer để quyết định không?

**Gợi ý trả lời:** Không. Factory hoặc composition root đọc cấu hình, tạo `SvgRenderer` hoặc `RasterRenderer`, rồi truyền qua `Renderer`.

**Tình huống D:** `SvgRenderer` ném `SvgLibraryException`, còn `RasterRenderer` ném `BitmapAllocationException`. Abstraction cần bắt cả hai loại không?

**Gợi ý trả lời:** Không nếu chúng biểu diễn các lỗi theo cùng ý nghĩa ở cấp ứng dụng. Mỗi concrete implementor chuyển lỗi công nghệ thành `RenderException` hoặc kết quả lỗi theo hợp đồng và giữ nguyên nguyên nhân gốc.

**Tình huống E:** Một plugin registry nhận nhiều object plugin và dùng `instanceof RendererProvider` để xác định plugin nào cung cấp renderer. Đây có nhất thiết là lỗi Bridge không?

**Gợi ý trả lời:** Không nhất thiết. Registry ở ranh giới lắp ghép có thể kiểm tra kiểu provider để đăng ký plugin. Điều cần tránh là để abstraction nghiệp vụ kiểm tra lớp concrete backend nhằm thay đổi cách thực hiện.

Bridge chỉ phát huy tác dụng khi abstraction ủy quyền qua một hợp đồng có ý nghĩa và không phụ thuộc vào danh tính concrete implementor. Khi gặp nhánh `instanceof` hoặc ép kiểu backend, hãy tìm hành vi chung đang thiếu trong interface, capability nào cần tách riêng và quyết định nào thuộc composition root. Nhờ đó có thể thêm hoặc thay backend mà không phải sửa logic cấp cao mỗi lần công nghệ thay đổi.
