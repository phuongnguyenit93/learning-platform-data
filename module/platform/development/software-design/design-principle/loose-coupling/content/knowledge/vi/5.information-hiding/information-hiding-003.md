# Giới hạn quyền truy cập vào trạng thái và cấu trúc nội bộ

## Mục tiêu

Một thành phần phần mềm cần giữ quyền kiểm soát đối với dữ liệu và quy tắc mà nó sở hữu. Nếu thành phần khác có thể đọc, ghi hoặc phụ thuộc trực tiếp vào cách dữ liệu được lưu bên trong, thay đổi triển khai có thể buộc nhiều nơi phải sửa theo. Ngay cả khi mã nguồn được chia thành nhiều lớp, việc để lộ trạng thái và cấu trúc nội bộ vẫn tạo ra liên kết chặt.

**Che giấu thông tin (information hiding)** là nguyên tắc thiết kế trong đó một thành phần giữ kín các quyết định và chi tiết có khả năng thay đổi, chỉ công bố những gì bên ngoài cần để cộng tác. **Đóng gói (encapsulation)** hỗ trợ nguyên tắc này bằng cách gom dữ liệu với hành vi quản lý dữ liệu, đồng thời kiểm soát cách bên ngoài truy cập chúng.

Trong thiết kế liên kết lỏng, giới hạn quyền truy cập giúp thành phần tự bảo vệ bất biến, thay đổi cách triển khai trong phạm vi của mình và duy trì hợp đồng cộng tác ổn định. Bài học này trình bày cách quyết định điều gì nên công khai, cách tránh rò rỉ trạng thái qua tham chiếu có thể thay đổi, và cách kiểm tra ranh giới truy cập.

Sau bài học, bạn có thể:

- Phân biệt giao diện công khai với trạng thái và cấu trúc nội bộ.
- Giải thích vì sao không nên cho thành phần khác sửa trực tiếp dữ liệu do mình sở hữu.
- Thiết kế phương thức và kiểu dữ liệu bảo vệ bất biến.
- Nhận diện các trường hợp getter, collection, DTO hoặc đối tượng ORM làm lộ chi tiết triển khai.
- Đánh giá ranh giới bằng kịch bản thay đổi và kiểm thử hợp đồng.

## 1. Che giấu thông tin bảo vệ quyết định thiết kế có thể thay đổi

Mỗi thành phần có những quyết định mà bên sử dụng không cần biết. Ví dụ, một giỏ hàng có thể lưu các dòng hàng trong `ArrayList`, một bản đồ theo mã sản phẩm, hoặc một cấu trúc tối ưu khác. Bên gọi chỉ cần thêm sản phẩm, xóa sản phẩm và lấy tổng tiền. Nếu nó phụ thuộc trực tiếp vào danh sách nội bộ, việc đổi cấu trúc lưu trữ sẽ ảnh hưởng đến các bên sử dụng.

Một ranh giới tốt phân biệt:

- **Hợp đồng công khai:** các thao tác, kiểu dữ liệu và bảo đảm mà bên sử dụng được phép dựa vào.
- **Trạng thái nội bộ:** dữ liệu do thành phần sở hữu và có trách nhiệm duy trì nhất quán.
- **Cấu trúc triển khai:** cách lưu trữ, thuật toán, thư viện, thứ tự xử lý hoặc cơ chế phối hợp bên trong.

Ví dụ, `ShoppingCart` có thể công bố `addItem`, `removeItem` và `total`. Nó không cần công bố danh sách nội bộ, cách tính cache hay cấu trúc chỉ mục. Bên gọi sử dụng khả năng của giỏ hàng thay vì thao tác trực tiếp lên cách giỏ hàng được cài đặt.

Che giấu thông tin không có nghĩa mọi thứ đều phải là `private` hoặc mọi lớp đều cần interface. Mục tiêu là công bố đúng phần cần thiết để bên ngoài thực hiện công việc, đồng thời giữ quyền thay đổi những quyết định nội bộ mà không phá vỡ hợp đồng.

## 2. Giữ dữ liệu và quy tắc bảo vệ dữ liệu cùng một nơi

Đóng gói có ý nghĩa khi thành phần vừa sở hữu trạng thái vừa kiểm soát các thay đổi hợp lệ đối với trạng thái đó. Nếu dữ liệu được để công khai, bên gọi có thể tạo ra trạng thái mà thành phần không mong đợi.

Ví dụ, một tài khoản ngân hàng phải bảo đảm số dư không âm và không cho phép rút vượt quá số tiền khả dụng:

~~~java
class BankAccount {
    public Money balance;

    public void withdraw(Money amount) {
        balance = balance.subtract(amount);
    }
}
~~~

Mã này cho phép bất kỳ nơi nào gán trực tiếp `balance`, kể cả gán số âm. Phương thức `withdraw` cũng không kiểm tra số tiền hợp lệ. Quy tắc bảo vệ trạng thái không được thực thi nhất quán.

Có thể đóng gói trạng thái và cung cấp các hành vi có ý nghĩa:

~~~java
final class BankAccount {
    private Money balance;

    BankAccount(Money openingBalance) {
        if (openingBalance.isNegative()) {
            throw new IllegalArgumentException("Số dư ban đầu không hợp lệ");
        }
        this.balance = openingBalance;
    }

    Money balance() {
        return balance;
    }

    void deposit(Money amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(Money amount) {
        requirePositive(amount);
        if (balance.isLessThan(amount)) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(Money amount) {
        if (amount == null || !amount.isPositive()) {
            throw new IllegalArgumentException("Số tiền phải lớn hơn không");
        }
    }
}
~~~

Bên ngoài có thể yêu cầu nạp hoặc rút tiền, nhưng không thể tự gán số dư. `BankAccount` chịu trách nhiệm kiểm tra điều kiện và duy trì bất biến của mình.

Ví dụ này giả định `Money` là kiểu giá trị bất biến. Nếu `Money` có thể bị thay đổi sau khi trả về, phương thức `balance()` cũng có thể làm lộ trạng thái. Vì thế, khi thiết kế ranh giới cần xem xét cả khả năng thay đổi của đối tượng được trả về, không chỉ từ khóa truy cập của trường.

## 3. Không để lộ tham chiếu có thể thay đổi

Một lỗi thường gặp là trường được khai báo `private`, nhưng getter trả về chính đối tượng hoặc collection nội bộ. Bên gọi không truy cập trực tiếp trường, nhưng vẫn có thể sửa dữ liệu mà không đi qua quy tắc của thành phần.

Ví dụ:

~~~java
final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

Bên gọi có thể thực hiện `order.lines().clear()` hoặc thêm một dòng không hợp lệ. Trường `lines` là `private`, nhưng trạng thái vẫn bị lộ qua tham chiếu collection.

Nếu `OrderLine` là kiểu bất biến, có thể trả về một bản nhìn không thể sửa:

~~~java
public List<OrderLine> lines() {
    return List.copyOf(lines);
}
~~~

`List.copyOf` tạo danh sách không thể sửa thông qua tham chiếu trả về. Đây là bản sao nông: nếu phần tử bên trong có thể thay đổi, người gọi vẫn có thể sửa trạng thái của phần tử. Vì vậy, nên dùng kiểu phần tử bất biến hoặc tạo bản sao phù hợp cho từng phần tử.

Nếu bên ngoài cần thay đổi giỏ hàng, hãy cung cấp hành vi cụ thể để thành phần kiểm tra quy tắc:

~~~java
final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public void addLine(ProductId productId, Quantity quantity) {
        if (quantity.isZeroOrNegative()) {
            throw new IllegalArgumentException("Số lượng không hợp lệ");
        }

        lines.add(new OrderLine(productId, quantity));
    }

    public void removeLine(ProductId productId) {
        lines.removeIf(line -> line.productId().equals(productId));
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
~~~

Bên gọi diễn đạt ý định bằng `addLine` hoặc `removeLine`. `Order` quyết định cách cập nhật danh sách và bảo vệ các điều kiện của đơn hàng.

Các trường hợp cần chú ý:

| Cách công bố | Rủi ro | Cách xử lý |
|---|---|---|
| Trả về collection nội bộ | Bên gọi thêm, xóa hoặc sắp xếp dữ liệu trực tiếp | Trả bản sao không thể sửa hoặc view chỉ đọc phù hợp |
| Trả về đối tượng con có thể thay đổi | Bên gọi sửa trạng thái bên trong qua đối tượng con | Dùng kiểu bất biến, bản sao hoặc phương thức thao tác có kiểm soát |
| Nhận collection từ bên gọi rồi lưu trực tiếp | Bên gọi tiếp tục sửa dữ liệu sau khi truyền vào | Sao chép đầu vào hoặc chuyển thành cấu trúc bất biến |
| Trả về mảng nội bộ | Bên gọi thay đổi phần tử của mảng | Trả bản sao của mảng |
| Trả về đối tượng ORM hoặc entity nội bộ | Bên ngoài phụ thuộc vào schema và vòng đời persistence | Chuyển sang DTO hoặc kiểu hợp đồng riêng |

## 4. Phân biệt getter hữu ích với getter làm lộ cấu trúc

Không phải getter nào cũng vi phạm che giấu thông tin. Một phương thức đọc giá trị có thể là phần hợp đồng phù hợp nếu giá trị đó là thông tin bên ngoài cần và không cho phép sửa trạng thái nội bộ.

Ví dụ, `order.total()` trả về một `Money` bất biến có thể là hợp đồng tốt. Ngược lại, `order.getInternalLineMap()` trả về map nội bộ làm bên gọi phụ thuộc vào cấu trúc lưu trữ.

Hãy đánh giá getter bằng các câu hỏi:

- Giá trị trả về có thuộc khái niệm công khai mà bên sử dụng cần không?
- Kiểu trả về có ổn định khi cách triển khai thay đổi không?
- Bên gọi có thể sửa dữ liệu gốc thông qua tham chiếu trả về không?
- Việc công bố toàn bộ cấu trúc có buộc bên gọi biết chi tiết không cần thiết không?
- Có thể công bố một truy vấn hoặc hành vi có ý nghĩa hơn không?

Ví dụ, thay vì trả toàn bộ danh sách để bên gọi tự tìm sản phẩm, có thể cung cấp `contains(productId)` hoặc `quantityOf(productId)`. API nên phản ánh nhu cầu của bên sử dụng và giữ cấu trúc nội bộ trong quyền kiểm soát của chủ sở hữu.

Cũng cần tránh cực đoan ngược lại: không nên tạo hàng chục phương thức chỉ để che từng trường dữ liệu. Một DTO bất biến có cấu trúc công khai có thể phù hợp khi mục đích của nó chính là trao đổi dữ liệu. Điều quan trọng là phân biệt mô hình nội bộ với kiểu dữ liệu được thiết kế làm hợp đồng.

## 5. Che giấu cấu trúc giúp thay đổi cách triển khai

Giả sử phiên bản đầu của giỏ hàng lưu các dòng trong danh sách:

~~~java
final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    public void add(ProductId id, Quantity quantity) {
        // Kiểm tra và cập nhật dòng hàng
    }

    public Money total() {
        // Tính tổng từ các dòng hàng
        return calculateTotal(lines);
    }
}
~~~

Khi số lượng sản phẩm tăng, nhóm phát triển có thể cần tìm kiếm theo mã sản phẩm nhanh hơn và chuyển sang map:

~~~java
final class ShoppingCart {
    private final Map<ProductId, CartLine> lines = new HashMap<>();

    public void add(ProductId id, Quantity quantity) {
        // Kiểm tra và cập nhật dòng hàng theo mã sản phẩm
    }

    public Money total() {
        // Tính tổng từ các giá trị trong map
        return calculateTotal(lines.values());
    }
}
~~~

Nếu bên ngoài chỉ sử dụng `add` và `total`, việc đổi từ list sang map không làm thay đổi hợp đồng. Nếu bên ngoài từng nhận `List<CartLine>` và dựa vào thứ tự hoặc cách lưu trữ, thay đổi này có thể buộc nhiều nơi sửa theo.

Đây là giá trị thực tế của che giấu thông tin: thành phần có thể thay đổi thuật toán hoặc cấu trúc nội bộ mà không làm lộ thay đổi đó ra toàn hệ thống.

Tuy nhiên, nếu thứ tự dòng hàng là một phần yêu cầu nghiệp vụ, hợp đồng cần công bố rõ thứ tự đó. Che giấu thông tin không được dùng để che đi hành vi mà bên sử dụng thực sự cần dựa vào. Hãy giữ ổn định ngữ nghĩa của hợp đồng, kể cả khi cấu trúc triển khai thay đổi.

## 6. Công bố kiểu dữ liệu và API theo nhu cầu cộng tác

Một thành phần liên kết lỏng nên công bố hợp đồng diễn đạt khả năng mà bên sử dụng cần. Ví dụ, dịch vụ đặt hàng cần khả năng giữ hàng, không cần biết hệ thống kho dùng cơ sở dữ liệu nào hoặc có những bảng nào.

~~~java
public interface InventoryPort {
    ReservationResult reserve(OrderItems items);
}
~~~

Adapter triển khai hợp đồng này và che giấu chi tiết của hệ thống kho:

~~~java
final class WarehouseInventoryAdapter implements InventoryPort {
    private final WarehouseClient client;

    WarehouseInventoryAdapter(WarehouseClient client) {
        this.client = client;
    }

    @Override
    public ReservationResult reserve(OrderItems items) {
        WarehouseResponse response = client.createReservation(
            toWarehouseRequest(items)
        );

        return mapToReservationResult(response);
    }
}
~~~

Thành phần nghiệp vụ chỉ biết `InventoryPort` và `ReservationResult`. Cấu trúc phản hồi riêng của `WarehouseClient` được giữ trong adapter.

Cách tổ chức này kết hợp nhiều nguyên tắc:

- **Information hiding:** giữ kín quyết định triển khai có khả năng thay đổi.
- **Encapsulation:** kiểm soát việc đọc và thay đổi trạng thái.
- **Dependency Inversion:** hướng chính sách nghiệp vụ và chi tiết triển khai đến hợp đồng phù hợp.
- **Dependency injection:** cung cấp adapter cụ thể tại điểm khởi tạo ứng dụng.

DI không tự tạo ra che giấu thông tin. Nếu interface công khai các kiểu dữ liệu nội bộ của nhà cung cấp, sự phụ thuộc vẫn bị lộ qua hợp đồng. Hợp đồng phải được thiết kế theo nhu cầu của bên sử dụng.

## 7. Chọn phạm vi truy cập phù hợp với ranh giới

Ngôn ngữ lập trình cung cấp nhiều mức truy cập, nhưng cách dùng cụ thể phụ thuộc vào cấu trúc dự án. Trong Java, có thể dùng `private`, package-private, `protected` và `public` để biểu đạt phạm vi truy cập.

| Mức truy cập | Phạm vi | Khi phù hợp |
|---|---|---|
| `private` | Bên trong lớp khai báo | Trạng thái và chi tiết chỉ lớp đó cần quản lý |
| package-private | Các lớp trong cùng package | Hợp tác nội bộ trong một package được kiểm soát |
| `protected` | Cùng package và lớp con theo quy tắc ngôn ngữ | Điểm mở rộng có chủ đích cho kế thừa |
| `public` | Bên ngoài package có thể truy cập theo quy tắc module | API hoặc hợp đồng cần công bố |

Không nên dùng `protected` chỉ để tiện truy cập trường từ lớp con. Khi lớp con phụ thuộc vào cấu trúc nội bộ của lớp cha, thay đổi cách lưu trạng thái có thể làm hỏng toàn bộ cây kế thừa. Nếu cần mở rộng hành vi, hãy ưu tiên phương thức được thiết kế làm điểm mở rộng hoặc composition qua hợp đồng rõ ràng.

Trong hệ thống lớn, ranh giới còn có thể được kiểm soát ở mức module hoặc package. Chỉ công khai package cần thiết và giữ các kiểu triển khai ở phạm vi nội bộ giúp hạn chế số nơi có thể phụ thuộc vào chi tiết. Quy tắc truy cập của ngôn ngữ là một công cụ hỗ trợ; kiến trúc vẫn cần quy định rõ API nào được xem là hợp đồng ổn định.

## 8. Phân biệt che giấu thông tin với bảo mật truy cập

Che giấu thông tin trong thiết kế phần mềm chủ yếu nhằm kiểm soát phụ thuộc và bảo vệ tính nhất quán của trạng thái. Nó không thay thế cơ chế xác thực và phân quyền người dùng.

Ví dụ, trường `balance` là `private` giúp mã bên ngoài không thể gán trực tiếp số dư qua cú pháp truy cập trường. Nhưng điều đó không chứng minh người dùng hiện tại có quyền xem số dư hoặc thực hiện giao dịch. Quyền truy cập của người dùng cần được kiểm tra ở tầng ứng dụng hoặc dịch vụ bảo mật thích hợp.

Hai loại kiểm soát có mục đích khác nhau:

- **Encapsulation và information hiding:** giới hạn cách mã thành phần khác tương tác với trạng thái và cấu trúc nội bộ.
- **Authentication và authorization:** xác định danh tính và quyền của người dùng hoặc tiến trình khi thực hiện hành động.

Không nên đưa bí mật, dữ liệu nhạy cảm hoặc quyền hạn vào API công khai chỉ vì trường đã được đóng gói. Đồng thời, cũng không nên xem từ khóa `private` là một cơ chế bảo mật thay cho kiểm tra quyền ở ranh giới hệ thống.

## 9. Kiểm tra ranh giới che giấu thông tin

Có thể đánh giá một thành phần qua các bước sau:

1. Liệt kê trạng thái, cấu trúc và quyết định triển khai mà thành phần sở hữu.
2. Xác định thao tác nào bên ngoài thực sự cần để hoàn thành công việc.
3. Công bố hợp đồng có kiểu dữ liệu và ngữ nghĩa rõ ràng.
4. Kiểm tra các giá trị đầu vào có bị lưu bằng tham chiếu mà bên gọi vẫn sửa được không.
5. Kiểm tra giá trị đầu ra có làm lộ collection, mảng hoặc đối tượng con có thể thay đổi không.
6. Thử thay đổi cấu trúc nội bộ trong khi giữ nguyên hợp đồng; xác định các bên sử dụng có phải sửa không.
7. Viết kiểm thử cho hành vi công khai và các bất biến cần được bảo vệ.

Một số câu hỏi đánh giá nhanh:

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Bên ngoài có thể tự sửa trạng thái nội bộ không? | Mọi thay đổi trạng thái đi qua hành vi có kiểm soát |
| Getter có trả về tham chiếu có thể thay đổi không? | Không làm lộ trạng thái; dùng giá trị bất biến hoặc bản sao phù hợp |
| API có công bố cấu trúc lưu trữ không cần thiết không? | Bên gọi chỉ thấy khái niệm và hành vi cần thiết |
| Có thể thay list bằng map mà không sửa bên gọi không? | Có, nếu cấu trúc và thứ tự không phải hợp đồng công khai |
| Bên gọi có phụ thuộc vào kiểu riêng của nhà cung cấp không? | Chi tiết đó được cô lập trong adapter |
| Quy tắc bảo vệ bất biến có ở một nơi rõ ràng không? | Thành phần sở hữu dữ liệu cũng sở hữu hành vi cập nhật hợp lệ |

Kiểm thử đơn vị nên xác nhận hành vi và bất biến của thành phần. Kiểm thử hợp đồng nên xác nhận bên sử dụng có thể dựa vào API đã công bố. Kiểm thử tích hợp xác nhận adapter và hệ thống bên ngoài trao đổi đúng dữ liệu. Khi cần thay cấu trúc nội bộ, có thể chạy lại các kiểm thử hợp đồng để chứng minh thay đổi không làm thay đổi hành vi được công bố.

## 10. Những sai lầm thường gặp

**Chỉ đặt trường ở chế độ `private`.** Nếu getter trả về đối tượng mutable hoặc collection nội bộ, bên ngoài vẫn có thể thay đổi trạng thái. Hãy kiểm tra đường đi của tham chiếu, không chỉ modifier của trường.

**Công khai mọi getter và setter.** API kiểu này có thể biến một thành phần thành túi dữ liệu thụ động, để quy tắc nghiệp vụ bị phân tán ở nơi gọi. Hãy cung cấp hành vi theo ý định và bảo vệ bất biến tại nơi sở hữu dữ liệu.

**Trả về kiểu triển khai cụ thể.** Nếu API trả về `ArrayList`, `HashMap` hoặc entity ORM nội bộ, bên gọi có thể phụ thuộc vào chi tiết không cần thiết. Dùng kiểu hợp đồng có ngữ nghĩa phù hợp.

**Ẩn cả thông tin mà bên sử dụng cần.** Che giấu không có nghĩa làm API khó dùng hoặc buộc bên gọi gọi nhiều lần để lấy dữ liệu. Hãy công bố những truy vấn và hành vi cần thiết, với bảo đảm rõ ràng.

**Dùng interface nhưng để lộ mô hình nội bộ.** Một interface không giúp giảm liên kết nếu chữ ký của nó chứa kiểu dữ liệu riêng của nhà cung cấp hoặc cấu trúc persistence. Hãy định nghĩa hợp đồng theo nhu cầu nghiệp vụ.

**Nhầm đóng gói với phân quyền người dùng.** Phạm vi truy cập của ngôn ngữ không thay thế xác thực, phân quyền hoặc kiểm tra quyền sở hữu dữ liệu ở tầng ứng dụng.

## Kết luận

Giới hạn quyền truy cập vào trạng thái và cấu trúc nội bộ giúp mỗi thành phần tự bảo vệ dữ liệu, bất biến và quyết định triển khai của mình. Hãy công bố hợp đồng thể hiện khả năng bên ngoài cần, giữ tham chiếu mutable trong quyền kiểm soát, dùng kiểu dữ liệu ổn định và kiểm thử hành vi tại ranh giới. Khi cấu trúc nội bộ có thể thay đổi mà bên sử dụng vẫn làm việc qua cùng hợp đồng, tác động dây chuyền giảm và khả năng bảo trì được cải thiện.
