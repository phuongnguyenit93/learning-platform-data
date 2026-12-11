# Bridge và Proxy: kiểm soát truy cập đến implementation qua cùng hợp đồng

Bridge và Proxy có thể phối hợp trong cùng một thiết kế vì cả hai đều dùng composition và một interface chung, nhưng mục đích của chúng khác nhau. **Bridge tách abstraction khỏi implementation để hai chiều biến thể phát triển độc lập. Proxy đứng trước một đối tượng và kiểm soát cách client truy cập đối tượng đó qua cùng hợp đồng.**

Khi kết hợp, abstraction của Bridge giữ một tham chiếu đến implementor interface. Một Proxy có thể triển khai interface đó, kiểm tra quyền, trì hoãn việc tạo đối tượng thật, ghi nhận truy cập hoặc chuyển lời gọi đến một implementation ở xa. Đối với abstraction, Proxy vẫn là một implementor hợp lệ vì nó tuân theo cùng hợp đồng.

## 1. Phân biệt hai vấn đề thiết kế

Hãy xét một ứng dụng vẽ có nhiều loại hình và nhiều engine kết xuất:

- Chiều abstraction gồm `Circle`, `Rectangle` và các loại hình khác. Chúng giữ dữ liệu hình học và cung cấp hành vi vẽ.
- Chiều implementation gồm `SvgRenderer`, `RasterRenderer` hoặc `PdfRenderer`. Mỗi renderer tạo đầu ra theo một định dạng hoặc công nghệ riêng.

Đây là bài toán Bridge: loại hình và renderer cần thay đổi độc lập. Bây giờ giả sử một số tài liệu chỉ được phép kết xuất bởi người dùng có quyền, engine kết xuất tốn tài nguyên và chỉ nên được tạo khi thật sự cần. Ta cần kiểm soát việc truy cập đến renderer.

Đây là bài toán Proxy. Proxy có thể kiểm tra quyền trước khi gọi renderer, tạo renderer thật ở lần truy cập hợp lệ đầu tiên và ghi log các thao tác.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(geometry)
        +drawRectangle(geometry)
    }
    class SvgRenderer
    class RasterRenderer
    class AuthorizedRendererProxy {
        -Renderer target
        +drawCircle(geometry)
        +drawRectangle(geometry)
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : Bridge giữ hợp đồng
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
    Renderer <|.. AuthorizedRendererProxy
    AuthorizedRendererProxy --> Renderer : kiểm soát và ủy quyền
```

Trong sơ đồ, `Shape` không cần biết nó đang sử dụng `SvgRenderer` trực tiếp hay `AuthorizedRendererProxy`. Proxy triển khai cùng interface `Renderer`, sau đó quyết định có cho phép và chuyển tiếp lời gọi hay không.

## 2. Vai trò của Bridge và Proxy khi kết hợp

| Thành phần | Vai trò trong thiết kế |
|---|---|
| `Shape` | Abstraction của Bridge; cung cấp API cấp cao cho client. |
| `Circle`, `Rectangle` | Refined Abstraction; lưu dữ liệu hình học và quyết định thao tác cần gọi. |
| `Renderer` | Implementor; hợp đồng chung mà shape sử dụng. |
| `SvgRenderer`, `RasterRenderer` | Concrete Implementor; thực hiện kết xuất thật. |
| `AuthorizedRendererProxy` | Một implementor khác, đứng trước renderer thật để kiểm soát truy cập. |
| Client | Tạo shape với renderer hoặc proxy phù hợp. |

Proxy không thay thế Bridge. Bridge vẫn tách hai hệ phân cấp. Proxy bổ sung một lớp kiểm soát ở phía implementation. Nếu bỏ Proxy, Bridge vẫn có thể hoạt động với renderer thật. Nếu bỏ Bridge, Proxy vẫn có thể bảo vệ một renderer đơn lẻ. Khi cần cả hai, Proxy là một đối tượng có thể được truyền vào abstraction qua implementor interface.

## 3. Proxy giữ cùng hợp đồng với đối tượng thật

Điều kiện quan trọng để Proxy có thể đứng trước một implementation là nó phải cung cấp cùng interface mà client đang sử dụng. Với ví dụ renderer, cả đối tượng thật và Proxy đều triển khai `Renderer`.

```java
interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}
```

`Shape` chỉ phụ thuộc `Renderer`:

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

record CircleGeometry(double centerX, double centerY, double radius) {}

final class Circle extends Shape {
    private final CircleGeometry geometry;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Bán kính phải dương");
        }
        this.geometry = new CircleGeometry(centerX, centerY, radius);
    }

    @Override
    public void draw() {
        renderer().drawCircle(geometry);
    }
}
```

`Circle` không biết renderer có được tạo sẵn hay chưa, có kiểm tra quyền hay không, hoặc renderer chạy trong tiến trình hiện tại hay trên máy chủ khác. Những chi tiết đó thuộc implementor được truyền vào.

## 4. Protection Proxy: kiểm tra quyền trước khi truy cập

Một protection proxy kiểm tra danh tính hoặc quyền của người gọi trước khi chuyển tiếp thao tác. Trong ứng dụng thực tế, danh tính cần đến từ ngữ cảnh xác thực đáng tin cậy, chẳng hạn security context do framework quản lý. Không nên tin một `userId` tùy ý do client gửi lên.

Ví dụ hợp đồng quyền và ghi log:

```java
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

record RenderPrincipal(String userId, Set<String> roles) {
    RenderPrincipal {
        Objects.requireNonNull(userId);
        roles = Set.copyOf(roles);
    }
}

interface AccessPolicy {
    boolean isAllowed(RenderPrincipal principal, String operation);
}

interface AuditLog {
    void record(RenderPrincipal principal, String operation, boolean allowed);
}
```

`AccessPolicy` quyết định người dùng có được thực hiện thao tác hay không. `AuditLog` ghi nhận cả yêu cầu được phép và bị từ chối. Nếu yêu cầu audit là bắt buộc, lỗi khi ghi log cần làm thao tác thất bại theo chính sách fail-closed; không nên âm thầm bỏ qua lỗi rồi vẫn gọi renderer.

## 5. Virtual Proxy: trì hoãn tạo implementation tốn tài nguyên

Renderer thật có thể tải font, khởi tạo engine đồ họa hoặc cấp phát bộ nhớ lớn. Nếu ứng dụng tạo renderer ngay khi tạo mọi shape, thời gian khởi động và bộ nhớ có thể tăng dù nhiều shape chưa bao giờ được vẽ.

Virtual Proxy giữ một factory và chỉ tạo renderer thật khi có lời gọi hợp lệ đầu tiên. Trong ví dụ này, protection và lazy initialization được kết hợp trong cùng Proxy:

```java
final class AuthorizedRendererProxy implements Renderer {
    private final Supplier<? extends Renderer> rendererFactory;
    private final RenderPrincipal principal;
    private final AccessPolicy accessPolicy;
    private final AuditLog auditLog;
    private volatile Renderer target;

    AuthorizedRendererProxy(
        Supplier<? extends Renderer> rendererFactory,
        RenderPrincipal principal,
        AccessPolicy accessPolicy,
        AuditLog auditLog
    ) {
        this.rendererFactory = Objects.requireNonNull(rendererFactory);
        this.principal = Objects.requireNonNull(principal);
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
        this.auditLog = Objects.requireNonNull(auditLog);
    }

    private void checkAccess(String operation) {
        boolean allowed = accessPolicy.isAllowed(principal, operation);
        auditLog.record(principal, operation, allowed);
        if (!allowed) {
            throw new SecurityException(
                "Người dùng không được phép thực hiện: " + operation
            );
        }
    }

    private Renderer target() {
        Renderer current = target;
        if (current == null) {
            synchronized (this) {
                current = target;
                if (current == null) {
                    current = Objects.requireNonNull(rendererFactory.get());
                    target = current;
                }
            }
        }
        return current;
    }

    @Override
    public void drawCircle(CircleGeometry circle) {
        checkAccess("drawCircle");
        target().drawCircle(circle);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        checkAccess("drawRectangle");
        target().drawRectangle(rectangle);
    }
}
```

Thứ tự trong mỗi phương thức có ý nghĩa:

1. Proxy kiểm tra quyền.
2. Proxy ghi lại quyết định truy cập.
3. Chỉ khi được phép, Proxy mới lấy renderer thật. Nếu chưa có target, factory được gọi để tạo nó.
4. Proxy chuyển tiếp thao tác đến renderer thật.

Vì kiểm tra quyền xảy ra trước `target()`, người dùng không có quyền sẽ không kích hoạt việc tạo engine tốn tài nguyên. Trường `volatile` cùng khối `synchronized` bảo đảm việc khởi tạo lười chỉ tạo một target khi nhiều luồng gọi đồng thời. Nếu factory thất bại, target vẫn `null` và lần gọi sau có thể thử lại; ứng dụng có thể bổ sung chính sách retry hoặc trạng thái lỗi nếu cần.

## 6. Lắp ghép Bridge với Proxy tại composition root

Client tạo Proxy với factory của renderer thật, sau đó truyền Proxy vào shape như một `Renderer` bình thường:

```java
final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.printf(
            "SVG circle: center=(%.1f, %.1f), radius=%.1f%n",
            circle.centerX(), circle.centerY(), circle.radius()
        );
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.println("SVG rectangle: " + rectangle);
    }
}

public class BridgeProxyDemo {
    public static void main(String[] args) {
        RenderPrincipal principal = new RenderPrincipal(
            "designer-17", Set.of("designer")
        );

        AccessPolicy policy = (user, operation) ->
            user.roles().contains("designer");

        AuditLog audit = (user, operation, allowed) ->
            System.out.printf(
                "user=%s operation=%s allowed=%s%n",
                user.userId(), operation, allowed
            );

        Renderer protectedSvg = new AuthorizedRendererProxy(
            SvgRenderer::new,
            principal,
            policy,
            audit
        );

        Shape circle = new Circle(protectedSvg, 40, 30, 12);
        circle.draw();
    }
}
```

Trong ví dụ, `Circle` là refined abstraction của Bridge, `Renderer` là implementor, `SvgRenderer` là concrete renderer và `AuthorizedRendererProxy` là một implementor bọc renderer thật. Khi `circle.draw()` chạy, lời gọi đi qua Proxy trước khi đến `SvgRenderer`.

Nếu cần PDF hoặc raster, composition root có thể tạo Proxy khác với factory tương ứng. Không cần sửa `Circle` vì nó vẫn phụ thuộc `Renderer`.

## 7. Các kiểu Proxy và tình huống sử dụng

Proxy có nhiều biến thể theo mục tiêu kiểm soát truy cập:

| Loại Proxy | Mục đích | Ví dụ trong hệ thống Bridge |
|---|---|---|
| Protection Proxy | Kiểm tra quyền trước khi gọi đối tượng thật. | Chỉ người dùng có quyền mới được xuất tài liệu mật. |
| Virtual Proxy | Trì hoãn tạo hoặc tải đối tượng tốn tài nguyên. | Chỉ khởi tạo PDF engine khi thật sự cần xuất PDF. |
| Remote Proxy | Đại diện cho đối tượng ở tiến trình hoặc máy khác. | `Renderer` chuyển lệnh đến dịch vụ render từ xa. |
| Caching Proxy | Lưu kết quả để tránh tính toán hoặc truy xuất lặp lại. | Cache bản xem trước bất biến của một scene theo khóa nội dung. |
| Logging/Auditing Proxy | Ghi lại lời gọi và kết quả truy cập. | Ghi ai đã xuất bản vẽ nào và khi nào. |

Một Proxy có thể kết hợp nhiều trách nhiệm, nhưng cần cân nhắc thứ tự thực thi. Ví dụ, kiểm tra quyền phải diễn ra trước khi đọc cache chứa dữ liệu nhạy cảm; nếu cache trả dữ liệu trước khi kiểm tra quyền, Proxy có thể làm lộ thông tin.

Không phải mọi lớp bọc đều là Proxy. Một lớp bọc nhằm thêm hành vi như nén, mã hóa hoặc chuyển đổi dữ liệu có thể phù hợp với Decorator hoặc Adapter tùy mục tiêu. Hãy gọi tên theo trách nhiệm chính và hợp đồng mà lớp đó duy trì.

## 8. Phân biệt Proxy với Adapter và Decorator

Proxy, Adapter và Decorator thường có cấu trúc bên ngoài giống nhau: một lớp giữ tham chiếu đến đối tượng khác và có thể ủy quyền lời gọi. Ý định thiết kế giúp phân biệt chúng.

| Mẫu | Interface của lớp bọc | Mục đích chính |
|---|---|---|
| Proxy | Giữ cùng interface với đối tượng thật. | Kiểm soát quyền truy cập, thời điểm tạo, vị trí hoặc cách gọi đối tượng. |
| Adapter | Cung cấp interface khác với adaptee. | Chuyển đổi interface để client dùng được đối tượng hiện có. |
| Decorator | Giữ cùng interface với component. | Bổ sung trách nhiệm hoặc hành vi trước/sau lời gọi. |

Trong thiết kế Bridge + Proxy, `AuthorizedRendererProxy` phải triển khai `Renderer`, cùng hợp đồng với `SvgRenderer`. Nếu một thư viện canvas cũ cung cấp API không tương thích, cần Adapter để chuyển API cũ sang `Renderer`. Proxy không tự giải quyết sự không tương thích đó.

## 9. Ranh giới bảo mật và các rủi ro cần xử lý

Protection Proxy chỉ có tác dụng nếu mọi đường truy cập đến implementation đều đi qua nó. Nếu một module khác giữ tham chiếu trực tiếp đến `SvgRenderer` và gọi được mà không qua Proxy, kiểm tra quyền ở Proxy có thể bị bỏ qua.

Khi dùng Proxy để bảo vệ tài nguyên, hãy xác định:

- **Nguồn danh tính:** principal phải đến từ ngữ cảnh xác thực đáng tin cậy, không lấy trực tiếp từ dữ liệu người dùng tùy ý.
- **Quyền theo thao tác:** quyền `drawCircle` có thể khác quyền xuất PDF hoặc đọc tài liệu riêng tư. Không nên chỉ kiểm tra một cờ chung nếu nghiệp vụ yêu cầu quyền chi tiết.
- **Thời điểm kiểm tra:** nếu quyền có thể bị thu hồi trong phiên, cần kiểm tra theo từng thao tác hoặc theo chính sách cache quyền có thời hạn.
- **Thứ tự kiểm tra và cache:** không trả dữ liệu cache trước khi xác minh người dùng được phép truy cập dữ liệu đó.
- **Audit:** quyết định ghi log khi được phép và bị từ chối; xác định hành vi khi hệ thống audit gặp lỗi.
- **Lỗi:** không nuốt `SecurityException`, lỗi mạng hoặc lỗi từ renderer thật. Chuyển lỗi theo hợp đồng nhưng giữ nguyên nguyên nhân để chẩn đoán.
- **Vòng đời:** nếu Proxy tạo target và sở hữu target đó, phải có quy tắc đóng tài nguyên. Nếu target được chia sẻ từ container, Proxy không được tự ý đóng tài nguyên dùng chung.
- **Đồng thời:** target lazy, cache và trạng thái quyền phải an toàn khi nhiều luồng truy cập.

Proxy ở tầng ứng dụng không thay thế kiểm soát truy cập ở tầng dịch vụ hoặc hệ điều hành khi tài nguyên có thể được truy cập trực tiếp từ nơi khác. Với dữ liệu nhạy cảm, backend vẫn cần xác thực và phân quyền ở ranh giới tin cậy.

## 10. Kiểm thử Bridge và Proxy riêng biệt

Tách kiểm thử theo từng trách nhiệm giúp xác định lỗi nằm ở abstraction, renderer hay lớp kiểm soát truy cập.

### Kiểm thử Bridge

- Dùng fake `Renderer` để xác nhận `Circle.draw()` gửi đúng hình học.
- Dùng nhiều renderer để xác nhận cùng một abstraction có thể kết hợp với các concrete implementor khác nhau.
- Xác nhận thêm renderer mới không buộc sửa các lớp shape.

### Kiểm thử Proxy

- Người dùng được phép: Proxy ghi audit và chuyển lời gọi đúng một lần đến target.
- Người dùng bị từ chối: Proxy ném lỗi và không tạo target nếu dùng lazy initialization.
- Factory lỗi: Proxy không lưu target không hợp lệ và báo lỗi rõ ràng.
- Nhiều luồng gọi đồng thời: factory chỉ tạo một target nếu thiết kế yêu cầu chia sẻ một instance.
- Audit lỗi: hành vi phải đúng với chính sách fail-closed hoặc best-effort đã công bố.
- Quyền bị thu hồi: thao tác tiếp theo phải bị từ chối theo chính sách kiểm tra quyền.

### Kiểm thử tích hợp

Tạo một shape với Proxy bọc renderer thật hoặc fake renderer. Kiểm tra thứ tự: xác thực, ghi audit, khởi tạo target (nếu cần), sau đó mới gọi phương thức renderer. Thử cả renderer SVG và raster để bảo đảm Proxy vẫn đáp ứng cùng hợp đồng Bridge.

## 11. Lỗi thiết kế thường gặp

- **Proxy đổi interface:** nếu lớp bọc đổi tên phương thức hoặc chuyển đổi cấu trúc dữ liệu vì client cần một API khác, nó đang thực hiện vai trò Adapter.
- **Proxy không kiểm soát mọi đường truy cập:** client khác có thể gọi target trực tiếp và bỏ qua chính sách.
- **Tạo target trước khi kiểm tra quyền:** người không có quyền vẫn có thể kích hoạt việc tải tài nguyên đắt tiền.
- **Kiểm tra quyền một lần rồi cache quá lâu:** quyền bị thu hồi nhưng Proxy tiếp tục cho phép truy cập.
- **Ghi audit sau khi đã trả dữ liệu nhạy cảm:** nếu audit là yêu cầu bắt buộc, thứ tự này có thể vi phạm chính sách.
- **Proxy chứa logic nghiệp vụ của shape:** việc tính bán kính hoặc quyết định loại hình cần vẽ thuộc abstraction, không thuộc Proxy.
- **Proxy trở thành một implementor độc lập không cần target:** nếu lớp thực hiện toàn bộ công việc mà không kiểm soát hay đại diện cho đối tượng khác, có thể đó chỉ là một concrete implementor.
- **Không quy định quyền sở hữu target:** Proxy đóng một renderer dùng chung có thể làm hỏng các client khác.

## 12. Quy trình thiết kế Bridge kết hợp Proxy

Khi yêu cầu vừa cần nhiều loại abstraction/implementation vừa cần kiểm soát truy cập, hãy làm theo thứ tự:

1. Xác định hai chiều biến thể và lý do chúng cần thay đổi độc lập.
2. Định nghĩa implementor interface theo thao tác mà abstraction thực sự cần.
3. Tạo concrete implementor trực tiếp cho các công nghệ mới.
4. Xác định vấn đề truy cập: quyền, khởi tạo lười, truy cập từ xa, cache hay audit.
5. Tạo Proxy triển khai cùng implementor interface và giữ tham chiếu hoặc factory cho target thật.
6. Đặt chính sách truy cập, danh tính và audit trong các dependency rõ ràng; tránh hard-code người dùng hoặc quyền trong renderer.
7. Lắp ghép abstraction với Proxy ở composition root hoặc dependency injection container.
8. Bảo đảm client không thể đi vòng qua Proxy nếu Proxy là ranh giới bảo mật bắt buộc.
9. Kiểm thử riêng Bridge, Proxy và các tổ hợp quan trọng; xác minh vòng đời và đồng thời.

## 13. Tự kiểm tra

**Tình huống A:** Một `Circle` giữ `Renderer`; renderer có thể là SVG hoặc raster. Đây là trách nhiệm của mẫu nào?

**Gợi ý trả lời:** Bridge. Nó tách loại hình khỏi cơ chế kết xuất để hai chiều có thể thay đổi độc lập.

**Tình huống B:** Chỉ người dùng có vai trò `designer` mới được gọi `drawCircle`. Một lớp triển khai `Renderer`, kiểm tra quyền rồi chuyển lời gọi đến `SvgRenderer`. Đây là trách nhiệm của mẫu nào?

**Gợi ý trả lời:** Protection Proxy. Nó giữ cùng interface `Renderer` và kiểm soát truy cập đến đối tượng thật.

**Tình huống C:** Một engine PDF rất nặng và chỉ cần tạo khi người dùng xuất tài liệu lần đầu. Có thể kết hợp Proxy với Bridge không?

**Gợi ý trả lời:** Có. Virtual Proxy triển khai `Renderer`, giữ factory và tạo engine PDF ở lần gọi hợp lệ đầu tiên. Shape vẫn sử dụng cùng interface Bridge.

**Tình huống D:** Một thư viện vẽ cũ có phương thức `drawEllipse(left, top, width, height)` trong khi `Renderer` yêu cầu `drawCircle(centerX, centerY, radius)`. Có thể dùng Proxy để giải quyết không?

**Gợi ý trả lời:** Vấn đề chính là interface không tương thích, nên Adapter phù hợp để chuyển đổi lời gọi. Adapter đó có thể trở thành concrete implementor của Bridge. Proxy chỉ cần thêm nếu còn yêu cầu kiểm soát truy cập hoặc vòng đời.

**Tình huống E:** Proxy kiểm tra quyền khi tạo shape, nhưng người dùng có thể bị thu hồi quyền trong lúc ứng dụng vẫn chạy. Cần cân nhắc điều gì?

**Gợi ý trả lời:** Kiểm tra quyền ở thời điểm truy cập theo chính sách bảo mật, hoặc dùng cache quyền có thời hạn và cơ chế thu hồi rõ ràng. Kiểm tra một lần lúc tạo đối tượng không đủ nếu quyền có thể thay đổi.

Bridge và Proxy phối hợp tốt khi mỗi mẫu giữ đúng trách nhiệm: Bridge tổ chức hai chiều biến thể; Proxy kiểm soát cách truy cập một implementor qua cùng hợp đồng. Khi client chỉ biết interface đó, có thể thêm kiểm tra quyền, khởi tạo lười hoặc truy cập từ xa mà không làm rò rỉ các chi tiết này vào abstraction.
