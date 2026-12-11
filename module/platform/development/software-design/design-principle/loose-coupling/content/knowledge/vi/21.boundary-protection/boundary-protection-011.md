# Đưa kiểm tra ranh giới vào review và CI

Ranh giới kiến trúc chỉ có tác dụng khi nhóm duy trì được chúng trong quá trình phát triển hằng ngày. Một module có thể bắt đầu với hướng phụ thuộc rõ, port do phía sử dụng sở hữu và adapter nằm ở infrastructure. Nhưng sau nhiều pull request, một tiện ích nhỏ có thể import SDK vào application, một module có thể truy cập repository nội bộ của module khác, hoặc một service có thể dùng chung bảng dữ liệu mà không qua hợp đồng được công bố. Nếu chỉ dựa vào trí nhớ và review thủ công, các vi phạm này dễ lọt vào codebase.

**Đưa kiểm tra ranh giới vào review và CI nghĩa là biến các quy tắc kiến trúc quan trọng thành tiêu chí có thể quan sát, kiểm tra lặp lại và phản hồi ngay khi có thay đổi.** Công cụ tự động nên kiểm tra những điều có thể diễn đạt chính xác như hướng import, dependency giữa module, public API hoặc schema contract. Reviewer tập trung vào ý nghĩa, ownership, capability và những phụ thuộc động mà công cụ không thể kết luận đầy đủ.

Bài học này hướng dẫn cách xác định quy tắc ranh giới, lựa chọn kiểm tra tĩnh và kiểm thử hợp đồng, tổ chức review, thiết lập CI gate, xử lý ngoại lệ, áp dụng dần trong codebase hiện hữu và theo dõi hiệu quả. Mục tiêu là bảo vệ thiết kế liên kết lỏng: thay đổi implementation được giới hạn trong thành phần sở hữu nó, trong khi hợp đồng cộng tác vẫn rõ ràng.

## 1. Vì sao cần kiểm tra ranh giới liên tục?

Ranh giới kiến trúc thường bị xói mòn qua những thay đổi nhỏ. Một developer cần lấy thêm dữ liệu nên import repository của module khác. Một endpoint cần trả thêm trường nên dùng trực tiếp entity persistence. Một service cần gọi provider nên thêm SDK vào application layer. Từng thay đổi có thể giải quyết nhu cầu trước mắt nhưng làm tăng phụ thuộc và phạm vi ảnh hưởng về sau.

### 1.1. Ranh giới có thể bị phá vỡ mà test chức năng vẫn pass

Giả sử application layer chỉ nên phụ thuộc domain và các port do application sở hữu. Một pull request thêm import SDK vào application service có thể vẫn compile và tất cả unit test vẫn pass. Hành vi hiện tại chưa hỏng, nhưng lần nâng cấp SDK sau này có thể buộc application và nhiều consumer thay đổi.

Test chức năng xác minh hành vi được kiểm tra. Architecture test xác minh một số quy tắc cấu trúc. Hai loại kiểm tra bổ sung cho nhau.

### 1.2. Review thủ công có giới hạn

Reviewer có thể hiểu một thay đổi riêng lẻ nhưng không dễ nhớ toàn bộ dependency graph, mọi package bị cấm, các schema được sở hữu bởi module khác và các ngoại lệ đã được chấp nhận. Quy tắc máy kiểm tra được lặp lại nhất quán, để reviewer dành thời gian cho câu hỏi ngữ nghĩa.

### 1.3. CI tạo điểm kiểm tra chung

Nếu mỗi developer tự chạy một tập lệnh khác nhau, kết quả review có thể không đồng nhất. CI chạy cùng bộ kiểm tra trên pull request và nhánh tích hợp, lưu lại kết quả và chặn merge khi một quy tắc bắt buộc bị vi phạm.

### 1.4. Kiểm tra không thay thế ownership

Một rule chỉ có hiệu lực khi có người chịu trách nhiệm duy trì nó. Nhóm cần biết ai sở hữu module, ai phê duyệt ngoại lệ, ai cập nhật contract và ai xử lý cảnh báo. Công cụ không thể tự quyết định quyền sở hữu kiến trúc.

## 2. Xác định ranh giới cần bảo vệ

Trước khi viết rule, hãy diễn đạt ranh giới bằng ngôn ngữ cụ thể. Tránh bắt đầu bằng một công cụ hoặc một danh sách annotation rồi mới tìm vấn đề cần giải quyết.

### 2.1. Hướng phụ thuộc giữa các layer

Một quy tắc thường gặp:

~~~text
domain       -> không phụ thuộc application, infrastructure hoặc framework
application  -> được phụ thuộc domain và port của application
infrastructure -> được triển khai port và phụ thuộc công nghệ ngoài
composition root -> được biết implementation để lắp ráp dependency graph
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    C["Composition Root"]
    A["Application"]
    D["Domain"]
    I["Infrastructure Adapter"]
    X["External SDK / Database"]
    C --> A
    C --> I
    A --> D
    I --> A
    I --> X
~~~

Composition root là nơi biết implementation cụ thể. Domain và application không cần import SDK để thực hiện quy tắc nghiệp vụ.

### 2.2. Ranh giới module

Một module nên công bố API mà consumer được phép dùng. Package nội bộ như repository implementation, ORM entity, mapper nội bộ hoặc cấu hình riêng không nên trở thành hợp đồng ngầm cho module khác.

Ví dụ:

~~~text
orders/
    api/
    application/
    domain/
    infrastructure/

payments/
    api/
    application/
    domain/
    infrastructure/
~~~

Orders có thể phụ thuộc Payments API đã công bố. Orders không nên import trực tiếp Payments infrastructure hoặc truy cập entity persistence nội bộ nếu thiết kế yêu cầu Payments sở hữu dữ liệu.

### 2.3. Ranh giới dữ liệu

Hãy xác định:

- module nào sở hữu bảng hoặc aggregate;
- module khác được đọc dữ liệu qua API, event hay read model nào;
- ai được phép ghi;
- schema nào là public contract;
- thay đổi schema cần tương thích trong bao lâu;
- dữ liệu nào được sao chép có chủ đích.

Một import rule không phát hiện được mọi SQL hoặc query động. Cần kết hợp kiểm tra code, quyền database, migration review và quan sát truy vấn.

### 2.4. Ranh giới API và sự kiện

Hợp đồng HTTP, message và webhook cần quy định:

- schema và kiểu dữ liệu;
- ý nghĩa field và trạng thái;
- versioning;
- backward/forward compatibility;
- idempotency và duplicate delivery;
- thứ tự hoặc consistency được bảo đảm;
- cách xử lý lỗi và retry.

Không nên để consumer phụ thuộc vào chi tiết implementation không được công bố.

### 2.5. Ranh giới công nghệ

Có thể đặt quy tắc rằng:

- domain không import Spring, JPA hoặc SDK nhà cung cấp;
- application không dùng HTTP client cụ thể;
- chỉ integration module được phụ thuộc SDK thanh toán;
- module nghiệp vụ không truy cập trực tiếp broker client;
- dependency version được quản lý tập trung.

Quy tắc cần phản ánh kiến trúc thực tế. Không cấm framework ở mọi nơi nếu infrastructure và composition root cần dùng nó.

## 3. Chuyển nguyên tắc thành quy tắc kiểm tra

Một quy tắc tốt có phạm vi, điều kiện vi phạm và cách xử lý rõ ràng. Nếu câu mô tả quá mơ hồ, khó tự động hóa và reviewer cũng khó áp dụng nhất quán.

### 3.1. Mẫu diễn đạt quy tắc

Mỗi quy tắc nên ghi:

1. **Mục đích:** ranh giới nào được bảo vệ?
2. **Phạm vi:** module, package, source set hoặc loại artifact nào?
3. **Điều được phép:** dependency hoặc truy cập nào hợp lệ?
4. **Điều bị cấm:** quan hệ nào được xem là vi phạm?
5. **Cách kiểm tra:** static rule, test, contract check hay review?
6. **Owner:** ai chịu trách nhiệm giải thích và sửa?
7. **Ngoại lệ:** trường hợp nào được chấp nhận và ai phê duyệt?

### 3.2. Ví dụ quy tắc có thể tự động kiểm tra

| Quy tắc | Kiểm tra phù hợp |
|---|---|
| Domain không import Spring | Architecture test hoặc import rule |
| Application không import provider SDK | Architecture test |
| Module chỉ dùng public API của module khác | Module/package dependency rule |
| Không có dependency cycle giữa module | Build graph hoặc architecture analyzer |
| Public API không chứa ORM entity | API signature check hoặc review hỗ trợ |
| Event schema tương thích | Schema compatibility check |
| API không xóa field đang được consumer dùng | OpenAPI/contract diff |
| Không thêm dependency có license bị cấm | Dependency/license scanner |

### 3.3. Ví dụ quy tắc cần reviewer đánh giá

Một adapter có thể import đúng package nhưng vẫn ánh xạ sai trạng thái. Một event có schema tương thích nhưng đổi ý nghĩa của field. Một module dùng API public nhưng gọi sai thứ tự. Đây là các vấn đề ngữ nghĩa cần test và review.

### 3.4. Không biến mọi sở thích thành gate

Rule nên bảo vệ một invariant hoặc giảm rủi ro có thể giải thích. Không nên chặn merge chỉ vì một tên class, số dòng hoặc kiểu tổ chức package mà không có liên hệ rõ với mục tiêu thiết kế.

## 4. Phân loại các lớp kiểm tra

Một pipeline tốt dùng nhiều lớp kiểm tra, mỗi lớp tìm một loại lỗi phù hợp.

### 4.1. Kiểm tra cấu trúc mã nguồn

Có thể kiểm tra:

- import giữa package;
- dependency giữa module;
- vòng phụ thuộc;
- inheritance hoặc implementation không mong muốn;
- access tới package nội bộ;
- framework dependency ở layer không được phép.

Các kiểm tra này nhanh và phù hợp để chạy trên mỗi pull request.

### 4.2. Kiểm tra dependency và build graph

Build tool có thể phát hiện dependency trực tiếp, bắc cầu, version conflict hoặc module phụ thuộc sai. Dependency scanner có thể bổ sung thông tin security và license.

Build graph không mô tả đầy đủ phụ thuộc ngữ nghĩa. Một module có thể không import code của module khác nhưng vẫn phụ thuộc shared database hoặc message contract.

### 4.3. Kiểm thử kiến trúc

Architecture test mã hóa các quy tắc layer, package và module. Khi source thay đổi, test chạy lại để phát hiện vi phạm.

### 4.4. Kiểm thử hợp đồng

Contract test xác nhận producer và consumer cùng hiểu API hoặc event. Có thể kiểm tra schema, trạng thái, lỗi, version và các bảo đảm tương thích.

### 4.5. Kiểm tra cấu hình và wiring

Context test hoặc test cấu hình xác nhận implementation được lắp ráp đúng theo profile, qualifier, property và điều kiện. Đây là kiểm tra cần thiết khi lựa chọn implementation phụ thuộc môi trường.

### 4.6. Kiểm tra tích hợp và runtime

Integration test xác minh giao tiếp với database, broker hoặc provider. Tracing và metrics giúp phát hiện phụ thuộc thực tế lúc chạy. Những kiểm tra này thường tốn thời gian và cần môi trường, vì vậy được đặt ở stage phù hợp thay vì chạy mọi loại trên mỗi commit.

## 5. Architecture test với ArchUnit

ArchUnit cho Java cho phép viết test kiểm tra dependency giữa package, class và layer. Ví dụ sau minh họa cách cấm application phụ thuộc SDK của provider.

### 5.1. Cấm application import SDK

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.vendor.payment..");
}
~~~

Rule có thể chạy trong test task như unit test. Khi developer thêm import SDK vào application, test báo class gây vi phạm.

### 5.2. Cấm domain phụ thuộc framework

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnSpring =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("org.springframework..");
~~~

Nếu dự án cho phép một số annotation hoặc package framework trong domain, hãy viết ngoại lệ hẹp và có lý do. Không exclude toàn bộ domain để làm test pass.

### 5.3. Kiểm tra layer access

~~~java
@ArchTest
static final ArchRule layersShouldRespectDirection =
    layeredArchitecture()
        .consideringAllDependencies()
        .layer("Domain").definedBy("..domain..")
        .layer("Application").definedBy("..application..")
        .layer("Infrastructure").definedBy("..infrastructure..")
        .layer("Bootstrap").definedBy("..bootstrap..")
        .whereLayer("Domain").mayOnlyBeAccessedByLayers("Application", "Infrastructure", "Bootstrap")
        .whereLayer("Application").mayOnlyBeAccessedByLayers("Infrastructure", "Bootstrap")
        .whereLayer("Infrastructure").mayOnlyBeAccessedByLayers("Bootstrap");
~~~

Ví dụ cần được điều chỉnh theo hướng phụ thuộc và cấu trúc module thực tế. API của ArchUnit có thể thay đổi theo phiên bản; hãy dùng cú pháp phù hợp với version đã khóa trong build.

### 5.4. Kiểm tra package nội bộ

Có thể cấm module Orders truy cập package Payments infrastructure:

~~~java
@ArchTest
static final ArchRule ordersMustNotDependOnPaymentsInfrastructure =
    noClasses()
        .that().resideInAPackage("com.example.orders..")
        .should().dependOnClassesThat()
        .resideInAPackage("com.example.payments.infrastructure..");
~~~

Orders vẫn có thể phụ thuộc Payments API nếu đó là hợp đồng được công bố.

### 5.5. Kiểm tra chu trình

Một dependency cycle giữa module thường khiến thay đổi lan rộng và khó triển khai độc lập. Có thể dùng kiến trúc test hoặc build graph analyzer để phát hiện cycle.

Khi phát hiện, không chỉ phá cycle bằng cách chuyển import sang package khác. Hãy xem lại ownership của abstraction, event hoặc API mà hai module cần.

### 5.6. Giữ rule dễ hiểu

Một rule nên có tên diễn đạt mục đích, ví dụ applicationMustNotDependOnProviderSdk. Khi fail, thông báo nên giúp developer biết dependency nào vi phạm và vì sao.

## 6. Đưa architecture test vào build

Architecture test cần chạy trong build thông thường để developer nhận phản hồi sớm và CI có thể kiểm tra tự động.

### 6.1. Gradle

Với dự án Java dùng Gradle, thêm ArchUnit vào test dependency theo phiên bản dự án đang dùng:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<approved-version>")
}
~~~

Test đặt trong source set test và chạy cùng task test:

~~~bash
./gradlew test
~~~

Không sao chép version placeholder vào build thật. Dùng version được nhóm phê duyệt và quản lý tập trung.

### 6.2. Maven

Với Maven, thêm dependency test scope tương ứng và để Surefire chạy JUnit test:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>APPROVED_VERSION</version>
    <scope>test</scope>
</dependency>
~~~

Giá trị APPROVED_VERSION chỉ là placeholder trong ví dụ. Build thực tế nên dùng version cụ thể đã được kiểm tra.

### 6.3. Tách architecture test nếu suite lớn

Nếu architecture test chạy lâu hoặc cần phân nhóm, có thể tạo task riêng. Tuy nhiên, các rule cốt lõi cần chạy trong required CI check để không bị bỏ qua.

Không để task architecture-test chỉ là tùy chọn local mà không được gắn vào pipeline bắt buộc.

### 6.4. Tránh phụ thuộc môi trường ngoài không cần thiết

Architecture test thường nên đọc bytecode và package trong build, không cần kết nối production database hoặc service bên ngoài. Giữ chúng nhanh và deterministic để developer có thể chạy thường xuyên.

## 7. Kiểm tra public API và hợp đồng module

Một module có thể tuân thủ import rule nhưng vẫn công bố API làm lộ chi tiết nội bộ. Review và CI nên kiểm tra cả bề mặt hợp đồng.

### 7.1. Public API chỉ công bố kiểu cần thiết

Tránh để API của module chứa:

- ORM entity;
- repository implementation;
- provider SDK types;
- framework-specific request hoặc response;
- exception nội bộ;
- class chỉ dùng trong một module.

Thay vào đó, công bố DTO hoặc abstraction thuộc module sở hữu hợp đồng.

### 7.2. Kiểm tra API diff

Khi thay đổi public API, pipeline có thể tạo báo cáo:

- method hoặc field bị xóa;
- kiểu dữ liệu thay đổi;
- visibility thay đổi;
- exception hoặc generic type thay đổi;
- dependency public mới xuất hiện.

CI có thể yêu cầu review đặc biệt cho breaking change. Công cụ diff không tự quyết định thay đổi có hợp lý về nghiệp vụ hay không.

### 7.3. Semantic versioning và deprecation

Nếu module được phát hành như thư viện hoặc API versioned, cần quy tắc về:

- thay đổi tương thích;
- deprecation notice;
- khoảng thời gian hỗ trợ;
- migration guide;
- thời điểm loại bỏ.

Không nên xóa API chỉ vì không còn caller trong một repository nếu consumer bên ngoài vẫn có thể sử dụng.

### 7.4. Kiểm tra dependency bị lộ

Một public method trả về class của SDK khiến SDK trở thành dependency công khai của consumer. Build tool có thể giúp phát hiện dependency scope, còn API signature check giúp tìm kiểu bị lộ.

### 7.5. Không đồng nhất public trong ngôn ngữ với public contract

Một class có modifier public chưa chắc được phép dùng bởi module khác. Ngược lại, một schema event hoặc endpoint có thể là public contract dù không nằm trong source code chung. Cần định nghĩa API surface theo kiến trúc và cách triển khai.

## 8. Kiểm tra hợp đồng HTTP, event và schema

Ranh giới giữa các service thường đi qua giao thức và dữ liệu. Chỉ kiểm tra package dependency là chưa đủ.

### 8.1. OpenAPI và HTTP contract

CI có thể so sánh OpenAPI spec của nhánh hiện tại với bản đã phát hành để tìm:

- endpoint bị xóa;
- method hoặc path thay đổi;
- field bắt buộc mới;
- kiểu dữ liệu đổi;
- response status bị thay đổi;
- authentication requirement thay đổi.

Một thay đổi schema tương thích về cú pháp vẫn có thể thay đổi ý nghĩa. Reviewer cần đánh giá semantics và consumer thực tế.

### 8.2. Event schema compatibility

Với event, kiểm tra:

- field mới có default hoặc optional phù hợp;
- field bị xóa có consumer còn dùng không;
- enum mới có làm consumer cũ fail không;
- schema version có được quản lý;
- event name và semantics có ổn định;
- dữ liệu nhạy cảm có bị thêm ngoài ý muốn.

### 8.3. Consumer-driven contract tests

Consumer có thể công bố expectation về API mà nó sử dụng. Provider chạy verification để xác nhận thay đổi vẫn đáp ứng consumer.

Điều này hữu ích khi producer và consumer release độc lập. Nhưng contract test chỉ kiểm tra expectation đã khai báo; nó không thay thế test nghiệp vụ đầy đủ hoặc review versioning.

### 8.4. Database migration review

Migration cần được kiểm tra về:

- bảng/cột được sở hữu bởi module nào;
- thay đổi có tương thích với phiên bản app đang chạy không;
- expand-contract có cần thiết không;
- index/constraint có ảnh hưởng vận hành;
- rollback hoặc forward-fix được xử lý ra sao;
- consumer khác có truy cập schema này không.

Một CI rule có thể phát hiện migration xóa cột hoặc đổi kiểu, nhưng reviewer cần biết consumer và dữ liệu thật.

### 8.5. Kiểm tra quyền database

Nếu module chỉ nên đọc API của Payments, credential của Orders không nên có quyền đọc hoặc ghi trực tiếp bảng payment_transactions. Kiểm tra quyền ở database và môi trường triển khai tạo thêm một lớp bảo vệ bên ngoài source analysis.

## 9. Tổ chức review để bảo vệ ranh giới

CI kiểm tra điều có thể tự động hóa. Pull request review kiểm tra ý định, ngữ nghĩa và rủi ro thay đổi.

### 9.1. Reviewer cần biết mục đích thay đổi

Pull request nên nêu:

- vấn đề hoặc use case;
- module và ranh giới bị tác động;
- hợp đồng nào thay đổi;
- dependency mới;
- cách kiểm thử;
- khả năng tương thích;
- migration và rollback nếu có.

Thông tin này giúp reviewer đánh giá tác động ngoài file diff.

### 9.2. Câu hỏi review về dependency

- Module này có thực sự cần dependency mới không?
- Dependency thuộc layer và owner nào?
- Có thể dùng port hoặc API đã công bố không?
- Caller có bị buộc biết SDK, schema hoặc exception nội bộ không?
- Thay implementation sau này có buộc consumer sửa không?
- Có tạo vòng phụ thuộc hoặc shared state mới không?

### 9.3. Câu hỏi review về hợp đồng

- API hoặc event có thể hiểu độc lập với implementation không?
- Field và trạng thái có ngữ nghĩa rõ không?
- Thay đổi có backward-compatible không?
- Consumer nào cần phối hợp release?
- Lỗi, retry, idempotency và ordering có được mô tả?
- Có cần version hoặc deprecation?

### 9.4. Câu hỏi review về dữ liệu

- Ai sở hữu dữ liệu?
- Có truy cập trực tiếp schema của module khác không?
- Có thêm query, view hoặc stored procedure phụ thuộc bảng ngoài?
- Có thay đổi quyền truy cập hoặc retention?
- Có migration an toàn khi nhiều version cùng chạy?

### 9.5. Câu hỏi review về test

- Có architecture test cho dependency mới?
- Có contract test cho API/event?
- Có test cấu hình và wiring?
- Có kiểm tra lỗi và trường hợp biên?
- Test có phụ thuộc thứ tự hoặc shared state không?
- CI có chạy đúng test bắt buộc?

## 10. Pull request template và checklist

Template nên giúp tác giả tự đánh giá trước khi reviewer xem xét. Không nên biến template thành biểu mẫu dài mà không phục vụ quyết định.

Ví dụ nội dung:

~~~markdown
## Purpose
Mô tả vấn đề và hành vi mong muốn.

## Boundary impact
- Module/layer bị ảnh hưởng:
- Dependency mới hoặc bị loại bỏ:
- API/event/schema thay đổi:
- Ownership dữ liệu:

## Compatibility
- Consumer cần cập nhật:
- Backward compatibility:
- Migration/deprecation:

## Verification
- Architecture tests:
- Contract/integration tests:
- Error and edge cases:
- Rollback or recovery:

## Review notes
- Ngoại lệ kiến trúc (nếu có):
- Owner phê duyệt:
~~~

### 10.1. Giữ checklist ngắn và có giá trị

Không bắt tác giả trả lời mọi câu hỏi nếu pull request chỉ sửa lỗi chính tả hoặc tài liệu. Có thể dùng checklist có điều kiện: chỉ yêu cầu thông tin API, schema và migration khi thay đổi thực sự tác động các ranh giới đó.

### 10.2. Không dùng checkbox thay cho bằng chứng

Một checkbox được đánh dấu không chứng minh test đã chạy. CI status và log test là bằng chứng. Reviewer có thể yêu cầu liên kết tới contract diff, migration plan hoặc test report khi cần.

### 10.3. Xác định reviewer theo ownership

Thay đổi public API, schema hoặc module boundary nên có reviewer sở hữu module liên quan. CODEOWNERS hoặc cơ chế tương tự có thể yêu cầu review từ owner. Không cần yêu cầu toàn bộ team phê duyệt mọi thay đổi nhỏ.

## 11. Thiết kế pipeline CI theo tầng

CI nên cung cấp phản hồi nhanh cho lỗi thường gặp và dành kiểm tra tốn kém cho stage phù hợp.

~~~mermaid
flowchart TD
    A["Pull Request"]
    B["Format / Compile / Unit Tests"]
    C["Architecture Rules"]
    D["Dependency and API Checks"]
    E["Contract / Schema Checks"]
    F["Integration Tests"]
    G["Required Checks Pass?"]
    H["Review and Merge"]
    X["Block and Report Findings"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| X
~~~

### 11.1. Stage nhanh

Chạy:

- format và compile;
- unit tests;
- architecture tests;
- dependency rules;
- API/schema diff nhẹ.

Các bước này nên chạy sớm để developer nhận phản hồi trước khi tốn tài nguyên cho integration environment.

### 11.2. Stage tích hợp

Chạy:

- context/wiring tests;
- database migration tests;
- consumer/provider contract tests;
- broker hoặc HTTP integration tests;
- integration test cần container.

### 11.3. Stage trước release

Với thay đổi rủi ro cao, bổ sung:

- compatibility test với phiên bản consumer được hỗ trợ;
- performance hoặc load test;
- security review;
- deployment configuration validation;
- canary/rollback readiness.

Không phải mọi pull request đều cần chạy full load test. Pipeline cần phản ánh mức rủi ro và chi phí.

### 11.4. Required status checks

Các kiểm tra bảo vệ invariant quan trọng nên là required checks trước merge. Nếu job chỉ chạy nhưng không được dùng làm điều kiện merge, vi phạm vẫn có thể vào nhánh chính.

### 11.5. Không để pipeline phụ thuộc trạng thái không kiểm soát

Test cần dữ liệu và tài nguyên riêng. CI không nên dùng chung database hoặc queue mutable giữa các job mà không có namespace và cleanup rõ. Một architecture gate flaky sẽ khiến developer mất niềm tin và tìm cách bỏ qua nó.

## 12. Ví dụ GitHub Actions cho kiểm tra ranh giới

Ví dụ tối giản:

~~~yaml
name: Boundary checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run architecture tests
        run: ./gradlew test --tests '*ArchitectureTest'

  contracts:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate API and event schemas
        run: ./scripts/validate-contracts.sh
~~~

Đây là ví dụ minh họa; action version, Java version và command cần khớp repository thực tế. Script contract validation phải tồn tại và trả exit code khác 0 khi phát hiện breaking change không được phê duyệt.

### 12.1. Giữ kết quả có thể truy vết

CI nên lưu:

- test report;
- dependency graph hoặc API diff;
- schema compatibility report;
- commit và tool version;
- rule bị vi phạm;
- file hoặc class liên quan.

Kết quả giúp reviewer hiểu tại sao gate fail và developer có thể tái hiện local.

### 12.2. Không chạy lệnh giả để tạo cảm giác kiểm tra

Một bước CI chỉ in ra “boundary checks passed” mà không thực thi rule không có giá trị. Script phải kiểm tra artifact thực, trả exit code đúng và được test khi chính rule thay đổi.

### 12.3. Bảo vệ workflow

Workflow CI có quyền truy cập token hoặc secret cần được bảo vệ. Pull request từ nguồn không tin cậy không nên được cấp quyền ghi hoặc secret nhạy cảm nếu không cần. Kiểm tra ranh giới không nên tạo ra một con đường mới để lộ credential.

## 13. Phân biệt lỗi chặn merge và cảnh báo

Không phải mọi phát hiện đều cần chặn. Nếu mọi cảnh báo đều thành blocker, nhóm dễ bị quá tải và mất niềm tin vào pipeline.

### 13.1. Nên chặn khi vi phạm invariant rõ

Ví dụ:

- domain import provider SDK bị cấm;
- tạo dependency cycle mới giữa module;
- public API xóa field mà consumer đang được hỗ trợ;
- event schema không tương thích;
- dependency có lỗ hổng nghiêm trọng theo policy;
- application truy cập package persistence nội bộ đã bị cấm.

### 13.2. Có thể cảnh báo khi cần đánh giá ngữ cảnh

Ví dụ:

- tăng số dependency bắc cầu;
- thêm wrapper có vẻ chuyển tiếp;
- tăng coupling metric;
- thêm package import chưa được phân loại;
- tăng kích thước public API;
- có thay đổi cần owner review.

Những cảnh báo này nên được đưa vào review với lý do, không tự động coi mọi trường hợp là lỗi.

### 13.3. Không bỏ qua cảnh báo lâu dài

Nếu warning luôn bị bỏ qua, hãy xem lại rule có quá rộng, không có owner hoặc không liên quan tới rủi ro thật. Điều chỉnh rule thay vì để một danh sách cảnh báo không ai đọc.

### 13.4. Có thể nâng mức dần

Khi codebase mới áp dụng rule, bắt đầu bằng report-only để hiểu baseline. Sau khi phân loại legacy và sửa lỗi, chuyển vi phạm mới thành gate. Không dùng report-only vô thời hạn cho invariant quan trọng.

## 14. Quản lý ngoại lệ có kiểm soát

Một số thay đổi cần vượt qua ranh giới tạm thời hoặc có chủ đích. Ngoại lệ phải rõ phạm vi và owner.

### 14.1. Ngoại lệ cần có lý do

Ví dụ:

- migration từng bước từ legacy module;
- integration tạm thời với thư viện chưa có adapter;
- generated code cần import framework;
- composition root phải tham chiếu implementation cụ thể;
- một module cũ chưa thể tách shared schema ngay.

Lý do phải nêu được vì sao quy tắc chung không áp dụng cho trường hợp này và biện pháp giới hạn tác động.

### 14.2. Ghi nhận ngoại lệ

Một waiver nên chứa:

- rule bị miễn;
- package/file/module cụ thể;
- lý do;
- người phê duyệt;
- owner xử lý;
- ngày hết hạn hoặc điều kiện loại bỏ;
- biện pháp kiểm soát thay thế.

Không dùng wildcard toàn repository nếu ngoại lệ chỉ cần cho một class.

### 14.3. Ngoại lệ không được che lỗi khác

Suppression nên giới hạn ở một rule và một vùng code. Tránh tắt toàn bộ architecture test hoặc bỏ qua tất cả lỗi trong package.

### 14.4. Theo dõi waiver hết hạn

CI hoặc công cụ quản lý issue có thể nhắc khi waiver hết hạn. Nếu không còn nhu cầu, xóa suppression và rule exception. Nếu vẫn cần, review lại lý do và rủi ro.

### 14.5. Không phê duyệt ngoại lệ bởi chính tác giả một cách mặc định

Với ranh giới quan trọng, owner của module hoặc architecture reviewer nên phê duyệt. Quy trình phải đủ nhẹ để không biến mọi thay đổi nhỏ thành thủ tục dài.

## 15. Áp dụng vào codebase hiện hữu

Một codebase lâu năm có thể đã vi phạm nhiều ranh giới. Bật hàng loạt rule nghiêm ngặt có thể làm CI đỏ toàn bộ và không giúp nhóm tiến lên.

### 15.1. Thiết lập baseline

Chạy rule trên code hiện tại và lưu các vi phạm đã tồn tại. Phân loại theo:

- mức độ rủi ro;
- module owner;
- khả năng sửa;
- ảnh hưởng tới release;
- vi phạm mới hay legacy.

### 15.2. Chặn vi phạm mới trước

Có thể cấu hình rule chỉ fail khi pull request tạo thêm vi phạm so với baseline. Điều này ngăn kiến trúc xấu đi trong khi nhóm xử lý legacy dần.

### 15.3. Ưu tiên ranh giới có tác động lớn

Bắt đầu với:

- domain phụ thuộc framework hoặc provider;
- module truy cập persistence nội bộ của nhau;
- dependency cycle;
- public API làm lộ implementation;
- shared schema gây triển khai phối hợp;
- event contract không có versioning.

### 15.4. Tạo kế hoạch giảm legacy

Mỗi nhóm vi phạm cần:

- owner;
- mục tiêu giảm;
- milestone;
- cách đo;
- điều kiện đóng.

Không cần refactor toàn bộ trước khi đưa một rule hữu ích vào CI.

### 15.5. Tránh baseline trở thành danh sách miễn trừ vĩnh viễn

Baseline cần có quy trình giảm. Nếu không, mọi vi phạm cũ được bảo vệ mãi mãi và rule không tạo tiến bộ.

## 16. Giữ kiểm tra nhanh, ổn định và dễ sửa

CI gate chỉ hữu ích nếu đáng tin cậy và có phản hồi đủ nhanh.

### 16.1. Ưu tiên deterministic

Architecture test không nên phụ thuộc network, dữ liệu production hoặc thời gian thực. Cùng một commit và cùng toolchain nên cho kết quả ổn định.

### 16.2. Chia test theo thời gian và rủi ro

- fast checks: import rules, build graph, unit/architecture tests;
- medium checks: context, contract, migration và integration tests;
- slow checks: load, end-to-end, canary preparation và security assessment.

### 16.3. Cache hợp lý

Có thể cache dependency download và build output nếu key bao gồm file lock, toolchain và cấu hình cần thiết. Không cache kết quả test theo cách làm bỏ qua source hoặc rule mới.

### 16.4. Thông báo lỗi hữu ích

Một lỗi tốt nên nói:

- rule nào bị vi phạm;
- class/package/module nào liên quan;
- dependency bị cấm là gì;
- cách tìm tài liệu hoặc owner;
- cách chạy lại kiểm tra local.

Tránh thông báo chỉ có “Architecture test failed” mà không có chi tiết.

### 16.5. Kiểm tra chính rule

Rule cũng là code và có thể sai. Khi thêm hoặc sửa rule, cần test rằng:

- một ví dụ vi phạm bị phát hiện;
- một ví dụ hợp lệ được chấp nhận;
- ngoại lệ được giới hạn đúng;
- phạm vi source set đúng;
- rule không vô tình loại bỏ package quan trọng.

## 17. Đưa kiểm tra vào workflow developer

CI là lớp bảo vệ cuối trước merge, nhưng feedback sớm giúp giảm chi phí sửa.

### 17.1. Chạy local

Các lệnh architecture test và contract validation nên dễ tìm trong README kỹ thuật hoặc build task. Developer có thể chạy cùng lệnh CI trước khi mở pull request.

### 17.2. IDE feedback

Một số quy tắc import, dependency hoặc formatting có thể được tích hợp IDE. Đây là feedback sớm, nhưng CI vẫn là nguồn quyết định chung vì không phải mọi developer có cùng plugin hoặc cấu hình.

### 17.3. Pre-commit hook

Hook có thể chạy kiểm tra nhanh, nhưng không nên đặt integration suite nặng khiến commit workflow chậm. Hook cũng có thể bị bỏ qua; không thay required CI checks.

### 17.4. Tài liệu rule

Mỗi rule cần một trang hoặc đoạn hướng dẫn ngắn giải thích:

- vì sao tồn tại;
- ví dụ vi phạm;
- cách sửa;
- ngoại lệ hợp lệ;
- owner để hỏi.

Developer hiểu lý do sẽ ít tìm cách lách gate hơn.

## 18. Theo dõi hiệu quả của boundary checks

Không chỉ đo số lượng rule hoặc số lỗi CI. Hãy xem các kiểm tra có giảm tác động dây chuyền và cải thiện khả năng bảo trì hay không.

### 18.1. Chỉ số phát hiện

- số vi phạm mới được CI phát hiện;
- số vi phạm được sửa trước merge;
- loại ranh giới thường bị vi phạm;
- số false positive;
- số waiver đang hoạt động và đã hết hạn.

### 18.2. Chỉ số chất lượng

- số module bị ảnh hưởng khi thay implementation;
- số consumer cần sửa khi đổi API;
- thời gian nâng cấp dependency;
- số release cần phối hợp;
- số lỗi contract sau triển khai;
- thời gian điều tra dependency failure.

### 18.3. Chỉ số trải nghiệm developer

- thời gian CI;
- tỷ lệ test flaky;
- thời gian từ lúc tạo pull request đến feedback;
- số lần rerun do môi trường;
- tỷ lệ cảnh báo bị bỏ qua.

Một gate có nhiều cảnh báo sai hoặc mất quá nhiều thời gian có thể làm giảm chất lượng quy trình dù số rule rất lớn.

### 18.4. Đánh giá theo xu hướng

So sánh theo tháng hoặc release, xem vi phạm mới có giảm, legacy có được xử lý và thời gian thay đổi có cải thiện không. Không dùng một tuần hoặc một pull request đơn lẻ để kết luận hiệu quả.

## 19. Những sai lầm thường gặp

### 19.1. Chỉ có checklist, không có kiểm tra tự động

Checklist giúp reviewer nhưng không bảo đảm mọi pull request được kiểm tra nhất quán. Các invariant có thể diễn đạt chính xác nên được mã hóa thành test hoặc CI rule.

### 19.2. Chỉ có CI, không có review ngữ nghĩa

Rule import không biết trạng thái có đúng nghĩa hay không. Schema diff không biết consumer dùng field theo cách nào. Reviewer vẫn phải đánh giá semantics, ownership và tác động.

### 19.3. Cấm quá rộng

Cấm mọi dependency framework có thể chặn adapter hoặc composition root hợp lệ. Rule cần phân biệt layer và trách nhiệm.

### 19.4. Chặn merge bằng rule không có owner

Developer không biết hỏi ai hoặc sửa thế nào. Mỗi rule quan trọng cần owner và hướng dẫn.

### 19.5. Tắt rule khi có legacy

Legacy không phải lý do bỏ toàn bộ kiểm tra. Dùng baseline và chặn vi phạm mới, sau đó giảm dần nợ kiến trúc.

### 19.6. Waiver không có hạn

Ngoại lệ tồn tại mãi sẽ trở thành đường đi chính thức ngoài kiến trúc. Ghi owner và ngày review.

### 19.7. Architecture test phụ thuộc thứ tự hoặc trạng thái dùng chung

Rule test flaky làm CI mất độ tin cậy. Test phải deterministic, độc lập và không dùng shared mutable state không kiểm soát.

### 19.8. Chỉ đo coverage hoặc số lượng rule

Nhiều rule không đồng nghĩa ranh giới tốt. Đo tác động thay đổi, consumer compatibility và chi phí bảo trì.

### 19.9. Dùng suppression để làm pipeline xanh

Suppression rộng che vi phạm thật. Ngoại lệ phải hẹp, có lý do, owner và thời hạn.

### 19.10. Không cập nhật rule khi kiến trúc thay đổi

Rule cũ có thể chặn cấu trúc mới hợp lệ hoặc không còn bảo vệ đúng ranh giới. Thay đổi kiến trúc cần cập nhật tài liệu, rule và test tương ứng.

## 20. Quy trình đưa một boundary rule vào review và CI

1. **Xác định rủi ro:** thay đổi nào có thể tạo coupling hoặc tác động dây chuyền?
2. **Chọn ranh giới:** layer, module, API, schema, event hay tài nguyên?
3. **Viết quy tắc:** nêu rõ điều được phép và bị cấm.
4. **Chọn cách kiểm tra:** static rule, architecture test, contract test, config test hay review.
5. **Tạo ví dụ:** một trường hợp vi phạm và một trường hợp hợp lệ.
6. **Thiết lập baseline:** xác định nợ kiến trúc hiện có.
7. **Gắn vào local workflow:** giúp developer chạy trước khi push.
8. **Gắn vào CI:** required check cho invariant quan trọng.
9. **Cải thiện thông báo:** nêu class, dependency, rule và cách sửa.
10. **Định nghĩa waiver:** owner, phạm vi, lý do và ngày hết hạn.
11. **Cập nhật PR template:** hỏi về contract, ownership, consumer và test liên quan.
12. **Theo dõi kết quả:** false positive, thời gian CI, vi phạm mới và change impact.
13. **Review định kỳ:** bỏ rule không còn phù hợp và bổ sung ranh giới mới.

## 21. Checklist review pull request

Trước khi approve một thay đổi có tác động kiến trúc, hãy kiểm tra:

- [ ] Thay đổi có làm đổi hướng phụ thuộc giữa layer hoặc module?
- [ ] Dependency mới có được đặt ở đúng owner?
- [ ] Application/domain có bị lộ SDK, ORM entity hoặc framework type?
- [ ] Module có truy cập package hoặc schema nội bộ của module khác?
- [ ] API/event/schema có thay đổi và đã đánh giá compatibility?
- [ ] Consumer nào cần cập nhật hoặc phối hợp release?
- [ ] Có contract test hoặc architecture test tương ứng?
- [ ] Có thay đổi cấu hình, profile, secret hoặc wiring?
- [ ] Có shared state hoặc temporal coupling mới?
- [ ] Migration có tương thích với các phiên bản đang chạy?
- [ ] CI required checks đã pass?
- [ ] Ngoại lệ có owner, lý do và thời hạn?
- [ ] Thông tin trong pull request đủ để người khác hiểu tác động?

## 22. Checklist thiết kế CI gate

Trước khi bật một rule thành required check, hãy hỏi:

- [ ] Rule bảo vệ một invariant kiến trúc có ý nghĩa?
- [ ] Phạm vi source, module và test được xác định?
- [ ] Có kiểm tra cả trường hợp hợp lệ và vi phạm?
- [ ] Rule deterministic và chạy ổn định?
- [ ] Thời gian thực thi phù hợp với stage?
- [ ] Lỗi có chỉ rõ dependency hoặc contract vi phạm?
- [ ] Developer có thể chạy local?
- [ ] Có owner duy trì rule và tài liệu?
- [ ] Có cách xử lý legacy và waiver hẹp?
- [ ] CI gate thực sự được đặt làm điều kiện merge?
- [ ] Kết quả được lưu để review và điều tra?
- [ ] Có chỉ số để đánh giá false positive và hiệu quả?

## 23. Ghi nhớ

- Ranh giới kiến trúc cần được kiểm tra liên tục vì dependency có thể lan vào qua những thay đổi nhỏ.
- Static rule phù hợp với import, dependency graph, layer và package ownership.
- Contract test phù hợp với API, event, schema và semantics mà consumer dựa vào.
- Context/integration test xác minh wiring, cấu hình và giao tiếp thực tế.
- Reviewer đánh giá ownership, ngữ nghĩa, tác động thay đổi và các phụ thuộc không thể suy ra tự động.
- CI nên chặn invariant rõ ràng, cảnh báo các tín hiệu cần đánh giá và cung cấp thông báo có thể hành động.
- Legacy được quản lý bằng baseline và chặn vi phạm mới, không phải tắt toàn bộ rule.
- Waiver phải hẹp, có owner, lý do và thời hạn review.
- Hiệu quả được đo bằng change impact, consumer compatibility, độ ổn định và chi phí feedback, không chỉ số lượng rule.

Khi review và CI cùng bảo vệ những hợp đồng quan trọng, ranh giới không còn phụ thuộc hoàn toàn vào trí nhớ của từng developer. Nhóm có thể phát hiện sớm dependency đi sai hướng, giữ API và dữ liệu trong phạm vi ownership, đồng thời dành review thủ công cho những quyết định ngữ nghĩa mà công cụ không thể thay thế.
