# Đánh giá sao chép dữ liệu so với dùng chung tham chiếu

Khi hai thành phần cần cùng một dữ liệu, có hai cách phổ biến để chia sẻ nó: tạo một bản sao dành riêng cho consumer hoặc truyền tham chiếu đến cùng một đối tượng. Lựa chọn này ảnh hưởng trực tiếp đến quyền sở hữu dữ liệu, khả năng thay đổi độc lập, tính nhất quán, an toàn luồng và chi phí bộ nhớ.

Ví dụ, một dịch vụ gửi thông báo cần thông tin đơn hàng. Nó có thể nhận một snapshot bất biến gồm mã đơn, người nhận và tổng tiền; hoặc nhận tham chiếu đến đối tượng Order đang được quản lý bởi module đơn hàng. Cách thứ nhất tạo ranh giới dữ liệu rõ và giúp notification service hoạt động độc lập. Cách thứ hai tránh sao chép và cho phép đọc cùng một trạng thái trong tiến trình, nhưng consumer có thể vô tình phụ thuộc vào vòng đời hoặc trạng thái mutable của object do module khác sở hữu.

Không có lựa chọn đúng cho mọi tình huống. **Sao chép dữ liệu** phù hợp khi cần snapshot, ownership độc lập hoặc ranh giới giao tiếp ổn định. **Dùng chung tham chiếu** có thể phù hợp khi các thành phần thực sự cùng sở hữu một đối tượng trong một phạm vi được kiểm soát, cần identity liên tục hoặc chi phí copy quá lớn. Điều quan trọng là xác định ai được sửa dữ liệu, ai chịu trách nhiệm về vòng đời, consumer cần trạng thái tại thời điểm nào và hợp đồng có cho phép thay đổi đó hay không.

Trong thiết kế liên kết lỏng, tránh chia sẻ mutable reference qua ranh giới chỉ vì nó tiện. Hãy chọn cơ chế dựa trên semantics và quyền sở hữu, rồi kiểm tra chi phí hiệu năng bằng số liệu thực tế.

## 1. Phân biệt giá trị, đối tượng và tham chiếu

Một biến có thể chứa giá trị trực tiếp hoặc tham chiếu đến một đối tượng. Khi gán một biến tham chiếu cho biến khác, hai biến có thể trỏ đến cùng một object:

~~~java
Order order = new Order("ORD-100", OrderStatus.PENDING);
Order shared = order;

shared.markPaid();

System.out.println(order.status()); // PAID
~~~

Không có bản sao Order được tạo. Cả hai biến cùng quan sát một object; thay đổi thông qua một tham chiếu được nhìn thấy qua tham chiếu còn lại. Đây là **aliasing**.

Nếu tạo một snapshot mới:

~~~java
OrderSnapshot snapshot = new OrderSnapshot(
        order.id(),
        order.status());

order.markCancelled();

System.out.println(snapshot.status()); // PAID
System.out.println(order.status());    // CANCELLED
~~~

Snapshot giữ giá trị tại thời điểm tạo. Thay đổi object nguồn không tự động cập nhật bản sao.

Hai cách này biểu đạt hai hợp đồng khác nhau:

- Tham chiếu chung: consumer đang nhìn vào cùng một object có identity và có thể quan sát các thay đổi tiếp theo.
- Bản sao: consumer nhận dữ liệu độc lập theo thời điểm tạo; object nguồn và bản sao có vòng đời riêng.

Cần phân biệt copy với serialization. Serialization thường tạo một biểu diễn dữ liệu để truyền hoặc lưu; deserialize tạo object mới ở phía nhận. Nhưng nếu hai object được nối lại với cùng một cache hoặc store, chúng vẫn có thể quan sát dữ liệu chung qua một cơ chế khác.

## 2. Sao chép dữ liệu tạo quyền sở hữu rõ hơn

Khi provider tạo một DTO bất biến cho consumer, provider quyết định dữ liệu nào được công bố. Consumer nhận một giá trị có thể lưu, chuyển tiếp hoặc xử lý mà không cần truy cập entity nội bộ.

Ví dụ:

~~~java
public record OrderNotification(
        OrderId orderId,
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {
}

interface NotificationPort {
    void sendOrderConfirmation(OrderNotification notification);
}
~~~

Application service tạo snapshot tại ranh giới:

~~~java
Order order = orders.get(orderId);

OrderNotification notification =
        new OrderNotification(
                order.id(),
                order.customerName(),
                order.customerEmail(),
                order.total(),
                clock.instant());

notificationPort.sendOrderConfirmation(notification);
~~~

Notification adapter chỉ nhận những trường cần thiết. Nó không thể gọi setter trên Order, tải thêm relation hoặc thay đổi trạng thái đơn hàng. Nếu aggregate được tái cấu trúc, mapping tại boundary hấp thụ thay đổi.

Sao chép theo hợp đồng còn giúp:

- Giới hạn dữ liệu nhạy cảm được chia sẻ.
- Tránh consumer giữ tham chiếu đến object có vòng đời ngắn.
- Giảm phụ thuộc vào class nội bộ hoặc ORM entity.
- Kiểm thử bằng fixture nhỏ và xác định.
- Tạo snapshot có thể ghi log hoặc lưu để đối soát theo chính sách.
- Truyền dữ liệu qua thread, queue hoặc process khác dễ hơn.

Bản sao có giá trị khi dữ liệu cần được sở hữu độc lập. Tuy nhiên, bản sao cũng tạo trách nhiệm cập nhật hoặc chấp nhận dữ liệu cũ; điều đó phải được thể hiện trong semantics.

## 3. Dùng chung tham chiếu giữ identity và trạng thái liên tục

Có trường hợp nhiều thành phần trong cùng một boundary cần thao tác trên cùng một đối tượng. Ví dụ, các entity thuộc một aggregate có thể giữ tham chiếu đến cùng một value object hoặc entity con trong một domain model được quản lý.

~~~java
final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    void add(Product product, Quantity quantity) {
        lines.add(new CartLine(product.id(), quantity));
    }

    Money total(PriceCatalog catalog) {
        return lines.stream()
                .map(line -> catalog.priceOf(line.productId())
                        .multiply(line.quantity()))
                .reduce(Money.zero(), Money::add);
    }
}
~~~

Trong một aggregate, các phương thức có thể thao tác trên cùng trạng thái để bảo vệ invariant. Không cần tạo bản sao toàn bộ aggregate mỗi lần gọi một phương thức nội bộ. Identity của entity cũng có ý nghĩa: hai tham chiếu đến cùng Customer entity biểu diễn cùng một khách hàng trong persistence context.

Shared reference có thể hữu ích khi:

- Các object nằm trong cùng một aggregate hoặc một boundary sở hữu rõ.
- Một identity duy nhất cần được duy trì trong một unit of work.
- Nhiều thao tác cần phối hợp trên cùng trạng thái mutable.
- Dữ liệu rất lớn và copy lặp lại gây chi phí đáng kể.
- Một cache hoặc object registry có chủ sở hữu và chính sách đồng bộ rõ ràng.
- Framework yêu cầu identity map hoặc quản lý vòng đời object.

Nhưng tham chiếu chung không tự tạo ra một hợp đồng tốt. Nếu module khác nhận entity mutable và gọi setter trực tiếp, nó có thể phá invariant của aggregate. Vì vậy, ngay cả khi dùng chung identity, hãy giới hạn quyền truy cập bằng phương thức có ý nghĩa, interface nhỏ và encapsulation.

## 4. Aliasing và shared mutable state là nguồn rủi ro

Aliasing trở nên nguy hiểm khi nhiều thành phần có thể sửa cùng một object mà không biết nhau. Ví dụ:

~~~java
final class OrderService {
    private final List<OrderLine> lines;

    OrderService(List<OrderLine> lines) {
        this.lines = lines;
    }

    List<OrderLine> lines() {
        return lines;
    }
}
~~~

Caller giữ danh sách truyền vào constructor và có thể sửa nó sau khi OrderService được tạo:

~~~java
List<OrderLine> source = new ArrayList<>();
source.add(new OrderLine("SKU-1", 1));

OrderService service = new OrderService(source);

source.clear(); // Thay đổi trạng thái mà service đang dùng.
~~~

Consumer gọi lines() cũng có thể sửa trực tiếp collection nội bộ. Trạng thái của service vì vậy phụ thuộc vào hành động bên ngoài.

Đây là shared mutable state: nhiều nơi có khả năng đọc/ghi cùng trạng thái. Các rủi ro gồm:

- Thay đổi bất ngờ từ caller hoặc consumer.
- Invariant bị phá vỡ ngoài phương thức kiểm soát.
- Race condition khi nhiều thread cùng truy cập.
- Test ảnh hưởng lẫn nhau vì dùng chung fixture mutable.
- Lỗi khó tái hiện phụ thuộc thứ tự thao tác.
- Khó xác định ai chịu trách nhiệm cập nhật và cleanup.

Nếu không cần chia sẻ mutation, hãy sao chép đầu vào và công bố view không thể sửa:

~~~java
final class OrderService {
    private final List<OrderLine> lines;

    OrderService(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    List<OrderLine> lines() {
        return lines;
    }
}
~~~

List.copyOf tạo collection không thể sửa qua tham chiếu trả về. Tuy nhiên, đây là **shallow copy**: nếu phần tử OrderLine mutable, caller vẫn có thể sửa object phần tử mà cả hai bên cùng tham chiếu. Cần chọn phần tử bất biến hoặc sao chép sâu khi semantics yêu cầu.

## 5. Phân biệt shallow copy và deep copy

Sao chép không phải lúc nào cũng tạo ra một object graph độc lập hoàn toàn.

### Shallow copy

Shallow copy tạo object ngoài mới nhưng các trường tham chiếu bên trong vẫn trỏ đến object cũ:

~~~java
final class CustomerProfile {
    String name;
    Address address;

    CustomerProfile shallowCopy() {
        CustomerProfile copy = new CustomerProfile();
        copy.name = this.name;
        copy.address = this.address;
        return copy;
    }
}
~~~

Sau khi copy, hai profile có object ngoài khác nhau nhưng cùng tham chiếu Address. Sửa địa chỉ thông qua một profile có thể được nhìn thấy ở profile kia.

Shallow copy phù hợp khi các trường bên trong là immutable hoặc khi chia sẻ identity của các object con là chủ đích.

### Deep copy

Deep copy tạo các object con độc lập theo quy tắc đã xác định:

~~~java
final class CustomerProfile {
    String name;
    Address address;

    CustomerProfile deepCopy() {
        CustomerProfile copy = new CustomerProfile();
        copy.name = this.name;
        copy.address = this.address == null
                ? null
                : this.address.copy();
        return copy;
    }
}
~~~

Deep copy phù hợp khi consumer cần sửa object graph độc lập. Nhưng nó có thể tốn CPU, bộ nhớ và phức tạp nếu graph có cycle, identity dùng chung, lazy relation hoặc object ngoài không thể sao chép.

Không nên triển khai deep copy bằng cách serialize rồi deserialize một cách tùy tiện. Cách đó có thể bỏ mất transient state, thay đổi identity, yêu cầu mọi object có thể serialize và làm khó xử lý version. Hãy xác định rõ object nào cần copy, trường nào được chia sẻ và trường nào phải được tái tạo.

## 6. Immutable object giúp chia sẻ an toàn hơn

Nếu một object không thể thay đổi sau khi tạo, nhiều consumer có thể giữ cùng tham chiếu mà không lo một bên làm thay đổi trạng thái quan sát của bên khác.

~~~java
public record Address(
        String street,
        String city,
        String postalCode,
        String countryCode) {
}
~~~

Address chỉ chứa các giá trị bất biến nên có thể chia sẻ tham chiếu an toàn trong phạm vi phù hợp. Không cần copy một value object immutable chỉ để tránh aliasing vì không có mutation để lan truyền.

Tuy nhiên, record trong Java chỉ tạo bất biến nông ở cấp component reference. Nếu record chứa một List mutable, list vẫn có thể bị sửa:

~~~java
public record OrderSnapshot(List<OrderLine> lines) {
}
~~~

Cần bảo vệ collection và phần tử:

~~~java
public record OrderSnapshot(List<OrderLineSnapshot> lines) {
    public OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
~~~

Ví dụ này an toàn hơn nếu OrderLineSnapshot cũng immutable. Nếu phần tử mutable, cần map sang snapshot bất biến hoặc sao chép phần tử theo semantics.

Immutable object có thể được chia sẻ giữa thread và module dễ hơn, giảm nhu cầu lock và defensive copy. Nhưng immutable không có nghĩa dữ liệu luôn mới; snapshot immutable vẫn có thể cũ so với nguồn.

## 7. Defensive copy bảo vệ encapsulation

Defensive copy là kỹ thuật sao chép dữ liệu ở ranh giới để bên nhận không thể sửa trạng thái nội bộ của bên sở hữu.

Khi nhận collection:

~~~java
final class PricingRules {
    private final List<DiscountRule> rules;

    PricingRules(List<DiscountRule> rules) {
        this.rules = List.copyOf(rules);
    }
}
~~~

Khi trả về mảng:

~~~java
final class SecretBytes {
    private final byte[] value;

    SecretBytes(byte[] value) {
        this.value = value.clone();
    }

    byte[] copyValue() {
        return value.clone();
    }
}
~~~

Mảng là mutable nên trả trực tiếp value sẽ để caller sửa nội dung nội bộ. clone() tạo bản sao mới ở cả đầu vào và đầu ra.

Defensive copy hữu ích cho:

- Mảng byte chứa dữ liệu nhị phân.
- Collection được sở hữu riêng.
- Cấu trúc cấu hình mutable.
- Date hoặc object legacy mutable.
- Request object nhận từ caller.
- Dữ liệu cần snapshot trước khi đưa vào background task.

Không nên copy mọi object vô điều kiện. Với object lớn và immutable, copy có thể chỉ tăng chi phí mà không tăng an toàn. Hãy xác định liệu caller có thể sửa object hay không và liệu quyền sở hữu có cần được chuyển giao.

## 8. Quyền sở hữu và vòng đời quan trọng hơn số lượng bản sao

Trước khi chọn copy hay shared reference, hãy trả lời ba câu hỏi:

1. **Ai sở hữu dữ liệu?** Thành phần nào có quyền thay đổi và chịu trách nhiệm bảo vệ invariant?
2. **Ai quản lý vòng đời?** Object tồn tại đến khi nào, ai có thể giữ tham chiếu và khi nào nó được giải phóng?
3. **Consumer cần semantics nào?** Snapshot tại thời điểm gọi, trạng thái mới nhất hay identity liên tục?

Ví dụ, repository trả về một domain entity được quản lý trong transaction. Application service có thể dùng entity đó trong unit of work để thay đổi trạng thái rồi lưu. Nhưng notification adapter nên nhận snapshot dữ liệu cần gửi, không giữ entity sau khi transaction kết thúc.

Một quy tắc thực hành:

- Cùng owner, cùng lifecycle, cùng invariant: có thể dùng chung tham chiếu có kiểm soát.
- Khác owner hoặc khác lifecycle: ưu tiên contract/value riêng.
- Consumer chỉ đọc và object immutable: chia sẻ tham chiếu có thể an toàn.
- Consumer cần chỉnh sửa độc lập: copy hoặc tạo command mới.
- Consumer cần snapshot lịch sử: copy dữ liệu tại thời điểm sự kiện.
- Consumer cần trạng thái hiện tại: dùng query/read port rõ ràng.

Ownership rõ ràng giúp tránh việc hai module cùng nghĩ rằng mình có quyền sửa hoặc xóa một object.

## 9. Snapshot và shared reference có semantics thời gian khác nhau

Một snapshot trả lời câu hỏi: "Dữ liệu đúng như thế nào tại thời điểm được chụp?"

Một shared reference mutable trả lời câu hỏi: "Object này đang có trạng thái nào khi tôi đọc nó?" Trạng thái có thể thay đổi giữa hai lần đọc.

Ví dụ:

~~~java
OrderSnapshot snapshot = order.toSnapshot();
OrderReference reference = new OrderReference(order);

order.markShipped();

snapshot.status();   // Có thể vẫn là PAID.
reference.status();  // Có thể là SHIPPED.
~~~

Đây không chỉ là khác biệt kỹ thuật. Nó là khác biệt nghiệp vụ.

Snapshot phù hợp với:

- Event lịch sử.
- Audit record.
- Báo cáo tại thời điểm chốt.
- Email hoặc chứng từ cần giữ nội dung đã phát.
- Background job cần đầu vào ổn định.
- Dữ liệu gửi sang process hoặc hệ thống khác.

Query hoặc shared reference phù hợp với:

- Màn hình cần trạng thái hiện tại.
- Một use case trong cùng unit of work.
- Cache có chính sách invalidation rõ.
- Thành phần cùng thao tác trên aggregate trong một boundary.

Nếu consumer cần snapshot nhưng chỉ nhận ID để truy vấn sau, dữ liệu có thể đã đổi. Nếu consumer cần trạng thái mới nhất nhưng chỉ giữ snapshot, nó có thể hiển thị dữ liệu cũ. Hợp đồng phải ghi rõ thời điểm và semantics.

## 10. Sao chép qua ranh giới process và module

Trong giao tiếp qua mạng hoặc message broker, tham chiếu object trong bộ nhớ không thể được chia sẻ trực tiếp giữa hai process thông thường. Dữ liệu phải được biểu diễn thành payload, truyền đi và tái tạo thành object ở phía nhận.

Ví dụ event:

~~~java
public record OrderShippedEvent(
        EventId eventId,
        OrderId orderId,
        ShipmentId shipmentId,
        Instant shippedAt,
        List<ShippedLine> lines) {
}
~~~

Producer tạo snapshot event rồi serialize. Consumer nhận một bản biểu diễn và tạo object riêng. Đây là copy qua ranh giới phân tán.

Lợi ích:

- Producer và consumer không cần cùng runtime object.
- Contract có thể version và kiểm tra độc lập.
- Consumer có thể xử lý bất đồng bộ.
- Payload có thể được lưu để replay hoặc audit.
- Consumer không thể sửa object đang nằm trong bộ nhớ producer.

Chi phí và rủi ro:

- Serialization/deserialization tốn CPU.
- Payload lớn tăng network và storage.
- Dữ liệu snapshot có thể cũ khi consumer xử lý.
- Schema thay đổi cần compatibility policy.
- Nhiều bản sao có thể tạo dữ liệu cá nhân tồn tại ở nhiều nơi.

Không nên cố tạo "shared reference" phân tán bằng cách đưa pointer, object ID hoặc remote proxy rồi giả định nó giống tham chiếu trong cùng JVM. Remote reference có latency, lỗi mạng, timeout, availability và consistency khác hẳn object local. Hãy coi nó là một hợp đồng giao tiếp qua mạng.

## 11. Cân nhắc hiệu năng: bộ nhớ, CPU và latency

Copy có chi phí. Một bản sao có thể cần cấp phát object, sao chép collection, chuyển đổi kiểu hoặc serialize payload. Nếu dữ liệu lớn và được copy nhiều lần trong đường xử lý nóng, garbage collection và memory pressure có thể tăng.

Shared reference tránh một số cấp phát và cho phép nhiều consumer đọc cùng object. Nhưng nó cũng có chi phí:

- Đồng bộ hóa nếu object mutable được chia sẻ giữa thread.
- Cache invalidation nếu object được lưu lâu.
- Lock contention nếu nhiều consumer cùng sửa.
- Khó phân vùng dữ liệu và scale-out.
- Consumer có thể giữ reference lâu hơn lifecycle dự kiến.
- Thay đổi một nơi có thể gây side effect ở nơi khác.

Một số tiêu chí đo:

| Chỉ số | Khi copy | Khi chia sẻ tham chiếu |
|---|---|---|
| Allocation rate | Có thể tăng | Có thể giảm |
| Heap retention | Nhiều snapshot có thể giữ dữ liệu lâu | Reference dài hạn có thể giữ object graph |
| CPU | Copy/map/serialize có chi phí | Có thể giảm copy nhưng tăng synchronization |
| Latency | Có thể tăng ở payload lớn | Có thể giảm copy local |
| Contention | Thường giảm nếu snapshot immutable | Có thể tăng với shared mutable object |
| Debugging | Dễ theo dõi snapshot theo thời điểm | Khó theo dõi mutation từ nhiều alias |

Đừng tối ưu dựa trên cảm giác. Đo allocation, heap profile, throughput, latency và contention với workload đại diện. Nếu copy là nút thắt, có thể cân nhắc immutable structure, structural sharing, copy-on-write hoặc truyền projection nhỏ hơn thay vì chia sẻ toàn bộ object mutable.

## 12. Structural sharing và copy-on-write

Có các kỹ thuật trung gian giữa deep copy toàn bộ và shared mutable reference.

**Structural sharing** cho phép các phiên bản dữ liệu bất biến dùng chung những phần không thay đổi. Khi tạo phiên bản mới, chỉ những node cần sửa mới được tạo lại. Các cấu trúc persistent collection thường dùng kỹ thuật này.

**Copy-on-write** giữ dữ liệu chung khi chỉ đọc; khi một bên cần sửa, nó tạo bản sao trước rồi thay đổi bản sao. Cách này hữu ích khi đọc nhiều, ghi ít, nhưng cần kiểm tra chi phí copy tại thời điểm ghi và semantics khi nhiều writer đồng thời.

Ví dụ khái niệm:

~~~java
List<String> original = List.of("A", "B", "C");
List<String> updated = new ArrayList<>(original);
updated.add("D");
~~~

Danh sách mới được tạo trước khi sửa, còn danh sách cũ không đổi. Đây là cách đơn giản để tạo snapshot, không phải persistent collection có structural sharing.

Copy-on-write không tự giải quyết mọi vấn đề đồng thời. Nếu nhiều thread cùng thay thế một reference, vẫn cần atomic update hoặc synchronization phù hợp. Nếu copy chứa phần tử mutable, aliasing bên trong vẫn tồn tại.

Chọn kỹ thuật này khi profile cho thấy copy là chi phí đáng kể và workload phù hợp; không nên thêm complexity trước khi có nhu cầu đo được.

## 13. Đồng bộ hóa khi chia sẻ mutable reference giữa thread

Một object mutable được nhiều thread dùng chung cần quy tắc an toàn luồng. Nếu không, hai thao tác có thể xen kẽ và tạo trạng thái không hợp lệ.

~~~java
final class SharedCounter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
~~~

value++ không phải thao tác nguyên tử. Nhiều thread có thể ghi đè kết quả của nhau. Có thể dùng AtomicInteger, lock hoặc thiết kế không chia sẻ mutation.

~~~java
final class SharedCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int value() {
        return value.get();
    }
}
~~~

Tuy nhiên, atomic field không làm toàn bộ object graph trở nên thread-safe. Nếu invariant gồm nhiều trường phải thay đổi cùng lúc, cần lock hoặc một thao tác nguyên tử ở cấp trạng thái.

Một cách khác là chuyển snapshot bất biến giữa thread:

~~~java
record PricingSnapshot(
        Money total,
        Instant calculatedAt,
        long version) {}
~~~

Thread nhận snapshot chỉ đọc và không tranh chấp mutation. Nếu cần cập nhật, nó gửi command đến owner thay vì sửa object của owner trực tiếp.

## 14. Cache và shared reference

Cache thường dùng chung object để tránh tải hoặc tính toán lại. Điều này có thể hiệu quả, nhưng cần xác định:

- Cache giữ object mutable hay immutable?
- Ai được sửa object sau khi lấy từ cache?
- Cache trả trực tiếp reference hay defensive copy?
- Khi dữ liệu đổi, cache invalidation hoặc refresh diễn ra thế nào?
- Có thể giữ reference sau khi entry hết hạn không?
- Nhiều thread cùng đọc/ghi có bảo đảm an toàn không?

Ví dụ cache trả object mutable:

~~~java
CustomerProfile profile = cache.get(customerId);
profile.setDisplayName("New Name");
~~~

Nếu cache trả chính object đang lưu, caller đã sửa dữ liệu cache mà không qua API cập nhật. Consumer khác có thể nhìn thấy thay đổi không mong muốn.

Có thể lưu immutable value:

~~~java
record CustomerProfileSnapshot(
        CustomerId id,
        DisplayName displayName,
        long version) {}
~~~

Cache có thể chia sẻ cùng snapshot immutable. Khi cập nhật, owner tạo snapshot mới và thay entry. Consumer giữ snapshot cũ vẫn thấy dữ liệu cũ, vì vậy version hoặc TTL có thể cần thiết nếu freshness quan trọng.

Không nên trả reference đến internal mutable map/list của cache. Hãy công bố API lookup, update, invalidate và version rõ ràng.

## 15. Persistence context và identity map

ORM như JPA thường dùng persistence context để quản lý identity của entity trong một transaction. Khi cùng một entity được truy vấn nhiều lần bằng cùng khóa trong cùng persistence context, ORM thường trả cùng managed instance.

Điều này giúp:

- Duy trì identity trong unit of work.
- Theo dõi thay đổi để flush.
- Tránh tải nhiều object đại diện cho cùng một row trong cùng context.
- Bảo đảm các thao tác trong transaction nhìn thấy cùng trạng thái managed theo quy tắc ORM.

Nhưng managed entity không nên được giữ tùy tiện sau transaction hoặc đưa cho module khác sửa trực tiếp. Khi entity detached, lazy relation có thể không tải được; khi object còn managed, thay đổi ngoài dự kiến có thể được flush.

Tại application boundary, có thể map entity sang DTO snapshot trước khi trả ra ngoài:

~~~java
OrderDetailsResponse response =
        orderMapper.toDetailsResponse(order);
~~~

Không nên dùng entity ORM như DTO API. Identity map là cơ chế nội bộ của persistence context, không phải lý do để chia sẻ entity mutable khắp ứng dụng.

## 16. Đánh giá theo trường hợp sử dụng

Bảng sau giúp chọn cách phù hợp:

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Truyền thông tin từ domain sang email adapter | Snapshot DTO bất biến | Consumer chỉ cần một tập trường ổn định |
| Nhiều entity trong cùng aggregate | Shared reference có kiểm soát | Cùng owner và invariant |
| Trả kết quả API cho caller | DTO/serialization copy | Tách API contract khỏi entity nội bộ |
| Event lịch sử | Snapshot event | Giữ dữ liệu tại thời điểm xảy ra |
| Màn hình cần trạng thái mới nhất | Query/read port | Freshness được xác định tại lúc đọc |
| Cấu hình dùng chung | Immutable configuration | Nhiều consumer đọc an toàn |
| Cache object mutable | Tránh trả trực tiếp reference; dùng immutable value hoặc API có kiểm soát | Bảo vệ ownership và consistency |
| Dữ liệu lớn trong thuật toán nội bộ | Có thể chia sẻ reference nếu lifecycle và thread safety rõ | Tránh copy tốn kém không cần thiết |
| Background job | Snapshot hoặc command bất biến | Không phụ thuộc object mutable của request thread |
| ORM entity trong transaction | Shared managed reference trong persistence boundary | Identity map và dirty tracking |

Đây là gợi ý ban đầu, không phải quy tắc cứng. Hãy đánh giá semantics, lifecycle, ownership và profile thực tế trước khi chọn.

## 17. Những sai lầm thường gặp

- **Chia sẻ mutable object giữa module:** consumer có thể sửa trạng thái ngoài quyền sở hữu.
- **Giả định truyền reference nghĩa là truyền snapshot:** cả hai bên có thể thấy mutation mới.
- **Dùng shallow copy khi phần tử vẫn mutable:** object graph vẫn có aliasing.
- **Deep copy toàn bộ graph không cần thiết:** tăng CPU, allocation và độ phức tạp.
- **Trả collection nội bộ trực tiếp:** caller có thể sửa cấu trúc dữ liệu của owner.
- **Cho rằng record tự động immutable sâu:** component như List hoặc object mutable vẫn có thể bị sửa.
- **Copy dữ liệu chỉ để tránh chia sẻ object immutable:** tạo chi phí mà không tăng an toàn.
- **Giữ reference sau khi transaction hoặc request kết thúc:** object có thể detached hoặc giữ tài nguyên quá lâu.
- **Dùng remote proxy như shared reference local:** bỏ qua latency, timeout và lỗi mạng.
- **Không xác định snapshot time:** consumer không biết dữ liệu phản ánh thời điểm nào.
- **Trả object mutable từ cache:** thay đổi ngoài ý muốn lan tới consumer khác.
- **Thêm lock để chữa mọi vấn đề shared state:** có thể tạo contention và deadlock mà ownership vẫn mơ hồ.
- **Tối ưu copy trước khi đo:** tăng complexity mà không cải thiện bottleneck thực tế.

## 18. Quy trình lựa chọn copy hay shared reference

Khi hai thành phần cần dùng chung dữ liệu, hãy đánh giá theo trình tự:

1. **Xác định owner:** module nào chịu trách nhiệm về dữ liệu và invariant?
2. **Xác định lifecycle:** object tồn tại trong request, transaction, process hay lâu hơn?
3. **Xác định semantics thời gian:** consumer cần snapshot hay trạng thái mới nhất?
4. **Kiểm tra mutation:** ai có thể sửa object hoặc các phần tử bên trong?
5. **Kiểm tra identity:** consumer có cần cùng identity hay chỉ cần cùng giá trị?
6. **Chọn hợp đồng:** immutable value/DTO, command/query, managed reference hoặc API truy cập có kiểm soát.
7. **Xác định độ sâu copy:** shallow đủ chưa, có phần tử mutable, cycle hoặc identity dùng chung không?
8. **Đánh giá thread safety:** có chia sẻ giữa thread hoặc async task không?
9. **Đo hiệu năng:** allocation, heap retention, latency, throughput và contention.
10. **Kiểm thử boundary:** mutation không được phép, snapshot semantics, consistency và serialization.
11. **Ghi rõ chính sách:** ownership, version, freshness, invalidation và cách cập nhật.

Nếu chưa trả lời được ai sở hữu object hoặc consumer cần snapshot tại thời điểm nào, chưa nên công bố shared mutable reference qua ranh giới.

## 19. Checklist

- [ ] Owner và lifecycle của dữ liệu được xác định.
- [ ] Consumer biết mình nhận snapshot hay trạng thái có thể thay đổi.
- [ ] Shared mutable reference chỉ nằm trong boundary có quyền sở hữu rõ.
- [ ] API không trả trực tiếp internal mutable collection hoặc array.
- [ ] Constructor bảo vệ dữ liệu đầu vào bằng copy khi cần.
- [ ] Shallow copy và deep copy được phân biệt theo cấu trúc object graph.
- [ ] Object immutable có thể được chia sẻ mà không copy thừa.
- [ ] Record không chứa mutable component chưa được bảo vệ.
- [ ] Snapshot event/report/audit phản ánh đúng thời điểm cần lưu.
- [ ] Consumer cần trạng thái mới nhất dùng query contract rõ.
- [ ] Shared reference giữa thread có chiến lược thread safety.
- [ ] Cache có chính sách ownership, freshness và invalidation.
- [ ] ORM managed entity không bị giữ hoặc chia sẻ tùy tiện ngoài transaction.
- [ ] Copy/serialization không làm lộ dữ liệu nhạy cảm.
- [ ] Chi phí copy và chia sẻ được đánh giá bằng profile thực tế.
- [ ] Test xác minh aliasing, mutation, snapshot và consistency.

Đánh giá sao chép dữ liệu so với dùng chung tham chiếu là quyết định về ownership và semantics trước khi là quyết định hiệu năng. Copy tạo snapshot độc lập và giúp ranh giới consumer rõ hơn; shared reference giữ identity và có thể tránh cấp phát khi các thành phần cùng sở hữu object trong một phạm vi được kiểm soát. Immutable object thường cho phép chia sẻ an toàn, còn mutable reference đòi hỏi quy tắc quyền sửa, lifecycle và đồng bộ hóa. Khi chọn dựa trên thời điểm dữ liệu, quyền sở hữu và chi phí đã đo, hệ thống giữ được liên kết lỏng mà không tạo ra các bản sao hoặc cơ chế chia sẻ phức tạp không cần thiết.

