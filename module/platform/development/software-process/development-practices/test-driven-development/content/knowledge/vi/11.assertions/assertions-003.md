# Kiểm tra ngoại lệ với kiểu lỗi và thông tin thực sự thuộc hợp đồng

Trong Test-Driven Development (TDD), kiểm thử không chỉ xác nhận kết quả thành công. Nó còn mô tả cách thành phần phản hồi khi đầu vào không hợp lệ, tài nguyên không tồn tại hoặc một quy tắc nghiệp vụ ngăn thao tác tiếp tục. Nếu hợp đồng quy định thao tác phải ném ngoại lệ, kiểm thử cần xác nhận **đúng loại lỗi và những thông tin công khai có ý nghĩa**.

Với JUnit 5, `assertThrows` giúp xác nhận một thao tác ném ngoại lệ thuộc kiểu mong đợi và trả lại chính đối tượng ngoại lệ để ta kiểm tra thêm. Tuy nhiên, kiểm tra ngoại lệ quá rộng sẽ cho phép nhiều lỗi không liên quan làm test xanh; kiểm tra quá sâu vào thông điệp, stack trace hoặc lớp nội bộ lại khiến test dễ vỡ khi triển khai thay đổi. Cần chọn mức xác nhận dựa trên hợp đồng mà bên gọi thực sự được quyền dựa vào.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định khi nào hợp đồng yêu cầu ném ngoại lệ và khi nào lỗi được biểu diễn bằng kết quả trả về.
- Dùng `assertThrows` và `assertThrowsExactly` trong JUnit 5 để xác nhận kiểu ngoại lệ phù hợp.
- Kiểm tra mã lỗi, trường dữ liệu hoặc nguyên nhân chỉ khi chúng là thông tin công khai thuộc hợp đồng.
- Tránh assertion quá rộng hoặc phụ thuộc vào thông điệp và chi tiết triển khai không ổn định.
- Xác nhận thao tác thất bại không tạo ra tác động ngoài ý muốn.
- Tổ chức kiểm thử ngoại lệ cho lỗi đầu vào, lỗi nghiệp vụ và lỗi phụ thuộc.

## 1. Ngoại lệ là một phần của hợp đồng hành vi

Một hợp đồng phần mềm mô tả những gì bên gọi có thể mong đợi khi sử dụng một thành phần. Hợp đồng thường nêu đầu vào hợp lệ, kết quả thành công và phản hồi khi điều kiện không thỏa mãn. Nếu thành phần quy định rằng một thao tác sẽ ném `OrderNotFoundException` khi không tìm thấy đơn hàng, kiểu ngoại lệ đó là một phần của hợp đồng.

Ví dụ về các tình huống có thể được biểu diễn bằng ngoại lệ:

| Tình huống | Phản hồi có thể thuộc hợp đồng | Điều cần kiểm tra |
|---|---|---|
| Số lượng nhỏ hơn 1 | `IllegalArgumentException` hoặc ngoại lệ miền riêng | Kiểu lỗi và có thể cả tên trường sai nếu được công khai |
| Đơn hàng không tồn tại | `OrderNotFoundException` | Kiểu lỗi, mã lỗi và mã đơn nếu chúng được công khai |
| Đơn đã giao nên không thể hủy | `OrderStateConflictException` | Lỗi xung đột trạng thái theo quy tắc nghiệp vụ |
| Kho dữ liệu không truy cập được | Ngoại lệ hạ tầng hoặc lỗi được ánh xạ | Cách thành phần xử lý lỗi phụ thuộc theo hợp đồng |

Không phải mọi lỗi đều cần ngoại lệ. Một số API hoặc miền nghiệp vụ biểu diễn kết quả thất bại bằng kiểu `Result`, `Either` hoặc một đối tượng phản hồi có trạng thái. Hãy kiểm thử cách biểu diễn mà hợp đồng đã chọn; không ép mọi tình huống lỗi thành ngoại lệ chỉ vì JUnit có `assertThrows`.

### Phân biệt lỗi được dự kiến và lỗi ngoài dự kiến

Một ngoại lệ có thể là phản hồi hợp lệ của thành phần, chẳng hạn từ chối số lượng âm. Nó cũng có thể là dấu hiệu của lỗi lập trình, chẳng hạn `NullPointerException` do quên khởi tạo dữ liệu. Test nên xác nhận ngoại lệ được quy định, không nên chấp nhận bất kỳ ngoại lệ nào như thể mọi lỗi đều là kết quả đúng.

Nếu hợp đồng yêu cầu `InvalidQuantityException`, kiểm thử bằng `RuntimeException.class` quá rộng: cả `NullPointerException`, `IllegalStateException` hoặc một lỗi không liên quan cũng có thể khiến test đạt. Dùng kiểu cụ thể để phát hiện khi mã vô tình chuyển sang một loại lỗi khác.

## 2. Dùng `assertThrows` trong JUnit 5

`assertThrows` nhận kiểu ngoại lệ mong đợi và một thao tác cần thực thi. Nếu thao tác ném ngoại lệ thuộc kiểu đó hoặc kiểu con, assertion đạt và trả về đối tượng ngoại lệ. Nếu không có ngoại lệ, hoặc ngoại lệ không tương thích, test thất bại.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class QuantityValidatorTest {
    @Test
    void rejectsZeroQuantity() {
        QuantityValidator validator = new QuantityValidator();

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(0));
    }
}
```

Lambda truyền vào `assertThrows` là phần hành động cần được kiểm tra. JUnit chỉ đánh giá ngoại lệ phát sinh trong thao tác này. Vì vậy, hãy chuẩn bị đối tượng và dữ liệu trước assertion, rồi đặt đúng lời gọi cần kiểm tra bên trong lambda.

### Tránh bắt nhầm ngoại lệ từ phần chuẩn bị

Không nên đưa toàn bộ phần sắp đặt vào lambda nếu việc khởi tạo cũng có thể ném cùng loại ngoại lệ:

```java
// Không rõ thao tác nào đã ném IllegalArgumentException.
assertThrows(IllegalArgumentException.class, () -> {
    QuantityValidator validator = new QuantityValidator(null);
    validator.validate(0);
});
```

Nếu constructor ném ngoại lệ, test vẫn xanh dù mục tiêu thực sự là kiểm tra `validate(0)`. Tách phần chuẩn bị ra ngoài:

```java
QuantityValidator validator = new QuantityValidator();

assertThrows(
        IllegalArgumentException.class,
        () -> validator.validate(0));
```

Nguyên tắc này cũng giúp test dễ đọc: người đọc biết chính xác thao tác nào phải thất bại.

### Kiểm tra kiểu ngoại lệ chính xác

`assertThrows(ExpectedType.class, action)` chấp nhận cả ngoại lệ có kiểu con của `ExpectedType`. Điều đó phù hợp khi hợp đồng cho phép một họ ngoại lệ. Nếu hợp đồng yêu cầu chính xác một lớp và không cho phép kiểu con, JUnit Jupiter 5.8 trở lên cung cấp `assertThrowsExactly`:

```java
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;

@Test
void rejectsInvalidQuantityWithTheDeclaredExceptionType() {
    QuantityValidator validator = new QuantityValidator();

    assertThrowsExactly(
            InvalidQuantityException.class,
            () -> validator.validate(-1));
}
```

Chỉ dùng kiểm tra chính xác khi tính chính xác của kiểu là một phần của hợp đồng. Nếu bên gọi có thể xử lý an toàn mọi ngoại lệ thuộc một lớp cha, `assertThrows` thường linh hoạt hơn. Kiểm tra chính xác một cách máy móc có thể làm test thất bại khi hệ thống bổ sung một kiểu con hợp lệ mà không làm thay đổi cách bên gọi sử dụng hợp đồng.

## 3. Chọn mức cụ thể của kiểu lỗi

Hãy chọn kiểu ngoại lệ nhỏ nhất thể hiện đúng loại lỗi mà bên gọi cần phân biệt. Không nên kiểm tra một lớp quá tổng quát chỉ vì nó dễ dùng.

| Assertion | Mức kiểm tra | Khi phù hợp |
|---|---|---|
| `assertThrows(RuntimeException.class, action)` | Rất rộng | Hiếm khi phù hợp với hợp đồng; thường che giấu lỗi không liên quan |
| `assertThrows(IllegalArgumentException.class, action)` | Lỗi đối số không hợp lệ | Khi API dùng kiểu chuẩn và bên gọi chỉ cần phân biệt lỗi đầu vào |
| `assertThrows(OrderNotFoundException.class, action)` | Lỗi miền cụ thể, cho phép kiểu con | Khi hợp đồng công khai một loại lỗi miền |
| `assertThrowsExactly(OrderNotFoundException.class, action)` | Chính xác lớp lỗi | Khi hợp đồng yêu cầu chính lớp đó, không chấp nhận kiểu con |

### Dùng ngoại lệ miền khi cần phân biệt quy tắc nghiệp vụ

`IllegalArgumentException` có thể đủ cho một hàm tiện ích nhỏ. Với nghiệp vụ, các ngoại lệ riêng như `OrderNotFoundException`, `OrderAlreadyShippedException` hoặc `InsufficientBalanceException` thường giúp bên gọi hiểu lý do thất bại và quyết định cách phản hồi.

Không cần tạo một lớp ngoại lệ cho mọi câu lệnh. Tạo kiểu riêng khi nó đại diện cho một tình huống mà bên gọi có thể xử lý khác nhau hoặc là một phần của giao diện công khai. Nếu mọi trường hợp đều được xử lý giống nhau, một kiểu chung đã được thống nhất có thể phù hợp.

## 4. Kiểm tra thông tin thực sự thuộc hợp đồng

`assertThrows` trả về đối tượng ngoại lệ. Ta có thể kiểm tra các thuộc tính công khai của nó nếu chúng có ý nghĩa đối với bên gọi, chẳng hạn:

- Mã lỗi ổn định được tài liệu hóa.
- Tên trường hoặc tham số không hợp lệ.
- Mã định danh tài nguyên không tìm thấy, nếu chính sách cho phép công khai.
- Nguyên nhân gốc được bảo toàn khi hợp đồng yêu cầu bọc ngoại lệ.
- Trạng thái hoặc loại xung đột mà bên gọi cần phân biệt.

Ví dụ, một ngoại lệ miền có mã lỗi ổn định:

```java
public final class OrderNotFoundException extends RuntimeException {
    private final String code;
    private final String orderId;

    public OrderNotFoundException(String orderId) {
        super("Order was not found");
        this.code = "ORDER_NOT_FOUND";
        this.orderId = orderId;
    }

    public String code() {
        return code;
    }

    public String orderId() {
        return orderId;
    }
}
```

Dịch vụ sử dụng repository và ném ngoại lệ khi không có kết quả. Giả sử `Order` là kiểu miền đã có trong ứng dụng:

```java
import java.util.Objects;
import java.util.Optional;

public interface OrderLookup {
    Optional<Order> findById(String orderId);
}

public class OrderService {
    private final OrderLookup repository;

    public OrderService(OrderLookup repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Order findOrder(String orderId) {
        return repository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

Kiểm thử có thể xác nhận kiểu lỗi, mã lỗi và mã đơn được công khai:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void reportsOrderNotFoundWithStableCodeAndIdentifier() {
        OrderLookup repository = orderId -> Optional.empty();
        OrderService service = new OrderService(repository);

        OrderNotFoundException exception = assertThrows(
                OrderNotFoundException.class,
                () -> service.findOrder("ORD-404"));

        assertEquals("ORDER_NOT_FOUND", exception.code());
        assertEquals("ORD-404", exception.orderId());
    }
}
```

Ở đây `code()` và `orderId()` được xem là thông tin công khai theo hợp đồng ví dụ. Nếu hệ thống không công khai mã đơn trong lỗi vì lý do bảo mật, không nên kiểm tra hoặc trả về trường đó. Chỉ kiểm tra thông tin mà bên gọi thực sự được phép sử dụng.

### Có nên kiểm tra thông điệp ngoại lệ?

Thông điệp thường dành cho log hoặc người vận hành. Nó có thể thay đổi khi câu chữ được biên tập, dịch sang ngôn ngữ khác hoặc bổ sung ngữ cảnh. Vì vậy, không nên mặc định kiểm tra toàn bộ `getMessage()`.

Chỉ kiểm tra thông điệp khi chính thông điệp là một phần của giao diện được cam kết, chẳng hạn một thư viện công khai yêu cầu câu chữ cụ thể. Với API dành cho người dùng, tốt hơn nên kiểm tra mã lỗi hoặc trường phản hồi ổn định; phần hiển thị có thể được bản địa hóa độc lập.

Nếu chỉ cần bảo đảm thông điệp có một mã hoặc đoạn văn bản được tài liệu hóa, hãy kiểm tra đúng phần đó thay vì so sánh cả chuỗi. Tuy nhiên, một thuộc tính có cấu trúc như `code` thường rõ ràng và bền vững hơn so với phân tích văn bản thông điệp.

## 5. Kiểm tra nguyên nhân gốc khi ngoại lệ được bọc

Một lớp có thể bắt ngoại lệ từ thư viện hoặc hạ tầng rồi bọc nó bằng ngoại lệ miền hoặc ngoại lệ ứng dụng. Ví dụ, adapter đọc dữ liệu có thể chuyển `SQLException` thành `OrderStorageException`. Trong trường hợp đó, hợp đồng có thể quy định loại ngoại lệ bên ngoài và bảo toàn nguyên nhân để chẩn đoán.

```java
public class OrderStorageException extends RuntimeException {
    public OrderStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Nếu việc bảo toàn nguyên nhân là một phần của hợp đồng, kiểm thử có thể xác nhận:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.SQLException;

@Test
void wrapsStorageFailureAndPreservesItsCause() {
    OrderStorageException exception = assertThrows(
            OrderStorageException.class,
            () -> repositoryAdapter.load("ORD-7"));

    assertInstanceOf(SQLException.class, exception.getCause());
}
```

Đoạn test giả định adapter được cấu hình để gặp một lỗi lưu trữ xác định. Trong test thực tế, hãy dùng stub hoặc database test để tạo tình huống đó một cách có kiểm soát. Không nên kiểm tra tên lớp driver, thông điệp SQL hoặc stack trace cụ thể nếu chúng không thuộc hợp đồng của adapter.

### Khi nào không cần kiểm tra `cause`?

Nếu bên gọi chỉ cần biết thao tác lưu thất bại và không được phép phụ thuộc vào loại lỗi của thư viện bên dưới, việc kiểm tra nguyên nhân cụ thể sẽ ràng buộc test vào hạ tầng. Khi đó, chỉ xác nhận ngoại lệ ứng dụng được quy định. Kiểm tra chi tiết nguyên nhân trong test của adapter hoặc lớp chuyển đổi lỗi nếu đó là trách nhiệm của lớp này.

## 6. Xác nhận không có tác động ngoài ý muốn

Một thao tác thất bại đôi khi phải giữ nguyên trạng thái hoặc không gọi phụ thuộc. Ví dụ, số tiền không hợp lệ cần bị từ chối trước khi gọi cổng thanh toán; đơn đã giao không được chuyển sang `CANCELLED` khi yêu cầu hủy bị từ chối.

Kiểm tra ngoại lệ nên xác nhận cả hai phần nếu chúng thuộc hợp đồng:

1. Thao tác ném đúng ngoại lệ.
2. Trạng thái hoặc tác động liên quan không xảy ra.

Ví dụ với một fake gateway ghi nhận số lần được gọi và `FakeOrderRepository` đã giới thiệu ở phần trước:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class RecordingPaymentGateway implements PaymentGateway {
    private int calls;

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        calls++;
        return PaymentResult.APPROVED;
    }

    int callCount() {
        return calls;
    }
}

class CheckoutValidationTest {
    @Test
    void rejectsInvalidAmountBeforeCallingPaymentGateway() {
        RecordingPaymentGateway gateway = new RecordingPaymentGateway();
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout("ORD-9", 0));

        assertEquals(0, gateway.callCount());
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

Việc kiểm tra `callCount()` có ý nghĩa vì hợp đồng quy định đầu vào không hợp lệ phải bị từ chối trước khi gửi yêu cầu thanh toán. Nếu số lần gọi helper nội bộ không ảnh hưởng bên ngoài, không cần xác nhận chúng. Hãy tập trung vào tác động mà người dùng hoặc hệ thống khác có thể nhận biết.

Với trạng thái miền, có thể kiểm tra giá trị trước và sau thao tác. Ví dụ, khi hủy đơn đã giao bị từ chối, trạng thái vẫn là `DELIVERED`. Điều đó bảo vệ quy tắc không được thay đổi dữ liệu khi hành động không hợp lệ.

## 7. Kiểm thử các nhóm lỗi khác nhau

Một chức năng có thể có nhiều lý do thất bại. Hãy chọn ví dụ riêng cho từng loại lỗi mà bên gọi cần phân biệt.

| Nhóm lỗi | Ví dụ | Điều nên xác nhận |
|---|---|---|
| Lỗi đầu vào | Số lượng bằng 0 hoặc âm | Kiểu lỗi đầu vào và trường sai nếu công khai |
| Không tìm thấy | Mã đơn không tồn tại | Ngoại lệ miền hoặc phản hồi not-found theo hợp đồng |
| Xung đột nghiệp vụ | Hủy đơn đã giao | Kiểu lỗi xung đột hoặc mã lỗi ổn định |
| Không đủ điều kiện | Số dư không đủ để thanh toán | Lỗi miền và dữ liệu cần thiết để bên gọi xử lý |
| Lỗi hạ tầng | Kho dữ liệu không truy cập được | Cách lỗi được chuyển đổi hoặc truyền lên theo hợp đồng |
| Lỗi xác thực/phân quyền | Người gọi không có quyền | Phản hồi bảo mật; tránh làm lộ dữ liệu không được phép |

Không gộp mọi tình huống vào một test dùng `Exception.class`. Khi từng lỗi có cách xử lý khác nhau, test riêng giúp tài liệu hóa rõ hợp đồng và làm báo cáo thất bại dễ hiểu.

### Lỗi đầu vào

Với API nhỏ, kiểu chuẩn như `IllegalArgumentException` có thể đủ:

```java
assertThrows(
        IllegalArgumentException.class,
        () -> calculator.calculateQuantity(0));
```

Nếu ứng dụng cần trả mã lỗi theo trường, có thể dùng ngoại lệ miền hoặc kết quả xác thực có cấu trúc để bên gọi nhận diện trường sai mà không phân tích thông điệp.

### Lỗi nghiệp vụ

Lỗi nghiệp vụ nên diễn đạt quy tắc bị vi phạm. Ví dụ `OrderStateConflictException` cho biết thao tác không hợp lệ với trạng thái hiện tại. Test nên xác nhận kiểu hoặc mã lỗi mà bên gọi dùng để quyết định phản hồi. Nếu hợp đồng còn quy định trạng thái hiện tại được cung cấp trong ngoại lệ, kiểm tra thuộc tính đó.

### Lỗi hạ tầng

Không nên để test đơn vị phụ thuộc vào một máy chủ thật để tạo lỗi mạng. Dùng stub hoặc fake để mô phỏng timeout, lỗi kết nối hoặc phản hồi không hợp lệ. Sau đó, kiểm thử adapter riêng với môi trường tích hợp để xác nhận cách chuyển đổi lỗi từ giao thức thật.

## 8. Ngoại lệ checked và unchecked

Java có ngoại lệ checked, là các kiểu con của `Exception` nhưng không phải `RuntimeException`, và ngoại lệ unchecked như `IllegalArgumentException`. JUnit `assertThrows` dùng được cho cả hai.

Ví dụ với thao tác đọc file có thể ném `IOException`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportReaderTest {
    @TempDir
    Path tempDirectory;

    @Test
    void reportsIoFailureWhenFileCannotBeRead() {
        ReportReader reader = new ReportReader();
        Path missingFile = tempDirectory.resolve("missing.csv");

        assertThrows(IOException.class, () -> reader.read(missingFile.toString()));
    }
}
```

Lambda được JUnit thực thi thông qua `Executable`, cho phép thao tác ném ngoại lệ. Test cần tạo điều kiện lỗi một cách ổn định; ví dụ có thể dùng file không tồn tại trong thư mục tạm hoặc một fake file system nếu lớp hỗ trợ abstraction tương ứng.

Việc một API khai báo `throws IOException` không có nghĩa mọi lỗi đều phải kiểm tra trong mọi test. Chọn các trường hợp quan trọng theo hợp đồng và trách nhiệm của thành phần. Với lỗi được chuyển đổi thành kết quả hoặc ngoại lệ miền, hãy kiểm tra ở ranh giới thực hiện chuyển đổi.

## 9. Dùng `assertDoesNotThrow` đúng mục đích

`assertDoesNotThrow` xác nhận một thao tác không ném ngoại lệ. Nó có thể hữu ích khi việc không ném lỗi là một phần quan trọng của hợp đồng hoặc khi muốn lấy giá trị trả về từ thao tác:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void calculatesTotalForValidQuantity() {
    QuantityCalculator calculator = new QuantityCalculator();

    int total = assertDoesNotThrow(() -> calculator.total(3, 1200));

    assertEquals(3600, total);
}
```

Thông thường, nếu test đã gọi phương thức rồi xác nhận kết quả, một ngoại lệ ngoài dự kiến sẽ tự làm test thất bại. Vì vậy, không cần bọc mọi lời gọi trong `assertDoesNotThrow`. Dùng nó khi ý định kiểm tra sự vắng mặt của ngoại lệ cần được diễn đạt rõ hoặc khi cần nhận kết quả từ `ThrowingSupplier`.

Không viết một test chỉ có `assertDoesNotThrow` nếu điều quan trọng là kết quả nghiệp vụ. Việc phương thức không ném lỗi chưa chứng minh rằng nó trả đúng dữ liệu hoặc tạo đúng trạng thái.

## 10. Kiểm tra ngoại lệ ở ranh giới API

Một ngoại lệ nội bộ có thể được chuyển thành phản hồi HTTP hoặc thông điệp giao tiếp. Khi kiểm thử controller hoặc API, hãy xác nhận hợp đồng bên ngoài mà client nhận được, thay vì yêu cầu client biết lớp ngoại lệ nội bộ.

Ví dụ, dịch vụ ném `OrderNotFoundException`, còn lớp API ánh xạ nó thành HTTP 404 với mã lỗi `ORDER_NOT_FOUND`. Kiểm thử dịch vụ xác nhận ngoại lệ miền; kiểm thử API xác nhận status và payload:

| Lớp kiểm thử | Hợp đồng cần xác nhận |
|---|---|
| Unit test của `OrderService` | `OrderNotFoundException` được ném khi không tìm thấy đơn |
| Test controller/API | HTTP 404 và mã lỗi `ORDER_NOT_FOUND` |
| Test adapter hoặc middleware | Quy tắc chuyển đổi ngoại lệ sang phản hồi được áp dụng đúng |

Nếu API cam kết trường `errorCode`, hãy kiểm tra trường đó. Không nên kiểm tra tên lớp Java của ngoại lệ trong test API vì client không nhìn thấy chi tiết đó. Ngược lại, test đơn vị của dịch vụ không cần xác nhận cấu trúc JSON hoặc status HTTP.

## 11. Những assertion ngoại lệ dễ gây hiểu nhầm

### Chấp nhận mọi ngoại lệ

```java
// Quá rộng: NullPointerException cũng có thể làm test xanh.
assertThrows(Exception.class, () -> service.cancelOrder("ORD-1"));
```

Hãy dùng kiểu ngoại lệ được quy định:

```java
assertThrows(OrderStateConflictException.class,
        () -> service.cancelOrder("ORD-1"));
```

### Kiểm tra thông điệp không ổn định

```java
// Dễ vỡ nếu câu chữ được biên tập hoặc bản địa hóa.
assertEquals("Order ORD-1 cannot be cancelled because it has shipped",
        exception.getMessage());
```

Nếu hợp đồng có mã lỗi, hãy kiểm tra mã lỗi. Chỉ so sánh thông điệp khi câu chữ chính xác đã được cam kết công khai.

### Đặt nhiều hành động trong một assertion

```java
// Khó biết hành động nào gây ra ngoại lệ.
assertThrows(IllegalArgumentException.class, () -> {
    validator.validate(-1);
    service.process(command);
});
```

Tách test để mỗi assertion xác nhận một hành động có ý nghĩa. Nếu cần kiểm tra nhiều đầu vào, dùng các test riêng hoặc kiểm thử tham số hóa.

### Kiểm tra chi tiết cài đặt

Không nên xác nhận tên lớp driver, stack trace, số dòng, thứ tự gọi phương thức private hoặc thông điệp từ thư viện nội bộ. Các chi tiết đó có thể thay đổi mà không làm thay đổi hợp đồng. Hãy kiểm tra kiểu lỗi miền, mã lỗi công khai, kết quả trả về và tác động quan sát được.

## 12. Tổ chức kiểm thử nhiều trường hợp lỗi

Khi cùng một quy tắc có nhiều đầu vào sai, JUnit 5 hỗ trợ kiểm thử tham số hóa để giảm lặp. Tuy nhiên, mỗi trường hợp vẫn cần có ý nghĩa rõ ràng và không được làm mờ sự khác biệt giữa các loại lỗi.

Ví dụ kiểm tra nhiều số lượng không hợp lệ bằng `@ParameterizedTest` và `@ValueSource`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuantityValidatorParameterizedTest {
    private final QuantityValidator validator = new QuantityValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantities(int quantity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(quantity));
    }
}
```

Test tham số hóa phù hợp khi các giá trị cùng thuộc một phân vùng và cùng phải tạo một loại phản hồi. Nếu `0` là lỗi thiếu số lượng còn số âm là lỗi khác có mã khác, hãy tách thành nhóm hoặc cung cấp expected type/code theo từng trường hợp.

## 13. Quy trình viết kiểm thử ngoại lệ trong TDD

Khi phân tích một hành vi lỗi, hãy đi theo các bước sau:

1. **Đọc hợp đồng:** xác định điều kiện nào làm thao tác thất bại và hệ thống phải phản hồi bằng ngoại lệ hay kiểu kết quả.
2. **Chọn kiểu lỗi:** xác định kiểu cụ thể mà bên gọi được phép dựa vào; làm rõ có chấp nhận kiểu con hay không.
3. **Chọn thông tin công khai:** xác định mã lỗi, trường sai, định danh hoặc nguyên nhân nào thực sự thuộc hợp đồng.
4. **Chuẩn bị điều kiện:** tạo đầu vào hoặc trạng thái khiến lỗi xảy ra, dùng fake/stub nếu cần kiểm soát phụ thuộc.
5. **Viết assertion:** đặt đúng thao tác trong `assertThrows` và kiểm tra thuộc tính công khai cần thiết.
6. **Kiểm tra tác động:** nếu hợp đồng yêu cầu, xác nhận trạng thái không đổi hoặc collaborator không bị gọi.
7. **Chạy test:** xác nhận Red xuất phát từ việc hành vi chưa được triển khai, không phải lỗi setup hoặc môi trường.
8. **Triển khai và xác nhận:** làm test chuyển xanh, chạy lại các test liên quan và giữ các ca trước đạt.

Khi Refactor, giữ nguyên kiểu lỗi và thông tin công khai mà bên gọi phụ thuộc vào. Nếu muốn đổi ngoại lệ thành một kiểu kết quả khác, đó là thay đổi hợp đồng cần được xem xét và kiểm thử như một thay đổi hành vi.

## 14. Checklist đánh giá một kiểm thử ngoại lệ

Trước khi coi test hoàn tất, hãy kiểm tra:

- [ ] Hợp đồng thực sự yêu cầu ngoại lệ cho tình huống đang kiểm tra.
- [ ] Test xác nhận kiểu lỗi cụ thể đủ để phân biệt với lỗi không liên quan.
- [ ] `assertThrows` chỉ bao quanh hành động cần kiểm tra.
- [ ] Việc chuẩn bị fixture không thể vô tình tạo ra cùng ngoại lệ mong đợi.
- [ ] Test chỉ kiểm tra thông điệp khi câu chữ là một phần của hợp đồng.
- [ ] Mã lỗi, trường dữ liệu hoặc nguyên nhân được kiểm tra là thông tin công khai và ổn định.
- [ ] Test không phụ thuộc vào stack trace, lớp driver hoặc chi tiết private.
- [ ] Tác động bên ngoài và trạng thái được xác nhận nếu hợp đồng yêu cầu không thay đổi khi lỗi.
- [ ] Các loại lỗi khác nhau có test riêng khi bên gọi cần xử lý khác nhau.
- [ ] Test mới và các test liên quan đều đạt sau khi triển khai.

Kiểm thử ngoại lệ tốt mô tả chính xác cách thành phần từ chối một thao tác. Hãy xác nhận kiểu lỗi mà bên gọi cần nhận biết và chỉ kiểm tra những thuộc tính thực sự được cam kết. Cách làm này giữ cho test có ý nghĩa với người sử dụng API, bền vững khi triển khai thay đổi và hữu ích trong từng vòng Red–Green–Refactor.
