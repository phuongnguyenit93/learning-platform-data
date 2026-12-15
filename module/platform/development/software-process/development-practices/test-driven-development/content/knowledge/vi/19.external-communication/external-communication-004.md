# Phân biệt hành vi của ứng dụng với chi tiết của thư viện mạng

Ứng dụng thường cần gọi dịch vụ bên ngoài để lấy giá vận chuyển, kiểm tra thanh toán, tra cứu địa chỉ hoặc gửi thông báo. Trong Java, nhóm có thể dùng **java.net.http.HttpClient**, Spring WebClient, OkHttp hay một thư viện HTTP khác. Tuy nhiên, quy tắc nghiệp vụ của ứng dụng không nên phụ thuộc vào cách một thư viện tạo request, đọc response hoặc quản lý kết nối.

Trong Test-Driven Development (TDD), việc phân biệt hai phạm vi này giúp test bảo vệ đúng điều người dùng và hệ thống khác quan sát được. Test nghiệp vụ nên kiểm tra ứng dụng xử lý kết quả từ dịch vụ bên ngoài như thế nào. Test adapter nên kiểm tra cách ứng dụng chuyển yêu cầu nghiệp vụ thành giao tiếp mạng và ánh xạ phản hồi giao thức về kết quả mà ứng dụng hiểu được.

Nếu mọi test đều mock sâu các lớp của thư viện mạng, test dễ hỏng khi đổi thư viện hoặc refactor cách gửi request. Nếu mọi test đều gọi mạng thật, chúng chậm, khó lặp lại và dễ phụ thuộc vào trạng thái dịch vụ. Bài học này trình bày cách đặt ranh giới, viết test ở từng mức và kết hợp chúng trong chu trình Red–Green–Refactor.

## 1. Hai loại hành vi cần phân biệt

Một yêu cầu nghiệp vụ có thể đi qua nhiều lớp kỹ thuật. Ví dụ, khi khách hàng chọn giao hàng, ứng dụng cần lấy phí vận chuyển từ nhà cung cấp rồi cộng khoản phí đó vào tổng đơn hàng.

**Hành vi của ứng dụng** mô tả quy tắc mà ứng dụng phải thực hiện:

- Yêu cầu báo giá cho đúng điểm giao hàng và khối lượng đơn.
- Cộng phí vận chuyển hợp lệ vào tổng tiền.
- Không xác nhận đơn nếu không có phương án giao hàng phù hợp.
- Khi nhà cung cấp tạm thời không sẵn sàng, thông báo trạng thái có thể thử lại theo chính sách của ứng dụng.

**Chi tiết của thư viện mạng** mô tả cách giao tiếp được thực hiện:

- Tạo HTTP GET hoặc POST.
- Đặt URI, query parameter, header và body.
- Chuyển dữ liệu thành JSON hoặc giải mã JSON.
- Xử lý HTTP status code, timeout, kết nối bị đóng và lỗi parse.
- Quản lý connection pool, TLS, redirect và cơ chế retry ở tầng client.

Hai nhóm có liên quan nhưng không đồng nhất. Ứng dụng có thể cần “một báo giá vận chuyển hợp lệ”, còn thư viện mạng cần biết “gửi GET đến endpoint nào, với header nào và đọc status code nào”.

| Câu hỏi | Thuộc phạm vi nào? | Ví dụ test |
|---|---|---|
| Phí vận chuyển có được cộng vào tổng đơn không? | Hành vi ứng dụng | Tổng tiền bằng subtotal cộng phí vận chuyển |
| Địa chỉ giao hàng không được hỗ trợ thì đơn có bị từ chối không? | Hành vi ứng dụng | Kết quả nghiệp vụ là không thể giao hàng |
| Request có gửi đúng mã vùng trong query không? | Adapter mạng | URI được tạo đúng |
| Adapter có gửi token xác thực trong header không? | Adapter mạng | Header Authorization có giá trị đúng |
| HTTP 503 được chuyển thành lỗi nhà cung cấp tạm thời không? | Adapter mạng | Status được ánh xạ thành loại lỗi ổn định |
| TLS hoặc connection pool của thư viện có hoạt động đúng không? | Thư viện/hạ tầng | Dùng test của thư viện hoặc integration test phù hợp |

Khi viết test, hãy xác định trước câu hỏi cần trả lời. Điều đó quyết định ranh giới nào nên được giữ thật và phụ thuộc nào nên được thay thế.

## 2. Đặt một ranh giới ứng dụng cho dịch vụ bên ngoài

Một cách phổ biến là để phần ứng dụng phụ thuộc vào một interface mô tả nhu cầu nghiệp vụ, thường gọi là port. Adapter bên ngoài triển khai interface đó bằng thư viện mạng cụ thể.

Ví dụ, ứng dụng cần một báo giá vận chuyển:

~~~text
CheckoutService
      |
      v
ShippingRateProvider       <- Port của ứng dụng
      |
      v
ShippingRateHttpAdapter    <- Adapter kỹ thuật
      |
      v
HTTP transport / HTTP library
      |
      v
Nhà cung cấp vận chuyển
~~~

Port thể hiện khái niệm mà ứng dụng hiểu:

~~~java
public interface ShippingRateProvider {
    ShippingQuote quoteFor(DeliveryRequest request);
}

public record DeliveryRequest(
    String destinationPostalCode,
    int totalWeightGrams
) {}

public record ShippingQuote(
    long feeInCents,
    String serviceName
) {}
~~~

Interface không để lộ HTTP method, URI, header hay JSON. Đối tượng gọi chỉ cần yêu cầu báo giá và nhận kết quả theo mô hình ứng dụng.

CheckoutService sử dụng port:

~~~java
public final class CheckoutService {
    private final ShippingRateProvider shippingRates;

    public CheckoutService(ShippingRateProvider shippingRates) {
        this.shippingRates = shippingRates;
    }

    public CheckoutResult checkout(Cart cart, Address destination) {
        DeliveryRequest request = new DeliveryRequest(
            destination.postalCode(),
            cart.totalWeightGrams()
        );

        ShippingQuote quote = shippingRates.quoteFor(request);
        long total = cart.subtotalInCents() + quote.feeInCents();

        return new CheckoutResult(total, quote.serviceName());
    }
}
~~~

Đây là ví dụ rút gọn, giả định giỏ hàng và địa chỉ đã được xác thực trước đó, phí vận chuyển không âm và nhà cung cấp luôn trả về một báo giá hợp lệ. Trong ứng dụng thật, các điều kiện này cần được thể hiện bằng hợp đồng và test tương ứng.

Lợi ích chính là CheckoutService không biết nó đang được kết nối với WebClient, OkHttp hay HttpClient. Nó chỉ biết hợp đồng ShippingRateProvider.

## 3. Test hành vi ứng dụng bằng fake hoặc stub

Khi kiểm tra CheckoutService, mục tiêu là xác minh quy tắc cộng phí và xử lý kết quả báo giá. Không cần tạo HTTP request thật hoặc mock các lớp nội bộ của thư viện mạng.

Một fake đơn giản có thể trả về báo giá xác định:

~~~java
final class FixedShippingRateProvider implements ShippingRateProvider {
    private final ShippingQuote quote;

    FixedShippingRateProvider(ShippingQuote quote) {
        this.quote = quote;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        return quote;
    }
}
~~~

Test kiểm tra tổng tiền:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void addsShippingFeeToCartSubtotal() {
        ShippingRateProvider provider =
            new FixedShippingRateProvider(
                new ShippingQuote(3_500L, "Standard")
            );
        CheckoutService service = new CheckoutService(provider);
        Cart cart = CartTestData.withSubtotalAndWeight(20_000L, 1_200);
        Address destination = Address.withPostalCode("700000");

        CheckoutResult result = service.checkout(cart, destination);

        assertEquals(23_500L, result.totalInCents());
        assertEquals("Standard", result.shippingServiceName());
    }
}
~~~

Test này xác minh hành vi ứng dụng: subtotal 20.000 cộng phí vận chuyển 3.500 thành 23.500. Fake cung cấp một báo giá hợp lệ để test không phụ thuộc vào mạng.

Nếu cần xác minh CheckoutService yêu cầu báo giá cho đúng dữ liệu, có thể dùng fake ghi lại request. Việc kiểm tra này vẫn ở mức hợp đồng của ứng dụng: CheckoutService phải yêu cầu báo giá dựa trên địa chỉ và giỏ hàng đang xử lý.

Không cần kiểm tra CheckoutService có tạo một HttpRequest hay gọi một phương thức cụ thể của HttpClient. Đó là trách nhiệm của adapter.

## 4. Để adapter chuyển đổi giữa mô hình ứng dụng và HTTP

Adapter là nơi hiểu cả hai phía: port nghiệp vụ và giao thức bên ngoài. Nó chuyển DeliveryRequest thành request mạng, rồi ánh xạ response thành ShippingQuote hoặc lỗi có ý nghĩa với ứng dụng.

Một adapter có thể có cấu trúc:

~~~java
public final class ShippingRateHttpAdapter implements ShippingRateProvider {
    private final HttpTransport transport;
    private final ShippingResponseParser parser;
    private final URI baseUri;

    public ShippingRateHttpAdapter(
        HttpTransport transport,
        ShippingResponseParser parser,
        URI baseUri
    ) {
        this.transport = transport;
        this.parser = parser;
        this.baseUri = baseUri;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        URI uri = baseUri.resolve(
            "/rates?postalCode=" + encode(request.destinationPostalCode())
                + "&weightGrams=" + request.totalWeightGrams()
        );

        TransportResponse response = transport.get(uri);

        if (response.statusCode() == 404) {
            throw new ShippingUnavailableException();
        }
        if (response.statusCode() == 429 || response.statusCode() >= 500) {
            throw new ShippingProviderUnavailableException();
        }
        if (response.statusCode() != 200) {
            throw new ShippingProviderResponseException(response.statusCode());
        }

        return parser.parseQuote(response.body());
    }

    private String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
~~~

Các kiểu HttpTransport, TransportResponse, ShippingResponseParser và các ngoại lệ là abstraction minh họa của ứng dụng. Adapter cần bổ sung import, xử lý lỗi parse, timeout, status code và quy tắc mã hóa theo hợp đồng nhà cung cấp thực tế. Đoạn mã minh họa tập trung vào việc đặt logic chuyển đổi ở một nơi.

Transport có thể là một interface nhỏ bao quanh thư viện HTTP:

~~~java
public interface HttpTransport {
    TransportResponse get(URI uri);
}

public record TransportResponse(int statusCode, String body) {}
~~~

Trong production, implementation của HttpTransport dùng thư viện đã chọn để thực hiện request. Trong test adapter, ta có thể thay nó bằng stub hoặc fake để kiểm soát status code và body. Nhờ vậy, test adapter không cần mở socket hoặc gọi nhà cung cấp thật.

Không phải dự án nào cũng cần thêm một lớp transport riêng. Nếu adapter có thể kiểm thử rõ ràng với một HTTP client test seam hiện có, hãy tái sử dụng cơ chế đó. Chỉ tạo abstraction nhỏ khi nó giúp kiểm soát phụ thuộc và tránh kéo chi tiết thư viện vào phần nghiệp vụ.

## 5. Test adapter: xác minh request và ánh xạ response

Adapter có trách nhiệm chuyển đúng dữ liệu ứng dụng thành giao thức bên ngoài. Vì vậy, test adapter có thể kiểm tra:

- HTTP method và URI.
- Query parameter hoặc path parameter.
- Header cần thiết, chẳng hạn Accept hoặc Authorization.
- Body và định dạng serialization.
- Cách ánh xạ status code thành kết quả hoặc lỗi của ứng dụng.
- Cách xử lý body rỗng, sai định dạng hoặc thiếu trường bắt buộc.

Ví dụ, một fake transport ghi lại URI và trả về response đã định trước:

~~~java
final class RecordingHttpTransport implements HttpTransport {
    private URI lastUri;
    private final TransportResponse response;

    RecordingHttpTransport(TransportResponse response) {
        this.response = response;
    }

    @Override
    public TransportResponse get(URI uri) {
        lastUri = uri;
        return response;
    }

    URI lastUri() {
        return lastUri;
    }
}
~~~

Test adapter xác minh request và mapping:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import org.junit.jupiter.api.Test;

class ShippingRateHttpAdapterTest {
    @Test
    void buildsRateRequestAndMapsSuccessfulResponse() {
        RecordingHttpTransport transport =
            new RecordingHttpTransport(
                new TransportResponse(
                    200,
                    """
                    {"feeInCents":3500,"serviceName":"Standard"}
                    """
                )
            );
        ShippingResponseParser parser = new JsonShippingResponseParser();
        ShippingRateHttpAdapter adapter = new ShippingRateHttpAdapter(
            transport,
            parser,
            URI.create("https://rates.example.test")
        );

        ShippingQuote quote =
            adapter.quoteFor(new DeliveryRequest("700000", 1_200));

        assertEquals(
            URI.create("https://rates.example.test/rates?postalCode=700000&weightGrams=1200"),
            transport.lastUri()
        );
        assertEquals(3_500L, quote.feeInCents());
        assertEquals("Standard", quote.serviceName());
    }
}
~~~

JsonShippingResponseParser là implementation minh họa của parser. Trong dự án thật, parser có thể dùng Jackson, Gson hoặc thư viện JSON khác. Test adapter xác minh JSON từ nhà cung cấp được chuyển thành ShippingQuote, nhưng không cần kiểm tra chi tiết nội bộ của parser hoặc thư viện JSON.

### Kiểm tra status code và lỗi

Mỗi status code có ý nghĩa theo hợp đồng của nhà cung cấp. Ví dụ:

| Phản hồi bên ngoài | Cách adapter có thể ánh xạ | Hành vi ứng dụng cần kiểm tra |
|---|---|---|
| 200 với báo giá hợp lệ | ShippingQuote | Tiếp tục tính tổng đơn |
| 404 không có tuyến giao | ShippingUnavailableException | Không xác nhận đơn nếu không có tuyến phù hợp |
| 429 bị giới hạn tốc độ | ShippingProviderUnavailableException hoặc lỗi retryable riêng | Thông báo tạm thời không lấy được báo giá |
| 500–599 | Lỗi nhà cung cấp tạm thời | Áp dụng chính sách thử lại hoặc từ chối tạm thời |
| 200 nhưng JSON sai | Lỗi phản hồi không hợp lệ | Không dùng dữ liệu báo giá sai |
| Timeout hoặc kết nối thất bại | Lỗi phụ thuộc không sẵn sàng | Không giả vờ đã có báo giá |

Các mã và cách ánh xạ ở đây là ví dụ. Hợp đồng thực tế cần xác định status nào có thể thử lại, status nào có nghĩa là không có dữ liệu và status nào cho thấy request không hợp lệ.

## 6. Không để HTTP status code trở thành quy tắc nghiệp vụ

HTTP status code mô tả kết quả giao tiếp, không phải lúc nào cũng mô tả đầy đủ ý nghĩa nghiệp vụ.

Ví dụ, nhà cung cấp trả 404 có thể có nghĩa “không có tuyến giao đến địa chỉ này”. Ứng dụng nên chuyển điều đó thành một kết quả miền như ShippingUnavailableException hoặc một kiểu kết quả NoShippingOption. CheckoutService không cần biết đó là HTTP 404.

Tương tự:

- HTTP 401/403 từ nhà cung cấp có thể là lỗi cấu hình credential của ứng dụng, không phải khách hàng không có quyền đặt hàng.
- HTTP 429 có thể là giới hạn tốc độ tạm thời, không phải lỗi dữ liệu người dùng.
- HTTP 503 có thể là dịch vụ tạm thời không sẵn sàng, không phải đơn hàng không hợp lệ.
- JSON thiếu trường fee có thể là phản hồi không tương thích, không phải phí vận chuyển bằng 0.

Đừng chuyển mọi lỗi mạng thành null, phí 0 hoặc một kết quả thành công mặc định. Điều đó có thể khiến ứng dụng xác nhận đơn với dữ liệu sai.

Một kiểu kết quả rõ ràng có thể dùng sealed interface:

~~~java
public sealed interface ShippingRateResult {
    record Available(ShippingQuote quote) implements ShippingRateResult {}
    record NoRoute() implements ShippingRateResult {}
    record TemporarilyUnavailable() implements ShippingRateResult {}
}
~~~

Hoặc adapter có thể ném các exception theo hợp đồng port. Dù chọn cách nào, hãy thống nhất một mô hình lỗi mà application layer hiểu được và test được độc lập với HTTP.

## 7. Test chính sách retry ở đúng tầng

Retry có thể thuộc nhiều tầng:

- HTTP client có thể retry một số lỗi kết nối theo cấu hình.
- Adapter có thể retry theo hợp đồng nhà cung cấp.
- Application service có thể quyết định có thử lại toàn bộ thao tác hay không.
- Hệ thống điều phối có thể lên lịch thử lại một công việc bất đồng bộ.

Không nên để test nghiệp vụ phụ thuộc vào số lần thư viện HTTP nội bộ thử kết nối, trừ khi số lần đó là một phần của hợp đồng vận hành đã được nhóm quy định.

Nếu ứng dụng có chính sách “thử lại tối đa hai lần khi nhà cung cấp tạm thời không sẵn sàng”, hãy đặt chính sách đó trong một lớp có thể kiểm thử:

~~~java
public final class RetryingShippingRateProvider
        implements ShippingRateProvider {
    private final ShippingRateProvider delegate;
    private final int maxAttempts;

    public RetryingShippingRateProvider(
        ShippingRateProvider delegate,
        int maxAttempts
    ) {
        this.delegate = delegate;
        this.maxAttempts = maxAttempts;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        ShippingProviderUnavailableException lastFailure = null;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return delegate.quoteFor(request);
            } catch (ShippingProviderUnavailableException exception) {
                lastFailure = exception;
            }
        }
        throw lastFailure;
    }
}
~~~

Đây là ví dụ đơn giản để minh họa nơi đặt chính sách; implementation thực tế cần bảo đảm maxAttempts lớn hơn 0, phân biệt lỗi có thể thử lại với lỗi vĩnh viễn, và có thể cần backoff cùng giới hạn thời gian.

Test cho retry có thể dùng stub đếm số lần gọi:

~~~java
@Test
void retriesTemporaryFailureAndReturnsLaterQuote() {
    SequenceShippingRateProvider provider =
        new SequenceShippingRateProvider(
            new ShippingProviderUnavailableException(),
            new ShippingQuote(3_500L, "Standard")
        );
    RetryingShippingRateProvider retrying =
        new RetryingShippingRateProvider(provider, 2);

    ShippingQuote quote =
        retrying.quoteFor(new DeliveryRequest("700000", 1_200));

    assertEquals(3_500L, quote.feeInCents());
    assertEquals(2, provider.callCount());
}
~~~

Test này kiểm tra chính sách ứng dụng đã quy định. Nếu retry được thực hiện hoàn toàn bởi thư viện HTTP, hãy kiểm tra cấu hình adapter và dùng test phù hợp với transport; không cần kéo chính sách đó vào test của CheckoutService.

## 8. TDD cho ranh giới mạng

TDD có thể phát triển port và adapter theo từng bước.

### Red — bắt đầu từ hành vi ứng dụng

Viết test cho CheckoutService: khi nhận báo giá 3.500 đồng, tổng đơn phải tăng đúng khoản đó. Ban đầu ShippingRateProvider chưa có implementation hoặc service chưa xử lý phí. Test thất bại vì hành vi còn thiếu.

### Green — triển khai logic ứng dụng tối thiểu

Tạo port ShippingRateProvider và inject vào CheckoutService. Dùng fake trong test để trả về báo giá cố định. Viết logic cộng phí cho đến khi test xanh.

### Refactor — làm rõ hợp đồng

Đặt tên cho DeliveryRequest và ShippingQuote, kiểm tra đơn vị tiền tệ, trọng lượng và điều kiện hợp lệ. Không đưa HttpRequest hoặc response JSON vào các kiểu dữ liệu nghiệp vụ.

### Red cho adapter

Viết test riêng: khi nhận DeliveryRequest, adapter phải tạo URI với đúng postal code và weight, sau đó chuyển JSON hợp lệ thành ShippingQuote. Test thất bại vì adapter chưa tồn tại hoặc mapping chưa đúng.

### Green và Refactor cho adapter

Triển khai adapter bằng thư viện mạng đã chọn. Dùng fake transport để kiểm soát status và body. Refactor phần mã hóa URI, parser và ánh xạ lỗi nếu cần, trong khi giữ test adapter xanh.

### Xác minh tích hợp

Cuối cùng, chạy test với server giả lập hoặc môi trường kiểm thử của nhà cung cấp để xác minh request/response thực tế, serialization, header và timeout. Không cần chạy mọi test nghiệp vụ qua mạng.

## 9. Các tầng test nên có

Một bộ test cân bằng có thể chia thành:

| Tầng | Thành phần thật | Thành phần thay thế | Điều được bảo vệ |
|---|---|---|---|
| Unit test nghiệp vụ | CheckoutService và đối tượng miền | ShippingRateProvider fake/stub | Quy tắc ứng dụng |
| Unit test adapter | ShippingRateHttpAdapter và parser | HttpTransport fake/stub | URI, header, status mapping, parse |
| Contract test | Adapter và server mô phỏng theo hợp đồng | Dịch vụ thật được thay bằng server test | Tương thích giao thức và schema |
| Integration test | Adapter, HTTP client và môi trường dịch vụ kiểm thử | Chỉ thay các phụ thuộc không thuộc phạm vi | Kết nối, timeout, TLS, serialization thực |
| End-to-end test | Luồng ứng dụng gần như đầy đủ | Ít test double hơn | Luồng người dùng từ đầu đến cuối |

Không phải dự án nào cũng cần đủ năm tầng cho mọi dịch vụ. Hãy chọn theo rủi ro và chi phí. Một adapter nhỏ có thể chỉ cần unit test mapping và một contract test. Một tích hợp thanh toán quan trọng có thể cần thêm môi trường sandbox và test end-to-end.

## 10. Những điều không nên kiểm tra trong test nghiệp vụ

Trong test CheckoutService, tránh:

- Xác minh class cụ thể của HTTP client được khởi tạo.
- Kiểm tra URI, header hoặc JSON khi service chỉ gọi port nghiệp vụ.
- Mock phương thức nội bộ của adapter mạng.
- Dựa vào exception riêng của thư viện HTTP trong application layer.
- Kiểm tra connection pool, TLS handshake hoặc redirect policy trong test nghiệp vụ.

Những chi tiết này thuộc adapter hoặc hạ tầng. Test nghiệp vụ nên kiểm tra kết quả mà ứng dụng cam kết.

Ngược lại, trong test adapter, cần kiểm tra đúng phần chuyển đổi giao thức. Không nên chỉ xác minh adapter gọi transport.get() mà không kiểm tra URI hoặc mapping response, vì như vậy test chưa bảo vệ hợp đồng mạng.

## 11. Tránh các sai lầm thường gặp

**Để thư viện mạng lan vào mã nghiệp vụ.** Nếu CheckoutService nhận HttpResponse hoặc ném IOException, application layer đã biết chi tiết giao thức. Hãy chuyển đổi ở adapter sang kiểu kết quả hoặc lỗi mà ứng dụng hiểu.

**Mock quá sâu thư viện HTTP.** Mock nhiều builder, request và response nội bộ khiến test phụ thuộc vào cấu trúc thư viện. Tạo một port nhỏ hoặc dùng transport test seam ở ranh giới adapter.

**Chỉ test nghiệp vụ bằng mock.** Nếu mọi cộng tác viên đều bị thay thế, test có thể không phát hiện lỗi ở implementation thật của parser hoặc policy. Bổ sung test riêng cho adapter và các policy.

**Chỉ test bằng mạng thật.** Điều này làm test chậm, khó tái lập và phụ thuộc dịch vụ ngoài. Giữ phần lớn test ở bộ nhớ; dành integration test cho hợp đồng giao tiếp.

**Nuốt lỗi mạng rồi trả kết quả mặc định.** Phí 0 hoặc trạng thái thành công giả có thể làm sai dữ liệu nghiệp vụ. Hãy ánh xạ lỗi rõ ràng.

**Trộn retry của client với retry nghiệp vụ.** Xác định tầng chịu trách nhiệm và test chính sách ở tầng đó. Tránh retry nhiều lớp gây nhân số request ngoài dự kiến.

**Kiểm tra chi tiết thư viện trong test sai tầng.** Đặt assertion về URI, status và serialization trong test adapter; đặt assertion về tổng đơn, trạng thái và thông báo trong test nghiệp vụ.

## 12. Quy trình thực hành

Khi thêm một tích hợp mạng mới:

1. Viết hành vi ứng dụng bằng ngôn ngữ nghiệp vụ, xác định kết quả thành công và lỗi.
2. Xác định port mô tả nhu cầu của ứng dụng, không chứa kiểu của thư viện mạng.
3. Viết unit test cho application service bằng fake hoặc stub.
4. Triển khai logic ứng dụng để test chuyển xanh.
5. Tạo adapter chịu trách nhiệm HTTP, serialization và ánh xạ lỗi.
6. Viết test adapter với transport giả để kiểm tra URI, header, body, status và parse.
7. Triển khai adapter bằng thư viện mạng được chọn.
8. Bổ sung contract hoặc integration test cho những rủi ro không thể xác minh bằng fake.
9. Refactor ranh giới và tên gọi, chạy lại test ở từng tầng.
10. Kiểm tra log và thông tin lỗi để bảo đảm không làm lộ chi tiết nội bộ cho người dùng.

## 13. Danh sách tự kiểm tra

- [ ] Hành vi ứng dụng được mô tả bằng thuật ngữ nghiệp vụ.
- [ ] Application layer phụ thuộc vào port thay vì class cụ thể của thư viện mạng.
- [ ] Request và response của nghiệp vụ không chứa HTTP type hoặc JSON DTO của nhà cung cấp.
- [ ] Unit test nghiệp vụ dùng fake/stub và không gọi mạng thật.
- [ ] Test adapter xác minh request, response mapping và lỗi giao thức.
- [ ] HTTP status code được chuyển thành kết quả/lỗi ổn định mà ứng dụng hiểu.
- [ ] Timeout, retry và lỗi parse có chính sách rõ ràng.
- [ ] Không dùng giá trị mặc định để che giấu lỗi mạng hoặc phản hồi không hợp lệ.
- [ ] Integration/contract test được dùng ở những ranh giới cần xác minh giao tiếp thật.
- [ ] Assertion nằm ở đúng tầng và không khóa test vào chi tiết triển khai không cần thiết.

Khi tách hành vi ứng dụng khỏi chi tiết của thư viện mạng, test có thể bảo vệ quy tắc nghiệp vụ mà không cần biết HTTP client được cài đặt ra sao. Port giữ cho application layer ổn định; adapter tập trung vào request, response và lỗi giao thức; integration test xác minh kết nối thật ở nơi cần thiết. Cách phân chia này giúp vòng Red–Green–Refactor nhanh, rõ và ít bị ảnh hưởng khi thư viện hoặc nhà cung cấp thay đổi.
