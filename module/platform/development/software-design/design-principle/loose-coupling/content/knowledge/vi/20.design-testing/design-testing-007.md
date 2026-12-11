# Kiểm thử thay triển khai mà không sửa kiểm thử nghiệp vụ

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Kiểm thử thiết kế**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này trình bày cách tổ chức kiểm thử để logic nghiệp vụ được xác minh qua hợp đồng ổn định, nhờ đó có thể thay database, API client hoặc adapter mà không phải viết lại các kiểm thử nghiệp vụ.

## 1. Vấn đề khi kiểm thử gắn chặt với triển khai

Một kiểm thử nghiệp vụ nên trả lời câu hỏi: hệ thống có thực hiện đúng quy tắc và tạo ra kết quả được yêu cầu không? Nhưng test có thể vô tình phụ thuộc vào chi tiết triển khai như SQL, ORM, tên class adapter, HTTP client hoặc cách khởi tạo Spring context.

Ví dụ, một use case đăng ký khách hàng phải bảo đảm email hợp lệ, không trùng và khách hàng được lưu. Nếu test chỉ chạy qua `JdbcCustomerRepository`, kiểm tra câu SQL hoặc yêu cầu một database cụ thể, việc chuyển sang document database hay dịch vụ lưu trữ từ xa có thể buộc sửa test dù quy tắc đăng ký không thay đổi.

Các dấu hiệu test bị coupling với implementation:

- Test import class repository cụ thể thay vì port mà use case sử dụng.
- Assertion kiểm tra câu SQL, tên bảng hoặc chi tiết mapping trong test nghiệp vụ.
- Test cần khởi động toàn bộ Spring context chỉ để xác minh một quy tắc domain.
- Thay HTTP client hoặc ORM làm test nghiệp vụ thất bại dù đầu vào và kết quả nghiệp vụ không đổi.
- Test kiểm tra thứ tự lời gọi nội bộ thay vì kết quả hoặc tác dụng phụ có ý nghĩa.
- Mỗi implementation có một bộ test nghiệp vụ riêng, dẫn đến các bộ test dần lệch nhau.

Mục tiêu là đặt test ở đúng ranh giới: test nghiệp vụ xác minh hành vi qua abstraction; test adapter xác minh implementation tuân theo abstraction đó.

## 2. Hợp đồng ổn định nằm giữa nghiệp vụ và adapter

Dependency Inversion giúp logic ứng dụng phụ thuộc vào port mô tả khả năng cần thiết. Adapter triển khai port bằng công nghệ cụ thể. Dependency injection kết nối hai phần tại composition root.

```mermaid
flowchart TD
    T[Business tests] --> U[Use case / business rules]
    U --> P[Stable port contract]
    P --> A1[In-memory fake]
    P --> A2[JDBC adapter]
    P --> A3[Remote API adapter]
    A1 --> D1[Test data]
    A2 --> D2[(Relational database)]
    A3 --> D3[External service]
    C[Composition root] -. wires one implementation .-> U
```

Use case không cần biết port đang được cung cấp bởi fake, JDBC hay remote API. Khi implementation mới giữ cùng semantics, test nghiệp vụ tiếp tục chạy mà không cần thay đổi.

Điều kiện quan trọng là port phải mô tả đúng nhu cầu nghiệp vụ và có semantics rõ. Nếu port chỉ sao chép nguyên API của một SDK hoặc để lộ kiểu dữ liệu của ORM, nó chưa tạo được ranh giới ổn định.

## 3. Phân biệt test nghiệp vụ và test implementation

Các tầng test có mục tiêu khác nhau:

| Loại kiểm thử | Điều cần chứng minh | Phụ thuộc phù hợp |
| --- | --- | --- |
| Domain/business test | Quy tắc, bất biến và kết quả nghiệp vụ | Đối tượng domain, fake cho port nếu cần |
| Application/use case test | Luồng điều phối và quyết định của use case | Port abstraction và fake/stub |
| Port contract test | Mọi implementation giữ cùng semantics | Bộ test dùng chung cho từng adapter |
| Adapter integration test | SQL, HTTP, serialization, transaction hoặc mapping đúng | Database/server/broker test thật hoặc tương thích |
| End-to-end test | Các thành phần được lắp ghép hoạt động cùng nhau | Môi trường tích hợp gần production |

Test nghiệp vụ không cần chứng minh SQL được viết đúng. Adapter integration test không cần lặp lại mọi tổ hợp quy tắc nghiệp vụ. Contract test nối hai tầng bằng cách xác nhận adapter thực hiện đúng hợp đồng mà use case dựa vào.

## 4. Ví dụ: đăng ký khách hàng qua repository port

Giả sử use case đăng ký khách hàng cần tìm email đã tồn tại và lưu khách hàng mới. Port được định nghĩa theo ngôn ngữ ứng dụng:

```java
import java.util.Optional;

public interface CustomerRepository {
    Optional<Customer> findByEmail(String normalizedEmail);

    /**
     * Lưu khách hàng. Nếu email đã tồn tại, phải ném
     * DuplicateEmailException một cách nguyên tử.
     */
    void save(Customer customer);
}
```

Port quy định semantics mà mọi implementation phải giữ:

- Email truyền vào `findByEmail` đã được chuẩn hóa theo quy tắc ứng dụng.
- Không tìm thấy trả `Optional.empty()`, không dùng `null`.
- `save` tạo khách hàng mới.
- Nếu email đã được đăng ký, `save` phải báo `DuplicateEmailException`, kể cả khi có request đồng thời.
- Adapter không để exception JDBC, ORM hoặc HTTP client lọt qua port.

Ví dụ model và exception:

```java
public record Customer(String id, String email, String name) {}

public final class DuplicateEmailException extends RuntimeException {
    public DuplicateEmailException(String email) {
        super("Email is already registered: " + email);
    }
}

public final class InvalidEmailException extends RuntimeException {
    public InvalidEmailException() {
        super("Email is invalid");
    }
}
```

Các kiểu trên thuộc domain/application contract và không phụ thuộc Spring hoặc database.

## 5. Use case chỉ phụ thuộc port

Use case thực hiện quy tắc đăng ký và nhận repository cùng ID generator qua constructor:

```java
import java.util.Locale;

public interface CustomerIdGenerator {
    String nextId();
}

public final class RegisterCustomer {
    private final CustomerRepository customers;
    private final CustomerIdGenerator ids;

    public RegisterCustomer(CustomerRepository customers, CustomerIdGenerator ids) {
        this.customers = customers;
        this.ids = ids;
    }

    public Customer execute(String email, String name) {
        String normalizedEmail = email == null
            ? ""
            : email.trim().toLowerCase(Locale.ROOT);
        String normalizedName = name == null ? "" : name.trim();

        if (!normalizedEmail.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")) {
            throw new InvalidEmailException();
        }
        if (normalizedName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        if (customers.findByEmail(normalizedEmail).isPresent()) {
            throw new DuplicateEmailException(normalizedEmail);
        }

        Customer customer = new Customer(ids.nextId(), normalizedEmail, normalizedName);
        customers.save(customer);
        return customer;
    }
}
```

Use case không biết dữ liệu nằm trong bảng SQL hay API bên ngoài. Nó chỉ dựa vào hợp đồng `CustomerRepository`. `CustomerIdGenerator` cũng là port nhỏ giúp test có ID xác định mà không phải phụ thuộc vào random generator.

Trong môi trường có request đồng thời, bước `findByEmail` không đủ để bảo đảm uniqueness vì hai request có thể cùng đọc thấy email chưa tồn tại. Port yêu cầu `save` thực thi uniqueness nguyên tử và ném cùng `DuplicateEmailException`; database hoặc provider cần có constraint/operation phù hợp. Quy tắc này được kiểm tra trong contract test.

## 6. Fake repository cho kiểm thử nghiệp vụ

Fake là implementation đơn giản nhưng có hành vi phù hợp với contract. Fake repository dưới đây lưu dữ liệu trong bộ nhớ và giữ semantics quan trọng của port:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> byEmail = new HashMap<>();

    @Override
    public Optional<Customer> findByEmail(String normalizedEmail) {
        return Optional.ofNullable(byEmail.get(normalizedEmail));
    }

    @Override
    public void save(Customer customer) {
        if (byEmail.containsKey(customer.email())) {
            throw new DuplicateEmailException(customer.email());
        }
        byEmail.put(customer.email(), customer);
    }
}
```

Fake này đủ cho test use case tuần tự. Nó không mô phỏng transaction hoặc race condition của database. Contract/integration test với adapter thật vẫn phải kiểm tra uniqueness trong điều kiện cạnh tranh nếu đó là yêu cầu của hệ thống.

ID generator xác định cho test:

```java
public final class FixedCustomerIdGenerator implements CustomerIdGenerator {
    private final String id;

    public FixedCustomerIdGenerator(String id) {
        this.id = id;
    }

    @Override
    public String nextId() {
        return id;
    }
}
```

## 7. Kiểm thử nghiệp vụ không phụ thuộc adapter

Test use case chỉ tạo fake, gọi hành vi và kiểm tra kết quả nghiệp vụ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class RegisterCustomerTest {
    private InMemoryCustomerRepository repository;
    private RegisterCustomer registerCustomer;

    @BeforeEach
    void setUp() {
        repository = new InMemoryCustomerRepository();
        registerCustomer = new RegisterCustomer(
            repository,
            new FixedCustomerIdGenerator("customer-101")
        );
    }

    @Test
    void normalizesEmailAndRegistersCustomer() {
        Customer customer = registerCustomer.execute("  Linh@Example.com ", " Linh ");

        assertEquals("customer-101", customer.id());
        assertEquals("linh@example.com", customer.email());
        assertEquals("Linh", customer.name());
        assertEquals(customer, repository.findByEmail("linh@example.com").orElseThrow());
    }

    @Test
    void rejectsDuplicateEmail() {
        registerCustomer.execute("linh@example.com", "Linh");

        assertThrows(
            DuplicateEmailException.class,
            () -> registerCustomer.execute("LINH@example.com", "Another name")
        );
    }

    @Test
    void rejectsInvalidEmailBeforeSaving() {
        assertThrows(
            InvalidEmailException.class,
            () -> registerCustomer.execute("not-an-email", "Linh")
        );

        assertEquals(Optional.empty(), repository.findByEmail("not-an-email"));
    }
}
```

Test xác minh chuẩn hóa email, đăng ký thành công, từ chối trùng và validation. Nó không kiểm tra tên bảng, SQL, annotation JPA hoặc cách Spring khởi tạo repository. Khi thay adapter JDBC bằng adapter HTTP, các test nghiệp vụ này vẫn giữ nguyên nếu contract không đổi.

Mỗi test tạo repository mới và ID xác định để không phụ thuộc thứ tự chạy hoặc state còn lại từ test trước.

## 8. Thay implementation tại composition root

Composition root là nơi ứng dụng lắp ghép use case với implementation cụ thể. Với Spring, có thể khai báo bean cho port:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomerApplicationConfiguration {
    @Bean
    RegisterCustomer registerCustomer(
        CustomerRepository repository,
        CustomerIdGenerator ids
    ) {
        return new RegisterCustomer(repository, ids);
    }
}
```

Một cấu hình production có thể cung cấp `JdbcCustomerRepository`; cấu hình khác có thể cung cấp `RemoteCustomerRepository`. `RegisterCustomer` và `RegisterCustomerTest` không cần biết implementation nào được chọn.

```mermaid
flowchart TD
    A[Spring composition root] --> B[RegisterCustomer use case]
    B --> C[CustomerRepository port]
    A --> D[JdbcCustomerRepository]
    A --> E[RemoteCustomerRepository]
    D -. implements .-> C
    E -. implements .-> C
    F[Business test setup] --> G[InMemoryCustomerRepository]
    G -. implements .-> C
```

Thay implementation nên là thay đổi ở wiring/configuration hoặc adapter module. Nếu phải sửa business test chỉ vì class adapter hoặc framework thay đổi, cần xem lại test có đang vượt qua abstraction hay không.

## 9. Contract test dùng chung cho mọi repository

Business test với fake chứng minh use case dùng port đúng. Nhưng nó không chứng minh adapter JDBC hoặc remote API tuân thủ port. Để bảo vệ ranh giới, viết một bộ contract test chung và chạy nó với từng implementation.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

abstract class CustomerRepositoryContractTest {
    protected CustomerRepository repository;

    protected abstract CustomerRepository createRepository();
    protected abstract void clearStorage();

    @BeforeEach
    void prepare() {
        clearStorage();
        repository = createRepository();
    }

    @Test
    void missingEmailReturnsEmpty() {
        assertEquals(Optional.empty(), repository.findByEmail("missing@example.com"));
    }

    @Test
    void savedCustomerCanBeFound() {
        Customer customer = new Customer("c-1", "linh@example.com", "Linh");

        repository.save(customer);

        assertEquals(customer, repository.findByEmail("linh@example.com").orElseThrow());
    }

    @Test
    void duplicateEmailUsesStableException() {
        repository.save(new Customer("c-1", "linh@example.com", "Linh"));

        assertThrows(
            DuplicateEmailException.class,
            () -> repository.save(
                new Customer("c-2", "linh@example.com", "Another customer")
            )
        );
    }
}
```

Mỗi implementation có một lớp test con cung cấp repository và cách dọn dữ liệu:

```java
class InMemoryCustomerRepositoryContractTest extends CustomerRepositoryContractTest {
    @Override
    protected CustomerRepository createRepository() {
        return new InMemoryCustomerRepository();
    }

    @Override
    protected void clearStorage() {
        // Tạo instance mới trong createRepository nên không cần dọn store ngoài.
    }
}
```

Adapter JDBC có thể kế thừa cùng contract test, khởi tạo database test và xóa bảng trước mỗi test. Remote adapter có thể dùng HTTP stub server nhưng vẫn chạy cùng các kỳ vọng về not found, save và duplicate. Bộ test chung là một bản mô tả thực thi được của port contract.

## 10. Business test và contract test bảo vệ những điều khác nhau

Hai bộ test không thay thế nhau:

- Business test xác minh use case đưa ra quyết định đúng khi nhận các kết quả từ port.
- Contract test xác minh mọi implementation trả kết quả và lỗi theo semantics mà use case dựa vào.
- Adapter integration test xác minh công nghệ cụ thể thực hiện contract đúng trong môi trường tương thích.

Ví dụ, fake repository có thể luôn xử lý tuần tự và không gặp race condition. Business test vẫn hợp lệ để kiểm tra quy tắc đăng ký. Nhưng contract test cho adapter thật cần xác minh database unique constraint hoặc thao tác nguyên tử ngăn hai request cùng lưu email. Nếu adapter vi phạm, business test không phát hiện được.

Khi đổi JDBC sang remote API, hãy chạy lại business tests nguyên trạng, contract tests cho adapter mới và integration tests của adapter. Không nên xóa business test để thay bằng một bài end-to-end chậm hơn.

## 11. Không kiểm thử chi tiết implementation trong test nghiệp vụ

Test nghiệp vụ thường trở nên mong manh khi xác minh quá sâu các tương tác nội bộ:

```java
verify(jdbcTemplate).update(
    "insert into customers (id, email) values (?, ?)",
    "customer-101",
    "linh@example.com"
);
```

Đây là assertion phù hợp hơn trong test adapter nếu cần xác minh mapping SQL. Nó không phải assertion nghiệp vụ của `RegisterCustomer`.

Trong business test, ưu tiên xác minh:

- Khách hàng được tạo với dữ liệu chuẩn hóa.
- Email trùng bị từ chối bằng lỗi nghiệp vụ ổn định.
- Input không hợp lệ không tạo khách hàng.
- Kết quả use case đúng theo contract.
- Tác dụng phụ quan sát được đã xảy ra hoặc không xảy ra.

Mock interaction vẫn có ích khi chính interaction là một phần hợp đồng, ví dụ gửi lệnh thanh toán với idempotency key. Nhưng không nên khóa test vào mọi lời gọi helper, thứ tự truy vấn hoặc phương thức nội bộ nếu caller không dựa vào những chi tiết đó.

## 12. Giữ fixture và dữ liệu test ổn định

Business tests cần fixture thể hiện quy tắc, không phản ánh cấu trúc database. Ví dụ `Customer` có ID, email và tên; không cần fixture chứa tên bảng, generated column hoặc ORM proxy.

Một số nguyên tắc:

- Dùng factory hoặc builder cho dữ liệu nghiệp vụ hợp lệ.
- Mỗi test tự tạo dữ liệu cần thiết và không phụ thuộc test khác.
- Dùng ID và thời gian xác định khi chúng ảnh hưởng assertion.
- Không dùng database thật trong unit test chỉ để tạo fixture cho domain.
- Tránh chia sẻ singleton mutable giữa các test.
- Nếu dữ liệu adapter cần seed, đặt seed trong adapter integration test hoặc contract test fixture.

Khi schema database thay đổi nhưng model nghiệp vụ không đổi, business test không cần sửa. Chỉ adapter test hoặc fixture tích hợp liên quan đến schema cần cập nhật.

## 13. Thay database mà giữ nguyên business tests

Giả sử ban đầu ứng dụng dùng JDBC:

```java
public final class JdbcCustomerRepository implements CustomerRepository {
    // Dùng JdbcTemplate, SQL và row mapping.
}
```

Sau đó, hệ thống chuyển sang một dịch vụ customer bên ngoài:

```java
public final class RemoteCustomerRepository implements CustomerRepository {
    // Dùng HTTP client, JSON và provider error mapping.
}
```

Nếu cả hai implementation giữ đúng `CustomerRepository` contract, các lớp sau không cần thay đổi:

- `RegisterCustomer` use case.
- `RegisterCustomerTest` business tests.
- Domain model `Customer` và `DuplicateEmailException`.

Những phần cần thêm hoặc cập nhật:

- Implementation adapter mới.
- Wiring/composition root để chọn adapter.
- Contract test chạy với adapter mới.
- Adapter integration test cho HTTP serialization, provider error và timeout.
- Configuration/secret/observability cho provider mới.

Nếu remote API không thể bảo đảm uniqueness nguyên tử như database cũ, đó là khác biệt semantics thực sự. Khi ấy cần thiết kế lại port hoặc nghiệp vụ có chủ đích; không thể giữ test nguyên trạng bằng cách che giấu một contract đã thay đổi.

## 14. Thay fake bằng implementation thật trong kiểm thử tích hợp

Business test thường dùng fake vì nhanh và xác định. Integration test cần lắp adapter thật với dependency test phù hợp. Với JDBC, có thể dùng Testcontainers để chạy database tương thích production; với HTTP adapter, có thể dùng WireMock hoặc mock server để xác minh request/response; với message adapter, dùng broker test hoặc môi trường tương thích.

Mục tiêu không phải chạy mọi business case qua tất cả adapter trong mọi tầng test. Chọn:

- Bộ business tests chạy một lần với fake.
- Bộ contract tests chạy trên từng implementation quan trọng.
- Bộ adapter integration tests tập trung vào rủi ro kỹ thuật của từng công nghệ.
- Một số end-to-end tests cho luồng quan trọng sau khi các thành phần được lắp ghép.

Cách phân tầng này giúp test nhanh ở phần lớn quy tắc và vẫn có bằng chứng rằng adapter thật thực hiện đúng hợp đồng.

## 15. Dependency injection giúp test ổn định như thế nào?

Constructor injection thể hiện dependency cần thiết ngay trong constructor và cho phép test cung cấp implementation phù hợp:

```java
RegisterCustomer useCase = new RegisterCustomer(
    new InMemoryCustomerRepository(),
    new FixedCustomerIdGenerator("customer-test")
);
```

Trong production, Spring inject bean adapter thật. Trong unit test, không cần khởi động container để tạo use case. Đây là một lợi ích của việc giữ application logic độc lập với framework.

Nếu use case tự gọi `new JdbcCustomerRepository(...)`, lấy bean từ static context hoặc tra cứu service locator toàn cục, test khó thay dependency và logic bị gắn với cách triển khai. Hãy để composition root tạo object graph và truyền cộng tác viên qua constructor.

Không phải mọi dependency đều cần interface. Chỉ tạo port khi nó là ranh giới có ý nghĩa, có khả năng thay thế, có tác dụng phụ hoặc cần kiểm soát trong test. Không cần tạo abstraction cho mọi hàm thuần hoặc value object.

## 16. Kiểm thử thay adapter nhưng giữ nguyên test: quy trình

Khi thay implementation, có thể thực hiện theo trình tự:

1. **Đọc business tests hiện tại:** xác định những hành vi và quy tắc mà test đang bảo vệ.
2. **Xác định port contract:** ghi rõ đầu vào, đầu ra, trạng thái not found, lỗi, uniqueness, transaction hoặc semantics liên quan.
3. **Tách test theo tầng:** chuyển assertion SQL/HTTP/framework sang adapter tests; giữ assertion nghiệp vụ ở use case tests.
4. **Xác nhận fake tuân thủ contract:** chạy contract suite với fake trước khi dùng nó cho business tests.
5. **Xây adapter mới:** hiện thực port và chuyển exception kỹ thuật thành lỗi contract ổn định.
6. **Lắp ghép ở composition root:** thay bean/configuration để sử dụng implementation mới.
7. **Chạy business tests nguyên trạng:** không chỉnh assertion chỉ để làm test xanh với adapter mới.
8. **Chạy contract tests trên adapter mới:** xác minh semantics giống implementation cũ.
9. **Chạy adapter integration tests:** xác minh protocol, mapping, transaction, concurrency và timeout.
10. **Chạy end-to-end tests chọn lọc:** xác nhận wiring và luồng quan trọng trong môi trường tích hợp.

Nếu business test thất bại sau khi thay adapter, hãy phân loại nguyên nhân: wiring sai, adapter vi phạm contract, dữ liệu test khác semantics hay nghiệp vụ thật sự thay đổi. Chỉ sửa business test khi yêu cầu nghiệp vụ hoặc contract thay đổi có chủ đích.

## 17. Cách xử lý khi contract thay đổi

Không phải mọi thay đổi implementation đều giữ nguyên contract. Ví dụ, adapter mới chỉ hỗ trợ tìm kiếm email phân biệt hoa thường trong khi adapter cũ không phân biệt; hoặc remote service trả kết quả eventual consistency khiến `findByEmail` ngay sau `save` có thể chưa thấy bản ghi.

Khi phát hiện khác biệt:

- Xác định đó là bug của adapter mới hay thay đổi semantics có chủ ý.
- Nếu là bug, sửa adapter để giữ contract cũ.
- Nếu nghiệp vụ chấp nhận semantics mới, cập nhật port contract và business tests theo quyết định được review.
- Nếu cần migration, hỗ trợ cả semantics cũ và mới trong thời gian chuyển đổi.
- Không làm yếu assertion để test qua mà không ghi nhận ảnh hưởng nghiệp vụ.

Test không nên bị giữ nguyên bằng mọi giá. Mục tiêu là test ổn định trước thay đổi kỹ thuật, đồng thời phản ánh trung thực khi hợp đồng hoặc quy tắc nghiệp vụ thực sự thay đổi.

## 18. Những anti-pattern thường gặp

**Test use case trực tiếp với database thật:** test chậm, dễ phụ thuộc môi trường và trộn business behavior với adapter behavior. Dùng fake cho unit/business tests và integration test riêng cho database.

**Mỗi adapter có bộ business test khác nhau:** các bộ test dễ lệch và bỏ sót quy tắc. Dùng cùng test suite cho use case và contract suite cho port implementations.

**Mock mọi phương thức nội bộ:** test khóa vào cách triển khai và thất bại khi refactor dù hành vi không đổi. Ưu tiên assertion kết quả và tác dụng phụ quan sát được.

**Fake không tuân thủ contract:** fake luôn trả thành công hoặc có semantics khác adapter thật. Chạy contract suite với fake và adapter.

**Port sao chép API vendor:** đổi SDK kéo theo đổi use case và test. Định nghĩa port theo ngôn ngữ nghiệp vụ mà caller cần.

**Chuyển implementation nhưng không kiểm thử adapter mới:** business tests với fake vẫn xanh trong khi SQL/HTTP mapping có thể sai. Bổ sung adapter integration tests.

**Dùng Spring context cho mọi test:** startup chậm và làm test nghiệp vụ phụ thuộc cấu hình framework. Dùng constructor injection và unit test thuần khi có thể.

**Bỏ qua semantics concurrency:** fake tuần tự có thể không phát hiện race condition của adapter. Contract/integration test cần kiểm tra uniqueness, locking hoặc atomicity nếu port cam kết.

**Thay contract để phù hợp adapter mới mà không xem xét nghiệp vụ:** điều này biến một thay đổi công nghệ thành thay đổi hành vi âm thầm. Review semantics và cập nhật contract có chủ đích.

## 19. Checklist tự đánh giá

Trước khi kết luận có thể thay implementation mà không sửa business tests, hãy xác nhận:

- [ ] Use case phụ thuộc port có semantics ổn định, không phụ thuộc adapter cụ thể.
- [ ] Port được định nghĩa theo nhu cầu nghiệp vụ, không sao chép API vendor.
- [ ] Business tests kiểm tra kết quả và quy tắc, không kiểm tra SQL/HTTP/framework details.
- [ ] Fake cung cấp hành vi đủ đại diện cho contract mà use case sử dụng.
- [ ] Contract tests được chạy với fake và từng adapter quan trọng.
- [ ] Adapter integration tests kiểm tra mapping, protocol, transaction và lỗi kỹ thuật.
- [ ] Dependency injection/composition root cho phép thay adapter mà không sửa use case.
- [ ] Exception kỹ thuật được dịch thành lỗi contract tại adapter.
- [ ] Test fixture được cô lập và không phụ thuộc thứ tự chạy.
- [ ] Semantics concurrency và idempotency được kiểm tra nếu contract yêu cầu.
- [ ] Thay đổi contract hoặc nghiệp vụ được review và phản ánh trong test có chủ đích.
- [ ] Có một số end-to-end tests xác nhận wiring quan trọng.

## 20. Kết luận

Kiểm thử nghiệp vụ có thể giữ ổn định khi thay implementation nếu logic ứng dụng phụ thuộc vào port có hợp đồng rõ và adapter mới tuân thủ cùng semantics. Business tests tập trung vào quy tắc và kết quả; contract tests xác nhận fake và adapter thực hiện đúng port; integration tests kiểm tra chi tiết công nghệ; end-to-end tests xác nhận các thành phần được lắp ghép.

Dependency injection cho phép chọn implementation tại composition root mà không sửa use case. Khi thay database, HTTP client hoặc dịch vụ ngoài, hãy giữ business tests nguyên trạng, chạy contract và adapter tests cho implementation mới, rồi điều tra mọi khác biệt theo hợp đồng. Cách tổ chức này giúp test bảo vệ hành vi nghiệp vụ lâu dài trong khi chi tiết triển khai có thể thay đổi độc lập.
