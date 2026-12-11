# ConcreteImplementor: hiện thực các thao tác cho từng cách triển khai

## Vai trò của ConcreteImplementor trong Bridge

Trong mẫu thiết kế **Bridge**, `Implementor` là hợp đồng mô tả những thao tác nền tảng mà abstraction cần dùng. `ConcreteImplementor` là lớp cụ thể triển khai hợp đồng đó cho một cách thực hiện nhất định. Mỗi concrete implementor chịu trách nhiệm chuyển các thao tác khái quát thành hành động phù hợp với công nghệ, nền tảng hoặc tài nguyên mà nó quản lý.

Ví dụ, một ứng dụng vẽ hình có thể cung cấp cùng một abstraction `Shape`, nhưng xuất hình theo hai cách: đồ họa vector SVG hoặc lưới ký tự. `Renderer` là `Implementor`; `SvgRenderer` và `AsciiRenderer` là các `ConcreteImplementor`. `Circle` là abstraction sử dụng `Renderer` thông qua composition.

```text
       Abstraction                         Implementor
          Shape -------------------------- Renderer
            |                                  ^
            |                                  |
          Circle                    +----------+----------+
                                    |                     |
                              SvgRenderer           AsciiRenderer
                            ConcreteImplementor   ConcreteImplementor
```

ConcreteImplementor cần thực hiện đúng hợp đồng, giữ các chi tiết riêng của cách triển khai bên trong lớp và không phụ thuộc vào các lớp abstraction cụ thể. Nhờ vậy, có thể thêm một renderer mới mà không phải sửa `Circle`, hoặc thêm một loại hình mới mà không phải tạo một renderer riêng cho từng hình.

Sau bài học, bạn có thể:

- Giải thích trách nhiệm của `ConcreteImplementor` so với `Implementor` và `Abstraction`.
- Triển khai cùng một hợp đồng theo nhiều cách khác nhau mà vẫn giữ chung ngữ nghĩa.
- Dùng composition để nối abstraction với một concrete implementor.
- Thêm hoặc thay implementation mà không tạo lớp cho từng cặp biến thể.
- Kiểm tra tính nhất quán của hợp đồng và nhận diện các lỗi thường gặp khi triển khai Bridge.

## Từ hợp đồng đến các cách thực hiện

Hãy bắt đầu bằng một yêu cầu: ứng dụng cần vẽ hình tròn và có thể xuất kết quả dưới nhiều định dạng. Phía sử dụng quan tâm đến hành vi “vẽ hình tròn”, còn chi tiết tạo ra SVG hay lưới ký tự thuộc về cách triển khai.

Ta có hai chiều biến thể:

- **Abstraction:** loại hình mà ứng dụng cung cấp, chẳng hạn `Circle`, `Rectangle` hoặc `Triangle`.
- **Implementation:** cách hình được biểu diễn hoặc xuất ra, chẳng hạn SVG, lưới ký tự hoặc một thư viện đồ họa.

Ma trận yêu cầu ban đầu có thể như sau:

| Hình / Cách triển khai | SVG | ASCII |
| --- | --- | --- |
| Hình tròn | Phần tử `<circle>` trong SVG | Các ký tự tạo thành hình tròn đặc |
| Hình chữ nhật | Phần tử `<rect>` trong SVG | Các ký tự tạo thành hình chữ nhật đặc |

Mỗi ô là một tổ hợp cần hỗ trợ, nhưng không cần một lớp như `SvgCircle`, `AsciiCircle`, `SvgRectangle` hoặc `AsciiRectangle`. Ta định nghĩa một abstraction cho hình và một hợp đồng renderer cho cách xuất. Concrete implementor hiện thực các thao tác của hợp đồng theo định dạng riêng.

`Implementor` cần mô tả đúng mức ổn định chung. Trong ví dụ này, thao tác là `renderCircle(radius)`. Hợp đồng quy định bán kính phải dương và kết quả biểu diễn một hình tròn đặc. Định dạng đầu ra là chi tiết của từng concrete implementor.

## Triển khai hai ConcreteImplementor bằng Java

Đoạn mã sau dùng SVG và ASCII để minh họa hai cách thực hiện cùng một thao tác. Cả hai đều tạo hình tròn đặc với bán kính nguyên dương; khác biệt nằm ở cách biểu diễn kết quả.

```java
import java.util.Objects;

interface Renderer {
    // Trả về biểu diễn của một hình tròn đặc có bán kính nguyên dương.
    String renderCircle(int radius);
}

final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }

        int size = 2 * radius + 2;
        int center = radius + 1;
        return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                + size + " " + size + "\">"
                + "<circle cx=\"" + center + "\" cy=\"" + center
                + "\" r=\"" + radius + "\" fill=\"black\"/>"
                + "</svg>";
    }
}

final class AsciiRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }

        StringBuilder output = new StringBuilder();
        int radiusSquared = radius * radius;

        for (int y = -radius; y <= radius; y++) {
            for (int x = -radius; x <= radius; x++) {
                boolean inside = x * x + y * y <= radiusSquared;
                output.append(inside ? '#' : ' ');
            }
            if (y < radius) {
                output.append(System.lineSeparator());
            }
        }
        return output.toString();
    }
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}

final class Circle extends Shape {
    private final int radius;

    Circle(int radius, Renderer renderer) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}

public class BridgeConcreteImplementorExample {
    public static void main(String[] args) {
        Shape vectorCircle = new Circle(4, new SvgRenderer());
        Shape textCircle = new Circle(4, new AsciiRenderer());

        System.out.println("SVG output:");
        System.out.println(vectorCircle.draw());

        System.out.println("ASCII output:");
        System.out.println(textCircle.draw());
    }
}
```

Trong ví dụ này:

1. `Renderer` chỉ công bố thao tác mà abstraction cần. Nó không nhắc đến `Circle`, `Shape` hay lớp xuất cụ thể.
2. `SvgRenderer` chuyển bán kính thành cấu trúc SVG. `AsciiRenderer` tính các điểm nằm trong hình tròn và tạo lưới ký tự.
3. Cả hai concrete implementor tuân thủ cùng điều kiện đầu vào và cùng ngữ nghĩa “hình tròn đặc”. Người gọi không cần biết định dạng nào đang được sử dụng.
4. `Shape` giữ tham chiếu `Renderer`, còn `Circle` chuyển thao tác `draw()` thành lời gọi đến renderer. Đây là kết nối bằng composition của Bridge.
5. Client quyết định tổ hợp khi tạo `Circle`. Có thể dùng cùng một `Circle` với bất kỳ implementation nào đáp ứng hợp đồng.

Việc kiểm tra bán kính xuất hiện ở cả abstraction và concrete implementor có chủ đích: `Circle` bảo vệ bất biến của đối tượng hình, còn renderer bảo vệ hợp đồng ngay cả khi được gọi trực tiếp từ một client khác. Trong một hệ thống lớn, có thể gom quy tắc kiểm tra vào một thành phần dùng chung để tránh lặp, miễn là mọi đường gọi vẫn được bảo vệ.

## Trách nhiệm và ranh giới của ConcreteImplementor

Một concrete implementor thường chịu trách nhiệm cho các việc sau:

- **Thực hiện mọi thao tác trong hợp đồng.** Mỗi phương thức phải có hành vi cụ thể và phù hợp với ngữ nghĩa đã thống nhất.
- **Ẩn chi tiết kỹ thuật.** Cấu trúc SVG, thuật toán raster, thư viện đồ họa, kết nối thiết bị hoặc giao thức mạng nằm bên trong implementation tương ứng.
- **Quản lý tài nguyên riêng.** Nếu implementation mở file, giữ socket, tạo buffer hoặc sở hữu đối tượng đồ họa, nó phải xác định rõ cách khởi tạo, giải phóng và xử lý lỗi.
- **Giữ các bất biến của cách triển khai.** Ví dụ, renderer raster có thể giới hạn kích thước ảnh; implementation kết nối thiết bị có thể kiểm tra trạng thái kết nối trước khi gửi lệnh.
- **Báo lỗi theo hợp đồng.** Khi không thể thực hiện thao tác, implementation cần trả kết quả lỗi hoặc ném ngoại lệ đã được quy định; không âm thầm giả vờ thành công.

ConcreteImplementor không nên quyết định chính sách ở mức abstraction. Ví dụ, quy tắc người dùng có được phép vẽ hình hay không thuộc lớp dịch vụ hoặc abstraction thích hợp, không thuộc `SvgRenderer`. Renderer chỉ chịu trách nhiệm biểu diễn hình đã được yêu cầu.

ConcreteImplementor cũng không nên kiểm tra loại abstraction cụ thể bằng `instanceof` để chọn hành vi. Nếu `SvgRenderer` phải biết nó đang phục vụ `Circle` hay `Rectangle` qua các lớp cụ thể, hai chiều đã bị ghép chặt trở lại. Hãy để hợp đồng `Renderer` định nghĩa những thao tác cần thiết, hoặc thiết kế lại hợp đồng nếu các hình có yêu cầu thực sự khác nhau.

## Thêm implementation và thay thế implementation

Giả sử ứng dụng cần thêm `PdfRenderer`. Nếu PDF có thể đáp ứng hợp đồng `Renderer`, ta chỉ cần thêm lớp triển khai mới:

```java
final class PdfRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        // Trong ứng dụng thật, phần này gọi thư viện tạo PDF.
        return "PDF circle: radius=" + radius;
    }
}
```

Sau đó tạo `Circle` với `PdfRenderer`. `Shape` và `Circle` không cần thay đổi. Tương tự, khi thêm `Rectangle`, lớp abstraction mới có thể dùng renderer nếu hợp đồng cung cấp thao tác vẽ hình chữ nhật. Khi hợp đồng có nhiều thao tác, mọi concrete implementor phải thực hiện đầy đủ những thao tác đó.

Có thể thay implementation của một abstraction trong thời gian chạy nếu thiết kế cho phép thay tham chiếu. Ví dụ sau minh họa ý tưởng này; setter cần được bổ sung vào `Shape` nếu ứng dụng thật sự cần thay renderer sau khi tạo đối tượng:

```java
// Trong Shape, nếu cho phép thay implementation:
private Renderer renderer;

public final void setRenderer(Renderer renderer) {
    this.renderer = Objects.requireNonNull(renderer, "renderer");
}
```

Việc thay implementation chỉ an toàn khi implementation mới đáp ứng cùng hợp đồng và có thể xử lý trạng thái hiện tại. Nếu renderer giữ tài nguyên hoặc trạng thái phiên, cần xác định ai sở hữu tài nguyên, khi nào đóng implementation cũ và liệu thao tác thay thế có được phép khi đang vẽ hay không. Với ví dụ đơn giản chỉ tạo chuỗi đầu ra, không có tài nguyên bên ngoài cần giải phóng.

Trong nhiều ứng dụng, chọn implementation ngay lúc khởi tạo là đủ. Composition root, cấu hình hoặc dependency injection có thể quyết định dùng `SvgRenderer`, `AsciiRenderer` hay `PdfRenderer`, rồi truyền đối tượng đó vào abstraction. Không cần cho mọi lớp nghiệp vụ quyền tự thay đổi backend.

## Kiểm tra một ConcreteImplementor

Kiểm thử concrete implementor nên xác nhận cả hợp đồng chung lẫn đặc điểm riêng của nó.

| Nội dung kiểm tra | Câu hỏi cần trả lời | Ví dụ với `SvgRenderer` |
| --- | --- | --- |
| Đầu vào hợp lệ | Giá trị hợp lệ có được xử lý không? | Bán kính dương tạo được phần tử `<circle>`. |
| Đầu vào không hợp lệ | Vi phạm hợp đồng có được xử lý nhất quán không? | Bán kính bằng 0 hoặc âm bị từ chối. |
| Ngữ nghĩa | Kết quả có biểu diễn đúng hành vi đã cam kết không? | Hình được tô đặc, tâm và bán kính phù hợp. |
| Tính độc lập | Implementation có tránh phụ thuộc vào abstraction cụ thể không? | `SvgRenderer` chỉ nhận bán kính, không nhận `Circle`. |
| Lỗi kỹ thuật | Lỗi của thư viện hoặc tài nguyên có được chuyển thành kết quả lỗi phù hợp không? | Lỗi khi ghi file SVG được báo cho phía gọi. |

Một kiểm thử hợp đồng có thể được chạy cho mọi implementation. Chẳng hạn, mọi `Renderer` đều phải từ chối bán kính không dương và phải tạo ra một biểu diễn không rỗng với bán kính hợp lệ. Sau đó, kiểm thử riêng xác nhận định dạng: SVG chứa phần tử `circle`, còn ASCII có các ký tự lấp đầy hình tròn.

Khi có nhiều concrete implementor, nên dùng cùng bộ kiểm thử hợp đồng để phát hiện implementation nào lệch khỏi quy ước. Nếu một implementation không thể hỗ trợ thao tác trong interface, hãy xem xét lại ranh giới interface hoặc tách hợp đồng theo năng lực thay vì triển khai phương thức rỗng hay trả kết quả giả.

## Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| ConcreteImplementor biết các lớp abstraction cụ thể | Hai chiều phụ thuộc vào nhau; thêm hình mới có thể buộc sửa renderer. | Chỉ phụ thuộc vào hợp đồng `Implementor`. |
| Các implementation diễn giải cùng thao tác khác ngữ nghĩa | Client nhận hành vi không nhất quán khi đổi implementation. | Ghi rõ tiền điều kiện, hậu điều kiện, đơn vị và ngữ nghĩa trong hợp đồng. |
| Interface chứa thao tác mà một số implementation không thể hỗ trợ | Có phương thức rỗng hoặc ngoại lệ “không hỗ trợ” ở nhiều lớp. | Tách interface theo năng lực hoặc điều chỉnh phạm vi Bridge. |
| Đưa chính sách nghiệp vụ vào concrete implementor | Chi tiết định dạng bị trộn với quyền, quy trình hoặc quy tắc của ứng dụng. | Đặt chính sách ở abstraction hoặc tầng dịch vụ thích hợp. |
| Tạo một concrete implementor cho từng cặp abstraction–implementation | Số lớp lại tăng theo số tổ hợp; mất lợi ích của Bridge. | Một concrete implementor phục vụ mọi abstraction tương thích với hợp đồng. |
| Bỏ qua vòng đời tài nguyên | Rò rỉ file, socket, buffer hoặc đối tượng đồ họa. | Xác định rõ quyền sở hữu, thời điểm đóng và hành vi khi lỗi. |

## Phân biệt với Strategy và Adapter

`ConcreteImplementor` có thể trông giống một strategy vì cả hai đều là đối tượng được gọi qua interface. Cần nhìn vào cấu trúc và ý định của toàn bộ thiết kế:

- Trong **Bridge**, implementation là một chiều biến thể độc lập được nối với abstraction. Có thể có nhiều loại abstraction và nhiều concrete implementor; hai hệ phân cấp phát triển riêng.
- Trong **Strategy**, các đối tượng đóng gói những thuật toán có thể thay thế cho nhau trong một context. Strategy không yêu cầu một hệ phân cấp abstraction độc lập thứ hai.
- Trong **Adapter**, lớp chuyển đổi một interface có sẵn sang interface mà client mong đợi. Adapter giải quyết sự không tương thích giữa các interface, còn ConcreteImplementor là một cách thực hiện hợp đồng đã được Bridge định nghĩa.

Một Adapter vẫn có thể được dùng làm concrete implementor nếu nó triển khai đúng interface `Implementor` và bọc một thư viện cũ. Khi đó Adapter đảm nhiệm chuyển đổi interface ở bên trong, còn Bridge vẫn quản lý sự độc lập giữa abstraction và implementation.

## Checklist khi viết ConcreteImplementor

Trước khi hoàn tất một implementation, hãy xác nhận:

1. Lớp triển khai đúng interface `Implementor` và không thêm phụ thuộc ngược vào abstraction cụ thể.
2. Ngữ nghĩa của từng thao tác, đơn vị đo, tiền điều kiện và hậu điều kiện đã rõ ràng.
3. Cách xử lý đầu vào sai, lỗi kỹ thuật và trạng thái không hợp lệ nhất quán với hợp đồng.
4. Chi tiết công nghệ và tài nguyên được giữ bên trong implementation.
5. Implementation mới có thể kết hợp với các abstraction tương thích mà không cần lớp ghép riêng.
6. Bộ kiểm thử hợp đồng chạy được cho implementation mới, cùng các kiểm thử đặc thù cho định dạng hoặc nền tảng đó.

ConcreteImplementor là nơi một hợp đồng trừu tượng trở thành hành động cụ thể. Khi mỗi lớp thực hiện đúng hợp đồng và giữ riêng chi tiết kỹ thuật, Bridge cho phép thay đổi cách triển khai mà không làm lan truyền thay đổi sang các abstraction đang sử dụng nó.
