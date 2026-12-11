# Kiểm tra hướng phụ thuộc giữa nghiệp vụ và hạ tầng

Một ứng dụng thường có hai nhóm thành phần với lý do thay đổi khác nhau. **Nghiệp vụ** mô tả chính sách, quy tắc và use case mà sản phẩm cần thực hiện. **Hạ tầng** kết nối nghiệp vụ với database, message broker, HTTP API, filesystem, framework hoặc nhà cung cấp bên ngoài. Nếu mã nghiệp vụ phụ thuộc trực tiếp vào chi tiết hạ tầng, một thay đổi về database, framework hoặc SDK có thể buộc quy tắc nghiệp vụ phải sửa và kiểm thử lại.

Hướng phụ thuộc là quan hệ giữa các module ở mức mã nguồn và build: module nào cần biết kiểu, package hoặc artifact của module nào để biên dịch và hoạt động. Thiết kế liên kết lỏng thường đặt hợp đồng cộng tác ở phía trong, gần chính sách sử dụng nó; adapter hạ tầng triển khai hợp đồng đó. Composition root ở rìa ứng dụng có thể biết cả hai phía để lắp ráp chúng.

Kiểm tra hướng phụ thuộc giúp phát hiện các đường import sai chiều, vòng phụ thuộc, kiểu hạ tầng bị rò vào chữ ký nghiệp vụ và cấu hình build làm lộ implementation. Người học cần phân biệt hướng phụ thuộc mã nguồn với hướng gọi lúc chạy, nhận diện port/adapter, tổ chức module và tự động hóa quy tắc kiến trúc trong kiểm thử.

## 1. Phân biệt nghiệp vụ và hạ tầng

Ranh giới không nhất thiết trùng với một class hay một thư mục. Nó thể hiện nơi có chính sách ổn định và nơi có chi tiết kỹ thuật có thể thay đổi.

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Domain / nghiệp vụ cốt lõi | Mô hình khái niệm, bất biến và quy tắc miền | `Order`, `Money`, `CreditPolicy` |
| Application / use case | Điều phối một hành động nghiệp vụ và các port cần thiết | `PlaceOrderService`, `ApproveOrderUseCase` |
| Inbound adapter | Chuyển yêu cầu từ bên ngoài thành lời gọi use case | REST controller, CLI handler, message consumer |
| Outbound adapter | Triển khai port để truy cập tài nguyên bên ngoài | JDBC repository, payment HTTP client, broker publisher |
| Composition root | Tạo và nối object graph theo môi trường | `main`, bootstrap/configuration của ứng dụng |

Nghiệp vụ và application thường là phần bên trong. Adapter và composition root thuộc vùng tích hợp với thế giới bên ngoài. Một ứng dụng nhỏ có thể chưa cần tách thành nhiều module vật lý, nhưng vẫn nên giữ ranh giới phụ thuộc trong package và hợp đồng.

## 2. Hướng phụ thuộc mã nguồn phải hướng vào chính sách

Giả sử use case đặt hàng cần lưu đơn và thu tiền. Nếu `PlaceOrderService` import `JdbcOrderRepository` và `VendorPaymentClient`, mã nghiệp vụ phụ thuộc vào lựa chọn hạ tầng cụ thể. Đoạn code sau là hình dạng minh họa cho phụ thuộc sai chiều; constructor của các adapter được lược giản để tập trung vào import và ownership.

```java
package com.example.orders.application;

import com.example.orders.infrastructure.jdbc.JdbcOrderRepository;
import com.vendor.payment.VendorPaymentClient;

final class PlaceOrderService {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();
    private final VendorPaymentClient payments = new VendorPaymentClient();
}
```

Quan hệ này khiến việc thay JDBC hoặc payment provider lan vào application service. Test use case cũng phải tạo hoặc giả lập các lớp hạ tầng cụ thể.

Hướng phụ thuộc có thể được đảo bằng cách để application định nghĩa các hợp đồng mà nó cần:

Các khai báo `public` trong snippet đại diện cho các file riêng biệt trong cùng package.

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;

public interface OrderRepository {
    void save(Order order);
}

public interface PaymentPort {
    PaymentResult authorize(OrderId orderId, Money amount);
}

public record PaymentResult(boolean approved, String reference) {}
```

Adapter ở hạ tầng phụ thuộc vào các hợp đồng đó để triển khai:

```java
package com.example.orders.infrastructure.jdbc;

import com.example.orders.application.OrderRepository;

final class JdbcOrderRepository implements OrderRepository {
    // JDBC implementation
}
```

Lúc này application không cần biết JDBC. Adapter cần biết hợp đồng application để triển khai nó. Đây là hướng phụ thuộc mã nguồn thường được gọi là Dependency Inversion.

## 3. Phân biệt hướng phụ thuộc mã nguồn với hướng gọi lúc chạy

Đây là điểm dễ nhầm. Khi use case gọi `orders.save(order)`, lời gọi runtime đi từ application đến đối tượng adapter JDBC được inject. Nhưng mã nguồn của application chỉ phụ thuộc vào interface `OrderRepository`; mã nguồn của adapter phụ thuộc vào interface đó để triển khai.

```mermaid
flowchart LR
    subgraph Source[Hướng phụ thuộc mã nguồn]
        I[Infrastructure Adapter] -->|implements / imports| P[Application Port]
        P --> D[Domain Model]
    end
```

Trong sơ đồ mã nguồn, adapter biết port; application sở hữu port và dùng kiểu domain. Hạ tầng có thể phụ thuộc vào các module bên trong.

```mermaid
sequenceDiagram
    participant C as Composition Root
    participant U as PlaceOrderService
    participant R as JdbcOrderRepository
    C->>U: inject repository port
    C->>R: create adapter
    U->>R: save(order) qua interface
    R-->>U: kết quả
```

Ở runtime, lời gọi được dispatch tới adapter. Hai sơ đồ mô tả hai quan hệ khác nhau; không nên dùng mũi tên gọi lúc chạy để kết luận chiều import hoặc chiều phụ thuộc module.

## 4. Đặt port ở phía sử dụng

Port nên được định nghĩa theo nhu cầu của chính sách hoặc use case cần cộng tác, không phải theo toàn bộ khả năng của thư viện hạ tầng.

Ví dụ, use case chỉ cần lưu và tìm đơn:

```java
package com.example.orders.application;

import java.util.Optional;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Không nên đưa `Connection`, `JdbcTemplate`, `EntityManager`, `ResultSet` hoặc kiểu entity ORM vào port này. Những kiểu đó thuộc cơ chế triển khai persistence. Adapter chịu trách nhiệm ánh xạ chúng sang model nghiệp vụ.

Tương tự, nếu use case chỉ cần authorize payment, port không nên phơi toàn bộ API của SDK thanh toán. Nó nên nhận các giá trị nghiệp vụ như order ID và amount, rồi trả kết quả có ý nghĩa như approved, declined hoặc pending.

Không phải mọi interface đều phải nằm trong application. Một abstraction có thể thuộc domain nếu nó biểu diễn khái niệm miền thực sự. Quy tắc quan trọng là nơi sở hữu hợp đồng phải độc lập với chi tiết hạ tầng mà hợp đồng đang cô lập.

## 5. Ví dụ hoàn chỉnh: use case phụ thuộc vào port

Các kiểu miền đơn giản:

```java
package com.example.orders.domain;

public record OrderId(String value) {}

public record Money(long amountInMinorUnits, String currency) {
    public Money {
        if (amountInMinorUnits < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}

public record Order(OrderId id, Money total) {}
```

Application định nghĩa các port và use case:

Các đoạn code ghép nhiều file để làm rõ quan hệ giữa các type; mỗi public top-level type được đặt trong file `.java` riêng theo tên type.

```java
package com.example.orders.application;

import java.util.Objects;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;

public interface OrderRepository {
    void save(Order order);
}

public final class OrderStoreUnavailable extends RuntimeException {
    public OrderStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}

public interface PaymentPort {
    PaymentResult authorize(OrderId orderId, Money amount);
}

public record PaymentResult(boolean approved, String reference) {}

public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }

    public boolean place(Order order) {
        PaymentResult result = payments.authorize(order.id(), order.total());
        if (!result.approved()) {
            return false;
        }
        orders.save(order);
        return true;
    }
}
```

Đoạn code minh họa hướng phụ thuộc. Một hệ thống thực tế cần xác định transaction và xử lý trường hợp authorize thành công nhưng lưu đơn thất bại, chẳng hạn dùng workflow/compensation hoặc thiết kế quy trình phù hợp với payment provider.

## 6. Adapter hạ tầng triển khai port

JDBC adapter biết database và API JDBC:

```java
package com.example.orders.infrastructure.jdbc;

import com.example.orders.application.OrderRepository;
import com.example.orders.application.OrderStoreUnavailable;
import com.example.orders.domain.Order;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        String sql = "insert into orders (id, amount, currency) values (?, ?, ?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id().value());
            statement.setLong(2, order.total().amountInMinorUnits());
            statement.setString(3, order.total().currency());
            statement.executeUpdate();
        } catch (SQLException ex) {
            throw new OrderStoreUnavailable("Cannot save order", ex);
        }
    }
}
```

Payment adapter biết SDK vendor:

```java
package com.example.orders.infrastructure.payment;

import com.example.orders.application.PaymentPort;
import com.example.orders.application.PaymentResult;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;
import com.vendor.payment.VendorPaymentClient;
import com.vendor.payment.VendorResponse;

public final class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    private VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    public static VendorPaymentAdapter connect(String apiKey) {
        return new VendorPaymentAdapter(new VendorPaymentClient(apiKey));
    }

    @Override
    public PaymentResult authorize(OrderId orderId, Money amount) {
        VendorResponse response = client.authorize(
            orderId.value(), amount.amountInMinorUnits(), amount.currency()
        );
        return new PaymentResult(response.approved(), response.reference());
    }
}
```

Các kiểu `VendorPaymentClient` và `VendorResponse` là chi tiết của adapter. Adapter chuyển lỗi SQL thành `OrderStoreUnavailable`, một lỗi thuộc hợp đồng application, để consumer không cần bắt exception của JDBC. Các kiểu vendor không xuất hiện trong chữ ký `PlaceOrderService` hoặc port application. Nếu đổi provider, phần chuyển đổi tập trung trong adapter.

## 7. Composition root được phép biết cả nghiệp vụ và hạ tầng

Một điểm cần biết cả implementation cụ thể lẫn use case là composition root. Nó tạo adapter, tạo service và inject các port:

```java
package com.example.orders.bootstrap;

import javax.sql.DataSource;
import com.example.orders.application.OrderRepository;
import com.example.orders.application.PaymentPort;
import com.example.orders.application.PlaceOrderService;
import com.example.orders.infrastructure.jdbc.JdbcOrderRepository;
import com.example.orders.infrastructure.payment.VendorPaymentAdapter;

final class OrdersApplication {
    static PlaceOrderService create(DataSource dataSource, String paymentApiKey) {
        OrderRepository orders = new JdbcOrderRepository(dataSource);
        PaymentPort payments = VendorPaymentAdapter.connect(paymentApiKey);
        return new PlaceOrderService(orders, payments);
    }
}
```

Composition root có thể phụ thuộc vào application, domain, infrastructure và framework bootstrap. Điều này không vi phạm hướng phụ thuộc bên trong, vì nhiệm vụ của nó chính là lắp ráp các phần. Không nên truyền composition root hoặc DI container vào service để service tự tìm dependency khi chạy; làm vậy che giấu hợp đồng và tạo Service Locator.

## 8. Tổ chức package để nhìn thấy ranh giới

Một cấu trúc package có thể biểu diễn ranh giới như sau:

```text
com.example.orders
  domain
    Order.java
    OrderId.java
    Money.java
  application
    PlaceOrderService.java
    OrderRepository.java
    PaymentPort.java
  infrastructure
    jdbc
      JdbcOrderRepository.java
    payment
      VendorPaymentAdapter.java
    web
      OrderController.java
  bootstrap
    OrdersApplication.java
```

Tên package không tự bảo vệ được kiến trúc. Một class trong `application` vẫn có thể import `infrastructure.jdbc.JdbcOrderRepository`. Vì vậy cần kết hợp quy ước package với kiểm thử kiến trúc hoặc ranh giới module ở build system.

## 9. Tổ chức module build để ngăn phụ thuộc ngược

Khi dự án đủ lớn, có thể tách thành module vật lý:

```text
orders-core
  domain + application ports/use cases

orders-adapters
  JDBC, payment, web, broker adapters

orders-bootstrap
  application entry point and wiring
```

Hướng dependency trong Gradle có thể như sau:

```kotlin
// orders-core/build.gradle.kts
plugins {
    `java-library`
}
// Core không khai báo dependency tới orders-adapters.
```

```kotlin
// orders-adapters/build.gradle.kts
dependencies {
    implementation(project(":orders-core"))
    implementation("org.postgresql:postgresql:42.7.4")
    implementation("com.vendor:payment-sdk:1.0.0")
}
```

```kotlin
// orders-bootstrap/build.gradle.kts
dependencies {
    implementation(project(":orders-core"))
    implementation(project(":orders-adapters"))
}
```

Module adapters phụ thuộc core để triển khai port. Bootstrap phụ thuộc cả hai để tạo object graph. Core không khai báo dependency ngược về adapters, nên compiler/build graph ngăn core import trực tiếp adapter nếu không có một đường dependency khác bị đưa vào.

Không nên đặt `orders-adapters` là dependency của `orders-core` chỉ để thuận tiện tạo object. Việc lắp ráp thuộc bootstrap. Nếu core cần adapter để chạy test, hãy dùng test fixture hoặc test implementation trong test source set thay vì thêm dependency production ngược chiều.

## 10. Bảo vệ ranh giới bằng Java Platform Module System

Java Platform Module System (JPMS) cho phép module khai báo package được export và module khác được require. Ví dụ:

```java
// orders-core/src/main/java/module-info.java
module com.example.orders.core {
    exports com.example.orders.domain;
    exports com.example.orders.application;
}
```

```java
// orders-adapters/src/main/java/module-info.java
module com.example.orders.adapters {
    requires com.example.orders.core;
    requires java.sql;
    requires com.vendor.payment;
    exports com.example.orders.infrastructure.jdbc to com.example.orders.bootstrap;
    exports com.example.orders.infrastructure.payment to com.example.orders.bootstrap;
}
```

```java
// orders-bootstrap/src/main/java/module-info.java
module com.example.orders.bootstrap {
    requires com.example.orders.core;
    requires com.example.orders.adapters;
    requires java.sql;
}
```

Core không `requires` module adapters. Các package implementation nội bộ có thể không export. JPMS giúp giới hạn khả năng truy cập ở cấp module, nhưng không thay thế việc thiết kế hợp đồng và kiểm tra module graph. Một ứng dụng không dùng JPMS vẫn có thể bảo vệ hướng phụ thuộc bằng cấu trúc module build và architecture tests.

Tên module `com.vendor.payment` là giá trị minh họa; trong dự án thật, `requires` phải dùng đúng module name do SDK công bố.

## 11. Kiểm tra hướng phụ thuộc tự động bằng ArchUnit

Quy ước kiến trúc cần được kiểm tra tự động để một import sai không âm thầm trở thành chuẩn mới. ArchUnit có thể đọc bytecode đã biên dịch và kiểm tra dependency giữa package/class.

Ví dụ JUnit với ArchUnit:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyDirectionTest {
    private final JavaClasses classes = new ClassFileImporter()
        .importPackages("com.example.orders");

    @Test
    void businessCodeMustNotDependOnInfrastructure() {
        noClasses()
            .that().resideInAnyPackage(
                "com.example.orders.domain..",
                "com.example.orders.application.."
            )
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.orders.infrastructure..")
            .check(classes);
    }

    @Test
    void domainMustNotDependOnApplication() {
        noClasses()
            .that().resideInAPackage("com.example.orders.domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.orders.application..")
            .check(classes);
    }
}
```

Quy tắc thứ nhất bảo đảm cả domain và application không import hạ tầng. Quy tắc thứ hai giữ domain độc lập với application. Nếu kiến trúc dự án cho phép một số ngoại lệ có chủ đích, hãy viết quy tắc cụ thể cho package/class đó và ghi rõ lý do, thay vì bỏ qua toàn bộ kiểm tra.

### 11.1. Kiểm tra thêm các quy tắc có ích

Có thể mở rộng architecture test để kiểm tra:

- Domain không phụ thuộc Spring, Jakarta Persistence, JDBC hoặc SDK vendor.
- Application không phụ thuộc controller, web framework hoặc broker client.
- Adapter triển khai đúng port được khai báo ở phía trong.
- Package `bootstrap` được phép phụ thuộc vào cả core và adapters.
- Không có vòng phụ thuộc giữa các package/module.
- Các package nội bộ không bị truy cập từ module consumer không được phép.

Ví dụ, nếu domain không được dùng annotation của Spring, có thể viết rule cấm dependency vào package Spring:

```java
noClasses()
    .that().resideInAPackage("com.example.orders.domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage("org.springframework..", "jakarta.persistence..")
    .check(classes);
```

Chỉ cấm framework ở nơi có chủ đích. Một ứng dụng có thể chấp nhận framework annotation trong adapter hoặc bootstrap. Quy tắc nên phản ánh ranh giới thực tế, không phải danh sách cấm tùy tiện.

## 12. Những dấu hiệu phụ thuộc ngược cần tìm

| Dấu hiệu trong mã nghiệp vụ | Vì sao đáng lo | Cách xử lý |
|---|---|---|
| Import `JdbcTemplate`, `EntityManager` hoặc `DataSource` trong domain/application | Chính sách biết công nghệ lưu trữ | Định nghĩa repository port và chuyển JDBC/JPA vào adapter |
| Use case nhận `HttpServletRequest` hoặc `ResponseEntity` | Nghiệp vụ phụ thuộc giao thức web | Chuyển HTTP request thành command ở inbound adapter |
| Domain import SDK thanh toán hoặc cloud vendor | Thay provider có thể lan vào model và policy | Định nghĩa port nghiệp vụ và adapter chuyển đổi |
| Entity domain mang annotation ORM | Mô hình nghiệp vụ bị gắn với persistence mapping | Dùng persistence model riêng khi coupling gây ảnh hưởng đáng kể |
| Application service tự tạo adapter bằng `new` | Lựa chọn hạ tầng nằm trong policy | Tạo adapter ở composition root và inject port |
| Core import package `infrastructure` hoặc `impl` | Chi tiết triển khai trở thành compile-time contract | Đảo dependency hoặc chuyển phần khởi tạo ra bootstrap |
| Module core khai báo dependency build tới adapters | Build graph cho phép phụ thuộc ngược | Tách core/adapters/bootstrap theo hướng inward |
| Có vòng dependency giữa package | Thay đổi nhỏ có thể kéo nhiều module cùng sửa | Tách hợp đồng, chuyển ownership hoặc chia module |

Một dependency không tự động sai chỉ vì tên package có chữ `framework`. Hãy xem xét nó có làm lộ chi tiết hạ tầng vào chính sách hay không, có nằm trong hợp đồng được hỗ trợ hay không và có làm thay đổi khó độc lập không.

## 13. Framework có thể tham gia ở đâu?

Framework thường cung cấp cơ chế routing, dependency injection, transaction, serialization hoặc lifecycle. Những cơ chế đó có thể được đặt ở rìa để giữ core độc lập.

Ví dụ với Spring:

- `@RestController` thuộc inbound adapter.
- `JdbcTemplate` hoặc Spring Data repository adapter thuộc hạ tầng persistence.
- Cấu hình `@Configuration` tạo adapter và use case ở bootstrap.
- Application service có thể là class Java thuần được tạo bằng constructor injection.
- Transaction có thể được áp dụng qua adapter/decorator hoặc cơ chế framework phù hợp mà không buộc domain import Spring.

Một dự án có thể chủ động chấp nhận `@Transactional` hoặc `@Service` trong application nếu trade-off rõ ràng. Tuy nhiên, nếu mục tiêu là giữ application có thể chạy và kiểm thử độc lập, các annotation và kiểu framework cần được giới hạn ở nơi phù hợp. Không nên để HTTP, ORM hoặc vendor types xuất hiện trong domain chỉ vì framework hỗ trợ tiện lợi.

## 14. Kiểm tra hướng phụ thuộc bằng nhiều lớp bảo vệ

Không có một công cụ duy nhất bắt được mọi vi phạm. Có thể kết hợp:

1. **Review package/import:** phát hiện kiểu hạ tầng xuất hiện trong mã nghiệp vụ.
2. **Module build graph:** ngăn core khai báo dependency tới adapter.
3. **JPMS exports/requires:** giới hạn package và module được truy cập.
4. **Architecture tests:** kiểm tra dependency trong bytecode và phát hiện vi phạm khi chạy test.
5. **API review:** rà soát public signature, exception, annotation và kiểu dữ liệu bị lộ.
6. **Integration tests:** xác minh adapter thực sự triển khai đúng port và chuyển đổi lỗi/dữ liệu đúng.

Architecture test kiểm tra cấu trúc dependency, không chứng minh mọi hành vi runtime đúng. Integration test kiểm tra kết nối và chuyển đổi, nhưng không tự bảo đảm core không import framework. Hai loại kiểm tra bổ sung cho nhau.

## 15. Các trường hợp cần cân nhắc trước khi đảo dependency

Không nên tạo port cho mọi class hoặc tách module chỉ để đạt một sơ đồ lý tưởng. Có những dependency ổn định, thuần và không mang chi tiết hạ tầng có thể được dùng trực tiếp nếu không làm mờ ownership.

Hãy cân nhắc:

- Một thư viện chuẩn Java như `java.time` thường là dependency ổn định và phù hợp trong core.
- Một value object hoặc utility thuần có thể được dùng trực tiếp nếu nó không kéo theo framework/runtime hạ tầng.
- Một module nhỏ, chưa có nhu cầu thay adapter, có thể giữ package cùng artifact nhưng vẫn dùng port và architecture rule.
- Một abstraction quá rộng hoặc không có consumer cụ thể có thể làm tăng indirection và chi phí bảo trì.
- Nếu framework annotation là lựa chọn có chủ đích, ghi nhận trade-off và kiểm tra xem nó có làm core phụ thuộc vào lifecycle/runtime không mong muốn hay không.

Mục tiêu là bảo vệ chính sách khỏi thay đổi hạ tầng có thể xảy ra và có tác động đáng kể. Chỉ đảo dependency ở những ranh giới có giá trị.

## 16. Quy trình kiểm tra hướng phụ thuộc

Khi đánh giá một module hoặc pull request, hãy thực hiện:

1. **Xác định phần nghiệp vụ.** Tìm domain model, policy, use case và port.
2. **Xác định phần hạ tầng.** Tìm controller, persistence, HTTP client, broker, SDK và framework bootstrap.
3. **Kiểm tra import và chữ ký.** Tìm kiểu hạ tầng trong field, constructor, tham số, kiểu trả về, exception và annotation của core.
4. **Vẽ dependency graph.** Phân biệt compile-time dependency với lời gọi runtime.
5. **Xác định ownership của abstraction.** Port có nằm gần chính sách cần nó không?
6. **Kiểm tra build graph.** Core có khai báo dependency tới adapter hoặc vendor implementation không?
7. **Kiểm tra module/package visibility.** Có thể thu hẹp export hoặc package access không?
8. **Chạy architecture tests.** Xác minh các quy tắc không phụ thuộc hạ tầng và không có vòng dependency.
9. **Kiểm tra composition root.** Adapter có được tạo ở rìa và inject vào use case không?
10. **Kiểm thử adapter.** Xác minh mapping, lỗi, transaction và giao thức bằng integration/contract tests.
11. **Đánh giá ngoại lệ.** Ghi lý do cho dependency được chấp nhận và người sở hữu quyết định đó.

## 17. Checklist tự đánh giá

- Domain có import package hạ tầng, framework hoặc SDK vendor không?
- Application service có phụ thuộc `JdbcTemplate`, `EntityManager`, HTTP request/response hoặc broker client không?
- Port được định nghĩa theo nhu cầu của use case hay theo API của nhà cung cấp?
- Adapter có triển khai port từ phía trong và thực hiện mapping ở ranh giới không?
- Hướng phụ thuộc mã nguồn có được phân biệt với hướng gọi runtime không?
- Composition root có phải nơi duy nhất cần biết cả implementation lẫn use case không?
- Build graph có ngăn core phụ thuộc ngược vào adapters không?
- Có architecture test kiểm tra package/module dependency không?
- Có vòng phụ thuộc hoặc public signature làm lộ kiểu hạ tầng không?
- Các ngoại lệ framework/dependency có được ghi nhận và có lý do cụ thể không?
- Integration test có xác minh adapter thực sự tuân thủ port không?

## Kết luận

Hướng phụ thuộc tốt giữ domain và application độc lập với chi tiết hạ tầng. Nghiệp vụ sở hữu các hợp đồng cộng tác mà nó cần; adapter hạ tầng phụ thuộc vào những hợp đồng đó để triển khai. Composition root được phép biết cả hai phía để lắp ráp object graph. Cần phân biệt chiều phụ thuộc mã nguồn với chiều gọi runtime, sau đó bảo vệ quy tắc bằng module build, package visibility, JPMS và architecture tests. Khi import, chữ ký và build graph đều giữ đúng hướng, database, framework hoặc vendor có thể thay đổi trong phạm vi adapter mà ít kéo theo thay đổi ở chính sách nghiệp vụ.
