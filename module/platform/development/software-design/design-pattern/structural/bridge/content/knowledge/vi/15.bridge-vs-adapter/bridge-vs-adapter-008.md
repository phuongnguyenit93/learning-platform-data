# Lập tiêu chí lựa chọn Bridge, Adapter hoặc kết hợp cả hai theo vấn đề thực tế

Bridge và Adapter đều có thể dùng composition, interface và ủy quyền, nhưng chúng giải quyết hai vấn đề khác nhau. **Bridge tách hai chiều biến thể để chúng phát triển độc lập. Adapter chuyển đổi một interface hiện có sang interface mà client cần.** Một hệ thống có thể cần cả hai khi nó có hai chiều biến thể rõ ràng, đồng thời một công nghệ cũ phải được tích hợp vào hợp đồng implementation mới.

Để chọn đúng mẫu, hãy bắt đầu từ vấn đề đang gây khó khăn: có hai hệ phân cấp đang thay đổi cùng nhau, có một API không tương thích, hay có cả hai? Đếm số interface hoặc số lớp wrapper không đủ để kết luận. Cần nhìn vào lý do thay đổi, hướng phụ thuộc và hành vi mà mỗi lớp chịu trách nhiệm.

## 1. Nhận diện vấn đề trước khi chọn mẫu

Hãy dùng ba câu hỏi đầu tiên:

1. **Có hai chiều khái niệm nào cần thay đổi độc lập không?** Ví dụ, ứng dụng có nhiều loại hình và nhiều renderer; nhiều loại báo cáo và nhiều định dạng xuất; nhiều loại điều khiển và nhiều thiết bị.
2. **Có một lớp hoặc thư viện hiện có với interface không phù hợp không?** Ví dụ, client cần `PaymentGateway.charge(...)` nhưng SDK cũ chỉ cung cấp `LegacyBankApi.transfer(...)`.
3. **Nếu bỏ lớp wrapper hoặc một cây kế thừa, vấn đề nào vẫn còn?** Nếu vẫn cần hai hệ biến thể độc lập, Bridge có lý do tồn tại. Nếu chỉ còn việc đổi cách gọi một API cũ, Adapter có thể đủ.

Một hệ thống có nhiều lớp không tự động cần Bridge. Một hệ thống có nhiều thư viện cũng không tự động cần Adapter. Hãy xác định trách nhiệm mà mỗi lớp đang tách hoặc chuyển đổi.

## 2. Khi nào chọn Bridge?

Chọn Bridge khi cả abstraction lẫn implementation đều có các biến thể có ý nghĩa và có thể phát triển riêng. Abstraction biểu diễn khái niệm cấp cao mà client sử dụng. Implementation cung cấp hợp đồng cho các thao tác nền tảng mà abstraction ủy quyền.

Ví dụ, một ứng dụng vẽ có:

- Chiều abstraction: `Circle`, `Rectangle`, `Triangle`.
- Chiều implementation: `SvgRenderer`, `RasterRenderer`, `PdfRenderer`.

Hình tròn vẫn là hình tròn dù được vẽ thành SVG, bitmap hay PDF. Renderer không quyết định quy tắc hình học; shape cũng không cần biết cách tạo phần tử SVG hoặc ghi pixel.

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
        +drawCircle(circle)
        +drawRectangle(rectangle)
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : ủy quyền
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

Nếu có `m` loại shape và `n` renderer, cách tạo lớp riêng cho từng cặp có thể tạo ra tới `m × n` lớp kết hợp. Bridge giữ các biến thể theo hai phía và ghép đối tượng khi cần.

### Dấu hiệu Bridge phù hợp

- Có ít nhất hai nhóm biến thể với lý do thay đổi riêng.
- Cả hai nhóm có khả năng mở rộng trong tương lai.
- Một hợp đồng implementation có thể diễn tả thao tác mà abstraction cần.
- Nhiều tổ hợp giữa hai nhóm có ý nghĩa trong sản phẩm.
- Thêm một biến thể ở một phía không nên buộc sửa từng lớp ở phía kia.

Bridge có chi phí: thêm interface, lớp và bước lắp ghép. Nếu chỉ có một shape và một renderer cố định, hoặc một phía không có khả năng thay đổi, cấu trúc Bridge có thể phức tạp hơn nhu cầu.

## 3. Khi nào chọn Adapter?

Chọn Adapter khi đã có một thành phần hữu ích nhưng interface của nó không khớp với interface mà client hoặc kiến trúc hiện tại mong đợi. Adapter thực hiện chuyển đổi lời gọi, tham số, kết quả hoặc quy ước dữ liệu để hai bên làm việc được với nhau.

Ví dụ, ứng dụng mong đợi hợp đồng thanh toán:

```java
record PaymentReceipt(String transactionId, boolean accepted) {}

interface PaymentGateway {
    PaymentReceipt charge(String accountId, long amountInCents);
}
```

Nhưng SDK ngân hàng cũ cung cấp API khác:

```java
final class LegacyBankApi {
    LegacyBankResult transfer(String sourceAccount, long cents) {
        // Gọi hệ thống ngân hàng cũ.
        return new LegacyBankResult("TX-1042", true);
    }
}

record LegacyBankResult(String reference, boolean success) {}
```

Adapter triển khai interface mà client cần và ủy quyền cho API cũ:

```java
final class LegacyBankPaymentAdapter implements PaymentGateway {
    private final LegacyBankApi legacyApi;

    LegacyBankPaymentAdapter(LegacyBankApi legacyApi) {
        this.legacyApi = java.util.Objects.requireNonNull(legacyApi);
    }

    @Override
    public PaymentReceipt charge(String accountId, long amountInCents) {
        LegacyBankResult result = legacyApi.transfer(accountId, amountInCents);
        return new PaymentReceipt(result.reference(), result.success());
    }
}
```

Client chỉ phụ thuộc `PaymentGateway`:

```java
PaymentGateway gateway = new LegacyBankPaymentAdapter(new LegacyBankApi());
PaymentReceipt receipt = gateway.charge("ACC-100", 25_000);
```

Ở đây, Adapter chuyển đổi interface và kết quả. Ví dụ chưa có hai hệ phân cấp abstraction/implementation cần tiến hóa độc lập, nên không cần Bridge chỉ vì có interface đích và một lớp adapter.

### Dấu hiệu Adapter phù hợp

- Client đã có interface mong muốn hoặc có một hợp đồng cần tuân theo.
- Thành phần được tái sử dụng có API khác về tên phương thức, tham số, kiểu dữ liệu hoặc quy ước.
- Thành phần cũ vẫn có giá trị và không cần viết lại chỉ để đổi interface.
- Công việc chính là chuyển đổi lời gọi hoặc dữ liệu qua một ranh giới tương thích.
- Không có nhu cầu thiết kế hai hệ phân cấp biến thể độc lập.

Adapter không làm một API cũ tự nhiên trở thành API tốt. Nếu semantics khác nhau, adapter phải chuyển đổi rõ ràng, từ chối trường hợp không hỗ trợ hoặc trả lỗi có ý nghĩa. Chỉ đổi tên phương thức mà bỏ qua khác biệt đơn vị, trạng thái hoặc lỗi sẽ tạo ra một tích hợp sai.

## 4. Khi nào cần cả Bridge và Adapter?

Dùng cả hai khi hệ thống cần Bridge để tách hai chiều biến thể, nhưng một concrete implementation hiện có lại không tuân theo interface implementor mà Bridge định nghĩa.

Ví dụ công cụ vẽ vẫn cần các loại shape và renderer phát triển độc lập. Ứng dụng có `Renderer` làm implementor contract, nhưng một thư viện canvas cũ cung cấp `LegacyCanvasApi` với tên phương thức và quy ước hình học khác. Ta tạo `LegacyCanvasRendererAdapter`:

- Với Bridge, lớp adapter là một **Concrete Implementor** có thể được ghép với `Circle` hoặc `Rectangle`.
- Với Adapter, lớp đó chuyển interface của `LegacyCanvasApi` sang interface `Renderer` mà abstraction yêu cầu.

Hai mẫu cùng xuất hiện trong một lớp vì chúng giải quyết hai vấn đề ở hai ranh giới khác nhau. Bridge tổ chức các chiều biến thể; Adapter xử lý sự không tương thích của một công nghệ cụ thể.

```mermaid
flowchart LR
    C[Client] --> S[Shape abstraction]
    S -->|giữ tham chiếu| R[Renderer interface]
    R -. triển khai .-> SVG[SvgRenderer]
    R -. triển khai .-> Raster[RasterRenderer]
    R -. triển khai .-> A[LegacyCanvasRendererAdapter]
    A --> L[LegacyCanvasApi]
```

### Ví dụ Java kết hợp Bridge và Adapter

Trước tiên, Bridge định nghĩa hợp đồng renderer và các lớp shape:

```java
record CircleGeometry(double centerX, double centerY, double radius) {}

record RectangleGeometry(double x, double y, double width, double height) {}

interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}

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
        this.geometry = new CircleGeometry(x, y, radius);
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
        this.geometry = new RectangleGeometry(x, y, width, height);
    }

    @Override
    public void draw() {
        renderer().drawRectangle(geometry);
    }
}
```

Một renderer mới được viết trực tiếp theo hợp đồng có thể là:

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
```

Thư viện cũ có API riêng:

```java
interface LegacyCanvasApi {
    void setStrokeColor(String color);
    void drawEllipse(double left, double top, double width, double height);
    void drawRect(double left, double top, double width, double height);
}
```

Adapter chuyển dữ liệu hình học và lời gọi sang API cũ:

```java
final class LegacyCanvasRendererAdapter implements Renderer {
    private final LegacyCanvasApi canvas;
    private final String strokeColor;

    LegacyCanvasRendererAdapter(LegacyCanvasApi canvas, String strokeColor) {
        this.canvas = java.util.Objects.requireNonNull(canvas);
        this.strokeColor = java.util.Objects.requireNonNull(strokeColor);
    }

    @Override
    public void drawCircle(CircleGeometry circle) {
        double diameter = circle.radius() * 2;
        double left = circle.centerX() - circle.radius();
        double top = circle.centerY() - circle.radius();
        canvas.setStrokeColor(strokeColor);
        canvas.drawEllipse(left, top, diameter, diameter);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        canvas.setStrokeColor(strokeColor);
        canvas.drawRect(
            rectangle.x(), rectangle.y(), rectangle.width(), rectangle.height()
        );
    }
}
```

Client lắp ghép shape với adapter như với bất kỳ renderer nào khác:

```java
LegacyCanvasApi oldCanvas = obtainLegacyCanvas();
Renderer legacyRenderer = new LegacyCanvasRendererAdapter(oldCanvas, "navy");

Shape circle = new Circle(legacyRenderer, 40, 30, 12);
Shape rectangle = new Rectangle(legacyRenderer, 5, 8, 60, 24);

circle.draw();
rectangle.draw();
```

`obtainLegacyCanvas()` đại diện cho cách ứng dụng lấy instance thư viện cũ. Các lớp `Shape` không biết `LegacyCanvasApi`; chúng chỉ phụ thuộc `Renderer`. Nếu sau này thay thư viện canvas, chỉ cần thay adapter hoặc concrete renderer tương ứng, miễn là hợp đồng `Renderer` vẫn đáp ứng yêu cầu.

## 5. Bảng so sánh để lựa chọn

| Tiêu chí | Bridge | Adapter | Bridge + Adapter |
|---|---|---|---|
| Vấn đề chính | Hai chiều biến thể cần phát triển độc lập. | Interface hiện có không tương thích với interface client cần. | Có hai chiều biến thể và một implementation cũ cần chuyển đổi interface. |
| Thời điểm thường xuất hiện | Khi thiết kế hoặc tái cấu trúc kiến trúc để tách hai chiều. | Khi tích hợp một lớp, SDK hoặc hệ thống đã tồn tại. | Khi thiết kế Bridge và tích hợp công nghệ không theo hợp đồng mới. |
| Vai trò của lớp trung tâm | Abstraction giữ implementor. | Adapter bao hoặc tham chiếu adaptee. | Adapter triển khai implementor của Bridge và bao adaptee. |
| Điều gì có thể thay đổi độc lập? | Cả abstraction và implementation. | Chủ yếu là adaptee hoặc adapter theo nhu cầu tích hợp. | Hai hierarchy của Bridge; chi tiết tích hợp được thay trong adapter. |
| Câu hỏi quyết định | “Hai chiều nào cần tách?” | “Làm sao dùng API này qua interface kia?” | “Làm sao tách hai chiều và vẫn dùng được API cũ?” |

### Cách đọc một thiết kế đang có

Hãy nhìn vào quan hệ và trách nhiệm:

- Nếu một abstraction hierarchy giữ một implementor interface, có nhiều refined abstraction và nhiều concrete implementor, cấu trúc có thể là Bridge.
- Nếu một lớp nhận adaptee và triển khai interface mà client mong đợi, lớp đó có thể là Adapter.
- Nếu một adapter đồng thời là concrete implementor phía sau abstraction hierarchy, thiết kế đang kết hợp Bridge và Adapter.
- Nếu một lớp chỉ bọc đối tượng để bổ sung logging, cache hoặc kiểm soát truy cập mà không chuyển interface, hãy xem xét Decorator hoặc Proxy thay vì gọi nó là Adapter.

## 6. Quy trình ra quyết định

Sử dụng trình tự sau trong design review:

1. **Xác định lý do thay đổi.** Liệt kê các nhóm biến thể và chủ thể chịu trách nhiệm thay đổi từng nhóm.
2. **Tìm hai chiều độc lập.** Nếu có hai hierarchy có thể mở rộng riêng và cần kết hợp, đánh giá Bridge.
3. **Tìm ranh giới không tương thích.** Nếu một API hiện có không đáp ứng hợp đồng mà client cần, đánh giá Adapter.
4. **Xác định vị trí chuyển đổi.** Nếu hệ thống cần Bridge và API cũ là một implementation được giữ lại, đặt Adapter ở phía concrete implementor.
5. **Kiểm tra semantics.** Xác nhận Adapter chuyển đúng đơn vị, dữ liệu, kết quả, lỗi, trạng thái và vòng đời.
6. **Ước lượng chi phí.** So sánh số lớp, mức phức tạp hợp đồng, chi phí migration và khả năng mở rộng thực tế.
7. **Viết kiểm thử ranh giới.** Kiểm thử riêng abstraction, concrete implementor và phần chuyển đổi API cũ.

```mermaid
flowchart TD
    A[Bắt đầu từ vấn đề thiết kế] --> B{Có hai chiều biến thể độc lập?}
    B -- Có --> C[Cần Bridge]
    B -- Không --> D{Có API hiện có không tương thích?}
    C --> E{API cũ cần được dùng làm một implementation?}
    E -- Có --> F[Bridge + Adapter]
    E -- Không --> G[Bridge]
    D -- Có --> H[Adapter]
    D -- Không --> I[Xem xét cấu hình, Strategy hoặc thiết kế đơn giản]
```

## 7. Phân biệt với Strategy và các cấu trúc gần giống

Bridge đôi khi trông giống Strategy vì cả hai đều có thể để một đối tượng giữ interface và ủy quyền hành vi. Hãy nhìn vào số chiều biến thể và mục tiêu:

| Mẫu | Câu hỏi | Cấu trúc điển hình |
|---|---|---|
| Bridge | Hai hierarchy nào cần phát triển độc lập? | Abstraction hierarchy giữ implementor hierarchy. |
| Adapter | Làm sao chuyển interface của đối tượng hiện có sang interface cần dùng? | Adapter bao adaptee và chuyển đổi lời gọi. |
| Strategy | Có thuật toán hoặc chính sách nào cần thay thế cho cùng một trách nhiệm? | Context giữ một strategy interface với nhiều thuật toán. |
| Decorator | Làm sao bổ sung trách nhiệm cho một đối tượng mà giữ nguyên interface? | Decorator bọc component cùng interface. |
| Proxy | Làm sao kiểm soát việc truy cập đối tượng thật? | Proxy giữ tham chiếu đến subject và kiểm soát lời gọi. |

Nếu chỉ có một `CheckoutService` thay đổi thuật toán tính phí giữa các strategy, Strategy thường đủ. Nếu `Report` có nhiều loại nghiệp vụ và nhiều định dạng xuất độc lập, Bridge có thể phù hợp. Nếu một thư viện xuất PDF cũ có API khác với `ReportRenderer`, Adapter có thể giúp nó triển khai hợp đồng đó.

## 8. Các quyết định thiết kế cần ghi lại

Khi chọn Bridge, Adapter hoặc cả hai, hãy ghi lại những quyết định sau để người review hiểu lý do:

### Hai chiều biến thể là gì?

Ghi tên hai nhóm, các biến thể hiện tại và các biến thể có khả năng xuất hiện. Nêu rõ lý do thay đổi của mỗi nhóm. Nếu không thể chỉ ra hai nhóm độc lập, cần giải thích tại sao Bridge vẫn đáng có.

### Hợp đồng implementation biểu diễn điều gì?

Ghi các thao tác, đơn vị, miền giá trị, kết quả, lỗi và vòng đời. Hợp đồng cần trung lập với công nghệ nhưng đủ cụ thể để các concrete implementor có semantics nhất quán.

### Adapter chuyển đổi những gì?

Ghi rõ interface đích, API nguồn và các chuyển đổi cần thực hiện. Ví dụ: đổi thứ tự tham số, chuyển đơn vị, ánh xạ enum, chuẩn hóa lỗi, chuyển kết quả đồng bộ thành bất đồng bộ hoặc quản lý tài nguyên.

### Những trường hợp nào không được hỗ trợ?

Đừng giả định mọi tổ hợp đều hợp lệ. Ghi các khả năng bị thiếu, giới hạn của thư viện cũ, hành vi fallback và lỗi client sẽ nhận được.

### Khi nào có thể loại bỏ Adapter?

Nếu API cũ được thay thế, adapter có thể được gỡ bỏ trong khi Bridge vẫn tồn tại. Nếu chỉ một implementation cũ cần adapter, không nên để chi tiết chuyển đổi lan vào abstraction hoặc các implementation mới.

## 9. Kiểm thử theo ranh giới của từng mẫu

Khi chỉ dùng Bridge:

- Kiểm thử refined abstraction bằng fake implementor để xác nhận nó gửi đúng thao tác và dữ liệu.
- Kiểm thử từng concrete implementor theo contract tests.
- Kiểm thử các tổ hợp quan trọng giữa hai chiều.

Khi chỉ dùng Adapter:

- Kiểm thử client gọi đúng interface đích.
- Kiểm tra ánh xạ tham số, đơn vị, enum, kết quả và lỗi.
- Kiểm tra trường hợp adaptee không hỗ trợ thao tác hoặc có hành vi khác hợp đồng.

Khi kết hợp Bridge và Adapter:

1. Kiểm thử abstraction với một fake `Renderer`, không cần khởi tạo thư viện cũ.
2. Kiểm thử `LegacyCanvasRendererAdapter` với fake `LegacyCanvasApi` để xác minh tọa độ và lời gọi được chuyển đúng.
3. Kiểm thử adapter đáp ứng contract chung giống `SvgRenderer` và `RasterRenderer` ở những khả năng mà nó công bố.
4. Kiểm thử một vài tổ hợp shape với adapter để xác nhận hai ranh giới phối hợp đúng.
5. Kiểm tra lỗi từ thư viện cũ được chuyển thành lỗi phù hợp, không rò rỉ kiểu nội bộ ngoài hợp đồng.

Không cần nhân tất cả bài kiểm thử end-to-end theo mọi tổ hợp nếu contract tests đã bao phủ từng phía. Chọn các cặp đại diện và những trường hợp có rủi ro tương tác cao.

## 10. Những sai lầm khi lựa chọn

- **Dùng Bridge chỉ vì có nhiều interface:** nhiều collaborator có trách nhiệm khác nhau không tự động tạo thành hai hierarchy biến thể.
- **Dùng Adapter để che giấu một thiết kế không rõ ràng:** chuyển interface không giải quyết việc abstraction và implementation đang bị trộn trách nhiệm.
- **Dùng Bridge khi chỉ cần tương thích API:** nếu không có hai chiều biến thể, Adapter có thể đơn giản hơn.
- **Coi mọi implementation là thay thế được:** cùng interface không bảo đảm cùng semantics, giới hạn hoặc khả năng.
- **Để Adapter chứa nghiệp vụ cấp cao:** adapter nên chuyển đổi API và dữ liệu; quy tắc nghiệp vụ thuộc abstraction hoặc miền nghiệp vụ.
- **Để abstraction gọi trực tiếp adaptee:** điều này làm chi tiết thư viện cũ lan qua ranh giới Bridge.
- **Tạo adapter quá lớn:** nếu adapter phải thực hiện nhiều quy tắc nghiệp vụ không liên quan, hãy tách trách nhiệm và định nghĩa lại hợp đồng.
- **Không có kế hoạch gỡ bỏ:** adapter tạm thời cho một SDK cũ có thể tồn tại lâu dài; cần ghi rõ điều kiện thay thế hoặc lý do duy trì.

## 11. Quy trình lựa chọn trong một tình huống thực tế

Khi review yêu cầu tích hợp một thư viện mới hoặc cũ, có thể dùng checklist sau:

1. Mô tả vấn đề bằng một câu, tránh bắt đầu bằng tên mẫu thiết kế.
2. Liệt kê các chiều biến thể và lý do thay đổi của từng chiều.
3. Vẽ abstraction hierarchy và implementor hierarchy dự kiến nếu chọn Bridge.
4. Ghi interface client cần và interface thư viện đang cung cấp nếu có bất tương thích.
5. Liệt kê mọi phép chuyển đổi mà Adapter phải thực hiện.
6. Kiểm tra liệu Adapter có thể là một concrete implementor phía sau Bridge không.
7. Xác định tổ hợp hợp lệ, lỗi, khả năng thiếu và vòng đời tài nguyên.
8. Ước lượng chi phí cấu trúc và khả năng mở rộng trong phạm vi sản phẩm thực tế.
9. Viết contract tests cho từng ranh giới trước khi mở rộng tích hợp.

## 12. Tự kiểm tra

**Tình huống A:** Ứng dụng có `Circle`, `Rectangle` và hai renderer mới được phát triển độc lập. Nên chọn mẫu nào?

**Gợi ý trả lời:** Bridge, vì loại shape và renderer là hai chiều biến thể có thể kết hợp và thay đổi độc lập.

**Tình huống B:** Client cần `PaymentGateway.charge`, nhưng SDK cũ chỉ có `LegacyBankApi.transfer`. Không có hierarchy thanh toán thứ hai. Nên chọn mẫu nào?

**Gợi ý trả lời:** Adapter. Nó chuyển interface và dữ liệu của API cũ sang hợp đồng mà client cần. Chưa có lý do để tạo Bridge.

**Tình huống C:** Ứng dụng vẽ cần nhiều shape và renderer, đồng thời muốn giữ một thư viện canvas cũ có API không tương thích. Nên tổ chức ra sao?

**Gợi ý trả lời:** Dùng Bridge để tách `Shape` khỏi `Renderer`; tạo `LegacyCanvasRendererAdapter` triển khai `Renderer` và chuyển lời gọi sang thư viện cũ. Adapter là một concrete implementor trong Bridge.

**Tình huống D:** Một lớp bọc thêm logging cho `Renderer` nhưng giữ nguyên interface và không chuyển đổi API. Có nên gọi nó là Adapter không?

**Gợi ý trả lời:** Không nhất thiết. Nếu mục tiêu là bổ sung hành vi trước/sau lời gọi và giữ nguyên interface, Decorator có thể là cách mô tả chính xác hơn.

**Tình huống E:** Một `ReportService` giữ `Repository` và `EmailSender`. Có thể kết luận đây là Bridge vì có hai interface không?

**Gợi ý trả lời:** Không. Hai interface có thể chỉ là hai collaborator với trách nhiệm riêng. Cần xác định một abstraction hierarchy và một implementor hierarchy có thể thay đổi độc lập, cùng hợp đồng ủy quyền, trước khi chọn Bridge.

Trước khi đặt tên mẫu thiết kế, hãy nói rõ vấn đề: **Bridge tách hai chiều biến thể; Adapter chuyển đổi interface; kết hợp cả hai khi một implementation trong Bridge cần thích nghi với API có sẵn.** Nếu vấn đề không khớp với các tiêu chí đó, hãy chọn cấu trúc đơn giản hơn hoặc xem xét Strategy cho một thuật toán có thể thay thế.
