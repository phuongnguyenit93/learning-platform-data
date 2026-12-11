# Lựa chọn abstract class, interface hoặc lớp cụ thể theo nhu cầu chia sẻ hành vi

## Vấn đề cần quyết định ở phía Abstraction

Trong mẫu **Bridge**, phía abstraction mô tả những hành vi mà client sử dụng và giữ một tham chiếu đến phía implementation. Khi thiết kế phía này bằng Java, ta thường cân nhắc ba lựa chọn: `interface`, `abstract class` hoặc một lớp cụ thể (`concrete class`). Mỗi lựa chọn phục vụ một nhu cầu khác nhau về hợp đồng, trạng thái và hành vi dùng chung.

Không có quy tắc rằng mọi Bridge bắt buộc phải dùng `abstract class`. Cấu trúc kinh điển thường minh họa `Abstraction` bằng một lớp trừu tượng vì lớp đó giữ tham chiếu `Implementor` và cung cấp hành vi chung. Trong một thiết kế khác, interface có thể phù hợp hơn nếu abstraction chỉ cần định nghĩa hợp đồng. Nếu chỉ có một loại abstraction ổn định, lớp cụ thể có thể đủ và không cần tạo một hệ phân cấp chỉ để làm cho sơ đồ giống mẫu.

Điều cần giữ là ranh giới giữa hai chiều biến thể: abstraction quyết định hành vi ở mức nghiệp vụ; implementation thực hiện thao tác nền tảng. Lựa chọn kiểu Java phải giúp duy trì ranh giới đó, không làm hai phía phụ thuộc vào lớp cụ thể của nhau.

Sau bài học, bạn có thể:

- Phân biệt phần hợp đồng, trạng thái và hành vi dùng chung trong abstraction.
- Chọn interface khi cần một hợp đồng linh hoạt, abstract class khi cần chia sẻ trạng thái hoặc mã thực thi, và concrete class khi không cần phân cấp biến thể.
- Kết hợp interface với abstract class khi muốn API công khai ổn định và có lớp cơ sở tùy chọn.
- Đánh giá tác động của kế thừa đơn, composition, khả năng mở rộng và kiểm thử.
- Tránh tạo lớp trừu tượng hoặc interface không mang lại giá trị thiết kế.

## Ba câu hỏi trước khi chọn kiểu

Hãy phân tích yêu cầu bằng ba câu hỏi theo thứ tự:

1. **Client cần biết điều gì?** Nếu client chỉ cần gọi một nhóm thao tác ổn định, interface thường diễn đạt hợp đồng rõ ràng.
2. **Các abstraction có trạng thái hoặc quy trình chung nào?** Nếu nhiều biến thể cần giữ cùng một tham chiếu `Implementor`, kiểm tra đầu vào giống nhau hoặc thực hiện cùng một phần thuật toán, abstract class có thể gom phần dùng chung.
3. **Có thực sự cần nhiều biến thể abstraction không?** Nếu chỉ có một loại hành vi ổn định và không có lý do mở rộng theo chiều này, concrete class có thể đơn giản và dễ hiểu hơn.

Đừng chọn kiểu chỉ dựa trên số lượng phương thức. Một interface có thể có nhiều phương thức mà vẫn chỉ mô tả hợp đồng; một abstract class có thể chỉ có một phương thức trừu tượng nhưng vẫn cần thiết vì nó quản lý trạng thái chung và bảo vệ bất biến.

## Interface: ưu tiên hợp đồng khi không cần trạng thái chung

`interface` phù hợp khi các abstraction có thể có nguồn gốc kế thừa khác nhau nhưng cần cung cấp cùng một khả năng cho client. Interface mô tả **đối tượng có thể làm gì**; nó không giữ trạng thái instance riêng cho từng đối tượng và không có constructor.

Trong Bridge, có thể dùng interface làm abstraction khi:

- Client chỉ cần một hợp đồng như `draw()`, `render()` hoặc `send()`.
- Các lớp triển khai không cần chia sẻ field hay quy trình khởi tạo.
- Các lớp abstraction đã phải kế thừa một lớp khác và Java không cho phép chúng kế thừa thêm một abstract class.
- Cần cho phép nhiều kiểu đối tượng tham gia cùng hợp đồng mà không ép chúng vào một cây kế thừa.

Ví dụ, abstraction `Drawable` có thể là interface. Mỗi lớp hình giữ một `Renderer` và chuyển thao tác `draw()` đến implementor tương ứng:

```java
interface Renderer {
    String renderCircle(int radius);
    String renderRectangle(int width, int height);
}

interface Drawable {
    String draw();
}

final class Circle implements Drawable {
    private final Renderer renderer;
    private final int radius;

    Circle(Renderer renderer, int radius) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer.renderCircle(radius);
    }
}

final class Rectangle implements Drawable {
    private final Renderer renderer;
    private final int width;
    private final int height;

    Rectangle(Renderer renderer, int width, int height) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer.renderRectangle(width, height);
    }
}
```

`Circle` và `Rectangle` đều thực hiện `Drawable`, nhưng không bị buộc phải kế thừa cùng một lớp cơ sở. Chúng kết nối đến implementation bằng composition. Client có thể làm việc với `Drawable` mà không cần biết hình nào hoặc renderer nào đang được dùng.

Điểm cần cân nhắc là mỗi lớp tự giữ `Renderer`, kiểm tra null và thực hiện quy tắc chung. Nếu những phần này bắt đầu lặp lại ở nhiều abstraction, abstract class có thể giúp tập trung chúng.

Interface có thể có `default` method để cung cấp hành vi mặc định không phụ thuộc trạng thái instance. Tuy nhiên, không nên dùng default method như cách thay thế máy móc cho abstract class khi cần field, constructor, bất biến hoặc template method. Interface không thể lưu một tham chiếu `Renderer` riêng cho từng đối tượng.

## Abstract class: chia sẻ trạng thái và quy trình chung

`abstract class` phù hợp khi các biến thể abstraction thực sự có một phần cài đặt chung. Lớp cơ sở có thể giữ `Implementor`, kiểm tra đầu vào, cung cấp helper method hoặc định nghĩa một quy trình chuẩn mà lớp con hoàn thiện ở bước riêng.

Trong Bridge, đây thường là lựa chọn tự nhiên khi:

- Mọi abstraction cần giữ cùng một tham chiếu đến `Implementor`.
- Có quy tắc khởi tạo hoặc bất biến giống nhau, ví dụ không cho phép bridge reference là `null`.
- Có thao tác chung nên được triển khai một lần, như kiểm tra trạng thái hoặc điều phối các bước trước và sau khi gọi implementor.
- Muốn dùng `final` để bảo vệ phần thuật toán chung, chỉ cho lớp con mở rộng đúng các điểm được thiết kế.

Ví dụ, `Shape` giữ `Renderer` và cung cấp một phương thức truy cập được bảo vệ. `Circle` và `Rectangle` chỉ cần cung cấp dữ liệu riêng và gọi đúng thao tác renderer:

```java
import java.util.Objects;

interface Renderer {
    String renderCircle(int radius);
    String renderRectangle(int width, int height);
}

interface Drawable {
    String draw();
}

abstract class Shape implements Drawable {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }
}

final class Circle extends Shape {
    private final int radius;

    Circle(Renderer renderer, int radius) {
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

final class Rectangle extends Shape {
    private final int width;
    private final int height;

    Rectangle(Renderer renderer, int width, int height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().renderRectangle(width, height);
    }
}
```

Ở đây `Shape` là `Abstraction`; `Circle` và `Rectangle` là các `RefinedAbstraction`. `Renderer` là `Implementor`; các lớp như `SvgRenderer` và `AsciiRenderer` là `ConcreteImplementor`. Tham chiếu `Renderer` được khai báo `private final`, nên mọi hình nhận implementation qua constructor và không thể rơi vào trạng thái chưa được kết nối.

Không nên biến abstract class thành nơi chứa mọi thứ. Nếu một số abstraction có quy tắc khác nhau, hãy để phần đó trong lớp con. Nếu một hành vi dùng chung không thực sự ổn định, đừng ép nó vào lớp cơ sở chỉ để tránh vài dòng lặp. Lớp cơ sở quá lớn sẽ tạo ra một điểm thay đổi tập trung và khiến các lớp con phụ thuộc vào chi tiết mà chúng không cần.

## Concrete class: dùng khi không có phân cấp abstraction cần mở rộng

Một lớp cụ thể là lựa chọn hợp lý khi yêu cầu hiện tại chỉ có một loại abstraction và không có hành vi biến thể nào cần được mở rộng qua kế thừa. Lớp vẫn có thể giữ một interface `Implementor` bằng composition; việc dùng Bridge không bắt buộc phải tạo một abstract class chỉ để có tên `Abstraction` trong sơ đồ.

Ví dụ, ứng dụng chỉ có một loại huy hiệu hình tròn. Nó cần xuất huy hiệu qua nhiều renderer nhưng không có loại huy hiệu khác:

```java
import java.util.Objects;

final class CircleBadge {
    private final Renderer renderer;
    private final int radius;

    CircleBadge(Renderer renderer, int radius) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    String draw() {
        return renderer.renderCircle(radius);
    }
}
```

Client có thể tạo `CircleBadge` với `SvgRenderer` hoặc `AsciiRenderer`. Cách triển khai thay đổi độc lập với lớp huy hiệu, nhưng vì không có biến thể abstraction nên một lớp cụ thể là đủ. Nếu sau này xuất hiện `RectangleBadge`, `StarBadge` và các loại huy hiệu cần hành vi chung, có thể trích xuất interface hoặc abstract class khi nhu cầu đó trở nên rõ ràng.

Hãy phân biệt lớp cụ thể cho một abstraction với lớp ghép cho từng tổ hợp. `CircleBadgeWithSvg` và `CircleBadgeWithAscii` là dấu hiệu đang đưa chiều implementation vào tên và cấu trúc lớp abstraction. Cách đó làm số lớp tăng theo tổ hợp và xóa bỏ lợi ích của Bridge.

## So sánh và chọn theo nhu cầu chia sẻ

| Tiêu chí | Interface | Abstract class | Concrete class |
| --- | --- | --- | --- |
| Mục đích chính | Công bố hợp đồng hoặc khả năng | Chia sẻ trạng thái và mã thực thi giữa các biến thể | Cung cấp một hành vi cụ thể, hoàn chỉnh |
| Field instance | Không có field instance thông thường | Có thể giữ state và tham chiếu `Implementor` | Có thể giữ state và tham chiếu `Implementor` |
| Constructor | Không có constructor | Có constructor để bảo vệ khởi tạo | Có constructor |
| Kế thừa Java | Một lớp có thể implement nhiều interface | Một lớp chỉ extends một lớp | Một lớp chỉ extends một lớp |
| Mã dùng chung | Hằng số và default/static method phù hợp với hợp đồng | Field, helper, template method và logic chung | Logic của chính lớp đó |
| Phù hợp với Bridge khi | Abstraction chỉ cần hợp đồng hoặc phải kết hợp với cây kế thừa khác | Nhiều refined abstraction chia sẻ bridge reference và quy trình | Chỉ có một abstraction ổn định hoặc không cần phân cấp |
| Rủi ro chính | Dồn logic mặc định vào interface hoặc lặp state ở nhiều lớp | Lớp cơ sở phình to, kế thừa cứng và coupling cao | Khó mở rộng nếu sớm xuất hiện nhiều biến thể có hành vi chung |

Ma trận quyết định ngắn:

| Nhu cầu thực tế | Lựa chọn khởi đầu |
| --- | --- |
| Chỉ cần thống nhất cách client gọi; không có state hoặc logic chung | `interface` |
| Nhiều abstraction phải giữ cùng `Implementor` và chia sẻ quy tắc | `abstract class` |
| Một abstraction duy nhất, hành vi ổn định, không có nhu cầu phân cấp | `concrete class` |
| Cần API interface rộng rãi nhưng muốn cung cấp mã dùng chung tùy chọn | `interface` kết hợp abstract base class |

## Kết hợp interface và abstract class

Không nhất thiết phải chọn đúng một trong hai. Một cách tổ chức linh hoạt là công bố interface làm kiểu mà client phụ thuộc, rồi cung cấp abstract class làm lớp tiện ích để các refined abstraction kế thừa khi cần chia sẻ trạng thái và hành vi.

```java
interface Drawable {
    String draw();
}

abstract class AbstractShape implements Drawable {
    private final Renderer renderer;

    protected AbstractShape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }
}

final class Circle extends AbstractShape {
    private final int radius;

    Circle(Renderer renderer, int radius) {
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
```

Client có thể nhận `Drawable`, không cần phụ thuộc vào `AbstractShape`. Nếu một lớp khác đã kế thừa một base class của framework, nó vẫn có thể implement `Drawable` trực tiếp và tự quản lý tham chiếu renderer. Cách này giữ hợp đồng mở và cho phép dùng lại abstract class mà không biến nó thành yêu cầu bắt buộc cho mọi implementation.

## Quy trình ra quyết định trong một thiết kế Bridge

Thực hiện các bước sau trước khi tạo cây lớp:

1. **Xác định hành vi mà client cần.** Viết ra các thao tác công khai và kiểu dữ liệu mà client được phép nhìn thấy. Đây thường là ứng viên cho interface.
2. **Tìm trạng thái chung.** Kiểm tra xem các abstraction có cùng cần giữ bridge reference, cấu hình, trạng thái hoặc invariant không.
3. **Tìm logic ổn định có thể chia sẻ.** Phân biệt logic chung thực sự với các đoạn mã trùng tạm thời. Chỉ đưa logic có cùng ý nghĩa vào base class.
4. **Đếm biến thể abstraction có ý nghĩa.** Nếu chỉ có một loại, bắt đầu bằng concrete class. Nếu nhiều loại cần cùng hợp đồng nhưng không có state chung, dùng interface. Nếu chúng chia sẻ state hoặc quy trình, cân nhắc abstract class.
5. **Kiểm tra giới hạn kế thừa đơn.** Nếu các lớp abstraction cần extends một framework class khác, ưu tiên interface và composition để tránh xung đột cây kế thừa.
6. **Kiểm tra chiều implementation.** Abstraction chỉ phụ thuộc vào `Implementor`; không lưu hoặc kiểm tra các concrete implementation như `SvgRenderer` trong logic nghiệp vụ.
7. **Thử thêm biến thể.** Tưởng tượng thêm một refined abstraction và một concrete implementor. Nếu phải tạo lớp cho từng cặp, hãy xem lại ranh giới.

## Các dấu hiệu chọn sai

| Dấu hiệu | Vấn đề có thể xảy ra | Hướng điều chỉnh |
| --- | --- | --- |
| Tạo abstract class chỉ có một lớp con và không có state hoặc logic chung | Thêm một tầng kế thừa nhưng không chia sẻ trách nhiệm | Dùng interface hoặc concrete class nếu không có biến thể cần mở rộng. |
| Interface chỉ được dùng để chứa field giả lập qua getter/setter | Hợp đồng bị biến thành lớp state gián tiếp | Dùng abstract class hoặc composition với một đối tượng state riêng. |
| Abstract class chứa nhiều phương thức mà một số lớp con không cần | Lớp con phải triển khai phương thức rỗng hoặc ném ngoại lệ | Tách interface theo khả năng hoặc chia nhỏ base class. |
| Lớp con truy cập nhiều field `protected` của base class | Bất biến có thể bị phá từ lớp con; thay đổi base class lan rộng | Ưu tiên field `private`, cung cấp protected method hẹp và có chủ đích. |
| Client phụ thuộc trực tiếp vào `ConcreteAbstraction` dù chỉ cần hợp đồng | Client bị khóa vào một kiểu triển khai | Khai báo biến và tham số bằng interface hoặc base abstraction phù hợp. |
| Tạo lớp riêng cho mỗi cặp abstraction và implementation | Số lớp tăng theo tích hai chiều | Giữ bridge reference trong abstraction và concrete implementor qua interface. |

## Kiểm thử lựa chọn abstraction

Kiểm thử không chỉ xác nhận kết quả vẽ hoặc gửi. Nó còn giúp bảo vệ hợp đồng mà client phụ thuộc vào.

- **Kiểm thử qua kiểu công khai:** gọi hành vi qua `Drawable` hoặc kiểu abstraction công khai để xác nhận client không cần biết lớp cụ thể.
- **Kiểm thử hợp đồng:** dùng cùng bộ kiểm thử cho mọi refined abstraction phù hợp, xác nhận chúng tôn trọng tiền điều kiện, hậu điều kiện và xử lý lỗi chung.
- **Kiểm thử composition:** truyền các `Renderer` khác nhau vào cùng abstraction và xác nhận hành vi được chuyển đến implementation đang kết nối.
- **Kiểm thử bất biến:** constructor từ chối `null` cho bridge reference và từ chối dữ liệu không hợp lệ theo quy tắc miền.
- **Kiểm thử mở rộng:** thêm một abstraction mới hoặc một implementation mới trong test fixture để kiểm tra xem các lớp hiện có có phải sửa theo từng cặp hay không.

Nếu dùng interface kết hợp abstract class, hãy kiểm tra cả một lớp kế thừa base class lẫn một lớp chỉ implement interface. Như vậy, API công khai thực sự độc lập với lựa chọn lớp tiện ích.

## Kết luận thiết kế

Chọn `interface` khi điều cần chia sẻ là hợp đồng; chọn `abstract class` khi các abstraction có state hoặc quy trình thực thi chung; chọn `concrete class` khi chỉ có một abstraction ổn định và chưa có lý do xây dựng phân cấp. Có thể kết hợp interface với abstract class để tách API công khai khỏi phần mã dùng chung.

Trong Bridge, quyết định này giúp phía abstraction giữ đúng vai trò: biểu diễn hành vi mà client cần và sử dụng implementor qua một hợp đồng ổn định. Khi nhu cầu chia sẻ được xác định rõ, thiết kế tránh được cả hai cực đoan: tạo kế thừa không cần thiết và lặp lại state hoặc logic khiến các biến thể khó phát triển độc lập.
