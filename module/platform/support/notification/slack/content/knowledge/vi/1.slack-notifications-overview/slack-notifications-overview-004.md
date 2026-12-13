# Phân biệt thông báo một chiều với bot hội thoại hoặc ứng dụng tương tác

Khi tích hợp Slack vào ứng dụng Java/Spring, cần xác định trước ứng dụng chỉ **gửi thông tin** hay còn **nhận và xử lý hành động từ người dùng**. Hai mục tiêu này dẫn tới kiến trúc, quyền truy cập và cách vận hành khác nhau. Chọn đúng mô hình giúp thông báo đến đúng channel hoặc thread, đồng thời tránh xây dựng một bot phức tạp khi hệ thống chỉ cần phát cảnh báo.

Trong bài này, “thông báo một chiều” là luồng gửi từ ứng dụng của bạn sang Slack mà không cần Slack gửi sự kiện nghiệp vụ ngược lại. “Bot hội thoại” là thành phần nhận tin nhắn hoặc sự kiện từ Slack rồi phản hồi theo ngữ cảnh. “Ứng dụng tương tác” là Slack app nhận thao tác có chủ đích như nhấn nút, chọn menu, dùng slash command hoặc gửi modal. Một ứng dụng tương tác có thể có bot user, nhưng không nhất thiết phải trò chuyện bằng tin nhắn.

## 1. Ba mô hình giải quyết ba nhu cầu

### Thông báo một chiều

Ứng dụng phát sinh một sự kiện, chẳng hạn đơn hàng bị lỗi, bản triển khai hoàn tất hoặc một ticket được chuyển trạng thái. Backend tạo nội dung rồi gửi tới Slack. Luồng xử lý thường kết thúc sau khi Slack chấp nhận yêu cầu gửi.

Mô hình này phù hợp với:

- Cảnh báo vận hành, giám sát và sự cố.
- Thông báo trạng thái công việc hoặc báo cáo định kỳ.
- Thông tin chỉ cần người nhận đọc, không cần phản hồi ngay trong Slack.

Thông báo có thể chứa văn bản, liên kết và Block Kit để trình bày dễ đọc. Có hình thức phong phú không đồng nghĩa với có tương tác: một section hoặc nút chỉ mở URL vẫn có thể thuộc luồng một chiều. Nếu nút cần gửi `action_id` về backend khi được nhấn, ứng dụng đã cần xử lý tương tác.

### Bot hội thoại

Bot nhận nội dung từ người dùng hoặc sự kiện Slack, phân tích yêu cầu, có thể gọi dịch vụ nội bộ, rồi gửi câu trả lời. Ví dụ, người dùng hỏi trạng thái đơn hàng và bot tra cứu hệ thống rồi trả lời trong thread.

Bot thường cần:

- Đăng ký sự kiện phù hợp trong Slack Events API và nhận sự kiện tại backend, hoặc dùng Socket Mode nếu kiến trúc triển khai chọn cách kết nối đó.
- Xác định người dùng, channel và ngữ cảnh cuộc hội thoại.
- Quản lý trạng thái hội thoại khi một yêu cầu kéo dài qua nhiều lượt.
- Chống xử lý lặp sự kiện và phản hồi đúng channel hoặc thread.

Một bot có thể chỉ phản hồi một vài lệnh cố định; không nhất thiết phải dùng mô hình ngôn ngữ hay duy trì hội thoại dài. Điểm phân biệt là bot nhận đầu vào từ Slack và tạo phản hồi dựa trên đầu vào đó.

### Ứng dụng tương tác

Ứng dụng tương tác cho phép người dùng khởi chạy một hành động có cấu trúc ngay trong Slack. Ví dụ: nhấn nút “Nhận xử lý”, chọn một mục trong menu, mở modal để nhập lý do, hoặc chạy `/incident create`.

Slack gửi payload tương tác tới endpoint đã cấu hình. Backend xác thực payload, xác nhận đã nhận thao tác trong thời hạn Slack yêu cầu, sau đó xử lý nghiệp vụ và cập nhật giao diện hoặc gửi thông báo kết quả. Ứng dụng có thể không cần đọc mọi tin nhắn trong channel và cũng không cần duy trì hội thoại tự do.

Một nút Block Kit có `action_id` cần cấu hình Interactivity và endpoint nhận callback. Nút có `url` chỉ điều hướng người dùng tới liên kết; nó không tự tạo callback nghiệp vụ cho backend.

## 2. So sánh nhanh

| Tiêu chí | Thông báo một chiều | Bot hội thoại | Ứng dụng tương tác |
|---|---|---|---|
| Hướng dữ liệu chính | Backend gửi sang Slack | Slack gửi sự kiện, backend phản hồi | Người dùng thao tác, Slack gửi payload, backend xử lý |
| Đầu vào từ Slack | Không cần cho luồng gửi | Tin nhắn hoặc sự kiện đã đăng ký | Button, menu, shortcut, slash command, modal hoặc sự kiện tương tác |
| Trạng thái hội thoại | Thường không cần | Có thể cần theo dõi ngữ cảnh và lượt trao đổi | Thường theo từng thao tác hoặc quy trình |
| Cách gửi nội dung | Incoming Webhooks hoặc Web API | Web API, thường trả lời trong thread | Web API để cập nhật message, mở modal hoặc gửi kết quả |
| Phần cần cấu hình | URL webhook hoặc bot token và quyền gửi | Event subscriptions, quyền đọc cần thiết, endpoint hoặc Socket Mode | Interactivity, endpoint callback và quyền API cần thiết |
| Ví dụ | “Bản deploy đã hoàn tất” | “Bot ơi, ticket này đang ở trạng thái nào?” | Nhấn “Phê duyệt” hoặc mở form yêu cầu hỗ trợ |

Các mô hình có thể kết hợp. Chẳng hạn, một bot hội thoại cũng có thể gửi cảnh báo chủ động; một thông báo có thể có nút mở quy trình phê duyệt. Hãy phân loại theo hành vi mà sản phẩm cần hỗ trợ, không chỉ theo tên gọi “Slack bot”.

## 3. Chọn cách gửi cho thông báo một chiều

Hai cách gửi phổ biến là Incoming Webhooks và Slack Web API. Cả hai đều có thể gửi nội dung văn bản hoặc Block Kit, nhưng khác nhau về cách định tuyến và quyền điều khiển.

### Incoming Webhooks

Incoming Webhook cung cấp một URL bí mật gắn với cấu hình gửi của Slack app, thường là một channel cụ thể. Backend gửi HTTP POST với JSON payload. Đây là lựa chọn gọn khi một luồng thông báo luôn đi tới một channel đã định trước.

Ưu điểm:

- Cấu hình và mã gửi đơn giản.
- Không cần tự quản lý bot token trong từng lời gọi gửi webhook.
- Phù hợp với cảnh báo hoặc cập nhật có đích nhận ổn định.

Giới hạn cần tính đến:

- URL webhook là bí mật có quyền gửi tin; ai có URL có thể sử dụng nó, vì vậy phải bảo vệ như credential.
- URL được gắn với channel đã chọn khi cài đặt. Nếu cần chọn channel động theo tenant, môi trường hoặc loại sự cố, Web API thường phù hợp hơn.
- Phản hồi thành công của webhook không cung cấp đầy đủ thông tin message như `ts` và `channel` mà `chat.postMessage` trả về. Nếu cần quản lý message hoặc tiếp tục thread một cách có kiểm soát, hãy cân nhắc Web API.

Ví dụ Spring dùng `WebClient`:

```java
@Service
public class SlackWebhookNotifier {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookNotifier(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public Mono<Void> send(String message) {
        Map<String, String> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUrl)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(String.class)
                .flatMap(body -> "ok".equalsIgnoreCase(body.trim())
                        ? Mono.empty()
                        : Mono.error(new IllegalStateException(
                                "Slack webhook returned an unexpected response")));
    }
}
```

Ví dụ giả định ứng dụng đã có dependency Spring WebFlux và cấu hình `WebClient`. `retrieve()` sẽ phát sinh lỗi với HTTP status không thành công; lớp gọi phía trên cần ghi nhận lỗi và áp dụng chính sách retry phù hợp. Không đặt URL webhook trực tiếp trong mã nguồn hoặc commit file cấu hình chứa giá trị thật.

### Slack Web API và Slack SDK

Web API phù hợp khi backend cần chọn channel theo dữ liệu nghiệp vụ, gửi vào thread, cập nhật hoặc xóa message, hoặc dùng nhiều phương thức Slack khác. Với `chat.postMessage`, backend truyền channel ID và nội dung; khi trả lời trong thread, truyền thêm `thread_ts` của message gốc.

Ví dụ rút gọn với Slack Java SDK:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(message)
        .threadTs(threadTs)); // Bỏ threadTs nếu gửi message mới trong channel

if (!response.isOk()) {
    throw new IllegalStateException(
            "Slack chat.postMessage failed: " + response.getError());
}

String postedMessageTs = response.getTs();
```

Đây là đoạn minh họa cách gọi; trong mã thực tế nên bọc lời gọi Slack trong service riêng, xử lý ngoại lệ mạng và kiểm tra response. Nếu gửi message mới, không truyền `thread_ts`. Nếu trả lời thread, dùng đúng timestamp của message gốc. Lưu lại `channel` và `ts` từ response khi quy trình cần tham chiếu message sau này.

Bot token cần được cấp các scope tối thiểu tương ứng, thường có `chat:write` cho thao tác gửi. Bot phải có quyền truy cập channel đích; mời bot vào channel là cách rõ ràng để bảo đảm điều kiện này. Dùng channel ID lấy từ cấu hình hoặc dữ liệu đã xác thực thay vì phụ thuộc vào tên channel có thể đổi.

### Dùng Block Kit đúng mục đích

Block Kit giúp tổ chức nội dung thành section, context, divider, button và các thành phần giao diện khác. Ví dụ thông báo triển khai có thể hiển thị môi trường, phiên bản, người thực hiện và liên kết tới bản ghi triển khai.

```json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Triển khai thành công*\nDịch vụ: `billing-api`\nMôi trường: `staging`"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "Xem bản triển khai" },
          "url": "https://example.invalid/deployments/123"
        }
      ]
    }
  ]
}
```

Nút trong ví dụ chỉ mở liên kết nên không cần backend xử lý một action callback. Nếu đổi thành nút có `action_id` để người dùng xác nhận hoặc nhận xử lý, phải cấu hình Interactivity và xây dựng endpoint tiếp nhận payload. Khi đó hệ thống đã có một luồng tương tác.

## 4. Khi nào cần bot hội thoại?

Chọn bot khi người dùng cần gửi yêu cầu bằng tin nhắn hoặc khi Slack event là đầu vào nghiệp vụ. Ví dụ, người dùng nhắc bot trong channel để tra cứu ticket. Luồng điển hình như sau:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Slack
    participant App as Spring Boot
    participant Service as Dịch vụ nội bộ
    User->>Slack: Gửi tin nhắn hoặc mention bot
    Slack->>App: Event payload
    App->>App: Xác thực và chống xử lý trùng
    App-->>Slack: Xác nhận đã nhận event
    App->>Service: Tra cứu hoặc thực hiện nghiệp vụ
    Service-->>App: Kết quả
    App->>Slack: chat.postMessage vào thread
    Slack-->>User: Hiển thị câu trả lời
```

Endpoint nhận Events API phải phản hồi xác nhận nhanh theo yêu cầu của Slack. Không nên thực hiện truy vấn chậm hoặc tác vụ kéo dài ngay trong request nhận event. Có thể đưa công việc vào queue sau khi xác thực và ghi nhận event, rồi xử lý ở worker. Lưu `event_id` hoặc định danh phù hợp để phát hiện sự kiện gửi lại; Slack có thể retry khi không nhận được xác nhận đúng hạn.

Chỉ đăng ký những event cần thiết và chỉ xin scope đọc dữ liệu tương ứng. Ví dụ, bot chỉ phản hồi khi được mention sẽ có phạm vi truy cập khác với bot cần đọc mọi message trong một channel. Không xin quyền đọc toàn bộ workspace chỉ để gửi một câu trả lời đơn giản.

## 5. Khi nào cần ứng dụng tương tác?

Chọn Interactivity khi người dùng cần thao tác có cấu trúc thay vì nhập một câu hội thoại. Ví dụ: nút “Nhận xử lý” trong cảnh báo, menu chọn mức độ ưu tiên, modal nhập nguyên nhân hoặc slash command tạo incident.

Luồng xử lý phổ biến:

1. Backend gửi message có Block Kit, hoặc người dùng gọi shortcut/slash command.
2. Người dùng thao tác trên Slack.
3. Slack gửi interaction payload đến Request URL đã cấu hình.
4. Backend xác minh chữ ký, kiểm tra người dùng và ngữ cảnh, sau đó xác nhận payload trong thời hạn Slack yêu cầu.
5. Backend thực hiện nghiệp vụ; nếu cần thời gian dài thì đẩy vào queue.
6. Backend cập nhật message, phản hồi qua cơ chế được payload cung cấp, hoặc gửi kết quả bằng Web API.

Endpoint phải xác minh `X-Slack-Signature` bằng Signing Secret của ứng dụng và timestamp đi kèm, dựa trên raw request body theo hướng dẫn của Slack. Cần từ chối timestamp quá cũ để giảm nguy cơ phát lại request. Không coi payload JSON là đáng tin chỉ vì request đến endpoint công khai; cũng cần kiểm tra `user`, channel, message và `action_id` có hợp lệ với nghiệp vụ hay không.

Slack yêu cầu ứng dụng xác nhận interaction nhanh, thường trong khoảng ba giây. Vì vậy, hãy xác thực và trả ACK trước, rồi xử lý phần nặng bất đồng bộ. Với modal, các thao tác mở hoặc cập nhật view có ràng buộc thời hạn riêng; hãy dùng đúng `trigger_id` hoặc thông tin phản hồi trong payload và không giữ chúng để dùng về sau.

## 6. Quy tắc chọn mô hình

- Chỉ cần đẩy cảnh báo từ hệ thống tới một channel ổn định: bắt đầu với Incoming Webhooks.
- Cần chọn channel động, gửi thread, lưu timestamp hoặc quản lý message: dùng Web API, có thể gọi qua Slack Java SDK.
- Cần người dùng hỏi bằng tin nhắn và nhận câu trả lời theo ngữ cảnh: xây dựng bot nhận Events API hoặc dùng Socket Mode.
- Cần người dùng nhấn nút, chọn menu, mở form hoặc chạy lệnh: cấu hình Interactivity hoặc slash commands.
- Cần cả cảnh báo và thao tác xử lý: gửi message bằng Web API/Block Kit rồi nhận callback tương tác. Chỉ bổ sung bot hội thoại nếu sản phẩm thực sự cần nhận và hiểu tin nhắn.

Trước khi chọn, hãy trả lời ba câu hỏi: ai khởi tạo luồng, backend có cần nhận dữ liệu từ Slack không, và người nhận có cần thực hiện nghiệp vụ ngay trong Slack không. Ba câu trả lời này thường đủ để xác định mô hình ban đầu.

## 7. Vận hành tin cậy và bảo vệ thông tin

### Bảo vệ credential và payload

- Lưu webhook URL, bot token và Signing Secret trong secret manager hoặc biến môi trường được quản lý an toàn. Không commit chúng vào Git, không ghi chúng vào log và không đưa chúng vào thông báo lỗi.
- Phân quyền theo nguyên tắc tối thiểu. Tách token theo môi trường và thu hồi hoặc xoay vòng credential khi bị lộ.
- Giới hạn dữ liệu gửi lên Slack. Không gửi access token, mật khẩu, dữ liệu cá nhân hoặc nội dung nhạy cảm nếu channel không được phép tiếp nhận.
- Với callback, xác minh chữ ký trên raw body, kiểm tra timestamp và xác thực quyền của người thực hiện hành động.

### Rate limit, retry và lỗi gửi

Rate limit của Slack phụ thuộc phương thức API và ngữ cảnh workspace. Khi Web API trả HTTP `429`, đọc header `Retry-After` và đợi đúng khoảng thời gian được chỉ định. Với lỗi mạng tạm thời hoặc lỗi máy chủ có thể thử lại theo exponential backoff kèm jitter. Tránh retry liên tục vì sẽ làm tăng tải và có thể khiến cảnh báo dồn thành nhiều bản sao.

Phân loại lỗi trước khi retry:

| Tình huống | Cách xử lý gợi ý |
|---|---|
| HTTP `429` | Tôn trọng `Retry-After`, xếp lịch gửi lại |
| Timeout hoặc lỗi mạng tạm thời | Retry có giới hạn, backoff và jitter; lưu ý kết quả lần gửi trước có thể chưa rõ |
| HTTP `5xx` | Retry có giới hạn và ghi nhận lần thất bại |
| Token sai hoặc thiếu scope | Dừng retry tự động, báo lỗi cấu hình và sửa quyền |
| Channel không tồn tại hoặc bot không có quyền truy cập | Kiểm tra channel ID, membership và cấu hình định tuyến |
| Payload không hợp lệ | Sửa dữ liệu hoặc formatter; không retry nguyên payload lỗi |

Đối với hệ thống phát nhiều cảnh báo, dùng queue hoặc transactional outbox để tách giao dịch nghiệp vụ khỏi việc gửi Slack. Mỗi thông báo nên có mã sự kiện nội bộ để theo dõi và chống tạo bản ghi gửi trùng trong ứng dụng. Timeout sau khi gửi có thể xảy ra khi Slack đã nhận message nhưng backend chưa nhận được response; vì vậy retry mù có thể tạo bản sao. Cần xác định rõ chính sách cho trường hợp kết quả không chắc chắn, ghi nhận số lần thử và đưa thông báo lỗi kéo dài vào dead-letter queue hoặc hàng chờ xử lý thủ công.

Đặt giới hạn tốc độ theo channel và loại thông báo. Có thể gộp các sự kiện tương tự trong một khoảng thời gian, dùng thread cho các cập nhật thuộc cùng sự cố, hoặc ưu tiên cảnh báo nghiêm trọng. Một channel vận hành chỉ nên nhận nội dung giúp người trực đưa ra hành động tiếp theo.

### Theo dõi kết quả gửi

Ghi log có cấu trúc với mã sự kiện nội bộ, loại thông báo, channel đích đã được phép ghi log, số lần thử, thời gian xử lý và mã lỗi Slack nếu có. Không ghi token, webhook URL, Signing Secret hoặc toàn bộ payload nhạy cảm. Theo dõi tỷ lệ gửi thành công, số lần retry, độ trễ và số message bị đưa vào hàng chờ lỗi.

Phân biệt “Slack đã chấp nhận yêu cầu gửi” với “người nhận đã đọc thông báo”. Response thành công từ webhook hoặc Web API chỉ xác nhận việc xử lý yêu cầu ở phía Slack; nó không chứng minh người dùng đã nhìn thấy hoặc hành động theo thông báo.

## 8. Kiểm thử theo đúng mô hình

Với thông báo một chiều, kiểm thử formatter và quy tắc định tuyến độc lập với Slack. Dùng mock HTTP server hoặc công cụ tương đương để xác minh request JSON, channel đích, thread timestamp và cách ứng dụng xử lý các response thành công hoặc lỗi.

Với bot hội thoại, kiểm thử việc xác thực event, lọc event không liên quan, chống xử lý trùng, xử lý mention và gửi câu trả lời vào đúng thread. Thêm trường hợp Slack gửi lại event hoặc backend xử lý nghiệp vụ quá thời hạn phản hồi.

Với ứng dụng tương tác, kiểm thử chữ ký hợp lệ và không hợp lệ, timestamp cũ, `action_id` không được hỗ trợ, người dùng không có quyền và payload bị gửi lặp. Kiểm thử việc ACK nhanh và việc xử lý bất đồng bộ sau ACK.

Ở cả ba mô hình, cần có kiểm thử cho `429` kèm `Retry-After`, timeout, `5xx`, token thiếu quyền, channel không hợp lệ và payload sai định dạng. Dùng credential và workspace thử nghiệm riêng; không gửi test message vào channel vận hành thật. Kiểm tra log để bảo đảm bí mật không xuất hiện trong output.

## 9. Checklist trước khi đưa vào sử dụng

- [ ] Đã xác định rõ luồng chỉ gửi, hội thoại hay nhận thao tác tương tác.
- [ ] Đã chọn Incoming Webhooks hoặc Web API theo yêu cầu định tuyến và quản lý message.
- [ ] Channel ID, thread timestamp và quy tắc định tuyến được kiểm tra trước khi gửi.
- [ ] Webhook URL, bot token và Signing Secret được lưu như bí mật.
- [ ] Scope và quyền truy cập channel ở mức tối thiểu cần thiết.
- [ ] Callback tương tác được xác minh chữ ký và kiểm tra quyền người dùng.
- [ ] Có xử lý rate limit, `Retry-After`, timeout, lỗi tạm thời và lỗi cấu hình.
- [ ] Có chống xử lý trùng, giới hạn retry và cơ chế theo dõi thông báo lỗi.
- [ ] Log và nội dung Slack không làm lộ credential hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm thử thành công, lỗi và tình huống Slack gửi lại request trong workspace thử nghiệm.

Thiết kế tốt bắt đầu từ một luồng đơn giản đáp ứng đúng nhu cầu. Nếu hệ thống chỉ cần thông báo, một webhook hoặc lời gọi Web API là đủ. Khi xuất hiện yêu cầu nhận câu hỏi hoặc thao tác từ người dùng, hãy bổ sung Events API hay Interactivity cùng cơ chế xác thực, xử lý bất đồng bộ và kiểm thử tương ứng.
