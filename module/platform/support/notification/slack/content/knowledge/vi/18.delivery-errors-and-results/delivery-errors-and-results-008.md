# Phân biệt lỗi DNS, TLS, proxy, connect timeout và đọc phản hồi

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring gửi cảnh báo tới Slack qua Incoming Webhooks hoặc Slack Web API bằng Slack Java SDK hay HTTP client. Một lời gọi gửi thất bại có thể bắt nguồn từ nhiều lớp: phân giải tên miền, thiết lập kết nối TCP, bắt tay TLS, proxy doanh nghiệp, thời gian chờ hoặc nội dung phản hồi từ Slack. Nếu gom tất cả thành một lỗi "không gửi được Slack", nhóm vận hành sẽ khó xác định phải sửa DNS, mạng, chứng chỉ, cấu hình proxy hay payload.

Điều quan trọng là phân biệt **lỗi trước khi có HTTP response** với **HTTP response báo lỗi**. DNS, TLS và connect timeout thường xảy ra trước khi request tới Slack API. Read timeout có thể xảy ra sau khi request đã được gửi, nên kết quả gửi có thể không xác định. Khi đã nhận HTTP response, cần đọc cả status code lẫn body: Slack Web API có thể trả HTTP `200` nhưng JSON chứa `ok: false`.

## Nhìn theo các lớp của một request

Một request HTTPS từ Java/Spring tới Slack thường đi qua các bước sau:

```text
Ứng dụng Java/Spring
        |
        v
   DNS resolution
        |
        v
 TCP connection (Slack hoặc proxy)
        |
        v
 Proxy CONNECT (nếu dùng HTTPS proxy)
        |
        v
 TLS handshake + certificate validation
        |
        v
 HTTP request được gửi
        |
        v
 HTTP status + headers + response body
        |
        v
 Slack API result (ok/error) hoặc webhook result
```

Các bước có thể được client hoặc proxy thực hiện khác nhau. Ví dụ, khi dùng proxy, Java có thể chỉ phân giải tên proxy và proxy tự phân giải hostname Slack. Khi đó lỗi DNS ở proxy không nhất thiết xuất hiện dưới dạng `UnknownHostException` trên máy ứng dụng. Hãy xác định request đang đi trực tiếp hay qua proxy trước khi kết luận lỗi nằm ở DNS nào.

## Phân biệt nhanh các loại lỗi

| Nhóm lỗi | Dấu hiệu thường gặp trong Java | Request đã tới Slack chưa? | Hướng điều tra đầu tiên |
| --- | --- | --- | --- |
| DNS | `UnknownHostException`, lỗi phân giải hostname | Thường chưa | Hostname Slack hoặc proxy, DNS resolver, mạng/VPN |
| TLS | `SSLHandshakeException`, `SSLPeerUnverifiedException`, `CertificateException` | Chưa hoàn tất kết nối HTTPS | Certificate chain, hostname/SAN, CA, TLS interception |
| Proxy | HTTP `407`, lỗi CONNECT, proxy trả `502`/`503`/`504` | Có thể chưa tới Slack | Proxy host/port, xác thực, allowlist và tunnel HTTPS |
| Connect timeout | `HttpConnectTimeoutException`, `ConnectException` | Thường chưa thiết lập được TCP connection | Firewall, route, NAT, proxy không phản hồi hoặc cổng bị chặn |
| Read/response timeout | `HttpTimeoutException`, `SocketTimeoutException` hoặc lỗi đọc body | Có thể đã gửi request và Slack có thể đã xử lý | Độ trễ Slack, proxy timeout, response bị gián đoạn; kiểm tra nguy cơ gửi trùng |
| HTTP/API error | Có `HttpResponse` hoặc response typed từ SDK | Đã có phản hồi từ một HTTP endpoint | Status, headers, body và trường `ok`/`error` của Slack |

Tên exception phụ thuộc HTTP client và phiên bản SDK. `RestTemplate` thường bọc lỗi I/O trong `ResourceAccessException`; WebClient có thể bọc lỗi kết nối trong `WebClientRequestException`; Slack SDK có thể phát sinh `IOException`, `SlackApiException` hoặc response API không thành công. Hãy xem chuỗi `cause` và response metadata thay vì chỉ dựa vào tên exception ngoài cùng.

## Lỗi DNS: không phân giải được hostname

DNS chuyển hostname thành địa chỉ IP để client biết cần kết nối tới đâu. Nếu hostname không phân giải được, Java có thể ném `UnknownHostException` trước khi thiết lập TCP connection.

Nguyên nhân thường gặp:

- DNS resolver của máy hoặc container không hoạt động.
- Workload chưa kết nối VPN hoặc mạng nội bộ cần thiết.
- DNS policy chặn truy vấn ra ngoài hoặc không phân giải được hostname của proxy.
- Cấu hình hostname sai, thiếu hoặc có ký tự thừa.
- Khi qua proxy, proxy không phân giải được hostname Slack dù máy ứng dụng phân giải được proxy.

Phân biệt hostname nào đang lỗi:

- Gửi trực tiếp: ứng dụng thường cần phân giải hostname API hoặc webhook của Slack.
- Gửi qua HTTP proxy: ứng dụng cần phân giải hostname proxy; proxy có thể tự phân giải hostname Slack sau khi nhận CONNECT/request.

Kiểm tra từ đúng môi trường chạy ứng dụng, ví dụ trong cùng container hoặc máy ảo:

```powershell
Resolve-DnsName slack.com
Resolve-DnsName proxy.corp.example
```

Các lệnh trên chỉ là ví dụ; dùng hostname thực tế của endpoint Slack hoặc proxy trong cấu hình đang triển khai. Kiểm tra DNS từ laptop không đủ để kết luận DNS trong Kubernetes pod, container hoặc server production hoạt động giống nhau.

Không khắc phục lâu dài bằng cách hard-code IP của Slack vào hosts file. Địa chỉ dịch vụ có thể thay đổi, CDN/load balancer có thể trả nhiều IP và TLS vẫn cần hostname đúng để xác minh chứng chỉ. Hãy sửa DNS resolver, search domain, network policy hoặc cấu hình proxy ở đúng môi trường.

## Lỗi TLS: kết nối TCP có thể đã mở nhưng HTTPS chưa được thiết lập

Sau khi có kết nối TCP, client và máy chủ thực hiện TLS handshake. Client kiểm tra chứng chỉ máy chủ, chuỗi CA, thời hạn, hostname và tham số TLS. Nếu xác minh thất bại, request HTTP chưa được gửi qua kết nối HTTPS đó.

Các dấu hiệu thường gặp:

- `SSLHandshakeException`: handshake thất bại; cần xem exception lồng bên trong để biết nguyên nhân.
- `PKIX path building failed`: Java không xây dựng được chuỗi chứng chỉ tới CA được tin cậy.
- `CertificateExpiredException`: chứng chỉ đã hết hạn.
- `No subject alternative DNS name matching ...`: hostname không khớp SAN trong chứng chỉ.
- `SSLPeerUnverifiedException`: không xác minh được danh tính peer theo cấu hình client.

Nguyên nhân có thể là truststore của JVM thiếu CA, chứng chỉ trung gian bị thiếu, đồng hồ hệ thống sai, hostname/SNI không khớp hoặc proxy doanh nghiệp thực hiện TLS inspection bằng CA nội bộ chưa được cài vào truststore của workload.

Hướng xử lý:

1. Xác định hostname thực tế trong URL mà client kết nối.
2. Kiểm tra ngày giờ hệ thống và thời hạn chứng chỉ.
3. Kiểm tra certificate chain và CA được JVM tin cậy.
4. Nếu tổ chức dùng TLS inspection, lấy CA nội bộ từ kênh quản trị đáng tin cậy và cấu hình truststore riêng cho ứng dụng.
5. Kiểm tra hostname/SNI và cấu hình proxy tunnel.

Không tắt hostname verification, không dùng trust manager chấp nhận mọi chứng chỉ và không đặt `TrustAllStrategy` trong production. Cách đó biến lỗi cấu hình thành lỗ hổng giả mạo endpoint, có thể làm lộ bot token hoặc webhook URL. Nếu cần custom `SSLContext`, chỉ thêm CA được tổ chức phê duyệt vào truststore; vẫn giữ xác minh hostname.

## Lỗi proxy: request không đi trực tiếp tới Slack

Trong mạng doanh nghiệp, ứng dụng có thể phải gửi HTTPS qua proxy. Với HTTPS proxy, client thường tạo TCP connection tới proxy rồi yêu cầu tunnel bằng HTTP `CONNECT` tới hostname và port đích. Sau khi tunnel được thiết lập, TLS handshake diễn ra qua tunnel đó.

Các dấu hiệu cần nhận diện:

| Dấu hiệu | Ý nghĩa có thể có | Hành động |
| --- | --- | --- |
| `407 Proxy Authentication Required` | Proxy yêu cầu xác thực hoặc credential không hợp lệ | Kiểm tra cơ chế xác thực proxy và secret được cấp cho workload |
| `CONNECT` bị từ chối | Proxy không cho tunnel tới hostname/port đích | Kiểm tra allowlist hostname, port HTTPS và policy proxy |
| Proxy trả `502`, `503` hoặc `504` | Proxy không kết nối được upstream hoặc upstream timeout | Kiểm tra proxy logs, DNS phía proxy và đường ra Internet |
| `UnknownHostException` của proxy host | Máy ứng dụng không phân giải được hostname proxy | Kiểm tra DNS nội bộ và cấu hình proxy host |
| TLS certificate do CA nội bộ cấp | Proxy có thể đang inspection TLS | Xác minh chính sách TLS inspection và cài CA nội bộ đúng cách |

Với Java, proxy có thể được cấu hình qua `ProxySelector`, cấu hình HTTP client hoặc JVM system properties như `https.proxyHost` và `https.proxyPort`, tùy thư viện. Không giả định mọi HTTP client tự đọc các biến môi trường `HTTP_PROXY`/`HTTPS_PROXY`; kiểm tra hành vi của client thực tế đang dùng.

Ví dụ Java 11 `HttpClient` dùng HTTP proxy:

```java
ProxySelector proxySelector = ProxySelector.of(
    new InetSocketAddress("proxy.corp.example", 8080));

HttpClient client = HttpClient.newBuilder()
    .proxy(proxySelector)
    .connectTimeout(Duration.ofSeconds(4))
    .build();
```

Nếu proxy yêu cầu xác thực, cấu hình `Authenticator` theo cơ chế proxy và lấy username/password từ secret store. Không ghi `Proxy-Authorization`, password, webhook URL hoặc bot token vào log. Cú pháp cấu hình proxy của Slack Java SDK có thể phụ thuộc phiên bản và HTTP transport; kiểm tra tài liệu đúng phiên bản trước khi cho rằng cấu hình JVM sẽ tự áp dụng.

## Connect timeout: không thiết lập được kết nối trong thời gian cho phép

Connect timeout xảy ra khi client không thể hoàn thành việc mở TCP connection trong thời hạn cấu hình. Khi đi qua proxy, kết nối TCP đầu tiên là tới proxy; lỗi có thể do proxy không phản hồi ngay cả khi endpoint Slack vẫn hoạt động.

Nguyên nhân thường gặp:

- Firewall hoặc network policy chặn cổng đích.
- Route, NAT hoặc egress gateway không hoạt động.
- Proxy quá tải hoặc không truy cập được.
- Host đích không nhận kết nối hoặc đường mạng bị mất gói.
- Timeout cấu hình quá ngắn so với điều kiện mạng thực tế.

`HttpConnectTimeoutException` của Java HTTP Client là dấu hiệu rõ cho connect timeout. `ConnectException` có thể biểu thị kết nối bị từ chối hoặc lỗi TCP khác. Một số thư viện chỉ trả `SocketTimeoutException` hoặc `ResourceAccessException`; cần kiểm tra cause chain.

Connect timeout khác read timeout. Với connect timeout, client chưa có kết nối để gửi HTTP request. Với read timeout, kết nối đã được thiết lập và request có thể đã tới Slack. Vì vậy, chính sách retry có thể khác nhau.

## Read timeout và lỗi khi đọc response

Sau khi request được gửi, client chờ status, headers và body. Nếu Slack hoặc proxy không trả dữ liệu trong thời gian quy định, client có thể phát sinh `HttpTimeoutException`, `SocketTimeoutException` hoặc lỗi đọc stream.

Đây là nhóm lỗi cần thận trọng nhất khi gửi thông báo. Request có thể đã được Slack xử lý thành công, nhưng response bị mất hoặc đến chậm. Nếu gửi lại ngay, channel có thể nhận hai message giống nhau.

Phân biệt một số tình huống:

- **Chưa nhận được response headers:** chưa biết Slack đã xử lý request hay chưa.
- **Đã nhận status/headers nhưng body bị ngắt:** endpoint đã phản hồi, nhưng ứng dụng chưa đọc đủ nội dung để xác định kết quả API.
- **Body đọc được nhưng JSON parse lỗi:** có HTTP response; vấn đề nằm ở nội dung response hoặc parser, không phải DNS/TCP.
- **Slack Web API trả `ok: false`:** request tới API và API đã trả lỗi nghiệp vụ; không phải read timeout.

Với Java `HttpClient`, `HttpRequest.timeout(...)` đặt giới hạn thời gian cho request. `connectTimeout(...)` trên `HttpClient.Builder` kiểm soát thời gian thiết lập kết nối. Không có một API read timeout riêng thống nhất cho mọi HTTP client; nếu dùng Apache HttpClient, OkHttp, RestTemplate hoặc WebClient, cấu hình timeout tương ứng với transport và phiên bản đang sử dụng.

Ví dụ Java 11 đặt connect timeout và request timeout:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder(webhookUri)
    .timeout(Duration.ofSeconds(8))
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(json))
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

Các con số chỉ để minh họa. Cần chọn timeout theo SLA, độ trễ mạng, kích thước payload và deadline của notification. `BodyHandlers.ofString` phù hợp với response JSON nhỏ; giới hạn kích thước response nếu đọc từ endpoint không hoàn toàn tin cậy. Với file lớn, dùng streaming và quản lý timeout đọc stream riêng theo HTTP client.

## Đọc HTTP response khác với đọc kết quả nghiệp vụ Slack

Khi có response, kiểm tra theo thứ tự:

1. HTTP status code.
2. Header liên quan như `Retry-After`, `Content-Type` và request/correlation ID nếu có.
3. Response body theo đúng định dạng của endpoint.
4. Trường nghiệp vụ của Slack API, đặc biệt `ok` và `error`.

Slack Web API thường trả JSON, ví dụ HTTP `200` nhưng body có thể là:

```json
{
  "ok": false,
  "error": "channel_not_found"
}
```

HTTP request đã tới Slack API và nhận response thành công ở tầng HTTP, nhưng thao tác nghiệp vụ bị từ chối. Với Slack Java SDK, kiểm tra `response.isOk()` và `response.getError()`; đừng chỉ xem việc không có exception là thành công.

Incoming Webhooks thường trả HTTP `200` với body `ok` khi Slack chấp nhận payload. Kiểm tra status và body theo hợp đồng webhook. Nếu nhận `invalid_payload`, `no_text` hoặc lỗi khác, sửa payload/cấu hình trước khi thử lại.

Một số nhóm HTTP status:

| Status | Cách hiểu | Xử lý |
| --- | --- | --- |
| `2xx` | HTTP endpoint đã phản hồi thành công ở tầng transport | Vẫn phải kiểm tra body và `ok` theo API |
| `400` | Request hoặc payload không hợp lệ | Kiểm tra tham số, JSON và schema; không retry nguyên trạng |
| `401`/`403` | Xác thực hoặc quyền bị từ chối | Kiểm tra token, scope, installation và policy |
| `404` | Endpoint hoặc resource không tìm thấy | Kiểm tra URL, channel ID và ngữ cảnh workspace |
| `407` | Proxy yêu cầu xác thực | Kiểm tra proxy credentials |
| `429` | Rate limit | Tôn trọng `Retry-After` và điều tiết ở cấp cụm |
| `5xx` | Endpoint hoặc proxy gặp lỗi máy chủ | Retry có giới hạn, backoff và jitter; cân nhắc kết quả không xác định nếu request đã gửi |

Proxy cũng có thể trả status `502`/`504`; nếu có thể, kiểm tra response headers và logs để phân biệt lỗi do proxy với lỗi từ Slack. Không coi mọi `5xx` đều chắc chắn xuất phát từ Slack.

## Phân loại exception trong Java mà không làm mất nguyên nhân gốc

Một exception cấp cao có thể bọc lỗi gốc qua nhiều lớp. Khi chẩn đoán, ghi nhận loại exception gốc và các nguyên nhân liên quan, nhưng không ghi toàn bộ request hoặc URI có chứa secret.

Ví dụ helper tìm root cause:

```java
static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while (current.getCause() != null && current.getCause() != current) {
        current = current.getCause();
    }
    return current;
}
```

Ví dụ phân loại lỗi I/O:

```java
try {
    HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    return slackResponseParser.parse(response);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new SlackDeliveryException("Slack request interrupted", e);
} catch (IOException e) {
    Throwable cause = rootCause(e);

    if (cause instanceof HttpConnectTimeoutException) {
        throw new SlackConnectTimeoutException(e);
    }
    if (cause instanceof HttpTimeoutException || cause instanceof SocketTimeoutException) {
        throw new SlackResponseTimeoutException(e);
    }
    if (cause instanceof UnknownHostException) {
        throw new SlackDnsException(e);
    }
    if (cause instanceof SSLException) {
        throw new SlackTlsException(e);
    }
    if (cause instanceof ConnectException) {
        throw new SlackConnectionException(e);
    }

    throw new SlackTransportException(e);
}
```

Các exception `Slack...Exception` trong ví dụ là kiểu nội bộ. Tùy HTTP client, lỗi có thể được bọc hoặc có root cause không phải kiểu trên; nên duyệt toàn bộ cause chain thay vì chỉ lấy một root cause nếu cần phân loại chính xác. Không chuyển mọi `IOException` thành lỗi DNS hoặc timeout. Giữ nguyên cause để điều tra nhưng làm sạch thông tin nhạy cảm trước khi log.

## Chính sách retry theo loại lỗi

Không retry mọi lỗi với cùng một cách. Một chính sách tham khảo:

| Loại lỗi | Có nên retry? | Lưu ý |
| --- | --- | --- |
| DNS tạm thời | Có thể, với backoff và số lần thử giới hạn | Nếu hostname sai hoặc DNS policy chặn cố định, retry không giải quyết được |
| TLS certificate/hostname validation | Không retry liên tục | Sửa truststore, hostname hoặc proxy inspection trước |
| Proxy `407` hoặc CONNECT bị policy từ chối | Không retry nguyên trạng | Sửa xác thực hoặc allowlist |
| Connect timeout | Có thể retry có giới hạn | Thường request chưa được gửi, nhưng cần xác minh transport path |
| Read timeout sau khi gửi | Có thể retry theo chính sách duplicate | Kết quả có thể chưa xác định; đối soát hoặc chấp nhận at-least-once |
| HTTP `429` | Có, sau `Retry-After` | Shared limiter phải cập nhật cooldown |
| HTTP `5xx` | Có thể, có backoff/jitter | Không retry vô hạn; xem xét khả năng endpoint đã xử lý request |
| Slack `ok: false` do scope/channel/payload | Thường không retry nguyên trạng | Sửa quyền, route hoặc payload |
| JSON response không parse được | Không gửi lại ngay | Lưu response đã làm sạch, kiểm tra SDK/parser/version; request có thể đã được xử lý |

Với mọi lỗi sau khi request có thể đã rời khỏi ứng dụng, hãy phân biệt **retry an toàn** với **retry có nguy cơ duplicate**. Slack không cung cấp idempotency key tổng quát cho mọi lệnh gửi message. Dùng notification ID/correlation ID, lưu attempt, và nếu phù hợp thì đối soát lịch sử message trước khi phát lại.

## Ghi log và telemetry để tìm đúng lớp lỗi

Mỗi lần gửi nên ghi các trường không nhạy cảm:

- Notification ID, correlation ID và attempt ID.
- Cơ chế gửi: Web API hay Incoming Webhook.
- Hostname đích đã được chuẩn hóa, không gồm path/query bí mật của webhook.
- Có dùng proxy hay không và proxy alias đã được làm sạch.
- Loại exception gốc, thời gian DNS/connect/request nếu client cung cấp.
- HTTP status, mã lỗi Slack, `Retry-After` và thời gian xử lý.
- Route key, workspace context và trạng thái cuối cùng.

Không log bot token, `Authorization` header, `Proxy-Authorization`, webhook URL đầy đủ, signing secret hoặc payload có dữ liệu nhạy cảm. Với Incoming Webhook, path URL thường chứa thông tin bí mật; chỉ ghi hostname hoặc một ID cấu hình nội bộ.

Có thể tạo metric riêng cho `dns_failure`, `tls_failure`, `proxy_failure`, `connect_timeout`, `response_timeout`, `http_429`, `slack_api_error` và `response_parse_error`. Dùng nhãn có cardinality thấp như delivery mode, exception class và nhóm route; không dùng token, URL, notification ID hay nội dung message làm label.

## Quy trình chẩn đoán thực tế

Khi một cảnh báo không tới Slack, làm theo thứ tự để thu hẹp nguyên nhân:

1. Xác định request dùng Web API hay Incoming Webhook và lấy hostname đích đã làm sạch.
2. Xác định ứng dụng kết nối trực tiếp hay qua proxy; ghi lại proxy alias và môi trường chạy.
3. Kiểm tra DNS của đúng hostname cần phân giải ở đúng container/host.
4. Kiểm tra TCP connection tới Slack hoặc proxy, gồm firewall, route và cổng.
5. Kiểm tra proxy authentication, CONNECT tunnel và allowlist nếu có.
6. Kiểm tra TLS certificate chain, hostname, CA và đồng hồ hệ thống.
7. Phân biệt connect timeout với timeout khi chờ/đọc response.
8. Nếu có HTTP response, đọc status, headers và body; với Web API kiểm tra `ok`/`error`.
9. Chọn hành động sửa cấu hình hoặc retry phù hợp; cập nhật trạng thái notification và tránh retry mù quáng.

Không chạy kiểm tra từ laptop rồi kết luận môi trường production có cùng kết quả. DNS, proxy, truststore và firewall thường khác giữa máy cá nhân, container, Kubernetes node và server.

## Kiểm thử các lỗi mạng và response

Nên kiểm thử adapter HTTP bằng mock server hoặc test transport, sau đó kiểm thử integration từ môi trường tương tự production:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Hostname không phân giải được | Phân loại DNS; không ghi token/URL bí mật |
| Proxy hostname không phân giải được | Xác định lỗi ở proxy endpoint |
| TCP connection bị từ chối | Phân loại connection failure; kiểm tra route/firewall |
| Connect timeout | Ghi nhận connect timeout riêng với response timeout |
| TLS certificate không được tin cậy | Phân loại TLS; không tắt certificate validation |
| Hostname không khớp chứng chỉ | Báo lỗi hostname verification |
| Proxy trả `407` | Phân loại proxy authentication |
| Proxy không cho CONNECT | Phân loại tunnel/policy failure |
| Slack không trả response trong timeout | Ghi nhận kết quả chưa xác định và kiểm soát duplicate khi retry |
| Response body bị ngắt hoặc JSON lỗi | Phân loại response read/parse, không nhầm DNS/TLS |
| Web API trả HTTP `200`, `ok=false` | Đánh dấu API failure theo mã `error` |
| Webhook trả HTTP `200`, body `ok` | Đánh dấu gửi thành công |
| Slack trả HTTP `429` | Tôn trọng `Retry-After` và shared cooldown |
| Slack/proxy trả `5xx` | Retry có giới hạn và backoff |

Mock server giúp tạo status và body xác định. Lỗi DNS, TLS, proxy thật nên được kiểm tra ở môi trường kiểm thử mạng có kiểm soát; không đưa certificate giả hoặc cấu hình trust-all vào production. Với timeout, xác minh sender không đánh dấu `FAILED` ngay nếu request có thể đã được Slack nhận.

## Nguyên tắc triển khai

- Phân loại DNS, TLS, proxy, connect timeout, response timeout và HTTP/API error thành các nhóm riêng.
- Kiểm tra từ đúng host/container và đúng đường mạng mà ứng dụng sử dụng.
- Với proxy, xác minh cả kết nối tới proxy, xác thực, CONNECT và DNS phía proxy.
- Giữ TLS certificate và hostname verification; chỉ bổ sung CA đáng tin cậy vào truststore.
- Đặt connect timeout và request/response timeout hữu hạn theo SLA.
- Đọc HTTP status, headers và body; với Slack Web API luôn kiểm tra `isOk()` hoặc trường `ok`.
- Không retry lỗi cấu hình cố định; tôn trọng `Retry-After` cho HTTP `429`.
- Coi read timeout sau khi gửi là kết quả có thể chưa xác định và đánh giá nguy cơ duplicate.
- Log exception class, status và correlation ID đã làm sạch; không log token, proxy credentials hay webhook URL.
- Kiểm thử network failure và response handling riêng biệt.

Phân biệt lỗi DNS, TLS, proxy, connect timeout và đọc phản hồi giúp nhóm vận hành xác định đúng lớp đang gặp sự cố. Khi Java/Spring ghi nhận rõ nguyên nhân gốc, kiểm tra response theo hợp đồng Slack và áp dụng retry theo mức độ chắc chắn của request, hệ thống thông báo sẽ phục hồi có kiểm soát mà không làm lộ credential hoặc tạo thêm cảnh báo trùng.
