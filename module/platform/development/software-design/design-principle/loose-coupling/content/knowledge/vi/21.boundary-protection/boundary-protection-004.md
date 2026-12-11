# Ngăn truy cập lớp và kiểu dữ liệu nội bộ

**Chương:** Bảo vệ ranh giới  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Một module có thể có nhiều lớp phục vụ triển khai: repository adapter, mapper, entity lưu trữ, helper, client của nhà cung cấp và các kiểu dữ liệu trung gian. Caller chỉ cần một số khả năng ổn định để cộng tác với module. Nếu tất cả lớp đều được khai báo `public`, mọi package đều có thể import và sử dụng chúng; theo thời gian, chi tiết nội bộ trở thành phụ thuộc của code bên ngoài. Khi đổi tên lớp, thay cấu trúc dữ liệu hoặc thay thư viện, thay đổi có thể lan qua nhiều module.

**Bảo vệ ranh giới** là chủ động giới hạn những lớp, phương thức và kiểu dữ liệu mà bên ngoài được phép truy cập. Java cung cấp access modifier (`private`, package-private, `protected`, `public`) và Java Platform Module System (JPMS) có thể giới hạn package được export giữa các module. Ở cấp kiến trúc, package rules và architecture tests giúp ngăn các module phụ thuộc vào implementation nội bộ.

Mục tiêu không phải là giấu mọi thứ bằng mọi giá. Một ranh giới tốt công bố đúng hợp đồng mà caller cần, giữ kiểu dữ liệu nội bộ trong phạm vi sở hữu và làm rõ điểm mở rộng có chủ đích. Bài học này tập trung vào cách ngăn truy cập lớp và kiểu dữ liệu nội bộ trong ứng dụng Java/Spring, cách thiết kế public API, sử dụng package/module visibility, tránh rò rỉ qua chữ ký phương thức và kiểm tra ranh giới bằng công cụ tự động.

## 1. Vì sao cần giới hạn truy cập lớp nội bộ?

Giả sử module khách hàng có cấu trúc:

```text
customer/
  api/
    CustomerController.java
    CustomerResponse.java
  application/
    CustomerService.java
    CustomerMapper.java
  domain/
    Customer.java
    CustomerPolicy.java
  persistence/
    CustomerJpaEntity.java
    SpringDataCustomerRepository.java
    CustomerRepositoryAdapter.java
```

Nếu mọi lớp đều `public`, module đơn hàng có thể import `CustomerJpaEntity` để đọc trực tiếp dữ liệu, module báo cáo có thể gọi `CustomerMapper`, còn controller khác có thể dùng `CustomerPolicy` nội bộ. Các caller bắt đầu dựa vào cấu trúc mà module khách hàng chưa từng định nghĩa là hợp đồng.

Hậu quả thường xuất hiện khi module muốn thay đổi:

- đổi JPA entity hoặc quan hệ ORM làm các module khác phải sửa;
- thay mapper hoặc helper làm code bên ngoài không biên dịch;
- caller bỏ qua use case và truy cập repository adapter trực tiếp;
- các module tạo nhiều đường truy cập tới cùng dữ liệu, làm quy tắc nghiệp vụ khó kiểm soát;
- test và mock bắt đầu phụ thuộc vào lớp triển khai thay vì hành vi công khai;
- không thể xác định rõ nhóm nào sở hữu một kiểu dữ liệu hoặc chịu trách nhiệm duy trì tương thích.

Nếu chỉ công bố `CustomerQuery` và `CustomerRegistration` như các điểm truy cập ổn định, module có thể tự tổ chức lại các lớp persistence, mapping và domain service mà caller không phải biết.

## 2. Access modifier trong Java và phạm vi truy cập

Java có bốn mức truy cập thường dùng. Với thành viên class, chúng xác định nơi code khác có thể tham chiếu tới thành viên đó. Với top-level class, chỉ có `public` hoặc package-private; không thể khai báo top-level class là `private` hay `protected`.

| Modifier | Cùng class | Cùng package | Subclass ở package khác | Class bất kỳ ở package khác |
|---|---:|---:|---:|---:|
| `private` | Có | Không | Không trực tiếp | Không |
| package-private (không ghi modifier) | Có | Có | Không nếu khác package | Không |
| `protected` | Có | Có | Có theo quy tắc truy cập qua subclass | Không |
| `public` | Có | Có | Có | Có, nếu kiểu chứa nó cũng truy cập được |

`protected` có quy tắc chi tiết hơn bảng tóm tắt: subclass ở package khác chỉ được truy cập thành viên protected theo ngữ cảnh subclass và quy tắc kiểu tham chiếu của Java. Không nên dùng `protected` như một cách công bố API rộng cho mọi caller.

### 2.1. Dùng `private` cho chi tiết bên trong một lớp

Field và helper chỉ phục vụ implementation nên thường là `private`:

```java
public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    public Money(BigDecimal amount, Currency currency) {
        this.amount = requireValidAmount(amount);
        this.currency = Objects.requireNonNull(currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }

    private static BigDecimal requireValidAmount(BigDecimal value) {
        if (value == null || value.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        return value;
    }
}
```

Caller có thể tạo và đọc `Money` qua constructor cùng accessor công khai, nhưng không thể thay đổi trực tiếp field hoặc gọi helper kiểm tra nội bộ. Class kiểm soát invariant của chính nó.

### 2.2. Dùng package-private cho lớp chỉ phục vụ một package

Nếu một implementation chỉ được dùng trong package, không cần công bố nó:

```java
package com.example.customer.application;

final class CustomerMapper {
    CustomerResponse toResponse(Customer customer) {
        return new CustomerResponse(customer.id(), customer.name());
    }
}
```

`CustomerMapper` không có modifier truy cập nên chỉ code trong package `com.example.customer.application` mới có thể tham chiếu trực tiếp. Caller ở package khác phải đi qua API được công bố.

Package-private phù hợp với helper, mapper hoặc implementation nhỏ có vòng đời nằm trong một package. Nó không tạo ranh giới bảo mật mạnh và cũng không ngăn mọi truy cập phản chiếu. Khi module có nhiều package hoặc cần ranh giới giữa các module độc lập, cần cân nhắc JPMS và architecture rules.

### 2.3. Dùng `protected` khi thực sự thiết kế điểm mở rộng kế thừa

`protected` cho phép subclass truy cập thành viên, vì vậy nó tạo một cam kết cho các lớp kế thừa. Nếu không chủ định hỗ trợ extension qua inheritance, hãy ưu tiên `private` hoặc package-private. Một phương thức `protected` được nhiều subclass sử dụng có thể trở thành API khó thay đổi, ngay cả khi không có caller bên ngoài package.

### 2.4. Chỉ dùng `public` cho hợp đồng cần công bố

Một class hoặc method `public` nên có mục đích sử dụng rõ ràng. Trước khi mở rộng visibility, hãy hỏi:

- Caller nào cần dùng nó?
- Họ cần khả năng nào, và có thể dùng qua một interface/facade khác không?
- Kiểu dữ liệu trong chữ ký có ổn định và thuộc quyền sở hữu của module không?
- Nếu thay implementation, caller có cần sửa không?

Nếu không có consumer hợp lệ, giữ visibility hẹp hơn giúp giảm bề mặt thay đổi.

## 3. Public class không đồng nghĩa mọi kiểu của nó đều là API tốt

Một class có thể khai báo `public` nhưng vẫn làm rò rỉ kiểu nội bộ qua chữ ký phương thức. Caller phụ thuộc vào mọi kiểu xuất hiện trong hợp đồng: tham số, giá trị trả về, generic type, superclass, interface, annotation và exception.

Ví dụ:

```java
public class CustomerService {
    public CustomerJpaEntity find(UUID id) {
        // implementation truy vấn persistence
    }

    public Page<CustomerJpaEntity> search(Pageable pageable) {
        // implementation dùng Spring Data
    }
}
```

Dù `CustomerService` là điểm vào duy nhất, caller vẫn phụ thuộc vào `CustomerJpaEntity`, `Page` và `Pageable`. Thay ORM hoặc cách phân trang có thể làm caller phải sửa.

Hợp đồng nên công bố kiểu thuộc về module:

```java
public record CustomerView(UUID id, String displayName) {}

public record CustomerPageRequest(int page, int size) {}

public record CustomerPage(
    List<CustomerView> items,
    int page,
    int size,
    long totalItems
) {}

public interface CustomerQuery {
    Optional<CustomerView> findById(UUID id);
    CustomerPage search(CustomerPageRequest request);
}
```

Implementation có thể dùng Spring Data bên trong:

```java
final class CustomerQueryService implements CustomerQuery {
    private final SpringDataCustomerRepository repository;

    CustomerQueryService(SpringDataCustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<CustomerView> findById(UUID id) {
        return repository.findById(id).map(entity ->
            new CustomerView(entity.getId(), entity.getName())
        );
    }

    @Override
    public CustomerPage search(CustomerPageRequest request) {
        var pageable = PageRequest.of(request.page(), request.size());
        var result = repository.findAll(pageable);
        var items = result.getContent().stream()
            .map(entity -> new CustomerView(entity.getId(), entity.getName()))
            .toList();
        return new CustomerPage(
            items, result.getNumber(), result.getSize(), result.getTotalElements()
        );
    }
}
```

Caller chỉ biết `CustomerQuery`, `CustomerView` và `CustomerPage`. JPA entity, Spring Data repository và `Pageable` nằm trong implementation. Ví dụ đã lược bớt xử lý validation, sort allowlist và lỗi; các quy tắc đó cần được công bố theo nhu cầu thực tế.

## 4. Những vị trí thường vô tình làm lộ kiểu nội bộ

Rà soát một public API không chỉ dừng ở kiểu trả về trực tiếp. Các kiểu nội bộ có thể rò qua nhiều vị trí.

| Vị trí | Dấu hiệu rò rỉ | Cách bảo vệ |
|---|---|---|
| Tham số method | Nhận `HttpServletRequest`, `EntityManager`, SDK request | Nhận kiểu ứng dụng hoặc DTO thuộc boundary |
| Giá trị trả về | Trả JPA entity, ORM proxy hoặc SDK response | Trả result/DTO công khai |
| Generic type | `List<InternalEntity>`, `Page<ProviderObject>` | Dùng collection chứa kiểu public ổn định |
| Exception | Ném `SQLException`, `SdkException` qua port | Map sang error contract của module |
| Superclass/interface | Public class kế thừa lớp framework hoặc implement SPI không cần thiết | Công bố interface do module sở hữu |
| Field/constructor | Public constructor yêu cầu implementation cụ thể | Dùng factory hoặc constructor nhận port |
| Annotation | Domain/API model mang annotation ORM/serialization không cần thiết | Đặt annotation ở adapter model |
| Callback/functional type | Công bố callback chứa kiểu nội bộ hoặc SDK | Định nghĩa callback/result theo hợp đồng ứng dụng |
| Event/schema | Phát object nội bộ hoặc database row | Tạo event contract riêng, version hóa |

Một kiểu nội bộ có thể không xuất hiện trong JSON nhưng vẫn rò qua compile-time API. Ngược lại, một class package-private vẫn có thể bị lộ dữ liệu nếu controller serialize nó thông qua reflection hoặc adapter tạo JSON không kiểm soát. Cần bảo vệ cả khả năng truy cập mã nguồn lẫn dữ liệu được công bố lúc chạy.

## 5. Tổ chức package và module theo ranh giới

Java package giúp gom các lớp có trách nhiệm liên quan và cung cấp package-private visibility. Tuy nhiên, tên package như `internal`, `impl` hoặc `private` tự nó không ngăn code khác import một class `public` trên classpath.

### 5.1. Giữ implementation trong package sở hữu

Ví dụ một module có thể tổ chức:

```text
com.example.customer
  api/
    CustomerQuery.java
    CustomerView.java
    CustomerRegistration.java
  application/
    CustomerQueryService.java
    CustomerRegistrationService.java
    CustomerMapper.java
  domain/
    Customer.java
    CustomerPolicy.java
  persistence/
    CustomerJpaEntity.java
    SpringDataCustomerRepository.java
    CustomerRepositoryAdapter.java
```

Các lớp chỉ dùng nội bộ trong một package nên là package-private khi khả thi. Nếu framework persistence yêu cầu entity có visibility hoặc constructor nhất định, hãy tuân theo yêu cầu đó nhưng vẫn giữ package persistence không được export qua module boundary. Visibility của entity và khả năng module khác truy cập entity là hai vấn đề khác nhau.

### 5.2. Không dùng package như ranh giới giả

Nếu `com.example.customer.persistence.CustomerJpaEntity` là `public` và ứng dụng chạy trên classpath thông thường, module khác có thể import nó. Tên folder `internal` không làm thay đổi quyền truy cập của compiler.

Muốn enforce ranh giới ở mức compile time giữa các module Java độc lập, có thể dùng JPMS hoặc chia artifact/module build riêng. Nếu chưa dùng JPMS, architecture tests và module dependency rules là lớp bảo vệ bổ sung.

### 5.3. Chỉ công bố package cần thiết

Một module có thể chứa nhiều package nội bộ, nhưng chỉ một số package được xem là API. Hãy tránh export toàn bộ package chỉ để tiện truy cập một implementation. Nếu caller cần một khả năng, tạo public facade hoặc port trong package API thay vì mở cả package persistence.

## 6. Dùng Java Platform Module System để kiểm soát package export

JPMS (từ Java 9) cho phép một named module khai báo package nào được module khác truy cập qua `exports`. Public class nằm trong package không được export sẽ không trở thành API compile-time cho module khác chỉ vì modifier là `public`.

Ví dụ `module-info.java`:

```java
module com.example.customer {
    exports com.example.customer.api;

    requires java.sql;
    requires spring.context;
    requires spring.data.jpa;

    opens com.example.customer.persistence to org.hibernate.orm.core;
}
```

Trong ví dụ, module công bố package `com.example.customer.api`. Package `application`, `domain` và `persistence` không được export, nên code thuộc module khác không thể compile-time import các public class trong những package đó qua JPMS.

`opens` có mục đích khác `exports`:

- `exports` cho phép module khác truy cập public type và public member của package theo quy tắc JPMS;
- `opens` cho phép truy cập phản chiếu sâu vào package, thường cần cho framework như ORM hoặc serializer.

`opens` không biến package thành public API compile-time. Nếu framework cần reflection để tạo entity hoặc đọc field, có thể mở package có giới hạn cho module framework tương ứng thay vì mở toàn bộ module.

### 6.1. Qualified exports

Khi một package chỉ cần công bố cho một module được chỉ định, có thể dùng qualified export:

```java
exports com.example.customer.spi to com.example.reporting;
```

Đây là cách giới hạn consumer cụ thể trong hệ thống dùng JPMS. Tuy nhiên, nó tạo quan hệ phụ thuộc có chủ đích với module được nêu; nếu số consumer tăng hoặc thay đổi thường xuyên, hãy xem xét một API chung thay vì danh sách export ngày càng dài.

### 6.2. Cẩn trọng với `requires transitive`

`requires transitive` làm cho dependency của module được đọc gián tiếp bởi các module phụ thuộc. Nó có ích khi kiểu của dependency thực sự xuất hiện trong API công khai và consumer cần đọc kiểu đó. Nhưng nếu dùng chỉ để chữa lỗi compile do vô tình để kiểu thư viện lọt vào public signature, nó có thể khuếch đại dependency leakage.

Trước khi khai báo `requires transitive`, hãy xem kiểu của dependency có thực sự thuộc hợp đồng cần công bố hay nên được chuyển đổi thành kiểu do module sở hữu.

### 6.3. JPMS không thay thế bảo mật ứng dụng

Module access control kiểm soát khả năng truy cập lớp ở cấp Java runtime/compiler. Nó không thay thế authentication, authorization hoặc kiểm soát dữ liệu trả về. Một API `public` vẫn phải kiểm tra quyền caller; một package không export không phải là cơ chế bảo vệ dữ liệu khỏi người có quyền vận hành tiến trình hoặc truy cập bộ nhớ.

## 7. Áp dụng ranh giới trong ứng dụng Spring

Spring DI giúp nối implementation với abstraction, nhưng nếu mọi lớp đều được công bố và inject trực tiếp, module vẫn có thể bị rò chi tiết.

### 7.1. Inject port thay vì implementation cụ thể

Application service nên phụ thuộc vào interface theo nhu cầu:

```java
public interface CustomerRepository {
    Optional<Customer> findById(UUID id);
    Customer save(Customer customer);
}
```

Implementation có thể là lớp package-private trong persistence package:

```java
@Repository
class JpaCustomerRepositoryAdapter implements CustomerRepository {
    private final SpringDataCustomerRepository repository;

    JpaCustomerRepositoryAdapter(SpringDataCustomerRepository repository) {
        this.repository = repository;
    }

    // mapping và thao tác persistence nằm tại đây
}
```

Spring có thể tạo bean từ component được scan trong cấu hình phù hợp, dù implementation không được công bố như một API Java cho module khác. Caller inject `CustomerRepository`, không inject `JpaCustomerRepositoryAdapter`.

### 7.2. Công bố bean theo interface khi đó là hợp đồng của module

Trong configuration, có thể khai báo bean theo kiểu abstraction:

```java
@Configuration
class CustomerPersistenceConfiguration {
    @Bean
    CustomerRepository customerRepository(
        SpringDataCustomerRepository springDataRepository
    ) {
        return new JpaCustomerRepositoryAdapter(springDataRepository);
    }
}
```

Configuration là composition point: nó biết implementation cụ thể để tạo object, sau đó công bố port cho phần còn lại. Không cần để các caller biết lớp `JpaCustomerRepositoryAdapter`.

Trong một ứng dụng Spring đơn module, component scan và DI không tự động tạo module boundary compile-time. Một class `public` vẫn có thể bị import trực tiếp bởi code khác. Kết hợp package visibility, JPMS/module build hoặc architecture test nếu cần enforce chặt hơn.

### 7.3. Không để framework type lọt vào domain API

Controller có thể dùng `ResponseEntity`, `Pageable`, `MultipartFile` hoặc `HttpServletRequest` ở web adapter. Application/domain layer nên nhận kiểu ứng dụng nếu cần hoạt động độc lập với Spring Web. Tương tự, JPA entity và `JpaRepository` nên được giữ trong persistence adapter.

## 8. Dùng facade và API hẹp để giới hạn khả năng truy cập

Một module không cần công bố tất cả use case và entity. Có thể cung cấp facade với các thao tác cần thiết:

```java
public interface CustomerRegistration {
    RegisteredCustomer register(RegisterCustomerRequest request);
}

public record RegisterCustomerRequest(String name, String email) {}

public record RegisteredCustomer(UUID id, String displayName) {}
```

Các caller chỉ có thể đăng ký khách hàng qua hợp đồng này. Những thao tác nội bộ như `rebuildSearchIndex()`, `loadJpaEntity()` hoặc `resetRiskScore()` không nên xuất hiện trong facade nếu caller không được phép sử dụng.

API hẹp có các lợi ích:

- giới hạn số hành vi mà caller có thể phụ thuộc;
- giảm nguy cơ bỏ qua quy tắc nghiệp vụ;
- dễ tài liệu hóa, version hóa và kiểm thử;
- cho phép module thay đổi helper, mapper và persistence implementation;
- xác định rõ quyền sở hữu khi cần thay đổi hợp đồng.

Tuy vậy, không nên tạo một facade tổng quát chứa hàng chục thao tác không liên quan. Chia API theo capability hoặc use case để caller chỉ nhận đúng quyền truy cập cần thiết.

## 9. Phân biệt access control với encapsulation dữ liệu

Ngăn code khác import một class là một phần của encapsulation, nhưng dữ liệu có thể bị lộ qua các con đường khác:

- serializer tự động đọc getter;
- log ghi toàn bộ object;
- debugger hoặc reflection truy cập field;
- `toString()` in thông tin nhạy cảm;
- exception chứa payload hoặc cấu hình;
- DTO trả về có field nội bộ;
- event công bố toàn bộ entity.

Ví dụ, `CustomerJpaEntity` có thể không được export qua JPMS nhưng một controller vẫn có thể serialize entity thành JSON nếu controller nằm trong module và gọi repository nội bộ. Vì vậy, cần kiểm soát cả quyền truy cập code lẫn dữ liệu đi qua ranh giới runtime.

### 9.1. Công bố dữ liệu theo allowlist

Response DTO nên liệt kê rõ các trường caller được phép nhận:

```java
public record CustomerProfileResponse(
    UUID id,
    String displayName,
    String contactEmail
) {}
```

Không trả entity hoặc dùng mapper tự động sao chép mọi field mà không kiểm soát. Thêm field nội bộ vào entity không được làm thay đổi JSON response.

### 9.2. Không dựa vào visibility để kiểm soát quyền nghiệp vụ

`private` không thay thế authorization. Một method `public` có thể hoàn toàn an toàn nếu nó kiểm tra quyền và chỉ công bố dữ liệu phù hợp; một method package-private vẫn có thể thực hiện thao tác nguy hiểm nếu được gọi từ code cùng package mà không có kiểm soát. Quyền truy cập lớp là quyết định cấu trúc; quyền nghiệp vụ là quyết định bảo mật và phải được kiểm tra riêng.

## 10. Kiểm tra và ngăn dependency vào lớp nội bộ

Quy ước đặt tên và code review có ích nhưng không đủ khi codebase lớn. Có thể dùng architecture tests để tự động kiểm tra package dependency.

### 10.1. ArchUnit cấm module khác phụ thuộc persistence package

Ví dụ:

```java
@AnalyzeClasses(packages = "com.example")
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule customer_persistence_is_internal =
        noClasses()
            .that().resideOutsideOfPackage("com.example.customer.persistence..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.customer.persistence..");

    @ArchTest
    static final ArchRule customer_domain_has_no_spring_dependency =
        noClasses()
            .that().resideInAPackage("com.example.customer.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework..", "jakarta.persistence..");
}
```

Rule thứ nhất ngăn code ngoài persistence package import các lớp persistence. Rule thứ hai giữ domain độc lập với Spring và JPA. Cần bổ sung dependency ArchUnit, import static và điều chỉnh package theo dự án. Nếu domain và JPA entity được cố ý dùng chung trong một ứng dụng đơn giản, rule thứ hai cần được thu hẹp hoặc thay bằng quy tắc phù hợp với kiến trúc đã chọn.

### 10.2. Kiểm tra chữ ký public API

Ngoài package dependency, có thể kiểm tra public signature của module API để phát hiện kiểu thuộc package nội bộ hoặc dependency bên ngoài xuất hiện trong:

- tham số và return type;
- generic arguments;
- superclass và implemented interfaces;
- exception được khai báo hoặc công bố;
- annotation cần thiết cho caller.

Với thư viện được phát hành cho consumer bên ngoài, công cụ kiểm tra API compatibility có thể lưu snapshot public API và cảnh báo khi một thay đổi làm API mở rộng hoặc phá vỡ ngoài chủ đích.

### 10.3. Kiểm tra module graph

Với dự án JPMS, build cần xác nhận module chỉ export package đã chọn và không có `requires transitive` ngoài ý muốn. Một thay đổi thêm package vào `exports` nên được review như một thay đổi API, không phải chỉnh sửa cấu hình vô hại.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đặt mọi class thành `public` cho tiện | Bề mặt API rộng và khó thay đổi | Dùng visibility hẹp nhất đáp ứng consumer |
| Đặt tên package là `internal` rồi cho rằng đã được bảo vệ | Class public vẫn import được trên classpath | Dùng JPMS, module rules hoặc architecture test |
| Public service trả JPA entity | Caller phụ thuộc schema và ORM | Trả DTO/result do module sở hữu |
| Interface công khai nhưng chữ ký dùng SDK type | Dependency vẫn rò qua port | Định nghĩa kiểu trung lập theo nhu cầu ứng dụng |
| Dùng `protected` cho mọi helper | Subclass bên ngoài có thể phụ thuộc vào chi tiết | Chỉ mở protected extension point có chủ đích |
| Export cả package persistence để framework hoạt động | Caller có thể truy cập implementation | Phân biệt `exports` với `opens`, chỉ mở reflection cần thiết |
| Dùng reflection để truy cập lớp nội bộ | Vượt qua ranh giới đã thiết kế và tăng coupling | Dùng public contract hoặc extension point được công bố |
| Coi package-private là cơ chế bảo mật dữ liệu | Dữ liệu vẫn có thể bị serialize/log ở runtime | Kiểm soát DTO, serialization, authorization và logging |
| Tạo một facade quá rộng | Facade trở thành điểm phụ thuộc chung | Chia theo capability và caller |

## 12. Quy trình bảo vệ lớp và kiểu dữ liệu nội bộ

Khi thiết kế module mới hoặc thu hẹp một module đang bị truy cập trực tiếp, thực hiện:

1. **Liệt kê consumer.** Xác định module nào đang import class hoặc kiểu dữ liệu của module được bảo vệ.
2. **Phân loại lớp.** Đánh dấu API công khai, domain model, implementation, mapper, persistence model và helper.
3. **Chọn visibility tối thiểu.** Dùng `private` cho chi tiết trong class, package-private cho implementation cùng package, `protected` cho extension point có chủ đích và `public` cho API thực sự cần.
4. **Thiết kế chữ ký ổn định.** Không để entity, SDK, framework type hoặc exception nội bộ lọt vào public contract.
5. **Tách package và module.** Giữ implementation trong package sở hữu; cân nhắc JPMS hoặc module build riêng khi cần enforce compile-time.
6. **Công bố API hẹp.** Dùng port, facade và DTO theo capability mà consumer cần.
7. **Cấu hình framework ở adapter.** Dùng Spring DI để nối implementation, chỉ mở reflection package cần thiết cho framework.
8. **Bảo vệ dữ liệu lúc chạy.** Kiểm soát serialization, logging, event payload và authorization độc lập với access modifier.
9. **Tự động hóa kiến trúc.** Thêm ArchUnit/module/API compatibility tests để ngăn dependency nội bộ xuất hiện trở lại.
10. **Di chuyển consumer có kiểm soát.** Thay các import nội bộ bằng public contract, theo dõi consumer rồi mới thu hẹp hoặc xóa API cũ.

Trong review, hãy hỏi: *Caller có thật sự cần truy cập lớp này không? Kiểu nào trong chữ ký sẽ buộc caller thay đổi nếu implementation đổi? Package này đang được export vì consumer hay chỉ vì một framework cần reflection?* Những câu hỏi đó giúp phân biệt API có chủ đích với chi tiết vô tình bị công bố.

## 13. Kết luận

Giới hạn truy cập lớp và kiểu dữ liệu nội bộ giúp module giữ quyền kiểm soát implementation và giảm số phụ thuộc mà caller có thể tạo ra. Java access modifier giới hạn phạm vi trong class/package; JPMS kiểm soát package được export giữa named module; facade, port và DTO tạo hợp đồng hẹp; architecture tests phát hiện vi phạm khi codebase phát triển.

Hãy công bố đúng các khả năng caller cần, giữ entity, mapper, repository adapter và kiểu SDK trong ranh giới sở hữu, đồng thời kiểm tra cả chữ ký API lẫn dữ liệu được serialize lúc chạy. Access control không thay thế authorization, và package naming không tự tạo module boundary. Khi visibility, module graph và hợp đồng được thiết kế có chủ đích, implementation có thể thay đổi mà ít kéo theo sửa đổi ở các consumer.
