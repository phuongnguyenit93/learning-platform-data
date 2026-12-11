# Phân biệt truyền tham chiếu với trao quyền thay đổi dữ liệu

Khi truyền một đối tượng cho thành phần khác, bên nhận có thể nhận được một tham chiếu tới cùng đối tượng mà bên gọi đang giữ. Điều đó tạo ra khả năng hai bên cùng quan sát một trạng thái. Nhưng việc nhận được tham chiếu không tự động có nghĩa bên nhận được quyền sửa trạng thái đó. Quyền đọc, quyền thay đổi và quyền sở hữu dữ liệu là những điều cần được thiết kế và công bố rõ trong hợp đồng.

Nếu một thành phần có thể sửa dữ liệu dùng chung mà các thành phần khác đang dựa vào, thay đổi có thể lan ra ngoài phạm vi lời gọi. Một thao tác tưởng như chỉ tính toán có thể vô tình sửa danh sách đầu vào; một module có thể giữ tham chiếu và thay đổi object sau khi caller đã tiếp tục xử lý; hai luồng có thể ghi đồng thời vào cùng trạng thái. Những tình huống này làm tăng coupling và khiến hành vi khó dự đoán.

Trong thiết kế liên kết lỏng, cần xác định rõ dữ liệu được chia sẻ để đọc, được phép sửa trong phạm vi nào, hay được chuyển quyền sở hữu. Sau bài học này, bạn có thể:

- Phân biệt việc truyền tham chiếu với việc trao quyền thay đổi đối tượng.
- Giải thích aliasing và rủi ro khi nhiều thành phần cùng giữ tham chiếu tới trạng thái mutable.
- Chọn hợp đồng dữ liệu chỉ đọc, bất biến, bản sao hoặc chuyển quyền sở hữu phù hợp.
- Tránh làm lộ trạng thái nội bộ qua collection hoặc object mutable.
- Kiểm thử để xác minh bên nhận không thay đổi dữ liệu ngoài quyền được cấp.

## 1. Truyền tham chiếu không đồng nghĩa với trao quyền sửa đổi

Giả sử một ứng dụng có danh sách các dòng hàng của đơn hàng. `CheckoutService` truyền danh sách cho `DiscountCalculator` để tính mức giảm giá:

```java
final class DiscountCalculator {
    Money calculate(List<OrderLine> lines) {
        // Tính tổng giá trị các dòng hàng.
        return ...;
    }
}
```

Nếu `OrderLine` là mutable và danh sách cũng có thể sửa, bên nhận có thể gọi `lines.clear()`, xóa phần tử hoặc thay đổi số lượng của một dòng hàng. Caller vẫn giữ tham chiếu tới cùng danh sách và sẽ nhìn thấy các thay đổi đó.

Trong Java, tham số object được truyền theo giá trị: giá trị được sao chép là tham chiếu tới object. Caller và callee có thể cùng trỏ tới một object, nhưng việc gán lại biến tham số trong callee không làm biến tham chiếu của caller trỏ sang object khác. Điều quan trọng là cả hai bên có thể quan sát cùng trạng thái object nếu callee gọi các thao tác làm thay đổi object đó.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
change(names);

void change(List<String> values) {
    values.add("Chi");          // Sửa object mà caller đang giữ.
    values = new ArrayList<>(); // Chỉ gán lại biến tham số cục bộ.
}
```

Sau lời gọi, `names` chứa thêm `"Chi"`. Việc gán `values` sang danh sách mới không thay đổi biến `names` ở caller. Ví dụ này cho thấy hai điều khác nhau: truyền một bản sao của tham chiếu và thay đổi object được tham chiếu.

## 2. Aliasing: nhiều tham chiếu cùng trỏ tới một trạng thái

**Aliasing** xảy ra khi nhiều biến hoặc thành phần giữ tham chiếu tới cùng một object. Khi object mutable, một bên thay đổi object có thể ảnh hưởng đến những bên còn lại.

```mermaid
flowchart TD
    Caller[CheckoutService] --> RefA[Tham chiếu A]
    Callee[DiscountCalculator] --> RefB[Tham chiếu B]
    RefA --> Shared[(Danh sách OrderLine dùng chung)]
    RefB --> Shared
```

Ví dụ:

```java
List<OrderLine> orderLines = order.lines();
List<OrderLine> calculationInput = orderLines;

calculationInput.get(0).changeQuantity(10);
```

Nếu `orderLines` và `calculationInput` cùng trỏ tới một danh sách, và `OrderLine` có thể thay đổi, trạng thái đơn hàng có thể bị cập nhật ngay cả khi đoạn mã chỉ định tính toán. Đây là nguồn gây coupling theo trạng thái: bên gọi phải biết bên nhận có sửa object hay không, và bên nhận phải biết ai khác đang giữ tham chiếu.

Aliasing không luôn là lỗi. Nhiều thành phần có thể cùng đọc một object bất biến hoặc cùng truy cập một đối tượng được bảo vệ bằng cơ chế đồng bộ rõ ràng. Rủi ro xuất hiện khi có nhiều alias tới trạng thái mutable mà quyền thay đổi và vòng đời không được xác định.

## 3. Phân biệt bốn khái niệm: tham chiếu, khả năng sửa, quyền sở hữu và vòng đời

Khi thiết kế API, hãy trả lời riêng các câu hỏi:

- **Tham chiếu:** bên nhận có giữ một đường truy cập tới object nào?
- **Khả năng sửa (mutability):** object có cung cấp thao tác làm thay đổi trạng thái không?
- **Quyền sở hữu (ownership):** thành phần nào chịu trách nhiệm bảo vệ tính hợp lệ và quyết định khi nào trạng thái thay đổi?
- **Vòng đời (lifetime):** bên nhận được phép giữ tham chiếu trong bao lâu?

Các khái niệm này không thay thế cho nhau. Một object có thể mutable nhưng được truyền dưới dạng giao diện chỉ đọc. Một object bất biến có thể được nhiều thành phần cùng tham chiếu mà không cần sao chép. Một tham chiếu có thể được truyền cho một hàm trong thời gian ngắn nhưng không được lưu lại sau khi hàm trả về.

| Cách chia sẻ | Caller giữ tham chiếu? | Bên nhận được sửa? | Ví dụ hợp đồng |
|---|---|---|---|
| Chia sẻ object bất biến | Có thể | Không | Cùng đọc `Money` hoặc `OrderSnapshot` bất biến |
| Mượn để đọc | Có | Không theo hợp đồng | Hàm tính toán chỉ đọc các dòng hàng |
| Mượn để sửa có giới hạn | Có thể | Có, trong phạm vi được nêu rõ | Hàm chuẩn hóa buffer do caller cấp |
| Chuyển quyền sở hữu | Không tiếp tục sử dụng theo hợp đồng | Bên nhận có quyền quản lý và sửa | Caller chuyển một buffer độc quyền cho bộ xử lý |
| Sao chép dữ liệu | Có bản gốc riêng | Bên nhận sửa bản sao của mình | Tạo snapshot để xử lý độc lập |

Trong ngôn ngữ như Java, quyền mượn hoặc chuyển quyền sở hữu thường được thể hiện bằng quy ước, kiểu dữ liệu, encapsulation và tài liệu API. Một số ngôn ngữ cung cấp hệ thống kiểu để kiểm soát quyền mượn và quyền sở hữu chặt chẽ hơn. Dù dùng ngôn ngữ nào, hợp đồng vẫn cần nói rõ quyền và vòng đời.

## 4. Chia sẻ để đọc: thiết kế API không làm lộ quyền sửa

Nếu bên nhận chỉ cần đọc dữ liệu, API nên thể hiện ý định đó và tránh trả ra tham chiếu mutable mà caller không kiểm soát được.

Ví dụ, thay vì trả danh sách nội bộ trực tiếp:

```java
class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    List<OrderLine> lines() {
        return lines;
    }
}
```

Caller có thể xóa hoặc thêm dòng hàng tùy ý. Có thể dùng một view không cho phép sửa qua tham chiếu trả về:

```java
class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    List<OrderLine> lines() {
        return Collections.unmodifiableList(lines);
    }
}
```

View không cho caller gọi `add`, `remove` hoặc `clear` thành công qua view đó. Tuy nhiên, đây là view không sửa được, không phải snapshot bất biến: nếu `Order` thay đổi danh sách nội bộ, caller vẫn có thể quan sát nội dung mới qua view. Hơn nữa, nếu `OrderLine` mutable, caller vẫn có thể thay đổi từng phần tử.

Do đó, `Collections.unmodifiableList` chỉ giới hạn thao tác sửa trên collection thông qua view. Nó không tự tạo bản sao và không làm các object con trở thành bất biến.

## 5. Bất biến dữ liệu và collection bất biến

Nếu caller cần một snapshot không thay đổi sau khi nhận, có thể tạo bản sao của collection:

```java
List<OrderLineView> snapshot = List.copyOf(orderLineViews);
```

`List.copyOf` tạo collection không sửa được và không phản ánh việc thêm/xóa phần tử trong danh sách nguồn sau thời điểm tạo. Nhưng đây vẫn là bản sao nông: nếu phần tử bên trong mutable, trạng thái phần tử có thể thay đổi thông qua tham chiếu khác.

Một cách chắc chắn hơn là dùng các phần tử bất biến:

```java
record OrderLineView(
    ProductId productId,
    int quantity,
    Money unitPrice
) {}

record OrderSnapshot(
    OrderId orderId,
    List<OrderLineView> lines,
    Money total
) {
    OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
```

`OrderLineView` và `Money` cần có ngữ nghĩa bất biến để snapshot thực sự không bị thay đổi gián tiếp. `OrderSnapshot` có thể được chia sẻ giữa nhiều thành phần mà không cần khóa cho các thao tác đọc thông thường.

Không phải mọi dữ liệu đều cần snapshot. Nếu object nguồn đã bất biến, truyền tham chiếu thường rẻ hơn và vẫn an toàn. Nếu cần snapshot nhất quán của nhiều trường, việc tạo nó nên diễn ra tại nơi có thể bảo đảm các trường thuộc cùng một trạng thái logic.

## 6. Trao quyền thay đổi có chủ đích

Có những API cần cho phép bên nhận thay đổi dữ liệu. Ví dụ, một hàm chuẩn hóa buffer có thể được thiết kế để sửa trực tiếp vùng nhớ do caller cung cấp. Điều đó có thể hiệu quả và hợp lý nếu quyền thay đổi được công bố rõ.

```java
void normalizeInPlace(byte[] buffer) {
    for (int i = 0; i < buffer.length; i++) {
        buffer[i] = normalize(buffer[i]);
    }
}
```

Tên `normalizeInPlace` thể hiện rằng dữ liệu đầu vào sẽ bị sửa. Hợp đồng nên nêu:

- Caller trao quyền thay đổi buffer trong suốt lời gọi.
- Phần tử nào có thể thay đổi và các giới hạn đầu vào.
- Bên nhận có giữ tham chiếu sau khi trả về không.
- Nếu thao tác thất bại giữa chừng, buffer có thể đã thay đổi một phần hay không.

Nếu caller không muốn dữ liệu gốc bị sửa, API có thể trả về bản mới:

```java
byte[] normalizedCopy(byte[] input) {
    byte[] output = Arrays.copyOf(input, input.length);
    normalizeInPlace(output);
    return output;
}
```

Lựa chọn giữa sửa tại chỗ và trả bản sao là một đánh đổi. Sửa tại chỗ giảm cấp phát và sao chép nhưng trao quyền thay đổi trực tiếp. Trả bản sao giữ nguyên đầu vào nhưng tốn thêm bộ nhớ và thời gian. Hợp đồng cần làm rõ hành vi để caller lựa chọn đúng.

## 7. Chuyển quyền sở hữu khác với chia sẻ tham chiếu

Trong một số luồng xử lý, caller muốn chuyển một object cho thành phần khác quản lý. Khi đó, hai bên cần thỏa thuận quyền sở hữu và vòng đời.

Ví dụ, một bộ xử lý nhận `InputStream` và chịu trách nhiệm đóng stream:

```java
Result importFile(InputStream input) {
    try (input) {
        return parseAndImport(input);
    }
}
```

Nếu hợp đồng quy định callee đóng stream, caller không được tiếp tục đọc stream sau lời gọi. Nếu callee không sở hữu stream, nó không nên tự đóng. Một khác biệt nhỏ về quyền sở hữu tài nguyên có thể gây lỗi khi caller hoặc callee sử dụng lại tài nguyên đã đóng.

Với object dữ liệu mutable, chuyển quyền sở hữu có thể có nghĩa caller cam kết không dùng hoặc sửa object sau khi chuyển. Java không ép buộc quy tắc này bằng hệ thống kiểu, nên cần thiết kế API và quy ước rõ. Nếu caller vẫn giữ alias, việc “chuyển quyền sở hữu” chỉ là lời hứa và phải được kiểm soát trong mã nguồn.

## 8. Vì sao quyền thay đổi không rõ ràng làm tăng coupling?

Khi nhiều thành phần có thể sửa cùng một object, chúng phụ thuộc vào:

- Thứ tự gọi: bên nào được sửa trước, bên nào đọc sau.
- Quy ước ngầm: phương thức có sửa đầu vào hay chỉ đọc?
- Vòng đời: bên nhận có giữ tham chiếu sau khi caller kết thúc không?
- Trạng thái trung gian: caller có thể quan sát object khi nó đang được cập nhật không?
- Đồng bộ: hai luồng có thể cùng sửa hoặc đọc/ghi đồng thời không?
- Tác dụng phụ: một thay đổi trong hàm có thể ảnh hưởng đến module không liên quan đang giữ alias.

Ví dụ, `DiscountCalculator` sửa trực tiếp số lượng dòng hàng để tính giá khuyến mãi. `OrderRepository` sau đó lưu đơn hàng với số lượng đã bị thay đổi, dù người dùng chỉ yêu cầu tính báo giá. Caller phải biết chi tiết nội bộ của calculator để tránh lỗi này. Hợp đồng chỉ đọc hoặc DTO bất biến sẽ làm rõ rằng việc tính toán không được thay đổi đơn hàng.

## 9. Chia sẻ mutable state và vấn đề đồng thời

Nếu nhiều thread cùng truy cập một object mutable, việc trao quyền thay đổi còn liên quan đến an toàn luồng. Một thao tác đọc có thể nhìn thấy trạng thái đang cập nhật; hai thao tác ghi có thể ghi đè nhau; collection thông thường có thể không hỗ trợ truy cập đồng thời.

Các hướng thiết kế thường gặp:

- Chia sẻ dữ liệu bất biến để nhiều thread chỉ đọc.
- Giới hạn quyền sở hữu để một thành phần duy nhất sửa trạng thái.
- Dùng cơ chế đồng bộ hoặc cấu trúc dữ liệu concurrent khi thật sự cần chia sẻ mutable state.
- Truyền message hoặc command để chủ sở hữu trạng thái xử lý tuần tự.
- Tạo snapshot nhất quán cho các thao tác đọc dài.

Không nên thêm lock vào mọi object chỉ để cho phép chia sẻ rộng. Khóa làm tăng độ phức tạp, có thể gây deadlock hoặc giảm thông lượng. Trước tiên hãy xem liệu có thể giảm chia sẻ mutable state bằng ownership hoặc dữ liệu bất biến hay không.

## 10. Ví dụ tổng hợp: bộ tính giá không được sửa đơn hàng

Giả sử `PricingService` tính tổng tiền và áp dụng chiết khấu. Thiết kế rủi ro nhận trực tiếp một danh sách mutable:

```java
Money calculate(List<OrderLine> lines) {
    lines.removeIf(line -> line.quantity() <= 0);
    for (OrderLine line : lines) {
        line.applyTemporaryDiscount(...);
    }
    return sum(lines);
}
```

Caller không biết hàm đã xóa dòng và sửa giá trên các object dùng chung. Kết quả tính giá có thể làm thay đổi đơn hàng đang được các module khác sử dụng.

Có thể thiết kế hợp đồng chỉ đọc bằng dữ liệu đầu vào bất biến:

```java
record PricingLine(ProductId productId, int quantity, Money unitPrice) {}

record PricingRequest(List<PricingLine> lines, CustomerTier tier) {
    PricingRequest {
        lines = List.copyOf(lines);
    }
}

record PriceQuote(Money subtotal, Money discount, Money total) {}

interface PricingService {
    PriceQuote quote(PricingRequest request);
}
```

`PricingService` nhận snapshot dữ liệu cần cho việc tính toán và trả về `PriceQuote`. Nó không có tham chiếu tới entity `OrderLine` mutable. Nếu chính sách giá thay đổi, implementation có thể thay thuật toán mà không sửa đơn hàng hoặc làm ảnh hưởng các caller khác.

```mermaid
flowchart LR
    Order[Order aggregate] --> Snapshot[Tạo PricingRequest bất biến]
    Snapshot --> Pricing[PricingService]
    Pricing --> Quote[PriceQuote]
    Quote --> Caller[CheckoutService]
```

## 11. Cách công bố quyền truy cập trong hợp đồng

Khi API nhận hoặc trả object, tài liệu cần trả lời rõ các câu hỏi:

| Câu hỏi | Ví dụ cam kết |
|---|---|
| Bên nhận có được sửa input không? | “Phương thức chỉ đọc các phần tử và không sửa collection hoặc phần tử.” |
| Bên nhận có giữ tham chiếu không? | “Tham chiếu chỉ được dùng trong thời gian gọi; implementation không lưu lại.” |
| Dữ liệu trả về là view hay snapshot? | “Kết quả là snapshot độc lập tại thời điểm gọi.” |
| Object con có mutable không? | “Các phần tử là value object bất biến.” |
| Ai đóng tài nguyên? | “Callee chịu trách nhiệm đóng stream khi hoàn tất.” |
| Khi lỗi có thể đã sửa một phần không? | “Nếu thất bại, input không bị thay đổi.” |

Các câu cam kết này giúp caller biết mình có thể tiếp tục dùng dữ liệu gốc hay phải coi dữ liệu đã được chuyển giao. Chúng cũng giúp người viết implementation thay đổi bên trong mà không phá vỡ cách sử dụng được công bố.

## 12. Kiểm thử quyền thay đổi và aliasing

Kiểm thử cần xác minh cả kết quả lẫn trạng thái đầu vào sau lời gọi.

| Kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Không sửa input | Hàm chỉ đọc không thay đổi collection đầu vào | Danh sách dòng hàng giữ nguyên số phần tử và thứ tự |
| Không sửa object con | Các phần tử mutable không bị thay đổi ngoài cam kết | Số lượng và đơn giá của `OrderLine` không đổi sau tính giá |
| Snapshot độc lập | Thay đổi nguồn sau khi tạo snapshot không làm đổi snapshot | Thêm dòng vào `Order` không làm thay đổi `PricingRequest` |
| Quyền sở hữu tài nguyên | Stream được đóng đúng theo hợp đồng | Callee đóng stream nếu hợp đồng trao quyền đó |
| An toàn đồng thời | Truy cập chia sẻ không làm hỏng bất biến | Nhiều yêu cầu giữ chỗ không thể giữ cùng một ghế |

Ví dụ kiểm thử cho hàm chỉ đọc:

```java
@Test
void quoteDoesNotMutateInputLines() {
    List<PricingLine> lines = new ArrayList<>(List.of(
        new PricingLine(productId("P-1"), 2, money("10.00"))
    ));
    List<PricingLine> before = List.copyOf(lines);
    PricingRequest request = new PricingRequest(lines, CustomerTier.STANDARD);

    pricingService.quote(request);

    assertEquals(before, lines);
}
```

Nếu phần tử mutable, chỉ so sánh danh sách có thể chưa đủ vì tham chiếu trong `before` cũng trỏ tới cùng phần tử. Khi đó cần snapshot giá trị các trường quan trọng hoặc dùng phần tử bất biến để kiểm thử trạng thái trước và sau.

## 13. Quy trình chọn cách truyền dữ liệu và quyền sửa

Khi thiết kế một API nhận object, hãy thực hiện các bước sau:

1. **Xác định dữ liệu cần thiết.** Bên nhận cần toàn bộ hành vi của object hay chỉ cần một số giá trị?
2. **Xác định quyền truy cập.** Bên nhận chỉ đọc, được sửa một phần hay nhận quyền sở hữu?
3. **Xác định alias.** Caller hoặc thành phần khác có tiếp tục giữ tham chiếu tới object không?
4. **Xác định vòng đời.** Bên nhận có thể lưu tham chiếu sau khi phương thức trả về không?
5. **Chọn cách chia sẻ.** Dùng object bất biến, read-only view, snapshot, bản sao hoặc chuyển quyền sở hữu có chủ đích.
6. **Công bố hành vi trong hợp đồng.** Nêu rõ sửa input, giữ tham chiếu, xử lý lỗi và trách nhiệm tài nguyên.
7. **Kiểm thử tác động.** Xác minh dữ liệu nguồn, object con và các alias không bị thay đổi ngoài ý muốn.
8. **Đánh giá đồng thời và hiệu năng.** Chỉ dùng khóa hoặc sao chép sâu khi có nhu cầu và bằng chứng phù hợp.

Nếu không thể xác định ai có quyền sửa dữ liệu, đó thường là dấu hiệu quyền sở hữu trạng thái chưa rõ. Hãy thu hẹp API hoặc chuyển thao tác thay đổi về thành phần sở hữu dữ liệu.

## Ghi nhớ

Truyền tham chiếu chỉ tạo thêm một đường truy cập tới object; nó không tự xác định quyền thay đổi hay quyền sở hữu. Khi nhiều thành phần giữ alias tới trạng thái mutable, thay đổi ở một nơi có thể ảnh hưởng nơi khác và tạo phụ thuộc vào thứ tự gọi, vòng đời và đồng bộ. Hãy công bố rõ dữ liệu chỉ đọc, dữ liệu được phép sửa, snapshot, và trách nhiệm khi chuyển quyền sở hữu. Ưu tiên chia sẻ object bất biến khi phù hợp; dùng view chỉ đọc khi hiểu rõ nó có thể vẫn phản ánh thay đổi từ nguồn; tạo bản sao khi cần độc lập; chỉ trao quyền sửa hoặc chuyển quyền sở hữu khi hợp đồng nói rõ. Kiểm thử phải xác minh cả kết quả và trạng thái dữ liệu trước/sau lời gọi để giữ ranh giới cộng tác dễ dự đoán.
