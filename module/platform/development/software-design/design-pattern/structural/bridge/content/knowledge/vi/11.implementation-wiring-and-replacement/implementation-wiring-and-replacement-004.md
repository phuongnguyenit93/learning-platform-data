# Tích hợp dependency injection mà không buộc Bridge phụ thuộc framework

Bridge cần một đối tượng Implementor được truyền vào Abstraction để ủy quyền công việc. Java có thể thực hiện việc đó bằng constructor injection thuần túy; khi ứng dụng lớn hơn, một dependency injection (DI) container như Spring có thể tự tạo và lắp ghép các đối tượng. Cách tích hợp tốt giữ `Abstraction` và `Implementor` là mã Java thông thường, còn annotation, cấu hình và API của framework nằm ở composition root hoặc lớp cấu hình.

Ví dụ trong bài dùng `Shape` và `Renderer`. `Shape` giữ tham chiếu đến interface `Renderer`; `Circle` là một RefinedAbstraction; `VectorRenderer` và `RasterRenderer` là hai ConcreteImplementor. Cấu hình DI chọn renderer và truyền nó vào constructor của hình. Nhờ vậy, có thể thay backend qua cấu hình hoặc môi trường triển khai mà không đưa Spring vào các lớp của Bridge.

## 1. Phân biệt Bridge và dependency injection

Bridge và DI hỗ trợ nhau nhưng giải quyết hai vấn đề khác nhau:

- **Bridge** tổ chức hai chiều biến thể độc lập: hành vi cấp cao và cách thực thi nền tảng. Nó xác định Abstraction giữ một Implementor và ủy quyền qua hợp đồng.
- **Dependency injection** cung cấp đối tượng phụ thuộc cho một class từ bên ngoài. Nó quyết định ai tạo đối tượng, chọn implementation nào và lắp ghép object graph ra sao.
- **DI framework** tự động hóa việc tạo, cấu hình và quản lý vòng đời đối tượng. Nó là công cụ lắp ghép, không phải thành phần bắt buộc của mẫu Bridge.

Vì vậy, Bridge vẫn hoạt động khi không có framework. DI container chỉ thay thế phần khởi tạo thủ công khi hệ thống cần quản lý nhiều đối tượng, nhiều cấu hình hoặc vòng đời phức tạp.

| Thành phần | Trách nhiệm trong ví dụ |
|---|---|
| `Shape` | Abstraction, giữ tham chiếu `Renderer` |
| `Circle` | RefinedAbstraction, giữ dữ liệu hình học và gọi renderer |
| `Renderer` | Implementor, hợp đồng thao tác vẽ |
| `VectorRenderer`, `RasterRenderer` | ConcreteImplementor, cách thực hiện vẽ |
| Composition root / DI configuration | Chọn renderer và truyền nó vào constructor |

## 2. Giữ phần Bridge thuần Java

Các lớp cốt lõi chỉ cần biết interface và dữ liệu nghiệp vụ. Chúng không cần import annotation, container, context hoặc API cấu hình của framework.

```java
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius);
    }
}
```

`Shape` phụ thuộc vào `Renderer` qua constructor và trường có kiểu interface. `Circle` không biết renderer cụ thể nào được chọn. Việc kiểm tra tham số và hành vi `draw()` thuộc về mô hình Java; chúng không cần framework để hoạt động.

Hai implementation cũng có thể là class Java thông thường:

```java
final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf("Vector circle at (%.1f, %.1f), r=%.1f%n",
                centerX, centerY, radius);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf("Rasterize circle at (%.1f, %.1f), r=%.1f%n",
                centerX, centerY, radius);
    }
}
```

Trong ứng dụng đồ họa thật, các renderer có thể gọi thư viện vector hoặc raster. Chi tiết thư viện nằm bên trong ConcreteImplementor. Không cần thêm annotation Spring vào `Renderer`, `Shape`, `Circle` hay các class triển khai chỉ để container có thể tạo chúng.

## 3. Lắp ghép thủ công trước khi dùng container

Constructor injection không đồng nghĩa với Spring. Truyền dependency qua constructor đã là dependency injection, kể cả khi client tự tạo đối tượng.

```java
public class GraphicsApplication {
    public static void main(String[] args) {
        Renderer renderer = new VectorRenderer();
        Shape preview = new Circle(renderer, 50, 50, 20);

        preview.draw();
    }
}
```

Đây là một composition root tối giản: ứng dụng tạo implementation rồi truyền nó vào abstraction. Cách làm phù hợp khi object graph nhỏ, cấu hình đơn giản và không cần container quản lý vòng đời. Khi có nhiều implementation, môi trường chạy hoặc dependency lồng nhau, có thể chuyển phần lắp ghép sang DI framework mà vẫn giữ nguyên constructor của `Shape`.

## 4. Dùng Spring configuration làm composition root

Spring có thể tạo các ConcreteImplementor và chọn một renderer đang hoạt động. Đặt cấu hình này trong package khởi tạo ứng dụng hoặc module cấu hình, nơi được phép phụ thuộc vào Spring và các implementation cụ thể.

Ví dụ cấu hình dùng `graphics.renderer` để chọn `vector` hoặc `raster`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
class GraphicsConfiguration {

    @Bean(name = "activeRenderer")
    @Primary
    Renderer activeRenderer(
            @Value("${graphics.renderer:vector}") String rendererKind) {
        if ("vector".equalsIgnoreCase(rendererKind)) {
            return new VectorRenderer();
        }
        if ("raster".equalsIgnoreCase(rendererKind)) {
            return new RasterRenderer();
        }
        throw new IllegalArgumentException(
                "Unsupported graphics.renderer: " + rendererKind);
    }

    @Bean
    Shape previewShape(@Qualifier("activeRenderer") Renderer renderer) {
        return new Circle(renderer, 50, 50, 20);
    }
}
```

Đặt giá trị trong cấu hình ứng dụng:

```properties
graphics.renderer=vector
```

Đổi thành `raster` để container tạo `previewShape` với `RasterRenderer`. `Shape` và `Circle` không thay đổi, vì chúng chỉ nhận `Renderer`. `@Qualifier` xác định bean được truyền vào `previewShape`; nó hữu ích khi context có nhiều bean cùng triển khai một interface. `@Primary` đánh dấu bean đang hoạt động là lựa chọn mặc định cho những điểm inject `Renderer` không ghi qualifier.

Trong ví dụ, `activeRenderer` là bean điều phối lựa chọn giữa hai implementation. Cách này giúp quy tắc lựa chọn tập trung tại composition root. Nếu số backend tăng nhiều, có thể thay các nhánh `if` bằng registry hoặc factory chuyên biệt ở tầng cấu hình. Không nên chuyển nhánh chọn backend vào `Shape` hoặc `Circle`.

## 5. Sơ đồ chiều phụ thuộc khi dùng DI framework

DI configuration biết cả abstraction và concrete implementation để lắp ghép. Phần Bridge cốt lõi chỉ biết interface `Renderer` và các kiểu Java của miền thiết kế.

```mermaid
flowchart TD
    Client --> Shape
    Shape --> Renderer
    Circle -- extends --> Shape
    VectorRenderer -- implements --> Renderer
    RasterRenderer -- implements --> Renderer
    SpringConfig --> Shape
    SpringConfig --> VectorRenderer
    SpringConfig --> RasterRenderer
    SpringConfig --> SpringContainer
```

Đọc sơ đồ theo các tầng:

- `Shape` gọi qua `Renderer`; nó không gọi Spring container.
- `VectorRenderer` và `RasterRenderer` thực hiện interface `Renderer`.
- `SpringConfig` chọn implementation và tạo `Shape` bằng constructor.
- Spring container gọi các phương thức `@Bean` và quản lý các bean được khai báo.

Điều cần giữ là dependency của domain/core không hướng vào framework. Module cấu hình có thể phụ thuộc vào domain và infrastructure vì nhiệm vụ của nó là lắp ghép chúng.

## 6. Chọn implementation theo môi trường hoặc cấu hình

Có nhiều cách để lựa chọn ConcreteImplementor. Hãy chọn cách phù hợp với quy mô cấu hình và cách triển khai ứng dụng.

| Cách chọn | Phù hợp khi | Lưu ý |
|---|---|---|
| Property như `graphics.renderer` | Một ứng dụng chỉ cần một renderer hoạt động tại một thời điểm | Kiểm tra giá trị cấu hình khi khởi động |
| `@Qualifier` | Có nhiều bean cùng interface và một điểm lắp ghép cần chọn bean cụ thể | Giữ tên qualifier ở lớp cấu hình hoặc adapter của ứng dụng |
| `@Primary` | Có một implementation mặc định cho phần lớn điểm inject | Dùng qualifier khi cần lựa chọn khác mặc định |
| `@Profile` | Tập bean khác nhau theo môi trường triển khai | Không biến profile thành logic nghiệp vụ |
| Factory / registry | Việc lựa chọn dựa trên loại yêu cầu hoặc nhiều tiêu chí runtime | Đặt factory ở tầng điều phối, không đặt trong Abstraction |

Ví dụ với profile, có thể khai báo các cấu hình riêng cho môi trường thử nghiệm và môi trường sản xuất. Tuy nhiên, profile là lựa chọn lúc khởi tạo context; nó không tự động thay một dependency đang được giữ trong đối tượng đã tạo. Nếu cần đổi implementation trên một đối tượng đang chạy, phải thiết kế cơ chế thay thế runtime riêng và xem xét trạng thái, đồng bộ, tài nguyên cùng tính nhất quán.

Với ứng dụng cần xử lý nhiều renderer trong cùng một tiến trình, có thể inject một registry `Map<String, Renderer>` hoặc một factory nhận loại đầu ra. Registry/factory nên chuyển khóa cấu hình thành lựa chọn implementation một lần tại tầng điều phối. `Shape` vẫn nhận một `Renderer` cụ thể qua constructor.

## 7. Quản lý vòng đời bean và tài nguyên

DI container không chỉ tạo đối tượng mà còn có thể quản lý vòng đời. Cần chọn scope dựa trên trạng thái và tài nguyên mà ConcreteImplementor sở hữu.

- Renderer không trạng thái hoặc an toàn khi chia sẻ thường có thể dùng singleton bean.
- Renderer giữ canvas, document, buffer hoặc session riêng cần scope tương ứng với tài nguyên đó.
- Renderer mở file, connection hoặc native handle phải có quy tắc đóng rõ ràng. Nếu container quản lý việc hủy bean, hãy khai báo callback hoặc giao diện đóng phù hợp với framework.
- Không giả định mọi implementation đều an toàn đa luồng chỉ vì Spring tạo chúng thành singleton.

Ví dụ `VectorRenderer` ghi lệnh độc lập có thể không giữ trạng thái theo từng hình. Một `RasterRenderer` gắn với bộ đệm pixel cụ thể có thể cần một instance cho mỗi canvas. Nếu inject singleton có trạng thái vào nhiều `Shape`, dữ liệu của các phiên vẽ có thể bị trộn lẫn. Hãy quyết định scope dựa trên quyền sở hữu tài nguyên và cách sử dụng đồng thời.

## 8. Kiểm thử mà không khởi động Spring

Vì `Shape` không phụ thuộc container, có thể kiểm thử bằng cách tạo một renderer giả và truyền trực tiếp qua constructor:

```java
final class RecordingRenderer implements Renderer {
    private double lastRadius;
    private boolean called;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        lastRadius = radius;
        called = true;
    }

    boolean called() {
        return called;
    }

    double lastRadius() {
        return lastRadius;
    }
}

// Trong unit test:
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 10, 10, 5);
circle.draw();

if (!fake.called() || fake.lastRadius() != 5) {
    throw new AssertionError("Circle did not delegate correctly");
}
```

Unit test này kiểm tra hành vi của Bridge mà không cần tạo Spring context. Nên kiểm thử riêng cấu hình DI để xác nhận property `vector` chọn đúng bean, property `raster` chọn đúng bean, và giá trị không hợp lệ làm ứng dụng báo lỗi rõ ràng khi khởi động. Như vậy, lỗi logic và lỗi lắp ghép được phát hiện ở đúng lớp.

## 9. Những cách tích hợp làm Bridge phụ thuộc framework

| Cách làm | Vấn đề | Cách tổ chức lại |
|---|---|---|
| Đặt `@Autowired` hoặc `@Component` trực tiếp lên mọi lớp domain | Mô hình Bridge phụ thuộc annotation và cơ chế quét component | Giữ domain thuần Java, khai báo bean trong configuration |
| `Shape` gọi `ApplicationContext.getBean()` | Abstraction trở thành service locator và biết container | Truyền `Renderer` qua constructor |
| Constructor nhận `VectorRenderer` cụ thể | Khó thay implementation và kiểm thử bằng fake | Nhận interface `Renderer` |
| `Circle` tự đọc property môi trường | Logic domain biết cấu hình triển khai | Đọc property ở configuration và truyền bean đã chọn |
| ConcreteImplementor gọi ngược Spring để lấy `Shape` | Tạo phụ thuộc vòng và đảo chiều kiến trúc | Truyền dữ liệu cần thiết qua hợp đồng hoặc callback trung lập |
| Dùng singleton cho renderer có trạng thái theo canvas | Có thể trộn trạng thái giữa các phiên | Chọn scope hoặc factory theo vòng đời tài nguyên |

Annotation không phải lúc nào cũng sai. Với một ứng dụng nhỏ, dùng `@Component` cho adapter hạ tầng có thể là lựa chọn thực tế. Điều cần tránh là để framework trở thành hợp đồng mà domain bắt buộc phải hiểu. Nếu muốn domain có thể chạy độc lập, giữ các lớp cốt lõi thuần Java và đặt tích hợp ở biên ứng dụng.

## 10. Quy trình tích hợp DI cho Bridge

1. **Xác định interface Implementor.** Chỉ khai báo thao tác mà Abstraction cần; không đưa API của container vào hợp đồng.
2. **Viết Abstraction bằng constructor injection.** Giữ dependency ở kiểu interface và kiểm tra giá trị bắt buộc.
3. **Triển khai ConcreteImplementor độc lập.** Không yêu cầu các lớp này kế thừa class của framework nếu không có lý do kỹ thuật rõ ràng.
4. **Chọn điểm lắp ghép.** Đặt cấu hình bean, property, qualifier, profile hoặc factory trong composition root.
5. **Chọn scope theo vòng đời.** Xác định renderer có thể chia sẻ hay cần instance gắn với từng tài nguyên.
6. **Kiểm tra lựa chọn lúc khởi động.** Báo lỗi sớm nếu thiếu bean, trùng lựa chọn hoặc property không hợp lệ.
7. **Tách unit test và wiring test.** Unit test dùng fake qua constructor; wiring test xác nhận container tạo đúng object graph.

## 11. Checklist rà soát

- [ ] Abstraction giữ tham chiếu đến interface Implementor, không giữ concrete class hoặc container.
- [ ] Constructor injection hoạt động độc lập với framework.
- [ ] Các lớp Bridge cốt lõi không import annotation hoặc API DI framework.
- [ ] ConcreteImplementor không gọi service locator hoặc lấy bean từ container.
- [ ] Composition root chịu trách nhiệm chọn và lắp ghép implementation.
- [ ] `@Qualifier`, `@Primary`, property hoặc profile được dùng nhất quán khi có nhiều bean.
- [ ] Scope và vòng đời bean phù hợp với trạng thái, tài nguyên và yêu cầu đồng thời.
- [ ] Unit test có thể chạy mà không khởi động DI container.
- [ ] Wiring test xác nhận đúng implementation được inject theo cấu hình.

DI framework giúp quản lý việc tạo và thay thế ConcreteImplementor ở quy mô ứng dụng. Bridge vẫn được xác định bởi hợp đồng Implementor và composition trong Abstraction. Khi đặt cấu hình ở composition root và giữ các lớp cốt lõi thuần Java, ta có thể dùng container để lắp ghép object graph mà không khóa thiết kế Bridge vào một framework cụ thể.
