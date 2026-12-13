# Lưu timestamp dưới dạng chuỗi để tránh mất độ chính xác

Slack biểu diễn timestamp của message bằng chuỗi có phần giây và phần thập phân, ví dụ `1712345678.000200`. Giá trị này xuất hiện trong response của Web API và các trường như `ts`, `thread_ts` hoặc `event_ts` trong payload liên quan. Dù nhìn giống một số thực, timestamp Slack là một định danh cần được giữ nguyên khi lưu và gửi lại cho API.

Trong ứng dụng Java/Spring, hãy lưu timestamp Slack bằng `String`, không parse sang `double`, `float` hoặc kiểu số dấu phẩy động. Các kiểu này có thể làm tròn phần thập phân và thay đổi chuỗi gốc. Nếu cần so sánh thứ tự thời gian, có thể parse bản sao sang `BigDecimal` để so sánh chính xác, nhưng vẫn giữ chuỗi ban đầu làm giá trị định danh và truyền nguyên chuỗi đó cho Slack API.

## 1. Slack timestamp là chuỗi định danh

Khi gửi tin nhắn bằng `chat.postMessage`, Slack trả về `ts` trong response. Ví dụ:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000200",
  "message": {
    "type": "message",
    "ts": "1712345678.000200",
    "text": "Triển khai đã hoàn tất."
  }
}
```

`ts` không phải số nguyên epoch seconds. Phần sau dấu chấm có ý nghĩa và phải được giữ lại. Không xóa phần thập phân, không làm tròn và không tự tạo timestamp dựa trên đồng hồ của ứng dụng để thay cho giá trị Slack trả về.

Các trường thường gặp:

- `ts`: timestamp của một message.
- `thread_ts`: timestamp của message gốc mà reply thuộc về; với một message gốc, giá trị này thường chính là `ts` của message gốc.
- `event_ts`: timestamp gắn với sự kiện trong một số event payload.
- `message.ts`: timestamp của message được mô tả bên trong event hoặc response.

Các trường này có thể có cùng định dạng nhưng không nhất thiết cùng ý nghĩa. Đọc đúng trường theo schema của method hoặc event đang xử lý. Đặc biệt, không dùng `event_ts` thay cho `message.ts` khi cần tham chiếu một message cụ thể.

## 2. Vì sao không dùng `double` hoặc `float`?

Java `double` và `float` lưu số dấu phẩy động theo chuẩn nhị phân. Nhiều số thập phân không thể biểu diễn chính xác bằng định dạng này. Khi parse `1712345678.000200` sang `double`, giá trị có thể được lưu gần đúng; khi chuyển ngược thành chuỗi, phần thập phân có thể bị đổi hoặc mất các số 0 cuối.

Ví dụ minh họa lỗi:

```java
String slackTs = "1712345678.000200";

double parsed = Double.parseDouble(slackTs);
String changed = Double.toString(parsed);

// changed có thể không còn giữ nguyên cách biểu diễn ban đầu.
// Không dùng changed làm thread_ts hoặc message timestamp gửi lại Slack.
```

Ngay cả khi một phép tính cho kết quả gần đúng đủ để hiển thị thời gian, nó không phù hợp để bảo toàn định danh. Khi ứng dụng dùng chuỗi đã bị thay đổi làm `thread_ts`, Slack có thể không tìm thấy message gốc hoặc thao tác không đi vào thread mong muốn.

Không dùng các kiểu sau làm nơi lưu timestamp Slack:

- `double` hoặc `float`: có nguy cơ làm tròn phần thập phân.
- `long` hoặc `int`: chỉ giữ phần nguyên, làm mất phần thập phân.
- `Date` hoặc `Timestamp` làm định danh duy nhất: có thể chuyển đổi múi giờ/độ phân giải và không giữ chuỗi gốc của Slack.
- JavaScript `Number` trong frontend hoặc service trung gian: cũng là kiểu số dấu phẩy động IEEE-754.

## 3. Lưu timestamp bằng `String` trong Java

Hãy giữ kiểu chuỗi xuyên suốt từ lúc nhận response đến tầng persistence và lúc tạo request tiếp theo.

Ví dụ một model tham chiếu message:

```java
public record SlackMessageRef(
        String workspaceId,
        String channelId,
        String messageTs,
        String threadRootTs) {
}
```

Sau khi gửi message:

```java
ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(channelId)
    .text("Triển khai đã hoàn tất."));

if (!response.isOk()) {
    throw new IllegalStateException("Slack message failed: " + response.getError());
}

String messageTs = response.getTs();
SlackMessageRef ref = new SlackMessageRef(
    workspaceId,
    channelId,
    messageTs,
    null
);
```

`response.getTs()` trả timestamp từ response của SDK dưới dạng chuỗi. Không chuyển nó sang số trước khi ghi database. Nếu dùng model hoặc phiên bản SDK khác, kiểm tra kiểu dữ liệu của field `ts`; giữ nguyên dạng chuỗi khi serialize hoặc map.

### Gửi reply vào thread

Khi tạo reply, truyền timestamp gốc qua `thread_ts`:

```java
String parentTs = storedMessageRef.messageTs();

ChatPostMessageResponse reply = methods.chatPostMessage(req -> req
    .channel(storedMessageRef.channelId())
    .threadTs(parentTs)
    .text("Đã hoàn tất bước kiểm tra tiếp theo."));
```

`parentTs` phải là chuỗi Slack đã lưu nguyên vẹn và thuộc đúng channel. Không dùng timestamp của reply khác hoặc timestamp thuộc channel khác. Với reply trong một thread đã tồn tại, `thread_ts` thường là timestamp của message gốc, không phải timestamp của reply gần nhất.

## 4. Thiết kế cột database

Lưu timestamp trong cột chuỗi có độ dài đủ dùng, chẳng hạn `VARCHAR(32)`. Đồng thời lưu workspace và channel để xác định đúng phạm vi message. Timestamp một mình không cung cấp đủ ngữ cảnh để tìm message trong hệ thống đa workspace.

Ví dụ schema SQL:

```sql
CREATE TABLE slack_message_reference (
    workspace_id   VARCHAR(64) NOT NULL,
    channel_id     VARCHAR(64) NOT NULL,
    message_ts     VARCHAR(32) NOT NULL,
    thread_root_ts VARCHAR(32),
    created_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (workspace_id, channel_id, message_ts)
);
```

Trong schema này:

- `workspace_id` xác định workspace hoặc team installation.
- `channel_id` xác định conversation chứa message.
- `message_ts` giữ nguyên `ts` của message.
- `thread_root_ts` giữ nguyên `thread_ts` gốc nếu message là reply; với message gốc có thể để `NULL` hoặc lưu chính `message_ts` theo quy ước thống nhất của ứng dụng.
- `created_at` là thời điểm hệ thống lưu bản ghi, có thể dùng kiểu thời gian của database vì đây là thời gian nội bộ, không phải định danh Slack.

Khóa chính kết hợp giúp tránh nhầm message giữa các workspace/channel và hỗ trợ tra cứu thread. Nếu hệ thống lưu event, hãy lưu `event_id` ở trường riêng để deduplicate event; không dùng `ts` hoặc `event_ts` thay cho event ID.

### Mapping với JPA

Entity có thể map timestamp thành `String`:

```java
@Entity
@Table(name = "slack_message_reference")
public class SlackMessageReference {
    @EmbeddedId
    private SlackMessageReferenceId id;

    @Column(name = "thread_root_ts", length = 32)
    private String threadRootTs;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;
}
```

Các field trong embedded ID tương ứng với `workspace_id`, `channel_id` và `message_ts`; `message_ts` phải là `String`. `createdAt` là thời điểm ghi nhận ở hệ thống và có thể là `Instant`, vì nó không được gửi lại Slack làm `ts` hoặc `thread_ts`.

## 5. Serialize và truyền timestamp qua JSON

Khi lưu hoặc trao đổi nội bộ, giữ timestamp dưới dạng JSON string:

```json
{
  "workspaceId": "T0123456789",
  "channelId": "C0123456789",
  "messageTs": "1712345678.000200",
  "threadRootTs": "1712345600.000100"
}
```

Không serialize thành JSON number như sau:

```json
{
  "messageTs": 1712345678.0002
}
```

Một frontend JavaScript đọc JSON number sẽ đưa giá trị vào `Number` và có thể thay đổi cách biểu diễn. Giữ JSON string để mọi tầng có thể bảo toàn đúng chuỗi gốc. Khi dùng Jackson trong Java, field `String` sẽ được serialize thành JSON string mà không cần custom number serializer.

## 6. So sánh thứ tự thời gian mà không mất độ chính xác

Định danh cần giữ nguyên chuỗi, nhưng đôi khi ứng dụng cần so sánh hai timestamp để sắp xếp hoặc xác định message nào đến trước. Không so sánh bằng `double` và không dựa vào thứ tự từ điển của chuỗi nếu định dạng/độ dài có thể khác nhau.

Có thể dùng `BigDecimal` để so sánh chính xác:

```java
public static int compareSlackTimestamps(String left, String right) {
    return new BigDecimal(left).compareTo(new BigDecimal(right));
}
```

`BigDecimal` biểu diễn thập phân chính xác, không có sai số nhị phân như `double`. Tuy nhiên, hãy chỉ dùng giá trị đã parse cho phép so sánh; giữ `left` hoặc `right` nguyên bản để lưu và truyền lại API. `BigDecimal.compareTo()` coi `1.0` và `1.00` có cùng giá trị số, trong khi chuỗi định danh có thể khác cách biểu diễn. Do đó, so sánh số và so sánh định danh là hai việc khác nhau.

Nếu cần hiển thị timestamp thành thời gian UTC, hãy viết hàm chuyển đổi riêng, kiểm tra định dạng và giữ lại chuỗi gốc. Không ghi đè trường `messageTs` bằng chuỗi đã format theo múi giờ địa phương. Có thể lưu thêm một cột `Instant`/`TIMESTAMP` phục vụ báo cáo, nhưng cột chuỗi Slack vẫn là nguồn để gọi API.

## 7. Kiểm tra định dạng trước khi lưu

Không nên nhận một chuỗi bất kỳ rồi sử dụng trực tiếp làm `thread_ts`. Có thể kiểm tra hình dạng cơ bản của timestamp Slack và độ dài trước khi lưu hoặc gọi API:

```java
private static final Pattern SLACK_TS_PATTERN =
    Pattern.compile("^[0-9]+\\.[0-9]+$");

public static String requireSlackTimestamp(String value) {
    if (value == null || value.length() > 32
            || !SLACK_TS_PATTERN.matcher(value).matches()) {
        throw new IllegalArgumentException("Invalid Slack timestamp format");
    }
    return value;
}
```

Đây là kiểm tra định dạng tối thiểu, không xác minh message có tồn tại hoặc thuộc channel nào. Sau khi kiểm tra chuỗi, ứng dụng vẫn cần ràng buộc timestamp với `workspace_id` và `channel_id` đã xác thực. Không nhận timestamp do client tự gửi mà bỏ qua quyền truy cập đối với message gốc.

Không chuẩn hóa chuỗi bằng cách parse rồi format lại, chẳng hạn bỏ số 0 cuối, đổi số chữ số thập phân hoặc chuyển thành epoch milliseconds. Mục tiêu là bảo toàn đúng giá trị Slack đã trả.

## 8. Dùng timestamp trong thread và vòng đời message

Timestamp được sử dụng trong nhiều thao tác message:

| Thao tác | Trường cần dùng | Lưu ý |
|---|---|---|
| Gửi message mới | Response trả về `ts` | Lưu nguyên chuỗi cùng workspace và channel |
| Gửi reply vào thread | `thread_ts` | Dùng timestamp message gốc của thread |
| Cập nhật message | `ts` trong request `chat.update` | Dùng timestamp của message cần cập nhật |
| Xóa message | `ts` trong request `chat.delete` | Cần đúng channel, timestamp và quyền phù hợp |
| Đọc replies của thread | `ts` của message gốc trong `conversations.replies` | Không thay bằng timestamp của reply cuối |
| Nhận event | Các trường `ts`, `thread_ts`, `event_ts` tùy payload | Đọc đúng ngữ nghĩa từng trường và lưu dạng chuỗi |

Ví dụ cập nhật một message đã lưu:

```java
ChatUpdateResponse response = methods.chatUpdate(req -> req
    .channel(messageRef.channelId())
    .ts(messageRef.messageTs())
    .text("Trạng thái triển khai: hoàn tất."));
```

Ví dụ đọc thread:

```java
ConversationsRepliesResponse response = methods.conversationsReplies(req -> req
    .channel(messageRef.channelId())
    .ts(messageRef.messageTs()));
```

Trong hai ví dụ, `messageTs()` phải trả đúng chuỗi Slack đã lưu. Không dùng `created_at` của database hoặc thời gian hệ thống để thay thế timestamp message.

## 9. Xử lý migration nếu trước đây đã lưu bằng kiểu số

Nếu ứng dụng cũ đã lưu Slack timestamp dưới dạng `DOUBLE`, `FLOAT` hoặc kiểu số gần đúng, một phần độ chính xác có thể đã mất ngay lúc ghi. Chuyển cột sang `VARCHAR` không thể tự khôi phục các chữ số đã bị làm tròn.

Quy trình xử lý nên gồm:

1. Kiểm tra schema và xác định các cột đang chứa `ts`, `thread_ts` hoặc `event_ts`.
2. Giữ bản sao dữ liệu hiện tại trước khi migration theo quy trình database của tổ chức.
3. Nếu có nguồn gốc lưu trữ chuỗi chính xác trong log an toàn, event archive hoặc bản sao message, dùng nguồn đó để khôi phục và đối chiếu.
4. Nếu chỉ còn giá trị số đã làm tròn, không tự bịa phần thập phân. Đánh dấu bản ghi không thể khôi phục chính xác và xác định cách đối soát bằng Slack API hoặc dữ liệu nghiệp vụ.
5. Tạo cột chuỗi mới, chuyển những giá trị còn đáng tin cậy, cập nhật entity và code gửi request.
6. Kiểm thử gửi reply, update, delete và đọc thread với timestamp chuỗi đã khôi phục.
7. Chỉ loại bỏ cột cũ sau khi đã xác minh toàn bộ luồng sử dụng.

Không lấy `double` rồi format thành sáu chữ số thập phân và coi đó là timestamp gốc. Việc thêm số 0 hoặc làm tròn không chứng minh giá trị đã khôi phục đúng.

## 10. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Parse `ts` sang `double` rồi lưu | Mất hoặc đổi chữ số thập phân | Dùng `String` từ response tới database |
| Lưu `ts` vào `BIGINT` | Mất phần sau dấu chấm | Dùng `VARCHAR` |
| Chuyển `ts` sang epoch milliseconds | Không còn chuỗi định danh Slack ban đầu | Lưu thêm thời gian hiển thị nếu cần, giữ riêng raw timestamp |
| Dùng `event_ts` thay cho `message.ts` | Tham chiếu nhầm đối tượng thời gian | Đọc đúng field theo event schema |
| Dùng timestamp của reply làm `thread_ts` | Reply mới có thể không nằm ở thread gốc mong muốn | Lưu timestamp root và truyền nó cho mọi reply |
| Không lưu channel/workspace cùng timestamp | Không xác định đúng phạm vi message | Dùng khóa kết hợp workspace, channel và ts |
| So sánh chuỗi timestamp bằng thứ tự từ điển | Có thể sắp xếp sai nếu định dạng không đồng nhất | Dùng `BigDecimal` hoặc kiểu so sánh thời gian chính xác |
| Dùng timestamp để deduplicate Events API | Có thể bỏ sót hoặc gộp nhầm event | Lưu `event_id` riêng cho idempotency |

## 11. Kiểm thử

Kiểm thử nên xác minh chuỗi timestamp không đổi qua từng tầng:

- Mock response Web API với `ts` có các số 0 cuối, ví dụ `1712345678.000200`, rồi xác minh model Java giữ nguyên.
- Serialize và deserialize JSON; xác nhận `messageTs` vẫn là JSON string với giá trị ban đầu.
- Ghi và đọc database; so sánh chuỗi trước và sau persistence bằng phép so sánh chuỗi chính xác.
- Gửi reply với `thread_ts` đã lưu; xác nhận reply xuất hiện trong đúng thread và channel.
- Gửi `chat.update`, `chat.delete` hoặc `conversations.replies` với timestamp nguyên gốc trong workspace thử nghiệm.
- Kiểm tra hàm so sánh `BigDecimal` với các timestamp rất gần nhau, khác nhau ở phần thập phân.
- Từ chối chuỗi sai định dạng, chuỗi quá dài hoặc timestamp không thuộc channel đã xác thực.
- Xác minh `event_id` được dùng cho deduplication, còn `ts` chỉ dùng tham chiếu message.
- Nếu có migration, đối chiếu các bản ghi cũ với nguồn chuỗi chính xác; không đánh dấu bản ghi đã làm tròn là khôi phục thành công.

Ví dụ test đơn giản cho việc bảo toàn chuỗi:

```java
@Test
void preservesSlackTimestampExactly() {
    String original = "1712345678.000200";
    SlackMessageRef ref = new SlackMessageRef(
        "T0123456789", "C0123456789", original, null);

    assertEquals(original, ref.messageTs());
    assertEquals(0, new BigDecimal(original)
        .compareTo(new BigDecimal("1712345678.0002")));
}
```

Test này chứng minh chuỗi ban đầu vẫn được giữ và `BigDecimal` so sánh được giá trị số chính xác; nó không thay thế integration test với Slack workspace.

## 12. Quy tắc cần ghi nhớ

Slack timestamp trông giống số thập phân nhưng nên được coi là chuỗi định danh. Lưu `ts`, `thread_ts` và `event_ts` dưới dạng `String`, giữ nguyên từng ký tự, và truyền đúng chuỗi khi gọi API. Lưu workspace và channel cùng timestamp để xác định đúng message; dùng `event_id` riêng cho deduplication.

Nếu cần so sánh thời gian, dùng `BigDecimal` hoặc chuyển đổi có kiểm soát sang `Instant` cho mục đích hiển thị/báo cáo, nhưng không ghi đè chuỗi gốc. Tránh `double`, `float`, `long`, JSON number và migration làm tròn. Quy tắc này giúp ứng dụng Java/Spring gửi reply đúng thread, cập nhật đúng message và tránh lỗi khó phát hiện do mất độ chính xác.
