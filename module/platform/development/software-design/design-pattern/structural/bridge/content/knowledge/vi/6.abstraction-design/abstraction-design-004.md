# Xây dựng RefinedAbstraction bằng cách phối hợp các thao tác triển khai

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định phần hành vi thuộc Abstraction và phần thao tác nền tảng thuộc Implementor.
- Thiết kế một API công khai ổn định cho Abstraction để client không phụ thuộc vào backend.
- Xây dựng RefinedAbstraction bằng cách phối hợp nhiều thao tác của Implementor thành một hành vi có ý nghĩa nghiệp vụ.
- Dùng composition để thay đổi Concrete Implementor mà không phải viết lại logic phối hợp.
- Nhận biết khi abstraction quá mỏng, quá phụ thuộc backend hoặc đẩy nhầm trách nhiệm xuống Implementor.

## Vai trò của RefinedAbstraction

Trong Bridge, Abstraction xác định giao diện ở mức cao mà client sử dụng và giữ một tham chiếu đến Implementor. Concrete Implementor cung cấp các thao tác nền tảng theo một cơ chế cụ thể. RefinedAbstraction kế thừa Abstraction để bổ sung một biến thể hoặc hành vi nghiệp vụ, đồng thời tiếp tục sử dụng Implementor qua composition.

Điểm quan trọng là RefinedAbstraction có thể phối hợp nhiều thao tác triển khai trong một lời gọi nghiệp vụ. Ví dụ, client muốn hiển thị một biểu tượng trạng thái thành công. Nó chỉ gọi `render()`. RefinedAbstraction `SuccessIcon` quyết định cần vẽ một vòng tròn và hai nét tạo dấu kiểm. Backend SVG chuyển các thao tác đó thành các phần tử SVG; backend dạng lệnh chuyển chúng thành các lệnh vẽ cho một công cụ khác.

Client không cần gọi từng thao tác vẽ và không cần biết backend nào đang được sử dụng. Logic phối hợp thuộc về abstraction vì nó mô tả ý nghĩa của biểu tượng. Cách vẽ từng hình cơ bản thuộc về implementation vì nó phụ thuộc cơ chế đầu ra.

## Phân chia trách nhiệm trước khi viết lớp

Hãy phân loại quyết định thiết kế theo các vai trò:

| Vai trò | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Abstraction | Client cần gọi thao tác nghiệp vụ nào? | `render()` |
| RefinedAbstraction | Biến thể nghiệp vụ này cần phối hợp những thao tác nào và theo thứ tự nào? | `SuccessIcon` vẽ vòng tròn rồi vẽ hai nét dấu kiểm |
| Implementor | Những thao tác nền tảng nào phải được hỗ trợ để các biến thể nghiệp vụ thực hiện được công việc? | `drawCircle`, `drawLine`, `drawLabel` |
| Concrete Implementor | Mỗi thao tác nền tảng được chuyển thành đầu ra cụ thể như thế nào? | Tạo phần tử SVG hoặc tạo lệnh cho bộ vẽ |

Một thiết kế cân bằng giữ logic nghiệp vụ ở phía abstraction và chi tiết kỹ thuật ở phía implementation. Nếu `SuccessIcon` tự tạo chuỗi SVG, nó đã biết định dạng của backend. Nếu `SvgBackend` tự quyết định biểu tượng nào là thành công và cần có dấu kiểm ở đâu, logic nghiệp vụ lại bị đẩy xuống implementation. Cả hai trường hợp đều làm hai chiều phụ thuộc vào nhau.

## Luồng phối hợp

Sơ đồ lớp dưới đây thể hiện hai hệ phân cấp và mối quan hệ composition. `Icon` là Abstraction, `SuccessIcon` và `WarningIcon` là RefinedAbstraction. `DrawingBackend` là Implementor, còn các backend cụ thể cài đặt những thao tác vẽ nền tảng.

```mermaid
classDiagram
    class Icon {
        -DrawingBackend backend
        +render() String
        #drawParts() String
        #circle(...)
        #line(...)
        #label(...)
    }
    class SuccessIcon {
        #drawParts() String
    }
    class WarningIcon {
        #drawParts() String
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(...)
        +drawLine(...)
        +drawLabel(...)
    }
    class SvgBackend
    class CommandBackend
    Icon <|-- SuccessIcon
    Icon <|-- WarningIcon
    Icon o--> DrawingBackend
    DrawingBackend <|.. SvgBackend
    DrawingBackend <|.. CommandBackend
```

Một lời gọi đi qua các bước:

1. Client gọi API ổn định `render()` trên một `Icon`.
2. Abstraction chuyển quyền cho phần định nghĩa nội dung của RefinedAbstraction.
3. RefinedAbstraction quyết định các hình cơ bản cần có và gọi những helper được Abstraction cung cấp.
4. Helper chuyển tiếp từng thao tác đến Implementor đang được giữ trong đối tượng.
5. Concrete Implementor tạo ra biểu diễn tương ứng với backend của nó.
6. RefinedAbstraction kết hợp kết quả các thao tác thành một kết quả hoàn chỉnh và trả về client.

```mermaid
sequenceDiagram
    actor Client
    participant Icon as SuccessIcon
    participant Backend as DrawingBackend
    participant Concrete as SvgBackend
    Client->>Icon: render()
    Icon->>Icon: drawParts()
    Icon->>Backend: drawCircle(...)
    Backend->>Concrete: dispatch drawCircle(...)
    Concrete-->>Icon: SVG circle fragment
    Icon->>Backend: drawLine(...)
    Backend->>Concrete: dispatch drawLine(...)
    Concrete-->>Icon: SVG line fragment
    Icon->>Backend: drawLine(...)
    Backend->>Concrete: dispatch drawLine(...)
    Concrete-->>Icon: SVG line fragment
    Icon-->>Client: combined output
```

RefinedAbstraction điều phối số lượng và thứ tự thao tác. Concrete Implementor chịu trách nhiệm thực hiện từng thao tác. Đây là điểm giúp cùng một biến thể nghiệp vụ hoạt động với nhiều backend.

## Ví dụ Java: biểu tượng dùng nhiều thao tác vẽ

Ví dụ sử dụng một API vẽ đơn giản. `DrawingBackend` chỉ khai báo các hình cơ bản. `Icon` cung cấp API `render()` ổn định và các helper được bảo vệ. Những lớp con không cần truy cập trực tiếp trường backend hoặc biết tên lớp Concrete Implementor.

```java
enum Ink {
    GREEN("#18864b"),
    RED("#c62828"),
    DARK("#222222"),
    NONE("none");

    private final String value;

    Ink(String value) {
        this.value = value;
    }

    String value() {
        return value;
    }
}

// Implementor: các thao tác vẽ nền tảng, không chứa quy tắc biểu tượng.
interface DrawingBackend {
    String drawCircle(int x, int y, int radius, Ink stroke, Ink fill);
    String drawLine(int x1, int y1, int x2, int y2, Ink color, int width);
    String drawLabel(int x, int y, String text, Ink color);
}

// Abstraction: giữ backend bằng composition và công bố API render ổn định.
abstract class Icon {
    private final DrawingBackend backend;

    protected Icon(DrawingBackend backend) {
        this.backend = java.util.Objects.requireNonNull(backend);
    }

    public final String render() {
        return drawParts();
    }

    // RefinedAbstraction cung cấp nội dung cụ thể qua phương thức này.
    protected abstract String drawParts();

    // Các helper giới hạn cách lớp con tương tác với Implementor.
    protected final String circle(
            int x, int y, int radius, Ink stroke, Ink fill) {
        return backend.drawCircle(x, y, radius, stroke, fill);
    }

    protected final String line(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return backend.drawLine(x1, y1, x2, y2, color, width);
    }

    protected final String label(int x, int y, String text, Ink color) {
        return backend.drawLabel(x, y, text, color);
    }
}

// RefinedAbstraction: phối hợp ba thao tác nền tảng thành biểu tượng thành công.
final class SuccessIcon extends Icon {
    SuccessIcon(DrawingBackend backend) {
        super(backend);
    }

    @Override
    protected String drawParts() {
        return circle(12, 12, 10, Ink.GREEN, Ink.NONE)
                + line(6, 12, 10, 16, Ink.GREEN, 2)
                + line(10, 16, 18, 7, Ink.GREEN, 2);
    }
}

// Một RefinedAbstraction khác phối hợp cùng bộ thao tác nhưng có ý nghĩa khác.
final class WarningIcon extends Icon {
    WarningIcon(DrawingBackend backend) {
        super(backend);
    }

    @Override
    protected String drawParts() {
        return circle(12, 12, 10, Ink.RED, Ink.NONE)
                + line(12, 6, 12, 13, Ink.RED, 2)
                + label(12, 19, "!", Ink.RED);
    }
}

// Concrete Implementor: chuyển hình cơ bản thành các phần tử SVG.
final class SvgBackend implements DrawingBackend {
    @Override
    public String drawCircle(int x, int y, int radius, Ink stroke, Ink fill) {
        return "<circle cx=\"" + x + "\" cy=\"" + y + "\" r=\"" + radius
                + "\" stroke=\"" + stroke.value() + "\" fill=\""
                + fill.value() + "\"/>";
    }

    @Override
    public String drawLine(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return "<line x1=\"" + x1 + "\" y1=\"" + y1
                + "\" x2=\"" + x2 + "\" y2=\"" + y2
                + "\" stroke=\"" + color.value()
                + "\" stroke-width=\"" + width + "\"/>";
    }

    @Override
    public String drawLabel(int x, int y, String text, Ink color) {
        String escaped = text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
        return "<text x=\"" + x + "\" y=\"" + y
                + "\" fill=\"" + color.value() + "\">"
                + escaped + "</text>";
    }
}

// Concrete Implementor khác: tạo chuỗi lệnh cho bộ vẽ dạng command.
final class CommandBackend implements DrawingBackend {
    @Override
    public String drawCircle(int x, int y, int radius, Ink stroke, Ink fill) {
        return "circle(" + x + "," + y + "," + radius + ","
                + stroke + "," + fill + ");\n";
    }

    @Override
    public String drawLine(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return "line(" + x1 + "," + y1 + "," + x2 + "," + y2
                + "," + color + "," + width + ");\n";
    }

    @Override
    public String drawLabel(int x, int y, String text, Ink color) {
        String escaped = text.replace("\\", "\\\\").replace("\"", "\\\"");
        return "label(" + x + "," + y + ",\"" + escaped
                + "\"," + color + ");\n";
    }
}

public class BridgeAbstractionDemo {
    public static void main(String[] args) {
        Icon successSvg = new SuccessIcon(new SvgBackend());
        Icon warningCommands = new WarningIcon(new CommandBackend());

        System.out.println(successSvg.render());
        System.out.println(warningCommands.render());

        // Giữ cùng kiểu abstraction nhưng ghép với backend khác.
        Icon successCommands = new SuccessIcon(new CommandBackend());
        System.out.println(successCommands.render());
    }
}
```

Trong thiết kế này:

- `Icon` là Abstraction. Client chỉ cần biết `render()`.
- `SuccessIcon` và `WarningIcon` là RefinedAbstraction. Mỗi lớp kết hợp nhiều thao tác cơ bản thành một biểu tượng có ý nghĩa.
- `DrawingBackend` là Implementor. Hợp đồng mô tả các thao tác hình học độc lập với định dạng đầu ra.
- `SvgBackend` và `CommandBackend` là Concrete Implementor. Chúng quyết định cách biểu diễn từng hình cơ bản.

Kết quả `render()` là một mảnh nội dung để hệ thống gọi ghép vào tài liệu hoặc canvas bên ngoài. Ví dụ tập trung vào việc phối hợp thao tác; một ứng dụng thực tế có thể bổ sung hợp đồng về kích thước canvas, đơn vị tọa độ, hệ màu, thứ tự lớp và cách đóng gói tài liệu hoàn chỉnh.

Trong ví dụ, backend là trường `final`, vì vậy mỗi Icon giữ một Concrete Implementor ổn định trong suốt vòng đời. Thay backend bằng cách tạo cùng loại RefinedAbstraction với một triển khai khác, như `SuccessIcon(new SvgBackend())` và `SuccessIcon(new CommandBackend())`. Nếu nghiệp vụ thực sự cần đổi backend trên cùng một đối tượng khi đang chạy, hãy thiết kế thao tác thay thế có kiểm soát và quy định rõ trạng thái nào được giữ, chuyển giao hoặc khởi tạo lại. Không nên thêm setter chỉ để tiện thay tham chiếu khi backend có thể chứa trạng thái hoặc tài nguyên riêng.

## Vì sao helper được bảo vệ thay vì công khai backend?

Lớp `Icon` giữ trường `backend` ở trạng thái `private` và cung cấp các helper `circle`, `line` và `label` ở mức `protected`. Nhờ đó, RefinedAbstraction chỉ sử dụng những thao tác đã được thiết kế cho mục đích mở rộng.

Cách này có một số lợi ích:

- Client không thể gọi các thao tác backend trực tiếp để bỏ qua hành vi nghiệp vụ của Icon.
- Lớp con không phụ thuộc vào tên hoặc cấu trúc của Concrete Implementor.
- Abstraction có thể kiểm soát hoặc bổ sung quy tắc chung tại các helper, chẳng hạn kiểm tra kích thước hoặc chuẩn hóa tọa độ.
- Có thể thay đổi cách lưu tham chiếu hoặc cách ủy quyền bên trong Abstraction mà không buộc mọi lớp con thay đổi.

Không phải thiết kế nào cũng cần một helper cho từng phương thức Implementor. Nếu interface nhỏ và việc truy cập trực tiếp không làm lộ chi tiết không phù hợp, có thể dùng một phương thức truy cập `protected` đến hợp đồng. Tuy nhiên, hãy giữ Concrete Implementor ở phía sau kiểu Implementor và tránh trả đối tượng backend cụ thể cho client.

## Chọn mức hạt cho các thao tác Implementor

Một quyết định quan trọng là mỗi thao tác triển khai nên lớn hay nhỏ đến mức nào.

Nếu Implementor chỉ có một thao tác quá tổng quát như `drawEverything(String description)`, Concrete Implementor phải tự diễn giải ý nghĩa biểu tượng. Khi đó, logic phối hợp có thể bị lặp lại ở từng backend và RefinedAbstraction không còn kiểm soát cấu trúc của hành vi.

Ngược lại, nếu Implementor phơi bày quá nhiều chi tiết cấp thấp như cấp phát buffer, quản lý bộ nhớ, tạo handle hoặc gọi từng lệnh thiết bị, Abstraction bị kéo vào những quyết định kỹ thuật của backend. Hợp đồng trở nên khó dùng và làm lộ cơ chế triển khai.

Hãy chọn các thao tác đủ nhỏ để nhiều RefinedAbstraction có thể phối hợp theo nhu cầu, nhưng đủ có ý nghĩa để không mô tả chi tiết nội bộ của một thư viện cụ thể. Với ví dụ vẽ, `drawCircle`, `drawLine` và `drawLabel` là các hình cơ bản mà cả SVG và bộ vẽ dạng lệnh đều có thể biểu diễn.

## Giữ quy tắc phối hợp ở phía abstraction

RefinedAbstraction chịu trách nhiệm quyết định:

- Những thao tác triển khai nào được gọi để tạo hành vi nghiệp vụ.
- Thứ tự gọi các thao tác.
- Tham số nghiệp vụ như tọa độ, màu hoặc nội dung nhãn.
- Quy tắc chung giữa các thao tác, chẳng hạn dấu kiểm phải nằm bên trong vòng tròn.

Concrete Implementor chịu trách nhiệm:

- Chuyển tham số của hợp đồng thành định dạng hoặc lệnh cụ thể.
- Xử lý chi tiết thư viện, giao thức và tài nguyên của backend.
- Duy trì các điều kiện của hợp đồng triển khai.
- Trả kết quả theo cùng ngữ nghĩa để RefinedAbstraction có thể kết hợp.

Nếu hai backend cần cách tối ưu khác nhau, chúng có thể tối ưu nội bộ miễn là vẫn đáp ứng hợp đồng. Không nên nhân đôi quy tắc nghiệp vụ vào từng backend chỉ vì cách cài đặt đầu ra khác nhau.

## Khi một hành vi phối hợp nhiều thao tác có tác động

Trong ví dụ trên, mỗi thao tác vẽ trả về một mảnh chuỗi và không thay đổi trạng thái backend. RefinedAbstraction có thể kết hợp kết quả mà không phải quản lý vòng đời hay hoàn tác thao tác trước đó. Backend thực tế có thể hoạt động khác: một lệnh mở trang, lệnh tiếp theo ghi nội dung, rồi lệnh cuối đóng trang hoặc gửi dữ liệu lên dịch vụ.

Nếu thao tác thứ ba thất bại sau khi hai thao tác đầu đã hoàn tất, Bridge không tự động hoàn tác những tác động đó. Thiết kế cần xác định rõ:

- **Thứ tự hợp lệ:** thao tác nào phải xảy ra trước, thao tác nào chỉ được gọi sau khi khởi tạo thành công.
- **Trạng thái sau lỗi:** backend có được giữ ở trạng thái có thể tiếp tục, hay phải hủy buffer hoặc đóng tài nguyên.
- **Tính nguyên tử:** nếu nghiệp vụ yêu cầu toàn bộ hành vi thành công hoặc thất bại như một đơn vị, Implementor cần cung cấp ranh giới giao dịch hoặc thao tác tổng hợp có ngữ nghĩa phù hợp.
- **Khả năng thử lại:** nếu có thể gửi lại lời gọi sau lỗi, cần xác định thao tác nào idempotent và cách tránh tạo dữ liệu trùng lặp.

Giữ quy tắc nghiệp vụ và thứ tự phối hợp ở RefinedAbstraction. Concrete Implementor chịu trách nhiệm thực thi giao thức backend, quản lý tài nguyên và đáp ứng quy tắc lỗi của hợp đồng. Không giả định rằng nhiều lời gọi interface liên tiếp tự tạo thành một giao dịch.

## Mở rộng hai chiều độc lập

Khi thêm một loại biểu tượng mới, chẳng hạn `InfoIcon`, ta tạo một RefinedAbstraction và phối hợp những thao tác đã có. `SvgBackend` và `CommandBackend` không cần thay đổi nếu hợp đồng hiện tại đã đủ.

Khi thêm backend mới, chẳng hạn `PdfVectorBackend`, ta tạo một Concrete Implementor cho các thao tác `DrawingBackend`. Các lớp `SuccessIcon` và `WarningIcon` có thể sử dụng backend đó mà không cần sửa logic phối hợp.

| Thay đổi | Thành phần thường cần bổ sung hoặc sửa |
|---|---|
| Thêm một loại biểu tượng | Một RefinedAbstraction mới |
| Thêm một backend hỗ trợ đủ các thao tác hiện tại | Một Concrete Implementor mới |
| Thêm thao tác nền tảng thật sự cần cho nhiều biến thể | Implementor và các Concrete Implementor; rà soát các RefinedAbstraction cần dùng thao tác đó |
| Thay đổi thứ tự hoặc quy tắc tạo biểu tượng | RefinedAbstraction liên quan |
| Thay đổi cách biểu diễn SVG | `SvgBackend` |

Việc mở rộng Implementor có thể ảnh hưởng đến tất cả Concrete Implementor vì chúng phải đáp ứng hợp đồng mới. Do đó, chỉ thêm thao tác khi có nhu cầu chung thực sự. Nếu một thao tác chỉ phù hợp với một nhóm backend, hãy cân nhắc capability hoặc hợp đồng chuyên biệt thay vì làm phình interface chung.

## Những dấu hiệu thiết kế cần xem lại

**RefinedAbstraction quá mỏng:** Nếu mỗi lớp con chỉ gọi đúng một thao tác tương ứng một-một và không có logic nghiệp vụ riêng, hãy cân nhắc xem có cần hệ phân cấp abstraction đó hay không. Một Abstraction đơn giản có thể đã đủ.

**RefinedAbstraction biết backend cụ thể:** Nếu lớp con kiểm tra `instanceof SvgBackend` hoặc tạo chuỗi SVG trực tiếp, ranh giới Bridge đã bị phá vỡ. Chuyển phần chuyển đổi định dạng về Concrete Implementor.

**Implementor chứa logic nghiệp vụ:** Nếu `DrawingBackend` có phương thức như `drawSuccessIcon()` và `drawWarningIcon()`, mỗi backend có thể phải lặp lại cấu trúc của từng biểu tượng. Đưa quy tắc kết hợp đó về RefinedAbstraction và giữ hợp đồng ở mức hình cơ bản.

**Hợp đồng có quá nhiều thao tác:** Nếu nhiều thao tác chỉ được một biến thể sử dụng, hãy kiểm tra xem có thể tách capability hoặc thu gọn interface mà vẫn giữ đủ khả năng phối hợp hay không.

**Thứ tự gọi không có quy tắc rõ ràng:** Nếu backend yêu cầu một chuỗi gọi đặc biệt nhưng hợp đồng không mô tả, các RefinedAbstraction có thể dùng sai thứ tự. Khi thứ tự là một phần bắt buộc của giao thức, hãy đóng gói chuỗi đó thành một thao tác có ngữ nghĩa phù hợp hoặc ghi rõ hợp đồng trạng thái.

## Kiểm thử logic phối hợp và kiểm thử backend

Nên tách kiểm thử theo trách nhiệm:

1. **Kiểm thử RefinedAbstraction:** dùng một fake `DrawingBackend` ghi nhận các lời gọi. Với `SuccessIcon`, xác minh có một lần vẽ vòng tròn và hai lần vẽ đường thẳng với tham số đúng.
2. **Kiểm thử Concrete Implementor:** kiểm tra `SvgBackend` tạo đúng phần tử SVG và `CommandBackend` tạo đúng lệnh theo hợp đồng.
3. **Kiểm thử kết hợp:** ghép từng RefinedAbstraction với các backend được hỗ trợ để xác minh cùng một hành vi nghiệp vụ có thể chạy qua nhiều cách triển khai.

Fake backend đặc biệt hữu ích vì nó cho phép kiểm tra thứ tự và tham số mà không cần phân tích chuỗi đầu ra của một backend thật. Ví dụ, fake có thể lưu các bản ghi `CircleCall` và `LineCall` trong danh sách; bài kiểm thử chỉ cần so sánh danh sách đó với chuỗi thao tác mong đợi.

Khi thêm một backend mới, có thể chạy lại cùng bộ kiểm thử kết hợp. Khi thêm một RefinedAbstraction mới, kiểm tra nó với fake trước để xác minh logic phối hợp, sau đó kiểm tra trên từng backend tương thích.

## Ghi nhớ

RefinedAbstraction biến các thao tác triển khai nền tảng thành hành vi có ý nghĩa cho client bằng cách quyết định thao tác nào cần gọi, tham số và thứ tự gọi. Abstraction giữ API công khai ổn định và chuyển tiếp qua Implementor bằng composition. Concrete Implementor chỉ chịu trách nhiệm thực hiện từng thao tác theo công nghệ cụ thể. Ranh giới rõ ràng này cho phép mở rộng biến thể nghiệp vụ và thay backend độc lập, đồng thời giữ logic phối hợp ở đúng nơi.
