# Thêm kiểm tra kiến trúc cho hướng phụ thuộc và truy cập nội bộ

Trong bài thực hành này, bạn sẽ thêm các kiểm tra kiến trúc vào một dự án Java để phát hiện hai nhóm vi phạm thường làm thiết kế liên kết lỏng suy yếu:

1. **Phụ thuộc đi sai hướng:** domain hoặc application import trực tiếp framework, SDK hay infrastructure implementation.
2. **Truy cập nội bộ module khác:** một module sử dụng repository, entity hoặc service nội bộ của module khác thay vì hợp đồng được công bố.

Bạn sẽ dùng ArchUnit để mô tả các quy tắc bằng test, tạo một ví dụ vi phạm để quan sát test thất bại, sửa dependency bằng abstraction và kiểm tra lại. Cuối bài, bạn sẽ tích hợp test vào build và CI để mỗi thay đổi đều được kiểm tra.

Bài thực hành thuộc module **Thiết kế nguyên tắc liên kết lỏng**. Mục tiêu là giữ hướng phụ thuộc rõ, bảo vệ encapsulation của module và giảm tác động dây chuyền khi implementation thay đổi.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- xác định package đại diện cho domain, application, infrastructure và composition root;
- viết ArchUnit rule cấm dependency đi từ layer bên trong ra chi tiết bên ngoài;
- cấm module consumer truy cập package nội bộ của module provider;
- phân biệt public contract với implementation detail;
- tạo test chứng minh rule phát hiện một dependency sai;
- sửa code bằng port hoặc API được công bố;
- chạy architecture test trong Gradle và đưa nó vào required CI check;
- giải thích giới hạn của phân tích tĩnh đối với dependency được tạo bằng reflection, cấu hình hoặc giao tiếp lúc chạy.

## 2. Bối cảnh bài thực hành

Giả sử một ứng dụng thương mại điện tử được tổ chức thành các package trong cùng một Java repository. Nhóm muốn tách rõ Orders, Payments và Inventory để các module có thể phát triển độc lập.

Cấu trúc ban đầu:

~~~text
com.acme
├── orders
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── payments
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── inventory
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── integration
│   └── payment
└── bootstrap
~~~

Ý nghĩa của các package:

| Package | Trách nhiệm |
|---|---|
| orders.domain | Quy tắc và mô hình nghiệp vụ đơn hàng |
| orders.application | Use case, orchestration và port mà Orders cần |
| orders.api | Hợp đồng được công bố cho consumer khác nếu có |
| orders.infrastructure | Repository implementation và tích hợp kỹ thuật của Orders |
| payments.* | Các phần tương ứng do Payments sở hữu |
| inventory.* | Các phần tương ứng do Inventory sở hữu |
| integration.payment | Adapter nối port của ứng dụng với payment provider |
| bootstrap | Composition root, nơi lắp ráp implementation cụ thể |

Một nguyên tắc quan trọng của bài thực hành: consumer chỉ phụ thuộc hợp đồng được công bố hoặc abstraction mà consumer sở hữu. Consumer không được import package nội bộ của provider.

### 2.1. Hướng phụ thuộc mong muốn

~~~mermaid
flowchart TD
    B["Bootstrap / Composition Root"]
    I["Infrastructure and Integration"]
    A["Application"]
    D["Domain"]
    X["Frameworks / SDK / Database"]
    B --> I
    B --> A
    I --> A
    I --> D
    I --> X
    A --> D
~~~

Domain không phụ thuộc application, infrastructure hoặc framework. Application sử dụng domain và các port của mình. Infrastructure triển khai port và giao tiếp với công nghệ ngoài. Bootstrap biết implementation để lắp ráp object graph.

### 2.2. Quy tắc truy cập giữa module

Orders có thể dùng hợp đồng public của Payments, ví dụ một API query được Payments công bố. Orders không được dùng trực tiếp:

- Payments domain aggregate;
- Payments application service nội bộ;
- Payments repository implementation;
- Payments ORM entity;
- Payments provider SDK client.

Nếu Orders cần authorize payment, một port thuộc use case của Orders có thể mô tả capability cần thiết. Adapter tích hợp triển khai port đó và được bootstrap lắp ráp.

## 3. Chuẩn bị dự án

Các bước bên dưới giả định dự án dùng Java, JUnit 5 và Gradle. Nếu repository dùng Maven hoặc phiên bản Java khác, giữ nguyên nguyên tắc và điều chỉnh cấu hình theo build hiện tại.

### 3.1. Kiểm tra source layout

Đảm bảo source code nằm trong package gốc đã chọn, ví dụ:

~~~text
src/main/java/com/acme/...
src/test/java/com/acme/architecture/...
~~~

ArchUnit đọc bytecode đã biên dịch. Package scan phải bao phủ tất cả module cần kiểm tra, không chỉ package của một service.

### 3.2. Thêm ArchUnit

Trong build.gradle.kts:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<approved-version>")
}
~~~

Thay placeholder bằng version được repository phê duyệt. Nếu dự án quản lý dependency bằng version catalog, đặt version trong catalog thay vì khai báo rải rác.

Đảm bảo JUnit 5 test engine đã được cấu hình. Với Gradle:

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Không thêm dependency test engine lần thứ hai nếu dự án đã có cấu hình tương đương.

### 3.3. Chạy test hiện tại trước khi thay đổi

Chạy:

~~~bash
./gradlew test
~~~

Ghi lại kết quả baseline. Nếu test đã fail trước khi thêm architecture rule, phân loại lỗi hiện có để không nhầm với lỗi do rule mới.

## 4. Bước 1 — Xác định và ghi lại các quy tắc

Trước khi viết code, hãy ghi quy tắc bằng câu có thể kiểm chứng.

| ID | Quy tắc | Ví dụ vi phạm |
|---|---|---|
| AR-01 | Domain không phụ thuộc application, infrastructure hoặc framework | Order domain import Spring Data |
| AR-02 | Application không phụ thuộc infrastructure implementation | Order use case tạo JPA repository trực tiếp |
| AR-03 | Application không import SDK của provider | Payment use case import vendor SDK |
| AR-04 | Module ngoài không truy cập package nội bộ Payments | Orders gọi Payments internal repository |
| AR-05 | Module chỉ phụ thuộc public API được công bố | Inventory import Payments domain aggregate |
| AR-06 | Composition root là nơi lắp ráp implementation cụ thể | Controller tự new provider client |

Không phải mọi quy tắc đều cần một test riêng. Một rule có thể bao phủ nhiều package, nhưng tên và thông báo cần giúp xác định chính xác vi phạm.

### 4.1. Phân biệt dependency hợp lệ và không hợp lệ

| Nơi khai báo dependency | Được phép? | Lý do |
|---|---:|---|
| orders.application → orders.domain | Có | Use case sử dụng quy tắc miền |
| orders.domain → Spring/JPA | Không | Domain bị ràng buộc framework |
| orders.application → orders.infrastructure | Không | Application biết implementation |
| orders.application → payments.infrastructure | Không | Consumer xuyên qua ranh giới module |
| integration.payment → orders.application.port | Có | Adapter triển khai port do consumer sở hữu |
| bootstrap → integration.payment | Có | Composition root lắp ráp implementation |
| orders → payments.api | Có điều kiện | Chỉ khi API đó là hợp đồng được công bố và cần thiết |

### 4.2. Chọn package pattern cụ thể

Trong ví dụ, pattern có dạng:

- ..domain..;
- ..application..;
- ..infrastructure..;
- com.acme.payments.api..;
- com.acme.payments.application..;
- com.acme.payments.domain..;
- com.acme.payments.infrastructure...

Hãy điều chỉnh pattern để khớp package thật. Một pattern quá rộng có thể bỏ sót package; pattern quá hẹp có thể vô tình cho phép package mới.

## 5. Bước 2 — Tạo ArchitectureRulesTest

Tạo file:

~~~text
src/test/java/com/acme/architecture/ArchitectureRulesTest.java
~~~

Nội dung:

~~~java
package com.acme.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnOuterLayers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..application..",
                "..infrastructure..",
                "..bootstrap.."
            );

    @ArchTest
    static final ArchRule domainMustNotDependOnFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "javax.persistence.."
            );

    @ArchTest
    static final ArchRule applicationMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.vendor.payment..",
                "com.vendor.inventory.."
            );

    @ArchTest
    static final ArchRule otherModulesMustNotAccessPaymentInternals =
        noClasses()
            .that().resideInAnyPackage(
                "com.acme.orders..",
                "com.acme.inventory.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme.payments.application..",
                "com.acme.payments.domain..",
                "com.acme.payments.infrastructure.."
            );
}
~~~

Các import của ArchUnit có thể được IDE tự bổ sung. Nếu repository có package pattern khác, sửa đúng các pattern trong rule trước khi chạy.

### 5.1. Vì sao dùng noClasses?

noClasses mô tả điều không được phép xảy ra. Rule chọn tập class nguồn bằng that(), rồi chọn tập class đích bằng dependOnClassesThat(). Khi có ít nhất một dependency phù hợp, rule thất bại và ArchUnit báo class nguồn cùng class đích.

### 5.2. Vì sao loại test classes khỏi scan?

Test đôi khi cố ý tạo dependency hoặc fixture vi phạm để chứng minh rule hoạt động. ImportOption.DoNotIncludeTests giúp rule đánh giá production classes. Nếu test fixture nằm trong source set riêng, hãy cấu hình scan rõ ràng thay vì quét nhầm test output.

### 5.3. Vì sao có rule riêng cho framework?

Package infrastructure có thể không chứa mọi dependency framework. Domain cần được bảo vệ khỏi Spring, JPA hoặc thư viện kỹ thuật kể cả khi dependency đó nằm ngoài package nội bộ của ứng dụng.

Danh sách framework cần dựa trên kiến trúc dự án. Không thêm hàng loạt package bị cấm nếu domain thực sự cần một abstraction trung lập hoặc annotation đã được chấp nhận.

### 5.4. Vì sao cấm truy cập Payments internals?

Rule cuối cùng chỉ cho phép module Orders và Inventory phụ thuộc phần được Payments công bố. Nếu consumer import một class từ Payments application, domain hoặc infrastructure, test thất bại.

Đây là kiểm tra dependency ở mức package. Nó giúp bảo vệ encapsulation nhưng cần kết hợp visibility, module system và contract review để bảo vệ public API đầy đủ.

## 6. Bước 3 — Chạy test và đọc kết quả

Chạy riêng architecture test:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

Nếu codebase hiện tại đã có vi phạm, test có thể thất bại ngay. Đọc danh sách class nguồn và class đích trong report.

Ví dụ một thông báo minh họa:

~~~text
Architecture Violation:
Class com.acme.orders.application.CheckoutService
depends on class
com.acme.payments.infrastructure.PaymentRepository
Rule:
otherModulesMustNotAccessPaymentInternals
~~~

Thông báo thực tế phụ thuộc version ArchUnit và test runner. Điều cần tìm là:

1. class nào tạo dependency;
2. class đích thuộc package nào;
3. rule nào bị vi phạm;
4. dependency đến từ field, method signature, annotation, inheritance hay method call.

Không chỉ sửa test để pass. Hãy xác định vì sao consumer cần chi tiết nội bộ và chuyển nhu cầu đó thành một hợp đồng phù hợp.

## 7. Bước 4 — Tạo ví dụ vi phạm có chủ đích

Giả sử CheckoutService cần authorize thanh toán. Một cách triển khai sai là import repository hoặc application service nội bộ của Payments.

~~~java
package com.acme.orders.application;

import com.acme.payments.infrastructure.PaymentRepository;

public class CheckoutService {
    private final PaymentRepository payments;

    public CheckoutService(PaymentRepository payments) {
        this.payments = payments;
    }

    public void checkout(OrderId orderId) {
        payments.createAuthorization(orderId.value());
    }
}
~~~

Đoạn code này vi phạm vì:

- Orders biết cách Payments lưu dữ liệu;
- consumer gọi trực tiếp implementation nội bộ;
- PaymentRepository có thể thay đổi khi Payments đổi database;
- invariant thanh toán có thể bị bỏ qua;
- test của Orders cần biết chi tiết persistence của Payments.

Nếu PaymentRepository là class public trong Java, điều đó chỉ có nghĩa compiler cho phép truy cập. Nó không có nghĩa class này là public contract của module.

### 7.1. Xác nhận rule phát hiện lỗi

Tạm thời giữ đoạn code vi phạm và chạy ArchitectureRulesTest. Rule otherModulesMustNotAccessPaymentInternals phải thất bại.

Nếu test vẫn pass, kiểm tra:

- package khai báo trong source có đúng pattern không;
- ArchUnit scan có bao phủ class đó không;
- class đã được compile vào source set được scan chưa;
- import có thực sự tạo bytecode dependency không;
- test có bị exclude hoặc không được chạy trong Gradle task không.

Sau khi xác nhận rule bắt được vi phạm, chuyển sang sửa code.

## 8. Bước 5 — Sửa dependency bằng abstraction

Checkout cần capability authorize payment, không cần biết Payments lưu dữ liệu bằng repository nào. Hãy khai báo port theo nhu cầu của use case.

### 8.1. Tạo port phía Orders

~~~java
package com.acme.orders.application.port;

public interface PaymentAuthorizer {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
~~~

Các kiểu AuthorizationRequest và AuthorizationOutcome thuộc hợp đồng mà Orders cần. Chúng không nên chứa ORM entity hoặc SDK type của provider.

### 8.2. Inject port vào use case

~~~java
package com.acme.orders.application;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.orders.application.port.AuthorizationRequest;
import com.acme.orders.application.port.AuthorizationOutcome;

public class CheckoutService {
    private final PaymentAuthorizer paymentAuthorizer;

    public CheckoutService(PaymentAuthorizer paymentAuthorizer) {
        this.paymentAuthorizer = paymentAuthorizer;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        AuthorizationOutcome outcome =
            paymentAuthorizer.authorize(command.toAuthorizationRequest());

        return CheckoutResult.from(outcome);
    }
}
~~~

CheckoutService chỉ biết capability và kiểu dữ liệu thuộc application. Nó không tạo SDK client, không truy cập repository của Payments và không tra cứu dependency container.

### 8.3. Tạo adapter ở integration boundary

~~~java
package com.acme.integration.payment;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.orders.application.port.AuthorizationRequest;
import com.acme.orders.application.port.AuthorizationOutcome;
import com.vendor.payment.ProviderClient;
import com.vendor.payment.ProviderRequest;
import com.vendor.payment.ProviderResponse;

public final class ProviderPaymentAdapter implements PaymentAuthorizer {
    private final ProviderClient providerClient;

    public ProviderPaymentAdapter(ProviderClient providerClient) {
        this.providerClient = providerClient;
    }

    @Override
    public AuthorizationOutcome authorize(AuthorizationRequest request) {
        ProviderRequest providerRequest =
            ProviderMapper.toProviderRequest(request);

        ProviderResponse response = providerClient.authorize(providerRequest);

        return ProviderMapper.toApplicationOutcome(response);
    }
}
~~~

Adapter phụ thuộc vào port của consumer và SDK của provider. Nếu provider đổi SDK hoặc schema, mapping thay đổi trong integration boundary. Orders vẫn sử dụng cùng hợp đồng.

Trong một dự án lớn, có thể đặt port trong module application riêng và adapter trong module integration riêng. Quan trọng là hướng phụ thuộc được thể hiện rõ trong build graph.

### 8.4. Lắp ráp tại composition root

~~~java
package com.acme.bootstrap;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.integration.payment.ProviderPaymentAdapter;
import com.vendor.payment.ProviderClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentIntegrationConfiguration {
    @Bean
    PaymentAuthorizer paymentAuthorizer(ProviderClient providerClient) {
        return new ProviderPaymentAdapter(providerClient);
    }
}
~~~

Bootstrap biết cả abstraction lẫn implementation và nối chúng bằng dependency injection. Domain và use case không cần biết provider cụ thể.

### 8.5. Chạy lại architecture test

Sau khi thay dependency:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

Kết quả mong đợi là tất cả rule pass. Nếu rule applicationMustNotDependOnProviderSdk thất bại, kiểm tra xem SDK có còn xuất hiện trong application package hoặc public signature hay không.

## 9. Bước 6 — Bảo vệ public API và internal package

Rule package-level giúp phát hiện consumer truy cập implementation. Có thể tăng độ rõ ràng bằng cách tổ chức public API và internal package theo convention.

### 9.1. Ví dụ cấu trúc module Payments

~~~text
com.acme.payments
├── api
│   ├── PaymentStatusQuery.java
│   └── PaymentStatus.java
├── application
│   ├── AuthorizePaymentHandler.java
│   └── port
├── domain
│   ├── Payment.java
│   └── PaymentPolicy.java
└── infrastructure
    ├── PaymentRepositoryJpa.java
    └── ProviderClientConfiguration.java
~~~

Chỉ api là bề mặt được công bố cho module khác. Các package còn lại là nội bộ Payments theo quy ước của nhóm.

### 9.2. Rule bảo vệ chính public API

Ngoài việc cấm consumer truy cập package nội bộ, có thể bảo đảm public API không phụ thuộc vào implementation hoặc SDK. Ví dụ:

~~~java
@ArchTest
static final ArchRule paymentApiMustNotDependOnInfrastructure =
    noClasses()
        .that().resideInAPackage("com.acme.payments.api..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "com.acme.payments.infrastructure..",
            "com.vendor.payment.."
        );
~~~

Rule này giúp ngăn kiểu SDK hoặc infrastructure rò rỉ qua public API. Khi thêm package nội bộ mới vào module, cập nhật danh sách package bị cấm và rule truy cập consumer để bảo vệ package mới ngay từ đầu.

### 9.3. Kiểm tra public API không làm lộ kiểu nội bộ

Một API có thể nằm đúng package api nhưng vẫn trả về PaymentEntity hoặc ProviderResponse. Khi đó package rule pass nhưng abstraction vẫn bị rò rỉ.

Review các public method signature và cân nhắc thêm rule kiểm tra kiểu phụ thuộc. Hợp đồng public nên dùng kiểu thuộc API hoặc shared contract được quản lý rõ, không đưa persistence entity hay SDK type ra ngoài.

### 9.4. Dùng Java module system khi phù hợp

Với dự án dùng JPMS, module-info.java có thể export package API và không export package nội bộ:

~~~java
module com.acme.payments {
    exports com.acme.payments.api;
}
~~~

JPMS tăng cường kiểm soát visibility ở mức module. Nó không thay thế architecture test cho dependency direction, module graph hoặc các hệ thống vẫn chạy trên classpath.

## 10. Bước 7 — Thêm kiểm tra dependency cycle

Dependency cycle giữa các module thường làm tăng coupling và khiến thay đổi khó cô lập. ArchUnit có thể kiểm tra slice theo package.

~~~java
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition;

@ArchTest
static final ArchRule modulesShouldBeFreeOfCycles =
    SlicesRuleDefinition.slices()
        .matching("com.acme.(*)..")
        .should().beFreeOfCycles();
~~~

Pattern cần khớp cấu trúc package. Nếu package gốc có nhiều nhóm không phải module nghiệp vụ, có thể giới hạn pattern hoặc tạo rule riêng cho các module cần kiểm tra.

Khi cycle xuất hiện, đừng chỉ chuyển một interface sang package khác để làm graph hết vòng. Hãy xem abstraction thuộc về consumer nào, capability nào cần công bố và liệu hai module có đang chia sẻ một trách nhiệm.

## 11. Bước 8 — Chạy test trong Gradle và CI

Architecture test chỉ bảo vệ ranh giới khi nó chạy thường xuyên và được dùng làm điều kiện merge.

### 11.1. Chạy local

Chạy toàn bộ test:

~~~bash
./gradlew test
~~~

Hoặc chạy riêng nhóm architecture:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

Nếu có nhiều class architecture test, dùng naming convention thống nhất hoặc tạo task riêng được nối vào lifecycle verification.

### 11.2. Ví dụ GitHub Actions

~~~yaml
name: Build and architecture checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run tests and architecture rules
        run: ./gradlew test
~~~

Ví dụ cần điều chỉnh Java version, action version và lệnh build theo repository. Trong cài đặt branch protection, đánh dấu job verify là required status check trước khi merge.

### 11.3. Khi nào nên tách task?

Nếu architecture test nhanh, chạy cùng unit test là lựa chọn đơn giản. Nếu test scan nhiều module và tốn thời gian, có thể tạo task riêng nhưng vẫn phải được gọi từ task verification hoặc required CI workflow.

Không để rule quan trọng chỉ chạy trên máy developer mà không có CI gate.

### 11.4. Giữ CI deterministic

Architecture test không nên gọi network, database production hoặc service ngoài. Nó nên phân tích class đã compile. Cùng một commit và toolchain nên tạo kết quả ổn định.

## 12. Bước 9 — Xử lý vi phạm legacy mà không tắt rule

Codebase hiện hữu có thể đã có dependency sai. Nếu bật tất cả rule thành required ngay lập tức, CI có thể thất bại trên mọi pull request.

### 12.1. Chụp baseline

Chạy rule trên nhánh chính và ghi nhận vi phạm hiện có. Phân loại:

- vi phạm nghiêm trọng cần sửa trước;
- vi phạm cũ có thể xử lý theo kế hoạch;
- ngoại lệ kiến trúc được chấp nhận;
- false positive do package pattern chưa đúng.

### 12.2. Chặn vi phạm mới

Có thể dùng baseline hoặc cơ chế kiểm tra diff để ngăn pull request thêm vi phạm mới. Đồng thời tạo issue có owner và milestone để giảm vi phạm cũ.

### 12.3. Ngoại lệ phải hẹp

Nếu một class cần dependency đặc biệt, hãy ghi lý do, owner và thời hạn review. Tránh exclude toàn package hoặc tắt toàn bộ rule.

### 12.4. Không biến baseline thành miễn trừ vĩnh viễn

Theo dõi số vi phạm còn lại và cập nhật baseline khi chúng được sửa. Một baseline không bao giờ giảm chỉ lưu giữ nợ kiến trúc mà không tạo tiến bộ.

## 13. Kiểm chứng rule bằng negative và positive cases

Một architecture test có thể pass vì rule không tìm thấy class nào, vì scan sai package hoặc vì điều kiện quá lỏng. Hãy kiểm chứng cả hai chiều.

### 13.1. Negative case

Tạo class trong package application import một class infrastructure. Kỳ vọng rule applicationMustNotDependOnInfrastructure thất bại.

### 13.2. Positive case

Tạo class application phụ thuộc domain hoặc port thuộc application. Kỳ vọng rule vẫn pass.

### 13.3. Kiểm tra package scan

Đặt một class fixture trong package module thực và xác nhận ArchUnit nhìn thấy nó. Nếu test sử dụng JavaClasses trực tiếp, có thể dùng ArchUnit test support để đánh giá rule trên tập class được dựng trong test.

### 13.4. Kiểm tra ngoại lệ

Nếu có exception được phép, xác nhận chỉ class hoặc package được chỉ định được miễn. Một class khác có cùng loại dependency vẫn phải bị phát hiện.

### 13.5. Kiểm tra khi package mới được thêm

Tạo một package module mới trong fixture và xác nhận rule áp dụng theo convention. Nếu rule liệt kê cứng từng module, cần cập nhật khi module mới xuất hiện; nếu pattern tổng quát, kiểm tra nó không vô tình quét package không thuộc phạm vi.

## 14. Bài tập tự thực hiện

Hãy hoàn thành các nhiệm vụ sau trên dự án thực hành hoặc một repository mẫu.

### Nhiệm vụ A — Vẽ dependency map

1. Liệt kê package domain, application, infrastructure và bootstrap.
2. Chỉ ra package public API của từng module.
3. Đánh dấu module nào được phép phụ thuộc module nào.
4. Ghi ít nhất ba dependency hiện tại có nguy cơ làm lộ implementation.

**Sản phẩm cần có:** một sơ đồ dependency và danh sách rule được nhóm thống nhất.

### Nhiệm vụ B — Viết rule cho hướng phụ thuộc

1. Tạo ArchitectureRulesTest.
2. Cấm domain phụ thuộc application và infrastructure.
3. Cấm domain phụ thuộc framework đã chọn.
4. Cấm application phụ thuộc infrastructure và provider SDK.
5. Chạy test và lưu kết quả.

**Sản phẩm cần có:** test tự động với tên rule diễn đạt rõ mục đích.

### Nhiệm vụ C — Bảo vệ internal package

1. Chọn Payments làm module provider.
2. Xác định package api và các package nội bộ.
3. Viết rule cấm Orders và Inventory truy cập Payments internals.
4. Tạo một class vi phạm để chứng minh test fail.
5. Sửa class đó để dùng public contract hoặc port.

**Sản phẩm cần có:** một test fail trước refactor và pass sau refactor.

### Nhiệm vụ D — Kiểm tra cycle

1. Thêm rule phát hiện dependency cycle.
2. Tạo hoặc xác định một cycle trong fixture.
3. Quan sát báo cáo cycle.
4. Đề xuất cách sửa dựa trên ownership của abstraction.

**Sản phẩm cần có:** rule và giải thích hướng refactor.

### Nhiệm vụ E — Đưa vào CI

1. Đảm bảo Gradle test chạy architecture test.
2. Thêm hoặc cập nhật CI workflow.
3. Đánh dấu check là required trước merge.
4. Tạo một pull request thử nghiệm chứa dependency vi phạm.
5. Xác nhận CI chặn merge và thông báo có thể hành động.

**Sản phẩm cần có:** pipeline report chứng minh rule được chạy trên pull request.

## 15. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
|---|---|
| Package map | Layer và module được xác định rõ |
| Dependency direction | Rule phát hiện domain/application phụ thuộc sai hướng |
| Internal access | Consumer không thể import package nội bộ Payments |
| Negative test | Dependency sai làm architecture test fail |
| Positive test | Dependency hợp lệ vẫn pass |
| Refactor | Consumer dùng port hoặc public contract |
| Cycle check | Dependency cycle được phát hiện nếu có |
| Build | Gradle chạy architecture test trong verification |
| CI | Required check chạy trên pull request |
| Ownership | Rule có tài liệu và người duy trì |

## 16. Đọc lỗi và khắc phục thường gặp

### 16.1. Test pass dù đã thêm dependency sai

Kiểm tra package scan, import option, source set và việc class đã được compile. Xác nhận rule đang chọn đúng package nguồn và package đích.

### 16.2. Rule fail quá nhiều class hợp lệ

Pattern có thể quá rộng hoặc layer được định nghĩa không đúng. Thu hẹp package pattern, bổ sung package bootstrap hoặc phân biệt integration adapter với application layer. Không thêm suppression hàng loạt.

### 16.3. Module mới không được kiểm tra

Nếu rule liệt kê cứng module Orders và Payments, module mới có thể nằm ngoài phạm vi. Cân nhắc package convention tổng quát hoặc kiểm tra build graph theo module.

### 16.4. Application không import infrastructure nhưng vẫn gọi implementation

Có thể dependency được tạo qua reflection, service locator hoặc tên class trong cấu hình. Architecture test dựa trên bytecode không phát hiện đầy đủ mọi dependency dạng chuỗi. Cần review cấu hình, context test và kiểm tra runtime.

### 16.5. Public API vẫn lộ ORM entity

Package rule chỉ xác nhận vị trí class. Hãy kiểm tra public signature và thêm rule hoặc API review để ngăn entity, SDK type hoặc exception nội bộ xuất hiện trong contract.

### 16.6. CI không chạy architecture test

Kiểm tra task test có dùng JUnit Platform, pattern test có được discover, job có chạy đúng module và required status check có được bật trong branch protection.

### 16.7. Test chạy chậm hoặc không ổn định

Giới hạn package scan, tránh import test classes không cần thiết, không kết nối hạ tầng ngoài và chia rule theo module nếu codebase lớn.

## 17. Giới hạn của kiểm tra tĩnh

ArchUnit kiểm tra dependency thể hiện trong bytecode như field, method signature, method call, annotation và inheritance. Nó không thể tự chứng minh mọi dependency lúc chạy.

Các trường hợp cần kiểm tra bổ sung:

- reflection hoặc dynamic class loading;
- Spring profile và bean condition;
- service locator hoặc registry;
- tên class và package nằm trong file cấu hình;
- SQL truy cập schema của module khác;
- HTTP, RPC hoặc message broker;
- shared cache hoặc file;
- dependency được nạp bởi plugin;
- quyền truy cập database và credential.

Kết hợp architecture test với context test, contract test, database permission, configuration review, tracing và kiểm thử tích hợp. Static rule là một lớp bảo vệ, không phải bằng chứng duy nhất về tính độc lập.

## 18. Checklist trước khi merge

- [ ] Domain không import application, infrastructure hoặc framework bị cấm.
- [ ] Application không phụ thuộc infrastructure implementation hoặc provider SDK.
- [ ] Consumer không truy cập package nội bộ của module khác.
- [ ] Public contract không làm lộ entity, repository hoặc SDK type.
- [ ] Adapter triển khai port và được lắp ráp tại composition root.
- [ ] Dependency cycle được kiểm tra.
- [ ] Negative case chứng minh rule phát hiện vi phạm.
- [ ] Positive case chứng minh dependency hợp lệ không bị chặn.
- [ ] Architecture test chạy trong Gradle verification.
- [ ] CI chạy test trên pull request và required check đã bật.
- [ ] Ngoại lệ có phạm vi, owner và thời hạn review.
- [ ] Các dependency động và truy cập dữ liệu lúc chạy được xem xét bổ sung.

## 19. Ghi nhớ

- Hãy định nghĩa hướng phụ thuộc và package ownership trước khi viết rule.
- Domain và application nên phụ thuộc abstraction phù hợp với nhu cầu của chúng.
- Consumer dùng public API hoặc port, không truy cập repository, entity và service nội bộ của provider.
- ArchUnit giúp biến quy tắc package và dependency thành test có thể chạy lặp lại.
- Kiểm chứng cả negative case lẫn positive case để tránh rule quá lỏng hoặc quá rộng.
- Composition root là nơi lắp ráp implementation cụ thể.
- CI cần chạy architecture test và dùng kết quả làm điều kiện merge.
- Legacy được xử lý bằng baseline và ngăn vi phạm mới, không tắt rule.
- Static analysis cần bổ sung bằng test cấu hình, contract, quyền dữ liệu và runtime observation.

Khi hoàn thành bài thực hành, repository có một bộ quy tắc có thể kiểm tra tự động cho hướng phụ thuộc và truy cập nội bộ. Mỗi pull request sẽ được kiểm tra theo cùng một chuẩn, giúp nhóm phát hiện sớm coupling mới và giữ khả năng thay thế implementation mà không làm consumer phụ thuộc vào chi tiết bên trong.
