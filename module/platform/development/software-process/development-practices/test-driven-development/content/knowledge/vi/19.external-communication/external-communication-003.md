# Kiểm thử yêu cầu gửi đi, nội dung phản hồi và ánh xạ lỗi

Một ứng dụng thường phải trao đổi với dịch vụ bên ngoài để lấy dữ liệu, tạo giao dịch, gửi thông báo hoặc thực hiện một nghiệp vụ khác. Khi gọi dịch vụ đó, phần mềm tạo **yêu cầu gửi đi** (*outbound request*), nhận **phản hồi** (*response*) rồi chuyển kết quả kỹ thuật thành dữ liệu hoặc lỗi mà phần nghiệp vụ hiểu được. Nếu chỉ kiểm tra rằng một phương thức đã gọi HTTP client, ta chưa biết yêu cầu có đúng hợp đồng, nội dung phản hồi có được đọc đúng hay lỗi có được ánh xạ đúng hay không.

Trong Test-Driven Development (TDD), cần mô tả những điều quan sát được ở ranh giới giao tiếp: phương thức, URI, query, header, body, dữ liệu trả về, cách xử lý status code và tác động khi mạng hoặc dịch vụ thất bại. Viết kiểm thử trước giúp làm rõ hợp đồng của adapter, tạo phản hồi nhanh bằng test double và phát hiện thay đổi giao thức trước khi chúng lan vào logic nghiệp vụ.

## Ranh giới giao tiếp bên ngoài

Một thành phần tích hợp thường nằm giữa nghiệp vụ và giao thức của nhà cung cấp. Phần nghiệp vụ nên yêu cầu điều nó cần, ví dụ `createQuote(command)`, trong khi adapter chịu trách nhiệm chuyển yêu cầu thành HTTP, đọc phản hồi và ánh xạ lỗi.

```mermaid
flowchart LR
    A[Use case / nghiệp vụ] --> B[Gateway hoặc client ứng dụng]
    B --> C[HTTP request]
    C --> D[Dịch vụ bên ngoài]
    D --> E[HTTP response]
    E --> F[Kiểm tra status và nội dung]
    F --> G[Dữ liệu hoặc lỗi ứng dụng]
    G --> A
```

Ranh giới này giúp tách hai loại trách nhiệm:

- **Nghiệp vụ:** quyết định khi nào cần gọi dịch vụ, dữ liệu nào cần gửi và kết quả nào được chấp nhận.
- **Tích hợp:** xây dựng request đúng giao thức, giải mã response, xử lý status, timeout, lỗi mạng và chuyển đổi lỗi kỹ thuật thành lỗi ứng dụng.

Kiểm thử đơn vị cho nghiệp vụ có thể thay gateway bằng stub. Kiểm thử adapter cần xác nhận request và response ở ranh giới giao thức. Kiểm thử tích hợp với mock server hoặc sandbox xác nhận client HTTP, serialization và cấu hình thực tế phối hợp đúng.

## Những phần cần kiểm tra trong một outbound request

Một yêu cầu gửi đi có thể sai theo nhiều cách dù endpoint vẫn được gọi:

| Thành phần | Điều cần xác nhận | Ví dụ |
|---|---|---|
| HTTP method | Dùng đúng thao tác theo hợp đồng. | `POST` để tạo báo giá, `GET` để đọc tài nguyên. |
| URI và path | Đúng host, phiên bản API và tài nguyên. | `/v1/quotes`. |
| Query parameter | Tên, giá trị, mã hóa và cách xử lý giá trị tùy chọn. | `?locale=vi-VN`. |
| Header | Các header bắt buộc và giá trị phù hợp. | `Accept`, `Content-Type`, `Authorization`, request ID. |
| Body | Schema, tên trường, kiểu dữ liệu, đơn vị và giá trị. | `orderId`, `destination`, `items`. |
| Encoding | Charset và định dạng đúng. | JSON UTF-8. |
| Authentication | Token hoặc chữ ký được truyền theo hợp đồng. | `Authorization: Bearer ...`. |
| Idempotency | Khóa ổn định cho thao tác có thể được thử lại. | `Idempotency-Key` khi tạo giao dịch. |
| Timeout | Giới hạn thời gian kết nối và phản hồi. | Không chờ vô hạn khi đối tác ngừng đáp ứng. |

Không phải mọi request đều có body hoặc authentication header. Kiểm thử chỉ nên yêu cầu những trường thuộc hợp đồng của endpoint đang dùng. Với dữ liệu nhạy cảm, xác nhận token được gửi đúng nơi nhưng không in token thật vào log hoặc thông báo lỗi.

### Kiểm tra nội dung body theo ý nghĩa

Khi body là JSON, tránh so sánh chuỗi JSON nguyên văn nếu thứ tự thuộc tính không được cam kết. Hai chuỗi có thứ tự key khác nhau vẫn có thể biểu diễn cùng một đối tượng. Hãy parse JSON và kiểm tra tên trường, giá trị, kiểu và cấu trúc cần thiết.

Ví dụ, request tạo báo giá có thể chứa:

```json
{
  "orderId": "O-100",
  "destination": "HCM-01",
  "items": [
    { "sku": "SKU-1", "quantity": 2 },
    { "sku": "SKU-2", "quantity": 1 }
  ]
}
```

Các điểm cần kiểm tra gồm mã đơn, địa điểm, số dòng hàng, mã SKU và số lượng. Nếu hợp đồng yêu cầu số lượng là số nguyên dương, test nên bao gồm `0` và số âm để bảo đảm đầu vào không hợp lệ bị chặn trước khi gửi.

### URI encoding và query parameter

Không ghép chuỗi query thủ công khi giá trị có thể chứa dấu cách, dấu `&`, dấu `?` hoặc ký tự ngoài ASCII. Dùng URI builder hoặc cơ chế encode phù hợp để một giá trị không vô tình trở thành nhiều tham số. Test nên xác nhận URI sau khi parse hoặc kiểm tra query parameter đã giải mã, không chỉ tìm một đoạn chuỗi dễ trùng.

### Header và xác thực

`Accept` mô tả loại response client mong đợi; `Content-Type` mô tả định dạng body gửi đi. Hai header này có ý nghĩa khác nhau. Với JSON, thường dùng `application/json`. Token xác thực nên được lấy từ provider hoặc cấu hình được quản lý, không hard-code vào mã sản phẩm và không dùng token thật trong test.

Một kiểm thử có thể dùng token giả như `test-token` để xác nhận header được tạo đúng. Nếu token hết hạn hoặc nhà cung cấp trả 401/403, cần ánh xạ thành lỗi xác thực/cấu hình phù hợp; không biến lỗi đó thành “không tìm thấy” hoặc lỗi dữ liệu người dùng.

## Kiểm tra nội dung phản hồi

Response không chỉ gồm status code. Cần xem xét header, body, schema, charset và tính nhất quán giữa status với nội dung.

| Thành phần response | Câu hỏi kiểm thử |
|---|---|
| Status code | Thành công, không tìm thấy, từ chối, giới hạn tốc độ hay lỗi máy chủ? |
| `Content-Type` | Body có đúng định dạng được mong đợi không? |
| Body | Có đủ trường bắt buộc, kiểu dữ liệu và giá trị hợp lệ không? |
| Header bổ sung | Có `Retry-After`, request ID hoặc thông tin phiên bản cần dùng không? |
| Body rỗng | Endpoint có cho phép `204 No Content` hay body rỗng không? |
| Nội dung lỗi | Có mã lỗi ổn định để ánh xạ sang lỗi ứng dụng không? |

Ví dụ, một API tạo báo giá có thể trả `201 Created` cùng JSON chứa `quoteId`, `amount`, `currency` và `estimatedDays`. Nếu status là 201 nhưng body rỗng hoặc thiếu `quoteId`, client không có đủ dữ liệu để trả một báo giá hợp lệ. Đây là lỗi giao thức hoặc response không hợp lệ, không phải một báo giá có giá trị mặc định.

### Kiểm tra schema và miền giá trị

Không dừng ở việc JSON parse thành công. Hãy kiểm tra các trường bắt buộc và miền giá trị:

- ID không rỗng.
- Số tiền không âm và dùng đúng đơn vị đã thống nhất.
- Mã tiền tệ theo định dạng được hỗ trợ.
- Số ngày dự kiến không âm.
- Trường bắt buộc không bị thiếu hoặc `null`.
- Giá trị enum hoặc trạng thái thuộc tập được client hiểu.

Nếu API cho phép trường mở rộng, client có thể bỏ qua trường chưa biết nhưng vẫn phải kiểm tra những trường bắt buộc. Chính sách với trường lạ cần phù hợp khả năng tương thích của giao thức: client có thể cần tolerant với trường tùy chọn mới, nhưng không được âm thầm chấp nhận sai kiểu ở trường quan trọng.

### Status và body phải được diễn giải cùng nhau

Không nên parse mọi body như response thành công trước khi xem status. Một dịch vụ có thể trả JSON lỗi với status 422 hoặc HTML từ reverse proxy khi gặp lỗi 502. Hãy phân loại status trước, rồi parse phần body cần thiết cho loại phản hồi đó.

Tương tự, không nên coi mọi status 2xx đều có cùng ý nghĩa. `200 OK`, `201 Created`, `202 Accepted` và `204 No Content` có thể biểu diễn các trạng thái khác nhau. Client cần tuân theo hợp đồng cụ thể của endpoint, nhất là với thao tác bất đồng bộ.

## Ánh xạ lỗi kỹ thuật thành lỗi ứng dụng

Phần nghiệp vụ không nên phải hiểu mọi ngoại lệ của thư viện HTTP, driver hoặc SDK đối tác. Adapter nên chuyển lỗi giao thức thành một tập lỗi ứng dụng ổn định, có ý nghĩa.

| Tình huống từ đối tác | Ý nghĩa thường gặp | Lỗi ứng dụng có thể dùng |
|---|---|---|
| `400` hoặc `422` | Request bị từ chối do dữ liệu hoặc quy tắc phía đối tác. | `PartnerRequestRejectedException`. |
| `401` hoặc `403` | Token, chữ ký hoặc quyền truy cập không hợp lệ. | `PartnerAuthenticationException`. |
| `404` | Tài nguyên được yêu cầu không tồn tại theo hợp đồng endpoint. | `QuoteNotFoundException` hoặc lỗi not-found tương ứng. |
| `409` | Xung đột trạng thái hoặc idempotency key. | `PartnerConflictException`. |
| `429` | Bị giới hạn tốc độ. | `PartnerUnavailableException`, có thể kèm thời điểm thử lại. |
| `5xx` | Lỗi phía dịch vụ hoặc gateway. | `PartnerUnavailableException`. |
| Timeout/mất kết nối | Không nhận được phản hồi đáng tin cậy. | `PartnerUnavailableException`. |
| `2xx` nhưng body sai schema | Phản hồi vi phạm hợp đồng. | `PartnerProtocolException`. |
| Status không được hỗ trợ | Client không biết cách diễn giải. | `PartnerProtocolException`. |

Đây là cách phân loại phổ biến, không phải quy tắc cố định cho mọi API. Hãy dùng tài liệu của đối tác và hợp đồng ứng dụng để xác định chính xác. Ví dụ, 404 có thể có nghĩa tài nguyên không tồn tại, nhưng với một số endpoint cũng có thể là route sai hoặc phiên bản API không hợp lệ. Không nên ánh xạ chỉ dựa vào con số mà không hiểu ngữ nghĩa.

### Giữ nguyên nguyên nhân kỹ thuật

Khi bọc ngoại lệ, giữ nguyên `cause` để log và điều tra vẫn truy được nguyên nhân gốc. Tuy nhiên, không chuyển nguyên văn body lỗi, token, URL có secret hoặc thông tin nội bộ vào thông báo hiển thị cho người dùng.

Ví dụ:

```java
try {
    return transport.send(request);
} catch (IOException error) {
    throw new PartnerUnavailableException("Partner request failed", error);
}
```

Với `InterruptedException`, cần khôi phục trạng thái interrupt của thread trước khi chuyển thành lỗi ứng dụng hoặc truyền tiếp. Không nuốt interrupt vì nó có thể là tín hiệu hủy tác vụ từ tầng gọi.

### Phân biệt lỗi không tìm thấy và lỗi không thể truy cập

Nếu đối tác trả 404 theo hợp đồng, client có thể kết luận tài nguyên không tồn tại. Nếu kết nối timeout hoặc dịch vụ trả 503, client không biết tài nguyên có tồn tại hay không. Không chuyển timeout thành not-found hoặc danh sách rỗng. Việc giữ khác biệt này giúp nghiệp vụ quyết định có thể thử lại, thông báo người dùng hoặc dừng thao tác.

### Không retry mọi lỗi

Retry chỉ phù hợp với một số lỗi tạm thời và phải có giới hạn. 400/422 thường không cải thiện khi gửi lại cùng request; 401/403 cần sửa xác thực; lỗi schema có thể cần điều tra phiên bản API. Với 429, tuân theo `Retry-After` nếu có. Với 5xx hoặc timeout, cân nhắc retry có backoff, jitter và deadline.

Đặc biệt, timeout của một thao tác ghi không chứng minh thao tác chưa được thực hiện. Nếu server đã tạo giao dịch nhưng phản hồi bị mất, gửi lại có thể tạo tác dụng phụ trùng. Dùng idempotency key hoặc cơ chế truy vấn trạng thái trước khi retry những thao tác không tự idempotent.

## Ví dụ Java: adapter HTTP tạo báo giá

Ví dụ sau dùng Java 17, JUnit 5 và Jackson để minh họa cách kiểm thử request, response và ánh xạ lỗi. Để kiểm thử đơn vị, ta bọc việc gửi HTTP sau một interface `HttpTransport`, giúp test thay thế mạng thật bằng một stub có thể điều khiển.

### Kiểu dữ liệu và transport

```java
import java.net.URI;
import java.util.List;
import java.util.Map;

record QuoteLine(String sku, int quantity) {}

record QuoteCommand(String orderId, String destination, List<QuoteLine> items) {}

record Quote(String quoteId, int amountMinor, String currency, int estimatedDays) {}

record QuotePayload(String quoteId, int amountMinor, String currency, int estimatedDays) {}

record OutboundRequest(
        String method,
        URI uri,
        Map<String, String> headers,
        String body
) {}

record InboundResponse(
        int statusCode,
        Map<String, String> headers,
        String body
) {
    String header(String name) {
        return headers.entrySet().stream()
                .filter(entry -> entry.getKey().equalsIgnoreCase(name))
                .map(Map.Entry::getValue)
                .findFirst()
                .orElse(null);
    }
}

interface HttpTransport {
    InboundResponse send(OutboundRequest request)
            throws java.io.IOException, InterruptedException;
}

interface AccessTokenProvider {
    String token();
}
```

`OutboundRequest` và `InboundResponse` là mô hình giao tiếp tối giản cho ví dụ. Một adapter production có thể chuyển chúng thành `java.net.http.HttpRequest` và `HttpResponse`, hoặc dùng client thư viện khác. Việc bọc transport giúp unit test xác nhận dữ liệu trước và sau ranh giới mà không cần mở kết nối thật.

### Các lỗi ứng dụng

```java
class PartnerApiException extends RuntimeException {
    PartnerApiException(String message) {
        super(message);
    }

    PartnerApiException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PartnerRequestRejectedException extends PartnerApiException {
    PartnerRequestRejectedException(String code) {
        super("Partner rejected request: " + code);
    }
}

final class PartnerAuthenticationException extends PartnerApiException {
    PartnerAuthenticationException() {
        super("Partner authentication failed");
    }
}

final class PartnerConflictException extends PartnerApiException {
    PartnerConflictException(String code) {
        super("Partner reported a conflict: " + code);
    }
}

final class QuoteNotFoundException extends PartnerApiException {
    QuoteNotFoundException() {
        super("Quote was not found");
    }
}

final class PartnerUnavailableException extends PartnerApiException {
    PartnerUnavailableException(String message) {
        super(message);
    }

    PartnerUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PartnerProtocolException extends PartnerApiException {
    PartnerProtocolException(String message) {
        super(message);
    }

    PartnerProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Trong ứng dụng lớn, có thể đặt các lỗi này trong một package riêng và bổ sung thông tin như request ID hoặc mã lỗi đối tác. Chỉ đưa dữ liệu ổn định, an toàn vào lỗi ứng dụng; giữ body thô và thông tin nhạy cảm trong log được kiểm soát nếu cần điều tra.

### Client xây dựng request và ánh xạ response

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.util.Map;

final class PartnerQuoteClient {
    private final URI endpoint;
    private final HttpTransport transport;
    private final AccessTokenProvider tokenProvider;
    private final ObjectMapper mapper;

    PartnerQuoteClient(
            URI endpoint,
            HttpTransport transport,
            AccessTokenProvider tokenProvider,
            ObjectMapper mapper
    ) {
        this.endpoint = endpoint;
        this.transport = transport;
        this.tokenProvider = tokenProvider;
        this.mapper = mapper;
    }

    Quote createQuote(QuoteCommand command) {
        validate(command);

        String body;
        try {
            body = mapper.writeValueAsString(command);
        } catch (JsonProcessingException error) {
            throw new PartnerProtocolException("Cannot encode quote request", error);
        }

        OutboundRequest request = new OutboundRequest(
                "POST",
                endpoint,
                Map.of(
                        "Accept", "application/json",
                        "Content-Type", "application/json",
                        "Authorization", "Bearer " + tokenProvider.token()
                ),
                body
        );

        InboundResponse response;
        try {
            response = transport.send(request);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException("Partner request was interrupted", error);
        } catch (IOException error) {
            throw new PartnerUnavailableException("Partner could not be reached", error);
        }

        return mapResponse(response);
    }

    private Quote mapResponse(InboundResponse response) {
        int status = response.statusCode();

        if (status == 404) {
            throw new QuoteNotFoundException();
        }
        if (status == 400 || status == 422) {
            throw new PartnerRequestRejectedException(readErrorCode(response.body()));
        }
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException();
        }
        if (status == 409) {
            throw new PartnerConflictException(readErrorCode(response.body()));
        }
        if (status == 429 || status >= 500) {
            throw new PartnerUnavailableException("Partner is temporarily unavailable");
        }
        if (status != 200 && status != 201) {
            throw new PartnerProtocolException("Unexpected partner status: " + status);
        }

        String contentType = response.header("Content-Type");
        String mediaType = contentType == null
                ? ""
                : contentType.split(";", 2)[0].trim().toLowerCase(java.util.Locale.ROOT);
        if (!mediaType.equals("application/json") && !mediaType.endsWith("+json")) {
            throw new PartnerProtocolException("Partner response is not JSON");
        }
        if (response.body() == null || response.body().isBlank()) {
            throw new PartnerProtocolException("Partner response body is empty");
        }

        try {
            QuotePayload payload = mapper.readValue(response.body(), QuotePayload.class);
            if (payload == null) {
                throw new PartnerProtocolException("Partner response JSON is empty");
            }
            validate(payload);
            return new Quote(
                    payload.quoteId(),
                    payload.amountMinor(),
                    payload.currency(),
                    payload.estimatedDays()
            );
        } catch (JsonProcessingException error) {
            throw new PartnerProtocolException("Partner response JSON is invalid", error);
        }
    }

    private String readErrorCode(String body) {
        if (body == null || body.isBlank()) {
            return "REQUEST_REJECTED";
        }
        try {
            PartnerErrorPayload payload = mapper.readValue(body, PartnerErrorPayload.class);
            return payload.code() == null || payload.code().isBlank()
                    ? "REQUEST_REJECTED"
                    : payload.code();
        } catch (JsonProcessingException ignored) {
            return "REQUEST_REJECTED";
        }
    }

    private void validate(QuoteCommand command) {
        if (command == null
                || command.orderId() == null || command.orderId().isBlank()
                || command.destination() == null || command.destination().isBlank()
                || command.items() == null || command.items().isEmpty()) {
            throw new IllegalArgumentException("Invalid quote command");
        }
        boolean invalidItem = command.items().stream().anyMatch(item ->
                item == null || item.sku() == null || item.sku().isBlank()
                        || item.quantity() <= 0
        );
        if (invalidItem) {
            throw new IllegalArgumentException("Invalid quote item");
        }
    }

    private void validate(QuotePayload payload) {
        if (payload.quoteId() == null || payload.quoteId().isBlank()
                || payload.amountMinor() < 0
                || payload.currency() == null
                || !payload.currency().matches("[A-Z]{3}")
                || payload.estimatedDays() < 0) {
            throw new PartnerProtocolException("Partner response fields are invalid");
        }
    }
}

record PartnerErrorPayload(String code, String message) {}
```

Đoạn mã minh họa các quyết định quan trọng:

- Xác thực command trước khi gửi request.
- Serialize body và tạo header theo hợp đồng.
- Giữ timeout/mất kết nối khác với not-found.
- Phân loại status trước khi parse body thành công.
- Chỉ đọc mã lỗi ổn định từ error body, không đưa thông điệp thô của đối tác vào lỗi ứng dụng.
- Kiểm tra miền giá trị của response sau khi JSON parse thành công.

Trong production, cần bổ sung timeout ở HTTP client, giới hạn kích thước response, xử lý `Retry-After`, request ID, metrics và chính sách retry phù hợp. Nếu endpoint trả 202 hoặc 204, hãy xử lý theo hợp đồng riêng thay vì coi chúng là 200/201.

## Viết unit test cho request gửi đi

Một fake transport ghi lại request cuối cùng và trả response do test cấu hình. Nhờ đó, ta có thể kiểm tra method, URI, header và body mà không cần gửi mạng thật.

```java
import java.io.IOException;

final class StubHttpTransport implements HttpTransport {
    private InboundResponse response;
    private IOException failure;
    private OutboundRequest lastRequest;
    private int calls;

    void respondWith(InboundResponse response) {
        this.response = response;
    }

    void failWith(IOException failure) {
        this.failure = failure;
    }

    @Override
    public InboundResponse send(OutboundRequest request) throws IOException {
        calls++;
        lastRequest = request;
        if (failure != null) {
            throw failure;
        }
        return response;
    }

    OutboundRequest lastRequest() {
        return lastRequest;
    }

    int calls() {
        return calls;
    }
}
```

Kiểm thử request bằng cách parse body JSON thay vì so sánh chuỗi nguyên văn:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void sendsExpectedMethodHeadersAndJsonBody() throws Exception {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                201,
                java.util.Map.of("Content-Type", "application/json"),
                """
                {"quoteId":"Q-1","amountMinor":12000,
                 "currency":"VND","estimatedDays":2}
                """
        ));
        PartnerQuoteClient client = new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                mapper
        );

        client.createQuote(new QuoteCommand(
                "O-100",
                "HCM-01",
                List.of(new QuoteLine("SKU-1", 2))
        ));

        OutboundRequest request = transport.lastRequest();
        assertEquals("POST", request.method());
        assertEquals(
                URI.create("https://partner.example/v1/quotes"),
                request.uri()
        );
        assertEquals("application/json", request.headers().get("Accept"));
        assertEquals("application/json", request.headers().get("Content-Type"));
        assertEquals("Bearer test-token", request.headers().get("Authorization"));

        JsonNode body = mapper.readTree(request.body());
        assertEquals("O-100", body.get("orderId").asText());
        assertEquals("HCM-01", body.get("destination").asText());
        assertEquals(1, body.get("items").size());
        assertEquals("SKU-1", body.get("items").get(0).get("sku").asText());
        assertEquals(2, body.get("items").get(0).get("quantity").asInt());
        assertEquals(1, transport.calls());
    }
}
```

Kiểm thử này không chỉ xác nhận transport đã được gọi. Nó xác nhận request mang đúng method, URI, header và dữ liệu nghiệp vụ. Nếu serialization đổi tên `orderId` thành `orderID`, test sẽ phát hiện sai hợp đồng ngay cả khi HTTP client vẫn gửi thành công.

## Kiểm thử response thành công và nội dung

Response thành công cần được chuyển thành kiểu dữ liệu ứng dụng đúng. Hãy kiểm tra từng trường quan trọng, không chỉ xác nhận đối tượng khác `null`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientResponseTest {
    @Test
    void mapsSuccessfulJsonResponseToQuote() {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                201,
                java.util.Map.of("Content-Type", "application/json; charset=utf-8"),
                """
                {
                  "quoteId": "Q-1",
                  "amountMinor": 12000,
                  "currency": "VND",
                  "estimatedDays": 2
                }
                """
        ));
        PartnerQuoteClient client = new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                new ObjectMapper()
        );

        Quote quote = client.createQuote(
                new QuoteCommand("O-100", "HCM-01", java.util.List.of(
                        new QuoteLine("SKU-1", 2)
                ))
        );

        assertEquals(new Quote("Q-1", 12_000, "VND", 2), quote);
    }
}
```

Response có `Content-Type` chứa `application/json` và charset UTF-8 vẫn được chấp nhận. Kiểm thử xác nhận cả ID, số tiền, tiền tệ và thời gian dự kiến. Nếu một trường bị thiếu, sai kiểu hoặc nằm ngoài miền hợp lệ, client cần báo lỗi protocol thay vì trả một đối tượng thiếu dữ liệu.

### Kiểm thử response rỗng hoặc sai định dạng

Các trường hợp sau nên được xem xét riêng:

- Status 201 nhưng body rỗng.
- Status 200 nhưng `Content-Type` không phải JSON.
- JSON không hợp lệ hoặc bị cắt giữa chừng.
- Thiếu `quoteId` hoặc `currency`.
- `amountMinor` âm hoặc `estimatedDays` âm.
- Mã tiền tệ không đúng định dạng được hỗ trợ.
- Status 204 khi endpoint được kỳ vọng phải trả một quote.

Ví dụ kiểm tra body rỗng:

```java
assertThrows(
        PartnerProtocolException.class,
        () -> client.createQuote(command)
);
```

Test nên cấu hình transport trả đúng status và body đang muốn kiểm tra. Không cần dựng HTTP server thật cho mọi trường hợp parse; fake transport đủ để xác nhận logic ánh xạ response của adapter.

## Kiểm thử ánh xạ status code và error body

Với mỗi nhóm lỗi, tạo một response có status và body tương ứng. Kiểm tra lỗi ứng dụng được ném ra đúng loại. Với 400/422, nếu body có mã lỗi ổn định, có thể xác nhận mã đó được giữ lại để bên gọi quyết định.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientErrorMappingTest {
    private PartnerQuoteClient clientFor(int status, String body) {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                status,
                Map.of("Content-Type", "application/json"),
                body
        ));
        return new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                new ObjectMapper()
        );
    }

    @Test
    void mapsNotFoundToQuoteNotFound() {
        PartnerQuoteClient client = clientFor(404, "{\"code\":\"QUOTE_NOT_FOUND\"}");

        assertThrows(
                QuoteNotFoundException.class,
                () -> client.createQuote(validCommand())
        );
    }

    @Test
    void mapsValidationResponseAndPreservesSafeErrorCode() {
        PartnerQuoteClient client = clientFor(
                422,
                "{\"code\":\"DESTINATION_UNSUPPORTED\",\"message\":\"private detail\"}"
        );

        PartnerRequestRejectedException error = assertThrows(
                PartnerRequestRejectedException.class,
                () -> client.createQuote(validCommand())
        );

        assertEquals(
                "Partner rejected request: DESTINATION_UNSUPPORTED",
                error.getMessage()
        );
    }

    @Test
    void mapsServerErrorToUnavailable() {
        PartnerQuoteClient client = clientFor(503, "{\"code\":\"MAINTENANCE\"}");

        assertThrows(
                PartnerUnavailableException.class,
                () -> client.createQuote(validCommand())
        );
    }

    private QuoteCommand validCommand() {
        return new QuoteCommand(
                "O-100",
                "HCM-01",
                java.util.List.of(new QuoteLine("SKU-1", 1))
        );
    }
}
```

Trong ví dụ, message lỗi bên ngoài không được đưa nguyên văn vào exception; chỉ mã lỗi ổn định được giữ lại. Nếu mã lỗi có thể chứa dữ liệu nhạy cảm hoặc không được đảm bảo theo hợp đồng, hãy kiểm tra allowlist hoặc chuyển nó thành mã nội bộ đã chuẩn hóa.

Có thể dùng kiểm thử tham số để xác nhận nhiều status cùng ánh xạ vào một loại lỗi, ví dụ 429, 500, 502 và 503 đều trở thành `PartnerUnavailableException`. Tuy nhiên, giữ các test riêng khi mỗi status có chính sách khác nhau như `Retry-After` hoặc mã lỗi cụ thể.

## Kiểm thử lỗi mạng, timeout và ngắt tác vụ

HTTP client có thể ném lỗi trước khi nhận được response. Cần phân biệt lỗi mạng với status do server trả về:

- `IOException`: kết nối, đọc dữ liệu hoặc giao tiếp bị lỗi.
- Timeout: không nhận được phản hồi trong thời hạn cho phép; có thể được biểu diễn bằng subtype của `IOException` tùy client.
- `InterruptedException`: thread bị yêu cầu ngắt khi đang chờ.
- Response 503: đã nhận được phản hồi HTTP hợp lệ nhưng dịch vụ báo không sẵn sàng.

Kiểm thử có thể cấu hình stub transport ném `IOException` và xác nhận lỗi ứng dụng giữ nguyên nguyên nhân:

```java
IOException networkFailure = new IOException("Connection reset");
transport.failWith(networkFailure);

PartnerUnavailableException error = assertThrows(
        PartnerUnavailableException.class,
        () -> client.createQuote(command)
);

assertEquals(networkFailure, error.getCause());
```

Với `InterruptedException`, test cần xác nhận chính sách interrupt của thành phần. Nếu client khôi phục cờ interrupt rồi bọc lỗi, có thể kiểm tra `Thread.currentThread().isInterrupted()` và dọn trạng thái sau test để không ảnh hưởng test tiếp theo. Thông thường nên dùng thread riêng hoặc lưu/khôi phục trạng thái cẩn thận; không để một test làm bẩn thread dùng chung.

Không nên mô phỏng timeout bằng `Thread.sleep` dài. Fake transport có thể ném timeout trực tiếp để kiểm tra ánh xạ. Một kiểm thử tích hợp riêng có thể dùng mock server trì hoãn response để xác nhận timeout thật của HTTP client được cấu hình đúng.

## Xác thực request và response bằng mock server

Fake transport xác nhận logic của adapter nhưng không chứng minh thư viện HTTP thật serialize, gửi header, xử lý redirect, timeout hoặc đọc response đúng. Khi cần xác nhận giao tiếp thực tế, dùng mock HTTP server như WireMock hoặc MockWebServer:

1. Khởi động server thử nghiệm trên cổng động.
2. Cấu hình client trỏ đến base URL của server đó.
3. Đăng ký expectation cho method, path, query, header và body.
4. Cho server trả status, header và body cụ thể.
5. Gọi API nghiệp vụ của client.
6. Xác nhận kết quả ứng dụng và request server đã nhận.
7. Dừng server và giải phóng tài nguyên sau test.

Kiểm thử bằng mock server giúp phát hiện lỗi ở phần HTTP client thực, URI encoding, content type, charset, serializer và timeout. Nó vẫn không chứng minh đối tác thật tuân thủ hợp đồng; contract test hoặc sandbox của nhà cung cấp có thể bổ sung bằng chứng đó.

Không nên dùng endpoint production trong unit test. Dữ liệu, quyền và tác dụng phụ ở production có thể thay đổi hoặc gây giao dịch thật. Nếu cần sandbox, dùng thông tin xác thực riêng và dữ liệu thử nghiệm đã được cấp.

## Contract test và thay đổi phiên bản API

Contract test xác nhận client và provider hiểu cùng một hợp đồng. Với outbound integration, consumer có thể xác nhận request mà nó gửi và response mà nó cần nhận. Provider hoặc sandbox có thể xác nhận endpoint chấp nhận schema đó và trả đúng định dạng.

Những thay đổi dễ gây lỗi gồm:

- Đổi tên trường JSON hoặc chuyển kiểu số thành chuỗi.
- Đổi path, method hoặc tên query parameter.
- Thay status code khi thành công hoặc khi không tìm thấy.
- Thay cấu trúc error body hoặc mã lỗi.
- Thêm trường bắt buộc mà client cũ chưa gửi.
- Thay cách tính đơn vị tiền, timezone hoặc định dạng ngày.
- Thay cơ chế xác thực hoặc thời hạn token.

Nếu API có version, hãy xác định client đang dùng version nào và kiểm thử các trường bắt buộc theo version đó. Khi đối tác bổ sung trường tùy chọn, client có thể bỏ qua trường chưa biết nếu hợp đồng cho phép. Khi đối tác bỏ trường bắt buộc hoặc đổi ngữ nghĩa, test cần thất bại để buộc nhóm xử lý thay đổi.

## Bảo mật và dữ liệu trong kiểm thử giao tiếp

Request/response có thể chứa token, thông tin cá nhân, địa chỉ, số điện thoại, dữ liệu thanh toán hoặc mã giao dịch. Test nên dùng dữ liệu giả và không lưu bí mật thật trong fixture, snapshot hoặc log.

Một số nguyên tắc:

- Không ghi token, secret, mật khẩu hoặc toàn bộ header xác thực vào log.
- Không đưa raw response body của đối tác vào thông báo hiển thị cho người dùng.
- Giới hạn kích thước body và thời gian đọc để tránh response quá lớn hoặc treo.
- Xác thực redirect và host đích để không gửi token sang domain không mong muốn.
- Kiểm tra TLS và cấu hình chứng thư ở cấp HTTP client/integration test phù hợp.
- Dùng dữ liệu giả hoặc đã được làm sạch trong test fixture.
- Khi log lỗi, ưu tiên request ID, status, mã lỗi chuẩn hóa và thông tin chẩn đoán không nhạy cảm.

Kiểm thử không nên assert toàn bộ log chứa token hoặc dữ liệu riêng tư. Nếu cần xác nhận redaction, test logger/serializer ở một ranh giới riêng và dùng giá trị giả có thể nhận diện.

## Tổ chức bộ kiểm thử theo cấp

| Cấp kiểm thử | Mục tiêu | Phụ thuộc |
|---|---|---|
| Unit test của use case | Xác nhận quyết định nghiệp vụ khi gateway trả thành công, not-found hoặc unavailable. | Stub/fake gateway. |
| Unit test của adapter | Xác nhận request được xây dựng, response được parse và lỗi được ánh xạ. | Fake transport. |
| Integration test với mock server | Xác nhận HTTP client, serializer, header, timeout và URI thực tế. | Mock HTTP server. |
| Contract test | Xác nhận schema và ngữ nghĩa request/response tương thích với provider. | Contract fixture, provider verification hoặc sandbox. |
| End-to-end/sandbox | Xác nhận luồng nghiệp vụ qua nhiều hệ thống trong môi trường thử nghiệm. | Các dịch vụ tích hợp thật ở sandbox. |

Không cần chạy sandbox cho mỗi vòng Red–Green. Dùng unit test nhanh để phát triển logic ánh xạ, mock server để kiểm tra client thật tại ranh giới, rồi chạy contract hoặc sandbox trong CI theo mức rủi ro và chính sách dự án.

## Quy trình TDD cho outbound integration

1. **Đọc hợp đồng đối tác.** Xác định method, endpoint, header, schema, status thành công, error code và giới hạn timeout.
2. **Mô tả API nghiệp vụ.** Xác định use case cần gửi dữ liệu gì và muốn nhận kiểu kết quả/lỗi nào.
3. **Liệt kê các tình huống.** Có response hợp lệ, body sai, not-found, validation error, authentication failure, rate limit, server error, timeout và đầu vào không hợp lệ.
4. **Viết test request trước.** Dùng fake transport để kiểm tra method, URI, header và body; xác nhận Red khi request chưa được xây dựng đúng.
5. **Viết test response.** Cấu hình status và body; kiểm tra kết quả miền hoặc lỗi ứng dụng tương ứng.
6. **Triển khai adapter tối thiểu.** Tạo request, gửi qua transport, phân loại status, parse body và ánh xạ lỗi.
7. **Kiểm tra ranh giới response.** Bổ sung trường thiếu, sai kiểu, body rỗng, content type sai và mã lỗi chưa biết.
8. **Refactor.** Tách serializer, error mapper hoặc transport khi trách nhiệm rõ ràng; giữ nguyên expected và hợp đồng.
9. **Chạy mock server/contract test.** Xác nhận HTTP client và schema thực tế ở cấp phù hợp.
10. **Rà soát vận hành và bảo mật.** Timeout, retry, idempotency, redaction, request ID và giới hạn body phải theo chính sách hệ thống.

```mermaid
flowchart TD
    A[Đặc tả API đối tác] --> B[Định nghĩa API nghiệp vụ và lỗi ứng dụng]
    B --> C[Viết test request]
    C --> D[Viết test response và error mapping]
    D --> E[Red: xác nhận test thất bại]
    E --> F[Triển khai adapter tối thiểu]
    F --> G[Green: request/response đúng]
    G --> H[Refactor và chạy lại unit test]
    H --> I[Mock server và contract test]
    I --> J[Kiểm tra timeout, retry và bảo mật]
```

## Những sai lầm thường gặp

- **Chỉ xác nhận HTTP client được gọi:** không kiểm tra method, URI, header hoặc body. Assert hợp đồng request cụ thể.
- **So sánh JSON bằng chuỗi nguyên văn:** test dễ hỏng do thứ tự key hoặc whitespace. Parse JSON và kiểm tra cấu trúc, giá trị.
- **Chỉ kiểm tra status 2xx:** body có thể rỗng, sai schema hoặc thiếu trường bắt buộc. Kiểm tra nội dung và miền giá trị.
- **Parse body trước khi phân loại status:** error body có thể bị hiểu nhầm thành response thành công. Phân loại status trước.
- **Ánh xạ mọi lỗi thành not-found:** che giấu timeout và sự cố dịch vụ. Giữ riêng not-found, rejection, authentication và unavailable.
- **Bắt mọi exception rồi trả kết quả rỗng:** làm bên gọi hiểu sai rằng không có dữ liệu. Chuyển lỗi thành kiểu ứng dụng có nghĩa.
- **Đưa raw error body cho người dùng:** có thể lộ dữ liệu nhạy cảm hoặc thông tin nội bộ. Chỉ dùng mã lỗi an toàn và thông báo phù hợp.
- **Retry mọi status:** tăng tải và có thể lặp tác dụng phụ. Retry có giới hạn, chỉ với lỗi phù hợp và có idempotency khi cần.
- **Unit test gọi mạng thật:** làm test chậm, thất thường và phụ thuộc môi trường. Dùng fake transport; giữ integration test riêng.
- **Chỉ dùng fake, không kiểm tra HTTP client thật:** bỏ sót lỗi cấu hình, serialization hoặc timeout. Thêm mock server/contract test ở ranh giới.
- **Không kiểm tra body rỗng và schema:** một response 200 sai định dạng có thể đi sâu vào nghiệp vụ. Xem đó là protocol error.
- **Không xác nhận URI encoding:** giá trị có ký tự đặc biệt có thể làm thay đổi query. Dùng URI builder và test tham số đã giải mã.

## Checklist review kiểm thử giao tiếp ngoài

- [ ] Request dùng đúng method, URI, query và version theo hợp đồng.
- [ ] Header `Accept`, `Content-Type`, xác thực và request ID được tạo đúng khi cần.
- [ ] Body có đúng tên trường, kiểu, đơn vị và dữ liệu; JSON được so sánh theo cấu trúc.
- [ ] Giá trị query được encode đúng, không bị tách thành tham số ngoài ý muốn.
- [ ] Response thành công có status, content type, body và trường bắt buộc hợp lệ.
- [ ] Body rỗng, JSON lỗi, trường thiếu hoặc giá trị ngoài miền được ánh xạ thành protocol error.
- [ ] 400/422, 401/403, 404, 409, 429, 5xx và lỗi mạng được phân loại theo hợp đồng.
- [ ] Timeout và interrupt được xử lý đúng; nguyên nhân kỹ thuật được giữ khi cần.
- [ ] Not-found không bị nhầm với unavailable hoặc lỗi xác thực.
- [ ] Retry có giới hạn, có deadline và bảo vệ thao tác ghi bằng idempotency khi cần.
- [ ] Test không dùng secret hoặc dữ liệu cá nhân thật; log và thông báo không lộ raw response nhạy cảm.
- [ ] Có unit test với fake transport và integration/contract test cho ranh giới cần xác nhận.

Kiểm thử outbound request, nội dung response và ánh xạ lỗi giúp adapter bảo vệ hợp đồng giữa ứng dụng với hệ thống bên ngoài. Khi test xác nhận đúng dữ liệu gửi đi, kiểm tra response đủ chặt và phân biệt rõ lỗi nghiệp vụ với lỗi giao thức hoặc hạ tầng, phần nghiệp vụ có thể dựa vào một API ổn định. Kết hợp fake transport cho phản hồi nhanh, mock server cho HTTP thực và contract test cho tương thích giúp TDD tạo ra tích hợp dễ thay đổi và đáng tin cậy hơn.
