# Liên kết qua dữ liệu đầu vào và đầu ra cần thiết

**Liên kết dữ liệu** (*data coupling*) là dạng liên kết trong đó hai thành phần cộng tác bằng cách truyền cho nhau những giá trị dữ liệu mà bên nhận thực sự cần để thực hiện công việc. Bên gọi cung cấp đầu vào qua một hợp đồng rõ ràng; bên được gọi trả về kết quả cần thiết. Mỗi bên chỉ cần biết ý nghĩa và cấu trúc công khai của dữ liệu trao đổi.

Đây là một dạng liên kết tương đối lỏng vì thành phần nhận không phải truy cập trực tiếp vào trạng thái nội bộ của thành phần gửi. Khi thiết kế đúng, thay đổi cách lưu trữ hoặc cách tính toán bên trong ít ảnh hưởng đến bên cộng tác, miễn là hợp đồng dữ liệu vẫn giữ nguyên ý nghĩa.

Trong module thiết kế liên kết lỏng, cần chú ý cả hai chiều của hợp đồng: **chỉ gửi dữ liệu cần thiết** và **chỉ trả về dữ liệu bên gọi cần sử dụng**. Truyền quá nhiều dữ liệu, dùng dữ liệu để điều khiển hành vi một cách ngầm định, hoặc để lộ đối tượng nội bộ đều có thể làm tăng phụ thuộc giữa các thành phần.

## 1. Bản chất của liên kết dữ liệu

Giả sử một dịch vụ tính mức giảm giá cần biết tổng tiền hàng và hạng thành viên của khách hàng. Bên gọi chỉ cần gửi hai thông tin đó; dịch vụ tính toán và trả về số tiền được giảm.

Hợp đồng có thể được mô tả như sau:

```text
Đầu vào:
- subtotal: tổng tiền hàng
- customerTier: hạng thành viên

Đầu ra:
- discountAmount: số tiền được giảm
- appliedRule: mã quy tắc đã áp dụng
```

Dịch vụ tính giảm giá không cần biết đơn hàng được lưu trong bảng nào, khách hàng có địa chỉ gì, đơn hàng được tạo lúc nào hoặc giao dịch thanh toán đang ở trạng thái nào. Những thông tin đó không tham gia vào phép tính giảm giá.

Luồng cộng tác:

```mermaid
flowchart LR
    A[OrderService] -->|subtotal, customerTier| B[DiscountCalculator]
    B -->|discountAmount, appliedRule| A
```

Mức liên kết ở đây tập trung vào dữ liệu được trao đổi qua ranh giới. Bên gọi không cần biết thuật toán tính giảm giá; bên tính giảm giá không cần nắm toàn bộ đối tượng đơn hàng. Hai thành phần có thể thay đổi cách triển khai độc lập hơn khi hợp đồng đầu vào và đầu ra được giữ ổn định.

## 2. Chỉ truyền dữ liệu mà bên nhận cần

Một cách dễ tạo phụ thuộc không cần thiết là truyền cả một đối tượng lớn trong khi bên nhận chỉ sử dụng một vài trường.

Ví dụ, lớp tính giảm giá nhận toàn bộ đối tượng `Order`:

```java
class DiscountCalculator {
    Money calculate(Order order) {
        Money subtotal = order.getSubtotal();
        CustomerTier tier = order.getCustomer().getTier();

        // Tính giảm giá từ subtotal và tier
        return calculateDiscount(subtotal, tier);
    }
}
```

Phép tính chỉ cần tổng tiền và hạng thành viên, nhưng `DiscountCalculator` phải biết cấu trúc của `Order`, cách truy cập `Customer` và các phương thức của những đối tượng liên quan. Nếu mô hình đơn hàng thay đổi, dịch vụ tính giảm giá có thể phải sửa dù quy tắc giảm giá không đổi.

Đây là dấu hiệu của **liên kết cấu trúc dữ liệu** (*stamp coupling*): một thành phần nhận cả cấu trúc dữ liệu lớn nhưng chỉ dùng một phần của cấu trúc đó. Cấu trúc được truyền đi kéo theo những trường và khái niệm mà bên nhận không cần biết.

Có thể thu hẹp hợp đồng bằng một kiểu dữ liệu đầu vào riêng:

```java
record DiscountRequest(
        Money subtotal,
        CustomerTier customerTier) {
}

record DiscountResult(
        Money discountAmount,
        String appliedRule) {
}

interface DiscountCalculator {
    DiscountResult calculate(DiscountRequest request);
}

class StandardDiscountCalculator implements DiscountCalculator {
    @Override
    public DiscountResult calculate(DiscountRequest request) {
        Money amount = calculateAmount(
                request.subtotal(),
                request.customerTier());

        return new DiscountResult(amount, "MEMBERSHIP_TIER");
    }

    private Money calculateAmount(
            Money subtotal,
            CustomerTier customerTier) {
        // Áp dụng quy tắc giảm giá tương ứng
        return Money.zero();
    }
}
```

Ví dụ minh họa cấu trúc hợp đồng; phần thân tính toán thực tế sẽ được triển khai theo quy tắc nghiệp vụ của ứng dụng. `DiscountRequest` thể hiện đúng dữ liệu mà phép tính cần. Dịch vụ không cần biết `Order` được tổ chức ra sao.

Bên gọi chịu trách nhiệm chuyển đổi mô hình nghiệp vụ thành dữ liệu của hợp đồng:

```java
DiscountRequest request = new DiscountRequest(
        order.getSubtotal(),
        order.getCustomer().getTier());

DiscountResult result = discountCalculator.calculate(request);
order.applyDiscount(result.discountAmount());
```

Cách tổ chức này có một số lợi ích:

- **Giảm phạm vi phụ thuộc:** bộ tính giảm giá chỉ biết kiểu dữ liệu và quy tắc đầu vào của chính nó.
- **Dễ kiểm thử:** có thể tạo một `DiscountRequest` nhỏ mà không cần dựng toàn bộ đơn hàng, khách hàng và hạ tầng lưu trữ.
- **Dễ tái sử dụng:** một thành phần khác có thể gọi bộ tính giảm giá nếu cung cấp cùng hợp đồng.
- **Dễ thay đổi mô hình nội bộ:** cấu trúc `Order` có thể thay đổi mà không bắt buộc sửa bộ tính giảm giá.

Tuy nhiên, không nên tách mọi trường thành một tham số rời rạc hoặc tạo DTO cho từng lời gọi một cách máy móc. Khi nhiều giá trị cùng mô tả một yêu cầu nghiệp vụ, một kiểu request có tên rõ ràng sẽ giúp hợp đồng dễ hiểu hơn. Điều cần tránh là đưa vào request cả những trường không liên quan chỉ vì chúng đang có sẵn trong đối tượng nguồn.

## 3. Chỉ trả về kết quả cần thiết

Chiều đầu ra cũng cần được thiết kế có chủ đích. Nếu bên gọi chỉ cần số tiền giảm và mã quy tắc áp dụng, dịch vụ không nên trả về toàn bộ đối tượng nội bộ chứa lịch sử tính toán, cấu hình riêng, trạng thái cache hoặc tham chiếu đến các đối tượng lưu trữ.

Ví dụ, một thiết kế dễ tạo phụ thuộc là trả về đối tượng nội bộ:

```java
// Không nên để lớp nội bộ này trở thành hợp đồng công khai.
class InternalDiscountCalculation {
    Money amount;
    DiscountPolicy policy;
    List<DiscountRuleEntity> matchedRuleEntities;
    CalculationTrace trace;
}
```

Nếu `OrderService` truy cập trực tiếp các trường trên, nó sẽ phụ thuộc vào cách bộ tính giảm giá tổ chức thuật toán và lưu thông tin. Khi cấu trúc tính toán thay đổi, bên gọi cũng có thể bị ảnh hưởng.

Thay vào đó, trả về một kết quả công khai có ý nghĩa nghiệp vụ:

```java
record DiscountResult(
        Money discountAmount,
        String appliedRule) {
}
```

Đầu ra nên cho bên gọi đủ thông tin để tiếp tục quy trình. Nếu bên gọi cần thêm một dữ liệu hợp lệ khác, hãy bổ sung nó vào hợp đồng một cách có chủ đích và đánh giá tác động đến các bên sử dụng.

Một số nguyên tắc khi thiết kế đầu ra:

- Trả về giá trị hoặc DTO mô tả kết quả nghiệp vụ cần thiết.
- Không trả về đối tượng ORM, repository hoặc cấu trúc nội bộ chỉ vì tiện lấy dữ liệu.
- Không để bên gọi phải đọc trường riêng hoặc thay đổi trạng thái bên trong của thành phần trả kết quả.
- Nếu trả về tập hợp, xác định rõ ý nghĩa thứ tự, trường hợp rỗng và quyền thay đổi tập hợp.
- Biểu diễn lỗi theo hợp đồng mà bên gọi có thể xử lý, thay vì buộc bên gọi hiểu chi tiết exception nội bộ.

Kết quả trả về cũng là một phần của API. Một kiểu dữ liệu nhỏ, có tên và ý nghĩa ổn định giúp bên gọi sử dụng kết quả mà không phải suy đoán cách tính toán bên trong.

## 4. Phân biệt liên kết dữ liệu với các dạng liên kết gần kề

Liên kết dữ liệu thường được đánh giá là ít ràng buộc hơn các dạng liên kết dựa trên cấu trúc hoặc điều khiển. Tuy vậy, chỉ truyền tham số không tự động làm cho thiết kế trở nên lỏng. Cần xem xét dữ liệu đó có thực sự cần thiết và có đang mang theo phụ thuộc ẩn hay không.

| Dạng liên kết | Cách cộng tác | Ví dụ | Vấn đề thường gặp |
|---|---|---|---|
| **Liên kết dữ liệu** (*data coupling*) | Truyền các giá trị cần thiết | Truyền `subtotal` và `customerTier` để tính giảm giá | Cần giữ ý nghĩa và kiểu dữ liệu của hợp đồng ổn định |
| **Liên kết cấu trúc dữ liệu** (*stamp coupling*) | Truyền cả bản ghi hoặc đối tượng lớn | Truyền toàn bộ `Order` trong khi chỉ đọc hai trường | Bên nhận phụ thuộc vào cấu trúc có nhiều dữ liệu không cần thiết |
| **Liên kết điều khiển** (*control coupling*) | Truyền cờ hoặc mã để bên nhận chọn nhánh xử lý | `generateReport(data, true)` với `true` nghĩa là xuất bản PDF | Bên gọi phải biết chế độ hoạt động bên trong của bên nhận |
| **Liên kết chung** (*common coupling*) | Nhiều thành phần cùng đọc hoặc ghi dữ liệu dùng chung | Các dịch vụ cùng sửa một biến trạng thái toàn cục | Thay đổi dữ liệu chung có thể ảnh hưởng nhiều nơi |
| **Liên kết nội dung** (*content coupling*) | Một thành phần truy cập hoặc sửa trực tiếp nội dung nội bộ của thành phần khác | Lớp A sửa trực tiếp trường private thông qua cơ chế không được công khai | Ranh giới đóng gói bị phá vỡ, thay đổi nội bộ lan ra bên ngoài |

Một tham số boolean không phải lúc nào cũng là liên kết điều khiển. Ví dụ, `isVerified` có thể là dữ liệu nghiệp vụ thực sự cần để tính điều kiện. Vấn đề xuất hiện khi tham số được dùng như một chỉ thị để bên nhận chọn một thuật toán hoặc chế độ triển khai mà bên gọi không nên phải biết.

Nếu một thao tác có nhiều chế độ nghiệp vụ thực sự khác nhau, có thể biểu diễn bằng kiểu có tên rõ ràng như `ExportFormat.PDF` hoặc tách thành các thao tác có ý nghĩa. Cách chọn phụ thuộc vào mô hình nghiệp vụ và mức độ biến thiên của hành vi.

## 5. Thiết kế hợp đồng dữ liệu rõ ràng

Một hợp đồng đầu vào và đầu ra tốt giúp hai thành phần thống nhất cách trao đổi mà không cần hiểu chi tiết nội bộ của nhau.

### Đặt tên theo ý nghĩa nghiệp vụ

Tên trường nên mô tả ý nghĩa, đơn vị hoặc vai trò của dữ liệu. Ví dụ, `subtotalBeforeTax` rõ hơn `amount` nếu phép tính phụ thuộc vào tổng tiền trước thuế. Với giá trị đo lường, cần ghi rõ đơn vị hoặc sử dụng kiểu giá trị có đơn vị phù hợp.

### Chọn kiểu dữ liệu phù hợp

Tránh dùng chuỗi hoặc số nguyên chung cho mọi loại dữ liệu khi miền nghiệp vụ có khái niệm riêng. `CustomerTier`, `Money`, `Currency` hoặc `ShippingMethod` giúp hợp đồng diễn đạt giới hạn hợp lệ tốt hơn một chuỗi tùy ý. Kiểu dữ liệu rõ ràng cũng giúp phát hiện lỗi sớm hơn.

### Xác định trường bắt buộc và trường tùy chọn

Hợp đồng cần nêu rõ trường nào bắt buộc, trường nào có thể vắng mặt và giá trị mặc định có ý nghĩa gì. Không nên dùng `null` để biểu diễn nhiều trạng thái khác nhau nếu bên gọi cần phân biệt chúng. Có thể dùng kiểu tùy chọn, kiểu kết quả hoặc các trạng thái được đặt tên để thể hiện rõ ý nghĩa.

### Xác định lỗi và kết quả biên

Bên gọi cần biết cách xử lý dữ liệu không hợp lệ, không tìm thấy kết quả hoặc trường hợp nghiệp vụ bị từ chối. Ví dụ, dịch vụ tính giá cần quy định tổng tiền âm có hợp lệ không, hạng thành viên không xác định được xử lý thế nào và khi nào trả kết quả bằng không.

### Bảo vệ dữ liệu sau khi trao đổi

Nếu dữ liệu đầu vào hoặc đầu ra là đối tượng có thể thay đổi, cần quy định rõ quyền sở hữu và thời điểm thay đổi. Ưu tiên kiểu bất biến hoặc sao chép tập hợp khi phù hợp. Bên nhận không nên âm thầm sửa đối tượng đầu vào của bên gọi, trừ khi hợp đồng công khai hành vi đó.

## 6. Khi nào nên dùng DTO và khi nào nên dùng kiểu dữ liệu miền?

DTO (*Data Transfer Object*) là đối tượng mang dữ liệu qua ranh giới giữa các thành phần. DTO hữu ích khi cần một hợp đồng trao đổi rõ ràng, đặc biệt ở ranh giới API, tiến trình hoặc module. DTO nên chứa đúng dữ liệu phục vụ việc trao đổi.

Kiểu dữ liệu miền (*domain type*) diễn tả khái niệm và quy tắc trong nghiệp vụ, chẳng hạn `Money`, `CustomerTier` hoặc `OrderId`. Khi một khái niệm có ý nghĩa ổn định và được nhiều thành phần sử dụng, dùng kiểu miền phù hợp có thể làm hợp đồng dễ hiểu hơn.

Không có quy tắc rằng mọi lời gọi nội bộ đều phải tạo DTO mới. Hãy chọn cách truyền dữ liệu dựa trên ranh giới và trách nhiệm:

- Dùng kiểu miền khi nó thể hiện một khái niệm nghiệp vụ mà bên nhận cần hiểu.
- Dùng DTO khi cần định hình dữ liệu trao đổi độc lập với cấu trúc nội bộ hoặc định dạng lưu trữ.
- Tránh truyền trực tiếp entity của ORM qua nhiều tầng chỉ vì entity đã chứa sẵn các trường.
- Tránh tạo DTO tổng hợp quá lớn, dùng chung cho nhiều mục đích khác nhau và khiến mọi bên phụ thuộc vào cùng một cấu trúc.

Một DTO không tự động tạo ra liên kết lỏng. Nếu DTO chứa hàng chục trường mà mỗi bên chỉ dùng một phần khác nhau, các thành phần vẫn bị gắn với một cấu trúc quá rộng. Hợp đồng tốt cần vừa đủ cho một mục đích cộng tác cụ thể.

## 7. Liên kết dữ liệu trong kiến trúc có Dependency Inversion

Liên kết dữ liệu và Dependency Inversion giải quyết hai khía cạnh liên quan nhưng khác nhau. Liên kết dữ liệu tập trung vào nội dung trao đổi giữa bên gọi và bên nhận. Dependency Inversion tập trung vào hướng phụ thuộc giữa logic cấp cao và chi tiết triển khai.

Ví dụ, `OrderService` phụ thuộc vào abstraction `DiscountCalculator`; một triển khai cụ thể có thể sử dụng quy tắc giảm giá trong bộ nhớ hoặc gọi một dịch vụ định giá khác. Dù triển khai nào được tiêm vào, hợp đồng dữ liệu vẫn mô tả cùng một yêu cầu và kết quả:

```java
interface DiscountCalculator {
    DiscountResult calculate(DiscountRequest request);
}

class OrderService {
    private final DiscountCalculator discountCalculator;

    OrderService(DiscountCalculator discountCalculator) {
        this.discountCalculator = discountCalculator;
    }

    DiscountResult calculateDiscount(Order order) {
        DiscountRequest request = new DiscountRequest(
                order.getSubtotal(),
                order.getCustomer().getTier());

        return discountCalculator.calculate(request);
    }
}
```

Constructor injection cung cấp implementation cho `OrderService`. Dịch vụ nghiệp vụ phụ thuộc vào hợp đồng, còn phần triển khai có thể thay đổi. Thiết kế này có lợi khi cả abstraction lẫn kiểu dữ liệu trao đổi đều phản ánh đúng nhu cầu nghiệp vụ.

Tuy nhiên, tiêm phụ thuộc không tự sửa được hợp đồng dữ liệu quá rộng. Nếu `DiscountCalculator` vẫn nhận toàn bộ entity `Order` và trả về cấu trúc nội bộ, các thành phần vẫn có thể liên kết chặt qua dữ liệu. Vì vậy, cần thiết kế ranh giới dữ liệu và hướng phụ thuộc cùng lúc.

## 8. Kiểm thử ranh giới đầu vào và đầu ra

Một hợp đồng dữ liệu rõ ràng cho phép kiểm thử hành vi của thành phần mà không cần kiểm tra chi tiết triển khai riêng tư.

Với bộ tính giảm giá, có thể kiểm thử:

1. Khi tổng tiền và hạng thành viên hợp lệ được cung cấp, kết quả giảm giá đúng với quy tắc.
2. Khi tổng tiền bằng không, kết quả tuân theo quy định nghiệp vụ.
3. Khi dữ liệu đầu vào không hợp lệ, lỗi hoặc kết quả từ chối đúng hợp đồng.
4. Kết quả chứa đúng dữ liệu công khai mà bên gọi cần.
5. Việc thay đổi cấu trúc nội bộ của đơn hàng không làm thay đổi hợp đồng của bộ tính giảm giá.

Ví dụ kiểm thử đơn vị với JUnit:

```java
@Test
void calculatesDiscountFromRequiredInput() {
    DiscountCalculator calculator = new StandardDiscountCalculator();

    DiscountRequest request = new DiscountRequest(
            Money.of("100.00", "USD"),
            CustomerTier.GOLD);

    DiscountResult result = calculator.calculate(request);

    assertEquals(Money.of("10.00", "USD"), result.discountAmount());
    assertEquals("MEMBERSHIP_TIER", result.appliedRule());
}
```

Giá trị mong đợi trong ví dụ là giả định cho một quy tắc minh họa; trong ứng dụng thực tế, kiểm thử phải căn cứ vào chính sách giảm giá đã được xác định.

Ngoài unit test, có thể dùng contract test để xác minh các implementation khác nhau của `DiscountCalculator` đều tuân thủ cùng ý nghĩa đầu vào, đầu ra và lỗi. Integration test kiểm tra việc ánh xạ dữ liệu ở ranh giới với cơ sở dữ liệu hoặc dịch vụ bên ngoài. Các loại kiểm thử này giúp phát hiện trường hợp một adapter vô tình làm mất trường, đổi đơn vị hoặc diễn giải khác hợp đồng.

## 9. Những sai lầm thường gặp

- **Truyền cả đối tượng lớn cho tiện:** bên nhận có thể sử dụng những trường không thuộc trách nhiệm của nó, khiến cấu trúc nội bộ lan qua nhiều module.
- **Trả về entity hoặc đối tượng nội bộ:** bên gọi bị ràng buộc với ORM, cấu trúc lưu trữ hoặc thuật toán của bên cung cấp.
- **Dùng tham số mơ hồ:** các giá trị như `amount`, `type` hoặc `flag` khiến người đọc phải tìm nơi gọi để hiểu ý nghĩa.
- **Dùng cờ điều khiển không rõ ràng:** bên gọi phải biết một boolean sẽ làm thay đổi nhánh xử lý nào bên trong.
- **Tạo DTO dùng chung quá rộng:** mỗi thành phần phụ thuộc vào một cấu trúc lớn dù chỉ cần một phần dữ liệu.
- **Bỏ qua đơn vị và quy tắc lỗi:** hai bên truyền cùng kiểu dữ liệu nhưng hiểu khác đơn vị, miền giá trị hoặc ý nghĩa khi không có kết quả.
- **Chia nhỏ hợp đồng quá mức:** nhiều tham số rời rạc hoặc quá nhiều kiểu trung gian làm luồng nghiệp vụ khó đọc mà không tạo thêm ranh giới hữu ích.

Khi gặp các dấu hiệu trên, hãy xem lại dữ liệu nào thực sự cần qua ranh giới, ai sở hữu dữ liệu đó và bên nhận cần cam kết điều gì sau khi xử lý.

## 10. Quy trình áp dụng

Khi thiết kế hoặc refactor một lời gọi giữa hai thành phần, có thể thực hiện theo trình tự sau:

1. **Xác định mục đích của lời gọi:** mô tả công việc bên nhận phải thực hiện bằng một câu.
2. **Liệt kê dữ liệu đầu vào thực sự cần:** với từng trường, giải thích nó tham gia vào quyết định hoặc phép tính nào.
3. **Loại bỏ dữ liệu thừa:** không truyền entity, cấu trúc lưu trữ hoặc trạng thái không liên quan.
4. **Nhóm dữ liệu có cùng ý nghĩa:** tạo request type khi nhóm trường cùng mô tả một yêu cầu; giữ kiểu miền có ý nghĩa khi phù hợp.
5. **Định nghĩa kết quả công khai:** trả về dữ liệu mà bên gọi cần để tiếp tục nghiệp vụ, kèm trạng thái hoặc lỗi có thể xử lý.
6. **Giữ encapsulation:** không để bên gọi đọc hoặc sửa trạng thái riêng của bên nhận.
7. **Kiểm thử hợp đồng:** kiểm tra dữ liệu hợp lệ, dữ liệu biên, kết quả và cách biểu diễn lỗi.
8. **Đánh giá thay đổi:** thử hình dung khi cấu trúc entity, cơ sở dữ liệu hoặc thuật toán nội bộ đổi thì những bên nào phải sửa.

## 11. Checklist đánh giá liên kết dữ liệu

Trước khi hoàn tất một ranh giới cộng tác, hãy tự kiểm tra:

- [ ] Mỗi trường đầu vào đều có lý do nghiệp vụ rõ ràng để được truyền.
- [ ] Bên nhận không cần biết cấu trúc đầy đủ của đối tượng nguồn.
- [ ] Kiểu dữ liệu và tên trường thể hiện đúng ý nghĩa, miền giá trị và đơn vị.
- [ ] Đầu ra chỉ chứa kết quả mà bên gọi cần sử dụng.
- [ ] Hợp đồng nêu rõ trường bắt buộc, trường tùy chọn và cách xử lý lỗi.
- [ ] Bên gọi không truy cập trạng thái nội bộ hoặc sửa dữ liệu riêng của bên nhận.
- [ ] Có thể kiểm thử thành phần qua đầu vào và đầu ra mà không dựng toàn bộ hệ thống.
- [ ] Có thể thay đổi triển khai nội bộ mà không làm thay đổi hợp đồng khi nghiệp vụ không đổi.

Liên kết qua dữ liệu đầu vào và đầu ra cần thiết giúp các thành phần cộng tác bằng thông tin có ý nghĩa và giới hạn phạm vi hiểu biết của mỗi bên. Khi kết hợp hợp đồng dữ liệu vừa đủ với encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới, hệ thống có thể thay đổi cách triển khai bên trong mà vẫn giữ được cách cộng tác ổn định giữa các thành phần.

