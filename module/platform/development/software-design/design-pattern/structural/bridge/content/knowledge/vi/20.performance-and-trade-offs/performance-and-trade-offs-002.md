# Chọn độ hạt thao tác để tránh quá nhiều lời gọi qua ranh giới backend

Trong mẫu thiết kế **Bridge**, abstraction gọi implementor qua một hợp đồng ổn định. Cách tách này giúp hai chiều biến thể độc lập, nhưng mỗi lần gọi qua implementor vẫn có chi phí. Nếu backend nằm trong cùng tiến trình, chi phí có thể chỉ là một lời gọi phương thức và một lần chuyển dữ liệu. Nếu backend chạy qua mạng, tiến trình khác, thiết bị hoặc native boundary, mỗi lần gọi có thể kéo theo round trip, tuần tự hóa dữ liệu, chuyển ngữ cảnh và đồng bộ.

Vì vậy, thiết kế implementor contract cần chọn **độ hạt thao tác** phù hợp. Một giao diện quá chi tiết có thể khiến abstraction phát sinh hàng trăm lời gọi nhỏ cho một công việc. Một giao diện quá thô có thể làm mất khả năng kiểm soát, tăng kích thước payload hoặc buộc backend thực hiện những công việc không liên quan.

Bài học này dùng ứng dụng vẽ hình để phân tích cách gom thao tác qua ranh giới backend, cách giữ hợp đồng Bridge rõ ràng, và các đánh đổi về độ trễ, bộ nhớ, lỗi từng phần, thứ tự và tính nhất quán.

## 1. Độ hạt của một thao tác là gì?

Độ hạt mô tả lượng công việc được biểu diễn bởi một lời gọi qua ranh giới. Có thể hình dung ba mức:

- **Rất nhỏ (fine-grained):** mỗi thao tác nguyên thủy tạo một lời gọi, ví dụ đặt màu, di chuyển bút, vẽ một đoạn thẳng, ghi một nhãn.
- **Theo nhóm (batched):** một lời gọi mang theo một nhóm lệnh có liên quan, ví dụ vẽ toàn bộ các hình trong một trang.
- **Theo use case (coarse-grained):** một lời gọi biểu diễn một công việc cấp cao có ý nghĩa, ví dụ dựng một bản xem trước hoặc xuất một tài liệu.

Trong Bridge, abstraction nên nói theo ngôn ngữ của client, còn implementor thực hiện công việc theo backend cụ thể. Điều đó không có nghĩa mỗi chi tiết nhỏ đều phải là một phương thức riêng trên implementor contract. Hãy chọn ranh giới lời gọi dựa trên đơn vị công việc có ý nghĩa và chi phí đi qua backend.

## 2. Vì sao nhiều lời gọi nhỏ có thể làm chậm hệ thống?

Giả sử một trang có 500 hình. Renderer cung cấp API chi tiết như:

~~~java
renderer.beginPage();
renderer.setColor(color);
renderer.drawCircle(x, y, radius);
renderer.drawLabel(text, x, y);
renderer.endPage();
~~~

Nếu mỗi hình cần ba lời gọi và backend ở xa, một trang có thể tạo khoảng 1.500 round trip cho phần hình học và nhãn, chưa tính thao tác mở/đóng trang. Chi phí không chỉ nằm ở việc vẽ; nó còn đến từ truyền thông điệp, mã hóa dữ liệu, xác thực, lập lịch và chờ phản hồi.

Một mô hình ước lượng đơn giản:

\[
T_{\text{fine}} \approx N \times L + \sum_{i=1}^{N} P_i
\]

Trong đó:

- \(N\) là số lần gọi qua ranh giới.
- \(L\) là độ trễ trung bình cho mỗi lần gọi.
- \(P_i\) là thời gian xử lý công việc của lần gọi thứ \(i\).

Nếu gom thành \(K\) lô, chi phí có thể gần với:

\[
T_{\text{batch}} \approx K \times L + S(N) + P(N)
\]

Trong đó \(S(N)\) là chi phí đóng gói/giải mã dữ liệu và \(P(N)\) là thời gian backend xử lý cả nhóm. Với \(K\) nhỏ hơn nhiều so với \(N\), batching có thể giảm đáng kể chi phí round trip.

Đây chỉ là mô hình để suy nghĩ, không phải công thức dự báo chính xác. Khi backend chạy cùng tiến trình và lời gọi rất rẻ, chi phí tuần tự hóa hoặc tạo danh sách lệnh có thể lớn hơn phần tiết kiệm. Hãy đo trước khi tối ưu.

## 3. Dấu hiệu của một Bridge có giao diện quá chatty

Một implementor contract có thể đang quá chatty (quá nhiều lời gọi nhỏ) nếu:

- Một thao tác cấp cao của abstraction phải gọi nhiều phương thức implementor theo một trình tự cố định.
- Mỗi phần tử trong danh sách làm phát sinh một hoặc nhiều round trip riêng.
- Client phải gọi begin, lặp qua nhiều lệnh append, rồi gọi commit cho một công việc đơn giản.
- Thời gian chờ mạng lớn hơn đáng kể thời gian backend thực sự xử lý.
- Log hoặc trace cho thấy một request nghiệp vụ tạo ra hàng trăm request con.
- Thay backend cục bộ bằng backend từ xa làm hiệu năng giảm mạnh dù khối lượng tính toán không đổi.

Ví dụ, Scene.draw() gọi renderer.setColor() rồi renderer.drawCircle() cho từng hình. Nếu mỗi lời gọi là một request HTTP, một trang nhiều hình sẽ tạo ra lưu lượng và độ trễ lớn. Nếu tất cả lệnh được thực hiện trong một renderer cùng tiến trình, thiết kế đó có thể vẫn hợp lý.

Không kết luận giao diện chatty chỉ từ số phương thức. Hãy xác định **ranh giới thực tế** mà mỗi phương thức đi qua. Mười lời gọi nội bộ trong cùng một đối tượng không tương đương mười round trip mạng.

## 4. Thiết kế hợp đồng theo nhóm công việc có ý nghĩa

Thay vì buộc abstraction gọi từng lệnh nguyên thủy qua backend, có thể định nghĩa implementor contract nhận một request mô tả toàn bộ công việc:

~~~java
interface Renderer {
    RenderResult render(RenderRequest request);
}
~~~

RenderRequest chứa thông tin tài liệu và một danh sách lệnh hình học. Renderer có thể xử lý danh sách đó trong cùng tiến trình, gửi một request tới dịch vụ từ xa hoặc chuyển tiếp cho một engine native. Abstraction chỉ gọi một thao tác cấp cao.

Hợp đồng cần làm rõ:

- Các lệnh có được xử lý theo đúng thứ tự đầu vào không?
- Một lệnh lỗi có làm hủy cả nhóm không?
- Kết quả có báo trạng thái riêng cho từng lệnh không?
- Có giới hạn số lệnh hoặc kích thước payload không?
- Một request có thể được retry bằng cùng mã định danh không?
- Backend có giữ trạng thái giữa các request hay mỗi request là độc lập?

Một request lớn không tự động tốt hơn. Mục tiêu là chọn một **đơn vị công việc vừa đủ lớn để giảm chi phí ranh giới, vừa đủ nhỏ để kiểm soát tài nguyên và lỗi**.

## 5. Ví dụ Bridge: Scene ủy quyền một request chứa nhiều hình

Trong ví dụ, **Scene** là abstraction. **PreviewScene** và **PrintScene** là refined abstraction với mục đích hiển thị khác nhau. **Renderer** là implementor contract. **SvgRenderer** và **PdfRenderer** là concrete implementor.

Các hình được chuyển thành **DrawCommand** bất biến. Scene gom lệnh vào một **RenderRequest** rồi gọi renderer đúng một lần. Renderer có thể xử lý toàn bộ danh sách nội bộ.

~~~mermaid
classDiagram
    class Scene {
        <<Abstraction>>
        #Renderer renderer
        +render(commands) RenderResult
    }
    class PreviewScene
    class PrintScene
    class Renderer {
        <<Implementor>>
        +render(request) RenderResult
    }
    class SvgRenderer
    class PdfRenderer
    class RenderRequest {
        +title
        +commands
    }
    class DrawCommand {
        +kind
        +x
        +y
        +width
        +height
        +color
    }

    Scene <|-- PreviewScene
    Scene <|-- PrintScene
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Scene --> Renderer : Bridge composition
    Scene ..> RenderRequest : builds
    RenderRequest o-- DrawCommand
~~~

Mối nối Bridge vẫn là **Scene → Renderer**. Việc gom các lệnh thành request chỉ thay đổi độ hạt của implementor contract; nó không làm mất hai chiều biến thể.

### Mã Java minh họa

Đoạn mã dùng Java 11 trở lên. Renderer trả về chuỗi để ví dụ có thể chạy mà không cần thư viện đồ họa. SvgRenderer và PdfRenderer xử lý cả danh sách trong một lần gọi phương thức.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeBatchRenderingDemo {
    enum CommandKind {
        CIRCLE,
        RECTANGLE
    }

    // Dữ liệu hình học bất biến, không phụ thuộc backend.
    static final class DrawCommand {
        final CommandKind kind;
        final double x;
        final double y;
        final double width;
        final double height;
        final String color;

        private DrawCommand(
                CommandKind kind, double x, double y,
                double width, double height, String color) {
            this.kind = Objects.requireNonNull(kind, "kind");
            this.x = x;
            this.y = y;
            this.width = width;
            this.height = height;
            this.color = Objects.requireNonNull(color, "color");
        }

        static DrawCommand circle(
                double centerX, double centerY, double radius, String color) {
            if (radius <= 0) {
                throw new IllegalArgumentException("radius must be positive");
            }
            return new DrawCommand(
                    CommandKind.CIRCLE, centerX, centerY,
                    radius, radius, color);
        }

        static DrawCommand rectangle(
                double x, double y, double width, double height, String color) {
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException("size must be positive");
            }
            return new DrawCommand(
                    CommandKind.RECTANGLE, x, y, width, height, color);
        }
    }

    static final class RenderRequest {
        final String title;
        final List<DrawCommand> commands;

        RenderRequest(String title, List<DrawCommand> commands) {
            this.title = Objects.requireNonNull(title, "title");
            this.commands = Collections.unmodifiableList(
                    new ArrayList<>(commands));
        }
    }

    static final class RenderResult {
        final String output;
        final int renderedCommands;

        RenderResult(String output, int renderedCommands) {
            this.output = output;
            this.renderedCommands = renderedCommands;
        }
    }

    // Implementor contract: một lời gọi xử lý một request có ý nghĩa.
    interface Renderer {
        RenderResult render(RenderRequest request);
    }

    // Concrete Implementor: xử lý toàn bộ request thành SVG.
    static final class SvgRenderer implements Renderer {
        @Override
        public RenderResult render(RenderRequest request) {
            StringBuilder output = new StringBuilder();
            output.append("<svg>");
            for (DrawCommand command : request.commands) {
                if (command.kind == CommandKind.CIRCLE) {
                    output.append("<circle cx=\"").append(command.x)
                            .append("\" cy=\"").append(command.y)
                            .append("\" r=\"").append(command.width)
                            .append("\" fill=\"").append(command.color)
                            .append("\"/>");
                } else {
                    output.append("<rect x=\"").append(command.x)
                            .append("\" y=\"").append(command.y)
                            .append("\" width=\"").append(command.width)
                            .append("\" height=\"").append(command.height)
                            .append("\" fill=\"").append(command.color)
                            .append("\"/>");
                }
            }
            output.append("</svg>");
            return new RenderResult(output.toString(), request.commands.size());
        }
    }

    // Concrete Implementor: cùng request, cách biểu diễn khác.
    static final class PdfRenderer implements Renderer {
        @Override
        public RenderResult render(RenderRequest request) {
            StringBuilder output = new StringBuilder();
            output.append("PDF-DOCUMENT:").append(request.title).append("\n");
            for (DrawCommand command : request.commands) {
                if (command.kind == CommandKind.CIRCLE) {
                    output.append("DRAW-CIRCLE ")
                            .append(command.x).append(",")
                            .append(command.y).append(",")
                            .append(command.width).append(" ")
                            .append(command.color).append("\n");
                } else {
                    output.append("DRAW-RECT ")
                            .append(command.x).append(",")
                            .append(command.y).append(",")
                            .append(command.width).append(",")
                            .append(command.height).append(" ")
                            .append(command.color).append("\n");
                }
            }
            return new RenderResult(output.toString(), request.commands.size());
        }
    }

    // Abstraction: gom nội dung thành một request rồi ủy quyền.
    abstract static class Scene {
        protected final Renderer renderer;

        Scene(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract String title();

        public final RenderResult render(List<DrawCommand> commands) {
            RenderRequest request = new RenderRequest(title(), commands);
            return renderer.render(request);
        }
    }

    static final class PreviewScene extends Scene {
        PreviewScene(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Preview";
        }
    }

    static final class PrintScene extends Scene {
        PrintScene(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Print";
        }
    }

    public static void main(String[] args) {
        List<DrawCommand> page = new ArrayList<>();
        page.add(DrawCommand.circle(40, 50, 18, "#336699"));
        page.add(DrawCommand.rectangle(90, 30, 120, 70, "#CC6633"));
        page.add(DrawCommand.circle(260, 100, 24, "#228855"));

        Scene preview = new PreviewScene(new SvgRenderer());
        Scene print = new PrintScene(new PdfRenderer());

        RenderResult svgResult = preview.render(page);
        RenderResult pdfResult = print.render(page);

        System.out.println("SVG commands: " + svgResult.renderedCommands);
        System.out.println(svgResult.output);
        System.out.println("PDF commands: " + pdfResult.renderedCommands);
        System.out.println(pdfResult.output);
    }
}
~~~

Scene.render() tạo một request và gọi renderer.render() đúng một lần cho cả trang. Khi backend là dịch vụ từ xa, renderer có thể chuyển toàn bộ request thành một thông điệp. Khi backend ở cùng tiến trình, renderer chỉ duyệt danh sách lệnh trong bộ nhớ. Cùng một abstraction có thể dùng SVG hoặc PDF mà không cần biết cách từng backend xử lý danh sách.

## 6. So sánh lời gọi từng phần tử với batch

Giả sử có 500 hình, mỗi hình cần một lệnh vẽ và một lệnh ghi nhãn. Với API fine-grained, có thể có khoảng 1.000 lời gọi qua backend, cộng các thao tác quản lý trang. Với API batch, có thể gom toàn bộ thành một request, hoặc chia thành các nhóm có kích thước giới hạn.

| Tiêu chí | Fine-grained | Batch/coarse-grained |
|---|---|---|
| Số lần qua ranh giới | Nhiều | Ít hơn |
| Độ trễ tổng | Dễ tăng theo số lệnh | Có thể giảm round trip |
| Payload mỗi lần | Nhỏ | Lớn hơn |
| Bộ nhớ tạm | Thường thấp | Có thể cao do giữ danh sách lệnh |
| Xử lý lỗi | Dễ xác định lệnh vừa thất bại | Cần quy định lỗi từng phần hoặc toàn bộ |
| Phản hồi tiến độ | Có thể nhận sau từng thao tác | Có thể phải chờ cả batch |
| Tính linh hoạt | Có thể thay đổi ngay giữa các thao tác | Cần xác định ranh giới batch |
| Phù hợp | Backend cục bộ, thao tác tương tác nhỏ | Backend từ xa hoặc công việc có nhiều phần tử liên quan |

Không có lựa chọn luôn tốt hơn. Với thao tác kéo thả cần phản hồi tức thời, một lệnh nhỏ có thể phù hợp. Với xuất tài liệu hàng trăm hình, gửi từng lệnh qua mạng thường lãng phí.

## 7. Chọn kích thước batch thay vì gom tất cả

Gom toàn bộ dữ liệu vào một request có thể tạo payload quá lớn. Một batch lớn cũng có thể giữ bộ nhớ lâu, làm tăng thời gian trước khi có kết quả đầu tiên và khiến một lỗi ảnh hưởng đến nhiều phần tử.

Nếu có \(N\) lệnh và giới hạn mỗi batch là \(B\), số lần gọi tối thiểu là:

\[
K = \left\lceil \frac{N}{B} \right\rceil
\]

Ví dụ, với 1.000 lệnh và giới hạn 100 lệnh mỗi batch, backend nhận 10 request. Kích thước 100 chỉ là ví dụ; giá trị phù hợp phải dựa trên giới hạn payload, bộ nhớ, độ trễ và thời gian xử lý của backend.

Một cách chọn batch size:

1. Đo độ trễ cố định của một lần gọi backend.
2. Đo kích thước trung bình của một lệnh sau tuần tự hóa.
3. Xác định giới hạn payload và thời gian xử lý của backend.
4. Thử các kích thước batch khác nhau với dữ liệu gần thực tế.
5. Chọn kích thước cân bằng giữa số round trip, bộ nhớ và thời gian phản hồi.
6. Giữ giới hạn cứng để một request bất thường không tạo payload quá lớn.

Nếu dữ liệu được tạo liên tục, có thể dùng batch theo cả **số lượng** và **thời gian**: gửi khi đủ số lệnh hoặc khi hết một khoảng chờ ngắn. Cách này cân bằng thông lượng với độ trễ. Với tác vụ tương tác cần phản hồi ngay, không nên chờ đủ batch nếu điều đó làm người dùng cảm nhận được độ trễ.

## 8. Batch cần định nghĩa rõ lỗi từng phần

Một batch gồm 100 lệnh có thể thành công 97 lệnh và thất bại 3 lệnh. Hợp đồng cần nói rõ kết quả có ý nghĩa gì.

Hai mô hình thường gặp:

| Mô hình | Ngữ nghĩa | Phù hợp khi |
|---|---|---|
| **All-or-nothing** | Hoặc toàn bộ batch thành công, hoặc toàn bộ được xem là thất bại; backend cần hỗ trợ rollback/transaction thực sự | Các thao tác có quan hệ nguyên tử và backend hỗ trợ giao dịch |
| **Partial success** | Mỗi lệnh có trạng thái riêng; phần thành công không bị coi là thất bại chỉ vì lệnh khác lỗi | Các phần tử độc lập, có thể thử lại riêng |

Không nên tuyên bố batch là atomic nếu backend chỉ xử lý tuần tự và không có khả năng rollback. Nếu một tài liệu được ghi dở rồi lỗi ở lệnh cuối, cần biết backend giữ lại dữ liệu dở dang, hủy toàn bộ hay trả một kết quả một phần.

Với partial success, RenderResult có thể chứa danh sách kết quả theo commandId, bao gồm thành công, lỗi và thông tin có thể thử lại. Khi đó client có thể xử lý riêng phần thất bại thay vì gửi lại toàn bộ batch.

## 9. Retry batch và tính idempotent

Batch làm giảm số round trip nhưng có thể khiến retry phức tạp hơn. Nếu backend đã xử lý một phần batch rồi mất phản hồi, gửi lại toàn bộ có thể lặp các tác dụng phụ của phần đã thành công.

Để xử lý:

- Gắn mã định danh ổn định cho batch hoặc từng lệnh.
- Quy định backend lưu trạng thái xử lý theo mã đó nếu cần deduplication.
- Nếu backend hỗ trợ partial success, chỉ gửi lại các lệnh chưa hoàn tất.
- Nếu backend không hỗ trợ idempotency hoặc tra cứu kết quả, hãy coi timeout sau khi gửi là kết quả chưa xác định.
- Không tạo mã mới cho cùng một thao tác logic khi retry.

Trong ứng dụng vẽ, lặp lại một lệnh tạo hình trong một tài liệu mới có thể tạo hình trùng. Nếu thao tác là ghi vào tài liệu đang tồn tại, cần phân biệt lệnh đặt trạng thái tài liệu bằng nội dung này với lệnh thêm một hình mới vào tài liệu. Hai lệnh có ngữ nghĩa lặp khác nhau.

## 10. Giữ thứ tự và ngữ nghĩa giữa các lệnh

Gom lệnh vào một request không được làm thay đổi ý nghĩa thứ tự. Ví dụ:

1. Đặt màu nền.
2. Vẽ hình chữ nhật nền.
3. Vẽ hình tròn ở phía trước.
4. Ghi nhãn lên trên cùng.

Nếu backend xử lý song song mà không giữ thứ tự, hình có thể bị che hoặc nhãn nằm dưới hình. Hợp đồng cần xác định:

- Thứ tự đầu vào có được giữ không?
- Những lệnh nào độc lập và có thể xử lý song song?
- Có nhóm phụ thuộc hoặc lớp z-index không?
- Kết quả có được sắp xếp theo thứ tự lệnh ban đầu không?

Chỉ cho phép song song hóa khi các lệnh độc lập hoặc backend có thể bảo toàn kết quả tương đương. Đừng để chi tiết tối ưu của một renderer làm thay đổi ngữ nghĩa mà abstraction cam kết.

## 11. Không biến implementor contract thành một API quá tổng quát

Một cách phản ứng với giao diện chatty là tạo một phương thức như:

~~~java
renderer.execute(String script);
~~~

Phương thức này có thể giảm số lời gọi nhưng làm hợp đồng quá mơ hồ. Client phải biết ngôn ngữ script của backend, hoặc backend phải nhận một ngôn ngữ quá lớn để diễn đạt mọi thứ. Khi đó, abstraction lại phụ thuộc vào chi tiết triển khai.

Hãy chọn một request có cấu trúc và ngữ nghĩa rõ ràng:

- Có kiểu dữ liệu xác định cho lệnh.
- Có trường bắt buộc và quy tắc kiểm tra.
- Có giới hạn kích thước.
- Có ngữ nghĩa thứ tự và lỗi.
- Không chứa tên lớp hoặc kiểu riêng của concrete renderer.

Một hợp đồng tốt vừa giảm số lần gọi vừa giữ được tính trừu tượng. Nó nên diễn đạt công việc mà abstraction cần, không phải mã lệnh nội bộ của một backend cụ thể.

## 12. Đo lường trước và sau khi thay đổi độ hạt

Đừng đánh giá thành công chỉ bằng việc số lần gọi giảm. Cần đo cả thời gian, tài nguyên và tỷ lệ lỗi:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Số lần gọi backend trên một thao tác | Batching có thực sự giảm round trip không? |
| p50, p95, p99 latency | Người dùng và các request chậm nhất có được cải thiện không? |
| Thời gian xử lý bên trong backend | Chi phí được giảm hay chỉ chuyển sang backend? |
| Payload trung bình và lớn nhất | Batch có tạo thông điệp quá lớn không? |
| Bộ nhớ đỉnh | Danh sách lệnh có làm tăng bộ nhớ tạm đáng kể không? |
| Tỷ lệ timeout và lỗi từng phần | Batch có làm việc phục hồi lỗi khó hơn không? |
| Thông lượng | Số tài liệu hoặc lệnh xử lý mỗi giây có tăng không? |
| Thời gian chờ trước khi gửi batch | Có làm tăng độ trễ cảm nhận của người dùng không? |

So sánh trên cùng dữ liệu, cùng backend và cùng điều kiện tải. Nếu có thể, dùng tracing để ghi lại một thao tác cấp cao và số request con phát sinh. Kết quả cần phân biệt độ trễ do mạng, thời gian tuần tự hóa và thời gian xử lý thực tế.

## 13. Các lỗi thiết kế thường gặp

- **Một lệnh cho mỗi phần tử qua mạng.** Tạo quá nhiều round trip cho một công việc có thể gom nhóm.
- **Gom mọi thứ vào một batch không giới hạn.** Payload lớn có thể vượt giới hạn backend hoặc làm cạn bộ nhớ.
- **Không xác định partial success.** Client không biết phần nào đã được xử lý và không thể retry an toàn.
- **Cho rằng batch là transaction.** Một request chứa nhiều lệnh không tự tạo tính nguyên tử.
- **Retry toàn bộ batch sau timeout.** Có thể lặp tác dụng phụ của phần đã hoàn thành.
- **Làm mất thứ tự lệnh.** Kết quả hiển thị có thể thay đổi dù dữ liệu đầu vào giống nhau.
- **Đưa kiểu backend cụ thể vào request.** Hợp đồng implementor không còn độc lập với công nghệ.
- **Tối ưu khi chưa đo.** Nếu backend ở cùng tiến trình, chi phí gom và sao chép dữ liệu có thể lớn hơn lợi ích.
- **Tạo một phương thức script tùy ý.** Giảm số lời gọi nhưng chuyển chi tiết triển khai sang client.

## 14. Quy trình chọn độ hạt cho một Bridge

Khi thiết kế hoặc refactor implementor contract, hãy đi theo trình tự:

1. **Xác định ranh giới thật.** Lời gọi qua mạng, process, thiết bị hay chỉ là lời gọi trong cùng tiến trình?
2. **Đếm lời gọi trên một use case.** Một thao tác nghiệp vụ tạo ra bao nhiêu lần gọi backend?
3. **Đo chi phí cố định và chi phí xử lý.** Tách độ trễ round trip khỏi thời gian backend làm việc.
4. **Tìm nhóm thao tác có cùng vòng đời.** Những lệnh nào thường được gửi cùng nhau và có thể biểu diễn thành một request?
5. **Định nghĩa ngữ nghĩa batch.** Quy định thứ tự, giới hạn, kết quả từng phần, lỗi và retry.
6. **Giữ hợp đồng trung lập.** Không để abstraction biết định dạng request riêng của backend.
7. **Thử kích thước batch khác nhau.** Đo độ trễ, thông lượng, bộ nhớ và tỷ lệ lỗi.
8. **Kiểm tra các implementor khác.** Bảo đảm SVG, PDF hoặc backend mới cùng thực hiện hợp đồng và giữ ngữ nghĩa.

Nếu chỉ có một backend cục bộ và thao tác nhỏ, giao diện chi tiết có thể là lựa chọn tốt. Nếu có backend từ xa hoặc native boundary và use case gồm nhiều phần tử, một thao tác batch thường đáng cân nhắc.

## 15. Tự kiểm tra

**Tình huống A:** Một Scene có 300 hình. Mỗi hình tạo một request HTTP riêng tới Renderer. Dấu hiệu hiệu năng nào cần kiểm tra đầu tiên?

**Gợi ý:** Đếm số round trip trên một thao tác render và đo p95 latency. So sánh với thời gian xử lý thực tế ở backend để xác định chi phí cố định có đang chiếm ưu thế.

**Tình huống B:** Backend cục bộ xử lý các lệnh trong cùng tiến trình. Chuyển từ các phương thức nhỏ sang một request lớn có chắc chắn nhanh hơn không?

**Gợi ý:** Không. Chi phí gom danh sách, sao chép và tuần tự hóa nội bộ có thể lớn hơn chi phí gọi phương thức. Hãy benchmark với khối lượng thực tế.

**Tình huống C:** Batch 100 lệnh trả về 96 thành công và 4 lỗi. Client cần gửi lại phần nào?

**Gợi ý:** Nếu hợp đồng hỗ trợ partial success và kết quả có định danh từng lệnh, chỉ gửi lại phần lỗi có thể phục hồi. Cần giữ key ổn định và xác minh backend không lặp tác dụng phụ.

**Tình huống D:** Một batch gồm lệnh vẽ nền và lệnh vẽ nhãn. Backend xử lý song song và nhãn xuất hiện phía sau nền. Vấn đề thuộc phần nào?

**Gợi ý:** Hợp đồng batch chưa giữ ngữ nghĩa thứ tự hoặc phụ thuộc giữa các lệnh. Phải quy định thứ tự và chỉ song song hóa các lệnh độc lập.

**Tình huống E:** Nhóm muốn thay API drawCircle() bằng execute(String script) để chỉ còn một lời gọi. Vì sao đây chưa chắc là thiết kế tốt?

**Gợi ý:** Script có thể làm lộ ngôn ngữ và chi tiết của backend lên abstraction. Hãy dùng request có cấu trúc, kiểu dữ liệu rõ ràng và ngữ nghĩa ổn định.

Khi chọn độ hạt trong Bridge, hãy bắt đầu từ chi phí thật của ranh giới backend và đơn vị công việc có ý nghĩa. Gom các thao tác thường đi cùng nhau thành request có cấu trúc, giới hạn kích thước và định nghĩa rõ thứ tự, lỗi, retry. Mục tiêu là giảm những round trip không cần thiết mà vẫn giữ implementor contract đủ rõ để thay backend mà không thay abstraction.
