# Tách kiểu dữ liệu công khai khỏi entity và lớp triển khai

**Chương:** Java và Spring  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Các ví dụ dùng Java 17 trở lên (record và text block) cùng Spring Boot 3/Jakarta APIs. Với Spring Boot 2, các package validation và persistence tương ứng có thể dùng namespace `javax`; cần điều chỉnh theo phiên bản dự án. Những import thông thường không liên quan trực tiếp tới ranh giới dữ liệu được lược bớt ở một số snippet.

Trong ứng dụng Java dùng Spring, một cách làm phổ biến là trả trực tiếp JPA entity từ controller hoặc nhận entity làm request body. Cách này có vẻ tiện vì không cần tạo thêm lớp dữ liệu và mapper. Tuy nhiên, nó khiến hợp đồng API phụ thuộc vào mô hình lưu trữ, annotation ORM và cấu trúc nội bộ của ứng dụng. Khi thêm quan hệ, đổi tên cột, tách bảng hoặc thay cách lưu trữ, API có thể thay đổi ngoài ý muốn. Ngược lại, một thay đổi API có thể buộc entity và persistence layer phải biến đổi theo.

Để giảm liên kết, hãy xác định kiểu dữ liệu theo ranh giới sử dụng. API công bố request/response DTO; application layer dùng command và result theo use case; domain layer giữ entity và value object mang quy tắc nghiệp vụ; persistence layer dùng JPA entity để ánh xạ database. Các adapter chuyển đổi giữa những mô hình này.

Tách kiểu dữ liệu không có nghĩa là phải tạo một lớp cho mọi biến hoặc mọi thao tác. Mục tiêu là để mỗi mô hình thay đổi theo lý do riêng, công bố đúng dữ liệu caller cần và giữ chi tiết triển khai bên trong ranh giới sở hữu. Bài học này trình bày cách áp dụng trong Java và Spring, cách mapping, các rủi ro khi trả entity trực tiếp và cách kiểm thử hợp đồng.

## 1. Vì sao không nên dùng JPA entity làm hợp đồng API?

Giả sử hệ thống có entity khách hàng:

```java
@Entity
@Table(name = "customers")
public class CustomerEntity {
    @Id
    private UUID id;

    private String name;
    private String email;

    @Column(name = "password_hash")
    private String passwordHash;

    @ManyToOne(fetch = FetchType.LAZY)
    private OrganizationEntity organization;

    // getters, setters, constructors
}
```

Nếu controller trả entity trực tiếp:

```java
@GetMapping("/{id}")
public CustomerEntity getCustomer(@PathVariable UUID id) {
    return customerRepository.findById(id).orElseThrow();
}
```

Jackson có thể cố serialize các thuộc tính entity. API khi đó có nguy cơ:

- vô tình công bố `passwordHash` hoặc trường nội bộ khác;
- kéo theo `organization` và các quan hệ không thuộc hợp đồng;
- gây truy vấn database ngoài dự kiến do lazy loading;
- tạo vòng lặp serialization khi hai entity tham chiếu lẫn nhau;
- phụ thuộc vào tên thuộc tính, annotation hoặc cấu trúc quan hệ của ORM;
- làm lộ proxy, kiểu Hibernate hoặc chi tiết persistence;
- khiến thay đổi schema và quan hệ database ảnh hưởng response.

Ngay cả khi dùng `@JsonIgnore` để ẩn một số trường, entity vẫn đang đóng hai vai trò: mô hình persistence và hợp đồng giao tiếp. Mỗi lần thêm trường mới, nhóm phải nhớ đánh giá tác động serialization. Đây là ranh giới dễ bị bỏ sót.

## 2. Phân biệt các loại mô hình dữ liệu

Các lớp dữ liệu có thể trông giống nhau nhưng có mục đích khác nhau. Việc phân biệt giúp xác định ai sở hữu chúng và thay đổi nào được phép ảnh hưởng tới chúng.

| Mô hình | Mục đích | Ai sử dụng? | Điều gì chi phối thay đổi? |
|---|---|---|---|
| Request/Response DTO | Hợp đồng giao tiếp HTTP hoặc API công khai | Client và web adapter | Nhu cầu caller, version API và bảo mật |
| Command/Result | Biểu diễn đầu vào và kết quả của use case | Application layer và adapter gọi use case | Quy trình ứng dụng |
| Domain Entity | Giữ identity, trạng thái và quy tắc nghiệp vụ | Domain/application layer | Invariant và vòng đời nghiệp vụ |
| Value Object | Biểu diễn giá trị có ý nghĩa và quy tắc riêng | Domain/application layer | Ngữ nghĩa miền, ví dụ Money hoặc EmailAddress |
| JPA Entity | Ánh xạ dữ liệu sang bảng và quan hệ lưu trữ | Persistence adapter/ORM | Schema, transaction và cách truy vấn |
| Provider DTO | Ánh xạ request/response của dịch vụ bên ngoài | Integration adapter | API và SDK của nhà cung cấp |

Không nhất thiết mọi dự án phải có đủ sáu loại. Ví dụ, command và result có thể trùng hình dạng với request/response DTO trong ứng dụng nhỏ. Nhưng khi ranh giới hoặc vòng đời thay đổi khác nhau, việc tách chúng giúp tránh lan truyền thay đổi.

### 2.1. DTO là hợp đồng, không phải bản sao entity

DTO (*Data Transfer Object*) chỉ mang dữ liệu qua một ranh giới. Nó nên công bố những trường mà phía nhận được phép gửi hoặc nhìn thấy. DTO không nên tự động sao chép tất cả thuộc tính của entity.

Ví dụ, `CustomerResponse` có thể chứa `id`, `displayName` và `email`, trong khi entity nội bộ còn có password hash, trạng thái kiểm duyệt, ghi chú vận hành và quan hệ tổ chức. API chỉ công bố những gì caller cần.

### 2.2. Entity giữ identity và quy tắc

Domain entity đại diện cho một thực thể có identity và vòng đời. Nó có thể kiểm tra invariant, bảo vệ chuyển trạng thái và cung cấp hành vi nghiệp vụ. Không nên biến domain entity thành một túi thuộc tính công khai chỉ để Jackson hoặc ORM dễ xử lý.

### 2.3. JPA entity là chi tiết persistence

JPA entity được thiết kế theo yêu cầu của ORM: constructor, field access/property access, mapping, relationship, lifecycle callback và proxy. Những yêu cầu này không nhất thiết phù hợp với mô hình domain hoặc API.

Nếu dùng cùng một lớp cho domain và JPA vì lý do thực dụng, vẫn nên giữ DTO riêng ở biên API. Quyết định dùng chung domain/JPA model cần được đánh giá theo độ phức tạp của domain và mức độ phụ thuộc ORM chấp nhận được.

## 3. Kiến trúc dữ liệu theo ranh giới

Một luồng đăng ký khách hàng có thể được tổ chức như sau:

```mermaid
flowchart LR
    CLIENT["API client"] --> REQ["RegisterCustomerRequest"]
    REQ --> CTRL["Spring REST Controller"]
    CTRL --> CMD["RegisterCustomerCommand"]
    CMD --> USECASE["Application use case"]
    USECASE --> DOMAIN["Domain Customer"]
    USECASE --> PORT["CustomerRepository port"]
    PORT --> ADAPTER["JPA repository adapter"]
    ADAPTER --> JPA["CustomerJpaEntity"]
    JPA --> DB[("Database")]
    USECASE --> RESULT["RegisteredCustomer result"]
    RESULT --> CTRL
    CTRL --> RESP["CustomerResponse"]
    RESP --> CLIENT
```

Controller chịu trách nhiệm giao thức HTTP và mapping request/response. Use case điều phối hành động ứng dụng. Domain model giữ quy tắc. Repository port thể hiện nhu cầu lưu trữ; adapter chuyển đổi domain object sang JPA entity. Database không cần biết DTO API và client không cần biết schema database.

Mỗi mapping là một ranh giới có chủ đích. Nó cũng là nơi có thể xác thực, chuẩn hóa hoặc loại bỏ dữ liệu không thuộc hợp đồng phía bên kia.

## 4. Ví dụ Spring: tách request/response DTO khỏi entity

Giả sử API hỗ trợ đăng ký khách hàng. Client gửi tên và email; hệ thống tạo customer nội bộ; API trả về mã định danh và thông tin công khai.

### 4.1. Request DTO

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterCustomerRequest(
    @NotBlank
    @Size(max = 120)
    String name,

    @NotBlank
    @Email
    @Size(max = 254)
    String email
) {}
```

Request DTO chỉ chứa những trường client được phép gửi. Client không thể tự đặt `id`, `role`, `status`, `passwordHash` hoặc `createdAt` thông qua một entity được bind trực tiếp.

Để các annotation như `@NotBlank` và `@Email` được thực thi trong Spring Boot, dự án cần có implementation Bean Validation phù hợp, thường được cung cấp qua starter validation.

Validation annotation ở DTO kiểm tra hình dạng và ràng buộc đầu vào của API. Các invariant quan trọng của domain vẫn phải được kiểm tra trong domain/application layer, vì use case có thể được gọi từ message consumer, batch job hoặc adapter khác mà không đi qua controller.

### 4.2. Response DTO

```java
import java.util.UUID;

public record CustomerResponse(
    UUID id,
    String displayName,
    String email
) {}
```

Response DTO là allowlist những trường được công bố. Nếu entity bổ sung `internalNote`, `riskScore` hoặc `passwordHash`, chúng không tự động xuất hiện trong response.

### 4.3. Controller chuyển đổi tại biên HTTP

```java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {
    private final RegisterCustomerUseCase registerCustomer;

    public CustomerController(RegisterCustomerUseCase registerCustomer) {
        this.registerCustomer = registerCustomer;
    }

    @PostMapping
    public ResponseEntity<CustomerResponse> register(
        @Valid @RequestBody RegisterCustomerRequest request
    ) {
        var command = new RegisterCustomerCommand(
            request.name(),
            request.email()
        );

        var result = registerCustomer.execute(command);
        var response = new CustomerResponse(
            result.id(),
            result.name(),
            result.email()
        );

        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

Controller không trả entity và không biết JPA. Nó nhận DTO, tạo command, gọi use case và chuyển result thành response DTO. Nếu sau này đổi database hoặc domain model, cấu trúc JSON công khai vẫn có thể giữ nguyên.

## 5. Tách application command/result khỏi HTTP DTO

Trong hệ thống lớn hơn, application layer không nên phụ thuộc vào package web hoặc annotation của Spring MVC. Request DTO là chi tiết của HTTP; command/result diễn đạt nhu cầu của use case.

```java
public record RegisterCustomerCommand(String name, String email) {}

public record RegisteredCustomer(
    UUID id,
    String name,
    String email
) {}

public interface RegisterCustomerUseCase {
    RegisteredCustomer execute(RegisterCustomerCommand command);
}
```

Use case có thể được gọi từ REST controller, message handler, CLI hoặc batch job. Các adapter tạo cùng command mà không phải giả lập một HTTP request.

Nếu ứng dụng nhỏ và command có cùng trường với request DTO, việc tách có thể tạo thêm mapping mà chưa mang lại giá trị. Hãy tách khi application API có vòng đời hoặc consumer khác HTTP, khi validation khác nhau, hoặc khi muốn giữ application layer độc lập với framework web.

## 6. Domain entity giữ quy tắc nghiệp vụ

Ví dụ domain model:

```java
import java.util.UUID;

public final class Customer {
    private final UUID id;
    private String name;
    private final EmailAddress email;

    private Customer(UUID id, String name, EmailAddress email) {
        this.id = id;
        this.name = requireName(name);
        this.email = email;
    }

    public static Customer register(
        UUID id,
        String name,
        EmailAddress email
    ) {
        return new Customer(id, name, email);
    }

    public void rename(String newName) {
        this.name = requireName(newName);
    }

    public UUID id() { return id; }
    public String name() { return name; }
    public EmailAddress email() { return email; }

    private static String requireName(String value) {
        if (value == null || value.isBlank() || value.length() > 120) {
            throw new InvalidCustomerName();
        }
        return value.strip();
    }
}

final class InvalidCustomerName extends RuntimeException {}
```

`EmailAddress` có thể là value object xác thực và chuẩn hóa địa chỉ email theo quy tắc miền. `Customer` kiểm soát cách tạo và đổi tên, thay vì cho phép caller sửa field tùy ý.

Domain model không cần biết `@Entity`, `@Column`, `@JsonProperty` hoặc `ResponseEntity`. Nó có thể được kiểm thử bằng unit test mà không cần Spring context hay database.

Value object có thể giữ quy tắc chuẩn hóa riêng:

```java
import java.util.Locale;

public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank() || value.length() > 254
                || !value.matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
            throw new InvalidEmailAddress();
        }
        value = value.strip();
        int separator = value.lastIndexOf('@');
        value = value.substring(0, separator) + "@"
            + value.substring(separator + 1).toLowerCase(Locale.ROOT);
    }

    public static EmailAddress of(String value) {
        return new EmailAddress(value);
    }
}

final class InvalidEmailAddress extends RuntimeException {}
```

Biểu thức kiểm tra trên chỉ là ví dụ minh họa, không thay thế một email validation policy đầy đủ. Ví dụ chỉ chuẩn hóa phần domain thành chữ thường và giữ nguyên local part; chính sách thực tế cần theo quy tắc nghiệp vụ và hệ thống nhận địa chỉ.

## 7. Tách JPA entity và persistence adapter

JPA entity ánh xạ cấu trúc lưu trữ:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "customers")
public class CustomerJpaEntity {
    @Id
    private UUID id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, length = 254)
    private String email;

    protected CustomerJpaEntity() {
        // Constructor cho JPA.
    }

    public CustomerJpaEntity(UUID id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public UUID getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}
```

Repository port thuộc phía application/domain:

```java
public interface CustomerRepository {
    Customer save(Customer customer);
    Optional<Customer> findById(UUID id);
}
```

Spring Data repository chỉ làm việc với JPA entity:

```java
interface SpringDataCustomerRepository
        extends JpaRepository<CustomerJpaEntity, UUID> {
    Optional<CustomerJpaEntity> findByEmail(String email);
}
```

Adapter chuyển đổi giữa hai mô hình:

```java
@Repository
class CustomerRepositoryAdapter implements CustomerRepository {
    private final SpringDataCustomerRepository jpaRepository;

    CustomerRepositoryAdapter(SpringDataCustomerRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Customer save(Customer customer) {
        var entity = new CustomerJpaEntity(
            customer.id(),
            customer.name(),
            customer.email().value()
        );
        var saved = jpaRepository.save(entity);
        return toDomain(saved);
    }

    @Override
    public Optional<Customer> findById(UUID id) {
        return jpaRepository.findById(id).map(this::toDomain);
    }

    private Customer toDomain(CustomerJpaEntity entity) {
        return Customer.register(
            entity.getId(),
            entity.getName(),
            EmailAddress.of(entity.getEmail())
        );
    }
}
```

Đây là ví dụ rút gọn; trong hệ thống thực tế cần xử lý optimistic locking, transaction, audit fields, mapping quan hệ và cập nhật entity đã tồn tại. Điểm chính là `CustomerRepository` không trả `CustomerJpaEntity` ra khỏi persistence adapter. Nếu schema database thay đổi, adapter và mapper có thể thay đổi mà use case không phải biết tên cột hoặc annotation ORM.

## 8. Use case nối domain với repository port

Application service điều phối thao tác:

```java
@Service
public class RegisterCustomerService implements RegisterCustomerUseCase {
    private final CustomerRepository customers;

    public RegisterCustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Override
    @Transactional
    public RegisteredCustomer execute(RegisterCustomerCommand command) {
        var customer = Customer.register(
            UUID.randomUUID(),
            command.name(),
            EmailAddress.of(command.email())
        );

        var saved = customers.save(customer);
        return new RegisteredCustomer(
            saved.id(),
            saved.name(),
            saved.email().value()
        );
    }
}
```

Service phụ thuộc vào `CustomerRepository` port, không phụ thuộc vào `SpringDataCustomerRepository` hoặc JPA entity. Spring DI cung cấp adapter lúc chạy. `@Transactional` được đặt ở application boundary theo cách tổ chức transaction của ứng dụng; nếu dùng proxy-based transaction management, cần lưu ý self-invocation không đi qua proxy.

Một dự án có thể chọn đặt transaction ở adapter hoặc application service tùy ranh giới use case. Điều quan trọng là phạm vi transaction có ý nghĩa rõ và không bị lộ qua DTO công khai.

## 9. Mapping ở đúng ranh giới

Mỗi lần chuyển mô hình nên diễn ra tại adapter chịu trách nhiệm cho ranh giới đó.

| Chuyển đổi | Nơi phù hợp | Ví dụ |
|---|---|---|
| JSON → Request DTO | Spring MVC / web adapter | Jackson deserialize request |
| Request DTO → Command | Controller hoặc request mapper | `RegisterCustomerCommand` |
| Command → Domain model | Application service/domain factory | `Customer.register(...)` |
| Domain model → JPA entity | Persistence adapter | `CustomerJpaEntity` |
| JPA entity → Domain model | Persistence adapter | `toDomain()` |
| Use case result → Response DTO | Controller hoặc response mapper | `CustomerResponse` |
| Provider response → Application result | Integration adapter | Chuyển mã trạng thái SDK sang kiểu nội bộ |

Đặt mapping trong controller có thể phù hợp khi mapping nhỏ. Với mapping phức tạp, có thể dùng mapper class riêng. Không nên đặt mapping JPA trong domain entity hoặc để controller gọi trực tiếp `BeanUtils.copyProperties()` trên mọi field mà không có allowlist.

### 9.1. Mapping thủ công

Mapping thủ công có ưu điểm rõ ràng: người đọc nhìn thấy trường nào được đưa qua ranh giới. Nó phù hợp với DTO nhỏ hoặc mapping có quy tắc nghiệp vụ.

Nhược điểm là nhiều trường có thể tạo boilerplate. Khi mapping lớn, có thể dùng MapStruct để sinh code ở compile time. Dù dùng công cụ nào, vẫn cần kiểm tra trường nhạy cảm, giá trị mặc định, enum và chuyển đổi đơn vị.

### 9.2. Tránh copy toàn bộ thuộc tính tự động

Một mapper tự động cùng tên trường có thể vô tình đưa `internalStatus`, `riskScore` hoặc `adminNote` vào response sau khi entity được mở rộng. Hãy định nghĩa rõ target DTO và các mapping được phép; kiểm thử serialization để bảo vệ allowlist.

### 9.3. Không đặt logic mapping làm thay đổi ý nghĩa

Mapping có thể chuẩn hóa định dạng, đổi tên hoặc chuyển kiểu, nhưng không nên tự quyết định quy tắc nghiệp vụ phức tạp. Ví dụ, quyết định khách hàng có được hiển thị hay không thuộc policy/use case; mapper chỉ chuyển kết quả đã được xác định thành DTO.

### 9.4. Projection cho truy vấn chỉ đọc

Với màn hình danh sách hoặc báo cáo, không nhất thiết phải tải đầy đủ domain entity rồi mới chuyển thành DTO. Persistence adapter có thể dùng query projection để lấy đúng các cột cần thiết, sau đó ánh xạ sang một read model/application result. Điều này giảm dữ liệu đọc và tránh khởi tạo graph entity không cần thiết. Projection vẫn cần được chuyển thành kiểu thuộc hợp đồng của application hoặc API; không để interface projection gắn với Spring Data lọt qua ranh giới công khai.

## 10. Những rủi ro khi công bố entity hoặc lớp triển khai

### 10.1. Lộ dữ liệu và mass assignment

Nếu request body bind thẳng vào entity có trường `role`, `status` hoặc `isAdmin`, client có thể gửi thêm các trường ngoài dự kiến. Nếu controller lưu entity sau khi bind, đây là nguy cơ mass assignment.

Request DTO explicit allowlist giúp giới hạn trường đầu vào. Quyền, trạng thái kiểm duyệt, owner và audit fields nên được thiết lập bởi use case hoặc security context có thẩm quyền.

### 10.2. Lazy loading và N+1 query

Serialization entity có quan hệ `LAZY` có thể kích hoạt truy vấn sau khi service đã kết thúc transaction, hoặc tạo nhiều truy vấn khi duyệt collection. DTO projection hoặc query projection giúp lấy đúng dữ liệu cần cho response và tránh serialize graph entity.

### 10.3. Vòng lặp object và proxy ORM

Hai entity tham chiếu lẫn nhau có thể gây vòng lặp JSON. Hibernate proxy cũng có thể làm response phụ thuộc vào trạng thái session. DTO phẳng hoặc cấu trúc response có chủ đích tránh các vấn đề này.

### 10.4. Thay đổi schema làm đổi API

Đổi tên cột, chia bảng hoặc thay relationship không nên buộc client đổi JSON. Persistence adapter hấp thụ thay đổi đó; response DTO giữ tên và ý nghĩa được công bố.

### 10.5. Rò rỉ lớp triển khai qua interface

Ngay cả khi controller không trả entity, application port vẫn có thể trả `Page<CustomerJpaEntity>`, `HibernateProxy` hoặc `ResponseEntity` nếu package bị trộn. Hợp đồng nội bộ cũng cần tránh kiểu framework không thuộc trách nhiệm của nó.

## 11. Versioning và tiến hóa hợp đồng DTO

DTO công khai là API. Khi client đã dựa vào trường và ý nghĩa của nó, thay đổi DTO có thể phá vỡ caller.

Một số thay đổi thường dễ tương thích hơn nếu consumer cho phép:

- thêm trường response tùy chọn;
- thêm endpoint hoặc loại thao tác mới;
- bổ sung metadata không làm đổi nghĩa trường cũ.

Các thay đổi có nguy cơ phá vỡ:

- xóa hoặc đổi tên field;
- đổi kiểu hoặc đơn vị của field;
- đổi ý nghĩa từ tên hiển thị sang tên pháp lý mà vẫn giữ `name`;
- biến field tùy chọn thành bắt buộc;
- thay đổi quy tắc null/default;
- thay đổi cách phân trang hoặc sắp xếp mà client đang dựa vào.

Khi cần thay đổi không tương thích, cân nhắc version API hoặc giai đoạn chuyển tiếp: công bố trường mới, hỗ trợ song song, theo dõi consumer rồi mới deprecate trường cũ. Không nên dùng một DTO nội bộ duy nhất cho mọi version nếu các hợp đồng cần tiến hóa độc lập.

## 12. Khi nào có thể dùng chung domain entity và JPA entity?

Tách hoàn toàn domain model và persistence model có chi phí: thêm lớp, mapper, test và điều phối. Trong CRUD service đơn giản, domain behavior ít và schema ổn định, dùng một entity có JPA annotation có thể là lựa chọn thực dụng.

Ngay cả khi chọn cách đó, vẫn nên tách request/response DTO khỏi entity để:

- kiểm soát dữ liệu được phép gửi và nhận;
- bảo vệ trường nhạy cảm;
- tránh serialization quan hệ ORM;
- giữ API ổn định khi schema thay đổi;
- biểu diễn request và response theo nhu cầu caller.

Nên tách domain entity khỏi JPA entity khi:

- domain có invariant và hành vi phức tạp;
- cần kiểm thử domain không có Spring/ORM;
- nhiều adapter hoặc nguồn lưu trữ cùng triển khai một port;
- schema persistence thường thay đổi độc lập với nghiệp vụ;
- entity ORM chứa nhiều quan hệ, proxy hoặc lifecycle callback làm domain khó hiểu;
- ứng dụng cần nhiều mô hình đọc khác nhau.

Không nên tách chỉ vì muốn mọi package có số lớp bằng nhau. Một abstraction mới cần bảo vệ một ranh giới hoặc giảm một dạng thay đổi cụ thể.

## 13. Kiểm thử để bảo vệ ranh giới dữ liệu

### 13.1. Controller test cho hợp đồng API

Kiểm tra request hợp lệ, validation lỗi, status code và JSON response. Xác nhận response không chứa field nội bộ như `passwordHash`, `internalStatus` hoặc tên thuộc tính JPA.

```java
@WebMvcTest(CustomerController.class)
class CustomerControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    RegisterCustomerUseCase registerCustomer;

    @Test
    void returnsOnlyPublicCustomerFields() throws Exception {
        given(registerCustomer.execute(any()))
            .willReturn(new RegisteredCustomer(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                "An Nguyen",
                "an@example.test"
            ));

        mvc.perform(post("/api/customers")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"name":"An Nguyen","email":"an@example.test"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.displayName").value("An Nguyen"))
            .andExpect(jsonPath("$.email").value("an@example.test"))
            .andExpect(jsonPath("$.passwordHash").doesNotExist());
    }
}
```

Đây là ví dụ dùng Spring MVC Test và Mockito; cấu hình import/static import cần theo phiên bản test stack của dự án.

### 13.2. Unit test cho domain và use case

Domain test kiểm tra invariant mà không cần Spring context hoặc database. Use case test inject fake `CustomerRepository` để xác nhận command được xử lý và result đúng. Các test này không nên phụ thuộc vào JPA entity.

### 13.3. Persistence adapter test

Dùng `@DataJpaTest` hoặc integration test phù hợp để kiểm tra mapping JPA, constraint, transaction và truy vấn. Test adapter cần xác nhận domain model được khôi phục đúng từ JPA entity.

### 13.4. Architecture test

Có thể dùng ArchUnit hoặc quy tắc module để kiểm tra:

- domain không import Spring MVC, Jackson hoặc Hibernate;
- API DTO không được dùng làm JPA entity;
- controller không trả `@Entity`;
- application port không công bố kiểu Hibernate hoặc `JpaRepository`;
- persistence implementation chỉ được truy cập qua port được phép.

Kiểm tra kiến trúc giúp ngăn một thay đổi tiện lợi đưa entity hoặc framework type trở lại hợp đồng công khai.

## 14. Quy trình tách kiểu dữ liệu trong một module Spring

Khi một controller đang trả entity hoặc nhiều tầng đang dùng chung một class dữ liệu, hãy thực hiện:

1. **Xác định consumer của từng kiểu.** Client HTTP, use case, domain, ORM và provider ngoài cần những trường nào?
2. **Định nghĩa hợp đồng API.** Tạo request/response DTO theo dữ liệu được phép gửi và nhận.
3. **Tách application command/result khi có ranh giới riêng.** Không để application layer phụ thuộc vào HTTP hoặc Jackson.
4. **Giữ quy tắc trong domain model.** Dùng entity/value object để bảo vệ invariant, không dùng DTO làm nơi chứa logic miền.
5. **Đóng gói persistence.** Giữ JPA entity và Spring Data repository trong adapter; chuyển đổi sang domain model qua port.
6. **Mapping tường minh.** Chọn mapping thủ công hoặc MapStruct, kiểm tra allowlist, null, enum và đơn vị.
7. **Kiểm tra bảo mật và tương thích.** Rà soát mass assignment, trường nhạy cảm, lazy loading và API version.
8. **Viết test theo ranh giới.** Controller/API contract, use case, domain, persistence adapter và architecture rules.
9. **Di chuyển theo từng endpoint.** Nếu hệ thống hiện tại đã trả entity, tạo DTO và chuyển consumer từng bước; tránh thay toàn bộ API trong một lần nếu không có kế hoạch versioning.

Trong review, hãy hỏi: *Nếu đổi database hoặc ORM, client có phải sửa không? Nếu thêm trường nội bộ vào entity, nó có thể xuất hiện trong JSON không? Nếu thêm một consumer không dùng HTTP, nó có phải tạo giả một request DTO không?* Những câu hỏi này giúp xác định mô hình dữ liệu đang bị chia sẻ qua quá nhiều ranh giới.

## 15. Kết luận

Entity và lớp triển khai được thiết kế theo nhu cầu nội bộ: domain entity giữ identity và quy tắc nghiệp vụ; JPA entity đáp ứng mapping và lifecycle của ORM. Chúng không nên tự động trở thành hợp đồng mà client hoặc module khác phải phụ thuộc.

Hãy công bố request/response DTO theo nhu cầu caller, dùng command/result cho application boundary khi cần, giữ domain model độc lập với framework và chuyển đổi JPA entity trong persistence adapter. Mapping rõ ràng, versioning có kiểm soát và kiểm thử ranh giới giúp API ít bị ảnh hưởng bởi thay đổi database, ORM hoặc mô hình nội bộ. Tách đúng kiểu dữ liệu làm cho mỗi thành phần có thể tiến hóa theo trách nhiệm của nó mà vẫn cộng tác qua hợp đồng ổn định.
