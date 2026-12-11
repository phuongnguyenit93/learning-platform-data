# Chuyển quy tắc phụ thuộc thành điều kiện kiểm tra được

## Mục tiêu bài học

Các quy tắc kiến trúc thường được viết trong tài liệu hoặc truyền đạt qua review: domain không phụ thuộc framework, module ứng dụng không gọi thẳng adapter hạ tầng, các feature không tạo vòng phụ thuộc và implementation cụ thể không được lọt vào API công khai. Nếu những quy tắc này chỉ tồn tại dưới dạng lời nhắc, chúng dễ bị quên khi dự án phát triển hoặc khi người mới thêm một lớp tiện lợi.

Một quy tắc phụ thuộc có giá trị khi nhóm có thể xác định chính xác điều gì được phép, điều gì bị cấm và cách phát hiện vi phạm. Ta có thể chuyển quy tắc đó thành kiểm tra tự động chạy trong test hoặc build, để mỗi thay đổi đều được đánh giá theo cùng một tiêu chuẩn.

Trong thiết kế liên kết lỏng (Loose Coupling), kiểm tra kiến trúc bảo vệ hướng phụ thuộc, ranh giới module, encapsulation và hợp đồng cộng tác trước khi coupling không mong muốn lan rộng. Sau bài học, bạn có thể:

- Viết một quy tắc phụ thuộc dưới dạng điều kiện rõ ràng, có phạm vi và ngoại lệ.
- Chọn loại kiểm tra phù hợp: architecture test, compile-time module boundary, dependency graph hoặc contract test.
- Dùng ArchUnit để kiểm tra package, layer, dependency direction và chu trình.
- Dùng package visibility hoặc Java Platform Module System (JPMS) để giới hạn quyền truy cập.
- Tích hợp kiểm tra kiến trúc vào Maven/Gradle và CI.
- Xử lý vi phạm có chủ đích, tránh allowlist vô hạn và tránh quy tắc quá mong manh.

## 1. Vì sao quy tắc kiến trúc cần được thực thi?

Giả sử nhóm thống nhất rằng `domain` không được phụ thuộc Spring hoặc adapter database. Ban đầu mọi người tuân thủ. Sau đó một developer thêm annotation Spring vào entity vì muốn dùng một tiện ích có sẵn. Một thay đổi khác import repository JPA trực tiếp vào domain service để tiết kiệm thời gian.

Mỗi thay đổi riêng lẻ có thể chạy được. Nhưng dần dần domain bị gắn với framework và hạ tầng. Khi đổi ORM, framework hoặc cách triển khai, nhiều lớp nghiệp vụ bị ảnh hưởng.

Một quy tắc kiến trúc nên được chuyển từ câu nói chung thành điều kiện có thể đánh giá:

> Mọi class trong package `..domain..` không được phụ thuộc vào package `..adapter..`, `org.springframework..` hoặc `jakarta.persistence..`.

Điều kiện này xác định:

- **Đối tượng được kiểm tra:** class thuộc domain.
- **Quan hệ cần phát hiện:** dependency từ domain đến một kiểu khác.
- **Phạm vi bị cấm:** adapter, Spring và JPA.
- **Kết quả mong muốn:** build/test thất bại nếu có dependency bị cấm.

Khi quy tắc đã rõ, công cụ có thể kiểm tra nó trên mã nguồn hoặc bytecode sau mỗi thay đổi.

### 1.1. Quy tắc kiến trúc khác với convention

Convention giúp code nhất quán, ví dụ đặt tên class theo hậu tố `Service`. Quy tắc kiến trúc bảo vệ một bất biến quan trọng của cấu trúc, ví dụ domain không gọi adapter.

Không phải mọi convention đều cần một test. Hãy ưu tiên tự động hóa những quy tắc mà vi phạm sẽ làm tăng coupling, tạo chu trình, phá encapsulation hoặc làm thay đổi một ranh giới quan trọng.

### 1.2. Architecture fitness function

Một kiểm tra kiến trúc chạy tự động và liên tục thường được gọi là *architecture fitness function*. Nó đánh giá một thuộc tính kiến trúc theo tiêu chí có thể đo hoặc kiểm tra được.

Ví dụ:

- không có dependency ngược từ domain sang infrastructure;
- không có chu trình giữa các feature package;
- controller không truy cập trực tiếp database adapter;
- public API của module không để lộ kiểu từ SDK vendor;
- package nội bộ không bị module khác import;
- chỉ một composition root được phép khởi tạo implementation hạ tầng.

Fitness function không thay thế tư duy thiết kế. Nó bảo vệ các quyết định đã được nhóm thống nhất và phát hiện sớm khi code đi lệch khỏi quyết định đó.

## 2. Chuyển câu nguyên tắc thành điều kiện kiểm tra

Một quy tắc tốt cần đủ cụ thể để một người khác có thể viết cùng một phép kiểm tra mà không phải đoán ý định.

### 2.1. Mẫu chuyển đổi

Hãy mô tả quy tắc bằng các phần sau:

1. **Subject:** thành phần nào chịu quy tắc? Ví dụ domain package hoặc module `orders-api`.
2. **Relation:** quan hệ nào được xét? Ví dụ import, gọi method, kế thừa, annotation, truy cập field hoặc khai báo dependency.
3. **Target:** thành phần nào được phép hoặc bị cấm? Ví dụ adapter, framework hoặc SDK vendor.
4. **Direction:** chiều phụ thuộc được cho phép là gì?
5. **Scope:** quy tắc áp dụng ở module, package, source set hay toàn repository?
6. **Exception:** ngoại lệ nào thực sự cần thiết, ai phê duyệt và khi nào xem xét lại?
7. **Failure behavior:** vi phạm làm test fail, build fail hay chỉ tạo cảnh báo?

Ví dụ:

| Câu nguyên tắc | Điều kiện kiểm tra được |
|---|---|
| Domain độc lập với framework | Class trong `..domain..` không phụ thuộc `org.springframework..` hoặc `jakarta.persistence..` |
| Application gọi qua port | Class trong `..application..` không phụ thuộc `..adapter..` |
| Feature không tạo chu trình | Các slice feature trong `com.acme..` không có dependency cycle |
| Controller không truy cập persistence | Class trong `..web..` không phụ thuộc `..persistence..` |
| SDK vendor chỉ nằm ở adapter | Chỉ package `..adapter.payment..` được phụ thuộc `com.vendor.payment..` |
| Implementation không lọt vào API | Public signature của module contract không tham chiếu package implementation |

### 2.2. Viết quy tắc theo hướng cho phép

Quy tắc phủ định như “không được phụ thuộc lung tung” rất khó kiểm tra. Một allowlist có thể dễ hiểu hơn:

- Domain được phụ thuộc domain và thư viện chuẩn đã duyệt.
- Application được phụ thuộc domain và application port.
- Adapter được phụ thuộc application port và thư viện vendor cần thiết.
- Web entry point được gọi application use case.

Allowlist cần được giữ đủ nhỏ. Nếu thêm mọi package vào danh sách được phép chỉ để test xanh, kiểm tra sẽ mất ý nghĩa.

### 2.3. Xác định loại dependency cần kiểm tra

Không phải mọi quan hệ đều là import. Một lớp có thể phụ thuộc vào kiểu khác qua:

- field hoặc constructor parameter;
- method parameter hoặc return type;
- method call hoặc static call;
- extends/implements;
- annotation và generic type;
- reflection, service loader hoặc cấu hình runtime;
- dependency được khai báo trong Maven/Gradle;
- module được nạp bằng plugin hoặc classloader.

Chọn công cụ dựa trên loại quan hệ. Kiểm tra bytecode có thể phát hiện nhiều quan hệ tĩnh nhưng không nhất thiết nhìn thấy mọi dependency được tạo qua reflection hoặc cấu hình ngoài mã nguồn.

## 3. Chọn cơ chế thực thi phù hợp

Có nhiều lớp bảo vệ. Không cần dùng một công cụ cho tất cả.

| Cơ chế | Kiểm tra điều gì? | Thời điểm phát hiện | Phù hợp khi |
|---|---|---|---|
| Java visibility/package-private | Ai được truy cập class/member | Compile time | Muốn ẩn implementation trong package/module |
| JPMS `module-info.java` | Module nào được đọc hoặc package nào được export | Compile/link/runtime module resolution | Ứng dụng chia thành Java modules thực sự |
| ArchUnit | Dependency giữa class/package/layer/slice | Test/build | Muốn kiểm tra kiến trúc trên code hiện có |
| Maven/Gradle dependency constraints | Module được khai báo phụ thuộc artifact nào | Dependency resolution/build | Muốn ngăn dependency ngoài phạm vi hoặc version không phù hợp |
| Contract/API test | Hành vi và schema tại ranh giới cộng tác | Test/CI | Muốn bảo vệ hợp đồng giữa consumer và provider |
| Static analysis/custom rule | Pattern hoặc cấu trúc source cụ thể | Analysis/build | Cần kiểm tra quy tắc không được công cụ kiến trúc hỗ trợ trực tiếp |

Các cơ chế này bổ sung cho nhau. Ví dụ, ArchUnit có thể phát hiện dependency sai trong bytecode; package-private có thể ngăn class khác package truy cập trực tiếp; JPMS có thể chặn module chưa được đọc hoặc package chưa export.

## 4. Kiểm tra dependency direction bằng ArchUnit

ArchUnit là thư viện Java cho phép viết test về kiến trúc dựa trên bytecode đã biên dịch. Nó có thể kiểm tra package, layer, annotation, inheritance, dependency và các slice.

### 4.1. Thêm ArchUnit vào test scope

Với Gradle:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:${archunitVersion}")
}
```

Với Maven:

```xml
<dependency>
  <groupId>com.tngtech.archunit</groupId>
  <artifactId>archunit-junit5</artifactId>
  <version>${archunit.version}</version>
  <scope>test</scope>
</dependency>
```

ArchUnit là công cụ kiểm tra cấu trúc trong test. Không đưa nó vào dependency runtime của ứng dụng production chỉ để chạy architecture test.

### 4.2. Cấm domain phụ thuộc infrastructure và framework

Giả sử package của ứng dụng có cấu trúc:

```text
com.acme.orders
  domain
  application
  adapter
  web
```

Có thể viết:

```java
package com.acme.orders;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.orders")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnAdaptersOrFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..",
                "..web..",
                "org.springframework..",
                "jakarta.persistence.."
            );
}
```

Quy tắc diễn đạt trực tiếp: không class nào trong domain được phụ thuộc vào adapter, web, Spring hoặc JPA. Nếu ai thêm một import, field, method call hoặc quan hệ kiểu làm phát sinh dependency bị cấm, architecture test sẽ báo vi phạm.

`@AnalyzeClasses` xác định phạm vi bytecode cần phân tích. Hãy đặt package root đủ rộng để bao gồm mọi class thuộc module cần bảo vệ, nhưng không rộng đến mức kéo cả thư viện bên ngoài vào phạm vi phân tích ngoài ý muốn.

### 4.3. Ngăn application gọi thẳng adapter

```java
@ArchTest
static final ArchRule applicationMustUsePorts =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter..");
```

Nếu application cần lưu đơn hàng, nó nên gọi một port như `OrderRepository`. Adapter JPA triển khai port đó và được lắp ở composition root. Quy tắc này bảo vệ chiều phụ thuộc: application biết abstraction, adapter biết application contract.

### 4.4. Cấm một feature phụ thuộc feature khác ngoài API công khai

Ví dụ package feature:

```text
com.acme.shop
  catalog
  ordering
  payment
```

Một quy tắc có thể cấm `ordering` phụ thuộc trực tiếp implementation nội bộ của `payment`:

```java
@ArchTest
static final ArchRule orderingMustNotUsePaymentInternals =
    noClasses()
        .that().resideInAPackage("..ordering..")
        .should().dependOnClassesThat()
        .resideInAPackage("..payment.internal..");
```

Nếu `ordering` cần chức năng thanh toán, nó nên phụ thuộc vào contract công khai như `PaymentPort` hoặc `PaymentServiceApi`. Không nên import class helper, repository hoặc SDK implementation nằm trong package nội bộ.

## 5. Kiểm tra chu trình phụ thuộc

Một chu trình giữa package hoặc feature làm cho các thành phần khó thay đổi độc lập. Nếu A phụ thuộc B và B lại phụ thuộc A, việc tách module hoặc kiểm thử một phía thường trở nên khó hơn.

### 5.1. Quy tắc không có cycle giữa các slice

ArchUnit có thể chia package thành các slice và kiểm tra chúng không tạo chu trình:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featureSlicesMustBeAcyclic =
    slices()
        .matching("com.acme.shop.(*)..")
        .should().beFreeOfCycles();
```

Pattern `(*)` đặt tên slice theo package con đầu tiên sau `com.acme.shop`. Hãy điều chỉnh pattern theo cấu trúc thực tế. Nếu đặt pattern quá rộng hoặc quá hẹp, test có thể nhóm sai package hoặc bỏ sót feature.

### 5.2. Hiểu nguyên nhân thay vì chỉ xóa import

Khi test phát hiện A phụ thuộc B và B phụ thuộc A, hãy tìm lý do nghiệp vụ:

- hai module đang chia sẻ một abstraction nhưng abstraction bị đặt sai chỗ;
- một module gọi ngược để lấy dữ liệu mà nó thực sự cần qua port;
- hai feature đang cùng sở hữu một khái niệm;
- một package chứa cả API công khai lẫn implementation nội bộ;
- dependency chỉ tồn tại để tiện gọi một helper.

Các hướng xử lý thường gặp:

1. Tách contract dùng chung thành module nhỏ có ownership rõ.
2. Đưa interface/port về phía consumer cần abstraction.
3. Dùng event khi hai feature cần phản ứng với thay đổi nhưng không cần gọi trực tiếp.
4. Gộp hai phần nếu chúng thực sự thuộc cùng một trách nhiệm và không có ranh giới ổn định.
5. Ẩn implementation và chỉ export API cần thiết.

Không nên tạo một `common` hoặc `shared` package tổng hợp mọi kiểu chỉ để làm test xanh. Package đó dễ trở thành điểm phụ thuộc tập trung mới.

## 6. Kiểm tra layer và quyền truy cập

Một kiến trúc nhiều layer thường có chiều phụ thuộc rõ:

```mermaid
flowchart TD
    W[Web / Entry Point] --> A[Application Use Cases]
    A --> D[Domain Model and Ports]
    I[Infrastructure Adapters] --> D
    I --> A
```

Ví dụ, web gọi application; application điều phối domain và port; infrastructure triển khai port. Domain không biết web hoặc infrastructure.

### 6.1. Chuyển layer thành rule

Có thể kiểm tra các điều kiện nhỏ, dễ đọc:

```java
@ArchTest
static final ArchRule domainMustNotDependOnWeb =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat().resideInAPackage("..web..");

@ArchTest
static final ArchRule applicationMustNotDependOnWeb =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat().resideInAPackage("..web..");
```

Một số nhóm thích dùng `layeredArchitecture()` để khai báo toàn bộ layer trong một rule. Dù dùng API nào, hãy viết rõ chiều truy cập và tránh để tên layer che khuất quan hệ thực tế.

### 6.2. Kiểm tra controller không truy cập persistence

```java
@ArchTest
static final ArchRule webMustCallApplicationInsteadOfPersistence =
    noClasses()
        .that().resideInAPackage("..web..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..persistence..", "..adapter.repository..");
```

Rule này giữ cho controller tập trung vào HTTP mapping và chuyển yêu cầu sang application use case. Nếu controller tự tạo query hoặc gọi repository, transport layer sẽ gắn với persistence detail.

## 7. Kiểm tra implementation không lọt qua public boundary

Một module có thể có package API và package implementation:

```text
com.acme.payment
  api
    PaymentPort.java
    PaymentResult.java
  internal
    StripePaymentAdapter.java
    StripeResponseMapper.java
```

Consumer chỉ nên biết `PaymentPort` và `PaymentResult`. Nếu public method trả về `StripeResponse`, chi tiết vendor đã lọt qua boundary dù class implementation được đặt trong package `internal`.

### 7.1. Kiểm tra dependency vào package internal

```java
@ArchTest
static final ArchRule consumersMustNotDependOnPaymentInternals =
    noClasses()
        .that().resideOutsideOfPackage("..payment.internal..")
        .should().dependOnClassesThat()
        .resideInAPackage("..payment.internal..");
```

Ý tưởng là mọi consumer bên ngoài implementation đều không được phụ thuộc package nội bộ. Cần kiểm tra pattern package có đúng với cấu trúc thật và không vô tình cấm chính package API hợp lệ.

### 7.2. Visibility là một hàng rào bổ sung

Nếu class chỉ cần dùng trong cùng package, hãy dùng package-private thay vì `public`:

```java
package com.acme.payment.internal;

final class StripeResponseMapper {
    PaymentResult toResult(StripeResponse response) {
        // Chuyển kiểu vendor thành contract nội bộ.
        return new PaymentResult(response.reference(), response.approved());
    }
}
```

Package-private giúp compiler ngăn class từ package khác gọi trực tiếp mapper. Không cần dựa hoàn toàn vào convention đặt tên `internal`.

### 7.3. Kiểm tra API bằng dependency rule và API review

Architecture test có thể kiểm tra package dependency, nhưng một API review vẫn cần xem public signature, generic type, annotation, exception và serialized schema. Một class nội bộ có thể không được import trực tiếp nhưng vẫn bị lộ qua public return type hoặc reflection metadata.

## 8. Dùng JPMS để bảo vệ ranh giới module ở compile time

Java Platform Module System (JPMS) cung cấp `module-info.java` để khai báo module đọc module nào và package nào được export. Nó bổ sung một hàng rào ở cấp module, ngoài các rule dựa trên package.

Ví dụ module domain:

```java
module com.acme.orders.domain {
    exports com.acme.orders.domain.model;
    exports com.acme.orders.domain.port;
}
```

Module application đọc domain:

```java
module com.acme.orders.application {
    requires com.acme.orders.domain;
    exports com.acme.orders.application.api;
}
```

Module infrastructure triển khai port:

```java
module com.acme.orders.infrastructure {
    requires com.acme.orders.domain;
    requires com.acme.orders.application;
}
```

Chỉ các package được `exports` mới là API module thông thường dành cho module khác. Package không export được giữ kín ở mức module, trừ các cơ chế mở/reflection được cấu hình riêng.

### 8.1. `exports` và `opens` khác nhau

- `exports` cho phép module khác truy cập public types trong package theo quy tắc module system.
- `opens` cho phép reflection sâu vào package trong các trường hợp được cấu hình.

Framework như Spring có thể cần reflection để tạo bean, proxy hoặc bind dữ liệu. Khi dùng JPMS, hãy mở đúng package cho đúng module cần thiết thay vì mở toàn bộ module một cách rộng rãi.

### 8.2. Khi nào JPMS phù hợp?

JPMS hữu ích khi hệ thống thực sự được tổ chức thành Java modules và nhóm muốn compile-time enforcement ở ranh giới module. Với ứng dụng Spring Boot hoặc hệ thống legacy chưa dùng JPMS, việc chuyển đổi có thể đòi hỏi cấu hình reflection, test runtime và đóng gói phức tạp hơn. ArchUnit có thể là bước đầu ít xâm lấn hơn.

## 9. Kiểm tra dependency ở build graph

Một quy tắc có thể liên quan đến artifact chứ không chỉ package. Ví dụ, module domain không được khai báo Spring Data hoặc driver database làm dependency trực tiếp.

### 9.1. Gradle dependency configuration

ArchUnit có thể chạy trong test scope. Nhưng muốn cấm artifact ở dependency graph, cần kiểm tra cấu hình build hoặc dùng dependency constraints/verification phù hợp.

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:${archunitVersion}")
}
```

Có thể thêm task kiểm tra dependency graph hoặc plugin kiểm soát dependency theo policy của tổ chức. Đừng giả định architecture test tự động phát hiện mọi thư viện đã được resolve nhưng chưa được tham chiếu trong bytecode.

### 9.2. Maven dependency tree

```bash
mvn -pl orders-domain dependency:tree
```

Lệnh này giúp quan sát dependency trực tiếp và bắc cầu của module. Có thể kết hợp Maven Enforcer hoặc rule nội bộ để cấm group/artifact không được phép trong module domain.

Ví dụ chính sách có thể nói: module `orders-domain` không được phụ thuộc `org.springframework:*`, `org.hibernate:*` hoặc driver database. Khi kiểm tra, cần tính cả dependency bắc cầu nếu mục tiêu là giữ runtime graph độc lập.

### 9.3. Không đồng nhất dependency graph với dependency trong code

Một dependency có thể nằm trong graph nhưng không được code tham chiếu; ngược lại, class được nạp bằng reflection hoặc SPI có thể không được công cụ static dependency nhận ra đầy đủ. Dùng cả dependency graph, architecture test và integration test khi cần bảo vệ runtime boundary.

## 10. Kiểm tra contract tại ranh giới cộng tác

Một số quy tắc không chỉ nói về chiều phụ thuộc mà nói về hành vi được cam kết giữa hai thành phần.

Ví dụ:

- `PaymentPort` phải trả trạng thái có ý nghĩa rõ khi provider từ chối thanh toán.
- consumer không được phụ thuộc vào field nội bộ của DTO provider.
- event công bố phải giữ schema tương thích với consumer được hỗ trợ.
- adapter phải ánh xạ lỗi hạ tầng sang lỗi application/domain đã định nghĩa.

Architecture test kiểm tra cấu trúc. Contract test kiểm tra cách provider và consumer hiểu cùng một giao thức hoặc API. Hai loại test không thay thế nhau.

### 10.1. Ví dụ contract test cho port

```java
class PaymentGatewayContractTest {

    static void verifyDeclinedPayment(PaymentPort gateway) {
        PaymentResult result = gateway.authorize(
            new PaymentCommand("order-1", Money.vnd(100_000)));

        assertEquals(PaymentStatus.DECLINED, result.status());
        assertNotNull(result.reference());
    }
}
```

Mỗi adapter implementation có thể chạy chung contract test với fixture phù hợp. Như vậy, thay SDK hoặc provider không làm thay đổi semantics mà application dựa vào.

### 10.2. Phân biệt cấu trúc và hành vi

| Câu hỏi | Loại kiểm tra phù hợp |
|---|---|
| Domain có import Spring không? | Architecture test |
| Feature có phụ thuộc vòng không? | Slice/cycle rule |
| Module có khai báo driver không được phép không? | Dependency graph/build rule |
| Adapter có trả đúng lỗi domain khi provider timeout không? | Contract/integration test |
| JSON event có giữ schema consumer hỗ trợ không? | Schema/contract compatibility test |
| Package implementation có bị module khác truy cập không? | Visibility, JPMS và architecture test |

## 11. Tổ chức rule để dễ bảo trì

Nếu mọi rule nằm trong một test class lớn với nhiều chuỗi package rải rác, việc hiểu và sửa chúng trở nên khó khăn. Hãy tổ chức rule theo ranh giới hoặc thuộc tính kiến trúc.

Ví dụ:

```text
src/test/java/com/acme/architecture/
  DependencyDirectionTest.java
  LayerAccessTest.java
  FeatureCycleTest.java
  PublicApiBoundaryTest.java
```

Mỗi test class nên có tên mô tả bất biến mà nó bảo vệ. Dùng helper hoặc constant cho package pattern lặp lại, nhưng đừng tạo một framework kiểm tra tổng quát phức tạp hơn các quy tắc cần bảo vệ.

### 11.1. Viết thông báo vi phạm dễ hành động

Khi test fail, developer cần biết:

- class nguồn vi phạm;
- class đích bị phụ thuộc;
- rule nào bị phá vỡ;
- vì sao ranh giới này tồn tại;
- hướng sửa thường gặp.

Thông báo tốt giúp developer sửa kiến trúc, thay vì chỉ thêm exception để CI xanh.

### 11.2. Ngoại lệ cần có owner và thời hạn

Đôi khi một dependency tạm thời là cần thiết trong quá trình migration. Có thể tạo allowlist, nhưng mỗi ngoại lệ nên ghi:

- lý do kỹ thuật/nghiệp vụ;
- phạm vi class/module được miễn;
- người chịu trách nhiệm;
- điều kiện loại bỏ hoặc ngày xem xét lại.

Tránh các ngoại lệ rộng như “toàn bộ package `..legacy..` được phụ thuộc mọi nơi”. Ngoại lệ quá rộng làm mất giá trị của rule và khiến coupling cũ trở thành mặc định.

## 12. Tích hợp architecture test vào Maven, Gradle và CI

Kiểm tra kiến trúc chỉ bảo vệ hệ thống nếu nó được chạy đều đặn và kết quả ảnh hưởng đến việc chấp nhận thay đổi.

### 12.1. Maven

Đặt ArchUnit trong test scope và để test chạy cùng test suite thông thường:

```bash
mvn test
```

Nếu dự án có profile test riêng, bảo đảm pipeline CI kích hoạt profile đó. Không đặt architecture test trong một profile tùy chọn mà developer có thể vô tình bỏ qua ở pipeline chính.

### 12.2. Gradle

Đặt ArchUnit trong `testImplementation`; test JUnit chạy cùng task `test`:

```bash
./gradlew test
```

Nếu dùng source set hoặc task architecture riêng, cấu hình CI để task đó là dependency bắt buộc của verification/check.

### 12.3. CI pipeline

```mermaid
flowchart TD
    C[Commit / Pull Request] --> B[Compile]
    B --> U[Unit Tests]
    U --> A[Architecture Tests]
    A --> D[Dependency Policy Checks]
    D --> I[Integration / Contract Tests]
    I --> P[Package Artifact]
    P --> R[Reviewable Build Result]
```

Nếu architecture rule fail, pipeline nên hiển thị class/package vi phạm và chặn merge theo chính sách nhóm. Với repository lớn, có thể chạy một tập rule nhanh trên pull request và kiểm tra sâu hơn ở pipeline đầy đủ, nhưng không để các rule quan trọng chỉ chạy thủ công.

### 12.4. Tránh làm build quá chậm

- Chỉ phân tích package/module thuộc phạm vi cần kiểm tra.
- Dùng cache hoặc import cache của công cụ khi phù hợp.
- Tránh quét toàn bộ thư viện dependency nếu chỉ cần phân tích code của project.
- Chia rule theo module để lỗi gần nơi phát sinh.
- Đặt test architecture vào verification task rõ ràng.

## 13. Quy trình đưa một quy tắc vào kiểm tra tự động

### Bước 1: Ghi nhận quyết định kiến trúc

Mô tả ranh giới cần bảo vệ và lý do. Ví dụ: domain chứa quy tắc nghiệp vụ, vì vậy không phụ thuộc framework hoặc persistence adapter.

### Bước 2: Chọn subject và target

Xác định package/module/class nào được kiểm tra và package/artifact nào bị cấm hoặc được phép.

### Bước 3: Chọn loại quan hệ

Quy tắc có xét import, method call, field type, inheritance, annotation, dependency graph, reflection hay runtime behavior không?

### Bước 4: Viết rule ở dạng kiểm tra được

Chuyển câu nguyên tắc thành predicate cụ thể. Ưu tiên rule nhỏ, có một lý do rõ ràng.

### Bước 5: Chạy rule trên code hiện tại

Xem vi phạm thực tế. Nếu có nhiều vi phạm cũ, phân loại chúng thay vì nới rule ngay lập tức.

### Bước 6: Sửa hoặc ghi nhận ngoại lệ có kiểm soát

Đưa dependency về đúng adapter/port, ẩn implementation hoặc tạo module contract. Chỉ cho phép ngoại lệ khi có lý do, owner và thời hạn.

### Bước 7: Tích hợp vào build bắt buộc

Đảm bảo test chạy trong Maven/Gradle và CI cho mọi thay đổi liên quan.

### Bước 8: Duy trì rule cùng kiến trúc

Khi package được đổi tên hoặc module được tách, cập nhật rule cùng thay đổi cấu trúc. Review thay đổi rule như một quyết định kiến trúc, không chỉ như một sửa lỗi test.

## 14. Những lỗi thường gặp

- **Rule mơ hồ:** câu như “domain nên độc lập” không xác định package, dependency hoặc ngoại lệ.
- **Rule quá rộng:** cấm mọi dependency giữa package khiến code phải đi vòng hoặc tạo abstraction không cần thiết.
- **Rule quá hẹp:** chỉ kiểm tra import nhưng bỏ qua method signature, inheritance hoặc dependency bắc cầu.
- **Phân tích sai package root:** ArchUnit không quét module cần bảo vệ hoặc quét cả thư viện ngoài phạm vi.
- **Allowlist không giới hạn:** thêm ngoại lệ để test xanh làm quy tắc mất tác dụng.
- **Kiểm tra cấu trúc thay cho hành vi:** architecture test xanh nhưng adapter vẫn trả semantics sai.
- **Dùng architecture test thay cho visibility:** package nội bộ vẫn `public` và có thể bị consumer truy cập.
- **Không tính reflection/SPI:** static analysis không nhìn thấy mọi dependency runtime được cấu hình động.
- **Không chạy trong CI:** quy tắc tồn tại nhưng không ngăn được vi phạm mới.
- **Chỉ kiểm tra toàn hệ thống:** lỗi khó quy về module sở hữu và thời gian test tăng.
- **Không giải thích lý do rule:** developer không hiểu ranh giới nên tìm cách né kiểm tra.
- **Tạo common module để phá cycle:** dependency cycle bị chuyển thành coupling tập trung vào shared module.
- **Không review ngoại lệ cũ:** temporary exception trở thành cấu trúc vĩnh viễn.

## 15. Checklist tự đánh giá

- [ ] Mỗi quy tắc có subject, relation, target, direction và scope rõ ràng chưa?
- [ ] Quy tắc có thể được diễn đạt thành điều kiện pass/fail không?
- [ ] Có phân biệt dependency source/bytecode, dependency build graph và hành vi runtime không?
- [ ] Domain có được bảo vệ khỏi framework và adapter không?
- [ ] Application có phụ thuộc port/abstraction thay vì implementation hạ tầng không?
- [ ] Feature/module có được kiểm tra chu trình không?
- [ ] Package nội bộ có được bảo vệ bằng visibility hoặc module boundary không?
- [ ] Public API có tránh lộ kiểu implementation/vendor không?
- [ ] ArchUnit hoặc công cụ phù hợp có quét đúng phạm vi không?
- [ ] Dependency policy được kiểm tra trong build/CI không?
- [ ] Contract test có bảo vệ semantics tại ranh giới cộng tác không?
- [ ] Ngoại lệ có owner, lý do và thời hạn xem xét không?
- [ ] Thông báo vi phạm có đủ thông tin để sửa đúng nguyên nhân không?
- [ ] Rule được cập nhật cùng thay đổi kiến trúc và được review không?

## 16. Kết luận

Một quy tắc phụ thuộc chỉ bảo vệ được kiến trúc khi nó có thể được kiểm tra nhất quán. Hãy xác định rõ thành phần chịu quy tắc, loại quan hệ, hướng phụ thuộc, phạm vi và ngoại lệ; sau đó chọn cơ chế phù hợp như ArchUnit, package visibility, JPMS, dependency policy hoặc contract test. Đưa các kiểm tra quan trọng vào build và CI để vi phạm được phát hiện ngay trong thay đổi tạo ra nó. Khi đó, loose coupling không còn chỉ là mục tiêu trong tài liệu mà trở thành một thuộc tính có thể quan sát và duy trì qua từng lần phát triển.
