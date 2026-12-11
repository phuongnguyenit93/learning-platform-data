# Phân tích giới hạn độc lập khi loại hình mới cần thêm thao tác kết xuất

Bridge giúp hai chiều biến thể phát triển độc lập trong phạm vi hợp đồng implementor mà abstraction đang sử dụng. Tuy nhiên, tính độc lập đó có giới hạn: khi một loại hình mới cần một khả năng kết xuất mà hợp đồng hiện tại chưa mô tả, ta phải quyết định có mở rộng hợp đồng chung hay tạo một capability riêng.

Bài học này xem xét tình huống ứng dụng vẽ đã hỗ trợ các hình học dạng đường dẫn, sau đó cần thêm nhãn văn bản. Hình tam giác mới có thể được biểu diễn bằng các điểm và dùng lại thao tác kết xuất đường dẫn. Nhãn văn bản cần nội dung, phông chữ và căn chỉnh; những dữ liệu này có ngữ nghĩa khác với tọa độ của một đường dẫn. Ta sẽ phân tích tác động lên hai chiều, xem cách mở rộng hợp đồng và triển khai một capability `TextRenderer` trong Java.

## 1. Hợp đồng hiện tại hỗ trợ đến đâu?

Giả sử ứng dụng đang có hai loại hình và hai renderer:

- `PolygonShape` mô tả một hình bằng danh sách điểm và cờ đóng đường.
- `SvgRenderer` chuyển hình học thành SVG.
- `DebugRenderer` chuyển hình học thành chuỗi để kiểm tra trong log hoặc console.

Hợp đồng implementor hiện tại có thể rất nhỏ:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}
```

Với hợp đồng này, thêm `TriangleShape` hoặc `HexagonShape` không đòi hỏi thay đổi renderer. Các hình mới chỉ cần tạo `PathGeometry` đúng ngữ nghĩa. Đây là trường hợp tốt: biến thể mới thuộc từ vựng hình học mà implementor đã hiểu.

Nhưng một yêu cầu mới xuất hiện: hiển thị nhãn văn bản có nội dung, vị trí, cỡ chữ, họ phông và căn chỉnh. `PathGeometry` không thể mô tả đầy đủ ngữ nghĩa văn bản. Ta cần đánh giá ranh giới hợp đồng trước khi sửa mã.

## 2. Phân biệt biến thể mới với năng lực mới

Không phải mọi loại hình mới đều cần một thao tác implementor mới. Hãy đặt câu hỏi: loại hình đó chỉ cung cấp dữ liệu khác cho một thao tác hiện có, hay yêu cầu một khả năng thực thi mới?

| Yêu cầu | Dùng lại hợp đồng `renderPath` được không? | Tác động dự kiến |
|---|---|---|
| Thêm tam giác | Có, biểu diễn bằng ba điểm và đường khép kín. | Chỉ thêm refined abstraction `TriangleShape`. |
| Thêm đa giác sáu cạnh | Có, biểu diễn bằng sáu điểm. | Chỉ thêm refined abstraction `HexagonShape`. |
| Thêm đường gấp khúc | Có, biểu diễn bằng các điểm và `closed = false`. | Có thể thêm refined abstraction hoặc dữ liệu hình học mới. |
| Thêm nhãn văn bản với phông chữ và căn chỉnh | Không đầy đủ nếu hợp đồng chỉ nhận đường dẫn. | Cần xác định một thao tác kết xuất văn bản hoặc một cách chuyển văn bản thành hình học. |
| Thêm ảnh bitmap | Không, nếu hợp đồng chỉ mô tả đường dẫn. | Cần một capability ảnh hoặc một mô hình nội dung tổng quát hơn. |

Sự khác biệt nằm ở ngữ nghĩa, không phải số lượng lớp. Nếu một hình mới có thể được mô tả bằng dữ liệu mà renderer đã hiểu, chiều abstraction có thể mở rộng độc lập. Nếu hình mới cần một thao tác kết xuất khác, hợp đồng implementor cũng cần được xem xét.

## 3. Điều gì xảy ra nếu mở rộng interface chung?

Một cách trực tiếp là thêm phương thức `renderText(...)` vào `Renderer`:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
    RenderedArtifact renderText(TextGeometry geometry);
}
```

Cách này hợp lý nếu mọi renderer trong hệ thống đều có trách nhiệm hỗ trợ văn bản. `SvgRenderer` có thể tạo phần tử SVG `<text>`, còn `DebugRenderer` có thể in nội dung, tọa độ và phông chữ ra văn bản gỡ lỗi. Khi đó, việc mở rộng hợp đồng là thay đổi có chủ đích và mọi concrete implementor phải cung cấp ngữ nghĩa tương ứng.

Vấn đề xuất hiện khi một số renderer không thể hoặc không có nhu cầu hỗ trợ văn bản. Ví dụ, một renderer chỉ ghi đường dẫn vào thiết bị cắt laser không thể tự nhiên thực hiện `renderText` nếu thiết bị không có bộ phông chữ. Buộc lớp đó thêm phương thức rỗng hoặc ném `UnsupportedOperationException` khiến hợp đồng chung hứa một khả năng mà đối tượng không thực sự cung cấp.

| Lựa chọn | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Thêm `renderText` vào `Renderer` | API thống nhất; client có thể dùng mọi renderer cho mọi loại hình. | Tất cả implementor phải thay đổi; renderer không hỗ trợ văn bản phải giả vờ hỗ trợ hoặc từ chối lúc chạy. |
| Tạo `TextRenderer` riêng | Chỉ renderer có năng lực văn bản mới hiện thực capability đó. | `TextShape` cần một hợp đồng cụ thể hơn; client hoặc composition root phải chọn đúng renderer. |
| Chuyển văn bản thành đường dẫn | Có thể dùng lại `renderPath` trên nhiều renderer. | Cần bộ chuyển đổi phông chữ; có thể mất nội dung văn bản có thể tìm kiếm, chọn hoặc hỗ trợ trợ năng. |

Không có lựa chọn đúng cho mọi hệ thống. Hãy chọn dựa trên năng lực thực tế của các renderer, ngữ nghĩa đầu ra và các client cần dùng tính năng mới.

## 4. Tách capability khi chỉ một số renderer hỗ trợ

Nếu kết xuất văn bản là khả năng tùy chọn, có thể giữ `Renderer` cho đường dẫn và định nghĩa một interface chuyên biệt kế thừa nó:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}

interface TextRenderer extends Renderer {
    RenderedArtifact renderText(TextGeometry geometry);
}
```

`SvgRenderer` có thể hiện thực `TextRenderer` vì SVG hỗ trợ cả đường dẫn lẫn văn bản. `DebugRenderer` chỉ hiện thực `Renderer` nếu nó chỉ cần mô tả đường dẫn. `TextShape` nhận `TextRenderer` trong constructor, nên một đối tượng không có capability phù hợp sẽ bị từ chối ngay tại thời điểm biên dịch khi wiring.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -R renderer
        +draw() RenderedArtifact
    }
    class PolygonShape {
        <<Refined Abstraction>>
    }
    class TextShape {
        <<Refined Abstraction>>
    }
    class Renderer {
        <<Implementor>>
        +renderPath(geometry) RenderedArtifact
    }
    class TextRenderer {
        <<Capability interface>>
        +renderText(text) RenderedArtifact
    }
    class SvgRenderer {
        <<Concrete Implementor>>
    }
    class DebugRenderer {
        <<Concrete Implementor>>
    }
    Shape <|-- PolygonShape
    Shape <|-- TextShape
    Renderer <|.. DebugRenderer
    Renderer <|-- TextRenderer
    TextRenderer <|.. SvgRenderer
    Shape --> Renderer : composition (R)
```

Thiết kế này giữ được hai điều:

- Các hình đường dẫn tiếp tục sử dụng mọi `Renderer` tương thích.
- Hình văn bản yêu cầu rõ `TextRenderer`, vì vậy không có lời hứa sai rằng mọi renderer đều hỗ trợ văn bản.

Capability interface không phải cách né tránh mọi thay đổi. Nó làm rõ rằng hệ thống có nhiều nhóm implementor với năng lực khác nhau. Nếu tất cả renderer về sau đều phải hỗ trợ văn bản, có thể hợp nhất capability vào hợp đồng chung sau khi yêu cầu đã ổn định.

## 5. Ví dụ Java: đường dẫn và văn bản có capability riêng

Ví dụ sau dùng Java 17. `Shape` là abstraction cấp cao. `PolygonShape` dùng `Renderer`; `TextShape` dùng `TextRenderer`. `SvgRenderer` hiện thực cả hai interface, còn `DebugRenderer` chỉ hiện thực hợp đồng đường dẫn.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class ShapeRendererCapabilityDemo {
    record Point(double x, double y) { }

    record PathGeometry(List<Point> points, boolean closed) {
        PathGeometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("Đường dẫn cần ít nhất hai điểm");
            }
        }
    }

    enum TextAlignment { START, MIDDLE, END }

    record TextGeometry(
        String value,
        double x,
        double y,
        String fontFamily,
        double fontSize,
        TextAlignment alignment
    ) {
        TextGeometry {
            Objects.requireNonNull(value, "value");
            Objects.requireNonNull(fontFamily, "fontFamily");
            Objects.requireNonNull(alignment, "alignment");
            if (!Double.isFinite(x) || !Double.isFinite(y)
                    || !Double.isFinite(fontSize) || fontSize <= 0) {
                throw new IllegalArgumentException("Thông số văn bản không hợp lệ");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) { }

    // Implementor cơ bản: kết xuất dữ liệu đường dẫn.
    interface Renderer {
        RenderedArtifact renderPath(PathGeometry geometry);
    }

    // Capability tùy chọn: renderer có thể kết xuất văn bản.
    interface TextRenderer extends Renderer {
        RenderedArtifact renderText(TextGeometry geometry);
    }

    static final class SvgRenderer implements TextRenderer {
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
            String anchor = switch (geometry.alignment()) {
                case START -> "start";
                case MIDDLE -> "middle";
                case END -> "end";
            };

            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<text x=\"" + geometry.x() + "\" y=\"" + geometry.y()
                + "\" font-family=\"" + escapeXml(geometry.fontFamily())
                + "\" font-size=\"" + geometry.fontSize()
                + "\" text-anchor=\"" + anchor + "\">"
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

    static final class DebugRenderer implements Renderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner points = new StringJoiner(" -> ");
            for (Point point : geometry.points()) {
                points.add("(" + point.x() + ", " + point.y() + ")");
            }
            String result = (geometry.closed() ? "Closed path: " : "Open path: ")
                + points;
            return new RenderedArtifact("text/plain", result);
        }
    }

    // Abstraction: client yêu cầu hình được vẽ.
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

    static final class PolygonShape extends Shape<Renderer> {
        private final PathGeometry geometry;

        PolygonShape(Renderer renderer, PathGeometry geometry) {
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

    static void preview(Shape<?> shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println(artifact.mediaType() + ": " + artifact.content());
    }

    public static void main(String[] args) {
        Renderer debug = new DebugRenderer();
        TextRenderer svg = new SvgRenderer();

        Shape<?> triangle = new PolygonShape(
            debug,
            new PathGeometry(List.of(
                new Point(0, 40),
                new Point(30, 0),
                new Point(60, 40)
            ), true)
        );

        Shape<?> label = new TextShape(
            svg,
            new TextGeometry(
                "Doanh thu & lợi nhuận",
                100,
                80,
                "Arial",
                16,
                TextAlignment.MIDDLE
            )
        );

        preview(triangle);
        preview(label);
    }
}
```

Biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac ShapeRendererCapabilityDemo.java
java ShapeRendererCapabilityDemo
```

`preview(Shape<?> shape)` chỉ gọi `draw()`. Nó không cần biết đối tượng là đa giác hay nhãn, cũng không cần gọi renderer trực tiếp. Sự khác biệt về capability được thể hiện ở constructor của từng refined abstraction: `PolygonShape` nhận `Renderer`, còn `TextShape` yêu cầu `TextRenderer`.

Ví dụ SVG escape nội dung và tên phông chữ trước khi đưa vào XML. Trong ứng dụng thực tế, cần xác định thêm chính sách phông chữ có sẵn, ký tự không hỗ trợ và cách xử lý lỗi khi renderer không thể biểu diễn nội dung.

## 6. Đối chiếu mã nguồn với các vai trò Bridge

| Vai trò | Thành phần trong ví dụ | Ý nghĩa |
|---|---|---|
| Abstraction | `Shape` | API cấp cao mà client sử dụng: `draw()`. |
| Refined Abstraction | `PolygonShape`, `TextShape` | Cung cấp dữ liệu và hành vi vẽ cho từng loại hình. |
| Implementor | `Renderer` | Hợp đồng kết xuất đường dẫn. |
| Capability interface | `TextRenderer` | Mở rộng hợp đồng cho renderer có hỗ trợ văn bản. |
| Concrete Implementor | `SvgRenderer` | Hiện thực cả đường dẫn và văn bản. |
| Concrete Implementor | `DebugRenderer` | Hiện thực kết xuất đường dẫn để gỡ lỗi. |
| Client | `preview(...)`, `main(...)` | Gọi API abstraction và cấu hình các tổ hợp. |

Điểm composition nằm ở trường `renderer` của `Shape<R extends Renderer>`. Tham số kiểu `R` cho phép mỗi refined abstraction giữ đúng hợp đồng mà nó cần: `PolygonShape` dùng `Renderer`, còn `TextShape` dùng `TextRenderer`. Hai lớp không tạo renderer bên trong `draw()`. Kế thừa giữa `Shape` và các lớp con mô tả chiều abstraction; interface `Renderer` và `TextRenderer` mô tả các năng lực ở chiều implementor.

## 7. Ma trận tác động khi thêm loại hình hoặc renderer

Ma trận sau giúp xác định phạm vi thay đổi khi hệ thống mở rộng:

| Thay đổi | Abstraction cần sửa? | Implementor cần sửa? | Lý do |
|---|---|---|---|
| Thêm `TriangleShape` dùng đường dẫn | Thêm lớp refined abstraction | Không | Hợp đồng `renderPath` đã đủ. |
| Thêm `HexagonShape` dùng đường dẫn | Thêm lớp refined abstraction | Không | Hình mới chỉ cung cấp dữ liệu đường dẫn khác. |
| Thêm `TextShape` khi chưa có capability văn bản | Thêm lớp refined abstraction và hợp đồng phù hợp | Các renderer hỗ trợ văn bản cần hiện thực capability | Đây là năng lực mới, không chỉ là dữ liệu đường dẫn mới. |
| Thêm `SvgRenderer` | Không | Thêm concrete implementor | Lớp mới hiện thực các capability mà nó hỗ trợ. |
| Thêm renderer chỉ hỗ trợ đường dẫn | Không | Thêm concrete implementor cho `Renderer` | Không cần triển khai capability văn bản nếu không hỗ trợ. |
| Thay cách SVG tạo XML | Không | Sửa `SvgRenderer` | Thay đổi nội bộ của một implementor. |
| Thay đổi ngữ nghĩa chung của `renderPath` | Có thể cần rà soát | Các implementor hiện thực hợp đồng có thể cần sửa | Hợp đồng đã thay đổi, tác động có chủ đích lan đến bên thực thi. |

Ma trận cho thấy Bridge không loại bỏ mọi thay đổi xuyên hai chiều. Khi hợp đồng chung thay đổi, các implementor phụ thuộc vào hợp đồng đó có thể cần cập nhật. Mục tiêu là để thay đổi chỉ lan đến những thành phần thật sự cần đáp ứng capability mới.

## 8. Khi nào nên mở rộng hợp đồng chung?

Thêm một phương thức vào `Renderer` là lựa chọn hợp lý khi tất cả implementor trong phạm vi hợp đồng đều có thể và phải hỗ trợ thao tác đó. Trước khi thay đổi, hãy kiểm tra:

1. Mọi concrete implementor có thể cung cấp kết quả có ý nghĩa cho thao tác mới không?
2. Thao tác mới có thuộc cùng một khái niệm nền tảng với các thao tác hiện tại không?
3. Client có cần dùng thao tác đó trên mọi renderer không?
4. Có thể định nghĩa ngữ nghĩa, đầu vào, đầu ra và lỗi theo cách nhất quán không?

Nếu câu trả lời đều rõ ràng, mở rộng interface chung có thể giúp API đơn giản hơn. Ví dụ, nếu cả SVG và debug renderer đều phải thể hiện văn bản theo hợp đồng đã thống nhất, `renderText` có thể trở thành một phần của `Renderer`.

Ngược lại, nếu chỉ một số renderer có thể hỗ trợ văn bản, capability interface thường phản ánh đúng năng lực hơn. Tránh triển khai phương thức rỗng hoặc ném ngoại lệ cho những lớp không có khả năng đó.

## 9. Khi nào nên tách capability hoặc đổi mô hình dữ liệu?

### Tách capability

Chọn capability interface khi tính năng là tùy chọn và có thể xác định trước lúc kết hợp đối tượng. Client hoặc composition root truyền đúng loại implementor cho refined abstraction cần tính năng đó. Cách này giúp phát hiện tổ hợp không hợp lệ sớm, nhưng cần chấp nhận rằng không phải mọi `Shape` đều có thể ghép với mọi `Renderer`.

### Dùng mô hình nội dung tổng quát hơn

Nếu sản phẩm dự kiến hỗ trợ nhiều loại nội dung như đường dẫn, văn bản, ảnh và nhóm hình, một mô hình `RenderNode` hoặc `Scene` có thể phù hợp hơn. Renderer nhận cây nội dung và xử lý các node mà hợp đồng quy định. Tuy nhiên, mô hình này chỉ tốt khi có ngữ nghĩa rõ cho từng node và chính sách xử lý capability. Nếu không, interface có thể biến thành một tập lệnh khổng lồ mà mọi renderer phải hiểu.

### Chuyển nội dung sang dạng đã chuẩn hóa

Văn bản có thể được chuyển thành đường dẫn bằng một font engine trước khi gửi đến renderer chỉ hỗ trợ `PathGeometry`. Cách này hữu ích với thiết bị cắt hoặc khắc chỉ hiểu đường dẫn. Đổi lại, văn bản sau chuyển đổi không còn giữ đầy đủ ngữ nghĩa văn bản như nội dung có thể tìm kiếm, chọn, đọc bởi công cụ trợ năng hoặc thay đổi phông chữ dễ dàng.

## 10. Quy trình đánh giá một yêu cầu mới

Khi một loại hình mới cần thao tác kết xuất mới, hãy thực hiện theo trình tự:

1. **Mô tả yêu cầu bằng use case.** Xác định dữ liệu và kết quả mà client mong đợi.
2. **Thử biểu diễn bằng hợp đồng hiện tại.** Nếu dữ liệu mới có thể được biểu diễn trung thực bằng `PathGeometry`, thêm refined abstraction mà không mở rộng implementor.
3. **Xác định capability còn thiếu.** Nếu ngữ nghĩa mới không thể biểu diễn bằng hợp đồng cũ, ghi rõ thao tác và các kiểu dữ liệu cần thiết.
4. **Đánh giá phạm vi implementor.** Xác định tất cả renderer hay chỉ một nhóm renderer có thể hỗ trợ capability đó.
5. **Chọn cách mở rộng.** Mở rộng interface chung, tách capability hoặc chuẩn hóa dữ liệu trước khi kết xuất.
6. **Kiểm tra các tổ hợp hợp lệ.** Xác nhận mỗi refined abstraction nhận đúng loại implementor và không có phương thức giả.
7. **Kiểm thử hợp đồng.** Kiểm tra cùng ngữ nghĩa đầu vào/đầu ra trên các concrete implementor hỗ trợ capability.

## 11. Ghi nhớ

- Bridge cho phép hai chiều biến thể phát triển độc lập trong phạm vi hợp đồng chung, nhưng không làm biến mất tác động của một capability mới.
- Loại hình mới có thể dùng lại thao tác hiện tại nếu nó được biểu diễn trung thực bằng mô hình dữ liệu mà implementor đã hiểu.
- Nếu cần thao tác kết xuất mới, hãy xác định liệu tất cả implementor đều phải hỗ trợ hay chỉ một nhóm có capability riêng.
- Không buộc implementor không hỗ trợ phải cung cấp phương thức rỗng hoặc ném ngoại lệ chỉ để thỏa mãn một interface quá rộng.
- Capability interface, mô hình nội dung tổng quát và chuyển đổi sang dữ liệu chuẩn hóa là các lựa chọn có trade-off khác nhau.
- Đánh giá phạm vi thay đổi bằng ma trận tác động và kiểm thử hợp đồng trước khi kết luận hai chiều đã được tách phù hợp.
