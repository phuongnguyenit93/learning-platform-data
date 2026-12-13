# Phân biệt API gửi đi với Events API và Socket Mode nhận sự kiện

Khi tích hợp Slack, ứng dụng thường cần thực hiện hai luồng giao tiếp khác nhau: **gửi thông báo hoặc yêu cầu tới Slack**, và **nhận sự kiện do Slack phát sinh để ứng dụng xử lý**. Slack Web API và Incoming Webhooks phục vụ luồng gửi đi. Events API và Socket Mode phục vụ luồng nhận sự kiện. Socket Mode là một cách vận chuyển sự kiện qua kết nối WebSocket; nó không phải API thay thế cho việc gửi tin nhắn.

Phân biệt đúng hai chiều này giúp thiết kế ứng dụng Java/Spring rõ ràng: service gửi thông báo có thể gọi `chat.postMessage`, trong khi endpoint hoặc tiến trình nhận sự kiện tiếp nhận thao tác người dùng, sự kiện channel hay lệnh tương tác. Một ứng dụng có thể dùng cả hai luồng cùng lúc.

## 1. Mô hình giao tiếp hai chiều

Hãy bắt đầu bằng câu hỏi: ai khởi tạo giao tiếp?

- **Ứng dụng chủ động gửi:** ứng dụng gọi Slack Web API bằng HTTP request có xác thực, hoặc gửi payload đến URL Incoming Webhook. Slack xử lý yêu cầu và trả response. Ví dụ: đăng cảnh báo, cập nhật tin nhắn hoặc gửi thông báo vào thread.
- **Slack chủ động gửi sự kiện:** Slack thông báo cho ứng dụng khi có sự kiện đã đăng ký, chẳng hạn người dùng gửi tin nhắn hoặc chọn một thành phần tương tác. Slack có thể gửi HTTP request đến Request URL của Events API, hoặc chuyển envelope qua WebSocket khi ứng dụng dùng Socket Mode.

```mermaid
flowchart LR
    APP[Ứng dụng Java/Spring]
    SLACK[Slack]
    APP -->|Web API hoặc Incoming Webhook| SLACK
    SLACK -->|HTTP Events API| APP
    SLACK <-->|WebSocket: Socket Mode| APP
```

Mũi tên Web API và Incoming Webhook đi từ ứng dụng đến Slack. Hai đường còn lại đưa sự kiện từ Slack về ứng dụng. Trong luồng Socket Mode, ứng dụng mở kết nối WebSocket tới Slack; vì vậy sơ đồ có hai chiều để thể hiện vòng đời kết nối và các frame trao đổi, còn dữ liệu sự kiện vẫn được Slack chuyển tới ứng dụng.

## 2. API gửi đi: Slack Web API và Incoming Webhooks

### Slack Web API

Slack Web API cung cấp các method để ứng dụng thực hiện hành động trên Slack. Ví dụ thường gặp:

- `chat.postMessage`: đăng tin nhắn vào channel hoặc conversation mà ứng dụng có quyền truy cập.
- `chat.update`: cập nhật một tin nhắn đã gửi khi ứng dụng có đủ thông tin và quyền cần thiết.
- `chat.postEphemeral`: gửi nội dung chỉ hiển thị với một người dùng trong conversation được hỗ trợ.
- `conversations.replies`: đọc các tin nhắn trong một thread theo phạm vi quyền được cấp.

Ứng dụng thường gọi Web API qua HTTPS và gửi bot token hoặc loại token phù hợp trong header `Authorization`. Bot token thường có dạng `xoxb-...`; token phải được lưu trong secret manager hoặc cấu hình bí mật của môi trường triển khai. Không ghi token vào mã nguồn, log, ảnh chụp màn hình hay nội dung thông báo.

Mỗi method yêu cầu OAuth scope tương ứng. Ví dụ, việc đăng tin nhắn thường cần scope `chat:write`; đọc nội dung conversation cần các scope đọc phù hợp và ứng dụng phải có quyền truy cập conversation đó. Chỉ cấp các scope thực sự cần dùng, sau đó cài đặt hoặc cài đặt lại ứng dụng để quyền mới có hiệu lực theo quy trình của Slack.

Response của Web API cho biết yêu cầu được xử lý ở mức API như thế nào. Với response thành công, ứng dụng có thể nhận `ok: true` cùng dữ liệu method trả về. Với lỗi nghiệp vụ hoặc quyền, response có thể có `ok: false` và mã lỗi. Khi bị giới hạn tần suất, Slack trả HTTP `429 Too Many Requests` và header `Retry-After`; ứng dụng cần chờ theo thời gian đó trước khi thử lại. Không xem mọi HTTP response là thành công chỉ vì kết nối mạng không ném exception.

Ví dụ dưới đây minh họa ý tưởng gọi method gửi tin nhắn bằng Slack SDK cho Java. Cú pháp chi tiết có thể thay đổi theo phiên bản SDK đang dùng; token và channel ID được lấy từ cấu hình an toàn:

```java
// Minh họa tại tầng service; không đặt token trực tiếp trong mã nguồn.
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Dịch vụ billing vừa triển khai thành công."));

if (!response.isOk()) {
    // Phân loại lỗi từ response.getError(), ghi log đã loại bỏ dữ liệu bí mật
    // và áp dụng retry phù hợp với loại lỗi.
}
```

Trong ứng dụng Spring, nên đặt lời gọi SDK sau một interface như `SlackMessageSender`. Controller hoặc nghiệp vụ không cần biết token, cách tạo request hay chi tiết xử lý rate limit. Lớp gửi có thể chuẩn hóa response, ghi nhận kết quả và áp dụng retry có giới hạn.

### Incoming Webhooks

Incoming Webhooks cũng là luồng gửi đi. Slack cấp một URL webhook gắn với cấu hình ứng dụng và channel được chọn trong quá trình cài đặt. Ứng dụng gửi HTTP POST với payload JSON tới URL đó để đăng thông báo.

Webhook phù hợp khi đích gửi tương đối cố định và nhu cầu chủ yếu là đăng tin một chiều. Nó thường đơn giản hơn Web API vì không cần chọn channel trong từng lần gọi. Tuy nhiên, webhook URL là thông tin bí mật: người có URL có thể sử dụng nó để gửi vào đích đã cấu hình. Hãy bảo vệ URL như một credential, tránh đưa vào repository và log, đồng thời thu hồi hoặc tạo lại khi bị lộ.

Webhook không phải endpoint để Slack gửi sự kiện về ứng dụng. URL webhook là đích mà ứng dụng gọi; không dùng nó thay cho Request URL của Events API.

## 3. Events API: Slack gửi sự kiện qua HTTP

Events API cho phép ứng dụng đăng ký các loại sự kiện mà nó cần nhận. Sau khi cấu hình Event Subscriptions và cấp quyền tương ứng, Slack gửi HTTP POST tới Request URL do ứng dụng công bố mỗi khi sự kiện phù hợp xảy ra.

Ví dụ, ứng dụng có thể đăng ký nhận sự kiện tin nhắn trong phạm vi được cấp quyền. Khi có tin nhắn mới, Slack gửi một request chứa envelope sự kiện. Envelope thường có thông tin định tuyến như `team_id`, `api_app_id`, `event_id`, `event_time` và object `event` mô tả sự kiện cụ thể. Cấu trúc chính xác phụ thuộc loại event và phiên bản payload.

### Endpoint nhận sự kiện trong Spring

Request URL phải có thể được Slack truy cập qua HTTPS trong môi trường triển khai. Endpoint cần xử lý một số loại request:

1. **URL verification:** khi Slack xác minh endpoint, ứng dụng trả lại giá trị `challenge` theo định dạng được yêu cầu.
2. **Event callback:** xác thực request, đọc envelope, ghi nhận sự kiện và phản hồi thành công nhanh chóng.
3. **Request không hợp lệ:** từ chối nếu chữ ký sai, timestamp không hợp lệ hoặc payload không đúng định dạng.

Không nên thực hiện xử lý nghiệp vụ kéo dài ngay trong HTTP request nhận event. Slack yêu cầu endpoint phản hồi trong khoảng thời gian ngắn (thường là 3 giây). Nếu xử lý quá lâu hoặc response không thành công, Slack có thể gửi lại event. Mẫu triển khai phù hợp là xác thực, kiểm tra trùng lặp, đưa công việc vào hàng đợi bền vững rồi trả HTTP 2xx; worker xử lý nghiệp vụ sau đó.

### Xác minh chữ ký request

Đối với request HTTP từ Slack, hãy xác minh chữ ký bằng Signing Secret của ứng dụng trước khi tin payload. Slack cung cấp các header `X-Slack-Request-Timestamp` và `X-Slack-Signature`. Cách xác minh tổng quát:

1. Đọc nguyên văn raw request body; không parse rồi serialize JSON lại trước khi tính chữ ký.
2. Kiểm tra timestamp nằm trong khoảng chấp nhận được để giảm nguy cơ replay request cũ. Hướng dẫn Slack thường dùng cửa sổ 5 phút.
3. Tạo chuỗi cơ sở theo định dạng `v0:{timestamp}:{raw_body}`.
4. Tính HMAC-SHA256 bằng Signing Secret, thêm tiền tố `v0=` vào giá trị hex và so sánh với chữ ký nhận được bằng phép so sánh constant-time.
5. Chỉ xử lý payload nếu chữ ký hợp lệ.

Signing Secret khác với bot token. Signing Secret dùng để xác minh request đến; bot token dùng để gọi Web API. Không dùng hai loại bí mật này thay thế cho nhau.

### Xử lý event trùng lặp và retry

Mỗi event có `event_id` để ứng dụng nhận diện lần giao sự kiện. Slack có thể retry khi endpoint timeout hoặc không trả response thành công. Vì vậy, ứng dụng cần idempotency: lưu `event_id` đã tiếp nhận trong kho dữ liệu hoặc hàng đợi có bảo đảm duy nhất, rồi tránh thực hiện lại cùng một tác động nghiệp vụ khi event được gửi lại.

Slack có thể bổ sung header retry để chỉ ra lần giao lại và lý do retry. Hãy ghi nhận metadata này để điều tra, nhưng không phụ thuộc vào việc header luôn có mặt. Nếu endpoint trả 2xx sau khi đã ghi event vào hàng đợi bền vững, worker vẫn cần xử lý lỗi nội bộ bằng retry riêng và trạng thái có thể quan sát được.

## 4. Socket Mode: nhận sự kiện qua WebSocket

Socket Mode cung cấp một phương thức nhận payload từ Slack qua kết nối WebSocket do ứng dụng chủ động mở. Slack chuyển các event envelope và payload tương tác qua kết nối đó. Cách này hữu ích khi ứng dụng chạy trong mạng riêng, sau firewall hoặc trong môi trường phát triển không có Request URL công khai.

Để sử dụng Socket Mode, cần bật Socket Mode trong cấu hình ứng dụng và tạo app-level token có scope `connections:write`. App-level token thường có dạng `xapp-...`. Đây là token dành cho việc mở kết nối Socket Mode; nó khác với bot token `xoxb-...` dùng cho các method của Web API. Nếu ứng dụng cần phản hồi sự kiện bằng cách đăng tin nhắn, nó vẫn cần bot token và OAuth scope phù hợp để gọi Web API.

### Vòng đời nhận một envelope

Khi kết nối hoạt động, ứng dụng nhận frame chứa envelope. Với event thông thường, envelope có `envelope_id` để ứng dụng xác nhận đã nhận. Ứng dụng phải gửi acknowledgement (ack) tương ứng trong thời hạn Slack quy định, thường là 3 giây. Ack xác nhận việc tiếp nhận payload; nó không có nghĩa nghiệp vụ đã xử lý xong.

Một luồng xử lý điển hình:

1. Tiến trình nền mở kết nối Socket Mode bằng app-level token.
2. Listener nhận envelope và kiểm tra loại payload.
3. Ứng dụng ghi payload vào hàng đợi hoặc vùng lưu bền vững nếu cần bảo đảm xử lý.
4. Ứng dụng gửi ack theo `envelope_id` càng sớm càng tốt.
5. Worker xử lý nghiệp vụ bất đồng bộ, kiểm tra idempotency và ghi nhận kết quả.
6. Nếu cần phản hồi người dùng hoặc channel, worker gọi Slack Web API bằng bot token có scope thích hợp.

Với payload tương tác có hỗ trợ response payload trong ack, ứng dụng cần tuân theo cấu trúc phản hồi của loại envelope đó. Không giả định mọi envelope đều có cùng nội dung hoặc cùng cách phản hồi.

Socket Mode loại bỏ nhu cầu công bố HTTP Request URL cho việc nhận Events API, nhưng không loại bỏ yêu cầu quản lý kết nối. Ứng dụng cần xử lý mất kết nối, reconnect có backoff, shutdown có kiểm soát, theo dõi trạng thái listener và tránh tạo nhiều consumer ngoài dự kiến. Cần bảo đảm payload được ack và xử lý theo đúng vòng đời, đặc biệt khi tiến trình dừng giữa lúc nhận event và lúc ghi dữ liệu.

## 5. So sánh ba cơ chế nhận và gửi

| Cơ chế | Chiều giao tiếp | Cách vận chuyển | Xác thực chính | Trường hợp phù hợp |
|---|---|---|---|---|
| Slack Web API | Ứng dụng → Slack | HTTPS request/response theo method | OAuth token và scope | Gửi tin nhắn, cập nhật message, gọi method của Slack |
| Incoming Webhooks | Ứng dụng → Slack | HTTPS POST tới webhook URL | URL webhook bí mật | Gửi thông báo một chiều tới channel đã cấu hình |
| Events API | Slack → Ứng dụng | HTTP POST tới Request URL | Signing Secret để xác minh chữ ký request | Nhận event qua endpoint HTTPS có thể truy cập từ Slack |
| Socket Mode | Slack → ứng dụng qua kết nối do ứng dụng mở | WebSocket và envelope/ack | App-level token với `connections:write` để mở kết nối | Nhận event khi không muốn hoặc không thể công bố Request URL |

Điểm dễ nhầm là Socket Mode và Web API đều có thể xuất hiện trong cùng một ứng dụng nhưng phục vụ hai việc khác nhau. Socket Mode đưa event vào ứng dụng; Web API cho phép ứng dụng thực hiện hành động trở lại Slack. Tương tự, Events API và Socket Mode là hai lựa chọn vận chuyển cho luồng nhận event; chúng không thay thế cơ chế gửi thông báo.

## 6. Kết hợp luồng nhận và luồng gửi trong Java/Spring

Một ứng dụng bot thường cần cả nhận lẫn gửi. Ví dụ: người dùng nhắc bot trong channel, ứng dụng nhận event, kiểm tra nội dung, tra cứu dữ liệu nội bộ rồi trả lời vào thread.

```mermaid
sequenceDiagram
    participant U as Người dùng Slack
    participant S as Slack
    participant R as Spring receiver
    participant Q as Queue / worker
    participant A as Slack Web API
    U->>S: Gửi tin nhắn hoặc tương tác
    S->>R: Event qua HTTP hoặc Socket Mode
    R->>R: Xác thực / kiểm tra envelope
    R->>Q: Lưu công việc và event_id
    R-->>S: HTTP 2xx hoặc Socket ack
    Q->>Q: Xử lý nghiệp vụ
    Q->>A: chat.postMessage bằng bot token
    A->>S: Request gửi phản hồi
    S-->>A: API response
```

Nên tách các thành phần theo trách nhiệm:

- `SlackEventReceiver`: nhận HTTP callback hoặc Socket Mode envelope, kiểm tra định dạng và xác thực theo cơ chế tương ứng.
- `EventDeduplicator`: bảo đảm một `event_id` không kích hoạt cùng tác động nghiệp vụ nhiều lần.
- `EventQueue` và worker: xử lý công việc dài, retry nội bộ và lưu trạng thái.
- `SlackMessageSender`: gọi Web API hoặc Incoming Webhook, quản lý token, rate limit và lỗi gửi.
- `NotificationRouter`: quyết định event nào cần phản hồi, channel/thread nào là đích và có cần chuyển sang kênh khác không.

Ví dụ minh họa một HTTP receiver ở mức cấu trúc. Phần `signatureVerifier` cần triển khai đầy đủ theo quy tắc HMAC của Slack và dùng raw body; không được thay bằng kiểm tra một header đơn giản:

```java
@RestController
@RequestMapping("/integrations/slack")
class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventQueue eventQueue;

    SlackEventsController(
            SlackSignatureVerifier signatureVerifier,
            SlackEventQueue eventQueue) {
        this.signatureVerifier = signatureVerifier;
        this.eventQueue = eventQueue;
    }

    @PostMapping("/events")
    ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestBody byte[] rawBody) {

        if (!signatureVerifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        // Parse sau khi xác minh chữ ký. Xử lý url_verification riêng;
        // event_callback được ghi vào queue bền vững trước khi trả 2xx.
        SlackInboundRequest request = parseSlackRequest(rawBody);
        if (request.isUrlVerification()) {
            return ResponseEntity.ok(
                Map.of("challenge", request.challenge()));
        }

        eventQueue.enqueueIfNew(request.eventId(), request);
        return ResponseEntity.ok().build();
    }
}
```

Đây là khung minh họa trách nhiệm, không phải lớp có thể biên dịch độc lập: `SlackSignatureVerifier`, `SlackEventQueue`, `SlackInboundRequest` và `parseSlackRequest` là thành phần ứng dụng cần xây dựng. Trong triển khai thực tế, cần xử lý riêng URL verification theo payload của Slack, giới hạn kích thước body, lỗi parse và trường hợp queue không ghi được. Không trả 2xx nếu chưa lưu được event trong cơ chế tiếp nhận đã cam kết; nếu trả thành công rồi mất event, Slack sẽ không biết ứng dụng chưa lưu được công việc.

Nếu dùng Socket Mode, thay controller HTTP bằng listener nền của SDK hoặc client WebSocket. Phần xử lý sau khi tiếp nhận có thể dùng chung `EventDeduplicator`, queue và worker. Nếu dùng cả HTTP Events API lẫn Socket Mode trong các môi trường khác nhau, nên cấu hình rõ một phương thức nhận đang hoạt động cho từng luồng để tránh đăng ký hai consumer ngoài ý muốn.

## 7. Chọn Events API hay Socket Mode?

Chọn Events API khi ứng dụng có endpoint HTTPS có thể truy cập từ Slack, hạ tầng ingress và chứng thư TLS được quản lý tốt, đồng thời nhóm vận hành quen với mô hình HTTP stateless. Mô hình này dễ tích hợp với Spring MVC/WebFlux, gateway, WAF và hạ tầng quan sát HTTP hiện có.

Chọn Socket Mode khi ứng dụng chạy trong mạng riêng, không thể công bố endpoint nhận callback hoặc muốn nhận event qua kết nối WebSocket do ứng dụng chủ động mở. Mô hình này giảm nhu cầu mở inbound endpoint nhưng cần quản lý kết nối lâu dài, app-level token và quy trình reconnect.

| Tiêu chí | Events API qua HTTP | Socket Mode |
|---|---|---|
| Endpoint công khai | Cần Request URL HTTPS mà Slack truy cập được | Không cần Request URL công khai cho luồng nhận event |
| Kết nối | Slack gửi request đến ứng dụng | Ứng dụng mở và duy trì WebSocket tới Slack |
| Bí mật xác thực | Signing Secret xác minh chữ ký; token riêng cho Web API | App-level token để mở kết nối; bot token riêng nếu gọi Web API |
| Phản hồi tiếp nhận | HTTP response trong thời hạn Slack yêu cầu | Ack envelope theo `envelope_id` trong thời hạn yêu cầu |
| Vận hành | Quản lý ingress, TLS, endpoint và HTTP retry | Quản lý WebSocket, reconnect, heartbeat/lifecycle và listener |
| Hợp với | Dịch vụ có hạ tầng webhook/HTTP sẵn có | Mạng nội bộ, môi trường dev hoặc hệ thống không nhận inbound HTTP |

Hai lựa chọn đều cần xác thực, idempotency, xử lý bất đồng bộ, quan sát lỗi và kiểm thử retry. Socket Mode không làm cho event trở thành exactly-once; Events API cũng không bảo đảm handler nghiệp vụ chỉ chạy một lần. Ứng dụng vẫn phải chống trùng lặp và lưu trạng thái xử lý.

## 8. Lỗi thường gặp và cách kiểm thử

### Lỗi nhầm chiều giao tiếp

Một webhook URL được cấu hình làm endpoint nhận event, hoặc nhóm phát triển chờ Slack tự gọi Web API để gửi tin nhắn. Hãy kiểm tra ai là bên khởi tạo request và endpoint thuộc cơ chế nào. URL Incoming Webhook là đích gửi đi; Request URL Events API là endpoint nhận event.

### Dùng sai token

Bot token không thay thế Signing Secret khi xác minh HTTP event. App-level token cũng không thay thế bot token khi gọi `chat.postMessage`. Hãy đặt tên biến cấu hình rõ nghĩa, ví dụ `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET` và `SLACK_APP_TOKEN`, rồi cấp quyền tối thiểu cho từng token.

### Xử lý quá lâu trước khi ack

Nếu endpoint chờ gọi database, dịch vụ bên ngoài hoặc chạy nghiệp vụ lâu trước khi trả response, Slack có thể timeout và gửi lại event. Hãy kiểm thử với xử lý chậm, đưa việc vào queue bền vững và ack ngay sau khi tiếp nhận an toàn. Với Socket Mode, xác nhận envelope sớm rồi xử lý bất đồng bộ.

### Không chống event trùng lặp

Mô phỏng cùng một `event_id` được giao nhiều lần và xác minh chỉ có một tác động nghiệp vụ được tạo ra. Cần kiểm tra cả trường hợp worker hoàn tất nhưng tiến trình dừng trước khi cập nhật trạng thái, cũng như trường hợp queue nhận lại message sau khi visibility timeout.

### Không xử lý rate limit và lỗi gửi

Khi worker phản hồi event bằng Web API, kiểm thử response `ok: false`, lỗi thiếu scope, channel không hợp lệ, HTTP 429 và lỗi mạng tạm thời. Với 429, tuân thủ `Retry-After`; với lỗi quyền hoặc dữ liệu, sửa cấu hình hoặc đánh dấu thất bại thay vì retry vô hạn.

### Danh sách kiểm thử tối thiểu

- Web API gửi thành công và xử lý response API báo lỗi.
- Incoming Webhook gửi đúng channel đã cấu hình; URL webhook không xuất hiện trong log.
- Events API từ chối chữ ký sai, timestamp quá cũ và body bị thay đổi sau khi ký.
- URL verification trả đúng `challenge`.
- Event hợp lệ được lưu bền vững và endpoint phản hồi trong thời hạn.
- Event retry có cùng `event_id` không tạo hành động trùng.
- Socket Mode mở kết nối, nhận envelope, ack đúng `envelope_id` và xử lý reconnect.
- App-level token, bot token và Signing Secret được nạp từ cấu hình bí mật phù hợp.
- Worker có thể retry công việc nội bộ mà không gửi phản hồi Slack lặp ngoài ý muốn.

## 9. Quy tắc ghi nhớ

Khi đọc một yêu cầu tích hợp Slack, hãy phân loại trước:

1. Nếu ứng dụng muốn **thực hiện hành động trên Slack**, xem xét Slack Web API hoặc Incoming Webhooks.
2. Nếu ứng dụng muốn **được Slack thông báo về một sự kiện**, xem xét Events API qua HTTP hoặc Socket Mode qua WebSocket.
3. Nếu cần vừa nhận vừa phản hồi, kết hợp cơ chế nhận với Web API gửi đi; quản lý riêng endpoint/kết nối, token, scope và vòng đời retry.
4. Dù dùng cách nào, hãy xác thực nguồn gửi, ack nhanh sau khi tiếp nhận an toàn, chống trùng lặp, xử lý rate limit và giữ dữ liệu bí mật ngoài mã nguồn.

Nắm rõ chiều giao tiếp là nền tảng để chọn đúng API, đúng loại token và đúng mô hình triển khai. Khi ranh giới này được thể hiện rõ trong kiến trúc Java/Spring, phần gửi thông báo và phần nhận sự kiện có thể được phát triển, kiểm thử và vận hành độc lập mà vẫn phối hợp trong cùng một ứng dụng.
