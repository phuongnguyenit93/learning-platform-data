# Phân biệt khả năng thay implementation bằng cấu hình với thay trực tiếp khi đang chạy

Trong mẫu thiết kế **Bridge**, abstraction giữ một tham chiếu đến implementor và ủy quyền công việc qua hợp đồng đó. Có hai cách phổ biến để chọn cách triển khai: **cấu hình implementor khi tạo đối tượng** hoặc **thay implementor trên cùng đối tượng khi chương trình đang chạy**. Cả hai đều dùng composition, nhưng chúng có ngữ nghĩa vòng đời và tác động đến client khác nhau.

Ví dụ xuyên suốt bài này là hình tròn có thể được biểu diễn bằng SVG hoặc văn bản. **Circle** là refined abstraction; **Renderer** là implementor contract. Nếu định dạng đầu ra được chọn từ cấu hình lúc khởi động ứng dụng, ta có thể tạo Circle với renderer tương ứng và giữ tham chiếu đó cố định. Nếu người dùng cần đổi cách biểu diễn ngay trong phiên làm việc, Circle có thể hỗ trợ thay renderer có kiểm soát.

Khả năng thay implementor lúc chạy không phải điều kiện bắt buộc của Bridge. Điều cốt yếu là abstraction phụ thuộc vào hợp đồng triển khai và được kết nối với implementor bằng composition.

## 1. Hai thời điểm chọn implementor

**Chọn bằng cấu hình khi tạo đối tượng** có nghĩa là ứng dụng đọc cấu hình, chọn concrete implementor rồi truyền nó vào constructor của abstraction. Sau khi tạo, đối tượng giữ nguyên implementor đó. Muốn dùng renderer khác, ứng dụng tạo một abstraction mới với renderer mới.

**Thay trực tiếp khi đang chạy** có nghĩa là một abstraction đang tồn tại cho phép cập nhật tham chiếu implementor. Các lời gọi tiếp theo sử dụng implementor mới theo quy tắc thay thế đã định nghĩa. Cách này hữu ích khi sản phẩm cần đổi định dạng hoặc backend trong cùng một phiên làm việc.

| Tiêu chí | Chọn khi tạo đối tượng | Thay trên đối tượng đang chạy |
|---|---|---|
| Thời điểm chọn | Khi đọc cấu hình hoặc khởi tạo object graph | Sau khi abstraction đã được tạo |
| Tham chiếu implementor | Thường là trường **final** | Có thể cập nhật qua một điểm thay thế |
| Đổi cách triển khai | Tạo abstraction mới hoặc khởi tạo lại phạm vi liên quan | Cập nhật implementor của abstraction hiện tại |
| Độ phức tạp | Thấp, vòng đời dễ theo dõi | Cao hơn do trạng thái thay đổi và đồng thời |
| Phù hợp khi | Định dạng được quyết định theo môi trường hoặc cấu hình | Người dùng hoặc hệ thống cần chuyển backend trong phiên |
| Cần quan tâm | Factory, dependency injection, cấu hình khởi tạo | Thread safety, lời gọi đang chạy, tài nguyên cũ và thời điểm áp dụng |

Đừng thêm khả năng thay đổi tại thời gian chạy chỉ vì Bridge cho phép dùng composition. Nếu định dạng chỉ được chọn một lần khi khởi động, tham chiếu bất biến thường là lựa chọn đơn giản và dễ kiểm soát.

## 2. Chọn renderer bằng cấu hình lúc khởi tạo

Giả sử ứng dụng có cấu hình định dạng đầu ra là SVG hoặc TEXT. Factory đọc giá trị đó và tạo renderer tương ứng. Abstraction chỉ nhận kiểu **Renderer**, nên không cần biết factory đã chọn lớp nào.

~~~mermaid
flowchart TD
    A[Đọc cấu hình đầu ra] --> B{Định dạng}
    B -->|SVG| C[Tạo SvgRenderer]
    B -->|TEXT| D[Tạo TextRenderer]
    C --> E[Tạo Circle với Renderer]
    D --> E
    E --> F[Circle.draw ủy quyền qua Renderer]
~~~

Trong cách này, **Circle** có thể giữ trường **final Renderer**. Khi cần đổi định dạng, ứng dụng tạo renderer mới và một đối tượng Circle mới, hoặc khởi tạo lại object graph tương ứng. Cách làm này phù hợp với cấu hình môi trường, lựa chọn backend của ứng dụng hoặc các dịch vụ được inject khi khởi động.

### Ví dụ Java: wiring bằng cấu hình

~~~java
import java.util.Locale;
import java.util.Objects;

public class BridgeConfigurationDemo {
    enum OutputFormat {
        SVG,
        TEXT
    }

    interface Renderer {
        String renderCircle(double x, double y, double radius);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                    x, y, radius);
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "Circle(center=(%.1f, %.1f), radius=%.1f)",
                    x, y, radius);
        }
    }

    static final class RendererFactory {
        static Renderer create(OutputFormat format) {
            Objects.requireNonNull(format, "format");
            switch (format) {
                case SVG:
                    return new SvgRenderer();
                case TEXT:
                    return new TextRenderer();
                default:
                    throw new IllegalArgumentException(
                            "Unsupported output format: " + format);
            }
        }
    }

    // Abstraction: giữ implementor cố định sau khi được khởi tạo.
    abstract static class Shape {
        private final Renderer renderer;

        Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        abstract String draw();
    }

    // Refined abstraction: dữ liệu và hành vi riêng của hình tròn.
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
        String draw() {
            return renderer().renderCircle(x, y, radius);
        }
    }

    public static void main(String[] args) {
        // Trong ứng dụng thực tế, giá trị này đến từ file cấu hình,
        // biến môi trường hoặc lựa chọn profile khi khởi động.
        OutputFormat configuredFormat = OutputFormat.SVG;

        Renderer renderer = RendererFactory.create(configuredFormat);
        Shape circle = new Circle(renderer, 10, 20, 5);

        System.out.println(circle.draw());
    }
}
~~~

Ở đây, factory là nơi biết các lớp concrete. **Circle** chỉ biết interface **Renderer**. Nếu cấu hình đổi từ SVG sang TEXT, ứng dụng có thể tạo một renderer khác và một Circle mới. Trường **renderer** là **final**, nên một đối tượng Circle đã tạo không tự thay đổi hành vi giữa chừng.

Đây là một cách wiring dễ kiểm thử: test có thể truyền renderer giả lập hoặc renderer cụ thể vào constructor. Dependency injection container cũng có thể thực hiện cùng công việc mà không làm thay đổi cấu trúc Bridge.

## 3. Khi nào cần thay implementor trên cùng đối tượng?

Thay trực tiếp có ý nghĩa khi danh tính hoặc trạng thái của abstraction cần được giữ lại, trong khi cách thực hiện có thể đổi. Ví dụ:

- Một công cụ vẽ cho phép người dùng chuyển giữa xem SVG và xem mô tả văn bản mà vẫn giữ cùng hình đang chỉnh sửa.
- Một dịch vụ có thể chuyển giữa backend xử lý cục bộ và backend từ xa theo chính sách vận hành.
- Một thiết bị có thể chuyển bộ điều khiển giao tiếp sau khi kết nối lại hoặc thay đổi chế độ.

Trong các trường hợp đó, ứng dụng có thể cung cấp một phương thức như **replaceRenderer(next)**. Phương thức này phải kiểm tra giá trị đầu vào và quy định rõ từ thời điểm nào lời gọi mới dùng implementor mới.

Không nên dùng một setter công khai chỉ để thuận tiện nếu thay đổi implementor có thể làm mất trạng thái, thay đổi ngữ nghĩa hoặc gây lỗi cho các thao tác đang diễn ra. Hãy xác định ai được quyền thay, điều kiện thay và cách xử lý tài nguyên trước khi thêm API này.

## 4. Ví dụ Java: thay renderer khi đang chạy

Khi có nhiều luồng có thể gọi **draw()** trong lúc một luồng khác thay renderer, tham chiếu cần được cập nhật an toàn. **AtomicReference** cung cấp thao tác đọc và thay thế tham chiếu một cách nguyên tử.

~~~java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public class BridgeRuntimeReplacementDemo {
    interface Renderer {
        String renderCircle(double x, double y, double radius);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                    x, y, radius);
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "Circle(center=(%.1f, %.1f), radius=%.1f)",
                    x, y, radius);
        }
    }

    // Abstraction có implementor có thể thay thế trong thời gian chạy.
    abstract static class SwitchableShape {
        private final AtomicReference<Renderer> renderer;

        SwitchableShape(Renderer initialRenderer) {
            renderer = new AtomicReference<>(
                    Objects.requireNonNull(
                            initialRenderer, "initialRenderer"));
        }

        public final void replaceRenderer(Renderer nextRenderer) {
            renderer.set(Objects.requireNonNull(
                    nextRenderer, "nextRenderer"));
        }

        protected final Renderer rendererForThisOperation() {
            return renderer.get();
        }

        public abstract String draw();
    }

    // Refined abstraction: hình tròn có thể đổi renderer.
    static final class SwitchableCircle extends SwitchableShape {
        private final double x;
        private final double y;
        private final double radius;

        SwitchableCircle(
                Renderer initialRenderer,
                double x, double y, double radius) {
            super(initialRenderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
        }

        @Override
        public String draw() {
            // Mỗi lần vẽ dùng một snapshot renderer nhất quán.
            Renderer selected = rendererForThisOperation();
            return selected.renderCircle(x, y, radius);
        }
    }

    public static void main(String[] args) {
        SwitchableCircle circle =
                new SwitchableCircle(new SvgRenderer(), 10, 20, 5);

        System.out.println(circle.draw());

        // Cùng đối tượng Circle, thay cách triển khai.
        circle.replaceRenderer(new TextRenderer());

        System.out.println(circle.draw());
    }
}
~~~

Lời gọi đầu tiên tạo đầu ra SVG. Sau khi gọi **replaceRenderer()**, những lần gọi **draw()** đọc tham chiếu mới và tạo đầu ra văn bản. Dữ liệu hình học và danh tính của đối tượng Circle vẫn giữ nguyên.

Biến **selected** trong **draw()** có chủ đích: mỗi thao tác vẽ lấy một tham chiếu renderer duy nhất rồi dùng tham chiếu đó đến hết thao tác. Nếu đọc tham chiếu nhiều lần trong cùng một thao tác, một lần thay thế đồng thời có thể khiến các phần của cùng một đầu ra bị xử lý bởi hai renderer khác nhau.

## 5. Hiểu chính xác thời điểm thay thế có hiệu lực

AtomicReference bảo đảm việc đọc hoặc thay tham chiếu là nguyên tử. Nó không có nghĩa là một thao tác đang chạy sẽ lập tức chuyển sang renderer mới.

Với ví dụ trên:

- Một lần **draw()** đã đọc renderer cũ có thể hoàn tất bằng renderer cũ.
- Một lần **draw()** đọc tham chiếu sau khi thay thế sẽ dùng renderer mới.
- Không có bảo đảm rằng mọi thao tác đang chạy đồng thời sẽ dừng ngay tại thời điểm thay thế.

Đây thường là ngữ nghĩa phù hợp: **thay thế ảnh hưởng đến các thao tác bắt đầu đọc cấu hình sau thời điểm cập nhật; thao tác đang thực hiện được phép hoàn tất bằng implementor đã chọn**.

Nếu yêu cầu nghiệp vụ là không được có thao tác cũ tiếp tục sau khi chuyển chế độ, chỉ thay tham chiếu là chưa đủ. Cần một cơ chế đồng bộ hoặc điều phối vòng đời, chẳng hạn khóa, trạng thái chuyển đổi, hàng đợi công việc hoặc chờ các thao tác đang chạy hoàn tất trước khi đóng implementor cũ.

## 6. An toàn luồng và vòng đời tài nguyên

Thay một tham chiếu trong môi trường đa luồng cần giải quyết ba vấn đề riêng:

1. **An toàn khi công bố tham chiếu mới.** Luồng đọc phải nhìn thấy đối tượng renderer đã được khởi tạo đầy đủ. AtomicReference hỗ trợ công bố tham chiếu an toàn.
2. **An toàn bên trong renderer.** Nếu nhiều thao tác **draw()** đồng thời dùng cùng renderer, chính concrete renderer phải an toàn luồng hoặc được bảo vệ bằng cơ chế đồng bộ phù hợp. AtomicReference không làm cho renderer trở nên thread-safe.
3. **Vòng đời renderer cũ.** Nếu renderer giữ file, stream, kết nối hoặc tài nguyên native, không được đóng nó ngay sau khi thay tham chiếu nếu một thao tác đang chạy vẫn sử dụng nó.

Ví dụ trên dùng renderer không giữ tài nguyên và không có trạng thái thay đổi, nên có thể thay tham chiếu đơn giản. Với renderer có tài nguyên, cần một chính sách sở hữu rõ ràng:

- Ai tạo và ai chịu trách nhiệm đóng renderer?
- Có cho phép chia sẻ một renderer cho nhiều abstraction không?
- Khi thay renderer, các thao tác đang chạy có thể hoàn tất không?
- Khi nào renderer cũ chắc chắn không còn được sử dụng để có thể đóng an toàn?

Một giải pháp đơn giản là chỉ thay renderer ở điểm không có thao tác đang chạy. Hệ thống có tải đồng thời cao có thể cần bộ quản lý vòng đời, đếm tham chiếu hoặc một cơ chế drain trước khi giải phóng tài nguyên. Không nên gọi **close()** trên renderer cũ ngay sau **AtomicReference.set()** nếu chưa chứng minh không còn người dùng.

## 7. Thay renderer hay tạo đối tượng mới?

Hai lựa chọn có ý nghĩa khác nhau:

| Tình huống | Cách phù hợp thường gặp | Lý do |
|---|---|---|
| Định dạng được chọn từ cấu hình khởi động | Tạo abstraction với renderer đã chọn | Cấu hình ổn định, không cần trạng thái thay đổi |
| Người dùng đổi chế độ hiển thị cho một hình đang mở | Thay renderer trên cùng abstraction | Giữ dữ liệu và danh tính hình |
| Hai yêu cầu đồng thời cần hai định dạng khác nhau | Tạo hai abstraction hoặc hai cấu hình riêng | Tránh các yêu cầu tranh nhau thay renderer của cùng đối tượng |
| Renderer cũ giữ tài nguyên dài hạn | Thay có điều phối vòng đời hoặc tạo phiên mới | Tránh đóng tài nguyên khi còn thao tác đang dùng |
| Backend chỉ đổi khi triển khai phiên bản ứng dụng | Wiring lại khi khởi động | Giảm trạng thái động và rủi ro vận hành |
| Một request cần renderer riêng | Factory tạo abstraction cho request hoặc truyền implementor theo phạm vi request | Mỗi request có cấu hình độc lập |

Một điểm dễ nhầm: **có thể tạo nhiều tổ hợp Bridge cùng lúc** không đồng nghĩa phải thay implementor trên cùng một đối tượng. Nếu một cửa sổ cần SVG và một cửa sổ khác cần văn bản, tạo hai Circle với hai renderer thường rõ ràng hơn việc liên tục đổi renderer của một Circle dùng chung.

## 8. Những quy tắc cần giữ khi thiết kế API thay thế

Nếu quyết định hỗ trợ thay implementor trong lúc chạy, hãy thiết kế API có chủ đích:

- **Không chấp nhận null.** Một abstraction đang hoạt động cần có implementor hợp lệ. Kiểm tra tham số trước khi cập nhật.
- **Giữ hợp đồng ổn định.** Renderer mới phải thực hiện cùng implementor contract. Nếu renderer cần khả năng khác, hãy xem lại hợp đồng hoặc capability thay vì ép vào cùng kiểu.
- **Xác định phạm vi thay đổi.** Thay renderer cho một Shape, cho cả tài liệu, cho một phiên người dùng hay cho toàn ứng dụng? Đặt tham chiếu ở đúng phạm vi đó.
- **Quy định ngữ nghĩa thao tác đang chạy.** Nói rõ thao tác đã bắt đầu có được hoàn tất bằng renderer cũ không.
- **Xử lý tài nguyên.** Nếu renderer có vòng đời, xác định ai đóng và thời điểm đóng.
- **Giới hạn quyền thay đổi.** Chỉ thành phần có trách nhiệm cấu hình mới được thay renderer; không nên để mọi client tùy ý cập nhật nếu điều đó có thể phá trạng thái hệ thống.
- **Kiểm tra hành vi sau thay thế.** Cùng một dữ liệu hình học phải giữ nguyên ý nghĩa dù renderer thay đổi.

Nếu việc thay thế phải thực hiện nhiều bước như chuẩn bị renderer mới, xác thực cấu hình, chuyển trạng thái và giải phóng renderer cũ, hãy đóng gói quy trình đó trong một phương thức hoặc dịch vụ quản lý. Tránh để client tự cập nhật trường tham chiếu và tự xử lý các bước vòng đời.

## 9. Các lỗi thường gặp

- **Làm renderer có thể thay đổi dù không có yêu cầu.** Trường mutable và setter làm tăng trạng thái cần quản lý. Dùng tham chiếu bất biến nếu lựa chọn chỉ xảy ra lúc khởi tạo.
- **Thay renderer bằng cách sửa các lớp Shape.** Nếu mỗi lần đổi định dạng phải sửa **Circle** hoặc **Rectangle**, abstraction đang phụ thuộc vào công nghệ cụ thể.
- **Thay renderer toàn cục cho yêu cầu cục bộ.** Một người dùng đổi định dạng có thể vô tình ảnh hưởng các phiên khác nếu tham chiếu được đặt ở phạm vi singleton. Đặt implementor ở đúng phạm vi đối tượng hoặc request.
- **Đóng renderer cũ ngay sau khi thay tham chiếu.** Một thao tác đang chạy có thể vẫn dùng nó. Cần quy tắc đồng bộ và vòng đời.
- **Cho rằng AtomicReference làm mọi thứ thread-safe.** Nó chỉ quản lý việc đọc và ghi tham chiếu; concrete renderer vẫn cần tự bảo đảm an toàn khi được dùng đồng thời.
- **Thay implementor nhưng làm mất trạng thái abstraction.** Renderer chỉ nên chịu trách nhiệm phần triển khai. Dữ liệu hình học, lựa chọn nghiệp vụ và trạng thái của Shape cần tiếp tục thuộc về abstraction.
- **Dùng một renderer cho hai hợp đồng không tương thích.** Nếu implementor mới không thể đáp ứng ngữ nghĩa chung, hãy tạo adapter hoặc một hợp đồng khác phù hợp.

## 10. Tự kiểm tra

**Tình huống A:** Ứng dụng chỉ chọn SVG hoặc TEXT từ file cấu hình khi khởi động. Có cần phương thức **replaceRenderer()** trên mọi Shape không?

**Gợi ý:** Không. Factory đọc cấu hình, tạo renderer rồi truyền vào constructor. Trường implementor có thể là **final** để giữ wiring ổn định.

**Tình huống B:** Người dùng đang chỉnh một hình và muốn chuyển chế độ xem từ SVG sang văn bản mà không tạo lại dữ liệu hình. Cách nào phù hợp?

**Gợi ý:** Có thể cho abstraction hỗ trợ thay renderer trên cùng đối tượng. Cần kiểm tra tham số, xác định thời điểm áp dụng và quy định cách xử lý các thao tác đang chạy.

**Tình huống C:** Hai request đồng thời cần cùng một hình ở hai định dạng khác nhau. Có nên liên tục gọi **replaceRenderer()** trên một Shape dùng chung không?

**Gợi ý:** Không nên. Hai request có thể ghi đè lựa chọn của nhau. Tạo abstraction riêng cho từng request hoặc truyền renderer theo phạm vi xử lý của từng request.

**Tình huống D:** Renderer cũ giữ một stream và một lần vẽ vẫn đang chạy khi renderer được thay. Có thể đóng stream ngay sau khi thay tham chiếu không?

**Gợi ý:** Không nếu thao tác đang chạy vẫn có thể dùng stream đó. Cần chờ thao tác hoàn tất hoặc dùng cơ chế quản lý vòng đời bảo đảm renderer cũ không còn người dùng trước khi đóng.

Khi quyết định cách wiring trong Bridge, hãy bắt đầu từ thời điểm lựa chọn implementor và phạm vi của thay đổi. Cấu hình lúc tạo đối tượng phù hợp với lựa chọn ổn định; thay trực tiếp khi chạy phù hợp khi cùng một abstraction cần chuyển cách thực hiện trong phiên. Cả hai đều giữ nguyên nguyên tắc: abstraction làm việc qua implementor contract và composition nối hai chiều biến thể.
