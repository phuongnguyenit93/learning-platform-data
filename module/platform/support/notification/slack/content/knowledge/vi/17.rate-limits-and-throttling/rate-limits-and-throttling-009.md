# Đối chiếu hạn mức hiện hành theo method và loại phân phối ứng dụng

Slack không áp dụng một con số request/phút duy nhất cho toàn bộ Web API. Mỗi method có rate limit tier riêng, được tính theo app và workspace; một số method có quy tắc đặc biệt theo channel hoặc theo người dùng. Ngoài ra, hai method đọc lịch sử hội thoại là `conversations.history` và `conversations.replies` còn phụ thuộc app được cài nội bộ, cài ngoài tổ chức dưới dạng unlisted hay đã được duyệt trên Slack Marketplace.

Bài học này thuộc chương **Rate limit và điều tiết** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là đối chiếu hạn mức hiện hành theo từng method, loại installation và cơ chế phân phối ứng dụng để thiết kế lịch gọi API phù hợp, tránh HTTP 429 và không nhầm giới hạn đọc lịch sử với giới hạn gửi message.

Nội dung được đối chiếu với tài liệu Slack Developer Docs vào ngày **13/12/2026**. Rate limit có thể thay đổi; trước khi phát hành hoặc điều chỉnh tải production, hãy kiểm tra lại mục Facts của method và trang Rate limits chính thức.

Sau bài học, bạn có thể:

- Giải thích Tier 1 đến Tier 4 và Special rate limits.
- Xác định cách Slack phân loại internal, unlisted và Marketplace app theo từng installation.
- Tính đúng hạn mức `conversations.history` và `conversations.replies` theo loại app và ngày cài đặt.
- Đối chiếu tier của các method thường dùng trong hệ thống thông báo Slack.
- Phân biệt giới hạn theo method, workspace, channel và user.
- Xử lý HTTP 429 theo `Retry-After`, pagination và hàng đợi của Slack Java SDK.
- Thiết kế bộ điều tiết trong Java/Spring theo đúng phạm vi rate limit.

## 1. Rate limit được tính theo phạm vi nào?

Đối với Web API, Slack đánh giá request theo từng **API method, workspace/team và app**. Cửa sổ rate limit thông thường là một phút. Vì vậy, cùng một app có thể gọi `users.list` và `conversations.list` trong cùng workspace theo hai hạn mức method riêng. Nếu một method bị giới hạn ở workspace A, các method khác của app tại workspace A vẫn có thể hoạt động; cùng method đó tại workspace B cũng không tự động bị khóa.

Có thể mô hình hóa khóa rate limit thông thường như sau:

```text
rate_limit_key = (api_app_id, workspace_id, method_name)
```

Slack nêu rõ khi app vượt hạn mức của một method, response HTTP `429 Too Many Requests` có header `Retry-After` cho biết số giây phải chờ trước khi thử lại method đó. Thời gian chờ áp dụng cho mọi token của app được cấp trong workspace tương ứng; đổi bot token sang user token của cùng app không tạo ra một bucket mới.

Một số method có thêm phạm vi đặc biệt. `chat.postMessage` được điều tiết theo channel và đồng thời có giới hạn tổng ở cấp workspace. `users.profile.set` có giới hạn theo từng user và theo token. Vì thế, không nên gộp mọi request vào một bộ đếm toàn cục duy nhất.

## 2. Ý nghĩa các Web API rate limit tier

Slack công bố bốn tier thông thường và một Special tier:

| Tier | Mức cơ sở Slack công bố | Cách hiểu |
|---|---:|---|
| Tier 1 | 1+ request/phút | Dành cho method có hạn mức thấp; cần gọi có chọn lọc |
| Tier 2 | 20+ request/phút | Phù hợp với nhiều thao tác danh sách hoặc tra cứu thông thường |
| Tier 3 | 50+ request/phút | Hạn mức cao hơn, thường gặp ở method có phân trang |
| Tier 4 | 100+ request/phút | Hạn mức cơ sở cao nhất trong bốn tier |
| Special | Thay đổi theo method | Có quy tắc riêng như theo channel, user hoặc tổng workspace |

Dấu `+` rất quan trọng: đây là mức cơ sở Slack công bố, không phải cam kết rằng mọi method có đúng một trần cố định bằng con số đó. Một số method cho phép burst ngắn; Slack không công bố chính xác mọi burst limit và có thể thay đổi cách điều tiết. Không thiết kế ứng dụng dựa vào việc luôn đạt được mức burst.

Slack khuyến nghị thiết kế khoảng một request mỗi giây cho một API call cụ thể. Có thể có burst tạm thời cao hơn, nhưng không có bảo đảm mọi message trong burst sẽ được lưu hoặc hiển thị. Các tier cũng giống nhau trên mọi gói Slack; workspace dùng gói Free, Pro, Business+ hay Enterprise Grid không tự động nhận tier Web API cao hơn.

Mục Facts trên trang reference của từng method là nơi xác định tier cụ thể. Hãy kiểm tra lại khi nâng phiên bản tích hợp, mở rộng số workspace hoặc thêm một luồng API mới.

## 3. Phân biệt internal, unlisted và Marketplace app

Slack phân loại app theo nơi app được cài đặt, không chỉ theo việc bật công tắc distribution trong dashboard:

| Loại installation | Định nghĩa | Hệ quả đối với rate limit lịch sử |
|---|---|---|
| Internal app | App được cài trong workspace hoặc Enterprise org nơi app được tạo. App chưa bật distribution luôn là internal; app đã bật distribution nhưng cài trong org gốc cũng là internal. | `conversations.history` và `conversations.replies` giữ Tier 3 |
| Unlisted app | App được cài ở workspace hoặc org khác với nơi tạo app, nhưng chưa được duyệt/list trên Slack Marketplace. | Với installation sau 29/05/2025, hai method lịch sử bị hạ xuống Tier 1 và tối đa 15 message/request |
| Marketplace app | App đã qua review và được duyệt listing trên Slack Marketplace. | Hai method lịch sử giữ Tier 3 |

Cùng một app có thể là internal trong workspace gốc và unlisted ở một workspace khách hàng. Vì vậy, không nên lưu một cờ `isInternal` duy nhất ở cấp mã nguồn rồi dùng nó cho mọi installation. Hãy xác định loại installation theo workspace đang gọi API.

App đã được duyệt trên Marketplace giữ Tier 3 cho hai method lịch sử ngay cả khi sau đó listing không còn hiển thị. Slack khuyến nghị Marketplace là kênh phù hợp cho ứng dụng phân phối thương mại; unlisted distribution phù hợp cho pilot hoặc thử nghiệm sớm.

## 4. Hạn mức đặc biệt của conversations.history và conversations.replies

Đây là khác biệt quan trọng nhất theo loại phân phối ứng dụng. Với app internal và Marketplace, hai method này ở Tier 3. Với unlisted app cài ngoài org sau ngày 29/05/2025, chúng ở Tier 1 và chỉ trả tối đa 15 message cho mỗi request.

| Loại app tại workspace nhận request | `conversations.history` | `conversations.replies` |
|---|---|---|
| Internal app | Tier 3, 50+ request/phút; tối đa 999 message/request | Tier 3, 50+ request/phút; tối đa 1.000 message/request |
| Marketplace-approved app | Tier 3, 50+ request/phút; tối đa 999 message/request | Tier 3, 50+ request/phút; tối đa 1.000 message/request |
| Unlisted app cài trước 29/05/2025 | Giữ Tier 3 theo quy tắc installation hiện hành | Giữ Tier 3 theo quy tắc installation hiện hành |
| Unlisted app cài sau 29/05/2025 | Tier 1: 1 request/phút; `limit` mặc định và tối đa 15 | Tier 1: 1 request/phút; `limit` mặc định và tối đa 15 |

Với unlisted installation, điều kiện áp dụng là app được tạo sau ngày 29/05/2025 hoặc app cũ được cài mới tại một workspace ngoài org sau mốc đó. Installation unlisted có trước mốc này, internal app và Marketplace app vẫn giữ Tier 3 theo trang reference hiện hành. Hãy đánh giá theo từng installation; một app có thể có khách hàng chịu Tier 1 và workspace gốc vẫn ở Tier 3.

Giới hạn `limit` là số message tối đa trong một response, còn rate limit là số lần gọi method trong cửa sổ thời gian. Hai giới hạn này khác nhau. Ví dụ, nếu một thread có khoảng 1.000 message:

- Với `limit=1.000` ở installation Tier 3, một request có thể trả toàn bộ thread nếu dữ liệu đáp ứng các điều kiện truy vấn.
- Với unlisted installation bị giới hạn `limit=15`, cần ít nhất `ceil(1.000 / 15) = 67` request để đọc đủ dữ liệu. Ở mức một request/phút, việc thu thập có thể mất hơn một giờ và còn phụ thuộc phân trang, dữ liệu mới phát sinh cùng các giới hạn khác.

Không thể khắc phục Tier 1 bằng cách tăng `limit` lên 100 hoặc 1.000; Slack vẫn trả tối đa 15. Cũng không nên mở thêm nhiều token cho cùng app và workspace để né hạn mức, vì bucket được áp dụng theo app/workspace/method chứ không phải từng token.

## 5. Bảng đối chiếu tier của các method thường dùng

Bảng sau tổng hợp các method thường gặp trong hệ thống thông báo Slack. Các mức Tier là mức cơ sở; riêng `conversations.history` và `conversations.replies` phải đọc thêm điều kiện installation ở phần trước.

| Method | Rate limit hiện hành | Vai trò trong hệ thống thông báo |
|---|---|---|
| `conversations.list` | Tier 2: 20+ request/phút | Tìm và liệt kê channel; nên phân trang và cache danh sách cần thiết |
| `users.list` | Tier 2: 20+ request/phút | Liệt kê thành viên; không phân trang có thể chịu giới hạn chặt hơn |
| `users.lookupByEmail` | Tier 3: 50+ request/phút | Ánh xạ email sang Slack user ID |
| `conversations.open` | Tier 3: 50+ request/phút | Mở hoặc tiếp tục DM trước khi gửi tin |
| `conversations.history` | Tier 3 hoặc Tier 1 theo loại installation | Đọc lịch sử channel/DM để đối soát hoặc đồng bộ |
| `conversations.replies` | Tier 3 hoặc Tier 1 theo loại installation | Đọc thread và các reply |
| `conversations.members` | Tier 4: 100+ request/phút | Lấy danh sách thành viên của conversation |
| `chat.update` | Tier 3: 50+ request/phút | Cập nhật message do app quản lý |
| `chat.delete` | Tier 3: 50+ request/phút | Xóa message mà token có quyền quản lý |
| `reactions.add` | Tier 3: 50+ request/phút | Thêm reaction vào message |
| `files.list` | Tier 3: 50+ request/phút | Liệt kê file theo bộ lọc |
| `files.getUploadURLExternal` | Tier 4: 100+ request/phút | Xin upload URL và file ID |
| `files.completeUploadExternal` | Tier 4: 100+ request/phút | Hoàn tất và chia sẻ file đã upload |
| `chat.postMessage` | Special | Gửi message; có giới hạn theo channel và workspace |

Các tier trên không cộng dồn thành một quota tổng. Ví dụ, 20 lần gọi `conversations.list` không làm giảm quota Tier 3 của `users.lookupByEmail`. Tuy nhiên, nếu nhiều replica cùng gọi một method cho cùng workspace/app, tất cả cùng tiêu thụ bucket của method đó.

Đối với method hỗ trợ cursor pagination, tier được công bố áp dụng khi dùng pagination. Nếu cố lấy toàn bộ kết quả mà không phân trang, Slack có thể áp dụng hạn mức chặt hơn. `users.list` là ví dụ điển hình: dùng cursor và `limit` hợp lý thay vì yêu cầu toàn bộ danh sách trong một response.

## 6. Special rate limits cho gửi message và Incoming Webhooks

`chat.postMessage` không thuộc Tier 1–4 thông thường. Slack mô tả đây là Special tier:

- Thông thường, app được gửi khoảng **một message mỗi giây cho mỗi channel**.
- Ngoài giới hạn theo channel còn có giới hạn tổng ở cấp workspace, ở mức vài trăm message mỗi phút.
- Slack cho phép burst ngắn, nhưng không bảo đảm mọi message trong burst sẽ được lưu hoặc hiển thị.

Quy tắc gửi message này áp dụng dù dùng `chat.postMessage`, Incoming Webhook hay một cách gửi message khác. Incoming Webhooks cũng có giới hạn chung khoảng một request mỗi giây; burst ngắn có thể được chấp nhận nhưng không nên coi đó là năng lực gửi ổn định.

Ví dụ, nếu hệ thống gửi 120 cảnh báo vào cùng `#support-alerts` trong một phút, việc chia chúng thành 120 HTTP request đồng thời có thể vượt nhịp theo channel dù workspace vẫn còn quota ở các method khác. Bộ điều tiết cần có khóa theo channel cho luồng gửi message, đồng thời theo dõi tổng lưu lượng workspace.

Một số method có quy tắc đặc biệt khác:

| Method hoặc API | Quy tắc đặc biệt |
|---|---|
| `users.profile.set` | Một token không được cập nhật một profile quá 10 lần/phút và chỉ được cập nhật tối đa 30 profile/phút |
| Events API | Tối đa 30.000 event delivery cho mỗi workspace/team/app trong 60 phút; khi vượt ngưỡng Slack phát `app_rate_limited` |
| Incoming Webhooks | Khoảng 1 request/giây; có thể có burst ngắn |

Events API là giới hạn giao event từ Slack tới endpoint của ứng dụng, không phải quota Web API outbound. Không cộng 30.000 event delivery này vào số lần `chat.postMessage` hoặc `conversations.history`.

## 7. Xử lý HTTP 429 và Retry-After

Khi vượt hạn mức HTTP-based API, gồm Web API và Incoming Webhooks, Slack trả HTTP `429 Too Many Requests` cùng header `Retry-After`. Header biểu diễn số giây cần chờ trước khi thử lại. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

Ứng dụng phải chờ ít nhất 30 giây trước khi gọi lại method bị giới hạn trong workspace đó. Không retry sớm hơn giá trị header; retry sớm chỉ tạo thêm 429 và tăng tải.

Quy tắc phạm vi:

1. Tạm dừng method bị giới hạn cho app/workspace tương ứng.
2. Không cần dừng tất cả method khác của app trong workspace đó.
3. Cùng method ở workspace khác không bị khóa chỉ vì workspace hiện tại bị 429.
4. Dùng `Retry-After` thay cho một thời gian chờ hard-code.
5. Có thể thêm jitter dương sau thời gian Slack yêu cầu để nhiều worker không đồng loạt thức dậy; không được làm thời gian retry ngắn hơn header.

Slack có thể trả lỗi `ratelimited` trong body của response API. Ở tầng HTTP, hãy kiểm tra status 429 và header. Với response HTTP 200 nhưng `ok: false`, đó thường là lỗi nghiệp vụ như `missing_scope`, `not_in_channel` hoặc `channel_not_found`; không xử lý nó như rate limit chỉ vì response JSON báo thất bại.

## 8. Điều tiết theo method, workspace và channel trong Java/Spring

Một bộ điều tiết nên phản ánh đúng khóa rate limit của Slack. Với các method thông thường, khóa có dạng `(appId, workspaceId, method)`. Với message posting, bổ sung `channelId` để kiểm soát nhịp một message/giây/channel. Nếu hệ thống chạy nhiều replica, trạng thái `nextAllowedAt` hoặc `blockedUntil` cần được chia sẻ qua Redis/database hoặc một scheduler tập trung; `ConcurrentHashMap` trong một JVM không đủ để điều tiết toàn cụm.

Ví dụ mô hình khóa:

```java
public record MethodRateLimitKey(
        String appId,
        String workspaceId,
        String methodName) {
}

public record MessageRateLimitKey(
        String appId,
        String workspaceId,
        String channelId) {
}
```

Một repository hoặc Redis adapter có thể lưu thời điểm được phép gọi tiếp:

```java
import java.time.Duration;
import java.time.Instant;

public interface SlackRateLimitStore {
    Instant nextAllowedAt(MethodRateLimitKey key);

    void defer(MethodRateLimitKey key, Instant allowedAt);

    Instant nextMessageAt(MessageRateLimitKey key);

    void deferMessages(MessageRateLimitKey key, Instant allowedAt);
}
```

Đây là interface thuộc ứng dụng minh họa, không phải API Slack. `defer` phải cập nhật nguyên tử để nhiều worker không cùng đọc một thời điểm trống rồi gửi đồng thời. Với HTTP 429, worker lưu `allowedAt = now + Retry-After` cho đúng method/workspace/app. Với `chat.postMessage`, bộ điều tiết channel còn giữ nhịp gửi riêng cho từng channel.

Không đặt một giới hạn chung 20 request/phút cho toàn bộ app vì sẽ làm các method Tier 3/Tier 4 bị điều tiết không cần thiết, trong khi vẫn có thể bỏ sót quy tắc Special của message. Hãy xây dựng bucket theo method và thêm bucket phụ cho các special limits.

## 9. Tích hợp với Slack Java SDK

Slack Java SDK cung cấp `MethodsClient` và `AsyncMethodsClient`. Async client có hàng đợi nội bộ và theo dõi rate limit để điều tiết request. Theo cấu hình mặc định, SDK có thể tự lên lịch thử lại khi nhận HTTP 429 dựa trên `Retry-After`.

Có hai cách tổ chức:

| Cách | Cấu hình | Trách nhiệm retry |
|---|---|---|
| Để SDK xử lý 429 | `rejectRateLimitedCalls=false` (mặc định) | SDK chờ theo `Retry-After` và thử lại; worker theo dõi future và quản lý deadline/lease |
| Để worker xử lý 429 | `rejectRateLimitedCalls=true` | SDK trả lỗi rate limit; worker đọc `Retry-After`, lưu `next_attempt_at` và lên lịch lại bền vững |

Ví dụ cấu hình để worker nhận HTTP 429:

```java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import com.slack.api.methods.AsyncMethodsClient;

SlackConfig config = new SlackConfig();
config.getMethodsConfig().setRejectRateLimitedCalls(true);

AsyncMethodsClient methods = Slack.getInstance(config)
        .methodsAsync(System.getenv("SLACK_BOT_TOKEN"));
```

Khi future hoàn tất bất thường do 429, adapter của ứng dụng cần unwrap exception của SDK, lấy HTTP status và `Retry-After`, rồi trả một kết quả rate-limited cho worker. Worker lưu thời điểm retry trong outbox thay vì giữ thread bằng `Thread.sleep`.

Không để SDK tự retry 429 đồng thời worker cũng retry cùng response mà không có retry budget chung. Nếu SDK sở hữu 429, worker không tạo retry job mới cho các lần 429 nội bộ mà SDK đang xử lý. Nếu worker sở hữu 429, bật `rejectRateLimitedCalls` và để HTTP client/proxy không tự retry POST tạo message. Hành vi cụ thể cần được xác nhận theo phiên bản SDK đang khóa trong dự án.

## 10. Phân trang và giảm nhu cầu gọi method đọc lịch sử

Pagination làm giảm số lần gọi không cần thiết và giúp response ổn định hơn. Với method hỗ trợ cursor:

1. Chọn `limit` phù hợp với loại installation và kích thước dữ liệu cần xử lý.
2. Đọc `response_metadata.next_cursor`.
3. Chỉ gọi trang tiếp theo khi thực sự cần.
4. Lưu checkpoint hoặc cursor để không đọc lại từ đầu sau restart.
5. Không chạy nhiều luồng song song cùng phân trang một collection nếu chúng tạo request dồn vào cùng bucket.

Với `conversations.history` và `conversations.replies`, hãy kiểm tra loại installation trước khi thiết kế đồng bộ. Unlisted app bị giới hạn 15 message/request có thể không phù hợp để polling lịch sử thường xuyên. Nếu mục tiêu là phản ứng khi có message mới, hãy cân nhắc Events API để nhận sự kiện thay vì liên tục đọc history. Events API có giới hạn riêng 30.000 delivery/workspace/team/app/60 phút và có cơ chế báo `app_rate_limited` khi vượt ngưỡng.

Không dùng `conversations.history` để kiểm tra message sau mỗi lần gửi nếu ứng dụng đã lưu `channel` và `ts` từ response `chat.postMessage`. Lưu định danh message ngay lúc gửi sẽ giảm số lần đọc lịch sử và giảm rủi ro chạm Tier 1 ở installation unlisted.

## 11. Ví dụ lập ngân sách request cho một workspace

Giả sử app hỗ trợ nội bộ cần các thao tác sau trong một phút:

| Method | Số lần dự kiến | Tier hoặc quy tắc | Đánh giá |
|---|---:|---|---|
| `conversations.list` | 2 | Tier 2: 20+ | Có dư địa; cache kết quả để tránh gọi lặp |
| `users.lookupByEmail` | 8 | Tier 3: 50+ | Có dư địa; cache ánh xạ email/user ID theo chính sách |
| `conversations.open` | 8 | Tier 3: 50+ | Có dư địa; tái sử dụng conversation ID đã biết khi hợp lệ |
| `chat.postMessage` tới một channel | 45 | Special: khoảng 1 message/giây/channel | 45 message/phút vẫn phải được trải đều theo thời gian, không gửi thành một burst |
| `files.getUploadURLExternal` | 3 | Tier 4: 100+ | Có dư địa ở bước xin URL; upload bytes là bước truyền file riêng |
| `conversations.history` | 2 | Tier 3 nội bộ / Tier 1 unlisted mới | Internal app đáp ứng; unlisted mới sẽ vượt mức 1 request/phút |

Bảng này minh họa cách lập budget, không phải bảo đảm mọi request đều được chấp nhận. Cần tính thêm các worker khác, các method cùng workspace và burst. Nếu có nhiều replica, tổng số request của tất cả replica phải nằm trong budget chung.

Với `chat.postMessage`, 45 message/phút tương đương trung bình 0,75 message/giây. Nhưng nếu 45 message được gửi trong một giây, app vẫn có thể vi phạm nhịp theo channel. Bộ điều tiết cần phân phối thời điểm gửi, không chỉ kiểm tra tổng số request cuối phút.

## 12. Kiểm thử rate limit theo loại app và method

Kiểm thử cần bao gồm cả cấu hình installation và hành vi ở runtime. Không thể chỉ test một workspace nội bộ rồi suy ra app phân phối cho khách hàng sẽ có cùng hạn mức history.

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Internal app gọi `conversations.history` | Method được nhận diện Tier 3; phân trang theo cursor |
| Marketplace app gọi `conversations.replies` | Method được nhận diện Tier 3 |
| Unlisted installation sau 29/05/2025 gọi history/replies | Tier 1, một request/phút và tối đa 15 message/response |
| App cũ được cài mới vào workspace khác sau mốc trên | Áp dụng hạn mức unlisted mới tại installation đó |
| App unlisted được cài trước mốc trên | Xác minh hạn mức theo installation hiện có; không suy từ installation mới khác |
| Cùng app dùng nhiều token trong một workspace | Các token cùng tiêu thụ bucket của method/app/workspace |
| Cùng method ở hai workspace khác nhau | Rate limit của workspace này không tự khóa workspace kia |
| HTTP 429 có `Retry-After` | Không retry trước thời gian Slack yêu cầu |
| `chat.postMessage` tới cùng channel | Message được trải đều theo nhịp khoảng một giây/channel |
| `users.list` không dùng cursor | Kiểm tra giới hạn chặt hơn so với luồng pagination |
| `AsyncMethodsClient` mặc định | SDK xử lý 429; worker không retry trùng |
| `rejectRateLimitedCalls=true` | Worker nhận lỗi 429 và lưu lịch retry bền vững |

Nên dùng mock HTTP server để trả HTTP 429 với `Retry-After`, rồi kiểm tra scheduler không gửi sớm. Dùng workspace sandbox riêng để xác nhận hành vi của internal và unlisted installation. Không tạo burst lớn hoặc rate-limit storm trong workspace production.

## 13. Các lỗi thiết kế thường gặp

**Dùng một con số quota cho tất cả method.** Mỗi method có tier riêng; `users.list` và `files.getUploadURLExternal` không cùng hạn mức. Hãy lấy tier từ Facts của từng method.

**Cho rằng gói Slack trả tier cao hơn.** Slack công bố các plan nhận cùng tier cho mỗi method. Không tăng throughput bằng cách nâng gói workspace.

**Cho rằng mọi app không Marketplace đều bị Tier 1.** Internal app giữ Tier 3; chỉ unlisted installation thuộc nhóm bị hạn chế theo mốc cài đặt.

**Đánh giá distribution ở cấp app thay vì installation.** Một app có thể internal ở workspace gốc và unlisted ở workspace khách hàng. Hãy lưu loại installation theo workspace.

**Cố tăng `limit` để né giới hạn 15.** Unlisted installation mới vẫn chỉ nhận tối đa 15 message mỗi request ở history/replies.

**Bỏ qua pagination.** Không dùng cursor có thể khiến Slack áp dụng hạn mức chặt hơn cho các collection.

**Chỉ giới hạn request theo phút.** Message posting còn có nhịp theo channel; tổng 60 message/phút không có nghĩa được gửi 60 message đồng thời.

**Retry ngay khi gặp 429.** Phải đọc `Retry-After`; retry sớm sẽ tiếp tục bị từ chối.

**Mở nhiều token để né rate limit.** Bucket được tính theo app/workspace/method; token khác nhau của cùng app không tạo quota riêng.

**Dùng history polling thay cho event delivery.** Nếu chỉ cần biết khi có message mới, Events API có thể phù hợp hơn và giảm số lần gọi history.

## 14. Tài liệu tham khảo chính thức

- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: App lifecycle & distribution](https://docs.slack.dev/app-management/distribution/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: `conversations.history`](https://docs.slack.dev/reference/methods/conversations.history/)
- [Slack: `conversations.replies`](https://docs.slack.dev/reference/methods/conversations.replies/)
- [Slack: `conversations.list`](https://docs.slack.dev/reference/methods/conversations.list/)
- [Slack: `users.list`](https://docs.slack.dev/reference/methods/users.list/)
- [Slack: `users.lookupByEmail`](https://docs.slack.dev/reference/methods/users.lookupByEmail/)
- [Slack: `conversations.members`](https://docs.slack.dev/reference/methods/conversations.members/)
- [Slack: `conversations.open`](https://docs.slack.dev/reference/methods/conversations.open/)
- [Slack: `chat.update`](https://docs.slack.dev/reference/methods/chat.update/)
- [Slack: `chat.delete`](https://docs.slack.dev/reference/methods/chat.delete/)
- [Slack: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)

## Kết luận

Muốn điều tiết Slack đúng cách, cần đọc rate limit theo method và workspace, đồng thời xét loại installation của app. Các tier cơ sở là Tier 1 từ 1+, Tier 2 từ 20+, Tier 3 từ 50+ và Tier 4 từ 100+ request/phút; `chat.postMessage` và Incoming Webhooks có quy tắc đặc biệt khoảng một message/giây/channel. `conversations.history` và `conversations.replies` là ngoại lệ quan trọng: unlisted installation mới bị hạ xuống một request/phút và tối đa 15 message/request, trong khi internal và Marketplace app giữ Tier 3. Hãy phân trang, điều tiết theo đúng khóa app/workspace/method, bổ sung bucket theo channel cho message posting và tuân thủ `Retry-After` khi Slack trả HTTP 429.
