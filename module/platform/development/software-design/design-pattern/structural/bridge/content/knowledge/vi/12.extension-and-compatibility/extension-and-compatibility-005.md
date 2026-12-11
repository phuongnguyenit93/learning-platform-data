# Kiểm tra và từ chối sớm tổ hợp abstraction với implementation không hợp lệ

Bridge cho phép một abstraction làm việc với nhiều implementor thông qua composition. Tuy nhiên, không phải mọi tổ hợp đều hợp lệ. Một hình văn bản cần renderer hỗ trợ văn bản; một hình đường dẫn cần renderer hỗ trợ đường dẫn. Nếu ghép sai, lỗi nên được phát hiện ngay tại nơi lắp ghép đối tượng, trước khi client sử dụng abstraction hoặc hệ thống thực hiện tác vụ có tác động bên ngoài.

Bài học này trình bày cách mô tả capability của implementor, kiểm tra tính tương thích ở thời điểm biên dịch và lúc chạy, rồi từ chối tổ hợp sai bằng thông báo rõ ràng. Ví dụ dùng các hình và bộ kết xuất để làm rõ sự khác nhau giữa một concrete implementor hợp lệ cho một loại abstraction và một implementor không cung cấp năng lực mà abstraction yêu cầu.

## 1. Vì sao cần kiểm tra tính tương thích?

Giả sử ứng dụng vẽ có hai loại hình:

- `PathShape` mô tả đường dẫn bằng các điểm và trạng thái đóng/mở.
- `TextShape` mô tả nhãn bằng nội dung, vị trí và cỡ chữ.

Ứng dụng cũng có nhiều renderer:

- `SvgRenderer` có thể kết xuất cả đường dẫn lẫn văn bản.
- `PlotterRenderer` chỉ gửi lệnh đường dẫn đến máy vẽ.
- `TextOnlyRenderer` chỉ tạo nội dung văn bản để hiển thị hoặc kiểm tra.

Nếu mọi abstraction chỉ nhận một kiểu chung như `Renderer`, client có thể truyền bất kỳ renderer nào vào bất kỳ hình nào. Một tổ hợp như `TextShape + PlotterRenderer` có thể được tạo thành công dù renderer không có thao tác kết xuất văn bản. Lỗi chỉ xuất hiện muộn hơn khi gọi `draw()`, có thể sau khi một phần công việc đã được thực hiện.

Ta cần xác định năng lực mà mỗi abstraction yêu cầu và bảo đảm implementor cung cấp đủ năng lực đó trước khi tạo hoặc công bố đối tượng.

## 2. Lập ma trận tương thích trước khi wiring

Ma trận dưới đây mô tả năng lực của các renderer trong ví dụ:

| Abstraction | `SvgRenderer` | `PlotterRenderer` | `TextOnlyRenderer` |
|---|---:|---:|---:|
| `PathShape` | Hợp lệ | Hợp lệ | Không hợp lệ |
| `TextShape` | Hợp lệ | Không hợp lệ | Hợp lệ |

Tính hợp lệ được quyết định bởi hợp đồng, không phải tên lớp hoặc một phỏng đoán ở client. `SvgRenderer` hiện thực cả hai capability. `PlotterRenderer` chỉ hiện thực capability đường dẫn. `TextOnlyRenderer` chỉ hiện thực capability văn bản.

```mermaid
flowchart TD
    REQUEST[Client yêu cầu tạo Shape] --> RESOLVE[Composition root chọn Renderer]
    RESOLVE --> CHECK{Renderer có capability cần thiết?}
    CHECK -->|Có| BUILD[Tạo Refined Abstraction]
    BUILD --> READY[Trả đối tượng hợp lệ cho client]
    CHECK -->|Không| REJECT[Từ chối ngay với lỗi rõ ràng]
    REJECT --> FIX[Chọn renderer tương thích hoặc đổi yêu cầu]
```

Kiểm tra nên diễn ra trước khi đối tượng được trả cho client. Nếu renderer cần mở kết nối, cấp phát tài nguyên hoặc gửi lệnh đến thiết bị, hãy hoàn tất kiểm tra tương thích trước những side effect đó.

## 3. Mô tả capability bằng interface riêng

Một cách trực tiếp trong Java là chia hợp đồng implementor theo năng lực:

```java
interface Renderer { }

interface PathRenderer extends Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}

interface TextRenderer extends Renderer {
    RenderedArtifact renderText(TextGeometry geometry);
}
```

`Renderer` là kiểu gốc để hệ thống có thể giữ hoặc tra cứu một renderer chưa biết capability cụ thể. `PathRenderer` và `TextRenderer` thể hiện các hợp đồng mà abstraction cần. Một lớp có thể hiện thực một hoặc nhiều capability, tùy khả năng thực tế.

```mermaid
classDiagram
    class Renderer {
        <<Base interface>>
    }
    class PathRenderer {
        <<Capability>>
        +renderPath(geometry)
    }
    class TextRenderer {
        <<Capability>>
        +renderText(geometry)
    }
    class SvgRenderer {
        <<Concrete Implementor>>
    }
    class PlotterRenderer {
        <<Concrete Implementor>>
    }
    class TextOnlyRenderer {
        <<Concrete Implementor>>
    }
    Renderer <|-- PathRenderer
    Renderer <|-- TextRenderer
    PathRenderer <|.. SvgRenderer
    TextRenderer <|.. SvgRenderer
    PathRenderer <|.. PlotterRenderer
    TextRenderer <|.. TextOnlyRenderer
```

Abstraction cũng khai báo rõ capability cần có. `PathShape` nhận `PathRenderer`; `TextShape` nhận `TextRenderer`. Nhờ đó, khi client đã biết kiểu cụ thể, Java có thể từ chối tổ hợp sai ngay lúc biên dịch.

Ví dụ hợp lệ:

```java
PathShape path = new PathShape(new PlotterRenderer(), geometry);
TextShape label = new TextShape(new SvgRenderer(), textGeometry);
```

Ví dụ không hợp lệ vì `PlotterRenderer` không hiện thực `TextRenderer`:

```java
// Lỗi biên dịch: PlotterRenderer không phải là TextRenderer.
TextShape label = new TextShape(new PlotterRenderer(), textGeometry);
```

Kiểm tra kiểu ở compile time là lựa chọn tốt khi tổ hợp được quyết định trong mã nguồn và các kiểu capability đã mô tả đầy đủ ràng buộc.

## 4. Khi lựa chọn renderer chỉ được biết lúc chạy

Trong ứng dụng thực tế, renderer có thể được chọn từ file cấu hình, plugin registry, yêu cầu HTTP hoặc lựa chọn của người dùng. Khi đó, biến giữ renderer thường có kiểu tổng quát `Renderer`, nên compiler chưa biết nó có capability nào.

Ví dụ, registry trả về `Renderer` theo tên cấu hình:

```java
Renderer renderer = registry.find("plotter");
```

Nếu client muốn tạo `TextShape`, hệ thống phải kiểm tra capability lúc chạy. Có thể dùng `instanceof` với pattern matching trong Java 17:

```java
if (!(renderer instanceof TextRenderer textRenderer)) {
    throw new IllegalArgumentException(
        "Renderer được chọn không hỗ trợ kết xuất văn bản"
    );
}

TextShape shape = new TextShape(textRenderer, textGeometry);
```

Sau kiểm tra, biến `textRenderer` có kiểu `TextRenderer`; không cần ép kiểu thủ công. Nếu renderer không phù hợp, factory dừng ngay và trả lỗi có thể xử lý ở nơi cấu hình.

Không nên viết kiểu kiểm tra rồi ép kiểu mù:

```java
TextRenderer textRenderer = (TextRenderer) renderer;
```

Nếu renderer không hỗ trợ văn bản, phép ép kiểu sẽ ném `ClassCastException` mà không diễn đạt rõ capability nào đang thiếu. Một thông báo lỗi theo ngữ cảnh giúp người vận hành biết phải sửa cấu hình hoặc chọn implementor nào.

## 5. Ví dụ Java hoàn chỉnh: kiểm tra trước khi tạo Shape

Ví dụ sau dùng Java 17. `Shape` giữ implementor qua generic type `R`, còn từng refined abstraction yêu cầu đúng capability. `ShapeFactory` nhận kiểu `Renderer` tổng quát để mô phỏng tình huống chọn plugin lúc chạy, kiểm tra capability rồi mới gọi constructor.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class BridgeCompatibilityDemo {
    record Point(double x, double y) {
        Point {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException("Tọa độ phải hữu hạn");
            }
        }
    }

    record PathGeometry(List<Point> points, boolean closed) {
        PathGeometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("Đường dẫn cần ít nhất hai điểm");
            }
        }
    }

    record TextGeometry(String value, double x, double y, double fontSize) {
        TextGeometry {
            Objects.requireNonNull(value, "value");
            if (!Double.isFinite(x) || !Double.isFinite(y)
                    || !Double.isFinite(fontSize) || fontSize <= 0) {
                throw new IllegalArgumentException("Thông số văn bản không hợp lệ");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) {
        RenderedArtifact {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    // Kiểu gốc để registry có thể trả về renderer chưa biết capability.
    interface Renderer { }

    interface PathRenderer extends Renderer {
        RenderedArtifact renderPath(PathGeometry geometry);
    }

    interface TextRenderer extends Renderer {
        RenderedArtifact renderText(TextGeometry geometry);
    }

    static final class SvgRenderer implements PathRenderer, TextRenderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner points = new StringJoiner(" ");
            for (Point point : geometry.points()) {
                points.add(point.x() + "," + point.y());
            }

            String element = geometry.closed() ? "polygon" : "polyline";
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<" + element + " points=\"" + points + "\" "
                + "fill=\"none\" stroke=\"black\"/>"
                + "</svg>";
            return new RenderedArtifact("image/svg+xml", svg);
        }

        @Override
        public RenderedArtifact renderText(TextGeometry geometry) {
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<text x=\"" + geometry.x() + "\" y=\"" + geometry.y()
                + "\" font-size=\"" + geometry.fontSize() + "\">"
                + escapeXml(geometry.value())
                + "</text></svg>";
            return new RenderedArtifact("image/svg+xml", svg);
        }

        private static String escapeXml(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&apos;");
        }
    }

    static final class PlotterRenderer implements PathRenderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner commands = new StringJoiner("\n");
            List<Point> points = geometry.points();
            Point first = points.get(0);
            commands.add("MOVE " + first.x() + " " + first.y());

            for (int i = 1; i < points.size(); i++) {
                Point point = points.get(i);
                commands.add("LINE " + point.x() + " " + point.y());
            }

            if (geometry.closed()) {
                commands.add("CLOSE");
            }
            return new RenderedArtifact("text/x-plotter", commands.toString());
        }
    }

    static final class TextOnlyRenderer implements TextRenderer {
        @Override
        public RenderedArtifact renderText(TextGeometry geometry) {
            String result = "TEXT '" + geometry.value() + "' AT "
                + geometry.x() + "," + geometry.y()
                + " SIZE " + geometry.fontSize();
            return new RenderedArtifact("text/plain", result);
        }
    }

    // Abstraction giữ implementor có capability được xác định bởi R.
    abstract static class Shape<R extends Renderer> {
        private final R renderer;

        protected Shape(R renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final R renderer() {
            return renderer;
        }

        public abstract RenderedArtifact draw();
    }

    static final class PathShape extends Shape<PathRenderer> {
        private final PathGeometry geometry;

        PathShape(PathRenderer renderer, PathGeometry geometry) {
            super(renderer);
            this.geometry = Objects.requireNonNull(geometry, "geometry");
        }

        @Override
        public RenderedArtifact draw() {
            return renderer().renderPath(geometry);
        }
    }

    static final class TextShape extends Shape<TextRenderer> {
        private final TextGeometry geometry;

        TextShape(TextRenderer renderer, TextGeometry geometry) {
            super(renderer);
            this.geometry = Objects.requireNonNull(geometry, "geometry");
        }

        @Override
        public RenderedArtifact draw() {
            return renderer().renderText(geometry);
        }
    }

    // Kiểm tra capability trước khi gọi constructor và trả đối tượng cho client.
    static final class ShapeFactory {
        static PathShape path(Renderer renderer, PathGeometry geometry) {
            Objects.requireNonNull(renderer, "renderer");
            Objects.requireNonNull(geometry, "geometry");

            if (!(renderer instanceof PathRenderer pathRenderer)) {
                throw new IllegalArgumentException(
                    "Renderer " + renderer.getClass().getSimpleName()
                        + " không hỗ trợ đường dẫn; cần PathRenderer"
                );
            }
            return new PathShape(pathRenderer, geometry);
        }

        static TextShape text(Renderer renderer, TextGeometry geometry) {
            Objects.requireNonNull(renderer, "renderer");
            Objects.requireNonNull(geometry, "geometry");

            if (!(renderer instanceof TextRenderer textRenderer)) {
                throw new IllegalArgumentException(
                    "Renderer " + renderer.getClass().getSimpleName()
                        + " không hỗ trợ văn bản; cần TextRenderer"
                );
            }
            return new TextShape(textRenderer, geometry);
        }
    }

    static void preview(Shape<?> shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println(artifact.mediaType() + ": " + artifact.content());
    }

    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer plotter = new PlotterRenderer();
        Renderer textOnly = new TextOnlyRenderer();

        PathGeometry triangleGeometry = new PathGeometry(List.of(
            new Point(0, 40),
            new Point(30, 0),
            new Point(60, 40)
        ), true);
        TextGeometry labelGeometry = new TextGeometry(
            "Bridge pattern", 100, 80, 16
        );

        // Các tổ hợp hợp lệ.
        preview(ShapeFactory.path(svg, triangleGeometry));
        preview(ShapeFactory.text(svg, labelGeometry));
        preview(ShapeFactory.path(plotter, triangleGeometry));
        preview(ShapeFactory.text(textOnly, labelGeometry));

        // Tổ hợp không hợp lệ bị từ chối trước khi TextShape được tạo.
        try {
            ShapeFactory.text(plotter, labelGeometry);
            throw new AssertionError("Tổ hợp TextShape + PlotterRenderer phải bị từ chối");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected early: " + expected.getMessage());
        }
    }
}
```

Lưu mã vào `BridgeCompatibilityDemo.java`, sau đó biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac BridgeCompatibilityDemo.java
java BridgeCompatibilityDemo
```

Chương trình tạo thành công bốn tổ hợp hợp lệ. Khi thử `TextShape` với `PlotterRenderer`, factory phát hiện renderer không hiện thực `TextRenderer` và ném `IllegalArgumentException` trước khi gọi constructor `TextShape`. Client nhận lỗi ngay tại bước wiring và có thể chọn renderer khác hoặc báo cấu hình không hợp lệ.

## 6. Đối chiếu mã nguồn với vai trò Bridge

| Vai trò | Thành phần Java | Trách nhiệm |
|---|---|---|
| Abstraction | `Shape<R extends Renderer>` | Giữ implementor qua composition và cung cấp API `draw()`. |
| Refined Abstraction | `PathShape` | Mô tả đường dẫn và yêu cầu `PathRenderer`. |
| Refined Abstraction | `TextShape` | Mô tả nhãn và yêu cầu `TextRenderer`. |
| Implementor gốc | `Renderer` | Kiểu chung để registry hoặc cấu hình tham chiếu đến renderer. |
| Capability implementor | `PathRenderer`, `TextRenderer` | Khai báo rõ các thao tác mà từng nhóm abstraction cần. |
| Concrete Implementor | `SvgRenderer` | Hỗ trợ cả đường dẫn và văn bản. |
| Concrete Implementor | `PlotterRenderer` | Chỉ hỗ trợ đường dẫn. |
| Concrete Implementor | `TextOnlyRenderer` | Chỉ hỗ trợ văn bản. |
| Factory / composition root | `ShapeFactory` và `main` | Kiểm tra capability, tạo tổ hợp và đưa đối tượng hợp lệ cho client. |
| Client | `preview(...)` | Chỉ gọi API cấp cao của `Shape`. |

Điểm Bridge vẫn là composition trong `Shape.renderer`. Factory không thay thế Bridge; nó chịu trách nhiệm bảo đảm đối tượng được gắn vào abstraction đáp ứng hợp đồng mà refined abstraction yêu cầu.

## 7. Chọn nơi kiểm tra: compile time hay runtime?

Hai loại kiểm tra bổ sung cho nhau:

| Tình huống | Cách kiểm tra phù hợp | Kết quả |
|---|---|---|
| Mã nguồn biết rõ renderer cụ thể | Constructor nhận `PathRenderer` hoặc `TextRenderer` | Compiler từ chối tổ hợp sai. |
| Renderer được chọn từ cấu hình hoặc plugin registry | Factory nhận `Renderer`, kiểm tra `instanceof` capability | Lỗi cấu hình được phát hiện lúc chạy trước khi tạo abstraction. |
| Tương thích phụ thuộc vào cấu hình runtime như độ phân giải hoặc định dạng thiết bị | Capability descriptor hoặc phương thức `supports(request)` | Factory kiểm tra điều kiện chi tiết trước khi khởi tạo hoặc thực thi. |
| Tổ hợp phụ thuộc phiên bản backend hoặc tài nguyên đang hoạt động | Validator dùng metadata và trạng thái đã truy vấn | Phát hiện điều kiện môi trường không đáp ứng trước khi công bố đối tượng. |

Ưu tiên kiểm tra kiểu ở compile time khi có thể. Kiểm tra runtime cần thiết ở ranh giới mà dữ liệu đến từ bên ngoài như cấu hình, plugin hoặc yêu cầu người dùng. Không nên trì hoãn một lỗi có thể phát hiện sớm đến lúc `draw()` hoặc lúc đã gửi lệnh đến thiết bị.

## 8. Kiểm tra capability động ngoài kiểu Java

Interface thể hiện năng lực ổn định của một lớp. Một số điều kiện chỉ biết được lúc chạy, chẳng hạn renderer có hỗ trợ kích thước ảnh yêu cầu, hệ màu, phiên bản giao thức hoặc bộ phông đã cài hay không. Khi đó, có thể bổ sung một hợp đồng kiểm tra yêu cầu:

```java
interface RuntimeCompatibleRenderer extends Renderer {
    CompatibilityResult check(RenderRequest request);
}

record CompatibilityResult(boolean supported, String reason) { }
```

Factory gọi `check(request)` trước khi tạo abstraction. Kết quả nên nêu rõ lý do không tương thích, ví dụ “định dạng yêu cầu CMYK nhưng renderer chỉ hỗ trợ RGB” hoặc “thiết bị không hỗ trợ khổ giấy A3”. Tránh một boolean chung nếu client hoặc người vận hành cần biết cách khắc phục.

Một validator có thể kiểm tra nhiều điều kiện theo thứ tự:

1. Renderer có cung cấp capability cơ bản mà abstraction yêu cầu không?
2. Renderer có hỗ trợ định dạng hoặc tính năng được cấu hình không?
3. Các tham số đầu vào có nằm trong giới hạn kỹ thuật không?
4. Tài nguyên bắt buộc có sẵn và có thể được khởi tạo không?
5. Chỉ sau khi các bước trên thành công, factory mới tạo hoặc công bố đối tượng đã wiring.

Nếu kiểm tra tài nguyên đòi hỏi mở kết nối hoặc cấp phát tài nguyên, hãy tách bước “kiểm tra khả năng” và bước “khởi tạo” rõ ràng. Nếu không thể xác minh trước khi mở tài nguyên, cần có cơ chế đóng/rollback khi khởi tạo thất bại để không để lại đối tượng nửa cấu hình.

## 9. Thiết kế thông báo lỗi có thể hành động

Một lỗi tương thích tốt cần cho biết:

- **Tổ hợp được yêu cầu:** ví dụ `TextShape` với `PlotterRenderer`.
- **Capability còn thiếu:** ví dụ `TextRenderer` hoặc `renderText`.
- **Nơi xảy ra lỗi:** tên factory, cấu hình hoặc yêu cầu đã chọn tổ hợp đó.
- **Hướng xử lý:** chọn `SvgRenderer`/`TextOnlyRenderer`, hoặc chuyển yêu cầu thành đường dẫn nếu nghiệp vụ cho phép.

Không nên âm thầm thay renderer bằng một implementation mặc định khác. Client có thể nhận được kết quả với định dạng, chất lượng hoặc hành vi khác với yêu cầu mà không biết. Nếu fallback là một quy tắc sản phẩm, hãy khai báo rõ trong policy, ghi nhận renderer thực tế đã chọn và kiểm thử đường fallback.

## 10. Kiểm thử các tổ hợp hợp lệ và không hợp lệ

Nên kiểm tra cả trường hợp chấp nhận và từ chối. Một bảng test nhỏ có thể bao gồm:

| Trường hợp | Kỳ vọng |
|---|---|
| `PathShape` + `SvgRenderer` | Tạo thành công và gọi được `renderPath`. |
| `PathShape` + `PlotterRenderer` | Tạo thành công và gọi được `renderPath`. |
| `TextShape` + `SvgRenderer` | Tạo thành công và gọi được `renderText`. |
| `TextShape` + `TextOnlyRenderer` | Tạo thành công và gọi được `renderText`. |
| `TextShape` + `PlotterRenderer` | Factory từ chối với thông báo thiếu `TextRenderer`. |
| `PathShape` + `TextOnlyRenderer` | Factory từ chối với thông báo thiếu `PathRenderer`. |
| Renderer là `null` | Từ chối ngay ở ranh giới factory/constructor với lỗi dependency rõ ràng. |
| Hình học không hợp lệ | Từ chối khi tạo dữ liệu hoặc abstraction, trước khi gọi renderer. |

Một test cho trường hợp không hợp lệ nên xác nhận không có lệnh render nào được gửi. Nếu renderer có side effect, dùng fake hoặc spy để xác nhận phương thức triển khai chưa được gọi khi validation thất bại.

Khi số lượng capability tăng, có thể biểu diễn ma trận tương thích trong một tập test tham số hóa. Mỗi hàng là một cặp abstraction–implementor và kết quả mong đợi. Nhờ đó, thêm một renderer hoặc một capability mới sẽ buộc nhóm phát triển cập nhật ma trận và các kiểm thử liên quan.

## 11. Những cách xử lý sai cần tránh

- **Ép kiểu trực tiếp mà không kiểm tra:** dễ tạo `ClassCastException` và không cho biết capability nào bị thiếu.
- **Tạo đối tượng trước rồi mới kiểm tra:** client hoặc thành phần khác có thể nhận một abstraction không thể thực hiện API của nó.
- **Đợi đến lúc gọi phương thức mới ném lỗi:** lỗi xuất hiện muộn, có thể sau khi đã thực hiện một phần tác vụ.
- **Trả về `null` khi không tương thích:** đẩy lỗi sang mọi nơi sử dụng và làm mờ nguyên nhân thực sự.
- **Dùng phương thức rỗng hoặc ngoại lệ “không hỗ trợ” trong implementor:** interface đang hứa capability mà lớp không có.
- **Fallback âm thầm:** tạo ra kết quả khác yêu cầu mà client không biết.
- **Nhầm kiểm tra capability với kiểm tra toàn bộ môi trường:** `instanceof TextRenderer` chỉ xác nhận kiểu có năng lực văn bản; nó không bảo đảm phông chữ, thiết bị hoặc tài nguyên cụ thể đang sẵn sàng.

## 12. Quy trình wiring an toàn

Khi tạo một tổ hợp Bridge từ cấu hình hoặc dữ liệu runtime, hãy làm theo thứ tự:

1. Đọc yêu cầu abstraction và xác định capability implementor bắt buộc.
2. Chọn concrete implementor tại composition root hoặc registry.
3. Kiểm tra kiểu capability bằng interface hoặc generic type.
4. Kiểm tra các điều kiện runtime bổ sung nếu yêu cầu có ràng buộc về thiết bị, định dạng hoặc tài nguyên.
5. Nếu không tương thích, từ chối với lỗi chỉ rõ tổ hợp và capability còn thiếu.
6. Nếu hợp lệ, tạo refined abstraction bằng constructor nhận interface capability.
7. Chỉ công bố đối tượng cho client sau khi wiring hoàn tất.
8. Kiểm thử ma trận chấp nhận/từ chối và xác nhận không có side effect khi validation thất bại.

## 13. Ghi nhớ

- Không phải mọi abstraction đều tương thích với mọi implementor; hãy mô tả capability mà từng abstraction yêu cầu.
- Dùng interface capability và constructor có kiểu cụ thể để compiler loại bỏ tổ hợp sai khi có thể.
- Khi renderer được chọn lúc chạy, factory phải kiểm tra capability trước khi tạo và trả đối tượng cho client.
- Với ràng buộc runtime, bổ sung validator có kết quả và lý do rõ ràng; kiểm tra trước side effect nếu có thể.
- Từ chối sớm bằng thông báo có thể hành động thay vì ép kiểu mù, trả `null`, chờ lỗi muộn hoặc fallback âm thầm.
- Kiểm thử cả tổ hợp hợp lệ lẫn không hợp lệ để bảo vệ ranh giới giữa abstraction và implementor khi hệ thống mở rộng.
