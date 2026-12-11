# Giải thích vì sao cấu trúc composition tương tự chưa đủ để xác định cùng một mẫu

Nhiều mẫu thiết kế dùng **composition** và **ủy quyền**: một đối tượng giữ tham chiếu đến interface hoặc đối tượng khác, sau đó chuyển tiếp lời gọi. Vì vậy, chỉ nhìn thấy một trường kiểu interface trong class diagram chưa đủ để kết luận đó là Bridge, Adapter hay Strategy. Ba mẫu có thể trông gần giống nhau về mã Java, nhưng giải quyết những vấn đề khác nhau.

Muốn nhận diện đúng mẫu, hãy hỏi cấu trúc đó được tạo ra để làm gì, ai là client, hợp đồng nào được giữ ổn định và chiều thay đổi nào cần được tách. **Bridge** tách abstraction khỏi implementation để hai chiều biến thể phát triển độc lập. **Adapter** chuyển đổi một interface hiện có sang interface mà client mong đợi. **Strategy** đóng gói các thuật toán hoặc chính sách có thể thay thế trong cùng một ngữ cảnh. Composition là kỹ thuật triển khai phổ biến của cả ba; ý định thiết kế mới quyết định tên mẫu.

## 1. Vì sao các class diagram có thể giống nhau?

Xét ba cấu trúc đơn giản:

```mermaid
flowchart TB
    subgraph B[Bridge]
        BC[Client] --> BA[Abstraction]
        BA --> BI[Implementor]
        BI -. được thực hiện bởi .-> BCI[ConcreteImplementor]
    end
    subgraph A[Object Adapter]
        AC[Client] --> AT[Target interface]
        AT -. triển khai bởi .-> AA[Adapter]
        AA --> AD[Adaptee]
    end
    subgraph S[Strategy]
        SC[Client] --> SX[Context]
        SX --> SI[Strategy]
        SI -. được thực hiện bởi .-> SCI[ConcreteStrategy]
    end
```

Ở cả ba cấu trúc, một class có thể giữ tham chiếu đến một interface rồi ủy quyền lời gọi. Nhưng vai trò của tham chiếu đó khác nhau:

- Trong Bridge, `Abstraction` giữ `Implementor` vì thiết kế cần hai hệ phân cấp biến thể độc lập.
- Trong Object Adapter, `Adapter` giữ `Adaptee` để chuyển đổi giữa hai interface vốn không tương thích.
- Trong Strategy, `Context` giữ `Strategy` để sử dụng một thuật toán hoặc chính sách có thể thay thế.

Do đó, các câu hỏi như “class có một field interface không?” hoặc “method có gọi delegate không?” chỉ cho biết cách cài đặt. Chúng chưa cho biết vấn đề thiết kế nào đang được giải quyết.

## 2. Bridge: chủ động tách hai chiều biến thể

Bridge phù hợp khi có hai chiều thay đổi có lý do phát triển độc lập. Ví dụ, một ứng dụng đồ họa có nhiều loại hình và nhiều cách render:

- Phía abstraction: `Circle`, `Rectangle` và các loại hình mới.
- Phía implementation: `VectorRenderer`, `RasterRenderer` và các renderer mới.

`Shape` giữ interface `Renderer`. Các lớp hình kế thừa `Shape`, còn renderer triển khai `Renderer`. Client có thể ghép bất kỳ cặp tương thích nào qua constructor.

```java
interface Renderer {
    void drawCircle(double x, double y, double radius);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(x, y, radius);
    }
}

final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Vẽ đường vector: " + x + ", " + y + ", " + radius);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Rasterize pixel: " + x + ", " + y + ", " + radius);
    }
}
```

Client lắp ghép các chiều:

```java
Shape vectorCircle = new Circle(new VectorRenderer(), 10, 10, 5);
Shape rasterCircle = new Circle(new RasterRenderer(), 10, 10, 5);

vectorCircle.draw();
rasterCircle.draw();
```

Điểm cốt lõi là `Circle` không được tạo riêng cho từng renderer. Nếu thêm `SvgRenderer`, nó có thể được ghép với `Circle` mà không cần tạo `SvgCircle`. Nếu thêm `Rectangle`, nó có thể dùng renderer hiện có. Bridge tổ chức hai chiều thay đổi và cho phép chúng được mở rộng độc lập qua hợp đồng `Renderer`.

Bridge không bảo đảm mọi cặp đều hợp lệ. Nếu một renderer thiếu năng lực mà một hình yêu cầu, cần biểu diễn capability hoặc quy tắc tương thích riêng. Điều đó không làm thay đổi ý định chính của Bridge.

## 3. Adapter: làm cho interface không tương thích có thể làm việc cùng nhau

Adapter thường xuất hiện khi client đã có một interface đích mà nó mong đợi, nhưng thư viện hoặc hệ thống hiện tại cung cấp một API khác. Ta tạo Adapter triển khai interface đích, giữ đối tượng Adaptee và chuyển đổi lời gọi hoặc dữ liệu.

Ví dụ, ứng dụng muốn vẽ ảnh qua interface `ImageRenderer`, trong khi thư viện cũ chỉ cung cấp `LegacyBitmapLibrary.drawBitmap()` với tên phương thức và tham số khác:

```java
interface ImageRenderer {
    void render(String filePath, int width, int height);
}

final class LegacyBitmapLibrary {
    void drawBitmap(String path, int targetWidthPx, int targetHeightPx) {
        System.out.printf("Bitmap cũ: %s (%d x %d)%n",
                path, targetWidthPx, targetHeightPx);
    }
}

final class BitmapRendererAdapter implements ImageRenderer {
    private final LegacyBitmapLibrary adaptee;

    BitmapRendererAdapter(LegacyBitmapLibrary adaptee) {
        this.adaptee = java.util.Objects.requireNonNull(adaptee);
    }

    @Override
    public void render(String filePath, int width, int height) {
        adaptee.drawBitmap(filePath, width, height);
    }
}
```

Client chỉ biết `ImageRenderer`:

```java
ImageRenderer renderer =
        new BitmapRendererAdapter(new LegacyBitmapLibrary());
renderer.render("logo.png", 320, 180);
```

`BitmapRendererAdapter` có composition và ủy quyền giống ví dụ Bridge. Tuy nhiên, mục đích của nó là chuyển interface của thư viện cũ sang hợp đồng mà client đã mong đợi. Ta không tạo hai hệ phân cấp biến thể cần phát triển độc lập; ta tạo một lớp biên để tích hợp một API không tương thích.

Adapter có thể phải chuyển đổi tên phương thức, thứ tự tham số, đơn vị đo, kiểu dữ liệu, mô hình lỗi hoặc vòng đời tài nguyên. Ví dụ, một API cũ nhận số tiền theo xu trong khi interface mới dùng kiểu tiền theo đơn vị chính; Adapter chịu trách nhiệm chuyển đổi và kiểm tra overflow nếu cần.

## 4. So sánh ý định, vai trò và lý do thay đổi

| Tiêu chí | Bridge | Adapter | Strategy |
|---|---|---|---|
| Vấn đề cần giải quyết | Hai chiều biến thể đang bị ghép chặt | Hai interface không tương thích cần kết nối | Một ngữ cảnh cần thay đổi thuật toán hoặc chính sách |
| Đối tượng giữ dependency | Abstraction giữ Implementor | Adapter giữ Adaptee | Context giữ Strategy |
| Vai trò của interface được giữ | Hợp đồng implementation được thiết kế cho abstraction | API hiện có được bọc để đáp ứng Target | Hợp đồng thuật toán chung cho nhiều chiến lược |
| Số chiều thay đổi chính | Hai chiều: abstraction và implementation | Trọng tâm là chuyển đổi interface | Một họ thuật toán hoặc chính sách |
| Lý do tạo class | Cho hai hệ phân cấp tiến hóa độc lập | Tích hợp thành phần sẵn có mà không sửa client hoặc Adaptee | Đóng gói các cách xử lý có thể thay thế |
| Câu hỏi nhận diện | Có cần mở rộng cả abstraction lẫn cách thực thi độc lập không? | Có API sẵn có nào cần chuyển sang Target không? | Có nhiều thuật toán cùng giải quyết một nhiệm vụ để Context lựa chọn không? |

Các vai trò không nên được xác định chỉ bằng tên class. Một class tên `RendererAdapter` có thể là Adapter nếu nó chuyển API thư viện đồ họa cũ sang `Renderer`; một class tên `Renderer` trong Bridge có thể là Implementor nếu abstraction được thiết kế để dùng nhiều cách render. Hãy nhìn vào hợp đồng và lý do thay đổi.

## 5. Strategy cũng dùng composition nhưng có ý định khác

Strategy đóng gói một họ thuật toán có thể thay thế. Context giữ một Strategy và gọi nó khi cần thực hiện nhiệm vụ. Ví dụ, một dịch vụ tính phí có thể lựa chọn cách tính thuế theo chính sách:

```java
interface TaxStrategy {
    long calculateTax(long taxableAmount);
}

final class StandardTaxStrategy implements TaxStrategy {
    @Override
    public long calculateTax(long taxableAmount) {
        return taxableAmount / 10;
    }
}

final class ReducedTaxStrategy implements TaxStrategy {
    @Override
    public long calculateTax(long taxableAmount) {
        return taxableAmount / 20;
    }
}

final class InvoiceCalculator {
    private final TaxStrategy taxStrategy;

    InvoiceCalculator(TaxStrategy taxStrategy) {
        this.taxStrategy = java.util.Objects.requireNonNull(taxStrategy);
    }

    long total(long netAmount) {
        return netAmount + taxStrategy.calculateTax(netAmount);
    }
}
```

`InvoiceCalculator` ủy quyền một bước tính toán cho `TaxStrategy`. Ý định chính là thay thế thuật toán tính thuế. Ví dụ này chỉ có một chiều thuật toán; không cần một hệ phân cấp abstraction thứ hai tương ứng với các cách thực thi nền tảng.

Strategy có thể được dùng bên trong Bridge. Chẳng hạn, `PdfExporter` là một RefinedAbstraction trong Bridge và nó có thể dùng `CompressionStrategy` để lựa chọn thuật toán nén. Một đối tượng trong hệ thống có thể tham gia nhiều mẫu ở những quan hệ khác nhau; điều đó không khiến các mẫu trở thành một.

## 6. Một cấu trúc composition có thể mang nhiều ý định

Hãy xét ba câu hỏi với một class có trường interface:

1. **Interface này được tạo ra vì lý do gì?** Nếu nó là hợp đồng nền tảng ổn định để nhiều loại abstraction sử dụng, có thể là Implementor của Bridge. Nếu nó là interface cũ cần được chuyển đổi, có thể là Target hoặc Adaptee trong Adapter. Nếu nó định nghĩa các thuật toán thay thế, có thể là Strategy.
2. **Ai sở hữu hợp đồng đó?** Trong Bridge, hợp đồng Implementor được thiết kế cùng abstraction để giữ hai chiều độc lập. Trong Adapter, Target thường được client hoặc ứng dụng mong đợi, còn Adaptee đã tồn tại trước Adapter. Trong Strategy, Context dùng hợp đồng thuật toán để ủy quyền một phần công việc.
3. **Điều gì sẽ thay đổi tiếp theo?** Nếu thêm loại abstraction và thêm implementation đều là nhu cầu dự kiến, Bridge có lý do tồn tại. Nếu chỉ cần tích hợp thư viện cũ, Adapter đủ. Nếu cần thay cách tính hoặc cách lựa chọn, Strategy thường rõ hơn.

Ví dụ cùng một `LegacyBitmapLibrary` có thể được bọc bằng `BitmapRendererAdapter`. Sau đó, Adapter có thể được dùng làm một ConcreteImplementor của Bridge nếu hệ thống có nhiều loại hình cần nhiều renderer và muốn tách hai chiều đó. Khi ấy, Adapter giải quyết sự không tương thích ở biên; Bridge tổ chức khả năng biến thể ở cấp kiến trúc. Các mẫu có thể kết hợp, không nhất thiết loại trừ nhau.

## 7. Dấu hiệu cho thấy đang gắn nhãn mẫu theo cú pháp

| Nhận định vội | Vì sao chưa đủ | Cần kiểm tra thêm |
|---|---|---|
| “Class có một field interface nên là Bridge” | Adapter và Strategy cũng thường giữ interface | Ý định, hai chiều biến thể và vai trò của interface |
| “Có delegate nên là Adapter” | Bridge và Strategy cũng ủy quyền | Có đang chuyển đổi một API không tương thích không? |
| “Có thể thay object lúc chạy nên là Strategy” | Bridge cũng có thể chọn implementation lúc tạo hoặc runtime | Có một họ thuật toán hay hai hệ phân cấp độc lập? |
| “Có hai interface nên là Bridge” | Adapter cũng thường có Target và Adaptee | Một interface là hợp đồng được thiết kế cho abstraction hay API cần chuyển đổi? |
| “Dùng constructor injection nên là Bridge” | Constructor injection là kỹ thuật DI, không phải định nghĩa mẫu | Hai chiều biến thể có thật sự được tách không? |

Một thiết kế có thể dùng composition mà không thuộc mẫu GoF cụ thể nào. Không cần ép mọi class có dependency thành một pattern. Chỉ đặt tên mẫu khi ý định và cấu trúc giải quyết đúng vấn đề mà mẫu mô tả.

## 8. Quy trình nhận diện khi review code

Khi review một thiết kế có composition và ủy quyền, thực hiện lần lượt:

1. **Xác định client đang nhìn thấy interface nào.** Ghi lại API mà client gọi và nơi API đó được định nghĩa.
2. **Tìm dependency được giữ.** Xác định class nào giữ tham chiếu, interface của tham chiếu thuộc ai và lời gọi được chuyển tiếp ra sao.
3. **Hỏi về tính tương thích.** Nếu dependency là thư viện hoặc API cũ không khớp Target, kiểm tra ý định Adapter và phần chuyển đổi thực tế.
4. **Đếm chiều biến thể có lý do độc lập.** Nếu abstraction và cách thực thi đều cần mở rộng riêng, kiểm tra vai trò Bridge và các hệ phân cấp tương ứng.
5. **Tìm họ thuật toán.** Nếu dependency chỉ thay một thuật toán hoặc chính sách trong cùng một Context, kiểm tra Strategy.
6. **Kiểm tra nơi lựa chọn đối tượng.** Composition root, factory hoặc cấu hình có thể chọn dependency, nhưng vị trí khởi tạo không tự xác định pattern.
7. **Đặt tên theo ý định.** Mô tả vấn đề mà cấu trúc giải quyết trước, rồi mới ghi tên mẫu trong tài liệu hoặc review.

## 9. Checklist phân biệt Bridge và Adapter

- [ ] Đã xác định rõ client và interface mà client cần sử dụng.
- [ ] Đã xác định dependency được giữ là Implementor, Adaptee hay Strategy.
- [ ] Nếu gọi là Adapter, có một sự không tương thích thực sự cần chuyển đổi.
- [ ] Nếu gọi là Bridge, có hai chiều biến thể với lý do phát triển độc lập.
- [ ] Nếu gọi là Strategy, có một họ thuật toán hoặc chính sách có thể thay thế trong Context.
- [ ] Không dùng riêng composition, delegation hoặc constructor injection làm bằng chứng phân loại.
- [ ] Đã xem xét khả năng một Adapter được dùng làm ConcreteImplementor trong một Bridge lớn hơn.
- [ ] Tên class và sơ đồ phản ánh vai trò thực tế thay vì quyết định thay cho phân tích ý định.

Composition là cơ chế kết nối đối tượng; Bridge, Adapter và Strategy là các cách tổ chức thiết kế theo những ý định khác nhau. Bridge tạo ranh giới để abstraction và implementation cùng phát triển độc lập. Adapter chuyển một interface sang interface client mong đợi. Strategy cho Context thay đổi thuật toán hoặc chính sách. Khi phân loại theo vấn đề, hợp đồng và hướng thay đổi, ta tránh gắn nhãn mẫu chỉ vì vài class có hình thức giống nhau.
