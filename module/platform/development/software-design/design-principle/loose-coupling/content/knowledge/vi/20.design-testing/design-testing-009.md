# Kiểm soát phụ thuộc đồng hồ, ngẫu nhiên và môi trường

Một bài kiểm thử có thể chạy đúng trên máy của người viết nhưng thất bại trên máy CI, ở múi giờ khác hoặc khi chạy song song. Nguyên nhân thường không nằm trong quy tắc nghiệp vụ được kiểm tra mà đến từ các đầu vào ẩn: thời điểm hiện tại, số ngẫu nhiên, biến môi trường, locale, thư mục làm việc, filesystem, mạng hoặc cấu hình của máy chạy.

Những đầu vào này là một phần của hành vi chương trình. Nếu code tự đọc đồng hồ hệ thống, tự tạo bộ sinh ngẫu nhiên hoặc truy cập môi trường toàn cục ở nhiều nơi, kết quả trở nên khó dự đoán và test phải phụ thuộc vào thời điểm, máy hoặc thứ tự thực thi.

Thiết kế liên kết lỏng cần làm rõ các nguồn biến thiên đó. Thành phần nghiệp vụ nhận thời gian, nguồn ngẫu nhiên và cấu hình qua hợp đồng có thể kiểm soát; Composition Root kết nối các implementation thật; test cung cấp giá trị cố định hoặc giả lập phù hợp. Nhờ vậy, cùng một đầu vào có thể tạo kết quả có thể lặp lại, trong khi ứng dụng production vẫn dùng đồng hồ và entropy của hệ thống.

Bài học này tập trung vào ba nhóm phụ thuộc: **đồng hồ**, **ngẫu nhiên** và **môi trường**. Mục tiêu là nhận diện truy cập toàn cục, chọn abstraction vừa đủ, kiểm thử các trường hợp biên và giữ cho kết quả không phụ thuộc ngẫu nhiên vào máy chạy.

## 1. Nhận diện đầu vào ẩn làm test khó lặp lại

Xem một quy tắc hết hạn đơn giản:

~~~java
final class TrialPolicy {
    boolean isExpired(Trial trial) {
        return trial.endsAt().isBefore(Instant.now());
    }
}
~~~

Kết quả của cùng một test thay đổi theo thời điểm nó chạy. Một trial có thể chưa hết hạn lúc test bắt đầu nhưng đã hết hạn khi test chạy lại. Test phải dùng thời gian thực hoặc tạo dữ liệu tương đối với thời điểm hiện tại, khiến kết quả khó tái hiện chính xác.

Một ví dụ khác:

~~~java
final class ReferenceGenerator {
    String nextReference() {
        return UUID.randomUUID().toString();
    }
}
~~~

Nếu test cần xác minh reference được ghi vào repository, nó phải biết giá trị ngẫu nhiên nào đã được tạo hoặc chỉ kiểm tra một phần của kết quả. Việc phụ thuộc trực tiếp vào UUID.randomUUID() khiến test khó kiểm soát các trường hợp trùng, định dạng hoặc luồng xử lý cụ thể.

Đầu vào ẩn thường xuất hiện dưới các dạng:

| Nguồn phụ thuộc | Ví dụ truy cập trực tiếp | Rủi ro với kiểm thử |
|---|---|---|
| Đồng hồ hệ thống | Instant.now(), LocalDate.now() | Kết quả thay đổi theo thời điểm và múi giờ |
| Ngẫu nhiên | Math.random(), UUID.randomUUID() | Không kiểm soát được chuỗi kết quả |
| Biến môi trường | System.getenv() | Máy developer, CI và production có cấu hình khác |
| System property | System.getProperty() | Test có thể phụ thuộc cấu hình JVM |
| Locale/time zone mặc định | Locale.getDefault(), ZoneId.systemDefault() | Format và ngày giờ thay đổi theo máy |
| Filesystem | Path.of("data/file.txt") | Phụ thuộc working directory, quyền và hệ điều hành |
| Charset mặc định | Charset.defaultCharset() | Cùng file có thể được đọc khác nhau |
| Mạng | Gọi API thật trong unit test | Test chậm, không ổn định và phụ thuộc dịch vụ ngoài |
| Trạng thái toàn cục | Singleton mutable, static cache | Test ảnh hưởng lẫn nhau và khó chạy song song |

Không phải mọi truy cập hệ thống đều cần một interface riêng. Điều cần làm là xác định đầu vào nào có thể làm thay đổi kết quả của quy tắc đang kiểm tra và đưa đầu vào đó qua ranh giới phù hợp.

## 2. Tiêm đồng hồ thay vì đọc thời gian trực tiếp

Trong Java, java.time.Clock là abstraction có sẵn để cung cấp thời gian. Thay vì gọi Instant.now() bên trong logic, hãy nhận Clock qua constructor:

~~~java
final class TrialPolicy {
    private final Clock clock;

    TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Trial trial) {
        return !trial.endsAt().isAfter(Instant.now(clock));
    }
}
~~~

Production có thể dùng đồng hồ hệ thống:

~~~java
Clock systemClock = Clock.systemUTC();
TrialPolicy policy = new TrialPolicy(systemClock);
~~~

Test có thể cố định thời điểm:

~~~java
@Test
void trialIsExpiredAtItsEndInstant() {
    Instant end = Instant.parse("2026-12-01T00:00:00Z");
    Clock clock = Clock.fixed(
            end,
            ZoneOffset.UTC);

    TrialPolicy policy = new TrialPolicy(clock);
    Trial trial = new Trial(end);

    assertTrue(policy.isExpired(trial));
}
~~~

Clock.fixed() khiến thời gian không đổi trong test. Có thể tạo nhiều clock với các thời điểm khác nhau để kiểm tra trước hạn, đúng hạn và sau hạn mà không phải chờ đồng hồ thật.

### Kiểm tra ranh giới thời gian

Một quy tắc thường cần xác định chính xác điều gì xảy ra tại thời điểm biên:

- Trước endsAt: trial còn hiệu lực hay không?
- Đúng bằng endsAt: đã hết hạn hay vẫn còn hiệu lực?
- Sau endsAt: trạng thái chuyển đổi ra sao?
- Nếu thời gian bắt đầu và kết thúc bằng nhau thì kết quả thế nào?

Hãy viết test riêng cho các trường hợp này. Ví dụ, isBefore() không bao gồm thời điểm bằng nhau; !isAfter() bao gồm cả thời điểm bằng nhau. Chọn phép so sánh theo hợp đồng nghiệp vụ và ghi rõ điều đó trong tên test.

Không nên dùng Thread.sleep() để đợi đến thời điểm mong muốn. Sleep làm test chậm và phụ thuộc lịch lập lịch của hệ điều hành. Hãy điều khiển clock để chuyển thời gian trực tiếp.

## 3. Phân biệt thời điểm lịch và thời lượng đã trôi qua

Không phải mọi phép đo thời gian đều dùng cùng một loại đồng hồ.

**Wall-clock time** biểu diễn thời điểm trên lịch, thường dùng Instant hoặc ZonedDateTime. Nó phù hợp cho ngày tạo đơn, thời điểm thanh toán, hạn sử dụng được lưu trữ hoặc timestamp của sự kiện.

**Elapsed time** đo khoảng thời gian đã trôi qua trong một tiến trình. Với mục đích này, System.nanoTime() phù hợp hơn Instant.now() vì nó dùng đồng hồ đơn điệu (*monotonic clock*), không nhằm biểu diễn thời điểm lịch và không bị lùi do điều chỉnh giờ hệ thống theo cách wall clock có thể gặp.

Ví dụ đo timeout trong cùng tiến trình:

~~~java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
if (elapsedNanos > timeout.toNanos()) {
    handleTimeout();
}
~~~

Nếu cần kiểm thử logic đo thời lượng, có thể bọc nguồn tick đơn điệu bằng một hợp đồng nhỏ:

~~~java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class ElapsedTimer {
    private final Ticker ticker;
    private final long startedAt;

    ElapsedTimer(Ticker ticker) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
    }

    Duration elapsed() {
        return Duration.ofNanos(
                ticker.readNanos() - startedAt);
    }
}
~~~

Production có thể cung cấp System::nanoTime; test có thể dùng ticker giả tăng theo từng bước. Không dùng Clock.fixed() để kiểm thử timeout dựa trên elapsed time nếu implementation thực tế đo bằng nanoTime.

Không so sánh giá trị nanoTime() giữa các máy hoặc lưu nó làm timestamp lâu dài. Nó chỉ có ý nghĩa để đo chênh lệch trong cùng tiến trình. Ngược lại, Instant có thể lưu và truyền giữa các hệ thống nhưng không phải nguồn phù hợp nhất để đo thời lượng chính xác trong một thao tác ngắn.

## 4. Xử lý múi giờ một cách tường minh

LocalDate.now() và ZoneId.systemDefault() có thể tạo ra kết quả khác nhau trên máy có múi giờ khác. Nếu nghiệp vụ dựa trên ngày tại một khu vực, múi giờ đó cần là một phần của hợp đồng hoặc cấu hình.

Ví dụ, báo cáo doanh thu theo ngày làm việc tại Việt Nam:

~~~java
final class BusinessDateProvider {
    private final Clock clock;
    private final ZoneId businessZone;

    BusinessDateProvider(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    LocalDate today() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
~~~

Test có thể cố định một instant nằm gần nửa đêm UTC:

~~~java
@Test
void businessDateUsesConfiguredZone() {
    Instant instant = Instant.parse("2026-12-31T17:30:00Z");
    Clock clock = Clock.fixed(instant, ZoneOffset.UTC);

    BusinessDateProvider provider =
            new BusinessDateProvider(
                    clock,
                    ZoneId.of("Asia/Ho_Chi_Minh"));

    assertEquals(
            LocalDate.of(2027, 1, 1),
            provider.today());
}
~~~

Cùng một instant có thể thuộc ngày khác nhau tùy múi giờ. Điều này đặc biệt quan trọng với báo cáo ngày, thời hạn thanh toán, lịch giao hàng và quy tắc tính tuổi.

Các vùng có quy tắc daylight saving time (DST) còn có thời điểm địa phương không tồn tại hoặc xuất hiện hai lần khi chuyển giờ. Nếu nghiệp vụ đặt lịch theo giờ địa phương, hãy xác định cách xử lý gap và overlap thay vì giả định mọi ngày đều có 24 giờ. Với thời điểm tuyệt đối, lưu Instant; với lịch địa phương, lưu cả ngày/giờ và ZoneId theo semantics nghiệp vụ.

Tránh dựa vào locale hoặc time zone mặc định của máy cho quy tắc nghiệp vụ. Định dạng hiển thị có thể dùng locale người dùng; tính toán nghiệp vụ cần vùng giờ được chọn rõ ràng.

## 5. Tiêm nguồn ngẫu nhiên để kiểm thử có thể tái hiện

Ngẫu nhiên có thể xuất hiện trong tạo mã tham chiếu, chọn mẫu, backoff retry, phân bổ thử nghiệm hoặc thuật toán mô phỏng. Nếu logic tự gọi Math.random() hoặc tạo new Random() bên trong, test khó điều khiển chuỗi kết quả.

Với Java 17 trở lên, có thể dùng java.util.random.RandomGenerator làm abstraction:

~~~java
final class RetryDelayPolicy {
    private final RandomGenerator random;

    RetryDelayPolicy(RandomGenerator random) {
        this.random = random;
    }

    Duration nextDelay() {
        int seconds = random.nextInt(1, 6);
        return Duration.ofSeconds(seconds);
    }
}
~~~

Trong production, có thể cung cấp một generator thích hợp:

~~~java
RandomGenerator productionRandom =
        RandomGenerator.getDefault();

RetryDelayPolicy retryPolicy =
        new RetryDelayPolicy(productionRandom);
~~~

Trong test, dùng generator giả với seed cố định:

~~~java
@Test
void retryDelayStaysWithinConfiguredRange() {
    RandomGenerator random = new Random(42L);
    RetryDelayPolicy policy = new RetryDelayPolicy(random);

    Duration delay = policy.nextDelay();

    assertTrue(delay.compareTo(Duration.ofSeconds(1)) >= 0);
    assertTrue(delay.compareTo(Duration.ofSeconds(5)) <= 0);
}
~~~

Seed cố định giúp chuỗi pseudo-random có thể tái tạo trong cùng implementation và môi trường tương thích. Nếu test thất bại do một chuỗi sinh ra cụ thể, hãy ghi seed và đầu vào để có thể chạy lại.

Nếu cần test chính xác từng nhánh, một fake có kết quả định trước thường rõ hơn một seed. Fake dùng trong test cần kiểm tra số lần gọi và xử lý trường hợp hết dữ liệu rõ ràng, tránh âm thầm trả kết quả mặc định khiến test che giấu lỗi.

## 6. Phân biệt pseudo-random và secure random

Random, SplittableRandom và các generator pseudo-random phù hợp cho mô phỏng, thuật toán và test khi cần chuỗi có thể tái tạo. Chúng không được thiết kế để tạo bí mật bảo mật.

Với token xác thực, reset password, session secret hoặc nonce bảo mật, cần nguồn entropy mật mã như SecureRandom hoặc dịch vụ bảo mật phù hợp. Không thay SecureRandom bằng generator có seed cố định để làm test dễ chạy; điều đó có thể tạo token dự đoán được nếu cấu hình bị đưa vào production.

Có thể tách nhu cầu sinh token bằng một port:

~~~java
interface TokenGenerator {
    String nextToken();
}

final class SecureTokenGenerator implements TokenGenerator {
    private final SecureRandom secureRandom;

    SecureTokenGenerator(SecureRandom secureRandom) {
        this.secureRandom = secureRandom;
    }

    @Override
    public String nextToken() {
        byte[] bytes = new byte[32];
        secureRandom.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

Test use case có thể dùng fake token generator trả về một giá trị đã biết để xác minh luồng nghiệp vụ. Phần adapter bảo mật cần có kiểm thử riêng về độ dài, encoding, cách sử dụng và cấu hình nguồn entropy. Không kiểm tra chất lượng mật mã chỉ bằng một unit test thống kê đơn giản.

Nếu dùng random để phân bổ canary hoặc A/B experiment, cần xác định tính ổn định theo user/session. Một lựa chọn ngẫu nhiên mới ở mỗi request có thể làm một người dùng liên tục đổi nhóm. Có thể dùng hash ổn định trên định danh và salt phiên bản, rồi lưu hoặc ghi nhận quyết định theo yêu cầu của thí nghiệm.

## 7. Đưa cấu hình môi trường vào một ranh giới rõ

Biến môi trường và system properties thường được dùng để cấu hình endpoint, thời hạn, feature flag, đường dẫn hoặc giới hạn kết nối. Nếu nhiều lớp tự gọi System.getenv() hoặc System.getProperty(), cấu hình bị phân tán và test phải sửa trạng thái toàn cục.

Thay vào đó, hãy đọc cấu hình ở ranh giới khởi tạo, kiểm tra tính hợp lệ rồi truyền một object cấu hình bất biến cho thành phần cần dùng.

~~~java
public record OrderSettings(
        ZoneId businessZone,
        Duration reservationTimeout,
        URI paymentEndpoint,
        int maximumItems) {

    public OrderSettings {
        Objects.requireNonNull(businessZone);
        Objects.requireNonNull(reservationTimeout);
        Objects.requireNonNull(paymentEndpoint);

        if (reservationTimeout.isNegative()
                || reservationTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "reservationTimeout must be positive");
        }

        if (maximumItems < 1) {
            throw new IllegalArgumentException(
                    "maximumItems must be positive");
        }
    }
}
~~~

Use case nhận các giá trị đã được xác thực:

~~~java
final class PlaceOrderService {
    private final OrderSettings settings;

    PlaceOrderService(OrderSettings settings) {
        this.settings = settings;
    }

    void validate(PlaceOrderCommand command) {
        if (command.items().size() > settings.maximumItems()) {
            throw new TooManyItemsException();
        }
    }
}
~~~

Với Spring Boot, có thể bind cấu hình thành kiểu có cấu trúc bằng @ConfigurationProperties:

~~~java
@ConfigurationProperties(prefix = "orders")
public record OrderSettings(
        ZoneId businessZone,
        Duration reservationTimeout,
        URI paymentEndpoint,
        int maximumItems) {
}
~~~

Composition Root hoặc cấu hình Spring chịu trách nhiệm bind và validate. Logic nghiệp vụ không cần biết giá trị đến từ biến môi trường, file YAML, system property hay secret manager.

### Tách cấu hình khỏi bí mật

Endpoint, timeout và giới hạn thường là cấu hình. API key, password và private key là bí mật. Bí mật cần được cấp qua cơ chế quản lý secret phù hợp, không ghi vào log hoặc commit vào repository. Có thể tiêm một credential provider hoặc client đã được cấu hình để use case không đọc secret trực tiếp.

### Tránh cấu hình toàn cục có thể thay đổi

Một object cấu hình bất biến giúp mỗi thành phần nhận một tập giá trị nhất quán. Nếu test sửa System.setProperty() giữa chừng, một lớp có thể đọc giá trị cũ trong khi lớp khác đọc giá trị mới. Đọc cấu hình một lần tại Composition Root giúp tránh trạng thái nửa cũ nửa mới.

## 8. Kiểm soát filesystem, charset và working directory

Đường dẫn tương đối như Path.of("data/orders.csv") được diễn giải theo working directory của tiến trình. IDE, Maven, Gradle và CI có thể khởi chạy chương trình từ các thư mục khác nhau. Test vì vậy có thể đọc nhầm file hoặc ghi ra vị trí không mong muốn.

Đưa thư mục gốc vào cấu hình:

~~~java
record FileStorageSettings(Path rootDirectory) {}

final class ReportFileStore {
    private final Path rootDirectory;

    ReportFileStore(FileStorageSettings settings) {
        this.rootDirectory = settings.rootDirectory();
    }

    Path pathFor(ReportId id) {
        return rootDirectory.resolve(id.value() + ".json");
    }
}
~~~

Trong test, dùng thư mục tạm riêng:

~~~java
@Test
void reportIsWrittenUnderConfiguredRoot(@TempDir Path tempDir)
        throws IOException {
    ReportFileStore store =
            new ReportFileStore(new FileStorageSettings(tempDir));

    Path target = store.pathFor(new ReportId("R-100"));

    assertEquals(tempDir.resolve("R-100.json"), target);
}
~~~

Không dựa vào thư mục làm việc hiện tại hoặc một thư mục dùng chung giữa các test. Mỗi test nên có vùng dữ liệu riêng và dọn dẹp sau khi chạy.

Cũng cần chỉ định charset khi đọc/ghi văn bản:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        target,
        StandardCharsets.UTF_8)) {
    writer.write(content);
}
~~~

Nếu dùng charset mặc định của máy, cùng một dữ liệu có thể được mã hóa khác nhau trên Windows và Linux. Tương tự, định dạng số và ngày không nên dựa vào Locale.getDefault() nếu kết quả được lưu hoặc trao đổi giữa hệ thống.

## 9. Cách ly mạng và dịch vụ bên ngoài trong test

Unit test của quy tắc nghiệp vụ không nên gọi dịch vụ thật. Hãy đưa giao tiếp qua port hoặc client adapter và dùng fake để kiểm soát phản hồi.

~~~java
interface ExchangeRatePort {
    Money convert(Money amount, Currency target);
}

final class InvoiceService {
    private final ExchangeRatePort exchangeRates;

    InvoiceService(ExchangeRatePort exchangeRates) {
        this.exchangeRates = exchangeRates;
    }

    Money totalInCurrency(Invoice invoice, Currency target) {
        return exchangeRates.convert(invoice.total(), target);
    }
}
~~~

Unit test có thể dùng fake trả về tỷ giá đã biết. Adapter HTTP cần được kiểm thử riêng với mock server hoặc test server cục bộ để xác minh request, response, timeout và lỗi giao thức.

Với database hoặc broker cần kiểm thử hành vi thật, có thể dùng môi trường tích hợp cô lập như container dành riêng cho test. Các test này chậm hơn unit test nhưng kiểm tra được mapping, transaction và cấu hình thực tế.

Phân lớp kiểm thử:

| Lớp test | Nguồn phụ thuộc | Cách kiểm soát |
|---|---|---|
| Unit test | Clock, random, config, repository port | Fixed clock, fake generator, object cấu hình, fake repository |
| Adapter test | HTTP, filesystem, serializer | Mock server, temp directory, fixture payload |
| Integration test | Database, broker, framework | Container hoặc service test riêng |
| Environment test | Biến môi trường, locale, OS, timezone | Ma trận CI và cấu hình chạy rõ ràng |
| End-to-end test | Hệ thống tích hợp nhiều thành phần | Môi trường staging có dữ liệu và tài khoản riêng |

Không nên dùng test end-to-end cho mọi trường hợp biên. Chọn tầng thấp nhất có thể chứng minh quy tắc cần kiểm tra.

## 10. Tránh thay đổi trạng thái toàn cục trong test

Một số API cho phép thay đổi trạng thái toàn cục:

- System.setProperty() và System.clearProperty().
- Locale.setDefault().
- TimeZone.setDefault().
- System.setOut() hoặc System.setErr().
- Static mutable fields và singleton registry.

Những thay đổi này ảnh hưởng các test khác trong cùng JVM. Khi chạy song song, một test có thể đọc trạng thái mà test khác vừa thay đổi. Kết quả là test lúc pass lúc fail tùy thứ tự.

Ưu tiên tiêm cấu hình, locale, zone và output stream qua constructor hoặc tham số. Nếu một API cũ buộc phải thay đổi global state, hãy giới hạn phạm vi, lưu giá trị cũ và khôi phục trong finally hoặc cơ chế teardown:

~~~java
String previous = System.getProperty("feature.mode");

try {
    System.setProperty("feature.mode", "test");
    runLegacyCode();
} finally {
    if (previous == null) {
        System.clearProperty("feature.mode");
    } else {
        System.setProperty("feature.mode", previous);
    }
}
~~~

Việc khôi phục vẫn không làm test an toàn khi chạy song song với test khác đọc cùng property. Trong trường hợp đó, cần khóa đồng bộ, tắt parallel cho nhóm test hoặc tốt hơn là refactor để cấu hình trở thành dependency tường minh.

Không để một test phụ thuộc vào việc test khác đã chạy trước để khởi tạo singleton hoặc cache. Mỗi test cần tự tạo trạng thái đầu vào của nó.

## 11. Kiểm thử các trường hợp biên của đồng hồ và môi trường

Các nguồn phụ thuộc này thường gây lỗi ở những trường hợp ít xuất hiện trong dữ liệu thông thường. Nên có bộ test có chủ đích:

### Đồng hồ và lịch

- Thời điểm đúng bằng hạn.
- Ngày cuối tháng và đầu tháng.
- Năm nhuận, ngày 29 tháng 2.
- Chuyển ngày qua nửa đêm ở business zone.
- DST gap và overlap tại vùng có DST.
- Clock bị điều chỉnh lùi hoặc tiến khi đo elapsed time.
- Thời gian bắt đầu lớn hơn thời gian kết thúc do dữ liệu lỗi.

### Ngẫu nhiên

- Giá trị nhỏ nhất và lớn nhất của miền hợp lệ.
- Va chạm ID hoặc khóa duy nhất.
- Seed tái tạo được khi test thất bại.
- Random generator bị gọi nhiều lần hoặc sai số lần.
- Token không được dự đoán trong production.
- Phân bổ nhóm ổn định theo định danh nếu nghiệp vụ yêu cầu.

### Môi trường

- Thiếu biến cấu hình bắt buộc.
- Giá trị cấu hình sai định dạng hoặc ngoài phạm vi.
- Locale khác nhau.
- Time zone khác nhau.
- Path có khoảng trắng hoặc ký tự Unicode.
- Filesystem chỉ đọc hoặc hết dung lượng trong test tích hợp.
- Network timeout, connection refused và response không hợp lệ.
- Charset và line ending khác nhau giữa hệ điều hành.

Không cần chạy mọi tổ hợp trong mỗi unit test. Chọn test đại diện cho từng ranh giới, rồi dùng CI hoặc integration suite để kiểm tra các khác biệt môi trường quan trọng.

## 12. Ví dụ: kiểm thử use case đặt hàng có thời hạn giữ hàng

Một use case có thể cần thời gian hiện tại, thời hạn giữ hàng và nguồn sinh mã yêu cầu:

~~~java
final class ReserveOrderService {
    private final Clock clock;
    private final TokenGenerator tokens;
    private final InventoryPort inventory;

    ReserveOrderService(
            Clock clock,
            TokenGenerator tokens,
            InventoryPort inventory) {
        this.clock = clock;
        this.tokens = tokens;
        this.inventory = inventory;
    }

    ReservationResult reserve(Order order) {
        Instant requestedAt = Instant.now(clock);
        String requestId = tokens.nextToken();

        return inventory.reserve(
                order.id(),
                order.lines(),
                requestedAt,
                requestId);
    }
}
~~~

Test có thể điều khiển cả hai nguồn biến thiên:

~~~java
@Test
void reservationUsesInjectedTimeAndRequestId() {
    Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T10:00:00Z"),
            ZoneOffset.UTC);

    TokenGenerator tokens = () -> "REQ-TEST-001";
    RecordingInventoryPort inventory =
            new RecordingInventoryPort();

    ReserveOrderService service =
            new ReserveOrderService(clock, tokens, inventory);

    service.reserve(sampleOrder());

    assertEquals(
            Instant.parse("2026-12-11T10:00:00Z"),
            inventory.lastRequestedAt());

    assertEquals(
            "REQ-TEST-001",
            inventory.lastRequestId());
}
~~~

Test không cần chờ thời gian thực hoặc đoán UUID. Nếu use case có logic hết hạn, có thể tạo một clock khác cho thời điểm trước hạn và sau hạn. Nếu TokenGenerator dùng cho bảo mật, production vẫn phải cung cấp implementation dùng entropy mật mã; fake chỉ được dùng trong test.

Ví dụ cũng cho thấy port của inventory nhận những giá trị có ý nghĩa và không cần tự đọc đồng hồ hoặc tự tạo ID. Mỗi thành phần có thể kiểm thử độc lập với các nguồn biến thiên.

## 13. Những sai lầm thường gặp

- **Gọi Instant.now() trực tiếp trong domain policy:** test thay đổi theo thời điểm chạy.
- **Dùng sleep để kiểm thử timeout hoặc hạn:** test chậm và phụ thuộc scheduler.
- **Dùng wall clock để đo elapsed time:** điều chỉnh giờ hệ thống có thể làm thời lượng âm hoặc sai.
- **Dùng timezone mặc định cho nghiệp vụ:** cùng một instant có thể thành ngày khác trên máy khác.
- **Seed SecureRandom cố định:** có thể làm token production dự đoán được.
- **Dùng seed random nhưng không ghi lại seed thất bại:** lỗi khó tái hiện.
- **Tạo generator mới trong mỗi phương thức:** khó kiểm soát chuỗi và phân phối kết quả.
- **Đọc env var ở nhiều lớp:** cấu hình phân tán, test phải sửa global state.
- **Dựa vào working directory:** test và ứng dụng ghi/đọc sai đường dẫn khi chạy từ môi trường khác.
- **Dùng charset mặc định:** dữ liệu văn bản có thể khác giữa hệ điều hành.
- **Gọi API thật trong unit test:** test phụ thuộc mạng, credential và trạng thái dịch vụ.
- **Sửa Locale hoặc system property mà không khôi phục:** test khác bị ảnh hưởng.
- **Chia sẻ thư mục tạm giữa các test:** chạy song song gây ghi đè hoặc đọc dữ liệu chéo.
- **Tạo interface cho mọi đầu vào hệ thống:** abstraction tăng nhưng không tạo ranh giới có ý nghĩa.

## 14. Quy trình kiểm soát phụ thuộc môi trường

Khi một test khó tái hiện hoặc chỉ thất bại trên một máy, hãy rà soát theo trình tự:

1. **Xác định đầu vào ngoài logic:** thời gian, random, env, locale, zone, filesystem, network hoặc trạng thái global.
2. **Tìm nơi đọc trực tiếp:** tìm now(), random, System.getenv, System.getProperty, default locale/zone và đường dẫn tương đối.
3. **Phân loại semantics:** đó là thời điểm lịch, thời lượng, entropy bảo mật, cấu hình hay tài nguyên môi trường?
4. **Đưa qua ranh giới phù hợp:** Clock, Ticker, RandomGenerator, TokenGenerator, settings object hoặc port cho filesystem/network.
5. **Kết nối implementation thật tại Composition Root:** hệ thống cung cấp clock, random và cấu hình production.
6. **Cấp đầu vào xác định cho test:** fixed clock, fake ticker, seed/fake generator, cấu hình rõ và temp directory riêng.
7. **Kiểm thử trường hợp biên:** thời điểm bằng hạn, DST, giá trị random biên, thiếu config, timeout và lỗi môi trường.
8. **Kiểm tra test song song:** tránh mutable global và tài nguyên dùng chung; dọn trạng thái trong teardown.
9. **Chạy trên môi trường CI đại diện:** xác minh locale, timezone, OS và cấu hình quan trọng.
10. **Ghi lại seed và cấu hình khi thất bại:** giúp tái tạo đúng đầu vào đã gây lỗi.

## 15. Checklist

- [ ] Logic nghiệp vụ không tự đọc đồng hồ hệ thống ở nhiều nơi.
- [ ] Clock được tiêm khi quy tắc phụ thuộc thời điểm lịch.
- [ ] Đo elapsed time dùng nguồn đơn điệu như System.nanoTime().
- [ ] Time zone nghiệp vụ được cấu hình rõ, không phụ thuộc mặc định của máy.
- [ ] Test thời gian bao gồm trước hạn, đúng hạn, sau hạn và các ngày biên.
- [ ] Pseudo-random và secure random được phân biệt đúng mục đích.
- [ ] Test dùng seed cố định hoặc fake generator để tái hiện kết quả.
- [ ] Token và giá trị bảo mật dùng nguồn entropy phù hợp trong production.
- [ ] Cấu hình môi trường được đọc và xác thực tại ranh giới khởi tạo.
- [ ] Thành phần nhận settings bất biến thay vì tự đọc biến môi trường.
- [ ] Filesystem dùng root rõ ràng, temp directory riêng và charset tường minh.
- [ ] Unit test không gọi dịch vụ mạng hoặc tài nguyên production.
- [ ] Test không để lại thay đổi system property, locale, timezone hoặc static state.
- [ ] Test có thể chạy độc lập và song song mà không chia sẻ trạng thái mutable.
- [ ] CI kiểm tra các khác biệt môi trường có ảnh hưởng đến hợp đồng.

Kiểm soát phụ thuộc đồng hồ, ngẫu nhiên và môi trường giúp biến các nguồn biến thiên thành đầu vào có thể quan sát và điều khiển. Clock làm thời gian có thể cố định; generator được tiêm giúp tái tạo chuỗi ngẫu nhiên; settings và adapter cô lập cấu hình cùng tài nguyên hệ thống. Khi production nhận implementation thật còn test cấp dữ liệu xác định, kết quả kiểm thử ổn định hơn, lỗi dễ tái hiện và các thành phần ít phụ thuộc vào máy đang chạy chúng.

