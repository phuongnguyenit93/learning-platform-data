# Dùng máy chủ giả để điều khiển phản hồi HTTP và lỗi truyền tải

Một thành phần gọi API bên ngoài cần xử lý nhiều tình huống: phản hồi thành công, lỗi HTTP, dữ liệu không hợp lệ, kết nối bị ngắt hoặc máy chủ phản hồi quá chậm. Nếu test luôn gọi dịch vụ thật, việc tạo các tình huống này rất khó kiểm soát. Dịch vụ có thể không khả dụng, dữ liệu thay đổi, giới hạn tốc độ được áp dụng hoặc một giao dịch thật vô tình được tạo ra.

Máy chủ giả (mock server) giải quyết vấn đề bằng cách mở một máy chủ HTTP cục bộ trong lúc test. Test chủ động cấu hình máy chủ trả về status code, header, body hoặc lỗi truyền tải theo kịch bản. HTTP client trong ứng dụng vẫn gửi request qua socket và xử lý response như khi giao tiếp với máy chủ thật. Nhờ vậy, ta có thể kiểm tra cách ứng dụng tạo request, đọc phản hồi và xử lý lỗi mà không phụ thuộc dịch vụ bên ngoài.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chương **Giao tiếp bên ngoài**. Mô-đun hướng dẫn thực hành Test-Driven Development theo chu trình Red–Green–Refactor, dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn.

## 1. Mock server là gì?

Mock server là một máy chủ thử nghiệm có thể được cấu hình để trả về phản hồi theo yêu cầu. Trong kiểm thử HTTP, nó thường chạy ngay trong tiến trình test hoặc như một tiến trình cục bộ riêng. Test trỏ HTTP client của ứng dụng đến địa chỉ máy chủ này thay vì URL của dịch vụ thật.

Ví dụ, một `CatalogClient` gọi `GET /products/42`. Test có thể yêu cầu máy chủ giả trả về:

- `200 OK` cùng JSON mô tả sản phẩm.
- `404 Not Found` khi sản phẩm không tồn tại.
- `503 Service Unavailable` để kiểm tra cách ứng dụng xử lý lỗi phía máy chủ.
- Một phản hồi có header hoặc body sai định dạng để kiểm tra xác thực và phân tích dữ liệu.
- Không có phản hồi hoặc kết nối bị ngắt để kiểm tra timeout và lỗi truyền tải.

Mock server là một dạng test double ở ranh giới mạng. Nó khác với mock object trong Mockito: thay vì thay thế một lời gọi phương thức bằng một đối tượng trong bộ nhớ, mock server nhận request HTTP thật qua giao thức và trả response HTTP hoặc mô phỏng sự cố kết nối. Vì vậy, test có thể kiểm tra thêm việc tạo URL, method, header, body, serialization, parsing và hành vi của HTTP client.

## 2. Khi nào nên dùng mock server?

Mock server đặc biệt hữu ích khi thành phần đang kiểm thử giao tiếp với REST API hoặc một dịch vụ HTTP khác và cần kiểm soát response một cách xác định.

| Nhu cầu kiểm thử | Cách mock server hỗ trợ |
|---|---|
| Kiểm tra request được tạo đúng | Ghi nhận method, path, query, header và request body |
| Kiểm tra phản hồi thành công | Trả status 2xx cùng JSON hoặc nội dung mẫu |
| Kiểm tra lỗi HTTP | Trả 4xx hoặc 5xx với header và body xác định |
| Kiểm tra lỗi truyền tải | Ngắt socket, không gửi response hoặc trì hoãn response |
| Kiểm tra timeout | Cố ý trì hoãn header hoặc body lâu hơn timeout của client |
| Kiểm tra retry | Trả các response khác nhau theo thứ tự request |
| Kiểm tra nhiều endpoint | Điều phối response theo method, path hoặc header |

Mock server phù hợp cho unit test mở rộng hoặc component test của HTTP adapter/client. Vì test sử dụng socket và HTTP stack thật của ứng dụng, nó thường có phạm vi lớn hơn unit test thuần túy nhưng vẫn nhẹ hơn integration test với dịch vụ thật.

Không cần dùng mock server cho mọi test. Nếu chỉ kiểm tra một hàm tính toán không giao tiếp mạng, hãy gọi hàm trực tiếp. Nếu cần xác minh SQL, transaction hoặc hợp đồng thực tế với nhà cung cấp, mock server không thay thế được integration test tương ứng.

## 3. Chọn công cụ: OkHttp MockWebServer

Trong ví dụ Java, ta dùng **MockWebServer** thuộc hệ sinh thái OkHttp. Thư viện này tạo máy chủ HTTP cục bộ, cho phép xếp hàng các response, cấu hình chính sách socket và đọc lại request đã nhận. Có thể kết hợp với JUnit 5 và `java.net.http.HttpClient` của JDK 11 trở lên.

Với Gradle Kotlin DSL, thêm các dependency trong cấu hình test:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

Với Maven, khai báo JUnit Jupiter và MockWebServer ở scope `test`:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
</dependency>
```

Các phiên bản trên là một cặp phiên bản minh họa. Dự án nên quản lý phiên bản thư viện theo quy ước build hiện có và dùng phiên bản tương thích với JDK, JUnit cùng OkHttp đang được sử dụng.

MockWebServer tự chọn cổng khả dụng khi gọi `start()`. Test lấy URL động từ `server.url(...)`, không hard-code một cổng như `8080`; cách này giảm xung đột khi nhiều test chạy trên cùng máy hoặc CI.

## 4. Tách địa chỉ dịch vụ thành một phụ thuộc có thể cấu hình

HTTP client của ứng dụng cần biết địa chỉ API. Hãy đưa base URI vào constructor hoặc cấu hình thay thế được trong test. Không nên để URL production nằm cố định bên trong lớp, vì khi đó test khó trỏ request đến máy chủ giả.

Ví dụ một client nhỏ dùng `java.net.http.HttpClient`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;

final class CatalogHttpClient {
    private final HttpClient httpClient;
    private final URI baseUri;
    private final Duration requestTimeout;

    CatalogHttpClient(HttpClient httpClient, URI baseUri, Duration requestTimeout) {
        this.httpClient = Objects.requireNonNull(httpClient);
        this.baseUri = Objects.requireNonNull(baseUri);
        this.requestTimeout = Objects.requireNonNull(requestTimeout);
    }

    HttpResponse<String> getProduct(String productId)
            throws IOException, InterruptedException {
        URI uri = baseUri.resolve("products/" + productId);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(requestTimeout)
                .header("Accept", "application/json")
                .GET()
                .build();

        return httpClient.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

Client nhận `HttpClient`, base URI và timeout từ bên ngoài. Trong môi trường production, ứng dụng truyền địa chỉ dịch vụ thật. Trong test, ta truyền URL của MockWebServer. Phương thức trả về `HttpResponse` để ví dụ tập trung vào giao tiếp HTTP; trong một ứng dụng hoàn chỉnh, adapter có thể chuyển status code thành kiểu kết quả miền nghiệp vụ hoặc ngoại lệ theo hợp đồng của ứng dụng.

Đường dẫn `products/` được resolve tương đối với base URI kết thúc bằng dấu `/`, ví dụ `http://127.0.0.1:port/`. Với API thực tế, cần mã hóa path segment và query parameter đúng cách, tránh nối chuỗi tùy tiện khi dữ liệu có dấu cách, dấu `/`, `?` hoặc ký tự đặc biệt.

## 5. Khởi tạo và dọn dẹp mock server trong JUnit

Mỗi test nên có máy chủ riêng hoặc trạng thái máy chủ được reset rõ ràng. JUnit 5 cung cấp `@BeforeEach` để khởi động máy chủ trước mỗi test và `@AfterEach` để giải phóng socket sau khi test kết thúc.

```java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;

class CatalogHttpClientTest {
    private MockWebServer server;
    private CatalogHttpClient catalogClient;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        catalogClient = new CatalogHttpClient(
                httpClient,
                server.url("/").uri(),
                Duration.ofSeconds(2)
        );
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }
}
```

`server.start()` khởi động listener trên cổng khả dụng; `server.url("/").uri()` cung cấp base URI tương ứng. `shutdown()` đóng server và socket. Nếu bỏ qua bước dọn dẹp, test có thể để lại cổng đang mở, làm rò rỉ tài nguyên hoặc gây lỗi ở lần chạy tiếp theo.

Trong ví dụ tiếp theo, các phương thức test được đặt bên trong lớp `CatalogHttpClientTest` ở trên. Mỗi test xếp hàng response trước khi gọi client. MockWebServer sẽ trả các response theo thứ tự request nhận được.

## 6. Điều khiển phản hồi HTTP thành công

`MockResponse` cho phép thiết lập status code, header và body. Ví dụ, kiểm tra client lấy sản phẩm thành công và gửi request đúng:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void getsProduct_whenServerReturnsJson() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"42\",\"name\":\"Keyboard\"}"));

    var response = catalogClient.getProduct("42");

    assertEquals(200, response.statusCode());
    assertTrue(response.body().contains("Keyboard"));

    RecordedRequest request = server.takeRequest(1, TimeUnit.SECONDS);
    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/products/42", request.getPath());
    assertEquals("application/json", request.getHeader("Accept"));
}
```

Test xác nhận hai phía của giao tiếp:

- **Response:** client nhận status `200` và body chứa dữ liệu mong đợi.
- **Request:** server ghi nhận method `GET`, path `/products/42` và header `Accept`.

`takeRequest(1, TimeUnit.SECONDS)` chờ request trong khoảng thời gian giới hạn và trả về `null` nếu không nhận được request. Vì vậy, `assertNotNull` giúp báo lỗi rõ ràng khi client không gửi request. Dùng thời hạn chờ hữu hạn để test không treo vô thời hạn.

Nếu request có JSON body, có thể đọc `request.getBody().readUtf8()` để xác minh nội dung. Nếu có query parameter, kiểm tra `getPath()` hoặc dùng parser URL phù hợp để xác nhận từng tham số. Không nên chỉ kiểm tra body response; request sai URL hoặc thiếu header cũng là lỗi tích hợp của client.

## 7. Điều khiển lỗi HTTP 4xx và 5xx

Lỗi HTTP là một response hợp lệ theo giao thức: server đã nhận request và trả status code. Nó khác với lỗi truyền tải, khi client không nhận được response hoàn chỉnh.

Ví dụ kiểm tra `404 Not Found`:

```java
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void receivesNotFound_whenProductDoesNotExist() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(404)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"PRODUCT_NOT_FOUND\"}"));

    var response = catalogClient.getProduct("missing");

    assertEquals(404, response.statusCode());
    assertTrue(response.body().contains("PRODUCT_NOT_FOUND"));
}
```

Có thể dùng cách tương tự cho `400`, `401`, `403`, `409`, `429`, `500` hoặc `503`, tùy hợp đồng API. Hãy chọn các status có ý nghĩa đối với client:

| Status | Tình huống có thể kiểm tra |
|---|---|
| `400 Bad Request` | Request không hợp lệ hoặc thiếu trường bắt buộc |
| `401 Unauthorized` | Token thiếu, hết hạn hoặc không hợp lệ |
| `403 Forbidden` | Người gọi đã xác thực nhưng không có quyền |
| `404 Not Found` | Tài nguyên không tồn tại |
| `409 Conflict` | Trạng thái tài nguyên xung đột với thao tác |
| `429 Too Many Requests` | Nhà cung cấp giới hạn tần suất request |
| `500 Internal Server Error` | Server gặp lỗi nội bộ |
| `503 Service Unavailable` | Dịch vụ tạm thời không sẵn sàng |

Không giả định rằng mọi status 4xx hoặc 5xx đều phải được retry. Retry cần dựa trên hợp đồng, tính idempotent của thao tác, `Retry-After` nếu có và chính sách của ứng dụng. Đặc biệt, không tự retry một thao tác tạo giao dịch hoặc thu tiền nếu chưa có cơ chế bảo đảm không tạo tác dụng phụ trùng lặp.

Trong ví dụ `CatalogHttpClient`, `HttpClient.send` trả về `HttpResponse` kể cả khi status là `404` hoặc `503`. Nếu ứng dụng muốn biến các status đó thành ngoại lệ, logic chuyển đổi cần được cài đặt ở adapter và có test riêng. Đừng nhầm một response `503` với `IOException`.

## 8. Mô phỏng lỗi truyền tải bằng cách ngắt kết nối

Lỗi truyền tải xảy ra khi request không nhận được một response HTTP hoàn chỉnh. Ví dụ: server đóng socket đột ngột, kết nối bị reset hoặc mạng không thể hoàn thành trao đổi.

MockWebServer có `SocketPolicy` để điều khiển hành vi socket. Với `DISCONNECT_AFTER_REQUEST`, server đọc request rồi ngắt kết nối trước khi gửi response:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void reportsTransportFailure_whenServerDisconnectsAfterRequest() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));

    assertThrows(IOException.class,
            () -> catalogClient.getProduct("42"));
}
```

Với `java.net.http.HttpClient`, việc kết nối bị ngắt trước khi nhận response thường được biểu diễn bằng `IOException`. Test kiểm tra loại lỗi theo hợp đồng mà adapter công khai; nếu adapter bọc `IOException` thành một ngoại lệ miền riêng, hãy assertion ngoại lệ miền đó.

Có thể dùng các socket policy khác để kiểm tra tình huống ngắt ở giai đoạn khác của request hoặc response. Chỉ chọn chính sách mà test cần, và tránh phụ thuộc vào chi tiết socket không liên quan đến hợp đồng của client.

## 9. Mô phỏng timeout bằng response bị trì hoãn

Timeout khác với lỗi HTTP. Server có thể vẫn hoạt động nhưng phản hồi quá chậm so với giới hạn mà client chấp nhận. MockWebServer có thể trì hoãn việc gửi header bằng `setHeadersDelay`.

```java
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;

import java.net.http.HttpClient;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void timesOut_whenResponseHeadersArriveTooLate() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));

    CatalogHttpClient shortTimeoutClient = new CatalogHttpClient(
            HttpClient.newHttpClient(),
            server.url("/").uri(),
            Duration.ofMillis(200)
    );

    assertThrows(HttpTimeoutException.class,
            () -> shortTimeoutClient.getProduct("42"));
}
```

Trong ví dụ, client có timeout 200 ms trong khi server trì hoãn header 2 giây. `HttpRequest.timeout` của JDK HTTP client giới hạn thời gian chờ cho request; khi hết hạn, client ném `HttpTimeoutException` (một dạng `IOException`).

Timeout test phụ thuộc vào lịch chạy của hệ điều hành và máy CI. Hãy tạo khoảng cách đủ lớn giữa timeout và độ trễ mô phỏng, tránh dùng các giá trị sát nhau như 100 ms và 120 ms. Không dùng `Thread.sleep` trong test để chờ server; cấu hình delay trên mock server và đặt timeout hữu hạn ở client. Sau test, luôn shutdown server để giải phóng kết nối còn chờ.

## 10. Trả response theo điều kiện bằng Dispatcher

Khi một test cần nhiều endpoint hoặc response phụ thuộc vào request, `enqueue` theo thứ tự có thể không đủ rõ. MockWebServer hỗ trợ `Dispatcher`, cho phép quyết định response dựa trên `RecordedRequest`.

```java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (request != null
                && "GET".equals(request.getMethod())
                && "/health".equals(request.getPath())) {
            return new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok");
        }

        if (request != null
                && "GET".equals(request.getMethod())
                && "/products/42".equals(request.getPath())) {
            return new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"42\"}");
        }

        return new MockResponse().setResponseCode(404);
    }
});
```

Dispatcher hữu ích khi client gọi nhiều endpoint hoặc khi response cần phụ thuộc vào header, query hoặc body. Giữ điều kiện điều phối đơn giản và dễ đọc. Nếu test chỉ cần một response cho một request, `enqueue` thường ngắn gọn hơn.

## 11. Kiểm tra retry và nhiều lần gọi

Nếu yêu cầu quy định client retry một số lỗi tạm thời, có thể xếp hàng nhiều response theo thứ tự. Ví dụ, request đầu nhận `503`, request tiếp theo nhận `200`. Sau khi gọi client, test kiểm tra kết quả cuối và số request đã được gửi.

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"id\":\"42\"}"));

// retryingClient là client của dự án có chính sách retry đã được cấu hình.
var response = retryingClient.getProduct("42");
assertEquals(200, response.statusCode());

// Sau lời gọi, kiểm tra các request đã được ghi nhận.
RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("/products/42", first.getPath());
assertEquals("/products/42", second.getPath());
```

Đoạn trên minh họa cách quan sát hai request; nó không tự tạo chính sách retry. Client phải được cài đặt và cấu hình retry theo yêu cầu riêng. Test cần kiểm tra số lần gọi tối đa, khoảng chờ nếu thuộc hợp đồng, status nào được retry và điều kiện dừng. Với thao tác không idempotent như tạo đơn hoặc thu tiền, chỉ retry khi API có cơ chế idempotency hoặc hợp đồng bảo đảm an toàn.

## 12. Phân biệt các loại lỗi để viết assertion phù hợp

Một client HTTP thường gặp ít nhất ba nhóm kết quả khác nhau:

| Nhóm | Ví dụ | Cách mock | Cách kiểm tra |
|---|---|---|---|
| Response HTTP thành công | `200`, `201`, `204` | `setResponseCode` cùng header/body | Status, body, dữ liệu được phân tích |
| Response HTTP lỗi | `400`, `404`, `429`, `500`, `503` | Trả status lỗi và body tương ứng | Mã lỗi, thông điệp, trạng thái miền hoặc chính sách retry |
| Lỗi truyền tải | Disconnect, timeout, kết nối bị reset | `SocketPolicy`, delay hoặc không trả response | Ngoại lệ mạng, timeout, trạng thái fallback hoặc retry |

Một response `503` vẫn là response HTTP; server đã trả lời. Một disconnect trước khi có response không có status code để assertion. Phân biệt hai nhóm này giúp thiết kế API xử lý lỗi rõ ràng và tránh bắt mọi ngoại lệ rồi chuyển thành cùng một thông báo chung.

Ngoài ra còn có lỗi phân tích nội dung: server trả `200` nhưng body sai JSON hoặc thiếu trường bắt buộc. Đây là response HTTP thành công ở tầng giao thức nhưng thất bại ở tầng dữ liệu. Hãy dùng body không hợp lệ để kiểm tra parser và xác nhận adapter trả lỗi dữ liệu theo hợp đồng.

## 13. Kết hợp mock server với chu trình Red–Green–Refactor

Mock server hỗ trợ TDD bằng cách cho phép viết test trước khi hoàn thiện HTTP adapter:

1. **Red:** viết test cho một tình huống đã xác nhận, ví dụ client gửi `GET /products/42` và xử lý JSON `200`. Chạy test để thấy thiếu adapter hoặc hành vi chưa đúng.
2. **Green:** triển khai phần tối thiểu để tạo request và xử lý response. Dùng URL do mock server cung cấp thay cho địa chỉ dịch vụ thật.
3. **Refactor:** cải thiện cách tạo URI, cấu hình timeout, phân tích body hoặc xử lý lỗi mà vẫn giữ test đạt.
4. **Mở rộng trường hợp:** thêm test cho 404, 503, timeout, disconnect, body sai định dạng hoặc header bị thiếu theo hợp đồng API.
5. **Kiểm tra tích hợp thật ở tầng phù hợp:** giữ một số integration/contract test với môi trường thử nghiệm của nhà cung cấp để phát hiện sai lệch mà mock server không thể biết.

Mỗi vòng nên tập trung vào một hành vi. Không cần viết một test khổng lồ bao gồm thành công, mọi status lỗi, timeout và retry cùng lúc. Các test nhỏ cho biết chính xác tình huống nào đang thất bại.

## 14. Thực hành tốt khi dùng mock server

- **Dùng cổng động:** luôn lấy URL từ `server.url(...)`; không giả định một cổng cố định.
- **Khởi động và đóng server rõ ràng:** dùng `@BeforeEach` và `@AfterEach`, hoặc cấu trúc `try/finally` để bảo đảm shutdown ngay cả khi assertion thất bại.
- **Giữ trạng thái test độc lập:** tạo server mới hoặc reset queue/dispatcher cho mỗi test; không để response còn sót ảnh hưởng test kế tiếp.
- **Đặt timeout hữu hạn:** cả request và thao tác chờ request như `takeRequest` đều cần giới hạn thời gian.
- **Không dùng dịch vụ production:** test chỉ trỏ đến URL cục bộ; không dùng credential thật hoặc tạo giao dịch thật.
- **Xác minh request quan trọng:** kiểm tra method, path, query, header và body khi đó là một phần của hợp đồng.
- **Dùng response sát thực tế:** status, content type, cấu trúc body và lỗi nên phù hợp với tài liệu API.
- **Không tự động chấp nhận mọi response mới:** khi thay đổi fixture hoặc JSON mẫu, review diff và đối chiếu hợp đồng.
- **Không thay mọi integration test bằng mock server:** vẫn cần kiểm tra kết nối, xác thực, TLS, proxy, mapping và cấu hình với môi trường thật phù hợp.
- **Tránh chờ bằng sleep:** dùng delay do mock server cung cấp và timeout phía client để kiểm tra thời gian một cách xác định hơn.

Mock server thường chỉ lắng nghe trên loopback của máy chạy test và dùng cổng tạm. Hãy giữ cấu hình này, không mở server thử nghiệm ra mạng công cộng hoặc để nó tồn tại sau khi test kết thúc.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân hoặc hậu quả | Cách khắc phục |
|---|---|---|
| Hard-code URL hoặc cổng | Test xung đột cổng hoặc vô tình gọi dịch vụ thật | Inject base URI và lấy URL động từ server |
| Không shutdown server | Rò rỉ socket, cổng hoặc thread | Dùng `@AfterEach` và bảo đảm dọn dẹp |
| Nhầm `503` với lỗi kết nối | Xử lý status và exception sai nhánh | Phân biệt HTTP response với transport failure |
| Timeout test dùng độ trễ quá sát | Test chập chờn trên CI | Tạo khoảng cách đủ lớn giữa delay và timeout |
| Không xác minh request | Response đúng nhưng client có thể gửi sai path/header/body | Đọc `RecordedRequest` và assertion hợp đồng request |
| Dùng response không giống API thật | Test xanh nhưng adapter không tương thích | Dựa trên tài liệu API và fixture đã xác minh |
| Dùng mock server thay mọi kiểm thử tích hợp | Không phát hiện lỗi TLS, xác thực hoặc cấu hình thật | Bổ sung contract/integration test với môi trường thử nghiệm |
| Chia sẻ queue response giữa các test | Kết quả phụ thuộc thứ tự chạy | Tạo server mới hoặc reset trạng thái mỗi test |
| Retry thao tác không an toàn | Có thể tạo giao dịch hoặc đơn trùng lặp | Chỉ retry theo hợp đồng và cơ chế idempotency |

## 16. Checklist trước khi chấp nhận test HTTP dùng mock server

- [ ] SUT nhận base URI hoặc cấu hình endpoint từ bên ngoài, có thể trỏ đến mock server.
- [ ] Mock server dùng cổng động và được khởi động trước khi client gọi request.
- [ ] Response được cấu hình rõ status code, header và body cần kiểm tra.
- [ ] Test xác minh request method, path, query, header hoặc body khi cần.
- [ ] Response HTTP 4xx/5xx được phân biệt với lỗi truyền tải.
- [ ] Disconnect và timeout được mô phỏng bằng cơ chế của server, không dựa vào mạng ngẫu nhiên.
- [ ] Timeout của client và thao tác chờ request có giới hạn hữu hạn.
- [ ] Mỗi test độc lập về response queue và trạng thái máy chủ.
- [ ] Server luôn được shutdown sau test.
- [ ] Retry chỉ được kiểm tra khi chính sách và tính an toàn đã được xác nhận.
- [ ] Các hợp đồng phụ thuộc thật quan trọng vẫn có kiểm thử tích hợp hoặc contract test phù hợp.

Máy chủ giả cho phép điều khiển phản hồi HTTP và lỗi truyền tải trong điều kiện lặp lại được. Khi kết hợp MockWebServer với JUnit, nhóm có thể xác nhận cả request lẫn response, phân biệt lỗi HTTP với lỗi mạng, kiểm tra timeout và retry theo hợp đồng. Những test này tạo phản hồi nhanh trong chu trình Red–Green–Refactor, đồng thời bổ sung cho kiểm thử tích hợp với dịch vụ thật ở những ranh giới cần được xác minh.
