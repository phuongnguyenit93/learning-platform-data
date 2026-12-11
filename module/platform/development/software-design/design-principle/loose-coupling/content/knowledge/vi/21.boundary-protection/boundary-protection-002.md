# Kiểm tra import giữa các package và mô-đun

Trong một codebase phát triển lâu dài, các package và mô-đun cần có ranh giới trách nhiệm rõ ràng. Một package có thể sở hữu quy tắc nghiệp vụ, package khác cung cấp adapter database, HTTP client hoặc giao diện người dùng. Nếu bất kỳ package nào cũng có thể import bất kỳ package nào, phụ thuộc sẽ lan rộng theo thời gian: domain biết framework, application gọi trực tiếp SDK của nhà cung cấp, adapter truy cập class nội bộ của module khác và các package hình thành vòng phụ thuộc.

Kiểm tra import giữa package và mô-đun là cách biến quy tắc kiến trúc thành điều kiện có thể tự động xác minh. Thay vì chỉ dựa vào review hoặc quy ước trong tài liệu, nhóm có thể kiểm tra rằng package domain không phụ thuộc infrastructure, module chỉ dùng API được công bố và dependency graph không có chu trình. Các kiểm tra này bảo vệ encapsulation, Dependency Inversion và khả năng thay đổi implementation mà không kéo theo nhiều phần của hệ thống.

Kiểm tra import không chỉ là tìm câu lệnh `import` trong file Java. Một phụ thuộc có thể xuất hiện qua kiểu tham số, kiểu trả về, kế thừa, annotation, generic, field, method call hoặc dependency được khai báo trong build. Cần chọn đúng mức kiểm tra: package-level, module-level và dependency graph ở cấp build.

Sau bài học này, bạn có thể:

- Xác định hướng phụ thuộc hợp lệ giữa domain, application và adapter.
- Phân biệt import trong mã nguồn với dependency thực tế giữa package/module.
- Phát hiện package cycle và module cycle.
- Viết architecture test để cấm các phụ thuộc không mong muốn.
- Dùng JPMS hoặc cấu hình build để giới hạn API được phép sử dụng.
- Đưa quy tắc kiến trúc vào CI và xử lý ngoại lệ có kiểm soát.

## 1. Vì sao phải kiểm tra import?

Giả sử một ứng dụng bán hàng có các khu vực:

- `domain`: Order, Customer, Money và các quy tắc nghiệp vụ.
- `application`: use case đặt hàng, port repository và payment gateway.
- `adapter`: triển khai repository bằng SQL, gọi payment provider hoặc nhận HTTP request.
- `bootstrap`: cấu hình và lắp ghép các implementation.

Một hướng phụ thuộc có thể được tổ chức như sau:

```mermaid
flowchart TD
    Bootstrap[Bootstrap / Composition root] --> Application[Application use cases]
    Bootstrap --> Adapters[Infrastructure adapters]
    Adapters --> Application
    Adapters --> Domain[Domain model]
    Application --> Domain
```

Domain không cần biết Spring, JDBC, REST hoặc SDK của nhà cung cấp. Application định nghĩa những port mà use case cần. Adapter triển khai các port đó và phụ thuộc vào hợp đồng do application/domain sở hữu. Bootstrap kết nối implementation cụ thể.

Nếu `domain.Order` import `org.springframework.stereotype.Component`, domain đã biết framework. Nếu `application.PlaceOrder` import trực tiếp `com.vendor.payment.PaymentSdk`, use case đã biết chi tiết nhà cung cấp. Nếu `domain` import `adapter.persistence.SqlOrderRepository`, hướng phụ thuộc bị đảo ngược và domain không còn độc lập.

Những phụ thuộc này có thể vẫn biên dịch và test chức năng bình thường. Vấn đề xuất hiện khi thay framework, thay database hoặc tái sử dụng domain trong một ứng dụng khác: thay đổi lan rộng qua các package đã import lẫn nhau.

## 2. Phân biệt import statement và dependency thực tế

Trong Java, câu lệnh `import` chủ yếu giúp tham chiếu tên kiểu ngắn hơn. Việc một file có `import` không phải lúc nào cũng tạo phụ thuộc runtime; ngược lại, code có thể dùng tên đầy đủ mà không có dòng import nhưng vẫn phụ thuộc vào kiểu đó.

Các quan hệ tạo dependency giữa package thường xuất hiện khi một class:

- Khai báo field hoặc parameter có kiểu thuộc package khác.
- Trả về kiểu từ package khác.
- Kế thừa class hoặc triển khai interface ở package khác.
- Dùng annotation hoặc generic type thuộc package khác.
- Gọi method hoặc truy cập member của class khác.
- Tạo instance của class cụ thể hoặc tham chiếu tới static member.

Ví dụ, cả hai đoạn sau đều phụ thuộc vào `com.vendor.payment.PaymentClient`:

```java
import com.vendor.payment.PaymentClient;

final class CheckoutService {
    private final PaymentClient client;
}
```

```java
final class CheckoutService {
    private final com.vendor.payment.PaymentClient client;
}
```

Đoạn thứ hai không có import statement nhưng vẫn có dependency. Vì vậy, kiểm tra kiến trúc nên phân tích bytecode hoặc dependency graph, không chỉ grep từ khóa `import`.

Ngoài dependency thể hiện trực tiếp trong bytecode, còn có phụ thuộc động qua reflection, class name trong cấu hình, service loading, resource file, expression của framework hoặc tên bean. Công cụ phân tích tĩnh có thể không phát hiện đầy đủ các quan hệ này; chúng cần quy tắc bổ sung hoặc integration test.

## 3. Xác định quy tắc phụ thuộc trước khi viết test

Không nên bắt đầu bằng một danh sách cấm import tùy ý. Trước tiên, xác định package/module nào sở hữu trách nhiệm và hướng phụ thuộc nào được phép.

Một ví dụ cho ứng dụng theo kiến trúc ports and adapters:

| Thành phần | Có thể phụ thuộc vào | Không nên phụ thuộc vào |
|---|---|---|
| Domain | Java platform và domain types liên quan | Spring, web framework, database driver, vendor SDK, adapter |
| Application | Domain và application ports | Controller, database implementation, framework-specific client |
| Adapter inbound | Application use cases/ports và framework nhận request | Chi tiết nội bộ không công bố của adapter khác |
| Adapter outbound | Port do application/domain sở hữu và thư viện hạ tầng cần thiết | Controller hoặc UI layer |
| Bootstrap/configuration | Các module cần để lắp ghép ứng dụng | Không nên chứa quy tắc nghiệp vụ cốt lõi |

Các quy tắc phải phù hợp với kiến trúc thực tế. Một dự án có thể cho phép application dùng một số annotation framework; dự án khác yêu cầu application hoàn toàn độc lập. Điều quan trọng là lựa chọn phải có chủ đích và được kiểm tra nhất quán.

## 4. Phát hiện package cycle

Package cycle xảy ra khi dependency tạo thành một vòng. Ví dụ:

```mermaid
flowchart LR
    Order[orders] --> Customer[customers]
    Customer --> Billing[billing]
    Billing --> Order
```

`orders` cần `customers`, `customers` cần `billing`, còn `billing` lại cần `orders`. Khi một package thay đổi, các package còn lại có thể phải thay đổi theo. Build graph khó phân tầng, unit test cần nhiều thành phần cùng lúc và việc tách module trở nên khó hơn.

Một vòng phụ thuộc thường chỉ ra một trong các vấn đề:

- Trách nhiệm bị đặt sai package.
- Hai khái niệm nghiệp vụ có quan hệ chặt nhưng chưa có hợp đồng chung phù hợp.
- Một abstraction cần được đưa về phía có nhu cầu sử dụng.
- Một use case điều phối đang bị chia nhỏ giữa các package.
- Các package đang dùng chung entity hoặc utility quá rộng.

Không nên phá vòng bằng cách chuyển mọi class vào một package `common`. Hãy xác định quan hệ nào thực sự cần thiết và đặt hợp đồng ở vị trí có quyền sở hữu phù hợp.

## 5. Kiểm tra quy tắc bằng ArchUnit

ArchUnit là thư viện Java dùng để kiểm tra kiến trúc thông qua bytecode. Nó cho phép viết các rule về package, layer, cycle, annotation và dependency như các test chạy trong build.

Ví dụ, cấm domain phụ thuộc adapter và Spring:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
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
    static final ArchRule domainMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..",
                "..infrastructure..",
                "org.springframework..",
                "jakarta.persistence.."
            );
}
```

Rule này kiểm tra dependency trong bytecode của các class được import. Nếu một class trong domain tham chiếu tới package adapter hoặc framework bị cấm, test sẽ thất bại và báo đường dependency gây vi phạm.

`ImportOption.DoNotIncludeTests` giúp rule tập trung vào mã production. Nếu dự án có generated code hoặc package đặc biệt, cần quyết định rõ có đưa chúng vào phạm vi phân tích hay không.

## 6. Kiểm tra chiều phụ thuộc giữa các layer

Ngoài denylist, có thể mô tả các layer và quy định layer nào được phép phụ thuộc vào layer nào.

Ví dụ:

```java
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@ArchTest
static final ArchRule applicationLayersFollowDependencyDirection =
    layeredArchitecture()
        .consideringAllDependencies()
        .layer("Domain").definedBy("..domain..")
        .layer("Application").definedBy("..application..")
        .layer("Adapter").definedBy("..adapter..")
        .whereLayer("Domain").mayNotAccessAnyLayer()
        .whereLayer("Application").mayOnlyAccessLayers("Domain")
        .whereLayer("Adapter").mayOnlyAccessLayers("Application", "Domain");
```

Rule này biểu diễn một mô hình cụ thể: domain độc lập; application chỉ gọi domain; adapter có thể gọi application port và domain model. Nếu dự án có `bootstrap` hoặc `shared-kernel`, hãy bổ sung layer và quy tắc tương ứng thay vì nới lỏng tất cả.

Một rule cần phản ánh hướng compile-time dependency. Trong Dependency Inversion, runtime control flow có thể đi từ application sang adapter thông qua interface/port, nhưng compile-time dependency vẫn hướng về abstraction do application sở hữu.

## 7. Kiểm tra package cycle bằng slices

ArchUnit có thể nhóm package thành slices và kiểm tra không có chu trình:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featurePackagesMustBeAcyclic =
    slices()
        .matching("com.acme.(*)..")
        .should()
        .beFreeOfCycles();
```

Pattern `com.acme.(*)..` chia các package con trực tiếp dưới `com.acme` thành slices. Ví dụ `com.acme.orders.service` và `com.acme.billing.model` là các nhóm khác nhau. Nếu cấu trúc package có nhiều tầng hoặc nhóm không đúng ý định, hãy điều chỉnh pattern để kiểm tra đúng ranh giới.

Khi rule phát hiện cycle, báo cáo thường cho biết các class tạo cạnh phụ thuộc. Hãy lần theo đường vòng và quyết định:

- Di chuyển abstraction về phía caller cần nó.
- Tách một use case điều phối ra khỏi các package đang gọi lẫn nhau.
- Đưa khái niệm thực sự dùng chung vào một module nhỏ có quyền sở hữu rõ.
- Thay phụ thuộc vào implementation bằng interface/port.
- Gộp hai package nếu chúng không có lý do tồn tại như hai boundary độc lập.

Không nên chỉ đổi tên package hoặc thêm một interface hình thức nếu implementation vẫn tạo ra dependency cycle ở nơi khác.

## 8. Cấm truy cập package nội bộ của module khác

Một module nên công bố một API nhỏ. Consumer chỉ được phụ thuộc vào package public đã xác định; các package nội bộ không phải contract ổn định.

Ví dụ module `orders` có:

```text
com.acme.orders.api
com.acme.orders.domain
com.acme.orders.internal.persistence
com.acme.orders.internal.mapping
```

Consumer khác có thể dùng `com.acme.orders.api`, nhưng không nên import `internal.persistence` hoặc `internal.mapping`. Nếu consumer dùng class nội bộ, thay đổi schema hoặc ORM có thể kéo theo sửa ở consumer.

Một rule có thể cấm package nội bộ:

```java
@ArchTest
static final ArchRule otherModulesMustNotUseOrdersInternals =
    noClasses()
        .that().resideOutsideOfPackage("com.acme.orders..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "com.acme.orders.internal.."
        );
```

Đồng thời, API công khai nên đủ để consumer hoàn thành nhu cầu hợp lệ. Nếu mọi consumer đều phải import `internal` để làm việc, có thể API module đang thiếu một capability cần thiết hoặc boundary được chia chưa đúng.

## 9. Kiểm tra annotation và framework leakage

Framework annotation cũng là dependency. Ví dụ, `@Entity`, `@Autowired`, `@Transactional` hoặc `@RestController` có thể kéo framework vào package không nên biết framework.

Một số dự án chấp nhận annotation Spring ở application layer để đơn giản cấu hình; dự án khác yêu cầu domain/application thuần Java. Quy tắc nên nêu chính xác annotation hoặc package nào bị cấm ở layer nào.

Ví dụ, cấm domain dùng annotation persistence:

```java
@ArchTest
static final ArchRule domainMustNotUsePersistenceAnnotations =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().beAnnotatedWith("jakarta.persistence.Entity");
```

Với annotation nằm trên field/method hoặc meta-annotation, cần chọn API ArchUnit phù hợp để kiểm tra đúng vị trí. Đừng giả định cấm annotation trên class sẽ tự động kiểm tra mọi dạng framework usage.

Một hướng khác là dùng custom rule hoặc kiểm tra package dependency tới namespace framework. Điều này rộng hơn nhưng có thể cấm cả những API được phép. Hãy chọn mức hẹp nhất phản ánh quy tắc kiến trúc.

## 10. Kiểm tra ở cấp mô-đun bằng Java Platform Module System

Package convention và ArchUnit kiểm tra quan hệ class/package. Java Platform Module System (JPMS) bổ sung ranh giới ở cấp module với `module-info.java`.

Ví dụ module domain chỉ export package model công khai:

```java
module com.acme.orders.domain {
    exports com.acme.orders.domain.model;
}
```

Module application khai báo cần domain và export port:

```java
module com.acme.orders.application {
    requires com.acme.orders.domain;
    exports com.acme.orders.application.port;
}
```

Module persistence adapter phụ thuộc vào application port và domain:

```java
module com.acme.orders.persistence {
    requires com.acme.orders.domain;
    requires com.acme.orders.application;
}
```

JPMS giúp kiểm soát module nào đọc module nào và package nào được export. Package không được export không thể được module khác truy cập theo cách thông thường, dù class có thể là `public`.

JPMS không thay thế mọi architecture test. Nó không diễn đạt đầy đủ quy tắc package nội bộ trong cùng một module, semantics nghiệp vụ hoặc dependency động qua reflection/configuration. Một ứng dụng có thể dùng JPMS cùng ArchUnit để bảo vệ cả module boundary lẫn package boundary.

## 11. `exports`, `opens` và quyền truy cập reflection

Trong `module-info.java`:

- `exports` công bố package để module khác truy cập các kiểu public trong package đó.
- `opens` cho phép framework/reflection truy cập sâu vào package, thường cần cho serialization, dependency injection hoặc ORM.
- `requires` khai báo module dependency.
- `requires transitive` truyền yêu cầu đọc module sang consumer; chỉ dùng khi API public của module thực sự làm lộ kiểu từ module được yêu cầu.

Không nên export toàn bộ package chỉ để một consumer truy cập một class nội bộ. Hãy tạo API nhỏ và chỉ export package cần thiết. Cũng không nên mở toàn bộ module bằng `open module` nếu chỉ một vài package cần reflection; mở phạm vi hẹp giúp giữ encapsulation.

Nếu framework cần reflection vào entity hoặc constructor, cấu hình `opens` có thể là ngoại lệ hợp lệ ở module adapter/persistence. Ghi rõ lý do và giữ quyền mở ở nơi sở hữu hạ tầng, không lan sang domain nếu không cần.

## 12. Kiểm tra dependency graph của build tool

Ranh giới package có thể đúng nhưng build module vẫn phụ thuộc sai. Ví dụ, module `orders-domain` khai báo dependency vào `orders-adapter-jpa` trong Gradle dù code hiện tại chưa import class adapter. Dependency đó vẫn cho phép module domain sử dụng adapter trong tương lai và làm graph build sai hướng.

Với Gradle multi-project, cấu trúc có thể là:

```text
settings.gradle
orders-domain/
orders-application/
orders-adapter-persistence/
orders-bootstrap/
```

Các dependency nên được khai báo theo hướng:

```kotlin
// orders-application/build.gradle.kts
dependencies {
    implementation(project(":orders-domain"))
}

// orders-adapter-persistence/build.gradle.kts
dependencies {
    implementation(project(":orders-domain"))
    implementation(project(":orders-application"))
}

// orders-bootstrap/build.gradle.kts
dependencies {
    implementation(project(":orders-application"))
    implementation(project(":orders-adapter-persistence"))
}
```

Module domain không khai báo dependency tới application hoặc adapter. Bootstrap lắp ghép các module. Nếu dùng Maven multi-module, nguyên tắc tương tự áp dụng qua dependency khai báo giữa các artifact/module.

Phân biệt `api` và `implementation` trong Gradle cũng quan trọng. `api` làm dependency trở thành một phần compile API mà consumer có thể nhìn thấy; `implementation` giữ dependency nội bộ hơn. Không dùng `api` mặc định cho mọi thư viện vì điều đó làm tăng coupling bắc cầu.

## 13. Package boundary và module boundary không giống nhau

Package là nhóm namespace của class. Module ở cấp build hoặc JPMS có thể chứa nhiều package và kiểm soát dependency giữa các nhóm lớn hơn.

| Phạm vi | Câu hỏi kiểm tra | Công cụ/cơ chế |
|---|---|---|
| Class | Class nào tham chiếu class nào? | Bytecode analysis, IDE dependency graph |
| Package | Package nào phụ thuộc package nào? Có cycle không? | ArchUnit, package rules |
| Build module | Project/artifact nào khai báo dependency vào project nào? | Gradle/Maven dependency graph và build rules |
| JPMS module | Module nào `requires` module nào, package nào `exports`? | `module-info.java`, compiler/module runtime |
| Runtime dynamic | Reflection, plugin hoặc config nạp thành phần nào? | Integration test, startup validation, runtime diagnostics |

Một dự án có thể có một Gradle project chứa nhiều package, hoặc một Gradle project tương ứng với một JPMS module. Không nên dùng từ “module” mà không xác định đang nói đến module build, JPMS hay module nghiệp vụ.

## 14. Cho phép dependency qua abstraction, không qua implementation

Một package application có thể cần lưu đơn hàng. Nếu nó import `JpaOrderRepository`, application bị ràng buộc vào JPA. Thay vào đó, application sở hữu port:

```java
package com.acme.orders.application.port;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Adapter triển khai port:

```java
package com.acme.orders.adapter.persistence;

final class JpaOrderRepository implements OrderRepository {
    // Chuyển đổi domain object và persistence entity.
}
```

Architecture rule cho phép adapter phụ thuộc application port, nhưng cấm application phụ thuộc adapter. Đây là cách kiểm tra Dependency Inversion ở mức package.

Không nên tạo interface cho mọi class chỉ để thỏa một rule. Abstraction có giá trị khi nó thể hiện capability mà caller cần, che giấu biến thể hoặc bảo vệ một boundary có lý do thay đổi độc lập.

## 15. Xử lý package dùng chung và shared kernel

Một package `common` hoặc `shared` thường phát triển thành nơi chứa đủ loại class. Khi mọi package đều import nó, thay đổi ở `common` có thể ảnh hưởng toàn hệ thống.

Trước khi cho phép import shared package, hãy xác định:

- Nó chứa khái niệm ổn định, thực sự dùng chung hay chỉ là nơi đặt class chưa biết thuộc về đâu?
- Có phụ thuộc vào framework hoặc adapter cụ thể không?
- API có nhỏ và có owner không?
- Có dependency cycle ẩn qua package shared không?
- Có thể thay bằng value object/domain concept nằm trong module sở hữu phù hợp không?

Một shared kernel có thể hợp lý khi nhiều bounded context thực sự chia sẻ một số khái niệm và cùng quản lý hợp đồng đó. Nó cần owner, quy tắc versioning và kiểm thử riêng. Đừng cho phép mọi package import mọi thứ từ `common` như một ngoại lệ chung.

## 16. Ngoại lệ kiến trúc cần được quản lý

Trong dự án thực tế có thể có dependency ngoại lệ: module migration cần biết schema database, adapter cần annotation framework, generated source cần runtime library. Không nên tắt toàn bộ architecture rule vì một ngoại lệ.

Một ngoại lệ tốt cần:

- Có phạm vi package/class cụ thể.
- Có lý do kỹ thuật hoặc nghiệp vụ rõ.
- Có owner chịu trách nhiệm.
- Có thời hạn hoặc điều kiện xem xét lại nếu là giải pháp tạm.
- Không mở rộng quyền import cho các package khác.
- Có test chứng minh ngoại lệ không phá các boundary quan trọng.

Ví dụ, cho phép `com.acme.orders.adapter.persistence` dùng `jakarta.persistence` là hợp lý; cho phép toàn bộ `com.acme.orders..` dùng mọi package `org.springframework..` có thể quá rộng nếu domain và application cần độc lập framework.

Nếu dùng ignore pattern trong ArchUnit, hãy giới hạn đúng class/package và giải thích trong code. Một danh sách ignore không có owner sẽ dần trở thành lối thoát làm rule mất tác dụng.

## 17. Tránh false positive và rule quá rộng

Architecture test cần cân bằng giữa bảo vệ boundary và khả năng phát triển. Một rule quá rộng có thể:

- Cấm dependency tiêu chuẩn cần thiết như `java.time` hoặc `java.util`.
- Cấm toàn bộ annotation framework dù một số annotation được kiến trúc cho phép.
- Quét generated code hoặc test fixture không thuộc phạm vi.
- Coi mọi package con là một slice riêng dù chúng cùng một feature.
- Bắt các dependency vô hại trong API công khai mà không phân biệt implementation.

Để giảm false positive:

- Bắt đầu với một rule cụ thể cho boundary quan trọng nhất.
- Chỉ rõ package production được phân tích.
- Dùng allowlist nhỏ cho namespace được phép.
- Chạy rule trên codebase hiện tại và đọc từng violation trước khi bật chế độ bắt buộc.
- Không bỏ qua toàn bộ package chỉ vì một class vi phạm.
- Tách rule về dependency, annotation, naming và cycle để báo cáo dễ hiểu.

Một architecture rule tốt giải thích được tại sao dependency bị cấm và gợi ý hướng sửa, thay vì chỉ tạo một lỗi build khó hiểu.

## 18. Đưa architecture test vào CI

Quy tắc import chỉ có tác dụng khi chạy tự động trong quy trình build. Có thể đặt ArchUnit test trong test source set và chạy cùng unit test:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<version>")
}
```

Version trong ví dụ cần được quản lý qua version catalog/BOM hoặc dependency policy của dự án. Không sao chép placeholder `<version>` vào build mà không thay bằng version được chọn.

Trong CI, architecture tests nên chạy ở pull request và branch chính. Khi rule thất bại:

1. Đọc dependency path để xác định class gây vi phạm.
2. Xác nhận rule có phản ánh boundary đã thống nhất không.
3. Sửa hướng phụ thuộc, di chuyển abstraction hoặc thay implementation bằng port.
4. Nếu cần ngoại lệ, ghi phạm vi và lý do rõ ràng.
5. Chạy lại test và kiểm tra không tạo cycle mới ở package khác.

Không nên chỉ cập nhật rule để chấp nhận code vừa thêm nếu chưa xem xét tác động kiến trúc. Rule là một phần của quyết định thiết kế và cần được review như code production.

## 19. Ví dụ tổng hợp: ngăn domain import Spring và JPA

Giả sử package domain có:

```java
package com.acme.orders.domain;

import jakarta.persistence.Entity;
import org.springframework.stereotype.Component;

@Entity
@Component
public class Order {
    // Domain state and behavior.
}
```

Class này phụ thuộc trực tiếp vào JPA và Spring. Nếu mục tiêu là domain thuần, có thể tách persistence entity trong adapter và ánh xạ giữa entity với domain object:

```java
package com.acme.orders.adapter.persistence;

@Entity
class OrderEntity {
    // Database-specific mapping.
}
```

Domain model không cần annotation framework:

```java
package com.acme.orders.domain;

public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Chỉ đơn nháp mới được xác nhận");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

Sau khi tách, architecture test có thể cấm domain tham chiếu `jakarta.persistence..`, `org.springframework..` và `..adapter..`. Adapter chịu trách nhiệm mapping; domain sở hữu invariant nghiệp vụ. Việc thay JPA hoặc Spring không buộc domain thay đổi theo.

## 20. Quy trình xây dựng bộ kiểm tra import

Khi bắt đầu bảo vệ boundary trong một module, hãy thực hiện:

1. **Vẽ package/module map.** Liệt kê domain, application, inbound/outbound adapter, bootstrap và shared code.
2. **Ghi hướng phụ thuộc hợp lệ.** Xác định package nào được phép biết package nào và lý do.
3. **Chọn phạm vi kiểm tra.** Phân biệt package rule, build module dependency và JPMS module.
4. **Viết rule nhỏ trước.** Bắt đầu bằng cấm domain phụ thuộc adapter/framework và cấm package cycle.
5. **Chạy trên code hiện tại.** Đọc từng violation, xác định lỗi thật hay ngoại lệ hợp lệ.
6. **Sửa dependency gốc.** Đưa port về phía caller, di chuyển adapter hoặc tách use case điều phối.
7. **Bổ sung module encapsulation.** Dùng Gradle/Maven dependency direction hoặc JPMS exports/requires nếu phù hợp.
8. **Quản lý ngoại lệ.** Ghi rõ owner, phạm vi và điều kiện xem xét lại.
9. **Chạy trong CI.** Bảo đảm mọi pull request đều kiểm tra các quy tắc kiến trúc.
10. **Duy trì quy tắc.** Khi kiến trúc thay đổi, cập nhật sơ đồ, rule và test cùng nhau; không nới lỏng rule chỉ để build xanh.

## Ghi nhớ

Kiểm tra import giữa package và mô-đun giúp biến hướng phụ thuộc thành quy tắc có thể xác minh tự động. Hãy phân biệt import statement với dependency thực tế trong bytecode, xác định package/module nào sở hữu hợp đồng và kiểm tra domain/application không phụ thuộc vào adapter hoặc framework ngoài phạm vi cho phép. ArchUnit có thể kiểm tra layer, package cycle, annotation và truy cập package nội bộ; Gradle/Maven kiểm soát dependency giữa build modules; JPMS kiểm soát `requires`, `exports` và `opens`. Các cơ chế này bổ sung cho nhau và không tự phát hiện mọi dependency động qua reflection/configuration. Rule cần đủ cụ thể, có ngoại lệ được quản lý và chạy trong CI. Khi phát hiện vi phạm, sửa hướng phụ thuộc ở gốc bằng port, adapter hoặc phân chia trách nhiệm phù hợp để giữ boundary rõ và giảm tác động dây chuyền khi thay đổi.
