# Giữ lớp trung gian khi cần ổn định giao diện hoặc áp dụng chính sách chung

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **Middle Man (lớp trung gian)** là một code smell *cần điều tra*, không phải một kiểu lớp luôn phải loại bỏ.
- Phân biệt một lớp **chỉ chuyển tiếp lời gọi mà không thêm giá trị** với một **Facade, Adapter, Anti-Corruption Layer, Proxy hoặc cổng ứng dụng** đang bảo vệ một ranh giới có ý nghĩa.
- Đánh giá hai lý do quan trọng để **giữ lớp trung gian**: (1) ổn định giao diện và hợp đồng cho caller; (2) thực thi **chính sách chung** cho nhiều đường truy cập.
- Xác định chính sách phải đặt ở đâu để tránh **bypass**, kiểm tra lặp, phụ thuộc sai tầng và hành vi khác nhau giữa các consumer.
- Viết ví dụ Java 17/JUnit 5 kiểm chứng hợp đồng đầu vào, trường hợp hợp lệ/sai, phí tính toán và sự độc lập giữa API ổn định với engine thay đổi.
- Thu thập bằng chứng từ **mã nguồn, test, lịch sử thay đổi, public API và chỉ số**; chọn **Remove Middle Man, Inline Method, Hide Delegate, Extract Class hoặc giữ lớp trung gian** phù hợp, thay vì xóa máy móc.

## 1. Middle Man là gì và vì sao có thể gây rắc rối?

Một lớp có thể được gọi là **Middle Man** khi phần lớn công việc của nó là nhận lời gọi rồi chuyển tiếp nguyên vẹn sang một đối tượng khác.

Ví dụ:

```java
final class CustomerForwarder {
    private final CustomerService service;

    CustomerForwarder(CustomerService service) {
        this.service = service;
    }

    Customer findById(String id) {
        return service.findById(id);
    }

    void updateName(String id, String name) {
        service.updateName(id, name);
    }

    void deleteById(String id) {
        service.deleteById(id);
    }
}
```

Nếu `CustomerForwarder` không cung cấp hợp đồng ổn định, không bảo vệ dữ liệu, không che giấu hệ thống khác, không kiểm soát quyền truy cập và không làm rõ trách nhiệm, người đọc phải đi qua một lớp nữa để tìm nơi thực hiện hành vi. Mỗi lần `CustomerService` thêm phương thức, nhóm lại phải thêm một wrapper tương ứng.

Đó là lý do **Middle Man** có thể là code smell: lớp có thêm chi phí điều hướng và bảo trì nhưng **chưa thấy giá trị riêng**.

Tuy nhiên, từ “trung gian” không đủ để kết luận lớp thừa. Trong nhiều hệ thống, chính lớp đứng giữa tạo ra **hợp đồng ổn định** hoặc **điểm thực thi chính sách thống nhất**.

Ví dụ, một lớp chỉ có vài dòng nhưng là nơi duy nhất chuyển mã lỗi của SDK bên ngoài thành lỗi nghiệp vụ ổn định có thể có giá trị lớn hơn số dòng của nó.

> **Câu hỏi cốt lõi của bài:** Nếu bỏ lớp này và cho caller gọi trực tiếp dependency bên dưới, **hợp đồng, quyền truy cập, tính nhất quán hoặc khả năng thay đổi nào sẽ bị ảnh hưởng?**

Câu trả lời phải dựa trên hệ thống đang dùng và yêu cầu đã có, không dựa riêng trên số method chuyển tiếp.

## 2. Hai lý do mạnh để giữ lớp trung gian

### 2.1. Ổn định giao diện (*stable interface*)

Một giao diện ổn định cho phép caller phụ thuộc vào **khái niệm và hành vi đã công bố**, trong khi cách thực hiện ở bên dưới có thể thay đổi.

Một lớp trung gian có thể che các thay đổi như:

- Đổi thư viện, SDK hoặc nhà cung cấp dịch vụ.
- Chuyển một thuật toán nguyên khối sang nhiều policy nhỏ.
- Đổi cách lưu trữ hoặc cấu trúc dữ liệu nội bộ.
- Chuyển từ một module nội bộ sang một service qua mạng.
- Đổi tên, tham số và cấu trúc kiểu dữ liệu **nội bộ**.
- Di chuyển logic giữa các lớp mà không buộc toàn bộ caller biết về sự dịch chuyển.

Lớp trung gian cần bảo vệ **hợp đồng được thực sự cam kết**. Không nên tạo một interface chỉ vì “có thể đổi implementation sau này” mà chưa có consumer, boundary hoặc nhu cầu kiểm thử nào.

### 2.2. Áp dụng chính sách chung (*shared policy enforcement*)

Một nơi trung gian có thể thực thi những quy tắc **phải giống nhau** cho nhiều đường vào, chẳng hạn:

- Chuẩn hóa và kiểm tra đầu vào của một API.
- Chuyển đổi mã hoặc kiểu dữ liệu ngoài thành kiểu domain hợp lệ.
- Kiểm tra quyền ở **ranh giới được bảo vệ**.
- Ánh xạ lỗi kỹ thuật sang lỗi hợp đồng API.
- Ghi audit sự kiện quan trọng theo quy định.
- Áp dụng rate limit, quota hoặc chính sách truy cập cho một nhóm consumer.
- Chọn phiên bản cấu hình hoặc chính sách nhất quán tại điểm bắt đầu use case.

Những tác vụ này không nên được rải ra mỗi controller, job và adapter nếu chúng thật sự là **cùng một quy tắc**.

Tuy nhiên, không phải mọi chính sách đều thuộc facade. **Bất biến domain** phải được bảo vệ tại owner của domain; **transaction** phải nằm ở ranh giới transaction phù hợp; **security** không được chỉ dựa vào một wrapper mà những đường khác có thể bỏ qua.

Giữ một lớp trung gian chỉ có ý nghĩa khi ta biết **chính sách nào, áp dụng cho những caller nào, có thể bị vượt qua không và test nào bảo vệ nó**.

## 3. Phân biệt chuyển tiếp vô nghĩa với một boundary có giá trị

| Dấu hiệu | Trung gian đáng xem xét loại bỏ | Trung gian có lý do giữ |
| --- | --- | --- |
| Chuyển tiếp một lời gọi | Không có thay đổi trách nhiệm, tên, hợp đồng | Bảo vệ API đã công bố hoặc một boundary quan trọng |
| Tham số | Lặp nguyên mọi tham số nội bộ và mọi lần API đổi | Cung cấp dữ liệu đầu vào ổn định, chuyển sang kiểu nội bộ có nghĩa |
| Lỗi | Trả nguyên lỗi chi tiết của dependency một cách vô tình | Chuyển lỗi theo hợp đồng đã xác nhận |
| Chính sách | Chỉ gọi tiếp, không có owner hay kiểm tra nào | Một nơi thống nhất áp dụng quy tắc cho các đường vào tương ứng |
| Phụ thuộc | Caller vẫn biết và gọi trực tiếp implementation ở dưới | Caller thực sự phụ thuộc boundary, implementation được che giấu |
| Thay đổi | Đổi method tầng dưới phải sửa wrapper và mọi caller | Có thể đổi tầng dưới mà caller không thay |
| Test | Chủ yếu xác nhận “gọi đúng method kia” một cách lặp | Có contract test, boundary test, policy test mang ý nghĩa |
| Vòng đời | Không giữ bất biến, scope hay ranh giới cần thiết | Có trách nhiệm về scope, version, công bố API hoặc bảo vệ quyền |
| Giá trị nghiệp vụ | Không mô tả được điều gì mất khi xóa | Có consumer/hợp đồng/quy tắc cụ thể sẽ bị ảnh hưởng khi xóa |

Một lớp **ít LOC** không đồng nghĩa thừa; một lớp **nhiều LOC** cũng không tự động có giá trị. Hãy xác định trách nhiệm và kiểm chứng tác động khi bỏ nó.

## 4. Tình huống xuyên suốt: giao diện báo giá vận chuyển cần được giữ ổn định

Giả sử một hệ thống thương mại đang cung cấp API báo giá vận chuyển cho hai consumer nội bộ hoặc tích hợp:

- Một endpoint HTTP báo giá.
- Một chương trình batch xử lý dữ liệu từ phiên bản cũ.

Cả hai đã phụ thuộc vào cùng một hợp đồng logic:

```java
public interface ShippingQuoteApi {
    long quoteShippingVnd(
        String deliveryModeCode,
        long eligibleSubtotalVnd
    );
}
```

Trong ví dụ này, hợp đồng hỗ trợ:

- `deliveryModeCode` là **"STANDARD"** hoặc **"EXPRESS"**, phân biệt chữ hoa và chữ thường.
- `eligibleSubtotalVnd` là số nguyên VND không âm.
- Kênh **báo giá công khai** chỉ hỗ trợ giá trị đầu vào **không vượt 20.000.000đ**.
- STANDARD: miễn phí khi tổng đủ điều kiện **từ 500.000đ**, nếu thấp hơn trả **30.000đ**.
- EXPRESS: phí cố định **60.000đ**, không có ngưỡng miễn phí.
- Dữ liệu không hợp lệ hoặc chưa hỗ trợ bị từ chối bằng `IllegalArgumentException` ở ranh giới Java minh họa.
- Hai consumer phải nhận **cùng kết quả và quy tắc xác thực** với cùng dữ liệu.

Đây là **giả định nghiệp vụ dành riêng cho bài học**, không phải chính sách mặc định của mọi hệ thống vận chuyển. Ở hệ thống thật, cần xác nhận thời điểm chốt phí, giá trị trước/sau khuyến mãi, thuế, định dạng API, mã lỗi và dữ liệu lịch sử.

### Vì sao hợp đồng này quan trọng?

Phần xử lý nội bộ có thể được cải thiện: từ một phương thức nhận `String` sang một engine nhận `DeliveryMode` có kiểu và `ShippingQuoteCommand` bất biến.

**Caller vẫn có thể tiếp tục dùng `ShippingQuoteApi.quoteShippingVnd(String, long)`**, miễn là hành vi đầu vào/đầu ra được cam kết còn đúng và đường truy cập đã được giữ.

Nếu cho từng consumer gọi thẳng engine sau refactor, mọi consumer phải biết cách parse mã mode, tạo command và áp dụng giới hạn công khai. Một số consumer có thể **bỏ sót bước kiểm tra** hoặc hiểu mã lạ thành STANDARD.

Đây chính là một lý do cụ thể để **giữ một lớp trung gian có trách nhiệm**.

## 5. Trước: một lớp gần như chỉ chuyển tiếp

Giả sử implementation cũ:

```java
final class LegacyShippingQuoteFacade implements ShippingQuoteApi {
    private final LegacyShippingCalculator calculator;

    LegacyShippingQuoteFacade(LegacyShippingCalculator calculator) {
        this.calculator = calculator;
    }

    @Override
    public long quoteShippingVnd(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        return calculator.calculate(
            deliveryModeCode, eligibleSubtotalVnd
        );
    }
}
```

Lớp này chỉ làm một việc chuyển tiếp. Nếu nó **không phải boundary có consumer**, nghi vấn Middle Man khá rõ.

Nhưng trong tình huống đã giả định, `ShippingQuoteApi` là **giao diện mà các caller đã dùng**. Việc xóa toàn bộ lớp trung gian và cho caller dùng trực tiếp `LegacyShippingCalculator` có thể buộc tất cả caller phụ thuộc implementation cũ.

Thay vì quyết định ngay “xóa wrapper”, ta nên kiểm tra:

1. `ShippingQuoteApi` có là hợp đồng được duy trì thực sự hay không?
2. Caller có dùng concrete class và constructor, hay chỉ dùng interface qua DI?
3. Engine mới có chữ ký và mô hình lỗi khác không?
4. Quy tắc xác thực nào phải giống nhau giữa các đường vào?
5. Có caller nào gọi thẳng engine để đi vòng qua facade không?
6. Thời điểm hiệu lực của biểu phí và giới hạn công khai được quản lý ở đâu?

Nếu có bằng chứng về các trách nhiệm ấy, ta có thể **giữ vai trò trung gian nhưng thay thiết kế nội bộ cho rõ nghĩa**, thay vì sao chép nguyên mọi method của calculator.

## 6. Sau: tách kiểu dữ liệu và hành vi tính phí khỏi giao diện công khai

Một cấu trúc có thể bao gồm:

- **ShippingQuoteApi:** hợp đồng nhận dữ liệu công khai đã tồn tại.
- **ShippingQuoteFacade:** bộ chuyển đổi và áp dụng chính sách của kênh public quote.
- **PublicQuotePolicy:** xác thực riêng cho kênh báo giá công khai.
- **ShippingQuoteCommand:** input có kiểu, bảo vệ bất biến cơ bản.
- **ShippingFeeEngine:** thực hiện phép tính theo biểu phí.
- **ShippingRates:** một nhóm thông số cùng phiên bản và ngữ nghĩa.

Các ví dụ Java 17 dưới đây là **các khai báo thay thế trong các file tương ứng cùng package**, không phải nhiều `public class` cùng một file. Ký hiệu `ShippingQuoteApi` đã định nghĩa ở mục 4.

### 6.1. Kiểu phương thức giao hàng và phân tích mã bên ngoài

```java
enum DeliveryMode {
    STANDARD,
    EXPRESS;

    static DeliveryMode fromExternalCode(String rawCode) {
        if (rawCode == null) {
            throw new IllegalArgumentException(
                "Missing delivery mode"
            );
        }

        return switch (rawCode) {
            case "STANDARD" -> STANDARD;
            case "EXPRESS" -> EXPRESS;
            default -> throw new IllegalArgumentException(
                "Unsupported delivery mode: " + rawCode
            );
        };
    }
}
```

Trong ví dụ, parser **không tự trim hay đổi hoa/thường**, nhằm giữ giả định hợp đồng chỉ chấp nhận mã chính xác. Nếu API đã được công bố cho phép `" express "`, hành vi này phải được giữ; đổi cách parse là **thay đổi hợp đồng**, không phải refactoring thuần túy.

Không chuyển mã không nhận diện được thành `STANDARD` chỉ để lời gọi thành công; một giá trị sai không tự đồng nghĩa với lựa chọn mặc định hợp lệ.

### 6.2. Input có kiểu và bất biến chung

```java
record ShippingQuoteCommand(
    DeliveryMode mode,
    long eligibleSubtotalVnd
) {
    ShippingQuoteCommand {
        if (mode == null) {
            throw new IllegalArgumentException(
                "Missing delivery mode"
            );
        }

        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative eligible subtotal"
            );
        }
    }
}
```

Đây là bất biến **phổ quát cho một input tính phí** trong mô hình bài học: không có mode và tổng tiền âm đều không hợp lệ, bất kể caller là API công khai hay một luồng tính phí nội bộ.

Nếu một quy tắc phải đúng **ở tất cả các đường thực thi**, việc chỉ kiểm tra ở facade là chưa đủ; các kiểu domain, entity hoặc engine cũng phải bảo vệ những bất biến cốt lõi.

### 6.3. Biểu phí dưới dạng value object

```java
record ShippingRates(
    long freeStandardFromVnd,
    long standardFeeVnd,
    long expressFeeVnd
) {
    ShippingRates {
        if (freeStandardFromVnd < 0L
                || standardFeeVnd < 0L
                || expressFeeVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative rate configuration"
            );
        }
    }
}
```

Ba giá trị này có thể được nạp từ cấu hình khi khởi động. Trong ví dụ, chúng được coi là **cùng một phiên bản biểu phí bất biến trong vòng đời engine**.

Không nên để policy đọc riêng từng field `static volatile` mỗi lần tính mà không xác định yêu cầu nhất quán. Nếu có hot reload, cần thêm **snapshot/version/owner** theo nhu cầu thật.

### 6.4. Engine nội bộ chỉ cần input đã có kiểu

```java
import java.util.Objects;

final class ShippingFeeEngine {
    private final ShippingRates rates;

    ShippingFeeEngine(ShippingRates rates) {
        this.rates = Objects.requireNonNull(rates, "rates");
    }

    long calculate(ShippingQuoteCommand command) {
        Objects.requireNonNull(command, "command");

        return switch (command.mode()) {
            case STANDARD ->
                command.eligibleSubtotalVnd()
                    >= rates.freeStandardFromVnd()
                    ? 0L
                    : rates.standardFeeVnd();

            case EXPRESS -> rates.expressFeeVnd();
        };
    }
}
```

Engine không cần biết:

- Mã từ API được viết bằng chữ hoa hay có khoảng trắng không.
- Kênh công khai giới hạn giá trị báo giá bao nhiêu.
- REST sẽ dùng HTTP status nào cho input lỗi.
- Batch consumer cũ lấy dữ liệu từ file hay từ queue.
- Chính sách vận chuyển được lưu trong tệp cấu hình nào.

Các trách nhiệm ấy thuộc **ranh giới thích hợp**. Engine tập trung vào **quy tắc phí**.

### 6.5. Chính sách chung của kênh báo giá công khai

```java
final class PublicQuotePolicy {
    private final long maxEligibleSubtotalVnd;

    PublicQuotePolicy(long maxEligibleSubtotalVnd) {
        if (maxEligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Invalid public quote limit"
            );
        }
        this.maxEligibleSubtotalVnd = maxEligibleSubtotalVnd;
    }

    ShippingQuoteCommand validate(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        if (eligibleSubtotalVnd < 0L
                || eligibleSubtotalVnd > maxEligibleSubtotalVnd) {
            throw new IllegalArgumentException(
                "Subtotal outside public quote range"
            );
        }

        DeliveryMode mode =
            DeliveryMode.fromExternalCode(deliveryModeCode);

        return new ShippingQuoteCommand(
            mode,
            eligibleSubtotalVnd
        );
    }
}
```

**Phạm vi của chính sách phải được gọi tên đúng:** giới hạn 20 triệu VND ở đây là **hợp đồng của kênh báo giá công khai**, không phải bất biến phổ quát rằng mọi lần tính phí trong hệ thống đều phải có tổng nhỏ hơn 20 triệu.

Nếu một job nội bộ có hợp đồng tính phí cho lô lớn hơn, nó có thể dùng engine với `ShippingQuoteCommand` hợp lệ mà không đi qua `PublicQuotePolicy`. Nếu giới hạn này là **quy tắc an toàn bắt buộc cho tất cả kênh**, cần đặt nó ở owner có thể bảo vệ mọi đường thực thi; không được dựa riêng vào facade.

### 6.6. Facade giữ giao diện và áp dụng chính sách trước khi gọi engine

```java
import java.util.Objects;

final class ShippingQuoteFacade implements ShippingQuoteApi {
    private final PublicQuotePolicy publicPolicy;
    private final ShippingFeeEngine engine;

    ShippingQuoteFacade(
            PublicQuotePolicy publicPolicy,
            ShippingFeeEngine engine
    ) {
        this.publicPolicy =
            Objects.requireNonNull(publicPolicy, "publicPolicy");
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public long quoteShippingVnd(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        ShippingQuoteCommand command =
            publicPolicy.validate(
                deliveryModeCode, eligibleSubtotalVnd
            );

        return engine.calculate(command);
    }
}
```

Phương thức public được giữ:

```java
long quoteShippingVnd(String deliveryModeCode, long eligibleSubtotalVnd)
```

Nhưng engine bên dưới đã đổi sang:

```java
long calculate(ShippingQuoteCommand command)
```

**Đây là giá trị của lớp trung gian: caller không buộc phải phụ thuộc `DeliveryMode`, `ShippingQuoteCommand` hoặc `ShippingRates` chỉ vì ta cải tiến triển khai nội bộ.**

Facade không phải sở hữu toàn bộ logic nghiệp vụ. Nó giữ **một trách nhiệm ranh giới**: hiểu hợp đồng đầu vào công khai, áp dụng chính sách chung phù hợp kênh, rồi chuyển sang engine có kiểu.

## 7. Lắp ráp và cách các consumer sử dụng cùng một boundary

Trong ví dụ, giả sử facade được ứng dụng lắp ráp tại **composition root** và cung cấp cho các consumer thông qua `ShippingQuoteApi`.

```java
ShippingRates rates = new ShippingRates(
    500_000L,   // Ngưỡng miễn phí STANDARD.
    30_000L,    // Phí STANDARD dưới ngưỡng.
    60_000L     // Phí EXPRESS.
);

ShippingQuoteApi api = new ShippingQuoteFacade(
    new PublicQuotePolicy(20_000_000L),
    new ShippingFeeEngine(rates)
);

long standardFee = api.quoteShippingVnd(
    "STANDARD", 499_999L
); // 30_000 VND

long expressFee = api.quoteShippingVnd(
    "EXPRESS", 800_000L
); // 60_000 VND
```

Hai điểm vào có thể chỉ phụ thuộc vào interface:

```java
final class QuoteEndpointHandler {
    private final ShippingQuoteApi api;

    QuoteEndpointHandler(ShippingQuoteApi api) {
        this.api = api;
    }

    long handle(String mode, long subtotalVnd) {
        return api.quoteShippingVnd(mode, subtotalVnd);
    }
}

final class LegacyBatchQuoteHandler {
    private final ShippingQuoteApi api;

    LegacyBatchQuoteHandler(ShippingQuoteApi api) {
        this.api = api;
    }

    long quoteRow(String modeCode, long subtotalVnd) {
        return api.quoteShippingVnd(modeCode, subtotalVnd);
    }
}
```

Hai handler ở đây đều ngắn, nhưng **chúng đại diện hai boundary khác nhau**, chẳng hạn REST và batch, chứ không nhất thiết là hai lớp phải tồn tại trong mọi ứng dụng. Tầng HTTP thực còn phải ánh xạ lỗi Java sang response phù hợp; tầng batch có thể cần ghi kết quả lỗi theo từng dòng.

**Chính sách chung** nằm tại `ShippingQuoteApi` implementation. Nếu endpoint hoặc batch có thêm quy tắc riêng, hãy đặt ở đúng boundary, không nhồi mọi quy tắc vào facade.

### Một sơ đồ phụ thuộc

```mermaid
flowchart TD
    A["HTTP quote handler"] -->|"gọi hợp đồng ổn định"| I["ShippingQuoteApi"]
    B["Legacy batch handler"] -->|"gọi hợp đồng ổn định"| I
    I --> F["ShippingQuoteFacade"]
    F --> P["PublicQuotePolicy: xác thực kênh công khai"]
    P --> V["ShippingQuoteCommand: input có kiểu"]
    F --> E["ShippingFeeEngine"]
    V --> E
    E --> R["ShippingRates: snapshot bất biến"]
```

Nếu bỏ facade và để cả HTTP lẫn batch gọi trực tiếp engine, hai đường vào có thể phải tự parse mode và kiểm tra ngưỡng, làm tăng nguy cơ **quy tắc giống nhau bị cài đặt khác nhau**.

## 8. Kiểm chứng giao diện ổn định bằng contract test

Một **contract test** quan tâm tới điều mà consumer được quyền kỳ vọng, không quan tâm có bao nhiêu lớp ở bên dưới.

### 8.1. Bảng hành vi cần giữ

| Đầu vào public | Kết quả/ứng xử mong đợi | Lý do |
| --- | --- | --- |
| STANDARD, 0đ | 30.000đ | Biên hợp lệ nhỏ nhất |
| STANDARD, 499.999đ | 30.000đ | Sát dưới ngưỡng |
| STANDARD, 500.000đ | 0đ | Đúng ngưỡng |
| STANDARD, 500.001đ | 0đ | Sát trên ngưỡng |
| EXPRESS, 100.000đ | 60.000đ | Không áp dụng ngưỡng STANDARD |
| EXPRESS, 800.000đ | 60.000đ | Không tự miễn phí EXPRESS |
| STANDARD, 20.000.000đ | 0đ | Đúng giới hạn public |
| STANDARD, 20.000.001đ | Từ chối | Vượt giới hạn public |
| STANDARD, -1đ | Từ chối | Dữ liệu số không hợp lệ |
| null, 100.000đ | Từ chối | Thiếu mã phương thức |
| "DRONE", 100.000đ | Từ chối | Mã chưa hỗ trợ |
| "express", 100.000đ | Từ chối theo hợp đồng minh họa | Mã phân biệt hoa/thường |

Không chỉ test những trường hợp “happy path”. Một facade có nhiệm vụ bảo vệ giao diện cần làm rõ **default, dữ liệu sai và chính sách lỗi**.

### 8.2. JUnit 5: hợp đồng đầu ra và biên

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingQuoteApiContractTest {
    private final ShippingQuoteApi api =
        new ShippingQuoteFacade(
            new PublicQuotePolicy(20_000_000L),
            new ShippingFeeEngine(
                new ShippingRates(
                    500_000L, 30_000L, 60_000L
                )
            )
        );

    @Test
    void standardPreservesFreeShippingBoundary() {
        assertEquals(
            30_000L,
            api.quoteShippingVnd("STANDARD", 499_999L)
        );
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 500_000L)
        );
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 500_001L)
        );
    }

    @Test
    void expressUsesItsOwnRate() {
        assertEquals(
            60_000L,
            api.quoteShippingVnd("EXPRESS", 100_000L)
        );
        assertEquals(
            60_000L,
            api.quoteShippingVnd("EXPRESS", 800_000L)
        );
    }

    @Test
    void publicLimitIsInclusiveAndEnforced() {
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 20_000_000L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "STANDARD", 20_000_001L
            )
        );
    }

    @Test
    void invalidInputsDoNotFallBackToStandard() {
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(null, 100_000L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "DRONE", 100_000L
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "express", 100_000L
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "STANDARD", -1L
            )
        );
    }
}
```

Các test này chứng minh **hợp đồng minh họa trên các trường hợp được chọn**. Chúng không kiểm tra HTTP status, JSON schema, logic thanh toán hoặc toàn bộ cấu hình môi trường.

Nếu ứng dụng thật có contract ngoài, phải kiểm tra cả **wire format, headers, mã lỗi, version, hành vi khi timeout và cách consumer giải mã kết quả**.

### 8.3. Kiểm chứng hai đường vào không tự thực hiện chính sách khác nhau

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class MultipleEntryPointsTest {
    private final ShippingQuoteApi api =
        new ShippingQuoteFacade(
            new PublicQuotePolicy(20_000_000L),
            new ShippingFeeEngine(
                new ShippingRates(
                    500_000L, 30_000L, 60_000L
                )
            )
        );

    @Test
    void httpAndBatchUseSamePricingRule() {
        QuoteEndpointHandler endpoint =
            new QuoteEndpointHandler(api);

        LegacyBatchQuoteHandler batch =
            new LegacyBatchQuoteHandler(api);

        assertEquals(
            endpoint.handle("STANDARD", 400_000L),
            batch.quoteRow("STANDARD", 400_000L)
        );
        assertEquals(
            30_000L,
            batch.quoteRow("STANDARD", 400_000L)
        );
    }

    @Test
    void bothPathsRejectUnsupportedMode() {
        QuoteEndpointHandler endpoint =
            new QuoteEndpointHandler(api);

        LegacyBatchQuoteHandler batch =
            new LegacyBatchQuoteHandler(api);

        assertThrows(
            IllegalArgumentException.class,
            () -> endpoint.handle("UNKNOWN", 400_000L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> batch.quoteRow("UNKNOWN", 400_000L)
        );
    }
}
```

Đây là test ở tầng Java minh họa. Một hệ thống thật còn phải test rằng **wiring/DI của cả hai adapter thực sự dùng cùng boundary**, không chỉ do test thủ công truyền cùng instance.

### 8.4. Phân biệt public policy với bất biến nội tại

Một consumer nội bộ được phép tính lô lớn hơn giới hạn báo giá công khai có thể gọi engine trực tiếp theo một hợp đồng khác:

```java
ShippingFeeEngine engine = new ShippingFeeEngine(
    new ShippingRates(500_000L, 30_000L, 60_000L)
);

long internalFee = engine.calculate(
    new ShippingQuoteCommand(
        DeliveryMode.EXPRESS,
        25_000_000L
    )
);
// internalFee == 60_000L theo quy tắc minh họa.
```

Đây **không phải lỗi bypass**, nếu giới hạn 20 triệu chỉ áp dụng cho kênh công khai và engine đã bảo vệ những bất biến cần thiết của phép tính.

Ngược lại, nếu đó là giới hạn **an toàn tài chính bắt buộc cho mọi lần tính**, đường gọi này chứng minh **chính sách đã được đặt sai ranh giới** và cần sửa.

**Câu hỏi cần kiểm chứng:** chính sách mang tính *cục bộ của kênh* hay *phổ quát cho domain*?

## 9. “Ổn định giao diện” gồm những gì?

Giữ nguyên một tên method là chưa đủ. Một API có nhiều khía cạnh hợp đồng.

| Khía cạnh | Ví dụ cần bảo vệ |
| --- | --- |
| **Tên và chữ ký** | `quoteShippingVnd(String, long)` còn dùng được |
| **Kiểu và đơn vị** | Input/output là VND, không tự đổi sang tiền có dấu thập phân |
| **Ngữ nghĩa** | Ngưỡng 500.000đ chỉ áp dụng STANDARD |
| **Validation** | Null, mã lạ, số âm, giới hạn public theo chính sách |
| **Lỗi** | Loại lỗi, mã lỗi, thời điểm phát hiện, retryability |
| **Thứ tự đánh giá** | Kiểm tra trước khi gọi engine hoặc dịch vụ có side effect |
| **Tương thích triển khai** | Constructor, binary ABI, method visibility nếu API Java public |
| **Tương thích wire** | JSON field, enum code, HTTP status, schema và version |
| **Thời gian hiệu lực** | Biểu phí nào được dùng lúc báo giá/chốt đơn |
| **Tác dụng phụ** | Logging, audit, rate limit, cache, transaction |
| **Phân quyền** | Ai được gọi, ai được tính và người dùng nhìn thấy dữ liệu nào |

Nếu trước refactor API cho phép chữ thường nhưng parser mới từ chối, thì **giữ chữ ký không có nghĩa giữ hợp đồng**.

Nếu code cũ ném lỗi sau khi ghi trạng thái, code mới ném lỗi trước khi ghi có thể là cải thiện đáng mong muốn, nhưng đó có thể là **thay đổi hành vi có tác động tới caller**.

### 9.1. Source compatibility khác binary compatibility

Trong Java, giữ tên và tham số thường giúp code caller **biên dịch lại** được. Nhưng một thư viện đã phát hành còn cần xem:

- Kiểu trả về và visibility.
- Constructor public trước đây còn không?
- Thứ tự và ý nghĩa exception.
- Class final hay không, có subclass ngoài không?
- Interface có thêm abstract method không?
- Caller có dùng reflection hoặc annotation để tìm lớp không?
- Mối quan hệ kiểu và cấu trúc package đã đổi chưa?

Trong ví dụ, `ShippingQuoteApi` là **hợp đồng mà caller được giả định sử dụng** qua dependency injection. Nếu caller thực tế tự tạo `LegacyShippingQuoteFacade` bằng constructor công khai, xóa class hoặc đổi constructor sẽ **phá thêm một hợp đồng**. Khi ấy cần giữ adapter tương thích hoặc có kế hoạch version/deprecation rõ.

### 9.2. Ổn định hợp đồng không có nghĩa đóng băng mọi implementation

Các bước refactoring nội bộ có thể thực hiện sau boundary:

- Đưa logic tính phí sang policy riêng.
- Thay SDK hoặc cơ chế truy cập biểu phí.
- Đưa cấu hình vào value object.
- Tối ưu cách tính hoặc cache khi có bằng chứng.
- Chuyển giao tiếp sang service ngoài.

Nhưng mỗi thay đổi vẫn phải thỏa **hợp đồng quan sát được từ consumer**. Chỉ có lớp trung gian không tự bảo đảm tương thích; cần test và quản trị thay đổi.

## 10. Policy chung: đặt đúng owner và tránh “kiểm tra hai lần”

Một lớp trung gian có thể bảo vệ chính sách chung cho nhiều đường vào. Tuy nhiên, **không nên gom mọi loại quy tắc vào một lớp duy nhất**.

### 10.1. Ba tầng trách nhiệm dễ nhầm

| Quy tắc | Nơi có thể phù hợp | Vì sao? |
| --- | --- | --- |
| Mã public `"STANDARD"`/`"EXPRESS"`, giới hạn quote công khai | Facade / adapter / public channel policy | Đây là hợp đồng riêng của kênh |
| Tổng tiền không âm, một command phải có mode | Value object/domain input | Bất biến cho mọi đường tính phí |
| Công thức phí STANDARD/EXPRESS | ShippingFeeEngine / domain policy | Quyết định nghiệp vụ tính phí |
| HTTP 400 với mã lỗi phù hợp | HTTP adapter | Biểu diễn lỗi trên giao thức HTTP |
| Ghi log request/correlation ID | Filter, middleware, gateway hoặc boundary thích hợp | Chính sách kỹ thuật xuyên các request |
| Kiểm tra người dùng được xem báo giá của khách nào | AuthZ tại boundary tin cậy + owner domain phù hợp | Không được cho đường khác bypass |
| Ghi trạng thái đơn và thu tiền | Application service/transaction boundary | Có tác dụng phụ, rollback và idempotency |
| Phí của đơn đã chốt | Order/invoice transaction record | Không tự tính lại theo biểu phí mới |

Nhiều tầng có thể **đều xác thực dữ liệu** nhưng với **mục tiêu khác nhau**. Ví dụ HTTP adapter kiểm tra JSON đúng cấu trúc; domain value object bảo vệ số tiền không âm. Đây không phải duplication vô nghĩa nếu mỗi tầng bảo vệ một hợp đồng riêng.

Ngược lại, nếu controller và batch cùng có bản sao của “subtotal từ 0 đến 20 triệu”, việc chuyển về `PublicQuotePolicy` có thể giảm **quy tắc lặp**.

### 10.2. Policy bắt buộc có thể bị bypass ở đâu?

Giả sử việc kiểm tra quyền chỉ tồn tại trong:

```java
final class QuoteFacadeWithAuthorization {
    private final ShippingFeeEngine engine;
    private final QuoteAccessControl access;

    QuoteFacadeWithAuthorization(
        ShippingFeeEngine engine,
        QuoteAccessControl access
    ) {
        this.engine = engine;
        this.access = access;
    }

    long quote(UserPrincipal user, ShippingQuoteCommand command) {
        access.requireCanQuote(user, command);
        return engine.calculate(command);
    }
}
```

Đây là **mã minh họa kiến trúc**; `QuoteAccessControl` và `UserPrincipal` giả định đã có hợp đồng riêng. Nếu một controller khác nhận `ShippingFeeEngine` trực tiếp và có quyền xử lý yêu cầu của user, nó có thể **vượt qua kiểm tra quyền**.

Do đó, khi một lớp trung gian là **điểm thực thi an ninh**, phải kiểm chứng:

- **Mọi đường vào không đáng tin cậy** có bắt buộc đi qua nó không?
- Dependency injection, routing, queue consumer và background job có con đường khác không?
- Những use case khác nhau có quyền khác nhau không?
- Có thể bắt buộc kiểm tra ở application boundary, middleware và owner domain phù hợp không?
- Có test âm tính cho caller không được phép và kiểm tra quyền theo đối tượng (*object-level authorization*) không?

**Không gọi một facade là “an toàn” chỉ vì nó có method kiểm tra quyền.** Tính đầy đủ của enforcement phụ thuộc vào toàn bộ đường thực thi.

## 11. Policy chung có tác dụng phụ: phải giữ đúng thứ tự

Một facade có thể áp dụng audit, transaction, rate limit hoặc retry. Khi các chính sách ấy có tác dụng phụ, lớp trung gian không còn chỉ là “pass-through”.

### 11.1. Thứ tự kiểm tra và thực hiện

Ví dụ một luồng có quyền truy cập:

```text
Request
  -> Xác thực danh tính và quyền (theo hợp đồng)
  -> Kiểm tra dữ liệu / giới hạn kênh
  -> Thực hiện use case
  -> Ghi nhận kết quả / audit thích hợp
  -> Trả response
```

Đây là một **trật tự minh họa**, không phải công thức universal. Một hệ thống có thể cần ghi audit cả yêu cầu bị từ chối, hoặc rate limit trước bước parse đắt đỏ. Điều quan trọng là **lựa chọn có chủ đích và được test**.

Nếu refactor xóa trung gian, một caller có thể trực tiếp gọi engine **trước khi kiểm tra quyền**, làm thay đổi ranh giới bảo vệ.

### 11.2. Transaction không tự đi theo method khi dời code

Trong một ứng dụng dùng transaction interceptor, một method trong lớp trung gian có thể là nơi transaction bắt đầu. Nếu xóa wrapper rồi gọi thẳng method nội bộ, transaction hoặc interceptor có thể không còn được kích hoạt như trước.

Cần kiểm tra:

- Annotation và proxy được áp dụng ở lớp nào?
- Có self-invocation bỏ qua proxy không?
- Lệnh ghi DB được gọi trong transaction nào?
- Khi lỗi ở giữa, rollback xảy ra ra sao?
- Job và HTTP adapter có dùng cùng transaction boundary không?

Đừng giữ mọi middleware ở facade chỉ vì tiện. Hãy đặt transaction tại **use case owner** phù hợp, và giữ lớp trung gian nếu nó đang thực sự là ranh giới được bảo vệ.

### 11.3. Retry và idempotency

Một lớp trung gian có thể retry lời gọi thất bại. Nhưng nếu dependency thực hiện **thanh toán, đặt đơn hoặc giữ chỗ**, retry tùy tiện có thể gây tác dụng phụ lặp.

Trước khi giữ retry ở middle man, cần trả lời:

- Lời gọi có idempotent theo contract không?
- Có idempotency key hoặc cơ chế nhận diện yêu cầu lặp không?
- Exception nào được phép retry, với giới hạn gì?
- Caller có thực hiện retry lần nữa bên ngoài không?
- Kết quả khi timeout nhưng backend đã xử lý thành công được xác định thế nào?

Một “wrapper có retry” không tự là abstraction có giá trị nếu nó tạo rủi ro **double charge** hoặc làm tăng lỗi. Giá trị của trung gian phải gắn với **chính sách đúng**, không chỉ là nhiều dòng code hơn.

### 11.4. Cache và dữ liệu đã chốt

Cache có thể phù hợp ở ranh giới ổn định nhưng cần key và thời gian hiệu lực đúng. Với báo giá:

- Mode, tổng tiền, phiên bản biểu phí, tenant và các yếu tố giá liên quan có thể cần nằm trong cache key.
- Nếu biểu phí đổi, cache phải vô hiệu hóa hoặc phân biệt phiên bản.
- Một giá trị báo giá tạm không nên được xem là **số tiền giao dịch đã chốt**.
- Những đường gọi có quyền/tenant khác nhau không được vô tình dùng chung kết quả nhạy cảm.

Đừng giữ một cache chỉ vì nó nằm trong wrapper; phải có bằng chứng hiệu năng và hợp đồng nhất quán.

## 12. Những dạng trung gian nên phân biệt

Các pattern dưới đây có thể nhìn giống nhau ở mức “một lớp gọi lớp khác”, nhưng **trách nhiệm khác nhau**.

### Facade

Cung cấp **một giao diện đơn giản, ổn định** cho một nhóm thành phần phức tạp. Nó có thể che nhiều policy, mapper hoặc module.

Dấu hiệu giữ: nhiều caller phụ thuộc một API được cam kết; bên dưới thay đổi nhưng các caller không cần sửa.

### Adapter

Chuyển đổi hai **giao diện không tương thích** để chúng làm việc với nhau, ví dụ API cũ dùng chuỗi mode, engine mới dùng enum.

Dấu hiệu giữ: có consumer hoặc SDK cần tương thích, và trách nhiệm chuyển đổi được test.

### Anti-Corruption Layer (ACL)

Trong thiết kế miền, cô lập mô hình của hệ thống bên ngoài để khái niệm của nó không “rò” vào domain nội bộ.

Dấu hiệu giữ: kiểu dữ liệu, trạng thái và ngữ nghĩa của đối tác khác mô hình miền; thay đối tác không buộc domain đổi theo.

### Proxy

Kiểm soát việc truy cập một đối tượng: ví dụ kiểm tra quyền, lazy loading hoặc remote invocation.

Dấu hiệu giữ: cơ chế truy cập có hợp đồng rõ; không chỉ là một forwarder thừa.

### Decorator

Bổ sung hành vi quanh một interface hiện có, ví dụ metrics hoặc tracing theo một hợp đồng đã chọn.

Dấu hiệu giữ: có chính sách xuyên nhiều implementation và cách bao ngoài được lắp ráp rõ. Nhưng không nên tạo **decorator cho mọi đối tượng** nếu không có yêu cầu.

### Application service / use-case boundary

Phối hợp bước nghiệp vụ, transaction, authorization và lời gọi tới domain/hạ tầng.

Dấu hiệu giữ: có trách nhiệm về một use case thật, ngay cả khi một trường hợp đơn giản chỉ gọi một domain method.

### Middle Man đúng nghĩa code smell

Chỉ sao chép phương thức của dependency, không ổn định hợp đồng, không bảo vệ chính sách, không có reason-to-change riêng và tạo thêm công việc mỗi khi dependency đổi.

**Không định danh pattern chỉ bằng tên class.** Một lớp tên `OrderFacade` vẫn có thể là Middle Man thừa; một lớp tên `OrderProxy` vẫn có thể bỏ sót kiểm tra quyền.

## 13. Khi nào nên giữ lớp trung gian dù method chỉ một dòng?

Có một tình huống quan trọng: **một lớp có rất ít code nhưng là ranh giới cam kết với caller**.

Ví dụ:

```java
public interface CustomerDirectory {
    CustomerSummary find(String customerId);
}

final class DirectoryAdapter implements CustomerDirectory {
    private final VendorDirectoryClient vendor;

    DirectoryAdapter(VendorDirectoryClient vendor) {
        this.vendor = vendor;
    }

    @Override
    public CustomerSummary find(String customerId) {
        return vendor.findSummary(customerId);
    }
}
```

Đây là **phác thảo** với kiểu `CustomerSummary`, `VendorDirectoryClient` được giả định đã định nghĩa. Body chỉ có một lời gọi, nhưng `CustomerDirectory` có thể giữ cho domain **không phụ thuộc SDK vendor**.

Nếu thay SDK hoặc triển khai vendor khác, caller vẫn dùng `CustomerDirectory.find(...)`.

Tuy vậy, cần kiểm tra:

- Có thực sự là **boundary giữa domain và vendor** không?
- `CustomerSummary` có là kiểu domain ổn định hay chỉ đổi tên DTO vendor?
- Constructor/wiring và lỗi có còn rò SDK ra bên ngoài không?
- Có consumer nào đang gọi thẳng `VendorDirectoryClient`, khiến boundary vô hiệu?
- Có một nhu cầu hiện tại cần giữ nó, hay chỉ “dự phòng một ngày nào đó”?

**Số dòng chuyển tiếp không đo được giá trị của một boundary.**

## 14. Khi nào Remove Middle Man vẫn là lựa chọn tốt?

Không nên giữ mọi wrapper chỉ vì có thể nghĩ ra một lý do giả định.

Ví dụ:

```java
final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    Order find(String id) {
        return service.find(id);
    }

    Order create(OrderRequest request) {
        return service.create(request);
    }

    void cancel(String id) {
        service.cancel(id);
    }
}
```

Nếu `OrderFacade` và `OrderService` cùng nằm trong một module nội bộ, không có hợp đồng công khai, không có policy/boundary, và mọi caller có thể dùng `OrderService` mà không tăng coupling đáng kể, lớp facade có thể không đóng góp giá trị.

**Remove Middle Man** có thể làm luồng gọi đơn giản hơn:

```java
// Trước:
Order order = orderFacade.find(id);

// Sau, nếu ranh giới thật sự không cần:
Order order = orderService.find(id);
```

Nhưng trước khi đổi phải tìm tất cả caller, metadata DI và các tác dụng phụ được giữ trong wrapper. Nếu wrapper là nơi ghi audit hoặc kiểm soát quyền, việc cho caller gọi thẳng dependency có thể thay đổi hành vi quan trọng.

### Giữ một phần, loại bỏ một phần

Một class có thể vừa có method giá trị thật, vừa có những method chuyển tiếp không còn cần thiết.

Không nhất thiết phải xóa toàn bộ. Có thể:

1. **Giữ API công khai** và các phương thức có hợp đồng.
2. Loại bỏ method forwarding nội bộ không được dùng.
3. Tách policy chung thành collaborator nếu facade đã quá nhiều trách nhiệm.
4. Để caller nội bộ dùng thành phần thích hợp mà không phá đường public.
5. Lập kế hoạch deprecation cho method công khai cũ nếu cần.

Chọn mục tiêu theo **trách nhiệm từng method**, không vì toàn bộ lớp có hơn một nửa method một dòng.

## 15. Remove Middle Man và Hide Delegate không mâu thuẫn

Trong các kỹ thuật refactoring thường gặp:

- **Hide Delegate:** để một lớp cung cấp một phương thức che chi tiết dependency mà caller không nên biết.
- **Remove Middle Man:** cho caller dùng dependency trực tiếp khi lớp chuyển tiếp đã quá nhiều hoặc không còn bảo vệ ranh giới.

Cùng một cấu trúc có thể phù hợp với một kỹ thuật ở giai đoạn này và kỹ thuật khác về sau.

Ví dụ một lớp giao diện đơn cung cấp:

```java
String shippingZoneCode() {
    return customer.address().shippingZone().code();
}
```

Nếu caller cần một khái niệm có nghĩa “shipping zone code” và cấu trúc bên trong đang thay đổi thường xuyên, một phương thức như vậy có thể bảo vệ boundary.

Nhưng nếu hàng chục method kiểu `getA()`, `getB()`, `getC()` chỉ lặp lại cây getter mà không có hợp đồng rõ, `Customer` có thể trở thành **Middle Man**.

**Đừng giải quyết vấn đề đếm dấu chấm bằng cách tạo vô hạn wrapper.** Hãy xem trách nhiệm thật, độ ổn định và mức độ tri thức nội bộ đang bị rò.

## 16. Bảng quyết định: giữ, cải thiện hay loại bỏ?

| Bằng chứng | Hành động nghiêng về | Lý do |
| --- | --- | --- |
| Có API được consumer ngoài hoặc module khác cam kết | **Giữ boundary, đánh giá thiết kế nội bộ** | Đổi implementation không nên bắt caller đổi |
| Có policy xác thực/định dạng lỗi dùng chung cho nhiều đường vào | **Giữ hoặc trích policy đúng owner** | Tránh logic lặp và drift |
| Có adapter cô lập SDK/vendor khỏi domain | **Giữ** | Hạn chế phụ thuộc sai tầng |
| Có authZ, transaction hoặc audit đang thực thi tại boundary | **Giữ đến khi chứng minh đường mới an toàn** | Loại bỏ sai có thể tạo bypass |
| Chỉ forwarding cho cùng module, không bảo vệ hợp đồng | **Remove Middle Man** | Giảm tầng điều hướng không có giá trị |
| Facade chứa hàng trăm method sao chép 1:1 SDK | **Thiết kế lại API ranh giới** | Facade không thật sự che hoặc ổn định hợp đồng |
| Một lớp có quá nhiều policy không liên quan | **Extract Class / policy** | Tránh Large Class và nhiều lý do thay đổi |
| Có một method công khai cần tương thích nhưng nội bộ không dùng | **Giữ adapter tạm/deprecate theo kế hoạch** | Không xóa API khi chưa quản lý consumer |
| Lớp trung gian chỉ để “sau này có thể có nhiều implementation” | **Xem lại Premature Generalization** | Giá trị tương lai chưa được chứng minh |
| Một wrapper ít LOC nhưng có contract test độc lập | **Không kết luận thừa chỉ từ LOC** | Giá trị nằm ở ranh giới, không ở độ dài body |
| Tầng trung gian dùng để che dependency nhưng caller vẫn gọi thẳng bên dưới | **Kiểm tra wiring/enforcement** | Boundary có thể đang bị bypass |

Bảng này không phải thuật toán tự động. **Một ràng buộc an toàn hoặc tính tương thích** có thể nặng ký hơn nhiều tín hiệu nhỏ.

## 17. Quan hệ với các code smell khác

Middle Man có thể xuất hiện cùng những vấn đề thiết kế khác trong module Code Smell.

| Code smell | Quan hệ với lớp trung gian |
| --- | --- |
| **Long Method** | Một facade chứa toàn bộ quy trình nghiệp vụ thay vì chỉ điều phối boundary; cần trích trách nhiệm |
| **Large Class** | Một API gateway/facade gom quá nhiều use case, có nhiều lý do thay đổi |
| **Duplicate Code** | Validation, error mapping hoặc chính sách giống nhau bị viết lại ở từng controller |
| **Feature Envy** | Facade đọc sâu field của entity để tự thực thi bất biến thuộc entity |
| **Shotgun Surgery** | Sửa một quy tắc phải cập nhật nhiều consumer vì không có owner chung |
| **Middle Man** | Wrapper forwarding không có trách nhiệm riêng |
| **Inappropriate Intimacy** | Adapter biết quá sâu cấu trúc SDK/domain, khiến thay implementation vẫn phải sửa nhiều nơi |
| **Primitive Obsession** | API public dùng chuỗi/mã/số đơn vị không rõ; facade có thể chuyển sang kiểu có nghĩa nội bộ |
| **Data Clumps / Long Parameter List** | Wrapper chép lại danh sách tham số dài thay vì định nghĩa request có hợp đồng |
| **Global Data / Mutable Data** | Policy/giới hạn được giữ trong static mutable hoặc singleton chia sẻ không có owner |
| **Premature Generalization** | Tạo registry/hierarchy cho nhiều backend chưa tồn tại chỉ để “bảo vệ” wrapper |
| **Comments masking problems** | Comment “nhớ gọi facade trước để kiểm tra quyền” có thể báo hiệu bypass vẫn dễ xảy ra |

Điểm quan trọng: **một lớp trung gian có giá trị không loại trừ việc nó cũng chứa smell khác**. Có thể giữ boundary nhưng cải thiện trách nhiệm, API và policy bên trong.

## 18. Những kiểm chứng quan trọng trước khi quyết định loại bỏ

### 18.1. Caller nào thực sự dùng lớp?

Liệt kê:

- HTTP endpoint, batch job, message consumer, scheduler.
- Các module nội bộ.
- Plugin hoặc extension được nạp động.
- Client của thư viện đã phát hành.
- Test và framework DI.
- Reflection, annotation, serialization và cấu hình theo tên lớp.

Một lớp không có nhiều lời gọi tĩnh vẫn có thể được framework nạp. Đừng xóa vì tìm kiếm mã nguồn không thấy caller trực tiếp.

### 18.2. Hợp đồng nào được bảo vệ?

Ghi rõ:

- Chữ ký và đơn vị dữ liệu.
- Mã lỗi, fallback và validation.
- Version và hiệu lực cấu hình.
- Quyền truy cập và audit.
- Transaction và idempotency nếu có.
- Mức độ ổn định được nhóm cam kết.

Nếu **không thể chỉ ra một hợp đồng hay trách nhiệm riêng**, đó là bằng chứng nghiêng về Remove Middle Man, nhưng vẫn cần đọc runtime và lịch sử.

### 18.3. Nếu caller gọi thẳng dependency thì điều gì xảy ra?

Một phép thử thiết kế:

> “Hãy giả sử xóa facade và thay lời gọi `api.quoteShippingVnd("STANDARD", amount)` bằng gọi `engine.calculate(command)` ở từng nơi. Những kiểm tra, mapping, lỗi hoặc cấu hình nào phải được sao chép vào từng caller?”

Nếu mọi consumer bắt đầu tự parse chuỗi, xử lý null và giới hạn public, thì việc xóa facade có thể tạo **Duplicate Code và Shotgun Surgery**.

Nếu không có gì phải sao chép và không có ranh giới cần che, wrapper có thể dư thừa.

### 18.4. Khi policy đổi, bao nhiêu nơi phải sửa?

Một thử nghiệm cụ thể:

- Giới hạn public tăng từ 20 triệu lên 25 triệu theo yêu cầu đã xác nhận.
- Biểu phí STANDARD đổi ở engine, hợp đồng public vẫn giữ.
- Kênh HTTP đổi định dạng lỗi mà batch vẫn dùng lỗi Java nội bộ.
- Một backend tính phí mới được triển khai nhưng không đổi giao diện caller.

Hãy ghi **nơi nào cần thay và vì sao**. Nếu một thay đổi kênh public phải sửa cùng quy tắc ở nhiều controller, boundary chưa tập trung policy hiệu quả. Nếu thay engine chỉ cần sửa composition root và engine, khả năng ổn định giao diện có bằng chứng tốt hơn.

**Không có ngưỡng “chỉ được sửa một file”.** Một thay đổi hợp lệ có thể cần sửa API docs, test, schema và deployment. Quan trọng là **quy tắc không bị lặp vô nghĩa**.

## 19. Bằng chứng từ test và lịch sử thay đổi

### 19.1. Characterization test trước refactoring

Nếu facade cũ đang chạy, trước tiên nên ghi nhận hành vi quan sát được:

- Các mã được chấp nhận chính xác như hiện tại.
- Mức phí ở biên.
- Null, blank, mã không hỗ trợ, số âm, giá trị lớn.
- Loại lỗi và thời điểm ném.
- Có gọi logging, audit hoặc service ngoài không?
- Có trả kết quả khác khi cấu hình thay đổi lúc chạy không?

Nếu hành vi hiện tại **khác** hợp đồng muốn có, cần phân biệt **refactoring giữ hành vi** với **bugfix hoặc thay đổi chính sách**.

Ví dụ parser cũ chấp nhận `"express"` nhưng parser mới chỉ chấp nhận `"EXPRESS"`. Không được coi sự khác biệt ấy là “chỉ dọn code” rồi sửa expected value của test cho khớp implementation mới.

### 19.2. Contract test sau refactoring

Test facade ở mức hợp đồng là bằng chứng quan trọng hơn test chỉ xác nhận rằng mock engine được gọi đúng một lần.

Vẫn có thể dùng mock khi cần kiểm chứng:

- Authorization chạy **trước** khi thực thi side effect.
- Retry không xảy ra trên lỗi không nên retry.
- Audit được gọi ở các đường thành công/thất bại được quy định.
- Một request dùng cùng version cấu hình.

Nhưng **chỉ test interaction** có thể bỏ sót sai kết quả nghiệp vụ. Với báo giá, nên có các test số tiền thực như mục 8.

### 19.3. Lịch sử thay đổi

Xem commit/PR và sự cố:

- Vì sao facade được thêm? Để che vendor, bảo vệ API hay chỉ phục vụ refactoring tạm?
- Đã có bao nhiêu lần đổi engine mà caller không đổi nhờ facade?
- Có lỗi do batch và HTTP xác thực khác nhau không?
- Một lần xóa wrapper trước đây có bỏ mất audit/transaction không?
- Có consumer ngoài đã được cam kết tương thích không?
- Có những method forwarding được thêm theo thói quen mà không ai dùng không?

Lịch sử **có thể thiếu** do squash hoặc commit ít mô tả; không dựa chỉ vào số lần thay đổi để kết luận lớp có giá trị.

## 20. Chỉ số định lượng hỗ trợ, không thay quyết định

| Tín hiệu/chỉ số | Điều có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Tỷ lệ method chỉ một dòng forwarding | Lớp có thể có nhiều hành vi chuyển tiếp | Một boundary ổn định có thể chủ yếu forward |
| Số caller và số module phụ thuộc | Phạm vi tương thích khi sửa hoặc xóa | Ít caller nhưng là hệ thống ngoài vẫn quan trọng |
| Số loại policy thực thi tại boundary | Có trách nhiệm riêng | Nhiều policy có thể làm facade thành Large Class |
| Số lần logic validation lặp ở các adapter | Có nguy cơ drift | Một số validation theo giao thức khác nhau là hợp lý |
| Số thay đổi engine không kéo theo sửa caller | Gợi ý khả năng ổn định API | Phải xem engine đã thực sự đổi đáng kể chưa |
| Số lỗi do bypass hoặc không nhất quán policy | Bằng chứng tác động thực | Cần điều tra root cause, không đổ lỗi chỉ cho wrapper |
| Số public API dùng concrete class | Rủi ro breaking change khi loại bỏ | Static analysis có thể không thấy consumer ngoài |
| Độ sâu call chain / số tầng forwarding | Chi phí điều hướng | Một vài lớp boundary có lý do vẫn hợp lý |
| Độ phức tạp/cognitive complexity/LOC | Vùng code cần đọc kỹ | Không tự quyết định một facade có nên giữ không |
| Latency/allocations của lớp trung gian | Đánh đổi hiệu năng cần đo | Không suy đoán delegation luôn chậm đáng kể |
| Số test contract độc lập | Độ rõ của hợp đồng | Nhiều test không tự chứng minh chính sách đúng |

**Không dùng chỉ số để áp luật:** “70% method forward thì xóa” hoặc “có hơn hai consumer thì giữ”. Các con số chỉ giúp **ưu tiên điều tra**.

## 21. Các lựa chọn refactoring theo nguyên nhân

| Vấn đề đã xác nhận | Kỹ thuật cân nhắc | Điều phải giữ |
| --- | --- | --- |
| Wrapper nội bộ chỉ chuyển tiếp và không có boundary | **Remove Middle Man** | Caller và hành vi thực tế |
| Method forwarding một dòng không còn cần | **Inline Method** | Không phá method public còn consumer |
| Caller phụ thuộc quá sâu vào delegate nội bộ | **Hide Delegate / Facade** | Ngữ nghĩa và hợp đồng caller |
| Adapter đang chuyển đổi input ngoài sang kiểu domain | **Giữ Adapter**, làm rõ mapper/validation | Mã input, lỗi, compatibility |
| Nhiều controller lặp một policy public | **Extract Policy / Facade boundary** | Một nơi thực thi cho tất cả entry point liên quan |
| Facade ôm nhiều use case không liên quan | **Extract Class / tách use-case service** | Không biến domain phụ thuộc giao thức ngoài |
| Chính sách giá ở trong controller | **Move Method / Extract Domain Policy** | Không rải quy tắc tính phí ở từng adapter |
| Có hợp đồng public cũ cần hỗ trợ | **Compatibility Adapter / Deprecation** | Source/binary/wire contract theo phạm vi |
| Facade có quá nhiều proxy/decorator thừa | **Giảm tầng, gộp boundary có ý nghĩa** | Audit, transaction, authZ không bị bỏ |
| Có nhiều backend/variant thực sự độc lập | **Introduce Strategy/Port** khi phù hợp | Tránh plugin registry dự phòng |
| Wrapper có ranh giới đúng, dễ test, ổn định | **Giữ nguyên** | Không sửa chỉ vì “code smell list” nói vậy |

**Đừng trộn hai mục tiêu:** xóa forwarding thừa là thay đổi cấu trúc; sửa chính sách xác thực, tính phí hoặc quyền truy cập là thay đổi hành vi. Nếu cả hai cần làm, hãy ghi và kiểm chứng riêng.

## 22. Lộ trình chuyển đổi an toàn

Nếu nghi ngờ một lớp trung gian đang thừa, có thể làm theo trình tự:

1. **Chọn đúng lớp và mục tiêu.** Ví dụ `ShippingQuoteFacade` giữa hai consumer và pricing engine.
2. **Liệt kê consumer/entry point.** Bao gồm lời gọi tĩnh, DI, plugin, reflection và public contract nếu có.
3. **Ghi hợp đồng đang có.** Chữ ký, kiểu, ngữ nghĩa, lỗi, validation, version, side effect và quyền.
4. **Xác định nhiệm vụ riêng của lớp.** Ổn định giao diện, map kiểu, policy chung, authZ, audit hay chỉ forward?
5. **Đánh giá rủi ro bypass.** Nếu bỏ lớp, caller có thể đi thẳng tới nơi không thực thi policy bắt buộc không?
6. **Bổ sung test hợp đồng và characterization test.** Đặc biệt kiểm tra input sai, nhánh mặc định và biên nghiệp vụ.
7. **Thử thay implementation bên dưới.** Caller có giữ được nguyên chữ ký và hành vi không?
8. **Chọn refactoring nhỏ nhất.** Giữ boundary, tách policy, giảm method forwarding, hoặc loại lớp nếu không còn giá trị.
9. **Chuyển caller có kiểm soát.** Có adapter tương thích khi cần; cập nhật wiring, tài liệu và test.
10. **Kiểm chứng runtime/integration.** Security, transaction, audit, serialization, dữ liệu lịch sử và performance nếu có ảnh hưởng.
11. **Kiểm tra lại các smell mới.** Có tạo thêm Long Parameter List, Large Class, Middle Man khác hoặc Premature Generalization không?
12. **Dừng khi ranh giới rõ và chi phí phù hợp.** Không tiếp tục tối ưu chỉ vì có một method một dòng.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Gặp lớp chủ yếu chuyển tiếp lời gọi"] --> B{"Có contract/caller cần giao diện ổn định?"}
    B -->|"Có"| C["Ghi contract, giữ boundary khi có lý do"]
    B -->|"Không"| D{"Có áp dụng policy chung hoặc cô lập dependency?"}
    D -->|"Có"| E["Xác định owner, kiểm tra bypass và side effect"]
    D -->|"Không"| F["Cân nhắc Remove Middle Man"]
    C --> G["Viết contract test và kiểm tra migration"]
    E --> G
    F --> G
    G --> H{"Đường thay đổi mới có giữ đúng hành vi và an toàn?"}
    H -->|"Không"| I["Xem lại policy/compatibility, không xóa vội"]
    H -->|"Có"| J{"Lớp còn giá trị rõ và chi phí hợp lý?"}
    J -->|"Có"| K["Giữ hoặc tinh gọn lớp trung gian"]
    J -->|"Không"| L["Loại bỏ forwarding không cần thiết"]
```

Sơ đồ cố ý cho phép **giữ** lớp trung gian: code smell là dấu hiệu để kiểm chứng, không phải chỉ thị bắt buộc xóa.

## 23. Những ngộ nhận thường gặp

1. **“Lớp chỉ có một dòng trong method là vô dụng.”** Một adapter giữ API hoặc cổng domain có thể chỉ cần một dòng delegation.
2. **“Mọi Facade đều nên giữ.”** Nếu không có boundary và policy, facade vẫn có thể là Middle Man thừa.
3. **“Có interface nghĩa là đã ổn định giao diện.”** Đổi ngữ nghĩa, lỗi, đơn vị hoặc constructor có thể vẫn phá consumer.
4. **“Gộp validation vào facade là đủ bảo vệ toàn hệ thống.”** Bất biến domain và đường bypass cần được kiểm soát ở owner thích hợp.
5. **“Có kiểm tra quyền trong wrapper là an toàn.”** Phải xác minh mọi entry point không đáng tin cậy đi qua enforcement.
6. **“Giữ policy chung nghĩa là cho mọi loại chính sách vào một class.”** Có thể tạo Large Class và sai ranh giới trách nhiệm.
7. **“HTTP và batch dùng cùng input thì mọi lỗi phải biểu diễn giống hệt nhau.”** Quy tắc domain có thể chung, cách biểu diễn lỗi theo giao thức có thể khác.
8. **“Nếu engine đổi, chỉ cần giữ tên facade.”** Test phải bảo vệ cả hành vi biên, fallback và tương thích.
9. **“Mã lạ cứ mặc định STANDARD để không lỗi.”** Có thể che dữ liệu sai, dẫn đến tính phí hoặc vận chuyển sai.
10. **“Không thấy direct caller là lớp không được dùng.”** Reflection, DI, plugin hoặc consumer ngoài có thể sử dụng.
11. **“Chuyển toàn bộ transaction vào facade là luôn đúng.”** Transaction nên nằm ở use case owner thích hợp, không tự đi theo tên pattern.
12. **“Retry trong wrapper luôn cải thiện độ tin cậy.”** Không có idempotency có thể tạo double charge.
13. **“Cache ở facade luôn tăng hiệu năng.”** Cache sai version/key có thể trả giá cũ hoặc lộ dữ liệu giữa tenant.
14. **“Có thể xóa API public rồi biên dịch lại toàn bộ nội bộ là xong.”** Còn consumer ngoài, binary ABI và wire contract.
15. **“Nhiều class nghĩa là hệ thống quá phức tạp.”** Một vài boundary có nghĩa có thể giảm phụ thuộc nhiều hơn chi phí thêm lớp.
16. **“Ít class hơn nghĩa là dễ bảo trì hơn.”** Caller có thể bị buộc biết SDK và lặp cùng chính sách nếu thiếu facade.
17. **“Nhiều lớp adapter nghĩa là càng linh hoạt.”** Có thể chỉ là Premature Generalization nếu chưa có nhu cầu.
18. **“Test có mock verify lời gọi đúng là đủ.”** Contract test cần bảo vệ kết quả và dữ liệu sai thật.
19. **“Cùng một giới hạn ở mọi nơi nên luôn đặt tại public facade.”** Giới hạn phổ quát cần được bảo vệ ở domain/core boundary để không bypass.
20. **“Middle Man không có business logic thì không có trách nhiệm.”** Ổn định API, conversion và policy enforcement có thể là trách nhiệm kiến trúc quan trọng.

## 24. Bài tập vận dụng

### Tình huống A — Lớp chỉ forwarding nhưng là API của thư viện

Một thư viện công khai:

```java
public interface CatalogLookup {
    ProductSummary findBySku(String sku);
}

final class CatalogAdapter implements CatalogLookup {
    private final VendorCatalogClient vendor;

    @Override
    public ProductSummary findBySku(String sku) {
        return vendor.findBySku(sku);
    }
}
```

Trong đoạn phác thảo, giả định các dependency và constructor được cung cấp qua composition root.

**Câu hỏi:**

1. Nếu bỏ `CatalogAdapter` và để caller gọi `VendorCatalogClient`, phụ thuộc nào bị lộ?
2. Nếu vendor đổi SDK, ai phải sửa?
3. `ProductSummary` có phải kiểu domain thật hay chỉ là DTO vendor được đặt tên lại?
4. Những contract test nào cần để chứng minh tính ổn định?
5. Khi nào adapter này vẫn có thể là Middle Man thừa?

**Gợi ý:** vai trò cô lập vendor cần **được kiểm chứng bằng dependency và consumer thật**, không chỉ bằng tên Adapter.

### Tình huống B — Hai controller tự áp dụng một giới hạn

HTTP quote và batch quote đều có:

```java
if (subtotalVnd > 20_000_000L) {
    throw new IllegalArgumentException("Public limit exceeded");
}
```

Sau đó cả hai gọi engine tính phí.

**Câu hỏi:**

1. Có phải hai đường vào thuộc **cùng một kênh chính sách** không?
2. Nếu giới hạn công khai tăng, những nơi nào phải sửa?
3. Có nên trích `PublicQuotePolicy` và bắt cả hai đi qua một facade không?
4. Nếu một job nội bộ được phép tính số tiền lớn hơn, có nên áp dụng giới hạn này cho job không?
5. Test nào chứng minh một đường vào không vô tình bỏ qua giới hạn?

### Tình huống C — Wrapper chỉ để forward

```java
final class StatusFacade {
    private final StatusService service;

    StatusFacade(StatusService service) {
        this.service = service;
    }

    String get(String id) {
        return service.get(id);
    }

    void update(String id, String value) {
        service.update(id, value);
    }
}
```

Cả hai lớp cùng một module, không có consumer ngoài và không có policy riêng.

**Câu hỏi:**

1. Cần kiểm tra gì trước khi kết luận Remove Middle Man?
2. Nếu DI cấu hình `StatusFacade` là bean public, có ràng buộc nào cần kiểm tra?
3. Sau khi bỏ, những caller nào có thể phải cập nhật?
4. Có method nào của service đang lộ quá nhiều chi tiết mà facade thực sự nên che không?
5. Điểm dừng khi đã giảm tầng chuyển tiếp là gì?

### Tình huống D — Facade giữ kiểm tra quyền

Một `AccountFacade.transfer()` kiểm tra quyền người gọi rồi gọi `TransferService.transfer()`. Nhưng một message consumer khác có thể gọi thẳng `TransferService`.

**Câu hỏi:**

1. Quy tắc kiểm tra quyền áp dụng cho **mọi chuyển tiền** hay chỉ request người dùng?
2. Những đường vào nào đáng tin cậy, những đường nào không?
3. Đặt enforcement ở đâu để không có bypass?
4. Nếu chuyển tiền có side effect và retry, idempotency được bảo vệ ở đâu?
5. Những integration/security test nào cần có khi đổi boundary?

**Gợi ý:** không giữ hay xóa facade chỉ bằng một dòng `checkPermission()`; phải xét **tính đầy đủ của điểm thực thi chính sách**.

### Tình huống E — Thay engine nhưng giữ giao diện cũ

API cũ nhận `quoteShippingVnd(String mode, long subtotalVnd)`. Engine mới nhận `ShippingQuoteCommand` với `DeliveryMode` enum và biểu phí có phiên bản.

**Câu hỏi:**

1. Adapter cần chuyển đổi những dữ liệu gì?
2. Những loại input sai nào trước đây đã được chấp nhận hoặc từ chối?
3. Nếu thêm một mode mới, có được tự dùng fallback STANDARD cho caller cũ không?
4. Nếu giá được chốt cho đơn hàng, cần lưu gì để không tính lại bằng biểu phí mới?
5. Contract test nào chứng minh caller cũ vẫn hoạt động khi engine được thay?

### Tình huống F — Wrapper giữ cache và retry

Một `QuoteFacade` cache kết quả 5 phút và retry mọi lỗi của một dịch vụ giá.

**Câu hỏi:**

1. Cache key có cần tenant, phiên bản biểu phí và các yếu tố của yêu cầu không?
2. Khi chính sách giá đổi, dữ liệu cache nào phải được vô hiệu hóa?
3. Retry mọi lỗi có thể khiến hệ thống gây tác dụng phụ gì?
4. Nếu quote engine là hàm thuần, nên đặt cache ở đâu để có thể kiểm thử?
5. Những đo lường và test nào chứng minh wrapper thật sự mang lại giá trị?

### Bài tập tổng hợp — Hồ sơ quyết định giữ hay loại lớp trung gian

Chọn một lớp forwarding trong một hệ thống giả định và hoàn thành bảng:

| Mục điều tra | Cần ghi nhận |
| --- | --- |
| Lớp trung gian | Tên, phương thức, constructor, dependency |
| Consumer | HTTP, batch, module, library client, plugin |
| Hợp đồng được bảo vệ | Chữ ký, kiểu, đơn vị, lỗi, ngữ nghĩa, version |
| Chính sách chung | Validation, authZ, audit, quota, mapping... |
| Bypass | Đường nào có thể gọi thẳng dependency bên dưới? |
| Owner chính sách | Kênh public, domain, application service hay infrastructure? |
| Bằng chứng từ mã | Caller, wiring, reflection, private/public API |
| Bằng chứng từ test | Characterization, contract, policy, integration |
| Bằng chứng từ lịch sử | Lý do tạo wrapper, lỗi, các lần engine đổi |
| Chỉ số hỗ trợ | Forwarding ratio, coupling, số consumer, latency |
| Lựa chọn | Giữ, tinh gọn, Extract Policy, Remove Middle Man |
| Rủi ro migration | Source/binary compatibility, dữ liệu, security, transaction |
| Điểm dừng | Contract giữ đúng, policy có owner, không tạo tầng thừa |

Đưa ra một trong bốn kết luận:

- **GIỮ LỚP TRUNG GIAN** vì có boundary hoặc policy đã được xác nhận.
- **GIỮ NHƯNG TÁCH TRÁCH NHIỆM** vì facade có giá trị nhưng đang ôm quá nhiều chính sách.
- **REMOVE MIDDLE MAN** vì forwarding không có giá trị độc lập và không có contract cần giữ.
- **CHƯA ĐỦ BẰNG CHỨNG** vì còn consumer, runtime hook hoặc hợp đồng chưa được xác minh.

Hãy lý giải bằng **một kịch bản thay đổi có thể kiểm tra**, ví dụ đổi engine, đổi giới hạn public hoặc thay vendor. Một phương án tốt là phương án giảm chi phí thay đổi mà **không phá hành vi đã cam kết**.

## Ghi nhớ

**Đừng loại bỏ một lớp trung gian chỉ vì các phương thức của nó ngắn hoặc chủ yếu chuyển tiếp.** Nếu lớp ấy bảo vệ **giao diện ổn định**, cô lập một dependency bên ngoài hoặc **thực thi chính sách chung đúng ranh giới**, nó có thể là một thành phần thiết kế quan trọng. Nhưng một facade chỉ có giá trị khi caller thực sự đi qua nó, hợp đồng được kiểm chứng và không có đường bypass đối với chính sách bắt buộc. Hãy đối chiếu consumer, quyền sở hữu chính sách, test, lịch sử và chỉ số; sau đó chọn **giữ, tinh gọn, trích policy hoặc Remove Middle Man** theo bằng chứng. Mục tiêu là **giao diện dễ thay đổi ở bên trong, quy tắc được áp dụng nhất quán và chi phí trung gian xứng đáng**, không phải tối thiểu hóa số lớp một cách máy móc.
