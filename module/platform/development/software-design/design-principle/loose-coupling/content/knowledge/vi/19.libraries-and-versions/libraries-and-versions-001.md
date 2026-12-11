# Phân biệt phụ thuộc API công khai với phụ thuộc triển khai

Một module thường sử dụng thư viện hoặc thành phần khác để thực hiện công việc. Tuy nhiên, không phải mọi lớp, package hay chi tiết bên trong thư viện đều nên trở thành một phần hợp đồng mà consumer phải biết. **Phụ thuộc API công khai** là phụ thuộc vào những kiểu và hành vi được nhà cung cấp chủ ý công bố, tài liệu hóa và hỗ trợ cho consumer. **Phụ thuộc triển khai** là phụ thuộc vào cách thư viện thực hiện công việc bên trong, chẳng hạn lớp cụ thể, cấu trúc dữ liệu, thư viện phụ trợ hoặc chi tiết runtime có thể thay đổi.

Khi consumer phụ thuộc vào API công khai ổn định, nhà cung cấp có thể thay đổi implementation mà ít ảnh hưởng đến consumer. Khi consumer dùng trực tiếp lớp triển khai hoặc kiểu của thư viện phụ trợ, quyết định nội bộ đã rò qua ranh giới và trở thành một hợp đồng ngầm. Một nâng cấp thư viện khi đó có thể buộc nhiều module sửa mã, thay đổi cấu hình hoặc phát hành đồng bộ.

Trong thiết kế liên kết lỏng, cần xác định rõ phần nào là hợp đồng được hỗ trợ và phần nào là lựa chọn triển khai. Điều này giúp kiểm soát tác động dây chuyền khi nâng cấp thư viện, thay provider hoặc tái cấu trúc nội bộ, đồng thời giữ bề mặt API nhỏ và có ý nghĩa.

Sau bài học, người học có thể phân biệt API công khai với implementation detail, nhận diện phụ thuộc triển khai bị lộ qua chữ ký và kiểu dữ liệu, tổ chức ranh giới thư viện, đánh giá phạm vi tương thích khi nâng phiên bản và kiểm thử consumer qua hợp đồng được hỗ trợ.

## 1. API công khai là hợp đồng cộng tác

API (*Application Programming Interface*) là tập hợp các điểm tương tác mà một thành phần cung cấp cho thành phần khác. API có thể gồm:

- Kiểu dữ liệu, interface, class, record và enum được công bố.
- Constructor, method, property, constant và event.
- Quy tắc đầu vào, đầu ra, exception và trạng thái có thể quan sát.
- Giao thức, schema hoặc endpoint nếu thành phần được truy cập qua mạng.
- SPI (*Service Provider Interface*) cho phép bên khác cung cấp implementation theo một hợp đồng đã định nghĩa.

Một API công khai tốt mô tả điều consumer được phép dựa vào. Nó cần làm rõ ý nghĩa phương thức, điều kiện trước/sau, nullability, thread safety, ownership tài nguyên, lỗi có thể xảy ra và các giới hạn quan trọng.

**Tính công khai về cú pháp chưa tự động đồng nghĩa với hợp đồng được hỗ trợ.** Một class Java có modifier `public` có thể chỉ là lớp hỗ trợ nội bộ bị lộ do cấu trúc package hoặc do giới hạn kỹ thuật. Nhà cung cấp cần xác định rõ package/module nào là API được hỗ trợ, tài liệu nào là hợp đồng và chính sách tương thích áp dụng cho phần nào.

## 2. Implementation detail là gì?

Implementation detail là quyết định nội bộ giúp API thực hiện hành vi đã cam kết. Ví dụ:

- Một API `CustomerRepository` hiện được triển khai bằng JDBC, nhưng có thể chuyển sang JPA hoặc dịch vụ lưu trữ từ xa.
- Một phương thức tìm kiếm hiện dùng `HashMap`, nhưng có thể chuyển sang cache phân tán.
- Một client thanh toán dùng SDK của nhà cung cấp A, nhưng có thể chuyển sang nhà cung cấp B.
- Một thư viện dùng thread pool, retry helper hoặc JSON parser nội bộ.
- Cấu trúc bảng, tên cột, thuật toán lập chỉ mục hoặc thứ tự gọi các hàm private.
- Cách tổ chức package nội bộ, class package-private hoặc lớp adapter không nằm trong API được hỗ trợ.

Implementation có thể thay đổi miễn là hành vi công khai và các bảo đảm được cam kết vẫn được giữ. Nếu consumer truy cập trực tiếp những chi tiết này, chúng không còn thực sự nội bộ đối với consumer đó.

## 3. Ví dụ: phụ thuộc vào kiểu cụ thể thay vì hợp đồng

Giả sử thư viện lưu trữ cung cấp một API tìm khách hàng:

```java
public final class CustomerStore {
    public HashMap<String, CustomerRow> loadCustomers() {
        // Implementation hiện tại đọc dữ liệu và tạo HashMap.
        return new HashMap<>();
    }
}
```

Consumer gọi API và phụ thuộc trực tiếp vào `HashMap` cùng `CustomerRow`:

```java
CustomerStore store = new CustomerStore();
HashMap<String, CustomerRow> rows = store.loadCustomers();
```

Nếu thư viện muốn chuyển sang trả dữ liệu theo trang, dùng cache hoặc ánh xạ sang một kiểu khác, chữ ký công khai phải đổi. Consumer có thể đang gọi các method riêng của `CustomerRow`, sửa map hoặc giả định dữ liệu luôn nằm trong bộ nhớ.

Một hợp đồng hướng nhu cầu có thể được thiết kế như sau:

```java
public interface CustomerDirectory {
    Optional<Customer> findById(CustomerId id);
}

public record CustomerId(String value) {}

public record Customer(String id, String displayName) {}
```

Consumer chỉ biết thao tác và kiểu dữ liệu được cam kết. Implementation có thể dùng `HashMap`, database, cache hoặc gọi một API từ xa mà không buộc consumer biết cách lưu trữ.

Điều quan trọng không phải là luôn dùng interface thay cho class. Điều quan trọng là API chỉ công bố những khái niệm consumer cần, không làm lộ cấu trúc triển khai mà nhà cung cấp cần quyền thay đổi.

## 4. Phân biệt public API với modifier `public` trong Java

Java có các mức truy cập ngôn ngữ như `private`, package-private, `protected` và `public`. Chúng kiểm soát khả năng truy cập từ mã nguồn, nhưng không tự quyết định chính sách hỗ trợ API của một thư viện.

| Mức truy cập | Phạm vi chính | Ý nghĩa khi thiết kế thư viện |
|---|---|---|
| `private` | Bên trong class khai báo | Phù hợp cho chi tiết nội bộ cần được che giấu |
| Package-private | Các class trong cùng package | Hữu ích cho cộng tác nội bộ; không phải API truy cập thông thường từ package khác |
| `protected` | Cùng package và subclass theo quy tắc Java | Mở rộng bề mặt kế thừa; có thể tạo hợp đồng với subclass |
| `public` | Có thể truy cập từ mã phù hợp | Có thể là API công khai, nhưng cần xác nhận được tài liệu hóa và hỗ trợ |

Nếu thư viện đặt implementation class là `public` để framework có thể khởi tạo hoặc để phục vụ một cấu trúc nội bộ, điều đó không nhất thiết có nghĩa consumer được khuyến khích phụ thuộc vào nó. Tài liệu và chính sách tương thích phải chỉ rõ loại API nào được hỗ trợ.

### 4.1. Java Platform Module System

Với Java Platform Module System (JPMS), module có thể khai báo package được export:

```java
module com.example.customer {
    exports com.example.customer.api;
}
```

Package `com.example.customer.api` được export cho module khác truy cập theo quy tắc module. Package không được export có thể giữ implementation nội bộ khỏi consumer module thông thường. Nếu cần giới hạn cho một module cụ thể, có thể dùng qualified exports.

`exports` không tự tạo ra chính sách tương thích, nhưng nó giúp thể hiện ranh giới module ở cấp hệ thống. Các lớp public trong package không được export không tự trở thành API truy cập rộng cho mọi module khác.

## 5. Phụ thuộc triển khai có thể rò qua chữ ký API

Một API có thể trông nhỏ nhưng vẫn làm lộ implementation thông qua kiểu tham số, kiểu trả về, exception hoặc annotation.

| Cách rò rỉ | Ví dụ | Tác động |
|---|---|---|
| Trả về lớp collection cụ thể | `HashMap<String, Row>` | Consumer phụ thuộc cấu trúc và khả năng mutable của map |
| Trả về entity ORM | `HibernateCustomerEntity` | Consumer phụ thuộc ORM và schema mapping |
| Nhận kiểu SDK vendor | `StripeRequest` trong API nghiệp vụ | Consumer bị gắn với nhà cung cấp thanh toán |
| Ném exception riêng của thư viện nội bộ | `InternalPoolException` | Consumer phải biết cơ chế lỗi của implementation |
| Yêu cầu annotation framework | `@FrameworkManaged` trên class consumer | Consumer phụ thuộc framework hoặc cơ chế runtime |
| Trả về implementation concrete | `DefaultCustomerDirectory` | Consumer có thể gọi method không thuộc hợp đồng cần thiết |
| Công bố field cấu hình nội bộ | `internalCacheSize` | Consumer phụ thuộc vào một lựa chọn vận hành có thể thay đổi |

Khi thiết kế API, hãy xem xét toàn bộ kiểu xuất hiện trong chữ ký và hợp đồng hành vi. Nếu một kiểu thuộc thư viện khác, consumer sẽ phải đưa thư viện đó vào compile classpath và chấp nhận phạm vi tương thích của nó.

## 6. Phân biệt compile-time dependency và runtime dependency

Một dependency có thể xuất hiện ở nhiều giai đoạn:

- **Compile-time:** mã nguồn consumer cần kiểu hoặc method của dependency để biên dịch.
- **Runtime:** ứng dụng cần thư viện để thực thi, dù mã nguồn consumer không trực tiếp sử dụng kiểu đó.
- **Test-time:** thư viện chỉ cần để chạy kiểm thử, mock, fixture hoặc test engine.
- **Build-time/tooling:** plugin hoặc processor được dùng khi build nhưng không nhất thiết nằm trong runtime artifact.

Nếu kiểu của một thư viện phụ trợ xuất hiện trong public API, consumer thường cần dependency đó trên compile classpath. Khi thư viện chỉ dùng dependency ở bên trong implementation, consumer không nên phải biên dịch trực tiếp với dependency đó.

### 6.1. Ví dụ Gradle Java Library

Với plugin `java-library`, `api` và `implementation` biểu đạt cách dependency được phơi bày cho consumer:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("com.example:customer-contract:2.1.0")
    implementation("org.postgresql:postgresql:42.7.4")
}
```

Trong ví dụ:

- `customer-contract` có thể được khai báo là `api` nếu kiểu của nó xuất hiện trong public API mà consumer cần biên dịch.
- PostgreSQL driver là chi tiết triển khai nếu chỉ repository nội bộ sử dụng nó; khi đó `implementation` tránh đưa driver vào compile classpath của consumer như một dependency API.
- Dependency `implementation` vẫn có thể cần ở runtime và được Gradle xử lý trong runtime classpath theo cấu hình phù hợp.

Không nên chọn `api` chỉ vì thư viện được dùng nhiều hoặc quan trọng. Chọn dựa trên việc consumer có cần kiểu của dependency đó để biên dịch với public API hay không.

### 6.2. Maven và dependency transitivity

Trong Maven, dependency scope và cấu trúc module ảnh hưởng đến dependency được truyền cho consumer. Dependency `compile` thường có tính transitive; các scope như `runtime`, `provided` và `test` có hành vi khác nhau. Maven không có cấu hình `api`/`implementation` tương đương trực tiếp như Gradle Java Library.

Khi công bố artifact Maven, cần xem xét POM được phát hành, dependency transitives và kiểu xuất hiện trong chữ ký public API. Nếu consumer cần một thư viện để biên dịch vì public signature sử dụng kiểu của nó, dependency đó phải được cung cấp phù hợp cho compile classpath của consumer.

## 7. Tách implementation bằng adapter

Khi cần tích hợp thư viện ngoài, một adapter có thể giữ dependency vào API vendor ở phía hạ tầng. Module nghiệp vụ định nghĩa hợp đồng theo nhu cầu của nó.

```java
// Hợp đồng thuộc module nghiệp vụ.
public interface PaymentGateway {
    PaymentOutcome charge(PaymentCommand command);
}

public record PaymentCommand(String orderId, long amountInVnd) {}

public record PaymentOutcome(boolean approved, String reference) {}
```

Adapter biết SDK cụ thể:

```java
final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorSdkClient client;

    VendorPaymentAdapter(VendorSdkClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome charge(PaymentCommand command) {
        VendorResponse response = client.createCharge(
            new VendorRequest(command.orderId(), command.amountInVnd())
        );
        return new PaymentOutcome(
            response.isApproved(),
            response.transactionReference()
        );
    }
}
```

Service nghiệp vụ nhận `PaymentGateway` qua constructor. Nó không cần import `VendorSdkClient`, `VendorRequest` hoặc `VendorResponse`.

```mermaid
flowchart LR
    U[Use Case / Policy] -->|phụ thuộc| P[PaymentGateway]
    A[VendorPaymentAdapter] -->|implements| P
    A --> V[Vendor SDK]
    C[Composition Root] -->|inject| U
    C -->|creates| A
```

Adapter không làm biến mất dependency vào vendor; nó cô lập dependency đó trong một module có trách nhiệm chuyển đổi. Khi đổi provider, adapter và cấu hình có thể thay đổi trong khi hợp đồng nghiệp vụ giữ nguyên.

## 8. Tách API khỏi implementation trong chính thư viện của mình

Khi xây dựng thư viện, có thể tổ chức package thành các phần rõ ràng:

```text
com.example.catalog.api
  CustomerDirectory.java
  Customer.java
  CustomerId.java

com.example.catalog.internal
  DefaultCustomerDirectory.java
  JdbcCustomerStore.java
  CustomerRowMapper.java

com.example.catalog.bootstrap
  CatalogFactory.java
```

Package `api` chứa các kiểu được hỗ trợ cho consumer. Package `internal` chứa implementation có thể thay đổi. `CatalogFactory` có thể cung cấp cách tạo đối tượng mà không bắt consumer tự khởi tạo lớp nội bộ.

Một factory có thể như sau:

```java
public final class CatalogFactory {
    private CatalogFactory() {}

    public static CustomerDirectory create(CatalogConfig config) {
        // Chọn và lắp ráp implementation nội bộ.
        return new DefaultCustomerDirectory(config);
    }
}
```

Consumer chỉ cần biết `CatalogFactory`, `CatalogConfig` và `CustomerDirectory`. Nếu sau này thư viện thay `DefaultCustomerDirectory` bằng một implementation khác, consumer không phải thay import.

Nếu dùng JPMS, có thể export package `api` và không export `internal`. Nếu không dùng module system, có thể dùng package naming, visibility và quy ước tài liệu để biểu đạt ranh giới, nhưng cần hiểu rằng Java package-private không ngăn mọi hình thức truy cập reflection trong mọi môi trường.

## 9. API công khai cần nhỏ và ổn định

Mỗi method, type, constructor, exception và annotation được công bố đều có thể trở thành thứ consumer dựa vào. Khi API càng rộng, nhà cung cấp càng khó thay đổi nội bộ.

Một API nên:

- Chỉ công bố hành vi consumer cần.
- Dùng kiểu dữ liệu có ý nghĩa trong miền hoặc hợp đồng chung ổn định.
- Tránh trả về collection mutable hoặc implementation concrete nếu không có lý do.
- Không làm lộ entity ORM, class SDK hoặc cấu trúc cache nội bộ.
- Mô tả rõ exception, nullability, thread safety và ownership tài nguyên.
- Hạn chế `protected` extension point nếu không có nhu cầu kế thừa được hỗ trợ.
- Cung cấp factory hoặc builder khi việc tạo implementation cần được kiểm soát.
- Tách API dùng cho consumer khỏi SPI dùng cho provider nếu yêu cầu khác nhau.

Không nên che giấu một kiểu cần thiết đến mức consumer không thể làm việc hiệu quả. Mục tiêu là công bố đúng hợp đồng cần thiết và giữ phần còn lại có thể thay đổi.

## 10. Phụ thuộc vào API vẫn có rủi ro tương thích

API công khai không có nghĩa là không bao giờ thay đổi. Nhà cung cấp có thể phát hành phiên bản mới với breaking changes, nhưng cần có chính sách và tín hiệu rõ ràng.

Các thay đổi có thể ảnh hưởng consumer:

- Xóa hoặc đổi tên method, class, field hay package.
- Thay kiểu tham số hoặc kiểu trả về.
- Thu hẹp quyền truy cập hoặc thay đổi constructor.
- Thay exception hoặc ngữ nghĩa lỗi.
- Thay hành vi mặc định, thứ tự xử lý hoặc bảo đảm thread safety.
- Thay schema hoặc semantics của message/API từ xa.
- Nâng phiên bản dependency công khai làm thay đổi API transitively.

Vì vậy, cần phân biệt **source compatibility**, **binary compatibility** và **behavioral compatibility**:

- Source compatibility: consumer có thể biên dịch lại với phiên bản mới mà không cần sửa mã nguồn.
- Binary compatibility: bytecode đã biên dịch trước đó vẫn liên kết và chạy được với phiên bản mới theo môi trường hỗ trợ.
- Behavioral compatibility: hành vi quan sát được vẫn đáp ứng hợp đồng và kỳ vọng đã công bố.

Một thay đổi có thể giữ source compatibility nhưng phá behavioral compatibility, ví dụ đổi timeout mặc định hoặc thay cách xử lý lỗi. Kiểm tra tương thích cần xét cả API hình thức lẫn hành vi.

## 11. Semantic Versioning và chính sách nâng phiên bản

Semantic Versioning (SemVer) thường dùng dạng `MAJOR.MINOR.PATCH`:

- PATCH: sửa lỗi tương thích ngược theo chính sách phiên bản.
- MINOR: thêm chức năng tương thích ngược.
- MAJOR: thay đổi có thể phá vỡ tương thích.

SemVer hữu ích khi nhà cung cấp xác định rõ public API và tuân thủ quy tắc đã công bố. Nó không bảo vệ consumer nếu implementation detail bị dùng như API ngầm, hoặc nếu nhà cung cấp không áp dụng chính sách SemVer một cách nhất quán.

Ví dụ, consumer dùng `CustomerDirectory` và `Customer` trong package API có thể kỳ vọng các thay đổi tương thích trong cùng major version theo cam kết thư viện. Nếu consumer import `com.example.catalog.internal.DefaultCustomerDirectory`, nhà cung cấp có thể đổi hoặc xóa lớp này mà không xem đó là breaking change đối với API được hỗ trợ.

Khi nâng phiên bản:

1. Đọc release notes và migration guide.
2. Kiểm tra thay đổi public API và dependency transitives.
3. Chạy compile/test của consumer với phiên bản mới.
4. Chạy contract và integration test cho adapter.
5. Đánh giá thay đổi hành vi, cấu hình, timeout và bảo mật.
6. Triển khai theo môi trường hoặc canary nếu mức độ ảnh hưởng yêu cầu.

## 12. Dấu hiệu consumer đang phụ thuộc vào implementation

Khi rà soát mã nguồn, hãy tìm:

- Import package có tên `internal`, `impl`, `legacy`, `vendor` hoặc package không được tài liệu hóa.
- Chữ ký public của module chứa class từ ORM, SDK hoặc thư viện phụ trợ.
- Consumer cast từ interface sang implementation cụ thể để gọi thêm method.
- Consumer dùng reflection để truy cập field hoặc method private.
- Consumer dựa vào thứ tự iteration của collection dù hợp đồng không cam kết.
- Consumer giả định cache, thread pool hoặc cấu trúc dữ liệu nội bộ.
- Consumer bắt exception riêng của implementation thay vì lỗi được hợp đồng công bố.
- Consumer truy cập class public nhưng nhà cung cấp đánh dấu internal/unsupported hoặc không tài liệu hóa.

Không phải mọi import package vendor đều sai. Adapter ở ranh giới có thể cần import SDK. Vấn đề là dependency đó có lan vào module nghiệp vụ và consumer không liên quan hay không.

## 13. Ví dụ: API collection và khả năng thay đổi implementation

Giả sử API công khai trả `ArrayList<Customer>`:

```java
public ArrayList<Customer> findActiveCustomers() {
    return new ArrayList<>(loadFromDatabase());
}
```

Consumer có thể dựa vào các method của `ArrayList`, sửa danh sách trả về hoặc giả định dữ liệu luôn được materialize đầy đủ. Nếu nhà cung cấp muốn chuyển sang lazy paging hoặc streaming, chữ ký và hành vi phải thay đổi.

API có thể trả một abstraction phù hợp hơn:

```java
public List<Customer> findActiveCustomers() {
    return List.copyOf(loadFromDatabase());
}
```

Nếu tập dữ liệu lớn, một API phân trang hoặc `Stream` có thể phù hợp hơn, nhưng phải công bố semantics về resource ownership, thời điểm truy vấn và việc đóng stream. Đổi từ collection sang stream không tự động là thay đổi tương thích ngược; đó là thay đổi hợp đồng và cần migration phù hợp.

Đừng thay `ArrayList` bằng `List` chỉ vì interface trừu tượng hơn nếu consumer thực sự cần semantics của list mutable. Hãy thiết kế theo hành vi cần cam kết, không theo khẩu hiệu “mọi thứ phải là interface”.

## 14. Kiểm thử hợp đồng công khai

Consumer nên kiểm thử hành vi mà API cam kết thay vì chi tiết của implementation.

### 14.1. Contract test cho API

Một bộ test có thể chạy với nhiều implementation của `CustomerDirectory`:

```java
static void customerDirectoryContract(CustomerDirectory directory) {
    CustomerId id = new CustomerId("customer-42");
    Optional<Customer> found = directory.findById(id);

    if (found.isPresent()) {
        if (!id.value().equals(found.get().id())) {
            throw new AssertionError("ID trả về phải khớp yêu cầu");
        }
    }
}
```

Chạy cùng contract test với implementation trong bộ nhớ, implementation JDBC và adapter từ xa giúp xác minh chúng tuân thủ cùng hợp đồng. Test nên kiểm tra ngữ nghĩa được cam kết như not-found, lỗi tạm thời, tính nhất quán và quyền sở hữu tài nguyên.

### 14.2. Kiểm thử consumer qua API

Consumer test nên khởi tạo service với interface và fake, không import lớp nội bộ của provider. Nếu test chỉ chạy khi dùng `DefaultCustomerDirectory`, consumer có thể đang phụ thuộc implementation nhiều hơn mức cần thiết.

### 14.3. Kiểm thử tương thích phiên bản

Khi nâng thư viện, chạy test consumer với phiên bản mới. Có thể bổ sung công cụ kiểm tra binary compatibility hoặc API diff nếu thư viện được nhiều module sử dụng. Contract test không thay thế hoàn toàn integration test, nhưng giúp phát hiện thay đổi hành vi tại ranh giới.

## 15. Trường hợp cần phụ thuộc trực tiếp vào implementation

Không phải mọi implementation dependency đều cần bị loại bỏ. Một adapter hoặc module hạ tầng phải biết implementation mà nó triển khai. Một ứng dụng có thể chọn trực tiếp implementation cụ thể tại composition root.

Phụ thuộc trực tiếp có thể hợp lý khi:

- Consumer chính là composition root chịu trách nhiệm lựa chọn implementation.
- Implementation là chi tiết nội bộ của cùng module và không rò qua hợp đồng khác.
- API của thư viện được thiết kế rõ ràng để consumer mở rộng bằng subclass hoặc SPI cụ thể.
- Không có khả năng thay thế thực tế và abstraction thêm vào chỉ tạo indirection.

Ngay cả khi chấp nhận phụ thuộc implementation, cần đặt nó ở ranh giới hẹp, tài liệu hóa lý do và tránh để kiểu đó lan sang nhiều module.

## 16. Quy trình rà soát dependency của một thư viện

Khi thêm hoặc nâng phiên bản một thư viện, hãy làm theo trình tự:

1. **Xác định mục đích sử dụng.** Module cần hành vi nào từ thư viện?
2. **Tìm API được hỗ trợ.** Đọc tài liệu, package/module export và chính sách tương thích của nhà cung cấp.
3. **Rà soát chữ ký.** Kiểm tra kiểu tham số, kiểu trả về, exception và annotation có làm lộ dependency khác không.
4. **Phân loại dependency.** Public API, implementation, runtime, test hoặc build-time.
5. **Đặt ranh giới.** Dùng adapter/facade/port nếu kiểu của thư viện không nên lan vào nghiệp vụ.
6. **Cấu hình build phù hợp.** Chọn `api` hay `implementation` trong Gradle Java Library; xem dependency scope và POM trong Maven.
7. **Kiểm tra tương thích.** Đọc release notes, version policy, source/binary/behavioral changes.
8. **Kiểm thử consumer.** Compile, unit, contract và integration test với phiên bản dự kiến.
9. **Giới hạn phạm vi lan truyền.** Không để implementation dependency xuất hiện trong public signature hoặc nhiều module không cần biết.
10. **Ghi nhận quyết định.** Nêu rõ dependency nào được hỗ trợ, ai sở hữu adapter và cách nâng cấp.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Xem mọi class `public` là API ổn định | Consumer dựa vào class nội bộ không có cam kết | Xác định package/type được hỗ trợ và tài liệu hóa |
| Trả về ORM entity hoặc SDK type từ API nghiệp vụ | Dependency triển khai lan qua module | Dùng kiểu hợp đồng và mapping tại adapter |
| Khai báo dependency `api` cho mọi thư viện | Compile classpath consumer phình to và coupling tăng | Chỉ export dependency xuất hiện trong public API |
| Dùng `implementation` cho kiểu cần trong public signature | Consumer có thể thiếu compile dependency | Rà soát API signature và cấu hình dependency exposure |
| Dùng internal class vì tiện | Nâng cấp thư viện dễ phá consumer | Chuyển sang API hỗ trợ hoặc cô lập bằng adapter |
| Giả định SemVer bảo vệ mọi import | Implementation detail không nằm trong cam kết SemVer | Chỉ dựa vào API được hỗ trợ |
| Kiểm thử chi tiết private/internal | Test dễ vỡ khi refactor dù hành vi không đổi | Kiểm thử contract và hành vi quan sát được |
| Tạo abstraction cho mọi class | Thêm indirection không tạo giá trị | Tạo abstraction tại ranh giới thay đổi thực tế |

## 18. Checklist tự đánh giá

- Consumer đang dùng API được tài liệu hóa hay implementation detail?
- Public signature có làm lộ ORM entity, SDK, exception hoặc kiểu phụ trợ không?
- Package/module nội bộ có bị consumer import trực tiếp không?
- Dependency này cần ở compile-time, runtime, test-time hay build-time?
- Cấu hình `api`/`implementation` hoặc dependency scope có phản ánh đúng hợp đồng không?
- Có thể thay implementation mà không sửa consumer không?
- API có công bố rõ hành vi, lỗi, ownership và chính sách tương thích không?
- Versioning và release notes có mô tả breaking changes không?
- Contract test có thể chạy với nhiều implementation không?
- Dependency implementation đã được giữ trong adapter hoặc module sở hữu nó chưa?

## Kết luận

Phụ thuộc API công khai là sự phụ thuộc có chủ đích vào hợp đồng được tài liệu hóa và hỗ trợ; phụ thuộc triển khai là sự phụ thuộc vào cách một thành phần thực hiện hợp đồng đó. Khi kiểu implementation, ORM, SDK hoặc cấu trúc dữ liệu nội bộ rò qua chữ ký API, consumer bị gắn với quyết định mà nhà cung cấp cần quyền thay đổi. Hãy giữ public API nhỏ, phân loại dependency theo compile/runtime, dùng adapter tại ranh giới, cấu hình dependency exposure đúng và kiểm thử contract cùng tương thích phiên bản. Nhờ vậy, thư viện có thể tiến hóa nội bộ với ít tác động dây chuyền hơn, còn consumer chỉ cần hiểu những gì hợp đồng thực sự cam kết.
