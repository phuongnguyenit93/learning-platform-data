# Giới hạn của tích hợp legacy và định hướng dùng Slack app hiện đại

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo qua Incoming Webhooks, Slack Web API, Slack SDK và Block Kit. Một số hệ thống cũ vẫn dùng cấu hình tích hợp được tạo theo mô hình legacy, token lâu năm hoặc webhook URL được lưu trực tiếp trong mã nguồn. Những cách tích hợp này có thể tiếp tục hoạt động trong một số môi trường, nhưng thường thiếu khả năng quản lý vòng đời, phân quyền và định tuyến mà hệ thống thông báo cần khi mở rộng.

Định hướng phù hợp cho phát triển mới là quản lý tích hợp dưới dạng Slack app. Slack app có thể sử dụng Incoming Webhooks cho đích gửi cố định, bot token và Web API cho định tuyến linh hoạt, cùng Events API hoặc interactivity khi ứng dụng cần nhận dữ liệu hay xử lý thao tác từ Slack. Cần phân biệt rõ: Incoming Webhooks vẫn là một khả năng của Slack app hiện đại; bản thân cơ chế webhook không đồng nghĩa với legacy custom integration.

## Phân biệt tích hợp legacy và Slack app hiện đại

Các thuật ngữ thường bị dùng lẫn lộn:

| Khái niệm | Đặc điểm | Cách xử lý trong hệ thống mới |
| --- | --- | --- |
| Legacy custom integration | Cấu hình tích hợp theo mô hình cũ của Slack, thường được tạo và quản lý tách khỏi vòng đời Slack app hiện đại | Kiểm kê nguồn sử dụng, chủ sở hữu, quyền và đích gửi; lập kế hoạch thay thế bằng Slack app |
| Legacy token hoặc token cấp quyền rộng | Thông tin xác thực cũ có thể gắn với người dùng hoặc mô hình quyền trước đây | Không dùng làm mặc định cho tích hợp mới; chuyển sang OAuth và scope tối thiểu phù hợp |
| Incoming Webhook thuộc Slack app | URL bí mật được Slack cấp cho một cấu hình nhận tin cụ thể; app có thể gửi văn bản và Block Kit tới đích đã cấu hình | Tiếp tục sử dụng khi chỉ cần gửi tới một đích ổn định và không cần nhiều thao tác với conversation |
| Bot token của Slack app | Token đại diện cho bot của ứng dụng đã được cài vào workspace hoặc tổ chức | Dùng với Web API khi cần chọn channel, gửi thread, nhận metadata hoặc dùng các phương thức API khác |

Slack app có vòng đời cài đặt và cấp quyền rõ ràng hơn. Ứng dụng khai báo OAuth scopes, được người có quyền cài đặt chấp thuận, rồi nhận thông tin xác thực tương ứng với installation. App có thể được cấu hình bằng manifest để quản lý các thành phần như bot user, quyền, event subscription và interactivity. Khả năng cụ thể phụ thuộc vào loại app, quyền được cấp và chính sách của workspace hoặc Enterprise Grid.

## Những giới hạn cần nhận diện ở tích hợp legacy

### Đích gửi và khả năng định tuyến bị cố định

Một webhook URL được gắn với cấu hình đích nhận. Đây là lựa chọn đơn giản cho một channel cảnh báo ổn định, nhưng không thuận tiện nếu ứng dụng cần chọn channel theo tenant, mức độ nghiêm trọng, môi trường hoặc loại sự cố. Tên channel trong cấu hình cũng không phải định danh bền vững; khi dùng Web API, nên lưu channel ID cùng ngữ cảnh workspace.

Incoming Webhooks hiện đại cũng có đặc tính đích gửi được cấu hình trước. Vì vậy, khi một ứng dụng cần gửi linh hoạt tới nhiều channel, mở DM, hoặc phản hồi vào thread dựa trên dữ liệu runtime, Web API thường phù hợp hơn. Webhook có thể nhận `thread_ts` để gửi vào thread khi ứng dụng đã biết timestamp gốc, nhưng response webhook không cung cấp đầy đủ metadata tin nhắn như response của `chat.postMessage`. Nếu cần lấy timestamp để nối tiếp luồng hội thoại, ứng dụng phải lấy nó từ một nguồn khác hoặc dùng Web API.

### Quyền và danh tính khó quản lý

Tích hợp cũ có thể dựa trên token được tạo từ lâu, tài khoản người dùng đã đổi vai trò hoặc quyền truy cập không còn phù hợp. Khi nhiều dịch vụ cùng chia sẻ một token, rất khó xác định dịch vụ nào đang sử dụng quyền nào và thu hồi riêng một tích hợp khi có sự cố.

Slack app hiện đại sử dụng OAuth scopes để mô tả quyền. Ví dụ, gửi tin bằng bot thường cần `chat:write`; liệt kê hoặc tra cứu conversation có thể cần các scope đọc tương ứng như `channels:read` hoặc `groups:read`, tùy loại channel và API được gọi. Scope `incoming-webhook` được dùng khi app cần cấp Incoming Webhook trong quá trình cài đặt. Chỉ yêu cầu quyền cần thiết cho luồng nghiệp vụ; quyền đọc lịch sử, danh sách người dùng hoặc channel không nên được thêm chỉ vì có thể hữu ích trong tương lai.

### Khó kiểm soát vòng đời và môi trường

Một URL hoặc token được sao chép thủ công qua nhiều môi trường thường không có dấu vết rõ ràng về người tạo, thời điểm cấp, ứng dụng sở hữu và cách thu hồi. Khi nhân sự rời nhóm hoặc workspace thay đổi chính sách, nhóm vận hành có thể không biết cấu hình nào còn được sử dụng.

Slack app tạo ra một đơn vị quản lý có thể kiểm kê: app, installation, scope, bot user và các tính năng được bật. Tuy vậy, app hiện đại vẫn cần quy trình nội bộ để quản lý dev, staging và production, lưu secret, theo dõi người sở hữu và thu hồi credential. Việc tạo Slack app không tự động giải quyết quản trị bí mật.

### Thiếu metadata và khả năng mở rộng luồng tương tác

Một webhook phù hợp cho thao tác gửi một chiều. Khi hệ thống cần biết API đã trả về channel và timestamp nào, kiểm tra lỗi theo mã cụ thể, gửi vào thread hoặc gọi thêm API để tra cứu conversation, Web API đem lại phản hồi có cấu trúc và khả năng điều khiển tốt hơn.

Block Kit có thể được gửi qua Incoming Webhooks hoặc Web API. Tuy nhiên, việc hiển thị button, select menu hay thành phần tương tác chỉ là một nửa luồng. Để xử lý thao tác, Slack app cần bật interactivity và cung cấp endpoint nhận payload tương ứng. Tương tự, muốn nhận sự kiện channel hoặc mention thì app cần cấu hình Events API và các scope cần thiết. Chỉ gửi một JSON có block không tự tạo ra backend xử lý tương tác.

### Vận hành lỗi và giới hạn tốc độ vẫn thuộc trách nhiệm ứng dụng

Dù dùng webhook hay Web API, ứng dụng vẫn phải xử lý timeout, lỗi mạng, giới hạn tốc độ và tình trạng Slack tạm thời không khả dụng. Web API có thể trả HTTP `429` cùng header `Retry-After`; hãy chờ đúng khoảng thời gian Slack chỉ định trước khi thử lại. Với lỗi tạm thời như timeout hoặc một số lỗi máy chủ, dùng retry có giới hạn, backoff và jitter. Với lỗi cấu hình như token không hợp lệ, thiếu scope hoặc channel không truy cập được, cần sửa cấu hình thay vì retry liên tục.

Retry sau timeout có thể tạo tin nhắn trùng nếu Slack đã nhận yêu cầu nhưng ứng dụng chưa nhận được response. Với cảnh báo quan trọng, nên thiết kế mã sự kiện hoặc khóa tương quan, lưu trạng thái gửi và cân nhắc cơ chế chống gửi lặp ở tầng ứng dụng. Không giả định mọi lần retry đều an toàn hoặc có tính idempotent.

## Chọn cơ chế gửi cho từng nhu cầu

| Nhu cầu | Cơ chế phù hợp | Lý do |
| --- | --- | --- |
| Gửi cảnh báo một chiều tới một channel cố định | Incoming Webhook của Slack app | Cấu hình đơn giản, không cần quản lý luồng gọi Web API cho thao tác gửi cơ bản |
| Chọn channel theo tenant, workspace hoặc mức độ sự cố | Web API `chat.postMessage` | Truyền channel ID theo dữ liệu định tuyến tại runtime |
| Gửi trả lời vào thread và lưu timestamp response | Web API `chat.postMessage` | Response có metadata tin nhắn để lưu và dùng cho lần gửi tiếp theo |
| Mở DM hoặc gửi tin tạm thời trong channel | Web API, ví dụ `conversations.open` hoặc `chat.postEphemeral` | Có API chuyên biệt cho conversation và người nhận |
| Tạo nội dung có bố cục | Block Kit qua Incoming Webhooks hoặc Web API | Tái sử dụng block để trình bày cảnh báo có cấu trúc |
| Nhận event hoặc xử lý button/select từ Slack | Slack app với Events API hoặc interactivity | Cần endpoint nhận và xác minh request từ Slack |

Slack SDK là thư viện Java giúp gọi Web API và xử lý kiểu dữ liệu của Slack thuận tiện hơn. SDK không thay thế OAuth, không tự cấp scope và không loại bỏ trách nhiệm bảo vệ token, xử lý rate limit hoặc kiểm tra lỗi nghiệp vụ.

## Kiến trúc đích trong ứng dụng Java/Spring

Nên đặt một lớp gửi thông báo phía sau interface của ứng dụng. Các thành phần nghiệp vụ chỉ tạo thông báo và chọn route; adapter Slack chịu trách nhiệm gọi Incoming Webhook hoặc Web API. Cách tổ chức này giúp chuyển dần từng luồng legacy mà không buộc mọi service nghiệp vụ phải biết token, URL hay chi tiết SDK.

```text
Alert producer
     |
     v
Notification service
     |
     v
Route resolver ------> workspace / channel configuration
     |
     v
Slack delivery interface
     |
     +----> Incoming Webhook adapter
     |
     +----> Web API adapter (Slack SDK)
                    |
                    v
              Slack platform
```

Ví dụ cấu hình Spring chỉ lưu tên biến môi trường hoặc tham chiếu secret. Không commit token hay webhook URL thật vào `application.yml`:

```yaml
notification:
  slack:
    delivery-mode: web-api
    bot-token: ${SLACK_BOT_TOKEN}
    default-channel-id: ${SLACK_DEFAULT_CHANNEL_ID}
```

Có thể ánh xạ cấu hình bằng `@ConfigurationProperties` và inject một provider lấy secret từ môi trường triển khai hoặc secret manager. Nếu dùng nhiều workspace, không nên chỉ có một `default-channel-id`; hãy lưu route theo tenant hoặc installation, trong đó mỗi route liên kết với đúng credential và workspace context.

Ví dụ adapter gửi qua Web API bằng Slack Java SDK:

```java
public final class SlackWebApiSender {
    private final MethodsClient methods;

    public SlackWebApiSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String send(String channelId, String text) throws SlackApiException, IOException {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text));

        if (!response.isOk()) {
            throw new IllegalStateException("Slack rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
```

Đây là ví dụ rút gọn cho một bot token và một lần gửi. Trong ứng dụng thực tế, token nên được cấp qua secret provider, client nên được quản lý theo installation, và lỗi cần được chuyển thành loại lỗi nội bộ để tầng gửi quyết định retry hay đưa vào dead-letter queue. Không ghi token hoặc webhook URL vào log. Nếu gửi vào thread, truyền `threadTs` của tin nhắn gốc và lưu timestamp response khi cần nối tiếp thread.

Với Incoming Webhook, adapter nhận URL từ secret provider và gửi payload JSON chứa `text` hoặc `blocks`. URL này là credential: bất kỳ ai có URL đều có thể gửi tới đích đã cấu hình. Không đặt URL trong mã nguồn, ticket, log hoặc thông báo lỗi. Nếu webhook URL bị lộ, hãy thu hồi hoặc tạo lại cấu hình webhook theo quy trình quản trị của workspace rồi cập nhật secret.

## Các bước chuyển đổi từ legacy

### 1. Kiểm kê luồng đang chạy

Liệt kê từng legacy integration, webhook URL, token, service sử dụng, môi trường, channel đích, loại payload, người sở hữu và tần suất gửi. Tìm cả secret trong cấu hình triển khai và kho bí mật; không in giá trị secret ra báo cáo. Đánh dấu những luồng cần định tuyến động, gửi thread, mention, Block Kit hoặc nhận tương tác.

### 2. Tạo Slack app và xác định quyền

Tạo hoặc chọn Slack app do nhóm sở hữu. Khai báo bot user, OAuth scopes, Incoming Webhooks, event subscriptions và interactivity theo nhu cầu thật. Nếu cần quản lý cấu hình có thể tái tạo, dùng app manifest và lưu manifest cùng quy trình thay đổi cấu hình. Kiểm tra quy trình cài đặt, phê duyệt của workspace admin và chính sách phân phối app.

### 3. Cài app và tạo credential cho đúng môi trường

Thực hiện OAuth/install vào workspace hoặc tổ chức đích. Lưu bot token, webhook URL và signing secret (nếu có endpoint nhận request) trong secret manager của môi trường tương ứng. Tách credential dev, staging và production; giới hạn người có thể đọc secret và ghi nhận chủ sở hữu, ngày cấp, phạm vi sử dụng.

Nếu ứng dụng nhận Events API hoặc interactivity, xác minh chữ ký request bằng signing secret theo cơ chế Slack quy định, kiểm tra timestamp để giảm nguy cơ replay và xử lý payload theo schema. Signing secret phục vụ xác minh request gửi đến ứng dụng; nó không phải bot token dùng để gọi Web API.

### 4. Thay adapter và chuyển cấu hình định tuyến

Giữ interface gửi thông báo của ứng dụng, sau đó thay phần triển khai legacy bằng adapter mới. Chuyển tên channel thành channel ID đã xác minh; gắn channel ID với team ID hoặc installation phù hợp. Với luồng cố định, có thể chuyển sang Incoming Webhook thuộc app. Với luồng cần định tuyến, DM hoặc thread, chuyển sang Web API và bot token.

Không thay credential theo kiểu tìm và thay chuỗi trên toàn repository mà không hiểu từng nơi sử dụng. Một service có thể gửi tới nhiều workspace hoặc dùng token cho các thao tác khác nhau. Hãy chuyển theo route và kiểm tra quyền cần thiết sau mỗi lần cài đặt.

### 5. Kiểm thử và chuyển traffic có kiểm soát

Kiểm thử trong workspace thử nghiệm trước. Xác minh đích gửi, định dạng Block Kit, mention, thread, quyền truy cập, lỗi thiếu scope, timeout, HTTP 429 và hành vi retry. Với luồng nhận request, kiểm tra chữ ký sai, timestamp cũ và payload không hợp lệ.

Khi triển khai production, chuyển từng route hoặc một nhóm service nhỏ, theo dõi tỷ lệ gửi thành công, độ trễ, lỗi Slack và số lần retry. Nếu cần chạy song song để đối chiếu, dùng cơ chế chống gửi trùng và thời gian thử nghiệm có giới hạn; hai adapter cùng phát cảnh báo có thể khiến channel bị nhân đôi thông báo. Sau khi xác nhận luồng mới ổn định, ngừng sử dụng credential legacy và thu hồi chúng theo quy trình của Slack/workspace.

## Kiểm thử cần có sau chuyển đổi

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Bot có `chat:write` và là thành viên channel | Gửi thành công tới channel ID đã cấu hình |
| Bot thiếu scope hoặc không có quyền trong channel | Lỗi được ghi nhận rõ; không retry vô hạn |
| Workspace có hai channel cùng tên | Route vẫn chọn đúng channel ID trong đúng workspace |
| Slack trả HTTP 429 | Chờ theo `Retry-After` rồi thử lại trong giới hạn |
| Request timeout sau khi gửi | Luồng xử lý có cơ chế phát hiện hoặc giảm thiểu thông báo trùng |
| Webhook URL hoặc token thiếu trong môi trường | Ứng dụng báo lỗi cấu hình an toàn, không log giá trị secret |
| Payload Block Kit có button | Button hiển thị; thao tác được xử lý nếu interactivity đã cấu hình |
| Request Events API có chữ ký không hợp lệ | Endpoint từ chối request và không thực thi nghiệp vụ |
| Credential legacy đã thu hồi | Không còn service nào phụ thuộc credential cũ |

## Nguyên tắc vận hành lâu dài

- Mỗi Slack app và installation cần có nhóm hoặc cá nhân chịu trách nhiệm rõ ràng.
- Dùng OAuth scopes tối thiểu và rà soát quyền khi thêm API hoặc tính năng mới.
- Lưu bot token, webhook URL và signing secret trong secret manager; không đưa chúng vào Git, log hoặc dữ liệu telemetry.
- Theo dõi tỷ lệ gửi thành công, mã lỗi, độ trễ, số lần retry và route đích; che dữ liệu nhạy cảm trong log.
- Xử lý HTTP 429 theo `Retry-After`, dùng backoff có jitter cho lỗi tạm thời và giới hạn số lần thử.
- Lưu workspace context cùng channel ID để tránh định tuyến nhầm khi có nhiều workspace hoặc Enterprise Grid.
- Thu hồi credential cũ sau khi cutover và xác nhận không còn workload nào sử dụng chúng.

Chuyển từ tích hợp legacy sang Slack app hiện đại là cơ hội để chuẩn hóa quyền, credential, định tuyến và khả năng quan sát của hệ thống thông báo. Giữ Incoming Webhooks cho luồng một chiều, cố định; dùng Web API khi cần điều khiển conversation và nhận metadata; bật Events API hoặc interactivity khi ứng dụng thực sự cần tương tác hai chiều. Cách chọn này giúp ứng dụng Java/Spring đáp ứng đúng nhu cầu mà vẫn kiểm soát được quyền và vận hành.
