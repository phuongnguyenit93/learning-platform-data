# Đưa trạng thái hợp lệ vào constructor hoặc kiểu dữ liệu phù hợp

Một object thường được tạo ra rồi mới được gọi thêm nhiều phương thức để điền dữ liệu, cấu hình dependency hoặc chuyển sang trạng thái có thể sử dụng. Cách làm này tạo ra sự phụ thuộc về thời gian: caller phải nhớ gọi đúng các bước, đúng thứ tự và trước khi object được dùng. Nếu bỏ sót một bước, object vẫn tồn tại nhưng ở trạng thái không hợp lệ hoặc chưa sẵn sàng.

Ví dụ, một `Reservation` được tạo trước với `seatId = null`, `startTime = null`, rồi caller lần lượt gọi `setSeat`, `setStartTime` và `confirm`. Mọi nơi sử dụng phải biết trình tự khởi tạo. Khi thêm một trường bắt buộc, tất cả caller cũ có thể phải được cập nhật. Đây là một dạng temporal coupling: tính đúng đắn phụ thuộc vào thứ tự các thao tác theo thời gian.

Một cách thiết kế an toàn hơn là đưa những dữ liệu bắt buộc và quy tắc tạo trạng thái hợp lệ vào constructor, factory hoặc kiểu dữ liệu chuyên biệt. Khi tạo thành công, object đã thỏa các bất biến cần thiết và có thể được sử dụng ngay theo hợp đồng. Cách này giảm số trạng thái trung gian, làm rõ trách nhiệm và hạn chế việc caller phải biết trình tự nội bộ.

Sau bài học này, bạn có thể:

- Nhận diện object có thể được tạo ở trạng thái chưa hợp lệ hoặc phụ thuộc vào chuỗi lời gọi khởi tạo.
- Đưa dữ liệu bắt buộc và invariant vào constructor hoặc factory.
- Dùng value object và kiểu dữ liệu chuyên biệt để biểu diễn giá trị hợp lệ.
- Phân biệt khởi tạo hợp lệ với kết nối/sẵn sàng của hệ thống bên ngoài.
- Thiết kế builder hoặc state transition rõ ràng khi quá trình tạo thực sự có nhiều bước.
- Kiểm thử để bảo đảm object không thể được sử dụng trước khi đáp ứng điều kiện cần thiết.

## 1. Temporal coupling trong quá trình khởi tạo

Temporal coupling xuất hiện khi một thao tác chỉ đúng nếu một hoặc nhiều thao tác khác đã được thực hiện trước đó theo một thứ tự nhất định. Trong khởi tạo object, caller có thể phải nhớ một chuỗi như:

1. Tạo object.
2. Gán các trường bắt buộc.
3. Cấu hình dependency.
4. Gọi `initialize()` hoặc `start()`.
5. Sau đó mới được gọi các phương thức nghiệp vụ.

Nếu trình tự này không được thể hiện rõ trong kiểu dữ liệu hoặc hợp đồng, object có thể bị sử dụng quá sớm.

```java
final class Reservation {
    private SeatId seatId;
    private Instant startTime;
    private Instant endTime;
    private boolean initialized;

    Reservation() {}

    void setSeat(SeatId seatId) {
        this.seatId = seatId;
    }

    void setTime(Instant startTime, Instant endTime) {
        this.startTime = startTime;
        this.endTime = endTime;
    }

    void initialize() {
        if (seatId == null || startTime == null || endTime == null) {
            throw new IllegalStateException("Reservation chưa đủ dữ liệu");
        }
        if (!startTime.isBefore(endTime)) {
            throw new IllegalStateException("Khoảng thời gian không hợp lệ");
        }
        initialized = true;
    }

    void confirm() {
        if (!initialized) {
            throw new IllegalStateException("Phải initialize trước");
        }
        // Xác nhận reservation.
    }
}
```

Caller phải biết rằng `confirm()` chỉ được gọi sau `setSeat()`, `setTime()` và `initialize()`. Nếu có một đường code quên `initialize()`, lỗi chỉ xuất hiện lúc chạy. Nếu `Reservation` được truyền sang một module khác trước khi khởi tạo xong, module đó cũng phải hiểu quy trình nội bộ.

```mermaid
flowchart LR
    Create[Tạo Reservation rỗng] --> SetSeat[Gán ghế]
    SetSeat --> SetTime[Gán thời gian]
    SetTime --> Init[initialize]
    Init --> Confirm[confirm]
```

Mỗi bước là một điểm mà caller có thể quên, gọi sai thứ tự hoặc để object lọt ra ngoài quá sớm.

## 2. Constructor bảo đảm trạng thái hợp lệ ngay khi tạo

Nếu một object không có ý nghĩa khi thiếu `seatId`, `startTime` hoặc `endTime`, hãy yêu cầu các giá trị đó ngay trong constructor và xác thực chúng trước khi constructor trả về.

```java
final class Reservation {
    private final SeatId seatId;
    private final Instant startTime;
    private final Instant endTime;

    Reservation(SeatId seatId, Instant startTime, Instant endTime) {
        this.seatId = Objects.requireNonNull(seatId, "seatId");
        this.startTime = Objects.requireNonNull(startTime, "startTime");
        this.endTime = Objects.requireNonNull(endTime, "endTime");

        if (!startTime.isBefore(endTime)) {
            throw new IllegalArgumentException("startTime phải trước endTime");
        }
    }

    void confirm() {
        // Object đã có dữ liệu bắt buộc và khoảng thời gian hợp lệ.
    }
}
```

Sau khi constructor hoàn tất, mọi instance `Reservation` đều có ghế và khoảng thời gian hợp lệ. Caller không cần gọi thêm `initialize()` để làm object trở nên sử dụng được.

Các trường `final` giúp bảo vệ tham chiếu sau khi khởi tạo. Nếu kiểu dữ liệu của các trường cũng bất biến, object dễ chia sẻ và kiểm thử hơn. `final` không tự làm object bất biến nếu nó chứa collection hoặc object con mutable; cần kiểm soát cả các tham chiếu lồng nhau.

Constructor nên kiểm tra các invariant thuộc về object. Nó không nên thực hiện quá nhiều công việc bên ngoài như gọi mạng, ghi dữ liệu hoặc kích hoạt giao dịch. Khởi tạo hợp lệ là bảo đảm trạng thái nội bộ, còn kết nối tới dịch vụ bên ngoài thuộc lifecycle hoặc readiness riêng.

## 3. Đưa quy tắc vào kiểu dữ liệu phù hợp

Một constructor lớn có thể phải lặp lại các kiểm tra như mã không rỗng, số lượng dương hoặc khoảng thời gian hợp lệ. Nếu một giá trị có quy tắc riêng và được dùng ở nhiều nơi, hãy tạo value object để quy tắc nằm cạnh dữ liệu.

```java
record SeatId(String value) {
    SeatId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("SeatId không được để trống");
        }
    }
}

record TimeRange(Instant start, Instant end) {
    TimeRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("Khoảng thời gian không hợp lệ");
        }
    }
}

final class Reservation {
    private final SeatId seatId;
    private final TimeRange period;

    Reservation(SeatId seatId, TimeRange period) {
        this.seatId = Objects.requireNonNull(seatId, "seatId");
        this.period = Objects.requireNonNull(period, "period");
    }
}
```

Khi tạo `SeatId` hoặc `TimeRange` thành công, giá trị đã thỏa quy tắc của chính nó. `Reservation` có thể tập trung vào bất biến của reservation, không cần biết cách kiểm tra chuỗi ghế hoặc thứ tự hai thời điểm.

Kiểu dữ liệu chuyên biệt cũng giúp tránh nhầm lẫn giữa các giá trị cùng kiểu nguyên thủy. Một hàm nhận `String seatId` và `String customerId` có thể bị truyền nhầm thứ tự. Dùng `SeatId` và `CustomerId` giúp chữ ký diễn đạt đúng ý nghĩa và để compiler phát hiện một số lỗi.

## 4. Dùng factory khi việc tạo có nhiều quy tắc hoặc lựa chọn

Constructor phù hợp khi cách tạo tương đối trực tiếp. Nếu việc tạo cần lựa chọn giữa nhiều trường hợp, thực hiện validation phức tạp hoặc trả về lỗi miền rõ ràng, static factory có thể làm API dễ hiểu hơn.

```java
final class Reservation {
    private final SeatId seatId;
    private final TimeRange period;

    private Reservation(SeatId seatId, TimeRange period) {
        this.seatId = seatId;
        this.period = period;
    }

    static Reservation create(SeatId seatId, TimeRange period) {
        Objects.requireNonNull(seatId, "seatId");
        Objects.requireNonNull(period, "period");
        return new Reservation(seatId, period);
    }
}
```

Factory có thể đặt tên theo ý nghĩa nghiệp vụ như `forWalkIn`, `forScheduledVisit` hoặc `fromValidatedRequest`. Khi có nhiều cách tạo, tên factory giúp caller thể hiện ý định và giúp module kiểm soát invariant chung.

Nếu đầu vào đến từ người dùng hoặc API và lỗi cần được trả về như dữ liệu thay vì exception, factory có thể trả về một kiểu kết quả như `Result<Reservation, ValidationError>`. Điều quan trọng là không tạo ra một `Reservation` nửa hợp lệ rồi buộc caller nhớ gọi phương thức sửa chữa.

## 5. Phân biệt dữ liệu bắt buộc và tùy chọn

Không phải trường nào cũng bắt buộc. Thiết kế cần thể hiện sự khác nhau giữa dữ liệu cần có để object tồn tại và dữ liệu có thể thiếu một cách hợp lệ.

| Loại dữ liệu | Cách thể hiện | Ví dụ |
|---|---|---|
| Bắt buộc | Constructor parameter non-null | `Reservation(SeatId, TimeRange)` |
| Tùy chọn có ý nghĩa | `Optional<T>` hoặc kiểu nullable được kiểm soát | Ghi chú đặt chỗ có thể không có |
| Có giá trị mặc định nghiệp vụ | Default được xác định rõ trong factory/config | Ngôn ngữ thông báo mặc định theo hồ sơ |
| Chỉ xuất hiện ở trạng thái sau | Phân biệt kiểu/trạng thái hoặc transition rõ ràng | Mã xác nhận chỉ có sau khi thanh toán được chấp nhận |

Tránh dùng `null` để biểu diễn nhiều ý nghĩa như “chưa nhập”, “không áp dụng”, “đang chờ tải” và “bị lỗi”. Nếu các trạng thái khác nhau có ý nghĩa nghiệp vụ, hãy biểu diễn chúng bằng kiểu dữ liệu hoặc trạng thái tường minh.

Ví dụ, thay vì `String confirmationCode` có thể null, dùng `Optional<ConfirmationCode>` nếu việc chưa có mã là một trạng thái hợp lệ và caller cần xử lý. Nếu object chỉ nên tồn tại sau khi có mã, hãy yêu cầu mã trong constructor và không dùng Optional.

## 6. Không để lộ object trước khi khởi tạo xong

Ngay cả khi constructor có validation, object vẫn có thể bị sử dụng sai nếu `this` bị đưa ra ngoài trước khi constructor hoàn tất. Tránh:

- Đăng ký `this` vào event bus trong constructor.
- Truyền `this` cho thread hoặc callback có thể chạy ngay.
- Gọi phương thức có thể gọi ngược vào object trước khi mọi trường được gán.
- Gọi phương thức override từ constructor khi subclass có thể chưa khởi tạo xong.

Những tình huống này có thể làm code khác quan sát object ở trạng thái một phần. Hãy hoàn tất việc gán trường và thiết lập invariant trước khi công bố tham chiếu. Nếu cần đăng ký callback hoặc bắt đầu xử lý, dùng bước lắp ghép riêng sau khi object đã được tạo hợp lệ, và biểu diễn rõ lifecycle đó.

## 7. Khi quá trình thực sự có nhiều giai đoạn, mô hình hóa trạng thái rõ ràng

Không phải mọi object đều có thể hoàn chỉnh ngay trong một constructor. Một kết nối mạng có thể cần cấu hình, mở kết nối và xác thực; một quy trình thanh toán có thể đi qua `Created`, `Authorized`, `Captured` và `Refunded`.

Trong trường hợp này, đừng dùng một object mutable với nhiều boolean như `initialized`, `connected`, `authenticated` mà không có quy tắc rõ. Hãy biểu diễn lifecycle hoặc state transition một cách tường minh.

Ví dụ, phân biệt cấu hình hợp lệ với kết nối đã sẵn sàng:

```java
record DatabaseConfig(URI endpoint, Duration timeout) {
    DatabaseConfig {
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(timeout);
        if (!endpoint.isAbsolute() || timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("DatabaseConfig không hợp lệ");
        }
    }
}

final class DatabaseClient {
    private final DatabaseConfig config;

    DatabaseClient(DatabaseConfig config) {
        this.config = Objects.requireNonNull(config);
    }

    ConnectedDatabase connect() {
        // Thực hiện I/O có timeout và trả về trạng thái kết nối rõ ràng.
        return openConnection(config);
    }
}
```

`DatabaseClient` có thể được tạo với cấu hình hợp lệ mà chưa kết nối mạng. Phương thức `connect()` thực hiện bước có tác dụng phụ và chỉ trả về `ConnectedDatabase` khi kết nối thành công. Caller không nhầm một client đã cấu hình với một kết nối đang hoạt động.

```mermaid
stateDiagram-v2
    [*] --> Configured: tạo với DatabaseConfig hợp lệ
    Configured --> Connected: connect thành công
    Configured --> Failed: connect thất bại
    Connected --> Closed: close
    Failed --> Configured: thử kết nối lại theo chính sách
    Closed --> [*]
```

Khi có nhiều giai đoạn nghiệp vụ, có thể dùng các kiểu riêng như `DraftOrder`, `ValidatedOrder` và `ConfirmedOrder` để chỉ ra trạng thái nào có thể thực hiện thao tác nào. Không cần tạo kiểu riêng cho mọi trạng thái nhỏ; chỉ nên làm khi nó giúp ngăn việc gọi sai thứ tự và làm hợp đồng dễ hiểu hơn.

## 8. Builder cho object có nhiều trường tùy chọn

Khi constructor có quá nhiều tham số, builder có thể giúp caller đọc và tạo object dễ hơn. Tuy nhiên, builder không nên trở thành lý do để object đích tồn tại ở trạng thái chưa hợp lệ.

```java
final class ReportRequest {
    private final DateRange range;
    private final ReportFormat format;
    private final Optional<CustomerId> customer;

    private ReportRequest(Builder builder) {
        this.range = Objects.requireNonNull(builder.range, "range");
        this.format = Objects.requireNonNull(builder.format, "format");
        this.customer = Optional.ofNullable(builder.customer);
    }

    static Builder builder() {
        return new Builder();
    }

    static final class Builder {
        private DateRange range;
        private ReportFormat format;
        private CustomerId customer;

        Builder range(DateRange range) {
            this.range = range;
            return this;
        }

        Builder format(ReportFormat format) {
            this.format = format;
            return this;
        }

        Builder customer(CustomerId customer) {
            this.customer = customer;
            return this;
        }

        ReportRequest build() {
            return new ReportRequest(this);
        }
    }
}
```

Builder có thể được cấu hình từng bước, nhưng `ReportRequest` chỉ được tạo khi `build()` xác thực các trường bắt buộc. Nếu `build()` thất bại, không có request nửa hợp lệ được trả về.

Đối với trường bắt buộc quan trọng, có thể cung cấp builder khởi đầu yêu cầu tham số hoặc dùng static factory để tránh quên. Với object nhỏ, constructor trực tiếp thường đơn giản hơn builder.

## 9. Constructor validation không thay thế validation tại biên

Dữ liệu từ HTTP request, file, message broker hoặc cơ sở dữ liệu có thể không đáng tin cậy. Cần xác thực và chuyển đổi tại biên trước khi tạo object miền.

Ví dụ, request gửi lên chứa:

```json
{
  "seatId": "A-12",
  "startTime": "2026-12-15T10:00:00Z",
  "endTime": "2026-12-15T09:00:00Z"
}
```

API adapter parse chuỗi thành `SeatId` và `TimeRange`. Khi tạo `TimeRange`, kiểu dữ liệu từ chối khoảng thời gian có điểm kết thúc trước điểm bắt đầu. Domain object chỉ nhận kiểu đã biểu diễn giá trị hợp lệ.

Có thể có nhiều lớp validation với mục đích khác nhau:

- **Validation giao thức:** JSON có đúng cấu trúc, trường có đúng kiểu và format không?
- **Validation miền:** giá trị có ý nghĩa hợp lệ trong nghiệp vụ không?
- **Validation trạng thái:** thao tác có hợp lệ với trạng thái hiện tại không?
- **Authorization:** caller có quyền thực hiện thao tác không?

Không nên coi việc constructor thành công là bằng chứng caller có quyền thực hiện hành động. Quyền truy cập phải được kiểm tra tại ranh giới bảo mật hoặc use case phù hợp.

## 10. Khởi tạo hợp lệ và dependency injection

Constructor injection giúp object nhận đủ collaborator bắt buộc ngay khi được tạo:

```java
final class ConfirmReservation {
    private final ReservationRepository reservations;
    private final Clock clock;

    ConfirmReservation(ReservationRepository reservations, Clock clock) {
        this.reservations = Objects.requireNonNull(reservations);
        this.clock = Objects.requireNonNull(clock);
    }
}
```

Object không tự tìm repository qua service locator và không tồn tại ở trạng thái thiếu collaborator. Composition root chọn implementation và cung cấp các phụ thuộc.

Tuy nhiên, không nên gọi repository, mở kết nối hoặc gọi API bên ngoài trong constructor chỉ để kiểm tra dependency có đang hoạt động. Constructor nên xác thực tham chiếu và invariant cục bộ. Khả năng sẵn sàng của hạ tầng thuộc health check, readiness probe hoặc một bước khởi động có chủ đích với timeout và chính sách lỗi rõ ràng.

Phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Object được khởi tạo hợp lệ | Các trường bắt buộc và invariant cục bộ đã đúng |
| Dependency được lắp ghép | Implementation phù hợp đã được cung cấp qua composition root/DI |
| Hệ thống sẵn sàng | Tài nguyên hoặc dịch vụ bên ngoài hiện có thể phục vụ request |

Một object có thể được khởi tạo và lắp ghép đúng dù hệ thống bên ngoài tạm thời mất kết nối. Không nên gộp các trạng thái này vào một boolean `initialized` duy nhất.

## 11. Tránh trạng thái không hợp lệ do setter và nullable field

Các dấu hiệu cần rà soát:

- Constructor không tham số tạo object rỗng rồi yêu cầu caller gọi nhiều setter.
- Trường bắt buộc có thể null trong phần lớn vòng đời object.
- Phương thức nghiệp vụ phải kiểm tra `initialized` hoặc nhiều cờ trạng thái trước khi chạy.
- Nhiều caller phải nhớ cùng một trình tự khởi tạo.
- Object được truyền sang module khác trước khi gọi xong `initialize()`.
- Một trường có nhiều ý nghĩa khi null, chẳng hạn chưa có, không áp dụng hoặc chưa tải.
- Constructor chỉ gán dữ liệu mà không kiểm tra invariant, khiến lỗi xuất hiện ở thao tác sau.

Không phải setter nào cũng sai. Setter có thể hợp lý cho cấu hình thực sự thay đổi theo thời gian hoặc cho một aggregate có hành vi cập nhật trạng thái. Vấn đề là dùng setter để hoàn thành những dữ liệu bắt buộc mà object cần có ngay từ lúc tồn tại.

## 12. Kiểm thử trạng thái hợp lệ khi tạo object

Kiểm thử nên xác minh cả trường hợp tạo thành công và trường hợp đầu vào vi phạm invariant.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Constructor test | Dữ liệu bắt buộc không thể thiếu | `Reservation(null, period)` bị từ chối |
| Value object test | Giá trị sai bị từ chối tại nơi tạo kiểu | `TimeRange(start >= end)` không được tạo |
| Factory test | Mỗi cách tạo chỉ trả về object hợp lệ | `Reservation.create(...)` trả lỗi validation rõ ràng |
| Builder test | `build()` xác thực trường bắt buộc | Thiếu `range` hoặc `format` thì không tạo request |
| State transition test | Chỉ chuyển trạng thái theo quy tắc | Không thể xác nhận reservation đã hủy |
| Composition test | Các dependency bắt buộc được lắp ghép | Application context khởi tạo với binding hợp lệ |

Ví dụ:

```java
@Test
void rejectsInvalidTimeRange() {
    Instant start = Instant.parse("2026-12-15T10:00:00Z");
    Instant end = Instant.parse("2026-12-15T09:00:00Z");

    assertThrows(
        IllegalArgumentException.class,
        () -> new TimeRange(start, end)
    );
}

@Test
void createsReservationWithValidRequiredData() {
    Reservation reservation = new Reservation(
        new SeatId("A-12"),
        new TimeRange(
            Instant.parse("2026-12-15T10:00:00Z"),
            Instant.parse("2026-12-15T11:00:00Z")
        )
    );

    assertNotNull(reservation);
}
```

Không cần kiểm thử từng getter đơn giản. Tập trung vào invariant, dữ liệu biên, các factory/builder công khai và những trình tự trạng thái mà caller được phép thực hiện.

## 13. Quy trình đưa trạng thái hợp lệ vào kiểu dữ liệu

Khi thiết kế một object mới hoặc refactor object đang dùng nhiều setter, hãy thực hiện theo các bước:

1. **Liệt kê invariant.** Điều gì phải luôn đúng để object có ý nghĩa?
2. **Phân loại dữ liệu.** Trường nào bắt buộc, tùy chọn, có mặc định hoặc chỉ xuất hiện ở trạng thái sau?
3. **Chọn kiểu biểu diễn.** Dùng value object cho giá trị có quy tắc riêng; tránh primitive/string không phân biệt khi có nguy cơ truyền nhầm.
4. **Thiết kế constructor/factory.** Nhận đủ dữ liệu bắt buộc và từ chối đầu vào không hợp lệ trước khi object được công bố.
5. **Bảo vệ trạng thái sau tạo.** Dùng trường `final`, dữ liệu bất biến hoặc phương thức thay đổi có kiểm soát.
6. **Mô hình hóa lifecycle nếu cần.** Dùng state transition hoặc kiểu riêng cho các giai đoạn thật sự khác nhau; không dùng chuỗi setter ngầm.
7. **Tách I/O khỏi construction.** Kiểm tra cấu hình cục bộ khi tạo; kiểm tra readiness bằng cơ chế vận hành riêng.
8. **Kiểm thử invariant và thứ tự.** Xác minh không thể tạo object nửa hợp lệ hoặc gọi hành vi trước bước bắt buộc.

Nếu object cần một quy trình khởi tạo dài vì phải phối hợp nhiều dịch vụ, hãy xem xét factory hoặc application service điều phối quy trình. Object miền được tạo khi dữ liệu miền đã hợp lệ; các bước hạ tầng có lifecycle riêng và được biểu diễn rõ.

## Ghi nhớ

Object nên được tạo ở trạng thái hợp lệ để caller không phải nhớ chuỗi setter hoặc `initialize()` theo đúng thứ tự. Đưa dữ liệu bắt buộc và invariant vào constructor, factory hoặc value object; phân biệt rõ dữ liệu tùy chọn và trạng thái chỉ xuất hiện sau này. Nếu quá trình thực sự có nhiều giai đoạn, mô hình hóa state transition thay vì để một object mutable với các cờ ngầm. Constructor xác thực trạng thái cục bộ nhưng không nên thực hiện I/O mạng; composition root lắp ghép dependency và health/readiness check xác minh khả năng phục vụ bên ngoài. Kiểm thử các điều kiện tạo và chuyển trạng thái giúp giảm temporal coupling, bảo vệ hợp đồng và làm object an toàn hơn khi được chia sẻ giữa các module.
