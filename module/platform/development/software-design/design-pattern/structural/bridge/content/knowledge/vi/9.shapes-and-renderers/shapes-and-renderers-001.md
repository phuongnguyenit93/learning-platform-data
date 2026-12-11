# Phân tích yêu cầu nhiều loại hình và nhiều cơ chế kết xuất

Khi một ứng dụng phải vẽ nhiều loại hình bằng nhiều cơ chế kết xuất, hãy xem hai nhóm thay đổi như hai chiều biến thể riêng. Loại hình mô tả **cái gì cần được vẽ**; renderer mô tả **cách hình đó được tạo ra trên một đích cụ thể**. Nếu mỗi loại hình được viết riêng cho từng renderer, số lớp kết hợp sẽ tăng theo tích của hai nhóm.

Mẫu **Bridge** phù hợp khi cả hai nhóm có lý do thay đổi độc lập và cần kết hợp với nhau. Trước khi tạo interface hay lớp con, cần phân tích yêu cầu để xác định đúng hai chiều, những tổ hợp thực sự cần hỗ trợ, phần hành vi chung và các ràng buộc của từng cơ chế kết xuất.

## 1. Bắt đầu từ yêu cầu của ứng dụng

Giả sử một công cụ vẽ được dùng trong ứng dụng thiết kế. Người dùng có thể tạo hình tròn, hình chữ nhật và hình tam giác. Họ cũng cần xem bản vẽ trên màn hình, xuất thành SVG để phóng to không mất nét và tạo ảnh raster PNG để chia sẻ.

Các yêu cầu này chứa hai nhóm lựa chọn:

- **Loại hình:** hình tròn, hình chữ nhật, hình tam giác. Mỗi loại có dữ liệu hình học và quy tắc riêng.
- **Cơ chế kết xuất:** SVG, raster (PNG hoặc bitmap), có thể bổ sung PDF hoặc một bề mặt hiển thị khác. Mỗi cơ chế có cách chuyển hình học thành đầu ra riêng.

Một hình tròn vẫn là hình tròn dù được kết xuất thành SVG hay PNG. Renderer không quyết định bán kính của hình tròn; hình tròn cũng không cần biết cách ghi một phần tử XML SVG hoặc tô các pixel vào bitmap.

```mermaid
flowchart LR
    subgraph S[Chiều loại hình]
        C[Circle]
        R[Rectangle]
        T[Triangle]
    end
    subgraph B[Chiều cơ chế kết xuất]
        V[SvgRenderer]
        P[RasterRenderer]
        D[PdfRenderer]
    end
    C -. kết hợp .-> V
    C -. kết hợp .-> P
    R -. kết hợp .-> V
    R -. kết hợp .-> P
    T -. kết hợp .-> D
```

Sơ đồ minh họa hai chiều có thể kết hợp. Không nhất thiết mọi tổ hợp đều phải được dùng trong mỗi phiên làm việc, nhưng thiết kế cần cho phép những tổ hợp mà yêu cầu sản phẩm dự kiến hỗ trợ.

## 2. Làm rõ các câu hỏi yêu cầu

Không nên kết luận cần Bridge chỉ vì tài liệu yêu cầu có nhiều hình và nhiều renderer. Hãy hỏi cụ thể về cách mỗi nhóm được sử dụng và thay đổi.

### Người dùng cần những loại hình nào?

Liệt kê các loại hình cùng dữ liệu cần để mô tả chúng:

| Loại hình | Dữ liệu hình học tối thiểu | Quy tắc cần giữ |
|---|---|---|
| Hình tròn | Tâm `(x, y)`, bán kính `r` | Bán kính dương; đường biên và tâm xác định hình. |
| Hình chữ nhật | Góc gốc `(x, y)`, chiều rộng, chiều cao | Kích thước hợp lệ; quy ước góc gốc nhất quán. |
| Hình tam giác | Ba đỉnh hoặc một mô hình cạnh và góc | Ba điểm phải tạo thành tam giác hợp lệ. |

Các quy tắc về kích thước, tọa độ, đơn vị đo và tính hợp lệ thuộc mô hình hình học hoặc miền nghiệp vụ. Không đưa các quy tắc này vào SVG renderer chỉ vì renderer đầu tiên được triển khai là SVG.

### Người dùng cần những cơ chế kết xuất nào?

Mỗi renderer cần tạo ra loại đầu ra và đáp ứng giới hạn riêng:

| Renderer | Đầu ra | Đặc điểm cần làm rõ |
|---|---|---|
| SVG | Tài liệu vector | Hệ tọa độ, kích thước viewBox, phần tử SVG, màu sắc và escape nội dung. |
| Raster | Bitmap như PNG | Chiều rộng/chiều cao pixel, DPI, khử răng cưa, nền ảnh và bộ nhớ. |
| PDF | Tài liệu trang | Kích thước trang, lề, hệ tọa độ, phân trang và nhúng font. |

Hãy xác định renderer có chạy trên máy khách hay máy chủ, ghi ra tệp hay trả dữ liệu trong bộ nhớ, có cần hỗ trợ nền trong suốt hay không và ai chịu trách nhiệm đóng tài nguyên.

### Hai nhóm có cần kết hợp độc lập không?

Một số câu hỏi giúp xác định điều đó:

1. Khi thêm hình tam giác, có cần sửa các renderer hiện có chỉ vì loại hình mới xuất hiện không?
2. Khi thêm PDF renderer, có cần sửa lớp hình tròn và hình chữ nhật không?
3. Người dùng có thể chọn renderer khi chạy chương trình hoặc thay đổi renderer theo môi trường không?
4. Một loại hình có thể được xuất qua nhiều renderer trong cùng một quy trình không?
5. Các loại hình và renderer có lộ trình thay đổi hoặc nhóm phụ trách khác nhau không?

Nếu câu trả lời cho thấy cả hai chiều cần tiến hóa độc lập, Bridge là ứng viên phù hợp. Nếu chỉ có một renderer cố định và không dự kiến mở rộng, việc tạo thêm hierarchy có thể không đem lại lợi ích.

## 3. Liệt kê ma trận tổ hợp và ước lượng chi phí kế thừa

Giả sử yêu cầu hiện tại có ba loại hình và ba renderer. Các tổ hợp có thể có là:

| Loại hình | SVG | Raster | PDF |
|---|---|---|---|
| Circle | Circle + SVG | Circle + Raster | Circle + PDF |
| Rectangle | Rectangle + SVG | Rectangle + Raster | Rectangle + PDF |
| Triangle | Triangle + SVG | Triangle + Raster | Triangle + PDF |

Nếu dùng một lớp cho mỗi tổ hợp, hệ thống có thể xuất hiện các lớp như `SvgCircle`, `RasterCircle`, `PdfCircle`, `SvgRectangle` và tiếp tục tăng. Với `m` loại hình và `n` renderer, số lớp kết hợp có thể lên đến `m × n`.

Khi dùng Bridge, ta giữ các biến thể theo từng phía: các lớp hình và các lớp renderer. Các đối tượng được ghép bằng composition khi cần. Nếu thêm `Hexagon`, chỉ cần thêm biến thể hình tương ứng khi hợp đồng renderer hỗ trợ nó. Nếu thêm `WebGlRenderer`, ta có một concrete implementor mới và có thể dùng nó với các abstraction hiện có.

Bridge không làm số cặp kết hợp biến mất. Nó tránh việc phải định nghĩa một lớp riêng cho từng cặp. Nếu yêu cầu sản phẩm chỉ dùng một vài cặp cố định, hãy so sánh chi phí cấu trúc Bridge với chi phí triển khai trực tiếp; đừng áp dụng mẫu chỉ vì phép nhân `m × n` xuất hiện trên giấy.

## 4. Phân định trách nhiệm trước khi thiết kế interface

Phân tích yêu cầu tốt cần xác định dữ liệu và hành vi nào thuộc từng chiều.

| Trách nhiệm | Phía phù hợp | Ví dụ |
|---|---|---|
| Lưu tọa độ và kích thước của hình | Shape / abstraction | `Circle` giữ tâm và bán kính. |
| Kiểm tra bán kính hoặc kích thước hợp lệ | Shape / miền hình học | Không chấp nhận bán kính âm. |
| Quyết định hình nào được vẽ và theo thứ tự nào | Scene hoặc abstraction cấp cao | Vẽ nền trước, hình ở lớp trên sau. |
| Chuyển hình học thành SVG element | SVG renderer | Tạo `<circle>` hoặc `<rect>`. |
| Tính vị trí pixel và tô màu lên bitmap | Raster renderer | Chuyển đơn vị tọa độ sang pixel. |
| Chia nội dung thành trang và nhúng font | PDF renderer | Tạo trang và ghi vector path vào PDF. |

Một số thuộc tính như màu, độ dày nét, độ trong suốt hoặc phép biến đổi có thể xuất hiện trong cả hai phía. Hãy xác định ý nghĩa của chúng. Màu là thuộc tính của hình nếu người dùng chọn màu cho hình. Cách ánh xạ màu sang một bảng màu giới hạn hoặc mã màu riêng của một thiết bị là trách nhiệm renderer.

Tương tự, tỷ lệ phóng to của bản vẽ có thể là trạng thái của scene hoặc camera. Việc biến đổi tọa độ logic sang pixel theo DPI là chi tiết của raster renderer. Không nên gộp các trách nhiệm đó vào một lớp chỉ vì cùng dùng phép nhân tọa độ.

## 5. Từ yêu cầu đến bộ khung Bridge

Với yêu cầu trên, có thể xác định các vai trò như sau:

| Vai trò Bridge | Thành phần trong ví dụ | Trách nhiệm |
|---|---|---|
| Abstraction | `Shape` | Giữ renderer và cung cấp thao tác `draw`. |
| Refined Abstraction | `Circle`, `Rectangle`, `Triangle` | Lưu dữ liệu hình học và mô tả hành vi của từng loại hình. |
| Implementor | `Renderer` | Định nghĩa các thao tác kết xuất mà shape cần. |
| Concrete Implementor | `SvgRenderer`, `RasterRenderer`, `PdfRenderer` | Thực hiện các thao tác theo cơ chế kết xuất cụ thể. |
| Client | Mã tạo scene hoặc ứng dụng | Chọn shape, chọn renderer và kết hợp chúng. |

Mối quan hệ quan trọng là `Shape` giữ một `Renderer` qua interface. Lớp hình không tạo `new SvgRenderer()` hoặc kiểm tra `instanceof RasterRenderer` để quyết định cách vẽ.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()
    }
    class Circle {
        -double x
        -double y
        -double radius
        +draw()
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw()
    }
    class Renderer {
        <<interface>>
        +drawCircle(x, y, radius)
        +drawRectangle(x, y, width, height)
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

## 6. Ví dụ Java: kết hợp hình và renderer

Trong trường hợp danh sách hình có phạm vi đã biết và tương đối ổn định, implementor có thể định nghĩa thao tác riêng cho mỗi loại hình. Ví dụ sau tập trung vào hình tròn và hình chữ nhật để minh họa hai chiều.

```java
interface Renderer {
    void drawCircle(double x, double y, double radius);
    void drawRectangle(double x, double y, double width, double height);
}

final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.printf(
            "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />%n",
            x, y, radius
        );
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        System.out.printf(
            "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />%n",
            x, y, width, height
        );
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.printf(
            "Rasterize circle at (%.1f, %.1f), radius %.1f%n",
            x, y, radius
        );
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        System.out.printf(
            "Rasterize rectangle at (%.1f, %.1f), size %.1f x %.1f%n",
            x, y, width, height
        );
    }
}

abstract class Shape {
    protected final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Bán kính phải dương");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer.drawCircle(x, y, radius);
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Kích thước phải dương");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer.drawRectangle(x, y, width, height);
    }
}

public class ShapesAndRenderersDemo {
    public static void main(String[] args) {
        Shape circleAsSvg = new Circle(new SvgRenderer(), 10, 20, 5);
        Shape rectangleAsRaster =
            new Rectangle(new RasterRenderer(), 0, 0, 100, 50);

        circleAsSvg.draw();
        rectangleAsRaster.draw();

        // Cùng loại hình, thay renderer theo nhu cầu.
        Shape circleAsRaster = new Circle(new RasterRenderer(), 10, 20, 5);
        circleAsRaster.draw();
    }
}
```

Trong ví dụ minh họa, `RasterRenderer` ghi lại thao tác để thể hiện nơi thực hiện rasterization. Trong ứng dụng thực tế, lớp này sẽ ủy quyền cho thư viện đồ họa để tạo bitmap và lưu PNG hoặc trả bề mặt ảnh cho giao diện.

`Circle` kiểm tra bán kính và giữ hình học. `SvgRenderer` chịu trách nhiệm tạo phần tử SVG. `RasterRenderer` chịu trách nhiệm chuyển hình học thành pixel. Client kết hợp hai phía bằng constructor injection.

## 7. Chọn hợp đồng renderer theo phạm vi biến thể

Interface trong ví dụ có hai phương thức, mỗi phương thức tương ứng với một loại hình. Cách này dễ đọc khi tập hình có giới hạn và mọi renderer đều hỗ trợ các thao tác đó. Tuy nhiên, nó tạo ra một hệ quả khi tập hình mở rộng: thêm `Triangle` sẽ yêu cầu thêm `drawTriangle` vào `Renderer`, sau đó cập nhật mọi concrete renderer.

Trước khi chốt hợp đồng, cần làm rõ khả năng mở rộng nào được kỳ vọng:

| Tình hình yêu cầu | Hướng thiết kế có thể phù hợp |
|---|---|
| Danh sách hình nhỏ, ổn định; mọi renderer đều phải hỗ trợ mọi hình | Interface có thao tác riêng như `drawCircle`, `drawRectangle` dễ hiểu và dễ kiểm thử. |
| Hình thường xuyên được bổ sung; renderer nên xử lý cùng một mô hình hình học trung lập | Cân nhắc một mô hình path/scene hoặc tập primitive ổn định để renderer diễn giải. |
| Mỗi renderer có khả năng khác nhau, một số không hỗ trợ một số hình | Xác định rõ yêu cầu hỗ trợ, khả năng hoặc lỗi không hỗ trợ trong hợp đồng; không âm thầm bỏ qua hình. |
| Cần xuất đồng thời nhiều định dạng từ một scene | Cho phép nhiều renderer cùng đọc mô hình scene bất biến hoặc tạo các đầu ra riêng. |

Một hướng khác là định nghĩa mô hình hình học trung lập như `Path`, `Line`, `Curve`, `Fill` và `Stroke`. Shape chuyển hình học của mình thành những primitive đó; renderer diễn giải primitive để tạo SVG, bitmap hoặc PDF. Cách này có thể làm hợp đồng renderer ổn định hơn khi thêm nhiều hình mới, nhưng làm tăng độ phức tạp của mô hình scene và các primitive.

Không có một hợp đồng duy nhất phù hợp cho mọi hệ thống. Hãy chọn dựa trên tần suất thay đổi, tập hình dự kiến, mức độ khác nhau giữa renderer và nhu cầu hỗ trợ các tổ hợp.

## 8. Những ràng buộc cần ghi rõ trong yêu cầu

Hai renderer có thể nhận cùng hình học nhưng tạo kết quả khác nhau nếu các quy ước không được xác định. Trước khi triển khai, hãy thống nhất các điểm sau:

- **Hệ tọa độ:** gốc tọa độ ở đâu, trục Y tăng theo hướng nào, đơn vị là pixel hay đơn vị logic?
- **Độ chính xác:** có làm tròn tọa độ không, số chữ số thập phân nào được giữ trong SVG hoặc PDF?
- **Kích thước đầu ra:** SVG cần `viewBox`; raster cần chiều rộng, chiều cao và DPI; PDF cần kích thước trang.
- **Phong cách:** màu viền, màu tô, độ dày nét, opacity, gradient và font có được dùng chung không?
- **Thứ tự vẽ:** hình nào ở lớp trước, hình nào phủ lên hình khác? Quy tắc này thuộc scene hoặc mô hình vẽ.
- **Cắt và biến đổi:** có hỗ trợ clipping, rotation, scaling, translation và nhóm hình không?
- **Khả năng renderer:** có hỗ trợ nền trong suốt, font nhúng, gradient hoặc nét đứt không? Cách xử lý khi không hỗ trợ là gì?
- **Vòng đời đầu ra:** renderer trả về chuỗi, byte array, stream hay ghi tệp? Ai sở hữu và đóng stream?
- **Hiệu năng:** kích thước scene tối đa, độ phân giải raster, thời gian xuất và giới hạn bộ nhớ là bao nhiêu?

Các điểm này nên trở thành yêu cầu kiểm thử hoặc tiêu chí chấp nhận. Nếu để mỗi renderer tự chọn quy ước, cùng một scene có thể hiển thị khác nhau ngoài dự kiến.

## 9. Kiểm thử theo hai chiều và theo tổ hợp

Phân tích ma trận tổ hợp giúp tạo chiến lược kiểm thử. Không cần kiểm tra mọi tổ hợp bằng một bài kiểm thử end-to-end nặng, nhưng cần kiểm tra từng phía và các tương tác quan trọng.

1. **Kiểm thử hình học:** kiểm tra bán kính, kích thước, tọa độ và dữ liệu hình của từng lớp shape. Các kiểm thử này không cần renderer thật.
2. **Kiểm thử renderer:** đưa hình học mẫu vào từng renderer và xác minh đầu ra SVG, bitmap hoặc PDF theo tiêu chí của định dạng.
3. **Kiểm thử ủy quyền:** dùng renderer giả để xác nhận `Circle.draw()` gửi đúng tọa độ và bán kính; xác nhận `Rectangle.draw()` gửi đúng kích thước.
4. **Kiểm thử tổ hợp:** kiểm tra các cặp có ý nghĩa, ví dụ `Circle + SvgRenderer`, `Circle + RasterRenderer` và `Rectangle + SvgRenderer`.
5. **Kiểm thử giới hạn:** tọa độ ngoài vùng nhìn, hình quá lớn, kích thước ảnh cao, màu không hỗ trợ và lỗi ghi tệp.

Nếu renderer không hỗ trợ một khả năng, kiểm thử phải xác nhận hành vi đã định nghĩa, chẳng hạn báo lỗi rõ ràng hoặc áp dụng fallback được công bố. Không nên để renderer bỏ qua một hình mà client vẫn nhận kết quả thành công.

## 10. Khi nào Bridge là lựa chọn phù hợp?

Bridge có cơ sở khi các điều kiện sau cùng xuất hiện:

- Có nhiều loại hình với hành vi hoặc dữ liệu hình học riêng.
- Có nhiều cách kết xuất với công nghệ, giao thức hoặc đầu ra riêng.
- Cả loại hình và renderer đều có khả năng mở rộng độc lập.
- Nhiều tổ hợp giữa hai chiều là hợp lệ hoặc có khả năng xuất hiện trong tương lai gần.
- Một hợp đồng renderer chung có thể mô tả đủ các thao tác mà shape cần.

Nếu ứng dụng chỉ có một hình tròn và chỉ xuất SVG, một lớp đơn giản có thể đủ. Nếu chỉ có một thuật toán chọn renderer cho cùng một shape, Strategy có thể phù hợp với trách nhiệm đó. Nếu cần chuyển một API đồ họa cũ sang interface renderer mới, Adapter có thể xử lý tương thích. Bridge tập trung vào việc tách hai hệ phân cấp biến thể.

## 11. Quy trình phân tích trước khi code

Khi nhận yêu cầu “hỗ trợ nhiều loại hình và nhiều cơ chế kết xuất”, hãy thực hiện các bước:

1. Ghi lại các use case: tạo hình, chỉnh sửa, xem trước, xuất tệp, in hoặc gửi đến dịch vụ.
2. Liệt kê loại hình và dữ liệu hình học cần thiết cho mỗi loại.
3. Liệt kê renderer và đặc điểm đầu ra, thư viện, giao thức hoặc nền tảng của từng loại.
4. Lập ma trận tổ hợp; đánh dấu cặp bắt buộc, cặp tùy chọn và cặp không hỗ trợ.
5. Phân loại trách nhiệm: hình học và ý nghĩa thuộc shape; cách chuyển thành đầu ra thuộc renderer; thứ tự và bố cục tổng thể thuộc scene nếu cần.
6. Chọn hợp đồng implementor theo phạm vi hình và khả năng mở rộng dự kiến.
7. Xác định các quy ước chung như tọa độ, đơn vị, style, thứ tự vẽ và xử lý lỗi.
8. Thử thêm một shape và một renderer mới trên giấy. Ước lượng những lớp nào phải sửa trước khi quyết định cấu trúc.
9. Tạo kiểm thử cho từng phía và các tổ hợp quan trọng.

## 12. Tự kiểm tra

**Tình huống A:** Ứng dụng có `Circle`, `Rectangle`, `SvgRenderer` và `RasterRenderer`. Vì sao không tạo `SvgCircle`, `RasterCircle`, `SvgRectangle` và `RasterRectangle`?

**Gợi ý trả lời:** Vì mỗi lớp kết hợp hai lý do thay đổi. Khi thêm shape hoặc renderer, số lớp kết hợp tăng theo tích hai nhóm. Bridge giữ hai phía riêng và ghép chúng bằng composition.

**Tình huống B:** Renderer quyết định hình tròn có bán kính âm được chấp nhận hay không. Phân công này có hợp lý không?

**Gợi ý trả lời:** Thông thường không. Tính hợp lệ của hình học nên được kiểm tra ở shape hoặc miền hình học. Renderer có thể kiểm tra giới hạn kỹ thuật riêng như kích thước bitmap tối đa, nhưng không nên quyết định ý nghĩa hợp lệ của hình.

**Tình huống C:** Nhóm phát triển thêm hình tam giác mỗi tuần, còn tập renderer ổn định. Interface `Renderer` có `drawCircle`, `drawRectangle`, `drawTriangle` có còn phù hợp không?

**Gợi ý trả lời:** Có thể trở nên tốn chi phí vì mỗi loại hình mới buộc tất cả renderer cập nhật. Nên đánh giá một mô hình hình học trung lập như path hoặc scene primitives để renderer diễn giải. Quyết định phụ thuộc vào khả năng biểu diễn chung và chi phí của mô hình đó.

**Tình huống D:** PNG cần DPI và kích thước pixel; SVG cần `viewBox`. Có nên đưa tất cả tham số này vào constructor của `Shape` không?

**Gợi ý trả lời:** Không nên. Đây là tùy chọn đầu ra của renderer. Shape nên giữ hình học trong hệ tọa độ trung lập; renderer nhận cấu hình kết xuất phù hợp với định dạng của nó.

Trước khi triển khai Bridge, hãy chứng minh được hai điều: loại hình và renderer thực sự là hai chiều thay đổi riêng, và hợp đồng giữa chúng phản ánh đúng các thao tác cần thiết. Phân tích rõ từ đầu giúp tránh tạo một cây kế thừa cho từng cặp và giữ phần hình học độc lập với công nghệ kết xuất.
