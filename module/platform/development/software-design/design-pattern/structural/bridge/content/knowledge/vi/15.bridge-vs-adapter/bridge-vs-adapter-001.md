# So sánh mục tiêu tách hai chiều biến thể của Bridge với chuyển đổi giao diện của Adapter

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt mục tiêu thiết kế của Bridge và Adapter dù cả hai thường dùng composition và ủy quyền.
- Nhận diện khi nào cần tách hai chiều biến thể độc lập và khi nào cần chuyển đổi hai giao diện không tương thích.
- So sánh vai trò của Abstraction, Implementor, Target, Adapter và Adaptee.
- Đọc ví dụ Java trong đó Adapter kết nối một thư viện kết xuất cũ vào Implementor của Bridge.
- Chọn đúng mẫu, hoặc kết hợp cả hai khi hệ thống vừa cần kiến trúc linh hoạt vừa phải tích hợp API hiện có.

## Hai mẫu có thể giống nhau về cấu trúc nhưng khác nhau về ý định

Bridge và Adapter đều có thể giữ một đối tượng khác rồi chuyển tiếp lời gọi đến đối tượng đó. Nhìn vào một đoạn mã có trường tham chiếu và các phương thức ủy quyền, ta có thể thấy chúng khá giống nhau. Tuy nhiên, hai mẫu giải quyết hai vấn đề thiết kế khác nhau.

- **Bridge** tách một abstraction khỏi implementation của nó để hai chiều biến thể có thể phát triển độc lập. Ta chủ động thiết kế hai hợp đồng và nối chúng bằng composition.
- **Adapter** chuyển đổi một giao diện hiện có thành giao diện mà client đang mong đợi. Nó giúp hai thành phần vốn không tương thích có thể làm việc cùng nhau mà không phải sửa mã nguồn của thành phần được tích hợp.

Hãy bắt đầu từ vấn đề cần giải quyết. Nếu một ứng dụng có nhiều loại hình và nhiều cách kết xuất, hai chiều này cần được mở rộng độc lập; đó là tình huống của Bridge. Nếu ứng dụng đã có một thư viện cũ với API khác với hợp đồng mà nó cần sử dụng, ta cần một Adapter để chuyển đổi lời gọi và dữ liệu.

## Bridge: thiết kế hai chiều biến thể độc lập

Giả sử ứng dụng đồ họa có nhiều loại hình như `Circle` và `Rectangle`, đồng thời hỗ trợ nhiều cách kết xuất như SVG và raster. Nếu tạo một lớp cho mỗi tổ hợp, ta có thể phải viết `SvgCircle`, `RasterCircle`, `SvgRectangle`, `RasterRectangle` và tiếp tục nhân số lớp khi thêm hình hoặc renderer.

Bridge tổ chức hai chiều thành hai hệ riêng:

- **Abstraction:** `Shape` và các biến thể như `Circle`, `Rectangle` mô tả hình học và hành vi mà client cần.
- **Implementor:** `Renderer` và các biến thể như `SvgRenderer`, `RasterRenderer` mô tả cách thực hiện thao tác kết xuất.

`Shape` giữ một `Renderer` bằng composition. `Circle` yêu cầu renderer vẽ hình tròn; renderer quyết định cách tạo đầu ra. Thêm một loại hình không cần viết lại các renderer nếu hợp đồng đã đủ. Thêm renderer mới cũng không cần tạo lại mọi lớp hình.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() String
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(radius) String
        +drawRectangle(width, height) String
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

Bridge giả định hai phía được thiết kế để làm việc cùng nhau qua một hợp đồng có chủ đích. Mục tiêu của nó là tạo ra cấu trúc cho phép hai phía thay đổi độc lập trong tương lai.

## Adapter: chuyển đổi giao diện hiện có

Giả sử ứng dụng cũng cần sử dụng một thư viện raster cũ. Thư viện này có lớp `LegacyRasterEngine` với phương thức `paintDisk(diameterPixels)`, trong khi hợp đồng `Renderer` của ứng dụng yêu cầu `drawCircle(radius)`. Hai giao diện không khớp nhau:

- Thư viện nhận đường kính tính bằng pixel.
- Ứng dụng truyền bán kính theo đơn vị hình học logic.
- Tên và ngữ nghĩa phương thức khác nhau.

Ta không muốn sửa thư viện cũ hoặc để `Circle` biết về `LegacyRasterEngine`. Adapter cài đặt giao diện mà ứng dụng mong đợi, giữ một đối tượng thư viện cũ và chuyển đổi lời gọi sang API của thư viện đó.

Trong Adapter, các vai trò thường gặp là:

| Vai trò | Trách nhiệm |
|---|---|
| Target | Giao diện mà client muốn sử dụng, ví dụ `Renderer`. |
| Adapter | Cài đặt Target, chuyển đổi lời gọi và dữ liệu. |
| Adaptee | Thành phần có sẵn với giao diện không tương thích, ví dụ `LegacyRasterEngine`. |
| Client | Gọi Target mà không cần biết API gốc của Adaptee. |

```mermaid
classDiagram
    class Client
    class Renderer {
        <<interface>>
        +drawCircle(radius)
    }
    class LegacyRasterRendererAdapter {
        -LegacyRasterEngine engine
        +drawCircle(radius)
    }
    class LegacyRasterEngine {
        +paintDisk(diameterPixels)
    }
    Client --> Renderer
    Renderer <|.. LegacyRasterRendererAdapter
    LegacyRasterRendererAdapter o--> LegacyRasterEngine
```

Adapter thường xuất hiện khi cần tích hợp một thành phần đã tồn tại. Nó tập trung vào việc làm cho giao diện bên ngoài phù hợp với Target. Nó không nhất thiết tạo ra hai hệ phân cấp có thể mở rộng độc lập.

## So sánh trực tiếp

| Tiêu chí | Bridge | Adapter |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể đang bị ghép và cần phát triển độc lập | Hai giao diện hiện có không tương thích |
| Ý định | Tổ chức kiến trúc để abstraction và implementation thay đổi riêng | Chuyển đổi giao diện để client dùng được thành phần có sẵn |
| Thời điểm thường áp dụng | Khi thiết kế hoặc tái cấu trúc một hệ thống có nhiều chiều biến thể | Khi tích hợp thư viện, API hoặc lớp cũ |
| Hợp đồng | Thiết kế Implementor phù hợp với nhu cầu của Abstraction | Adapter cài đặt Target mà client mong đợi |
| Thành phần được bao bọc | Concrete Implementor được thiết kế cho hệ Bridge | Adaptee có API hiện hữu, có thể không thể sửa |
| Trọng tâm mã | Tách trách nhiệm và cho phép mở rộng hai hệ phân cấp | Chuyển đổi lời gọi, tham số, kết quả và đôi khi cả lỗi |
| Kết quả mong muốn | Thêm biến thể ở một phía mà ít ảnh hưởng phía kia | Dùng thành phần cũ qua một giao diện mới phù hợp |

Điểm phân biệt không nằm ở việc một lớp có chứa tham chiếu đến đối tượng khác hay không. Cả hai đều có thể làm vậy. Hãy nhìn vào ý định: Bridge tạo ranh giới giữa hai chiều biến thể; Adapter làm cầu nối giữa hai giao diện vốn không khớp.

## Ví dụ Java: Bridge có thể sử dụng Adapter làm Concrete Implementor

Một tình huống thực tế có thể cần cả hai mẫu. Ứng dụng đã thiết kế Bridge với `Shape` và `Renderer`, nhưng cần kết nối một thư viện raster cũ. Ta giữ Bridge để tách hình học khỏi cách kết xuất, đồng thời dùng Adapter để đưa thư viện cũ vào hợp đồng `Renderer`.

Đoạn mã dưới đây là một ví dụ Java độc lập. Các lớp hình chỉ biết `Renderer`; thư viện cũ chỉ biết API riêng của nó.

```java
import java.util.Locale;
import java.util.Objects;

// Implementor / Target: hợp đồng mà các hình cần.
interface Renderer {
    String drawCircle(double radius);
    String drawRectangle(double width, double height);
}

// Abstraction: giữ Renderer bằng composition.
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}

// Refined Abstraction: chỉ mô tả dữ liệu hình học.
final class Circle extends Shape {
    private final double radius;

    Circle(double radius, Renderer renderer) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius phải lớn hơn 0");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().drawCircle(radius);
    }
}

final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(double width, double height, Renderer renderer) {
        super(renderer);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("Kích thước phải lớn hơn 0");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().drawRectangle(width, height);
    }
}

// Concrete Implementor được thiết kế trực tiếp cho hợp đồng Renderer.
final class SvgRenderer implements Renderer {
    @Override
    public String drawCircle(double radius) {
        return String.format(Locale.ROOT,
                "<circle r=\"%.2f\" fill=\"none\" stroke=\"black\"/>",
                radius);
    }

    @Override
    public String drawRectangle(double width, double height) {
        return String.format(Locale.ROOT,
                "<rect width=\"%.2f\" height=\"%.2f\" "
                        + "fill=\"none\" stroke=\"black\"/>",
                width, height);
    }
}

// Adaptee: thư viện cũ có API và đơn vị riêng.
final class LegacyRasterEngine {
    String paintDisk(int diameterPixels) {
        return "legacy-disk(" + diameterPixels + "px)";
    }

    String paintBox(int widthPixels, int heightPixels) {
        return "legacy-box(" + widthPixels + "px," + heightPixels + "px)";
    }
}

// Adapter: chuyển Renderer API sang API của LegacyRasterEngine.
final class LegacyRasterRendererAdapter implements Renderer {
    private final LegacyRasterEngine engine;
    private final double pixelsPerUnit;

    LegacyRasterRendererAdapter(
            LegacyRasterEngine engine, double pixelsPerUnit) {
        this.engine = Objects.requireNonNull(engine);
        if (!Double.isFinite(pixelsPerUnit) || pixelsPerUnit <= 0) {
            throw new IllegalArgumentException(
                    "pixelsPerUnit phải là số dương hữu hạn");
        }
        this.pixelsPerUnit = pixelsPerUnit;
    }

    @Override
    public String drawCircle(double radius) {
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius phải lớn hơn 0");
        }
        int diameterPixels = toPixels(radius * 2);
        return engine.paintDisk(diameterPixels);
    }

    @Override
    public String drawRectangle(double width, double height) {
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("Kích thước phải lớn hơn 0");
        }
        return engine.paintBox(toPixels(width), toPixels(height));
    }

    private int toPixels(double logicalSize) {
        long rounded = Math.round(logicalSize * pixelsPerUnit);
        return Math.toIntExact(rounded);
    }
}

public class BridgeAdapterDemo {
    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer legacyRaster = new LegacyRasterRendererAdapter(
                new LegacyRasterEngine(), 3.0);

        Shape vectorCircle = new Circle(4, svg);
        Shape rasterCircle = new Circle(4, legacyRaster);
        Shape rasterRectangle = new Rectangle(6, 3, legacyRaster);

        System.out.println(vectorCircle.draw());
        System.out.println(rasterCircle.draw());
        System.out.println(rasterRectangle.draw());
    }
}
```

Trong ví dụ:

- `Shape`, `Circle` và `Rectangle` thuộc phía Abstraction của Bridge.
- `Renderer` là Implementor của Bridge và đồng thời là Target mà client muốn sử dụng.
- `SvgRenderer` là Concrete Implementor được thiết kế trực tiếp cho hợp đồng.
- `LegacyRasterEngine` là Adaptee với API cũ.
- `LegacyRasterRendererAdapter` là Adapter. Nó cũng đóng vai trò Concrete Implementor trong Bridge vì cài đặt `Renderer`.

Một `Circle` không cần biết renderer là SVG hay adapter cho thư viện raster cũ. Nó chỉ gọi `drawCircle(radius)`. Adapter chuyển bán kính logic thành đường kính pixel rồi gọi `paintDisk`. Như vậy, Bridge giữ hai chiều hình học và renderer độc lập; Adapter giải quyết sự không tương thích của một renderer cụ thể.

## Điều gì xảy ra nếu chỉ dùng Adapter?

Nếu ứng dụng chỉ có một lớp hình và một thư viện cũ, có thể chỉ cần `LegacyRasterRendererAdapter`. Client gọi Target, Adapter chuyển đổi sang Adaptee. Không nhất thiết phải tạo thêm hệ phân cấp `Shape` và `Renderer` nếu không có hai chiều biến thể cần quản lý.

Ngược lại, nếu ứng dụng cần nhiều loại hình và nhiều cách kết xuất, chỉ tạo Adapter cho thư viện cũ không giải quyết được sự bùng nổ lớp kết hợp giữa hình và renderer. Bridge cung cấp cấu trúc cho hai chiều; Adapter chỉ giải quyết việc tích hợp một implementation có giao diện khác.

## Điều gì xảy ra nếu chỉ dùng Bridge?

Nếu mọi renderer đều được thiết kế mới và có thể cài đặt trực tiếp hợp đồng `Renderer`, Bridge là đủ. Không cần Adapter vì không có giao diện cũ hoặc không tương thích cần chuyển đổi.

Nếu một thư viện hiện có không thể sửa và API của nó khác `Renderer`, không nên buộc `Shape` phụ thuộc trực tiếp vào thư viện đó. Hãy tạo Adapter cài đặt `Renderer`, sau đó đưa adapter vào Bridge như một Concrete Implementor. Hai mẫu giải quyết hai lớp vấn đề khác nhau trong cùng một kiến trúc.

## Adapter có thể xuất hiện ở đâu trong một kiến trúc Bridge?

Một hệ Bridge có thể có nhiều Concrete Implementor: một renderer SVG, một renderer raster mới và một adapter bao bọc thư viện raster cũ. Các lớp hình không cần phân biệt chúng. Chúng chỉ làm việc với `Renderer`.

```mermaid
flowchart LR
    Client[Client] --> Shape[Shape / Abstraction]
    Shape --> Contract[Renderer / Implementor]
    Contract --> SVG[SvgRenderer]
    Contract --> Raster[RasterRenderer]
    Contract --> Adapter[LegacyRasterRendererAdapter]
    Adapter --> Legacy[LegacyRasterEngine / Adaptee]
```

Sự kết hợp này hữu ích khi kiến trúc mới cần hỗ trợ nhiều implementation nhưng một số implementation phải dựa trên thư viện hoặc thiết bị cũ. Adapter giữ chi tiết chuyển đổi tại ranh giới tích hợp; Bridge giữ phần còn lại của hệ thống độc lập với từng cách kết xuất.

## Cách quyết định nên dùng mẫu nào

Hãy dùng các câu hỏi sau để chọn đúng ý định:

1. **Có hai chiều biến thể cần phát triển độc lập không?** Nếu có, cân nhắc Bridge. Ví dụ: nhiều loại báo cáo và nhiều định dạng xuất; nhiều loại hình và nhiều renderer.
2. **Có một giao diện hiện có không khớp với giao diện client cần không?** Nếu có, cân nhắc Adapter. Ví dụ: API cũ nhận pixel trong khi ứng dụng làm việc với đơn vị hình học.
3. **Có cả hai vấn đề không?** Dùng Bridge để tổ chức hai chiều, rồi dùng Adapter cho Concrete Implementor cần tích hợp API cũ.
4. **Chỉ cần một lần chuyển đổi giao diện và không có hai chiều biến thể?** Adapter đơn lẻ có thể đủ; không cần tạo Bridge chỉ vì có thể dùng composition.

| Tình huống | Lựa chọn phù hợp |
|---|---|
| Nhiều loại hình cần chạy trên nhiều renderer được thiết kế theo cùng hợp đồng | Bridge |
| Client cần dùng một thư viện cũ có phương thức hoặc đơn vị dữ liệu khác | Adapter |
| Nhiều loại hình cần nhiều renderer, trong đó một renderer là thư viện cũ | Bridge kết hợp Adapter |
| Chỉ có một backend ổn định và không dự kiến có biến thể thứ hai | Có thể dùng thiết kế đơn giản; chưa cần Bridge |

## Những nhầm lẫn thường gặp

- **Gọi mọi lớp ủy quyền là Adapter:** ủy quyền chỉ là kỹ thuật. Adapter phải chuyển đổi một giao diện không tương thích sang Target.
- **Dùng Bridge chỉ để bọc thư viện cũ:** nếu chỉ cần chuyển đổi API, Adapter là đủ. Bridge có ý nghĩa khi hai chiều biến thể cần độc lập.
- **Cho rằng Bridge và Adapter loại trừ nhau:** một Adapter hoàn toàn có thể là Concrete Implementor trong Bridge.
- **Để Abstraction biết API của Adaptee:** nếu `Shape` gọi `paintDisk()` hoặc truyền đơn vị pixel, chi tiết thư viện đã rò rỉ qua ranh giới.
- **Thiết kế Target theo API cũ:** Target nên phản ánh nhu cầu của client hoặc Implementor contract, không sao chép máy móc API của Adaptee.
- **Chuyển đổi dữ liệu không rõ ngữ nghĩa:** Adapter phải xác định đơn vị, làm tròn, miền giá trị, lỗi và giới hạn khi chuyển đổi tham số hoặc kết quả.

## Kiểm thử hai trách nhiệm riêng biệt

Khi dùng cả Bridge và Adapter, hãy tách kiểm thử theo vai trò:

1. **Kiểm thử Abstraction:** dùng fake `Renderer` để xác minh `Circle` và `Rectangle` truyền đúng tham số hình học. Các bài kiểm thử này không phụ thuộc SVG hay thư viện raster cũ.
2. **Kiểm thử Concrete Implementor:** xác minh renderer được thiết kế trực tiếp tạo đầu ra đúng theo hợp đồng.
3. **Kiểm thử Adapter:** xác minh lời gọi Target được chuyển thành đúng phương thức Adaptee, đúng đơn vị và đúng quy tắc xử lý lỗi.
4. **Kiểm thử tích hợp:** ghép các hình với từng renderer tương thích, bao gồm renderer được bọc bởi Adapter.

Ví dụ, với `pixelsPerUnit = 3`, hình tròn bán kính 4 đơn vị phải được Adapter chuyển thành đường kính 24 pixel. Kiểm thử adapter nên xác minh giá trị 24 được gửi đến `paintDisk`. Kiểm thử `Circle` chỉ cần xác minh bán kính 4 được gửi đến `Renderer`; nó không cần biết phép chuyển đổi pixel diễn ra ở đâu.

Khi thư viện cũ thay đổi API, phần cần kiểm tra hoặc sửa thường nằm trong Adapter. Khi thêm một loại hình, phần cần mở rộng thường nằm ở Abstraction và hợp đồng renderer nếu có thao tác mới. Khi thêm renderer mới tuân thủ Target, các lớp hình hiện tại không cần thay đổi.

## Ghi nhớ

Bridge tách abstraction và implementation thành hai chiều biến thể độc lập, còn Adapter chuyển đổi một giao diện hiện có để phù hợp với giao diện client mong đợi. Hai mẫu có thể cùng dùng composition và ủy quyền, nhưng ý định khác nhau. Khi một hệ Bridge cần tích hợp thư viện cũ, Adapter có thể cài đặt Implementor contract và trở thành một Concrete Implementor. Hãy chọn mẫu theo vấn đề cần giải quyết: tổ chức hai chiều biến thể, chuyển đổi giao diện, hoặc cả hai.
