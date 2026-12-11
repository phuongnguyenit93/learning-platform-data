# Thử thay triển khai bằng fake và adapter khác

Một thiết kế liên kết lỏng cần cho phép thay đổi cách thực hiện một dịch vụ mà không buộc use case phải thay đổi theo. Bài thực hành này đưa một thành phần tính phí giao hàng từ trạng thái phụ thuộc trực tiếp vào class cụ thể sang trạng thái phụ thuộc vào một hợp đồng nhỏ. Sau đó, bạn sẽ thay triển khai bằng fake trong unit test và bằng một adapter khác ở cấu hình ứng dụng.

Bài tập mô phỏng một hệ thống đặt hàng. Use case cần biết phí giao hàng và thời gian dự kiến, nhưng không cần biết mức phí được tính bằng bảng giá nội bộ hay lấy từ đối tác vận chuyển. Hai triển khai có thể khác nhau về thuật toán, giao thức và dependency; chúng vẫn phải trả về cùng một hợp đồng mà use case hiểu được.

Khi hoàn thành, bạn sẽ có thể:

- Nhận diện điểm khởi tạo dependency đang khóa chặt implementation.
- Định nghĩa port theo nhu cầu của use case.
- Tiêm dependency qua constructor.
- Viết fake có kết quả xác định để kiểm thử logic.
- Viết adapter khác để kết nối một nhà cung cấp hoặc cách tính khác.
- Chuyển implementation tại Composition Root mà không sửa use case.
- Kiểm tra rằng các implementation cùng đáp ứng behavioral contract.

## 1. Bối cảnh và yêu cầu bài tập

Giả sử ứng dụng có use case CalculateDeliveryForOrder. Use case cần gửi đi điểm nhận, các kiện hàng và nhận về phí giao hàng cùng thời gian dự kiến.

Quy tắc của module đặt hàng là:

1. Yêu cầu báo giá giao hàng cho địa chỉ và kiện hàng của đơn.
2. Không chấp nhận phí âm hoặc currency không hợp lệ.
3. Trả báo giá cho bước xác nhận đơn.
4. Nếu dịch vụ báo giá không khả dụng, trả lỗi nghiệp vụ phù hợp để caller có thể thử lại hoặc thông báo cho người dùng.

Module đặt hàng không sở hữu bảng giá vận chuyển và không nên phụ thuộc vào SDK của đối tác giao hàng. Nó chỉ cần một hợp đồng cộng tác thể hiện được nhu cầu của use case.

Các kiểu dữ liệu sau được dùng xuyên suốt bài thực hành:

~~~java
public record Destination(
        String postalCode,
        String countryCode) {
}

public record ParcelItem(
        String sku,
        int quantity,
        long weightGrams) {
}

public record ShippingQuoteRequest(
        Destination destination,
        List<ParcelItem> items) {
}

public record ShippingQuote(
        Money fee,
        Duration estimatedDelivery) {
}
~~~

Giả sử Money là value object có currency và quy tắc so sánh tiền tệ; ShippingQuote được kiểm tra để phí không âm và thời gian giao hàng dương. Các kiểu này là contract nội bộ của ứng dụng, không phải model của nhà cung cấp bên ngoài.

## 2. Quan sát thiết kế ban đầu bị khóa vào implementation

Bắt đầu với một implementation cố định:

~~~java
public final class FixedRateShippingCalculator {
    public ShippingQuote calculate(ShippingQuoteRequest request) {
        Money fee = Money.of(
                new BigDecimal("45000"),
                Currency.getInstance("VND"));

        return new ShippingQuote(
                fee,
                Duration.ofDays(3));
    }
}
~~~

Use case tự tạo calculator:

~~~java
public final class CalculateDeliveryForOrder {
    private final FixedRateShippingCalculator calculator =
            new FixedRateShippingCalculator();

    public ShippingQuote calculate(ShippingQuoteRequest request) {
        return calculator.calculate(request);
    }
}
~~~

Cách viết này có một số vấn đề:

- Use case tự quyết định implementation được sử dụng.
- Không thể truyền fake vào khi test mà không sửa code hoặc dùng kỹ thuật thay thế phụ thuộc khác.
- Nếu cần lấy báo giá từ đối tác, use case phải biết thêm class mới hoặc điều kiện chọn implementation.
- Việc tạo dependency nằm bên trong use case, làm Composition Root mất quyền lựa chọn.
- Test của use case có thể vô tình phụ thuộc vào chi tiết của calculator thật.

Hãy ghi lại những chỗ đang phụ thuộc vào FixedRateShippingCalculator. Dùng tìm kiếm trong project để kiểm tra caller và nơi khởi tạo trước khi sửa. Trong bài tập này, chỉ cần xử lý use case và các thành phần báo giá được mô tả.

## 3. Xác định port theo nhu cầu của consumer

Use case chỉ cần một hành vi: nhận yêu cầu báo giá và trả về báo giá. Định nghĩa interface tại ranh giới mà application/domain có thể sở hữu:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

Chữ ký này diễn tả đúng nhu cầu của consumer. Nó không nhắc đến HTTP, database, tên đối tác, bảng giá hay SDK.

Use case nhận port qua constructor:

~~~java
public final class CalculateDeliveryForOrder {
    private final ShippingQuotePort shippingQuotes;

    public CalculateDeliveryForOrder(
            ShippingQuotePort shippingQuotes) {
        this.shippingQuotes = Objects.requireNonNull(shippingQuotes);
    }

    public ShippingQuote calculate(ShippingQuoteRequest request) {
        Objects.requireNonNull(request);
        return shippingQuotes.quote(request);
    }
}
~~~

Đây là Dependency Injection bằng constructor. Dependency được cung cấp từ bên ngoài, vì vậy use case không cần biết class cụ thể nào thực hiện việc báo giá.

Hãy giữ port nhỏ. Nếu consumer chỉ cần quote, đừng thêm connect, configure, setApiKey, refreshCache hoặc các phương thức thuộc chi tiết vận hành của adapter. Các cấu hình và thao tác hạ tầng thuộc implementation hoặc Composition Root.

### Kiểm tra hướng phụ thuộc

Sau thay đổi, hướng phụ thuộc mong muốn là:

~~~mermaid
flowchart LR
    U[CalculateDeliveryForOrder] --> P[ShippingQuotePort]
    F[FixedRateShippingAdapter] -.implements.-> P
    R[PartnerShippingAdapter] -.implements.-> P
    T[FakeShippingQuotePort] -.implements.-> P
    C[Composition Root] --> U
    C --> F
    C --> R
~~~

Use case phụ thuộc vào abstraction. Các adapter thực hiện abstraction. Composition Root biết cả use case lẫn implementation để lắp ráp chúng.

## 4. Chuyển calculator cố định thành adapter

Implementation cũ có thể được giữ lại nhưng đổi tên để thể hiện vai trò ở biên:

~~~java
public final class FixedRateShippingAdapter
        implements ShippingQuotePort {

    private final Money fixedFee;
    private final Duration deliveryTime;

    public FixedRateShippingAdapter(
            Money fixedFee,
            Duration deliveryTime) {
        this.fixedFee = Objects.requireNonNull(fixedFee);
        this.deliveryTime = Objects.requireNonNull(deliveryTime);
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        Objects.requireNonNull(request);
        return new ShippingQuote(fixedFee, deliveryTime);
    }
}
~~~

Adapter này phù hợp cho môi trường demo, một khu vực có phí cố định hoặc một chính sách vận chuyển đơn giản. Các giá trị được đưa vào constructor để test và cấu hình có thể kiểm soát.

Use case không cần biết adapter dùng mức phí cố định. Nó chỉ nhận ShippingQuotePort.

Hãy tránh đưa logic lựa chọn implementation vào CalculateDeliveryForOrder:

~~~java
// Không đưa điều kiện chọn adapter vào use case.
if (request.destination().countryCode().equals("VN")) {
    // Dùng calculator A.
} else {
    // Dùng calculator B.
}
~~~

Nếu việc chọn provider là cấu hình triển khai, hãy thực hiện ở Composition Root. Nếu việc chọn dịch vụ là một quy tắc nghiệp vụ thực sự, hãy mô hình hóa quy tắc đó thành policy riêng và kiểm thử độc lập.

## 5. Tạo fake có thể điều khiển trong unit test

Fake là một implementation đơn giản của port, được thiết kế để test có thể điều khiển đầu vào và quan sát tương tác. Nó không cần gọi mạng hoặc tính giá thực.

~~~java
public final class FakeShippingQuotePort
        implements ShippingQuotePort {

    private ShippingQuote nextQuote;
    private ShippingQuoteRequest lastRequest;
    private RuntimeException nextFailure;

    public void willReturn(ShippingQuote quote) {
        this.nextQuote = quote;
        this.nextFailure = null;
    }

    public void willFail(RuntimeException failure) {
        this.nextFailure = failure;
    }

    public ShippingQuoteRequest lastRequest() {
        return lastRequest;
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        lastRequest = request;

        if (nextFailure != null) {
            throw nextFailure;
        }

        if (nextQuote == null) {
            throw new IllegalStateException(
                    "Fake quote was not configured");
        }

        return nextQuote;
    }
}
~~~

Fake có hành vi rõ ràng: test phải cấu hình kết quả trước khi gọi. Nếu quên cấu hình, test thất bại ngay thay vì trả một giá trị mặc định dễ che lỗi.

Một unit test cho use case:

~~~java
@Test
void delegatesRequestAndReturnsQuote() {
    FakeShippingQuotePort fake =
            new FakeShippingQuotePort();

    ShippingQuote expected = new ShippingQuote(
            Money.of(
                    new BigDecimal("52000"),
                    Currency.getInstance("VND")),
            Duration.ofDays(2));

    fake.willReturn(expected);

    CalculateDeliveryForOrder useCase =
            new CalculateDeliveryForOrder(fake);

    ShippingQuoteRequest request = sampleRequest();

    ShippingQuote actual = useCase.calculate(request);

    assertEquals(expected, actual);
    assertEquals(request, fake.lastRequest());
}
~~~

Test này xác minh use case chuyển đúng request và trả lại báo giá từ port. Nó không kiểm tra thuật toán tính phí của adapter; phần đó thuộc test của adapter.

### Kiểm tra lỗi

Nếu hợp đồng quy định lỗi hạ tầng được chuyển thành ShippingUnavailableException, fake có thể mô phỏng tình huống đó:

~~~java
@Test
void propagatesUnavailableFailureForCallerToHandle() {
    FakeShippingQuotePort fake =
            new FakeShippingQuotePort();

    fake.willFail(new ShippingUnavailableException());

    CalculateDeliveryForOrder useCase =
            new CalculateDeliveryForOrder(fake);

    assertThrows(
            ShippingUnavailableException.class,
            () -> useCase.calculate(sampleRequest()));
}
~~~

Nếu application service có trách nhiệm chuyển lỗi hạ tầng thành kết quả nghiệp vụ, hãy kiểm tra chuyển đổi ở service đó. Điều quan trọng là test xác minh hành vi đã cam kết, không gắn chặt vào cách fake lưu trạng thái.

## 6. Thêm adapter thứ hai với hợp đồng bên ngoài khác

Bây giờ giả sử hệ thống cần lấy báo giá từ đối tác vận chuyển. Đối tác có request và response riêng:

~~~java
public record PartnerQuoteRequest(
        String destinationZip,
        String country,
        List<PartnerParcel> parcels) {
}

public record PartnerParcel(
        String productCode,
        int units,
        long grams) {
}

public record PartnerQuoteResponse(
        long amountMinor,
        String currencyCode,
        int deliveryDays) {
}
~~~

Định nghĩa client mà adapter sẽ dùng:

~~~java
public interface ShippingProviderClient {
    PartnerQuoteResponse requestQuote(
            PartnerQuoteRequest request);
}
~~~

Adapter chuyển đổi giữa contract nội bộ và contract của đối tác:

~~~java
public final class PartnerShippingAdapter
        implements ShippingQuotePort {

    private final ShippingProviderClient client;

    public PartnerShippingAdapter(ShippingProviderClient client) {
        this.client = Objects.requireNonNull(client);
    }

    @Override
    public ShippingQuote quote(ShippingQuoteRequest request) {
        PartnerQuoteRequest partnerRequest =
                new PartnerQuoteRequest(
                        request.destination().postalCode(),
                        request.destination().countryCode(),
                        request.items().stream()
                                .map(item -> new PartnerParcel(
                                        item.sku(),
                                        item.quantity(),
                                        item.weightGrams()))
                                .toList());

        PartnerQuoteResponse response =
                client.requestQuote(partnerRequest);

        Currency currency =
                Currency.getInstance(response.currencyCode());

        Money fee = Money.ofMinorUnits(
                response.amountMinor(),
                currency);

        return new ShippingQuote(
                fee,
                Duration.ofDays(response.deliveryDays()));
    }
}
~~~

Adapter giữ chi tiết chuyển đổi ở một nơi. Nếu đối tác đổi tên trường, format tiền hoặc cấu trúc response, chỉ adapter và test của nó cần xem xét. CalculateDeliveryForOrder vẫn làm việc với ShippingQuotePort.

ShippingProviderClient có thể được triển khai bằng HTTP client của ứng dụng. Phần HTTP chịu trách nhiệm URL, authentication, timeout, retry và serialization; adapter chịu trách nhiệm chuyển đổi semantics của đối tác sang hợp đồng nội bộ.

Đừng đưa PartnerQuoteResponse vào chữ ký của ShippingQuotePort. Nếu làm vậy, module đặt hàng sẽ phụ thuộc vào model của nhà cung cấp và lợi ích của adapter bị mất.

## 7. Kiểm thử adapter thứ hai bằng client fake

Trước khi kiểm tra HTTP thật, có thể kiểm thử logic mapping của PartnerShippingAdapter bằng một client fake nhỏ:

~~~java
final class FakeShippingProviderClient
        implements ShippingProviderClient {

    private PartnerQuoteRequest lastRequest;
    private PartnerQuoteResponse response;

    FakeShippingProviderClient(PartnerQuoteResponse response) {
        this.response = response;
    }

    @Override
    public PartnerQuoteResponse requestQuote(
            PartnerQuoteRequest request) {
        lastRequest = request;
        return response;
    }

    PartnerQuoteRequest lastRequest() {
        return lastRequest;
    }
}
~~~

Test mapping:

~~~java
@Test
void mapsInternalRequestAndPartnerResponse() {
    FakeShippingProviderClient client =
            new FakeShippingProviderClient(
                    new PartnerQuoteResponse(
                            67000,
                            "VND",
                            4));

    ShippingQuotePort adapter =
            new PartnerShippingAdapter(client);

    ShippingQuoteRequest request =
            new ShippingQuoteRequest(
                    new Destination("70000", "VN"),
                    List.of(new ParcelItem("SKU-70000", 1, 500)));

    ShippingQuote quote = adapter.quote(request);

    assertEquals(
            "SKU-70000",
            client.lastRequest().parcels().get(0).productCode());

    assertEquals(
            "70000",
            client.lastRequest().destinationZip());

    assertEquals(
            Money.ofMinorUnits(
                    67000,
                    Currency.getInstance("VND")),
            quote.fee());

    assertEquals(Duration.ofDays(4), quote.estimatedDelivery());
}
~~~

Test thực tế nên kiểm tra cả số lượng, trọng lượng, country code và các trường được chuyển đổi. Ngoài happy path, hãy kiểm tra:

- Mã currency không hợp lệ.
- Phí âm hoặc ngoài miền giá trị.
- Thời gian giao hàng không hợp lệ.
- Đối tác trả thiếu trường bắt buộc.
- Client báo timeout hoặc lỗi kết nối.
- Response không tương thích với contract nội bộ.

Nếu adapter chuyển các lỗi này thành exception nội bộ, test cần xác minh đúng loại lỗi và nguyên nhân được giữ lại ở mức cần thiết.

## 8. Kiểm tra HTTP adapter riêng

FakeShippingProviderClient chỉ kiểm tra adapter chuyển đổi. Nó không xác minh URL, HTTP method, header, body, timeout hoặc JSON parser của client thật.

Hãy viết integration test cho HttpShippingProviderClient bằng mock HTTP server cục bộ. Một test nên xác minh request thực tế:

~~~java
@Test
void sendsPartnerPayloadAndParsesQuote() throws Exception {
    mockServer.enqueue(
            new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""
                        {
                          "amount_minor": 67000,
                          "currency_code": "VND",
                          "delivery_days": 4
                        }
                        """));

    ShippingProviderClient client =
            createHttpClient(mockServer.url("/"));

    PartnerQuoteResponse response =
            client.requestQuote(samplePartnerRequest());

    RecordedRequest sent = mockServer.takeRequest();

    assertEquals("POST", sent.getMethod());
    assertTrue(sent.getPath().contains("/quotes"));
    assertEquals(67000, response.amountMinor());
    assertEquals("VND", response.currencyCode());
}
~~~

Đây là test ở ranh giới HTTP. Nó cần dùng serializer, client và cấu hình thực tế của adapter. Không gọi API production trong unit hoặc integration test thông thường.

Hãy bổ sung trường hợp status 4xx/5xx, body lỗi, timeout và response không hợp lệ. Quy tắc retry cần được kiểm tra cẩn thận: một yêu cầu báo giá thường có thể retry an toàn, nhưng vẫn phải tuân theo rate limit và semantics của nhà cung cấp.

## 9. Chuyển adapter tại Composition Root

Khi đã có nhiều implementation, ứng dụng cần một nơi chọn implementation. Trong Spring Boot, Composition Root có thể là configuration class:

~~~java
@Configuration
public class ShippingConfiguration {

    @Bean
    @ConditionalOnProperty(
            name = "shipping.provider",
            havingValue = "fixed",
            matchIfMissing = true)
    ShippingQuotePort fixedShippingQuotePort(
            ShippingSettings settings) {
        return new FixedRateShippingAdapter(
                settings.fixedFee(),
                settings.fixedDeliveryTime());
    }

    @Bean
    @ConditionalOnProperty(
            name = "shipping.provider",
            havingValue = "partner")
    ShippingQuotePort partnerShippingQuotePort(
            ShippingProviderClient client) {
        return new PartnerShippingAdapter(client);
    }
}
~~~

Cấu hình môi trường phát triển:

~~~yaml
shipping:
  provider: fixed
~~~

Cấu hình môi trường dùng đối tác:

~~~yaml
shipping:
  provider: partner
~~~

Cả hai cấu hình đều cung cấp một bean ShippingQuotePort. Use case không cần if/else và không cần import adapter.

Cần bảo đảm mỗi profile/cấu hình chỉ tạo đúng một implementation. Nếu không có implementation hoặc có hai bean cùng phù hợp, ứng dụng nên fail lúc khởi động với lỗi cấu hình rõ ràng. Tránh chọn implementation ngẫu nhiên theo thứ tự scan bean.

Với ứng dụng không dùng Spring, Composition Root có thể là main, factory hoặc bootstrap module:

~~~java
ShippingQuotePort shippingQuotes =
        configuration.usePartner()
                ? new PartnerShippingAdapter(providerClient)
                : new FixedRateShippingAdapter(
                        settings.fixedFee(),
                        settings.fixedDeliveryTime());

CalculateDeliveryForOrder useCase =
        new CalculateDeliveryForOrder(shippingQuotes);
~~~

Điều kiện lựa chọn nằm ở bootstrap, không nằm trong nghiệp vụ. Khi thêm adapter mới, chỉ Composition Root và cấu hình cần thay đổi.

## 10. Viết contract test dùng chung cho các adapter

Các implementation của cùng một port cần đáp ứng những cam kết chung. Có thể tạo test contract để chạy với từng implementation:

~~~java
abstract class ShippingQuotePortContractTest {

    protected abstract ShippingQuotePort createPort();

    protected abstract ShippingQuoteRequest validRequest();

    @Test
    void returnsNonNegativeFeeAndPositiveDeliveryTime() {
        ShippingQuote quote =
                createPort().quote(validRequest());

        assertTrue(quote.fee().isNonNegative());
        assertTrue(quote.estimatedDelivery().isPositive());
    }
}
~~~

Sau đó tạo test cụ thể:

~~~java
class FixedRateShippingAdapterTest
        extends ShippingQuotePortContractTest {

    @Override
    protected ShippingQuotePort createPort() {
        return new FixedRateShippingAdapter(
                Money.of(
                        new BigDecimal("45000"),
                        Currency.getInstance("VND")),
                Duration.ofDays(3));
    }

    @Override
    protected ShippingQuoteRequest validRequest() {
        return sampleRequest();
    }
}
~~~

Với PartnerShippingAdapter, tạo một client fake trả về response hợp lệ để chạy cùng contract suite. Các test riêng của adapter vẫn kiểm tra mapping, error conversion và HTTP behavior.

Contract test chỉ nên chứa hành vi thực sự chung. Nếu hai provider có chính sách khác nhau, hãy tách phần khác biệt thành capability hoặc policy được mô tả rõ, không làm suy yếu assertion chung để tất cả implementation đều pass.

## 11. Thực hành thay implementation mà không sửa use case

Sau khi có hai adapter và fake, thực hiện ba lần lắp ráp:

| Lần chạy | Implementation được tiêm | Mục đích |
|---|---|---|
| Unit test | FakeShippingQuotePort | Kiểm soát kết quả và lỗi để kiểm tra use case |
| Local/demo | FixedRateShippingAdapter | Chạy ứng dụng với chính sách đơn giản |
| Environment tích hợp | PartnerShippingAdapter | Lấy báo giá từ provider qua client thật hoặc sandbox |

Trong cả ba trường hợp, dòng khởi tạo use case vẫn có dạng:

~~~java
new CalculateDeliveryForOrder(shippingQuotePort)
~~~

Đó là tiêu chí quan trọng của bài tập: consumer chỉ biết port. Thay implementation không yêu cầu sửa logic nghiệp vụ.

Hãy thử thêm một RegionalShippingAdapter có cách tính theo vùng. Nó cũng triển khai ShippingQuotePort. Thay đổi cấu hình để dùng adapter mới, chạy lại contract test và xác nhận use case không thay đổi.

## 12. Bài tập từng bước

Thực hiện theo trình tự sau trong project của bạn:

### Bước 1: Lập bản đồ dependency hiện tại

Tìm nơi CalculateDeliveryForOrder tạo FixedRateShippingCalculator. Ghi lại:

- Class nào khởi tạo calculator?
- Class nào gọi calculate?
- Use case đang phụ thuộc vào kiểu cụ thể nào?
- Có test nào cần khởi tạo calculator thật?
- Có cấu hình nào đang quyết định phí giao hàng?

### Bước 2: Định nghĩa port

Tạo ShippingQuotePort với một phương thức đủ cho nhu cầu của use case. Đặt port ở package/module mà consumer có quyền phụ thuộc.

Không đưa kiểu của đối tác vào port. Chọn request/result có tên và semantics rõ.

### Bước 3: Refactor use case

Đổi field và constructor sang ShippingQuotePort. Xóa thao tác new FixedRateShippingCalculator() khỏi use case. Giữ nguyên hành vi nghiệp vụ đã cam kết.

### Bước 4: Tạo fake

Viết FakeShippingQuotePort có thể:

- Trả về một báo giá được cấu hình.
- Ghi lại request cuối cùng.
- Phát sinh lỗi được cấu hình.
- Thất bại rõ nếu test quên thiết lập kết quả.

Không dùng fake trong production configuration.

### Bước 5: Chuyển implementation cũ thành adapter

Cho calculator hiện tại triển khai ShippingQuotePort. Đưa cấu hình mức phí và thời gian giao hàng qua constructor.

### Bước 6: Tạo adapter khác

Tạo adapter cho một provider hoặc chính sách vùng khác. Chuyển đổi request/response của provider tại adapter và giữ lỗi bên ngoài khỏi use case.

### Bước 7: Kiểm thử từng tầng

- Unit test use case bằng fake.
- Unit/contract test cho adapter tính phí cố định.
- Mapping test cho adapter đối tác bằng fake client.
- HTTP integration test cho client nếu có giao tiếp HTTP.
- Wiring test để bảo đảm Composition Root chọn đúng bean.

### Bước 8: Thay cấu hình và chạy lại

Chọn adapter thứ nhất rồi adapter thứ hai bằng cấu hình. Kiểm tra ứng dụng khởi động, use case được tiêm đúng bean và kết quả được chuyển về cùng kiểu ShippingQuote.

### Bước 9: Rà soát phụ thuộc còn sót

Tìm kiếm lại FixedRateShippingCalculator, PartnerQuoteResponse và các class provider trong package nghiệp vụ. Không để kiểu bên ngoài rò rỉ qua port hoặc vào use case.

### Bước 10: Ghi lại kết quả

Ghi implementation nào được chọn, test nào chứng minh hợp đồng và thay đổi nào cần thực hiện khi thêm provider thứ ba.

## 13. Tiêu chí nghiệm thu

Bài tập đạt yêu cầu khi:

- CalculateDeliveryForOrder chỉ phụ thuộc ShippingQuotePort.
- Use case không tự tạo adapter hoặc client.
- Fake có thể điều khiển kết quả và lỗi trong unit test.
- Unit test chứng minh request được chuyển đúng và kết quả được trả đúng.
- Ít nhất hai implementation thật hoặc minh họa triển khai cùng port.
- Kiểu request/response của provider không xuất hiện trong hợp đồng nội bộ.
- Adapter chịu trách nhiệm mapping và chuyển lỗi.
- Composition Root chọn một implementation rõ ràng.
- Thay đổi cấu hình không yêu cầu sửa use case.
- Contract test xác minh các cam kết chung.
- Integration test kiểm tra các chi tiết giao tiếp mà fake không thể chứng minh.

Một bài tập chưa đạt nếu chỉ tạo interface nhưng use case vẫn tự khởi tạo class cụ thể, nếu fake trả dữ liệu mặc định che lỗi, hoặc nếu adapter mới buộc consumer import model của nhà cung cấp.

## 14. Các tình huống mở rộng

Sau khi hoàn thành phiên bản cơ bản, hãy thử các tình huống sau:

**Thêm provider thứ ba.** Tạo RegionalShippingAdapter với quy tắc khác. Xác định adapter có thể đáp ứng cùng port không. Nếu cần thêm dữ liệu, hãy xem đó có thực sự là nhu cầu chung của consumer hay chỉ là chi tiết provider.

**Provider tạm ngừng.** Mô phỏng timeout, rate limit và response lỗi. Xác định lỗi nào có thể retry, lỗi nào cần trả về cho caller và liệu có cần circuit breaker.

**Chuyển vùng theo cấu hình.** Nếu ứng dụng dùng provider khác nhau theo quốc gia, đặt lựa chọn trong một ShippingQuoteRouter hoặc policy riêng. Không đưa điều kiện vùng vào use case nếu đó là quyết định triển khai. Nếu lựa chọn provider phản ánh chính sách nghiệp vụ, hãy biểu diễn rõ chính sách và test riêng.

**Thay đổi hợp đồng.** Thêm trường serviceLevel vào request. Xác định implementation nào cần thay đổi, cách xử lý mặc định và test nào phát hiện adapter không hỗ trợ capability mới.

**Kiểm tra khả năng thay thế.** Chạy cùng contract suite cho các adapter. Nếu một adapter không thể đáp ứng một hành vi bắt buộc, xem lại thiết kế port hoặc xác định capability riêng thay vì âm thầm trả kết quả giả.

## 15. Câu hỏi tự đánh giá

1. Vì sao việc tự tạo FixedRateShippingCalculator trong use case làm giảm khả năng thay implementation?
2. Port nên được định nghĩa theo nhu cầu của consumer hay theo API của provider? Vì sao?
3. Fake cần mô phỏng những semantics nào để unit test có giá trị?
4. Vì sao fake pass không chứng minh HTTP adapter serialize đúng request?
5. Mapping giữa ShippingQuoteRequest và PartnerQuoteRequest nên nằm ở đâu?
6. Nếu thêm provider thứ ba, những class nào cần thay đổi?
7. Làm thế nào bảo đảm chỉ một bean ShippingQuotePort được chọn?
8. Nếu provider trả về một trạng thái không được biết trước, adapter nên xử lý thế nào?
9. Khi nào khác biệt giữa các provider cho thấy port hiện tại quá rộng hoặc quá hẹp?
10. Test nào chứng minh wiring thực tế và test nào chỉ chứng minh logic use case?

## 16. Những lỗi dễ mắc khi thực hành

- **Tạo interface nhưng giữ new trong use case:** abstraction chưa kiểm soát được khởi tạo.
- **Đặt interface theo tên provider:** consumer vẫn phụ thuộc vào khái niệm của nhà cung cấp.
- **Đưa DTO bên ngoài vào port:** chi tiết tích hợp rò rỉ vào module nghiệp vụ.
- **Fake luôn trả một kết quả mặc định:** test quên cấu hình vẫn pass hoặc che lỗi.
- **Fake giả lập cả HTTP stack:** unit test phức tạp và không chứng minh adapter thật.
- **Chọn adapter trong use case:** điều kiện triển khai làm rối logic nghiệp vụ.
- **Tạo quá nhiều interface không có consumer độc lập:** tăng ceremony mà không tạo ranh giới có ích.
- **Không có contract test:** mỗi implementation có thể diễn giải cùng port theo cách khác.
- **Chỉ kiểm tra context có bean:** chưa chứng minh implementation đúng được chọn.
- **Không kiểm tra mapping và lỗi:** adapter trả kiểu đúng nhưng semantics sai.
- **Để provider client lọt vào domain/application:** module nghiệp vụ lại phụ thuộc hạ tầng.
- **Dùng fake làm fallback production:** ứng dụng có thể trả dữ liệu giả mà không ai nhận ra.

## 17. Checklist hoàn thành

- [ ] Đã xác định dependency cụ thể bị khóa trong use case.
- [ ] Port được đặt tại ranh giới thuộc về consumer.
- [ ] Port chỉ có những thao tác cần thiết.
- [ ] Use case nhận dependency qua constructor.
- [ ] Không còn khởi tạo adapter cụ thể bên trong use case.
- [ ] Fake có thể trả kết quả, ghi request và phát sinh lỗi xác định.
- [ ] Implementation cũ đã trở thành adapter của port.
- [ ] Adapter thứ hai chuyển đổi model bên ngoài tại biên.
- [ ] Có unit test cho use case bằng fake.
- [ ] Có test mapping/contract cho các adapter.
- [ ] Có integration test cho giao thức thật khi adapter sử dụng mạng hoặc hạ tầng.
- [ ] Composition Root chọn đúng một implementation theo cấu hình.
- [ ] Thay implementation không làm thay đổi use case.
- [ ] Không có kiểu provider lọt vào hợp đồng nội bộ.
- [ ] Các lỗi timeout, dữ liệu sai và trạng thái unknown được xử lý rõ.
- [ ] Đã ghi lại bằng chứng kiểm thử và quyết định thiết kế.

Thay triển khai bằng fake và adapter khác là cách kiểm tra trực tiếp chất lượng của một ranh giới liên kết lỏng. Fake giúp điều khiển hành vi của dependency để kiểm thử consumer; adapter khác chứng minh hợp đồng không bị gắn với một công nghệ hoặc nhà cung cấp duy nhất. Khi use case chỉ phụ thuộc vào port, mapping nằm ở adapter và Composition Root chịu trách nhiệm lắp ráp, nhóm có thể thay cách triển khai mà vẫn giữ nguyên hành vi nghiệp vụ đã cam kết.

