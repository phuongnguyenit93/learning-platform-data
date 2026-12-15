# Đổi tên, tách hàm và di chuyển trách nhiệm bằng các bước nhỏ

Trong chương **Tái cấu trúc** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, refactoring là thay đổi cấu trúc bên trong của mã mà vẫn giữ nguyên hành vi quan sát được. Đổi tên, tách hàm và di chuyển trách nhiệm là những thao tác thường dùng để làm mã dễ đọc, dễ kiểm tra và dễ mở rộng. Trong Test-Driven Development (TDD), bộ kiểm thử đang xanh cung cấp bằng chứng để thực hiện các thay đổi này an toàn.

Một lần tái cấu trúc nên có phạm vi nhỏ và mục tiêu rõ ràng. Hãy thay đổi một cấu trúc, chạy lại kiểm thử, xem kết quả rồi mới chuyển sang thay đổi tiếp theo. Nếu vừa thay đổi cấu trúc vừa bổ sung quy tắc nghiệp vụ, khi kiểm thử thất bại sẽ khó xác định nguyên nhân nằm ở hành vi mới hay ở refactoring.

## Tái cấu trúc bắt đầu từ hành vi đã được xác nhận

Trước khi chỉnh sửa, cần biết mã hiện tại phải tiếp tục làm gì. Hãy đọc các kiểm thử liên quan và xác định hợp đồng quan sát được: đầu vào, kết quả trả về, trạng thái được cập nhật, ngoại lệ và tương tác bên ngoài có ý nghĩa.

Ví dụ, một dịch vụ tạo nội dung biên nhận đơn hàng. Với đơn hàng có mã A-17 và một dòng sản phẩm Notebook số lượng 2, kết quả phải là:

~~~text
Order A-17
Notebook x 2
~~~

Một kiểm thử JUnit 5 có thể xác nhận chính xác nội dung đó:

~~~java
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {
    @Test
    void createsReceiptWithOrderHeaderAndLines() {
        Order order = new Order(
            "A-17",
            List.of(new OrderLine("Notebook", 2))
        );
        OrderService service = new OrderService();

        assertEquals(
            "Order A-17\nNotebook x 2\n",
            service.createReceipt(order)
        );
    }
}
~~~

Trong ví dụ, mô hình dữ liệu có thể được khai báo bằng Java record:

~~~java
import java.util.List;

record Order(String id, List<OrderLine> lines) {}

record OrderLine(String name, int quantity) {}
~~~

Giả sử phần cài đặt ban đầu đặt toàn bộ logic định dạng trong OrderService:

~~~java
final class OrderService {
    String createReceipt(Order order) {
        StringBuilder text = new StringBuilder();
        text.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            text.append(line.name())
                .append(" x ")
                .append(line.quantity())
                .append('\n');
        }

        return text.toString();
    }
}
~~~

Kiểm thử mô tả hành vi cần giữ lại. Trước khi refactor, hãy chạy các kiểm thử liên quan và xác nhận chúng đang xanh. Nếu chưa có kiểm thử cho đầu ra quan trọng, hãy bổ sung kiểm thử đặc trưng (characterization test) để ghi lại hành vi hiện tại đã được xác nhận.

## Đổi tên để diễn đạt đúng ý nghĩa

Tên biến, phương thức và lớp là một phần quan trọng của thiết kế. Tên chung chung như result, data, process hoặc doWork khiến người đọc phải lần theo nhiều dòng mã mới hiểu được vai trò. Đổi tên giúp ý nghĩa xuất hiện ngay tại nơi sử dụng.

Trong ví dụ, biến text chứa nội dung biên nhận. Đổi tên thành receiptText:

~~~java
StringBuilder receiptText = new StringBuilder();
receiptText.append("Order ").append(order.id()).append('\n');
~~~

Việc đổi tên không thay đổi dữ liệu hoặc kết quả. Nó chỉ làm rõ ý nghĩa của đối tượng. Tên mới nên mô tả vai trò trong ngữ cảnh hiện tại, đủ ngắn để đọc dễ dàng và đủ cụ thể để tránh nhầm lẫn.

### Thực hiện Rename an toàn

Trong IDE, hãy dùng thao tác Rename Symbol hoặc Refactor → Rename thay vì tìm và thay thế văn bản trên toàn dự án. Công cụ refactoring có thể nhận biết tham chiếu đến đúng biến, phương thức hoặc lớp, từ đó cập nhật các vị trí sử dụng liên quan.

Một quy trình phù hợp:

1. Đặt con trỏ tại tên cần đổi.
2. Chọn Rename từ menu Refactor hoặc phím tắt của IDE.
3. Nhập tên mới có ý nghĩa.
4. Xem trước các vị trí sẽ thay đổi nếu IDE hỗ trợ.
5. Xác nhận thay đổi và chạy lại kiểm thử.

Nếu đổi tên một phương thức công khai, hãy xem xét tất cả caller, module khác và hợp đồng API. Một tên mới có thể làm mã nội bộ rõ hơn nhưng cũng có thể phá vỡ tương thích với thành phần đang sử dụng. Với API đã được công bố, có thể cần giữ phương thức cũ như một lớp tương thích hoặc lên kế hoạch thay đổi phiên bản.

Không đổi tên chỉ để làm tên dài hơn. Hãy chọn tên giúp người đọc hiểu trách nhiệm mà không cần giải thích thêm.

## Tách hàm khi một đoạn mã có ý nghĩa riêng

Một phương thức nên có một mục đích dễ mô tả. Nếu một đoạn xử lý có thể được diễn đạt bằng một tên có ý nghĩa và có đầu vào, đầu ra rõ ràng, đó có thể là ứng viên để Extract Method.

Trong OrderService, vòng lặp định dạng từng dòng đơn hàng là một bước có ý nghĩa riêng. Ta có thể tách thành phương thức appendOrderLine:

~~~java
final class OrderService {
    String createReceipt(Order order) {
        StringBuilder receiptText = new StringBuilder();
        receiptText.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            appendOrderLine(receiptText, line);
        }

        return receiptText.toString();
    }

    private void appendOrderLine(
        StringBuilder receiptText,
        OrderLine line
    ) {
        receiptText.append(line.name())
            .append(" x ")
            .append(line.quantity())
            .append('\n');
    }
}
~~~

Phương thức mới nhận dữ liệu cần thiết qua tham số. Nó không phụ thuộc vào biến cục bộ không rõ nguồn gốc hoặc trạng thái ngầm của đối tượng. Tên appendOrderLine diễn đạt việc phương thức thực hiện: thêm biểu diễn của một dòng đơn hàng vào bộ đệm.

### Cách nhận biết đoạn mã nên được tách

Một đoạn mã có thể phù hợp để Extract Method khi:

- Nó thực hiện một bước nghiệp vụ hoặc kỹ thuật có thể đặt tên rõ ràng.
- Có thể xác định các đầu vào và kết quả của đoạn xử lý.
- Phương thức hiện tại đang có nhiều cấp độ chi tiết khiến luồng chính khó đọc.
- Đoạn xử lý có thể được tái sử dụng hoặc kiểm tra độc lập.
- Tách ra giúp giảm lặp hoặc làm rõ ranh giới trách nhiệm.

Không nên tách mọi vài dòng thành một phương thức. Nếu tên mới chỉ lặp lại cú pháp hoặc khiến người đọc phải nhảy qua nhiều phương thức nhỏ không có ý nghĩa riêng, cấu trúc có thể khó hiểu hơn. Mục tiêu là làm rõ ý định và trách nhiệm.

### Thực hiện Extract Method an toàn

Trong IDE, chọn đoạn mã cần tách rồi dùng Refactor → Extract Method. IDE thường phân tích biến được đọc và ghi trong đoạn mã, sau đó đề xuất tham số và giá trị trả về.

Hãy kiểm tra các điểm sau trước khi chấp nhận:

1. Đoạn được chọn có bao trọn logic cần tách không?
2. Tham số được tạo ra có phản ánh đúng dữ liệu đầu vào không?
3. Giá trị trả về có rõ ràng nếu đoạn mã tạo ra kết quả không?
4. Phương thức mới có tên diễn đạt ý định thay vì mô tả thao tác máy móc không?
5. Thứ tự thực hiện và số lần gọi có giữ nguyên không?

Nếu đoạn mã thay đổi một biến bên ngoài, cần xem IDE xử lý giá trị trả về hoặc tham chiếu như thế nào. Sau khi tách, đọc lại cả phương thức gọi và phương thức mới để bảo đảm luồng xử lý vẫn dễ hiểu.

## Di chuyển trách nhiệm đến nơi phù hợp

Một lớp có thể làm quá nhiều việc. Khi một đoạn xử lý thuộc về khái niệm khác, ta có thể chuyển phương thức hoặc dữ liệu liên quan đến lớp phù hợp hơn. Move Method giúp đưa hành vi đến nơi có dữ liệu và trách nhiệm liên quan trực tiếp.

Trong ví dụ, OrderService vừa điều phối nghiệp vụ đơn hàng vừa định dạng văn bản biên nhận. Định dạng là trách nhiệm riêng có thể được đặt trong ReceiptFormatter. Khi di chuyển, giữ nguyên hợp đồng của OrderService bằng cách để nó ủy quyền việc định dạng cho lớp mới.

~~~java
final class ReceiptFormatter {
    String format(Order order) {
        StringBuilder receiptText = new StringBuilder();
        receiptText.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            appendOrderLine(receiptText, line);
        }

        return receiptText.toString();
    }

    private void appendOrderLine(
        StringBuilder receiptText,
        OrderLine line
    ) {
        receiptText.append(line.name())
            .append(" x ")
            .append(line.quantity())
            .append('\n');
    }
}

final class OrderService {
    private final ReceiptFormatter receiptFormatter;

    OrderService(ReceiptFormatter receiptFormatter) {
        this.receiptFormatter = receiptFormatter;
    }

    String createReceipt(Order order) {
        return receiptFormatter.format(order);
    }
}
~~~

Sau khi di chuyển, OrderService vẫn cung cấp phương thức createReceipt cho caller. Trách nhiệm tạo chuỗi biên nhận thuộc về ReceiptFormatter. Ranh giới mới giúp mỗi lớp có một lý do thay đổi rõ hơn: dịch vụ điều phối thao tác đơn hàng, formatter quyết định cách trình bày biên nhận.

Kiểm thử trước đó có thể tiếp tục kiểm tra hợp đồng công khai của OrderService. Phần khởi tạo trong kiểm thử thay đổi để truyền formatter:

~~~java
OrderService service = new OrderService(new ReceiptFormatter());
~~~

Assertion về kết quả vẫn giữ nguyên:

~~~java
assertEquals(
    "Order A-17\nNotebook x 2\n",
    service.createReceipt(order)
);
~~~

Đây là dấu hiệu quan trọng của refactoring: cấu trúc bên trong thay đổi nhưng hành vi mà caller quan sát được vẫn giữ nguyên.

### Chọn nơi nhận trách nhiệm

Trước khi di chuyển phương thức, hãy tự hỏi:

- Lớp nào sở hữu dữ liệu mà phương thức thường xuyên sử dụng?
- Phương thức đang thực hiện khái niệm nghiệp vụ của lớp nào?
- Việc đặt phương thức ở lớp mới có làm giảm sự phụ thuộc không cần thiết không?
- Lớp mới có một trách nhiệm rõ ràng hay chỉ là nơi gom các phương thức tiện lợi?
- Caller có cần biết chi tiết triển khai mới không?

Không nên chuyển phương thức chỉ vì lớp hiện tại có nhiều dòng. Một lớp mới chỉ có ích khi nó thể hiện ranh giới trách nhiệm có ý nghĩa. Nếu lớp mới cần truy cập quá nhiều trạng thái riêng tư của lớp cũ, hãy xem lại thiết kế tham số, giao diện hoặc quyền sở hữu dữ liệu.

## Thực hiện từng bước nhỏ trong TDD

Một trình tự refactoring thực tế cho ví dụ biên nhận:

| Bước | Thay đổi | Điều cần xác nhận |
|---|---|---|
| 1 | Chạy bộ kiểm thử hiện tại | Hành vi trước refactor đang xanh |
| 2 | Đổi tên text thành receiptText | Đầu ra không đổi |
| 3 | Tách appendOrderLine | Nội dung và thứ tự các dòng không đổi |
| 4 | Tạo ReceiptFormatter và di chuyển logic định dạng | Formatter chịu trách nhiệm trình bày |
| 5 | Để OrderService ủy quyền cho formatter | Caller vẫn nhận cùng kết quả |
| 6 | Chạy toàn bộ kiểm thử liên quan | Không có hành vi cũ bị phá vỡ |

Sau mỗi bước, chạy lại kiểm thử phù hợp. Nếu một thay đổi thất bại, hãy sửa ngay khi phạm vi thay đổi còn nhỏ. Không tiếp tục xếp chồng nhiều refactoring khi trạng thái kiểm thử chưa được xác nhận.

Một cách làm hiệu quả là dùng vòng lặp:

1. Chọn một thay đổi cấu trúc duy nhất.
2. Thực hiện bằng công cụ refactoring hoặc chỉnh sửa nhỏ có kiểm soát.
3. Đọc diff để kiểm tra phạm vi và ý nghĩa thay đổi.
4. Chạy kiểm thử liên quan.
5. Nếu xanh, chuyển sang thay đổi kế tiếp; nếu đỏ, tìm nguyên nhân và khôi phục hành vi.

## Giữ bộ kiểm thử đủ sức bảo vệ hành vi

Kiểm thử giúp phát hiện thay đổi vô tình trong kết quả, nhưng chỉ khi chúng kiểm tra những hành vi quan trọng. Với định dạng biên nhận, ngoài ví dụ một dòng, có thể cần các trường hợp:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Đơn hàng có nhiều dòng | Thứ tự dòng giữ nguyên |
| Đơn hàng không có dòng sản phẩm | Chỉ có phần tiêu đề |
| Tên sản phẩm có ký tự đặc biệt | Nội dung được giữ đúng |
| Số lượng khác nhau | Mỗi dòng hiển thị đúng số lượng |

Không cần viết kiểm thử cho mọi chi tiết nội bộ của ReceiptFormatter nếu caller chỉ quan tâm đến nội dung đầu ra. Kiểm thử nên tập trung vào hợp đồng ổn định, tránh phụ thuộc vào tên biến hoặc việc phương thức được đặt trong lớp nào.

Nếu phương thức mới có logic riêng và cần nhiều ví dụ để kiểm tra, có thể viết kiểm thử trực tiếp cho lớp mới. Tuy nhiên, vẫn nên giữ một kiểm thử ở mức OrderService để xác nhận việc ủy quyền không làm thay đổi hành vi mà caller đang dùng.

Với các phụ thuộc bên ngoài như kho dữ liệu, đồng hồ hoặc dịch vụ gửi thư, hãy dùng test double phù hợp để kiểm thử đơn vị ổn định. Khi di chuyển trách nhiệm qua ranh giới lớp, kiểm tra lại hướng phụ thuộc và đảm bảo test double vẫn mô phỏng đúng hợp đồng.

## Khi refactoring thất bại

Nếu kiểm thử thất bại sau một thao tác refactoring, hãy xác định loại sai lệch:

- **Kết quả đầu ra thay đổi:** có thể đoạn mã bị di chuyển hoặc trích xuất đã thay đổi thứ tự, điều kiện hoặc dữ liệu.
- **Ngoại lệ mới xuất hiện:** có thể tham số hoặc phụ thuộc chưa được khởi tạo đúng.
- **Không biên dịch:** có thể caller chưa được cập nhật sau khi đổi tên hoặc di chuyển phương thức.
- **Kiểm thử không còn được phát hiện:** có thể cấu trúc source hoặc cấu hình kiểm thử bị thay đổi.
- **Nhiều kiểm thử thất bại cùng lúc:** tìm lỗi đầu tiên có ý nghĩa, sau đó xem các lỗi còn lại có phải hệ quả của nó không.

Hãy ưu tiên sửa đúng nguyên nhân. Nếu thay đổi cấu trúc đã trở nên khó kiểm soát, có thể hoàn tác riêng thao tác gần nhất bằng lịch sử refactoring hoặc version control, rồi thực hiện lại thành các bước nhỏ hơn. Không chỉnh sửa kết quả mong đợi chỉ để làm bộ kiểm thử xanh nếu hợp đồng nghiệp vụ không thay đổi.

## Những lỗi thường gặp khi đổi cấu trúc

- **Đổi tên bằng tìm và thay thế toàn văn:** có thể sửa nhầm chuỗi, tài liệu hoặc biểu thức không liên quan.
- **Tách hàm nhưng giữ tên mơ hồ:** phương thức mới không giúp người đọc hiểu ý định.
- **Tạo quá nhiều phương thức nhỏ:** luồng xử lý bị phân mảnh và khó theo dõi.
- **Di chuyển phương thức nhưng để dữ liệu ở lớp cũ:** lớp mới phải truy cập quá nhiều trạng thái hoặc nhận nhiều tham số không cần thiết.
- **Thay đổi hành vi trong lúc refactor:** khó xác định kiểm thử thất bại do cấu trúc hay do quy tắc mới.
- **Chỉ chạy một kiểm thử sau khi thay đổi:** các caller hoặc hành vi liên quan có thể bị ảnh hưởng.
- **Bỏ qua diff:** thay đổi ngoài dự kiến có thể lọt vào commit.

## Danh sách rà soát trước khi hoàn tất

- Kiểm thử liên quan đang xanh trước khi bắt đầu.
- Tên biến, phương thức và lớp phản ánh đúng trách nhiệm.
- Mỗi hàm được tách có mục đích và tham số rõ ràng.
- Trách nhiệm được di chuyển đến lớp có dữ liệu và lý do thay đổi phù hợp.
- Caller và các tham chiếu liên quan được cập nhật an toàn.
- Hành vi quan sát được, thứ tự xử lý và tác dụng phụ được giữ nguyên.
- Bộ kiểm thử liên quan và toàn bộ bộ kiểm thử cần thiết đều chạy thành công.
- Diff chỉ chứa những thay đổi cấu trúc dự kiến.

Đổi tên, tách hàm và di chuyển trách nhiệm là những thao tác nhỏ nhưng có ảnh hưởng trực tiếp đến khả năng đọc và duy trì mã. Khi thực hiện từng bước trên nền kiểm thử đang xanh, người phát triển có thể cải thiện cấu trúc mà vẫn giữ hợp đồng đã xác nhận. Sau mỗi thay đổi, hãy đọc lại mã, kiểm tra diff và chạy kiểm thử để tiếp tục vòng TDD với một thiết kế rõ ràng hơn.
