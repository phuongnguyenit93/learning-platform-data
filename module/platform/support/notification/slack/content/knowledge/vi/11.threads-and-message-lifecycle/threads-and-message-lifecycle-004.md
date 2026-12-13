# `reply_broadcast` và ảnh hưởng đến mức độ hiển thị

## 1. Reply trong thread và hiển thị ở channel

Slack cho phép ứng dụng gửi một reply vào thread bằng phương thức `chat.postMessage` và trường `thread_ts`. Theo mặc định, reply nằm trong thread của message gốc. Khi cần đưa một cập nhật từ thread ra luồng chính của channel, ứng dụng có thể dùng trường `reply_broadcast`.

`reply_broadcast` là một giá trị Boolean:

- `false` hoặc không truyền: reply được gửi vào thread và không được broadcast ra luồng chính của channel.
- `true`: reply vẫn thuộc thread của message gốc, đồng thời được hiển thị ra luồng chính của channel.

Đây là lựa chọn về cách hiển thị và mức độ nổi bật của một reply. Nó không tạo một message gốc mới, không tách reply khỏi thread và không thay đổi danh sách thành viên có quyền xem channel.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, trường này giúp kiểm soát lượng thông tin xuất hiện trong channel. Các cập nhật chi tiết có thể ở trong thread; những mốc quan trọng như xác nhận dịch vụ đã phục hồi có thể được broadcast để người theo dõi channel dễ nhận biết.

## 2. Phân biệt `thread_ts`, `ts` và `reply_broadcast`

Ba trường có vai trò khác nhau:

| Trường | Ý nghĩa | Cách dùng |
|---|---|---|
| `ts` | Timestamp định danh một message do Slack cấp | Lưu lại từ response sau khi gửi thành công; mỗi reply có `ts` riêng |
| `thread_ts` | `ts` của message gốc mà reply thuộc về | Dùng để gửi reply vào đúng thread |
| `reply_broadcast` | Quyết định reply có được đưa ra luồng chính của channel hay không | Chỉ có ý nghĩa khi gửi reply có `thread_ts` |

Ví dụ, một incident có message gốc với `ts = "1733834700.000200"`. Reply cập nhật nguyên nhân có `ts` riêng và `thread_ts` trỏ về message gốc. Một reply tiếp theo có thể dùng cùng `thread_ts` nhưng đặt `reply_broadcast` thành `true` để thông báo mốc phục hồi ra channel.

Luôn giữ `thread_ts` là `ts` của message gốc. Không dùng `ts` của reply gần nhất để tạo một thread mới hoặc để broadcast một reply tiếp theo vào sai ngữ cảnh.

## 3. Gửi reply mặc định: không broadcast

Khi không cần đưa từng cập nhật ra channel, hãy gửi reply với `thread_ts` và bỏ qua `reply_broadcast` hoặc đặt thành `false`.

Ví dụ request:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Đội kỹ thuật đang kiểm tra kết nối đến payment gateway.",
  "reply_broadcast": false
}
```

Reply xuất hiện trong thread của cảnh báo gốc. Người đọc có thể mở thread để theo dõi diễn biến; channel không phải hiển thị mỗi cập nhật như một thông báo nổi bật ở luồng chính.

Các trường hợp phù hợp với reply không broadcast:

- Ghi nhận bước điều tra nội bộ hoặc một quan sát trung gian.
- Cập nhật tiến độ thường xuyên khi sự cố còn đang được xử lý.
- Đính chính một chi tiết trong thread mà không cần làm gián đoạn channel.
- Thêm ngữ cảnh kỹ thuật mà chỉ người đang theo dõi thread cần xem.
- Ghi lại các mốc nhỏ trong quá trình khắc phục.

Không broadcast mọi reply chỉ để bảo đảm lịch sử được lưu lại. Thread vốn đã lưu các reply; broadcast chỉ thay đổi cách reply xuất hiện trong channel.

## 4. Broadcast một reply ra luồng channel

Khi một reply chứa thông tin mà nhiều thành viên channel cần thấy, đặt `reply_broadcast` thành `true` cùng `thread_ts` của message gốc.

Ví dụ:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Đã khôi phục billing-api. Tỷ lệ lỗi trở về ngưỡng bình thường và nhóm đang tiếp tục theo dõi.",
  "reply_broadcast": true
}
```

Reply vẫn nằm trong thread để giữ lịch sử sự cố, đồng thời được đưa ra luồng chính của channel để dễ nhìn thấy hơn. Cách này phù hợp với những cập nhật có giá trị rộng, ví dụ:

- Xác nhận dịch vụ đã phục hồi.
- Thông báo phạm vi ảnh hưởng đã được xác định rõ.
- Cập nhật rằng sự cố đã được giảm thiểu và có biện pháp tạm thời.
- Đưa ra mốc quan trọng mà người theo dõi channel cần biết ngay.
- Thông báo kết quả cuối cùng hoặc trạng thái cần chuyển giao.

Broadcast không đồng nghĩa mọi thành viên chắc chắn nhận push notification. Việc Slack gửi thông báo đẩy phụ thuộc cài đặt notification, trạng thái mute, chế độ không làm phiền, mention và hành vi của client. Vì vậy, hãy hiểu broadcast là đưa nội dung ra luồng chính để tăng khả năng được chú ý, không phải cơ chế xác nhận người nhận đã đọc.

## 5. Ảnh hưởng đến channel noise

Channel là nơi nhiều thành viên theo dõi sự kiện và phối hợp. Nếu tất cả reply đều broadcast, các cập nhật nhỏ có thể làm luồng chính bị lấp đầy, khiến cảnh báo mới khó nổi bật.

Một chính sách đơn giản có thể chia cập nhật thành ba nhóm:

| Loại cập nhật | Cách gửi khuyến nghị | Lý do |
|---|---|---|
| Chi tiết điều tra, log đã tóm tắt, giả thuyết nguyên nhân | Reply không broadcast | Chỉ người đang theo dõi thread cần đọc thường xuyên |
| Thay đổi trạng thái có ảnh hưởng đến nhóm, ví dụ đã giảm thiểu | Cân nhắc broadcast | Mốc quan trọng cần dễ nhìn thấy ở channel |
| Xác nhận phục hồi hoặc đóng sự cố | Thường broadcast một lần | Giúp channel thấy kết quả và kết thúc vòng đời cảnh báo |

Đây là quy tắc tham khảo. Mỗi nhóm cần thống nhất tiêu chí broadcast theo mức độ nghiêm trọng, đối tượng channel và tần suất cập nhật. Với channel có lưu lượng cao, nên broadcast ít hơn và giữ thông tin chi tiết trong thread.

Không dùng `reply_broadcast` thay thế cho việc phân loại sự kiện hoặc định tuyến channel. Nếu nội dung chỉ dành cho một nhóm nhỏ, hãy gửi vào channel phù hợp thay vì broadcast vào một channel rộng.

## 6. `reply_broadcast` không thay đổi quyền truy cập

Broadcast chỉ ảnh hưởng cách reply được hiển thị. Nó không làm thay đổi audience hoặc quyền truy cập:

- Reply trong thread vẫn có cùng phạm vi người xem với channel chứa thread.
- Broadcast reply ra channel không làm channel public hơn hoặc private hơn.
- Người không phải thành viên private channel không được cấp quyền chỉ vì một reply được broadcast.
- Nếu channel là Slack Connect, thành viên đối tác có quyền truy cập channel vẫn có thể xem nội dung reply được broadcast.
- Mention không phải cơ chế phân quyền và cũng không bảo đảm người được mention đã đọc message.

Vì vậy, cần kiểm tra dữ liệu và audience trước khi gửi reply, kể cả khi `reply_broadcast` là `false`. Một reply không broadcast vẫn có thể được thành viên channel mở ra và đọc. Không đặt thông tin bí mật vào thread với giả định rằng chỉ người gửi và người tạo message gốc nhìn thấy.

## 7. Kết hợp broadcast với mention

Mention như `<@U012ABCDEF>` có thể thu hút chú ý của một người dùng; mention `<!here>` hoặc `<!channel>` có thể thông báo đến một nhóm rộng hơn theo quy tắc của Slack. `reply_broadcast` lại quyết định reply có được hiển thị ở luồng channel hay không.

Hai cơ chế này độc lập:

| Kết hợp | Hành vi |
|---|---|
| Không broadcast, không mention | Reply nằm trong thread; không chủ động gọi tên người nhận |
| Không broadcast, có mention | Reply nằm trong thread và có mention; người được nhắc có thể nhận thông báo tùy cài đặt |
| Broadcast, không mention | Reply xuất hiện trong luồng chính; không gọi tên người dùng cụ thể |
| Broadcast, có mention | Reply xuất hiện trong luồng chính và có mention; cần cân nhắc mức độ làm phiền |

Chỉ dùng mention khi có người hoặc nhóm thực sự cần hành động. Không ghép `reply_broadcast: true` với `<!channel>` theo mặc định; kết hợp cả hai có thể làm tăng mức độ gián đoạn đáng kể.

## 8. Gửi `reply_broadcast` bằng Java/Spring

Khi gọi Slack Web API trực tiếp, thêm trường `reply_broadcast` vào DTO request và ánh xạ đúng tên JSON bằng Jackson.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record SlackReplyRequest(
    String channel,
    @JsonProperty("thread_ts") String threadTs,
    String text,
    @JsonProperty("reply_broadcast") Boolean replyBroadcast
) {}
```

Sử dụng `Boolean` thay vì `boolean` cho phép bỏ hẳn trường khi giá trị là `null`. Nhờ `@JsonInclude(NON_NULL)`, ứng dụng có thể dùng `null` khi muốn để Slack áp dụng mặc định. Nếu muốn chính sách rõ ràng và dễ quan sát, hãy truyền `false` hoặc `true` tường minh.

Ví dụ tạo reply không broadcast:

```java
SlackReplyRequest internalUpdate = new SlackReplyRequest(
    "C012ABCDEF",
    rootTs,
    "Đang kiểm tra lỗi timeout từ payment gateway.",
    false
);
```

Ví dụ tạo reply broadcast:

```java
SlackReplyRequest recoveryUpdate = new SlackReplyRequest(
    "C012ABCDEF",
    rootTs,
    "Dịch vụ đã phục hồi và tỷ lệ lỗi đã trở về bình thường.",
    true
);
```

Sau đó gửi DTO bằng HTTP client như `RestClient` hoặc dùng Slack Java SDK. Với SDK, dùng thuộc tính tương ứng của request `chat.postMessage`; dù dùng cách nào, payload cần chứa `thread_ts` của message gốc và giá trị broadcast theo chính sách.

Ví dụ JSON tương ứng của reply broadcast:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Dịch vụ đã phục hồi và tỷ lệ lỗi đã trở về bình thường.",
  "reply_broadcast": true
}
```

Không truyền `reply_broadcast: true` cho message gốc không có `thread_ts` với kỳ vọng nó sẽ trở thành thông báo đặc biệt. Trường này dành cho reply trong thread; với message cấp cao nhất, hãy gửi message bình thường.

## 9. Lưu chính sách broadcast trong notification service

Không nên để mỗi nơi gọi Slack tự quyết định `reply_broadcast`. Notification service có thể định nghĩa loại cập nhật và chính sách hiển thị tập trung.

Ví dụ enum:

```java
public enum IncidentUpdateType {
    INVESTIGATION_NOTE,
    MITIGATION_STARTED,
    SERVICE_RECOVERED,
    INCIDENT_CLOSED
}
```

Một chính sách minh họa:

```java
public boolean shouldBroadcast(IncidentUpdateType type) {
    return switch (type) {
        case SERVICE_RECOVERED, INCIDENT_CLOSED -> true;
        case INVESTIGATION_NOTE, MITIGATION_STARTED -> false;
    };
}
```

Quy tắc này giúp các worker gửi cùng một loại cập nhật nhất quán. Trong hệ thống thực tế, có thể bổ sung severity, audience, channel policy hoặc cấu hình theo đội. Tuy nhiên, không nên để một giá trị đầu vào tùy ý từ request bên ngoài quyết định broadcast nếu người gọi không có quyền thay đổi chính sách thông báo.

Một event model có thể chứa:

| Trường | Mục đích |
|---|---|
| `incident_id` | Định danh sự cố nội bộ |
| `update_type` | Loại cập nhật dùng để chọn chính sách |
| `channel_id` | Channel đã được định tuyến và phê duyệt |
| `root_ts` | Timestamp message gốc của thread |
| `broadcast` | Kết quả của chính sách hiển thị |
| `text` / `blocks` | Nội dung reply |

Hãy giữ `root_ts` và `channel_id` trong dữ liệu sự kiện hoặc kho tham chiếu trước khi worker gửi reply. Nếu thiếu message gốc, không thể xác định thread đúng để broadcast.

## 10. Vòng đời incident với reply broadcast có chọn lọc

Ví dụ một incident của `billing-api` có thể có các cập nhật sau:

1. Notification service gửi cảnh báo gốc vào channel `#billing-ops` và lưu `channel_id` cùng `root_ts`.
2. Worker gửi reply “Đang kiểm tra kết nối payment gateway” với `reply_broadcast: false`.
3. Khi xác định nguyên nhân và bắt đầu biện pháp khắc phục, worker tiếp tục gửi reply trong thread; chỉ broadcast nếu nhóm cần cả channel thấy mốc đó.
4. Khi xác nhận dịch vụ phục hồi, worker gửi reply với `reply_broadcast: true`.
5. Khi incident được đóng, có thể gửi reply cuối cùng và broadcast nếu cần xác nhận rõ vòng đời đã kết thúc.

```mermaid
flowchart TD
    A[Gui canh bao goc] --> B[Luu channel_id va root_ts]
    B --> C[Reply dieu tra: broadcast false]
    C --> D[Reply bien phap khac phuc]
    D --> E{Cap nhat can ca channel thay?}
    E -->|Khong| F[Reply trong thread]
    E -->|Co| G[Reply voi broadcast true]
    F --> H[Xac nhan phuc hoi]
    G --> H
    H --> I[Broadcast ket qua neu can]
```

Trong mô hình này, thread lưu toàn bộ diễn biến; channel chỉ nhận những mốc được chọn. Người theo dõi channel có thể nhận biết sự cố đã phục hồi mà không phải đọc hàng loạt cập nhật điều tra.

## 11. Xử lý retry và tránh broadcast trùng

Một lỗi gửi có thể dẫn đến retry. Với reply broadcast, gửi trùng có thể làm cùng một thông tin xuất hiện nhiều lần trong channel và gây nhiễu mạnh hơn reply thường.

Ứng dụng nên:

- Gắn `event_id` duy nhất cho mỗi cập nhật incident.
- Lưu trạng thái gửi theo event, ví dụ `PENDING`, `SENT`, `RETRY_WAIT`, `FAILED`.
- Lưu `channel_id`, `root_ts`, `reply_ts` và thời điểm gửi khi Slack xác nhận thành công.
- Không tạo một broadcast mới nếu lần gửi trước có kết quả chưa xác định mà chưa qua bước đối soát.
- Tuân thủ `Retry-After` khi Slack trả HTTP 429; dùng backoff và giới hạn số lần thử với lỗi tạm thời.
- Không retry lỗi cấu hình như `missing_scope`, `not_in_channel` hoặc `invalid_auth` theo vòng lặp tự động vô hạn.

Slack không nên được giả định là sẽ tự loại bỏ message trùng dựa trên một `event_id` do ứng dụng tự đặt. Chống trùng cần được quản lý ở tầng notification service hoặc hàng đợi. Với timeout, request có thể đã được Slack xử lý; hãy lưu trạng thái `UNKNOWN` hoặc tương đương để đối soát trước khi gửi lại một reply broadcast.

## 12. Kiểm thử hành vi broadcast

Kiểm thử nên xác nhận cả nội dung thread và cách hiển thị channel:

1. Gửi một message gốc và lưu `root_ts`.
2. Gửi reply với `reply_broadcast: false`; xác nhận reply nằm trong thread và không được broadcast ra luồng chính.
3. Gửi reply khác với `reply_broadcast: true`; xác nhận reply vẫn thuộc thread và đồng thời xuất hiện ở luồng chính của channel.
4. Xác nhận `thread_ts` luôn trỏ về message gốc, không phải reply trước đó.
5. Kiểm tra message gốc không dùng `reply_broadcast` như một tùy chọn thay thế cho reply.
6. Kiểm tra mention và broadcast độc lập, tránh gửi mention rộng ngoài ý muốn.
7. Kiểm tra audience của channel, đặc biệt nếu channel có thành viên Slack Connect.
8. Mô phỏng timeout và retry để xác nhận không tạo nhiều broadcast giống nhau.
9. Kiểm tra log và metric không chứa token hoặc nội dung nhạy cảm.

Trong workspace thử nghiệm, nên dùng một channel riêng và một incident giả lập. Quan sát cả channel timeline lẫn thread để phân biệt hai hành vi. Cài đặt notification của tài khoản thử nghiệm có thể làm thay đổi việc nhận push notification; do đó, kiểm thử broadcast cần tập trung vào trạng thái hiển thị của message và kiểm thử notification delivery riêng nếu sản phẩm có yêu cầu đó.

## 13. Những lỗi thường gặp

- **Broadcast mọi reply:** channel nhanh chóng bị ngập cập nhật; chỉ broadcast mốc có giá trị rộng.
- **Cho rằng broadcast tạo message gốc mới:** reply vẫn thuộc thread gốc.
- **Dùng `ts` của reply trước làm `thread_ts`:** tham chiếu sai thread; luôn giữ `root_ts` của message gốc.
- **Cho rằng broadcast gửi push cho tất cả thành viên:** push phụ thuộc cài đặt và trạng thái người dùng; broadcast chỉ đưa reply ra luồng channel.
- **Coi thread là riêng tư:** reply không broadcast vẫn có cùng audience với channel.
- **Dùng broadcast để cấp quyền:** `reply_broadcast` không thay đổi membership hoặc ACL.
- **Nhầm mention với broadcast:** mention gọi tên người nhận; broadcast điều khiển vị trí hiển thị reply.
- **Để client bên ngoài tùy ý bật broadcast:** có thể tạo channel noise hoặc làm lộ thông tin qua channel rộng; áp dụng chính sách ở server.
- **Retry mù quáng sau timeout:** có thể tạo reply broadcast trùng; cần event ID và đối soát trạng thái.
- **Dùng `reply_broadcast` trên message gốc:** trường này có ý nghĩa với reply có `thread_ts`, không phải cờ tăng độ nổi bật cho message cấp cao nhất.

## 14. Nguyên tắc lựa chọn

Hãy dùng reply không broadcast cho các cập nhật chi tiết hoặc lặp lại trong quá trình xử lý. Dùng `reply_broadcast: true` khi một mốc trong thread cần được nhìn thấy ở luồng chính của channel, chẳng hạn thông báo giảm thiểu hoặc xác nhận phục hồi. Giữ nguyên `thread_ts` của message gốc, phân biệt broadcast với mention và quyền truy cập, đồng thời áp dụng chính sách ở notification service để kiểm soát channel noise và tránh gửi trùng.
