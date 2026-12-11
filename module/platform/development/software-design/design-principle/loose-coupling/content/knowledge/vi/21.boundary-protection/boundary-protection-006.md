# Sử dụng ArchUnit để kiểm chứng quy tắc trong Java

Thiết kế liên kết lỏng không chỉ phụ thuộc vào cách viết từng lớp. Nó còn phụ thuộc vào việc các package và module có giữ đúng ranh giới đã thiết kế hay không. Một domain service có thể được viết rất gọn nhưng nếu nó import trực tiếp Spring, JPA hoặc HTTP client, phần lõi vẫn bị gắn với công nghệ bên ngoài. Một package có thể được dự định chỉ được gọi qua application API nhưng sau vài lần bổ sung tính năng, nhiều package khác lại gọi thẳng implementation nội bộ.

Các quy tắc kiến trúc thường được mô tả trong tài liệu hoặc sơ đồ, nhưng nếu không có kiểm chứng tự động, chúng dễ bị vi phạm một cách vô tình. **ArchUnit** là thư viện Java cho phép viết kiểm thử kiến trúc dựa trên bytecode của ứng dụng. Ta có thể đặt quy tắc về hướng phụ thuộc, package, layer, naming convention, annotation và chu trình phụ thuộc rồi chạy chúng cùng bộ test.

ArchUnit giúp biến quyết định kiến trúc thành một phần có thể thực thi của codebase. Nó đặc biệt hữu ích khi nhiều người cùng phát triển, khi module lớn dần hoặc khi cần tái cấu trúc mà vẫn bảo vệ các ranh giới đã thống nhất. ArchUnit không tự quyết định kiến trúc nào là đúng; nhóm vẫn phải xác định quy tắc có ý nghĩa và duy trì chúng theo nhu cầu sản phẩm.

## 1. ArchUnit giải quyết vấn đề gì?

Hãy xem một ứng dụng đặt hàng có các package:

~~~text
com.acme.orders
  web
  application
  domain
  infrastructure
~~~

Thiết kế mong muốn:

- Web nhận HTTP request và gọi application use case.
- Application điều phối nghiệp vụ và phụ thuộc vào domain.
- Domain giữ quy tắc nghiệp vụ, không phụ thuộc Spring, ORM hoặc HTTP.
- Infrastructure hiện thực các port mà application/domain định nghĩa.

Một developer có thể vô tình thêm import từ domain sang infrastructure để dùng repository JPA trực tiếp. Code vẫn biên dịch và một số test chức năng vẫn chạy, nhưng hướng phụ thuộc đã bị đảo ngược. Nếu không có kiểm tra kiến trúc, vi phạm này có thể chỉ được phát hiện khi thay database hoặc framework.

ArchUnit có thể kiểm tra những quy tắc như:

- Domain không phụ thuộc vào web hoặc infrastructure.
- Controller chỉ gọi application API.
- Package theo tính năng không tạo chu trình phụ thuộc.
- Lớp có hậu tố Controller phải nằm trong package web.
- Entity persistence không xuất hiện trong public API của domain.
- Các module chỉ truy cập package được công bố.

~~~mermaid
flowchart TB
    T[Architecture tests]
    T --> R1[Dependency direction]
    T --> R2[Package boundaries]
    T --> R3[Layer rules]
    T --> R4[Cycle detection]
    T --> R5[Naming and annotations]
    R1 --> C[Java bytecode dependencies]
    R2 --> C
    R3 --> C
    R4 --> C
    R5 --> C
    C --> F[Pass or fail in test build]
~~~

Các quy tắc được kiểm tra từ quan hệ mà ArchUnit có thể đọc được trong bytecode. Điều này giúp phát hiện nhiều vi phạm ngay trong pull request, trước khi chúng trở thành phụ thuộc khó gỡ.

## 2. ArchUnit kiểm tra điều gì?

ArchUnit nhập các class đã biên dịch vào mô hình phân tích và cung cấp API để mô tả quan hệ giữa chúng. Nó có thể kiểm tra các dependency thể hiện qua:

- Kiểu field và kiểu trả về.
- Tham số phương thức và constructor.
- Kế thừa và triển khai interface.
- Annotation và meta-annotation.
- Lời gọi phương thức và truy cập field được biểu diễn trong bytecode.
- Package chứa class và tên class.

Ví dụ, nếu một domain class khai báo field có kiểu JpaRepository hoặc gọi phương thức của một class trong package infrastructure, dependency đó có thể được phát hiện.

ArchUnit không phải runtime monitor. Nó không quan sát mọi hành vi động của ứng dụng, không xác minh mọi đường đi qua reflection, cấu hình Spring, dependency injection runtime hoặc nội dung của một message. Nếu một dependency chỉ được tạo qua cấu hình chuỗi hoặc nạp động, cần kiểm tra thêm bằng test phù hợp.

### Architecture rule khác gì unit test?

Unit test kiểm tra hành vi của một phần logic với đầu vào và trạng thái cụ thể. Architecture test kiểm tra cấu trúc và quan hệ phụ thuộc của nhiều class:

| Loại test | Điều được kiểm chứng | Ví dụ |
| --- | --- | --- |
| Unit test | Quy tắc của một class hoặc function | Tổng tiền đơn hàng được tính đúng |
| Integration test | Nhiều thành phần thật cộng tác đúng | Repository lưu và đọc đơn hàng |
| Contract test | Adapter tuân thủ port | JPA adapter đáp ứng hành vi OrderRepository |
| Architecture test | Cấu trúc code tuân thủ ranh giới | Domain không phụ thuộc infrastructure |

Các loại test bổ trợ nhau. Một hệ thống có thể vượt qua architecture test nhưng vẫn có lỗi nghiệp vụ; ngược lại, unit test có thể xanh dù dependency direction đã bị phá vỡ.

## 3. Thêm ArchUnit vào dự án Java

ArchUnit thường được đặt trong test scope vì nó kiểm tra code đã biên dịch. Với Maven và JUnit 5, thêm dependency test:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.4.1</version>
    <scope>test</scope>
</dependency>
~~~

Ví dụ trên minh họa cách khai báo một phiên bản cụ thể. Hãy chọn phiên bản được dự án phê duyệt, tương thích với JDK, JUnit và hệ thống build đang dùng; không nên sao chép version mà không kiểm tra chính sách dependency của repository.

Với Gradle:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
~~~

Nếu dự án dùng JUnit 4 hoặc chạy ArchUnit độc lập, có thể chọn artifact phù hợp như core API hoặc integration tương ứng. Không thêm nhiều integration module nếu test engine của dự án chỉ cần một loại.

Đặt architecture test ở test source set, ví dụ:

~~~text
src/test/java/com/acme/architecture/
  ArchitectureRulesTest.java
~~~

Test cần import đúng phạm vi production classes. Không nên vô tình phân tích test fixture hoặc generated code nếu chúng không thuộc phạm vi quy tắc đang kiểm chứng.

## 4. Viết architecture test đầu tiên

Với JUnit 5, ArchUnit cung cấp annotation **AnalyzeClasses** để chỉ định phạm vi class cần nhập và **ArchTest** để đánh dấu các quy tắc:

~~~java
package com.acme.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.acme.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");
}
~~~

Quy tắc đọc như sau: không class nào nằm trong package có đoạn domain được phụ thuộc vào class nằm trong package có đoạn infrastructure. Trong package pattern của ArchUnit, hai dấu chấm liên tiếp (..) đại diện cho không hoặc nhiều đoạn package; ví dụ ..domain.. khớp package domain ở các độ sâu khác nhau.

Khi test chạy, ArchUnit phân tích class trong phạm vi đã chọn và đánh giá rule. Nếu có dependency vi phạm, test thất bại và báo class nguồn, class đích cùng loại dependency để developer điều tra.

### Chọn đúng phạm vi import

Phạm vi import quá rộng làm test chậm và có thể kéo cả thư viện ngoài vào phân tích. Phạm vi quá hẹp lại bỏ sót vi phạm. Hãy bắt đầu từ package gốc của module đang kiểm tra:

~~~java
@AnalyzeClasses(
        packages = "com.acme.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class OrdersArchitectureTest {
}
~~~

Nếu ứng dụng có nhiều bounded context độc lập, có thể viết test riêng theo package gốc hoặc một bộ rule chung áp dụng cho từng module. Import option loại test giúp tránh việc test class tự tạo dependency làm nhiễu kết quả.

## 5. Kiểm soát hướng phụ thuộc giữa các package

Một nguyên tắc cốt lõi của loose coupling là dependency direction phải hướng về hợp đồng và chính sách ổn định. Domain không nên phụ thuộc framework hoặc chi tiết hạ tầng.

Ví dụ, quy tắc cấm domain phụ thuộc vào web, persistence và Spring:

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnOuterDetails =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..web..",
                        "..infrastructure..",
                        "org.springframework..",
                        "jakarta.persistence.."
                );
~~~

Quy tắc này phù hợp khi các package pattern phản ánh đúng cấu trúc dự án. Nếu ứng dụng dùng package tên khác hoặc có một dependency được phép, hãy điều chỉnh rule có chủ đích thay vì làm pattern quá rộng.

Có thể kiểm tra chiều ngược lại, ví dụ lớp web không truy cập thẳng persistence:

~~~java
@ArchTest
static final ArchRule webMustNotDependOnPersistence =
        noClasses()
                .that().resideInAPackage("..web..")
                .should().dependOnClassesThat()
                .resideInAPackage("..persistence..");
~~~

Khi đó, web gọi application API; application điều phối domain và port; infrastructure hiện thực port. Quy tắc không chỉ nói package nào không được import package nào, mà phản ánh ranh giới mà nhóm muốn duy trì.

## 6. Kiểm tra layer bằng LayeredArchitecture

Khi ứng dụng được tổ chức theo các layer rõ ràng, ArchUnit có DSL **layeredArchitecture()** để khai báo tên và package của từng layer, sau đó đặt giới hạn truy cập.

~~~java
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@ArchTest
static final ArchRule layersMustRespectDependencyDirection =
        layeredArchitecture()
                .consideringAllDependencies()
                .layer("Web").definedBy("..web..")
                .layer("Application").definedBy("..application..")
                .layer("Domain").definedBy("..domain..")
                .layer("Persistence").definedBy("..persistence..")
                .whereLayer("Web").mayNotBeAccessedByAnyLayer()
                .whereLayer("Application").mayOnlyBeAccessedByLayers("Web")
                .whereLayer("Domain").mayOnlyBeAccessedByLayers(
                        "Application", "Persistence"
                )
                .whereLayer("Persistence").mayOnlyBeAccessedByLayers(
                        "Application"
                );
~~~

Các điều kiện trên mô tả layer nào được phép truy cập vào layer nào. Cần đọc kỹ ý nghĩa của **mayOnlyBeAccessedByLayers**: nó giới hạn các layer được phép phụ thuộc vào layer được nêu. Trong ví dụ này, ta đang mô tả một kiến trúc phân lớp truyền thống: Web gọi Application, Application gọi Persistence, còn Application và Persistence có thể dùng Domain. Hãy kiểm tra hướng phụ thuộc mong muốn bằng một vi phạm mẫu để chắc chắn rule diễn đạt đúng kiến trúc.

Đây không phải là cách biểu diễn đầy đủ cho mọi biến thể Ports and Adapters. Nếu persistence adapter phải triển khai một port được định nghĩa ở phía Application, adapter cần phụ thuộc vào hợp đồng Application. Khi đó, hãy dùng onion architecture hoặc các dependency rule cụ thể để biểu đạt hướng phụ thuộc vào trong; không áp dụng máy móc sơ đồ layer truyền thống. Domain vẫn không nên phụ thuộc vào persistence implementation.

Với Hexagonal Architecture, có thể dùng **onionArchitecture()** để mô tả domain model, domain service, application service và adapter:

~~~java
import static com.tngtech.archunit.library.Architectures.onionArchitecture;

@ArchTest
static final ArchRule onionBoundaries =
        onionArchitecture()
                .domainModels("..domain.model..")
                .domainServices("..domain.service..")
                .applicationServices("..application..")
                .adapter("web", "..adapter.web..")
                .adapter("persistence", "..adapter.persistence..");
~~~

Onion architecture phù hợp khi package structure thực sự theo các vòng phụ thuộc hướng vào lõi. Nếu hệ thống dùng một cấu trúc khác, không nên ép package vào DSL chỉ vì tên kiến trúc phổ biến. Một vài dependency rule cụ thể có thể rõ ràng và dễ bảo trì hơn.

## 7. Ngăn chu trình phụ thuộc giữa package

Chu trình xảy ra khi package A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A. Khi đó, thay đổi ở một package có thể lan sang các package còn lại; khó hiểu ownership và khó tách module độc lập.

Ví dụ:

~~~text
orders -> customers
customers -> billing
billing -> orders
~~~

ArchUnit cung cấp **slices()** để chia package thành các slice theo pattern và kiểm tra chúng không có chu trình:

~~~java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featurePackagesMustBeFreeOfCycles =
        slices()
                .matching("com.acme.(*)..")
                .should()
                .beFreeOfCycles();
~~~

Pattern nhóm các package theo phần được bắt trong dấu ngoặc. Với ví dụ này, các feature package như orders, customers và billing được xem là các slice để phân tích dependency cycle.

Khi rule thất bại, báo cáo ArchUnit chỉ ra các đường phụ thuộc tạo chu trình. Hãy lần theo dependency để quyết định:

- Đưa hợp đồng ổn định vào package được sở hữu bởi phía cần hợp đồng.
- Tạo event hoặc port để loại bỏ lời gọi ngược.
- Tách một khái niệm chung thực sự có ownership riêng.
- Di chuyển class về package có lý do thay đổi phù hợp.

Không nên giải quyết mọi chu trình bằng cách tạo một package common mới. Nếu common chỉ gom các lớp đang phụ thuộc lẫn nhau mà không có hợp đồng ổn định, chu trình có thể chỉ được che đi.

## 8. Kiểm tra quy tắc package và naming convention

ArchUnit có thể kiểm tra tên class, package và annotation. Những quy tắc này hữu ích khi codebase có convention mà compiler không thể đảm bảo.

Ví dụ, mọi controller phải nằm trong package web:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

@ArchTest
static final ArchRule controllersMustResideInWebPackage =
        classes()
                .that().haveSimpleNameEndingWith("Controller")
                .should().resideInAPackage("..web..");
~~~

Hoặc application service phải có hậu tố Service:

~~~java
@ArchTest
static final ArchRule applicationServicesHaveExpectedName =
        classes()
                .that().resideInAPackage("..application..")
                .and().areAnnotatedWith(ApplicationService.class)
                .should().haveSimpleNameEndingWith("Service");
~~~

Rule annotation cần import đúng annotation của dự án. Chỉ nên áp dụng khi convention có ý nghĩa đối với khả năng tìm kiếm, ownership hoặc tooling. Không nên tạo nhiều quy tắc naming chỉ để ép mọi class theo một hậu tố nếu tên miền và vai trò đã rõ.

## 9. Kiểm tra annotation và giới hạn framework trong domain

Một domain model thuần có thể cần tránh các annotation của Spring hoặc JPA. ArchUnit có thể kiểm tra class domain không được gắn annotation từ framework:

~~~java
@ArchTest
static final ArchRule domainMustNotUseSpringAnnotations =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().beAnnotatedWith(
                        org.springframework.stereotype.Component.class
                );
~~~

Có thể kiểm tra nhiều annotation hoặc dependency theo package, nhưng nên tránh cấm một annotation chỉ vì tên framework nếu dự án có lý do dùng nó trong domain. Cần phân biệt annotation thuần mô tả metadata nghiệp vụ với annotation kéo theo runtime/framework coupling.

Một lựa chọn là định nghĩa marker annotation nội bộ cho application service và kiểm tra nó xuất hiện ở đúng package. Khi rule kiểm tra annotation, cần xác định có xét annotation kế thừa, meta-annotation hay annotation trên method/field không; dùng condition đúng với mục tiêu.

## 10. Kiểm tra dependency vào thư viện ngoài

Một cách giảm liên kết là hạn chế framework-specific types xuất hiện trong domain và public application API. Ví dụ, domain không nên phụ thuộc vào:

- Spring stereotypes và application context.
- JPA entity manager hoặc ORM-specific annotations.
- Servlet request/response.
- HTTP client response hoặc SDK của provider.
- Framework exception không thuộc ngôn ngữ nghiệp vụ.

Rule có thể tập trung vào các package ngoài:

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnFrameworks =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "org.springframework..",
                        "org.hibernate..",
                        "jakarta.persistence..",
                        "jakarta.servlet.."
                );
~~~

Đây là ví dụ chính sách cho domain thuần. Dự án có thể dùng thư viện khác, chẳng hạn annotation validation hoặc time API. Không nên cấm toàn bộ namespace bên thứ ba một cách máy móc; hãy phân biệt thư viện nền tảng thuần với framework làm thay đổi vòng đời và mô hình thực thi.

Nếu chỉ muốn kiểm tra public API, có thể viết rule riêng cho các class hoặc method được export/công bố. Một rule cấm toàn bộ dependency domain có thể quá rộng khi domain hợp lệ cần dùng một thư viện giá trị như tiền tệ hoặc date-time.

## 11. Kiểm tra class có trách nhiệm sai package

Một lớp có tên hoặc annotation thể hiện vai trò nhưng nằm sai package thường là dấu hiệu ranh giới đang bị mờ:

- Controller nằm trong domain.
- Repository implementation nằm trong application.
- JPA entity được đặt cùng domain aggregate dù nhóm muốn tách persistence model.
- Adapter gọi trực tiếp một adapter khác thay vì dùng application port.

Có thể dùng naming rule:

~~~java
@ArchTest
static final ArchRule repositoriesAreInPersistencePackage =
        classes()
                .that().haveSimpleNameEndingWith("JpaRepository")
                .should().resideInAPackage("..persistence..");
~~~

Hoặc annotation rule:

~~~java
@ArchTest
static final ArchRule restControllersAreInWebPackage =
        classes()
                .that().areAnnotatedWith(
                        org.springframework.web.bind.annotation.RestController.class
                )
                .should().resideInAPackage("..web..");
~~~

Quy tắc này giúp giữ vị trí và vai trò class nhất quán. Tuy nhiên, class name không phải lúc nào cũng thể hiện đúng trách nhiệm. Khi package đã có naming rõ, có thể rule theo package và dependency direction có giá trị hơn việc kiểm tra hậu tố.

## 12. Viết quy tắc tùy chỉnh khi DSL có sẵn chưa đủ

ArchUnit có API để tạo condition và predicate tùy chỉnh. Chỉ nên làm điều này khi quy tắc có ý nghĩa kiến trúc rõ và không thể diễn đạt đơn giản bằng DSL có sẵn.

Ví dụ, một dự án có thể muốn tất cả application service phải nhận dependency qua constructor và không gọi static service locator. Quy tắc cụ thể sẽ phụ thuộc cách dự án tổ chức injection. Trước khi viết custom condition, hãy kiểm tra liệu dependency direction, package rule hoặc annotation rule đã đủ để phát hiện vi phạm chưa.

Custom rule nên:

- Có tên thể hiện rõ ý định.
- Có thông báo lỗi chỉ ra class và dependency vi phạm.
- Có test nhỏ chứng minh rule bắt được vi phạm mẫu.
- Tránh kiểm tra chi tiết bytecode quá thấp nếu ArchUnit đã cung cấp abstraction.
- Không đưa logic nghiệp vụ của ứng dụng vào architecture rule.

Một quy tắc khó đọc thường khó được duy trì. Nếu developer không hiểu vì sao rule thất bại, họ có thể tìm cách bỏ qua thay vì sửa cấu trúc.

## 13. Xử lý ngoại lệ có chủ đích

Một số dependency có thể được cho phép có điều kiện. Ví dụ, package domain có thể dùng một thư viện tiền tệ thuần nhưng không được dùng framework persistence. Không nên nới toàn bộ rule để bỏ qua một trường hợp.

Các cách xử lý:

- Thu hẹp pattern bị cấm để phản ánh đúng loại dependency.
- Tạo package hoặc port riêng cho ngoại lệ có ownership rõ.
- Dùng rule riêng cho package đặc biệt.
- Ghi chú lý do ngoại lệ trong code và architecture test.
- Đặt thời hạn xem xét lại nếu ngoại lệ chỉ là bước chuyển tiếp.

Không nên thêm hàng loạt ignore mà không có owner. Mỗi ngoại lệ là một khoản nợ kiến trúc; cần biết vì sao nó tồn tại và điều kiện để loại bỏ.

## 14. Đưa ArchUnit vào CI

Architecture test nên chạy cùng test suite để mỗi pull request nhận phản hồi sớm. Ví dụ với Maven:

~~~bash
mvn test
~~~

Với Gradle:

~~~bash
./gradlew test
~~~

Nếu dự án tách integration test hoặc architecture test vào task riêng, cần bảo đảm CI chạy task đó trong pipeline bắt buộc. Không để test kiến trúc chỉ chạy trên máy developer.

Khi rule thất bại:

1. Đọc class nguồn và class đích trong báo cáo.
2. Xác định dependency đó có thực sự vi phạm hợp đồng không.
3. Sửa hướng phụ thuộc hoặc package ownership.
4. Nếu là ngoại lệ hợp lệ, cập nhật rule một cách cụ thể và giải thích lý do.
5. Chạy lại architecture test và các test liên quan.

Không sửa rule để làm build xanh khi chưa hiểu dependency. Nếu kiến trúc đã thay đổi có chủ đích, cập nhật rule và tài liệu thiết kế cùng một thay đổi để giữ chúng đồng bộ.

## 15. Xử lý codebase cũ có nhiều vi phạm

Một codebase lâu năm có thể có hàng trăm dependency cycle hoặc vi phạm package boundary. Nếu bật một rule nghiêm ngặt ngay lập tức, mọi thay đổi mới đều bị chặn và nhóm khó áp dụng.

Có thể tiếp cận theo từng bước:

1. Chạy rule để thu thập baseline vi phạm hiện tại.
2. Phân loại vi phạm theo mức độ rủi ro và phạm vi.
3. Chặn vi phạm mới trước, giữ nguyên baseline đã biết.
4. Sửa dần các vi phạm cũ theo kế hoạch.
5. Xóa baseline hoặc siết rule khi số vi phạm giảm.

ArchUnit có cơ chế freezing rule để lưu trạng thái vi phạm đã tồn tại và phát hiện vi phạm mới. Có thể dùng **FreezingArchRule** khi dự án đã hiểu cách lưu và cập nhật baseline. Cần quản lý file baseline trong version control và review thay đổi; không cập nhật baseline tự động để che một vi phạm mới.

Baseline không phải mục tiêu cuối. Nó là cơ chế chuyển tiếp để ngăn nợ kiến trúc tăng thêm trong lúc nhóm cải thiện cấu trúc hiện có.

## 16. Tránh false positive và quy tắc quá rộng

Architecture test cũng có thể tạo nhiễu nếu pattern hoặc phạm vi import không chính xác.

Các nguyên nhân thường gặp:

- Package pattern khớp cả package test hoặc generated source.
- Một rule cấm namespace rộng hơn ý định, ví dụ cấm toàn bộ java hoặc jakarta.
- Layer definition không bao phủ một package mới.
- Package name không phản ánh trách nhiệm thật.
- Dependency tới annotation hoặc API được cho phép nhưng chưa được tính đến.
- Code dùng reflection hoặc cấu hình runtime mà bytecode dependency không thể hiện đầy đủ.

Khi rule thất bại, không vội bỏ qua. Kiểm tra xem vi phạm là thật, pattern sai hay phạm vi import chưa đúng. Một test kiến trúc tốt cần báo lỗi đủ rõ để developer hiểu cách sửa.

Tránh viết một rule tổng quát kiểu “mọi package chỉ được phụ thuộc vào package cùng tên” nếu kiến trúc cần các port và adapter đi qua ranh giới. Rule nên thể hiện chính sách của module thay vì áp đặt một mẫu folder máy móc.

## 17. Giữ architecture rules dễ đọc và có ownership

Các quy tắc kiến trúc là code có vòng đời như phần còn lại của hệ thống. Chúng cần:

- Tên rule diễn tả điều được bảo vệ.
- Phạm vi import rõ ràng.
- Package pattern dễ hiểu.
- Thông báo lỗi có thể hành động.
- Owner chịu trách nhiệm khi kiến trúc thay đổi.
- Tài liệu giải thích vì sao quy tắc tồn tại.
- Test mẫu để chứng minh rule bắt được dependency vi phạm.

Có thể nhóm rule theo chủ đề:

~~~java
class DomainArchitectureTest {
    @ArchTest
    static final ArchRule domainHasNoFrameworkDependencies = ...;
}

class PackageArchitectureTest {
    @ArchTest
    static final ArchRule featureSlicesHaveNoCycles = ...;
}

class NamingArchitectureTest {
    @ArchTest
    static final ArchRule controllersUseExpectedPackage = ...;
}
~~~

Nhóm theo chủ đề giúp báo cáo dễ đọc và cho phép một nhóm sở hữu rule phù hợp. Không cần tạo hàng chục class test cho từng quy tắc đơn giản; cân bằng theo kích thước codebase.

## 18. Những giới hạn của ArchUnit

ArchUnit rất hữu ích nhưng không chứng minh toàn bộ kiến trúc đúng:

- Nó kiểm tra dependency thể hiện trong bytecode, không thay thế test hành vi.
- Reflection, dynamic loading, cấu hình dependency injection và script có thể tạo quan hệ runtime không hiện rõ như dependency tĩnh.
- Nó không xác nhận một service triển khai đúng giao thức hoặc semantics của API.
- Nó không tự phát hiện mọi vấn đề phân tán như retry storm, race condition hoặc transaction xuyên hệ thống.
- Nó không quyết định package boundary có phù hợp với domain hay không.
- Một rule sai có thể tạo cảm giác an toàn giả nếu không có test chứng minh rule phát hiện vi phạm.

Kết hợp ArchUnit với unit test, contract test, integration test, code review và quan sát runtime. Mỗi công cụ kiểm tra một loại rủi ro khác nhau.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ ghi quy tắc kiến trúc trong tài liệu | Vi phạm mới không bị phát hiện tự động | Chuyển quy tắc quan trọng thành ArchUnit test |
| Import toàn bộ classpath không chọn lọc | Test chậm và kết quả nhiễu | Giới hạn package và loại test/generated code |
| Cấm package bằng pattern quá rộng | False positive và khó dùng | Viết rule sát với ranh giới thật |
| Tạo layer rule nhưng không kiểm tra hướng | Rule không bảo vệ dependency direction như mong đợi | Đọc đúng semantics và thử bằng vi phạm mẫu |
| Bỏ qua cycle bằng package common | Che giấu ownership và tạo điểm hội tụ mới | Đưa hợp đồng về phía sở hữu hoặc dùng port/event |
| Thêm ignore không có lý do | Nợ kiến trúc tăng âm thầm | Ghi owner, lý do và thời hạn cho ngoại lệ |
| Chỉ chạy ArchUnit trên máy cá nhân | CI vẫn cho phép vi phạm | Đưa architecture test vào pipeline bắt buộc |
| Dùng ArchUnit thay unit/integration test | Bỏ sót lỗi hành vi và runtime | Kết hợp các tầng kiểm thử |
| Giữ baseline vô thời hạn | Vi phạm cũ không giảm | Theo dõi và loại bỏ baseline theo kế hoạch |

## 20. Quy trình áp dụng ArchUnit cho một module

Khi bắt đầu bảo vệ ranh giới trong một module Java, hãy thực hiện:

1. **Xác định kiến trúc mong muốn.** Ghi rõ package, layer, port, adapter và hướng phụ thuộc.
2. **Chọn một số quy tắc quan trọng.** Bắt đầu với domain không phụ thuộc infrastructure, web không truy cập persistence và package không tạo cycle.
3. **Thêm ArchUnit vào test scope.** Chọn integration JUnit phù hợp với dự án.
4. **Giới hạn phạm vi import.** Chỉ nhập production classes thuộc module cần kiểm tra.
5. **Viết rule có tên rõ.** Dùng dependency rule, layered/onion architecture, slices và naming rules khi phù hợp.
6. **Tạo một vi phạm mẫu.** Xác nhận rule thực sự thất bại khi dependency sai xuất hiện.
7. **Đưa vào CI.** Bảo đảm test chạy ở mọi pull request và nhánh phát hành.
8. **Xử lý nợ hiện có.** Baseline có kiểm soát nếu cần; không cho phép vi phạm mới tăng thêm.
9. **Quản lý ngoại lệ.** Mỗi ngoại lệ cần lý do, owner và thời hạn xem xét.
10. **Rà soát khi kiến trúc đổi.** Cập nhật package pattern và rule cùng thay đổi thiết kế.

Checklist review:

- Rule có bảo vệ một quyết định kiến trúc cụ thể không?
- Dependency direction có được kiểm tra theo đúng chiều không?
- Package pattern có khớp với cấu trúc thực tế không?
- Test có loại các class không thuộc phạm vi không?
- Báo cáo vi phạm có đủ thông tin để sửa không?
- Có test chứng minh rule bắt được vi phạm mẫu không?
- Ngoại lệ có lý do và owner không?
- CI có chạy architecture test bắt buộc không?
- Baseline có kế hoạch giảm dần không?
- Các quy tắc còn phù hợp khi module phát triển không?

## 21. Kết luận

ArchUnit giúp biến quy tắc kiến trúc Java thành kiểm thử tự động. Nhóm có thể bảo vệ dependency direction, package boundary, layer, naming convention và việc không tạo chu trình phụ thuộc ngay trong pipeline phát triển.

Hãy bắt đầu từ những quy tắc trực tiếp hỗ trợ mục tiêu liên kết lỏng: domain không phụ thuộc framework, consumer truy cập qua hợp đồng, package theo tính năng không tạo cycle và adapter nằm đúng phía của ranh giới. Giữ rule nhỏ, dễ đọc, có owner và được chạy trong CI. ArchUnit không thay thế phán đoán thiết kế hay kiểm thử hành vi; nó giúp các quyết định kiến trúc đã chọn được duy trì khi codebase và đội ngũ thay đổi.
