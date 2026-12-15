# Phân biệt kỹ thuật Fake It trong TDD với đối tượng fake dùng khi kiểm thử

Trong Test-Driven Development (TDD), tên gọi **Fake It** thường chỉ một kỹ thuật triển khai ở bước Xanh (Green): viết phần mã đơn giản nhất để làm cho kiểm thử hiện tại đạt, đôi khi chỉ trả về một giá trị cố định. Khi có thêm kiểm thử độc lập, lập trình viên dùng các ví dụ mới để xác định phần triển khai cần được tổng quát hóa. Kỹ thuật này thường đi cùng **Triangulation** — bổ sung ví dụ để buộc mã phải phản ánh quy tắc thay vì chỉ khớp với một trường hợp.

Từ “fake” cũng xuất hiện trong thuật ngữ **fake test double**: một đối tượng thay thế phụ thuộc thật trong kiểm thử, có triển khai đơn giản nhưng vẫn thực hiện một phần hành vi thực tế, chẳng hạn kho dữ liệu lưu trong bộ nhớ. Hai cách dùng này có liên quan đến thực hành kiểm thử nhưng nói về hai việc khác nhau. Fake It là cách tiến từng bước khi viết mã sản phẩm; fake test double là một loại đối tượng hỗ trợ kiểm thử.

Trong mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, phân biệt chính xác hai khái niệm giúp người học thực hiện Red–Green–Refactor có chủ đích, chọn cách triển khai phù hợp và quản lý phụ thuộc bằng test double mà không nhầm lẫn với kỹ thuật Fake It.

## Fake It trong TDD là gì?

Fake It là một cách đi qua bước Green bằng một triển khai tối thiểu đáp ứng ví dụ đang thất bại. Nếu kiểm thử đầu tiên yêu cầu một phương thức trả về `5`, phần triển khai ban đầu có thể đơn giản là `return 5;`. Mục tiêu trước mắt là xác nhận vòng lặp kiểm thử hoạt động và tạo cơ sở để thêm ví dụ tiếp theo.

Ví dụ, giả sử quy tắc nghiệp vụ đã được xác nhận: đơn hàng có tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được giảm 5%, còn đơn hàng thấp hơn không được giảm. Bắt đầu bằng một kiểm thử cho đúng ngưỡng:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

Nếu lớp chưa tồn tại, có thể tạo chữ ký tối thiểu để kiểm thử biên dịch. Khi chạy, kiểm thử phải đỏ vì kết quả chưa bằng `5`. Để chuyển sang Xanh, một cách Fake It là:

```java
final class DiscountPolicy {
    int rateFor(long subtotal) {
        return 5;
    }
}
```

Kiểm thử hiện tại chuyển xanh. Tuy nhiên, phần mã trên chỉ khớp với ví dụ đã có; nó chưa thể hiện đầy đủ quy tắc. Điều đó được phát hiện khi thêm một kiểm thử độc lập cho đơn hàng dưới ngưỡng:

```java
@Test
void returnsZeroBelowMinimumEligibleSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(0, policy.rateFor(499_999L));
}
```

Khi chạy cả hai kiểm thử, cách triển khai `return 5;` không còn đáp ứng được yêu cầu. Phản hồi này chỉ ra rằng cần tổng quát hóa theo đầu vào:

```java
final class DiscountPolicy {
    int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Hai ví dụ độc lập buộc mã thể hiện điều kiện ngưỡng. Tiếp tục có thể thêm kiểm thử cho giá trị âm, các mức giảm khác hoặc trường hợp biên khác khi chúng thuộc yêu cầu. Mỗi ví dụ mới cung cấp thêm bằng chứng để xác định phần triển khai cần thay đổi.

Fake It không có nghĩa là giữ mã trả về hằng số trong sản phẩm. Đó là một bước tạm thời trong vòng lặp TDD. Khi có bằng chứng mới, mã phải được điều chỉnh để đáp ứng toàn bộ các hành vi đã xác nhận.

## Fake It khác với Obvious Implementation và Triangulation ra sao?

Trong TDD, có một số cách tiếp cận khi chuyển kiểm thử đỏ sang xanh:

| Kỹ thuật | Cách thực hiện | Khi phù hợp |
|---|---|---|
| Fake It | Viết phần triển khai đơn giản nhất khớp với kiểm thử hiện tại, có thể là giá trị cố định | Khi muốn giữ bước nhỏ và để ví dụ tiếp theo dẫn dắt việc tổng quát hóa |
| Obvious Implementation | Viết ngay thuật toán hoặc quy tắc mà lập trình viên đã hiểu rõ | Khi cách triển khai đơn giản, hiển nhiên và ít rủi ro |
| Triangulation | Thêm một ví dụ độc lập khiến giải pháp đang khớp riêng một trường hợp không còn đủ | Khi cần thêm bằng chứng để tìm ra quy tắc tổng quát |

Ba cách này có thể kết hợp trong cùng một quá trình. Fake It giúp đạt xanh nhanh cho một ví dụ; Triangulation cung cấp thêm ví dụ để buộc mã tổng quát hóa; Obvious Implementation phù hợp khi quy tắc đã rõ và có thể triển khai trực tiếp mà không cần bước giả lập tạm thời.

Không có quy định rằng mọi vòng TDD đều phải bắt đầu bằng `return 0` hoặc một giá trị cố định. Nếu một kiểm thử đã mô tả rõ quy tắc và thuật toán rất đơn giản, triển khai trực tiếp có thể là lựa chọn tốt hơn. Giá trị của TDD nằm ở phản hồi thường xuyên và thay đổi có kiểm chứng, không nằm ở việc cố tình viết mã ngây thơ.

## Fake test double là gì?

Fake test double là một đối tượng thay thế phụ thuộc thật trong kiểm thử, có triển khai đơn giản nhưng hoạt động được. Ví dụ, thay vì kết nối cơ sở dữ liệu trong mọi kiểm thử đơn vị, nhóm có thể dùng một kho dữ liệu lưu trong bộ nhớ để hỗ trợ thao tác lưu và tìm kiếm.

Giả sử dịch vụ đặt hàng phụ thuộc vào một repository:

```java
import java.util.Optional;

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}
```

Trong kiểm thử, có thể dùng fake repository:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

Fake này thực sự lưu và tìm đơn hàng trong bộ nhớ. Nó không phải cơ sở dữ liệu sản xuất, nhưng cung cấp hành vi cần thiết để kiểm thử dịch vụ mà không phụ thuộc vào máy chủ hoặc dữ liệu bên ngoài. Kiểm thử có thể tạo một `InMemoryOrderRepository`, truyền vào dịch vụ qua constructor, thực hiện thao tác và xác minh kết quả.

Fake test double thường có các đặc điểm:

- Có triển khai thực thi được một phần hợp đồng của phụ thuộc.
- Thường đơn giản hơn hệ thống thật và có thể chạy trong tiến trình kiểm thử.
- Giúp kiểm thử nhanh, lặp lại được và ít phụ thuộc môi trường.
- Có thể lưu trạng thái trong bộ nhớ hoặc mô phỏng một cơ chế đơn giản.
- Cần được kiểm tra đủ để đảm bảo hành vi của nó phù hợp với mục đích sử dụng.

Một fake repository không chứng minh rằng truy vấn SQL, transaction hoặc cấu hình kết nối của cơ sở dữ liệu thật hoạt động đúng. Những điều đó cần kiểm thử tích hợp với hệ thống lưu trữ thật hoặc môi trường kiểm thử phù hợp.

## Phân biệt Fake It và fake test double

| Tiêu chí | Fake It trong TDD | Fake test double |
|---|---|---|
| Bản chất | Kỹ thuật viết mã ở bước Green | Đối tượng thay thế phụ thuộc trong kiểm thử |
| Mục tiêu | Làm kiểm thử hiện tại đạt bằng bước triển khai nhỏ, sau đó tổng quát hóa | Cô lập thành phần đang kiểm thử khỏi phụ thuộc thật |
| Vị trí thường gặp | Mã sản phẩm đang được phát triển | Mã hỗ trợ trong source set kiểm thử |
| Ví dụ | Tạm thời trả về `5` để vượt qua một kiểm thử về mức giảm | Repository lưu đơn hàng trong `HashMap` |
| Thay đổi theo tiến trình | Được thay thế hoặc mở rộng khi có kiểm thử mới | Được dùng trong nhiều kiểm thử cho đến khi không còn phù hợp |
| Câu hỏi cần trả lời | “Mã tối thiểu nào làm ví dụ hiện tại đạt?” | “Có thể thay phụ thuộc thật bằng triển khai đơn giản nào?” |

Điểm giống nhau chỉ nằm ở ý tưởng đơn giản hóa trong quá trình phát triển và kiểm thử. Không nên gọi `return 5;` là một fake repository hoặc cho rằng fake test double là kỹ thuật Fake It. Một fake test double có thể được sử dụng ngay cả khi phần mã sản phẩm được viết bằng Obvious Implementation; ngược lại, Fake It có thể được áp dụng trong một lớp không có bất kỳ phụ thuộc ngoài nào.

## Các loại test double liên quan

Fake là một trong những loại test double thường được nhắc đến cùng dummy, stub, spy và mock. Chúng có mục đích khác nhau:

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không dùng trong tình huống kiểm thử | Một đối tượng giữ chỗ cho tham số bắt buộc |
| Stub | Trả về dữ liệu đã định trước | Dịch vụ tra cứu luôn trả về một khách hàng mẫu |
| Fake | Có triển khai đơn giản nhưng hoạt động được | Repository lưu trong bộ nhớ |
| Spy | Ghi nhận cách đối tượng được gọi | Bộ ghi nhận số lần gửi thông báo |
| Mock | Thiết lập và xác minh tương tác mong đợi | Xác minh cổng thanh toán nhận đúng số tiền |

Không phải mọi test double đều là fake. Stub thường chỉ cung cấp câu trả lời đã định trước, còn fake có logic thực thi đơn giản. Mock tập trung vào việc xác minh tương tác. Việc lựa chọn loại nào phụ thuộc vào điều cần kiểm tra và ranh giới phụ thuộc của thành phần.

## Kết hợp Fake It với dependency injection

Dependency injection là cách truyền phụ thuộc từ bên ngoài vào đối tượng, thường qua constructor hoặc phương thức. Nó giúp thay thế phụ thuộc thật bằng test double trong kiểm thử.

Ví dụ, dịch vụ đặt hàng nhận repository qua constructor:

```java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void place(Order order) {
        repository.save(order);
    }
}
```

Trong kiểm thử, có thể truyền `InMemoryOrderRepository` vào `OrderService`. Khi đó kiểm thử tập trung vào hành vi của dịch vụ, còn fake repository cung cấp lưu trữ đơn giản. Đây là cách sử dụng fake test double.

Trong quá trình viết chính `OrderService` theo TDD, lập trình viên vẫn có thể dùng Fake It nếu kiểm thử đầu tiên chỉ yêu cầu một kết quả đơn giản. Hai kỹ thuật có thể cùng xuất hiện trong một dự án nhưng giải quyết hai vấn đề riêng: một kỹ thuật điều khiển bước tiến triển của mã, kỹ thuật kia kiểm soát phụ thuộc trong kiểm thử.

## Khi nào nên dùng Fake It?

Fake It hữu ích khi:

- Kiểm thử hiện tại mô tả một hành vi nhỏ và giá trị mong đợi rõ ràng.
- Lập trình viên chưa cần hoặc chưa muốn quyết định thuật toán tổng quát ngay.
- Có thể bổ sung ví dụ tiếp theo để kiểm chứng cách tổng quát hóa.
- Bước triển khai tạm thời nhỏ, dễ hiểu và dễ thay thế.
- Việc đi từng bước giúp khám phá API hoặc làm rõ thiết kế.

Không nên dùng Fake It một cách máy móc:

- Nếu thuật toán đã rõ, việc trả về hằng số rồi thêm nhiều kiểm thử không mang lại giá trị.
- Nếu không bổ sung ví dụ hoặc kiểm tra các nhánh liên quan, mã có thể dừng ở trạng thái chỉ khớp với kiểm thử đầu tiên.
- Không giữ mã giả lập trong sản phẩm sau khi các yêu cầu mới chứng minh nó không còn đúng.
- Không viết thêm kiểm thử chỉ để ép một giải pháp đã biết thành nhiều bước không cần thiết.
- Không dùng Fake It để che giấu yêu cầu chưa rõ; kết quả mong đợi vẫn phải được xác nhận.

Fake It có thể giúp người mới hiểu cách làm việc theo vòng lặp nhỏ. Tuy nhiên, cần giải thích rõ rằng phần mã trả về hằng số là bước chuyển tiếp có chủ đích, không phải thiết kế hoàn chỉnh.

## Những lỗi thường gặp khi nhầm hai khái niệm

- **Gọi mọi đối tượng giả lập là Fake It:** Fake It là kỹ thuật triển khai; fake là một loại test double. Hãy gọi đúng tên để trao đổi chính xác.
- **Nghĩ rằng Fake It cho phép giữ mã giả:** mã phải được tổng quát hóa khi có thêm ví dụ và phải đáp ứng toàn bộ kiểm thử liên quan.
- **Dùng fake repository để chứng minh cơ sở dữ liệu thật hoạt động:** fake chỉ xác minh hành vi của thành phần trong điều kiện lưu trữ giả lập; cần kiểm thử tích hợp cho database thật.
- **Nhầm stub với fake:** stub thường trả về dữ liệu định trước, trong khi fake có triển khai hoạt động được, dù đơn giản.
- **Tạo fake quá phức tạp:** nếu fake mô phỏng gần như toàn bộ hệ thống thật, nó có thể trở thành một hệ thống thứ hai cần bảo trì. Chỉ triển khai phần hợp đồng mà kiểm thử cần.
- **Mock mọi phụ thuộc:** mock quá mức làm kiểm thử phụ thuộc chi tiết nội bộ. Hãy chọn fake, stub hoặc mock theo hành vi cần xác minh.
- **Không kiểm tra tính tương thích của fake:** fake có thể khác hành vi thật. Với hợp đồng quan trọng, cân nhắc dùng cùng bộ kiểm thử hợp đồng cho fake và adapter thật.

## Quy trình thực hành và checklist

Khi thực hiện bước Green, hãy đi theo trình tự:

1. Đọc kiểm thử đỏ và xác định chính xác hành vi cần làm cho đạt.
2. Chọn Obvious Implementation nếu cách giải quyết đã rõ; nếu cần giữ bước nhỏ, có thể Fake It.
3. Chạy lại kiểm thử để xác nhận trạng thái xanh.
4. Nếu dùng Fake It, thêm ví dụ độc lập tiếp theo để kiểm tra và tổng quát hóa quy tắc.
5. Khi thành phần cần phụ thuộc bên ngoài, xác định ranh giới và chọn test double phù hợp; dùng fake test double nếu cần triển khai đơn giản có thể hoạt động.
6. Refactor khi các kiểm thử liên quan đều xanh và chạy lại chúng sau thay đổi.
7. Bổ sung kiểm thử tích hợp cho những hành vi mà fake không thể xác minh, chẳng hạn truy vấn hoặc giao tiếp với hệ thống thật.

Trước khi kết thúc vòng, kiểm tra:

- [ ] Mã ở bước Green đáp ứng kiểm thử hiện tại.
- [ ] Nếu dùng Fake It, đã có kế hoạch kiểm chứng bằng ví dụ tiếp theo và không nhầm mã tạm với triển khai hoàn chỉnh.
- [ ] Fake test double (nếu có) có hợp đồng và phạm vi sử dụng rõ ràng.
- [ ] Kiểm thử không phụ thuộc vào dịch vụ ngoài hoặc dữ liệu môi trường không ổn định.
- [ ] Các giới hạn của fake so với hệ thống thật đã được nhận diện.
- [ ] Refactor không làm thay đổi hành vi đã xác nhận.

## Kết luận

Fake It trong TDD là kỹ thuật làm cho một kiểm thử hiện tại đạt bằng triển khai đơn giản nhất, rồi dùng các ví dụ mới để tổng quát hóa mã. Fake test double là đối tượng thay thế phụ thuộc thật bằng một triển khai đơn giản nhưng hoạt động được, thường dùng như kho dữ liệu trong bộ nhớ. Phân biệt hai khái niệm giúp nhóm sử dụng Fake It đúng lúc trong Red–Green–Refactor, lựa chọn test double đúng mục đích và biết khi nào cần kiểm thử tích hợp với hệ thống thật.
