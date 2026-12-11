# Thiết kế setter hoặc thao tác chuyển đổi chỉ khi thực sự cần thay động

Trong Bridge, abstraction nhận implementor qua constructor để có thể sử dụng một cách triển khai cụ thể. Nếu implementor không cần thay đổi trong vòng đời đối tượng, tham chiếu `private final` là lựa chọn đơn giản và an toàn. Chỉ khi yêu cầu thực tế đòi hỏi đổi cách triển khai sau khi đối tượng đã được tạo, ta mới cần một setter hoặc một thao tác chuyển đổi có kiểm soát.

Ví dụ, một hình vẽ có thể bắt đầu bằng renderer vector rồi chuyển sang renderer raster khi người dùng bật chế độ xem trước. Việc thay renderer là thay đổi ở trục implementation; hình vẫn giữ nguyên loại hình, dữ liệu và quy tắc nghiệp vụ. Bài này tập trung vào cách thiết kế điểm thay thế, chọn setter hay thao tác nghiệp vụ, và bảo đảm thay đổi đó nhất quán khi ứng dụng đang hoạt động.

## 1. Bắt đầu bằng constructor injection

Hãy khai báo hợp đồng implementor và truyền một implementation vào abstraction ngay khi tạo đối tượng:

```java
interface Renderer {
    void render(GeometryPath path);
}

final class Shape {
    private final Renderer renderer;
    private final GeometryPath geometry;

    Shape(Renderer renderer, GeometryPath geometry) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        this.geometry = java.util.Objects.requireNonNull(geometry);
    }

    public void draw() {
        renderer.render(geometry);
    }
}
```

Đối tượng `Shape` luôn có một renderer hợp lệ sau khi constructor chạy xong. Đây là lựa chọn phù hợp nếu ứng dụng chọn renderer tại thời điểm khởi tạo và giữ nguyên lựa chọn đó. Trường `final` diễn đạt rõ quyết định này, giúp lớp dễ suy luận và kiểm thử.

Không nên thêm setter chỉ vì có thể một ngày nào đó ứng dụng sẽ cần thay renderer. Một điểm thay đổi công khai làm tăng số trạng thái mà lớp phải quản lý: renderer có thể bị thay trong lúc vẽ, có thể là `null`, có thể không tương thích với dữ liệu hình học hoặc có thể đang giữ tài nguyên cần giải phóng. Hãy xác định một yêu cầu cụ thể trước khi mở khả năng thay đổi.

## 2. Khi nào cần thay implementor lúc runtime?

Thay implementor sau khi tạo đối tượng có ích khi lựa chọn implementation phụ thuộc vào một sự kiện xảy ra trong lúc ứng dụng đang chạy. Ví dụ:

- Người dùng chuyển giữa chế độ vector chất lượng cao và chế độ raster nhẹ hơn.
- Ứng dụng chuyển backend khi thiết bị hiện tại không còn khả dụng.
- Một kết nối hoặc dịch vụ triển khai được thay bằng implementation dự phòng sau khi hệ thống phát hiện lỗi.
- Một tác vụ cần đổi sang backend có cấu hình khác mà vẫn giữ nguyên abstraction và dữ liệu nghiệp vụ.
- Hệ thống cho phép thay đổi cấu hình render hoặc lưu trữ mà không tạo lại toàn bộ đối tượng nghiệp vụ.

Những tình huống này có một điểm chung: đối tượng abstraction cần tiếp tục tồn tại, còn cách thực hiện một thao tác có thể thay đổi. Nếu thay đổi chỉ xảy ra khi tạo đối tượng mới, constructor injection vẫn đủ. Nếu người dùng chỉ chọn một thuật toán cho từng lần gọi mà không cần giữ lựa chọn mới trên đối tượng, có thể truyền strategy hoặc implementor vào phương thức thay vì lưu setter có trạng thái.

| Nhu cầu | Cách thiết kế phù hợp |
|---|---|
| Implementation cố định suốt vòng đời đối tượng | Constructor injection và trường `private final` |
| Thay implementation bằng một thao tác đơn giản, có thể công khai trong API | Setter hoặc phương thức thay thế có kiểm soát |
| Thay implementation là một hành động nghiệp vụ có quy tắc, kiểm tra hoặc ghi nhận | Phương thức tên theo hành động như `switchRenderer(...)` hoặc `useFallbackBackend()` |
| Chọn implementation riêng cho từng lần thực hiện, không lưu lựa chọn mới | Truyền implementor vào phương thức thực hiện |
| Việc thay cần khởi tạo tài nguyên, kiểm tra tương thích và quản lý vòng đời | Factory hoặc service điều phối việc thay thế; abstraction chỉ nhận implementation đã sẵn sàng |

## 3. Setter và thao tác chuyển đổi có ý nghĩa khác nhau

Setter thường phù hợp khi việc thay tham chiếu chỉ là cập nhật một dependency và không có quy tắc nghiệp vụ bổ sung. Tên `setRenderer(...)` nói rõ rằng giá trị của một thuộc tính sẽ được thay. Phương thức này vẫn cần kiểm tra đầu vào và bảo vệ bất biến của lớp.

Nếu không cần quy tắc chuyển đổi riêng, API có thể chỉ là setter:

```java
public void setRenderer(Renderer renderer) {
    this.renderer.set(Objects.requireNonNull(renderer));
}
```

Đây là cách đặt tên phù hợp khi lớp chỉ công bố một thuộc tính có thể cập nhật. Nếu ứng dụng cần chính sách chuyển đổi, hãy dùng một thao tác có tên theo ý nghĩa đó và không để setter khác bỏ qua chính sách.

Một thao tác như `switchRenderer(...)` phù hợp khi việc thay đổi là một hành động có ý nghĩa với ứng dụng. Nó có thể kiểm tra người dùng có quyền đổi hay không, xác minh renderer mới hỗ trợ loại dữ liệu hiện tại, ghi nhận sự kiện, chuẩn bị tài nguyên hoặc xử lý lỗi trước khi công bố implementation mới.

Không cần tạo cả setter lẫn phương thức chuyển đổi cho cùng một trường nếu chúng làm cùng một việc. Hai lối vào có thể khiến client bỏ qua các quy tắc: một bên kiểm tra đầy đủ, bên kia chỉ gán trường. Hãy chọn một API công khai và đặt mọi điều kiện thay thế tại một nơi.

## 4. Ví dụ Java: thay renderer qua thao tác có kiểm soát

Ví dụ sau sử dụng `AtomicReference` để lưu renderer hiện hành. `Shape` giữ dữ liệu hình học bất biến; phương thức `switchRenderer` kiểm tra tham chiếu mới không null rồi thay nó một cách nguyên tử. Mỗi lần `draw()` lấy một tham chiếu cục bộ, vì vậy toàn bộ lần vẽ đó sử dụng cùng một renderer ngay cả khi một luồng khác thực hiện chuyển đổi.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class GeometryPath {
    private final String description;

    GeometryPath(String description) {
        this.description = Objects.requireNonNull(description);
    }

    String getDescription() {
        return description;
    }
}

interface Renderer {
    void render(GeometryPath path);
}

final class VectorRenderer implements Renderer {
    @Override
    public void render(GeometryPath path) {
        System.out.println("Render vector: " + path.getDescription());
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void render(GeometryPath path) {
        System.out.println("Render raster: " + path.getDescription());
    }
}

final class Shape {
    private final GeometryPath geometry;
    private final AtomicReference<Renderer> renderer;

    Shape(GeometryPath geometry, Renderer initialRenderer) {
        this.geometry = Objects.requireNonNull(geometry);
        this.renderer = new AtomicReference<>(
                Objects.requireNonNull(initialRenderer));
    }

    public void draw() {
        Renderer selected = renderer.get();
        selected.render(geometry);
    }

    public void switchRenderer(Renderer nextRenderer) {
        Renderer checked = Objects.requireNonNull(nextRenderer);
        renderer.set(checked);
    }
}

public class DynamicBridgeDemo {
    public static void main(String[] args) {
        GeometryPath triangle = new GeometryPath("triangle: A-B-C");
        Shape shape = new Shape(triangle, new VectorRenderer());

        shape.draw();

        // Chuyển implementation trong khi vẫn giữ nguyên Shape.
        shape.switchRenderer(new RasterRenderer());
        shape.draw();
    }
}
```

Kết quả minh họa:

```text
Render vector: triangle: A-B-C
Render raster: triangle: A-B-C
```

`Shape` không thay đổi dữ liệu hình học khi renderer được thay. Nó không cần biết renderer mới là vector hay raster; nó chỉ tiếp tục gọi hợp đồng `Renderer`. Đây là thay đổi độc lập ở phía implementation.

Trong ví dụ, `switchRenderer` chỉ gán tham chiếu sau khi kiểm tra `null`. Ứng dụng thực tế có thể thêm các kiểm tra tương thích hoặc quyền chuyển đổi tại đây. `AtomicReference.set()` bảo đảm luồng khác nhìn thấy tham chiếu mới và việc đọc/ghi tham chiếu là nguyên tử. Nó **không** tự làm cho `VectorRenderer` hoặc `RasterRenderer` an toàn khi nhiều luồng cùng gọi `render()`; tính an toàn đồng thời của chính implementation vẫn phải được thiết kế riêng.

## 5. Thay đổi phải hoàn tất trước khi công bố implementation mới

Nếu renderer mới cần cấu hình, kết nối hoặc tài nguyên, không nên gán nó vào abstraction trước rồi mới khởi tạo. Hãy chuẩn bị implementation ở bên ngoài, xác minh nó sẵn sàng, rồi mới chuyển tham chiếu:

```java
Renderer candidate = rendererFactory.create("raster");
rendererValidator.validate(candidate, currentGeometry);
candidateInitializer.initialize(candidate);

shape.switchRenderer(candidate);
```

Đoạn mã minh họa thứ tự phối hợp; các thành phần factory, validator và initializer phụ thuộc vào kiến trúc của ứng dụng. Ý tưởng là chỉ công bố một renderer đã tạo và kiểm tra thành công. Nếu bước chuẩn bị thất bại, renderer cũ vẫn tiếp tục được sử dụng.

Với thao tác chuyển đổi có quy tắc, có thể dùng một service để điều phối:

```java
import java.util.Objects;

interface RendererFactory {
    Renderer create(String rendererKey);
}

interface RendererValidator {
    void validate(Renderer renderer, GeometryPath geometry);
}

final class RendererSwitchService {
    private final RendererFactory factory;
    private final RendererValidator validator;

    RendererSwitchService(RendererFactory factory, RendererValidator validator) {
        this.factory = Objects.requireNonNull(factory);
        this.validator = Objects.requireNonNull(validator);
    }

    void switchTo(Shape shape, String rendererKey, GeometryPath geometry) {
        Renderer candidate = factory.create(rendererKey);
        validator.validate(candidate, geometry);
        shape.switchRenderer(candidate);
    }
}
```

Service này tách việc chọn và kiểm tra backend khỏi logic hình học của `Shape`. Nếu ứng dụng có quyền truy cập, audit hoặc chính sách chuyển đổi phức tạp, service là nơi phù hợp để áp dụng chúng. `Shape` chỉ nhận implementation tuân thủ hợp đồng và tiếp tục ủy quyền.

## 6. Kiểm soát trạng thái khi thay implementor

Trước khi chuyển đổi, hãy xác định trạng thái nào phải được giữ lại và trạng thái nào thuộc riêng implementation.

**Trạng thái của abstraction** như loại hình, kích thước, dữ liệu nghiệp vụ hoặc nội dung cần render thường phải giữ nguyên. Nó thuộc về đối tượng abstraction và không nên bị xóa chỉ vì renderer đổi.

**Trạng thái riêng của backend** như cache, connection pool, context vẽ, bộ đệm hoặc handle thiết bị có thể không chuyển được sang backend mới. Backend mới nên tự tạo trạng thái cần thiết từ cấu hình hoặc dữ liệu đầu vào trung lập. Nếu một phần trạng thái kỹ thuật cần được chuyển, hãy định nghĩa một snapshot hoặc cấu trúc dữ liệu trung lập có hợp đồng rõ ràng; tránh ép kiểu từ renderer cũ sang renderer mới.

Ví dụ, khi đổi từ renderer raster sang renderer vector, hình học và style vẫn có thể được giữ nguyên. Nhưng một `BufferedImage` đang nằm trong cache raster không tự động trở thành tài nguyên hợp lệ của renderer vector. Renderer mới cần tạo đầu ra theo cơ chế của chính nó.

| Thành phần | Khi thay implementor |
|---|---|
| Dữ liệu nghiệp vụ của abstraction | Giữ nguyên, trừ khi quy tắc nghiệp vụ yêu cầu thay đổi riêng |
| Hợp đồng implementor | Giữ ổn định để implementation mới có thể thay thế |
| Cache hoặc buffer nội bộ backend | Tạo lại hoặc làm mới theo chính sách backend |
| Tài nguyên đang mở | Giải phóng theo quy tắc vòng đời và sau khi không còn được sử dụng |
| Cấu hình chung cần cho backend mới | Truyền qua cấu hình trung lập hoặc factory |

## 7. Đồng thời và vòng đời tài nguyên

Với renderer stateless hoặc không cần giải phóng tài nguyên, `AtomicReference` là cách gọn để công bố implementation mới. Khi một renderer giữ tài nguyên cần đóng, việc `getAndSet(next)` rồi đóng ngay renderer cũ có thể gây lỗi: một luồng khác đã lấy tham chiếu cũ trong `draw()` và vẫn đang sử dụng nó.

Có ba hướng xử lý phổ biến:

1. **Đồng bộ hóa thao tác vẽ và thay thế.** Dùng cùng một khóa cho `draw()` và `switchRenderer()`. Cách này dễ hiểu, nhưng một lần render lâu sẽ giữ khóa và làm chậm việc thay renderer.
2. **Quản lý vòng đời bằng lease hoặc reference count.** Renderer cũ chỉ được đóng sau khi không còn lần vẽ nào đang sử dụng nó. Cách này phù hợp hơn khi có nhiều luồng và thao tác render dài, nhưng phức tạp hơn.
3. **Ủy quyền vòng đời cho container hoặc service.** Abstraction chỉ thay tham chiếu; một thành phần quản lý biết khi nào backend được tạo, ngừng nhận yêu cầu và giải phóng tài nguyên.

Ví dụ đồng bộ hóa đơn giản:

```java
final class SynchronizedShape {
    private Renderer renderer;
    private final GeometryPath geometry;

    SynchronizedShape(Renderer renderer, GeometryPath geometry) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        this.geometry = java.util.Objects.requireNonNull(geometry);
    }

    public synchronized void draw() {
        renderer.render(geometry);
    }

    public synchronized void switchRenderer(Renderer nextRenderer) {
        this.renderer = java.util.Objects.requireNonNull(nextRenderer);
    }
}
```

Vì cả hai phương thức đồng bộ trên cùng đối tượng, việc thay renderer sẽ chờ lần vẽ đang chạy kết thúc; lần vẽ tiếp theo sử dụng renderer mới. Ví dụ này chưa tự đóng renderer cũ. Nếu lớp sở hữu tài nguyên, cần bổ sung chính sách đóng rõ ràng và xử lý ngoại lệ khi đóng. Nếu renderer được chia sẻ bởi nhiều `Shape`, từng `Shape` không được tự ý đóng backend dùng chung.

## 8. Tránh các cách thay thế làm rò rỉ chi tiết implementation

**Công khai trường renderer.** Client có thể gán `null`, thay backend ngoài quy tắc hoặc đọc chi tiết nội bộ. Hãy giữ trường `private` và cung cấp đúng một thao tác thay thế có kiểm tra.

**Tạo concrete renderer trong abstraction.** Nếu `switchRenderer()` tự gọi `new RasterRenderer()` hoặc kiểm tra tên lớp để quyết định backend, abstraction bắt đầu phụ thuộc vào concrete implementor. Hãy để factory hoặc composition root chọn implementation rồi truyền vào.

**Thêm setter nhưng không có yêu cầu thay động.** Setter làm đối tượng có thêm trạng thái biến đổi và khiến việc kiểm thử phức tạp hơn. Nếu lựa chọn implementation cố định sau khi tạo, hãy giữ trường `final`.

**Thay renderer trong lúc đang thực hiện một thao tác mà không có chính sách nhất quán.** Nếu một thao tác gồm nhiều bước và mỗi bước đọc lại trường renderer, nó có thể dùng nhiều backend trong cùng một lần xử lý. Hãy lấy một snapshot tham chiếu ở đầu thao tác hoặc đồng bộ hóa toàn bộ thao tác.

**Đóng backend cũ ngay sau khi thay tham chiếu.** Luồng khác có thể vẫn đang sử dụng backend đó. Hãy quản lý thời điểm giải phóng theo vòng đời thực tế.

**Chuyển trạng thái bằng ép kiểu concrete.** Ví dụ lấy cache từ `RasterRenderer` rồi ép kiểu hoặc gán trực tiếp sang `VectorRenderer` làm hai implementation phụ thuộc vào nhau. Nếu cần chuyển dữ liệu, hãy dùng cấu trúc trung lập được cả hai phía hiểu.

## 9. Checklist trước khi thêm setter hoặc thao tác chuyển đổi

Trước khi mở API thay implementor, hãy xác nhận:

1. Có sự kiện hoặc yêu cầu cụ thể cần thay implementation sau khi đối tượng đã được tạo không?
2. Việc thay là cập nhật dependency đơn giản hay một hành động cần kiểm tra và ghi nhận?
3. Renderer mới có đáp ứng cùng hợp đồng và tương thích với dữ liệu abstraction hiện tại không?
4. Renderer mới đã được khởi tạo và kiểm tra trước khi công bố chưa?
5. Một thao tác đang chạy có thể tiếp tục dùng renderer cũ một cách an toàn không?
6. Ai sở hữu renderer và chịu trách nhiệm giải phóng tài nguyên sau khi thay?
7. Trạng thái nghiệp vụ nào phải giữ nguyên và trạng thái kỹ thuật nào cần tạo lại?
8. Có thể kiểm thử việc thay bằng một implementor giả để xác nhận hành vi không?

Nếu không có nhu cầu thay đổi trong lúc chạy, constructor injection với tham chiếu `private final` vẫn là thiết kế phù hợp. Nếu cần thay, hãy chọn một điểm vào duy nhất, đặt kiểm tra và quy tắc chuyển đổi ở đúng nơi, chuẩn bị backend mới trước khi công bố và xử lý vòng đời backend cũ theo cách ứng dụng sử dụng nó. Như vậy Bridge giữ được hai chiều độc lập mà không biến việc thay implementor thành một nguồn trạng thái khó kiểm soát.
