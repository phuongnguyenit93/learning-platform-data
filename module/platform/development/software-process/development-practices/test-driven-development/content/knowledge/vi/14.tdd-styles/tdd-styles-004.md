# Cách tiếp cận từ trong ra ngoài đối với logic nghiệp vụ

Trong Test-Driven Development (TDD), nhóm có thể bắt đầu một tính năng từ nhiều điểm khác nhau. Với cách tiếp cận **từ trong ra ngoài (inside-out)**, lập trình viên bắt đầu ở phần lõi nghiệp vụ: các quy tắc, phép tính, bất biến và mô hình miền có thể diễn đạt độc lập với cơ sở dữ liệu, mạng hoặc giao diện người dùng. Sau khi những hành vi cốt lõi được kiểm thử và triển khai, nhóm mở rộng dần ra lớp ứng dụng, các cổng giao tiếp và adapter hạ tầng.

Cách làm này phù hợp khi giá trị chính của tính năng nằm ở quy tắc nghiệp vụ có thể xác định rõ, chẳng hạn tính giá, chiết khấu, phân quyền, tính phí hoặc chuyển trạng thái. Nó giúp nhóm làm rõ các quyết định miền trước khi nối chúng với hệ thống bên ngoài. Tuy vậy, “từ trong ra ngoài” không có nghĩa là phải thiết kế toàn bộ mô hình miền trước, cũng không có nghĩa là viết test cho mọi hàm nhỏ. Mỗi vòng Red–Green–Refactor vẫn nên tập trung vào một hành vi có ý nghĩa.

Với module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, cách tiếp cận này giúp người học dùng JUnit mô tả quy tắc nghiệp vụ, phát triển mô hình miền qua ví dụ, rồi kết nối mô hình đó với use case và adapter. Kiểm thử được viết trước ở ranh giới có ý nghĩa, mã tối thiểu được bổ sung để làm test xanh, sau đó thiết kế được cải thiện khi có thêm hiểu biết.

## Ý tưởng của cách tiếp cận từ trong ra ngoài

Một ứng dụng thường có thể được nhìn thành các lớp trách nhiệm:

- **Lõi miền (domain core):** mô hình dữ liệu có ý nghĩa nghiệp vụ, quy tắc, chính sách và bất biến.
- **Lớp ứng dụng (application/use case):** điều phối một hành động của người dùng hoặc hệ thống, gọi các quy tắc miền và phối hợp phụ thuộc.
- **Cổng và adapter (ports and adapters):** giao tiếp với cơ sở dữ liệu, API, hàng đợi, hệ thống tệp hoặc giao diện.

Inside-out bắt đầu từ hành vi trong lõi miền. Khi một quy tắc đã rõ và có kiểm thử bảo vệ, lớp ứng dụng có thể sử dụng quy tắc đó. Sau đó nhóm bổ sung adapter và kiểm thử tích hợp để xác nhận các ranh giới thực.

```mermaid
flowchart TD
    A[Kiểm thử quy tắc miền] --> B[Mô hình và chính sách miền]
    B --> C[Use case điều phối]
    C --> D[Cổng và adapter]
    D --> E[Kiểm thử tích hợp và luồng đầu cuối]
```

Mũi tên thể hiện hướng mở rộng phạm vi công việc. Trong thực tế, mỗi lớp vẫn có thể quay lại chu trình Red–Green–Refactor riêng; không cần hoàn thành toàn bộ lớp bên trong rồi mới được viết test ở lớp ngoài.

## Bắt đầu từ quy tắc nghiệp vụ có thể quan sát

Điểm bắt đầu nên là một quyết định mà người dùng, nghiệp vụ hoặc thành phần khác quan tâm. Ví dụ:

- Thành viên được giảm giá khi tổng đơn đạt ngưỡng.
- Số lượng sản phẩm phải là số nguyên dương.
- Một đơn chỉ được chuyển từ `PENDING` sang `PAID` khi điều kiện thanh toán hợp lệ.
- Phí giao hàng thay đổi theo khu vực và tổng giá trị đơn.
- Người dùng chỉ được truy cập tài nguyên nếu có quyền tương ứng.

Hãy mô tả quy tắc bằng dữ liệu đầu vào và kết quả mong đợi. Nếu quy tắc có ngưỡng, xác định giá trị ngay dưới ngưỡng, bằng ngưỡng và ngay trên ngưỡng. Nếu có nhiều điều kiện, kiểm tra từng điều kiện độc lập trước khi kiểm tra tổ hợp. Cách diễn đạt này tạo ra ví dụ rõ ràng để viết test đầu tiên.

Tránh bắt đầu từ một phương thức tiện ích quá nhỏ chỉ vì nó dễ kiểm thử, nếu phương thức đó không đại diện cho hành vi miền. Ví dụ, test một hàm nối chuỗi có thể hữu ích nhưng không nhất thiết giúp hiểu quy tắc định giá. Chọn hành vi ở mức nghiệp vụ đủ nhỏ để có thể hoàn thành trong một vòng lặp ngắn.

## Ví dụ: chính sách chiết khấu cho đơn hàng

Giả sử cửa hàng có quy tắc sau:

- Mỗi dòng hàng có mã sản phẩm, đơn giá và số lượng.
- Đơn hàng phải có ít nhất một dòng.
- Đơn giá không âm và số lượng phải lớn hơn không.
- Thành viên được giảm 10% khi tổng tiền hàng đạt ít nhất 500.000 đồng.
- Khách không phải thành viên hoặc đơn chưa đạt ngưỡng không được giảm.

Quy tắc chiết khấu không cần truy cập mạng hoặc cơ sở dữ liệu. Đây là một điểm bắt đầu phù hợp cho inside-out.

### Viết test đầu tiên cho quy tắc miền

Trước khi triển khai `DiscountPolicy`, hãy viết test mô tả điều kiện đủ tư cách nhận giảm giá:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void givesMemberDiscountWhenSubtotalReachesThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), true);
        var policy = new DiscountPolicy();

        int discount = policy.discountFor(order);

        assertEquals(50_000, discount);
    }
}
```

Ở thời điểm viết test đầu tiên, các kiểu `Order`, `OrderLine` và `DiscountPolicy` có thể chưa tồn tại. Test sẽ chưa biên dịch hoặc chưa chạy thành công. Hãy tạo phần khai báo tối thiểu cần thiết rồi chạy test để quan sát trạng thái Red do hành vi chiết khấu chưa được cài đặt. Không nên coi lỗi cấu hình JUnit hoặc lỗi biên dịch do import sai là bằng chứng Red của yêu cầu.

### Triển khai mô hình miền tối thiểu

Mô hình miền giữ các bất biến cơ bản và tính tổng tiền từ các dòng hàng:

```java
import java.util.List;

record OrderLine(String productId, int unitPrice, int quantity) {
    OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("productId is required");
        }
        if (unitPrice < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        productId = productId.strip();
    }

    int lineTotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

record Order(List<OrderLine> lines, boolean member) {
    Order {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain at least one line");
        }
        lines = List.copyOf(lines);
    }

    int subtotal() {
        int total = 0;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.lineTotal());
        }
        return total;
    }
}
```

`OrderLine` bảo vệ quy tắc của một dòng hàng. `Order` bảo vệ điều kiện đơn không rỗng và tính tổng từ các dòng. `Math.multiplyExact` và `Math.addExact` làm tràn số được báo thành lỗi thay vì âm thầm tạo ra tổng sai. Ví dụ dùng số nguyên theo đơn vị tiền nhỏ nhất để phép tính có tính xác định; hệ thống thực tế cần quy định rõ đơn vị tiền tệ, quy tắc làm tròn và giới hạn giá trị.

Chính sách chiết khấu được cài đặt riêng:

```java
final class DiscountPolicy {
    int discountFor(Order order) {
        int subtotal = order.subtotal();
        if (order.member() && subtotal >= 500_000) {
            return subtotal / 10;
        }
        return 0;
    }
}
```

Sau khi test đầu tiên chuyển xanh, bổ sung test cho các trường hợp quan trọng khác:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 499_999, 1)), true);

        assertEquals(0, policy.discountFor(order));
    }

    @Test
    void givesNoDiscountToNonMemberAtThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), false);

        assertEquals(0, policy.discountFor(order));
    }

    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order(List.of(), true));
    }

    @Test
    void rejectsAZeroQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-1", 100_000, 0));
    }
}
```

Các test tập trung vào hợp đồng miền: ngưỡng chiết khấu, tư cách thành viên và bất biến của dữ liệu. Chúng không cần mock repository hoặc HTTP client vì quy tắc chưa phụ thuộc những hệ thống đó.

### Refactor khi hiểu biết về miền tăng lên

Sau khi test xanh, có thể xem xét các thay đổi như đặt tên rõ hơn cho ngưỡng, đưa phần trăm giảm giá thành cấu hình miền, hoặc chuyển phép tính sang một đối tượng chính sách có trách nhiệm riêng. Mỗi thay đổi cần giữ test hiện tại xanh.

Không nên tạo abstraction chỉ để làm ví dụ trông tổng quát. Nếu cửa hàng chỉ có một ngưỡng và một tỷ lệ chiết khấu, hằng số có tên có thể đủ. Khi nghiệp vụ bổ sung nhiều hạng thành viên, nhiều loại khuyến mại hoặc thời gian hiệu lực, test mới sẽ dẫn dắt việc tách chính sách thành các thành phần phù hợp.

## Mở rộng ra lớp ứng dụng

Khi quy tắc miền đã có thể sử dụng, lớp ứng dụng điều phối một ca sử dụng. Ví dụ, `CreateQuoteService` nhận đơn hàng, yêu cầu chính sách tính chiết khấu, tạo báo giá và lưu báo giá qua một repository.

```java
record Quote(String orderId, int subtotal, int discount, int amountDue) {}

interface QuoteRepository {
    void save(Quote quote);
}

final class CreateQuoteService {
    private final DiscountPolicy discountPolicy;
    private final QuoteRepository quotes;

    CreateQuoteService(DiscountPolicy discountPolicy, QuoteRepository quotes) {
        this.discountPolicy = discountPolicy;
        this.quotes = quotes;
    }

    Quote create(String orderId, Order order) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        int subtotal = order.subtotal();
        int discount = discountPolicy.discountFor(order);
        Quote quote = new Quote(orderId.strip(), subtotal, discount,
                Math.subtractExact(subtotal, discount));
        quotes.save(quote);
        return quote;
    }
}
```

Use case không tự viết lại quy tắc chiết khấu. Nó điều phối dữ liệu và lưu kết quả. Ranh giới `QuoteRepository` cho phép test thay thế kho lưu trữ bằng fake.

Một fake repository nhỏ:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryQuoteRepository implements QuoteRepository {
    private final Map<String, Quote> quotes = new HashMap<>();

    @Override
    public void save(Quote quote) {
        quotes.put(quote.orderId(), quote);
    }

    Optional<Quote> findByOrderId(String orderId) {
        return Optional.ofNullable(quotes.get(orderId));
    }
}
```

Test lớp ứng dụng xác nhận kết quả được tính từ chính sách miền và được lưu qua repository:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CreateQuoteServiceTest {
    @Test
    void createsAndStoresQuoteUsingDomainDiscountPolicy() {
        var repository = new InMemoryQuoteRepository();
        var service = new CreateQuoteService(new DiscountPolicy(), repository);
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), true);

        Quote quote = service.create("ORD-42", order);

        assertEquals(new Quote("ORD-42", 500_000, 50_000, 450_000), quote);
        assertEquals(quote, repository.findByOrderId("ORD-42").orElseThrow());
    }
}
```

Ở lớp này, fake repository giúp kiểm tra việc điều phối và lưu trạng thái mà không cần khởi động cơ sở dữ liệu. Không cần mock `DiscountPolicy` nếu chính sách là một đối tượng miền nhẹ, xác định và đã có test riêng. Dùng đối tượng thật thường giúp test thể hiện luồng nghiệp vụ rõ hơn.

## Mở rộng đến adapter và kiểm thử tích hợp

Sau khi use case hoạt động với hợp đồng repository, ứng dụng có thể cung cấp adapter cơ sở dữ liệu thực. Ở bước này, câu hỏi kiểm thử thay đổi: không còn chỉ là “quy tắc chiết khấu có đúng không?” mà còn là “adapter có lưu và đọc báo giá đúng cách không?”.

Các kiểm thử phù hợp ở ranh giới bao gồm:

- Integration test xác nhận báo giá được ánh xạ đúng vào bảng và đọc lại đúng giá trị.
- Kiểm thử transaction nếu việc lưu báo giá liên quan đến nhiều thao tác cần nguyên tử.
- Kiểm thử ràng buộc duy nhất nếu `orderId` phải duy nhất.
- Kiểm thử API hoặc end-to-end cho một luồng tạo báo giá quan trọng qua giao diện thực.

Không dùng fake để kết luận rằng SQL, mapping ORM hoặc transaction hoạt động. Fake chỉ mô phỏng hợp đồng trong bộ nhớ. Cần ít nhất một nhóm kiểm thử ở mức tích hợp để bảo vệ adapter và cấu hình hạ tầng.

## Inside-out khác gì với outside-in?

Hai cách tiếp cận đều có thể dùng TDD và đều có giá trị. Khác biệt chủ yếu nằm ở điểm bắt đầu và cách khám phá thiết kế:

| Khía cạnh | Inside-out (từ trong ra ngoài) | Outside-in (từ ngoài vào trong) |
| --- | --- | --- |
| Điểm bắt đầu | Quy tắc miền, mô hình hoặc chính sách cốt lõi | Hành vi của use case hoặc yêu cầu người dùng |
| Câu hỏi đầu tiên | Quy tắc nghiệp vụ nào cần đúng? | Người dùng hoặc hệ thống bên ngoài cần quan sát điều gì? |
| Cách phát triển | Kiểm thử và xây dựng lõi miền, sau đó nối các lớp bên ngoài | Kiểm thử luồng bên ngoài, tạo cộng tác viên thay thế rồi triển khai dần vào trong |
| Test double thường gặp | Có thể ít dùng ở lõi thuần; dùng fake/stub ở lớp ứng dụng | Thường dùng mock/stub để điều khiển cộng tác viên chưa triển khai |
| Điểm mạnh | Làm rõ chính sách và bất biến miền | Làm rõ luồng người dùng và sự phối hợp giữa các thành phần |
| Rủi ro | Có thể phát triển mô hình miền không gắn với nhu cầu thực tế | Có thể tạo nhiều mock và khóa test vào tương tác hoặc cấu trúc hiện tại |

Không có cách nào luôn tốt hơn. Với hệ thống có nhiều quy tắc tính toán, chính sách hoặc trạng thái miền, inside-out thường là điểm bắt đầu tự nhiên. Với tính năng mà giá trị nằm chủ yếu ở luồng điều phối, tích hợp hoặc trải nghiệm người dùng, outside-in có thể giúp xác định hành vi tổng thể sớm hơn. Nhóm cũng có thể kết hợp: bắt đầu từ một use case để hiểu phạm vi, rồi phát triển một quy tắc miền phức tạp theo inside-out.

## Cách thực hiện một vòng inside-out

Một quy trình thực hành có thể chia thành các bước nhỏ:

1. **Chọn một quy tắc miền:** lấy từ yêu cầu hoặc ví dụ nghiệp vụ cụ thể, không chọn một hàm tiện ích tùy ý.
2. **Viết test hành vi đầu tiên:** chuẩn bị dữ liệu đại diện và assertion mô tả kết quả mong đợi.
3. **Xác nhận Red đúng nguyên nhân:** test phải thất bại vì hành vi chưa tồn tại hoặc chưa đúng, không phải vì môi trường kiểm thử lỗi.
4. **Viết mã miền tối thiểu:** tạo value object, aggregate hoặc policy cần thiết để test xanh.
5. **Bổ sung test biên:** kiểm tra ngưỡng, dữ liệu thiếu, trạng thái không hợp lệ và các điều kiện có ảnh hưởng đến quyết định.
6. **Refactor lõi miền:** cải thiện tên, trách nhiệm và bất biến trong khi giữ test xanh.
7. **Dùng quy tắc trong use case:** thêm điều phối và kiểm thử lớp ứng dụng với phụ thuộc được đưa qua constructor.
8. **Nối adapter:** triển khai repository hoặc cổng giao tiếp, rồi kiểm thử tích hợp ở nơi có hạ tầng thật.

Mỗi bước có thể lặp lại theo nhu cầu. Nếu khi xây dựng use case phát hiện quy tắc miền chưa đầy đủ, quay lại thêm test miền và cải thiện implementation. Không cần xem sơ đồ lớp ban đầu là thiết kế cố định.

## Khi nào nên chọn inside-out?

Inside-out thường phù hợp khi:

- Tính năng chứa quy tắc nghiệp vụ rõ, có thể diễn đạt bằng đầu vào và kết quả.
- Mô hình miền có bất biến hoặc phép tính cần được bảo vệ khi thay đổi.
- Phần lớn rủi ro nằm trong quyết định nghiệp vụ hơn là giao diện hoặc giao thức tích hợp.
- Có thể kiểm thử lõi bằng dữ liệu xác định mà không khởi tạo hạ tầng.
- Nhóm cần hiểu sâu quy tắc trước khi quyết định cách lưu trữ hoặc trình bày dữ liệu.

Ví dụ phù hợp gồm tính chiết khấu, tính phí, kiểm tra điều kiện khoản vay, tính quyền lợi, quy tắc chuyển trạng thái và xử lý lịch đặt chỗ.

## Khi nào inside-out không phải điểm bắt đầu tốt nhất?

Có những tình huống mà phần lõi nghiệp vụ chưa rõ hoặc giá trị chính nằm ở tích hợp:

- Yêu cầu đang khám phá và nhóm chưa biết hành vi nào thực sự quan trọng.
- Tính năng chủ yếu là nối một số dịch vụ hoặc điều phối quy trình đã có.
- Giao diện hoặc giao thức bên ngoài quyết định cấu trúc dữ liệu và luồng xử lý.
- Rủi ro lớn nhất nằm ở tích hợp, quyền truy cập, cấu hình hoặc xử lý lỗi của adapter.
- Việc xây dựng mô hình miền chi tiết trước khi có ví dụ thực tế dễ dẫn đến thiết kế suy đoán.

Trong các trường hợp này, hãy bắt đầu bằng một kiểm thử use case hoặc một thử nghiệm khám phá ngắn để hiểu luồng. Sau đó, khi một quy tắc miền xuất hiện đủ rõ, có thể chuyển sang inside-out cho phần quy tắc đó.

## Những sai lầm cần tránh

### Xây dựng toàn bộ mô hình trước khi có test

Inside-out không phải giấy phép để thiết kế trước mọi entity, service và interface. Hãy để test dẫn dắt từng phần nhỏ. Chỉ thêm khái niệm miền khi một hành vi cần nó.

### Bắt đầu quá sâu ở chi tiết kỹ thuật

Một hàm parse chuỗi hoặc chuyển đổi ngày có thể dễ test, nhưng không nhất thiết đại diện cho quy tắc nghiệp vụ. Hãy chọn hành vi có ý nghĩa với người dùng hoặc chính sách của hệ thống.

### Kiểm thử phương thức private thay vì hành vi miền

Không cần mở rộng quyền truy cập của phương thức private chỉ để test trực tiếp. Kiểm tra hành vi qua API công khai của value object, aggregate hoặc policy. Nếu một quy tắc không thể được quan sát qua hợp đồng, hãy xem lại ranh giới và thiết kế.

### Đưa hạ tầng vào lõi miền

Nếu policy tạo HTTP client hoặc truy vấn database trực tiếp, test miền sẽ chậm và khó cô lập. Đưa phụ thuộc ra lớp ứng dụng qua interface hoặc port, giữ quy tắc miền tập trung vào dữ liệu và quyết định nghiệp vụ.

### Chỉ kiểm thử unit mà bỏ qua tích hợp

Lõi miền xanh không chứng minh adapter lưu đúng dữ liệu hoặc API trao đổi đúng giao thức. Bổ sung integration test ở các ranh giới quan trọng và một số end-to-end test cho luồng thiết yếu.

### Cố định thiết kế quá sớm

Khi thêm trường hợp mới, có thể phát hiện policy ban đầu cần tách hoặc hợp nhất. Refactor là phần bình thường của TDD. Giữ test tập trung vào hành vi để có thể đổi cấu trúc mà không phải viết lại toàn bộ bộ kiểm thử.

## Đánh giá chất lượng khi phát triển từ trong ra ngoài

Sau một vài vòng lặp, hãy xem xét:

- Quy tắc miền có được diễn đạt bằng test với dữ liệu cụ thể và assertion có ý nghĩa không?
- Test có bao phủ các điều kiện biên và bất biến quan trọng không?
- Mô hình miền có giữ trách nhiệm rõ và không phụ thuộc hạ tầng không?
- Use case có điều phối hành vi thay vì lặp lại quy tắc miền không?
- Phụ thuộc có được đưa qua ranh giới rõ ràng và có thể thay thế khi kiểm thử không?
- Fake hoặc stub có mô phỏng đúng hợp đồng cần thiết không?
- Adapter có kiểm thử tích hợp để xác nhận các đặc tính mà fake không thể chứng minh không?
- Refactor có giữ toàn bộ test liên quan xanh và làm thiết kế dễ hiểu hơn không?

Đừng chỉ dùng số lượng test hoặc tỷ lệ bao phủ mã làm thước đo. Một bộ test nhỏ nhưng kiểm tra đúng quy tắc, trường hợp biên và hợp đồng quan trọng có thể hữu ích hơn nhiều test lặp lại hoặc kiểm tra chi tiết nội bộ.

## Lộ trình thực hành

| Giai đoạn | Bài tập | Dấu hiệu đạt |
| --- | --- | --- |
| 1. Chọn quy tắc miền | Viết ví dụ cho chiết khấu, phí hoặc điều kiện chuyển trạng thái | Xác định được đầu vào, điều kiện và kết quả quan sát |
| 2. TDD lõi miền | Viết test đầu tiên, xác nhận Red, triển khai tối thiểu và refactor | Quy tắc chạy độc lập, không cần mock hạ tầng |
| 3. Kiểm thử biên | Bổ sung giá trị dưới/bằng/trên ngưỡng và dữ liệu không hợp lệ | Test làm rõ bất biến và nhánh nghiệp vụ |
| 4. Xây use case | Gọi policy từ application service và lưu kết quả qua port | Use case điều phối, không sao chép quy tắc miền |
| 5. Dùng test double | Thêm fake repository hoặc stub cho phụ thuộc ngoài | Test ứng dụng xác định và không gọi dịch vụ thật |
| 6. Kiểm thử adapter | Kết nối adapter thật trong integration test | Mapping, transaction và giao thức được kiểm tra ở đúng ranh giới |
| 7. Review thiết kế | Refactor mô hình và đánh giá lại phạm vi test | Thiết kế rõ hơn, test bảo vệ hành vi thay vì chi tiết nội bộ |

## Checklist trước khi mở rộng ra lớp ngoài

- Có ít nhất một quy tắc miền cụ thể được mô tả bằng test.
- Test đầu tiên đã thất bại vì đúng lý do trước khi triển khai hành vi.
- Mã miền tối thiểu làm test xanh và các trường hợp quan trọng tiếp theo cũng được kiểm tra.
- Bất biến của dữ liệu được bảo vệ ở nơi phù hợp.
- Phần lõi không cần khởi tạo database, mạng hoặc framework để chạy unit test.
- Nhóm hiểu rõ phần nào là quy tắc miền và phần nào là điều phối hoặc I/O.

Cách tiếp cận từ trong ra ngoài giúp nhóm xây dựng phần mềm dựa trên những quy tắc nghiệp vụ có thể quan sát và kiểm chứng. Bằng cách bắt đầu từ lõi miền, mở rộng từng bước sang use case và adapter, TDD giữ cho mỗi quyết định có ví dụ bảo vệ, đồng thời cho phép thiết kế phát triển khi nhóm hiểu hệ thống sâu hơn.
