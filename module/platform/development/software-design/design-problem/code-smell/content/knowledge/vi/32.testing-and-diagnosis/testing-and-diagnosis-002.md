# Phân biệt khó kiểm thử vì công cụ với vấn đề thiết kế cần điều chỉnh

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ma sát từ công cụ và môi trường kiểm thử với khó khăn bắt nguồn từ cấu trúc thiết kế.
- Chẩn đoán dựa trên bằng chứng: tái hiện lỗi, chạy test tối thiểu, so sánh IDE/CLI/CI, cô lập dependency và quan sát đường đi dữ liệu.
- Nhận diện dấu hiệu thiết kế làm test khó: phụ thuộc cứng, trạng thái global, thời gian/ngẫu nhiên không kiểm soát, side effect trộn với nghiệp vụ, object graph quá lớn, constructor làm I/O và trách nhiệm không rõ.
- Nhận diện ma sát công cụ: runner cấu hình sai, dependency test thiếu, môi trường không ổn định, test discovery lỗi, dữ liệu seed và container khởi động chậm.
- Chọn mức kiểm thử phù hợp: unit test cho logic thuần, component/contract test cho boundary, integration test cho persistence và network, end-to-end test cho luồng quan trọng.
- Dùng test seam và dependency injection vừa đủ; biết khi nào cần fake, stub, mock hoặc test thật với dependency.
- Refactor từng bước bằng Extract Method, Extract Class, Move Method, Inject Clock, Replace Global State, Adapter hoặc tách side effect khỏi policy.
- Dùng coverage, mutation testing, thời gian chạy, tỷ lệ flaky và độ dễ chẩn đoán như tín hiệu; không xem một chỉ số đơn lẻ là bằng chứng thiết kế tốt.
- Liên hệ kết quả chẩn đoán với Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery mà không kết luận máy móc từ một test khó.

## 1. Vì sao phải phân biệt nguồn gốc của khó khăn?

Khi một test khó viết hoặc khó chạy, phản ứng thường thấy là thay framework, thêm mock, tăng timeout hoặc viết lại class. Những hành động đó có thể giúp trong một số tình huống, nhưng cũng có thể che mất nguyên nhân.

Một test không chạy vì JUnit engine chưa được cấu hình là vấn đề tooling. Một test phải khởi động cả ứng dụng, kết nối database, gọi payment gateway và chờ đồng hồ hệ thống vì một method chỉ cần tính ngày gia hạn là dấu hiệu thiết kế cần xem xét.

Hai tình huống đều được mô tả là “test khó”, nhưng cách xử lý khác nhau.

**Ma sát công cụ (tooling friction)** xuất hiện khi thiết kế có thể kiểm thử được nhưng công cụ, cấu hình hoặc môi trường cản trở việc chạy, quan sát hay lặp lại test.

**Khó kiểm thử do thiết kế (design-driven test difficulty)** xuất hiện khi cấu trúc code khiến ta khó cô lập hành vi, kiểm soát đầu vào, quan sát kết quả hoặc thay thế dependency mà không dựng cả hệ thống.

Một ứng dụng có thể gặp cả hai cùng lúc. Runner cấu hình sai có thể làm test không được phát hiện, trong khi một service quá nhiều trách nhiệm vẫn khiến test được phát hiện rồi chạy rất khó.

> **Nguyên tắc chẩn đoán:** Trước khi sửa thiết kế, chứng minh rằng khó khăn còn tồn tại khi công cụ và môi trường được kiểm soát. Trước khi đổ lỗi cho công cụ, kiểm tra xem cấu trúc code có buộc test phải phụ thuộc vào quá nhiều thứ hay không.

Mục tiêu của bài Code Smell là phát hiện rủi ro về trách nhiệm và khả năng bảo trì, rồi kiểm chứng bằng ngữ cảnh, test và chỉ số. Một test khó là **tín hiệu để điều tra**, không phải phán quyết tự động rằng class đang thiết kế sai.

## 2. Hai nhóm nguyên nhân và ví dụ nhận diện

| Quan sát | Có thể là ma sát công cụ | Có thể là vấn đề thiết kế |
| --- | --- | --- |
| IDE không tìm thấy test | Plugin, source set hoặc JUnit engine chưa cấu hình | Thường chưa đủ bằng chứng về thiết kế |
| Test chạy ở CLI nhưng không chạy trong IDE | IDE dùng JDK hoặc profile khác | Nếu chỉ một phần code phụ thuộc runtime đặc biệt, cần điều tra thêm |
| Test cần khởi động toàn bộ ứng dụng | Test runner hoặc test fixture dựng quá rộng | Class phụ thuộc nhiều service, static registry hoặc side effect |
| Test thất bại không ổn định | Port, container, clock CI hoặc tài nguyên dùng chung | Race condition, shared mutable state, phụ thuộc thứ tự |
| Test phải sleep để chờ | Hệ thống test chưa có cơ chế đồng bộ phù hợp | Code không phát tín hiệu trạng thái, phụ thuộc thời gian thực |
| Test phải mock hàng chục method | Framework mocking hoặc cách setup chưa phù hợp | Object graph lớn, trách nhiệm trộn, phụ thuộc trực tiếp quá nhiều collaborator |
| Test không thể tạo input biên | Test data builder hoặc fixture thiếu tiện ích | Constructor/validation gắn với I/O hoặc trạng thái global |
| Test chỉ kiểm tra được qua HTTP | Tooling chỉ có E2E harness | Nghiệp vụ nằm sâu trong controller/service và không có boundary kiểm thử phù hợp |
| Test chậm vì database container | Container startup, image pull, migration | Có thể test đang dùng integration cho logic thuần hoặc module không tách boundary |
| Test cần file hệ thống cụ thể | Quyền, path, encoding hoặc OS khác nhau | Logic nghiệp vụ trực tiếp tạo và đọc file thay vì nhận abstraction phù hợp |
| Test phụ thuộc thời điểm chạy | Múi giờ/locale của máy runner | Code gọi trực tiếp clock hệ thống hoặc dùng timezone mặc định |
| Test cần dữ liệu production khó dựng | Fixture/seed/tooling thiếu | Domain model có quá nhiều trạng thái ẩn hoặc invariant không rõ |

Bảng này chỉ cung cấp hướng điều tra. Một hàng không đủ để kết luận. Ví dụ, test chỉ qua HTTP có thể hợp lý cho contract API; điều đáng lo là **không có test cấp thấp nào kiểm tra được một quy tắc quan trọng** dù quy tắc đó không cần network.

## 3. Ma sát công cụ thường gặp

### 3.1. Test runner và dependency chưa được cấu hình

Dấu hiệu:

- Test compile được nhưng không được discovery.
- JUnit 4 và JUnit 5 engine bị trộn.
- IDE và Gradle/Maven dùng JDK khác nhau.
- Một source set không được đưa vào test task.
- Annotation hoặc extension không được load.

Thử nghiệm:

1. Tạo hoặc chạy một test tối thiểu không phụ thuộc ứng dụng.
2. Chạy test đó bằng CLI.
3. Chạy cùng test trong IDE.
4. So sánh JDK, classpath, profile và test engine.
5. Kiểm tra output của runner trước khi thay đổi code nghiệp vụ.

Nếu test tối thiểu cũng không chạy, chưa có lý do để refactor service. Hãy sửa cấu hình runner hoặc môi trường trước.

### 3.2. Môi trường kiểm thử không tái lập

Dấu hiệu:

- Test chỉ chạy trên một máy.
- CI thiếu biến môi trường hoặc secret giả lập.
- Test phụ thuộc port đang rảnh, timezone hoặc locale mặc định.
- Container image bị tải lại hoặc registry không ổn định.
- Database test dùng chung với tiến trình khác.

Cách kiểm chứng:

- Chạy trong môi trường sạch hoặc container được khóa phiên bản.
- Cố định timezone, locale và cấu hình.
- Cấp port động thay vì giả định một port luôn rảnh.
- Tạo database/schema riêng cho mỗi suite hoặc worker.
- Ghi log cấu hình có liên quan nhưng không in secret.
- Chạy lại cùng test với seed data xác định.

Đây là công việc tăng độ tin cậy của môi trường. Không cần thay đổi domain class nếu nguyên nhân nằm ở runner hoặc hạ tầng test.

### 3.3. Test discovery và tổ chức source set

Một project có thể đặt test đúng trong IDE nhưng sai source set của build, hoặc ngược lại. Khi đó:

- Xác minh đường dẫn source test.
- Xác minh plugin test và engine.
- Kiểm tra filter/tag có loại test ra khỏi task không.
- Xem report để phân biệt “không có test được chạy” với “test chạy và pass”.
- Không dùng số 0 failure làm bằng chứng khi số test được chạy cũng bằng 0.

### 3.4. Dữ liệu và fixture khó quản lý

Fixture có thể quá lớn, không có builder, hoặc phụ thuộc vào thứ tự seed. Đây có thể là vấn đề test support chứ chưa phải design smell.

Thử tạo một fixture tối thiểu, rõ dữ liệu cần thiết. Nếu phải tạo hàng chục entity không liên quan chỉ để gọi một quy tắc nhỏ, đó là bằng chứng object graph hoặc aggregate boundary có thể quá rộng.

### 3.5. Framework hoặc dependency test không tương thích

Một phiên bản thư viện mock, test container hoặc plugin không tương thích có thể tạo lỗi không liên quan code đang kiểm tra. Hãy thu nhỏ test, đọc nguyên nhân gốc của exception, kiểm tra phiên bản và thử một test độc lập.

Không thay đồng loạt nhiều phiên bản khi chưa có reproduction; làm vậy khiến nguyên nhân khó xác định.

## 4. Dấu hiệu khó kiểm thử bắt nguồn từ thiết kế

### 4.1. Dependency được tạo trực tiếp bên trong method

```java
final class InvoiceService {
    Invoice issue(Order order) {
        var repository = new JdbcInvoiceRepository();
        var gateway = new HttpTaxGateway();
        var clock = java.time.Clock.systemDefaultZone();

        // Nghiệp vụ, truy cập DB, network và thời gian trộn cùng nhau.
        // ...
        return null;
    }
}
```

Test không thể thay repository, gateway hoặc clock nếu không dùng static mocking, khởi tạo database và gọi network thật.

Đây là dấu hiệu mạnh hơn khi các dependency ấy là một phần của hành vi cần kiểm soát trong test. Không phải mọi lệnh tạo object mới đều xấu: tạo một value object nhỏ hoặc collection nội bộ thường hoàn toàn hợp lý.

### 4.2. Trạng thái global và mutable

```java
final class PricingConfig {
    static int discountPercent = 10;
}
```

Một test thay đổi cấu hình có thể ảnh hưởng test khác. Nếu suite chạy song song, thứ tự và timing có thể làm kết quả khác nhau.

Cần phân biệt:

- Static constant bất biến: thường không phải vấn đề.
- Static mutable state: có thể tạo coupling giữa test.
- Singleton có lifecycle và state ẩn: cần xem cách reset, scope và concurrency.
- Cấu hình global thực sự: có thể cần một boundary cấu hình rõ và snapshot theo request.

### 4.3. Thời gian và ngẫu nhiên không kiểm soát

```java
boolean isExpired(Subscription subscription) {
    return subscription.expiresAt().isBefore(
        java.time.LocalDate.now()
    );
}
```

Test phụ thuộc ngày chạy. Nếu kiểm tra biên đúng ngày hết hạn, timezone hoặc thời điểm qua nửa đêm có thể khiến test chập chờn.

Tương tự, code gọi trực tiếp UUID.randomUUID(), khởi tạo Random hoặc lấy dữ liệu từ nguồn ngẫu nhiên làm test khó tái lập nếu kết quả không được tiêm vào.

### 4.4. Side effect trộn với quy tắc

Một method vừa tính phí, vừa ghi database, gửi email, publish event và cập nhật cache sẽ khó kiểm tra từng hành vi.

Test phải dựng nhiều hệ thống, đồng thời lỗi ở một side effect có thể làm test logic thất bại dù quy tắc đúng.

Tách phần **quyết định thuần** khỏi phần **thực thi side effect** thường giúp test rõ hơn. Nhưng không nên tách một method thành nhiều wrapper forwarding mà không tạo boundary có ý nghĩa.

### 4.5. Object graph và constructor quá lớn

Một class cần 12 dependency có thể đang điều phối quá nhiều trách nhiệm. Nhưng số dependency không phải ngưỡng tuyệt đối.

Điều tra:

- Mỗi dependency phục vụ use case nào?
- Có nhóm dependency chỉ dùng trong một nhánh hiếm không?
- Có logic nào thuộc collaborator khác?
- Có một application service đang làm mọi việc không?
- Test phải dựng bao nhiêu object chỉ để kiểm tra một quyết định?

Một constructor lớn là tín hiệu để xem xét cohesion và ownership, không phải lý do tự động tạo interface cho mọi field.

### 4.6. Phụ thuộc vào implementation cụ thể

Một domain service phụ thuộc trực tiếp vào JDBC repository, HTTP client hoặc file system khiến unit test khó cô lập. Nếu ranh giới đó có ý nghĩa với domain/application, có thể đưa dependency qua một port hoặc interface.

Tuy nhiên, abstraction chỉ hữu ích khi nó diễn tả một hợp đồng có ý nghĩa. Không tạo interface một-một cho mọi class chỉ để mock được.

### 4.7. Logic bị giấu trong framework lifecycle

Một hành vi chỉ chạy trong annotation, callback, reflection, ORM hook hoặc static initializer có thể khó gọi độc lập.

Cần xác định phần nào là logic nghiệp vụ, phần nào là framework adapter. Test framework integration ở đúng boundary; không cố unit test mọi chi tiết nội bộ của framework.

## 5. Quy trình chẩn đoán theo bằng chứng

### Bước 1 — Mô tả khó khăn quan sát được

Tránh ghi “test khó”. Hãy ghi một sự kiện có thể kiểm chứng:

- Test không được discovery.
- Test cần 40 giây vì khởi động database.
- Test chỉ pass khi chạy sau một test khác.
- Không thể kiểm tra ngày hết hạn mà không chờ đồng hồ.
- Một method yêu cầu tạo 15 collaborator.
- Muốn kiểm tra một quy tắc phải gọi HTTP endpoint và chờ email.

Ghi rõ test nào, lệnh nào, môi trường nào và kết quả mong đợi.

### Bước 2 — Tạo reproduction nhỏ nhất

- Chạy riêng test lỗi.
- Loại bỏ fixture không cần.
- Dùng một input tối thiểu.
- Chạy lặp lại để xác định ổn định hay flaky.
- Ghi lại stack trace và log liên quan.
- Không thêm retry hoặc sleep chỉ để làm test xanh.

Nếu test tối thiểu không còn lỗi, so sánh từng phần fixture đã bỏ để tìm dependency gây ra.

### Bước 3 — Xác minh runner và môi trường

Chạy cùng test qua CLI và IDE, kiểm tra JDK, profile, timezone, locale, environment variable và test engine.

Nếu test không được chạy hoặc runner lỗi trước khi vào test method, ưu tiên sửa tooling.

### Bước 4 — Vẽ đường đi của dependency

Ghi:

- Test gọi class nào?
- Class đó tạo hoặc gọi những dependency nào?
- Dependency nào là I/O, clock, random, global state?
- Kết quả nào được quan sát?
- Side effect nào xảy ra?
- Có thể thay thế dependency tại một boundary ổn định không?

Một sơ đồ ngắn thường làm rõ vấn đề:

```mermaid
flowchart TD
    T["Test"] --> S["SubscriptionService"]
    S --> C["Clock hệ thống"]
    S --> R["Repository JDBC"]
    S --> P["Payment HTTP client"]
    S --> E["Email sender"]
    R --> DB["Database"]
    P --> NET["Network"]
    E --> SMTP["Mail server"]
```

Nếu test cho một phép tính ngày phải khởi động cả database, payment và mail server, hãy hỏi tại sao quyết định nghiệp vụ phụ thuộc vào những side effect đó.

### Bước 5 — Thử thay một dependency tại seam

Dùng fixed clock, fake repository hoặc stub gateway ở boundary phù hợp. Nếu test trở nên đơn giản và ổn định, seam đó có giá trị.

Nếu cần mock private method, constructor của hàng loạt class hoặc static state ở nhiều nơi, có thể boundary chưa được đặt đúng. Đừng tiếp tục thêm mock chỉ để giữ nguyên một cấu trúc khó hiểu.

### Bước 6 — Phân loại kết quả

- **Tooling:** test không discovery, runner lỗi, classpath/profile sai.
- **Environment:** thiếu service, port, seed, timezone, secret hoặc container không ổn định.
- **Test design:** fixture quá rộng, assertion mơ hồ, phụ thuộc thứ tự, mock quá chi tiết.
- **Production design:** dependency cứng, hidden state, side effect trộn với logic, trách nhiệm không rõ.
- **Mixed:** có nhiều nguyên nhân cùng lúc.

### Bước 7 — Chọn hành động nhỏ nhất giải quyết nguyên nhân

Sửa runner nếu runner sai. Tạo fixture nếu fixture thiếu. Tiêm clock nếu code lấy thời gian trực tiếp. Tách policy nếu logic thuần bị trộn với I/O. Chỉ refactor phần đã có bằng chứng.

### Bước 8 — Đo lại

Sau thay đổi, kiểm tra:

- Test có tái lập được không?
- Số dependency cần dựng có giảm không?
- Test có thể chạy nhanh mà không mất coverage hành vi quan trọng không?
- Integration boundary vẫn được kiểm chứng ở tầng thích hợp không?
- Số test flaky và thời gian chạy có cải thiện không?
- Có tạo abstraction, wrapper hoặc duplication mới không?

## 6. Ví dụ xuyên suốt: kiểm tra ngày gia hạn subscription

Giả sử một dịch vụ SaaS tự động gia hạn subscription. Quy tắc minh họa:

- Subscription đang ở trạng thái ACTIVE.
- Ngày hết hạn trước ngày hiện tại thì đủ điều kiện đưa vào quy trình gia hạn.
- Ngày hết hạn bằng ngày hiện tại vẫn còn hiệu lực trong ngày đó.
- Dịch vụ gửi yêu cầu thanh toán; nếu thanh toán thành công, cập nhật ngày gia hạn.
- Nếu thanh toán thất bại, ghi nhận kết quả thất bại và không gia hạn.
- Hệ thống dùng LocalDate theo timezone nghiệp vụ đã cấu hình.

Đây là quy tắc giả định. Hệ thống thực cần xác nhận grace period, retry, ngày nghỉ, múi giờ tenant, idempotency và chính sách thu tiền.

### 6.1. Thiết kế ban đầu trộn thời gian, persistence và thanh toán

```java
import java.time.LocalDate;

final class SubscriptionRenewalService {
    boolean renew(String subscriptionId) {
        JdbcSubscriptionRepository repository =
            new JdbcSubscriptionRepository();

        HttpPaymentGateway gateway = new HttpPaymentGateway();

        Subscription subscription =
            repository.findById(subscriptionId);

        if (subscription == null) {
            throw new IllegalArgumentException("Unknown subscription");
        }

        LocalDate today = LocalDate.now();

        if (subscription.status() != SubscriptionStatus.ACTIVE
                || !subscription.expiresAt().isBefore(today)) {
            return false;
        }

        PaymentResult payment = gateway.charge(
            subscription.customerId(),
            subscription.renewalAmountVnd()
        );

        if (!payment.success()) {
            repository.recordPaymentFailure(
                subscriptionId, payment.reference()
            );
            return false;
        }

        repository.extend(
            subscriptionId,
            subscription.expiresAt().plusMonths(1)
        );
        return true;
    }
}
```

Khó kiểm thử ở đây có nhiều nguyên nhân:

- Repository được tạo trực tiếp, test khó cung cấp dữ liệu.
- Gateway HTTP được tạo trực tiếp, test có thể gọi payment thật nếu không chặn.
- LocalDate.now() làm ngày phụ thuộc máy chạy.
- Một method vừa quyết định đủ điều kiện, vừa gọi payment, vừa ghi dữ liệu.
- Test một quy tắc nhỏ phải dựng cả hạ tầng hoặc dùng công cụ mock sâu.

Nhưng chưa thể kết luận toàn bộ vấn đề là production design. Nếu test không được discovery do cấu hình JUnit, đó là một blocker khác và phải sửa riêng.

### 6.2. Phân loại trước khi refactor

| Khó khăn | Nguyên nhân có khả năng | Thử nghiệm xác minh |
| --- | --- | --- |
| Không thể kiểm soát ngày | LocalDate.now() gọi trực tiếp | Thử truyền ngày cố định vào policy |
| Không thể cung cấp subscription | Repository concrete được tạo bên trong | Thử dùng repository fake qua constructor |
| Không thể giả lập payment | HTTP client concrete | Thử thay gateway tại application boundary |
| Test phải gọi database | Service trộn persistence với quyết định | Unit test policy thuần; integration test repository riêng |
| Test không chạy trong IDE | Runner/source set/JDK | Test tối thiểu và chạy CLI |
| Test lúc pass lúc fail | Clock, shared state, network hoặc concurrency | Reproduction lặp lại, cô lập từng dependency |

Kết quả thử nghiệm mới xác định được phần nào là tooling, phần nào là thiết kế.

## 7. Refactor từng bước để tăng khả năng kiểm thử

### 7.1. Bước một: trích quyết định nghiệp vụ thành policy thuần

```java
import java.time.LocalDate;

record Subscription(
    String id,
    String customerId,
    SubscriptionStatus status,
    LocalDate expiresAt,
    long renewalAmountVnd
) {}

enum SubscriptionStatus {
    ACTIVE,
    SUSPENDED,
    CANCELLED
}

final class RenewalPolicy {
    boolean isEligible(
            Subscription subscription,
            LocalDate today
    ) {
        return subscription.status() == SubscriptionStatus.ACTIVE
            && subscription.expiresAt().isBefore(today);
    }
}
```

RenewalPolicy không đọc đồng hồ, database, network hoặc global state. Cùng input luôn cho cùng kết quả.

Điều này tạo một test seam tự nhiên: test truyền today cố định và một subscription cụ thể. Không cần mock.

### 7.2. Bước hai: biểu diễn side effect bằng hợp đồng có ý nghĩa

```java
import java.time.LocalDate;
import java.util.Optional;

interface SubscriptionRepository {
    Optional<Subscription> findById(String subscriptionId);

    void extend(
        String subscriptionId,
        LocalDate newExpiryDate
    );

    void recordPaymentFailure(
        String subscriptionId,
        String paymentReference
    );
}

interface PaymentGateway {
    PaymentResult charge(
        String customerId,
        long amountVnd,
        String idempotencyKey
    );
}

record PaymentResult(
    boolean success,
    String reference
) {}
```

Các interface này đại diện boundary thực sự: lấy/lưu subscription và yêu cầu thanh toán. Không tạo interface cho mọi value object hoặc method nội bộ.

Idempotency key được đưa vào hợp đồng vì retry thanh toán có thể gây charge trùng. Ví dụ cần dùng key ổn định theo subscription và kỳ gia hạn; cách tạo key phải được xác định trong use case thực tế.

### 7.3. Bước ba: application service điều phối dependency

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

final class SubscriptionRenewalService {
    private final SubscriptionRepository repository;
    private final PaymentGateway paymentGateway;
    private final RenewalPolicy policy;
    private final Clock clock;

    SubscriptionRenewalService(
        SubscriptionRepository repository,
        PaymentGateway paymentGateway,
        RenewalPolicy policy,
        Clock clock
    ) {
        this.repository = Objects.requireNonNull(repository);
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.policy = Objects.requireNonNull(policy);
        this.clock = Objects.requireNonNull(clock);
    }

    boolean renew(String subscriptionId) {
        Subscription subscription = repository
            .findById(subscriptionId)
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown subscription")
            );

        LocalDate today = LocalDate.now(clock);

        if (!policy.isEligible(subscription, today)) {
            return false;
        }

        String idempotencyKey =
            "renewal:" + subscription.id() + ":" + subscription.expiresAt();

        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            subscription.renewalAmountVnd(),
            idempotencyKey
        );

        if (!payment.success()) {
            repository.recordPaymentFailure(
                subscriptionId,
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscriptionId,
            subscription.expiresAt().plusMonths(1)
        );
        return true;
    }
}
```

Service vẫn có trách nhiệm điều phối use case và side effect. Phần quyết định eligibility đã tách ra, thời gian được kiểm soát bằng Clock, còn repository và gateway có thể thay bằng implementation test.

**Đây là một ví dụ tối giản, chưa phải thiết kế production hoàn chỉnh.** Một hệ thống thực cần xem transaction, trạng thái thanh toán bất định, timeout, retry, idempotency storage, event/outbox và race condition khi hai worker gia hạn cùng subscription. Không được xem việc tiêm dependency là giải pháp tự động cho các vấn đề phân tán.

### 7.4. Bước bốn: dùng Clock cố định trong unit test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RenewalPolicyTest {
    private final RenewalPolicy policy = new RenewalPolicy();

    @Test
    void expiredActiveSubscriptionIsEligible() {
        Subscription subscription = new Subscription(
            "sub-1",
            "customer-1",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 9),
            100_000L
        );

        assertTrue(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void subscriptionExpiringTodayIsStillActiveToday() {
        Subscription subscription = new Subscription(
            "sub-2",
            "customer-2",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 10),
            100_000L
        );

        assertFalse(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void suspendedSubscriptionIsNotEligible() {
        Subscription subscription = new Subscription(
            "sub-3",
            "customer-3",
            SubscriptionStatus.SUSPENDED,
            LocalDate.of(2026, 3, 1),
            100_000L
        );

        assertFalse(
            policy.isEligible(
                subscription,
                LocalDate.of(2026, 3, 10)
            )
        );
    }

    @Test
    void clockCanBeFixedForApplicationService() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-03-10T00:00:00Z"),
            ZoneOffset.UTC
        );

        assertEquals(
            LocalDate.of(2026, 3, 10),
            LocalDate.now(clock)
        );
    }
}
```

Test policy không cần Clock vì ngày được truyền trực tiếp. Test application service cần kiểm tra tích hợp với thời gian thì dùng Clock.fixed. Đừng tiêm Clock vào mọi class nếu class không đọc thời gian.

### 7.5. Bước năm: fake dependency cho application service

Một fake nhỏ có thể giữ dữ liệu trong memory và ghi nhận hành vi cần thiết:

```java
import java.time.LocalDate;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemorySubscriptionRepository
        implements SubscriptionRepository {
    private final Map<String, Subscription> subscriptions =
        new HashMap<>();

    private String lastFailureReference;

    void add(Subscription subscription) {
        subscriptions.put(subscription.id(), subscription);
    }

    @Override
    public Optional<Subscription> findById(String id) {
        return Optional.ofNullable(subscriptions.get(id));
    }

    @Override
    public void extend(String id, LocalDate newExpiryDate) {
        Subscription current = subscriptions.get(id);
        if (current == null) {
            throw new IllegalArgumentException("Unknown subscription");
        }

        subscriptions.put(
            id,
            new Subscription(
                current.id(),
                current.customerId(),
                current.status(),
                newExpiryDate,
                current.renewalAmountVnd()
            )
        );
    }

    @Override
    public void recordPaymentFailure(String id, String reference) {
        lastFailureReference = reference;
    }

    String lastFailureReference() {
        return lastFailureReference;
    }

    Subscription get(String id) {
        return subscriptions.get(id);
    }
}

final class FakePaymentGateway implements PaymentGateway {
    private final boolean succeeds;
    private String lastIdempotencyKey;

    FakePaymentGateway(boolean succeeds) {
        this.succeeds = succeeds;
    }

    @Override
    public PaymentResult charge(
            String customerId,
            long amountVnd,
            String idempotencyKey
    ) {
        lastIdempotencyKey = idempotencyKey;
        return new PaymentResult(
            succeeds,
            succeeds ? "payment-ok" : "payment-failed"
        );
    }

    String lastIdempotencyKey() {
        return lastIdempotencyKey;
    }
}
```

Fake repository thực hiện hành vi tối thiểu cần cho test, không giả vờ là JDBC. Fake gateway cho kết quả có thể điều khiển và lưu idempotency key để assertion.

Nếu fake bắt đầu triển khai hàng chục query, transaction và rule giống production, nó có thể trở thành một implementation thứ hai cần bảo trì. Khi đó hãy dùng test database/container ở integration boundary hoặc một fake đơn giản hơn.

### 7.6. Bước sáu: test luồng điều phối bằng fake

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubscriptionRenewalServiceTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-03-10T12:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void successfulPaymentExtendsSubscription() {
        InMemorySubscriptionRepository repository =
            new InMemorySubscriptionRepository();

        repository.add(new Subscription(
            "sub-1",
            "customer-1",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 1),
            100_000L
        ));

        FakePaymentGateway gateway = new FakePaymentGateway(true);

        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                repository,
                gateway,
                new RenewalPolicy(),
                clock
            );

        assertTrue(service.renew("sub-1"));
        assertEquals(
            LocalDate.of(2026, 4, 1),
            repository.get("sub-1").expiresAt()
        );
        assertEquals(
            "renewal:sub-1:2026-03-01",
            gateway.lastIdempotencyKey()
        );
    }

    @Test
    void failedPaymentDoesNotExtendSubscription() {
        InMemorySubscriptionRepository repository =
            new InMemorySubscriptionRepository();

        repository.add(new Subscription(
            "sub-2",
            "customer-2",
            SubscriptionStatus.ACTIVE,
            LocalDate.of(2026, 3, 1),
            100_000L
        ));

        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                repository,
                new FakePaymentGateway(false),
                new RenewalPolicy(),
                clock
            );

        assertFalse(service.renew("sub-2"));
        assertEquals(
            LocalDate.of(2026, 3, 1),
            repository.get("sub-2").expiresAt()
        );
        assertEquals(
            "payment-failed",
            repository.lastFailureReference()
        );
    }

    @Test
    void unknownSubscriptionIsRejected() {
        SubscriptionRenewalService service =
            new SubscriptionRenewalService(
                new InMemorySubscriptionRepository(),
                new FakePaymentGateway(true),
                new RenewalPolicy(),
                clock
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.renew("missing")
        );
    }
}
```

Các test này kiểm tra luồng ứng dụng với fake. Chúng chưa kiểm tra JDBC mapping, transaction thực, HTTP timeout hoặc bảo đảm idempotency ở provider. Các boundary đó cần integration/contract test riêng.

## 8. Chọn đúng loại test: unit, component, contract, integration và E2E

Không phải test nào cũng cần cô lập tất cả dependency.

| Loại test | Phạm vi | Dependency phù hợp | Câu hỏi chính |
| --- | --- | --- | --- |
| **Unit** | Một policy, value object hoặc thuật toán | Không có I/O; input/output xác định | Quy tắc có đúng với các trường hợp đã chọn? |
| **Component** | Một service/module cùng các collaborator gần | Fake hoặc local implementation | Các thành phần trong boundary phối hợp đúng? |
| **Contract** | Hợp đồng giữa consumer và provider | Provider thật hoặc contract fixture | Hai phía hiểu cùng schema/behavior? |
| **Integration** | Database, filesystem, message broker, HTTP adapter | Dependency thật trong môi trường test | Mapping, transaction và protocol có đúng? |
| **End-to-end** | Một luồng người dùng quan trọng | Hệ thống được lắp gần production | Các boundary chính có phối hợp thành công? |
| **Architecture** | Hướng phụ thuộc và package/module boundary | Phân tích bytecode hoặc source | Module có phụ thuộc đúng chiều và không truy cập internal? |

Một số quy tắc thực hành:

- Unit test nên tập trung vào logic thuần và quyết định có nhiều trường hợp biên.
- Integration test cần thiết khi hành vi phụ thuộc vào SQL, transaction, serialization, filesystem hoặc protocol thật.
- Contract test bảo vệ API/event khi provider và consumer được phát triển hoặc phát hành riêng.
- E2E chỉ nên bao phủ các luồng có giá trị cao; không biến mọi nhánh nghiệp vụ thành E2E.
- Test architecture giúp bảo vệ boundary mà assertion của unit test không thể chứng minh.

**Đừng chạy database thật cho một phép tính ngày chỉ vì service đang tạo repository bên trong.** Cũng đừng fake database ở mọi nơi nếu mục tiêu là kiểm tra SQL, constraint hoặc transaction.

## 9. Test seam là gì và đặt seam ở đâu?

**Test seam** là một điểm trong cấu trúc cho phép thay thế hoặc kiểm soát hành vi dependency khi kiểm thử mà không phải sửa code production hoặc can thiệp vào internals.

Một seam tốt thường nằm ở boundary tự nhiên:

- Clock/time provider.
- Repository hoặc persistence port.
- Payment/email/message gateway.
- File storage.
- Random/id generator.
- External API client.
- Policy/strategy được lựa chọn ở composition root.

Một seam không nhất thiết phải là interface. Constructor parameter, function parameter, immutable configuration hoặc một adapter cụ thể cũng có thể đủ.

### 9.1. Seam bằng tham số

```java
long calculateLateFee(long balanceVnd, int overdueDays, int rateBasisPoints) {
    if (balanceVnd < 0L || overdueDays < 0 || rateBasisPoints < 0) {
        throw new IllegalArgumentException("Invalid input");
    }

    return java.math.BigDecimal.valueOf(balanceVnd)
        .multiply(java.math.BigDecimal.valueOf(rateBasisPoints))
        .multiply(java.math.BigDecimal.valueOf(overdueDays))
        .divide(
            java.math.BigDecimal.valueOf(10_000L * 30L),
            0,
            java.math.RoundingMode.HALF_UP
        )
        .longValueExact();
}
```

Tham số rõ ràng giúp test mọi trường hợp mà không cần mock. Nhưng nếu ba tham số luôn đi cùng nhau và có ý nghĩa nghiệp vụ riêng, có thể cân nhắc Parameter Object.

### 9.2. Seam bằng Clock

```java
final class ExpiryService {
    private final java.time.Clock clock;

    ExpiryService(java.time.Clock clock) {
        this.clock = clock;
    }

    boolean expired(java.time.LocalDate expiresAt) {
        return expiresAt.isBefore(
            java.time.LocalDate.now(clock)
        );
    }
}
```

Clock là abstraction có sẵn trong Java. Không cần tạo interface TimeProvider nếu Clock đáp ứng hợp đồng.

### 9.3. Seam bằng repository port

```java
interface CustomerLookup {
    java.util.Optional<Customer> find(String customerId);
}
```

Port này hữu ích khi application/domain cần tra cứu customer nhưng không nên phụ thuộc JDBC/ORM. Nếu chỉ có một helper thuần không cần persistence, tạo repository abstraction là thừa.

### 9.4. Seam bằng file storage

```java
interface DocumentStorage {
    void write(String documentId, byte[] content);
    byte[] read(String documentId);
}
```

Test policy tạo nội dung có thể không cần storage. Integration test adapter mới cần kiểm tra encoding, path, permission, atomicity và lỗi I/O.

### 9.5. Không tạo seam cho mọi dòng code

Không cần biến mọi private method thành interface. Không cần mock String, List, record hoặc thuật toán nội bộ. Seam có giá trị khi nó nằm ở **ranh giới thay đổi, I/O, thời gian, trạng thái hoặc biến thể thực**.

## 10. Test double: stub, fake, mock và spy

| Loại | Mục đích | Ví dụ | Dùng khi |
| --- | --- | --- | --- |
| **Stub** | Trả dữ liệu định sẵn | Gateway luôn trả payment success | Test nhánh phụ thuộc vào một kết quả |
| **Fake** | Implementation đơn giản nhưng hoạt động | Repository lưu object trong map | Cần tương tác qua hợp đồng mà không cần DB |
| **Mock** | Ghi nhận/kiểm tra tương tác được kỳ vọng | Xác nhận payment command có idempotency key | Hành vi quan sát được là một phần contract |
| **Spy** | Bao quanh implementation thật và ghi nhận lời gọi | Theo dõi adapter được gọi trong test đặc biệt | Cần quan sát hành vi thật có kiểm soát |

### 10.1. Khi nào nên dùng mock?

Dùng mock khi **tương tác là kết quả có ý nghĩa**: gửi đúng payment command, publish đúng event sau khi commit hoặc không gửi email khi validation thất bại.

Tránh kiểm tra từng lời gọi private/helper hoặc thứ tự nội bộ không thuộc contract. Test như vậy dễ gãy khi refactor mà hành vi người dùng không đổi.

### 10.2. Khi nào fake tốt hơn mock?

Fake repository có thể dễ đọc khi test nhiều trạng thái dữ liệu. Một mock với 15 kỳ vọng và chuỗi callback có thể khó hiểu hơn implementation fake nhỏ.

Nhưng fake phải đơn giản, không tái triển khai toàn bộ production database. Với SQL, constraint và transaction, hãy dùng integration test với database phù hợp.

### 10.3. Không mock mọi dependency

Nếu một test phải mock mọi object, có thể:

- Class đang có quá nhiều trách nhiệm.
- Test đang kiểm tra implementation thay vì behavior.
- Abstraction quá nhỏ và không có ngữ nghĩa.
- Một pure function có thể thay cho nhiều collaborator.
- Test đang đặt sai boundary.

Hãy xem cấu trúc trước khi thêm mock thứ mười.

## 11. Flaky test: lỗi môi trường hay lỗi thiết kế?

**Flaky test** là test có thể pass hoặc fail khi code và input được cho là giống nhau. Nó là dấu hiệu cần điều tra, không phải tên nguyên nhân.

### 11.1. Nhóm nguyên nhân từ môi trường

- Port hoặc tài nguyên dùng chung.
- Container startup hoặc service readiness không ổn định.
- CI thiếu CPU/RAM, timeout quá thấp.
- Test data dùng chung giữa worker.
- Clock, locale hoặc timezone khác nhau.
- Network phụ thuộc endpoint bên ngoài.

### 11.2. Nhóm nguyên nhân từ thiết kế

- Global mutable state không được reset.
- Code phụ thuộc now() hoặc random không kiểm soát.
- Race condition do shared object mutable.
- Event bất đồng bộ không có điều kiện đồng bộ rõ.
- Method có side effect không idempotent.
- Kết quả phụ thuộc thứ tự test hoặc thứ tự collection không xác định.

### 11.3. Cách phân biệt

1. Chạy test riêng nhiều lần trong cùng process.
2. Chạy test cùng lúc với suite khác để phát hiện shared state.
3. Chạy trên runner sạch và môi trường có cấu hình cố định.
4. Ghi lại seed, thời gian, timezone, port và phiên bản dependency.
5. Tắt từng dependency bên ngoài bằng fake/stub nếu boundary cho phép.
6. Nếu lỗi chỉ xuất hiện khi chạy song song, kiểm tra resource contention và mutable state.
7. Nếu lỗi biến mất khi cố định clock hoặc random seed, xem code có cần nhận nguồn thời gian/ngẫu nhiên rõ ràng không.

Không giải quyết flaky test bằng cách thêm Thread.sleep(5000) một cách mặc định. Sleep thường làm test chậm và vẫn có thể fail trên máy chậm hơn. Dùng condition/event/polling có deadline rõ hoặc fake scheduler phù hợp.

## 12. Coverage, mutation testing và các chỉ số khác

### 12.1. Code coverage nói được gì?

Coverage cho biết phần code nào đã được thực thi bởi test trong một lần chạy. Nó không tự chứng minh:

- Assertion kiểm tra đúng điều cần thiết.
- Test bao phủ mọi trạng thái biên.
- Side effect được kiểm tra.
- Test có độc lập và tái lập.
- Thiết kế dễ thay đổi.

Một test gọi method nhưng không assertion có thể tăng line coverage mà không bảo vệ behavior.

### 12.2. Mutation testing bổ sung góc nhìn

Mutation testing tạo những thay đổi nhỏ có chủ đích trong code (ví dụ đổi điều kiện lớn hơn thành lớn hơn hoặc bằng, bỏ một điều kiện hoặc đổi giá trị) rồi kiểm tra suite có phát hiện không.

Nếu mutation quan trọng sống sót, test có thể thiếu assertion hoặc input biên. Nhưng mutation score thấp cũng có thể do mutant không thể kích hoạt, test setup không phù hợp hoặc mutation tool chưa cấu hình đúng.

Dùng mutation testing cho logic quan trọng và phạm vi vừa phải; không cần chạy mọi mutant trên toàn bộ hệ thống trong mỗi vòng phát triển.

### 12.3. Nhóm chỉ số nên quan sát

| Chỉ số | Dùng để đánh giá | Cách đọc thận trọng |
| --- | --- | --- |
| Test discovery count | Test runner có tìm thấy test không | 0 test không phải pass |
| Test execution time | Tốc độ feedback | Test chậm có thể cần integration; xem phần nào chiếm thời gian |
| Flaky rate | Độ ổn định qua nhiều lần chạy | Phân loại infra và race trước khi refactor |
| Failure diagnosis time | Khả năng hiểu nguyên nhân khi fail | Assertion/log rõ thường giúp giảm thời gian |
| Coverage | Phạm vi code được chạy | Không đồng nghĩa assertion có giá trị |
| Mutation score | Khả năng phát hiện một số thay đổi sai | Phụ thuộc loại mutant và công cụ |
| Setup complexity | Chi phí dựng fixture/dependency | Số lượng object chỉ là tín hiệu, không phải ngưỡng |
| Dependency count | Số collaborator một class cần | Cần đọc vai trò và cohesion của từng dependency |
| Change fan-out | Số nơi cần sửa khi behavior đổi | Phân biệt bản sao rule với contract consumer |
| Test isolation | Test có phụ thuộc thứ tự/state chung không | Chạy riêng và chạy song song để so sánh |

Không tối ưu một chỉ số bằng cách làm suy yếu chỉ số khác. Ví dụ, xóa integration test để giảm thời gian chạy có thể làm mất kiểm chứng SQL và transaction.

## 13. Liên hệ chẩn đoán với các code smell

Khó kiểm thử có thể làm lộ nhiều vấn đề thiết kế. Nhưng cần xác định smell cụ thể và bằng chứng.

| Code smell | Dấu hiệu trong test | Điều cần xác minh |
| --- | --- | --- |
| **Long Method** | Test phải chuẩn bị nhiều trạng thái cho một method có nhiều nhánh | Các bước có thể tách thành quyết định/behavior có tên và contract riêng không? |
| **Large Class** | Test fixture dựng nhiều dependency không liên quan | Class có nhiều lý do thay đổi và nhiều nhóm hành vi không cùng owner không? |
| **Duplicate Code** | Cùng một bộ test/fixture lặp lại cho nhiều implementation | Có cùng rule bị sao chép hay chỉ cùng input format? |
| **Feature Envy** | Test phải dựng object khác để một class đọc sâu dữ liệu của nó | Hành vi có thuộc object cung cấp dữ liệu không? |
| **Shotgun Surgery** | Một thay đổi rule cần cập nhật nhiều test và nhiều module | Có nhiều bản sao của cùng quyết định hay fan-out là contract hợp lý? |
| **Primitive Obsession** | Test phải phối hợp nhiều string/int không rõ ý nghĩa | Có value object/parameter object nào diễn tả invariant không? |
| **Global Data** | Test chạy riêng pass, chạy suite fail | Có mutable state dùng chung hoặc hidden configuration không? |
| **Temporal Coupling** | Test phải gọi method theo thứ tự đặc biệt | Có lifecycle hoặc trạng thái ẩn cần biểu diễn rõ không? |
| **Inappropriate Intimacy** | Test cần truy cập field/package internals của collaborator | Hai class có biết quá nhiều chi tiết của nhau không? |
| **Middle Man** | Test mock một chuỗi lớp chỉ forward lời gọi | Các lớp trung gian có bảo vệ boundary hay chỉ thêm bước điều hướng? |
| **Premature Generalization** | Test cần cấu hình framework/plugin phức tạp cho vài biến thể | Abstraction có nhu cầu thực và contract ổn định không? |

Một test khó không đồng nghĩa Long Method hay Large Class. Ví dụ, integration test database có thể chậm dù class có cohesion tốt. Ngược lại, một class rất dễ mock vẫn có thể có logic sai và boundary yếu.

## 14. Chọn refactoring dựa trên nguyên nhân

| Bằng chứng | Hướng xử lý | Khi nào không nên |
| --- | --- | --- |
| Logic thuần bị trộn với I/O | **Extract Function/Method hoặc Policy** | Khi logic chỉ là vài dòng đơn giản và việc tách tạo wrapper |
| Class tạo dependency cứng | **Dependency Injection tại boundary** | Không tạo abstraction cho object nội bộ không cần thay thế |
| Đọc thời gian trực tiếp | **Inject Clock** | Class không đọc thời gian hoặc chỉ dùng timestamp truyền vào |
| Global mutable state | **Encapsulate State / Inject Configuration** | Static immutable constant không cần thay |
| Một class có nhiều lý do thay đổi | **Extract Class / Move Method** | Không chia class chỉ để giảm số dòng |
| Logic truy cập sâu object khác | **Move Method / Tell, Don't Ask** | Hành vi không thuộc object đó hoặc sẽ kéo I/O sai tầng |
| Nhiều caller sao chép cùng rule | **Extract Policy/Module** | Bounded context có semantics khác nhau |
| Khó test database/network | **Port/Adapter và integration test** | Không fake boundary mà mục tiêu là xác minh protocol thật |
| Test fixture lặp nhiều | **Test Data Builder / Mother** | Builder biến thành framework lớn, che dữ liệu test |
| Test phụ thuộc thứ tự | **Reset state, isolate resource hoặc sửa lifecycle** | Không thêm reset tùy tiện để che production race |
| Chỉ runner sai | **Sửa test plugin/source set/JDK** | Không refactor domain code không liên quan |
| Test E2E quá nhiều | **Bổ sung unit/component/contract test ở boundary** | Không xóa E2E cho luồng business-critical |

### 14.1. Đừng refactor chỉ để mock được

Một interface không có ngữ nghĩa, được tạo ra chỉ để mocking một method private, có thể làm code khó hiểu hơn. Hãy hỏi:

- Interface đại diện boundary nào?
- Ai sở hữu hợp đồng?
- Implementation nào có thể thay thế thật?
- Caller cần biết điều gì?
- Có thể kiểm tra bằng input/output mà không cần mock không?

### 14.2. Đừng coi testability là mục tiêu duy nhất

Một thiết kế dễ test nhưng có quá nhiều abstraction, indirection và interface có thể tăng chi phí đọc code. Cần cân bằng khả năng kiểm thử với tính rõ ràng, hiệu năng, bảo mật, transaction và khả năng vận hành.

### 14.3. Không hy sinh integration evidence

Nếu refactor giúp unit test chạy nhanh nhưng không còn test nào xác nhận SQL, serialization hoặc payment contract, chất lượng kiểm chứng đã giảm. Chuyển test về đúng tầng thay vì loại bỏ bằng chứng.

## 15. Ví dụ ma trận quyết định: một test không chạy

Giả sử developer báo: “Test SubscriptionRenewalService khó chạy và thỉnh thoảng fail”.

| Thử nghiệm | Kết quả giả định | Chẩn đoán tiếp theo |
| --- | --- | --- |
| Chạy test tối thiểu bằng CLI | Pass | Runner cơ bản hoạt động |
| Chạy cùng test trong IDE | Không discovery | Sửa IDE/JUnit configuration |
| Chạy service test riêng nhiều lần | Fail khi gần nửa đêm | Kiểm tra clock/timezone |
| Tiêm Clock.fixed | Hết lỗi ngày biên | Đã xác nhận hidden time dependency |
| Thay gateway bằng fake | Không còn network timeout | Tách external boundary cho unit test |
| Chạy repository adapter với DB container | Test SQL ổn định | Giữ integration test cho persistence |
| Chạy suite song song | Hai test ghi cùng subscription ID | Cô lập dữ liệu hoặc sửa shared state |

Đây là dữ liệu giả định minh họa quy trình, không phải kết quả đo từ repository hiện tại. Một chẩn đoán thực cần ghi kết quả thật của từng thử nghiệm.

**Có thể tồn tại đồng thời nhiều nguyên nhân:** IDE configuration sai và service cũng có dependency cứng. Sửa IDE không loại bỏ vấn đề thiết kế; refactor service cũng không tự sửa runner.

## 16. Quy trình cải thiện testability mà không tạo abstraction thừa

1. **Chọn một behavior quan trọng.** Bắt đầu với một quy tắc có lỗi/rủi ro thực tế.
2. **Viết characterization test.** Ghi nhận hành vi hiện tại trước khi di chuyển code.
3. **Xác định nguồn không xác định.** Time, random, environment, network, database, global state.
4. **Tách logic thuần.** Trích phép tính/quyết định khỏi I/O nếu ranh giới có ý nghĩa.
5. **Đặt seam tại boundary.** Tiêm Clock, repository port hoặc gateway khi cần thay thế dependency.
6. **Dùng test double vừa đủ.** Stub/fake cho unit/component; dependency thật cho integration boundary.
7. **Giữ contract và side effect.** Kiểm tra thứ tự commit, event, retry, idempotency và lỗi.
8. **Chạy test ở các môi trường mục tiêu.** CLI, IDE và CI phải có cấu hình tương thích.
9. **Đo lại feedback.** Thời gian chạy, flaky rate, setup, failure diagnosis và coverage hành vi.
10. **Xem xét cấu trúc sau mỗi bước.** Có giảm coupling thật không hay chỉ tăng wrapper/interface?
11. **Xóa đường code cũ khi đã chuyển hết caller.** Tìm caller, DI registration và reflection trước khi xóa.
12. **Dừng khi test đủ rõ và boundary đủ ổn định.** Không tiếp tục trừu tượng hóa chỉ để đạt một con số.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Test khó chạy hoặc khó viết"] --> B{"Test có được discovery và bắt đầu chạy?"}
    B -->|"Không"| C["Kiểm tra runner, source set, JDK và dependency"]
    B -->|"Có"| D{"Lỗi có tái hiện trong môi trường cố định?"}
    D -->|"Không"| E["Kiểm tra flaky, clock, random, resource và shared state"]
    D -->|"Có"| F{"Khó khăn có biến mất khi thay dependency ở boundary?"}
    F -->|"Có"| G["Xem lại seam, dependency direction và side effect"]
    F -->|"Không"| H["Thu nhỏ fixture, assertion và reproduction"]
    E --> H
    G --> I["Chọn sửa tooling hoặc refactor đúng nguyên nhân"]
    H --> I
    C --> J["Chạy lại test tối thiểu"]
    J --> B
    I --> K["Readback behavior, contract và test tầng phù hợp"]
```

Sơ đồ giúp tổ chức điều tra. Không phải mọi lỗi đều đi theo một đường duy nhất; có thể quay lại bước trước khi xuất hiện bằng chứng mới.

## 17. Những sai lầm thường gặp khi chẩn đoán

1. **“Test khó là code smell.”** Test có thể khó vì runner, môi trường hoặc dữ liệu.
2. **“Test không chạy nghĩa là test pass.”** Phải xác nhận số test được discovery và thực thi.
3. **“Thêm timeout sẽ sửa flaky test.”** Timeout có thể chỉ che race, readiness hoặc deadlock.
4. **“Sleep làm test ổn định.”** Sleep thường chậm và vẫn phụ thuộc timing.
5. **“Mock càng nhiều thì code càng dễ test.”** Quá nhiều mock có thể phản ánh coupling và assertion vào internals.
6. **“Mọi class cần interface.”** Abstraction phải có boundary và contract có nghĩa.
7. **“Unit test phải kiểm tra database.”** SQL/transaction thuộc integration test; unit test có thể kiểm tra policy thuần.
8. **“Integration test là xấu.”** Integration test cần thiết cho protocol, persistence và runtime behavior.
9. **“Coverage 100% nghĩa là không có bug.”** Coverage không đánh giá chất lượng assertion hay tính đúng nghiệp vụ.
10. **“Mutation score thấp luôn do thiết kế.”** Có thể do test setup, mutant không kích hoạt hoặc cấu hình tool.
11. **“Constructor nhiều dependency luôn là Large Class.”** Cần xem cohesion và lý do thay đổi.
12. **“Một service không mock được phải viết lại.”** Có thể chỉ cần một seam tại boundary.
13. **“Fake repository chứng minh SQL đúng.”** Fake không kiểm tra query, constraint hay transaction.
14. **“Test chạy qua HTTP là đủ.”** Có thể thiếu test policy ở cấp thấp.
15. **“Test unit xanh chứng minh end-to-end đúng.”** Boundary integration và contract vẫn cần kiểm chứng.
16. **“Static method luôn xấu.”** Hàm thuần static có thể dễ test; static mutable state và hidden dependency mới đáng lo.
17. **“Clock phải được tiêm vào mọi class.”** Chỉ những class thực sự đọc thời gian mới cần.
18. **“Tách mọi method thành class sẽ dễ test.”** Quá nhiều class nhỏ có thể tăng indirection và Middle Man.
19. **“Flaky test chỉ do CI yếu.”** Có thể do race condition hoặc global state trong production/test.
20. **“Xóa test chậm là tối ưu.”** Cần chuyển kiểm chứng về đúng tầng, không bỏ mất contract.
21. **“Một test chỉ nên assert một điều.”** Test cần assertion đủ bảo vệ một behavior; số assertion tự nó không quyết định chất lượng.
22. **“Test phải biết mọi lời gọi nội bộ.”** Ưu tiên output và side effect thuộc contract.
23. **“Refactor để test pass là đủ.”** Phải kiểm tra behavior, API, dữ liệu và side effect.
24. **“Mọi khó khăn đều phải giải quyết bằng refactor.”** Nếu runner cấu hình sai, sửa runner.
25. **“Không có test dễ viết nghĩa là hệ thống không thể bảo trì.”** Xem phạm vi, mức rủi ro và khả năng kiểm chứng hiện có trước khi kết luận.

## 18. Bài tập vận dụng

### Tình huống A — Test không được discovery

Một class có JUnit 5 annotation nhưng Gradle report ghi 0 tests executed. Test chạy được khi gọi method thủ công trong IDE.

Câu hỏi:

1. Đây đã là bằng chứng thiết kế khó kiểm thử chưa?
2. Cần kiểm tra JDK, test engine, source set và plugin nào?
3. Một test tối thiểu độc lập giúp phân biệt vấn đề gì?
4. Khi nào mới nên đọc cấu trúc class production?
5. Bằng chứng nào xác nhận lỗi đã được sửa?

### Tình huống B — Test cần khởi động toàn bộ ứng dụng

Một phép tính phí giao hàng yêu cầu Spring context, database, Redis và message broker.

Câu hỏi:

1. Phép tính có thật sự cần các dependency này không?
2. Có thể trích policy thuần với input/output rõ không?
3. Boundary nào vẫn cần integration test?
4. Nếu test fixture dựng quá nhiều object, có phải Large Class hay object graph coupling?
5. Làm sao tránh tạo interface cho mọi class?

### Tình huống C — Test fail gần nửa đêm

Một test kiểm tra subscription hết hạn nhưng kết quả thay đổi theo ngày chạy.

Câu hỏi:

1. Có phải timezone, LocalDate.now() hay grace period?
2. Cách kiểm tra Clock.fixed là gì?
3. Test nào bảo vệ đúng ngày hết hạn?
4. Nếu mỗi tenant có timezone khác, timezone thuộc cấu hình nào?
5. Có cần tiêm Clock vào domain object không?

### Tình huống D — Test flaky khi chạy song song

Test payment và test refund cùng dùng một subscription ID trong database dùng chung.

Câu hỏi:

1. Đây là lỗi môi trường test hay shared mutable state?
2. Cách tạo dữ liệu riêng cho từng test/worker?
3. Có thể dùng transaction rollback không, và giới hạn của cách đó là gì?
4. Nếu production cũng có hai worker xử lý cùng subscription, cần cơ chế nào?
5. Test nào bảo vệ idempotency và concurrency?

### Tình huống E — Mock quá nhiều collaborator

Một test service cần 14 mock, nhiều expectation về thứ tự gọi method.

Câu hỏi:

1. Test đang kiểm tra behavior hay implementation detail?
2. Các collaborator có thể gom theo trách nhiệm không?
3. Có pure policy nào đang bị chôn trong service không?
4. Mock nào đại diện external boundary thật?
5. Một fake hoặc integration test có thể đơn giản hơn không?

### Tình huống F — Test nhanh nhưng bỏ sót SQL

Nhóm chuyển mọi test sang fake repository để suite chạy nhanh. Sau release, query mới trả sai do mapping cột.

Câu hỏi:

1. Test nào đã bị loại bỏ?
2. Có thể giữ unit test với fake và integration test với database không?
3. Contract nào cần kiểm tra ở repository adapter?
4. Có nên dùng cùng fixture cho hai tầng?
5. Làm sao đo feedback time mà vẫn giữ bằng chứng persistence?

### Bài tập tổng hợp — Hồ sơ chẩn đoán testability

Chọn một test khó trong hệ thống giả định và hoàn thành:

| Nội dung | Bằng chứng cần ghi |
| --- | --- |
| Hành vi cần kiểm tra | Quy tắc nghiệp vụ hoặc contract cụ thể |
| Triệu chứng | Không discovery, chậm, flaky, khó setup hoặc assertion khó |
| Reproduction | Lệnh, môi trường, input, kết quả |
| Runner/tooling | JDK, engine, source set, profile, plugin |
| Environment | DB, network, container, timezone, locale, port |
| Dependency graph | Class, collaborator, I/O, global state |
| Test seam | Clock, repository, gateway, storage, random |
| Test double | Stub, fake, mock, spy hoặc dependency thật |
| Bằng chứng thiết kế | Hidden dependency, side effect, cohesion, coupling |
| Bằng chứng phản chứng | Runner lỗi, môi trường không ổn định, fixture thiếu |
| Smell liên quan | Long Method, Large Class, Feature Envy, Duplicate Code, Shotgun Surgery hoặc chưa đủ bằng chứng |
| Hành động nhỏ nhất | Sửa tooling, fixture, seam, policy hoặc boundary |
| Kiểm chứng sau sửa | Unit, component, contract, integration, E2E |
| Chỉ số | Runtime, flaky rate, discovery, coverage, mutation, diagnosis time |
| Rủi ro còn lại | Side effect, concurrency, API, transaction, data |
| Điểm dừng | Test tái lập, contract rõ, không abstraction thừa |

Kết luận bằng một trong các lựa chọn:

- **TOOLING/ENVIRONMENT FRICTION:** đã xác định runner hoặc môi trường là nguyên nhân chính.
- **DESIGN-DRIVEN TEST DIFFICULTY:** có bằng chứng dependency, hidden state hoặc trách nhiệm gây khó kiểm thử.
- **MIXED:** tồn tại cả vấn đề công cụ và thiết kế.
- **INSUFFICIENT EVIDENCE:** chưa tái hiện hoặc chưa cô lập được nguyên nhân.

Nêu rõ một thử nghiệm tiếp theo có thể bác bỏ kết luận của bạn. Một chẩn đoán tốt phải có khả năng bị kiểm chứng và sửa lại khi xuất hiện bằng chứng mới.

## Ghi nhớ

**Khó kiểm thử vì công cụ và khó kiểm thử vì thiết kế có thể tạo ra cùng một triệu chứng, nhưng cần cách xử lý khác nhau.** Hãy tái hiện test nhỏ nhất, xác minh runner/môi trường, vẽ dependency graph và thử thay dependency tại boundary. Nếu nguyên nhân là tooling, sửa cấu hình hoặc fixture. Nếu nguyên nhân là hidden state, dependency cứng, side effect trộn với logic hay trách nhiệm không rõ, chọn refactoring nhỏ như Inject Clock, Extract Policy, Move Method hoặc tách Adapter. Dùng unit, contract, integration và E2E đúng tầng; đọc coverage, mutation, flaky rate và thời gian chạy trong ngữ cảnh. **Không refactor chỉ vì test khó, và không đổ lỗi cho công cụ khi cấu trúc đang che giấu quyết định nghiệp vụ.**
