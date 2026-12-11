# Quản lý exception qua ranh giới mà không lộ công nghệ bên trong

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Java và Spring**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào cách chuyển exception kỹ thuật thành lỗi có ý nghĩa ở ranh giới module, API và hệ thống tích hợp, để caller hiểu được hợp đồng lỗi mà không phải biết database, framework hoặc nhà cung cấp bên trong.

## 1. Vấn đề khi exception nội bộ lọt qua ranh giới

Trong Java, nhiều thư viện biểu diễn lỗi bằng các kiểu exception riêng. JDBC có `SQLException`; Spring JDBC có `DataAccessException`; HTTP client có `WebClientResponseException`; message broker hoặc driver có thể cung cấp các exception đặc thù khác.

Nếu các exception này đi xuyên qua application service đến controller hoặc module khác, caller bị phụ thuộc vào công nghệ triển khai. Ví dụ:

```java
public Customer findCustomer(String id) throws SQLException {
    // truy vấn database
}
```

API công khai trên buộc caller biết rằng việc tìm khách hàng dùng SQL. Nếu sau này chuyển sang document database hoặc remote service, chữ ký và cách xử lý lỗi có thể phải đổi theo. Một module nghiệp vụ cũng không nên cần import `WebClientResponseException` chỉ để biết một đối tác thanh toán tạm thời không khả dụng.

Exception là một phần của hợp đồng cộng tác. Hợp đồng không chỉ bao gồm kết quả thành công, mà còn cả những lỗi caller có thể gặp, ý nghĩa của chúng và hành động phù hợp. Khi exception kỹ thuật rò rỉ qua ranh giới, implementation chi tiết trở thành một phần hợp đồng ngoài ý muốn.

## 2. Nguyên tắc: dịch lỗi tại ranh giới sở hữu công nghệ

Một adapter hiểu thư viện hoặc hạ tầng mà nó sử dụng. Vì vậy, adapter là nơi phù hợp để chuyển exception kỹ thuật thành lỗi có ý nghĩa đối với port hoặc application layer.

```mermaid
flowchart TD
    A[Database / HTTP SDK / Broker] --> B[Infrastructure adapter]
    B -->|Translate vendor exception| C[Application port contract]
    C --> D[Use case / domain policy]
    D --> E[Transport adapter]
    E -->|Map to stable API error| F[HTTP response]
```

Ví dụ:

- `SQLTransientConnectionException` có thể được chuyển thành `CustomerStoreUnavailableException`.
- HTTP timeout từ payment provider có thể được chuyển thành `PaymentProviderUnavailableException`.
- Lỗi unique constraint cụ thể có thể được chuyển thành lỗi nghiệp vụ `EmailAlreadyRegisteredException`, nếu adapter xác định đúng constraint và hợp đồng yêu cầu như vậy.
- `CustomerNotFoundException` có thể được chuyển thành HTTP 404 ở web adapter.

Chiều dịch lỗi nên đi từ chi tiết về ý nghĩa ổn định. Domain và application layer không cần import exception của Spring, JDBC driver hoặc SDK nhà cung cấp. Web adapter có thể phụ thuộc vào Spring MVC để ánh xạ lỗi ứng dụng thành HTTP response; dependency framework được giữ ở ranh giới đó.

Không cần chuyển đổi mọi exception thành một exception mới. Chỉ dịch khi đi qua một ranh giới mà caller cần một semantics ổn định khác với lỗi kỹ thuật bên dưới.

## 3. Phân biệt các lớp lỗi

Một hệ thống thường có nhiều nhóm lỗi, mỗi nhóm có owner và cách xử lý khác nhau:

| Nhóm lỗi | Ví dụ | Nơi định nghĩa hoặc chuyển đổi | Caller nên hiểu gì? |
| --- | --- | --- | --- |
| Lỗi nghiệp vụ/domain | Đơn hàng đã thanh toán, trạng thái không cho phép hủy | Domain model | Hành động không hợp lệ theo quy tắc nghiệp vụ |
| Lỗi use case/application | Không tìm thấy khách hàng, yêu cầu không hợp lệ | Application layer | Use case không thể hoàn thành theo hợp đồng |
| Lỗi port/hạ tầng | Kho dữ liệu không khả dụng, đối tác timeout | Application port contract; adapter dịch từ lỗi kỹ thuật | Dependency không đáp ứng, có thể tạm thời hoặc lâu dài |
| Lỗi giao thức/transport | HTTP 404, 409, 503; message bị từ chối | Web hoặc messaging adapter | Cách biểu diễn lỗi trên giao thức bên ngoài |
| Lỗi lập trình không dự kiến | Null dereference, invariant bị phá vỡ | Boundary xử lý lỗi tổng quát và telemetry | Có lỗi nội bộ cần điều tra |

Đừng đặt tất cả lỗi vào một `ApplicationException` chung không có semantics. Caller cần phân biệt lỗi có thể sửa bằng cách thay input, lỗi trạng thái nghiệp vụ, lỗi tạm thời của dependency và lỗi không dự kiến.

## 4. Định nghĩa hợp đồng lỗi ổn định

Hợp đồng lỗi nên mô tả ý nghĩa mà caller cần xử lý, không mô tả tên class hoặc mã lỗi của vendor. Ví dụ, application port có thể công bố:

```java
public interface CustomerStore {
    Optional<Customer> findById(CustomerId id);
    void save(Customer customer);
}
```

Port có thể quy định thêm semantics:

- `findById` trả `Optional.empty()` khi không có bản ghi.
- Lỗi giao tiếp hoặc lưu trữ không thể hoàn tất được biểu diễn bằng `CustomerStoreUnavailableException`.
- Vi phạm một quy tắc nghiệp vụ như email đã được sử dụng được biểu diễn bằng exception có ý nghĩa nghiệp vụ nếu port/use case sở hữu quyết định đó.
- Không để exception JDBC, Spring DAO hoặc driver đi qua chữ ký port.

Ví dụ exception trung lập công nghệ:

Các exception dưới đây là các lớp riêng trong package của application contract.

```java
public final class CustomerStoreUnavailableException extends RuntimeException {
    public CustomerStoreUnavailableException(Throwable cause) {
        super("Customer store is unavailable", cause);
    }
}

public final class CustomerStoreFailureException extends RuntimeException {
    public CustomerStoreFailureException(Throwable cause) {
        super("Customer store operation failed", cause);
    }
}
```

Các exception này được định nghĩa trong package của application port hoặc hợp đồng ứng dụng. Chúng không import Spring hoặc JDBC. Cause được giữ lại để log và chẩn đoán ở nội bộ, nhưng không được tự động đưa vào response cho người dùng.

## 5. Chuyển exception Spring/JDBC trong repository adapter

Ví dụ adapter dùng `JdbcTemplate`. Adapter hiểu `DataAccessException`, nhưng application layer chỉ thấy các lỗi port trung lập như `CustomerStoreUnavailableException` hoặc `CustomerStoreFailureException`:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcCustomerStore implements CustomerStore {
    private final JdbcTemplate jdbc;

    public JdbcCustomerStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        try {
            List<Customer> rows = jdbc.query(
                "select id, email from customers where id = ?",
                (rs, rowNum) -> new Customer(
                    new CustomerId(rs.getString("id")),
                    rs.getString("email")
                ),
                id.value()
            );
            return rows.stream().findFirst();
        } catch (DataAccessResourceFailureException ex) {
            throw new CustomerStoreUnavailableException(ex);
        } catch (DataAccessException ex) {
            throw new CustomerStoreFailureException(ex);
        }
    }

    @Override
    public void save(Customer customer) {
        try {
            jdbc.update(
                "insert into customers (id, email) values (?, ?)",
                customer.id().value(),
                customer.email()
            );
        } catch (DataAccessResourceFailureException ex) {
            throw new CustomerStoreUnavailableException(ex);
        } catch (DataAccessException ex) {
            throw new CustomerStoreFailureException(ex);
        }
    }
}
```

Đây là ví dụ rút gọn; các kiểu `Customer`, `CustomerId` và mapping được giả định đã có trong domain. `JdbcCustomerStore` chỉ bắt exception tại nơi biết đó là lỗi truy cập dữ liệu. Application service không cần biết `DataAccessException` là kiểu gì.

Trong code production, cần phân loại lỗi cụ thể hơn nếu caller có hành động khác nhau. Không nên chuyển mọi `DataAccessException` thành lỗi “không khả dụng” nếu một số trường hợp là vi phạm constraint, dữ liệu sai hoặc lỗi lập trình. Hãy dựa vào SQL state, tên constraint hoặc thông tin đã được driver/framework chuẩn hóa, rồi ánh xạ những trường hợp được hợp đồng hỗ trợ.

## 6. Không biến mọi lỗi database thành lỗi nghiệp vụ

Một unique constraint có thể thể hiện một quy tắc nghiệp vụ, nhưng không phải mọi `DataIntegrityViolationException` đều có cùng ý nghĩa. Lỗi có thể do email trùng, foreign key không hợp lệ, cột bắt buộc bị thiếu hoặc migration/schema không tương thích.

Nếu adapter chuyển mọi lỗi integrity thành `EmailAlreadyRegisteredException`, caller có thể trả HTTP 409 sai trong khi nguyên nhân thực là schema bị lỗi. Cách tốt hơn:

1. Xác định constraint hoặc mã lỗi database cụ thể.
2. Chỉ chuyển trường hợp đã được xác nhận thành lỗi nghiệp vụ ổn định.
3. Giữ các lỗi integrity còn lại trong nhóm lỗi lưu trữ hoặc lỗi nội bộ phù hợp.
4. Giữ cause gốc để điều tra, không trả SQL message ra ngoài.

Ví dụ pseudocode:

```java
try {
    jdbc.update(sql, email);
} catch (DuplicateKeyException ex) {
    if (constraintIs(ex, "uk_customer_email")) {
        throw new EmailAlreadyRegisteredException(email);
    }
    throw new CustomerStoreFailureException(ex);
} catch (DataAccessException ex) {
    throw new CustomerStoreFailureException(ex);
}
```

`constraintIs` ở đây đại diện cho logic adapter cụ thể theo database/driver. Nó phải được kiểm thử với loại database thực tế. Không nên dựa vào việc so khớp chuỗi message lỗi nếu driver có metadata ổn định hơn.

## 7. Giữ domain độc lập với Spring

Domain model nên thể hiện quy tắc nghiệp vụ bằng kiểu và exception thuộc domain. Không nên import `org.springframework.*`, `jakarta.persistence.*` hoặc HTTP exception vào entity/domain service chỉ để báo một quy tắc.

Ví dụ dưới đây minh họa hai lớp riêng trong domain package:

```java
public final class OrderAlreadyPaidException extends RuntimeException {
    public OrderAlreadyPaidException(OrderId orderId) {
        super("Order " + orderId.value() + " cannot be cancelled after payment");
    }
}

public final class Order {
    public void cancel() {
        if (status == OrderStatus.PAID) {
            throw new OrderAlreadyPaidException(id);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

Domain exception nói về quy tắc: đơn đã thanh toán không thể hủy bằng thao tác này. Nó không nói rằng HTTP trả 409, SQL update thất bại hay Spring transaction rollback. Các quyết định đó thuộc adapter hoặc application transaction boundary.

Đừng đưa status code HTTP vào domain exception. Nếu domain phải import `HttpStatus.CONFLICT`, domain đã phụ thuộc vào giao thức vận chuyển và khó tái sử dụng trong batch, CLI hoặc message consumer.

## 8. Chuyển lỗi HTTP client thành lỗi port

Giả sử application layer gọi một `PaymentGateway` port. Adapter dùng `WebClient` để gọi nhà cung cấp. Application chỉ cần hiểu các tình huống như thanh toán bị từ chối, provider không khả dụng hoặc request không hợp lệ.

```java
public interface PaymentGateway {
    PaymentResult charge(ChargeRequest request);
}
```

Các lỗi ứng dụng có thể gồm:

```java
public final class PaymentDeclinedException extends RuntimeException {
    public PaymentDeclinedException(Throwable cause) {
        super("Payment was declined", cause);
    }
}

public final class PaymentProviderUnavailableException extends RuntimeException {
    public PaymentProviderUnavailableException(Throwable cause) {
        super("Payment provider is unavailable", cause);
    }
}

public final class PaymentProviderRejectedException extends RuntimeException {
    public PaymentProviderRejectedException(Throwable cause) {
        super("Payment provider rejected the request", cause);
    }
}
```

Mỗi exception là một lớp riêng. `PaymentDeclinedException` giữ cause nội bộ để hỗ trợ đối soát và chẩn đoán, dù API response chỉ công bố mã lỗi an toàn.

Adapter chuyển lỗi HTTP cụ thể theo semantics của provider:

```java
public final class HttpPaymentGateway implements PaymentGateway {
    private final WebClient client;

    public HttpPaymentGateway(WebClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        try {
            return client.post()
                .uri("/payments")
                .bodyValue(request)
                .retrieve()
                .bodyToMono(PaymentResult.class)
                .block();
        } catch (WebClientResponseException ex) {
            if (isProviderDecline(ex)) {
                throw new PaymentDeclinedException(ex);
            }
            if (isTransientProviderFailure(ex)) {
                throw new PaymentProviderUnavailableException(ex);
            }
            throw new PaymentProviderRejectedException(ex);
        } catch (WebClientRequestException ex) {
            throw new PaymentProviderUnavailableException(ex);
        }
    }
}
```

Các hàm `isProviderDecline` và `isTransientProviderFailure` đại diện cho mapping theo hợp đồng cụ thể của provider; không nên suy luận mọi HTTP 4xx là payment declined hoặc mọi HTTP 5xx đều có thể retry. Nếu response body chứa mã lỗi ổn định của provider, adapter có thể dùng mã đó để phân loại.

`PaymentProviderRejectedException` cần được web hoặc application boundary ánh xạ theo semantics API đã công bố, thường là lỗi upstream/integration phù hợp; không nên mặc định coi nó là lỗi input của người dùng.

Trong ví dụ, `block()` chỉ nhằm minh họa adapter đồng bộ. Nếu ứng dụng dùng WebFlux reactive, nên giữ kiểu trả về reactive xuyên suốt ranh giới tương ứng và chuyển lỗi trong reactive pipeline; tránh block trên event-loop thread.

## 9. Exception translation không đồng nghĩa che giấu nguyên nhân

Khi chuyển exception, hãy giữ cause gốc:

```java
throw new PaymentProviderUnavailableException(webClientException);
```

Cause giúp log và điều tra stack trace. Tuy nhiên, không nên trả `ex.getMessage()`, `ex.getCause()` hoặc stack trace cho client. Các thông tin này có thể chứa SQL, tên bảng, hostname, URL nội bộ, token, payload hoặc chi tiết hạ tầng.

Phân biệt ba việc:

- **Translation:** chuyển kiểu lỗi kỹ thuật thành kiểu lỗi có ý nghĩa với caller.
- **Wrapping:** giữ exception gốc làm cause khi cần bổ sung ngữ cảnh.
- **Logging:** ghi nhận lỗi ở nơi có đủ context và quyền truy cập log.

Một exception được wrap vẫn có thể chứa thông tin nhạy cảm ở cause. Việc giữ cause nội bộ không cho phép serialize toàn bộ exception thành API response hoặc log payload không kiểm soát.

Không nên bắt exception rồi ném lại cùng một exception chỉ để “đổi tên” mà không thêm ngữ nghĩa. Nếu không cần chuyển đổi hoặc bổ sung context, để exception đi qua có thể rõ ràng hơn.

## 10. Phân loại lỗi theo khả năng phục hồi

Caller thường cần biết lỗi có thể được xử lý bằng cách thay input, thay trạng thái, thử lại hay cần điều tra. Có thể dùng bảng phân loại:

| Loại lỗi | Ví dụ | Hành động thường gặp |
| --- | --- | --- |
| Validation/invalid input | Thiếu trường bắt buộc, số lượng âm | Trả lỗi input; không retry |
| Business conflict | Đơn đã thanh toán, email đã tồn tại | Trả conflict hoặc hướng dẫn hành động khác |
| Not found | Không có đơn hàng theo ID | Trả not found; không retry mặc định |
| Authentication/authorization | Token hết hạn, không có quyền | Yêu cầu xác thực hoặc từ chối truy cập |
| Transient dependency failure | Timeout, connection reset, rate limit | Retry có giới hạn nếu thao tác an toàn |
| Permanent dependency failure | Provider từ chối cấu hình hoặc tài khoản | Báo lỗi tích hợp, không retry liên tục |
| Unexpected internal failure | Bug, invariant bị phá vỡ | Trả lỗi chung, log và điều tra |

Phân loại dựa trên ý nghĩa và khả năng phục hồi, không chỉ dựa trên lớp exception gốc. Một HTTP 503 có thể retry được, nhưng một HTTP 409 từ provider có thể là xung đột nghiệp vụ không retry. Cần mapping theo hợp đồng từng dependency.

## 11. Ánh xạ exception ứng dụng thành HTTP bằng Spring

Web adapter chịu trách nhiệm chuyển lỗi ứng dụng thành status và response theo hợp đồng HTTP. Với Spring 6, `@RestControllerAdvice` và `ProblemDetail` giúp tập trung mapping.

```java
import java.net.URI;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public final class ApiExceptionHandler {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ResponseEntity<ProblemDetail> customerNotFound(
        CustomerNotFoundException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setType(URI.create("https://api.example.com/problems/customer-not-found"));
        problem.setTitle("Không tìm thấy khách hàng");
        problem.setDetail("Khách hàng được yêu cầu không tồn tại.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "CUSTOMER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderAlreadyPaidException.class)
    public ResponseEntity<ProblemDetail> orderAlreadyPaid(
        OrderAlreadyPaidException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create("https://api.example.com/problems/order-already-paid"));
        problem.setTitle("Không thể hủy đơn hàng");
        problem.setDetail("Đơn hàng đã thanh toán và không thể hủy bằng thao tác này.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_ALREADY_PAID");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(PaymentProviderUnavailableException.class)
    public ResponseEntity<ProblemDetail> paymentUnavailable(
        PaymentProviderUnavailableException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        problem.setType(URI.create("https://api.example.com/problems/payment-unavailable"));
        problem.setTitle("Dịch vụ thanh toán tạm thời không khả dụng");
        problem.setDetail("Vui lòng thử lại sau theo hướng dẫn của hệ thống.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "PAYMENT_PROVIDER_UNAVAILABLE");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(problem);
    }
}
```

Các URL `api.example.com` chỉ là placeholder cho URI tài liệu lỗi của API thực tế. Public response chứa mã lỗi ổn định, title và detail an toàn; nó không chứa tên class Spring, stack trace, SQL hay message từ provider.

Không nên ánh xạ mọi `RuntimeException` thành HTTP 400. Điều đó có thể làm lỗi lập trình bị hiểu nhầm là lỗi input và che giấu vấn đề nội bộ. Chỉ ánh xạ các exception đã được định nghĩa trong hợp đồng; lỗi không dự kiến cần một handler tổng quát trả 500 với nội dung an toàn.

## 12. Chuẩn hóa lỗi validation và lỗi không dự kiến

Validation lỗi ở ranh giới HTTP có thể được chuyển thành response 400 hoặc 422 theo hợp đồng API. Ví dụ, Spring MVC ném `MethodArgumentNotValidException` khi request body không vượt qua bean validation. Response nên nêu trường và quy tắc an toàn, không trả stack trace.

Với lỗi không dự kiến:

1. Ghi log exception đầy đủ ở server với trace/correlation ID.
2. Trả status 500 và thông báo chung.
3. Không đưa exception class, cause, SQL, đường dẫn file hoặc thông tin cấu hình vào response.
4. Cung cấp mã tham chiếu để vận hành có thể tìm log tương ứng.

Một handler tổng quát có thể trông như sau:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> unexpected(
    Exception ex,
    HttpServletRequest request
) {
    String reference = java.util.UUID.randomUUID().toString();
    log.error("Unhandled API error reference={}", reference, ex);

    ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
    problem.setTitle("Đã xảy ra lỗi nội bộ");
    problem.setDetail("Yêu cầu chưa thể được xử lý. Vui lòng liên hệ hỗ trợ nếu lỗi tiếp diễn.");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("reference", reference);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(problem);
}
```

Đoạn code giả định `log` là logger đã khai báo trong class. Trong hệ thống thực, reference nên được liên kết với trace context để tra cứu xuyên service; tránh tạo một ID mới ở mỗi tầng mà không giữ correlation.

## 13. Giữ exception mapping ngoài domain và use case

Không nên đặt `@ExceptionHandler` hoặc `ResponseStatusException` trong domain service. Domain không nên quyết định HTTP status vì cùng một use case có thể được gọi từ REST API, message consumer, scheduled job hoặc CLI.

Ví dụ, `CustomerNotFoundException` có thể được:

- Web adapter ánh xạ thành HTTP 404.
- GraphQL adapter ánh xạ thành lỗi GraphQL với mã `CUSTOMER_NOT_FOUND`.
- Message handler phân loại thành lỗi không retry nếu command tham chiếu khách hàng không tồn tại.
- CLI hiển thị thông báo thân thiện và mã thoát phù hợp.

Một exception nghiệp vụ ổn định cho phép mỗi adapter biểu diễn lỗi theo giao thức của mình mà không thay đổi use case. Đây là cách giữ ranh giới transport độc lập với logic ứng dụng.

## 14. Transaction và quy tắc rollback trong Spring

Exception ảnh hưởng đến transaction. Với declarative transaction của Spring, mặc định transaction rollback khi phương thức transactional kết thúc bằng `RuntimeException` hoặc `Error`; checked exception không tự động kích hoạt rollback theo quy tắc mặc định.

Ví dụ:

```java
@Transactional
public void transfer(AccountId from, AccountId to, Money amount) {
    debit(from, amount);
    credit(to, amount);
}
```

Nếu `debit` hoặc `credit` ném unchecked exception và exception thoát khỏi transaction boundary, transaction sẽ rollback theo cấu hình mặc định. Nếu use case ném checked exception mà nghiệp vụ yêu cầu rollback, có thể khai báo rõ:

```java
@Transactional(rollbackFor = TransferRejectedException.class)
public void transfer(AccountId from, AccountId to, Money amount)
    throws TransferRejectedException {
    debit(from, amount);
    credit(to, amount);
}
```

Hãy xem xét semantics của từng lỗi. Một lỗi validation xảy ra trước khi ghi dữ liệu có thể không cần rollback; một lỗi giữa hai cập nhật cần rollback để giữ invariant. Không nên chọn checked/unchecked chỉ để né quy tắc transaction.

Nếu bắt exception bên trong phương thức transactional rồi chỉ log và trả về bình thường, transaction interceptor có thể xem phương thức đã hoàn tất thành công và commit. Nếu đã có ghi dữ liệu dở dang, đây có thể là lỗi nghiêm trọng. Chỉ catch khi có cách phục hồi hoặc khi chủ động đánh dấu rollback-only theo transaction contract.

## 15. Không để exception kỹ thuật quyết định HTTP retry một cách máy móc

Một adapter có thể chuyển nhiều lỗi kỹ thuật thành một nhóm application failure, nhưng vẫn cần giữ đủ semantics để caller chọn hành động. Ví dụ `PaymentProviderUnavailableException` có thể bao gồm timeout hoặc lỗi tạm thời của provider. Tuy nhiên, việc retry còn phụ thuộc:

- Thao tác có idempotent không.
- Provider đã nhận lệnh hay chưa khi timeout xảy ra.
- Còn bao nhiêu deadline/budget.
- Provider có yêu cầu `Retry-After` không.
- Đã vượt số lần retry hoặc circuit breaker đang mở chưa.

Không nên dùng `catch (Exception) { retry(); }`. Lỗi validation, authorization, business conflict hoặc bug nội bộ không trở nên hợp lệ khi thử lại.

Nếu caller bên ngoài cần biết có thể thử lại, API có thể công bố mã lỗi và hướng dẫn an toàn, chẳng hạn `PAYMENT_PROVIDER_UNAVAILABLE`. Không nên khuyến khích client retry thanh toán nếu không có idempotency key hoặc cách tra cứu kết quả giao dịch.

## 16. Exception qua ranh giới message và tác vụ bất đồng bộ

Trong message consumer, exception có thể quyết định message được acknowledge, retry hay chuyển dead-letter. Không nên gửi nguyên exception class của framework ra broker hoặc để producer phải hiểu exception của consumer.

Phân loại thường gồm:

- **Lỗi tạm thời:** database unavailable, timeout ngắn, rate limit; retry có giới hạn và backoff.
- **Lỗi dữ liệu/contract:** payload sai schema hoặc thiếu trường bắt buộc; không retry vô hạn, chuyển dead-letter và điều tra producer.
- **Lỗi nghiệp vụ:** trạng thái không cho phép thực hiện; lưu kết quả thất bại theo semantics và không retry mặc định.
- **Lỗi không dự kiến:** log, áp dụng retry policy thận trọng hoặc dead-letter tùy khả năng phục hồi và rủi ro tác dụng phụ.

Exception translation nên diễn ra trong adapter consumer để logic ứng dụng nhận loại lỗi ổn định. Khi cần retry, message contract có thể lưu attempt count, next attempt hoặc metadata của broker; không serialize stack trace hay exception object Java vào payload.

## 17. Exception trong CompletableFuture và reactive pipeline

Khi chạy bất đồng bộ, exception có thể được bọc trong `CompletionException` hoặc `ExecutionException`. Boundary cần tìm nguyên nhân phù hợp để phân loại, nhưng không nên tùy tiện bỏ qua wrapper nếu nó mang context hữu ích.

Ví dụ với `CompletableFuture`:

```java
try {
    return future.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof PaymentProviderUnavailableException unavailable) {
        throw unavailable;
    }
    throw new PaymentProcessingException(cause != null ? cause : ex);
}
```

Với reactive pipeline, dùng operator như `onErrorMap` ở adapter để chuyển lỗi kỹ thuật thành lỗi port. Chỉ dùng `onErrorResume` khi có fallback thực sự được hợp đồng cho phép; thay mọi lỗi bằng giá trị mặc định có thể che giấu lỗi và tạo kết quả nghiệp vụ sai.

Nếu bắt `InterruptedException`, cần khôi phục interrupt flag bằng `Thread.currentThread().interrupt()` trước khi chuyển hoặc kết thúc xử lý, trừ khi API cụ thể quy định một cơ chế cancellation khác. Không được nuốt tín hiệu interrupt vì nó có thể là yêu cầu shutdown hoặc hủy công việc.

## 18. Logging exception đúng nơi và đúng mức

Exception có thể đi qua nhiều tầng. Nếu mỗi tầng đều log stack trace rồi rethrow, một lỗi duy nhất tạo nhiều log trùng lặp và làm khó điều tra.

Một quy tắc hữu ích:

- Adapter ghi log khi cần context kỹ thuật mà tầng trên không có, ví dụ endpoint/provider hoặc mã truy vấn đã được làm sạch.
- Application boundary ghi nhận kết quả use case và context nghiệp vụ cần thiết.
- API boundary ghi log lỗi không dự kiến hoặc thông tin request cần cho tracing.
- Không log cùng stack trace ở mọi tầng chỉ để đánh dấu đã bắt exception.

Log nên có correlation/trace ID, tên use case, loại dependency, error code và outcome. Tránh log password, token, session ID, payment data hoặc payload chứa thông tin cá nhân không cần thiết. Nếu log exception cause, kiểm tra message từ thư viện bên ngoài có thể chứa dữ liệu nhạy cảm.

Mức log cũng cần phản ánh mức độ: lỗi validation thông thường có thể là info/warn; dependency tạm thời có thể warn và được đếm bằng metric; lỗi không dự kiến thường error. Không dùng log level thay cho phân loại nghiệp vụ.

## 19. Bảo vệ thông tin nội bộ trong error response

Public error response nên được thiết kế riêng với exception nội bộ. Tránh trả:

- Stack trace hoặc tên package/class.
- SQL statement, tên bảng, constraint nội bộ hoặc database host.
- URL nội bộ, hostname, IP, port hoặc cấu hình mạng.
- Request/response body từ provider nếu có token hoặc dữ liệu khách hàng.
- Secret, credential, authorization header hoặc connection string.
- Thông tin cho phép phân biệt tài nguyên của người dùng khác.

Response có thể cung cấp:

- Mã lỗi ổn định.
- Title và detail an toàn, đủ để người dùng hiểu bước tiếp theo.
- HTTP status phù hợp.
- Instance/request reference để hỗ trợ điều tra.
- Danh sách field validation đã được làm sạch, nếu hợp đồng cho phép.

Không nên đưa thông tin “không tồn tại” cho tài nguyên mà caller không có quyền xem nếu chính sách bảo mật yêu cầu che giấu sự tồn tại. Mapping 403 hay 404 cần nhất quán với authorization policy.

## 20. Khi nào dùng exception, khi nào dùng Result type?

Không phải mọi kết quả không thành công đều cần exception. Một số lỗi là nhánh nghiệp vụ thường xuyên và có thể biểu diễn bằng kiểu kết quả rõ ràng.

| Tình huống | Cách biểu diễn có thể phù hợp |
| --- | --- |
| Không tìm thấy bản ghi trong truy vấn tùy chọn | `Optional<T>` hoặc kết quả `NotFound` |
| Kiểm tra input dự kiến có nhiều lỗi | Validation result chứa danh sách lỗi |
| Quyết định nghiệp vụ bình thường như hạn mức không đủ | Result/union type nếu caller cần xử lý như một nhánh thường lệ |
| Database mất kết nối | Exception biểu diễn dependency failure |
| Lỗi lập trình hoặc invariant bị phá vỡ | Exception không dự kiến, cần điều tra |

Result type giúp compiler buộc caller xử lý các nhánh được công bố. Exception phù hợp cho lỗi phá vỡ luồng thông thường hoặc khi API/framework đã có semantics exception rõ. Hai cách có thể cùng tồn tại; điều quan trọng là hợp đồng nhất quán và không dùng exception để che giấu kết quả nghiệp vụ bình thường.

## 21. Kiểm thử exception translation ở từng ranh giới

Mỗi tầng cần được kiểm thử với câu hỏi riêng:

| Tầng | Điều cần chứng minh | Kiểm thử phù hợp |
| --- | --- | --- |
| Domain | Quy tắc nghiệp vụ ném đúng lỗi domain | Unit test domain |
| Application | Use case phân biệt not found, conflict và dependency failure | Unit test với fake port |
| Infrastructure adapter | Exception JDBC/HTTP được chuyển thành lỗi port đúng semantics | Adapter test với fake driver/server hoặc integration test |
| Web adapter | Application error được ánh xạ thành status và body ổn định | `@WebMvcTest`/MockMvc |
| Transaction boundary | Exception phù hợp làm rollback hoặc commit theo ý định | Integration test với database test |
| Message adapter | Retry, ack và dead-letter đúng loại lỗi | Broker integration test |

Test adapter không chỉ kiểm tra lớp exception mới được ném. Nó cần xác nhận cause được giữ khi cần, lỗi không bị phân loại sai và không có exception công nghệ lọt qua port.

## 22. Ví dụ kiểm thử web mapping bằng MockMvc

Ví dụ dưới đây xác nhận lỗi ứng dụng được chuyển thành HTTP 404 và response không chứa tên exception nội bộ:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.BDDMockito.given;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(CustomerController.class)
@Import(ApiExceptionHandler.class)
class CustomerControllerErrorTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    CustomerQueries queries;

    @Test
    void missingCustomerUsesStableProblemContract() throws Exception {
        given(queries.getById("c-404"))
            .willThrow(new CustomerNotFoundException("c-404"));

        mvc.perform(get("/customers/c-404"))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("CUSTOMER_NOT_FOUND"))
            .andExpect(jsonPath("$.detail").value(
                "Khách hàng được yêu cầu không tồn tại."
            ))
            .andExpect(jsonPath("$.trace").doesNotExist());
    }
}
```

Đoạn test giả định controller, query port và test dependencies đã được cấu hình. Tùy phiên bản Spring Boot, annotation mock có thể là `@MockBean` hoặc API thay thế tương ứng. Mục tiêu kiểm thử là hợp đồng HTTP quan sát được, không khóa test vào cách controller gọi nội bộ.

## 23. Các anti-pattern thường gặp

**Để vendor exception đi qua port:** application service phải import Spring DAO, JDBC hoặc HTTP client. Dịch lỗi tại adapter sở hữu công nghệ.

**Trả `ex.getMessage()` cho client:** message có thể chứa SQL, URL nội bộ hoặc dữ liệu nhạy cảm. Dùng error code và detail đã được thiết kế.

**Bắt `Exception` ở mọi phương thức:** lỗi bị nuốt hoặc phân loại sai, khiến caller không biết có thể retry hay cần sửa input. Bắt đúng loại tại ranh giới phù hợp.

**Chuyển mọi lỗi thành 500:** validation và business conflict bị che thành lỗi nội bộ, làm client khó xử lý. Công bố mapping cho các lỗi dự kiến.

**Chuyển mọi lỗi thành 400:** bug hoặc dependency failure bị quy thành lỗi input. Chỉ dùng 4xx cho lỗi caller có thể chịu trách nhiệm xử lý.

**Chuyển mọi constraint violation thành một lỗi nghiệp vụ:** constraint có thể phản ánh schema bug hoặc dữ liệu không hợp lệ khác. Phân loại theo constraint cụ thể.

**Mất cause khi wrap exception:** điều tra không còn stack trace gốc. Giữ cause nội bộ khi chuyển lỗi.

**Log cùng exception ở mọi tầng:** tạo log trùng và khó tìm nguyên nhân. Chọn nơi ghi nhận có đủ context.

**Dùng `@ResponseStatus` trong domain:** domain phụ thuộc HTTP. Để web adapter ánh xạ exception ứng dụng.

**Catch rồi trả thành công trong transaction:** transaction có thể commit trạng thái dở dang. Xác định rollback semantics và không nuốt lỗi không thể phục hồi.

## 24. Quy trình thiết kế exception boundary

Khi một exception cần đi qua ranh giới module hoặc giao thức, có thể thực hiện:

1. **Xác định caller:** ai sẽ xử lý lỗi — domain, use case, controller, consumer hay client ngoài?
2. **Phân loại semantics:** lỗi input, business conflict, not found, dependency unavailable, permanent failure hay unexpected bug.
3. **Định nghĩa hợp đồng:** chọn exception/result type và error code ổn định, không phụ thuộc vendor.
4. **Chuyển đổi tại adapter:** bắt exception kỹ thuật ở nơi hiểu nó và ánh xạ sang hợp đồng port.
5. **Giữ cause nội bộ:** bảo toàn thông tin chẩn đoán mà không công khai cause.
6. **Ánh xạ ở transport boundary:** chuyển lỗi ứng dụng thành HTTP/message/CLI response phù hợp.
7. **Quy định retry và transaction:** xác định lỗi nào retry được, thao tác có idempotent không và transaction có rollback không.
8. **Bảo vệ dữ liệu:** làm sạch error detail và log; không để lộ secret hoặc hạ tầng.
9. **Kiểm thử từng boundary:** xác nhận exception không rò qua port và response giữ đúng contract.
10. **Theo dõi vận hành:** metrics theo error code, dependency, retry và trace reference.

Khi thay đổi implementation, chạy lại contract tests để bảo đảm adapter mới vẫn chuyển lỗi theo semantics cũ. Nếu hợp đồng lỗi cần thay đổi, quản lý nó như một thay đổi API có version hoặc migration phù hợp.

## 25. Checklist tự đánh giá

Trước khi hoàn tất một ranh giới exception, hãy kiểm tra:

- [ ] Domain và application không phụ thuộc exception của framework hoặc vendor.
- [ ] Port công bố rõ những lỗi có ý nghĩa đối với caller.
- [ ] Adapter dịch lỗi kỹ thuật tại nơi sở hữu công nghệ.
- [ ] Not found, business conflict, transient failure và unexpected error được phân biệt.
- [ ] Không ánh xạ mọi lỗi database thành một lỗi nghiệp vụ chung.
- [ ] Cause gốc được giữ nội bộ khi cần chẩn đoán.
- [ ] HTTP status và error code được định nghĩa ở web adapter.
- [ ] Response không chứa stack trace, SQL, hostname, secret hoặc message chưa làm sạch.
- [ ] Transaction rollback đúng với loại exception và ranh giới transaction.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời và thao tác an toàn khi lặp.
- [ ] Message consumer phân biệt retryable, permanent và poison-message errors.
- [ ] Async/reactive wrapper được xử lý mà không nuốt lỗi hoặc interrupt.
- [ ] Log có correlation/trace ID và không bị ghi trùng ở mọi tầng.
- [ ] Có unit, adapter, web, transaction và messaging tests phù hợp.
- [ ] Implementation thay thế vẫn tuân thủ cùng exception contract.

## 26. Kết luận

Exception là một phần của hợp đồng giữa các thành phần. Để giảm coupling, hãy chuyển exception kỹ thuật thành lỗi có ý nghĩa tại adapter sở hữu công nghệ, giữ domain và application độc lập với Spring, JDBC driver hoặc SDK. Ở ranh giới HTTP và messaging, ánh xạ lỗi ứng dụng thành status, error code và hành vi retry theo hợp đồng công khai.

Giữ cause cho chẩn đoán nội bộ nhưng không để stack trace, SQL hoặc thông tin hạ tầng lọt vào response. Phân biệt lỗi nghiệp vụ, lỗi dependency và lỗi không dự kiến; xác định transaction rollback, retry và logging đúng nơi. Khi các ranh giới lỗi được thiết kế và kiểm thử rõ ràng, implementation có thể thay đổi mà caller vẫn dựa vào một hợp đồng lỗi ổn định.
