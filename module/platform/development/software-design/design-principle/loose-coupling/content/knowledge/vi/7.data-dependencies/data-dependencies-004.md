# Ngăn entity lưu trữ trở thành hợp đồng của nhiều thành phần

Entity lưu trữ (*persistence entity*) mô tả cách một ứng dụng biểu diễn và lưu dữ liệu trong một cơ chế lưu trữ cụ thể. Nó thường mang theo tên cột, quan hệ, annotation ORM, khóa định danh và quy tắc tải dữ liệu. Nếu nhiều thành phần dùng trực tiếp entity này làm kiểu đầu vào, kiểu trả về hoặc thông điệp giao tiếp, chi tiết lưu trữ sẽ trở thành hợp đồng chung của toàn hệ thống.

Khi đó, một thay đổi schema hoặc mapping ORM có thể buộc API, giao diện, dịch vụ khác và các tiến trình nền cùng thay đổi. Thiết kế liên kết lỏng cần giữ entity trong ranh giới sở hữu dữ liệu, công bố hợp đồng theo nhu cầu của consumer và chuyển đổi dữ liệu tại ranh giới. Cách làm này giúp mỗi thành phần có thể thay đổi mô hình lưu trữ mà không kéo theo mọi bên cộng tác.

Sau bài học, người học có thể nhận diện việc entity lưu trữ bị dùng làm hợp đồng chung, giải thích rủi ro từ schema và ORM, chọn kiểu dữ liệu công khai phù hợp, tổ chức mapping bằng DTO/adapter và kiểm thử hợp đồng tại ranh giới.

## 1. Entity lưu trữ có nhiệm vụ gì?

Entity lưu trữ là mô hình mà một thành phần dùng để ánh xạ dữ liệu vào cơ sở dữ liệu hoặc một kho dữ liệu. Với ORM, entity có thể chứa:

- Tên bảng, cột, khóa chính và khóa ngoại.
- Quan hệ một-một, một-nhiều hoặc nhiều-nhiều.
- Annotation hoặc cấu hình mapping của ORM.
- Quy tắc cascade, fetch strategy, optimistic locking và lifecycle callback.
- Các trường phục vụ persistence như `version`, `createdAt`, `deletedAt` hoặc trạng thái kỹ thuật.

Những thông tin này hữu ích với thành phần sở hữu dữ liệu vì nó cần lưu, tải và duy trì tính toàn vẹn. Tuy nhiên, consumer thường cần biết khái niệm nghiệp vụ và những thao tác được phép thực hiện, chứ không cần biết cách dữ liệu được lưu.

Ví dụ, `OrderEntity` có thể ánh xạ vào bảng `orders`, quan hệ với `order_lines` và dùng `@Version` để kiểm soát cập nhật đồng thời. `CheckoutService` cần biết mã đơn, trạng thái đơn và tổng tiền; nó không nhất thiết cần biết tên bảng, chiến lược fetch hoặc cách ORM theo dõi thay đổi.

## 2. Khi entity trở thành hợp đồng chung

Giả sử một ứng dụng dùng cùng lớp `CustomerEntity` trong repository, API REST, dịch vụ thanh toán, module báo cáo và message event:

```java
import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
class CustomerEntity {
    @Id
    private Long id;

    @Column(name = "customer_number", nullable = false, unique = true)
    private String customerNumber;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(name = "email_address", nullable = false)
    private String email;

    @Column(name = "internal_credit_limit")
    private BigDecimal creditLimit;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<OrderEntity> orders;

    // Getter và các phương thức khác.
}
```

Controller có thể trả trực tiếp entity:

```java
@GetMapping("/customers/{id}")
CustomerEntity getCustomer(@PathVariable Long id) {
    return customerRepository.findById(id).orElseThrow();
}
```

Giải pháp này có vẻ tiện vì không cần tạo kiểu dữ liệu khác. Nhưng nó gắn nhiều ranh giới vào cùng một mô hình persistence. Nếu đổi `email_address` thành một cấu trúc liên hệ mới, đổi quan hệ `orders`, hoặc tách bảng khách hàng, API và các consumer có thể bị ảnh hưởng dù hợp đồng nghiệp vụ không cần đổi.

Ngoài ra, entity có thể chứa trường nội bộ như hạn mức tín dụng, trạng thái kiểm duyệt hoặc thông tin phục vụ vận hành. Trả trực tiếp entity có nguy cơ công khai dữ liệu không thuộc hợp đồng của API. Quan hệ lazy có thể gây truy vấn ngoài dự kiến, lỗi khi session đã đóng hoặc vòng tham chiếu khi serialize JSON.

## 3. Những dạng phụ thuộc phát sinh

### 3.1. Phụ thuộc vào schema và tên trường

Nếu consumer đọc trực tiếp `customer.email`, nó phụ thuộc vào cách entity biểu diễn email. Khi mô hình đổi thành `ContactInfo`, mọi consumer có thể phải cập nhật. Nếu consumer truy vấn trực tiếp bảng hoặc cột của thành phần khác, phụ thuộc còn lan sang schema cơ sở dữ liệu.

### 3.2. Phụ thuộc vào ORM và vòng đời entity

Entity có thể mang annotation, proxy, collection lazy, trạng thái managed/detached và quy tắc cascade. Consumer không hiểu vòng đời ORM có thể vô tình kích hoạt truy vấn, cập nhật dữ liệu hoặc gặp lỗi ngoài dự kiến.

### 3.3. Phụ thuộc vào quan hệ và cấu trúc đồ thị đối tượng

Một quan hệ mới hoặc thay đổi cardinality có thể làm cấu trúc object graph thay đổi. Nếu entity được serialize trực tiếp, thay đổi quan hệ có thể làm JSON thay đổi, tạo vòng lặp hoặc tải một lượng dữ liệu lớn hơn cần thiết.

### 3.4. Phụ thuộc vào trường kỹ thuật

Các trường như `version`, `deletedAt`, `tenantId`, `rowStatus` hoặc khóa nội bộ có thể cần cho persistence nhưng không nên tự động trở thành một phần của API hay event. Consumer dựa vào những trường này sẽ bị ảnh hưởng khi cơ chế lưu trữ thay đổi.

### 3.5. Phụ thuộc vào vòng đời phát hành

Khi entity nằm trong một thư viện dùng chung, nhiều module có thể phải nâng phiên bản cùng nhau. Một migration schema hoặc thay đổi mapping có thể biến thành công việc phối hợp phát hành, ngay cả khi các module chỉ cần một vài giá trị nghiệp vụ.

## 4. Phân biệt persistence model với contract model

Hai mô hình phục vụ hai mục đích khác nhau:

| Khía cạnh | Persistence entity | Contract/DTO |
|---|---|---|
| Mục đích | Lưu và tải trạng thái | Trao đổi dữ liệu qua một ranh giới |
| Cấu trúc | Phản ánh schema và mapping | Phản ánh nhu cầu của consumer |
| Vòng đời | Có thể gắn với session, transaction và ORM | Thường độc lập với session và persistence context |
| Trường dữ liệu | Có thể chứa trường kỹ thuật hoặc quan hệ nội bộ | Chỉ chứa dữ liệu được phép và cần thiết cho hợp đồng |
| Thay đổi | Có thể thay đổi theo schema hoặc công nghệ lưu trữ | Chỉ thay đổi khi nhu cầu hoặc cam kết với consumer thay đổi |
| Quyền sở hữu | Thành phần sở hữu dữ liệu | Thành phần công bố hợp đồng và consumer của hợp đồng |

Không cần tạo DTO cho mọi lớp hoặc sao chép toàn bộ entity sang một kiểu khác. DTO có ích khi tạo ranh giới thực sự: API công khai, giao tiếp giữa module, sự kiện tích hợp hoặc một use case có nhu cầu dữ liệu khác với mô hình lưu trữ.

## 5. Ví dụ: chuyển entity thành DTO tại ranh giới API

Thay vì trả `CustomerEntity`, API có thể công bố một kiểu chỉ chứa thông tin được phép hiển thị:

```java
record CustomerSummary(
    String customerNumber,
    String displayName,
    String email
) {}
```

Controller hoặc application service chuyển đổi entity sang DTO:

```java
class CustomerQueryService {
    private final CustomerRepository customers;

    CustomerQueryService(CustomerRepository customers) {
        this.customers = customers;
    }

    CustomerSummary getSummary(long id) {
        CustomerEntity customer = customers.findById(id)
            .orElseThrow(CustomerNotFoundException::new);

        return new CustomerSummary(
            customer.getCustomerNumber(),
            customer.getFullName(),
            customer.getEmail()
        );
    }
}
```

API trả về `CustomerSummary`, không trả entity ORM. Nếu schema thay đổi, repository và mapping có thể được cập nhật trong thành phần sở hữu dữ liệu. Consumer tiếp tục nhận hợp đồng đã công bố.

DTO cũng giúp kiểm soát dữ liệu được phép công khai. `creditLimit`, quan hệ `orders` hoặc trường kỹ thuật không xuất hiện nếu consumer không cần chúng. Với từng API, hãy chọn đúng tập trường theo mục đích thay vì dùng một DTO khổng lồ cho mọi màn hình và use case.

## 6. Giữ repository và entity phía sau ranh giới sở hữu

Repository thường làm việc với entity lưu trữ và được sử dụng nội bộ trong thành phần sở hữu dữ liệu. Không nên yêu cầu consumer khác import repository hoặc gọi trực tiếp ORM.

Ví dụ, một cổng truy vấn nghiệp vụ có thể trả về DTO:

```java
interface CustomerDirectory {
    CustomerSummary findSummary(String customerNumber);
}
```

Implementation nội bộ có thể dùng repository và entity:

```java
class JpaCustomerDirectory implements CustomerDirectory {
    private final CustomerRepository repository;

    JpaCustomerDirectory(CustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public CustomerSummary findSummary(String customerNumber) {
        CustomerEntity entity = repository
            .findByCustomerNumber(customerNumber)
            .orElseThrow(CustomerNotFoundException::new);

        return new CustomerSummary(
            entity.getCustomerNumber(),
            entity.getFullName(),
            entity.getEmail()
        );
    }
}
```

Consumer phụ thuộc vào `CustomerDirectory`, không phụ thuộc vào `CustomerRepository`, `CustomerEntity` hoặc JPA. Đây là một ranh giới rõ ràng để che giấu chi tiết lưu trữ.

## 7. Dùng Dependency Inversion và Dependency Injection

**Dependency Inversion** giúp module nghiệp vụ cấp cao phụ thuộc vào abstraction phản ánh nhu cầu của nó. Ví dụ, module thanh toán cần thông tin khách hàng để xác định người thanh toán; nó có thể phụ thuộc vào `CustomerDirectory` thay vì import entity và repository của module khách hàng.

**Dependency Injection** cung cấp implementation phù hợp, chẳng hạn `JpaCustomerDirectory` trong môi trường production hoặc fake trong kiểm thử. Constructor injection làm rõ dependency và cho phép thay implementation mà không đổi consumer.

Abstraction cần được thiết kế theo ngôn ngữ và nhu cầu của consumer. Nếu `CustomerDirectory` trả về `CustomerEntity`, hoặc yêu cầu consumer truyền `EntityManager`, abstraction vẫn làm lộ persistence. Chỉ đổi tên lớp không đủ để tạo ranh giới liên kết lỏng.

## 8. Entity, DTO và event không nên dùng chung chỉ vì cùng chứa dữ liệu

Một entity, DTO API và event có thể chứa một số trường giống nhau nhưng có vòng đời và cam kết khác nhau:

| Kiểu dữ liệu | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| Entity | Làm thế nào lưu và duy trì trạng thái? | `CustomerEntity` ánh xạ bảng `customers` |
| DTO truy vấn | Consumer cần xem thông tin nào? | `CustomerSummary` cho màn hình hồ sơ |
| Command | Consumer yêu cầu hệ thống thực hiện điều gì? | `UpdateCustomerEmail` |
| Event | Điều gì đã xảy ra và consumer cần biết gì? | `CustomerEmailChanged` |

Không nên phát tán entity làm event. Event là hợp đồng tích hợp có thể được nhiều consumer lưu trữ hoặc xử lý sau này. Nếu event phản ánh trực tiếp tên cột, quan hệ ORM hoặc trạng thái nội bộ, schema lưu trữ sẽ trở thành cam kết lâu dài với các consumer.

Ví dụ, event `CustomerEmailChanged` có thể chứa `customerNumber`, `newEmail` và `occurredAt`. Nó không cần chứa toàn bộ `CustomerEntity`, danh sách đơn hàng hoặc trường `@Version` nếu consumer không cần.

## 9. Thay đổi schema mà không buộc consumer thay đổi cùng lúc

Khi mô hình lưu trữ cần thay đổi, giữ migration trong thành phần sở hữu dữ liệu và duy trì hợp đồng bên ngoài theo giai đoạn:

1. **Mở rộng schema:** thêm cột hoặc bảng mới, giữ cấu trúc cũ trong giai đoạn chuyển tiếp.
2. **Chuyển đổi nội bộ:** cập nhật repository và mapping để đọc/ghi cấu trúc mới; backfill dữ liệu khi cần.
3. **Giữ nguyên contract:** tiếp tục trả DTO hoặc event schema cũ trong khi persistence model đã thay đổi.
4. **Kiểm tra consumer:** xác nhận API, event và module sử dụng vẫn nhận đúng dữ liệu và ngữ nghĩa đã cam kết.
5. **Thu hẹp schema cũ:** chỉ xóa cột hoặc bảng cũ sau khi thành phần sở hữu dữ liệu xác minh không còn đường nội bộ nào cần dùng.

Nếu hợp đồng bên ngoài cũng cần thay đổi, hãy quản lý nó như một thay đổi API riêng: bổ sung trường tương thích, chuyển consumer, theo dõi việc ngừng sử dụng và chỉ loại bỏ trường cũ sau thời gian chuyển tiếp.

## 10. Khi nào có thể chia sẻ một kiểu dữ liệu?

Chia sẻ kiểu dữ liệu không phải lúc nào cũng sai. Một kiểu value object bất biến, có ý nghĩa nghiệp vụ ổn định và không mang annotation hoặc vòng đời ORM có thể được dùng chung khi các bên thực sự đồng thuận về cùng một khái niệm.

Ví dụ, `Money` hoặc `PostalCode` có thể là kiểu dùng chung nếu quy tắc biểu diễn và ngữ nghĩa được xác định rõ. Tuy nhiên, một entity persistence thường có thêm trách nhiệm mapping, quan hệ và vòng đời lưu trữ. Nó có nhiều lý do thay đổi hơn và không nên tự động trở thành hợp đồng chung.

Trước khi chia sẻ một kiểu, hãy hỏi:

- Kiểu này biểu diễn khái niệm nghiệp vụ ổn định hay chi tiết của một kho dữ liệu?
- Consumer có cần toàn bộ trường và hành vi của nó không?
- Kiểu có phụ thuộc vào ORM, schema, session hoặc proxy không?
- Những consumer khác nhau có cùng nhu cầu và cùng ý nghĩa với từng trường không?
- Thay đổi vì một consumer có làm ảnh hưởng các consumer còn lại không?

Nếu các bên chỉ cần một phần dữ liệu hoặc có vòng đời thay đổi khác nhau, hợp đồng riêng thường rõ ràng và ít ràng buộc hơn.

## 11. Kiểm thử để bảo vệ ranh giới dữ liệu

Kiểm thử cần xác nhận consumer phụ thuộc vào contract và implementation lưu trữ đáp ứng contract đó.

1. **Unit test cho mapping:** kiểm tra entity được chuyển thành DTO với đúng trường, định dạng và quy tắc loại bỏ dữ liệu nội bộ.
2. **Kiểm thử consumer bằng fake:** cung cấp fake `CustomerDirectory` để kiểm tra logic module thanh toán mà không cần JPA hoặc database.
3. **Kiểm thử hợp đồng provider:** xác minh `JpaCustomerDirectory` trả đúng dữ liệu, xử lý không tìm thấy và ánh xạ lỗi theo hợp đồng.
4. **Kiểm thử API serialization:** xác nhận response chỉ chứa trường công khai, không vô tình serialize quan hệ ORM hoặc trường nội bộ.
5. **Kiểm thử migration:** xác nhận schema mới vẫn cho ra cùng contract trong giai đoạn chuyển tiếp và dữ liệu được chuyển đổi chính xác.
6. **Kiểm thử event schema:** xác minh event có cấu trúc và ngữ nghĩa tương thích với consumer hiện tại.

Kiểm thử không nên phụ thuộc vào tên bảng hoặc annotation ORM nếu mục tiêu là xác minh hành vi consumer. Những chi tiết đó thuộc kiểm thử persistence adapter và migration.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Trả entity ORM trực tiếp từ REST controller | API bị gắn với schema, có nguy cơ lộ trường và tải quan hệ ngoài ý muốn | Dùng response DTO phù hợp với API |
| Đặt entity trong thư viện dùng chung cho nhiều module | Mọi module phụ thuộc cùng mapping và phiên bản | Giữ entity trong module sở hữu dữ liệu; công bố contract nhỏ |
| Dùng một DTO khổng lồ cho mọi consumer | Consumer phụ thuộc vào trường không liên quan và thay đổi của nhau | Thiết kế DTO theo mục đích hoặc use case |
| Dùng event chính là entity | Schema lưu trữ trở thành hợp đồng tích hợp lâu dài | Thiết kế event theo sự kiện nghiệp vụ và nhu cầu consumer |
| Để module khác truy vấn trực tiếp bảng nội bộ | Phụ thuộc schema và quyền sở hữu dữ liệu bị phân tán | Cung cấp API hoặc query port do chủ sở hữu quản lý |
| Tạo abstraction nhưng vẫn trả entity | Chi tiết persistence vẫn lọt qua ranh giới | Trả kiểu contract độc lập với ORM |

## 13. Quy trình rà soát một ranh giới

Khi phát hiện entity được dùng ở nhiều thành phần, hãy thực hiện theo trình tự:

1. **Tìm các consumer:** xác định module, API, event và tiến trình nào đang nhận hoặc import entity.
2. **Ghi lại mục đích sử dụng:** consumer thực sự cần trường, thao tác hoặc quan hệ nào?
3. **Xác định chủ sở hữu dữ liệu:** module nào chịu trách nhiệm cho schema, quy tắc và tính toàn vẹn của dữ liệu?
4. **Thiết kế contract theo nhu cầu:** chọn DTO, command, query hoặc event riêng với trường và ngữ nghĩa vừa đủ.
5. **Đặt mapping tại ranh giới:** chuyển đổi entity sang contract trong application service, adapter hoặc mapper thuộc thành phần sở hữu.
6. **Chuyển consumer:** cập nhật từng consumer sang contract và xác minh không còn phụ thuộc ORM hoặc schema nội bộ.
7. **Kiểm thử tương thích:** chạy contract test và kiểm thử migration trước khi loại bỏ cách truy cập cũ.

Không xóa entity hoặc trường chỉ vì không thấy tham chiếu trong một module. Có thể có consumer bên ngoài repository hoặc truy vấn trực tiếp ở hệ thống báo cáo. Cần xác minh phạm vi sử dụng và kế hoạch chuyển đổi trước khi thay đổi contract đã phát hành.

## 14. Checklist tự đánh giá

- Entity lưu trữ có đang được trả trực tiếp qua API hoặc event không?
- Consumer có import annotation, repository, proxy hoặc kiểu ORM của thành phần khác không?
- Consumer có phụ thuộc tên bảng, cột hoặc quan hệ nội bộ không?
- Mỗi consumer có nhận đúng những trường cần thiết cho use case không?
- DTO, command và event có ngữ nghĩa riêng, ổn định và được tài liệu hóa không?
- Mapping có nằm tại ranh giới do thành phần sở hữu dữ liệu kiểm soát không?
- Có thể đổi schema hoặc ORM mà không sửa consumer không?
- Contract test, serialization test và migration test có bảo vệ ranh giới không?

Nếu một thay đổi persistence khiến nhiều consumer phải sửa dù nghiệp vụ không đổi, hãy xem entity đang bị dùng làm hợp đồng ở đâu và chuyển phụ thuộc đó về một contract phù hợp.

## Kết luận

Entity lưu trữ nên phục vụ việc lưu và duy trì dữ liệu trong ranh giới của thành phần sở hữu nó. Khi entity trở thành kiểu chung cho API, module và event, schema, annotation ORM và vòng đời persistence sẽ ràng buộc nhiều consumer. Dùng DTO, command, query và event theo nhu cầu, chuyển đổi dữ liệu tại adapter hoặc application boundary, áp dụng Dependency Inversion và Dependency Injection, rồi kiểm thử hợp đồng cùng migration. Nhờ đó, mô hình lưu trữ có thể thay đổi mà các thành phần cộng tác vẫn dựa trên hợp đồng ổn định.
