# Phân tách trách nhiệm và tăng tính gắn kết của một thành phần

Trong Test-Driven Development (TDD), kiểm thử vừa mô tả hành vi cần giữ vừa cung cấp phản hồi về thiết kế. Khi một thành phần khó kiểm thử, cần nhiều phụ thuộc để khởi tạo hoặc một thay đổi nhỏ làm hỏng nhiều kiểm thử không liên quan, đó có thể là dấu hiệu thành phần đang đảm nhận quá nhiều trách nhiệm hoặc các phần bên trong chưa gắn kết với nhau.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, mục tiêu là dùng chu trình kiểm thử thất bại, triển khai tối thiểu và cải thiện thiết kế để tạo phần mềm dễ thay đổi. Phân tách trách nhiệm và tăng tính gắn kết giúp kiểm thử tập trung vào hành vi, giảm phụ thuộc không cần thiết và làm cho refactor an toàn hơn.

## Trách nhiệm và tính gắn kết là gì?

Một thành phần có **trách nhiệm** khi nó đảm nhận một phần công việc có ý nghĩa trong hệ thống. Trách nhiệm nên được mô tả bằng mục đích hoặc chính sách mà thành phần sở hữu, ví dụ tính tổng đơn hàng, lưu đơn hàng hoặc gửi biên nhận. Theo nguyên tắc một trách nhiệm (Single Responsibility Principle – SRP), một thành phần nên có một nhóm lý do thay đổi gắn với cùng một mục đích. “Một trách nhiệm” không có nghĩa là lớp chỉ được có một phương thức; điều quan trọng là các phương thức có cùng phục vụ một chính sách hay không.

**Tính gắn kết (cohesion)** thể hiện mức độ các dữ liệu và hành vi bên trong cùng đóng góp cho một mục đích rõ ràng. Một lớp có tính gắn kết cao thường có thể được mô tả ngắn gọn bằng một vai trò, và phần lớn phương thức của nó sử dụng hoặc bảo vệ cùng một nhóm dữ liệu, quy tắc. Ngược lại, một lớp vừa định giá, ghi dữ liệu, gửi email, định dạng báo cáo và quản lý phiên đăng nhập thường có tính gắn kết thấp.

Tính gắn kết cần được xem cùng **mức độ phụ thuộc (coupling)**. Thành phần có tính gắn kết cao nhưng phụ thuộc trực tiếp vào nhiều dịch vụ cụ thể vẫn khó thay đổi. Mục tiêu thiết kế thường là:

- Tập hợp những dữ liệu và hành vi cùng phục vụ một mục đích trong một thành phần.
- Để thành phần giao tiếp qua một giao diện nhỏ, có ý nghĩa và ổn định.
- Đưa các chi tiết thay đổi độc lập, chẳng hạn cơ sở dữ liệu, mạng hoặc hệ thống gửi thư, ra sau ranh giới phụ thuộc.
- Giữ cho luồng nghiệp vụ có thể được đọc và kiểm thử mà không cần khởi tạo toàn bộ hạ tầng.

Không nên tách lớp chỉ để giảm số dòng hoặc tạo một lớp cho mỗi phương thức. Một lớp mới có ích khi nó đại diện cho một khái niệm, chính sách hoặc ranh giới thay đổi có thể giải thích được.

## Dùng kiểm thử để nhận diện thiết kế chưa tốt

Trong lúc viết kiểm thử, hãy quan sát những trở ngại xuất hiện. Một số dấu hiệu thường gặp:

| Dấu hiệu | Vấn đề thiết kế có thể có | Hướng xem xét |
| --- | --- | --- |
| Muốn kiểm thử một phép tính nhưng phải khởi tạo cơ sở dữ liệu và HTTP client | Quy tắc nghiệp vụ phụ thuộc trực tiếp vào hạ tầng | Tách phép tính thuần hoặc đưa dịch vụ qua constructor |
| Một lớp có nhiều nhóm phương thức không liên quan | Lớp có nhiều trách nhiệm và lý do thay đổi | Nhóm các hành vi theo chính sách hoặc khả năng nghiệp vụ |
| Một thay đổi định dạng email làm kiểm thử tính giá thất bại | Các phần phụ thuộc hoặc chia sẻ trạng thái không cần thiết | Tách ranh giới và kiểm thử hợp đồng của từng phần |
| Kiểm thử phải gọi nhiều setter để tạo một trạng thái hợp lệ | Đối tượng có trạng thái khó kiểm soát hoặc thiếu bất biến | Đưa quy tắc khởi tạo vào constructor hoặc factory phù hợp |
| Một kiểm thử cần mock rất nhiều lớp nội bộ | Luồng xử lý có quá nhiều cộng tác viên hoặc cấu trúc bị lộ ra ngoài | Xem lại ranh giới; kiểm thử hành vi ở mức cao hơn nếu phù hợp |
| Sửa một phương thức buộc cập nhật nhiều kiểm thử kiểm tra chi tiết riêng tư | Kiểm thử gắn với cách triển khai thay vì hành vi | Kiểm tra kết quả quan sát được và giảm xác minh lời gọi nội bộ |

Các dấu hiệu này là gợi ý để điều tra, không phải quy tắc tự động phải tách lớp. Ví dụ, một lớp điều phối có thể gọi repository và dịch vụ thông báo mà vẫn có trách nhiệm rõ ràng là thực hiện ca sử dụng “đặt đơn hàng”. Vấn đề xuất hiện khi lớp điều phối tự sở hữu cả quy tắc tính giá, chi tiết lưu trữ, định dạng email và cơ chế gửi thông báo.

## Ví dụ: tách trách nhiệm trong luồng đặt đơn hàng

Giả sử ứng dụng bán hàng có một lớp `CheckoutManager`. Lớp này kiểm tra giỏ hàng, tính tổng tiền, lưu đơn hàng và gửi biên nhận. Khi tất cả logic nằm trong cùng một lớp, thay đổi quy tắc giá có thể ảnh hưởng đến mã lưu trữ; thay đổi nhà cung cấp email có thể buộc nhóm sửa lớp xử lý đơn hàng. Kiểm thử lớp này cũng cần nhiều phụ thuộc cùng lúc.

Một phác thảo của thiết kế ban đầu có thể như sau:

```java
class CheckoutManager {
    Order placeOrder(Cart cart) {
        validate(cart);
        int total = calculateTotal(cart);
        Order order = new Order(cart.customerEmail(), cart.items(), total);
        database.insert(order);
        emailClient.send(order.customerEmail(), formatReceipt(order));
        return order;
    }

    // validate, calculateTotal, formatReceipt và các chi tiết khác...
}
```

Đây là ví dụ rút gọn để minh họa nhiều lý do thay đổi tập trung trong một lớp. Có thể chia trách nhiệm theo mục đích:

- `OrderTotalCalculator` sở hữu chính sách tính tổng tiền từ các dòng hàng.
- `OrderRepository` định nghĩa cách lưu và truy xuất đơn hàng ở mức hợp đồng.
- `ReceiptSender` định nghĩa yêu cầu gửi biên nhận.
- `PlaceOrderService` điều phối ca sử dụng: kiểm tra dữ liệu cần thiết, tính tổng, tạo đơn, lưu đơn và yêu cầu gửi biên nhận.

Sơ đồ trách nhiệm sau khi tách:

```mermaid
flowchart TD
    A[PlaceOrderService] --> B[OrderTotalCalculator]
    A --> C[OrderRepository]
    A --> D[ReceiptSender]
    C --> E[Database adapter]
    D --> F[Email adapter]
```

`PlaceOrderService` vẫn có nhiều bước, nhưng các bước đó cùng phục vụ một mục đích: hoàn tất ca sử dụng đặt đơn. Nó không cần biết cách tính chi tiết, câu lệnh SQL hay giao thức gửi email. Các adapter cụ thể được nối vào ở cấu hình ứng dụng.

## Tách thiết kế từng bước với Red–Green–Refactor

TDD giúp việc phân tách diễn ra dựa trên hành vi đã xác định. Trình tự sau giữ thay đổi nhỏ và cho phép kiểm tra sau mỗi bước.

### 1. Ghi nhận hành vi hiện có

Trước khi di chuyển mã trong một thành phần đang hoạt động, viết kiểm thử cho những hành vi bên ngoài mà hệ thống phải giữ. Với luồng đặt đơn, các ví dụ có thể gồm:

- Đơn hợp lệ được tạo với tổng tiền đúng.
- Đơn được lưu trước khi biên nhận được gửi.
- Giỏ hàng rỗng hoặc dữ liệu không hợp lệ bị từ chối theo quy tắc đã thống nhất.
- Nếu lưu đơn thất bại, hệ thống không gửi biên nhận cho đơn chưa được lưu.

Các kiểm thử này là kiểm thử đặc tả (characterization tests) khi chúng ghi lại hành vi của hệ thống hiện tại. Chúng tạo điểm tựa trước khi thay đổi cấu trúc. Nếu hành vi hiện tại sai, cần xác định hành vi mong muốn và viết kiểm thử thể hiện thay đổi đó thay vì vô tình đóng băng lỗi cũ.

### 2. Tạo một kiểm thử cho quy tắc có thể đứng độc lập

Tổng tiền là phép tính có thể kiểm thử mà không cần cơ sở dữ liệu hoặc email. Đưa nó vào một thành phần nhỏ giúp kiểm thử tập trung vào dữ liệu đầu vào và kết quả.

```java
import java.util.List;

record CartLine(int unitPrice, int quantity) {}

final class OrderTotalCalculator {
    int calculate(List<CartLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("cart must not be empty");
        }

        int total = 0;
        for (CartLine line : lines) {
            if (line.unitPrice() < 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("invalid cart line");
            }
            total = Math.addExact(total,
                    Math.multiplyExact(line.unitPrice(), line.quantity()));
        }
        return total;
    }
}
```

Kiểm thử JUnit 5 mô tả các trường hợp hợp lệ, rỗng và biên dữ liệu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    private final OrderTotalCalculator calculator = new OrderTotalCalculator();

    @Test
    void calculatesTotalAcrossCartLines() {
        var lines = List.of(new CartLine(120, 2), new CartLine(50, 1));

        assertEquals(290, calculator.calculate(lines));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(List.of()));
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(List.of(new CartLine(100, 0))));
    }
}
```

Trong vòng TDD thực tế, hãy viết từng kiểm thử trước, xác nhận nó thất bại vì thiếu hành vi, rồi triển khai lượng mã tối thiểu để kiểm thử xanh. Sau đó có thể refactor tên biến, cách lặp hoặc cách biểu diễn dữ liệu mà không thay đổi hợp đồng. `Math.multiplyExact` và `Math.addExact` làm tràn số được biểu hiện thành lỗi rõ ràng thay vì âm thầm trả về kết quả sai.

Ví dụ dùng số nguyên để tập trung vào ranh giới trách nhiệm. Trong ứng dụng thực tế, cần xác định đơn vị tiền tệ và cách biểu diễn tiền chính xác; không dùng số thực dấu phẩy động cho phép tính tiền. Có thể dùng số nguyên theo đơn vị nhỏ nhất của tiền tệ hoặc `BigDecimal` với quy tắc làm tròn được quy định rõ.

### 3. Đưa phụ thuộc bên ngoài qua giao diện

Định nghĩa hợp đồng cho các tác vụ có I/O. Hợp đồng nên diễn đạt điều ca sử dụng cần, không phơi bày chi tiết của thư viện hoặc cơ sở dữ liệu cụ thể.

```java
import java.util.List;

interface OrderRepository {
    void save(Order order);
}

interface ReceiptSender {
    void send(Order order);
}

record Order(String customerEmail, List<CartLine> lines, int total) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

`OrderRepository` không yêu cầu lớp nghiệp vụ biết câu lệnh SQL, bảng hoặc loại cơ sở dữ liệu. `ReceiptSender` không yêu cầu lớp nghiệp vụ biết nhà cung cấp email, định dạng MIME hoặc cách xác thực. Các chi tiết đó thuộc về adapter triển khai hai giao diện.

### 4. Giữ lớp điều phối tập trung vào ca sử dụng

```java
import java.util.List;

final class PlaceOrderService {
    private final OrderTotalCalculator calculator;
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    PlaceOrderService(OrderTotalCalculator calculator,
                      OrderRepository orders,
                      ReceiptSender receipts) {
        this.calculator = calculator;
        this.orders = orders;
        this.receipts = receipts;
    }

    Order place(String customerEmail, List<CartLine> lines) {
        if (customerEmail == null || customerEmail.isBlank()) {
            throw new IllegalArgumentException("customer email is required");
        }

        int total = calculator.calculate(lines);
        Order order = new Order(customerEmail, lines, total);
        orders.save(order);
        receipts.send(order);
        return order;
    }
}
```

Constructor injection làm rõ các cộng tác viên cần thiết và cho phép kiểm thử thay thế phụ thuộc. Trình tự trong phương thức cũng thể hiện chính sách: chỉ yêu cầu gửi biên nhận sau khi lưu thành công. Nếu `save` ném ngoại lệ, lệnh `receipts.send` không được thực hiện.

### 5. Kiểm thử hợp đồng của lớp điều phối

Có thể dùng fake repository lưu đơn trong bộ nhớ và một test double ghi nhận biên nhận. Các đối tượng thay thế này đủ đơn giản để kiểm soát trong unit test:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

final class RecordingReceiptSender implements ReceiptSender {
    private final List<Order> sent = new ArrayList<>();

    @Override
    public void send(Order order) {
        sent.add(order);
    }

    List<Order> sentOrders() {
        return List.copyOf(sent);
    }
}
```

Kiểm thử sau xác nhận kết quả nghiệp vụ và các hiệu ứng ở ranh giới:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void savesOrderAndRequestsReceiptForValidCart() {
        var repository = new InMemoryOrderRepository();
        var sender = new RecordingReceiptSender();
        var service = new PlaceOrderService(
                new OrderTotalCalculator(), repository, sender);
        var lines = List.of(new CartLine(120, 2), new CartLine(50, 1));

        Order placed = service.place("buyer@example.test", lines);

        assertEquals(290, placed.total());
        assertEquals(List.of(placed), repository.savedOrders());
        assertEquals(List.of(placed), sender.sentOrders());
    }
}
```

Fake repository kiểm tra dữ liệu được lưu theo hợp đồng. Recording sender cho biết yêu cầu gửi biên nhận đã được chuyển đi. Kiểm thử không cần biết `PlaceOrderService` gọi phương thức riêng nào để tính tổng hoặc định dạng email; nó kiểm tra kết quả và hiệu ứng có ý nghĩa với ca sử dụng.

Trong dự án thực, có thể bổ sung kiểm thử cho lỗi lưu trữ để xác nhận biên nhận không được gửi nếu lưu thất bại. Một fake repository có thể được cấu hình để ném ngoại lệ khi lưu. Cần xác định rõ chính sách lỗi: nếu gửi email thất bại sau khi lưu, đơn hàng đã tồn tại và hệ thống có thể cần cơ chế retry hoặc outbox. Đây là quyết định nghiệp vụ và kiến trúc cần được mô tả bằng kiểm thử, không nên tự ý nuốt ngoại lệ.

## Chọn ranh giới sao cho tính gắn kết tăng lên

Khi cân nhắc tách một thành phần, hãy đặt các câu hỏi sau:

1. **Mục đích của thành phần là gì?** Có thể mô tả vai trò bằng một câu cụ thể không? Nếu phải liệt kê nhiều công việc không liên quan, hãy tìm các nhóm trách nhiệm.
2. **Điều gì khiến thành phần phải thay đổi?** Nếu quy tắc giá, cách lưu dữ liệu và nhà cung cấp email thay đổi độc lập, chúng có thể thuộc các ranh giới khác nhau.
3. **Dữ liệu và hành vi nào thường thay đổi cùng nhau?** Đặt chúng gần nhau để bảo vệ bất biến và tránh truyền dữ liệu qua nhiều lớp không cần thiết.
4. **Phụ thuộc nào là chi tiết bên ngoài?** Cơ sở dữ liệu, HTTP client, đồng hồ hệ thống, hệ thống tệp và dịch vụ thông báo thường cần được đưa qua một ranh giới có thể thay thế.
5. **Kiểm thử có thể diễn đạt bằng hợp đồng công khai không?** Nếu phải kiểm tra trường riêng tư hoặc thứ tự gọi phương thức nội bộ, hãy xem lại mức kiểm thử và ranh giới thiết kế.
6. **Việc tách có làm hệ thống dễ hiểu hơn không?** Nếu cần tạo nhiều lớp chuyển tiếp chỉ để gọi qua lại, ranh giới có thể đang quá nhỏ hoặc đặt sai vị trí.

Một thành phần gắn kết tốt không nhất thiết nhỏ. Ví dụ, `OrderTotalCalculator` có thể chứa nhiều phương thức hỗ trợ miễn là chúng cùng thực hiện chính sách tính tổng. Tương tự, một lớp điều phối có thể gọi nhiều cộng tác viên nếu mọi bước cùng thuộc một ca sử dụng. Độ dài lớp hay số phương thức chỉ là tín hiệu phụ; mục đích và lý do thay đổi mới là căn cứ chính.

## Những cách tách trách nhiệm dễ gây tác dụng ngược

### Tách lớp quá sớm

Nếu chưa hiểu quy tắc, tạo nhiều interface và lớp trừu tượng có thể làm luồng xử lý khó theo dõi. Hãy bắt đầu bằng một kiểm thử thể hiện hành vi, quan sát điểm thay đổi thực tế rồi tách khi có lý do. Một hàm thuần có thể đủ; không cần tạo dịch vụ, factory và interface quanh mọi phép tính nhỏ.

### Tạo lớp chỉ để chuyển tiếp lời gọi

Một lớp không có chính sách, dữ liệu hoặc lý do thay đổi riêng mà chỉ gọi phương thức tương ứng trên lớp khác có thể làm tăng gián tiếp không cần thiết. Trước khi giữ lớp đó, hãy giải thích vai trò của nó trong mô hình hoặc ranh giới kiến trúc.

### Chia sẻ trạng thái có thể thay đổi giữa nhiều thành phần

Nếu nhiều lớp cùng sửa một đối tượng hoặc tập biến toàn cục, trách nhiệm trở nên khó xác định và thứ tự thực thi có thể ảnh hưởng kết quả. Hãy giới hạn quyền sở hữu trạng thái, truyền dữ liệu cần thiết qua tham số và ưu tiên đối tượng bất biến khi phù hợp.

### Mock quá sâu vào cấu trúc nội bộ

Mock từng phương thức của mọi cộng tác viên có thể khiến kiểm thử thất bại khi chỉ đổi cách tổ chức mã. Dùng đối tượng thật cho thành phần nhẹ và xác định; dùng fake cho lưu trữ trong bộ nhớ; dùng mock khi cần xác minh một tương tác ở ranh giới; dùng integration test để kiểm tra adapter với hạ tầng thật. Mỗi mức kiểm thử trả lời một câu hỏi khác nhau.

### Nhầm SRP với việc chia mọi thứ thành một lớp

SRP không phải luật đếm phương thức hoặc tệp. Một lớp có nhiều thao tác vẫn có thể có tính gắn kết cao nếu chúng cùng bảo vệ một chính sách. Ngược lại, hai lớp nhỏ vẫn có thể phụ thuộc chặt chẽ và cùng thay đổi vì một lý do. Đánh giá ranh giới bằng cách nhóm trách nhiệm và lý do thay đổi, không chỉ bằng kích thước.

## Lộ trình thực hành

Người học có thể luyện kỹ năng phân tách trách nhiệm theo các bước sau:

| Bước | Hoạt động | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Đọc và mô tả | Chọn một lớp đang có nhiều hành vi; liệt kê các mục đích và lý do thay đổi | Có thể giải thích lớp đang phục vụ những nhóm công việc nào |
| 2. Viết kiểm thử hành vi | Tạo kiểm thử cho kết quả quan sát được trước khi thay đổi cấu trúc | Kiểm thử chạy được và thất bại vì đúng hành vi còn thiếu hoặc sai |
| 3. Tách quy tắc thuần | Di chuyển một phép tính hoặc chính sách không cần I/O thành thành phần riêng | Có thể kiểm thử quy tắc mà không khởi tạo hạ tầng |
| 4. Tách phụ thuộc | Đưa lưu trữ, mạng hoặc thông báo sau các giao diện nhỏ | Có thể thay thế phụ thuộc bằng fake hoặc stub trong unit test |
| 5. Refactor lớp điều phối | Giữ lớp điều phối tập trung vào một ca sử dụng | Luồng nghiệp vụ dễ đọc; kiểm thử tập trung vào hợp đồng |
| 6. Đánh giá lại | Chạy toàn bộ kiểm thử và xem xét coupling, cohesion, độ phức tạp | Ranh giới mới giảm lý do thay đổi chồng chéo mà không tạo lớp trung gian thừa |

Khi thực hành trên mã cũ, chỉ thay đổi một nhóm trách nhiệm mỗi lần. Nếu bộ kiểm thử hiện có chưa bảo vệ hành vi, hãy thêm characterization test trước khi di chuyển mã. Nếu chưa thể kiểm thử do phụ thuộc được tạo trực tiếp bên trong lớp, có thể tạo một seam nhỏ bằng constructor injection hoặc tham số. Sau mỗi lần tách, chạy lại kiểm thử và đọc diff để xác nhận chỉ cấu trúc thay đổi, trừ khi kiểm thử đang dẫn dắt một thay đổi hành vi có chủ đích.

## Tiêu chí đánh giá kết quả refactor

Một lần phân tách trách nhiệm có chất lượng khi:

- Mỗi thành phần có vai trò rõ ràng và có thể giải thích được lý do thay đổi.
- Các dữ liệu và hành vi thường thay đổi cùng nhau được đặt gần nhau.
- Quy tắc nghiệp vụ không cần biết chi tiết cơ sở dữ liệu, mạng hoặc thư viện bên ngoài.
- Các phụ thuộc được truyền vào qua ranh giới rõ ràng, dễ thay thế khi kiểm thử.
- Kiểm thử xác nhận kết quả và hợp đồng có ý nghĩa, không khóa chặt vào tên phương thức riêng tư hoặc thứ tự nội bộ không cần thiết.
- Bộ kiểm thử vẫn chạy ổn định sau refactor và phát hiện được thay đổi làm sai hành vi.
- Cấu trúc mới dễ đọc hơn và không tạo ra nhiều lớp chuyển tiếp hoặc abstraction không có mục đích.

TDD hỗ trợ quá trình này bằng phản hồi liên tục: kiểm thử giúp xác định hành vi, cách viết kiểm thử bộc lộ phụ thuộc, và bước refactor cho phép điều chỉnh ranh giới khi hành vi vẫn được bảo vệ. Khi một thành phần có trách nhiệm rõ, các phần bên trong cùng phục vụ mục đích đó và phụ thuộc được kiểm soát, nhóm có thể phát triển cũng như thay đổi hệ thống với ít tác động ngoài dự kiến hơn.
