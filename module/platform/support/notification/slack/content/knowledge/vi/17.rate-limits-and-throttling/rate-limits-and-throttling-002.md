# Khác biệt giới hạn gửi tin với giới hạn đọc lịch sử hoặc phản hồi

Slack áp dụng cơ chế rate limit khác nhau cho việc đăng message và việc đọc dữ liệu cuộc trò chuyện. Gửi message qua `chat.postMessage` hoặc Incoming Webhook chịu giới hạn đăng tin đặc biệt, thường là khoảng một message mỗi giây trên mỗi channel, đồng thời có giới hạn tổng ở cấp workspace. Trong khi đó, `conversations.history` và `conversations.replies` là các Web API đọc dữ liệu, chịu rate limit theo tier của từng method và có thể bị giới hạn chặt hơn tùy loại ứng dụng Slack.

Sự khác biệt này quan trọng khi xây dựng hệ thống SUPPORT_NOTIFICATION_SLACK bằng Java/Spring. Một service có thể gửi cảnh báo ổn định nhưng vẫn bị giới hạn khi liên tục đọc lịch sử để tìm message mới hoặc lấy nội dung thread. Ngược lại, giảm tần suất đọc không tự động giải quyết việc gửi nhiều message vào cùng channel. Cần thiết kế hai luồng gửi và đọc với bộ điều tiết riêng.

## 1. Trước hết, phân biệt API gửi và API đọc

Các method có tên gần giống nhau nhưng thực hiện những công việc khác nhau:

| Method | Hành động | Loại giới hạn chính |
|---|---|---|
| `chat.postMessage` | Đăng message mới vào channel, DM hoặc thread | Special posting limit theo channel và workspace |
| Incoming Webhook | Đăng message vào channel được gắn với webhook | Posting limit theo channel |
| `conversations.history` | Đọc một phần lịch sử message của conversation | Web API tier theo method/workspace/app |
| `conversations.replies` | Đọc message gốc và các reply trong một thread | Web API tier theo method/workspace/app |
| `chat.update` | Cập nhật message đã gửi | Tier của method cập nhật |

Điểm dễ nhầm nhất là từ “reply” trong tên `conversations.replies`. Method này dùng để **đọc** thread. Muốn **gửi** một reply vào thread, ứng dụng vẫn gọi `chat.postMessage` và truyền `thread_ts`. Vì vậy, gửi một reply vào thread vẫn tiêu thụ giới hạn đăng message của channel; gọi `conversations.replies` để tải thread tiêu thụ giới hạn đọc của method đó.

Ví dụ hai thao tác có ý nghĩa khác nhau:

~~~java
// Gửi reply mới vào thread: đây là một lần đăng message.
ChatPostMessageResponse sent = methods.chatPostMessage(request -> request
        .channel(channelId)
        .threadTs(parentMessageTs)
        .text("Đã khôi phục kết nối database."));

// Đọc nội dung thread: đây là một lần gọi API đọc.
ConversationsRepliesResponse thread = methods.conversationsReplies(request -> request
        .channel(channelId)
        .ts(parentMessageTs)
        .limit(100));
~~~

Không thay lời gọi gửi bằng lời gọi đọc hoặc ngược lại. Hai thao tác có mục tiêu, quyền truy cập và rate limit khác nhau.

## 2. Giới hạn khi đăng message: theo channel và workspace

Slack mô tả giới hạn đăng message đặc biệt: thông thường ứng dụng có thể đăng khoảng **một message mỗi giây trên mỗi channel**. Quy tắc này áp dụng cho `chat.postMessage`, Incoming Webhooks và các cách đăng message khác. Slack cho phép một số burst ngắn, nhưng nếu vượt mức trong thời gian dài, ứng dụng sẽ bị rate limit. Burst không phải cam kết rằng mọi message đều được lưu hoặc hiển thị.

Ngoài giới hạn theo channel, Slack còn duy trì giới hạn tổng ở cấp workspace. Tài liệu `chat.postMessage` mô tả giới hạn workspace-wide ở mức vài trăm message mỗi phút; không nên tự coi một con số cố định là quota được bảo đảm cho mọi workspace hoặc mọi thời điểm.

Ví dụ:

- Ứng dụng gửi 10 cảnh báo liên tiếp vào `#ops-alerts`. Dù mỗi request hợp lệ, tốc độ dồn vào một channel có thể vượt mức đăng tin.
- Ứng dụng gửi cảnh báo tới 10 channel khác nhau. Mỗi channel có giới hạn riêng, nhưng tổng lưu lượng vẫn có thể chạm giới hạn workspace-wide.
- Ứng dụng gửi reply vào thread của `#ops-alerts`. Đây vẫn là message đăng trong channel đó, không phải một quota riêng chỉ dành cho thread.
- Ứng dụng gửi qua Incoming Webhook. Việc không dùng `chat.postMessage` không giúp bỏ qua giới hạn đăng message.

Do đó, không nên chỉ tạo một semaphore toàn cục rồi cho rằng đã điều tiết đúng. Bộ điều tiết gửi tin cần theo dõi ít nhất channel đích và workspace, đồng thời xử lý giới hạn tổng nếu lưu lượng lớn.

## 3. Giới hạn khi đọc: Web API rate limit tiers

Phần lớn Web API methods được xếp vào các tier. Các tier được áp dụng theo **method, workspace/team và app**. Một cách đọc tổng quát từ tài liệu Slack:

| Tier | Mức truy cập được công bố | Ghi chú |
|---|---:|---|
| Tier 1 | 1+ request/phút | Dành cho method có giới hạn chặt; có thể có burst nhỏ |
| Tier 2 | 20+ request/phút | Có thể có burst ngắn |
| Tier 3 | 50+ request/phút | Thường gặp ở method đọc collection có pagination |
| Tier 4 | 100+ request/phút | Mức truy cập cao hơn, vẫn có thể có burst |
| Special | Tùy method | Có quy tắc riêng, ví dụ đăng message |

Các mức trên là ngưỡng tối thiểu được Slack công bố cho từng tier, không phải lời hứa rằng mọi ứng dụng luôn có đúng số request đó. Slack có thể thay đổi giới hạn và burst behavior. Hãy xem mục Rate Limits trên trang reference của từng method trước khi đặt cấu hình production.

`conversations.history` và `conversations.replies` thông thường được xếp Tier 3. Nhưng không thể kết luận mọi ứng dụng đều được gọi hai method này 50+ lần/phút: Slack có ngoại lệ cho ứng dụng thương mại được phân phối ngoài Slack Marketplace.

## 4. Ngoại lệ cho ứng dụng thương mại ngoài Slack Marketplace

Slack đã áp dụng giới hạn thấp hơn cho `conversations.history` và `conversations.replies` đối với các ứng dụng thương mại phân phối ngoài Marketplace, còn gọi là unlisted apps. Với nhóm cài đặt thuộc phạm vi thay đổi, giới hạn được hạ từ Tier 3 xuống Tier 1:

- Tối đa một request mỗi phút cho từng method trong từng workspace của app.
- `limit` mặc định và tối đa là 15 message cho mỗi request.
- Gửi `limit=100` không làm tăng số kết quả: Slack vẫn chỉ trả tối đa 15 message trong nhóm áp dụng giới hạn này.

Các ứng dụng nội bộ do khách hàng tự xây dựng và ứng dụng được Slack Marketplace phê duyệt không chịu thay đổi giới hạn này; tài liệu Slack mô tả chúng giữ Tier 3 và giới hạn số lượng kết quả cao hơn. Với custom/internal apps, tài liệu FAQ nêu mức 50+ request/phút và tối đa 1.000 message mỗi request.

Cần phân biệt loại app và installation:

| Loại ứng dụng | Cách áp dụng cho history/replies |
|---|---|
| Internal customer-built app trong workspace/org của chính tổ chức | Không áp dụng giới hạn mới cho unlisted app |
| App được Slack Marketplace phê duyệt | Giữ Tier 3 |
| App thương mại unlisted thuộc phạm vi chính sách | Tier 1, một request/phút và tối đa 15 message/request |
| App có installation cũ hoặc trạng thái phân phối chuyển tiếp | Kiểm tra thông báo và chính sách áp dụng cho đúng installation |

**Lưu ý khi xác định installation cũ:** tài liệu Slack có các mô tả chuyển tiếp khác nhau giữa trang changelog, FAQ và trang reference theo method về việc những installation unlisted đã tồn tại trước ngày 29/05/2025 có tiếp tục được miễn hay không và thời điểm rollout. Không suy đoán exemption chỉ từ ngày cài app. Hãy kiểm tra loại app, installation cụ thể và thông báo chính thức Slack nhận được. Khi chưa xác nhận được, thiết kế luồng đọc theo mức thận trọng một request/phút và 15 message/request để tránh phụ thuộc vào quota cao hơn.

Các giới hạn này nhắm vào hai method đọc dữ liệu hội thoại, không đồng nghĩa `chat.postMessage` cũng bị chuyển sang Tier 1. Luồng đăng message vẫn tuân theo special posting limit.

## 5. Vì sao history và replies có giới hạn riêng?

`conversations.history` có thể đọc nhiều message trong một conversation. `conversations.replies` có thể lấy toàn bộ nội dung của một thread. Nếu một ứng dụng gọi hai method này liên tục trên nhiều channel, nó có thể thu thập một lượng lớn nội dung trò chuyện, bao gồm dữ liệu nội bộ hoặc nhạy cảm.

Slack giới hạn hai method này để giảm việc thu thập dữ liệu hội thoại hàng loạt bởi ứng dụng không được Marketplace phê duyệt. Vì vậy, giới hạn đọc không chỉ là cách giữ hệ thống API ổn định; nó còn liên quan đến bảo vệ dữ liệu workspace.

Trước khi dùng history để xây một chức năng, hãy tự hỏi ứng dụng thực sự cần:

- Toàn bộ lịch sử channel?
- Chỉ message mới sau lần đồng bộ trước?
- Một thread cụ thể mà người dùng đang xử lý?
- Một trạng thái nghiệp vụ đã được ứng dụng lưu trong database?
- Một thông báo sự kiện mới được Slack đẩy tới app?

Nhiều use case chỉ cần một phần ngữ cảnh. Không nên tải toàn bộ lịch sử channel nếu ứng dụng chỉ cần biết một incident vừa được tạo hoặc một thread vừa có reply.

## 6. Pagination: mỗi trang là một request

Cả `conversations.history` và `conversations.replies` đều hỗ trợ cursor-based pagination. Mỗi lần gọi API để lấy trang kế tiếp vẫn là một request và tiêu thụ quota của method tương ứng.

Ví dụ đọc history theo cursor:

~~~java
ConversationsHistoryResponse page1 = methods.conversationsHistory(request -> request
        .channel(channelId)
        .limit(100));

String nextCursor = page1.getResponseMetadata() == null
        ? null
        : page1.getResponseMetadata().getNextCursor();

if (nextCursor != null && !nextCursor.isBlank()) {
    ConversationsHistoryResponse page2 = methods.conversationsHistory(request -> request
            .channel(channelId)
            .limit(100)
            .cursor(nextCursor));
}
~~~

Với ứng dụng bị giới hạn 15 message/request, hãy đặt `limit` không vượt 15 và tính trước số trang cần đọc. Nếu cần đọc 60 message, tối thiểu phải có bốn request; với giới hạn một request/phút, việc đọc đủ dữ liệu có thể kéo dài vài phút. Không gọi tất cả trang cùng lúc bằng `CompletableFuture.allOf` vì điều đó không làm quota tăng lên.

Với thread, `conversations.replies` yêu cầu `channel` và `ts`. `ts` phải là timestamp của message gốc hoặc một message trong thread hợp lệ. Response có thể có `has_more` và `response_metadata.next_cursor`; nếu còn trang, lần gọi tiếp theo cũng tiêu thụ quota đọc của `conversations.replies`.

Đặt `limit` lớn hơn không làm giảm số request nếu response thực tế vẫn bị giới hạn bởi policy của app. Ngược lại, đặt limit quá nhỏ có thể khiến ứng dụng phải phân trang nhiều lần hơn cần thiết.

## 7. Ví dụ thiết kế hai luồng điều tiết riêng

Một dịch vụ thông báo nên có hai luồng xử lý độc lập:

~~~mermaid
flowchart TB
    E[Business event] --> SQ[Send queue]
    SQ --> SR[Sender throttle]
    SR --> POST[chat.postMessage / Incoming Webhook]
    POST --> SC[Per-channel and workspace posting limits]

    REQ[Need conversation context] --> RQ[Read queue]
    RQ --> RR[Read method limiter]
    RR --> HIST[conversations.history]
    RR --> REPL[conversations.replies]
    HIST --> RC[Per-method, per-workspace, per-app tiers]
    REPL --> RC
~~~

Luồng gửi cần điều tiết theo channel và workspace. Luồng đọc cần điều tiết riêng theo method và workspace/app. Không nên dùng một bộ đếm chung cho tất cả API vì một lần đọc history không tiêu thụ cùng bucket với một lần gửi message.

Ví dụ cấu hình quota nội bộ:

| Key điều tiết | Áp dụng cho | Trạng thái cần theo dõi |
|---|---|---|
| post:{workspace}:{channel} | Gửi message vào một channel | Thời điểm được gửi tiếp theo |
| post-workspace:{workspace} | Tổng lượng message gửi trong workspace | Số message trong cửa sổ thời gian |
| history:{workspace}:{app} | Đọc history | Thời điểm gọi tiếp theo, tier app |
| replies:{workspace}:{app} | Đọc thread | Thời điểm gọi tiếp theo, tier app |

Các key trên là thiết kế nội bộ gợi ý, không phải tên bucket Slack công bố. Có thể dùng Redis hoặc một queue có scheduler để chia sẻ trạng thái giữa nhiều instance. Với ứng dụng chỉ chạy một instance và lưu lượng thấp, một scheduler cục bộ có thể đủ, nhưng cần chuyển sang điều phối dùng chung khi scale ngang.

## 8. Xử lý HTTP 429 và Retry-After

Khi vượt rate limit trên HTTP-based API của Slack, response thường là `HTTP 429 Too Many Requests` và có header `Retry-After` chứa số giây phải chờ trước khi thử lại.

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Ứng dụng cần:

1. Đọc `Retry-After` từ response.
2. Tính thời điểm retry sớm nhất.
3. Đưa request vào hàng đợi chờ thay vì gọi lại ngay.
4. Sau thời gian chờ, thử lại theo chính sách retry có giới hạn.
5. Ghi nhận method, workspace, channel (nếu là gửi message), thời gian chờ và số lần retry.

Theo tài liệu Slack, khi một method bị rate limit trong một workspace, các lời gọi tiếp theo tới **cùng method trên workspace đó** bị giới hạn theo thời gian được chỉ ra. Những method khác của workspace và cùng method ở workspace khác không tự động bị khóa bởi response đó. Vì vậy, không nên dừng toàn bộ Slack integration chỉ vì một lần gọi history bị 429.

Đối với đăng message, cần tôn trọng thời gian retry mà Slack trả về và tiếp tục điều tiết theo channel. Nếu chỉ chờ xong rồi xả toàn bộ queue cùng lúc, ứng dụng có thể lập tức chạm giới hạn lần nữa.

Không retry vô hạn. Dùng số lần thử tối đa, backoff và jitter cho lỗi tạm thời không có Retry-After. Lỗi thiếu scope, token bị revoke, channel không tồn tại hoặc payload sai phải được sửa nguyên nhân trước khi gửi lại.

## 9. Điều tiết message gửi trong Java/Spring

Nếu dùng Slack Java SDK, cần phân biệt hai client:

- `MethodsClient` là client đồng bộ. Theo hướng dẫn Java Slack SDK, client này gửi request ngay và không chủ động xếp hàng để điều tiết rate limit.
- `AsyncMethodsClient` có queue nội bộ và hỗ trợ theo dõi rate limit tốt hơn. Nó có thể trì hoãn request để tránh vượt giới hạn và mặc định tự retry response HTTP 429.

Ví dụ tạo async client:

~~~java
SlackConfig config = new SlackConfig();
Slack slack = Slack.getInstance(config);

AsyncMethodsClient methods = slack.methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> result =
        methods.chatPostMessage(request -> request
                .channel(channelId)
                .text("Database connection recovered."));
~~~

Với luồng gửi nhiều message, async client giúp xếp hàng thay vì phát tất cả request cùng lúc. Tuy nhiên, queue trong SDK không thay thế thiết kế outbox hoặc queue bền vững của ứng dụng. Nếu JVM dừng, hàng đợi trong bộ nhớ có thể mất công việc chưa được xử lý.

Nếu muốn tự quản lý HTTP 429 thay vì để SDK retry, có thể bật `rejectRateLimitedCalls` trong `MethodsConfig` trước khi tạo client:

~~~java
SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

Khi bật tùy chọn này, lời gọi bị HTTP 429 sẽ hoàn tất bất thường. Ứng dụng có thể đọc response và header `Retry-After` để lên lịch lại. Tùy chọn này điều chỉnh xử lý HTTP 429 của async methods client; không biến lỗi API dạng HTTP 200 với `ok=false` thành rate-limit exception.

Dù dùng chế độ tự retry hay tự retry, chỉ nên có một tầng sở hữu chính sách retry. Tránh để SDK, WebClient và worker cùng retry độc lập khiến số request tăng theo cấp số nhân.

## 10. Phối hợp rate limit khi chạy nhiều JVM

Mặc định, metrics datastore của Slack Java SDK dùng bộ nhớ trong JVM. Nếu ứng dụng chạy nhiều pod, mỗi pod có thể chỉ nhìn thấy lưu lượng do chính pod đó tạo ra. Một bộ điều tiết local vì vậy có thể đánh giá thấp tổng lưu lượng của app trên workspace.

Slack Java SDK hỗ trợ một số cách cấu hình:

- Dùng `MemoryMetricsDatastore(numberOfNodes)` khi số node của cùng ứng dụng được biết và cố định, để SDK tính đến quy mô nhiều node theo cấu hình.
- Dùng `RedisMetricsDatastore` để gom metrics qua một Redis datastore dùng chung giữa các node.
- Dùng cùng executor/configuration phù hợp cho các API clients của cùng Slack app để chia sẻ metrics theo thiết kế của SDK.

Ví dụ cấu hình Redis:

~~~java
SlackConfig config = new SlackConfig();

JedisPool jedisPool = new JedisPool("redis-host", 6379);
config.getMethodsConfig().setMetricsDatastore(
        new RedisMetricsDatastore("slack-rate-limit", jedisPool));

Slack slack = Slack.getInstance(config);
AsyncMethodsClient methods = slack.methodsAsync(botToken);
~~~

Đây là ví dụ khái niệm; cần cấu hình pool, timeout, authentication và lifecycle của Redis client theo môi trường triển khai. Redis datastore giúp các node chia sẻ metrics điều tiết. Nó không thay thế queue bền vững, idempotency hoặc xử lý kết quả gửi chưa xác định.

Nếu không dùng datastore chia sẻ, hãy xây dựng limiter phân tán riêng hoặc giới hạn số node và phân bổ quota có chủ đích. Không để mỗi instance tự giả định rằng nó có toàn bộ quota của workspace.

## 11. Điều tiết Incoming Webhooks

Incoming Webhooks cũng chịu giới hạn đăng message khoảng một message mỗi giây trên mỗi channel. Vì webhook URL thường gắn với channel cố định, ứng dụng có thể dùng destination key để xác định bucket điều tiết tương ứng.

Một thiết kế đơn giản:

1. Nhận event nghiệp vụ và lưu vào send queue/outbox.
2. Xác định webhook destination đã được cấu hình.
3. Chờ đến thời điểm bucket của channel cho phép gửi.
4. POST payload JSON.
5. Xử lý HTTP response; nếu có 429, đọc `Retry-After`.
6. Đánh dấu kết quả gửi và lên lịch retry nếu lỗi tạm thời.

Incoming Webhook không dùng `AsyncMethodsClient` vì đó là client cho Slack Web API methods. Nếu gửi webhook bằng Spring `WebClient`, ứng dụng phải tự xây queue/throttle và quản lý retry. Không giả định rằng việc đổi từ Web API sang webhook sẽ loại bỏ rate limit.

## 12. Giảm số lần đọc history và replies

Với các app bị giới hạn đọc ở một request/phút và 15 message/request, polling liên tục không phù hợp. Hãy thiết kế theo nhu cầu dữ liệu nhỏ nhất:

- Dùng Events API để nhận message/reply mới theo dạng push thay vì hỏi history liên tục.
- Lưu event đã nhận vào database và dùng trạng thái nội bộ để hiển thị thông tin gần nhất.
- Chỉ gọi `conversations.replies` khi người dùng hoặc một use case thực sự cần nội dung thread.
- Dùng `oldest`, `latest` và `cursor` để đọc một cửa sổ dữ liệu nhỏ hoặc phân trang có kiểm soát.
- Lưu cursor và timestamp đã đồng bộ để tránh đọc lại cùng một đoạn lịch sử.
- Gộp yêu cầu đọc cùng workspace/method khi có thể, thay vì nhiều worker cùng tải một thread.
- Cache kết quả đọc trong thời gian phù hợp với độ mới mà nghiệp vụ cần.

Events API cũng có giới hạn riêng; đây không phải một đường vòng không giới hạn. Tuy nhiên, nhận sự kiện mới thường hiệu quả hơn việc liên tục tải lại toàn bộ lịch sử channel để phát hiện thay đổi.

Không lưu trữ lịch sử hội thoại nhiều hơn nhu cầu và quyền truy cập cho phép. Rate limit thấp của history/replies là một lý do để thiết kế ứng dụng theo ngữ cảnh cụ thể và dữ liệu tối thiểu.

## 13. Tình huống minh họa

### Tình huống A: gửi 30 cảnh báo vào một channel

Một hệ thống giám sát phát hiện 30 lỗi trong cùng một phút và muốn gửi 30 message vào `#ops-alerts`. Nếu phát đồng thời, ứng dụng có thể chạm giới hạn theo channel. Nên gom các lỗi tương tự thành một message tổng hợp, hoặc đưa từng cảnh báo vào queue để gửi theo tốc độ phù hợp. Nếu các cập nhật thuộc cùng incident, có thể gửi một message gốc rồi thêm reply theo thread, nhưng mỗi reply vẫn là một message đăng trong channel và phải được điều tiết.

### Tình huống B: đọc 200 message trong một thread

Một worker gọi `conversations.replies` với `limit=200`. Với app đủ điều kiện Tier 3, method có thể trả nhiều kết quả theo giới hạn reference hiện hành. Với unlisted app bị giới hạn Tier 1, Slack chỉ trả tối đa 15 message; cần pagination và mỗi trang vẫn là một request. Không thể giải quyết bằng cách tăng limit lên 200 hoặc gửi 10 request đồng thời.

### Tình huống C: gửi message rồi đọc lại để xác minh

Sau khi gọi `chat.postMessage`, backend đã nhận response thành công. Không cần gọi ngay `conversations.history` chỉ để tìm message vừa gửi nếu response đã có `channel` và `ts`. Hãy lưu hai giá trị đó cùng event ID nội bộ. Chỉ đọc history hoặc replies khi use case thực sự cần dữ liệu hội thoại.

### Tình huống D: worker bị 429 ở history nhưng vẫn có message mới cần gửi

Nếu `conversations.history` bị 429, lên lịch lại riêng luồng đọc của workspace/method đó. Luồng `chat.postMessage` vẫn phải tuân thủ posting limit riêng của channel/workspace; response 429 từ history không có nghĩa toàn bộ method Slack trong workspace đều phải dừng.

## 14. Kiểm thử rate limit và retry

Kiểm thử cần bao phủ cả luồng gửi và luồng đọc, không chỉ xác nhận một HTTP request thành công.

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Gửi nhiều message liên tiếp vào cùng channel | Sender queue giãn tốc độ theo channel |
| Gửi tới nhiều channel | Mỗi channel được điều tiết riêng và vẫn có kiểm soát tổng workspace |
| Gửi reply bằng `thread_ts` | Vẫn đi qua bộ điều tiết đăng message |
| Gọi `conversations.history` | Dùng bucket đọc riêng của method |
| Gọi `conversations.replies` | Dùng bucket đọc thread riêng của method |
| Unlisted app bị giới hạn | `limit` không vượt 15 và lịch gọi không vượt chính sách một request/phút |
| Nhận HTTP 429 có `Retry-After` | Không retry trước thời điểm được phép |
| History bị 429 | Method khác và workspace khác không bị dừng nhầm |
| Nhiều JVM cùng gửi | Limiter/metrics không chỉ tính lưu lượng của một node |
| Worker restart khi còn request chờ | Outbox/queue giữ công việc cần xử lý lại |
| Timeout sau khi gửi message | Kết quả được đánh dấu chưa xác định và được đối soát, tránh gửi trùng mù quáng |

Có thể dùng mock HTTP server hoặc fake API client để tạo response 429 và header Retry-After. Với integration test, dùng workspace thử nghiệm và lưu lượng thấp; không tạo burst lớn trên workspace production để “thử xem Slack chịu được bao nhiêu”.

## 15. Checklist trước khi triển khai

- [ ] Đã phân biệt `chat.postMessage` và Incoming Webhook là thao tác gửi message.
- [ ] Đã phân biệt `conversations.history` và `conversations.replies` là thao tác đọc.
- [ ] Reply gửi bằng `chat.postMessage` vẫn tính vào posting limit của channel.
- [ ] Sender có điều tiết theo channel và kiểm soát tổng workspace.
- [ ] Reader có bucket riêng theo method, workspace và app.
- [ ] Đã xác định app là internal, Marketplace-approved hay commercial unlisted.
- [ ] Đã xác nhận giới hạn history/replies thực tế của installation và không giả định Tier 3.
- [ ] Đã giới hạn `limit` và dùng cursor pagination đúng cách.
- [ ] Không polling history liên tục nếu Events API hoặc cache đáp ứng được use case.
- [ ] HTTP 429 được xử lý theo `Retry-After`.
- [ ] Không retry payload/authentication errors như lỗi tạm thời.
- [ ] Java SDK dùng `AsyncMethodsClient` hoặc có queue/throttle riêng khi cần điều tiết.
- [ ] Nếu chạy nhiều JVM, metrics/limiter tính đến lưu lượng toàn cụm.
- [ ] Incoming Webhook có throttle riêng khi gửi bằng WebClient.
- [ ] Đã kiểm thử gửi, đọc, pagination, 429, restart và nhiều instance.

Giới hạn gửi tin bảo vệ channel khỏi bị ngập message; giới hạn đọc history và replies kiểm soát tần suất truy xuất dữ liệu hội thoại. Khi tách hai luồng, dùng đúng quota của từng method, tôn trọng Retry-After và giảm polling không cần thiết, hệ thống Java/Spring có thể gửi cảnh báo đúng nhịp và đọc ngữ cảnh Slack mà không gây quá tải hoặc thu thập dữ liệu dư thừa.

## Tài liệu Slack tham khảo

- [Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [conversations.history](https://docs.slack.dev/reference/methods/conversations.history/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [Rate limit changes for non-Marketplace apps](https://docs.slack.dev/changelog/2025/05/29/rate-limit-changes-for-non-marketplace-apps/)
- [Using the Web API with the Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
